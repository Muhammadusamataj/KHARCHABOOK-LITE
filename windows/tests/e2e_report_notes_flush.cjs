'use strict';
// Regression: a note typed immediately before Export must be in the export payload.
// Also checks the narrow-screen preview hint and the live figures region.
const assert=require('node:assert/strict');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const base=process.env.QP_URL, root=process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE==='1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base||'') && root);
const api=async(r,body)=>{const x=await fetch(base+'/api/'+r,{method:body?'POST':'GET',headers:{'X-KB':'1','Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const t=await x.text();if(!x.ok)throw new Error(r+' '+x.status+' '+t);return JSON.parse(t);};
async function run(){
 if (process.env.QP_EXPECT_DB) assert.equal((await api('info')).db,process.env.QP_EXPECT_DB);
 const l=await api('ledgers',{name:'Report notes flush',type:'general',opening:1000});
 await api('expenses',{ledger_id:l.id,date:'2026-11-02',description:'audit entry',amount:500});
 const b=await chromium.launch({channel:'msedge'});
 try{
  const p=await b.newPage({viewport:{width:1280,height:800},reducedMotion:'reduce'});
  p.setDefaultTimeout(30000);
  await p.goto(base+'/?view=report&id='+l.id);
  await p.locator('#rpNotes').waitFor();
  assert.equal(await p.locator('#rpFigs').getAttribute('aria-live'),'polite');
  assert.equal(await p.locator('.qp-report-narrow-hint').isVisible(),false,'hint hidden on wide screen');
  assert.equal(await p.locator('#rpPdf').isVisible(),true,'desktop PDF action is visible in the header');
  assert.equal(await p.locator('#rpPdfBottom').isVisible(),false,'desktop does not duplicate the PDF action');
  await p.evaluate(()=>window.scrollTo(0,document.documentElement.scrollHeight));
  await p.waitForTimeout(100);
  const stickyPdf=await p.locator('#rpPdf').boundingBox();
  assert(stickyPdf && stickyPdf.y>=0 && stickyPdf.y<30,'PDF action stays visible while scrolling');
  await p.evaluate(()=>window.scrollTo(0,0));
  console.log('PASS report figures are live and wide layout unchanged');

  const marker='flush-marker-9231';
  await p.locator('#rpNotes').fill(marker);
  const captured=new Promise((resolve,reject)=>{
   const t=setTimeout(()=>reject(new Error('no export request captured')),15000);
   p.on('request',r=>{ if(r.url().includes('/api/export/save')){ clearTimeout(t); resolve(r.postData()||''); } });
  });
  await p.locator('#rpPdf').click();       // immediate click, inside the 700 ms debounce
  const payload=await captured;
  assert.ok(payload.includes(marker),'note missing from immediate export payload: '+payload.slice(0,300));
  console.log('PASS note reaches export immediately after typing');

  await p.locator('#rpFrame[src*="/export.pdf"]').waitFor();
  await p.locator('#rpPeriod').selectOption('custom');
  await p.locator('#rpFrom').fill('2026-11-30');
  await p.locator('#rpTo').fill('2026-11-01');
  await p.locator('#rpDateErr').waitFor();
  assert.equal(await p.locator('#rpPreview').isVisible(),false,'invalid dates hide the previous statement');
  assert.equal(await p.locator('#rpFrame').getAttribute('src'),null);
  for(const id of ['rpPdf','rpPdfBottom','rpXlsx','rpOpen','rpShare']){
   assert.equal(await p.locator(`#${id}`).isDisabled(),true);
  }
  await p.locator('#rpTo').fill('2026-12-01');
  await p.locator('#rpPreview').waitFor();
  await p.locator('#rpFrame[src*="from=2026-11-30"][src*="to=2026-12-01"]').waitFor();
  assert.equal(await p.locator('#rpPdf').isEnabled(),true);
  console.log('PASS reversed dates clear the old statement and corrected dates load a fresh preview');

  await p.setViewportSize({width:480,height:900});
  await p.goto(base+'/?view=report&id='+l.id);
  await p.locator('.qp-report-narrow-hint').waitFor({state:'visible'});
  assert.equal(await p.locator('#rpPreview').isVisible(),false,'preview hidden at 800px');
  assert.equal(await p.locator('#rpPdf').isVisible(),false,'sticky desktop action hidden on narrow screens');
  assert.equal(await p.locator('#rpPdfBottom').isVisible(),true,'mobile keeps the original export action at the end');
  console.log('PASS narrow screen explains where to view the PDF');
 } finally { await b.close(); }
}
run().then(()=>console.log('PASS report notes flush and narrow hint'),e=>{console.error(e);process.exit(1)});
