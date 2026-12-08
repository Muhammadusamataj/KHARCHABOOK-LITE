'use strict';
// Hisaab Saathi fixes what is already saved, in the real screen, on disposable data with no cloud key:
// "meri entries check karo" -> the list with ready fixes -> Theek karo -> preview -> save; and a contract in words.
const assert = require('node:assert/strict');
const path = require('node:path');
const crypto = require('node:crypto');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
assert.equal(process.env.QP_DISPOSABLE, '1');
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);

async function api(p, payload) {
  const response = await fetch(base + '/api/' + p, {
    method: payload ? 'POST' : 'GET', headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: payload ? JSON.stringify(payload) : undefined
  });
  assert.ok(response.ok, await response.clone().text());
  return response.json();
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const {id} = await api('ledgers', {type: 'plot', name: 'Disposable Fix Plot'});
  const add = async (description, amount, date, extra) =>
    (await api('expenses', {ledger_id: id, description, amount, date, ...extra})).id;
  const stock = body => api('construction-stock?ledger=' + id, {operation: crypto.randomUUID().replaceAll('-', ''), ...body});
  const wire = await add('Binding Wire', 3800, '2026-11-25', {qty: 10, unit: 'KG', category: 'Steel wire', voucher: 'v10'});
  await stock({kind: 'direct', expense_id: wire, item: 'Steel', unit: 'kg', quantity: '10', stage: 'Foundation', substage: 'Raft', date: '2026-11-25'});
  await add('Compaction Test', 15000, '2026-11-03', {category: 'Professional Fees', voucher: 'V2'});
  const baber = await add('Excavation Baber 1st payment', 200000, '2026-09-27', {category: 'Excavation', voucher: 'v2'});
  const rows = [{kind: 'service', expense_id: baber, stage: 'Foundation', substage: 'Excavation'}];
  const linked = await api('construction-stock/preview?ledger=' + id, {kind: 'link_stage_batch', rows, date: '2026-11-30'});
  await stock({kind: 'link_stage_batch', rows, date: '2026-11-30', confirmed_batch: linked.confirmation});

  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    for (const viewport of [{width: 390, height: 844}, {width: 1366, height: 860}]) {   // phone first: the desktop run saves
      const page = await browser.newPage({viewport});
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(base + '/?view=ledger&id=' + id);
      await page.locator('[data-action="saathi"]:visible').first().click();
      const d = page.getByRole('dialog', {name: 'Books Assistant'});
      await d.waitFor();
      await d.locator('textarea').fill('meri entries check karo');
      await d.locator('textarea').press('Enter');
      await d.getByText('Maine entries dekhi:', {exact: false}).waitFor();
      const gap = d.locator('.saathi-gaps li', {hasText: 'shayad Binding Wire hona chahiye'});
      await gap.waitFor();
      await d.locator('.saathi-gaps li', {hasText: 'kisi theke ki qist'}).waitFor();
      const wide = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
      assert.equal(wide, false, `no sideways scroll at ${viewport.width}px`);
      await page.waitForTimeout(500);
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, `saathi-check-${viewport.width}.png`)});
      if (viewport.width < 800) {   // the phone-width layout shows the check; the full flow runs once
        assert.deepEqual(errors, []);
        await page.close();
        continue;
      }
      await gap.getByRole('button', {name: 'Theek karo'}).click();
      await d.locator('.saathi-row.ok', {hasText: 'Steel → Binding Wire'}).waitFor();
      await d.getByText('Raft par yeh line ab Binding Wire ke naam se darj hogi.', {exact: false}).waitFor();

      await d.locator('textarea').fill('Baber ka theka excavation aur backfilling 5 lakh ka hai');
      await d.locator('textarea').press('Enter');
      await d.getByText('Diye: Rs 200,000. Baaki: Rs 300,000.').waitFor();
      const save = d.locator('[data-save]');
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, 'saathi-fixes-draft.png')});
      assert.match(await save.textContent(), /\(2 tabdeeli\)/);
      await save.click();
      await page.getByText('Save ho gaya (2 tabdeeli).').waitFor();

      const state = await api('construction-stock?ledger=' + id);
      assert.deepEqual(state.work.filter(w => w.expense_id === wire).map(w => w.item), ['Binding Wire']);
      const deals = (await api('plot-commitments?ledger=' + id)).items;
      assert.deepEqual(deals.map(x => [x.vendor, x.agreed, x.paid, x.outstanding]), [['Baber', 500000, 200000, 300000]]);
      await d.locator('.saathi-gaps li', {hasText: 'shayad Binding Wire'}).waitFor({state: 'detached'});
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally {
    await browser.close();
  }
  console.log('PASS e2e_saathi_fixes');
}

run().catch(error => { console.error(error); process.exit(1); });
