'use strict';
// Ask box + accounting guide (AI Phase C), no model installed: one answer per question, data questions stay exact,
// "nothing found" offers the guide (never answers twice by itself), and opening the app posts no AI messages.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Plot 883', type: 'plot', opening: 0})).id;
  await api('expenses', {ledger_id: plot, date: '2026-11-01', description: 'Steel 2 ton', amount: 245000, category: 'Material'});
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1280, height: 900}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    await page.goto(base + '/'); await page.locator('#askHomeQ').waitFor(); await page.waitForTimeout(1500);
    assert.equal(await page.locator('.ask-ai').count(), 0, 'no AI message on opening');
    assert.equal(await page.locator('#toasts .toast').count(), 0, 'no pile of messages on opening');

    await page.keyboard.press('Control+k'); const q = page.locator('#askQ'); await q.waitFor();
    await q.fill('advance kaise likhun');
    await page.locator('.ask-sheet .ask-ai').waitFor();
    const box = page.locator('.ask-sheet .ask-answer');
    assert.match(await box.innerText(), /Accounting guide[\s\S]*Contractor Agreements[\s\S]*nothing in your books was changed/);
    assert.equal(await box.locator('.ask-ai').count(), 1, 'one answer');
    assert.equal(await box.locator('.ask-total').count(), 0, 'no data answer next to it');
    await page.screenshot({path: path.join(root, 'ask-guide-light.png'), animations: 'disabled'});
    await q.press('Enter'); await page.waitForTimeout(600);
    assert.equal(await box.locator('.ask-ai').count(), 1, 'Enter (no model set up) still shows one answer');

    await q.fill('steel'); await box.locator('.ask-total').waitFor();
    assert.match(await box.innerText(), /Rs 245,000/); assert.equal(await box.locator('.ask-ai').count(), 0, 'data question: exact answer only');
    for (const s of ['steel total kya hai', 'how much did I spend on steel']) {   // 2026-11-27 review: these had gone to the guide
      await q.fill(s); await box.locator('.ask-total').waitFor();
      assert.match(await box.innerText(), /Rs 245,000/, s); assert.equal(await box.locator('.ask-ai').count(), 0, s + ': exact answer only');
    }

    await q.fill('zzqx'); await box.getByRole('button', {name: 'Ask the guide instead'}).waitFor();
    assert.equal(await box.locator('.ask-ai').count(), 0, 'the guide does not answer by itself');
    await box.getByRole('button', {name: 'Ask the guide instead'}).click();
    await box.locator('.ask-ai').waitFor(); assert.equal(await box.locator('.ask-ai').count(), 1);
    assert.match(await box.innerText(), /Accounting guide/);
    await page.emulateMedia({colorScheme: 'dark'}); await q.fill('cash ya bank?'); await box.locator('.ask-ai').waitFor(); await page.waitForTimeout(150);
    assert.match(await box.innerText(), /Paid from/);
    await page.screenshot({path: path.join(root, 'ask-guide-dark.png'), animations: 'disabled'});
    assert.deepEqual(errors, []);
    console.log('PASS guide answers once, data stays exact, nothing-found offers the guide, quiet on open');
  } finally { await browser.close(); }
}
run().then(() => console.log('PASS ai guide'), x => { console.error(x); process.exit(1); });
