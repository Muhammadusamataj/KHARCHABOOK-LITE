'use strict';
// Retrospective Shared Bill: select saved entries, group under one receipt, ungroup safely.
// Disposable loopback server + fresh Edge profile only; no live data or installed app.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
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
async function uploadExpense(eid, name, bytes) {
  const r = await fetch(base + '/api/expense/' + encodeURIComponent(eid) + '/attachments', {
    method: 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'image/png', 'X-Filename': name},
    body: bytes
  });
  const t = await r.text(); let d; try { d = JSON.parse(t); } catch { d = t; }
  if (!r.ok) throw new Error('upload HTTP ' + r.status + ' ' + t);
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
  const ledger = (await api('ledgers', {name: 'Synthetic Retro Home', type: 'general', opening: 0})).id;
  const ids = [];
  for (const [desc, amount] of [['Cement 50 bags', 9500], ['Sand 3 trucks', 7250], ['Labour', 5500]]) {
    ids.push((await api('expenses', {ledger_id: ledger, date: '2026-11-10', description: desc,
      amount, voucher: 'OLD-' + ids.length, category: 'Material', qty: ids.length + 1})).id);
  }
  const firstAtt = await uploadExpense(ids[0], receiptName, receipt);
  const before = await api('ledger/' + ledger);
  assert.equal(before.items.length, 3);
  assert.equal(before.expenses, 22250);

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const context = await browser.newContext({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce', colorScheme: 'light'});
    const page = await context.newPage();
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    page.on('dialog', d => d.accept());
    await page.goto(base + '/?view=ledger&id=' + ledger);
    await page.waitForFunction(() => window.KB && window.KB.selectedIds);
    await page.locator('#tbody tr[data-id]').first().waitFor();

    // Owner selects the three saved entries with the mouse (same bar used for Delete/Copy).
    await page.locator('#tbody tr[data-id="' + ids[0] + '"] td[data-sel="amt"]').click();
    for (let i = 1; i < ids.length; i++) {
      await page.locator('#tbody tr[data-id="' + ids[i] + '"] td[data-sel="amt"]').click({modifiers: ['Control']});
    }
    const selBtn = page.locator('#selbar [data-act="group-bill"]');
    await selBtn.waitFor();
    assert.equal(await page.locator('#selbar').getByText(/3 selected/).count(), 1);
    await noOverflow(page, 'selection bar');
    await shot(page, 'retro-selected-light-1280.png', 'light');
    await shot(page, 'retro-selected-dark-1280.png', 'dark');

    // Grouping sheet: lists the saved items and the one receipt saved on an item.
    await selBtn.click();
    const sheet = page.locator('.group-bill-sheet');
    await sheet.waitFor();
    const sheetText = (await sheet.innerText()).replace(/\s+/g, ' ');
    assert.match(sheetText, /Group Under One Bill/);
    assert.match(sheetText, /3 saved items/);
    for (const [desc] of [['Cement 50 bags'], ['Sand 3 trucks'], ['Labour']]) assert.ok(sheetText.includes(desc), 'lists ' + desc);
    assert.match(sheetText, /No expense, payment or journal is created/i);
    assert.equal(await sheet.locator('input[name="grpBill"]').count(), 2, 'one saved receipt plus "no receipt yet"');
    await sheet.locator('#grpName').fill('One supplier bill');
    await sheet.locator('input[name="grpBill"][value="' + firstAtt.id + '"]').check();
    await noOverflow(page, 'group sheet');
    await shot(page, 'retro-group-sheet-light-1280.png', 'light');
    await shot(page, 'retro-group-sheet-dark-1280.png', 'dark');

    await sheet.locator('#grpCreate').click();
    await page.locator('#toasts').getByText(/Saved items grouped under one bill/i).waitFor();
    const viewer = page.locator('.shared-bill-sheet');
    await viewer.waitFor();
    const vt = (await viewer.innerText()).replace(/\s+/g, ' ');
    assert.match(vt, /Shared Bill \/ Receipt/);
    assert.match(vt, /22,250/, 'exact group total');
    assert.match(vt, /One supplier bill/);
    assert.match(vt, new RegExp(receiptName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i'));
    assert.match(vt, /No second expense was posted/i);
    for (const [desc] of [['Cement 50 bags'], ['Sand 3 trucks'], ['Labour']]) assert.ok(vt.includes(desc));
    assert.equal(await viewer.locator('[data-open-item]').count(), 3, 'every linked item opens from the group');
    await noOverflow(page, 'shared bill viewer');
    await shot(page, 'retro-shared-bill-light-1280.png', 'light');
    await shot(page, 'retro-shared-bill-dark-1280.png', 'dark');

    const grouped = await api('ledger/' + ledger);
    assert.equal(grouped.items.length, 3, 'no duplicate expense row');
    assert.equal(grouped.expenses, 22250, 'no double-count in the register');
    const refs = await Promise.all(ids.map(id => api('expense/' + id + '/purchase-group')));
    const gid = refs[0].group.id;
    for (const r of refs) assert.equal(r.group.id, gid, 'every item links to the same bill');
    const g = await api('purchase-group/' + gid);
    assert.equal(g.item_count, 3);
    assert.equal(g.total, 22250);
    assert.equal(g.expense_ids.slice().sort().join(','), ids.slice().sort().join(','));
    assert.equal(g.bill.sha256, receiptSha, 'the one original receipt keeps its exact bytes');
    assert.equal(g.bill.name, receiptName);
    assert.deepEqual(grouped.items.map(x => x.shared_group && x.shared_group.id), [gid, gid, gid]);

    // Safe ungroup: entries and the original receipt survive, links are removed.
    await viewer.locator('#sbUngroup').click();
    await viewer.waitFor({state: 'detached'});
    await page.locator('#toasts').getByText(/Items ungrouped/i).waitFor();
    const after = await api('ledger/' + ledger);
    assert.equal(after.items.length, 3);
    assert.equal(after.expenses, 22250);
    for (const id of ids) assert.equal((await api('expense/' + id + '/purchase-group')).group, null);
    const kept = await api('expense/' + ids[0] + '/attachments');
    assert.ok(kept.items.some(a => a.sha256 === receiptSha), 'the one receipt is kept on its original item');
    const served = Buffer.from(await (await fetch(base + '/api/attachment/' + firstAtt.id)).arrayBuffer());
    assert.equal(crypto.createHash('sha256').update(served).digest('hex'), receiptSha);
    assert.deepEqual(after.items.map(x => x.id), ids, 'original ids and order unchanged');

    assert.deepEqual(errors, [], 'no browser errors');
    console.log('PASS retrospective shared bill: select saved entries, one reused receipt, no double count, safe ungroup (light/dark)');
  } finally {
    await browser.close();
  }
}
run().then(() => process.exit(0)).catch(e => { console.error('FAIL:', e.stack || e); process.exit(1); });
