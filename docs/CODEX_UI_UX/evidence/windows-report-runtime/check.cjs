const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);

const source = '93eaff01960aaf100a8b33d3d899e3c8eacf5a22';
const staticDir = path.resolve(process.argv[2]);
const output = process.argv[3];
const root = 'http://127.0.0.1:19724';
const typography = process.argv[4] === '--typography';
const longName = 'Synthetic Plot 08 · Foundation and retaining wall extension — تعمیراتی منصوبہ';
const ledgers = [{id:'plot',name:typography?longName:'Synthetic Plot',type:'plot',opening:typography?987654321:50000},{id:'general',name:'Synthetic General',type:'general',opening:12000}];
const rows = typography ? [['2026-11-10','Synthetic high-value expense',24691356,'expense']] : [['2026-10-10','Site preparation',12800,'expense'],['2026-11-04','Cement delivery',38400,'expense'],['2026-11-10','Transport to site',7600,'expense'],['2026-11-21','Materials returned',2500,'adjustment']];
const items = rows.map(([date,description,amount,direction])=>({date,description,amount,direction}));
const contentType={'.html':'text/html','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml','.png':'image/png','.woff2':'font/woff2'};
fs.mkdirSync(output,{recursive:true});

async function measureTypography(page, viewport, theme, results) {
  await page.locator('#rpFigs b').last().waitFor();
  await page.evaluate(() => document.fonts.ready);
  const reported = await page.locator('#rpFigs b').allTextContents();
  const expected = ['Rs 987,654,321','Rs 24,691,356','Rs 1,012,345,677'];
  assert.deepEqual(reported,expected);
  const metrics = await page.evaluate(() => {
    const select=document.querySelector('#rpLedger');
    const canvas=document.createElement('canvas').getContext('2d');
    const measure=(node,text)=>{
      const style=getComputedStyle(node);
      canvas.font=`${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
      return Math.ceil(canvas.measureText(text).width);
    };
    const renderedDigits=(node,text)=>{
      const probe=document.createElement('span');
      probe.style.cssText='position:absolute;visibility:hidden;white-space:nowrap';
      probe.textContent=text;
      node.append(probe);
      const width=Number(probe.getBoundingClientRect().width.toFixed(2));
      probe.remove();
      return width;
    };
    const sample = (selector, checkDigits=false) => [...document.querySelectorAll(selector)].map(node=>{
      const style=getComputedStyle(node), box=node.getBoundingClientRect();
      const type={text:node.textContent.trim(),fontSize:style.fontSize,fontWeight:style.fontWeight,fontFamily:style.fontFamily,
        lineHeight:style.lineHeight,fontVariantNumeric:style.fontVariantNumeric,width:Math.round(box.width),insideViewport:box.left>=0&&box.right<=innerWidth,
      };
      return checkDigits?{...type,narrowDigitsPx:renderedDigits(node,'1111111111'),wideDigitsPx:renderedDigits(node,'8888888888')}:type;
    });
    const style=getComputedStyle(select);
    const textWidth=measure(select,select.selectedOptions[0].textContent);
    const contentWidth=select.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight);
    return {theme:document.documentElement.dataset.theme,documentWidth:document.documentElement.scrollWidth,
      select:{value:select.selectedOptions[0].textContent,textWidth,contentWidth,fontSize:style.fontSize,fontFamily:style.fontFamily,labelFits:textWidth<=contentWidth},
      title:sample('h1.title'),sectionHeading:sample('.report-side h2'),figures:sample('#rpFigs b',true)};
  });
  assert.equal(metrics.theme,theme);
  let screenshot=null;
  if([480,1280].includes(viewport.width)){
    screenshot=`report-long-label-${viewport.width}-${theme}.jpg`;
    await page.locator('.qp-report-side').screenshot({path:path.join(output,screenshot),type:'jpeg',quality:86,animations:'disabled'});
  }
  const add=(id,selector,expected,actual,pass,file=null)=>results.push({id,selector,source,viewport,theme,expected,actual,status:pass?'PASS':'FAIL',screenshot:file});
  add('mixed-language-register-label-fit','#rpLedger',{labelFits:true},metrics.select,metrics.select.labelFits,screenshot);
  add('large-rupee-figures','#rpFigs b',{amounts:expected,insideViewport:true},{amounts:reported,figures:metrics.figures},metrics.figures.every(item=>item.insideViewport));
  add('tabular-digits','#rpFigs b',{equalDigitWidths:true},metrics.figures.map(({narrowDigitsPx,wideDigitsPx})=>({narrowDigitsPx,wideDigitsPx})),metrics.figures.every(item=>item.narrowDigitsPx===item.wideDigitsPx));
  add('report-typography-reflow','html, h1.title, .report-side h2',{documentWidth:viewport.width},{documentWidth:metrics.documentWidth,title:metrics.title,sectionHeading:metrics.sectionHeading},metrics.documentWidth===viewport.width);
}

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
    if(typography){
      await measureTypography(page,viewport,theme,results);
      assert.deepEqual(unexpected,[]);
      assert.deepEqual(errors,[]);
      return;
    }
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
    const widths=typography?[320,384,480,640,768,1280,1440]:[480,768,1280,1440];
    for(const width of widths)for(const theme of ['light','dark'])await audit(browser,width,theme,results);
    const pass=results.filter(r=>r.status==='PASS').length;
    const summary={engine:`Chromium ${browser.version()}`,checks:results.length,pass,fail:results.length-pass,externalRequests:0};
    fs.writeFileSync(path.join(output,'results.json'),JSON.stringify({summary,results},null,2)+'\n');
    for(const result of results)console.log(JSON.stringify(result));
    console.log(JSON.stringify({summary}));
    if(summary.fail)process.exitCode=1;
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=2;});
