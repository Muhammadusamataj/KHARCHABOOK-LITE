const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const html=fs.readFileSync(process.argv[2],'utf8');
const out=process.argv[3];
const root='http://127.0.0.1:19726/';
const expectedSha='2c6403610baff1acf80bf3b4de63d184aaa9f8e9d8b0f414b10e174eee6f780c';
fs.mkdirSync(out,{recursive:true});

async function check(browser,width,theme,results){
  const viewport={width,height:850};
  const page=await browser.newPage({viewport,colorScheme:theme,reducedMotion:'reduce'});
  const external=[],errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',route=>{
    if(route.request().url().startsWith(root)&&route.request().method()==='GET')return route.fulfill({contentType:'text/html',body:html});
    external.push(route.request().method());
    return route.abort();
  });
  const focus=node=>node.evaluate(element=>document.activeElement===element);
  const record=(test,actual)=>results.push({test,viewport,theme,actual,status:'PASS'});
  const screenshot=async state=>{
    if(width!==480)return null;
    const name=`${state}-480-${theme}.jpg`;
    await page.screenshot({path:path.join(out,name),type:'jpeg',quality:86});
    return name;
  };
  try{
    await page.goto(`${root}?theme=${theme}`);
    const query=page.getByRole('searchbox',{name:'Search entries'});
    await query.fill('voucher:SYN-V701');
    assert.equal(await page.locator('#rows>li').count(),2);
    assert.equal(await page.getByRole('status').innerText(),'2 entries · Filtered total Rs 40,600');
    assert.match(await page.getByRole('region',{name:'Register balance'}).innerText(),/Rs 55,100/);
    record('exact-filter-retains-register-total',{selectedRows:2,filtered:40600,closing:55100});

    const cement=page.getByRole('button',{name:'View receipt for Synthetic cement'});
    const transport=page.getByRole('button',{name:'View receipt for Synthetic transport'});
    const entry=page.getByRole('button',{name:'Open Synthetic cement details'});
    const shared=page.getByRole('dialog',{name:'Shared receipt'});
    const details=page.getByRole('dialog',{name:'Synthetic cement'});
    const viewer=page.getByRole('dialog',{name:'Original receipt'});
    const viewOriginal=shared.getByRole('button',{name:'View original bill'});
    const target=await cement.evaluate(node=>({native:node.tagName==='BUTTON',height:node.getBoundingClientRect().height,width:node.getBoundingClientRect().width,nested:Boolean(node.parentElement.closest('button'))}));
    assert.ok(target.native&&!target.nested&&target.height>=44&&target.width>=44);
    await query.focus();await page.keyboard.press('Tab');
    assert.equal(await focus(entry),true);
    await page.keyboard.press('Tab');
    assert.equal(await focus(cement),true);
    assert.equal(await cement.evaluate(node=>getComputedStyle(node).outlineWidth),'3px');
    const focusCapture=await screenshot('receipt-keyboard-focus');
    record('separate-receipt-and-entry-tab-stops',{...target,focusOutline:3,screenshot:focusCapture});
    await page.keyboard.press('Enter');
    await shared.waitFor();
    assert.equal(await focus(viewOriginal),true);
    assert.match(await shared.innerText(),/Voucher SYN-V701 · 2 items/);
    assert.match(await shared.innerText(),/Rs 40,600/);
    await page.keyboard.press('Escape');
    await shared.waitFor({state:'hidden'});
    assert.equal(await focus(cement),true);
    record('enter-opens-shared-bill-and-escape-returns',{focusReturned:true,items:2});

    await transport.focus();await page.keyboard.press('Space');
    await shared.waitFor();
    assert.equal(await focus(viewOriginal),true);
    await page.keyboard.press('Enter');
    await viewer.waitFor();
    const img=viewer.getByRole('img');
    await page.waitForFunction(()=>document.querySelector('#photo')?.naturalWidth===540);
    const digest=await img.evaluate(async image=>{
      const bytes=await (await fetch(image.src)).arrayBuffer();
      return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
    });
    assert.equal(digest,expectedSha);
    const previewCapture=await screenshot('receipt-original-viewer');
    await page.keyboard.press('Escape');
    await viewer.waitFor({state:'hidden'});
    assert.equal(await focus(viewOriginal),true);
    await page.keyboard.press('Escape');
    await shared.waitFor({state:'hidden'});
    assert.equal(await focus(transport),true);
    record('space-opens-original-and-nested-focus-returns',{sha256:digest,focusReturned:true,screenshot:previewCapture});

    await entry.press('Enter');
    await details.waitFor();
    assert.equal(await shared.isVisible(),false);
    await details.getByRole('button',{name:'Close details'}).click();
    await details.waitFor({state:'hidden'});
    assert.equal(await focus(entry),true);
    await cement.click();
    await shared.waitFor();
    await shared.getByRole('button',{name:'Close receipt'}).click();
    await shared.waitFor({state:'hidden'});
    assert.equal(await focus(cement),true);
    record('entry-and-pointer-actions-stay-independent',{detailFocus:true,pointerFocus:true});

    const documentWidth=await page.evaluate(()=>document.documentElement.scrollWidth);
    assert.equal(documentWidth,width);
    assert.deepEqual(external,[]);
    assert.deepEqual(errors,[]);
    record('reflow-and-isolation',{documentWidth,externalRequests:0,pageErrors:0});
  } finally {await page.close();}
}

(async()=>{
  const browser=await chromium.launch(),results=[];
  try{
    for(const width of [360,480,768,1280])for(const theme of ['light','dark'])await check(browser,width,theme,results);
    const summary={engine:`Chromium ${browser.version()}`,pass:results.length,fail:0};
    fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({summary,results},null,2)+'\n');
    console.log(JSON.stringify(summary));
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
