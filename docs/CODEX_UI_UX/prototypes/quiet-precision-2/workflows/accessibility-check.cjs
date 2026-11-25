const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const html = readFileSync(process.argv[2], 'utf8');
const url = 'http://127.0.0.1:19701/';
const widths = Object.fromEntries('accounts report payables receipt projects search settings pair offline conflict hisab udhaar party mobileproject'.split(' ').map((id,i)=>[id,i<7?1440:392]));

async function main() {
  const browser = await chromium.launch();
  let cases=0, failures=0;
  try {
    for (const [screen,defaultWidth] of Object.entries(widths)) for (const theme of ['light','dark']) {
      const width=Number(process.argv[3])||defaultWidth;
      const page = await browser.newPage({viewport:{width,height:850},colorScheme:theme,reducedMotion:'reduce'});
      await page.route('**/*', r => r.request().url().startsWith(url)
        ? r.fulfill({contentType:'text/html',body:html}) : r.abort());
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.goto(url+'?screen='+screen+'&theme='+theme);
      await page.locator('h1').waitFor();
      const sample=await page.evaluate(()=>{
        const xyz=s=>s.match(/[\d.]+/g)?.map(Number);
        const lum=a=>a.slice(0,3).map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4).reduce((s,x,i)=>s+x*[.2126,.7152,.0722][i],0);
        const contrast=(a,b)=>(Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
        const getBg=el=>{
          for(let p=el;p;p=p.parentElement){
            const s=getComputedStyle(p),a=xyz(s.backgroundColor);
            if(s.backgroundImage!=='none'||s.opacity!=='1'||(a?.[3]>0&&a?.[3]<1))return null;
            if(a?.length===3||a?.[3]===1)return a;
          }
          return null;
        };
        const nodes=[...document.querySelectorAll('h1,h2,.subtitle,.context,.hint,.footer,.pill,.notice,.notice p,.list small,.btn,th,td')]
          .filter(el=>el.getClientRects().length&&el.textContent.trim());
        const ratios=nodes.flatMap(el=>{const bg=getBg(el),color=xyz(getComputedStyle(el).color);return bg&&color?[{label:el.textContent.trim().replace(/\s+/g,' ').slice(0,80),ratio:+contrast(bg,color).toFixed(2)}]:[]});
        return {samples:ratios.length,skipped:nodes.length-ratios.length,lowest:ratios.sort((a,b)=>a.ratio-b.ratio)[0],
          below:ratios.filter(x=>x.ratio<4.5),overflow:document.documentElement.scrollWidth>innerWidth};
      });
      const record={screen,theme,width,heading:await page.locator('h1').innerText(),...sample};
      try {
        await page.keyboard.press('Tab');
        const focus=await page.evaluate(()=>({id:document.activeElement.id,visible:document.activeElement.matches(':focus-visible'),outline:getComputedStyle(document.activeElement).outlineWidth}));
        assert.deepEqual(focus,{id:'screen',visible:true,outline:'3px'});
        await page.keyboard.press('Tab');
        assert.equal(await page.evaluate(()=>document.activeElement.id),'theme');
        await page.keyboard.press('Enter');
        const next=theme==='light'?'dark':'light';
        await page.waitForURL('**/?screen='+screen+'&theme='+next);
        assert.equal(await page.locator('html').getAttribute('data-theme'),next);
        assert.equal(await page.locator('h1').innerText(),record.heading);
        await page.keyboard.press('Tab');
        assert.equal(await page.evaluate(()=>document.activeElement.id),'screen');
        const order=Object.keys(widths), index=order.indexOf(screen);
        const target=order[index===order.length-1?index-1:index+1];
        await page.keyboard.press(index===order.length-1?'ArrowUp':'ArrowDown');
        await page.waitForURL('**/?screen='+target+'&theme='+next,{timeout:4500});
        assert.ok(!sample.overflow&&!sample.below.length&&!sample.skipped);
        assert.deepEqual(errors,[]);
        record.status='PASS';
      } catch (e){record.status='FAIL';record.error=e.message.split('\n')[0];failures++;}
      console.log(JSON.stringify(record));
      cases++;
      await page.close();
    }
  } finally { await browser.close(); }
  console.log(JSON.stringify({cases,pass:cases-failures,fail:failures}));
  if(failures)process.exitCode=1;
}
main().catch(e=>{console.error(e);process.exitCode=1});
