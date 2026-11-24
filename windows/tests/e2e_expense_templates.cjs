'use strict';
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { mkdirSync } = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
const storageKey = 'kb.expense_templates';
const migratedKey = 'kb.kb.expense_templates';
const hash = data => createHash('sha256').update(data).digest('hex');
const photo = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAfElEQVR4nNXOQREAMAjAsK7KkT4RPLhGQd4wlEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxEmcxHkd2PqBxAGArdRrCgAAAABJRU5ErkJggg==','base64');
const supplier = {name:'Synthetic Shop',contact:'Sample Contact',mobile:'03000000000',whatsapp:'03100000000',
  market:'Sample Market',address:'Fixture Road',notes:'Deliver on request'};

async function api(route, body, file) {
  const headers = {'X-KB':'1','Content-Type':file?'application/octet-stream':'application/json'};
  if (file) headers['X-Filename'] = file;
  const res = await fetch(base+'/api/'+route,{method:body===undefined?'GET':'POST',headers,
    body:body===undefined||file?body:JSON.stringify(body)});
  assert.ok(res.ok,route+' HTTP '+res.status+(res.ok?'':' '+await res.text()));
  return res.headers.get('content-type')?.includes('json') ? res.json() : Buffer.from(await res.arrayBuffer());
}
const store = async () => (await api('expense-templates')).items;
function confirmNext(page, accept){
  return page.waitForEvent('dialog').then(dialog=>accept?dialog.accept():dialog.dismiss());
}
async function openEntry(page, ledger) {
  await page.goto(base+'/?view=ledger&id='+ledger);
  await page.locator('.page-head [data-action="add"]').click();
  await page.locator('#exForm').waitFor();
}
async function openTemplates(page) {
  const panel=page.locator('#exTemplates');
  if (!await panel.evaluate(el=>el.open)) await panel.locator('summary').click();
  await page.locator('#exTplSave:enabled').waitFor();
}
async function openMore(page) {
  // Optional details (voucher/qty/discount) are folded in General registers since 2.7.13.
  const more=page.locator('#exMore');
  if (!await more.evaluate(el=>el.open)) await more.locator('summary').click();
}
async function loadFirst(page){
  await openTemplates(page);
  await page.selectOption('#exTplSelect','0');
  await page.click('#exTplLoad');
}

