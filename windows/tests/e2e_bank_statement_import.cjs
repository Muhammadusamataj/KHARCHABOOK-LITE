'use strict';
// Feature 3: bank statement CSV import into existing bank reconciliation.
// Evidence-only: preview, column mapping, confirm, duplicate-safe; never posts to books.
const assert = require('node:assert/strict');
const fs = require('node:fs');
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
  if (!response.ok) throw new Error(route + ' HTTP ' + response.status + ' ' + text);
  return data;
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers', {name: 'Synthetic Statement Import Plot', type: 'plot', opening: 1000})).id;
  const before = await api('ledger/' + ledger);

  // Reviewed bank account (no auto-posting path involved; import creates evidence lines only)
  const gl = await api('accounting/accounts', {op_id: op(), name: 'GL Bank Import', account_type: 'asset', code: '1194', grouping: 0});
  const account = await api('cashbank/accounts?ledger=' + ledger, {
    reference: 'BANK-S', name: 'Statement Bank', account_type: 'bank', account_id: gl.id
  });

  // Pre-existing statement line to exercise duplicate detection (same date/amount/direction/ref)
  await api('bankrecon/statements?ledger=' + ledger, {
    op_id: op(), account_id: account.id, statement_ref: 'Prior',
    lines: [{statement_date: '2026-11-01', description: 'Salary deposit', reference: 'S1', amount: 5000, direction: 'money_in'}]
  });

  // CSV with: possible duplicate of existing (row 2), new money-in (row 3), new money-out (row 4),
  // repeated in-file duplicate/review (row 5), invalid row (row 6). Dates are DMY.
  const csvPath = path.join(root, 'bank-statement.csv');
  const csv = [
    'Date,Description,Money in,Money out,Reference',
    '01/11/2026,Salary deposit,5000,,S1',
    '03/11/2026,Client transfer,1200,,C1',
    '04/11/2026,Stationery,,300,X1',
    '04/11/2026,Stationery,,300,X1',
    'bad-date,Broken line,abc,,'
  ].join('\n') + '\n';
  fs.writeFileSync(csvPath, csv, 'utf8');

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce', colorScheme: 'light'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    page.on('dialog', dialog => dialog.accept());
    const button = (name) => page.getByRole('button', {name, exact: true});
    const dialog = (name) => page.getByRole('dialog', {name, exact: true});
    const recon = () => dialog('Bank Reconciliation');

    await page.goto(base + '/?view=ledger&id=' + ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name: 'Bank Reconciliation', exact: true}).click();
    await recon().getByText('Bank statement lines', {exact: false}).waitFor();
    await recon().getByText('Salary deposit').first().waitFor(); // pre-existing line visible

    // Open file import flow
    await button('Import statement file').click();
    const pick = dialog('Import bank statement');
    await pick.locator('#brStmtFile').setInputFiles(csvPath);

    // Step 2: preview/mapping/confirm (duplicate-safe, evidence-only)
    const imp = dialog('Import bank statement');
    await imp.getByText('Map columns, preview, and confirm').waitFor();
    await imp.locator('#brStmtDateOrder').selectOption('dmy');
    await imp.locator('#brStmtCounts').getByText(/Possible duplicate \/ review/).waitFor();
    await imp.locator('#brStmtCounts').getByText(/Invalid/).waitFor();
    await imp.getByText('Compare', {exact: false}).first().waitFor(); // candidate comparison for possible duplicate of existing
    await imp.locator('#brStmtRows tr').first().waitFor();
    await page.screenshot({path: path.join(root, 'import-preview-light-1280.png'), animations: 'disabled'});
    await page.emulateMedia({colorScheme: 'dark'});
    await page.screenshot({path: path.join(root, 'import-preview-dark-1280.png'), animations: 'disabled'});
    await page.emulateMedia({colorScheme: 'light'});

    // Safe new row(s) are auto-selected; flagged/possible-duplicate rows require explicit review and invalid rows cannot be selected.
    // Confirm review of flagged rows and import currently selected safe row(s) only (evidence only, no auto-post/match).
    await imp.locator('#brStmtReviewed').check();
    await imp.locator('#brStmtGo').click();

    // After apply, reconciliation view reopens with imported uncleared evidence lines
    await imp.waitFor({state: 'hidden', timeout: 15000}).catch(() => {});
    await recon().getByText('Client transfer').first().waitFor({timeout: 15000});
    await page.screenshot({path: path.join(root, 'after-import-light-1280.png'), animations: 'disabled'});
    await page.emulateMedia({colorScheme: 'dark'});
    await page.screenshot({path: path.join(root, 'after-import-dark-1280.png'), animations: 'disabled'});
    await page.emulateMedia({colorScheme: 'light'});

    // No register expense/journal changes from importing evidence
    const after = await api('ledger/' + ledger);
    assert.deepEqual(after, before, 'importing statement evidence never changes register expenses');
    const report = await api('bankrecon/report?ledger=' + ledger + '&account_id=' + account.id);
    assert.ok((report.summary.uncleared_statement_lines || 0) >= 2, 'imported line(s) are uncleared evidence');

    await recon().locator('[data-close]').first().click();

    // Narrow 480: after-import shell + preview (light/dark)
    await page.setViewportSize({width: 480, height: 760});
    await page.goto(base + '/?view=ledger&id=' + ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name: 'Bank Reconciliation', exact: true}).click();
    await recon().getByText('Bank statement lines', {exact: false}).waitFor();
    await recon().getByText('Client transfer').first().waitFor();
    await page.screenshot({path: path.join(root, 'after-import-light-480.png'), animations: 'disabled'});
    await page.emulateMedia({colorScheme: 'dark'});
    let overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 2, 'no horizontal overflow at 480px recon: ' + overflow);
    await page.screenshot({path: path.join(root, 'after-import-dark-480.png'), animations: 'disabled'});
    await page.emulateMedia({colorScheme: 'light'});

    await button('Import statement file').click();
    const pick2 = dialog('Import bank statement');
    await pick2.locator('#brStmtFile').setInputFiles(csvPath);
    const imp2 = dialog('Import bank statement');
    await imp2.getByText('Map columns, preview, and confirm').waitFor();
    await imp2.locator('#brStmtDateOrder').selectOption('dmy');
    await imp2.locator('#brStmtCounts').getByText(/Invalid/).waitFor();
    overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 2, 'no horizontal overflow at 480px import preview: ' + overflow);
    await page.screenshot({path: path.join(root, 'import-preview-light-480.png'), animations: 'disabled'});
    await page.emulateMedia({colorScheme: 'dark'});
    await page.screenshot({path: path.join(root, 'import-preview-dark-480.png'), animations: 'disabled'});

    assert.deepEqual(errors, [], 'page errors: ' + errors.join('; '));
  } finally {
    await browser.close();
  }
  console.log('PASS bank statement CSV import: preview/mapping, duplicate flags/review, evidence-only import, no posting, 1280/480 light+dark');
}

run().catch(err => { console.error(err); process.exit(1); });
