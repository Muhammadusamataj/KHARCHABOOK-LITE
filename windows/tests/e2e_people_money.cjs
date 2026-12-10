'use strict';
// People + money (2.7.19) in the real app: Paid to field, Project picture (estimate, money received), people answer
// in Ask (keyboard), monthly reminder from Tidy. Disposable server + fresh Edge profile.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };
const shot = async (page, name, scheme) => { await page.emulateMedia({colorScheme: scheme}); await page.waitForTimeout(150); await page.screenshot({path: path.join(root, name), animations: 'disabled'}); };
const overflow = page => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Plot 883', type: 'plot', opening: 19100000})).id;
  const home = (await api('ledgers', {name: 'Home', type: 'general', opening: 0})).id;
  await api('expenses', {ledger_id: plot, date: '2026-11-22', description: 'STEEL 15 TON @ 235,000', amount: 3525000, category: 'Material', supplier: {name: 'Ali Traders'}});
  await api('expenses', {ledger_id: plot, date: '2026-10-22', description: 'Weekly Labour', amount: 30000, category: 'Labour'});
  for (const d of ['2026-09-10', '2026-10-10', '2026-11-11']) await api('expenses', {ledger_id: home, date: d, description: 'School fee', amount: 46500, category: 'Education'});
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const context = await browser.newContext({viewport: {width: 1280, height: 860}, reducedMotion: 'reduce'});
    const page = await context.newPage(); page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));

    // 1) Paid to: up front in the form, saved as the supplier name, kept in sync, cleared by Save & New.
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('.page-head [data-action="add"]').click();
    const form = page.getByRole('dialog', {name: 'New Expense'});
    await form.locator('#exPaidTo').waitFor();
    await form.locator('#exDesc').fill('Bricks 3 trucks');
    await form.locator('#exAmt').fill('112000');
    await form.locator('#exCat').fill('Material');
    await form.locator('#exPaidTo').fill('Ali Traders');
    assert.equal(await form.locator('#supplier_name').inputValue(), 'Ali Traders', 'Paid to fills the supplier name');
    await form.locator('#exSupplierDetails summary').click();
    await form.locator('#supplier_name').fill('Ali Traders & Sons');
    assert.equal(await form.locator('#exPaidTo').inputValue(), 'Ali Traders & Sons', 'and the other way round');
    await form.locator('#exSave').click();
    await page.locator('#toasts').getByText(/saved|added/i).first().waitFor();
    const saved = (await api('ledger/' + plot)).items.find(x => x.description === 'Bricks 3 trucks');
    assert.equal(saved.supplier.name, 'Ali Traders & Sons');
    console.log('PASS Paid to is saved as the supplier name and stays in sync both ways');

    // 2) Project picture: totals, estimate progress, money received and what is left.
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('[data-action="register-work-menu"]').click(); await page.getByRole('menuitem', {name: 'Project picture'}).click();
    const mp = page.locator('.mp-sheet');
    await mp.locator('.mp-sec').first().waitFor();
    let t = await mp.innerText();
    assert.match(t, /Plot price\s*Rs\s?19,100,000/); assert.match(t, /Construction & other\s*Rs\s?3,667,000/);
    await mp.locator('#mpEst').fill('7334000'); await mp.getByRole('button', {name: 'Set'}).click();
    await mp.getByText(/of estimated Rs\s?7,334,000/).waitFor();
    assert.match(await mp.locator('.mp-est').innerText(), /50%/);
    await mp.locator('#mpFrom').fill('Abbu'); await mp.locator('#mpAmt').fill('5000000'); await mp.locator('#mpNote').fill('first instalment');
    await mp.getByRole('button', {name: 'Add'}).click();
    await mp.getByText('first instalment').waitFor();
    t = await mp.innerText();
    assert.match(t, /Money received\s*Rs\s?5,000,000/); assert.match(t, /Left\s*Rs\s?1,333,000/);
    await shot(page, 'project-picture-light-1280.png', 'light');
    await shot(page, 'project-picture-dark-1280.png', 'dark'); await page.emulateMedia({colorScheme: 'light'});
    const rm = mp.locator('[data-fund-remove]').first();
    await rm.click();
    assert.equal(await rm.getAttribute('aria-label'), 'Confirm removal of money from Abbu', 'first click asks to confirm');
    await rm.click();
    await mp.getByText('first instalment').waitFor({state: 'detached'});
    assert.equal((await api('funds?ledger=' + plot)).received, 0);
    console.log('PASS Project picture: plot price, construction, 50% of estimate, money received and left, remove with confirm');
    await page.keyboard.press('Escape');

    // 3) Ask "kis ko kitna diya": people table; Enter on a row asks about that person.
    await page.keyboard.press('Control+k');
    const sheet = page.locator('.ask-sheet');
    await sheet.locator('#askQ').fill('kis ko kitna diya');
    const row = sheet.locator('tr.ask-row[data-ask="Ali Traders"]');
    await row.waitFor();
    assert.match(await sheet.innerText(), /entries have no “Paid to” yet/);
    await row.focus(); await page.keyboard.press('Enter');
    await sheet.locator('.ask-big').getByText(/3,637,000/).waitFor();   // "Ali Traders" also matches "Ali Traders & Sons" (search is by words)
    assert.equal(await sheet.locator('#askQ').inputValue(), 'Ali Traders');
    await shot(page, 'ask-people-light-1280.png', 'light');
    console.log('PASS Ask people answer lists who was paid; Enter on a name shows that person\'s entries');
    await page.keyboard.press('Escape');

    // 4) Tidy up: monthly payment offered once; reminder created; nothing posted.
    const before = (await api('ledger/' + home)).items.length;
    await page.goto(base + '/');
    await page.evaluate(() => window.KB.openTidy());
    const tidy = page.locator('.tidy-sheet');
    await tidy.getByText('Monthly payments').waitFor();
    assert.equal(await tidy.getByRole('button', {name: 'Remind me monthly'}).count(), 1);
    await tidy.getByRole('button', {name: 'Remind me monthly'}).click();
    await page.locator('#toasts').getByText('Monthly reminder added').waitFor();
    await tidy.getByText('Monthly payments').waitFor({state: 'detached'});
    assert.equal((await api('ledger/' + home)).items.length, before, 'a reminder posts nothing');
    console.log('PASS monthly payment reminder created from Tidy; offered once; nothing posted');

    // 5) Narrow window and dark.
    await page.keyboard.press('Escape');
    await page.setViewportSize({width: 480, height: 900});
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('#tbody').waitFor({state: 'attached'});
    await page.evaluate(id => window.KB.openProject(id), plot);
    await page.locator('.mp-sheet .mp-sec').first().waitFor();
    assert.ok(await overflow(page) <= 2, 'no overflow at 480');
    await shot(page, 'project-picture-dark-480.png', 'dark');
    assert.deepEqual(errors, []);
    console.log('PASS 480 px without overflow; no page errors');
  } finally { await browser.close(); }
}
run().then(() => console.log('PASS people + money'), x => { console.error(x); process.exit(1); });
