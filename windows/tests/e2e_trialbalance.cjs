'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE==='1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);

const op = () => crypto.randomUUID().replaceAll('-','');
async function api(route, body) {
  const response = await fetch(base+'/api/'+route,{method:body===undefined?'GET':'POST',
    headers:{'X-KB':'1','Content-Type':'application/json'},body:JSON.stringify(body)});
  assert.ok(response.ok,route+' HTTP '+response.status+(response.ok?'':' '+await response.text()));
  return response.json();
}

async function run() {
  assert.equal((await api('info')).db,process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers',{name:'Disposable Trial Balance Plot',type:'plot',opening:1000})).id;
  const before = await api('ledger/'+ledger);

  const gl = async (name, code) => (await api('accounting/accounts',{
    op_id:op(), name, account_type:'asset', code, grouping:0})).id;
  const source = await api('cashbank/accounts?ledger='+ledger,{
    reference:'BANK-A', name:'Bank A', account_type:'bank', account_id:await gl('GL Bank A','1190')});
  const target = await api('cashbank/accounts?ledger='+ledger,{
    reference:'BANK-B', name:'Bank B', account_type:'bank', account_id:await gl('GL Bank B','1191')});

  const report = () => api('accounting/trial-balance?from=2026-11-01&to=2026-11-30');
  await api('cashbank/transfers?ledger='+ledger,{
    op_id:op(), from_account_id:source.id, to_account_id:target.id,
    amount:2500, transfer_date:'2026-11-15', reference:'TR-TB', description:'Move to reserve account'});
  await api('payables?ledger='+ledger,{
    op_id:op(), party:'Trial Suppliers', reference:'INV-TB',
    description:'Material invoice', invoice_date:'2026-11-10', amount:1000});

  const data = await report();
  assert.equal(data.balanced,true,'every journal balances');
  assert.equal(data.totals.debit,3500,'one 2500 transfer plus one 1000 bill');
  assert.equal(data.totals.credit,3500);
  assert.equal(data.totals.difference,0);

  // A raw register expense does not create a trial-balance figure.
  await api('expenses',{ledger_id:ledger,date:'2026-11-12',description:'Register bricks',
    amount:900,voucher:'V-TB',category:'Material'});
  const afterExpense = await api('ledger/'+ledger);
  assert.equal(afterExpense.expenses,900,'the register expense was captured normally');
  assert.equal((await report()).totals.debit,3500,'expense register totals are never inferred');
  assert.deepEqual(await api('ledger/'+ledger),afterExpense,'the report never changes the register view');

  const browser = await chromium.launch({channel:'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('dialog',dialog=>dialog.accept());
    const button = (name) => page.getByRole('button',{name,exact:true});

    // Reach the Trial Balance tab from the register menu (narrow-window aware).
    await page.goto(base+'/?view=ledger&id='+ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem',{name:'Trial Balance',exact:true}).click();
    await page.getByText('TRIAL BALANCE',{exact:true}).waitFor();
    await page.getByText('Balanced',{exact:true}).waitFor();
    await page.locator('.qp-trial-balance').waitFor();
    await page.screenshot({path:path.join(root,'trial-balance.png'),animations:'disabled'});

    // The date filters can be applied and reset without posting anything.
    await page.locator('#acFrom').fill('2026-11-01');
    await page.locator('#acTo').fill('2026-11-30');
    await button('Apply').click();
    await page.getByText('TRIAL BALANCE',{exact:true}).waitFor();
    assert.equal((await api('accounting/trial-balance?from=2026-11-01&to=2026-11-30')).totals.debit,3500);
    assert.deepEqual(await api('ledger/'+ledger),afterExpense,'applying the report never changes register expenses');

    await page.setViewportSize({width:480,height:620});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth),0,
      'the trial balance screen has no horizontal page overflow at 480px');

    assert.deepEqual(errors,[]);
    console.log('PASS Edge Trial Balance UI: journal-sourced balanced report, register-menu reachability, '
      +'period filters, no-expense guarantee and narrow-window layout');
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
