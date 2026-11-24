const assert=require('node:assert/strict');
const {mkdirSync}=require('node:fs');
const {join}=require('node:path');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const root=process.env.QP_URL, out=process.env.QP_VALIDATION_IMAGES;
assert.ok(/^http:\/\/127\.0\.0\.1:\d+$/.test(root)&&process.env.QP_DISPOSABLE==='1'&&out);
mkdirSync(out,{recursive:true});
async function api(endpoint,data){
  const res=await fetch(root+'/api/'+endpoint,{method:data?'POST':'GET',headers:{'Content-Type':'application/json','X-KB':'1'},body:data?JSON.stringify(data):undefined});
  assert.ok(res.ok);return res.json();
}
const flows=[
  ['quick-description','qaDesc','', 'Add a description'],
  ['quick-amount','qaAmt','-5','Enter a valid amount'],
  ['editor-description','exDesc','',null],
  ['editor-amount','exAmt','-5',null],
  ['editor-date','exDate','',null],
  ['editor-quantity','exQty','invalid quantity','Quantity should be a number']
];
async function main(){
  const browser=await chromium.launch();
  let cases=0, safeguardFailures=0, feedbackGaps=0;
  try{
    for(const type of ['plot','general']){
      const ledger=await api('ledgers',{name:'Synthetic invalid '+type,type,opening:0});
      const endpoint='ledger/'+ledger.id;
      const before=(await api(endpoint)).items;
      for(const theme of ['light','dark'])for(const [name,field,invalid,expectedToast] of flows){
        if(type==='general'&&name==='editor-quantity')continue;
        const page=await browser.newPage({viewport:{width:1280,height:800},colorScheme:theme,reducedMotion:'reduce'});
        const quick=name.startsWith('quick'), errors=[], writes=[];
        page.on('pageerror',e=>errors.push(e.message));
        page.on('request',r=>{if(r.method()!=='GET'&&r.method()!=='HEAD'&&/\/api\/(?:expenses|purchase-group|payables)/.test(new URL(r.url()).pathname))writes.push(r.method())});
        await page.goto(quick?root:root+'/?view=ledger&id='+ledger.id);
        if(quick){
          await page.locator('#qaLedger').selectOption(ledger.id);
          await page.locator('#qaDesc').fill('Synthetic rejected item');
          await page.locator('#qaAmt').fill('1000');
        }else{
          await page.locator('.qp-register-heading [data-action=add]').click();
          await page.locator('#exDesc').fill('Synthetic rejected item');
          await page.locator('#exAmt').fill('1000');
          await page.locator('#exDate').fill('2026-11-17');
        }
        await page.locator('#'+field).fill(invalid);
        await page.locator(quick?'#qaForm button[type=submit]':'#exSave').click();
        if(expectedToast)await page.locator('#toasts').getByText(expectedToast,{exact:false}).waitFor({timeout:3500});
        const observed=await page.locator('#'+field).evaluate(e=>({
          focused:document.activeElement===e,invalidClass:e.classList.contains('invalid'),
          ariaInvalid:e.getAttribute('aria-invalid'),
          linkedDescriptions:(e.getAttribute('aria-describedby')||'').split(/\s+/).filter(Boolean).map(id=>document.getElementById(id)?.textContent.trim()).filter(Boolean),
          toast:[...document.querySelectorAll('#toasts .toast.err')].map(x=>x.textContent.trim()),
        }));
        const persisted=await api(endpoint);
        const unchanged=JSON.stringify(before)===JSON.stringify(persisted.items);
        const blocked=observed.focused&&observed.invalidClass&&writes.length===0&&unchanged&&errors.length===0;
        const feedback=observed.toast.length?'TEXT_TOAST':observed.linkedDescriptions.length?'LINKED_TEXT':'VISUAL_ONLY';
        if(!blocked)safeguardFailures++;
        if(feedback==='VISUAL_ONLY')feedbackGaps++;
        cases++;
        const screenshot=type==='plot'&&theme==='light'&&['quick-amount','editor-amount'].includes(name)?name+'.png':null;
        if(screenshot)await page.screenshot({path:join(out,screenshot),animations:'disabled'});
        console.log(JSON.stringify({type,theme,name,field,expected:{focus:field,writes:0,toast:expectedToast},
          observed:{...observed,writes:writes.length,rowsUnchanged:unchanged,errors},status:blocked?'PASS':'FAIL',feedback,screenshot}));
        await page.close();
      }
    }
  }finally{await browser.close()}
  console.log(JSON.stringify({cases,safeguardFailures,feedbackGaps}));
  if(safeguardFailures)process.exitCode=1;
}
main().catch(e=>{console.error(e);process.exitCode=1});
