'use strict';
// 2.9.2: open a saved Paid entry, make it Part payment from the form, then "Pay the rest now". Totals follow.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Synthetic Plot 6', type: 'plot', opening: 0})).id;
  await api('expenses', {ledger_id: plot, date: '2026-12-01', voucher: 'V7', description: 'Cement 70 bags', amount: 100000, category: 'Material', supplier: {name: 'Synthetic Traders'}});
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1366, height: 900}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(20000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    page.on('dialog', d => d.accept());
    await page.goto(base + '/?view=ledger&id=' + plot); await page.locator('#view tbody tr').first().waitFor();
    await page.evaluate(() => window.KB.openExpense({item: window.KB.S.items[0]}));
    await page.locator('#exPayMode').waitFor();
    await page.click('#exPayMode [data-v="partial"]');
    await page.fill('#exPayNow', '40000');
    await page.screenshot({path: path.join(root, 'edit-part-payment.png')});
    await page.click('#exSave');
    await page.waitForFunction(async () => (await (await fetch('/api/ledger/' + new URLSearchParams(location.search).get('id'), {headers: {'X-KB': '1'}})).json()).total === 40000);
    await page.locator('#view .pill').filter({hasText: 'Part paid'}).first().waitFor();
    const bill = (await api('payables?ledger=' + plot)).items[0];
    assert.equal(bill.outstanding, 60000);
    // pay the rest from the same entry
    await page.evaluate(() => window.KB.openExpense({item: window.KB.S.items.find(x => x.pay === 'partial')}));
    await page.click('#exPayRest');
    await page.waitForFunction(async () => (await (await fetch('/api/ledger/' + new URLSearchParams(location.search).get('id'), {headers: {'X-KB': '1'}})).json()).total === 100000);
    assert.equal((await api('payables?ledger=' + plot)).items[0].status, 'paid');
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
  console.log('PASS saved Paid entry -> Part payment from the form, then Pay the rest now; totals and bill follow');
}
run().catch(e => { console.error(e); process.exit(1); });
