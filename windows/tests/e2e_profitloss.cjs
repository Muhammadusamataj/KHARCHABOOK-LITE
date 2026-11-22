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
  const ledger = (await api('ledgers',{name:'Disposable Profit Loss Plot',type:'plot',opening:1000})).id;
  const before = await api('ledger/'+ledger);
  const account = async key => (await api('accounting/state')).accounts.find(a=>a.system_key===key);

  // Review the Material category to a real expense account before capturing a
  // register expense, so it is a reviewed classification rather than a guess.
  await api('accounting/mappings/review',{op_id:op(),source_kind:'category',scope:'plot',
    source_value:'["Material", "", false]',account_id:(await account('construction_material')).id});
  await api('expenses',{ledger_id:ledger,date:'2026-11-06',description:'Register bricks',
    amount:1200,voucher:'V-PL',category:'Material'});
  // An explicit invoice recognises revenue from its posting only.
  await api('receivables?ledger='+ledger,{op_id:op(),party:'Synthetic customer',
    reference:'INV-PL',description:'Customer invoice',invoice_date:'2026-11-04',
    due_date:'2026-12-04',amount:5000});

  const report = () => api('accounting/profit-loss?from=2026-11-01&to=2026-11-30');
  const data = await report();
  assert.equal(data.totals.revenue,5000,'revenue from the invoice journal only');
  assert.equal(data.totals.expenses,1200,'reviewed register expense classification');
  assert.equal(data.totals.net,3800);
  assert.equal(data.unclassified,0,'all captured expenses were classified');

  const registerAfter = await api('ledger/'+ledger);
  assert.equal(registerAfter.expenses,1200,'the register expense was captured normally');

  const browser = await chromium.launch({channel:'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('dialog',dialog=>dialog.accept());
    const button = (name) => page.getByRole('button',{name,exact:true});

    await page.goto(base+'/?view=ledger&id='+ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem',{name:'Profit & Loss',exact:true}).click();
    await page.getByText('PROFIT & LOSS',{exact:true}).waitFor();
    await page.getByText('NET PROFIT',{exact:true}).waitFor();
    await page.locator('.qp-profit-loss').waitFor();
    await page.screenshot({path:path.join(root,'profit-loss.png'),animations:'disabled'});

    // Date filters re-query without posting anything.
    await page.locator('#acFrom').fill('2026-11-01');
    await page.locator('#acTo').fill('2026-11-30');
    await button('Apply').click();
    await page.getByText('PROFIT & LOSS',{exact:true}).waitFor();
    assert.equal((await report()).totals.net,3800);
    assert.deepEqual(await api('ledger/'+ledger),registerAfter,'applying the report never changes the register');

    await page.setViewportSize({width:480,height:620});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth),0,
      'the P&L screen has no horizontal page overflow at 480px');

    assert.deepEqual(errors,[]);
    console.log('PASS Edge Profit & Loss UI: journal-sourced revenue, reviewed expense, net profit, '
      +'register-menu reachability, period filters, no-register-change and narrow-window layout');
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
