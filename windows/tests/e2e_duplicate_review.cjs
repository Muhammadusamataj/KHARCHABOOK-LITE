'use strict';
const assert = require('node:assert/strict');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || ''));

async function api(path, data) {
  const result = await fetch(base + '/api/' + path, {
    method: data ? 'POST' : 'GET',
    headers: {'X-KB':'1', 'Content-Type':'application/json'},
    body: data ? JSON.stringify(data) : undefined,
  });
  assert(result.ok, path + ' ' + result.status);
  return result.json();
}

async function run() {
  const {id} = await api('ledgers', {name:'Synthetic duplicate review',type:'plot',opening:5000});
  const {id:original} = await api('expenses', {
    ledger_id:id, date:'2026-11-15', description:'Synthetic cement delivery', voucher:'V41', amount:25000,
  });
  const before = await api('ledger/' + id);
  const browser = await chromium.launch({channel:'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720}});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.setDefaultTimeout(30000);
    const el = selector => page.locator(selector);
    await page.goto(base + '/?view=ledger&id=' + id);
    await el('.page-head [data-action="add"]').click();
    await el('#exDate').fill('2026-11-15');
    await el('#exVch').fill('V41');
    await el('#exDesc').fill('Synthetic cement delivery');
    await el('#exAmt').fill('25000');
    const warning = page.getByRole('dialog', {name:'Possible duplicate'});
    await el('#exSave').click();
    await warning.waitFor();
    assert.match(await warning.innerText(), /Voucher V41.*Rs 25,000/);
    assert.deepEqual(await api('ledger/' + id),before);
    await warning.getByRole('button',{name:'Back to entry'}).click();
    assert.equal(await el('#exDesc').inputValue(),'Synthetic cement delivery');
    assert.deepEqual(await api('ledger/' + id),before);
    await el('#exSave').click();
    await warning.getByRole('button',{name:'Save anyway'}).click();
    await el('#exForm').waitFor({state:'detached'});
    const final = await api('ledger/' + id);
    assert.equal(final.items.length,2);
    assert.equal(final.total,55000);
    assert.deepEqual(final.items.find(row => row.id === original),before.items[0]);
    assert.ok(final.items.every(row => row.voucher === 'V41'));
    assert.deepEqual(errors,[]);
    console.log('PASS duplicate review before save, cancel preserves draft and ledger, confirmed repeat keeps the original voucher and entry');
  } finally {
    await browser.close();
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
