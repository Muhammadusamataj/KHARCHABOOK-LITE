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
  const ledger = (await api('ledgers',{name:'Disposable Payables Plot',type:'plot',opening:1000})).id;
  const original = await api('expenses',{ledger_id:ledger,date:'2026-11-08',description:'Posted advance',voucher:'V40',amount:2000});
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
      await page.locator('#payablesStatus').getByText(text,{exact:true}).waitFor();
      assert.equal(await page.locator('#payablesOutstanding').innerText(),amount);
    };
    await page.goto(base+'/?view=ledger&id='+ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem',{name:'Payables',exact:true}).click();
    await button('New bill').click();
    await page.fill('#payablesParty','Synthetic depot');
    await page.fill('#payablesReference','INV-21');
    await page.fill('#payablesDescription','Deliver cement');
    await page.fill('#payablesInvoice','2026-11-05');
    await page.fill('#payablesDue','2026-12-05');
    await page.fill('#payablesAmount','5000');
    await button('Save bill').click();
    await status('Unpaid','Rs 5,000');
    assert.deepEqual(await api('ledger/'+ledger),before);

    await button('Record payment').click();
    await page.fill('#payablesSearch','V40');
    await page.selectOption('#payablesEntry',original.id);
    await button('Save payment').click();
    await status('Partially paid','Rs 3,000');
    // the books are unchanged; only the register's Status pill now says Part paid
    const afterLink=await api('ledger/'+ledger);
    assert.deepEqual(afterLink.items.map(x=>x.pay),['partial']);
    afterLink.items.forEach(x=>delete x.pay);
    assert.deepEqual(afterLink,before);
    await page.locator('[data-payable-expense]').click();
    const preview = page.getByRole('dialog',{name:/^Entry Preview/});
    await preview.waitFor();
    assert.match(await preview.innerText(),/V40/);
    await page.keyboard.press('Escape');
    await preview.waitFor({state:'hidden'});
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem',{name:'Payables',exact:true}).click();
    const billLink = page.getByRole('button',{name:/Synthetic depot.*INV-21/});
    // UI audit 2026-12-02: a wrapped bill name was centred inside its button; the list reads left-aligned.
    assert.equal(await billLink.evaluate(el=>getComputedStyle(el).textAlign),'left');
    await billLink.click();
    await button('Edit bill').click();
    await page.fill('#payablesDue','2026-12-10');
    await button('Save bill').click();
    await status('Partially paid','Rs 3,000');
    assert.match(await dialog('Payable bill').innerText(),/10 Dec 2026|Dec 10, 2026|10\/12\/2026/);

    await button('Record payment').click();
    await page.selectOption('#payablesMethod','post');
    await page.fill('#payablesPayDescription','Final cement payment');
    await page.fill('#payablesVoucher','V41');
    await page.fill('#payablesPayAmount','3000');
    await button('Save payment').click();
    await status('Paid','Rs 0');
    const paid = await api('ledger/'+ledger);
    assert.equal(paid.items.length,2);
    assert.equal(paid.total,6000);
    assert.equal(paid.items.find(row=>row.description==='Final cement payment').voucher,'V41');

    await page.locator('[data-payable-reverse]').last().click();
    await page.selectOption('#payablesMethod','post');
    await page.fill('#payablesPayDescription','Supplier cash return');
    await page.fill('#payablesVoucher','V42');
    await page.fill('#payablesPayAmount','500');
    await button('Save payment').click();
    await status('Partially paid','Rs 500');
    const adjusted = await api('ledger/'+ledger);
    assert.equal(adjusted.total,5500);
    assert.equal(adjusted.items.find(row=>row.voucher==='V42').direction,'adjustment');
    const reversalLabel = await page.locator('.qp-payable-entries li').filter({hasText:'Supplier cash return'}).innerText();
    assert.match(reversalLabel,/−Rs 500/);   // one negative convention on screen (2.7.19)
    assert.doesNotMatch(reversalLabel,/Rs 500.*−Rs 500/);

    await page.screenshot({path:path.join(root,'payable-partial.png'),animations:'disabled'});
    await page.locator('[data-payable-unlink]').first().click();
    await page.fill('#payablesReason','Advance belongs to another invoice');
    await button('Remove link').click();
    await status('Partially paid','Rs 2,500');
    // books unchanged; the unlinked entry loses its Part paid pill, the others keep theirs
    const unlinked=await api('ledger/'+ledger), pills=rows=>rows.items.filter(x=>x.pay).length;
    assert.equal(pills(unlinked),pills(adjusted)-1);
    for (const r of [unlinked,adjusted]) r.items.forEach(x=>delete x.pay);
    assert.deepEqual(unlinked,adjusted);
    page.once('dialog',confirmation=>confirmation.accept());
    await button('Archive bill').click();
    await page.getByText('Review or reverse the applied payments before archiving this bill.',{exact:true}).waitFor();
    await page.setViewportSize({width:480,height:620});
    await page.evaluate(() => Promise.all(document.getAnimations().filter(a => a.effect && a.effect.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => {})))); // let narrow-layout sheet animations settle
    const shell = dialog('Payable bill');
    assert.equal(await shell.evaluate(element=>element.scrollWidth-element.clientWidth),0);
    const save = await button('Record payment').boundingBox();
    assert(save && save.y+save.height<=620,'Primary action should stay reachable');
    await page.keyboard.press('Escape');
    await dialog('Payable bill').waitFor({state:'hidden'});

    const saved = await api('backup/save',{folder:path.join(root,'backups')});
    await page.goto(base);
    await page.evaluate(backup=>window.KB.startRestore({path:backup}),saved.path);
    assert(await page.locator('#rsPayables').isVisible());
    assert(!await page.locator('#rsPayables').isChecked());
    await page.check('#rsPayables');
    await page.click('#rsGo');
    await page.getByRole('heading',{name:'Merge complete'}).waitFor();
    assert(await page.getByText('Payable bills already here',{exact:true}).isVisible());
    const merged=await api('ledger/'+ledger); merged.items.forEach(x=>delete x.pay);   // books only (Status pills checked above)
    assert.deepEqual(merged,adjusted);
    // 2026-11-26 audit: deleting a bill's payment entry leaves the bill "Needs review"; the message says what that means, once.
    const final = adjusted.items.find(row=>row.description==='Final cement payment');
    const del = await fetch(base+'/api/expense/'+final.id,{method:'DELETE',headers:{'X-KB':'1','Content-Type':'application/json'},body:'{}'});
    assert.ok(del.ok,'delete '+del.status+' '+await del.text());
    await page.goto(base+'/?view=ledger&id='+ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem',{name:'Payables',exact:true}).click();
    await page.getByRole('button',{name:/Synthetic depot.*INV-21/}).click();
    await page.locator('#payablesStatus').getByText('Needs review',{exact:true}).waitFor();
    assert.equal(await page.locator('[data-payable-review]').count(),1,'one plain message');
    assert.match(await page.locator('[data-payable-review]').innerText(),/changed or deleted\. Cash still counts that payment until this is fixed: use “Correct link” below/);
    assert.equal(await button('Record payment').count(),0,'no new payment until the link is fixed');
    await page.screenshot({path:path.join(root,'payable-needs-review.png'),animations:'disabled'});
    assert.deepEqual(errors,[]);
    console.log('PASS Edge Payables UI: unpaid bill, existing and new payments, preview, edit, reversal, correction, and reviewed Merge');
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
