'use strict';
// Bill-less Shared Bill (2.7.9 regression): group saved entries with "No receipt yet",
// then the clip must still show, the viewer must open, and a new receipt must be
// uploadable from that viewer. Disposable loopback server + fresh Edge profile only.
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
  const ledger = (await api('ledgers', {name: 'Bill-less Shared Bill', type: 'general', opening: 0})).id;
  const ids = [];
  for (const [desc, amount] of [['Cement', 4000], ['Sand', 2500], ['Labour', 1500]]) {
    ids.push((await api('expenses', {ledger_id: ledger, date: '2026-11-20', description: desc,
      amount, voucher: 'B-' + ids.length, category: 'Material'})).id);
  }
  const before = await api('ledger/' + ledger);
  assert.equal(before.expenses, 8000);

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

    // Owner groups three saved entries, keeping the default "No receipt yet".
    await page.locator('#tbody tr[data-id="' + ids[0] + '"] td[data-sel="amt"]').click();
    for (let i = 1; i < ids.length; i++) {
      await page.locator('#tbody tr[data-id="' + ids[i] + '"] td[data-sel="amt"]').click({modifiers: ['Control']});
    }
    await page.locator('#selbar [data-act="group-bill"]').click();
    const sheet = page.locator('.group-bill-sheet');
    await sheet.waitFor();
    assert.match((await sheet.innerText()).replace(/\s+/g, ' '), /No receipt yet/);
    await sheet.locator('#grpCreate').click();

    // The viewer must open immediately even with no bill attached.
    const viewer = page.locator('.shared-bill-sheet');
    await viewer.waitFor();
    const vt = (await viewer.innerText()).replace(/\s+/g, ' ');
    assert.match(vt, /Shared Bill \/ Receipt/);
    assert.match(vt, /No original bill is attached yet/i);
    assert.match(vt, /or upload a new one for this shared bill/i);
    assert.match(vt, /8,000/, 'exact group total');
    await noOverflow(page, 'bill-less viewer');
    await shot(page, 'noreceipt-viewer-light-1280.png', 'light');
    await shot(page, 'noreceipt-viewer-dark-1280.png', 'dark');

    const gid = (await api('expense/' + ids[0] + '/purchase-group')).group.id;
    // After a fresh load the clip must still be visible on every member item.
    await page.reload();
    await page.waitForFunction(() => window.KB && window.KB.selectedIds);
    await page.locator('#tbody tr[data-id]').first().waitFor();
    assert.equal(await page.locator('#tbody .att-clip[data-att]').count(), ids.length, 'clip on every grouped row');
    await page.locator('#tbody .att-clip[data-att="' + ids[0] + '"]').click();
    await page.locator('.shared-bill-sheet').waitFor();

    // Upload a brand-new receipt directly into the shared bill from its viewer.
    await page.locator('.shared-bill-sheet [data-pick="files"]').setInputFiles(path.resolve(process.env.QP_RECEIPT));
    await page.locator('.shared-bill-sheet .sb-thumb').waitFor({timeout: 20000});
    const g = await api('purchase-group/' + gid);
    assert.equal(g.bill.sha256, receiptSha, 'exact receipt bytes, stored once');
    assert.equal(g.bill.name, receiptName);
    assert.equal(g.total, 8000);
    const after = await api('ledger/' + ledger);
    assert.equal(after.items.length, 3, 'no duplicate expense row');
    assert.equal(after.expenses, 8000, 'no double-count');
    assert.deepEqual(after.items.map(x => x.att), [1, 1, 1], 'one shared bill, not one per item');
    assert.deepEqual(after.items.map(x => x.id), ids, 'original ids and order unchanged');

    assert.deepEqual(errors, [], 'no browser errors');
    console.log('PASS bill-less shared bill: clip + viewer reachable + new receipt uploaded (light/dark)');
  } finally {
    await browser.close();
  }
}
run().then(() => process.exit(0)).catch(e => { console.error('FAIL:', e.stack || e); process.exit(1); });
