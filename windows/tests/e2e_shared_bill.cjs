'use strict';
// Shared Bill / Receipt for a multi-line voucher (2.7.7 metadata-only feature).
// One original attachment, exact member expense ids, no group-total posting.
// Disposable loopback server + browser profile only. Fresh empty DB per run.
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
const receiptPath = path.resolve(process.env.QP_RECEIPT);
const receipt = fs.readFileSync(receiptPath);
const receiptName = path.basename(receiptPath);
const receiptSha = crypto.createHash('sha256').update(receipt).digest('hex');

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

async function noOverflow(page, label) {
  const overflow = await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() =>
    resolve(document.documentElement.scrollWidth - document.documentElement.clientWidth)))));
  assert.ok(overflow <= 2, 'no horizontal overflow: ' + label + ' got ' + overflow);
}

async function shot(page, name, colorScheme) {
  await page.emulateMedia({colorScheme});
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.screenshot({path: path.join(root, name), animations: 'disabled'});
}

const lines = [
  ['Cement 50 bags', 'Material', '67500'],
  ['Labour week 1', 'Labour', '25000'],
  ['Sand 3 trucks', 'Material', '12500']
];

async function openVoucher(page, ledger) {
  await page.waitForFunction(() => window.KB && window.KB.openVoucher);
  await page.evaluate(lid => window.KB.openVoucher({ledgerId: lid}), ledger);
  await page.locator('#vcForm').waitFor();
  await page.locator('#vcSharedSection .group-label').waitFor();
  await page.locator('#vcNo').fill('BILL-7');
  for (let i = 0; i < lines.length; i++) {
    const row = page.locator('#vcLines .line[data-l]').nth(i);
    await row.locator('.l-desc').fill(lines[i][0]);
    await row.locator('.l-cat').fill(lines[i][1]);
    await row.locator('.l-amt').fill(lines[i][2]);
  }
  await page.waitForFunction(() => document.querySelector('#vcTotal')?.textContent.includes('105,000'));
}

async function closeSharedSheet(page) {
  await page.locator('.shared-bill-sheet [data-close]').first().click();
  await page.locator('.shared-bill-sheet').waitFor({state: 'detached'});
}

