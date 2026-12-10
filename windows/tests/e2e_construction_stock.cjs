'use strict';
const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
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

async function eventually(read, check, ms=10000) {
  const until=Date.now()+ms; let value;
  for (;;) {
    value=await read();
    if (check instanceof RegExp ? check.test(value) : value===check) return value;
    if (Date.now()>until) break;
    await new Promise(resolve=>setTimeout(resolve,100));
  }
  if (check instanceof RegExp) assert.match(value,check); else assert.equal(value,check);
  return value;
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
      await eventually(()=>entry.locator('[data-stock-rate]').innerText(),expectedRate);
      await page.locator('#exSave').click();
      await page.locator('#exForm').waitFor({state:'hidden'});
      await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
      await stock.waitFor();
    }
    async function issue(day, qty, substage, splits) {
      await stock.getByText('Record an action',{exact:true}).click();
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
    const stockBeforeShortcut = await api('construction-stock?ledger='+id);
    await stock.getByRole('button',{name:'Record stock action',exact:true}).click();
    const actionDetails = stock.locator('[data-stock-action]');
    const actionKind = stock.locator('[name="kind"]');
    assert.equal(await actionDetails.evaluate(el=>el.open),true);
    assert.equal(await actionKind.evaluate(el=>document.activeElement===el),true);
    assert.equal(await actionKind.inputValue(),'issue','grouping preserves the existing default action');
    assert.deepEqual(await actionKind.locator('optgroup').evaluateAll(nodes=>nodes.map(node=>node.label)),[
      'Stage & site use','Purchases & deliveries','Costs & saved entries','Stock management','Corrections & review'
    ]);
    const actionValues=await actionKind.locator('option').evaluateAll(nodes=>nodes.map(node=>node.value));
    assert.equal(actionValues.length,new Set(actionValues).size,'each action appears exactly once');
    assert.deepEqual(await api('construction-stock?ledger='+id),stockBeforeShortcut,'shortcut must not save stock changes');
    await actionDetails.locator(':scope > summary').click();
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
    await stock.getByText('Record an action',{exact:true}).click();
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
    const {id:wirePlot} = await api('ledgers',{type:'plot',name:'Binding wire correction'});
    await api('expenses',{ledger_id:wirePlot,date:'2026-11-25',description:'Steel binding Wire',voucher:'V10',amount:3800,
      construction:{kind:'direct',operation:randomUUID().replaceAll('-',''),item:'Steel',
        quantity:10,unit:'kg',stage:'Foundation',substage:'Raft'}});
    await api('expenses',{ledger_id:wirePlot,date:'2026-11-25',description:'loader rent',voucher:'V10',amount:2000,category:'Transport'});
    await api('expenses',{ledger_id:wirePlot,date:'2026-11-25',description:'Possession Fee',amount:1000,category:'Government Fees'});
    const wireRegister = (await api('ledger/'+wirePlot)).items;
    await page.goto(base+'/?view=ledger&id='+wirePlot);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.getByText(/Raft:.*3,800/).click();
    await stock.getByRole('button',{name:'Use suggestion: Binding Wire'}).click();
    const wire = stock.locator('[data-stock-material]');
    assert.equal(await wire.locator('[name="quantity"]').inputValue(),'10');
    assert.equal(await wire.locator('[name="item"]').inputValue(),'Binding Wire');
    await stock.locator('[name="date"]').fill('2026-11-26');
    await stock.locator('[name="note"]').fill('Binding wire, not reinforcing steel');
    await stock.getByRole('button',{name:'Save stock action'}).click();
    await stock.locator('[data-stock-preview]').getByText(/Steel · 10 kg.*Binding Wire · 10 kg.*3,800/).waitFor();
    await stock.getByRole('button',{name:'Review later'}).click();
    assert.equal((await api('construction-stock?ledger='+wirePlot)).work[0].item,'Steel');
    await stock.getByRole('button',{name:'Use suggestion: Binding Wire'}).click();
    await stock.locator('[name="note"]').fill('Binding wire, not reinforcing steel');
    await stock.getByRole('button',{name:'Save stock action'}).click();
    await stock.getByRole('button',{name:'Confirm and save'}).waitFor();
    const savedWire = page.waitForResponse(r=>r.request().method()==='POST' &&
      r.url().endsWith('/api/construction-stock?ledger='+wirePlot));
    await stock.getByRole('button',{name:'Confirm and save'}).click();
    assert.equal((await savedWire).status(),200);
    const wireReport = (await api('construction-stock?ledger='+wirePlot)).report[0];
    assert.equal(wireReport.quantities[0].item,'binding wire');
    assert.equal(wireReport.known_cost,3800);
    assert.deepEqual((await api('ledger/'+wirePlot)).items,wireRegister);
    await stock.getByText('Unassigned review (1)',{exact:true}).click();
    await stock.getByText(/Suggested stage: Foundation \/ Raft \(matching voucher\)/).waitFor();
    await stock.getByText('Other Plot spending (1)',{exact:true}).waitFor();
    assert.equal(await stock.locator('[name="kind"]').isVisible(),false);
    await stock.getByRole('button',{name:'Quick stage setup'}).click();
    await stock.getByRole('button',{name:'Skip for now'}).click();
    await stock.getByText(/You can keep recording expenses/).waitFor();
    assert.equal((await api('construction-stock?ledger='+wirePlot)).current_stage,null);
    await stock.getByRole('button',{name:'Quick stage setup'}).click();
    await stock.getByRole('button',{name:'Planning the next step'}).click();
    const guide = stock.locator('[data-stage-guide]');
    assert.match(await guide.locator('option:checked').innerText(),/Foundation \/ Plinth Layout/);
    await guide.getByRole('button',{name:'Next',exact:true}).click();
    await guide.getByText(/When work starts/).waitFor();
    assert.equal((await api('construction-stock?ledger='+wirePlot)).current_stage,null);
    await guide.getByRole('button',{name:'Back'}).click();
    await guide.getByRole('button',{name:'Work is underway'}).click();
    assert.match(await guide.locator('option:checked').innerText(),/Foundation \/ Raft/);
    await guide.locator('select').selectOption({label:'Foundation / Plinth Layout'});
    await guide.getByRole('button',{name:'Next',exact:true}).click();
    await eventually(()=>stock.locator('[name="substage"]').inputValue(),'Plinth Layout');
    await stock.locator('[name="date"]').fill('2026-11-30');
    await stock.getByRole('button',{name:'Save stock action'}).click();
    await stock.getByText(/Current stage selected: Foundation \/ Plinth Layout/).waitFor();
    await stock.getByRole('button',{name:'Close',exact:true}).click();
    await page.locator('[data-action="add"]:visible').first().click();
    await page.locator('#exDesc').fill('Mistri labour');
    const entry = page.locator('#exConstruction');
    await entry.getByRole('button',{name:'Stage',exact:true}).click();
    await eventually(()=>entry.locator('[name="substage"]').inputValue(),'Plinth Layout');

    const {id:receiptPlot} = await api('ledgers',{type:'plot',name:'Saved receipt review'});
    const expense = async (description, amount, category='Material')=>(await api('expenses',{
      ledger_id:receiptPlot,date:'2026-11-25',description,amount,voucher:'V10',category
    })).id;
    const first = await expense('Steel 3-sutar 30 lengths',49248);
    const second = await expense('Steel 6-sutar 6 lengths',35143);
    const third = await expense('Steel binding wire',3800);
    const loader = await expense('Loader rent for Raft',2000,'Transport');
    const water = await expense('WATER BOUZER for Lean',1500,'Water');
    await expense('Mistri labour for Plinth Layout',3000,'Labour');
    const polythene = await expense('Polythene shopper',3050);
    await expense('Society charges',2000,'Other');
    await expense('Stationery charges',300,'Other');
    await expense('Registry charges',2500,'Other');
    const group = randomUUID().replaceAll('-','');
    await api('purchase-group/from-existing',{id:group,ledger_id:receiptPlot,expense_ids:[first,second,third],voucher:'V10'});
    const paper = await browser.newPage({viewport:{width:1050,height:480}});
    await paper.setContent(`<body style="font: bold 36px Arial; line-height:1.8; margin:36px">
      Invoice 225<br>Rebar 3/8 216 kg x 228 = 49248<br>Rebar 1/2 155.5 kg x 226 = 35143<br>
      <span id="wire-line">Binding Wire 10 kg x 380 = 3800</span><br>Loader rent Rs 2000<br>Total Amount 90191</body>`);
    const wireLine = await paper.locator('#wire-line').boundingBox();
    assert.ok(wireLine);
    const paperHeight = paper.viewportSize().height;
    const wireArea = [0,(wireLine.y-8)/paperHeight,1,(wireLine.y+wireLine.height+8)/paperHeight];
    const invoicePhoto = await paper.screenshot();
    const upload = await fetch(base+'/api/purchase-group/'+group+'/bill',{
      method:'POST',headers:{'X-KB':'1','X-Filename':'sample-invoice.png','Content-Type':'application/octet-stream'},
      body:invoicePhoto
    });
    for (const [feet,amount] of [[25,1750],[12,1300]]) {
      await paper.setContent(`<body style="font: bold 36px Arial; margin:36px">Polythene ${feet} ft Rs ${amount}</body>`);
      const slip = await fetch(base+'/api/expense/'+polythene+'/attachments',{
        method:'POST',headers:{'X-KB':'1','X-Filename':`sample-slip-${feet}.png`,'Content-Type':'application/octet-stream'},
        body:await paper.screenshot()
      });
      assert.equal(slip.status,201,await slip.text());
    }
    await paper.close();
    assert.equal(upload.status,201,await upload.text());
    const originals = (await api('ledger/'+receiptPlot)).items;
    await page.goto(base+'/?view=ledger&id='+receiptPlot);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.getByRole('button',{name:'Review saved expenses (7)',exact:true}).click();
    await stock.getByText('Other Plot spending (3)',{exact:true}).waitFor();
    await stock.getByText(/Suggested stage: Foundation \/ Lean \/ PCC \(description\)/).waitFor();
    await stock.getByText(/Suggested stage: Foundation \/ Plinth Layout \(description\)/).waitFor();
    let scans = 0;
    page.on('request',req=>{if (req.url().includes('/construction-stock/receipts?')) scans++;});
    const linePanel = eid => stock.locator(`[data-review-receipts="${eid}"]`);
    const reading = page.waitForResponse(response=>response.url().includes('/construction-stock/receipts?'));
    await stock.locator(`[data-read-saved-receipts="${first}"]`).click();
    const result = await (await reading).json();
    assert.ok(result.reviews?.[third]?.[0]?.lines.some(line=>line.expense_id===third && line.quantity==='10'),
      JSON.stringify(result));
    await linePanel(third).getByText(/Receipt reading is a suggestion/).waitFor();
    assert.match(await linePanel(third).innerText(), /10 kg.*380.*3,800.*matches saved amount/);
    const originalReceipt = result.reviews[third][0];
    assert.ok(originalReceipt.lines.some(line=>line.expense_id===second));
    await linePanel(second).getByText(/Confirm size only: receipt 1\/2, saved 6-sutar/).waitFor();
    await linePanel(loader).getByText(/Same date and voucher/).waitFor();
    const beforeCropStock = await api('construction-stock?ledger='+receiptPlot);
    const beforeCropGroup = await api('purchase-group/'+group);
    const cropBlock = linePanel(third).locator(`[data-crop-doc="${originalReceipt.sha256}"]`);
    await cropBlock.getByText('Try reading one area of the original photo').click();
    const cropImage = cropBlock.locator('img');
    await cropImage.waitFor();
    await cropImage.evaluate(image=>image.decode());
    const imageBox = await cropImage.boundingBox();
    assert.ok(imageBox);
    const cropRead = page.waitForResponse(response=>{
      if (!response.url().includes('/construction-stock/receipts?')) return false;
      const body = response.request().postDataJSON?.();
      return body?.receipt_sha===originalReceipt.sha256 && Array.isArray(body.area);
    });
    await page.mouse.move(imageBox.x+2,imageBox.y+wireArea[1]*imageBox.height);
    await page.mouse.down();
    await page.mouse.move(imageBox.x+imageBox.width-2,imageBox.y+wireArea[3]*imageBox.height,{steps:8});
    await page.mouse.up();
    await cropBlock.getByRole('button',{name:'Read this area'}).click();
    const crop = await (await cropRead).json();
    assert.equal(crop.reviews[third].length,1);
    const croppedReceipt = crop.reviews[third][0];
    assert.equal(croppedReceipt.selected_area,true);
    assert.equal(croppedReceipt.sha256,originalReceipt.sha256);
    assert.deepEqual(croppedReceipt.attachment,originalReceipt.attachment);
    assert.deepEqual(croppedReceipt.lines,[
      {label:'Binding Wire',quantity:'10',unit:'kg',rate:'380',amount:'3800',clear:true,expense_id:third}
    ]);
    await linePanel(third).getByText('Selected area only',{exact:false}).waitFor();
    const originalDownload = await fetch(base+'/api/attachment/'+originalReceipt.attachment.id);
    assert.ok(originalDownload.ok);
    assert.deepEqual(Buffer.from(await originalDownload.arrayBuffer()),invoicePhoto);
    assert.deepEqual(await api('purchase-group/'+group),beforeCropGroup);
    assert.deepEqual(await api('construction-stock?ledger='+receiptPlot),beforeCropStock);
    assert.deepEqual((await api('ledger/'+receiptPlot)).items,originals);
    console.log('PASS saved photo crop: only selected line read; original receipt bytes, shared links, ledger and stock unchanged.');
    await stock.locator(`[data-review-expense="${second}"]`).click();
    const material = stock.locator('[data-stock-material]');
    assert.equal(await material.locator('[name="quantity"]').inputValue(),'155.5');
    assert.equal(await material.locator('[name="unit"]').inputValue(),'kg');
    assert.equal(await material.locator('[name="size"]').inputValue(),'');
    assert.equal(await stock.getByRole('spinbutton',{name:/Received so far in the ordered unit/}).inputValue(),'');
    assert.equal(scans,2);  // initial shared read + explicit crop retry
    await stock.locator(`[data-read-saved-receipts="${polythene}"]`).click();
    await linePanel(polythene).getByText(/These receipt lines add up to the saved amount/).waitFor();
    assert.match(await linePanel(polythene).innerText(), /25 ft.*1,750/);
    assert.match(await linePanel(polythene).innerText(), /12 ft.*1,300/);
    assert.deepEqual((await api('ledger/'+receiptPlot)).items,originals);
    await stock.locator(`[data-select-stage-cost="${loader}"]`).check();
    await stock.locator(`[data-select-stage-cost="${water}"]`).check();
    const planned = page.waitForResponse(response=>response.url().includes('/construction-stock/preview?'));
    await stock.getByRole('button',{name:'Preview selected stage costs'}).click();
    const plannedResponse = await planned;
    assert.equal(plannedResponse.status(),200,await plannedResponse.text());
    const batch = stock.locator('[data-stage-batch-preview]');
    await batch.locator('li').first().waitFor();
    const displayed = (await batch.locator('li').allTextContents()).map(line=>line.replace(/\s+/g,' '));
    assert.ok(displayed.some(line=>/Loader.*Transport.*Raft/.test(line)), displayed);
    assert.ok(displayed.some(line=>/WATER BOUZER.*Service.*Lean/.test(line)), displayed);
    assert.equal((await api('construction-stock?ledger='+receiptPlot)).work.length,0);
    await stock.getByRole('button',{name:'Confirm selected stage costs'}).click();
    await stock.getByText('Unassigned review (5)',{exact:true}).waitFor();
    const afterBatch = await api('construction-stock?ledger='+receiptPlot);
    assert.equal(afterBatch.work.length,2);
    assert.deepEqual(afterBatch.stock,[]);
    assert.deepEqual((await api('ledger/'+receiptPlot)).items,originals);
    await api('construction-stock?ledger='+receiptPlot,{
      kind:'service',operation:randomUUID().replaceAll('-',''),expense_id:polythene,date:'2026-11-25',
      stage:'Foundation',substage:'Raft',item:'Polythene shopper'
    });
    await page.reload();
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.getByText(/Raft:.*5,050/).click();
    await stock.getByRole('button',{name:'Review as material: Polythene'}).click();
    assert.equal(await stock.locator('[name="work_kind"]').inputValue(),'direct');
    assert.equal(await stock.locator('[data-stock-material] [name="quantity"]').inputValue(),'');
    await stock.getByText(/Confirm where the sheet was used, its unit and width/).waitFor();
    await stock.getByRole('button',{name:'Review later'}).click();
    assert.equal(await stock.locator('[name="kind"]').isVisible(),false);
    assert.deepEqual((await api('ledger/'+receiptPlot)).items,originals);
    const {id:pagingPlot} = await api('ledgers',{type:'plot',name:'Disposable review paging Plot'});
    await api('construction-stock?ledger='+pagingPlot,{
      kind:'measurement',operation:randomUUID().replaceAll('-',''),date:'2026-11-25',
      stage:'Foundation',substage:'Raft',item:'Concrete',unit:'m3',quantity:10
    });
    for (let index=1; index<=41; index++) {
      await api('expenses',{ledger_id:pagingPlot,date:'2026-11-25',
        description:`Loader rent for Raft ${index}`,amount:100+index,category:'Transport'});
    }
    await page.goto(base+'/?view=ledger&id='+pagingPlot);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.getByText(/Raft: No linked costs yet/).click();
    await stock.getByText('concrete: 10 m3 measured',{exact:true}).waitFor();
    await stock.getByRole('button',{name:'Review saved expenses (41)',exact:true}).click();
    const review = stock.locator('[data-stock-review]');
    const selections = review.locator('[data-select-stage-cost]');
    await selections.nth(39).waitFor();
    assert.equal(await selections.count(),40);
    await selections.first().check();
    await review.locator('[data-more-rows="review"]').click();
    assert.equal(await selections.count(),41);
    assert.equal(await selections.first().isChecked(),true);
    await selections.last().check();
    await stock.getByRole('button',{name:'Preview selected stage costs'}).click();
    const pagedPreview = stock.locator('[data-stage-batch-preview] li');
    await pagedPreview.nth(1).waitFor();
    assert.equal(await pagedPreview.count(),2);
    assert.equal((await api('construction-stock?ledger='+pagingPlot)).work.length,0);
    const {id:paymentPlot} = await api('ledgers',{type:'plot',name:'Payment evidence review'});
    const {id:paymentEntry} = await api('expenses',{ledger_id:paymentPlot,date:'2026-11-25',
      description:'Binding Wire',amount:3800,category:'Material'});
    const paymentPaper = await browser.newPage({viewport:{width:1050,height:480}});
    await paymentPaper.setContent(`<body style="font: bold 36px Arial; line-height:1.8; margin:36px">
      <span id="payment-heading">Transaction successful</span><br>
      <span id="payment-line">Binding Wire 10 kg x 380 = 3800</span></body>`);
    const paymentHeading = await paymentPaper.locator('#payment-heading').boundingBox();
    const paymentLine = await paymentPaper.locator('#payment-line').boundingBox();
    assert.ok(paymentHeading && paymentLine);
    const paymentHeight = paymentPaper.viewportSize().height;
    const paymentArea = [0,(paymentLine.y-8)/paymentHeight,1,(paymentLine.y+paymentLine.height+8)/paymentHeight];
    assert.ok(paymentArea[1] > (paymentHeading.y+paymentHeading.height)/paymentHeight);
    const paymentUpload = await fetch(base+'/api/expense/'+paymentEntry+'/attachments',{
      method:'POST',headers:{'X-KB':'1','X-Filename':'payment.png','Content-Type':'application/octet-stream'},
      body:await paymentPaper.screenshot()
    });
    await paymentPaper.close();
    assert.equal(paymentUpload.status,201,await paymentUpload.text());
    await page.goto(base+'/?view=ledger&id='+paymentPlot);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.getByRole('button',{name:'Review saved expenses (1)',exact:true}).click();
    const paymentRead = page.waitForResponse(response=>response.url().includes('/construction-stock/receipts?'));
    await stock.locator(`[data-read-saved-receipts="${paymentEntry}"]`).click();
    const paymentResult = await (await paymentRead).json();
    const paymentReceipt = paymentResult.reviews?.[paymentEntry]?.[0];
    assert.equal(paymentReceipt?.evidence_only,true,JSON.stringify(paymentResult));
    assert.ok(paymentReceipt.lines.some(line=>line.expense_id===paymentEntry && line.clear && line.quantity==='10'),
      JSON.stringify(paymentResult));
    const paymentCropResult = await api('construction-stock/receipts?ledger='+paymentPlot,{
      expense_id:paymentEntry,receipt_sha:paymentReceipt.sha256,area:paymentArea
    });
    const paymentCrop = paymentCropResult.reviews?.[paymentEntry]?.[0];
    assert.equal(paymentCrop?.selected_area,true);
    assert.deepEqual(paymentCrop.lines,paymentReceipt.lines);
    assert.equal(paymentCrop.evidence_only,true,'A crop with the bank heading outside the selection must remain payment evidence');
    assert.equal(paymentCrop.warning,paymentReceipt.warning);
    console.log('PASS saved payment crop preserves the whole-document warning even with the heading outside the selected area.');
    await linePanel(paymentEntry).getByText(/Payment evidence/).first().waitFor();
    await stock.locator(`[data-review-expense="${paymentEntry}"]`).click();
    assert.equal(await stock.locator('[data-stock-material] [name="quantity"]').inputValue(),'');
    assert.equal((await api('construction-stock?ledger='+paymentPlot)).orders.length,0);
    const costRoute = 'construction-stock?ledger='+id;
    const originalRegister = (await api('ledger/'+id)).items;
    const originalStock = await api(costRoute);
    await page.goto(base+'/?view=ledger&id='+id);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    const raftCosts = stock.locator('details[data-paged-list]').filter({hasText:/Raft:.*457,725/});
    await raftCosts.locator(':scope > summary').click();
    await raftCosts.getByText('Stock batches (3)',{exact:true}).click();
    const firstBatch = raftCosts.getByRole('listitem').filter({hasText:/Batch \d+ · 2026-11-01 · 26 bag used/}).last();
    await firstBatch.getByRole('button',{name:'View original entry'}).click();
    const originalEntry = page.getByRole('dialog',{name:'Entry Preview: Cement 130 bags'});
    await originalEntry.waitFor();
    assert.deepEqual((await api('ledger/'+id)).items,originalRegister);
    assert.deepEqual(await api(costRoute),originalStock);

    await page.goto(base+'/?view=ledger&id='+id);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.getByText('Record an action',{exact:true}).click();
    await stock.locator('[name="kind"]').selectOption('correct_issue');
    const leanIssue = originalStock.movements.find(row=>row.kind==='issue' && row.substage==='Lean / PCC');
    await stock.locator('[name="issue_id"]').selectOption(leanIssue.id);
    await stock.locator('[name="corrected_quantity"]').fill('0');
    await stock.locator('[name="date"]').fill('2026-11-08');
    await stock.locator('[name="note"]').fill('Disposable correction test');
    await stock.getByRole('button',{name:'Save stock action'}).click();
    await stock.locator('[data-stock-preview]').getByText(/104 → 0 bag issued.*On site: 0 → 104.*140,400.*→/).waitFor();
    assert.deepEqual(await api(costRoute),originalStock);
    await stock.getByRole('button',{name:'Confirm and save'}).click();
    await stock.getByText(/104 on site/).waitFor();
    assert.deepEqual((await api('ledger/'+id)).items,originalRegister);

    await page.goto(base+'/?view=ledger&id='+wirePlot);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.getByText(/Raft:.*3,800/).click();
    await stock.getByRole('button',{name:'View original entry'}).click();
    await page.getByRole('dialog',{name:'Entry Preview: Steel binding Wire'}).waitFor();
    assert.deepEqual((await api('ledger/'+wirePlot)).items,wireRegister);

    const {bill_id:sourceBill} = await api('payables?ledger='+paymentPlot,{
      op_id:randomUUID().replaceAll('-',''),party:'Disposable Site Services',description:'Plinth survey',
      invoice_date:'2026-11-25',reference:'SOURCE-01',amount:4200
    });
    const paymentCostRoute = 'construction-stock?ledger='+paymentPlot;
    await api(paymentCostRoute,{
      kind:'service',operation:randomUUID().replaceAll('-',''),date:'2026-11-25',
      stage:'Foundation',substage:'Plinth Layout',bill_id:sourceBill,item:'Plinth survey'
    });
    const beforeBillView = await api('payables?ledger='+paymentPlot);
    await page.goto(base+'/?view=ledger&id='+paymentPlot);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.getByText(/Plinth Layout:.*4,200/).click();
    await stock.getByRole('button',{name:'View supplier bill'}).click();
    const billView = page.getByRole('dialog',{name:'Payable bill'});
    await billView.getByText('SOURCE-01',{exact:true}).waitFor();
    assert.deepEqual(await api('payables?ledger='+paymentPlot),beforeBillView);

    const {id:manualPlot} = await api('ledgers',{type:'plot',name:'Unreadable receipt manual review'});
    const {id:manualEntry} = await api('expenses',{ledger_id:manualPlot,date:'2026-11-25',
      description:'Binding Wire',amount:3800,category:'Material'});
    const unreadable = await browser.newPage({viewport:{width:640,height:480}});
    await unreadable.setContent('<body style="background:#777"><div style="width:360px;height:220px;background:#aaa;margin:80px"></div></body>');
    const manualAttachmentsRoute = 'expense/'+manualEntry+'/attachments';
    const unreadableUpload = await fetch(base+'/api/'+manualAttachmentsRoute,{
      method:'POST',headers:{'X-KB':'1','X-Filename':'unreadable-slip.png','Content-Type':'application/octet-stream'},
      body:await unreadable.screenshot()
    });
    await unreadable.close();
    assert.equal(unreadableUpload.status,201,await unreadableUpload.text());
    const manualStockRoute = 'construction-stock?ledger='+manualPlot;
    const beforeManualStock = await api(manualStockRoute);
    const beforeManualEntries = (await api('ledger/'+manualPlot)).items;
    const beforeManualAttachments = await api(manualAttachmentsRoute);
    await page.goto(base+'/?view=ledger&id='+manualPlot);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.getByRole('button',{name:'Review saved expenses (1)',exact:true}).click();
    const unreadableRead = page.waitForResponse(response=>response.url().includes('/construction-stock/receipts?'));
    await stock.locator(`[data-read-saved-receipts="${manualEntry}"]`).click();
    const unreadableResult = await (await unreadableRead).json();
    const unreadableDocument = unreadableResult.reviews?.[manualEntry]?.[0];
    assert.ok(unreadableDocument?.warning,JSON.stringify(unreadableResult));
    assert.deepEqual(unreadableDocument.lines,[]);
    await linePanel(manualEntry).getByText(/No unique line matches the saved amount/).waitFor();
    const reviewManualEntry = stock.locator(`[data-review-expense="${manualEntry}"]`);
    const manualMaterial = stock.locator('[data-stock-material]');
    await reviewManualEntry.click();
    assert.equal(await manualMaterial.locator('[name="quantity"]').inputValue(),'');
    await stock.getByText(/saved entry does not verify both quantity and unit/).waitFor();
    await manualMaterial.locator('[name="quantity"]').fill('10');
    await manualMaterial.locator('[name="unit"]').fill('kg');
    await stock.getByRole('button',{name:'Review later',exact:true}).click();
    assert.deepEqual(await api(manualStockRoute),beforeManualStock);
    assert.deepEqual((await api('ledger/'+manualPlot)).items,beforeManualEntries);
    await reviewManualEntry.click();
    assert.equal(await manualMaterial.locator('[name="quantity"]').inputValue(),'');
    await manualMaterial.locator('[name="quantity"]').fill('10');
    await manualMaterial.locator('[name="unit"]').fill('kg');
    assert.equal(await stock.getByRole('spinbutton',{name:/Received so far in the ordered unit/}).inputValue(),'');
    await stock.getByRole('button',{name:'Save stock action'}).click();
    await stock.getByText(/Booked only \(0 \/ 10 kg\)/).waitFor();
    const manualSaved = await api(manualStockRoute);
    assert.equal(manualSaved.orders.length,1);
    assert.equal(manualSaved.orders[0].expense_id,manualEntry);
    assert.equal(manualSaved.orders[0].quantity,'10');
    assert.equal(manualSaved.orders[0].received,'0');
    assert.deepEqual(manualSaved.movements,[]);
    assert.deepEqual((await api('ledger/'+manualPlot)).items,beforeManualEntries);
    assert.deepEqual(await api(manualAttachmentsRoute),beforeManualAttachments);
    console.log('PASS unreadable photo: no guessed quantity, Review later writes nothing, manual booking preserves expense and receipt without recording delivery.');

    const {id:north} = await api('ledgers',{type:'plot',name:'Plot 883 QA North'});
    const {id:south} = await api('ledgers',{type:'plot',name:'Plot 883 QA South'});
    const addLinkedCost = (ledgerId,description,amount) => api('expenses',{
      ledger_id:ledgerId,date:'2026-11-26',voucher:'V10',description,amount,
      construction:{kind:'service',operation:randomUUID().replaceAll('-',''),item:description,
        stage:'Foundation',substage:'Raft'}
    });
    const {id:northEntry} = await addLinkedCost(north,'North survey visit',1400);
    const {id:southEntry} = await addLinkedCost(south,'South survey visit',2200);
    for (let index=1; index<=10; index++) {
      await addLinkedCost(north,`North site check ${index}`,100+index);
    }
    const roundTripState = () => Promise.all([
      api('ledger/'+north),api('ledger/'+south),
      api('construction-stock?ledger='+north),api('construction-stock?ledger='+south),
      api('expense/'+northEntry+'/history'),api('expense/'+southEntry+'/history')
    ]);
    const beforeRoundTrip = await roundTripState();
    await page.setViewportSize({width:480,height:720});
    await page.goto(base+'/?view=ledger&id='+north);
    await page.locator('[data-action="register-work-menu"]').click(); await page.locator('.menu [data-action="construction-stock"]').click();
    await stock.locator('details[data-paged-list] > summary').filter({hasText:'Raft:'}).click();
    const northCost = stock.getByRole('listitem').filter({hasText:'North survey visit'});
    const correctNorth = northCost.getByRole('button',{name:'Correct stage item',exact:true});
    const initialScroll = await correctNorth.evaluate(control=>{
      control.scrollIntoView({block:'start'});
      const dialog = control.closest('form.sheet');
      dialog.scrollTop -= 24;
      control.focus({preventScroll:true});
      return dialog.scrollTop;
    });
    assert.ok(initialScroll>0,'review should start partway down the stock sheet');
    const mutations = [];
    const monitorWrites = request => {
      if (new URL(request.url()).origin===base && !['GET','HEAD'].includes(request.method())) mutations.push(request.url());
    };
    page.on('request',monitorWrites);
    await correctNorth.press('Enter');
    const northWork = beforeRoundTrip[2].work.find(row=>row.expense_id===northEntry);
    assert.equal(await stock.locator('[name="work_id"]').inputValue(),northWork.id);
    await stock.locator('[name="note"]').fill('Disposable change that must not save');
    await stock.getByRole('button',{name:'Review later',exact:true}).press('Enter');
    assert.equal(new URL(page.url()).searchParams.get('id'),north);
    assert.ok(await correctNorth.evaluate(control=>control===document.activeElement));
    assert.equal(await stock.evaluate(dialog=>dialog.scrollTop),initialScroll);
    await northCost.getByRole('button',{name:'View original entry'}).press('Enter');
    const northPreview = page.getByRole('dialog',{name:'Entry Preview: North survey visit'});
    assert.match(await northPreview.locator('.pv-sub').innerText(),/Plot 883 QA North.*Voucher V10/);
    assert.equal(await page.getByRole('dialog',{name:'Entry Preview: South survey visit'}).count(),0);
    page.off('request',monitorWrites);
    assert.deepEqual(mutations,[]);
    assert.deepEqual(await roundTripState(),beforeRoundTrip);
    console.log('PASS linked Plot round trip: same V10 on two Plots; Review later restores the exact row focus and scroll without writes.');

    await page.setViewportSize({width:1280,height:800});
    const {id:home} = await api('ledgers',{type:'general',name:'General Home exclusion'});
    await page.goto(base+'/?view=ledger&id='+home);
    await page.locator('[data-action="add"]:visible').first().click();
    await page.locator('#exDesc').fill('Binding wire for Raft');
    assert.equal(await page.locator('#exConstruction').isVisible(),false);
    assert.equal(await page.locator('[data-action="construction-stock"]:visible').count(),0);
    assert.deepEqual(errors,[]);
    console.log('PASS 376 bags / Rs 518,100; booking and stage correction, stage completion, quick stage setup, saved shared-receipt OCR, size conflict, polythene review, selected batch, cross-page selection, and General/Home exclusion.');
  } finally {
    await browser.close();
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
