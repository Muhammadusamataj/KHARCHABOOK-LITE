'use strict';
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const root = process.env.QP_URL;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(root || ''));

async function api(path, data) {
  const result = await fetch(root + '/api/' + path, {
    method: data ? 'POST' : 'GET',
    headers: {'X-KB':'1', 'Content-Type':'application/json'},
    body: data ? JSON.stringify(data) : undefined,
  });
  assert(result.ok, path + ' ' + result.status);
  return result.headers.get('content-type')?.includes('json')
    ? result.json() : Buffer.from(await result.arrayBuffer());
}
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

async function main() {
  const {id:ledger} = await api('ledgers', {name:'Synthetic project tools',type:'plot',opening:10000});
  const expense = await api('expenses', {ledger_id:ledger,description:'Synthetic contractor advance',date:'2026-11-12',voucher:'V41',amount:5000});
  const before = await api('ledger/' + ledger);
  const browser = await chromium.launch({channel:'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.setDefaultTimeout(30000);
    const el = selector => page.locator(selector);
    const close = title => el('[aria-labelledby="' + title + '"] .sheet-foot [data-close]').click();
    const action = async name => {
      await el('[data-action="ledger-menu"]').click();
      await el('[data-m="' + name + '"]').click();
    };

    await page.goto(root + '/?view=attention');
    await el('[data-attention-ledger="' + ledger + '"]').click();
    await el('#attentionKind').selectOption('Missing Receipts');
    await el('#attentionRows').getByRole('button',{name:'Add receipt',exact:true}).click();
    assert.equal(await el('#exDesc').inputValue(), 'Synthetic contractor advance');
    assert.equal(await el('#exVch').inputValue(), 'V41');
    await page.waitForFunction(() => document.activeElement?.matches('#exAtt [data-open-picker="files"]'));
    await close('exTitle');
    console.log('PASS Needs Attention opens the correct expense and focuses Add Receipt without opening a register first');

    await page.goto(root + '/?view=ledger&id=' + ledger);
    await action('budget');
    await el('#projectBudget').fill('60000');
    await el('#projectBudgetForm button[type="submit"]').click();
    await el('#projectBudgetSummary').getByText('Rs 45,000',{exact:true}).waitFor();
    assert.match(await el('#projectBudgetSummary').innerText(), /Rs 15,000/);
    await el('#budgetForm').locator('..').locator('summary').click();
    await el('#budgetPhase').fill('Foundation');
    await el('#budgetAmount').fill('7000');
    await el('#budgetForm button[type="submit"]').click();
    await el('#budgetRows').getByText('Foundation',{exact:true}).waitFor();
    await close('budgetTitle');
    console.log('PASS project target and category assumptions with Rs 15,000 actual and Rs 45,000 remaining');

    await action('contractors');
    await el('#contractorName').fill('Synthetic builder');
    await el('#contractorPhase').fill('Foundation');
    await el('#contractorAgreed').fill('45000');
    await el('#contractorDiscountMode').selectOption('fixed');
    await el('#contractorDiscountValue').fill('1000');
    await el('#contractorSearch').fill('V41');
    await el('[data-payment="' + expense.id + '"]').selectOption('advance');
    await el('#contractorForm button[type="submit"]').click();
    await el('#contractorSummary').getByText('Rs 39,000',{exact:true}).waitFor();
    assert.match(await el('#contractorSummary').innerText(), /Includes advances\s+Rs 5,000/);
    await close('contractorTitle');
    console.log('PASS discounted contractor agreement links the existing Rs 5,000 advance without another expense');

    await el('[data-action="register-work-menu"]').click(); await el('.menu [data-action="construction-schedule"]').click();
    await el('#scNew').click();
    await el('#scTitle').fill('Foundation milestone');
    await el('#scTargetKind').selectOption('month');
    await el('#scTargetMonth').fill('2026-12');
    await el('#scMilestone button[type="submit"]').click();
    await el('[data-schedule-view]').click();
    await el('#scAddProgress').click();
    await el('#scPercent').fill('45');
    await el('#scDescription').fill('Synthetic site progress');
    await el('#scPhotos').setInputFiles(process.env.QP_RECEIPT);
    await el('#scSaveProgress').click();
    await el('#scEntries').getByText(/45% · Synthetic site progress/).waitFor();
    await el('[data-entry-photos]').getByText('View Photos (1)').waitFor();
    await close('scheduleTitle');
    console.log('PASS month-only milestone, daily progress and site photo attachment');

    await action('project-file');
    await el('#pfFormTitle').click();
    await el('#pfDocTitle').fill('Synthetic supporting document');
    await el('#pfUpload').setInputFiles(process.env.QP_RECEIPT);
    await el('#pfSave').click();
    await el('#pfDocRows').getByText('Synthetic supporting document',{exact:true}).waitFor();
    const projectFile = await api('project-file?ledger=' + ledger);
    const document = projectFile.documents.find(row => row.title === 'Synthetic supporting document');
    assert(document && !document.expense_id);
    assert.equal(sha(await api('attachment/' + document.attachment.id)), sha(readFileSync(process.env.QP_RECEIPT)));
    const after = await api('ledger/' + ledger);
    assert.deepEqual(after.items,before.items);
    assert.equal(after.total,before.total);
    assert.deepEqual(errors, []);
    console.log('PASS independent supporting document keeps its SHA-256, ledger rows and total');
  } finally {
    await browser.close();
  }
}
main().catch(error => {console.error(error);process.exitCode = 1;});
