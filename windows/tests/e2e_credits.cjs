'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE==='1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);

async function api(route, body) {
  const response = await fetch(base+'/api/'+route,{method:body===undefined?'GET':'POST',
    headers:{'X-KB':'1','Content-Type':'application/json'},body:JSON.stringify(body)});
  assert.ok(response.ok,route+' HTTP '+response.status+(response.ok?'':' '+await response.text()));
  return response.json();
}

async function run() {
  assert.equal((await api('info')).db,process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers',{name:'Disposable Credits Plot',type:'plot',opening:1000})).id;
  const before = await api('ledger/'+ledger);
  const invoice = (await api('receivables?ledger='+ledger,{
    op_id:crypto.randomUUID().replaceAll('-',''), party:'Synthetic customer', reference:'INV-CN-31',
    description:'Original invoice', invoice_date:'2026-11-04', amount:5000,
  })).invoice_id;
  const outstanding = async () => (await api('receivables?ledger='+ledger)).items
    .find(row => row.id === invoice).outstanding;
  assert.equal(await outstanding(),5000);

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
    await page.getByRole('menuitem',{name:'Credit Notes',exact:true}).click();
    await button('New credit note').click();
    await page.fill('#creditsParty','Synthetic customer');
    await page.fill('#creditsReference','CN-31');
    await page.fill('#creditsDescription','Damaged goods allowance');
    await page.fill('#creditsDate','2026-11-10');
    await page.fill('#creditsAmount','3000');
    await page.fill('[data-credit-invoice="'+invoice+'"]','3000');
    await button('Save credit note').click();
    await dialog('Customer credit note').getByText('Active',{exact:true}).waitFor();
    assert.equal(await outstanding(),2000,'credit reduces the invoice without a receipt');
    assert.deepEqual(await api('ledger/'+ledger),before,'a credit never becomes an expense');
    await page.screenshot({path:path.join(root,'credit-active.png'),animations:'disabled'});

    await button('Reverse credit').click();
    await dialog('Customer credit note').getByText('Reversed',{exact:true}).waitFor();
    assert.equal(await outstanding(),5000,'reversal releases the allocation');
    assert.deepEqual(await api('ledger/'+ledger),before,'a reversal never becomes an expense');
    await page.screenshot({path:path.join(root,'credit-reversed.png'),animations:'disabled'});

    await button('Archive credit').click();
    await dialog('Customer credit note').getByText('Archived',{exact:true}).waitFor();
    assert.equal(await outstanding(),5000);
    assert.deepEqual(await api('ledger/'+ledger),before,'an archive never becomes an expense');

    await page.setViewportSize({width:480,height:620});
    await page.evaluate(() => Promise.all(document.getAnimations().filter(a => a.effect && a.effect.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => {})))); // let narrow-layout sheet animations settle
    const shell = dialog('Customer credit note');
    assert.equal(await shell.evaluate(element=>element.scrollWidth-element.clientWidth),0);
    const back = await button('Back to credit notes').boundingBox();
    assert(back && back.y+back.height<=620,'Primary action should stay reachable');

    const saved = await api('backup/save',{folder:path.join(root,'backups')});
    await page.goto(base);
    await page.evaluate(backup=>window.KB.startRestore({path:backup}),saved.path);
    assert(await page.locator('#rsCredits').isVisible());
    assert(!await page.locator('#rsCredits').isChecked());
    await page.check('#rsCredits');
    await page.click('#rsGo');
    await page.getByRole('heading',{name:'Merge complete'}).waitFor();
    assert(await page.getByText('Credit notes already here',{exact:true}).isVisible());
    assert.deepEqual(errors,[]);
    console.log('PASS Edge Credits UI: invoice allocation, no-expense guarantee, reverse, archive, '
      +'narrow-window reachability and opt-in Merge');
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
