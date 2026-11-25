'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE==='1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);

async function api(route, body) {
  const response = await fetch(base+'/api/'+route,{method:body===undefined?'GET':'POST',
    headers:{'X-KB':'1','Content-Type':'application/json'},body:JSON.stringify(body)});
  assert.ok(response.ok,route+' HTTP '+response.status+(response.ok?'':' '+await response.text()));
  return response.json();
}

async function run() {
  assert.equal((await api('info')).db,process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers',{name:'Disposable Receivables Plot',type:'plot',opening:1000})).id;
  const before = await api('ledger/'+ledger);
  const browser = await chromium.launch({channel:'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror',e=>errors.push(e.message));
    const button = (name) => page.getByRole('button',{name,exact:true});
    const dialog = (name) => page.getByRole('dialog',{name,exact:true});
    const status = async (text, amount) => {
      await page.locator('#receivablesStatus').getByText(text,{exact:true}).waitFor();
      assert.equal(await page.locator('#receivablesOutstanding').innerText(),amount);
    };
    await page.goto(base+'/?view=ledger&id='+ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem',{name:'Receivables',exact:true}).click();
    await button('New invoice').click();
    await page.fill('#receivablesParty','Synthetic customer');
    await page.fill('#receivablesReference','INV-31');
    await page.fill('#receivablesDescription','Deliver stone');
    await page.fill('#receivablesInvoice','2026-11-05');
    await page.fill('#receivablesDue','2026-12-05');
    await page.fill('#receivablesAmount','5000');
    await button('Save invoice').click();
    await status('Unpaid','Rs 5,000');
    assert.deepEqual(await api('ledger/'+ledger),before,'an invoice never becomes an expense');
    await page.screenshot({path:path.join(root,'receivable-unpaid.png'),animations:'disabled'});

    await button('Record receipt').click();
    await page.fill('#receivablesReceiptRef','RCP-A');
    await page.fill('#receivablesReceipt','2000');
    await button('Save receipt').click();
    await status('Partially paid','Rs 3,000');
    assert.deepEqual(await api('ledger/'+ledger),before,'a receipt never becomes an expense');
    await page.screenshot({path:path.join(root,'receivable-partial.png'),animations:'disabled'});

    await button('Edit invoice').click();
    await page.fill('#receivablesDue','2026-12-10');
    await button('Save invoice').click();
    await status('Partially paid','Rs 3,000');
    assert.match(await dialog('Customer invoice').innerText(),/10 Dec 2026|Dec 10, 2026|10\/12\/2026/);

    await button('Record receipt').click();
    await page.fill('#receivablesReceiptRef','RCP-B');
    await page.fill('#receivablesReceipt','3000');
    await button('Save receipt').click();
    await status('Paid','Rs 0');
    assert.deepEqual(await api('ledger/'+ledger),before,'receipts still never touch expenses');
    await page.screenshot({path:path.join(root,'receivable-paid.png'),animations:'disabled'});

    await page.locator('[data-receivable-reverse]').first().click();
    await page.fill('#receivablesReceiptRef','REF-A');
    await button('Save receipt').click();
    await status('Partially paid','Rs 2,000');
    assert.deepEqual(await api('ledger/'+ledger),before,'a refund never becomes an expense');

    await page.locator('[data-receivable-unlink]').last().click();
    await page.fill('#receivablesReason','Receipt belongs to another invoice');
    await button('Remove link').click();
    await status('Paid','Rs 0');

    await page.setViewportSize({width:480,height:620});
    const shell = dialog('Customer invoice');
    // Narrow layouts slide the sheet up (0.38 s); measure after the animation settles.
    await shell.evaluate(el => Promise.all(el.getAnimations({subtree:true}).map(a => a.finished.catch(() => {}))));
    assert.equal(await shell.evaluate(element=>element.scrollWidth-element.clientWidth),0);
    const archive = await button('Archive invoice').boundingBox();
    assert(archive && archive.y+archive.height<=620,'Primary action should stay reachable');

    const saved = await api('backup/save',{folder:path.join(root,'backups')});
    await page.goto(base);
    await page.evaluate(backup=>window.KB.startRestore({path:backup}),saved.path);
    assert(await page.locator('#rsReceivables').isVisible());
    assert(!await page.locator('#rsReceivables').isChecked());
    await page.check('#rsReceivables');
    await page.click('#rsGo');
    await page.getByRole('heading',{name:'Merge complete'}).waitFor();
    assert(await page.getByText('Customer invoices already here',{exact:true}).isVisible());
    assert.deepEqual(errors,[]);
    console.log('PASS Edge Receivables UI: unpaid invoice, partial and final receipts, edit, refund, '
      +'link correction, narrow-window reachability and opt-in Merge');
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
