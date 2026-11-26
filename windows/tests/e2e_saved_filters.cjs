'use strict';
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {readFileSync, writeFileSync} = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const evidence = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && evidence);
const hash = data => createHash('sha256').update(data).digest('hex');
const fields = {q:'25,000',from:'2026-11-05',to:'2026-11-12',added:'today',entryType:'adjustment',entrySort:'high'};

async function api(route, body, file){
  const headers = {'X-KB':'1','Content-Type':file?'application/octet-stream':'application/json'};
  if (file) headers['X-Filename'] = file;
  const res = await fetch(base+'/api/'+route,{method:body===undefined?'GET':'POST',headers,
    body:body===undefined||file?body:JSON.stringify(body)});
  assert.ok(res.ok,route+' HTTP '+res.status+(res.ok?'':' '+await res.text()));
  return res.headers.get('content-type')?.includes('json') ? res.json() : Buffer.from(await res.arrayBuffer());
}
const register = (page,id)=>page.goto(base+'/?view=ledger&id='+id);
const open = async page => {
  await page.locator('#savedFilters').click();
  await page.locator('#savedFilterSelect').waitFor();
};
const dialogClose = page=>page.getByRole('dialog',{name:'Saved filters'}).getByRole('button',{name:'Close',exact:true}).last().click();
const rows = page=>page.locator('#tbody tr[data-id]').evaluateAll(nodes=>nodes.map(node=>node.dataset.id));
async function checkFields(page,expected){
  for(const [id,value] of Object.entries(expected))assert.equal(await page.inputValue('#'+id),value,id);
}

