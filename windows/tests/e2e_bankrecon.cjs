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
  const ledger = (await api('ledgers',{name:'Disposable Bank Recon Plot',type:'plot',opening:1000})).id;
  const before = await api('ledger/'+ledger);

  const gl = async (name, code) => (await api('accounting/accounts',{
    op_id:op(), name, account_type:'asset', code, grouping:0})).id;
  const source = await api('cashbank/accounts?ledger='+ledger,{
    reference:'BANK-A', name:'Bank A', account_type:'bank', account_id:await gl('GL Bank A','1190')});
  const target = await api('cashbank/accounts?ledger='+ledger,{
    reference:'BANK-B', name:'Bank B', account_type:'bank', account_id:await gl('GL Bank B','1191')});

  // A reviewed transfer posts the book lines that the statement will clear against.
  await api('cashbank/transfers?ledger='+ledger,{
    op_id:op(), from_account_id:source.id, to_account_id:target.id,
    amount:2500, transfer_date:'2026-11-15', reference:'TR-BR', description:'Move to reserve account'});
  const report = () => api('bankrecon/report?ledger='+ledger+'&account_id='+source.id);
  assert.equal((await report()).summary.book_money_out,2500,'book side has the reviewed posting');

  const browser = await chromium.launch({channel:'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('dialog',dialog=>dialog.accept());
    const button = (name) => page.getByRole('button',{name,exact:true});
    const dialog = (name) => page.getByRole('dialog',{name,exact:true});

    await page.goto(base+'/?view=ledger&id='+ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem',{name:'Bank Reconciliation',exact:true}).click();
    const shell = dialog('Bank Reconciliation');
    await shell.getByText('No statement lines recorded',{exact:false}).waitFor();
    await button('Record statement lines').click();

    const capture = dialog('Record bank statement');
    await capture.locator('#brStatementRef').fill('November 2026');
    await capture.locator('#brAmount0').fill('2500');
    await capture.locator('#brDesc0').fill('Transfer to reserve');
    await capture.locator('#brDir0').selectOption('money_out');
    await button('Save statement lines').click();
    await shell.getByText('Transfer to reserve',{exact:false}).waitFor();
    await shell.locator('.qp-br-line-item .qp-br-actions > span',{hasText:'Uncleared'}).waitFor();
    assert.equal((await report()).summary.uncleared_statement_lines,1);
    assert.deepEqual(await api('ledger/'+ledger),before,'recording a statement never becomes an expense');
    await page.screenshot({path:path.join(root,'statement-uncleared.png'),animations:'disabled'});

    await shell.getByRole('button',{name:'Clear',exact:true}).click();
    const clear = dialog('Clear statement line');
    await clear.locator('[data-exact="1"]').first().click();
    await shell.locator('.qp-br-line-item .qp-br-actions > span',{hasText:'Cleared'}).waitFor();
    const cleared = (await report()).summary;
    assert.equal(cleared.matched_statement_out,2500,'statement line cleared against the reviewed posting');
    assert.equal(cleared.uncleared_statement_lines,0);
    assert.equal(cleared.unexplained_difference,0,'statement and book net movements now agree');
    assert.deepEqual(await api('ledger/'+ledger),before,'clearing never becomes an expense');
    await page.screenshot({path:path.join(root,'statement-cleared.png'),animations:'disabled'});

    await shell.getByRole('button',{name:'Reverse clearing',exact:true}).click();
    await shell.locator('.qp-br-line-item .qp-br-actions > span',{hasText:'Uncleared'}).waitFor();
    assert.equal((await report()).summary.uncleared_statement_lines,1,'reverse returns the line to uncleared');
    assert.deepEqual(await api('ledger/'+ledger),before,'reversing a clearing never becomes an expense');

    await shell.getByRole('button',{name:'Archive',exact:true}).click();
    await shell.getByText('No statement lines recorded',{exact:false}).waitFor();
    assert.equal((await report()).summary.uncleared_statement_lines,0);
    assert.deepEqual(await api('ledger/'+ledger),before,'archiving never becomes an expense');

    await page.setViewportSize({width:480,height:620});
    await page.evaluate(() => Promise.all(document.getAnimations().filter(a => a.effect && a.effect.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => {})))); // let narrow-layout sheet animations settle
    assert.equal(await dialog('Bank Reconciliation').evaluate(el=>el.scrollWidth-el.clientWidth),0);
    const imp = await button('Record statement lines').boundingBox();
    assert(imp && imp.y+imp.height<=620,'Primary action should stay reachable');

    const saved = await api('backup/save',{folder:path.join(root,'backups')});
    await page.goto(base);
    await page.evaluate(backup=>window.KB.startRestore({path:backup}),saved.path);
    assert(await page.locator('#rsBankRecon').isVisible());
    assert(!await page.locator('#rsBankRecon').isChecked());
    await page.check('#rsBankRecon');
    await page.click('#rsGo');
    await page.getByRole('heading',{name:'Merge complete'}).waitFor();
    assert(await page.getByText('Bank statement lines already here',{exact:true}).isVisible());
    assert.deepEqual(errors,[]);
    console.log('PASS Edge Bank Reconciliation UI: statement capture, exact clearing, reverse, archive, '
      +'no-expense guarantee, narrow-window reachability and opt-in Merge');
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
