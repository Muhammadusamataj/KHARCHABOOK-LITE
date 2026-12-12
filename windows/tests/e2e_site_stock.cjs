'use strict';
// 2.9.2 simple Stock page: one click from the plot register's top bar, everything visible at once, "Used on work"
// with several materials and labour, the left figure follows, and Overview shows what is left on site.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Synthetic Plot 5', type: 'plot', opening: 0})).id;
  for (const [d, desc, sub, q, u, a] of [['2026-11-14', 'Cement 130 bags @1380', 'Cement', 130, 'bags', 179400], ['2026-12-09', 'Cement 150 bags @1370', 'Cement', 150, 'bags', 205500],
                                         ['2026-12-09', 'Crush 02 Dumper', '', 2, '', 118000], ['2026-12-09', 'RAIT 01 DUMPER', '', 1, '', 47000], ['2026-11-03', 'GERA 06 DUMPER', '', 1, '', 258000]])
    await api('expenses', {ledger_id: plot, date: d, description: desc, category: 'Material', subcategory: sub, qty: q, unit: u, amount: a});
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1366, height: 900}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(20000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator(`[data-go-stock="${plot}"]`).first().click();
    await page.waitForURL(/view=stock/); await page.locator('.ss-mats').waitFor();
    const cement = page.locator('.ss-mat').filter({hasText: 'Cement'});
    assert.match(await cement.innerText(), /280[\s\S]*left on site/, 'came 280, nothing used yet');
    assert.match(await page.locator('.ss-check').innerText(), /GERA 06 DUMPER/, 'the unclear entry is listed to confirm');
    // used on work: two materials and labour, in one form
    await page.click('#ssUse');
    await page.fill('#ssWork', 'Retaining wall');
    const line = page.locator('.ss-line').first();
    await line.locator('[data-l-item]').fill('Cement'); await line.locator('[data-l-item]').dispatchEvent('change');
    await line.locator('[data-l-qty]').fill('126');
    assert.equal(await line.locator('[data-l-unit]').inputValue(), 'bag', 'unit filled from the material');
    await page.click('#ssAddLine');
    const l2 = page.locator('.ss-line').nth(1);
    await l2.locator('[data-l-item]').fill('Crush'); await l2.locator('[data-l-item]').dispatchEvent('change'); await l2.locator('[data-l-qty]').fill('1.5');
    await page.fill('#ssLabour', '25000');
    await page.click('#ssSave');
    await page.locator('.ss-row').filter({hasText: 'Retaining wall'}).waitFor();
    assert.match(await page.locator('.ss-mat').filter({hasText: 'Cement'}).innerText(), /154[\s\S]*left on site/, '280 - 126 = 154');
    const row = await page.locator('.ss-row').filter({hasText: 'Retaining wall'}).innerText();
    assert.match(row, /Cement 126 bag · Crush 1\.5 dumper/);
    assert.match(row, /25,000/);
    await page.screenshot({path: path.join(root, 'stock-page.png'), fullPage: true});
    // 2.9.4: a delivery saved earlier in Construction Stock is listed, not counted again; the owner can count it
    const crypto = require('node:crypto');
    await api('construction-stock?ledger=' + plot, {operation: crypto.randomBytes(16).toString('hex'), kind: 'order', date: '2026-11-20', item: 'Cement', unit: 'bags', quantity: 100, received: 100, cost: 137000});
    await page.reload(); await page.locator('#ssNotCounted').waitFor();
    assert.match(await page.locator('.ss-mat').filter({hasText: 'Cement'}).innerText(), /154[\s\S]*left on site/, 'not counted twice');
    await page.locator('#ssNotCounted summary').click();
    await page.locator('#ssNotCounted [data-ss-counted]').click();
    await page.waitForFunction(() => /254/.test(document.querySelector('.ss-mat')?.innerText || ''));
    await page.locator('details.ss-card summary').filter({hasText: 'Came, from your entries'}).click();
    await page.locator('[data-ss-counted][data-count="0"]').first().click();
    await page.locator('#ssNotCounted').waitFor();
    assert.match(await page.locator('.ss-mat').filter({hasText: 'Cement'}).innerText(), /154[\s\S]*left on site/, "Don't count takes it out again");
    // a site count of 0 is saved
    await page.click('#ssCount'); await page.locator('[data-l-item]').last().fill('Crush');
    await page.locator('[data-l-qty]').last().fill('0'); await page.locator('[data-l-unit]').last().fill('dumper');
    await page.locator('.sheet .btn.primary').last().click();
    await page.waitForFunction(() => [...document.querySelectorAll('.ss-mat')].some(m => /Crush[\s\S]*\b0\b[\s\S]*left on site/.test(m.innerText)));
    // Overview: left on site at a glance
    await page.goto(base + '/'); await page.locator('.ss-overview').waitFor();
    assert.match(await page.locator('.ss-overview').innerText(), /Cement 154 bag/);
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
  console.log('PASS Stock page one click from the register, used on work with labour, left follows, Overview shows what is left');
}
run().catch(e => { console.error(e); process.exit(1); });
