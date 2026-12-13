'use strict';
// 2.9.5: the simple Paid/Unpaid marker on a register entry.
// The entry stays in the register, the register total never changes, the Unpaid pill follows the marker,
// the row menu toggles it back, and the marker control hides when a supplier bill (udhaar/part) is chosen.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Synthetic Plot 8', type: 'plot', opening: 0})).id;
  await api('expenses', {ledger_id: plot, date: '2026-12-01', voucher: 'V8', description: 'Steel bars', amount: 90000, category: 'Material'});
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1366, height: 900}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(20000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    page.on('dialog', d => d.accept());
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('#view tbody tr').first().waitFor();
    const unpaidPill = page.locator('#view .pill').filter({hasText: 'Unpaid'});
    assert.equal(await unpaidPill.count(), 0, 'a new entry is Paid');

    // Form: choose Unpaid and save.
    await page.evaluate(() => window.KB.openExpense({item: window.KB.S.items[0]}));
    await page.locator('#exPaidStatus').waitFor();
    await page.click('#exPaidStatus [data-ps="true"]');
    assert.equal(await page.locator('#exPaidStatus [data-ps="true"]').getAttribute('aria-pressed'), 'true', 'the choice is clickable');
    await page.screenshot({path: path.join(root, 'mark-unpaid.png')});
    await page.click('#exSave');
    await unpaidPill.first().waitFor();
    let data = await api('ledger/' + plot);
    assert.equal(data.total, 90000, 'the register total is unchanged');
    assert.equal(data.items.length, 1, 'the entry is still in the register');
    assert.equal(data.items[0].unpaid, true);
    assert.equal(data.items[0].amount, 90000);

    // Choosing a supplier bill (udhaar) hides the marker: the bill tracks what is owed instead.
    await page.waitForFunction(() => !document.querySelector('#exForm'));
    await page.evaluate(() => window.KB.openExpense({item: window.KB.S.items[0]}));
    await page.locator('#exPayMode').waitFor();
    await page.click('#exPayMode [data-v="unpaid"]');
    assert.ok(!(await page.locator('#exPaidStatusF').isVisible()), 'marker hidden when the entry will become a bill');
    await page.keyboard.press('Escape');

    // Row menu: Mark as Paid.
    await page.locator('#view tbody tr').first().locator('[data-rowmenu]').click();
    await page.locator('.menu [data-m="toggle-unpaid"]').click();
    await page.waitForFunction(async () => !((await (await fetch('/api/ledger/' + new URLSearchParams(location.search).get('id'), {headers: {'X-KB': '1'}})).json()).items[0].unpaid));
    await page.waitForFunction(async () => !((await (await fetch('/api/ledger/' + new URLSearchParams(location.search).get('id'), {headers: {'X-KB': '1'}})).json()).items[0].unpaid));
    data = await api('ledger/' + plot);
    assert.equal(data.total, 90000);
    await page.waitForFunction(() => ![...document.querySelectorAll('#view .pill')].some(p => p.textContent.trim() === 'Unpaid'));
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
  console.log('PASS Paid/Unpaid marker: stays in register, total unchanged, pill follows, menu toggles, hidden for bills');
}
run().catch(e => { console.error(e); process.exit(1); });
