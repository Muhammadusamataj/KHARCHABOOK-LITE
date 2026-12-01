'use strict';

const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const evidence = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && evidence);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

async function api(route, body, filename) {
  const headers = {'X-KB':'1','Content-Type':filename?'application/octet-stream':'application/json'};
  if (filename) headers['X-Filename'] = filename;
  const response = await fetch(base+'/api/'+route, {
    method:body===undefined?'GET':'POST',
    headers,
    body:body===undefined||filename?body:JSON.stringify(body),
  });
  assert.ok(response.ok,route+' HTTP '+response.status+(response.ok?'':' '+await response.text()));
  return response.headers.get('content-type')?.includes('json') ? response.json() : Buffer.from(await response.arrayBuffer());
}

async function openExpense(page) {
  await page.locator('.page-head [data-action="add"]').click();
  await page.locator('#exForm').waitFor();
}

async function openTemplates(page) {
  await page.locator('#exTemplates summary').click();
  await page.locator('#exTplSave:enabled').waitFor();
}

async function run() {
  assert.equal((await api('info')).db,process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers',{name:'Combined QA plot',type:'plot',opening:10000})).id;
  const home = (await api('ledgers',{name:'Combined QA home',type:'general',opening:500})).id;
  const supplier = {name:'Synthetic Depot',market:'Test Market'};
  const old = (await api('expenses',{
    ledger_id:plot,date:'2026-11-01',voucher:'V17',description:'Original delivery',amount:150,supplier,
  })).id;
  const image = readFileSync(process.env.QP_RECEIPT);
  const oldAttachment = (await api('expense/'+old+'/attachments',image,'original-receipt.png')).id;
  const original = await api('ledger/'+plot);
  const other = await api('ledger/'+home);

  const browser = await chromium.launch({channel:'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
    const errors = [];
    page.on('pageerror',error=>errors.push(error.message));
    await page.goto(base+'/?view=ledger&id='+plot);
    await page.fill('#q','voucher:V18');
    await page.selectOption('#entrySort','high');
    await page.click('#savedFilters');
    await page.fill('#savedFilterName','Voucher V18');
    await page.click('#savedFilterSave');
    await page.getByText('Filter saved',{exact:true}).waitFor();
    await page.keyboard.press('Escape');

    await openExpense(page);
    await page.fill('#exDesc','Repeat cement purchase');
    await page.fill('#exQty','20 bags');
    await page.fill('#exRate','500');
    await page.fill('#exBasis','10');
    await page.selectOption('#exDiscountMode','percent');
    await page.fill('#exDiscountValue','10');
    await page.locator('#exSupplierDetails summary').click();
    await page.fill('#supplier_name',supplier.name);
    await page.fill('#supplier_market',supplier.market);
    await openTemplates(page);
    await page.fill('#exTplName','Cement with supplier');
    await page.click('#exTplSave');
    await page.getByText('Template saved',{exact:true}).waitFor();
    assert.deepEqual(await api('ledger/'+plot),original);
    await page.locator('#exForm .sheet-foot [data-close]').click();
    await page.locator('#exForm').waitFor({state:'hidden'});

    await openExpense(page);
    await page.fill('#exVch','V18');
    await openTemplates(page);
    await page.selectOption('#exTplSelect','0');
    await page.click('#exTplLoad');
    assert.equal(await page.inputValue('#exVch'),'V18');
    assert.equal(await page.inputValue('#supplier_name'),supplier.name);
    assert.equal(await page.inputValue('#exBasis'),'10');
    assert.match(await page.locator('#exDiscountPreview').innerText(),/Net payable Rs 900/);
    assert.equal(await page.locator('#exAtt .att-tile').count(),0);
    const [chooser] = await Promise.all([
      page.waitForEvent('filechooser'),page.getByRole('button',{name:'Add Bill or Receipt',exact:true}).click(),
    ]);
    await chooser.setFiles(process.env.QP_RECEIPT);
    await page.locator('#exAtt .att-tile.pending').waitFor();
    await page.click('#exSave');
    await page.locator('#exForm').waitFor({state:'hidden'});
    const posted = await api('ledger/'+plot);
    const entry = posted.items.find(item=>item.id!==old);
    assert.equal(posted.items.length,2);
    assert.deepEqual(posted.items.find(item=>item.id===old),original.items[0]);
    assert.equal(entry.amount,900);
    assert.equal(entry.voucher,'V18');
    assert.equal(entry.rate_basis,10);
    assert.equal(posted.total,11050);
    const {items:attachments} = await api('expense/'+entry.id+'/attachments');
    assert.equal(attachments.length,1);
    assert.equal(sha(await api('attachment/'+attachments[0].id)),sha(image));
    console.log('PASS template prefills supplier and math within a filtered register; explicit Save posts one expense with its own receipt');

    await page.click('#clearF');
    await page.click('#savedFilters');
    await page.selectOption('#savedFilterSelect',{label:'Voucher V18'});
    await page.click('#savedFilterLoad');
    assert.equal(await page.inputValue('#q'),'voucher:V18');
    assert.equal(await page.inputValue('#entrySort'),'high');
    assert.deepEqual(await page.locator('#tbody tr[data-id]').evaluateAll(rows=>rows.map(row=>row.dataset.id)),[entry.id]);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem',{name:'Supplier History',exact:true}).click();
    const dialog = page.getByRole('dialog',{name:'Supplier History'});
    await dialog.waitFor();
    assert.equal(await dialog.locator('[data-supplier-entry]').count(),2);
    assert.equal(await dialog.getByText('Rs 1,050',{exact:true}).count(),2);
    await page.screenshot({path:path.join(evidence,'combined-supplier-history.png'),animations:'disabled'});
    await dialog.getByRole('button',{name:'Repeat cement purchase',exact:true}).click();
    const preview = page.getByRole('dialog',{name:/Entry Preview/});
    await preview.waitFor();
    assert.match(await preview.innerText(),/V18/);
    await preview.getByRole('button',{name:'View receipts'}).click();
    await page.getByRole('dialog',{name:'Receipt viewer'}).getByRole('img',{name:path.basename(process.env.QP_RECEIPT),exact:true}).waitFor();
    await page.keyboard.press('Escape');
    await page.keyboard.press('Escape');
    assert.equal(await page.inputValue('#q'),'voucher:V18');
    console.log('PASS saved filter reloads, supplier history spans its register, and preview opens the posted receipt without clearing search');

    const backup = await api('backup/save',{folder:path.join(evidence,'backups')});
    const verified = await api('backup/verify',{path:backup.path});
    assert(verified.ok && verified.counts.expenses===2);
    assert.equal((await api('expense-templates')).items[0].supplier.name,supplier.name);
    assert.deepEqual(await api('ledger/'+plot),posted);
    assert.deepEqual(await api('ledger/'+home),other);
    assert.equal(sha(await api('attachment/'+oldAttachment)),sha(image));
    console.log('PASS verified backup, original vouchers, source receipt hash and other register stay intact');

    await page.goto(base+'/?view=dashboard');
    const more = page.locator('[data-action="qa-more"]');
    const compact = {qaDesc:'Quick Add handoff test',qaAmt:'975',qaDate:'2026-11-14',qaNote:'Keep this draft note'};
    await page.locator('#qaLedger').selectOption(home);
    for (const [field,value] of Object.entries(compact)) await page.locator('#'+field).fill(value);
    await more.click();
    const full = page.getByRole('dialog',{name:'New Expense'});
    await full.locator('#exDesc').waitFor();
    assert.equal(await full.locator('#exLedger').inputValue(),home);
    for (const [field,value] of Object.entries(compact)) {
      assert.equal(await full.locator('#ex'+field.slice(2)).inputValue(),value);
    }
    const expandedNote = 'Updated in the full form';
    await full.locator('#exMore summary').click();
    await full.locator('#exNote').fill(expandedNote);
    await page.keyboard.press('Escape');
    await full.waitFor({state:'hidden'});
    for (const [field,value] of Object.entries(compact)) assert.equal(await page.locator('#'+field).inputValue(),value,field);
    assert.equal(await page.locator('#qaLedger').inputValue(),home);
    assert.deepEqual(await api('ledger/'+home),other);
    await more.click();
    await full.locator('#exDesc').waitFor();
    assert.equal(await full.locator('#exNote').inputValue(),expandedNote);
    await full.locator('#exSave').click();
    await full.waitFor({state:'hidden'});
    const afterHandoff = await api('ledger/'+home);
    const savedHandoff = afterHandoff.items.filter(row=>row.description===compact.qaDesc);
    assert.equal(savedHandoff.length,1);
    assert.equal(savedHandoff[0].amount,975);
    assert.equal(savedHandoff[0].note,expandedNote);
    assert.equal(savedHandoff[0].date,compact.qaDate);
    assert.equal(await page.locator('#qaDesc').inputValue(),'');
    assert.deepEqual(await api('ledger/'+plot),posted);
    await page.locator('#qaLedger').selectOption(home);
    await page.locator('#qaDesc').fill('Compact Save after handoff');
    await page.locator('#qaAmt').fill('135');
    await more.click();
    await full.locator('#exDesc').waitFor();
    await page.keyboard.press('Escape');
    await full.waitFor({state:'hidden'});
    await page.locator('#qaForm button[type="submit"]').click();
    await page.waitForFunction(()=>document.querySelector('#qaDesc')?.value==='');
    assert.equal((await api('ledger/'+home)).items.filter(row=>row.description==='Compact Save after handoff').length,1);
    await more.focus();
    await page.keyboard.press('n');
    await full.locator('#exDesc').waitFor();
    assert.equal(await full.locator('#exDesc').inputValue(),'','Compact Save must not leave a duplicate full-form draft');
    await page.keyboard.press('Escape');
    assert.deepEqual(errors,[]);
    console.log('PASS Quick Add → More details: Escape preserves both drafts; either Save path posts once and clears the handoff.');
  } finally { await browser.close(); }
}

run().catch(error=>{console.error(error);process.exitCode=1;});
