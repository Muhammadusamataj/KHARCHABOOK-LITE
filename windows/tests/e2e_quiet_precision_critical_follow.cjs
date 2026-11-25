const assert=require('node:assert/strict');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const {readFileSync}=require('node:fs');
const base=process.env.QP_URL;
async function api(path,body,raw=false){
 const r=await fetch(base+'/api/'+path,{method:body?'POST':'GET',headers:{'X-KB':'1',
 'Content-Type':raw?'application/octet-stream':'application/json',...(raw?{'X-Filename':'sample.png'}:{})},
 body:raw?body:body?JSON.stringify(body):undefined});
 assert(r.ok,path+' '+r.status);return r.json();
}
async function run(){
 const {id}=await api('ledgers',{name:'Synthetic receipt project',type:'plot'});
 const {id:eid}=await api('expenses',{ledger_id:id,date:'2026-11-12',voucher:'V44',description:'Synthetic bricks',amount:161000});
 const bytes=readFileSync(process.env.QP_RECEIPT);
 const original=await api('expense/'+eid+'/attachments',bytes,true);
 const before=await api('ledger/'+id);
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  const p=await browser.newPage({viewport:{width:1280,height:720}});
  p.setDefaultTimeout(30000);
  const el=s=>p.locator(s);
  const route='/?view=ledger&id='+id;
  await p.goto(base+route);
  await el('#q').waitFor();
  if(process.env.QP_RECEIPT_ONLY!=='1'){
  await p.locator('body').evaluate(e=>document.activeElement?.blur());
  await p.keyboard.press('/');
  assert(await el('#q').evaluate(e=>e===document.activeElement));
  await el('#q').evaluate(e=>e.blur());
  await p.keyboard.press('q');
  assert(await el('#qkDesc').evaluate(e=>e===document.activeElement));
  await el('#qkDesc').evaluate(e=>e.blur());
  await p.keyboard.press('v');
  await el('#vcForm').waitFor();
  await p.keyboard.press('Escape');
  await el('#vcForm').waitFor({state:'detached'});
  await p.keyboard.press('n');
  await el('#exDesc').fill('Abandoned draft');
  await p.keyboard.press('Escape');
  await el('#exForm').waitFor({state:'detached'});
  await p.keyboard.press('n');
  assert.equal(await el('#exDesc').inputValue(),'Abandoned draft');
  await el('#exForm .sheet-foot [data-close]').click();
  await el('#exForm').waitFor({state:'detached'});
  assert.deepEqual((await api('ledger/'+id)).items,before.items);
  console.log('PASS keyboard /, Q, V, N and Escape; unsaved draft survived reopen without posting');
  if(process.env.QP_KEYS_ONLY==='1')return;
  }
  await el('#tbody [data-att="'+eid+'"]').click();
  const viewer=el('.viewer');
  await viewer.locator('.vw-img').waitFor();
  if(process.env.QP_VIEWER_CAPTURE) {
    await p.screenshot({path:process.env.QP_VIEWER_CAPTURE, animations:'disabled'});
    if(process.env.QP_VIEWER_BASELINE==='1')return;
  }
  const replace=viewer.locator('[data-replace]');
  await replace.setInputFiles({name:'invalid.txt',mimeType:'text/plain',buffer:Buffer.from('invalid')});
  assert.equal((await api('expense/'+eid+'/attachments')).items[0].id,original.id);
  const response=p.waitForResponse(r=>r.url().includes('/attachment/'+original.id+'/replace'));
  const changed=Buffer.concat([bytes,Buffer.from('fixture')]);
  const [chooser]=await Promise.all([p.waitForEvent('filechooser'),viewer.getByRole('button',{name:'Replace receipt'}).press('Enter')]);
  await chooser.setFiles({name:'replacement.png',mimeType:'image/png',buffer:changed});
  assert((await response).ok());
  await viewer.getByText('replacement.png',{exact:true}).waitFor();
  const [stored]=(await api('expense/'+eid+'/attachments')).items;
  const download=await fetch(base+'/api/attachment/'+stored.id);
  assert(download.ok);
  assert.deepEqual(Buffer.from(await download.arrayBuffer()),changed);
  await viewer.locator('[data-rm]').click();
  await viewer.locator('[data-keep]').click();
  assert.equal((await api('expense/'+eid+'/attachments')).items.length,1);
  const deleteUrl='**/api/attachment/'+stored.id;
  await p.route(deleteUrl, route=>route.request().method()==='DELETE'
    ? route.fulfill({status:503,json:{error:'Disposable removal refused'}}) : route.continue());
  await viewer.locator('[data-rm]').click();
  await viewer.locator('[data-rm-yes]').click();
  await p.getByText('Disposable removal refused',{exact:true}).waitFor();
  assert.equal(await viewer.locator('.vw-name').innerText(),'replacement.png');
  assert.equal((await api('expense/'+eid+'/attachments')).items.length,1);
  await p.unroute(deleteUrl);
  await viewer.locator('[data-keep]').click();
  await viewer.locator('[data-rm]').click();
  await viewer.locator('[data-rm-yes]').click();
  await viewer.waitFor({state:'detached'});
  assert.equal((await api('expense/'+eid+'/attachments')).items.length,0);
  const after=await api('ledger/'+id);
  assert.equal(after.total,before.total);
  assert.deepEqual(after.items.map(({att,...row})=>row),before.items.map(({att,...row})=>row));
  console.log('PASS receipt viewer: invalid file rejected, replacement persisted, Keep canceled removal, confirmed removal retained accounting rows');
 }finally{await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
