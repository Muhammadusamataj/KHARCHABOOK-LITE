const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {createHash}=require('node:crypto');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const source='93eaff01960aaf100a8b33d3d899e3c8eacf5a22';
const staticDir=path.resolve(process.argv[2]);
const output=process.argv[3];
const fixture=JSON.parse(fs.readFileSync(path.join(output,'renderer-fixture.json'),'utf8'));
const original=fs.readFileSync(path.join(output,'synthetic-voucher-receipt.png'));
const root='http://127.0.0.1:19725';
const types={'.html':'text/html','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml','.woff2':'font/woff2'};

async function run(browser,width,theme,results){
  const viewport={width,height:850};
  const page=await browser.newPage({viewport,colorScheme:theme,reducedMotion:'reduce'});
  const other=[],errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',route=>{
    const req=route.request(), url=new URL(req.url());
    const json=data=>route.fulfill({json:data});
    if(url.origin===root){
      if(req.method()==='POST'&&url.pathname==='/api/window')return json({ok:true});
      if(req.method()==='GET'){
        const known={
          '/api/info':{version:'2.7.11',remote:false,prefs:{theme}},'/api/summary':fixture.summary,
          [`/api/ledger/${fixture.ledgerId}`]:fixture.ledger,'/api/meta':fixture.meta,
          [`/api/purchase-group/${fixture.groupId}`]:fixture.group,'/manifest.webmanifest':{},
        };
        if(Object.hasOwn(known,url.pathname))return json(known[url.pathname]);
        if([`/api/attachment/${fixture.attachmentId}`,`/api/attachment/${fixture.attachmentId}/thumb`].includes(url.pathname))
          return route.fulfill({contentType:'image/png',body:original});
        const relative=url.pathname==='/'?'index.html':url.pathname==='/favicon.svg'?'favicon.svg':url.pathname.replace(/^\/static\//,'');
        const file=path.resolve(staticDir,relative);
        if(file.startsWith(staticDir+path.sep)&&types[path.extname(file)]&&fs.existsSync(file))return route.fulfill({contentType:types[path.extname(file)],body:fs.readFileSync(file)});
      }
    }
    other.push(`${req.method()} ${url.pathname}`);
    return route.abort();
  });
  const rowSelector=width<860?'#mlist .m-row':'#tbody tr[data-id]';
  const rows=page.locator(rowSelector);
  const shared=page.getByRole('dialog',{name:'Shared Bill / Receipt'});
  const viewer=page.getByRole('dialog',{name:'Receipt viewer'});
  const record=(id,expected,actual,pass=true,screenshot=null)=>results.push({id,source,viewport,theme,expected,actual,status:pass?'PASS':'FAIL',screenshot});
  const shot=async state=>{const file=`${state}-${width}-${theme}.jpg`;await page.screenshot({path:path.join(output,file),type:'jpeg',quality:85,animations:'disabled'});return file};
  try{
    await page.goto(`${root}/?view=ledger&id=${fixture.ledgerId}`);
    const search=page.getByRole('searchbox',{name:'Search entries'});
    await search.fill('voucher:SYN-V701');
    await rows.first().waitFor();
    const expectedNames=['Synthetic cement','Synthetic transport'];
    const displayed=await rows.allTextContents();
    assert.equal(displayed.length,2);
    assert.ok(expectedNames.every(name=>displayed.some(row=>row.includes(name))));
    assert.ok(displayed.every(row=>!row.includes('Synthetic comparison')));
    record('exact-voucher-filter',{names:expectedNames,rows:2},{names:expectedNames,rows:displayed.length});
    for(const [index,id] of fixture.expenseIds.entries()){
      const clip=rows.locator(`[data-att="${id}"]`);
      await clip.click();
      await shared.waitFor();
      assert.match(await shared.innerText(),/Voucher SYN-V701.*2 items/s);
      assert.equal(await shared.locator('.sb-total .money').innerText(),'Rs 40,600');
      const opener=shared.getByRole('button',{name:'View original bill'});
      await opener.click();
      await viewer.waitFor();
      const image=viewer.getByRole('img',{name:'synthetic-v701.png'});
      await page.waitForFunction(()=>document.querySelector('.vw-img')?.naturalWidth===540);
      const digest=await image.evaluate(async node=>{
        const bytes=await (await fetch(node.src)).arrayBuffer();
        return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(n=>n.toString(16).padStart(2,'0')).join('');
      });
      assert.equal(digest,createHash('sha256').update(original).digest('hex'));
      assert.equal(await viewer.getByRole('button',{name:'Replace receipt'}).count(),0);
      record(`shared-original-from-line-${index+1}`,{exactBytes:true,sharedTotal:40600},{exactBytes:true,sharedTotal:40600,sha256:digest},true,index===0?await shot('shared-original'):null);
      await page.keyboard.press('Escape');
      await viewer.waitFor({state:'hidden'});
      assert.equal(await opener.evaluate(node=>document.activeElement===node),true);
      await shared.getByRole('button',{name:'Close',exact:true}).last().click();
      await shared.waitFor({state:'hidden'});
    }
    const clip=rows.locator(`[data-att="${fixture.expenseIds[0]}"]`);
    await clip.focus();
    await clip.press('Enter');
    const opened=await shared.waitFor({timeout:1700}).then(()=>true,()=>false);
    record('paperclip-enter',{sharedDialogOpened:true},{sharedDialogOpened:opened,focusedElement:await page.evaluate(()=>document.activeElement?.tagName)},opened,opened?null:await shot('keyboard-paperclip'));
    assert.deepEqual(other,[]);
    assert.deepEqual(errors,[]);
  } finally {await page.close();}
}

(async()=>{
  const browser=await chromium.launch(),results=[];
  try{
    for(const width of [480,1280])for(const theme of ['light','dark'])await run(browser,width,theme,results);
    const pass=results.filter(row=>row.status==='PASS').length;
    const summary={engine:`Chromium ${browser.version()}`,pass,fail:results.length-pass,externalRequests:0};
    fs.writeFileSync(path.join(output,'renderer-results.json'),JSON.stringify({summary,results},null,2)+'\n');
    console.log(JSON.stringify({summary,results}));
    if(summary.fail)process.exitCode=1;
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=2;});
