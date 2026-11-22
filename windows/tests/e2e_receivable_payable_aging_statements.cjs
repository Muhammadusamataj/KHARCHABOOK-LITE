'use strict';
// Feature 2: receivable/payable aging and statements (read-only/derived, no schema changes).
// Disposable loopback DB only.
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
  if (!response.ok) throw new Error(route + ' HTTP ' + response.status + ' ' + text);
  return data;
}

function isoDays(delta) {
  const d = new Date('2026-11-20T00:00:00Z');
  d.setUTCDate(d.getUTCDate() + delta);
  return d.toISOString().slice(0, 10);
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers', {name: 'Synthetic Aging Plot', type: 'plot', opening: 0})).id;
  const state = await api('accounting/state');
  const expenseAcct = state.accounts.find(a => a.account_type === 'expense' && a.name === 'Construction Material')
    || state.accounts.find(a => a.account_type === 'expense' && a.grouping === 0);
  const incomeAcct = state.accounts.find(a => a.system_key === 'other_income')
    || state.accounts.find(a => a.account_type === 'income' && a.name === 'Other Income (reviewed)');
  assert(expenseAcct && incomeAcct, 'need expense and income accounts');

  const supplier = (await api('accounting/parties', {op_id: op(), name: 'Synthetic Supplier Aging'}));
  await api('accounting/parties/link', {op_id: op(), source_value: 'Aging supplier', party_id: supplier.id});
  const customer = (await api('accounting/parties', {op_id: op(), name: 'Synthetic Customer Aging'}));
  await api('accounting/parties/link', {op_id: op(), source_value: 'Aging customer', party_id: customer.id});

  // Payables: 0-30, 31-60, 61-90, 90+, no due, future, needs_review(not aged), paid excluded
  const pb = (due, ref, amount, extra={}) => api('payables?ledger=' + ledger, Object.assign({
    op_id: op(), party: 'Aging supplier', reference: ref, description: 'Bill ' + ref,
    invoice_date: '2026-01-01', amount, account_id: expenseAcct.id
  }, due === false ? {} : {due_date: due}, extra));
  await pb(isoDays(-5), 'PB0', 1000);
  await pb(isoDays(-31), 'PB31', 2000);
  await pb(isoDays(-61), 'PB61', 3000);
  await pb(isoDays(-91), 'PB90', 4000);
  await pb(false, 'PBNODUE', 500);
  await pb(isoDays(10), 'PBFUT', 600);
  const paidBill = await pb(isoDays(-10), 'PBPAID', 700);
  const pexp = await api('expenses', {op_id: op(), ledger_id: ledger, date: '2026-11-10', description: 'Pay PBPAID', amount: 700});
  await api('payables/settle?ledger=' + ledger, {op_id: op(), bill_id: paidBill.bill_id, expense_id: pexp.id});
  const reviewBill = await pb(isoDays(-10), 'PBREV', 900);
  const revExp = await api('expenses', {op_id: op(), ledger_id: ledger, date: '2026-11-10', description: 'Temp PBREV', amount: 300});
  await api('payables/settle?ledger=' + ledger, {op_id: op(), bill_id: reviewBill.bill_id, expense_id: revExp.id});
  await fetch(base + '/api/expense/' + revExp.id, {method: 'DELETE', headers: {'X-KB': '1'}}); // missing link -> needs review (not aged)

  // Receivables
  const ri = (due, ref, amount, extra={}) => api('receivables?ledger=' + ledger, Object.assign({
    op_id: op(), party: 'Aging customer', reference: ref, description: 'Invoice ' + ref,
    invoice_date: '2026-01-01', amount, income_account_id: incomeAcct.id
  }, due === false ? {} : {due_date: due}, extra));
  await ri(isoDays(-5), 'RI0', 1000);
  await ri(isoDays(-31), 'RI31', 2000);
  await ri(isoDays(-61), 'RI61', 3000);
  await ri(isoDays(-91), 'RI90', 4000);
  await ri(false, 'RINODUE', 500);
  await ri(isoDays(10), 'RIFUT', 600);
  const paidInv = await ri(isoDays(-10), 'RIPAID', 700);
  await api('receivables/settle?ledger=' + ledger, {op_id: op(), invoice_id: paidInv.invoice_id, receipt_date: '2026-11-12', amount: 700, reference: 'RCP-PAID'});
  await ri(isoDays(-10), 'RIREV', 900, {income_account_id: null}); // needs review

  // API sanity: aging totals exclude needs_review from buckets total and exclude paid
  const pAging = await api('payables/aging?ledger=' + ledger);
  assert.equal(pAging.total_outstanding, 11100, 'payable total excludes needs_review/paid');
  assert.equal(pAging.total_count, 7);
  const rAging = await api('receivables/aging?ledger=' + ledger);
  assert.equal(rAging.total_outstanding, 11100, 'receivable total excludes needs_review/paid');
  assert.equal(rAging.total_count, 7);

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce', colorScheme: 'light'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));

    const openList = async (kind) => {
      await page.goto(base + '/?view=ledger&id=' + ledger);
      await page.locator('[data-action="ledger-menu"]').click();
      await page.getByRole('menuitem', {name: kind, exact: true}).click();
      await page.getByRole('dialog', {name: kind, exact: true}).waitFor();
    };

    // Payables aging list
    await openList('Payables');
    await page.getByText('Outstanding by age').first().waitFor();
    await page.getByText('Bills with no due date or needing review are shown separately, not guessed.').first().waitFor();
    await page.getByText('Total outstanding:').first().waitFor();
    await page.getByText('needs review shown separately').first().waitFor();
    // Statement section present for reviewed/linked supplier
    await page.getByText('Supplier statement').first().waitFor();
    await page.locator('#payablesStatementParty').waitFor();
    await page.screenshot({path: path.join(root, 'payables-aging-light-1280.png'), animations: 'disabled'});
    await page.keyboard.press('Escape');

    // Receivables aging list
    await openList('Receivables');
    await page.getByText('Outstanding by age').first().waitFor();
    await page.getByText('Invoices with no due date or needing review are shown separately, not guessed.').first().waitFor();
    await page.getByText('Customer statement').first().waitFor();
    await page.locator('#receivablesStatementParty').waitFor();
    await page.screenshot({path: path.join(root, 'receivables-aging-light-1280.png'), animations: 'disabled'});

    // Dark mode 1280 (receivables dialog context still fine; capture receivables)
    await page.emulateMedia({colorScheme: 'dark'});
    await page.screenshot({path: path.join(root, 'receivables-aging-dark-1280.png'), animations: 'disabled'});
    await page.keyboard.press('Escape');

    // Narrow 480 light - payables
    await page.emulateMedia({colorScheme: 'light'});
    await page.setViewportSize({width: 480, height: 760});
    await openList('Payables');
    await page.getByText('Outstanding by age').first().waitFor();
    let overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 2, 'no horizontal overflow at 480px payables aging: ' + overflow);
    await page.screenshot({path: path.join(root, 'payables-aging-light-480.png'), animations: 'disabled'});
    await page.keyboard.press('Escape');

    // Narrow 480 dark - receivables
    await page.emulateMedia({colorScheme: 'dark'});
    await openList('Receivables');
    await page.getByText('Outstanding by age').first().waitFor();
    overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 2, 'no horizontal overflow at 480px receivables aging: ' + overflow);
    await page.screenshot({path: path.join(root, 'receivables-aging-dark-480.png'), animations: 'disabled'});

    assert.deepEqual(errors, [], 'page errors: ' + errors.join('; '));
  } finally {
    await browser.close();
  }
  console.log('PASS receivable/payable aging and statements: buckets, needs-review/no-due separate, totals, statement UI, 1280/480 light+dark');
}

run().catch(err => { console.error(err); process.exit(1); });
