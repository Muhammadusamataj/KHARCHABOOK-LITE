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
  const sourceGl = await gl('GL Bank A','1190');
  const source = await api('cashbank/accounts?ledger='+ledger,{
    reference:'BANK-A', name:'Bank A', account_type:'bank', account_id:sourceGl});
  const target = await api('cashbank/accounts?ledger='+ledger,{
    reference:'BANK-B', name:'Bank B', account_type:'bank', account_id:await gl('GL Bank B','1191')});

  // Two distinct reviewed postings have the same date, amount and direction.
  const firstTransfer = await api('cashbank/transfers?ledger='+ledger,{
    op_id:op(), from_account_id:source.id, to_account_id:target.id,
    amount:2500, transfer_date:'2026-11-15', reference:'TR-A', description:'First reserve transfer'});
  const secondTransfer = await api('cashbank/transfers?ledger='+ledger,{
    op_id:op(), from_account_id:source.id, to_account_id:target.id,
    amount:2500, transfer_date:'2026-11-15', reference:'TR-B', description:'Second reserve transfer'});
  const report = () => api('bankrecon/report?ledger='+ledger+'&account_id='+source.id);
  const bankLedger = () => api('accounting/ledger?ledger_id='+ledger+'&account_id='+sourceGl);
  const posted = await bankLedger();
  const postedReport = await report();
  assert.equal(postedReport.summary.book_money_out,5000);
  assert.equal(postedReport.account.balance,-5000);
  assert.equal(posted.closing,-5000);
  assert.equal(posted.rows.length,2);
  const firstPosting = postedReport.book_lines.find(row=>row.source_id===firstTransfer.transfer_id);
  const selectedPosting = postedReport.book_lines.find(row=>row.source_id===secondTransfer.transfer_id);
  assert.ok(firstPosting && selectedPosting);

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
    const openReport = async () => {
      await page.locator('[data-action="ledger-menu"]').click();
      await page.getByRole('menuitem',{name:'Bank Reconciliation',exact:true}).click();
    };
    await openReport();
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
    const ambiguous = await report();
    assert.equal(ambiguous.summary.uncleared_statement_lines,1);
    assert.equal(ambiguous.statement_lines[0].matched_journal_line_id,null);
    assert.equal(await shell.getByText('One exact match',{exact:true}).count(),0);
    assert.deepEqual(await api('ledger/'+ledger),before,'recording a statement never becomes an expense');
    await page.screenshot({path:path.join(root,'statement-uncleared.png'),animations:'disabled'});

    await shell.getByRole('button',{name:'Clear',exact:true}).click();
    const clear = dialog('Clear statement line');
    const choices = clear.locator('[data-exact="1"]');
    await choices.nth(1).waitFor();
    const shown = await choices.evaluateAll(nodes=>nodes.map(node=>node.dataset.post));
    assert.deepEqual(shown.sort(),[firstPosting.journal_line_id,selectedPosting.journal_line_id].sort());
    await clear.getByRole('button',{name:'Cancel',exact:true}).click();
    await shell.getByText('Transfer to reserve',{exact:false}).waitFor();
    assert.deepEqual(await report(),ambiguous,'opening and cancelling must leave ambiguity unresolved');
    await page.keyboard.press('Escape');
    await shell.waitFor({state:'hidden'});
    await openReport();
    await shell.getByText('Transfer to reserve',{exact:false}).waitFor();
    assert.deepEqual(await report(),ambiguous,'reopening must not choose a candidate');
    await shell.getByRole('button',{name:'Clear',exact:true}).click();
    await clear.locator(`[data-post="${selectedPosting.journal_line_id}"]`).click();
    await shell.locator('.qp-br-line-item .qp-br-actions > span',{hasText:'Cleared'}).waitFor();
    const matched = await report();
    const cleared = matched.summary;
    assert.equal(matched.statement_lines[0].matched_journal_line_id,selectedPosting.journal_line_id);
    assert.equal(matched.book_lines.find(row=>row.journal_line_id===firstPosting.journal_line_id).cleared,false);
    assert.equal(matched.account.balance,postedReport.account.balance);
    assert.equal(cleared.matched_statement_out,2500,'statement line cleared against the reviewed posting');
    assert.equal(cleared.uncleared_statement_lines,0);
    assert.equal(cleared.unmatched_book_lines,1);
    assert.equal(cleared.unexplained_difference,2500,'second book posting remains unmatched');
    assert.deepEqual(await api('ledger/'+ledger),before,'clearing never becomes an expense');
    await page.keyboard.press('Escape');
    await shell.waitFor({state:'hidden'});
    await openReport();
    await shell.getByRole('button',{name:'Reverse clearing',exact:true}).waitFor();
    assert.deepEqual(await report(),matched);
    assert.deepEqual(await bankLedger(),posted);
    assert.deepEqual(await api('ledger/'+ledger),before);
    console.log('PASS ambiguous Rs 2,500: two exact candidates, no automatic match, only the selected posting cleared; reopen preserved both postings and the Rs -5,000 bank balance.');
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
