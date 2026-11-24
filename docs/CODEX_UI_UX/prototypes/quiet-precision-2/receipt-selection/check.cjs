const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const html = fs.readFileSync(process.argv[2],'utf8');
const output = process.argv[3];
const root = 'http://127.0.0.1:19722/';
fs.mkdirSync(output,{recursive:true});

async function check(browser, width, theme, results) {
  const viewport = {width,height:850};
  const page = await browser.newPage({viewport,colorScheme:theme,reducedMotion:'reduce'});
  const errors = [], requests = [];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',route => {
    if (route.request().url().startsWith(root) && route.request().method() === 'GET')
      return route.fulfill({contentType:'text/html',body:html});
    requests.push(route.request().method());
    return route.abort();
  });
  const snapshot = (state) => width === 392 ? page.screenshot({path:path.join(output,`${state}-392-${theme}.jpg`),type:'jpeg',quality:85}) : null;
  const record = (test, evidence = {}) => results.push({test,viewport,theme,status:'PASS',...evidence});
  try {
    await page.clock.install();
    await page.goto(`${root}?theme=${theme}`);
    const opener = page.getByRole('button',{name:'View Windows receipts'});
    const modal = page.getByRole('dialog',{name:'Receipts on Windows'});
    const good = modal.getByRole('button',{name:'hardware-receipt.png'});
    const bad = modal.getByRole('button',{name:'delivery-slip.png'});
    const status = modal.getByRole('status');
    const paper = modal.getByRole('figure',{name:'Synthetic hardware receipt'});
    const open = async () => { await opener.click(); await modal.waitFor(); };
    const focus = node => node.evaluate(el=>document.activeElement === el);
    await open();
    assert.equal(await focus(good),true);
    await page.keyboard.press('Enter');
    assert.equal(await status.innerText(),'Checking hardware-receipt.png…');
    assert.equal(await paper.count(),0);
    assert.equal(await good.getAttribute('aria-pressed'),'true');
    assert.equal(await good.evaluate(el=>getComputedStyle(el).outlineWidth),'3px');
    await page.clock.runFor(910);
    assert.equal(await status.innerText(),'hardware-receipt.png verified.');
    assert.equal(await paper.count(),1);
    assert.equal(await modal.locator('#selected-name').innerText(),'hardware-receipt.png');
    await snapshot('verified-first');
    record('keyboard-verification',{firstFocus:true,outlinePx:3,liveStatus:'hardware-receipt.png verified.'});

    await page.keyboard.press('Tab');
    assert.equal(await focus(bad),true);
    await page.keyboard.press('Space');
    assert.equal(await status.innerText(),'Checking delivery-slip.png…');
    assert.equal(await paper.count(),0);
    await page.clock.runFor(910);
    const failure = 'Integrity check failed for delivery-slip.png. Preview unavailable.';
    assert.equal(await status.innerText(),failure);
    assert.equal(await status.getAttribute('aria-atomic'),'true');
    assert.equal(await good.getAttribute('aria-pressed'),'false');
    assert.equal(await bad.getAttribute('aria-pressed'),'true');
    assert.equal(await focus(bad),true);
    assert.equal(await modal.locator('#selected-name').innerText(),'delivery-slip.png');
    assert.equal(await paper.count(),0);
    await snapshot('second-file-failed');
    record('second-selection-clears-first',{liveStatus:failure,visiblePreviousReceipts:0});

    await good.press('Enter');
    assert.equal(await status.innerText(),'Checking hardware-receipt.png…');
    await page.clock.runFor(200);
    await bad.press('Enter');
    const queued = 'delivery-slip.png will be checked when the previous download finishes.';
    assert.equal(await status.innerText(),queued);
    assert.equal(await paper.count(),0);
    await page.clock.runFor(720);
    assert.equal(await status.innerText(),'Checking delivery-slip.png…');
    assert.equal(await paper.count(),0);
    await page.clock.runFor(910);
    assert.equal(await status.innerText(),failure);
    assert.equal(await paper.count(),0);
    record('rapid-reselection-ignores-old-completion',{liveStatus:failure,visiblePreviousReceipts:0});

    await good.press('Enter');
    assert.equal(await status.innerText(),'Checking hardware-receipt.png…');
    await page.keyboard.press('Escape');
    await modal.waitFor({state:'hidden'});
    assert.equal(await focus(opener),true);
    await open();
    await page.clock.runFor(910);
    assert.equal(await status.innerText(),'Choose a receipt to check and open it.');
    assert.equal(await paper.count(),0);
    await modal.getByRole('button',{name:'Close'}).click();
    await modal.waitFor({state:'hidden'});
    assert.equal(await focus(opener),true);
    record('close-mid-check-reopen',{focusReturns:true,visiblePreviousReceipts:0});

    await open();
    await good.press('Enter');
    await page.keyboard.press('Escape');
    await open();
    await bad.press('Space');
    assert.equal(await status.innerText(),queued);
    assert.equal(await bad.getAttribute('aria-pressed'),'true');
    assert.equal(await modal.locator('#selected-name').innerText(),'delivery-slip.png');
    assert.equal(await paper.count(),0);
    await snapshot('queued-after-reopen');
    await page.clock.runFor(910);
    assert.equal(await status.innerText(),'Checking delivery-slip.png…');
    assert.equal(await paper.count(),0);
    await page.clock.runFor(910);
    assert.equal(await status.innerText(),failure);
    assert.equal(await focus(bad),true);
    assert.equal(await paper.count(),0);
    record('reopened-queue-advances-without-repeat-selection',{queuedStatus:queued,liveStatus:failure,visiblePreviousReceipts:0});

    await good.press('Enter');
    await bad.press('Enter');
    assert.equal(await status.innerText(),queued);
    await modal.getByRole('button',{name:'Close'}).click();
    await open();
    await page.clock.runFor(1830);
    assert.equal(await status.innerText(),'Choose a receipt to check and open it.');
    assert.equal(await paper.count(),0);
    assert.equal(await modal.locator('[data-file][aria-pressed=true]').count(),0);
    record('close-clears-queued-selection',{visiblePreviousReceipts:0,selectionCleared:true});
    await page.keyboard.press('Escape');
    await modal.waitFor({state:'hidden'});

    const sizes = await page.evaluate(() => ({viewport:innerWidth,page:document.documentElement.scrollWidth}));
    assert.equal(sizes.page,sizes.viewport);
    assert.deepEqual(errors,[]);
    assert.deepEqual(requests,[]);
  } finally { await page.close(); }
}

(async () => {
  const browser = await chromium.launch();
  const results = [];
  try {
    for (const width of [360,392,412]) for (const theme of ['light','dark']) await check(browser,width,theme,results);
    const data = {summary:{engine:`Chromium ${browser.version()}`,pass:results.length,fail:0,externalRequests:0},results};
    fs.writeFileSync(path.join(output,'results.json'),JSON.stringify(data,null,2)+'\n');
    console.log(JSON.stringify(data.summary));
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
