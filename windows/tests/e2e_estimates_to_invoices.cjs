'use strict';
// Feature 5: estimates/quotations converted to invoices.
// Estimates are non-posting drafts in app_meta (schema unchanged): no revenue, receivable,
// journal or cash until explicitly converted to a real customer invoice (existing flow).
// Disposable loopback DB only. Fresh empty server per run.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);

async function api(route, body) {
  const response = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const text = await response.text();
  let data; try { data = JSON.parse(text); } catch { data = text; }
  if (!response.ok) throw new Error(route + ' HTTP ' + response.status + ' ' + text);
  return data;
}

async function shot(page, name) {
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.screenshot({path: path.join(root, name), animations: 'disabled'});
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers', {name: 'Synthetic Estimates Plot', type: 'plot', opening: 0})).id;
  const before = await api('ledger/' + ledger);

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));

    const button = (name) => page.getByRole('button', {name, exact: true});
    const dialog = (name) => page.getByRole('dialog', {name, exact: true});

    await page.goto(base + '/?view=ledger&id=' + ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name: 'Receivables', exact: true}).click();
    await dialog('Receivables').waitFor();

    // Create estimate (non-posting draft)
    await page.locator('#receivablesNewEstimate').click();
    await page.fill('#receivablesParty', 'Synthetic customer');
    await page.fill('#receivablesReference', 'EST-01');
    await page.fill('#receivablesDescription', 'Quote for work');
    await page.fill('#receivablesInvoice', '2026-11-01');
    await page.fill('#receivablesAmount', '7500');
    await button('Save estimate').click();
    await dialog('Receivables').waitFor();
    const estBtn = page.locator('[data-estimate]').filter({hasText: 'EST-01'}).first();
    await estBtn.waitFor();
    const estRow = page.locator('li').filter({has: estBtn}).first();
    assert.match(await estRow.innerText(), /Draft/);
    assert.match(await estRow.innerText(), /Rs 7,500/);
    await shot(page, 'estimate-draft-list.png');

    // Verify non-posting: no invoices, no journals, ledger unchanged
    const invBefore = await api('receivables?ledger=' + ledger);
    assert.equal(invBefore.items.length, 0, 'no invoice before conversion');
    const afterDraft = await api('ledger/' + ledger);
    assert.deepEqual(afterDraft, before, 'estimate must not affect ledger');

    // Open estimate and convert explicitly
    await estRow.click();
    await dialog('Estimate').waitFor();
    assert.match(await dialog('Estimate').innerText(), /does not affect accounts, revenue, or cash until/i);
    await shot(page, 'estimate-detail.png');
    await page.locator('#receivablesConvert').click();

    // Lands on created invoice (real posting via existing flow)
    await dialog('Customer invoice').waitFor();
    await page.locator('#receivablesStatus').getByText('Unpaid', {exact: true}).waitFor();
    assert.equal(await page.locator('#receivablesOutstanding').innerText(), 'Rs 7,500');
    await shot(page, 'invoice-from-estimate.png');

    const invAfter = await api('receivables?ledger=' + ledger);
    assert.equal(invAfter.items.length, 1, 'one invoice after conversion');
    assert.equal(invAfter.items[0].amount, 7500);
    assert.equal(invAfter.items[0].party, 'Synthetic customer');
    assert.equal(invAfter.items[0].description, 'Quote for work');
    const afterConvert = await api('ledger/' + ledger);
    assert.deepEqual(afterConvert, before, 'invoice must not become expense-register spending');

    // Back to list: estimate shows converted with link to invoice
    await page.locator('#receivablesBack').click();
    await dialog('Receivables').waitFor();
    const convertedBtn = page.locator('[data-estimate]').filter({hasText: 'EST-01'}).first();
    await convertedBtn.waitFor();
    const convertedRow = page.locator('li').filter({has: convertedBtn}).first();
    assert.match(await convertedRow.innerText(), /Converted to invoice/);
    await page.locator('[data-est-invoice]').filter({hasText: 'Open invoice'}).first().waitFor();
    await shot(page, 'estimate-converted-list.png');

    // Narrow window reachability on invoice detail
    await page.locator('[data-est-invoice]').filter({hasText: 'Open invoice'}).first().click();
    await dialog('Customer invoice').waitFor();
    await page.setViewportSize({width: 480, height: 620});
    const shell = dialog('Customer invoice');
    assert.equal(await shell.evaluate(element => element.scrollWidth - element.clientWidth), 0);
    await shot(page, 'invoice-from-estimate-narrow.png');

    assert.deepEqual(errors, [], 'no page errors: ' + errors.join('; '));
    console.log('PASS Edge Estimates to invoices: non-posting draft, explicit convert to real invoice, linked status, ledger unchanged');
  } finally {
    await browser.close();
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; });
