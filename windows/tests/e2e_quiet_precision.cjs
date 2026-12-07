const assert = require('node:assert/strict');
const {chromium} = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const imageDir = process.env.QP_IMAGES;
async function api(route, body) {
  const r = await fetch(base + '/api/' + route, {
    method: body ? 'POST' : 'GET',
    headers: {'X-KB':'1','Content-Type':'application/json'},
    body: body ? JSON.stringify(body) : undefined
  });
  const result = await r.json();
  assert(r.ok, JSON.stringify(result));
  return result;
}
async function run() {
  const {id} = await api('ledgers',{name:'Sample construction project',type:'plot',opening:10000});
  const entry = await api('expenses',{ledger_id:id,date:'2026-11-12',description:'Bricks delivery',
    voucher:'V41',amount:144900,qty:7000,rate:23000,rate_basis:1000,
    discount:{mode:'percent',gross:161000,value:10}});
  const before = await api('ledger/'+id);
  const browser = await chromium.launch({channel:'msedge',headless:true});
  let checks = 0;
  try {
    for (const [width,height,theme] of [[1280,720,'light'],[1366,768,'dark'],[1440,900,'light']]) {
      const page = await browser.newPage({viewport:{width,height},colorScheme:theme});
      const errors = [];
      page.on('pageerror', e=>errors.push(e.message));
      if (process.env.QP_BEFORE === '1') await page.route('**/quiet_precision.css', route=>route.fulfill({contentType:'text/css',body:''}));
      const screenshot = async screen => page.screenshot({path:`${imageDir}/${process.env.QP_BEFORE === '1'?'before':'after'}-${screen}-${width}.png`});
      const fits = async () => {
        const widths = await page.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]);
        if (process.env.QP_BEFORE === '1') {
          if (widths[0]>widths[1]) console.log('Baseline overflow', page.url().split('?')[1]?.split('&')[0], widths);
        } else assert(widths[0]<=widths[1], JSON.stringify(widths));
      };
      await page.goto(base);
      await page.locator('.hero').waitFor();
      await fits();
      await screenshot('overview');
      await page.goto(base+'/?view=ledger&id='+id);
      if (width >= 1200) {
        const filters = await page.locator('.qp-register-filters').boundingBox();
        const quickEntry = await page.locator('.qp-register-quick').boundingBox();
        assert.ok(filters.height <= 103, `desktop filters are ${filters.height}px high`);
        // At 1280px the quick-entry row keeps full-size inputs and wraps its Add button onto a second line
        // (UI audit 2026-12-02, measured 96px); from 1366px it fits on one line.
        assert.ok(quickEntry.height <= (width >= 1366 ? 55 : 100), `desktop quick entry is ${quickEntry.height}px high at ${width}px`);
        checks += 2;
      }
      const search = page.locator('#q');
      await search.fill('144,900');
      const row = page.locator(`tr[data-id="${entry.id}"]`);
      await row.waitFor();
      assert.equal(await page.locator('#tbody tr[data-id]').count(),1); checks++;
      await fits();
      await screenshot('register');
      await row.locator('[data-preview]').click();
      const preview = page.locator('.qp-entry-preview');
      await preview.waitFor();
      assert.match(await preview.innerText(),/23,?000 per 1,?000/); checks++;
      await screenshot('preview');
      await preview.locator('.sheet-foot [data-close]').click();
      await row.locator('[data-edit]').click();
      assert.equal(await page.locator('#exBasis').inputValue(),'1000'); checks++;
      const save = page.locator('#exSave');
      await save.scrollIntoViewIfNeeded();
      assert((await save.boundingBox()).y+ (await save.boundingBox()).height<=height); checks++;
      await screenshot('expense');
      await page.locator('#exForm .sheet-foot [data-close]').click();
      await page.locator('#exForm').waitFor({state:'detached'}); checks++;
      await page.goto(base+'/?view=settings');
      await page.getByText('Keyboard shortcuts',{exact:true}).waitFor();
      await fits(); checks++;
      await screenshot('settings');
      assert.deepEqual(errors,[]);
      await page.close();
    }
    await api('prefs/set',{table:{density:'compact'}});
    const compactPage = await browser.newPage({viewport:{width:1280,height:800}});
    await compactPage.goto(base+'/?view=ledger&id='+id);
    await compactPage.locator('#tbody tr[data-id]').first().waitFor();
    const compactRow = await compactPage.locator('#tbody tr[data-id]').first().evaluate(row=>({
      enabled:document.documentElement.classList.contains('compact'),
      height:row.getBoundingClientRect().height,
      padding:getComputedStyle(row.cells[0]).paddingBlock
    }));
    assert.equal(compactRow.enabled,true);
    assert.ok(compactRow.height<=51,`compact register row is ${compactRow.height}px high`);
    assert.equal(compactRow.padding,'6px');
    checks += 3;
    await compactPage.close();
    const after = await api('ledger/'+id);
    for (const key of ['total','items']) assert.deepEqual(after[key],before[key]);
    console.log(`PASS ${checks} targeted browser assertions and unchanged ledger rows and total`);
  } finally {
    await browser.close();
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
