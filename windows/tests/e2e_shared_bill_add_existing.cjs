'use strict';
// Add a forgotten saved entry to an existing Shared Bill through the owner-approved UI.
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
  const ledger = (await api('ledgers', {name: 'Synthetic Add Existing Home', type: 'general', opening: 0})).id;
  const ids = [];
  for (const [desc, amount] of [['Cement 50 bags', 9500], ['Sand 3 trucks', 7250], ['Labour', 5500]]) {
    ids.push((await api('expenses', {ledger_id: ledger, date: '2026-11-10', description: desc,
      amount, voucher: 'OLD-' + ids.length, category: 'Material', qty: ids.length + 1})).id);
  }
  const firstAtt = await uploadExpense(ids[0], receiptName, receipt);
  const gid = crypto.randomUUID().replace(/-/g, '');
  await api('purchase-group/from-existing', {id: gid, ledger_id: ledger, expense_ids: ids, voucher: 'One supplier bill'});
  await api('purchase-group/' + gid + '/reuse-bill', {attachment_id: firstAtt.id});
  const fourth = (await api('expenses', {ledger_id: ledger, date: '2026-11-11', description: 'Forgotten bricks',
    amount: 4000, voucher: 'NEW-4', category: 'Material', qty: 4})).id;
  const ownAtt = await uploadExpense(fourth, 'own-receipt.png', receipt);

  const before = await api('ledger/' + ledger);
  const beforeGroup = await api('purchase-group/' + gid);
  assert.equal(before.items.length, 4);
  assert.equal(before.expenses, 26250);
  assert.equal(beforeGroup.item_count, 3);
  assert.equal(beforeGroup.total, 22250);
  assert.equal(beforeGroup.bill.sha256, receiptSha);
  assert.notEqual(beforeGroup.bill.id, firstAtt.id, 'group uses one reused receipt reference');
  assert.notEqual(ownAtt.id, beforeGroup.bill.id, 'new item keeps a separate receipt row');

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

    // Already-grouped entries must not offer the action.
    await page.locator('#tbody tr[data-id="' + ids[0] + '"] td[data-sel="amt"]').click();
    await page.locator('#selbar').getByText(/1 selected/).waitFor();
    assert.equal(await page.locator('#selbar [data-act="add-shared-bill"]').count(), 0,
                 'grouped entry cannot be added to another bill');
    await page.locator('#selbar [data-act="clear"]').click();

    // The forgotten, ungrouped entry gets the action.
    await page.locator('#tbody tr[data-id="' + fourth + '"] td[data-sel="amt"]').click();
    const addBtn = page.locator('#selbar [data-act="add-shared-bill"]');
    await addBtn.waitFor();
    assert.equal(await page.locator('#selbar').getByText(/1 selected/).count(), 1);
    await noOverflow(page, 'selection bar');
    await shot(page, 'add-existing-selected-light-1280.png', 'light');
    await shot(page, 'add-existing-selected-dark-1280.png', 'dark');
    await addBtn.click();

    // Picker: only active bills in this register, with the current 3-item total.
    const picker = page.locator('.add-shared-bill-sheet:has(#asbChoose)');
    await picker.waitFor();
    let text = (await picker.innerText()).replace(/\s+/g, ' ');
    assert.match(text, /Add to Shared Bill/);
    assert.match(text, /One supplier bill/);
    assert.match(text, /3 items/);
    assert.match(text, /22,250/);
    assert.match(text, new RegExp(receiptName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i'));
    assert.equal(await picker.locator('input[name="asbGroup"]').count(), 1);
    await noOverflow(page, 'picker sheet');
    await shot(page, 'add-existing-picker-light-1280.png', 'light');
    await shot(page, 'add-existing-picker-dark-1280.png', 'dark');
    await page.setViewportSize({width: 480, height: 820});
    await noOverflow(page, 'picker sheet 480');
    await shot(page, 'add-existing-picker-light-480.png', 'light');
    await page.setViewportSize({width: 1280, height: 720});
    await picker.locator('#asbChoose').click();

    // Preview: 4 items, updated total, original receipt explicitly unchanged.
    await page.locator('#asbConfirm').waitFor();
    const preview = page.locator('.add-shared-bill-sheet:has(#asbConfirm)');
    await preview.waitFor();
    text = (await preview.innerText()).replace(/\s+/g, ' ');
    assert.match(text, /Confirm Shared Bill Change/);
    assert.match(text, /Updated group total/i);
    assert.match(text, /26,250/);
    assert.match(text, /Forgotten bricks/);
    assert.match(text, /One supplier bill/);
    assert.match(text, new RegExp(receiptName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i'));
    assert.match(text, /unchanged/i);
    assert.equal(await preview.locator('[data-new-item]').count(), 1, 'the new entry is marked in the preview');
    await noOverflow(page, 'preview sheet');
    await shot(page, 'add-existing-preview-light-1280.png', 'light');
    await shot(page, 'add-existing-preview-dark-1280.png', 'dark');
    await page.setViewportSize({width: 480, height: 820});
    await noOverflow(page, 'preview sheet 480');
    await shot(page, 'add-existing-preview-light-480.png', 'light');
    await page.setViewportSize({width: 1280, height: 720});

    await preview.locator('#asbConfirm').click();
    await page.locator('#toasts').getByText(/entry added to the shared bill/i).waitFor();
    const viewer = page.locator('.shared-bill-sheet');
    await viewer.waitFor();
    text = (await viewer.innerText()).replace(/\s+/g, ' ');
    assert.match(text, /26,250/);
    assert.match(text, /4 items/);
    assert.match(text, /One supplier bill/);
    assert.match(text, new RegExp(receiptName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i'));
    assert.equal(await viewer.locator('[data-open-item]').count(), 4);
    await noOverflow(page, 'shared bill viewer');
    await shot(page, 'add-existing-viewer-light-1280.png', 'light');
    await shot(page, 'add-existing-viewer-dark-1280.png', 'dark');

    const after = await api('ledger/' + ledger);
    const g = await api('purchase-group/' + gid);
    assert.equal(after.items.length, 4, 'no duplicate expense row');
    assert.equal(after.expenses, 26250, 'register total unchanged');
    assert.equal(g.item_count, 4);
    assert.equal(g.total, 26250);
    assert.deepEqual(g.expense_ids, [...ids, fourth], 'original order kept, new id appended');
    assert.equal(g.bill.id, beforeGroup.bill.id, 'same original receipt');
    assert.equal(g.bill.sha256, receiptSha);
    assert.equal(g.bill.name, receiptName);
    const own = await api('expense/' + fourth + '/attachments');
    assert.ok(own.items.some(a => a.id === ownAtt.id && a.name === 'own-receipt.png'), 'own receipt not merged');
    const refs = await Promise.all([...ids, fourth].map(id => api('expense/' + id + '/purchase-group')));
    for (const r of refs) assert.equal(r.group.id, gid, 'every entry links to the same bill');

    // Reload and retry: persisted once, never duplicated.
    await page.reload();
    await page.waitForFunction(() => window.KB && window.KB.selectedIds);
    await page.locator('#tbody tr[data-id]').first().waitFor();
    for (const id of [...ids, fourth]) {
      const row = await page.locator('#tbody tr[data-id="' + id + '"] .att-clip').count();
      assert.ok(row > 0, 'shared-bill clip reaches entry ' + id);
    }
    const again = await api('purchase-group/' + gid + '/add-existing',
                            {ledger_id: ledger, expense_ids: [fourth]});
    assert.equal(again.replayed, true, 'retry is a no-op');
    const finalGroup = await api('purchase-group/' + gid);
    assert.equal(finalGroup.item_count, 4);
    assert.equal(new Set(finalGroup.expense_ids).size, 4);
    assert.equal(finalGroup.bill.id, beforeGroup.bill.id);

    assert.deepEqual(errors, [], 'no browser errors');
    console.log('PASS add existing entry to Shared Bill: picker, exact preview, original receipt, no double count, retry safe (light/dark/480)');
  } finally {
    await browser.close();
  }
}
run().then(() => process.exit(0)).catch(e => { console.error('FAIL:', e.stack || e); process.exit(1); });
