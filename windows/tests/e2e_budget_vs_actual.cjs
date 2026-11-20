'use strict';
// Budget vs actual (Feature 1): head budgets per register, actuals from ledger rows,
// plain checks, period filter. Disposable loopback DB only.
const assert = require('node:assert/strict');
const path = require('node:path');
const crypto = require('node:crypto');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const op = () => crypto.randomUUID().replaceAll('-', '');

async function api(route, body) {
  const response = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const text = await response.text();
  let data; try { data = JSON.parse(text); } catch { data = text; }
  assert.ok(response.ok, route + ' HTTP ' + response.status + ' ' + text);
  return data;
}
async function apiPut(route, body) {
  const response = await fetch(base + '/api/' + route, {
    method: 'PUT',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: JSON.stringify(body)
  });
  const text = await response.text();
  let data; try { data = JSON.parse(text); } catch { data = text; }
  assert.ok(response.ok, route + ' HTTP ' + response.status + ' ' + text);
  return data;
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Synthetic Plot B', type: 'plot', opening: 0})).id;
  const home = (await api('ledgers', {name: 'Synthetic Home B', type: 'general'})).id;
  const state = await api('accounting/state');
  const byKey = Object.fromEntries(state.accounts.map(a => [a.system_key, a]));
  const material = byKey.construction_material.id;
  const utilities = byKey.general_utilities.id;
  await api('accounting/mappings/review', {op_id: op(), source_kind:'category', scope:'plot', source_value:'["Material", "", false]', account_id: material});
  await api('accounting/mappings/review', {op_id: op(), source_kind:'category', scope:'general', source_value:'["Utilities", "", false]', account_id: utilities});
  await api('expenses', {ledger_id: plot, date:'2026-11-02', voucher:'B1', description:'Cement', amount:90000, category:'Material'});
  await api('expenses', {ledger_id: plot, date:'2026-12-02', voucher:'B2', description:'More cement', amount:20000, category:'Material'});
  await api('expenses', {ledger_id: plot, date:'2026-11-03', voucher:'B3', description:'Registry', amount:399000, category:'Registry', plot_acquisition:true});
  await api('expenses', {ledger_id: plot, date:'2026-11-04', voucher:'B4', description:'Mystery', amount:5000, category:'MysteryHead'});
  await api('expenses', {ledger_id: home, date:'2026-11-10', voucher:'B5', description:'Electricity', amount:18450, category:'Utilities'});
  await apiPut('plot-budget?ledger=' + plot, {scope:'head', head_budgets: {[material]: 100000}});
  await apiPut('plot-budget?ledger=' + home, {scope:'head', head_budgets: {[utilities]: 20000}});

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce', colorScheme: 'light'});
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));

    // Accounts Summary shows Budget vs actual and plain checks
    await page.goto(base + '/?view=accounting&section=summary');
    await page.getByRole('heading', {name: 'Your money in simple words.'}).waitFor();
    await page.getByText('Budget vs actual (by head)').first().waitFor();
    await page.getByText('Material is over budget').first().waitFor();
    await page.getByRole('button', {name: 'Open project report'}).first().waitFor();
    await page.screenshot({path: path.join(root, 'summary-budget-light-1280.png'), animations: 'disabled', fullPage: true});

    // Period filter on summary (Nov only -> not over budget)
    await page.fill('#acFrom', '2026-11-01');
    await page.fill('#acTo', '2026-11-30');
    await page.locator('#acFilters button[type="submit"]').click();
    await page.getByText('Budget and spent shown for 2026-11-01 to 2026-11-30').waitFor();
    assert.equal(await page.getByText('Material is over budget').count(), 0, 'Nov period should not be over budget');
    await page.getByText('Material is 90% used').first().waitFor();
    await page.screenshot({path: path.join(root, 'summary-budget-period-light-1280.png'), animations: 'disabled', fullPage: true});

    // Project Report shows head budget table and same period actuals
    await page.goto(base + '/?view=accounting&section=project-report&ledger=' + plot + '&from=2026-11-01&to=2026-11-30');
    await page.getByRole('heading', {name: /Budget vs actual \(by head\)/}).waitFor();
    await page.getByText('Construction Material').first().waitFor();
    await page.getByText('Budget and spent shown for 2026-11-01 to 2026-11-30').first().waitFor();
    await page.screenshot({path: path.join(root, 'project-report-budget-light-1280.png'), animations: 'disabled', fullPage: true});

    // Head Budgets sheet (additive entry point) for any register
    await page.goto(base + '/?view=ledger&id=' + home);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.locator('[data-m="headbudget"]').click();
    await page.getByRole('heading', {name: 'Head budgets'}).waitFor();
    await page.getByText('Utilities & Transport').first().waitFor();
    await page.screenshot({path: path.join(root, 'head-budgets-sheet-light-1280.png'), animations: 'disabled'});

    // Dark mode 1280
    await page.emulateMedia({colorScheme: 'dark'});
    await page.goto(base + '/?view=accounting&section=summary');
    await page.getByText('Budget vs actual (by head)').first().waitFor();
    await page.screenshot({path: path.join(root, 'summary-budget-dark-1280.png'), animations: 'disabled', fullPage: true});

    // Narrow 480px light
    await page.emulateMedia({colorScheme: 'light'});
    await page.setViewportSize({width: 480, height: 760});
    await page.goto(base + '/?view=accounting&section=summary');
    await page.getByText('Budget vs actual (by head)').first().waitFor();
    let overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 2, 'no horizontal overflow at 480px summary: ' + overflow);
    await page.screenshot({path: path.join(root, 'summary-budget-light-480.png'), animations: 'disabled', fullPage: true});

    await page.goto(base + '/?view=accounting&section=project-report&ledger=' + plot);
    await page.getByRole('heading', {name: /Budget vs actual \(by head\)/}).waitFor();
    overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 2, 'no horizontal overflow at 480px project report: ' + overflow);
    await page.screenshot({path: path.join(root, 'project-report-budget-light-480.png'), animations: 'disabled', fullPage: true});

    // Narrow 480px dark
    await page.emulateMedia({colorScheme: 'dark'});
    await page.goto(base + '/?view=accounting&section=summary');
    await page.getByText('Budget vs actual (by head)').first().waitFor();
    await page.screenshot({path: path.join(root, 'summary-budget-dark-480.png'), animations: 'disabled', fullPage: true});

    assert.deepEqual(errors, [], 'page errors: ' + errors.join('; '));
  } finally {
    await browser.close();
  }
  console.log('PASS budget vs actual: head budgets, ledger-row actuals, plain checks, period filter, project report, 1280/480 light+dark');
}
run().catch(err => { console.error(err); process.exit(1); });
