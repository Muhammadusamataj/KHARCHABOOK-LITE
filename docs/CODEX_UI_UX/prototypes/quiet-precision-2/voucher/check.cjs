const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const html = fs.readFileSync(process.argv[2],'utf8');
const output = process.argv[3];
const root = 'http://127.0.0.1:19720/';
fs.mkdirSync(output,{recursive:true});

async function check(browser, register, theme, width) {
  const viewport = {width,height: width === 480 ? 760 : 900};
  const page = await browser.newPage({viewport,colorScheme:theme,reducedMotion:'reduce'});
  const errors = [];
  const unexpectedRequests = [];
  page.on('pageerror',error => errors.push(error.message));
  await page.route('**/*',route => {
    if (route.request().url().startsWith(root) && route.request().method() === 'GET')
      return route.fulfill({contentType:'text/html',body:html});
    unexpectedRequests.push(route.request().method());
    return route.abort();
  });
  try {
    await page.goto(`${root}?register=${register}&theme=${theme}`);
    const modal = page.getByRole('dialog',{name:'New multi-line voucher'});
    const first = modal.getByRole('textbox',{name:'Description, line 1'});
    await modal.waitFor();
    assert.equal(await modal.locator('#register').inputValue(),register);
    assert.equal(await first.evaluate(node => document.activeElement === node),true);
    assert.equal(await modal.getByRole('textbox',{name:'Qty, line 1'}).count(),register === 'plot' ? 1 : 0);
    assert.equal(await modal.locator('#total').innerText(),register === 'plot' ? 'Rs 41,000' : 'Rs 2,290');
    await first.press('Enter');
    assert.equal(await modal.getByRole('textbox',{name:'Category, line 1'}).evaluate(node => document.activeElement === node),true);
    const metrics = await page.evaluate(() => {
      const luminance = hex => hex.match(/[0-9a-f]{2}/ig).map(value => parseInt(value,16)/255)
        .map(value => value <= 0.04045 ? value/12.92 : ((value+0.055)/1.055)**2.4)
        .reduce((total,value,i) => total + value*[0.2126,0.7152,0.0722][i],0);
      const styles = getComputedStyle(document.documentElement);
      const ratio = (first,second) => {
        const colors = [first,second].map(key => luminance(styles.getPropertyValue(key).trim())).sort((a,b)=>b-a);
        return Number(((colors[0]+0.05)/(colors[1]+0.05)).toFixed(2));
      };
      const body = document.querySelector('.dialog-body');
      const bounds = [...document.querySelectorAll('dialog, .dialog-head, .dialog-foot, .row, .field:not([hidden]) input')]
        .map(node => node.getBoundingClientRect());
      return {
        theme: document.documentElement.dataset.theme, pageWidth: document.documentElement.scrollWidth,
        horizontalClipping: body.scrollWidth > body.clientWidth || bounds.some(box => box.left < 0 || box.right > innerWidth),
        footerBottom: Math.round(document.querySelector('.dialog-foot').getBoundingClientRect().bottom),
        focusOutline: getComputedStyle(document.activeElement).outlineWidth,
        contrast:{ primaryText:ratio('--ink','--surface'), secondaryText:ratio('--muted','--surface'), saveLabel:ratio('--on','--accent'), focus:ratio('--ring','--surface'), inputBorder:ratio('--input','--surface') }
      };
    });
    assert.equal(metrics.theme,theme);
    assert.equal(metrics.pageWidth,width);
    assert.equal(metrics.horizontalClipping,false);
    assert.ok(metrics.footerBottom <= viewport.height);
    assert.equal(metrics.focusOutline,'3px');
    for (const [key,ratio] of Object.entries(metrics.contrast)) assert.ok(ratio >= (['focus','inputBorder'].includes(key) ? 3 : 4.5), key);
    const file = `voucher-${register}-${theme}-${width}.jpg`;
    if ((register === 'plot' && width === 1280) || (register === 'general' && width === 480)) {
      await page.screenshot({path:path.join(output,file),type:'jpeg',quality:86});
    }
    const voucherNumber = modal.getByRole('textbox',{name:'Voucher no.'});
    await voucherNumber.fill('SYN-700');
    await modal.locator('#register').selectOption(register === 'plot' ? 'general' : 'plot');
    assert.equal(await voucherNumber.inputValue(),'SYN-700');
    await modal.locator('#register').selectOption(register);
    if (register === 'plot') {
      await modal.getByRole('textbox',{name:'Per, line 1'}).fill('2');
      assert.equal(await modal.getByRole('textbox',{name:'Amount (Rs), line 1'}).inputValue(),'19200');
      await modal.getByRole('textbox',{name:'Per, line 1'}).fill('');
    }
    const amount = modal.getByRole('textbox',{name:'Amount (Rs), line 3'});
    await amount.fill('250.50');
    await modal.getByRole('button',{name:'Save voucher'}).click();
    const third = modal.getByRole('textbox',{name:'Description, line 3'});
    assert.equal(await modal.getByRole('alert').innerText(),'Enter a description for this line.');
    assert.equal(await third.evaluate(node => document.activeElement === node),true);
    await third.fill('Synthetic test line');
    await amount.press('Enter');
    const fourth = modal.getByRole('textbox',{name:'Description, line 4'});
    assert.equal(await fourth.evaluate(node => document.activeElement === node),true);
    await modal.getByRole('button',{name:'Remove line 4'}).click();
    await third.press('Control+Enter');
    await modal.waitFor({state:'hidden'});
    const result = await page.getByRole('status').innerText();
    assert.match(result, register === 'plot' ? /SYN-700 · 3 lines · Rs 41,250\.50/ : /SYN-700 · 3 lines · Rs 2,540\.50/);
    const opener = page.getByRole('button',{name:'New multi-line voucher'});
    assert.equal(await opener.evaluate(node => document.activeElement === node),true);
    await opener.click();
    await modal.getByRole('button',{name:'Cancel'}).click();
    await modal.waitFor({state:'hidden'});
    await opener.click();
    await page.keyboard.press('Escape');
    await modal.waitFor({state:'hidden'});
    assert.equal(await page.getByRole('status').innerText(),result);
    assert.deepEqual(errors,[]);
    assert.deepEqual(unexpectedRequests,[]);
    console.log(JSON.stringify({register,theme,viewport,status:'PASS',metrics,file: (register === 'plot' && width === 1280) || (register === 'general' && width === 480) ? file : null}));
  } finally { await page.close(); }
}

(async () => {
  const browser = await chromium.launch();
  try {
    console.log(`Chromium ${browser.version()}`);
    for (const register of ['plot','general']) for (const theme of ['light','dark']) for (const width of [480,768,1280,1440])
      await check(browser,register,theme,width);
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
