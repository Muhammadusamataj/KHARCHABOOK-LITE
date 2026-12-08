'use strict';
// Hisaab Saathi in the real screen, on disposable data, with no cloud key (the built-in rules answer).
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
  const {id} = await api('ledgers', {type: 'plot', name: 'Disposable Saathi Plot'});
  const add = (description, amount, date, extra) => api('expenses', {ledger_id: id, description, amount, date, category: 'Material', ...extra});
  await add('Cement 130 bags @1380', 179400, '2026-11-14', {qty: 130, unit: 'bags', rate: 1380, subcategory: 'Cement'});
  await add('Cement 350 bags', 483000, '2026-11-30', {qty: 350, subcategory: 'Cement'});
  await add('STEEL 8 TON (received)', 1880000, '2026-11-11', {qty: 8, unit: 'TON', rate: 235000, subcategory: 'Steel'});
  await add('STEEL 7 TON (balance, delivery pending)', 1645000, '2026-11-11', {qty: 7, unit: 'TON', rate: 235000, subcategory: 'Steel'});
  await add('Steel 5 ton @235,000', 1175000, '2026-12-02', {qty: 5, unit: 'Ton', rate: 235000, subcategory: 'Steel'});
  const before = (await api('ledger/' + id)).items.length;

  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    for (const viewport of [{width: 1366, height: 860}, {width: 390, height: 844}]) {
      const page = await browser.newPage({viewport});
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(base + '/?view=ledger&id=' + id);
      await page.locator('[data-action="saathi"]:visible').first().click();
      const d = page.getByRole('dialog', {name: 'Books Assistant'});
      await d.waitFor();
      await d.getByText('Kya missing hai').waitFor();
      await d.locator('.saathi-gaps li').first().waitFor();
      const wide = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
      assert.equal(wide, false, `no sideways scroll at ${viewport.width}px`);
      await page.waitForTimeout(500);   // the sheet's slide-in has finished
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, `saathi-${viewport.width}-open.png`)});
      if (viewport.width < 800) {   // the phone-width layout opens and closes cleanly; the full flow runs once
        assert.deepEqual(errors, []);
        await page.close();
        continue;
      }
      await d.locator('textarea').fill('130 bori cement ai usmei kuch lean py lg baqi 70 bori bach gai phir 350 bags orr aye or 376 bags raft py lg 8.5kg raft mn steel lg gy. 12 ton steel remaining recieve hogya');
      await d.locator('textarea').press('Enter');
      const asking = d.locator('.saathi-row.ask');
      await asking.first().waitFor();
      assert.equal(await d.locator('.saathi-row').count(), 6);
      assert.equal(await d.locator('[data-save]').isDisabled(), true, 'cannot save while a question is open');
      await d.getByText('130 bori mein se 70 bori bacha, to Lean / PCC par 60 bori laga.').waitFor();
      assert.equal(await asking.count(), 2, 'steel unit and which purchases made up the 12 ton');
      await asking.first().getByRole('button', {name: '8.5 ton'}).click();
      await d.locator('.saathi-row.ask').getByText('Steel 8.5 kg').waitFor({state: 'detached'});
      await d.locator('.saathi-row.ask').getByRole('button', {name: '7 ton kharidari 11 Nov 2026 + 5 ton kharidari 2 Dec 2026 = 12 ton'}).click();
      await d.locator('.saathi-row.ask').waitFor({state: 'detached'});
      await d.getByText('Save ke baad stock: Cement: 44 bori · Steel: 11.5 ton').waitFor();
      const save = d.locator('[data-save]');
      assert.match(await save.textContent(), /\(10 tabdeeli\)/);
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, 'saathi-draft.png')});
      await save.click();
      await page.getByText('Save ho gaya (10 tabdeeli).').waitFor();
      await d.getByText('Abhi koi line nahi.').waitFor();

      const stock = await api('construction-stock?ledger=' + id);
      const left = Object.fromEntries(stock.stock.map(r => [r.item, Number(r.available)]));
      assert.deepEqual(left, {Cement: 44, Steel: 11500});
      assert.equal((await api('ledger/' + id)).items.length, before, 'stock rows only: no register entries added');

      await d.locator('textarea').fill('lean pe mistri ko 25 hazar diye');
      await d.locator('.saathi-say button').click();
      await d.getByText('Mistri: Rs 25,000 — Lean / PCC', {exact: false}).waitFor();
      await d.locator('[data-remove]').first().click();     // the owner changes their mind
      await d.getByText('Abhi koi line nahi.').waitFor();
      assert.equal((await api('ledger/' + id)).items.length, before);
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally {
    await browser.close();
  }
  console.log('PASS e2e_saathi');
}

run().catch(error => { console.error(error); process.exit(1); });
