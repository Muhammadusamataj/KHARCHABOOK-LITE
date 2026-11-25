const assert=require('node:assert/strict');
const {readFileSync,mkdirSync}=require('node:fs');
const {join}=require('node:path');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const html=readFileSync(process.argv[2],'utf8'),out=process.argv[3],root='http://127.0.0.1:19707/';
mkdirSync(out,{recursive:true});
const states={
 fresh:['Snapshot is current',true,1],stale:['Windows is offline',true,2],
 empty:['No confirmed snapshot yet',false,0],failed:['Snapshot refresh failed',true,2],
 older:['Windows snapshot is unavailable',false,1]
};
async function main(){
 const browser=await chromium.launch();let pass=0,retry=0;
 try{
  for(const width of [360,392,412])for(const theme of ['light','dark']){
   const p=await browser.newPage({viewport:{width,height:850},colorScheme:theme,reducedMotion:'reduce'});
   const requests=[],errors=[];
   p.on('pageerror',e=>errors.push(e.message));
   await p.route('**/*',r=>{
    if(r.request().url().startsWith(root)&&r.request().method()==='GET')return r.fulfill({contentType:'text/html',body:html});
    requests.push(r.request().method());return r.abort();
   });
   await p.goto(root+'?theme='+theme);
   const selector=p.getByRole('combobox',{name:'Preview state'});
   const refresh=p.getByRole('button',{name:'Refresh snapshot'});
   for(const [state,[label,cached,waiting]] of Object.entries(states)){
    await selector.selectOption(state);
    await p.getByRole('heading',{name:label,exact:true}).waitFor();
    const confirmed=p.getByRole('region',{name:'Confirmed Windows snapshot'});
    const queue=p.getByRole('region',{name:'Phone queue'});
    assert.equal(await confirmed.locator('#last-synced').innerText(),cached?'24 Nov · 9:42 AM':'Never');
    assert.equal(await confirmed.getByText('Read only',{exact:true}).count(),1);
    assert.equal(await confirmed.getByText('Windows',{exact:true}).count(),1);
    assert.equal(await confirmed.locator(cached?'#confirmed-amount':'#unavailable').innerText(),cached?'Rs 211,380':'Unavailable');
    assert.equal(await confirmed.locator(cached?'#unavailable':'#confirmed-amount').count(),0);
    assert.equal(await queue.locator('#waiting').innerText(),waiting+' waiting');
    assert.equal(await queue.locator('.row').count(),waiting);
    assert.equal(await queue.locator('#confirmed-amount').count(),0);
    assert.equal(await refresh.isVisible(),state!=='older');
    assert.equal(await p.locator('html').getAttribute('data-theme'),theme);
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const image=width===392&&['stale','empty','older'].includes(state)?state+'-'+theme+'.png':null;
    if(image)await p.screenshot({path:join(out,image),animations:'disabled'});
    console.log(JSON.stringify({width,theme,state,label,cached,waiting,source:'Windows',readOnly:true,noPageOverflow:true,image,status:'PASS'}));pass++;
   }
   await selector.selectOption('stale');
   const snapshot=await p.getByRole('region',{name:'Confirmed Windows snapshot'}).innerText();
   await refresh.click();assert.ok(await refresh.isDisabled()&&await selector.isDisabled());
   await refresh.evaluate(b=>{b.click();b.click()});
   assert.equal(await refresh.getAttribute('data-attempt'),'1');
   await p.getByRole('status').getByText('Preview only. Snapshot and phone entries are unchanged.',{exact:true}).waitFor();
   assert.equal(await p.getByRole('region',{name:'Confirmed Windows snapshot'}).innerText(),snapshot);
   assert.ok(await refresh.isEnabled()&&await selector.isEnabled());
   assert.ok(await refresh.evaluate(e=>document.activeElement===e));
   assert.deepEqual(requests,[]);assert.deepEqual(errors,[]);
   console.log(JSON.stringify({width,theme,test:'retry-snapshot',attempts:1,retainedSnapshot:true,focusReturned:true,requests:0,status:'PASS'}));retry++;
   await p.close();
  }
 }finally{await browser.close()}
 console.log(JSON.stringify({statePass:pass,retryPass:retry}));
}
main().catch(e=>{console.error(e);process.exitCode=1});
