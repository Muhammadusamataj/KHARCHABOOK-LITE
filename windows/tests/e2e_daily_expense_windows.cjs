const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
// tools/checks/check_all.py starts a disposable server on a free port and passes QP_URL. The fixture
// date is this machine's own today unless KB_FIXTURE_DATE is given, so no hand-started server on
// port 19053 is needed any more.
const base = process.env.QP_URL || 'http://127.0.0.1:19053';
const disposable = process.env.QP_DISPOSABLE === '1' || process.env.KB_DAILY_DISPOSABLE === '1';
const now = new Date();
const pad = n => String(n).padStart(2, '0');
const date = process.env.KB_FIXTURE_DATE || now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());
if (!disposable || !/^\d{4}-\d{2}-\d{2}$/.test(date)) {
  throw new Error('A dedicated disposable server is required (QP_DISPOSABLE=1 or KB_DAILY_DISPOSABLE=1).');
}
async function data(route, payload) {
  const response = await fetch(base + '/api/' + route, {
    method: payload ? 'POST' : 'GET',
    headers: { 'X-KB': '1', 'Content-Type': 'application/json' },
    body: payload ? JSON.stringify(payload) : undefined,
  });
  const result = await response.json();
  assert.ok(response.ok, route + ' ' + JSON.stringify(result));
  return result;
}
const options = field => field.locator('option').allTextContents();

