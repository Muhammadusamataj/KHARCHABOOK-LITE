const assert = require('node:assert/strict');
const {chromium} = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
async function api(path, body) {
  const r = await fetch(base+'/api/'+path, {
    method: body?'POST':'GET', headers:{'X-KB':'1','Content-Type':'application/json'},
    body:body?JSON.stringify(body):undefined
  });
  assert(r.ok, path + ' ' + r.status);
  return r.json();
}
async function main() {
  const {id} = await api('ledgers',{name:'Synthetic acceptance project',type:'plot'});
  await api('expenses',{ledger_id:id,date:'2026-11-12',voucher:'V44',description:'Synthetic bricks',amount:161000,qty:7000,rate:23000,rate_basis:1000});
  const before = await api('ledger/'+id);
  const b = await chromium.launch({channel:'msedge',headless:true});
  try {
    const p = await b.newPage({viewport:{width:1280,height:720}});
    p.setDefaultTimeout(30000);
    const errors = [];
    p.on('pageerror',e=>errors.push(e.message));
    const el = s=>p.locator(s);
    const section = name=>p.goto(base+'/?view=settings&section='+name);
    const submit = async (path, action)=>{
      const pending = p.waitForResponse(r=>r.url().includes('/api/'+path) && r.request().method()!=='GET');
      await action();
      const r = await pending;
      assert(r.ok(), path+' '+r.status());
      return r.json();
    };
    await section('backup');
    await el('#bkTransfer').click();
    await el('#trProt').check();
    await el('#trPw').fill('short');
    await p.getByRole('button',{name:'Save to Downloads',exact:true}).click();
    await p.getByText('Use a password of at least 6 characters',{exact:true}).waitFor();
    await p.keyboard.press('Escape');
    await el('#trPw').waitFor({state:'detached'});
    await el('#bkTransfer').click();
    await el('#trProt').check();
    await el('#trPw').fill('fixture-protection');
    const bundle = await submit('backup/save',()=>p.getByRole('button',{name:'Save to Downloads',exact:true}).click());
    assert.equal(bundle.encrypted,true);
    await el('#bkFile').setInputFiles(bundle.path);
    await el('#ulPw').fill('incorrect-password');
    await el('#ulGo').click();
    await p.waitForFunction(()=>!!document.querySelector('#ulErr')?.textContent);
    assert.equal(await el('#rsGo').count(),0);
    await el('[aria-labelledby=ulT] .sheet-foot [data-close]').click();
    await el('#ulPw').waitFor({state:'detached'});
    await el('#bkFile').setInputFiles(bundle.path);
    await el('#ulPw').fill('fixture-protection');
    await el('#ulGo').click();
    await el('#rsGo').waitFor();
    await submit('restore/apply',()=>el('#rsGo').click());
    await submit('restore/undo',()=>el('#rdUndo').click());
    assert.deepEqual((await api('ledger/'+id)).items,before.items);
    console.log('PASS transfer UI: short password, Escape, encrypted save, wrong password, Cancel, successful unlock, Merge and Undo; records unchanged');

    await section('branding');
    await submit('branding/set',()=>el('#brLogo').setInputFiles(process.env.QP_RECEIPT));
    await el('#brNoLogo').waitFor();
    await p.reload();
    await el('img[alt="Current logo"]').waitFor();
    await submit('branding/set',()=>el('#brNoLogo').click());
    await el('#brNoLogo').waitFor({state:'detached'});
    console.log('PASS report logo upload, persistence and removal');

    await section('categories');
    await el('#ctName').fill('Synthetic custom category');
    await submit('categories/manage/add',()=>el('#ctAdd button').click());
    const row = el('.cat-row').filter({hasText:'Synthetic custom category'});
    await row.locator('[data-rename]').click();
    await el('#nmIn').fill('Abandoned category rename');
    await p.keyboard.press('Escape');
    await row.waitFor();
    await row.locator('[data-rename]').click();
    await el('#nmIn').fill('Renamed synthetic category');
    await p.getByRole('button',{name:'Save',exact:true}).click();
    const renamed = el('.cat-row').filter({hasText:'Renamed synthetic category'});
    await renamed.waitFor();
    const ordinal = ()=>renamed.evaluate(e=>Array.from(e.parentNode.children).indexOf(e));
    const previous = await ordinal();
    await renamed.locator('[data-up]').click();
    await p.waitForFunction(i=>Array.from(document.querySelector('.cat-list').children).findIndex(e=>e.textContent.includes('Renamed synthetic category')) < i,previous);
    console.log('PASS category rename cancel/save and reorder');
    assert.deepEqual(errors,[]);
  } finally { await b.close(); }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
