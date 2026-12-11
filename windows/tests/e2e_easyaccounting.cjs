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
    // Overview reminds the owner without opening Accounts, and Open goes to the Summary.
    await page.goto(base + '/');
    const note = page.locator('.qp-accounting-note');
    await note.waitFor();
    assert.match(await note.innerText(), /4 categories need a quick check/);
    assert.match(await note.innerText(), /choose cash or bank for 2 registers: “Synthetic Plot 7”, “Synthetic Home”/);
    await page.screenshot({path: path.join(root, 'overview-reminder-light.png'), animations: 'disabled'});
    await note.getByRole('button', {name: 'Open'}).click();
    await page.getByRole('heading', {name: 'Your money in simple words.'}).waitFor();
    assert.match(await page.locator('.ac-help').innerText(), /simple words/);
    assert.equal(await page.locator('[data-ac-section="summary"][aria-selected="true"]').count(), 1, 'Summary opens first');
    await page.getByText('Everything adds up').waitFor();
    await page.getByText('4 categories need a quick check').waitFor();
    assert.equal(await page.locator('[data-ac-group="reports"]').evaluate(node => node.open), false, 'Reports start collapsed');
    assert.equal(await page.locator('[data-ac-group="accountant"]').evaluate(node => node.open), false, 'Accountant tools start collapsed');
    assert.equal(await page.locator('[data-ac-section="profit-loss"]').isVisible(), false, 'Advanced tabs stay out of the default view');
    assert.equal(await page.locator('.qp-accounting-heading .actions').count(), 0, 'Setup actions stay off the daily summary');
    const desktopCards = await page.locator('.ac-summary').boundingBox();
    const desktopChecks = await page.locator('.ac-health').boundingBox();
    assert.ok(desktopCards.y < desktopChecks.y, 'Desktop shows the money summary before routine checks');
    assert.ok(desktopCards.y + desktopCards.height <= 720, 'Desktop money summary fits in the initial viewport');
    await page.setViewportSize({width: 480, height: 800});
    // Measure after the resize has settled: right after it the page can still be mid-render, which made this
    // check fail about 1 run in 3. The order itself is pure CSS (max-width 720px), so a wrong order still fails.
    const mobileOrder = () => page.evaluate(() => document.querySelector('.ac-health').getBoundingClientRect().top < document.querySelector('.ac-summary').getBoundingClientRect().top);
    await page.waitForFunction(() => document.querySelector('.ac-health').getBoundingClientRect().top < document.querySelector('.ac-summary').getBoundingClientRect().top, null, {timeout: 5000}).catch(() => {});
    assert.ok(await mobileOrder(), 'Mobile keeps checks ahead of the long KPI stack');
    await page.setViewportSize({width: 1280, height: 720});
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
    await page.locator('[data-ac-group="reports"] > summary').click();
    await page.locator('[data-ac-section="trial-balance"]').first().click();
    assert.equal(await page.locator('[data-ac-group="reports"]').evaluate(node => node.open), true, 'Selected report group opens automatically');
    await page.getByText('including your register entries').waitFor();
    assert.match(await page.locator('.ac-tb-total').innerText(), /Balanced/);
    await page.screenshot({path: path.join(root, 'trial-balance-with-register.png'), animations: 'disabled'});
    await page.locator('[data-ac-tb-register="0"]').click();
    await page.getByText('straight from the journals').waitFor();
    assert.equal((await api('accounting/trial-balance')).totals.debit, 0);

    // Paid from: choose once per register on the Summary; the app asks for a starting balance when cash goes minus.
    const paid = await api('accounting/paid-from');
    const cash = paid.options.find(o => o.name === 'Cash in Hand').id;
    await page.goto(base + '/?view=accounting&section=summary');
    await page.getByText('not say if paid by cash or bank').waitFor();
    const healthPick = page.locator('.ac-health [data-ac-paid-register="' + plot + '"]');
    await healthPick.selectOption(cash);
    await page.locator('.ac-health [data-ac-paid-save]').click();
    await page.getByText('New entries in these registers follow it automatically').waitFor();
    assert.equal((await api('accounting/paid-from')).defaults[plot], cash);
    await page.getByText('Cash in Hand shows minus').waitFor();
    assert.equal((await api('accounting/ledger?account_id=' + cash)).closing, -(399000 + 72500 + 36000 + 148000));
    await page.screenshot({path: path.join(root, 'summary-paid-from-light.png'), animations: 'disabled', fullPage: true});
    await page.getByRole('button', {name: 'Enter starting balance'}).click();
    await page.locator('.sheet').first().waitFor();
    await page.keyboard.press('Escape');
    await api('accounting/opening-balances', {op_id: crypto.randomUUID().replaceAll('-', ''), account_id: cash,
      effective_date: '2026-01-01', side: 'debit', amount: 700000, note: 'Cash at start (synthetic)'});
    await page.goto(base + '/?view=accounting&section=summary');
    await page.getByText('Everything adds up').waitFor();
    assert.equal(await page.getByText('Cash in Hand shows minus').count(), 0, 'starting balance clears the question');

    // Per-entry paid-from review: list the still-unknown entries and choose one by one.
    const beforeReview = await api('accounting/summary');
    assert.ok(beforeReview.paid_from_unknown > 0);
    assert.ok(beforeReview.paid_from_entries.length > 0);
    await page.locator('[data-ac-paid-review]').first().click();
    const pfSheet = page.locator('.sheet[aria-labelledby="acPfTitle"]');
    await pfSheet.waitFor();
    assert.match(await pfSheet.innerText(), /Check paid from, one by one/);
    assert.match(await pfSheet.innerText(), /Not sure yet/);
    assert.equal(await pfSheet.locator('[data-ac-pf-pick]').count(), beforeReview.paid_from_entries.length);
    await page.screenshot({path: path.join(root, 'paid-from-review-sheet-light.png'), animations: 'disabled'});
    await page.emulateMedia({colorScheme: 'dark'});
    await page.screenshot({path: path.join(root, 'paid-from-review-sheet-dark.png'), animations: 'disabled'});
    await page.emulateMedia({colorScheme: 'light'});
    const defaultBank = (await api('accounting/paid-from')).options.find(o => o.name === 'Bank Account').id;
    const firstPick = pfSheet.locator('[data-ac-pf-pick]').first();
    const chosenId = await firstPick.getAttribute('data-ac-pf-pick');
    await firstPick.selectOption(defaultBank);   // not cash: keeps the later cash-balance assertion intact
    await pfSheet.locator('[type=submit]').click();
    await page.getByText(/Saved 1 entry/).waitFor();
    const afterReview = await api('accounting/summary');
    assert.equal(afterReview.paid_from_unknown, beforeReview.paid_from_unknown - 1);
    assert.equal((afterReview.paid_from_entries.find(e => e.id === chosenId) || {}).choice, undefined,
      'the classified entry leaves the unknown list');
    assert.equal(afterReview.reconciles, true, 'still reconciles after a per-entry choice');
    if (afterReview.paid_from_unknown) {
      await page.goto(base + '/?view=accounting&section=summary');
      await page.getByText('Everything adds up').waitFor();
      assert.equal(await page.locator('[data-ac-paid-review]').count(), 1,
        'the check stays visible while entries are still unknown');
    } else {
      assert.equal(await page.locator('[data-ac-paid-review]').count(), 0,
        'the check disappears once every paid-from source is known');
    }

    // Entry form: follows the register by default; a different account can be picked or added on the spot.
    await page.goto(base + '/?view=new&id=' + plot);
    await page.locator('#exPaidFrom').waitFor();
    assert.match(await page.locator('#exPaidHint').innerText(), /paid from Cash in Hand/);
    await page.fill('#exDesc', 'Steel by cheque');
    await page.fill('#exAmt', '100000');
    await page.fill('#exCat', 'Material');
    await page.locator('#exPaidFrom').selectOption('__new');
    await page.fill('#exPaidNew', 'Synthetic Bank');
    await page.locator('#exPaidNewSave').click();
    await page.getByText('Synthetic Bank added').waitFor();
    await page.screenshot({path: path.join(root, 'entry-paid-from-light.png'), animations: 'disabled'});
    await page.locator('#exSave').click();
    await page.getByText('Expense saved').waitFor();
    const bank = (await api('accounting/paid-from')).options.find(o => o.name === 'Synthetic Bank').id;
    assert.equal((await api('accounting/ledger?account_id=' + bank)).closing, -100000, 'entry paid from the new bank');
    assert.equal((await api('accounting/ledger?account_id=' + cash)).closing, 700000 - (399000 + 72500 + 36000 + 148000));
    assert.equal((await api('accounting/summary')).reconciles, true);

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
  const original = r => r.items.filter(i => i.description !== 'Steel by cheque');
  assert.deepEqual(registerAfter.map(original), registerBefore.map(original), 'existing register entries unchanged');
  assert.equal(registerAfter[0].total, registerBefore[0].total + 100000);
  assert.equal(registerAfter[1].total, registerBefore[1].total);
  console.log('PASS easy accounting: Summary default, health card, one-click suggested accounts with confirm, ' +
    'reconciled totals (plot purchase as property), trial balance with/without register entries, register paid-from default, ' +
    'per-entry paid-from review sheet (light/dark) with cash/bank choice and no double-posting, ' +
    'negative cash question cleared by starting balance, entry form paid-from with new bank, dark theme, 480px layout, existing entries unchanged');
}
run().catch(error => { console.error(error); process.exitCode = 1; });
