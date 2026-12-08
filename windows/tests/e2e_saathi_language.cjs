'use strict';
// Books Assistant speaks the owner's language, in the real screen, on disposable data with no cloud key:
// the button says "Books Assistant"; written English gets English labels, replies and missing list, and a fix saves;
// Roman Urdu brings the Roman Urdu labels back.
const assert = require('node:assert/strict');
const path = require('node:path');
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
  const {id} = await api('ledgers', {type: 'plot', name: 'Disposable Language Plot'});
  const test = (await api('expenses', {ledger_id: id, description: 'Compaction Test', amount: 15000, date: '2026-11-03',
                                       category: 'Professional Fees', voucher: 'V2'})).id;
  await api('expenses', {ledger_id: id, description: 'Store labour etc', amount: 16730, date: '2026-09-27', category: 'Labour'});

  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    for (const viewport of [{width: 390, height: 844}, {width: 1366, height: 860}]) {   // phone first: the desktop run saves
      const page = await browser.newPage({viewport});
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(base + '/?view=ledger&id=' + id);
      const open = page.locator('[data-action="saathi"]:visible').first();
      assert.equal((await open.textContent()).trim(), 'Books Assistant');
      await open.click();
      const d = page.getByRole('dialog', {name: 'Books Assistant'});
      await d.waitFor();
      await d.getByText('(You can also write in English.)', {exact: false}).waitFor();
      await d.getByRole('button', {name: 'Bhejo'}).waitFor();

      await d.locator('textarea').fill('check my entries');
      await d.locator('textarea').press('Enter');
      await d.getByText('I checked the entries:', {exact: false}).waitFor();
      await d.locator('summary', {hasText: 'What is missing'}).waitFor();
      await d.getByRole('button', {name: 'Send'}).waitFor();
      assert.equal((await d.locator('[data-save]').textContent()).trim(), 'Looks right, save');
      await d.locator('.saathi-gaps li', {hasText: 'is labour but on no stage'}).waitFor();
      const link = d.locator('.saathi-gaps li', {hasText: 'names a stage in its note or name'});
      await link.waitFor();
      const wide = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
      assert.equal(wide, false, `no sideways scroll at ${viewport.width}px`);
      await page.waitForTimeout(500);
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, `assistant-english-${viewport.width}.png`)});
      if (viewport.width < 800) {
        assert.deepEqual(errors, []);
        await page.close();
        continue;
      }
      await link.getByRole('button', {name: 'Fix it'}).click();
      await d.locator('.saathi-row.ok', {hasText: 'Link 1 entry to its stage'}).waitFor();
      const save = d.locator('[data-save]');
      assert.equal((await save.textContent()).trim(), 'Looks right, save (1 change)');
      await save.click();
      await page.getByText('Saved (1 change).').waitFor();
      const state = await api('construction-stock?ledger=' + id);
      assert.deepEqual(state.work.filter(w => w.expense_id === test).map(w => w.substage), ['Compaction']);

      await d.locator('textarea').fill('raft pe mistri ko 25 hazar diye');   // Roman Urdu again: Roman Urdu labels
      await d.locator('textarea').press('Enter');
      await d.getByText('1 baat samajh aayi.', {exact: false}).waitFor();
      await d.locator('summary', {hasText: 'Kya missing hai'}).waitFor();
      await d.getByRole('button', {name: 'Bhejo'}).waitFor();
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, 'assistant-back-to-urdu.png')});
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally {
    await browser.close();
  }
  console.log('PASS e2e_saathi_language');
}

run().catch(error => { console.error(error); process.exit(1); });
