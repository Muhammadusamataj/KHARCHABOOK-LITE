const assert=require('node:assert/strict');
const {readFileSync,mkdirSync}=require('node:fs');
const {join}=require('node:path');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const html=readFileSync(process.argv[2],'utf8'),out=process.argv[3],url='http://127.0.0.1:19709/';
mkdirSync(out,{recursive:true});
const states={
 missing:['No receipt attached','No file',false,false],
 local:['Waiting to sync','Phone copy',true,true],
 checking:['Checking original','Windows',false,false],
 verified:['Original verified','Windows original',true,false],
 corrupt:['File check failed','Windows',false,false],
 offline:['Original unavailable offline','Windows',false,false],
};
async function main(){
 const browser=await chromium.launch();
 let statePass=0,interactionPass=0;
 try{
  for(const width of [360,1280])for(const theme of ['light','dark']){
   const p=await browser.newPage({viewport:{width,height:800},colorScheme:theme,reducedMotion:'reduce'});
   const requests=[],errors=[];
   p.on('pageerror',e=>errors.push(e.message));
   await p.route('**/*',r=>{
    if(r.request().url().startsWith(url)&&r.request().method()==='GET')return r.fulfill({contentType:'text/html',body:html});
    requests.push(r.request().method());return r.abort();
   });
   await p.goto(url+'?theme='+theme);
   const select=p.getByRole('combobox',{name:'Preview state'});
   const view=p.getByRole('button',{name:'View receipt'});
   const details=p.getByRole('region',{name:'Receipt details'});
   for(const [state,[label,source,open,discard]] of Object.entries(states)){
    await select.selectOption(state);
    assert.equal(await p.locator('#status-label').innerText(),label);
    assert.equal(await details.locator('#source').innerText(),source);
    assert.equal(await details.getByText('V-1048',{exact:true}).count(),1);
    assert.equal(await details.getByText('Cement delivery',{exact:true}).count(),1);
    assert.equal(await view.count(),open?1:0);
    assert.equal(await p.locator('#remove-local').count(),discard?1:0);
    assert.equal(await p.getByText('Original verified',{exact:true}).count(),state==='verified'?1:0);
    assert.equal(await p.locator('html').getAttribute('data-theme'),theme);
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const image=width===360&&['local','corrupt','verified'].includes(state)?state+'-'+theme+'.png':null;
    if(image)await p.screenshot({path:join(out,image),animations:'disabled'});
    console.log(JSON.stringify({width,theme,state,label,source,view:open,discard,image,status:'PASS'}));statePass++;
   }
   const focused=()=>p.evaluate(()=>document.activeElement.id);
   const viewer=p.getByRole('dialog',{name:'Receipt preview'});
   await select.selectOption('verified');await view.click();await viewer.waitFor();
   assert.equal(await viewer.locator('#view-source').innerText(),'Windows original · V-1048');
   await p.keyboard.press('Escape');await viewer.waitFor({state:'hidden'});assert.equal(await focused(),'open-viewer');
   await select.selectOption('local');await view.click();await viewer.waitFor();
   assert.equal(await viewer.locator('#view-source').innerText(),'Phone copy · V-1048');
   await viewer.getByRole('button',{name:'Close preview'}).click();await viewer.waitFor({state:'hidden'});
   assert.equal(await focused(),'open-viewer');
   const remove=p.locator('#remove-local'),confirm=p.getByRole('dialog',{name:'Discard phone copy?'});
   await remove.click();await confirm.waitFor();assert.equal(await focused(),'cancel-remove');
   await p.keyboard.press('Escape');await confirm.waitFor({state:'hidden'});
   assert.equal(await select.inputValue(),'local');assert.equal(await focused(),'remove-local');
   await remove.click();await confirm.waitFor();
   await confirm.getByRole('button',{name:'Discard phone copy',exact:true}).click();
   await confirm.waitFor({state:'hidden'});assert.equal(await select.inputValue(),'missing');assert.equal(await focused(),'state');
   assert.equal(await p.getByRole('status').innerText(),'Phone copy discarded in this preview.');
   assert.deepEqual(requests,[]);assert.deepEqual(errors,[]);
   console.log(JSON.stringify({width,theme,test:'viewer-discard-and-focus',viewerBothSources:true,focusReturned:true,escapeKeptCopy:true,discardRemovesLocalDemoOnly:true,requests:0,status:'PASS'}));interactionPass++;
   await p.close();
  }
 }finally{await browser.close()}
 console.log(JSON.stringify({statePass,interactionPass}));
}
main().catch(e=>{console.error(e);process.exitCode=1});
