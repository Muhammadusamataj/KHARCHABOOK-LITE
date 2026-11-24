const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const root = process.env.QP_URL;
const out = process.env.QP_BACK_IMAGES;
assert.ok(/^http:\/\/127\.0\.0\.1:\d+$/.test(root) && process.env.QP_DISPOSABLE === '1' && out);
fs.mkdirSync(out, { recursive: true });

async function api(endpoint, data) {
  const response = await fetch(root + '/api/' + endpoint, { method: data ? 'POST' : 'GET',
    headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body: data ? JSON.stringify(data) : undefined });
  assert.ok(response.ok, endpoint + ' ' + response.status);
  return response.json();
}
const emit = record => console.log(JSON.stringify(record));

async function main() {
  const ledgers = {};
  for (const type of ['plot','general']) ledgers[type] = await api('ledgers', { name:'Synthetic Back '+type, type, opening:0 });
  const history = async () => Object.fromEntries(await Promise.all(Object.entries(ledgers).map(async ([type, ledger]) =>
    [type, (await api('ledger/'+ledger.id)).items.map(x=>({id:x.id,description:x.description,date:x.date,amount:x.amount}))])));
  const browser = await chromium.launch();
  try {
    for (const [type, ledger] of Object.entries(ledgers)) {
      for (const width of [480,1280]) for (const theme of ['light','dark']) {
        const key=type+'-'+width+'-'+theme;
        const page=await browser.newPage({viewport:{width,height:800},colorScheme:theme,reducedMotion:'reduce'});
        page.setDefaultTimeout(9000);
        const posts=[],errors=[];
        page.on('request',r=>{if(r.method()==='POST'&&new URL(r.url()).pathname==='/api/expenses')posts.push(r.postDataJSON())});
        page.on('pageerror',e=>errors.push(e.message));
        const home=page.getByRole('heading',{name:'Registers',exact:true});
        const editor=page.locator('form.sheet[role=dialog]').filter({has:page.locator('#exDesc')});
        const readFocus=()=>page.evaluate(()=>({id:document.activeElement.id,tag:document.activeElement.tagName,
          inDialog:!!document.activeElement.closest('[role=dialog]')}));
        const before=await history();
        await page.goto(root+'/?view=registers');
        await home.waitFor();
        await page.locator('#view [data-ledger="'+ledger.id+'"]').click();
        const open=page.locator('.qp-register-heading [data-action=add]');
        await open.click();
        await editor.waitFor();
        const description='Unsaved audit '+key;
        await editor.locator('#exDesc').fill(description);
        await editor.locator('#exAmt').fill('765');
        await editor.locator('#exDate').fill('2026-11-17');
        await editor.locator('#exDesc').focus();
        await page.goBack();
        await home.waitFor();
        const overlay=await editor.isVisible();
        const backFocus=await readFocus();
        const retained=overlay?{description:await editor.locator('#exDesc').inputValue(),amount:await editor.locator('#exAmt').inputValue(),
          date:await editor.locator('#exDate').inputValue()}:null;
        assert.equal(posts.length,0);
        assert.deepEqual(await history(),before);
        assert.deepEqual(errors,[]);
        let image=null;
        if(width===1280&&theme==='light'){
          image=key+'-dirty-back.png';
          await page.screenshot({path:path.join(out,image),animations:'disabled'});
        }
        emit({key,test:'browser-back-dirty',status:overlay?'FAIL':'PASS',
          expected:'Registers appears with no stale expense overlay; draft disposition is explicit',
          actual:{destination:'registers',overlay,retained,backFocus,expensePosts:0,rowsUnchanged:true},image});
        if(overlay){
          if(width===1280&&theme==='dark'){
            const response=page.waitForResponse(r=>r.url()===root+'/api/expenses'&&r.request().method()==='POST');
            await editor.locator('#exSave').click();
            assert.ok((await response).ok());
            await editor.waitFor({state:'hidden'});
            const after=await history(),other=type==='plot'?'general':'plot';
            assert.equal(posts.length,1);
            assert.equal(posts[0].ledger_id,ledger.id);
            assert.equal(after[type].length,before[type].length+1);
            assert.deepEqual(after[other],before[other]);
            assert.ok(after[type].some(x=>x.description===description&&x.amount===765&&x.date==='2026-11-17'));
            emit({key,test:'explicit-save-after-back',status:'OBSERVED',actual:{savedTo:type,otherRegisterUnchanged:true,
              expensePosts:1,expense:{description,amount:765,date:'2026-11-17'},route:new URL(page.url()).searchParams.get('view')}});
          } else {
            const method=theme==='light'?'Cancel':'Escape';
            if(method==='Cancel')await editor.locator('.sheet-foot [data-close]').click();
            else await page.keyboard.press('Escape');
            await editor.waitFor({state:'hidden'});
            assert.deepEqual(await history(),before);
            assert.equal(posts.length,0);
            emit({key,test:'dismiss-after-back',status:'PASS',actual:{method,overlay:false,expensePosts:0,
              rowsUnchanged:true,destination:new URL(page.url()).searchParams.get('view'),focus:await readFocus()}});
          }
        }
        await page.close();
      }
    }
  } finally { await browser.close(); }
}
main().catch(e=>{console.error(e);process.exitCode=1});
