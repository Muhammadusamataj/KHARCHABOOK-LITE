'use strict';
const assert = require('node:assert/strict');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
assert.equal(process.env.QP_DISPOSABLE, '1');
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);

async function api(path, payload) {
  const response = await fetch(base + '/api/' + path, {
    method:payload ? 'POST' : 'GET', headers:{'X-KB':'1','Content-Type':'application/json'},
    body:payload ? JSON.stringify(payload) : undefined
  });
  assert.ok(response.ok, await response.clone().text());
  return response.json();
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const {id} = await api('ledgers', {type:'plot',name:'Disposable construction Plot'});
  const browser = await chromium.launch({channel:'msedge',headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:800}});
    const errors = [];
    page.on('pageerror', error=>errors.push(error.message));
    await page.goto(base+'/?view=ledger&id='+id);
    const stock = page.getByRole('dialog',{name:'Construction Stock and Stage Costs'});
    async function buy(day, qty, amount, received, expectedRate) {
      await page.locator('[data-action="add"]:visible').first().click();
      await page.locator('#exDate').fill(day);
      await page.locator('#exDesc').fill(`Cement ${qty} bags`);
      await page.locator('#exAmt').fill(String(amount));
      const entry = page.locator('#exConstruction');
      await entry.getByRole('button',{name:'Stock',exact:true}).click();
      for (const [name,value] of Object.entries({grade:'OPC',size:'50 kg',delivery_terms:'Delivered'})) {
        await entry.locator(`[name="${name}"]`).fill(value);
      }
      await entry.locator('[name="delivery"]').selectOption(received===qty?'full':'partial');
      if (received!==qty) await entry.locator('[name="received"]').fill(String(received));
      assert.equal(await entry.locator('[name="quantity"]').inputValue(),String(qty));
      assert.match(await entry.locator('[data-stock-rate]').innerText(),expectedRate);
      await page.locator('#exSave').click();
      await page.locator('#exForm').waitFor({state:'hidden'});
      await page.locator('[data-action="construction-stock"]').click();
      await stock.waitFor();
    }
    async function issue(day, qty, substage, splits) {
      const material = stock.locator('[data-stock-material]');
      await material.locator('[name="item"]').fill('Cement');
      await material.locator('[name="quantity"]').fill(String(qty));
      await material.locator('[name="unit"]').fill('bag');
      await stock.locator('[name="saved_stock"]').selectOption('0');
      await stock.locator('[name="date"]').fill(day);
      await stock.locator('[name="stage"]').fill('Foundation');
      await stock.locator('[name="substage"]').fill(substage);
      await stock.getByRole('button',{name:'Save stock action'}).click();
      await stock.getByRole('button',{name:'Confirm and save'}).waitFor();
      assert.match(await stock.locator('[data-stock-preview]').innerText(), splits);
      await stock.getByRole('button',{name:'Confirm and save'}).click();
    }
    await buy('2026-11-01',130,175500,130,/1,350/);
    assert.match(await stock.innerText(),/130 on site/);
    await issue('2026-11-02',104,'Lean / PCC',/104 from .*140,400/);
    await stock.getByRole('listitem').filter({hasText:/26 on site/}).waitFor();
    await stock.getByRole('button',{name:'Close',exact:true}).click();
    await buy('2026-11-03',350,483000,200,/1,380.*1,350.*30 higher/);
    await stock.getByRole('button',{name:'Receive 150 bag'}).click();
    await stock.locator('[name="date"]').fill('2026-11-04');
    await stock.locator('[name="receive_quantity"]').fill('150');
    await stock.getByRole('button',{name:'Save stock action'}).click();
    await stock.getByText(/376 on site/).waitFor();
    await issue('2026-11-05',376,'Raft',/26 from .*35,100.*200 from .*276,000.*150 from .*207,000/);
    await page.getByText(/Raft:.*518,100/).waitFor();
    assert.match(await stock.innerText(),/0 on site/);
    assert.equal((await api('ledger/'+id)).items.length,2);
    await stock.locator('[name="kind"]').selectOption('correct_issue');
    await stock.locator('[name="issue_id"]').selectOption({label:'2026-11-02 · Lean / PCC · Cement 104 bag'});
    await stock.locator('[name="corrected_quantity"]').fill('110');
    await stock.locator('[name="note"]').fill('Rechecked site count');
    await stock.getByRole('button',{name:'Save stock action'}).click();
    await stock.getByText(/Source for 6 bag.*Raft/).waitFor();
    await stock.getByRole('button',{name:'Review correction',exact:true}).first().click();
    await stock.locator('[data-stock-material] [name="quantity"]').fill('400');
    await stock.locator('[name="date"]').fill('2026-11-06');
    await stock.locator('[name="note"]').fill('Confirmed order quantity with supplier');
    await stock.getByRole('button',{name:'Save stock action'}).click();
    await stock.locator('[data-stock-preview]').getByText(/Raft.*518,100.*457,725/).waitFor();
    await stock.getByRole('button',{name:'Confirm and save'}).click();
    await stock.getByText(/Raft:.*457,725/).click();
    await stock.getByRole('button',{name:'Complete stage',exact:true}).click();
    await stock.locator('[data-stock-material] [name="item"]').fill('Concrete');
    await stock.locator('[data-stock-material] [name="quantity"]').fill('10');
    await stock.locator('[data-stock-material] [name="unit"]').fill('m3');
    await stock.locator('[name="date"]').fill('2026-11-07');
    await stock.locator('[name="stage_confirmed"]').check();
    await stock.getByRole('button',{name:'Save stock action'}).click();
    await stock.getByText(/Raft:.*457,725.*Completed 2026-11-07/).waitFor();
    const afterCorrection = await api('construction-stock?ledger='+id);
    const raft = afterCorrection.report.find(r=>r.substage==='Raft');
    assert.equal(raft.work_unit_costs[0].cost_per_unit,'45772.50');
    assert.equal((await api('ledger/'+id)).items.length,2);
    assert.deepEqual(errors,[]);
    console.log('PASS 376 Raft bags / Rs 518,100, 6-bag shortage refused, used-booking correction preview, verified stage completion and Rs 45,772.50/m3; 2 original payments.');
  } finally {
    await browser.close();
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
