const assert=require('node:assert/strict');
const {readFileSync,mkdirSync}=require('node:fs');
const {join}=require('node:path');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const html=readFileSync(process.argv[2],'utf8'),out=process.argv[3],root='http://127.0.0.1:19705/';
mkdirSync(out,{recursive:true});
async function main(){
 const browser=await chromium.launch();let pass=0;
 try{
  for(const register of ['plot','general'])for(const theme of ['light','dark'])for(const width of [480,1280]){
   const page=await browser.newPage({viewport:{width,height:800},colorScheme:theme});
   const requests=[],errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.route('**/*',r=>{
    if(r.request().url().startsWith(root)&&r.request().method()==='GET')return r.fulfill({contentType:'text/html',body:html});
    requests.push(r.request().method());return r.abort();
   });
   await page.goto(root+'?register='+register+'&theme='+theme);
   const open=page.getByRole('button',{name:'New expense'}), editor=page.locator('#editor'), confirm=page.locator('#confirm');
   const title=await page.locator('#heading').innerText();
   assert.match(title,register==='plot'?/Plot/:/General/);
   await open.click();await editor.waitFor();await page.goBack();await editor.waitFor({state:'hidden'});
   assert.equal(await confirm.isVisible(),false);
   assert.equal(await page.evaluate(()=>document.activeElement.id),'heading');
   await open.click();await editor.waitFor();
   await page.locator('#description').fill('Synthetic draft');
   await page.locator('#amount').fill('765');
   await page.goBack();
   await confirm.waitFor();
   assert.equal(await page.evaluate(()=>document.activeElement.id),'keep');
   const file=register==='plot'&&width===1280?theme+'-confirm.png':null;
   if(file)await page.screenshot({path:join(out,file),animations:'disabled'});
   await confirm.getByRole('button',{name:'Keep editing'}).click();
   await confirm.waitFor({state:'hidden'});
   assert.equal(await page.locator('#amount').inputValue(),'765');
   assert.equal(await page.locator('#description').inputValue(),'Synthetic draft');
   assert.equal(await page.evaluate(()=>document.activeElement.id),'amount');
   await editor.getByRole('button',{name:'Back',exact:true}).click();
   await confirm.waitFor();
   await page.keyboard.press('Escape');
   await confirm.waitFor({state:'hidden'});
   assert.equal(await page.locator('#amount').inputValue(),'765');
   await page.goBack();
   await confirm.waitFor();
   await confirm.getByRole('button',{name:'Discard draft'}).click();
   await editor.waitFor({state:'hidden'});
   assert.equal(await confirm.isVisible(),false);
   assert.equal(await page.evaluate(()=>document.activeElement.id),'heading');
   assert.equal(await page.locator('#heading').innerText(),title);
   await page.goForward();
   await editor.waitFor();
   assert.equal(await page.locator('#description').inputValue(),'');
   assert.equal(await page.locator('#amount').inputValue(),'');
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(requests,[]);assert.deepEqual(errors,[]);
   pass++;
   console.log(JSON.stringify({register,theme,width,cleanBack:true,dirtyGuard:true,retained:true,escapeKeptDraft:true,discardCleared:true,forwardOpenedClean:true,focusReturned:true,requests:0,file,status:'PASS'}));
   await page.close();
  }
 }finally{await browser.close()}
 console.log(JSON.stringify({pass}));
}
main().catch(e=>{console.error(e);process.exitCode=1});
