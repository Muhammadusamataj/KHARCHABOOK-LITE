'use strict';
// Unpaid supplier bill receipt (owner choice: "Pehli payment par auto-attach").
// Owner saves a fully unpaid purchase WITH a receipt from the ordinary expense form:
// no fake expense/payment/journal may be created and the receipt must be stored with
// owner `bill:<id>`. The first real payment must move that receipt onto the payment
// entry. Disposable loopback server + fresh Edge profile only.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
assert(process.env.QP_RECEIPT && fs.existsSync(process.env.QP_RECEIPT), 'QP_RECEIPT must point at a synthetic receipt');
const receipt = fs.readFileSync(process.env.QP_RECEIPT);
const receiptName = path.basename(process.env.QP_RECEIPT);
const receiptSha = crypto.createHash('sha256').update(receipt).digest('hex');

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
  const ledger = (await api('ledgers', {name: 'Disposable Unpaid Receipt', type: 'general'})).id;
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

    // 1) Fully unpaid purchase WITH a receipt, from the ordinary expense form.
    await page.locator('.page-head [data-action="add"]').click();
    const form = page.getByRole('dialog', {name: 'New Expense'});
    await form.waitFor();
    await form.locator('#exDesc').fill('Unpaid steel invoice');
    await form.locator('#exAmt').fill('30000');
    await form.locator('#exCat').fill('Material');
    await form.locator('#exSupplierDetails summary').click();
    await form.locator('#supplier_name').fill('Synthetic Supplier');
    await form.locator('#exPayMode button[data-v="unpaid"]').click();
    assert.equal(await form.locator('#exPayNowF').isVisible(), false);

    // Add a receipt as a pending attachment, then save the unpaid bill.
    await form.locator('#exAtt [data-pick="files"]').setInputFiles(path.resolve(process.env.QP_RECEIPT));
    await form.locator('#exAtt .att-tile.pending').waitFor();
    assert.match(await form.locator('#exAtt').innerText(), /to upload when you save/i);
    await noOverflow(page, 'unpaid bill with receipt form');
    await shot(page, 'unpaid-receipt-form-light-1280.png', 'light');
    await shot(page, 'unpaid-receipt-form-dark-1280.png', 'dark');
    await form.locator('#exSave').click();
    await page.locator('#toasts').getByText('Supplier bill saved as unpaid').waitFor();
    await page.locator('#toasts').getByText(/bill receipt.*saved.*first payment/i).waitFor();

    // No register expense, payment or settlement journal may exist yet.
    let state = await api('ledger/' + ledger);
    assert.equal(state.items.length, 0, 'a fully unpaid purchase adds no register expense');
    const bills = (await api('payables?ledger=' + ledger)).items;
    assert.equal(bills.length, 1);
    assert.equal(bills[0].status, 'unpaid');
    assert.equal(bills[0].outstanding, 30000);
    assert.equal(bills[0].receipt_count, 1, 'receipt is durably held on the unpaid bill');
    const billId = bills[0].id;
    const pending = await api('payables/' + billId + '/attachments');
    assert.equal(pending.items.length, 1);
    assert.equal(pending.items[0].sha256, receiptSha, 'exact receipt bytes, stored once');
    assert.equal(pending.items[0].name, receiptName);
    let journals = (await api('accounting/journals')).journals;
    assert.equal(journals.filter(j => j.source_kind === 'settlement').length, 0, 'no payment posted for an unpaid bill');

    // 2) First real payment from the existing Payables sheet must move the receipt.
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name: 'Payables', exact: true}).click();
    await page.locator('[data-payable]').filter({hasText: 'Unpaid steel invoice'}).click();
    await page.getByRole('button', {name: 'Record payment', exact: true}).click();
    const pay = page.locator('.qp-payables');
    await pay.locator('#payablesMethod').selectOption('post');
    await pay.locator('#payablesPayDate').fill('2026-11-22');
    await pay.locator('#payablesVoucher').fill('P-UNPAID-1');
    await pay.locator('#payablesPayDescription').fill('First steel payment');
    await pay.locator('#payablesPayAmount').fill('10000');
    await pay.locator('#payablesPaymentAccount').selectOption(cash);
    await noOverflow(page, 'first payment sheet');
    await pay.getByRole('button', {name: 'Save payment', exact: true}).click();
    await page.locator('#payablesStatus').getByText('Partially paid', {exact: true}).waitFor();

    state = await api('ledger/' + ledger);
    assert.equal(state.items.length, 1, 'exactly one real payment entry');
    const expenseId = state.items[0].id;
    assert.equal(state.items[0].amount, 10000);
    const after = await api('payables/' + billId + '/attachments');
    assert.equal(after.items.length, 0, 'bill no longer owns the receipt after first payment');
    const moved = await api('expense/' + expenseId + '/attachments');
    assert.equal(moved.items.length, 1, 'receipt moved onto the payment entry');
    assert.equal(moved.items[0].sha256, receiptSha, 'same receipt bytes, not re-encoded');
    assert.equal(moved.items[0].name, receiptName);
    journals = (await api('accounting/journals')).journals;
    assert.equal(journals.filter(j => j.source_kind === 'settlement').length, 1, 'one settlement posting, no duplicate');

    await shot(page, 'unpaid-receipt-paid-light-1280.png', 'light');
    await shot(page, 'unpaid-receipt-paid-dark-1280.png', 'dark');
    assert.deepEqual(errors, [], 'no browser errors');
    console.log('PASS unpaid bill receipt stored with no fake expense, then auto-attached on first real payment (light/dark)');
  } finally {
    await browser.close();
  }
}
run().then(() => console.log('E2E_OK')).catch(e => { console.error(e); process.exitCode = 1; });
