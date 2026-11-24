const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);

const source = '93eaff01960aaf100a8b33d3d899e3c8eacf5a22';
const staticDir = path.resolve(process.argv[2]);
const output = process.argv[3];
const root = 'http://127.0.0.1:19724';
const ledgers = [{id:'plot',name:'Synthetic Plot',type:'plot',opening:50000},{id:'general',name:'Synthetic General',type:'general',opening:12000}];
const items = [['2026-10-10','Site preparation',12800,'expense'],['2026-11-04','Cement delivery',38400,'expense'],['2026-11-10','Transport to site',7600,'expense'],['2026-11-21','Materials returned',2500,'adjustment']].map(([date,description,amount,direction])=>({date,description,amount,direction}));
const contentType={'.html':'text/html','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml','.png':'image/png','.woff2':'font/woff2'};
fs.mkdirSync(output,{recursive:true});

async function audit(browser,width,theme,results) {
  const viewport={width,height:900};
  const page = await browser.newPage({viewport,colorScheme:theme,reducedMotion:'reduce'});
  const saves=[], inlines=[], unexpected=[], errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.addInitScript(() => {
    window.__reportOpened=[];
    window.open=(url,target)=>{ window.__reportOpened.push({url,target}); return null; };
  });
  await page.route('**/*',route=>{
    const request=route.request(),url=new URL(request.url()),method=request.method();
    const json=data=>route.fulfill({json:data});
    if(url.origin===root) {
      if(method==='GET'&&url.pathname==='/api/info')return json({version:'2.7.11',remote:false,prefs:{theme}});
      if(method==='GET'&&url.pathname==='/api/summary')return json({ledgers});
      if(method==='GET'&&/^\/api\/ledger\/(plot|general)$/.test(url.pathname)){
        const id=url.pathname.split('/').at(-1);
        return json({ledger:ledgers.find(x=>x.id===id),items:id==='plot'?items:[]});
      }
      if(method==='POST'&&url.pathname==='/api/window')return json({ok:true});
      if(method==='POST'&&url.pathname==='/api/export/save'){
        const payload=request.postDataJSON();
        saves.push(payload);
        return json({name:`synthetic-statement.${payload.kind}`,path:`Synthetic fixture only`});
      }
      if(method==='GET'&&url.pathname==='/export.pdf'){
        inlines.push(Object.fromEntries(url.searchParams));
        return route.fulfill({contentType:'text/html',body:'<!doctype html><title>Fixture</title><p>Intercepted PDF preview request · synthetic fixture</p>'});
      }
      if(method==='GET'&&url.pathname==='/manifest.webmanifest')return json({});
      const name=url.pathname==='/'?'index.html':url.pathname==='/favicon.svg'?'favicon.svg':url.pathname.replace(/^\/static\//,'');
      const local=path.resolve(staticDir,name);
      if(method==='GET'&&local.startsWith(staticDir+path.sep)&&contentType[path.extname(local)]&&fs.existsSync(local))
        return route.fulfill({contentType:contentType[path.extname(local)],body:fs.readFileSync(local)});
    }
    unexpected.push(`${method} ${url.pathname}`);
    return route.abort();
  });
  const report=page.locator('#rpFigs');
  const get=id=>page.locator(`#${id}`);
  const waitTotal=text=>page.waitForFunction(value=>document.querySelector('#rpFigs')?.textContent.includes(value),text);
  const figures=async()=>({labels:await report.locator('span').allTextContents(),amounts:await report.locator('b').allTextContents()});
  const capture=async name=>{
    const file=`${name}-${width}-${theme}.jpg`;
    await page.screenshot({path:path.join(output,file),type:'jpeg',quality:84,animations:'disabled'});
    return file;
  };
  const record=(id,selector,expected,actual,pass=true,screenshot=null)=>results.push({id,source,viewport,theme,selector,expected,actual,status:pass?'PASS':'FAIL',screenshot});
  try {
    await page.goto(`${root}/?view=report&id=plot`);
    await waitTotal('106,300');
    assert.deepEqual((await figures()).amounts,['Rs 50,000','Rs 56,300','Rs 106,300']);
    await get('rpPeriod').selectOption('custom');
    await get('rpFrom').fill('2026-11-01');
    await get('rpTo').fill('2026-11-30');
    const populated=await figures();
    assert.deepEqual(populated.amounts,['Rs 62,800','Rs 43,500','Rs 106,300']);
    assert.equal(populated.labels[1],'Expenses (3)');
    record('signed-figures','#rpFigs',['Rs 62,800','Rs 43,500','Rs 106,300'],populated);

    await get('rpFrom').fill('2026-12-01');
    await get('rpTo').fill('2026-12-31');
    const emptyPeriod=await figures();
    assert.deepEqual(emptyPeriod.amounts,['Rs 106,300','Rs 0','Rs 106,300']);
    assert.equal(emptyPeriod.labels[1],'Expenses (0)');
    record('zero-entry-period-keeps-opening','#rpFigs',['Rs 106,300','Rs 0','Rs 106,300'],emptyPeriod,true,width===480?await capture('zero-entry-period'):null);

    await get('rpTo').fill('2026-11-30');
    const reversed={from:await get('rpFrom').inputValue(),to:await get('rpTo').inputValue(),figuresVisible:await report.isVisible(),pdfEnabled:await get('rpPdf').isEnabled(),amounts:(await figures()).amounts};
    record('reversed-range-protected','#rpFrom, #rpTo, #rpFigs, #rpPdf',{figuresVisible:false,pdfEnabled:false},reversed,!reversed.figuresVisible&&!reversed.pdfEnabled,width===1280?await capture('reversed-range'):null);
    await get('rpTo').fill('2026-12-31');

    const route={ledger:'plot',from:'2026-12-01',to:'2026-12-31'};
    await get('rpPdf').click();
    await get('rpXlsx').click();
    await get('rpOpen').click();
    await page.waitForFunction(()=>window.__reportOpened.length===1);
    const opened=(await page.evaluate(()=>window.__reportOpened))[0];
    const params=Object.fromEntries(new URL(opened.url,root).searchParams);
    assert.deepEqual(saves,[{kind:'pdf',...route},{kind:'xlsx',...route}]);
    assert.deepEqual(params,{...route,inline:'1'});
    if(width>=861) await page.waitForFunction(()=>document.querySelector('#rpFrame')?.getAttribute('src')?.includes('from=2026-12-01&to=2026-12-31'));
    const frame=await get('rpFrame').getAttribute('src');
    if(width>=861)await page.frameLocator('#rpFrame').getByText('Intercepted PDF preview request · synthetic fixture').waitFor();
    const finalInlineRequested=inlines.some(x=>x.inline==='1'&&x.from===route.from&&x.to===route.to);
    assert.equal(Boolean(frame),width>=861);
    assert.equal(finalInlineRequested,width>=861);
    record('export-control-routing','#rpPdf, #rpXlsx, #rpOpen, #rpFrame',route,{saves,opened,inlineFrame:frame,inlineRequested:finalInlineRequested});

    await get('rpLedger').focus();
    await get('rpLedger').selectOption('general');
    await waitTotal('12,000');
    assert.deepEqual((await figures()).amounts,['Rs 12,000','Rs 0','Rs 12,000']);
    const retained={period:await get('rpPeriod').inputValue(),from:await get('rpFrom').inputValue(),to:await get('rpTo').inputValue(),active:await page.evaluate(()=>document.activeElement?.id||document.activeElement?.tagName),figures:await figures()};
    assert.deepEqual([retained.period,retained.from,retained.to],['custom',route.from,route.to]);
    record('register-switch-keeps-period','#rpLedger, #rpPeriod, #rpFigs',{period:'custom',from:route.from,to:route.to},retained);
    record('register-switch-retains-focus','#rpLedger',{active:'rpLedger'},{active:retained.active},retained.active==='rpLedger');
    assert.deepEqual(unexpected,[]);
    assert.deepEqual(errors,[]);
  } finally {await page.close();}
}

(async()=>{
  const browser=await chromium.launch(),results=[];
  try {
    for(const width of [480,768,1280,1440])for(const theme of ['light','dark'])await audit(browser,width,theme,results);
    const pass=results.filter(r=>r.status==='PASS').length;
    const summary={engine:`Chromium ${browser.version()}`,checks:results.length,pass,fail:results.length-pass,externalRequests:0};
    fs.writeFileSync(path.join(output,'results.json'),JSON.stringify({summary,results},null,2)+'\n');
    for(const result of results)console.log(JSON.stringify(result));
    console.log(JSON.stringify({summary}));
    if(summary.fail)process.exitCode=1;
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=2;});