(async () => {
  const a = (await data('ledgers', {name:'Daily test Project A', type:'plot', opening:5000})).id;
  const b = (await data('ledgers', {name:'Daily test Project B', type:'plot', opening:0})).id;
  const seed = (ledger_id, description, voucher, amount, extra = {}) =>
    data('expenses', {ledger_id, description, voucher, amount, date, ...extra});
  await seed(a, 'Daily synthetic bricks', 'V10', 1000, {supplier:{name:'Fixture Supply', market:'North'}});
  await seed(a, 'Daily synthetic sheets', 'V10', 100, {direction:'adjustment', supplier:{name:'Fixture Supply', market:'North'}});
  await seed(a, 'Daily synthetic sand', 'V10', 50, {supplier:{name:'Fixture Supply', market:'South'}});
  await seed(b, 'Daily synthetic fuel', 'V70', 200, {supplier:{name:'Other Fixture Shop'}});
  const old = new Date(date + 'T12:00:00Z');
  old.setUTCDate(old.getUTCDate()-1);
  await seed(b, 'Daily synthetic earlier', 'V70', 30, { date: old.toISOString().slice(0,10) });
  const totals = (await data('dashboard')).totals;
  assert.equal(totals.today_expenses, 1150);
  assert.equal(totals.expenses, 1180);
  const browser = await chromium.launch({channel:'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720}});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.setDefaultTimeout(30000);
    await page.goto(base);
    assert.match((await page.locator('.hero').innerText()).replace(/\s+/g, ' '), /Today Rs 1,150/);
    assert.match(await page.locator(`[data-ledger="${a}"]`).filter({hasText:'Balance'}).innerText(), /Balance Rs 5,950/);
    console.log('PASS today and register balance preserve signed adjustments and opening amounts');

    await page.locator('.page-head [data-action="add"]').click();
    await page.selectOption('#exLedger', a);
    await page.locator('#exSupplierDetails summary').click();
    const pick = page.locator('#exSupplierPick');
    await pick.locator('option', {hasText:'North'}).waitFor({state:'attached'});
    assert.deepEqual((await options(pick)).slice(1).sort(), ['Fixture Supply · North','Fixture Supply · South']);
    await page.fill('#supplier_notes','Keep typed notes');
    await page.selectOption('#exLedger', b);
    await pick.locator('option', {hasText:'Other Fixture Shop'}).waitFor({state:'attached'});
    assert.deepEqual((await options(pick)).slice(1), ['Other Fixture Shop']);
    assert.equal(await page.inputValue('#supplier_notes'),'Keep typed notes');
    await page.fill('#exDesc','Daily adjustment entry');
    await page.fill('#exAmt','44');
    await page.fill('#exVch','V99');
    await page.fill('#supplier_name','New Fixture Shop');
    await page.locator('#exDir [data-v="adjustment"]').click();
    if (process.env.QP_RECEIPT) {
      const attach = page.getByRole('button', {name:'Add Bill or Receipt',exact:true});
      const [chooser] = await Promise.all([page.waitForEvent('filechooser'), attach.press('Enter')]);
      await chooser.setFiles(process.env.QP_RECEIPT);
      await page.locator('#exAtt .att-tile.pending').waitFor();
    }
    const saved = page.waitForResponse(r => r.url().endsWith('/api/expenses') && r.request().method()==='POST');
    await page.locator('#exAgain').click();
    assert.ok((await saved).ok());
    await page.waitForFunction(() => !document.querySelector('#exDesc').value);
    assert.equal(await page.inputValue('#supplier_name'),'');
    assert.equal(await page.inputValue('#supplier_notes'),'');
    assert.equal(await page.inputValue('#exVch'),'V99');
    assert.equal(await page.getAttribute('#exDir [data-v="expense"]','aria-pressed'),'true');
    const posted = (await data('ledger/' + b)).items.find(row => row.description==='Daily adjustment entry');
    assert.equal(posted.direction,'adjustment');
    assert.equal(posted.supplier.name,'New Fixture Shop');
    if (process.env.QP_RECEIPT) {
      const attachments = (await data('expense/' + posted.id + '/attachments')).items;
      assert.equal(attachments.length, 1);
      const receipt = await fetch(base + '/api/attachment/' + attachments[0].id, {headers:{'X-KB':'1'}});
      assert.ok(receipt.ok);
      const sha = bytes => createHash('sha256').update(bytes).digest('hex');
      assert.equal(sha(Buffer.from(await receipt.arrayBuffer())), sha(readFileSync(process.env.QP_RECEIPT)));
      assert.equal(await page.locator('#exAtt .att-tile.pending').count(), 0);
      console.log('PASS keyboard file chooser and exact attachment bytes after Save & New');
    }
    await pick.locator('option', {hasText:'New Fixture Shop'}).waitFor({state:'attached'});
    console.log('PASS selected-register suppliers, deliberate reuse, manual details and Save & New reset');
    await page.locator('#exForm .sheet-foot [data-close]').click();

    await page.locator('.page-head [data-action="add"]').click();
    await page.selectOption('#exLedger', b);
    await page.waitForFunction(() => document.querySelector('#exVch')?.value === 'V99');
    await page.evaluate(() => { window.KB.S.meta = {}; });
    const projectMeta = url => url.pathname === '/api/meta' && url.searchParams.get('ledger') === a;
    let receiveOld, releaseOld;
    const requested = new Promise(resolve => { receiveOld = resolve; });
    const blocked = new Promise(resolve => { releaseOld = resolve; });
    await page.route(projectMeta, async route => {
      const response = await route.fetch();
      receiveOld();
      await blocked;
      await route.fulfill({response});
    });
    await page.selectOption('#exLedger', a);
    await requested;
    await page.selectOption('#exLedger', b);
    await page.waitForFunction(() => document.querySelector('#exVch')?.value === 'V99');
    const delayedReply = page.waitForResponse(response => projectMeta(new URL(response.url())));
    releaseOld();
    await delayedReply;
    await page.unroute(projectMeta);
    assert.equal(await page.inputValue('#exVch'), 'V99');
    assert.equal(await page.locator('#exChips [data-vch="V10"]').count(), 0);
    await page.fill('#exVch','V123');
    await page.selectOption('#exLedger', a);
    await page.locator('#exChips [data-vch="V10"]').waitFor();
    assert.equal(await page.inputValue('#exVch'), 'V123');
    await page.locator('#exForm .sheet-foot [data-close]').click();
    console.log('PASS a late register response cannot supply another register’s voucher, and typed vouchers persist');

    await page.goto(base);
    await page.locator('.hero').waitFor();
    await page.evaluate(row => { window.KB.openExpense({item:row}); }, posted);
    await page.locator('#exDel').click();
    await page.getByRole('button', {name:'Undo',exact:true}).click();
    assert.ok((await data('ledger/' + b)).items.some(row=>row.id===posted.id));
    await page.goto(base + '/?view=ledger&id=' + b);
    await page.locator(`tr[data-id="${posted.id}"] [data-edit]`).click();
    await page.route('**/api/expense/' + posted.id, route => route.request().method()==='DELETE'
      ? route.fulfill({status:503,contentType:'application/json',body:'{"error":"Disposable delete rejected"}'})
      : route.continue());
    await page.locator('#exDel').click();
    await page.getByText('Disposable delete rejected',{exact:true}).waitFor();
    await page.locator(`tr[data-id="${posted.id}"]`).waitFor();
    assert.ok((await data('ledger/' + b)).items.some(row=>row.id===posted.id));
    console.log('PASS Edit Expense selects the Undo flow and failed deletion restores the visible row');

    const otherBefore = await data('ledger/' + a);
    let captured, releaseSave;
    const oldSave = new Promise(resolve => { captured = resolve; });
    const waitSave = new Promise(resolve => { releaseSave = resolve; });
    await page.route('**/api/expenses', async route => {
      const payload = route.request().postDataJSON();
      if (payload?.description !== 'Daily synthetic queued response') return route.continue();
      const response = await route.fetch();
      captured(response.ok());
      await waitSave;
      await route.fulfill({response});
    });
    await page.fill('#qkDesc','Daily synthetic queued response');
    await page.fill('#qkAmt','73');
    await page.locator('#quick [aria-label="Add entry"]').click();
    assert.ok(await oldSave);
    await page.locator(`#sideRegisters [data-ledger="${a}"]`).click();
    await page.getByRole('heading',{name:'Daily test Project A',exact:true}).waitFor();
    const saveReply = page.waitForResponse(r => r.url().endsWith('/api/expenses') && r.request().method()==='POST');
    releaseSave();
    await saveReply;
    await page.getByText('Daily synthetic queued response · Rs 73',{exact:false}).waitFor();
    assert.equal(await page.locator('#tbody').getByText('Daily synthetic queued response',{exact:true}).count(), 0);
    assert.deepEqual((await data('ledger/' + a)).items, otherBefore.items);
    assert.equal((await data('ledger/' + b)).items.filter(row => row.description==='Daily synthetic queued response').length, 1);
    assert.deepEqual(errors, []);
    console.log('PASS Quick Entry finishes once in its original register after navigation');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });