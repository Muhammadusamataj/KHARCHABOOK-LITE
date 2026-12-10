'use strict';
// Needs Attention belongs beside Tidy up near the top of Overview, not at the bottom.
const assert=require('node:assert/strict');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const base=process.env.QP_URL, root=process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE==='1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base||'') && root);
const api=async(r,body)=>{const x=await fetch(base+'/api/'+r,{method:body?'POST':'GET',headers:{'X-KB':'1','Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const t=await x.text();if(!x.ok)throw new Error(r+' '+x.status+' '+t);return JSON.parse(t);};
async function run(){
 const l=await api('ledgers',{name:'Overview review order',type:'general',opening:1000});
 await api('expenses',{ledger_id:l.id,date:'2026-11-02',description:'overview entry',amount:500});
 const b=await chromium.launch({channel:'msedge'});
 try{
  const p=await b.newPage({viewport:{width:1280,height:800},reducedMotion:'reduce'});
  p.setDefaultTimeout(30000);
  await p.goto(base+'/');
  const review=p.locator('.qp-home-review');
  await review.waitFor();
  assert.equal(await p.locator('.qp-home-review').count(),1,'one review banner');
  await p.locator('#tidyLine').waitFor(); await p.locator('.qp-balance-hero').waitFor();   // both drawn before measuring (a box read mid-render was null)
  const tidy=await p.locator('#tidyLine').boundingBox();
  const rb=await review.boundingBox();
  const hero=await p.locator('.qp-balance-hero').boundingBox();
  assert.ok(rb.y>=tidy.y,'review banner below tidy line');
  assert.ok(rb.y<hero.y,'review banner above spending hero');
  assert.ok(hero.y+hero.height<=800,'spending overview fits the initial desktop viewport');
  const glance=p.locator('.qp-mobile-spending-summary');
  assert.equal(await glance.isVisible(),false,'mobile summary is hidden on desktop');
  await p.setViewportSize({width:390,height:844});
  assert.equal(await glance.isVisible(),true,'mobile spending summary is visible');
  const glanceBox=await glance.boundingBox();
  assert.ok(glanceBox.y+glanceBox.height<=844,'mobile summary fits in the initial viewport');
  const compact=text=>text.replace(/\s+/g,'');
  assert.equal(compact(await glance.locator('[data-mobile-spending-total]').innerText()),compact(await p.locator('.qp-hero-value').innerText()));
  assert.equal(compact(await glance.locator('[data-mobile-spending-month]').innerText()),
    compact(await p.locator('.qp-hero-stat').filter({hasText:'This month'}).locator('strong').innerText()));
  await p.setViewportSize({width:1280,height:800});
  console.log('PASS Needs Attention sits beside Tidy up near the top of Overview');
  await review.getByRole('button',{name:/Review now/}).click();
  await p.locator('.qp-attention-page').waitFor();
  assert.match(await p.locator('.qp-attention-heading').innerText(),/Needs Attention/);
  console.log('PASS Review now opens the Needs Attention page');
 } finally { await b.close(); }
}
run().then(()=>console.log('PASS dashboard review order'),e=>{console.error(e);process.exit(1)});
