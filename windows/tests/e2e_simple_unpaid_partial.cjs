'use strict';
// Unpaid / part-paid purchase from the simple expense form, then an old bill paid
// from the existing Payables sheet. Disposable loopback server and fresh Edge only.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);

async function api(route, body) {
  const r = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const t = await r.text(); let d; try { d = JSON.parse(t); } catch { d = t; }
  if (!r.ok) throw new Error(route + ' HTTP ' + r.status + ' ' + t);
  return d;
}
async function noOverflow(page, label) {
  const o = await page.evaluate(() => new Promise(res => requestAnimationFrame(() => requestAnimationFrame(() =>
    res(document.documentElement.scrollWidth - document.documentElement.clientWidth)))));
  assert.ok(o <= 2, 'no horizontal overflow: ' + label + ' got ' + o);
}
async function shot(page, name, colorScheme) {
  await page.emulateMedia({colorScheme});
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.screenshot({path: path.join(root, name), animations: 'disabled'});
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers', {name: 'Disposable Unpaid Partial', type: 'general'})).id;
  const cash = (await api('accounting/paid-from')).options.find(o => o.name === 'Cash in Hand').id;
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const context = await browser.newContext({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce', colorScheme: 'light'});
    const page = await context.newPage();
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    page.on('dialog', d => d.accept());
    await page.goto(base + '/?view=ledger&id=' + ledger);
    await page.locator('#tbody').waitFor();

    // 1) Fully unpaid supplier purchase from the ordinary expense form.
    await page.locator('.page-head [data-action="add"]').click();
    const form = page.getByRole('dialog', {name: 'New Expense'});
    await form.waitFor();
    assert.equal(await form.locator('#exPayMode button[data-v="paid"]').getAttribute('aria-pressed'), 'true');
    await form.locator('#exDesc').fill('Materials invoice');
    await form.locator('#exAmt').fill('10000');
    await form.locator('#exCat').fill('Material');
    await form.locator('#exSupplierDetails summary').click();
    await form.locator('#supplier_name').fill('Synthetic Supplier');
    await form.locator('#exPayMode button[data-v="unpaid"]').click();
    assert.match(await form.locator('#exPayHint').innerText(), /unpaid/i);
    assert.equal(await form.locator('#exPayNowF').isVisible(), false);
    await noOverflow(page, 'unpaid expense form');
    await shot(page, 'unpaid-form-light-1280.png', 'light');
    await shot(page, 'unpaid-form-dark-1280.png', 'dark');
    await form.locator('#exSave').click();
    await page.locator('#toasts').getByText('Supplier bill saved as unpaid').waitFor();

    let state = await api('ledger/' + ledger);
    assert.equal(state.items.length, 0, 'an unpaid purchase adds no register expense');
    let bills = (await api('payables?ledger=' + ledger)).items;
    assert.equal(bills.length, 1);
    assert.equal(bills[0].status, 'unpaid');
    assert.equal(bills[0].outstanding, 10000);
    let s = await api('accounting/summary');
    assert.equal(s.register_total, 0);
    assert.equal(s.owed_to_suppliers, 10000);
    assert.equal(s.open_bills, 1);
    assert.ok(s.reconciles, JSON.stringify(s));

    // 2) A new purchase that is partly paid at the time of entry, from Cash.
    await page.locator('.page-head [data-action="add"]').click();
    const part = page.getByRole('dialog', {name: 'New Expense'});
    await part.waitFor();
    await part.locator('#exDesc').fill('Steel purchase paid partly');
    await part.locator('#exAmt').fill('8000');
    await part.locator('#exCat').fill('Material');
    await part.locator('#exSupplierDetails summary').click();
    await part.locator('#supplier_name').fill('Synthetic Supplier');
    await part.locator('#exPayMode button[data-v="partial"]').click();
    await part.locator('#exPayNowF').waitFor({state: 'visible'});
    await part.locator('#exPayNow').fill('3000');
    await part.locator('#exPaidFrom').selectOption(cash);
    await noOverflow(page, 'part-payment expense form');
    await shot(page, 'partial-form-light-1280.png', 'light');
    await shot(page, 'partial-form-dark-1280.png', 'dark');
    await part.locator('#exSave').click();
    await page.locator('#toasts').getByText('Part payment saved').waitFor();

    state = await api('ledger/' + ledger);
    assert.equal(state.items.length, 1, 'the part payment is one register entry, not a second copy of the bill');
    assert.equal(state.items[0].amount, 3000);
    assert.match(state.items[0].description, /payment/);
    bills = (await api('payables?ledger=' + ledger)).items;
    const partBill = bills.find(b => b.description === 'Steel purchase paid partly');
    assert.equal(partBill.status, 'partial');
    assert.equal(partBill.paid, 3000);
    assert.equal(partBill.outstanding, 5000);
    s = await api('accounting/summary');
    assert.equal(s.register_total, 3000);
    assert.equal(s.bill_payments_total, 3000);
    assert.equal(s.owed_to_suppliers, 15000);
    assert.equal(s.open_bills, 2);
    assert.ok(s.reconciles, JSON.stringify(s));
    assert.equal((await api('accounting/ledger?account_id=' + cash)).closing, -3000);

    // 3) Paying the OLD unpaid bill later uses the existing Payables sheet.
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name: 'Payables', exact: true}).click();
    await page.locator('[data-payable]').filter({hasText: 'Materials invoice'}).click();
    await page.getByRole('button', {name: 'Record payment', exact: true}).click();
    const pay = page.locator('.qp-payables');
    await pay.locator('#payablesMethod').selectOption('post');
    await pay.locator('#payablesPayDate').fill('2026-11-22');
    await pay.locator('#payablesVoucher').fill('P-OLD-1');
    await pay.locator('#payablesPayDescription').fill('First bill part payment');
    await pay.locator('#payablesPayAmount').fill('2500');
    await pay.locator('#payablesPaymentAccount').selectOption(cash);
    await noOverflow(page, 'existing payables payment sheet');
    await shot(page, 'payables-payment-light-1280.png', 'light');
    await shot(page, 'payables-payment-dark-1280.png', 'dark');
    await pay.getByRole('button', {name: 'Save payment', exact: true}).click();
    await page.locator('#payablesStatus').getByText('Partially paid', {exact: true}).waitFor();
    assert.equal(await page.locator('#payablesOutstanding').innerText(), 'Rs 7,500');

    state = await api('ledger/' + ledger);
    assert.equal(state.items.length, 2, 'exactly two payment evidence rows exist');
    bills = (await api('payables?ledger=' + ledger)).items;
    assert.equal(bills.length, 2, 'no new bill was invented by the later payment');
    const old = bills.find(b => b.description === 'Materials invoice');
    assert.equal(old.status, 'partial');
    assert.equal(old.paid, 2500);
    assert.equal(old.outstanding, 7500);
    s = await api('accounting/summary');
    assert.equal(s.register_total, 5500);
    assert.equal(s.bill_payments_total, 5500);
    assert.equal(s.owed_to_suppliers, 12500);
    assert.equal(s.open_bills, 2);
    assert.ok(s.reconciles, JSON.stringify(s));
    const journals = (await api('accounting/journals')).journals;
    assert.equal(journals.filter(j => j.source_kind === 'bill').length, 2);
    assert.equal(journals.filter(j => j.source_kind === 'settlement').length, 2);
    await shot(page, 'final-summary-light-1280.png', 'light');
    await shot(page, 'final-summary-dark-1280.png', 'dark');
    assert.deepEqual(errors, [], 'no page errors');
    console.log('PASS unpaid purchase, part payment from simple form, old bill payment via existing payables, no double count (light/dark)');
  } finally {
    await browser.close();
  }
}
run().then(() => console.log('E2E_OK')).catch(e => { console.error(e); process.exitCode = 1; });
