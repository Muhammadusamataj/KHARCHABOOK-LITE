'use strict';
// Easy accounting: Summary tab, one-click suggested accounts, trial balance with register entries.
// Runs only against a disposable loopback database (QP_DISPOSABLE=1, QP_EXPECT_DB).
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);

async function api(route, body) {
  const response = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  assert.ok(response.ok, route + ' HTTP ' + response.status);
  return response.json();
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Synthetic Plot 7', type: 'plot', opening: 0})).id;
  const home = (await api('ledgers', {name: 'Synthetic Home', type: 'general'})).id;
  const entries = [
    [plot, '2026-10-02', 'R1', 'Plot registry and stamp', 399000, 'Registry', true],
    [plot, '2026-11-02', 'V1', 'Cement 50 bags', 72500, 'Material', false],
    [plot, '2026-11-05', 'V2', 'Mason labour', 36000, 'Labour', false],
    [plot, '2026-11-09', 'V3', 'Steel bars', 148000, 'Material', false],
    [home, '2026-11-10', 'H1', 'Electricity bill', 18450, 'Utilities', false]];
  for (const [ledger_id, date, voucher, description, amount, category, plot_acquisition] of entries)
    await api('expenses', {ledger_id, date, voucher, description, amount, category, plot_acquisition});
  const total = 399000 + 72500 + 36000 + 148000 + 18450;
  const registerBefore = [await api('ledger/' + plot), await api('ledger/' + home)];

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce', colorScheme: 'light'});
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base + '/?view=accounting');
    await page.getByRole('heading', {name: 'Your money in simple words.'}).waitFor();
    assert.equal(await page.locator('[data-ac-section="summary"][aria-selected="true"]').count(), 1, 'Summary opens first');
    await page.getByText('Everything adds up').waitFor();
    await page.getByText('4 categories need a quick check').waitFor();
    await page.screenshot({path: path.join(root, 'summary-before-check-light.png'), animations: 'disabled'});

    const approve = page.locator('[data-ac-approve-all]');
    await approve.click();
    await page.getByRole('button', {name: 'Confirm: use suggested accounts'}).waitFor();
    assert.equal((await api('accounting/summary')).pending_categories.length, 4, 'first click only asks');
    await page.getByRole('button', {name: 'Confirm: use suggested accounts'}).click();
    await page.getByText('4 categories checked').waitFor();
    await page.locator('[data-ac-approve-all]').waitFor({state: 'detached'});
    const s = await api('accounting/summary');
    assert.equal(s.pending_categories.length, 0);
    assert.equal(s.reconciles, true);
    assert.equal(s.register_total, total);
    assert.equal(s.asset_total, 399000, 'plot purchase kept as property');
    assert.equal(s.spending_total, total - 399000);
    const card = label => page.locator('.ac-summary-card', {hasText: label}).locator('strong');
    assert.match(await card('Running costs').innerText(), /2,74,950|274,950/);
    assert.match(await card('Plot / property bought').innerText(), /3,99,000|399,000/);

    await page.emulateMedia({colorScheme: 'dark'});
    await page.screenshot({path: path.join(root, 'summary-after-check-dark.png'), animations: 'disabled', fullPage: true});
    await page.emulateMedia({colorScheme: 'light'});

    // Trial balance: register entries included by default and balanced; "Journals only" leaves them out.
    await page.locator('[data-ac-section="trial-balance"]').first().click();
    await page.getByText('including your register entries').waitFor();
    assert.match(await page.locator('.ac-tb-total').innerText(), /Balanced/);
    await page.screenshot({path: path.join(root, 'trial-balance-with-register.png'), animations: 'disabled'});
    await page.locator('[data-ac-tb-register="0"]').click();
    await page.getByText('straight from the journals').waitFor();
    assert.equal((await api('accounting/trial-balance')).totals.debit, 0);

    // Narrow window: the Summary must not scroll sideways.
    await page.setViewportSize({width: 480, height: 760});
    await page.goto(base + '/?view=accounting&section=summary');
    await page.getByRole('heading', {name: 'Your money in simple words.'}).waitFor();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 1, 'no horizontal page overflow at 480px: ' + overflow);
    await page.screenshot({path: path.join(root, 'summary-narrow-480.png'), animations: 'disabled'});

    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
  const registerAfter = [await api('ledger/' + plot), await api('ledger/' + home)];
  assert.deepEqual(registerAfter.map(r => [r.total, r.items]), registerBefore.map(r => [r.total, r.items]),
    'register entries and totals unchanged');
  console.log('PASS easy accounting: Summary default, health card, one-click suggested accounts with confirm, ' +
    'reconciled totals (plot purchase as property), trial balance with/without register entries, dark theme, 480px layout, registers unchanged');
}
run().catch(error => { console.error(error); process.exitCode = 1; });
