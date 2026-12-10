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
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(root || '') && dest && ['before', 'after'].includes(phase) &&
  process.env.QP_DISPOSABLE === '1', 'An isolated loopback server, phase and evidence directory are required');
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
async function capture(page, slug, theme) {
  const filename = path.join(dest, phase + '-' + slug + '-' + theme + '.png');
  const width = await page.evaluate(() => document.documentElement.scrollWidth);
  assert(width <= 1280, slug + ' overflows the viewport');
  await page.screenshot({path:filename, animations:'disabled'});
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
  try {
    for (const theme of ['light','dark']) {
      const page = await browser.newPage({viewport:{width:1280,height:800},deviceScaleFactor:1,colorScheme:theme,reducedMotion:'reduce'});
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      page.setDefaultTimeout(10000);
      const shot = slug => capture(page, slug, theme);
      const register = async () => {
        await page.goto(root + '/?view=ledger&id=' + encodeURIComponent(project.id));
        await page.locator('#tbody tr[data-id]').first().waitFor();
      };
      const openTool = async (action, ready) => {
        await page.locator('[data-action="ledger-menu"]').click();
        await page.locator('[data-m="' + action + '"]').click();
        await page.locator(ready).waitFor();
      };
      const close = async title => page.locator('[aria-labelledby="' + title + '"] [data-close]').last().click();

      await page.goto(root, {waitUntil:'domcontentloaded'});
      await page.locator('.hero').waitFor({timeout:15000});
      await shot('dashboard');

      await register();
      await shot('register');

      // Both baseline and candidate have this read-only inspector and the same entry IDs.
      const row = page.locator('tr[data-id="' + first.id + '"]');
      await row.locator('[data-preview]').click();
      await page.locator('#entryPreviewTitle').waitFor();
      await shot('entry-preview');
      await page.locator('[aria-labelledby="entryPreviewTitle"] [data-close]').first().click();

      await page.locator('[data-action="add"]').first().click();
      await page.locator('#exForm').waitFor();
      await shot('add-expense');
      await page.locator('#exForm [data-close]').last().click();

      await openTool('budget', '#projectBudgetSummary');
      await shot('budget');
      await close('budgetTitle');

      await openTool('contractors', '#contractorTitle');
      await shot('contractors');
      await close('contractorTitle');

      await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-schedule"]').click();
      await page.locator('#scheduleTitle').waitFor();
      await shot('schedule');
      await close('scheduleTitle');

      await openTool('project-file', '#pfTitle');
      await shot('project-file');
      await close('pfTitle');

      if (phase === 'after') {
        await page.goto(root + '/?view=attention');
        await page.locator('[data-attention-ledger="' + project.id + '"]').click();
        await page.locator('#attentionTitle').waitFor();
        await shot('needs-attention');
        await close('attentionTitle');
      } else {
        await openTool('attention', '#attentionTitle');
        await shot('needs-attention');
        await close('attentionTitle');
      }

      await page.goto(root + '/?view=report&id=' + encodeURIComponent(project.id));
      await page.locator('#rpPdf').waitFor();
      await shot('reports');

      await page.goto(root + '/?view=settings', {waitUntil:'domcontentloaded'});
      await page.locator('#secBody').waitFor({timeout:15000});
      if (phase === 'after') {
        const contrast = await page.locator('.qp-settings-section-heading').evaluate(element => {
          const luminance = color => {
            const components = color.match(/\d+([.]\d+)?/g).slice(0, 3).map(c => Number(c) / 255);
            const linear = c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
            return components.map(linear).reduce((sum, c, index) => sum + c * [0.2126, 0.7152, 0.0722][index], 0);
          };
          const style = getComputedStyle(element);
          const values = [luminance(style.color), luminance(style.backgroundColor)].sort((a,b) => b-a);
          return { ratio:(values[0] + .05) / (values[1] + .05), scheme:style.colorScheme };
        });
        assert.equal(contrast.scheme, theme);
        assert.ok(contrast.ratio >= 4.5, 'Settings card text contrast in system ' + theme + ': ' + contrast.ratio);
      }
      await shot('settings');
      assert.deepEqual(errors, [], 'Unexpected UI JS errors');
      await page.close();
    }
    console.log('PASS: real-app screenshot capture (' + phase + ')');
  } finally {
    await browser.close();
  }
}
main().catch(e => {console.error(e.stack || String(e));process.exitCode=1;});
