'use strict';
// Feature 4: recurring entries (rent/salary). Template + schedule in app_meta (schema unchanged).
// Reminder on Overview/Summary, explicit confirm only (never silent auto-post), posts real expenses
// in recur-* batches (reversible via batch undo, recorded in History), restore merge include_recurring.
// Disposable loopback DB only. Fresh empty server per run.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);

async function api(route, body) {
  const response = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const text = await response.text();
  let data; try { data = JSON.parse(text); } catch { data = text; }
  if (!response.ok) throw new Error(route + ' HTTP ' + response.status + ' ' + text);
  return data;
}

async function noOverflow(page, label) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 2, 'no horizontal overflow: ' + label + ' got ' + overflow);
}

async function shot(page, name, colorScheme) {
  await page.emulateMedia({colorScheme});
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.screenshot({path: path.join(root, name), animations: 'disabled'});
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers', {name: 'Synthetic Home', type: 'general', opening: 0})).id;

  // Create a recurring template (rent) - becomes due for current period, but must NOT post silently.
  let st = await api('recurring');
  st = await api('recurring', {
    revision: st.revision,
    items: [{name: 'Rent', ledger_id: ledger, description: 'Monthly rent', category: 'Rent', amount: 5000, day: 5, active: true}]
  });
  assert.equal(st.due_count, 1, 'rent should be due');
  const period = st.due[0].period;
  const periodLabel = st.due[0].period_label || period;
  const rid = st.items[0].id;
  const before = await api('ledger/' + ledger);
  assert.equal((before.items || []).length, 0, 'never auto-post: ledger must be empty before confirm');

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce', colorScheme: 'light'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));

    // Overview reminder shows due recurring and asks to post (explicit confirm only).
    await page.goto(base + '/');
    const note = page.locator('.qp-accounting-note');
    await note.getByText(/Post Rent for/i).waitFor();
    await note.getByText(/Recurring entries never post by themselves/i).waitFor();
    const postBtn = page.locator('[data-recurring-post="' + rid + '"]').first();
    await postBtn.waitFor();
    await shot(page, 'overview-due-light-1280.png', 'light');
    await shot(page, 'overview-due-dark-1280.png', 'dark');
    await page.emulateMedia({colorScheme: 'light'});

    // First click asks to confirm (no posting yet), second click posts.
    await postBtn.click();
    await page.getByText(/Confirm: Post Rent for/i).waitFor();
    assert.equal((await api('ledger/' + ledger)).items.length, 0, 'must not post before explicit confirm');
    await postBtn.click();
    await page.getByText(/posted for/i).waitFor();

    const afterPost = await api('ledger/' + ledger);
    assert.equal(afterPost.items.length, 1, 'posting creates one real expense entry');
    assert.equal(afterPost.items[0].amount, 5000);
    assert.equal(afterPost.items[0].description, 'Monthly rent');
    assert.equal(afterPost.items[0].date, period + '-05');
    assert.equal((await api('recurring')).due_count, 0, 'month no longer due after posting');

    // Summary recurring card reflects state.
    await page.goto(base + '/?view=accounting&section=summary');
    await page.locator('#acRecurringCard').getByText(/No recurring entries due this month/i).waitFor();
    await shot(page, 'after-post-light-1280.png', 'light');

    // Reversibility: undo the posting batch -> entry removed and month becomes due again.
    const history = await api('history');
    const postHist = (history.items || []).find(h => h.action === 'recurring_post' && h.entity_id === rid);
    assert.ok(postHist, 'recurring_post recorded in History');
    const stPosted = await api('recurring');
    const postedItem = (stPosted.items || []).find(x => x.id === rid) || {};
    const postedMark = (postedItem.posted || []).find(p => p.period === period && !p.skipped);
    assert.ok(postedMark && postedMark.batch, 'posted period recorded with batch');
    const batch = postedMark.batch;
    assert.ok(String(batch).startsWith('recur-'), 'posted in recur-* batch: ' + batch);
    const undo = await api('batch/' + encodeURIComponent(batch) + '/undo', {});
    assert.ok((undo.removed || 0) >= 1, 'batch undo removes posted entry');
    assert.equal((await api('ledger/' + ledger)).items.length, 0, 'entry removed after undo');
    assert.equal((await api('recurring')).due_count, 1, 'undone batch makes month due again');

    await page.goto(base + '/?view=accounting&section=summary');
    await page.locator('#acRecurringCard').getByRole('button', {name: new RegExp('Post ' + periodLabel.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))}).waitFor();
    await shot(page, 'after-undo-redue-light-1280.png', 'light');

    // Skip flow (explicit confirm, no entry created).
    await page.goto(base + '/');
    await page.locator('.qp-accounting-note').getByText(/Post Rent for/i).waitFor();
    const skipBtn = page.locator('[data-recurring-skip="' + rid + '"]').first();
    await skipBtn.click();
    await page.getByText(/Confirm: Skip this month/i).waitFor();
    await skipBtn.click();
    await page.getByText(/Skipped for/i).waitFor();
    assert.equal((await api('ledger/' + ledger)).items.length, 0, 'skip must not create an entry');
    assert.equal((await api('recurring')).due_count, 0, 'skipped month not due');
    const hist2 = await api('history');
    assert.ok((hist2.items || []).some(h => h.action === 'recurring_skip' && h.entity_id === rid), 'skip recorded in History');

    // Responsive/dark captures for Summary due state using a second template (Salary) made due now.
    let st2 = await api('recurring');
    const rentItem = (st2.items || []).find(x => x.id === rid);
    // keep rent skipped for this month, add Salary due
    const salary = {name: 'Salary', ledger_id: ledger, description: 'Monthly salary', category: 'Salary', amount: 8000, day: 1, active: true};
    st2 = await api('recurring', {revision: st2.revision, items: [rentItem, salary].filter(Boolean)});
    assert.ok(st2.due_count >= 1, 'salary should be due for responsive shots');
    const sumDue = await api('accounting/summary');
    assert.ok(sumDue.recurring && sumDue.recurring.count >= 1, 'summary shows recurring due');

    async function showSalaryDue(vw, vh) {
      await page.setViewportSize({width: vw, height: vh});
      await page.goto(base + '/?view=accounting&section=summary');
      const card = page.locator('#acRecurringCard');
      await card.waitFor({timeout: 60000});   // accounting summary is the heaviest page; slow under a 45-test run
      await card.locator('h3').filter({hasText: /\bdue\b/i}).waitFor();
      await page.waitForFunction(() => /Salary/.test(document.querySelector('#acRecurringCard')?.textContent || ''), null, {timeout: 30000});
      await card.evaluate(el => {
        const row = Array.from(el.querySelectorAll('tr,button,b')).find(n => /Salary/.test(n.textContent || ''));
        if (row) row.scrollIntoView({block: 'center'});
        else el.scrollIntoView({block: 'start'});
      }).catch(() => {});
      return card;
    }

    await showSalaryDue(1280, 720);
    await shot(page, 'summary-due-light-1280.png', 'light');
    await showSalaryDue(480, 900);
    await noOverflow(page, 'summary recurring 480 light');
    await shot(page, 'summary-due-light-480.png', 'light');
    await noOverflow(page, 'summary recurring 480 dark-prep');
    await shot(page, 'summary-due-dark-480.png', 'dark');
    await page.emulateMedia({colorScheme: 'light'});
    await page.setViewportSize({width: 1280, height: 720});

    // After-post evidence at 480 (re-post salary quickly).
    await page.goto(base + '/');
    const salBtn = page.locator('[data-recurring-post]').filter({hasText: /Salary|Post/}).first();
    await salBtn.waitFor();
    await salBtn.click();
    await salBtn.click();
    await page.getByText(/posted for/i).waitFor();
    await page.setViewportSize({width: 480, height: 900});
    await page.goto(base + '/?view=accounting&section=summary');
    await page.locator('#acRecurringCard').waitFor();
    await page.waitForFunction(() => /No recurring entries due this month/i.test(document.querySelector('#acRecurringCard')?.textContent || ''), null, {timeout: 30000});
    await page.locator('#acRecurringCard').evaluate(el => el.scrollIntoView({block: 'start'})).catch(() => {});
    await noOverflow(page, 'after-post 480');
    await shot(page, 'after-post-light-480.png', 'light');
    await page.setViewportSize({width: 1280, height: 720});

    // Restore merge include_recurring (additive, opt-in).
    const backup = await api('backup/save', {folder: path.join(root, 'backups')});
    assert.ok(backup && backup.path, 'backup saved');
    // Clear local recurring so merge can add from backup (backup has rent+salary with posted history).
    let cur = await api('recurring');
    await api('recurring', {revision: cur.revision, items: []});
    assert.equal((await api('recurring')).items.length, 0, 'cleared local recurring for merge check');
    await page.goto(base + '/?view=settings&section=backup');
    await page.evaluate(backupPath => window.KB.startRestore({path: backupPath}), backup.path);
    const rsRec = page.locator('#rsRecurring');
    await rsRec.waitFor();
    assert.equal(await rsRec.isChecked(), false, 'recurring merge must be opt-in (not checked by default)');
    await rsRec.check();
    await page.locator('#rsGo').click();
    await page.getByRole('heading', {name: 'Merge complete'}).waitFor();
    await page.getByText(/Recurring entries added/i).waitFor();
    const merged = await api('recurring');
    assert.ok((merged.items || []).length >= 1, 'recurring entries added by merge');
    await shot(page, 'restore-merge-recurring-light-1280.png', 'light');

    assert.deepEqual(errors, [], 'page errors: ' + errors.join('; '));
  } finally {
    await browser.close();
  }
  console.log('PASS recurring entries: no silent post, explicit confirm post/skip, real recur-* posting, History+batch undo re-due, restore merge include_recurring, 1280/480 light+dark');
}

run().catch(err => { console.error(err); process.exit(1); });
