const assert=require('node:assert/strict');
const {readFileSync,mkdirSync}=require('node:fs');
const {join}=require('node:path');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const html=readFileSync(process.argv[2],'utf8'),out=process.argv[3],url='http://127.0.0.1:19706/';
mkdirSync(out,{recursive:true});
async function main(){
 const browser=await chromium.launch();let pass=0;
 try{
  for(const register of ['plot','general'])for(const theme of ['light','dark'])for(const width of [480,1280]){
   const page=await browser.newPage({viewport:{width,height:800},colorScheme:theme,reducedMotion:'reduce'});
   const requests=[],errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.route('**/*',r=>{
    if(r.request().url().startsWith(url)&&r.request().method()==='GET')return r.fulfill({contentType:'text/html',body:html});
    requests.push(r.request().method());return r.abort();
   });
   await page.goto(url+'?screen=expense&simulate=retry&register='+register+'&theme='+theme);
   const dialog=page.getByRole('dialog',{name:'New expense'});
   const form=dialog.locator('#demo-expense'),status=dialog.getByRole('status');
   const save=dialog.getByRole('button',{name:'Save',exact:true}),again=dialog.getByRole('button',{name:'Save & New',exact:true});
   const d=dialog.locator('#demo-description'),amt=dialog.locator('#demo-amount'),date=dialog.locator('#demo-date');
   await d.fill('Synthetic pending preview');await amt.fill('431');await date.fill('2026-11-17');
   const initial=register==='plot'?save:again;
   await initial.click();
   assert.equal(await form.getAttribute('aria-busy'),'true');
   assert.ok(await save.isDisabled()&&await again.isDisabled());
   assert.equal(await status.innerText(),'Saving expense…');
   await form.evaluate(f=>{for(let i=0;i<4;i++)f.requestSubmit()});
   assert.equal(await form.getAttribute('data-demo-attempts'),'1');
   const image=register==='plot'&&width===1280?theme+'-pending.png':null;
   if(image)await page.screenshot({path:join(out,image),animations:'disabled'});
   await status.getByText('Couldn’t save. Your entries are still here. Try again.',{exact:true}).waitFor();
   assert.equal(await form.getAttribute('aria-busy'),null);
   assert.ok(await save.isEnabled()&&await again.isEnabled());
   assert.ok(await initial.evaluate(e=>document.activeElement===e));
   assert.deepEqual([await d.inputValue(),await amt.inputValue(),await date.inputValue()],['Synthetic pending preview','431','2026-11-17']);
   await initial.click();
   await status.getByText('Preview complete. No expense was saved.',{exact:true}).waitFor();
   assert.equal(await form.getAttribute('data-demo-attempts'),'2');
   assert.deepEqual(requests,[]);assert.deepEqual(errors,[]);
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   console.log(JSON.stringify({register,theme,width,status:'PASS',firstAction:register==='plot'?'Save':'Save & New',blockedRepeatedSubmits:4,draftRetained:true,focusReturned:true,totalSimulatedAttempts:2,requests:0,image}));pass++;
   await page.close();
  }
 }finally{await browser.close()}
 console.log(JSON.stringify({pass}));
}
main().catch(e=>{console.error(e);process.exitCode=1});
