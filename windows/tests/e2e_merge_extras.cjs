'use strict';
// Backup Merge brings back money received and the project estimate (2026-11-26 audit: Merge silently left out stock,
// payroll, money received, project estimates and customer estimates). Real restore screen, disposable data.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
async function api(route, body) {
  const r = await fetch(base + '/api/' + route, {method: body === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  assert.ok(r.ok, route + ' HTTP ' + r.status + (r.ok ? '' : ' ' + await r.text()));
  return r.json();
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const lid = (await api('ledgers', {name: 'Merge Plot', type: 'plot', opening: 0})).id;
  await api('expenses', {ledger_id: lid, date: '2026-11-01', description: 'Cement 10 bags', amount: 12500});
  await api('funds?ledger=' + lid, {op: 'add', item: {date: '2026-11-01', amount: 200000, source: 'Brother', note: ''}});
  await api('project-estimate?ledger=' + lid, {amount: 9000000});
  const saved = await api('backup/save', {folder: path.join(root, 'backups')});
  const fund = (await api('funds?ledger=' + lid)).items[0];
  await api('funds?ledger=' + lid, {op: 'remove', item: {id: fund.id}});
  await api('project-estimate?ledger=' + lid, {amount: 0});
  assert.equal((await api('funds?ledger=' + lid)).items.length, 0);

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1280, height: 900}})).newPage();
    page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base);
    await page.evaluate(p => window.KB.startRestore({path: p}), saved.path);
    const box = page.locator('#rsExtras');
    await box.waitFor();
    assert.ok(await box.isChecked(), 'ticked by default: Merge only adds');
    const label = await page.locator('label', {has: box}).innerText();
    assert.match(label, /Add 1 money-received row, 1 project estimate from the backup/);
    assert.match(label, /only adds; nothing here is changed/);
    assert.match(await page.locator('body').innerText(), /All entries are already here\./);
    assert.doesNotMatch(await page.locator('body').innerText(), /Everything in this backup is already here/, 'extra data still to add is not called "already here"');
    await page.screenshot({path: path.join(root, 'merge-extras-option.png'), animations: 'disabled'});
    await page.click('#rsGo');
    await page.getByRole('heading', {name: 'Merge complete'}).waitFor();
    const f = await api('funds?ledger=' + lid);
    assert.deepEqual(f.items.map(x => [x.source, x.amount]), [['Brother', 200000]]);
    assert.equal((await api('project-picture?ledger=' + lid)).estimate, 9000000);
    assert.deepEqual(errors, []);
    console.log('PASS merge extras: restore screen offers the option, money received and project estimate come back');
  } finally { await browser.close(); }
}
run().catch(e => { console.error(e); process.exit(1); });
