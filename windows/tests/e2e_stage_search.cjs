'use strict';
// Stage search: typing a stage or sub-stage name in a Plot register shows that stage's materials,
// quantities and cost from Construction Stock. Disposable data only.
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
let n = 0;
const op = () => (++n).toString(16).padStart(32, 'a');

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const {id} = await api('ledgers', {type: 'plot', name: 'Disposable Stage Search Plot'});
  const stock = 'construction-stock?ledger=' + id;
  const opening = (item, unit, quantity, cost) =>
    api(stock, {kind: 'opening', date: '2026-11-01', item, unit, quantity, cost, note: 'test count', operation: op()});
  const issue = async (item, unit, quantity, stage, substage) => {
    const p = {kind: 'issue', date: '2026-11-20', item, unit, specification: '', quantity, stage, substage, note: '', operation: op()};
    const pv = await api('construction-stock/preview?ledger=' + id, p);
    await api(stock, {...p, confirmed_parts: pv.parts});
  };
  await opening('Cement', 'bag', '100', 140000);        // Rs 1,400 a bag
  await opening('Steel', 'kg', '10000', 2350000);       // Rs 235 a kg
  await issue('Cement', 'bag', '60', 'Foundation', 'Raft');
  await issue('Steel', 'kg', '8372', 'Foundation', 'Raft');
  await issue('Cement', 'bag', '30', 'Foundation', 'Lean / PCC');
  await issue('Cement', 'bag', '5', 'Grey Structure', 'Columns');
  await api('expenses', {ledger_id: id, description: 'Water bowser for RAFT', amount: 4300, date: '2026-11-21', category: 'Water'});

  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    for (const viewport of [{width: 1366, height: 860}, {width: 390, height: 844}]) {
      const page = await browser.newPage({viewport});
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(base + '/?view=ledger&id=' + id);
      const q = page.locator('#q');
      await q.waitFor();
      const card = page.locator('#stageCard .stage-card');
      const search = async text => { await q.fill(text); await page.waitForTimeout(400); };

      await search('raft');
      await card.waitFor();
      assert.equal(await card.locator('h3').textContent(), 'Foundation › Raft');
      assert.equal(await card.locator('.stage-card-total strong').textContent(), 'Rs 2,051,420');
      const items = await card.locator('.stage-card-items li').allTextContents();
      assert.deepEqual(items.map(t => t.replace(/\s+/g, ' ').trim()), ['Cement60 bag', 'Steel8,372 kg (8.37 ton)']);
      assert.equal(await page.locator('#tbody tr[data-id]').count(), 1, 'the register search still lists the matching entry');
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, `stage-search-raft-${viewport.width}.png`)});

      await search('Foundation');
      await card.locator('h3', {hasText: /^Foundation$/}).waitFor();
      assert.equal(await card.locator('.stage-card-total strong').textContent(), 'Rs 2,093,420');
      assert.deepEqual((await card.locator('.stage-card-items li').allTextContents()).map(t => t.replace(/\s+/g, ' ').trim()),
                       ['Cement90 bag', 'Steel8,372 kg (8.37 ton)']);
      assert.equal(await card.locator('.stage-card-sub').count(), 2);
      await card.locator('.stage-card-sub', {hasText: 'Lean / PCC'}).click();
      await card.locator('h3', {hasText: 'Foundation › Lean / PCC'}).waitFor();
      assert.equal(await q.inputValue(), 'Lean / PCC');
      assert.equal(await card.locator('.stage-card-total strong').textContent(), 'Rs 42,000');

      await search('lean');
      await card.locator('h3', {hasText: 'Foundation › Lean / PCC'}).waitFor();
      await search('colu');
      await card.locator('h3', {hasText: 'Grey Structure › Columns'}).waitFor();
      for (const other of ['cement', '4300', 'voucher:1', 'raft, lean', '']) {
        await search(other);
        assert.equal(await card.count(), 0, `no stage card for "${other}"`);
      }
      const wide = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
      assert.equal(wide, false, `no sideways scroll at ${viewport.width}px`);
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally {
    await browser.close();
  }
  console.log('PASS e2e_stage_search');
}

run().catch(error => { console.error(error); process.exit(1); });