async function assertSharedSheet(page, label) {
  const sheet = page.locator('.shared-bill-sheet');
  await sheet.waitFor();
  const text = (await sheet.innerText()).replace(/\s+/g, ' ');
  assert.match(text, /Shared Bill \/ Receipt/, label);
  assert.match(text, /Purchase group total/i, label);
  assert.match(text, /105,000/, label + ' group total');
  assert.match(text, /No second expense was posted/i, label);
  assert.match(text, /stored once/i, label);
  assert.match(text, new RegExp(receiptName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i'), label + ' original bill name');
  for (const [description] of lines) {
    assert.ok(text.includes(description), label + ' must list ' + description);
  }
  return text;
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers', {name: 'Synthetic Home', type: 'general', opening: 0})).id;
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const context = await browser.newContext({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce', colorScheme: 'light'});
    const page = await context.newPage();
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base + '/');

    // ---------- Attempt 1: validation, local preview before save, then Cancel.
    await openVoucher(page, ledger);
    await page.locator('#vcSharedAtt [data-pick="files"]').setInputFiles({
      name: 'notes.txt', mimeType: 'text/plain', buffer: Buffer.from('not a bill')
    });
    await page.locator('#toasts').getByText(/Only JPG, PNG, WEBP photos and PDF files/i).waitFor();
    assert.equal((await api('ledger/' + ledger)).items.length, 0, 'invalid file must not post anything');

    await page.locator('#vcSharedAtt [data-pick="files"]').setInputFiles({name: receiptName, mimeType: 'image/png', buffer: receipt});
    await page.locator('#vcSharedAtt .att-tile.pending [data-view]').click();
    await page.locator('.viewer .vw-name').getByText(receiptName).waitFor();
    await page.locator('.viewer').getByText(/not uploaded yet/i).waitFor();
    await shot(page, 'voucher-bill-preview-light-1280.png', 'light');
    await page.locator('.viewer [data-x]').click();

    await noOverflow(page, 'voucher 1280');
    await shot(page, 'voucher-form-light-1280.png', 'light');
    await shot(page, 'voucher-form-dark-1280.png', 'dark');
    await page.emulateMedia({colorScheme: 'light'});
    await page.setViewportSize({width: 480, height: 900});
    await page.evaluate(() => Promise.all(document.getAnimations().filter(a => a.effect && a.effect.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => {})))); // let narrow-layout sheet animations settle
    await noOverflow(page, 'voucher 480');
    await shot(page, 'voucher-form-light-480.png', 'light');
    await shot(page, 'voucher-form-dark-480.png', 'dark');
    await page.emulateMedia({colorScheme: 'light'});
    await page.setViewportSize({width: 1280, height: 720});

    await page.locator('#vcForm').getByRole('button', {name: 'Cancel'}).click();
    await page.locator('#vcForm').waitFor({state: 'detached'});
    assert.equal((await api('ledger/' + ledger)).items.length, 0, 'Cancel before Save posts no expense rows');
    const histAfterCancel = await api('history');
    assert.ok(!(histAfterCancel.items || []).some(h => h.entity === 'purchase_group'), 'Cancel records no purchase group');

    // ---------- Attempt 2: save with a bad bill -> entries saved, bill pending, safe retry.
    await openVoucher(page, ledger);
    await page.locator('#vcSharedAtt [data-pick="files"]').setInputFiles({
      name: 'broken.jpg', mimeType: 'image/jpeg', buffer: Buffer.from('not really a jpeg')
    });
    await page.locator('#vcSave').click();
    await page.locator('#toasts').getByText(/Voucher saved · shared bill not attached yet/i).waitFor();

    const savedLedger = await api('ledger/' + ledger);
    assert.equal(savedLedger.items.length, 3, 'partial upload still posts exactly three item rows');
    assert.equal(savedLedger.expenses, 105000, 'no group-total posting');
    const ids = savedLedger.items.map(x => x.id).sort();
    assert.equal(new Set(ids).size, 3);
    const groupInfo = await api('expense/' + ids[0] + '/purchase-group');
    const gid = groupInfo.group.id;
    assert.match(gid, /^[0-9a-f]{32}$/);
    for (const eid of ids) {
      const one = await api('expense/' + eid + '/purchase-group');
      assert.equal(one.group.id, gid, 'every item resolves to the same stable group');
      assert.equal(one.group.item_count, 3);
      assert.equal(one.group.total, 105000);
      assert.equal(one.group.bill, null, 'no bill until the retry succeeds');
    }
    assert.equal((await api('purchase-group/' + gid)).expense_ids.slice().sort().join(','), ids.join(','), 'exact membership, never inferred from V#');

    // Replace only the pending file. The same voucher/entries are kept.
    await page.locator('#vcSharedAtt .att-tile.pending [data-drop]').click();
    await page.locator('#vcSharedAtt [data-pick="files"]').setInputFiles({name: receiptName, mimeType: 'image/png', buffer: receipt});
    await page.locator('#toasts').getByRole('button', {name: 'Retry bill'}).last().click();
    await page.locator('#toasts').getByText(/Shared bill attached to all items/i).waitFor();
    await page.locator('#vcForm').waitFor({state: 'detached'});

    const group = await api('purchase-group/' + gid);
    assert.equal(group.item_count, 3);
    assert.equal(group.total, 105000);
    assert.equal(group.expense_ids.slice().sort().join(','), ids.join(','));
    assert.equal(group.bill.name, receiptName);
    assert.equal(group.bill.sha256, receiptSha, 'the original file is stored once with its exact bytes');
    const served = Buffer.from(await (await fetch(base + '/api/attachment/' + group.bill.id)).arrayBuffer());
    assert.equal(crypto.createHash('sha256').update(served).digest('hex'), receiptSha);
    assert.deepEqual((await api('ledger/' + ledger)).items.map(x => x.shared_group && x.shared_group.id), [gid, gid, gid]);
    assert.deepEqual((await api('ledger/' + ledger)).items.map(x => x.att), [1, 1, 1]);
    assert.equal((await api('ledger/' + ledger)).expenses, 105000);

    // ---------- Every item reaches the same bill, all items and the group total.
    for (const eid of ids) {
      await page.goto(base + '/?view=ledger&id=' + encodeURIComponent(ledger));
      await page.locator('[data-att="' + eid + '"]').first().click();
      await assertSharedSheet(page, 'clip of ' + eid);
      await closeSharedSheet(page);
    }
    await page.goto(base + '/?view=ledger&id=' + encodeURIComponent(ledger));
    await page.locator('[data-preview="' + ids[0] + '"]').first().click();
    await page.locator('#entryPreviewShared').waitFor();
    await page.locator('.qp-entry-preview').getByText(/no second expense posted/i).waitFor();
    await shot(page, 'entry-preview-shared-light-1280.png', 'light');
    await page.locator('#entryPreviewShared').click();
    await assertSharedSheet(page, 'entry preview button');
    await noOverflow(page, 'shared sheet 1280');
    await shot(page, 'shared-bill-light-1280.png', 'light');
    await shot(page, 'shared-bill-dark-1280.png', 'dark');
    await page.emulateMedia({colorScheme: 'light'});

    await page.setViewportSize({width: 480, height: 900});
    await page.evaluate(() => Promise.all(document.getAnimations().filter(a => a.effect && a.effect.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => {})))); // let narrow-layout sheet animations settle
    await noOverflow(page, 'shared sheet 480');
    await shot(page, 'shared-bill-light-480.png', 'light');
    await shot(page, 'shared-bill-dark-480.png', 'dark');
    await page.emulateMedia({colorScheme: 'light'});

    // Ledger evidence: one shared bill badge on each related item, still one total.
    await closeSharedSheet(page);
    await page.setViewportSize({width: 1280, height: 720});
    await page.goto(base + '/?view=ledger&id=' + encodeURIComponent(ledger));
    await page.locator('.att-clip[data-att]').first().waitFor();
    await noOverflow(page, 'ledger after shared bill');
    await shot(page, 'ledger-shared-bill-light-1280.png', 'light');

    // Ordinary single entry stays unaffected.
    const solo = (await api('expenses', {ledger_id: ledger, date: '2026-11-15', description: 'Notebook', amount: 350, voucher: 'SOLO-1'})).id;
    assert.equal((await api('expense/' + solo + '/purchase-group')).group, null, 'single expense is not silently grouped');
    assert.deepEqual((await api('ledger/' + ledger)).items.map(x => x.shared_group && x.shared_group.id).filter(Boolean), [gid, gid, gid]);

    const saved = await api('backup/save', {folder:path.join(root,'backups')});
    await page.evaluate(backup=>window.KB.startRestore({path:backup}),saved.path);
    const mergeOptions = page.locator('#rsMergeOpts');
    await mergeOptions.getByText('Already here: 1 shared bill group.',{exact:true}).waitFor();
    assert.equal(await mergeOptions.getByText(/Different or unmatched/).count(),0);
    assert.equal(await mergeOptions.locator('#rsPurchaseGroups').count(),0);
    assert.deepEqual(await api('purchase-group/' + gid),group);
    console.log('PASS Merge preview classifies an identical Shared Bill as already here, not a conflict.');

    assert.deepEqual(errors, [], 'page errors: ' + errors.join('; '));
    await context.close();
  } finally {
    await browser.close();
  }
  console.log('PASS shared bill: validation, preview before save, cancel posts nothing, partial upload retry, one original bill on 3 items, group items + total, 1280/480 light+dark');
}

run().catch(err => { console.error(err); process.exit(1); });
