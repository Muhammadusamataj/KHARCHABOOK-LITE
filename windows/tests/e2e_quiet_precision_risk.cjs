const assert = require('node:assert/strict');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;

async function run() {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const el = selector => page.locator(selector);
    const settings = section => page.goto(base + '/?view=settings&section=' + section);
    const post = (route, click) => Promise.all([
      page.waitForResponse(r => r.url().includes('/api/' + route) && r.request().method() !== 'GET'),
      click()
    ]).then(([r]) => r);

    if (process.env.QP_PHONE_ONLY !== '1') {
    await settings('general');
    for (const [selector,value] of [['#stDensity','compact'],['#stEnter','next'],['#stDate','today']]) {
      const option = el(selector + ' [data-v=' + value + ']');
      assert((await post('prefs/set', () => option.click())).ok());
      await page.reload();
      assert.equal(await option.getAttribute('aria-pressed'), 'true');
    }
    console.log('PASS preferences: density, Enter behavior and default date persist');

    await settings('branding');
    await el('#brName').fill('Synthetic site accounts');
    await el('#brSig').click();
    const saveBrand = el('#brForm').getByRole('button',{name:'Save',exact:true});
    assert((await post('branding/set', () => saveBrand.click())).ok());
    await page.reload();
    assert.equal(await el('#brName').inputValue(), 'Synthetic site accounts');
    assert.equal(await el('#brSig').getAttribute('aria-checked'), 'false');
    console.log('PASS branding and signature toggle persist');

    await settings('categories');
    await el('#ctScope [data-v=general]').click();
    await el('#ctName').fill('Synthetic site category');
    assert((await post('categories/manage/add', () => el('#ctAdd button').click())).ok());
    const row = el('.cat-row').filter({hasText:'Synthetic site category'});
    await row.waitFor();
    assert((await post('categories/manage/', () => row.locator('[data-active]').click())).ok());
    await row.locator('[data-active][aria-checked=false]').waitFor();
    assert((await post('categories/manage/', () => row.locator('[data-del]').click())).ok());
    await row.waitFor({state:'detached'});
    console.log('PASS general category create, disable and unused removal');

    await settings('updates');
    // Owner 2026-12-08: the update address sits in a closed Advanced fold and GitHub is not named on the page.
    assert.equal(await el('#upUrl').isVisible(), false);
    assert(!/github/i.test(await el('#view').innerText()));
    await el('#upAdvanced > summary').click();
    await el('#upUrl').click();
    await el('#nmIn').fill('https://updates.invalid');
    await page.keyboard.press('Escape');
    await el('#nmIn').waitFor({state:'detached'});
    assert(await el('#upCheck').isDisabled());
    await el('#upCh [data-v=beta]').click();
    await el('#upCh [data-v=beta][aria-pressed=true]').waitFor();
    await el('#upAuto').click();
    await el('#upAuto[aria-checked=false]').waitFor();
    await page.reload();
    assert.equal(await el('#upCh [data-v=beta]').getAttribute('aria-pressed'),'true');
    assert.equal(await el('#upAuto').getAttribute('aria-checked'),'false');
    console.log('PASS update channel and automatic check persist; Escape cancels feed editing');
    }

    await settings('phone');
    await el('#phPass').waitFor();
    assert.equal(await el('#syPair').count(),0);
    await el('#phPass').fill('bad');
    await el('#phPass').press('Enter');
    await page.waitForFunction(()=>document.querySelector('#phErr')?.textContent);
    assert.equal(await el('#syPair').count(),0);
    await el('#phPass').fill('disposable-quiet-pass');
    assert((await post('lan/enable', () => el('#phOn').click())).ok());
    await el('#phOff').waitFor();
    assert((await post('lan/disable', () => el('#phOff').click())).ok());
    await el('#phPass').waitFor();
    assert.equal(await el('#syPair').count(),0);
    console.log('PASS Phone Access denies pairing while disabled, rejects short passcode and toggles safely');
    assert.deepEqual(errors,[]);
  } finally {
    await browser.close();
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
