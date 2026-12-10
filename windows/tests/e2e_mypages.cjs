'use strict';
// My Pages (2.8.15) in the real screen, on disposable data, with no AI key (the built-in rules make the page).
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
assert.equal(process.env.QP_DISPOSABLE, '1');
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);

async function api(p, payload) {
  const response = await fetch(base + '/api/' + p, {
    method: payload ? 'POST' : 'GET', headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: payload ? JSON.stringify(payload) : undefined
  });
  assert.ok(response.ok, await response.clone().text());
  return response.json();
}
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {type: 'plot', name: 'Disposable Pages Plot'})).id;
  const home = (await api('ledgers', {type: 'general', name: 'Disposable Ghar'})).id;
  const now = new Date(), first = new Date(now.getFullYear(), now.getMonth(), 1);
  const lastMonth = iso(new Date(now.getFullYear(), now.getMonth() - 1, 15)), thisMonth = iso(first);
  const add = (lid, description, amount, date, extra) => api('expenses', {ledger_id: lid, description, amount, date, ...extra});
  await add(plot, 'Cement 100 bag', 145000, thisMonth, {category: 'Material', subcategory: 'Cement', qty: 100, unit: 'bag'});
  await add(plot, 'Baber — Excavation', 40000, thisMonth, {category: 'Labour', note: 'Stage: Foundation - Excavation'});
  await add(home, 'Bijli bill', 9000, thisMonth, {category: 'Utilities'});
  await add(home, 'Bijli bill', 8000, lastMonth, {category: 'Utilities'});
  const count = async () => (await api('ledger/' + plot)).items.length + (await api('ledger/' + home)).items.length;
  const before = await count();

  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    const page = await browser.newPage({viewport: {width: 1366, height: 860}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(base + '/');
    const side = page.locator('.side-pages');
    assert.equal(await side.isVisible(), false, 'no My Pages section until a page is saved');
    await page.locator('#sideRegisters [data-ledger]').first().waitFor(); await page.waitForLoadState('networkidle');
    await page.locator('#sideNew').click(); await page.locator('.mi[data-n="page"]').click();
    await page.getByRole('heading', {name: 'Make a page'}).waitFor();
    await page.locator('#mpText').fill('is mahine ka kharcha category wise');
    await page.locator('#mpText').press('Enter');
    const art = page.locator('article.mp-page');
    await art.waitFor({timeout: 15000}).catch(async e => {
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, 'mypages-failed.png'), fullPage: true});
      throw new Error(e.message + ' | screen: ' + (await page.locator('#view').innerText()).slice(0, 800) + ' | errors: ' + errors.join(' | '));
    });
    await art.getByRole('heading', {name: 'Kharcha · category-wise · is mahine'}).waitFor();
    assert.equal((await art.locator('.mp-kpi b').first().textContent()).trim(), 'Rs 194,000');
    assert.deepEqual(await art.locator('.mp-bar-label').allTextContents(), ['Material', 'Labour', 'Utilities']);
    await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, 'mypages-preview.png'), fullPage: true});
    await page.getByRole('button', {name: 'Save to My Pages'}).click();
    await page.waitForURL(/view=pages&id=/);
    await side.getByRole('button', {name: 'Kharcha · category-wise · is mahine'}).waitFor();
    // change it without the AI: by month, all time
    await page.locator('#mpPeriod').selectOption('all');
    await art.getByRole('heading', {name: 'Kharcha · category-wise'}).waitFor();
    await page.locator('#mpGroup').selectOption('month');
    await art.getByRole('heading', {name: 'Kharcha · mahine-wise'}).waitFor();
    assert.equal(await page.locator('article.mp-page .mp-bar-row').count(), 2);
    await page.getByRole('button', {name: 'Save changes'}).click();
    await page.getByRole('button', {name: 'Save changes'}).waitFor({state: 'detached'});
    await page.reload();
    await page.locator('article.mp-page .mp-bar-row').nth(1).waitFor();
    assert.equal((await page.locator('#mpGroup').inputValue()), 'month');
    // rename, then a stage page from the words
    await page.getByRole('button', {name: 'Rename'}).click();
    await page.locator('#mpRenameI').fill('Har mahine ka kharcha');
    await page.locator('#mpRenameGo').click();
    await side.getByRole('button', {name: 'Har mahine ka kharcha'}).waitFor();
    await page.locator('[data-page-new]').first().click();
    await page.locator('#mpText').fill('bijli bill har mahine');
    await page.getByRole('button', {name: 'Make page'}).click();
    await page.locator('article.mp-page').getByText('Rs 17,000').first().waitFor();
    assert.deepEqual(await page.locator('article.mp-page .mp-bar-row .mp-bar-val').allTextContents(), ['Rs 8,000', 'Rs 9,000']);
    // remove the saved page
    await side.getByRole('button', {name: 'Har mahine ka kharcha'}).click();
    await page.getByRole('button', {name: 'Remove page'}).click();
    await page.locator('#mpDelGo').click();
    await side.waitFor({state: 'hidden'});
    assert.equal((await api('pages')).pages.length, 0);
    assert.equal(await count(), before, 'pages never change the entries');
    assert.deepEqual(errors, []);
    await page.close();

    const phone = await browser.newPage({viewport: {width: 390, height: 844}});
    phone.on('pageerror', e => errors.push(e.message));
    await phone.goto(base + '/?view=pages');
    await phone.locator('#mpText').fill('har mahine ka kharcha');
    await phone.locator('#mpText').press('Enter');
    await phone.locator('article.mp-page .mp-bar-row').first().waitFor();
    const wide = await phone.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    assert.equal(wide, false, 'no sideways scroll at 390px');
    await phone.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, 'mypages-390.png'), fullPage: true});
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
  console.log('PASS e2e_mypages');
}

run().catch(error => { console.error(error); process.exit(1); });
