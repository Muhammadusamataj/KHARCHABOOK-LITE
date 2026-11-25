const assert=require('node:assert/strict');
const {readFileSync,mkdirSync}=require('node:fs');
const {join}=require('node:path');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const html=readFileSync(process.argv[2],'utf8'),out=process.argv[3],root='http://127.0.0.1:19704/';
mkdirSync(out,{recursive:true});
const fields={
  description:['Cement delivery','','Enter a description for this expense.'],
  amount:['765','-5','Enter an amount of zero or more, in rupees.'],
  date:['2026-11-24','','Choose the expense date.'],
};
async function main(){
  const browser=await chromium.launch();
  let pass=0;
  try{
    for(const register of ['plot','general'])for(const theme of ['light','dark'])for(const width of [480,1280]){
      const page=await browser.newPage({viewport:{width,height:800},colorScheme:theme,reducedMotion:'reduce'});
      const other=[];const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.route('**/*',r=>{
        if(r.request().url().startsWith(root)&&r.request().method()==='GET')return r.fulfill({contentType:'text/html',body:html});
        other.push(r.request().method());return r.abort();
      });
      await page.goto(root+'?screen=expense&theme='+theme+'&register='+register);
      const dialog=page.getByRole('dialog',{name:'New expense'});
      await dialog.waitFor();
      assert.match(await dialog.locator('select').first().inputValue(),register==='plot'?/Plot/:/General/);
      for(const [key,[valid,bad,expectedText]] of Object.entries(fields)){
        for(const [name,[value]] of Object.entries(fields))await dialog.locator('#demo-'+name).fill(value);
        const field=dialog.locator('#demo-'+key);
        await field.fill(bad);
        await dialog.getByRole('button',{name:'Save',exact:true}).click();
        const error=dialog.locator('#demo-'+key+'-error');
        await error.waitFor();
        assert.equal(await error.innerText(),expectedText);
        assert.equal(await field.getAttribute('aria-invalid'),'true');
        assert.equal(await field.getAttribute('aria-describedby'),'demo-'+key+'-error');
        assert.ok(await field.evaluate(e=>document.activeElement===e));
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        const image=key==='amount'&&register==='plot'?theme+'-'+width+'.png':null;
        if(image)await page.screenshot({path:join(out,image),animations:'disabled'});
        await field.fill(valid);
        await error.waitFor({state:'hidden'});
        assert.equal(await field.getAttribute('aria-invalid'),null);
        assert.equal(await field.getAttribute('aria-describedby'),null);
        await dialog.getByRole('button',{name:'Save',exact:true}).click();
        assert.match(await dialog.getByRole('status').innerText(),/Validation passed/);
        assert.deepEqual(errors,[]);
        assert.deepEqual(other,[]);
        console.log(JSON.stringify({register,theme,width,field:key,text:expectedText,focused:true,linked:true,clearedOnCorrection:true,requests:0,image,status:'PASS'}));
        pass++;
      }
      await page.close();
    }
  }finally{await browser.close()}
  console.log(JSON.stringify({pass}));
}
main().catch(e=>{console.error(e);process.exitCode=1});
