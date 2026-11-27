'use strict';
// Financial guards for the simple unpaid / part-payment form:
// (a) Adjustment (subtract) can never be saved as udhaar or part payment.
// (b) After a duplicate review is cancelled, retry reuses the same operation IDs,
//     so it settles the SAME bill instead of inventing a second supplier liability.
const assert = require('node:assert/strict');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || ''));
assert(process.env.QP_EXPECT_DB);

async function api(route, body) {
  const r = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const t = await r.text(); let d; try { d = JSON.parse(t); } catch { d = t; }
  assert(r.ok, route + ' HTTP ' + r.status + ' ' + t);
  return d;
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);

  // ---- Guard A: adjustment cannot be udhaar / part payment ------------------
  const ledgerA = (await api('ledgers', {name: 'Guard adjustment', type: 'general'})).id;
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base + '/?view=ledger&id=' + ledgerA);
    await page.locator('#tbody').waitFor();

    await page.locator('.page-head [data-action="add"]').click();
    const form = page.getByRole('dialog', {name: 'New Expense'});
    await form.waitFor();
    await form.locator('#exDir button[data-v="adjustment"]').click();
    assert.equal(await form.locator('#exPayMode button[data-v="paid"]').getAttribute('aria-pressed'), 'true',
                 'adjustment forces paid-now');
    assert.equal(await form.locator('#exPayMode button[data-v="unpaid"]').isDisabled(), true,
                 'unpaid is disabled for adjustment');
    assert.equal(await form.locator('#exPayMode button[data-v="partial"]').isDisabled(), true,
                 'part payment is disabled for adjustment');
    assert.match(await form.locator('#exPayHint').innerText(), /paid now/i);

    // Switching back to Expense restores the normal paid-now choice (never a stale udhaar).
    await form.locator('#exDir button[data-v="expense"]').click();
    assert.equal(await form.locator('#exPayMode button[data-v="paid"]').getAttribute('aria-pressed'), 'true');
    assert.equal(await form.locator('#exPayMode button[data-v="unpaid"]').isDisabled(), false);

    // Even if a stale client forced the unpaid mode, submit must refuse to open a bill.
    await form.locator('#exDir button[data-v="adjustment"]').click();
    await form.locator('#exDesc').fill('Opening correction');
    await form.locator('#exAmt').fill('900');
    await form.locator('#exSupplierDetails summary').click();
    await form.locator('#supplier_name').fill('Synthetic Supplier');
    await form.locator('#exSave').click();
    await form.waitFor({state: 'detached'});
    const billsA = (await api('payables?ledger=' + ledgerA)).items;
    assert.equal(billsA.length, 0, 'adjustment never creates a supplier bill / positive liability');
    const itemsA = (await api('ledger/' + ledgerA)).items;
    assert.equal(itemsA.length, 1, 'the adjustment is a plain subtraction entry');
    assert.match(itemsA[0].description, /Opening correction/);

    // ---- Guard B: duplicate-cancel retry settles the SAME bill ---------------
    const ledgerB = (await api('ledgers', {name: 'Guard retry identity', type: 'general'})).id;
    const cash = (await api('accounting/paid-from')).options.find(o => o.name === 'Cash in Hand').id;
    const date = '2026-11-20';
    // Seed an ordinary entry that the part payment will look like a duplicate of.
    await api('expenses', {ledger_id: ledgerB, date, voucher: 'P-R1',
      description: 'Retry steel — payment', amount: 3000, category: 'Material'});

    await page.goto(base + '/?view=ledger&id=' + ledgerB);
    await page.locator('#tbody').waitFor();
    await page.locator('.page-head [data-action="add"]').click();
    const part = page.getByRole('dialog', {name: 'New Expense'});
    await part.waitFor();
    await part.locator('#exDate').fill(date);
    { const more = part.locator('#exMore'); if (!await more.evaluate(el => el.open)) await more.locator('summary').click(); } // optional details fold (2.7.13)
    await part.locator('#exVch').fill('R1');
    await part.locator('#exDesc').fill('Retry steel');
    await part.locator('#exAmt').fill('10000');
    await part.locator('#exCat').fill('Material');
    await part.locator('#exSupplierDetails summary').click();
    await part.locator('#supplier_name').fill('Synthetic Supplier');
    await part.locator('#exPayMode button[data-v="partial"]').click();
    await part.locator('#exPayNowF').waitFor({state: 'visible'});
    await part.locator('#exPayNow').fill('3000');
    await part.locator('#exPaidFrom').selectOption(cash);

    const warning = page.getByRole('dialog', {name: 'Possible duplicate'});
    await part.locator('#exSave').click();
    await warning.waitFor();
    await warning.getByRole('button', {name: 'Back to entry'}).click();
    assert.equal(await part.isVisible(), true, 'cancel keeps the entry form open');

    // Retry: must reuse the same bill/settlement operation IDs.
    await part.locator('#exSave').click();
    await warning.waitFor();
    await warning.getByRole('button', {name: 'Save anyway'}).click();
    await part.waitFor({state: 'detached'});

    const billsB = (await api('payables?ledger=' + ledgerB)).items;
    assert.equal(billsB.length, 1, 'retry after duplicate-cancel must not invent a second bill');
    assert.equal(billsB[0].amount, 10000);
    assert.equal(billsB[0].paid, 3000);
    assert.equal(billsB[0].outstanding, 7000);
    const journals = (await api('accounting/journals')).journals;
    assert.equal(journals.filter(j => j.source_kind === 'bill').length, 1);
    assert.equal(journals.filter(j => j.source_kind === 'settlement').length, 1);
    const summary = await api('accounting/summary');
    assert.ok(summary.reconciles, JSON.stringify(summary));
    assert.equal(summary.owed_to_suppliers, 7000);

    // ---- Guard C (2026-11-28 audit): back to the entry, CHANGE the bill and the payment, save again ----
    // The bill was already saved by the first try; reusing its operation with new details was refused and the form got stuck.
    const ledgerC = (await api('ledgers', {name: 'Guard changed retry', type: 'general'})).id;
    await api('expenses', {ledger_id: ledgerC, date, voucher: 'P-R2', description: 'Retry cement — payment', amount: 3000, category: 'Material'});
    await page.goto(base + '/?view=ledger&id=' + ledgerC);
    await page.locator('#tbody').waitFor();
    await page.locator('.page-head [data-action="add"]').click();
    const formC = page.getByRole('dialog', {name: 'New Expense'});
    await formC.waitFor();
    await formC.locator('#exDate').fill(date);
    { const more = formC.locator('#exMore'); if (!await more.evaluate(el => el.open)) await more.locator('summary').click(); }
    await formC.locator('#exVch').fill('R2');
    await formC.locator('#exDesc').fill('Retry cement');
    await formC.locator('#exAmt').fill('10000');
    await formC.locator('#exCat').fill('Material');
    await formC.locator('#exSupplierDetails summary').click();
    await formC.locator('#supplier_name').fill('Synthetic Supplier');
    await formC.locator('#exPayMode button[data-v="partial"]').click();
    await formC.locator('#exPayNowF').waitFor({state: 'visible'});
    await formC.locator('#exPayNow').fill('3000');
    await formC.locator('#exPaidFrom').selectOption(cash);
    await formC.locator('#exSave').click();
    await warning.waitFor();
    await warning.getByRole('button', {name: 'Back to entry'}).click();
    await formC.locator('#exAmt').fill('12000');     // the bill changes
    await formC.locator('#exPayNow').fill('2000');   // and so does the payment (no longer a duplicate)
    await formC.locator('#exSave').click();
    await formC.waitFor({state: 'detached'});
    const billsC = (await api('payables?ledger=' + ledgerC)).items;
    assert.equal(billsC.length, 1, 'the saved bill is edited, never created a second time');
    assert.deepEqual([billsC[0].amount, billsC[0].paid, billsC[0].outstanding], [12000, 2000, 10000]);
    const summaryC = await api('accounting/summary');
    assert.ok(summaryC.reconciles, JSON.stringify(summaryC));
    assert.equal(summaryC.owed_to_suppliers, 7000 + 10000, 'ledger B still owes 7,000; ledger C owes 10,000');

    assert.deepEqual(errors, [], 'no page errors');
    console.log('PASS adjustment guard and stable-op retry; no invented liability, one bill, reconciled');
  } finally {
    await browser.close();
  }
}
run().then(() => console.log('E2E_OK')).catch(e => { console.error(e); process.exitCode = 1; });
