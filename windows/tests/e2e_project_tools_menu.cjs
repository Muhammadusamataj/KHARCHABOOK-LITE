'use strict';
// Project Tools menu (2.7.21): the 27 options are grouped under headings in two columns, all visible without
// scrolling at 1280x720, keyboard-navigable, and one column on a narrow window. Same labels and actions as before.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };
const GROUPS = {
  'Add': ['New Multi-line Voucher', 'Import from Excel…'],
  'Print & export': ['Export Excel', 'Export PDF', 'Report & Preview', 'Summary by Category…', 'Print Bills (PDF)', 'Export Receipts (ZIP)'],
  'Project': ['Project File', 'Project Budget', 'Contractor Agreements', 'Head Budgets', 'Project Report'],
  'Check': ['Needs Attention', 'Entries without a voucher number', 'Supplier History', 'Change History'],
  'Money owed & bank': ['Payables', 'Receivables', 'Credit Notes', 'Cash & Bank', 'Bank Reconciliation'],
  'Accounting reports': ['Account Ledger', 'Party Ledger', 'Trial Balance', 'Profit & Loss', 'Balance Sheet', 'Journal Corrections'],
};

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Plot 12', type: 'plot', opening: 0})).id;
  await api('expenses', {ledger_id: plot, date: '2026-11-01', description: 'Bricks', amount: 45000, category: 'Material'});
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    const open = async () => { await page.goto(base + '/?view=ledger&id=' + plot); await page.locator('[data-action="ledger-menu"]').click(); await page.locator('.menu .tools-grid').waitFor(); };
    await open();
    const menu = page.locator('.menu');
    for (const [title, items] of Object.entries(GROUPS)) {
      const g = menu.getByRole('group', {name: title});
      assert.deepEqual((await g.getByRole('menuitem').allInnerTexts()).map(s => s.replace(/\s+[A-Z]$/, '').trim()), items, title);
    }
    const all = await menu.getByRole('menuitem').count();
    assert.equal(all, 30, '28 tools + Edit + Delete');
    assert.deepEqual(await menu.locator('.tools-foot [role=menuitem]').allInnerTexts(), ['Edit Register…', 'Delete Register…']);
    const fit = await menu.evaluate(m => ({sh: m.scrollHeight, ch: m.clientHeight, r: m.getBoundingClientRect().toJSON()}));
    assert.ok(fit.sh <= fit.ch + 1, 'no scrolling needed at 1280x720: ' + JSON.stringify(fit));
    assert.ok(fit.r.left >= 0 && fit.r.right <= 1280 && fit.r.top >= 0 && fit.r.bottom <= 720, 'menu inside the window');
    for (const scheme of ['light', 'dark']) { await page.emulateMedia({colorScheme: scheme}); await page.waitForTimeout(120); await page.screenshot({path: path.join(root, `project-tools-${scheme}-1280.png`), animations: 'disabled'}); }
    // keyboard: first item focused, ArrowDown walks in reading order
    await page.waitForFunction(() => document.activeElement?.dataset?.m === 'voucher');
    await page.keyboard.press('ArrowDown'); assert.equal(await page.evaluate(() => document.activeElement.dataset.m), 'import');
    await page.keyboard.press('ArrowDown'); assert.equal(await page.evaluate(() => document.activeElement.dataset.m), 'x');
    const tools = page.locator('[data-action="ledger-menu"]');
    const attention = page.getByRole('dialog', {name: 'Needs Attention'});
    const checkAttentionFocus = async (keyboard) => {
      const item = menu.getByRole('menuitem', {name: 'Needs Attention'});
      if (keyboard) await item.press('Enter');
      else await item.click();
      await attention.locator('#attentionKind:focus').waitFor();
      await attention.locator('.sheet-head [data-close]').focus();
      await page.keyboard.press('Shift+Tab');
      assert.ok(await attention.locator('.sheet-foot [data-close]').evaluate(el=>el===document.activeElement));
      await page.keyboard.press('Tab');
      assert.ok(await attention.locator('.sheet-head [data-close]').evaluate(el=>el===document.activeElement));
      if (keyboard) await page.keyboard.press('Escape');
      else await attention.locator('.sheet-foot [data-close]').click();
      await attention.waitFor({state:'hidden'});
      assert.ok(await tools.evaluate(el=>el===document.activeElement));
    };
    await checkAttentionFocus(true);
    await page.setViewportSize({width:480,height:720});
    await tools.press('Enter');
    await checkAttentionFocus(false);
    // narrow window: one column, still reachable by scrolling
    await page.setViewportSize({width: 390, height: 760}); await open();
    const cols = await page.locator('.menu .tools-grid').evaluate(g => getComputedStyle(g).gridTemplateColumns.split(' ').length);
    assert.equal(cols, 1, 'one column on a phone-width window');
    const r = await page.locator('.menu').evaluate(m => m.getBoundingClientRect().toJSON());
    assert.ok(r.left >= 0 && r.right <= 390, 'inside a narrow window');
    await page.screenshot({path: path.join(root, 'project-tools-light-390.png'), animations: 'disabled'});
    assert.deepEqual(errors, []);
    console.log('PASS Project Tools grouped: 6 groups + Edit/Delete, fits at 1280x720, keyboard order, action works, one column when narrow');
  } finally { await browser.close(); }
}
run().then(() => console.log('PASS project tools menu'), x => { console.error(x); process.exit(1); });
