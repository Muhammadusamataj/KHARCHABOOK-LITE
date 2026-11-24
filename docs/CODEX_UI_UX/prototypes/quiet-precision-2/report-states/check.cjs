const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const html = fs.readFileSync(process.argv[2],'utf8');
const output = process.argv[3];
const root = 'http://127.0.0.1:19723/';
fs.mkdirSync(output,{recursive:true});

async function runCase(browser, width, theme, results) {
  const viewport = {width,height:900};
  const page = await browser.newPage({viewport,colorScheme:theme,reducedMotion:'reduce'});
  const unexpected = [], errors = [];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',route => {
    if (route.request().url().startsWith(root) && route.request().method() === 'GET')
      return route.fulfill({contentType:'text/html',body:html});
    unexpected.push(route.request().method());
    return route.abort();
  });
  const find = id=>page.locator(`#${id}`);
  const text = id=>find(id).innerText();
  const totals = async () => Promise.all(['opening','expenses','closing'].map(text));
  const record = async (test, state, expected, capture = false) => {
    const figuresVisible=await find('figures').isVisible();
    const layout=await page.evaluate(() => {
      const canvas=document.createElement('canvas').getContext('2d');
      const fits=[...document.querySelectorAll('.controls select')].every(select=>{
        const css=getComputedStyle(select);
        canvas.font=`${css.fontWeight} ${css.fontSize} ${css.fontFamily}`;
        const nativeArrowAndPadding=36;
        return canvas.measureText(select.selectedOptions[0].textContent).width+nativeArrowAndPadding<=select.clientWidth;
      });
      return {inlineOverflow:document.documentElement.scrollWidth>innerWidth,selectedTextFits:fits};
    });
    const actual = {range:await text('range-label'),totals:figuresVisible?await totals():null,count:figuresVisible?await text('count'):null,state,...layout};
    assert.equal(actual.inlineOverflow,false);
    assert.equal(actual.selectedTextFits,true);
    assert.deepEqual(actual.totals,expected);
    const filename = capture ? `${test}-${width}-${theme}.jpg` : null;
    if (filename) await page.screenshot({path:path.join(output,filename),type:'jpeg',quality:86});
    results.push({test,viewport,theme,expected,actual,filename,status:'PASS'});
  };
  try {
    await page.goto(`${root}?theme=${theme}`);
    const range = find('period');
    const register = find('register');
    const showAll = page.getByRole('button',{name:'Show all dates'});
    const status = page.getByRole('status');
    const actionButtons = page.getByRole('group',{name:'Statement actions'}).getByRole('button');
    const currentActions = () => actionButtons.evaluateAll(nodes=>nodes.map(node=>!node.disabled));
    const rows = page.getByRole('table',{name:'Statement entries'}).locator('tbody tr');
    assert.equal(await rows.count(),3);
    assert.equal(await rows.last().locator('td').last().innerText(),'-2,500');
    assert.equal(await text('range-label'),'1 Nov 2026 – 30 Nov 2026');
    await record('populated','three entries',['Rs 62,800','Rs 43,500','Rs 106,300'],width===1280);

    await range.selectOption('dec');
    assert.equal(await text('empty-title'),'No entries in this period');
    assert.equal(await text('range-label'),'1 Dec 2026 – 31 Dec 2026');
    assert.equal(await status.innerText(),'No entries in this period.');
    assert.equal(await showAll.isVisible(),true);
    assert.deepEqual(await currentActions(),[true,true,true]);
    for(const label of ['Download PDF','Excel','Open & Print']) {
      await page.getByRole('button',{name:label,exact:true}).press('Enter');
      assert.equal(await status.innerText(),`${label} preview · Plot 08 · Foundation · 1 Dec 2026 – 31 Dec 2026`);
    }
    await record('no-results','date period with no rows',['Rs 106,300','Rs 0','Rs 106,300'],width===480);
    await showAll.focus();
    assert.equal(await showAll.evaluate(node=>getComputedStyle(node).outlineWidth),'3px');
    await showAll.press('Enter');
    assert.equal(await range.inputValue(),'all');
    assert.equal(await range.evaluate(node=>document.activeElement===node),true);
    assert.equal(await rows.count(),4);
    assert.equal(await text('opening-label'),'Plot purchase price');
    await record('all-dates-recovery','4 rows and restored period focus',['Rs 50,000','Rs 56,300','Rs 106,300']);

    await range.selectOption('dec');
    await register.focus();
    await register.selectOption('general');
    assert.equal(await register.evaluate(node=>document.activeElement===node),true);
    assert.equal(await range.inputValue(),'dec');
    assert.equal(await text('source'),'General · Home & Office');
    assert.equal(await text('empty-title'),'This register has no entries');
    assert.equal(await showAll.isVisible(),false);
    await record('empty-register','opening amount, period retained and Register keeps focus',['Rs 12,000','Rs 0','Rs 12,000'],width===480);

    await register.selectOption('plot');
    await range.selectOption('custom');
    await find('from').fill('2026-12-10');
    await find('to').fill('2026-12-01');
    assert.equal(await text('empty-title'),'Check the date range');
    assert.equal(await find('figures').isHidden(),true);
    assert.equal(await status.innerText(),'Check the date range. From must be on or before To.');
    assert.equal(await text('date-error'),'From must be on or before To.');
    for(const id of ['from','to']) {
      assert.equal(await find(id).getAttribute('aria-invalid'),'true');
      assert.equal(await find(id).getAttribute('aria-describedby'),'date-error');
    }
    assert.deepEqual(await currentActions(),[false,false,false]);
    await record('reversed-range','date error linked, totals hidden and all three actions disabled',null,width===384||width===1280);
    await find('from').fill('2026-11-04');
    await find('to').fill('2026-11-10');
    assert.equal(await find('to').getAttribute('aria-invalid'),null);
    assert.deepEqual(await currentActions(),[true,true,true]);
    assert.equal(await text('range-label'),'4 Nov 2026 – 10 Nov 2026');
    assert.equal(await rows.count(),2);
    await record('custom-range','invalid figures hidden then inclusive dates',['Rs 62,800','Rs 46,000','Rs 108,800']);

    await find('to').fill('');
    await find('from').fill('2026-11-10');
    assert.equal(await text('range-label'),'From 10 Nov 2026');
    assert.deepEqual(await currentActions(),[true,true,true]);
    await record('open-ended-from','From remains inclusive while To is empty',['Rs 101,200','Rs 5,100','Rs 106,300'],width===384);

    await find('from').fill('');
    await find('to').fill('2026-11-04');
    assert.equal(await text('range-label'),'Through 4 Nov 2026');
    assert.deepEqual(await currentActions(),[true,true,true]);
    await record('open-ended-to','To remains inclusive while From is empty',['Rs 50,000','Rs 51,200','Rs 101,200']);
    await find('to').fill('');
    assert.equal(await text('range-label'),'All dates');
    assert.deepEqual(await currentActions(),[true,true,true]);
    await record('no-custom-bounds','Two blank date fields use all dates',['Rs 50,000','Rs 56,300','Rs 106,300']);
    assert.deepEqual(unexpected,[]);
    assert.deepEqual(errors,[]);
  } finally { await page.close(); }
}

(async () => {
  const browser = await chromium.launch();
  const results = [];
  try {
    for (const width of [320,384,480,640,768,1280,1440]) for (const theme of ['light','dark']) await runCase(browser,width,theme,results);
    const summary = {engine:`Chromium ${browser.version()}`,pass:results.length,fail:0,externalRequests:0};
    fs.writeFileSync(path.join(output,'results.json'),JSON.stringify({summary,results},null,2)+'\n');
    console.log(JSON.stringify(summary));
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
