'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);

const op = () => crypto.randomUUID().replaceAll('-', '');
async function api(route, body) {
  const response = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  assert.ok(response.ok, route + ' HTTP ' + response.status + (response.ok ? '' : ' ' + await response.text()));
  return response.json();
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers', {name: 'Disposable Journal Correction', type: 'plot', opening: 0})).id;
  const registerBefore = await api('ledger/' + ledger);
  const income = async () => (await api('accounting/state')).accounts.find(a => a.system_key === 'income');

  // Invoice A (5000) -> reverse through the API; prove the account ledger cancels to zero.
  const invA = (await api('receivables?ledger=' + ledger, {
    op_id: op(), party: 'Synthetic customer', reference: 'INV-JC-A', description: 'Customer invoice',
    invoice_date: '2026-11-04', due_date: '2027-12-31', amount: 5000})).invoice_id;
  const accountId = (await income()).id;
  assert.equal((await api('accounting/ledger?account_id=' + accountId)).closing, 5000);
  const journals = () => api('accounting/journals?ledger=' + ledger);
  const originalA = (await journals()).journals.find(j => j.source_id === invA);
  assert.ok(originalA, 'invoice A journal is listed');
  assert.equal(originalA.debit, 5000);
  assert.equal(originalA.credit, 5000);
  assert.deepEqual(
    originalA.lines.map(l => [l.debit, l.credit]).sort(),
    [[5000, 0], [0, 5000]].sort(),
    'exact posted lines, no inferred figure');
  const revA = await api('accounting/journals/reverse', {
    op_id: op(), journal_id: originalA.id, reason: 'Review found a wrong account'});
  const reversalA = (await journals()).journals.find(j => j.reversal_of === originalA.id);
  assert.ok(reversalA && reversalA.needs_review, 'reversal is marked for review');
  assert.equal(reversalA.debit, 5000);
  assert.equal(reversalA.credit, 5000);
  assert.deepEqual(
    reversalA.lines.map(l => [l.debit, l.credit]).sort(),
    originalA.lines.map(l => [l.credit, l.debit]).sort(),
    'each original line is swapped exactly');
  assert.deepEqual(
    (await journals()).journals.find(j => j.source_id === invA).lines,
    originalA.lines, 'the original journal lines are unchanged');
  const ledgerAfterRev = await api('accounting/ledger?account_id=' + accountId);
  assert.equal(ledgerAfterRev.totals.debit, 5000);
  assert.equal(ledgerAfterRev.totals.credit, 5000);
  assert.equal(ledgerAfterRev.closing, 0, 'reversal returns the account ledger to zero');

  // Invoice B (3000) + a supplier bill (1200) stay uncorrected for the UI reversal test.
  const invB = (await api('receivables?ledger=' + ledger, {
    op_id: op(), party: 'Synthetic customer', reference: 'INV-JC-B', description: 'Customer invoice',
    invoice_date: '2026-11-05', due_date: '2027-12-31', amount: 3000})).invoice_id;
  await api('payables?ledger=' + ledger, {
    op_id: op(), party: 'Synthetic supplier', reference: 'BILL-JC', description: 'Supplier bill',
    invoice_date: '2026-11-06', due_date: '2026-12-06', amount: 1200});
  const jBeforeUI = await journals();
  const originalB = jBeforeUI.journals.find(j => j.source_id === invB);
  assert.ok(originalB && jBeforeUI.journals.some(j => j.source_kind === 'bill'));
  const registerBeforeUI = await api('ledger/' + ledger);

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('dialog', dialog => dialog.accept());

    await page.goto(base + '/?view=ledger&id=' + ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name: 'Journal Corrections', exact: true}).click();
    await page.getByText('JOURNAL CORRECTIONS', {exact: true}).waitFor();
    await page.locator('.qp-journal-correction').waitFor();
    await page.getByText('Disposable Journal Correction', {exact: false}).first().waitFor();
    // Corrected journal is flagged; reversals and corrected journals cannot be reversed again.
    assert.ok(await page.locator('.qp-jc-corrected').count() >= 1, 'corrected journal is visually flagged');
    // The corrected journal and any reversals must have a disabled Reverse action.
    assert.ok(await page.locator('[data-ac-reverse][disabled]').count() >= 1,
      'a corrected journal cannot be reversed again');
    const reversible = page.locator('[data-ac-reverse]:not([disabled])');
    assert.ok(await reversible.count() >= 1, 'an uncorrected journal offers an enabled Reverse action');
    await page.screenshot({path: path.join(root, 'journal-correction.png'), animations: 'disabled'});

    // Reverse one uncorrected journal through the sheet.
    await reversible.first().click();
    await page.getByRole('dialog').waitFor();
    await page.getByText('Reverse this journal', {exact: true}).waitFor();
    await page.locator('#jcReason').fill('UI check: wrong posting account');
    await page.getByRole('button', {name: 'Post reviewed reversal', exact: true}).click();
    await page.getByText('Reviewed reversal posted; original journal unchanged', {exact: false}).waitFor();
    await page.locator('.qp-journal-correction').waitFor();
    // The list redraws after the toast: wait for it (up to 30 s) instead of counting the old list.
    await page.waitForFunction(() => document.querySelectorAll('.qp-jc-corrected').length >= 2, null, {timeout: 30000}).catch(() => {});
    assert.ok(await page.locator('.qp-jc-corrected').count() >= 2,
      'a second journal is now flagged corrected after the UI reversal');

    const jAfterUI = await journals();
    assert.equal(jAfterUI.journals.filter(j => j.source_kind === 'journal_reversal').length, 2,
      'exactly one API reversal and one UI reversal exist');
    assert.ok(jAfterUI.journals.filter(j => j.needs_review).length >= 2);
    assert.deepEqual(await api('ledger/' + ledger), registerBeforeUI,
      'reversing journals never changes the expense register');

    await page.setViewportSize({width: 480, height: 620});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), 0,
      'the journal correction screen has no horizontal page overflow at 480px');

    assert.deepEqual(errors, []);
    console.log('PASS Edge Journal Correction UI: exact journal lines, compensating reversal, review flag, '
      + 'original untouched, account ledger reconciles to zero, register-menu reachability, '
      + 'sheet reversal, no-register-change and narrow-window layout');
  } finally { await browser.close(); }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
