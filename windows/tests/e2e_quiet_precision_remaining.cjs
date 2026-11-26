const assert=require('node:assert/strict');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const {createHash}=require('node:crypto');
const {readFileSync}=require('node:fs');
const base=process.env.QP_URL;
const sha=b=>createHash('sha256').update(b).digest('hex');
async function request(path,body,opts={}){
  const r=await fetch(base+path,{method:opts.method||(body?'POST':'GET'),
    headers:{'X-KB':'1','Content-Type':opts.raw?'application/octet-stream':'application/json',...opts.headers},
    body:opts.raw?body:body?JSON.stringify(body):undefined});
  const value=r.headers.get('content-type')?.includes('json')?await r.json():Buffer.from(await r.arrayBuffer());
  assert(r.ok,path+' '+JSON.stringify(value)); return value;
}
async function run(){
  const {id}=await request('/api/ledgers',{name:'Disposable final acceptance',type:'plot',opening:12345});
  const payload={ledger_id:id,date:'2026-11-12',voucher:'V41',description:'Bricks delivery '+ 'long description '.repeat(15),
    qty:7000,rate:23000,rate_basis:1000,amount:144900,discount:{mode:'percent',gross:161000,value:10}};
  const {id:eid}=await request('/api/expenses',payload);
  for(let i=0;i<18;i++) await request('/api/expenses',{ledger_id:id,date:'2026-10-01',description:'Other expense '+i,amount:25000000+i});
  const img=readFileSync(process.env.QP_RECEIPT);
  const file={raw:true,headers:{'X-Filename':'synthetic.png'}};
  const receipt=await request('/api/expense/'+eid+'/attachments',img,file);
  const documentBytes=Buffer.concat([img,Buffer.from('independent fixture')]);
  await request('/api/project-file/upload?ledger='+id+'&title=Independent+site+photo',documentBytes,file);
  const docs=await request('/api/project-file?ledger='+id);
  const doc=docs.documents[0].attachment.id;
  const snap=async()=>{
    const ledger=await request('/api/ledger/'+id);
    return {identity:ledger.ledger.id,total:ledger.total,rows:ledger.items.map(row=>[
      row.id,row.voucher,row.created_at,row.date,row.amount,row.rate_basis,row.discount]),
      hashes:await Promise.all([receipt.id,doc].map(async a=>sha(await request('/api/attachment/'+a))))};
  };
  const before=await snap();
  assert.deepEqual(before.hashes,[sha(img),sha(documentBytes)]);
  const browser=await chromium.launch({channel:'msedge',headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1280,height:720}});
    const errors=[];page.on('pageerror',e=>errors.push(e.message));
    page.setDefaultTimeout(30000);
    const stage=process.env.QP_STAGE;
    if(stage==='exports'){
      await page.goto(base+'/?view=report&id='+id);
      await page.locator('#rpPeriod').selectOption('custom');
      await page.locator('#rpFrom').fill('2026-11-01');
      await page.locator('#rpTo').fill('2026-11-30');
      for(const [selector,kind] of [['#rpXlsx','xlsx'],['#rpPdf','pdf']]){
        const saved=page.waitForResponse(r=>r.url().includes('/api/export/save'));
        await page.locator(selector).click();
        const response=await saved;
        const body=response.request().postDataJSON();
        assert.deepEqual([body.kind,body.from,body.to],[kind,'2026-11-01','2026-11-30']);
        assert(response.ok());
        const result=await response.json();
        const bytes=readFileSync(result.path);
        assert(bytes.subarray(0,kind==='pdf'?5:2).equals(Buffer.from(kind==='pdf'?'%PDF-':'PK')));
        require('node:fs').copyFileSync(result.path,process.env.QP_IMAGES+'/verified-report.'+kind);
      }
      assert.deepEqual(await snap(),before);
      assert.deepEqual(errors,[]);
      console.log('PASS filtered report buttons saved Excel and PDF using the same date range; ledger unchanged');
      return;
    }
    if (process.env.QP_LAYOUT_ONLY !== '1') {
    await page.goto(base+'/?view=settings');
    for(const sec of ['categories','backup','phone','branding','data','updates','about','general']){
      await page.locator('[data-sec='+sec+']').click();
      await page.locator('#secBody[data-current='+sec+']').waitFor();
    }
    console.log('PASS all eight Settings tabs navigate');
    await page.locator('[data-sec=backup]').click();
    await page.locator('#bkNow').click();
    await page.locator('[data-verify-path]').first().waitFor();
    const verify=page.waitForResponse(r=>r.url().includes('/api/backup/verify'));
    await page.locator('[data-verify-path]').first().click();
    assert.equal((await (await verify).json()).ok,true);
    console.log('PASS Back Up Now and Verify');
    for(const mode of ['merge','replace']){
      await page.locator('[data-restore-path]').first().click();
      await page.locator('#rsGo').waitFor();
      if(mode==='replace'){
        await page.locator('[name=rsMode][value=replace]').check();
        await page.locator('#rsGo').click();
        assert(await page.locator('#rsConfirm').isVisible());
        await page.locator('#rsConfirm').check();
      }
      const complete=page.waitForResponse(r=>r.url().includes('/api/restore/apply'));
      await page.locator('#rsGo').click();
      assert((await complete).ok());
      await page.locator('#rdDone').click();
      await page.locator('#secBody[data-current=backup]').waitFor();
      assert.deepEqual(await snap(),before);
      console.log('PASS '+mode+' restore retains ledger and entry IDs, vouchers, timestamps, totals and both SHA-256 hashes');
    }
    }
    if(stage==='restore'){
      assert.deepEqual(errors,[]);
      return;
    }
    const zoom=await page.context().newCDPSession(page);
    for(const factor of [1.25,1.5]){
      await zoom.send('Emulation.setPageScaleFactor',{pageScaleFactor:factor});
      await page.setViewportSize({width:Math.floor(1280/factor),height:Math.floor(720/factor)});
      await page.emulateMedia({colorScheme:factor===1.5?'dark':'light',reducedMotion:'reduce'});
      await page.goto(base+'/?view=ledger&id='+id);
      await page.locator('#q').waitFor();
      await page.locator('#q').fill('144,900');
      await page.locator('[data-edit="'+eid+'"]:visible').click();
      const save=page.locator('#exSave');
      await save.scrollIntoViewIfNeeded();
      assert(await save.isVisible());
      await save.focus();
      assert(await save.evaluate(e=>e===document.activeElement));
      await page.screenshot({path:process.env.QP_IMAGES+'/packaged-zoom-'+factor+'.png'});
      await page.keyboard.press('Escape');
      await page.locator('#exForm').waitFor({state:'detached'});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      console.log('PASS reduced viewport '+factor+' and Escape with long description and large amounts');
    }
    assert.deepEqual(errors,[]);
  } finally {await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1});
