'use strict';
// Visual evidence only: launches the real served app against an isolated synthetic database.
// Usage: QP_URL=http://127.0.0.1:18765 QP_PHASE=before QP_IMAGES=... QP_PLAYWRIGHT=... node this-file.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.QP_PLAYWRIGHT);
const root = process.env.QP_URL;
const phase = process.env.QP_PHASE;
const dest = process.env.QP_IMAGES;
assert(root && dest && ['before', 'after'].includes(phase), 'QP_URL, QP_PHASE and QP_IMAGES are required');
fs.mkdirSync(dest, {recursive:true});

async function api(endpoint, data) {
  const result = await fetch(root + '/api/' + endpoint, {
    method: data ? 'POST' : 'GET',
    headers: {'Content-Type':'application/json', 'X-KB':'1'},
    body: data ? JSON.stringify(data) : undefined,
  });
  const payload = await result.json();
  assert(result.ok, endpoint + ': ' + JSON.stringify(payload));
  return payload;
}
async function capture(page, slug) {
  const filename = path.join(dest, phase + '-' + slug + '-1280.png');
  await page.screenshot({path:filename, fullPage:true, animations:'disabled'});
  console.log('CAPTURED ' + filename);
}
async function main(){
  const project = await api('ledgers', {name:'Sample Construction Project',type:'plot',opening:10000});
  await api('ledgers', {name:'General Household Expenses',type:'general',opening:0});
  const expenses = [
    ['2026-11-10','Bricks delivery',161000,'Materials','V-041'],
    ['2026-11-12','Cement delivery',92500,'Materials','V-042'],
    ['2026-11-14','Foundation labour',67000,'Labour','V-043'],
  ];
  let first = null;
  for (const [date,description,amount,category,voucher] of expenses) {
    const entry = await api('expenses', {ledger_id:project.id,date,description,amount,category,voucher,qty:1,direction:'expense'});
    first ||= entry;
  }
  const browser = await chromium.launch(process.env.QP_BROWSER_CHANNEL === 'chromium' ? {headless:true} : {channel:'msedge',headless:true});
  const page = await browser.newPage({viewport:{width:1280,height:800},deviceScaleFactor:1,colorScheme:'light'});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  try {
    await page.goto(root, {waitUntil:'domcontentloaded'});
    await page.locator('.hero').waitFor({timeout:15000});
    await capture(page, 'dashboard');

    await page.goto(root + '/?view=ledger&id=' + encodeURIComponent(project.id), {waitUntil:'domcontentloaded'});
    await page.locator('#q').waitFor({timeout:15000});
    await page.locator('#tbody tr[data-id]').first().waitFor({timeout:15000});
    await capture(page, 'register');

    // Both baseline and candidate have this read-only inspector and the same entry IDs.
    const row = page.locator('tr[data-id="' + first.id + '"]');
    await row.locator('[data-preview]').click();
    await page.locator('#entryPreviewTitle').waitFor();
    await capture(page, 'entry-preview');
    await page.locator('[aria-labelledby="entryPreviewTitle"] [data-close]').first().click();

    await page.locator('[data-action="add"]').first().click();
    await page.locator('#exForm').waitFor();
    await capture(page, 'add-expense');
    await page.locator('#exForm [data-close]').first().click();

    await page.goto(root + '/?view=settings', {waitUntil:'domcontentloaded'});
    await page.locator('#secBody').waitFor({timeout:15000});
    await capture(page, 'settings');

    if (phase === 'after') {
      await page.goto(root + '/?view=attention', {waitUntil:'domcontentloaded'});
      await page.locator('.qp-attention-page').waitFor({timeout:15000});
      await capture(page, 'needs-attention');
    }
    assert.deepEqual(errors, [], 'Unexpected UI JS errors');
    console.log('PASS: real-app screenshot capture (' + phase + ')');
  } finally {
    await browser.close();
  }
}
main().catch(e => {console.error(e.stack || String(e));process.exitCode=1;});