async function run(){
  assert.equal((await api('info')).db,process.env.QP_EXPECT_DB);
  mkdirSync(path.join(root,'backups'),{recursive:true});
  const profile=path.join(root,process.env.QP_TEMPLATE_RESTART_ONLY==='1'?'fresh-edge':'edge');
  const launch=()=>chromium.launchPersistentContext(profile,{channel:'msedge',viewport:{width:1280,height:720},reducedMotion:'reduce'});
  if(process.env.QP_TEMPLATE_RESTART_ONLY==='1'){
    const ctx=await launch();
    try{
      const page=ctx.pages()[0] || await ctx.newPage();
      const {ledgers}=await api('dashboard');
      const plot=ledgers.find(ledger=>ledger.name==='Template Plot');
      assert(plot);
      await openEntry(page,plot.id);
      await loadFirst(page);
      assert.equal(await page.inputValue('#exDesc'),'Recovered template draft');
      assert.equal(await page.inputValue('#exAmt'),'1200');
      console.log('PASS fresh Edge profile after application restart');
    } finally {await ctx.close();}
    return;
  }
  const plot=(await api('ledgers',{name:'Template Plot',type:'plot',opening:10000})).id;
  const general=(await api('ledgers',{name:'Template General',type:'general',opening:2000})).id;
  const entry=(await api('expenses',{ledger_id:plot,date:'2026-11-02',voucher:'V43',amount:700,description:'Original test payment'})).id;
  const attached=await api('expense/'+entry+'/attachments',photo,'receipt.png');
  const initialPlot=await api('ledger/'+plot), initialGeneral=await api('ledger/'+general);
  const initialReceipt=hash(await api('attachment/'+attached.id));
  assert.equal(initialReceipt,hash(photo));
  const ctx=await launch();
  try{
    const page=ctx.pages()[0] || await ctx.newPage();
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await openEntry(page,plot);
    await openTemplates(page);
    await page.fill('#exDesc','Synthetic bags');
    await page.fill('#exDate','2026-11-09');
    await page.fill('#exVch','MANUAL-7');
    await page.fill('#exQty','20 bags');
    await page.fill('#exRate','500');
    await page.fill('#exBasis','10');
    assert.equal(await page.inputValue('#exAmt'),'1000');
    await page.fill('#exCat','Materials › Cement');
    await page.selectOption('#exDiscountMode','percent');
    await page.fill('#exDiscountValue','10');
    await page.locator('#exDir [data-v="adjustment"]').click();
    await page.check('#exPlotCost');
    await page.locator('#exSupplierDetails summary').click();
    for(const [field,value] of Object.entries(supplier))await page.fill('#supplier_'+field,value);
    await page.fill('#exTplName','Bags template');
    await page.locator('#exTplName').press('Enter');
    await page.getByText('Template saved',{exact:true}).waitFor();
    const original=(await store())[0];
    assert.equal(original.description,'Synthetic bags');
    assert.equal(original.amount,'1000');
    assert.deepEqual(original.supplier,supplier);
    for(const field of ['date','voucher','ledger_id','receipt','id'])assert(!Object.hasOwn(original,field));
    assert.deepEqual((await api('ledger/'+plot)).items,initialPlot.items);
    console.log('PASS Save as Template by keyboard captures current fields without posting or storing identity');
    await page.fill('#exDesc','Replacement draft');
    await page.fill('#exTplName','bags template');
    await Promise.all([confirmNext(page,false),page.click('#exTplSave')]);
    assert.deepEqual(await store(),[original]);
    await Promise.all([page.waitForResponse(res=>res.url().endsWith('/api/expense-templates') && res.request().method()==='POST' && res.ok()), confirmNext(page,true),page.click('#exTplSave')]);
    await page.getByText('Template saved',{exact:true}).waitFor();
    assert.equal((await store()).length,1);
    assert.equal((await store())[0].description,'Replacement draft');
    await page.fill('#exDesc',original.description);
    await Promise.all([page.waitForResponse(res=>res.url().endsWith('/api/expense-templates') && res.request().method()==='POST' && res.ok()), confirmNext(page,true),page.click('#exTplSave')]);
    await page.getByText('Template saved',{exact:true}).waitFor();
    console.log('PASS case-insensitive overwrite, Cancel, then confirmed overwrite');
    await page.fill('#exDesc','Temporary description');
    await page.fill('#exDate','2026-11-08');
    await page.fill('#exVch','ORIGINAL-V');
    await page.fill('#supplier_name','Temporary supplier');
    await loadFirst(page);
    const fields={exDesc:'Synthetic bags',exAmt:'1000',exCat:'Materials › Cement',exQty:'20 bags',exRate:'500',
      exBasis:'10',exDiscountMode:'percent',exDiscountValue:'10',exDate:'2026-11-08',exVch:'ORIGINAL-V',
      ...Object.fromEntries(Object.entries(supplier).map(([key,value])=>['supplier_'+key,value]))};
    for(const [field,value] of Object.entries(fields))assert.equal(await page.inputValue('#'+field),value,field);
    assert(await page.locator('#exPlotCost').isChecked());
    assert.equal(await page.locator('#exDir [data-v="adjustment"]').getAttribute('aria-pressed'),'true');
    assert.match(await page.locator('#exDiscountPreview').innerText(),/Net payable Rs 900/);
    await page.fill('#exQty','30 bags');
    assert.equal(await page.inputValue('#exAmt'),'1500');
    assert.match(await page.locator('#exDiscountPreview').innerText(),/Net payable Rs 1,350/);
    console.log('PASS all template fields, original date/voucher, discount and rate-basis recalculation');
    await page.selectOption('#exLedger',general);
    await loadFirst(page);
    assert.equal(await page.inputValue('#exAmt'),'1000');
    assert.equal(await page.inputValue('#exRate'),'');
    assert.equal(await page.inputValue('#exBasis'),'');
    assert(!await page.locator('#exQty').isVisible());
    assert(!await page.locator('#exPlotCost').isChecked());
    await page.selectOption('#exLedger',plot);
    assert.equal(await page.inputValue('#exBasis'),'');
    await loadFirst(page);
    assert.equal(await page.inputValue('#exBasis'),'10');
    assert.deepEqual((await api('ledger/'+general)).items,initialGeneral.items);
    assert.deepEqual((await api('ledger/'+plot)).items,initialPlot.items);
    assert.equal((await api('ledger/'+plot)).total,initialPlot.total);
    assert.equal(hash(await api('attachment/'+attached.id)),initialReceipt);
    console.log('PASS Plot/General switching and receipt, voucher, existing rows and totals unchanged by templates');
    await page.click('#exSave');
    await page.locator('#exForm').waitFor({state:'hidden'});
    const posted=await api('ledger/'+plot);
    assert.equal(posted.items.length,2);
    const row=posted.items.find(x=>x.id!==entry);
    assert.equal(row.amount,900);
    assert.equal(row.direction,'adjustment');
    assert.equal(row.voucher,'ORIGINAL-V');
    assert.equal(row.rate_basis,10);
    assert.equal(posted.total,9800);
    assert.deepEqual(posted.items.find(x=>x.id===entry),initialPlot.items[0]);
    console.log('PASS explicit Save posts one net adjustment using restored direction');
    await openEntry(page,plot);
    await page.evaluate(key=>localStorage.setItem(key,'{"malformed":'),storageKey);
    await openEntry(page,plot);
    await openTemplates(page);
    assert(await page.locator('#exTplImport').isHidden());
    assert.equal((await store()).length,1);
    await page.evaluate(({key,migratedKey,original})=>{
      localStorage.removeItem(key);
      localStorage.setItem(migratedKey,JSON.stringify([null,{...original,amount:'abc'},
        {...original,rate_basis:'0'},{...original,name:'Kilo template'}]));
    },{key:storageKey,migratedKey,original});
    await openEntry(page,plot);
    await openTemplates(page);
    assert.equal((await store()).length,1);
    await Promise.all([confirmNext(page,false),page.click('#exTplImport')]);
    assert.equal((await store()).length,1);
    await Promise.all([confirmNext(page,true),page.click('#exTplImport')]);
    await page.getByText('Imported 1 browser templates.',{exact:true}).waitFor();
    assert.equal((await store())[1].name,'Kilo template');
    assert.equal(await page.evaluate(key=>JSON.parse(localStorage.getItem(key)).length,migratedKey),4);
    await Promise.all([confirmNext(page,false),page.click('#exTplClear')]);
    assert.equal((await store()).length,2);
    await Promise.all([confirmNext(page,true),page.click('#exTplClear')]);
    await page.getByText('Templates cleared',{exact:true}).waitFor();
    assert.deepEqual(await store(),[]);
    assert(await page.locator('#exTplLoad').isDisabled());
    console.log('PASS malformed browser values ignored, explicit legacy import and Clear All with cancellation');
    const slots=Array.from({length:20},(_,i)=>({...original,name:'Slot '+i}));
    const {revision}=await api('expense-templates');
    await api('expense-templates',{revision,items:slots});
    await openEntry(page,plot);
    await openTemplates(page);
    await page.fill('#exDesc','New expense draft');
    await page.fill('#exTplName','Slot 21');
    await page.click('#exTplSave');
    await page.getByText(/You can keep up to 20 templates/).waitFor();
    assert.deepEqual(await store(),slots);
    await Promise.all([confirmNext(page,true),page.click('#exTplClear')]);
    await page.getByText('Templates cleared',{exact:true}).waitFor();
    console.log('PASS 20 template limit without silent eviction');
    await openEntry(page,general);
    await openTemplates(page);
    await page.fill('#exDesc','Recovered template draft');
    await page.fill('#exAmt','1200');
    await openMore(page);
    await page.selectOption('#exDiscountMode','fixed');
    await page.fill('#exDiscountValue','200');
    await page.fill('#exTplName','Restart template');
    await page.click('#exTplSave');

    await page.getByText('Template saved',{exact:true}).waitFor();
    const saved=(await store())[0];
    const backup=await api('backup/save',{folder:path.join(root,'backups')});
    assert((await api('backup/verify',{path:backup.path})).ok);
    await Promise.all([confirmNext(page,true),page.click('#exTplClear')]);
    await page.getByText('Templates cleared',{exact:true}).waitFor();
    assert.deepEqual(await store(),[]);
    await page.goto(base);
    await page.evaluate(backupPath=>window.KB.startRestore({path:backupPath}),backup.path);
    assert(await page.locator('#rsTemplates').isVisible());
    assert(!await page.locator('#rsTemplates').isChecked());
    await page.click('#rsGo');
    await page.getByRole('heading',{name:'Merge complete'}).waitFor();
    assert.deepEqual(await store(),[]);
    await page.click('#rdDone');
    await page.goto(base);
    await page.evaluate(backupPath=>window.KB.startRestore({path:backupPath}),backup.path);
    await page.check('#rsTemplates');
    await page.click('#rsGo');
    await page.getByRole('heading',{name:'Merge complete'}).waitFor();
    assert(await page.getByText('Expense templates added',{exact:true}).isVisible());
    assert.deepEqual(await store(),[saved]);
    await page.click('#rdDone');
    await openEntry(page,general);
    await loadFirst(page);
    assert.equal(await page.inputValue('#exDesc'),'Recovered template draft');
    assert.match(await page.locator('#exDiscountPreview').innerText(),/Net payable Rs 1,000/);
    assert.deepEqual((await api('ledger/'+general)).items,initialGeneral.items);
    assert.deepEqual((await api('ledger/'+plot)).items,posted.items);
    assert.equal(hash(await api('attachment/'+attached.id)),initialReceipt);
    console.log('PASS verified backup and opt-in Merge through the restore dialog; ledger and receipt unchanged');
    for(const [theme,width,height] of [['light',1280,720],['dark',430,600]]){
      await api('prefs/set',{theme});
      await page.setViewportSize({width,height});
      await openEntry(page,general);
      const summary=page.locator('#exTemplates summary');
      await summary.focus();
      await page.keyboard.press('Enter');
      assert(await page.locator('#exTemplates').evaluate(el=>el.open));
      await page.locator('#exTplSave:enabled').waitFor();
      await page.locator('#exTplSelect').focus();
      await page.keyboard.press('ArrowDown');
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(()=>document.activeElement?.id),'exTplLoad');
      await page.screenshot({path:path.join(root,'templates-'+theme+'.png'),animations:'disabled'});
      assert.equal(await page.locator('html').getAttribute('data-theme'),theme);
      const save=page.locator('#exSave');
      const bounds=await save.boundingBox();
      assert(bounds.x>=0 && bounds.x+bounds.width<=width && bounds.y>=0 && bounds.y+bounds.height<=height,
        theme+' Save bounds: '+JSON.stringify(bounds));
      assert.equal(await page.locator('#exForm').evaluate(el=>el.scrollWidth-el.clientWidth),0);
    }
    assert.deepEqual(errors,[]);
    console.log('PASS light/dark layout, visible Save and template keyboard navigation');
  }finally{await ctx.close();}
}
run().catch(err=>{console.error(err);process.exitCode=1;});
