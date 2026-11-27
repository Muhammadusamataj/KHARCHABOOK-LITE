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
  const ledger = (await api('ledgers',{name:'Disposable Cash Bank Plot',type:'plot',opening:1000})).id;
  const before = await api('ledger/'+ledger);

  // Two reviewed cash/bank accounts, each on its own asset GL account.
  const gl = async (name, code) => (await api('accounting/accounts',{
    op_id:op(), name, account_type:'asset', code, grouping:0})).id;
  const source = await api('cashbank/accounts?ledger='+ledger,{
    reference:'BANK-A', name:'Bank A', account_type:'bank', account_id:await gl('GL Bank A','1190')});
  const target = await api('cashbank/accounts?ledger='+ledger,{
    reference:'BANK-B', name:'Bank B', account_type:'bank', account_id:await gl('GL Bank B','1191')});

  const balances = async () => {
    const rows = (await api('cashbank/accounts?ledger='+ledger)).items;
    return {a:rows.find(r=>r.id===source.id).balance, b:rows.find(r=>r.id===target.id).balance};
  };
  assert.deepEqual(await balances(),{a:0,b:0});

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
    await page.getByRole('menuitem',{name:'Cash & Bank',exact:true}).click();
    await dialog('Cash & Bank').getByText('BANK-A',{exact:false}).waitFor();
    await button('New transfer').click();
    // 2026-11-27 review: the first account was missing from "To", so it could never receive money.
    assert.deepEqual(await page.locator('#cbTo option').evaluateAll(o=>o.map(x=>x.value)).then(v=>v.includes(source.id)&&v.includes(target.id)),true);
    assert.equal(await page.locator('#cbTo').inputValue(),target.id,'a different account is chosen by default');
    await page.selectOption('#cbFrom',source.id);
    await page.selectOption('#cbTo',target.id);
    await page.fill('#cbAmount','2500');
    await page.fill('#cbDate','2026-11-15');
    await page.fill('#cbDescription','Move to reserve account');
    await button('Save transfer').click();
    await dialog('Cash/bank transfer').getByText('Active',{exact:true}).waitFor();
    assert.deepEqual(await balances(),{a:-2500,b:2500},'transfer moves money between accounts');
    assert.deepEqual(await api('ledger/'+ledger),before,'a transfer never becomes an expense');
    await page.screenshot({path:path.join(root,'transfer-active.png'),animations:'disabled'});

    await button('Reverse transfer').click();
    await dialog('Cash/bank transfer').getByText('Reversed',{exact:true}).waitFor();
    assert.deepEqual(await balances(),{a:0,b:0},'reversal restores both balances');
    assert.deepEqual(await api('ledger/'+ledger),before,'a reversal never becomes an expense');
    await page.screenshot({path:path.join(root,'transfer-reversed.png'),animations:'disabled'});

    await button('Archive transfer').click();
    await dialog('Cash/bank transfer').getByText('Archived',{exact:true}).waitFor();
    assert.deepEqual(await api('ledger/'+ledger),before,'an archive never becomes an expense');

    await page.setViewportSize({width:480,height:620});
    await page.evaluate(() => Promise.all(document.getAnimations().filter(a => a.effect && a.effect.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => {})))); // let narrow-layout sheet animations settle
    const shell = dialog('Cash/bank transfer');
    assert.equal(await shell.evaluate(element=>element.scrollWidth-element.clientWidth),0);
    const back = await button('Back to accounts & transfers').boundingBox();
    assert(back && back.y+back.height<=620,'Primary action should stay reachable');

    const saved = await api('backup/save',{folder:path.join(root,'backups')});
    await page.goto(base);
    await page.evaluate(backup=>window.KB.startRestore({path:backup}),saved.path);
    assert(await page.locator('#rsCashBank').isVisible());
    assert(!await page.locator('#rsCashBank').isChecked());
    await page.check('#rsCashBank');
    await page.click('#rsGo');
    await page.getByRole('heading',{name:'Merge complete'}).waitFor();
    assert(await page.getByText('Cash/bank transfers already here',{exact:true}).isVisible());
    assert.deepEqual(errors,[]);
    console.log('PASS Edge Cash & Bank UI: reviewed transfer, no-expense guarantee, reverse, archive, '
      +'narrow-window reachability and opt-in Merge');
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
