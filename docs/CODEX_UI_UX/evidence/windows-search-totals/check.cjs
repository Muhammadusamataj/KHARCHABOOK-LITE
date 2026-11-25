const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const root = process.env.QP_URL;
const out = process.env.QP_SEARCH_IMAGES;
assert.ok(/^http:\/\/127\.0\.0\.1:\d+$/.test(root) && process.env.QP_DISPOSABLE === '1' && out);
fs.mkdirSync(out, { recursive: true });

async function api(name, data) {
  const res = await fetch(root + '/api/' + name, { method: data ? 'POST' : 'GET',
    headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body: data ? JSON.stringify(data) : undefined });
  assert.ok(res.ok, name + ' ' + res.status);
  return res.json();
}
const result = (type, test, actual) => console.log(JSON.stringify({type,test,status:'PASS',actual}));
const shot = (page,name) => page.screenshot({path:path.join(out,name+'.png'),animations:'disabled'});

async function main() {
  const browser = await chromium.launch();
  try {
    for (const type of ['plot','general']) {
      const ledger = await api('ledgers',{name:'Synthetic search '+type,type,opening:0});
      for (const [description,date,amount,direction,voucher] of [
        ['Cement delivery','2026-11-17',1200,'expense','123'], ['Cement adjustment','2026-11-18',200,'adjustment','124'],
        ['Office paper','2026-11-19',500,'expense','125'], ['Steel delivery','2026-11-20',12000,'expense','126'],
      ]) await api('expenses',{ledger_id:ledger.id,description,date,amount,direction,voucher});
      if (type==='plot') {
        for(let offset=0;offset<306;offset+=6) await Promise.all(Array.from({length:6},(_,i)=>api('expenses',{
          ledger_id:ledger.id, description:'Dense sample '+String(offset+i+1).padStart(3,'0'),
          date:'2026-11-22',amount:10,direction:'expense'
        })));
      }
      const endpoint='ledger/'+ledger.id;
      const before=(await api(endpoint)).items;
      const url=root+'/?view=ledger&id='+ledger.id;
      const page=await browser.newPage({viewport:{width:1280,height:800},colorScheme:'light'});
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.goto(url);
      const q=page.locator('#q');
      const descriptions=page.locator('#tbody tr[data-id] td[data-f=description]');
      async function search(input,expected,test) {
        await q.fill(input);
        await page.waitForFunction(target=>JSON.stringify([...document.querySelectorAll('#tbody tr[data-id] td[data-f=description]')].map(e=>e.textContent.trim()))===JSON.stringify(target),expected);
        result(type,test,{input,expected,observed:(await descriptions.allTextContents()).map(s=>s.trim())});
      }
      await search('Rs 1,200',['Cement delivery'],'exact-formatted-amount');
      await search('17/11/2026',['Cement delivery'],'date-query');
      await search('cement, paper',['Cement delivery','Cement adjustment','Office paper'],'or-query');
      await page.locator('#from').fill('2026-11-18');
      await page.locator('#to').fill('2026-11-19');
      await page.waitForFunction(()=>document.querySelector('#count').textContent.includes('2 of'));
      assert.deepEqual((await descriptions.allTextContents()).map(s=>s.trim()),['Cement adjustment','Office paper']);
      result(type,'date-range-plus-query',{start:'2026-11-18',end:'2026-11-19',matches:2});
      await page.locator('#clearF').click();
      await search('cement',['Cement delivery','Cement adjustment'],'filtered-signed-set');
      const footer=page.locator('#tfoot');
      assert.equal(await footer.locator('td.money').first().innerText(),'1,000');
      await page.locator('#tbody tr[data-id]').first().locator('[data-sel=amt]').click();
      assert.equal(await page.evaluate(()=>document.activeElement?.matches('#tbody tr[data-id]')),true);
      const sum=page.locator('#selbar [data-what=sum]');
      assert.equal(await sum.getAttribute('data-copy'),'1200');
      await shot(page,type+'-selected-vs-filtered');
      result(type,'selected-vs-filtered',{selected:1200,filtered:1000,selectedRows:1,filteredRows:2,focus:'register row'});
      await page.keyboard.press('Control+a');
      assert.equal(await sum.getAttribute('data-copy'),'1000');
      assert.match(await page.locator('#selbar .sb-n').innerText(),/2 selected/);
      await page.keyboard.press('Escape');
      assert.equal(await sum.count(),0);
      assert.equal(await footer.locator('td.money').first().innerText(),'1,000');
      result(type,'keyboard-select-clear',{selectedAll:2,signedTotal:1000,cleared:true,filteredTotal:1000});
      assert.deepEqual(errors,[]);
      await page.close();
      if(type==='plot'){
        const mobile=await browser.newPage({viewport:{width:480,height:800},colorScheme:'dark'});
        await mobile.goto(url);
        await mobile.locator('#mlist [data-action=m-more]').waitFor();
        assert.equal(await mobile.locator('#mlist .m-row').count(),300);
        assert.equal(await mobile.locator('#mlist .m-row').filter({hasText:'Dense sample 001'}).count(),0);
        await mobile.locator('#q').fill('Dense sample 001');
        await mobile.waitForFunction(()=>document.querySelector('#mlist')?.textContent.includes('Dense sample 001')&&document.querySelectorAll('#mlist .m-row').length===1);
        await shot(mobile,'plot-search-beyond-compact-cap');
        result(type,'search-beyond-compact-cap',{ledgerRows:before.length,initialCards:300,targetInitiallyAbsent:true,returnedRows:1,width:480,theme:'dark'});
        await mobile.close();
      }
      assert.deepEqual((await api(endpoint)).items,before);
      result(type,'read-only-row-integrity',{rows:before.length,identical:true});
    }
  } finally { await browser.close(); }
}
main().catch(error=>{console.error(error);process.exitCode=1});
