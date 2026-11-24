const assert=require('node:assert/strict');
const {mkdirSync}=require('node:fs');
const {join}=require('node:path');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const root=process.env.QP_URL,out=process.env.QP_PENDING_IMAGES;
assert.ok(/^http:\/\/127\.0\.0\.1:\d+$/.test(root)&&process.env.QP_DISPOSABLE==='1'&&out);
mkdirSync(out,{recursive:true});
async function api(endpoint,data){
 const response=await fetch(root+'/api/'+endpoint,{method:data?'POST':'GET',headers:{'Content-Type':'application/json','X-KB':'1'},body:data?JSON.stringify(data):undefined});
 assert.ok(response.ok);return response.json();
}
const deferred=()=>{let release;const promise=new Promise(resolve=>{release=resolve});return {promise,release}};
async function main(){
 const browser=await chromium.launch();let pass=0;
 try{
  for(const type of ['plot','general'])for(const lane of ['quick','editor'])for(const fail of [false,true]){
   const ledger=await api('ledgers',{name:'Synthetic pending '+type+' '+lane+' '+fail,type,opening:0});
   const read=async()=>(await api('ledger/'+ledger.id)).items;
   const page=await browser.newPage({viewport:{width:1280,height:800},colorScheme:'light',reducedMotion:'reduce'});
   page.setDefaultTimeout(9000);
   const errors=[],amount=431,date='2026-11-17',description='Synthetic pending '+type+' '+lane;
   page.on('pageerror',e=>errors.push(e.message));
   const quick=lane==='quick', pre=quick?'qa':'ex';
   await page.goto(quick?root:root+'/?view=ledger&id='+ledger.id);
   if(quick)await page.locator('#qaLedger').selectOption(ledger.id);
   else await page.locator('.qp-register-heading [data-action=add]').click();
   await page.locator('#'+pre+'Desc').fill(description);
   await page.locator('#'+pre+'Amt').fill(String(amount));
   await page.locator('#'+pre+'Date').fill(date);
   const button=page.locator(quick?'#qaForm button[type=submit]':'#exSave');
   const gate=deferred(),started=deferred();
   let requests=0;
   await page.route(root+'/api/expenses',async route=>{
    if(route.request().method()!=='POST')return route.continue();
    requests++;
    if(requests===1){
     started.release();
     await gate.promise;
     if(fail)return route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({error:'Synthetic retryable save interruption'})});
    }
    return route.continue();
   });
   const first=page.waitForResponse(r=>r.url()===root+'/api/expenses'&&r.request().method()==='POST');
   await button.click();
   try{
    await Promise.race([started.promise,new Promise((_,reject)=>setTimeout(()=>reject(new Error('Timed out waiting for intercepted expense')),6000).unref())]);
    const pending={submitDisabled:await button.isDisabled(),alternateDisabled:quick?null:await page.locator('#exAgain').isDisabled(),
     formAriaBusy:await page.locator(quick?'#qaForm':'#exForm').getAttribute('aria-busy'), buttonText:(await button.innerText()).trim()};
    if(quick)await page.locator('#qaAmt').press('Enter');
    else await page.locator('#exAgain').click();
    await page.waitForTimeout(250);
    assert.equal(requests,1);
    assert.equal((await read()).length,0);
    let screenshot=null;
    if(type==='plot'&&!fail){screenshot=lane+'-pending.png';await page.screenshot({path:join(out,screenshot),animations:'disabled'})}
    gate.release();
    const response=await first;
    let retried=false, draftRetained=null;
    if(fail){
     assert.equal(response.status(),503);
     await page.locator('#toasts').getByText('Synthetic retryable save interruption',{exact:false}).waitFor();
     assert.equal((await read()).length,0);
     draftRetained=await page.locator('#'+pre+'Desc').inputValue()===description&&await page.locator('#'+pre+'Amt').inputValue()===String(amount)&&await page.locator('#'+pre+'Date').inputValue()===date;
     assert.ok(draftRetained);
     const second=page.waitForResponse(r=>r.url()===root+'/api/expenses'&&r.request().method()==='POST');
     await button.click();assert.ok((await second).ok());retried=true;
    }else assert.ok(response.ok());
    const rows=await read();
    assert.equal(rows.length,1);
    assert.deepEqual([rows[0].description,rows[0].amount,rows[0].date],[description,amount,date]);
    assert.equal(requests,fail?2:1);assert.deepEqual(errors,[]);
    console.log(JSON.stringify({type,lane,scenario:fail?'fail-before-write-retry':'delayed-success',status:'PASS',pending,repeatedWhilePending:1,firstResponse:response.status(),requests,rows:rows.length,retried,draftRetained,screenshot}));pass++;
   }finally{gate.release();await page.close()}
  }
 }finally{await browser.close()}
 console.log(JSON.stringify({pass}));
}
main().catch(e=>{console.error(e);process.exitCode=1});
