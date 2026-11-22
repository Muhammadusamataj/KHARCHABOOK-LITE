'use strict';
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, evidence = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && evidence);
const sha = data => createHash('sha256').update(data).digest('hex');

async function api(route, body, file){
  const headers = {'X-KB':'1','Content-Type':file?'application/octet-stream':'application/json'};
  if (file) headers['X-Filename'] = file;
  const response = await fetch(base+'/api/'+route,{method:body===undefined?'GET':'POST',headers,
    body:body===undefined||file?body:JSON.stringify(body)});
  assert.ok(response.ok,route+' HTTP '+response.status+(response.ok?'':' '+await response.text()));
  return response.headers.get('content-type')?.includes('json') ? response.json() : Buffer.from(await response.arrayBuffer());
}
async function show(page){
  await page.locator('[data-action="ledger-menu"]').click();
  await page.getByRole('menuitem',{name:'Supplier History',exact:true}).click();
  await page.getByRole('dialog',{name:'Supplier History'}).waitFor();
}
async function choose(page, market){
  const option = page.locator('#supplierHistorySelect option').filter({hasText:market});
  await page.selectOption('#supplierHistorySelect',await option.getAttribute('value'));
}
const displayed = page => page.locator('#supplierHistoryRows [data-supplier-entry]').allTextContents();
const totals = page => page.locator('#supplierHistoryRows dd').allTextContents();

async function run(){
  assert.equal((await api('info')).db,process.env.QP_EXPECT_DB);
  const plot=(await api('ledgers',{name:'Synthetic supplier project',type:'plot',opening:10000})).id;
  const home=(await api('ledgers',{name:'Synthetic supplier home',type:'general'})).id;
  const empty=(await api('ledgers',{name:'Synthetic empty project',type:'plot'})).id;
  const north={name:'Build Depot',market:'North Market',mobile:'0300-0000000',contact:'Sample Clerk',notes:'First delivery'};
  const south={name:'Build Depot',market:'South Market',mobile:'03010000000'};
  async function entry(ledger_id,description,amount,date,voucher,supplier,extra={}){
    return (await api('expenses',{ledger_id,description,amount,date,voucher,supplier,...extra})).id;
  }
  const receiptId=await entry(plot,'Discounted cement purchase',900,'2026-10-01','V10',north,
    {discount:{gross:1000,mode:'fixed',value:'100'}});
  await entry(plot,'Cement return credit',150,'2026-10-06','V12',
    {...north,name:'build depot',mobile:'0300 0000000',contact:'Another Clerk',notes:'Returned two packs'},{direction:'adjustment'});
  await entry(plot,'North delivery charge',250,'2026-10-02','V11',north);
  await entry(plot,'South shop purchase',500,'2026-10-08','V13',south);
  await entry(plot,'No named supplier',600,'2026-10-09','V14',{notes:'An unnamed shop'});
  await entry(home,'Home repair supplies',800,'2026-10-03','H1',north);
  const image=readFileSync(process.env.QP_RECEIPT);
  const attachment=await api('expense/'+receiptId+'/attachments',image,'supplier-receipt.png');
  const beforePlot=await api('ledger/'+plot),beforeHome=await api('ledger/'+home);
  const browser=await chromium.launch({channel:'msedge'});
  const page=await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  const ledger=id=>page.goto(base+'/?view=ledger&id='+id);
  try{
    await ledger(plot);
    await page.fill('#q','South shop');
    await show(page);
    assert.equal(await page.locator('#supplierHistorySelect option').count(),2);
    await choose(page,'North Market');
    assert.deepEqual(await displayed(page),['Cement return credit','North delivery charge','Discounted cement purchase']);
    assert.deepEqual(await totals(page),['Rs 1,150','Rs 150','Rs 1,000']);
    assert.match(await page.locator('#supplierHistoryRows tbody tr').first().innerText(),/V12.*Adjustment.*Rs -150/s);
    await page.screenshot({path:path.join(evidence,'supplier-history-light.png')});
    console.log('PASS name/phone formatting, same-name shop separation, order, signed adjustment and discount net');
    await choose(page,'South Market');
    assert.deepEqual(await displayed(page),['South shop purchase']);
    assert.deepEqual(await totals(page),['Rs 500','Rs 0','Rs 500']);
    await choose(page,'North Market');
    await page.getByRole('button',{name:'Discounted cement purchase',exact:true}).click();
    const preview=page.getByRole('dialog',{name:/Entry Preview/});
    await preview.waitFor();
    assert.match(await preview.innerText(),/V10/);
    await preview.getByRole('button',{name:'View receipts'}).click();
    const viewer=page.getByRole('dialog',{name:'Receipt viewer'});
    await viewer.getByRole('img',{name:'supplier-receipt.png'}).waitFor();
    assert.equal(await viewer.getByRole('button',{name:'Replace receipt'}).count(),0);
    await page.keyboard.press('Escape');
    await viewer.waitFor({state:'hidden'});
    await page.keyboard.press('Escape');
    await preview.waitFor({state:'hidden'});
    assert.equal(await page.inputValue('#q'),'South shop');
    console.log('PASS existing entry preview, original voucher/receipt and unaffected active register search');
    await ledger(home);
    await show(page);
    assert.deepEqual(await displayed(page),['Home repair supplies']);
    assert.deepEqual(await totals(page),['Rs 800','Rs 0','Rs 800']);
    await page.keyboard.press('Escape');
    await ledger(empty);
    await show(page);
    await page.getByText('No entries with a supplier name in this register.',{exact:true}).waitFor();
    await page.keyboard.press('Escape');
    console.log('PASS register isolation and actionable empty state');
    await api('prefs/set',{theme:'dark'});
    await page.setViewportSize({width:430,height:600});
    await ledger(plot);
    await show(page);
    await choose(page,'North Market');
    assert.equal(await page.evaluate(()=>document.activeElement?.id),'supplierHistorySelect');
    await page.keyboard.press('Tab');
    assert.equal(await page.evaluate(()=>document.activeElement?.dataset.supplierEntry)!==undefined,true);
    assert.equal(await page.locator('.qp-supplier-history').evaluate(el=>el.scrollWidth-el.clientWidth),0);
    assert.equal(await page.locator('.qp-supplier-history .tbl-wrap').evaluate(el=>el.scrollWidth-el.clientWidth),0);
    const amount=await page.locator('#supplierHistoryRows tbody tr .money').first().boundingBox();
    assert(amount.x>=0 && amount.x+amount.width<=430);
    assert(await page.locator('.qp-supplier-entry-type').first().isVisible());
    const close=page.locator('.qp-supplier-history .sheet-foot [data-close]');
    const box=await close.boundingBox();
    assert(box.y>=0 && box.y+box.height<=600);
    await page.screenshot({path:path.join(evidence,'supplier-history-dark.png')});
    await page.keyboard.press('Escape');
    await page.getByRole('dialog',{name:'Supplier History'}).waitFor({state:'hidden'});
    assert.deepEqual(await api('ledger/'+plot),beforePlot);
    assert.deepEqual(await api('ledger/'+home),beforeHome);
    assert.equal(sha(await api('attachment/'+attachment.id)),sha(image));
    assert.deepEqual(errors,[]);
    console.log('PASS narrow dark, keyboard and unchanged ledger identities, balances and exact receipt bytes');
  }finally{await browser.close();}
}
run().catch(error=>{console.error(error);process.exitCode=1;});