async function run(){
  assert.equal((await api('info')).db,process.env.QP_EXPECT_DB);
  const fixturePath=path.join(evidence,'fixture.json');
  const browser=await chromium.launchPersistentContext(path.join(evidence,'edge'),{
    channel:'msedge',viewport:{width:1280,height:720},reducedMotion:'reduce'});
  try{
    const page=browser.pages()[0]||await browser.newPage();
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    if(process.env.QP_FILTER_RESTART_ONLY==='1'){
      const f=JSON.parse(readFileSync(fixturePath));
      await register(page,f.plot);
      await open(page);
      await page.selectOption('#savedFilterSelect',{label:'Site adjustment'});
      await page.click('#savedFilterLoad');
      await checkFields(page,fields);
      assert.deepEqual(await rows(page),[f.match]);
      console.log('PASS named filter survives full app and Edge profile restart');
      assert.deepEqual(errors,[]);
      return;
    }

    const {id:plot}=await api('ledgers',{name:'Filter QA Plot',type:'plot',opening:50000});
    const {id:general}=await api('ledgers',{name:'Filter QA General',type:'general',opening:10000});
    async function make(ledger_id,description,date,amount,direction,voucher){
      return (await api('expenses',{ledger_id,description,date,amount,direction,voucher})).id;
    }
    const match=await make(plot,'In-period adjustment','2026-11-09',25000,'adjustment','V7');
    await make(plot,'Outside selected dates','2026-11-15',25000,'adjustment','V8');
    await make(plot,'In-period expense','2026-11-10',25000,'expense','V9');
    await make(plot,'Description contains 25000','2026-11-11',2500,'adjustment','V10');
    const generalRow=await make(general,'Different register supplier','2026-11-09',25000,'adjustment','V7');
    const image=readFileSync(process.env.QP_RECEIPT);
    const a=await api('expense/'+match+'/attachments',image,'receipt.png');
    const beforePlot=await api('ledger/'+plot), beforeGeneral=await api('ledger/'+general);
    writeFileSync(fixturePath,JSON.stringify({plot,general,match}));
    await register(page,plot);
    await page.fill('#q',fields.q);
    await page.fill('#from',fields.from);
    await page.fill('#to',fields.to);
    await page.selectOption('#added',fields.added);
    await page.selectOption('#entryType',fields.entryType);
    await page.selectOption('#entrySort',fields.entrySort);
    assert.deepEqual(await rows(page),[match]);
    await open(page);
    assert(await page.locator('#savedFilterLoad').isDisabled());
    await page.fill('#savedFilterName','Site adjustment');
    await page.click('#savedFilterSave');
    await page.getByText('Filter saved',{exact:true}).waitFor();
    await page.click('#savedFilterSave');
    await page.getByText('A filter with this name already exists.',{exact:true}).waitFor();
    await page.screenshot({path:path.join(evidence,'saved-filters-light.png')});
    await dialogClose(page);
    console.log('PASS save scoped named filter and reject duplicate name without overwrite');

    await page.click('#clearDates');
    await checkFields(page,{q:fields.q,from:'',to:'',added:'',entryType:fields.entryType,entrySort:fields.entrySort});
    assert.equal((await rows(page)).length,2);
    await page.click('#clearF');
    await checkFields(page,{q:'',from:'',to:'',added:'',entryType:'',entrySort:'high'});
    assert.equal((await rows(page)).length,4);
    await open(page);
    await page.selectOption('#savedFilterSelect',{label:'Site adjustment'});
    await page.click('#savedFilterLoad');
    await checkFields(page,fields);
    assert.deepEqual(await rows(page),[match]);
    assert.equal(await page.evaluate(()=>document.activeElement?.id),'savedFilters');
    console.log('PASS date-only and full filter reset retain existing sort; Load restores exact result');

    await open(page);
    await page.selectOption('#savedFilterSelect','0');
    await page.fill('#savedFilterName','Reviewed adjustment');
    await page.click('#savedFilterRename');
    await page.getByText('Filter renamed',{exact:true}).waitFor();
    const cancel=page.waitForEvent('dialog').then(di=>di.dismiss());
    await Promise.all([page.click('#savedFilterDelete'),cancel]);
    assert.equal(await page.locator('#savedFilterSelect option:checked').textContent(),'Reviewed adjustment');
    const accept=page.waitForEvent('dialog').then(di=>di.accept());
    await Promise.all([page.click('#savedFilterDelete'),accept]);
    await page.getByText('Filter deleted',{exact:true}).waitFor();
    assert(await page.locator('#savedFilterLoad').isDisabled());
    await page.fill('#savedFilterName','Site adjustment');
    await page.click('#savedFilterSave');
    await page.getByText('Filter saved',{exact:true}).waitFor();
    await dialogClose(page);
    console.log('PASS Rename and Delete confirm/cancel without changing the active filters');

    await register(page,general);
    await open(page);
    assert(await page.locator('#savedFilterLoad').isDisabled());
    await dialogClose(page);
    await page.fill('#q','voucher:V7');
    assert.deepEqual(await rows(page),[generalRow]);
    await open(page);
    await page.fill('#savedFilterName','General voucher');
    await page.click('#savedFilterSave');
    await dialogClose(page);
    await register(page,plot);
    await open(page);
    assert.equal(await page.getByText('General voucher',{exact:true}).count(),0);
    await dialogClose(page);
    const savedKey='kb.saved_filters.'+plot;
    const original=await page.evaluate(key=>localStorage.getItem(key),savedKey);
    await page.evaluate(key=>localStorage.setItem(key,'{"broken":'),savedKey);
    await open(page);
    assert(await page.locator('#savedFilterLoad').isDisabled());
    await dialogClose(page);
    await page.evaluate(({key,original})=>{
      const valid=JSON.parse(original)[0];
      localStorage.setItem(key,JSON.stringify([null,{...valid,name:'Invalid date',
        filters:{...valid.filters,from:'2026-02-30'}},valid]));
    },{key:savedKey,original});
    await open(page);
    assert.equal(await page.locator('#savedFilterSelect option').count(),2);
    await page.selectOption('#savedFilterSelect','0');
    await page.click('#savedFilterLoad');
    await checkFields(page,fields);
    console.log('PASS register isolation, exact voucher matching and corrupt storage handling');

    await api('prefs/set',{theme:'dark'});
    await page.setViewportSize({width:430,height:600});
    await register(page,plot);
    await page.locator('#savedFilters').focus();
    await page.keyboard.press('Enter');
    await page.locator('#savedFilterSelect').waitFor();
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Tab');
    assert.equal(await page.evaluate(()=>document.activeElement?.id),'savedFilterLoad');
    // The popover positions itself after opening: wait until it is inside the 430x600 window (up to 30 s), then measure.
    await page.waitForFunction(()=>{const r=document.querySelector('#savedFilterSave')?.getBoundingClientRect();return r&&r.x>=0&&r.right<=430&&r.bottom<=600;},null,{timeout:30000}).catch(()=>{});
    const bounds=await page.locator('#savedFilterSave').boundingBox();
    assert(bounds.x>=0 && bounds.x+bounds.width<=430 && bounds.y+bounds.height<=600);
    await page.screenshot({path:path.join(evidence,'saved-filters-dark.png')});
    assert.equal(await page.locator('html').getAttribute('data-theme'),'dark');
    await page.keyboard.press('Escape');
    await page.getByRole('dialog',{name:'Saved filters'}).waitFor({state:'hidden'});
    console.log('PASS narrow dark layout, keyboard controls and Escape');
    const afterPlot=await api('ledger/'+plot),afterGeneral=await api('ledger/'+general);
    assert.deepEqual(afterPlot,beforePlot);
    assert.deepEqual(afterGeneral,beforeGeneral);
    assert.equal(hash(await api('attachment/'+a.id)),hash(image));
    assert.deepEqual(errors,[]);
    console.log('PASS unchanged IDs, rows, vouchers, totals and original receipt SHA-256');
  }finally{await browser.close();}
}
run().catch(error=>{console.error(error);process.exitCode=1;});
