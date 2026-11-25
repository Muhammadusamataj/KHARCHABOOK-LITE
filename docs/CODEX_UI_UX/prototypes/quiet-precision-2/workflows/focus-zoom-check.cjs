const { readFileSync, mkdirSync } = require('node:fs');
const { join } = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const html=readFileSync(process.argv[2],'utf8'), out=process.argv[3], url='http://127.0.0.1:19702/';
const workflows='accounts report payables receipt projects search settings pair offline conflict hisab udhaar party mobileproject'.split(' ');
mkdirSync(out,{recursive:true});
async function main(){
  const browser=await chromium.launch();
  let failures=0, cases=0;
  try {
    for (const [i,screen] of workflows.entries()) for (const theme of ['light','dark']) {
      const width=i<7?1440:780;
      const page=await browser.newPage({viewport:{width,height:850},colorScheme:theme,reducedMotion:'reduce'});
      await page.route('**/*',r=>r.request().url().startsWith(url)?r.fulfill({contentType:'text/html',body:html}):r.abort());
      await page.goto(url+'?screen='+screen+'&theme='+theme);
      await page.locator('h1').waitFor();
      const setup=await page.evaluate(()=>{
        document.documentElement.style.zoom='2';
        const stops=[...document.querySelectorAll('a[href],button,input,select,textarea,[tabindex]')].filter(x=>x.getClientRects().length&&!x.disabled&&x.tabIndex>=0);
        stops.forEach((x,i)=>x.dataset.auditStop=i);
        const table=document.querySelector('.table-wrap');
        return {expected:stops.length,zoom:getComputedStyle(document.documentElement).zoom,
          documentOverflow:document.documentElement.scrollWidth-document.documentElement.clientWidth,
          tableOverflow:table?table.scrollWidth-table.clientWidth:null};
      });
      const stops=[];
      for(let j=0;j<setup.expected;j++){
        await page.keyboard.press('Tab');
        const stop=await page.evaluate(()=>{
          const e=document.activeElement,s=getComputedStyle(e),r=e.getBoundingClientRect();
          const label=e.getAttribute('aria-label')||Array.from(e.labels||[],x=>x.textContent.trim()).join(' ')||e.textContent.trim();
          return {order:e.dataset.auditStop,tag:e.tagName,label:label.replace(/\s+/g,' ').slice(0,75),focusVisible:e.matches(':focus-visible'),
            outline:s.outlineStyle+' '+s.outlineWidth, horizontallyVisible:r.left>=-1&&r.right<=innerWidth+1};
        });
        stops.push(stop);
      }
      await page.keyboard.press('Shift+Tab');
      const reverse=await page.evaluate(()=>Number(document.activeElement.dataset.auditStop));
      const issues=[];
      if(setup.documentOverflow>1)issues.push('document horizontal overflow');
      if(stops.some((x,j)=>Number(x.order)!==j))issues.push('Tab sequence differed from DOM order');
      if(stops.some(x=>!x.label))issues.push('keyboard stop missing sampled label');
      if(stops.some(x=>!x.focusVisible||x.outline.startsWith('none')||!x.horizontallyVisible))issues.push('keyboard stop has missing or clipped visible focus');
      if(process.env.QP_REQUIRE_RING==='1'&&stops.some(x=>x.outline!=='solid 3px'))issues.push('keyboard stop does not use the 3 px focus token');
      if(reverse!==setup.expected-2)issues.push('Shift+Tab did not return to previous stop');
      let file=null;
      if((screen==='search'||screen==='pair')&&theme==='dark'){
        file=screen+'-dark-200.png';
        await page.locator('input').focus();
        await page.screenshot({path:join(out,file),animations:'disabled'});
      }
      cases++;if(issues.length)failures++;
      console.log(JSON.stringify({screen,theme,width,setup,stops,reverse,status:issues.length?'FAIL':'PASS',issues,file}));
      await page.close();
    }
  } finally {await browser.close()}
  console.log(JSON.stringify({cases,pass:cases-failures,fail:failures,method:'CSS zoom 2 on the document'}));
}
main().catch(e=>{console.error(e);process.exitCode=1});
