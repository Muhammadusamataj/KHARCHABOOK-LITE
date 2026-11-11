const { chromium } = require('playwright');
(async()=>{const [B,out,L]=process.argv.slice(2);const b=await chromium.launch();const p=await (await b.newContext({viewport:{width:1456,height:820}})).newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));
await p.goto(B+'/'); await p.waitForTimeout(2500); await p.screenshot({path:out+'/u6-after-home.png'});
console.log('TOAST: '+JSON.stringify((await p.textContent('body')).match(/Updated to [\d.]+[^.]*/)?.[0]||''));
await p.goto(B+'/?view=ledger&id='+L); await p.waitForSelector('#tbl tbody tr[data-id]'); await p.waitForTimeout(800);
const r=await p.evaluate(()=>{const w=document.querySelector('.tbl-wrap');return {hscroll:w.scrollWidth>w.clientWidth+1,rows:[...document.querySelectorAll('#tbl tbody tr[data-id]')].map(t=>Math.round(t.getBoundingClientRect().height))}});
console.log('TABLE: '+JSON.stringify(r)); await p.screenshot({path:out+'/u7-register-2.2.1.png'});
await p.goto(B+'/?view=settings&section=updates'); await p.waitForTimeout(800); await p.screenshot({path:out+'/u8-updates-after.png'});
console.log('ERR '+JSON.stringify(errs)); await b.close();})();
