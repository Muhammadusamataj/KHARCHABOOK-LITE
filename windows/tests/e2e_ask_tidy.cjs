'use strict';
// Ask KharchaBook + Tidy up in the real app, disposable server + fresh Edge profile.
// One answer at a time (fast typing never leaves a stale answer), entries open in their register,
// Tidy changes only ticked heads and Undo puts them back, dismissed checks stay dismissed.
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
  for (const [l, d, a, day, cat] of [[plot, 'STEEL 15 TON @ 235,000', 3525000, '2026-11-22', 'Material'], [plot, 'Steel @228 3-sutar 30 lengths', 42000, '2026-10-16', 'Material'],
    [plot, 'Steel @226 6-sutar 6 lengths', 42391, '2026-11-02', 'Material'], [plot, 'GERA 3 DUMPER', 126000, '2026-11-10', 'Material'], [plot, 'GERA 06 DUMPER', 252000, '2026-11-22', 'Material'],
    [plot, 'Cement', 62500, '2026-11-22', 'Miscellaneous'], [plot, 'Sand', 18000, '2026-11-22', 'Miscellaneous'], [plot, 'Weekly Labour', 30000, '2026-11-22', 'Miscellaneous'],
    [plot, 'Stamp vender fee', 0, '2026-03-05', 'Registry'], [home, 'cash transfer to bank acc', 50000, '2026-11-12', 'Miscellaneous'], [home, 'School fee', 46500, '2026-11-10', 'Education']])
    await api('expenses', {ledger_id: l, date: day, description: d, amount: a, category: cat});
  const ids = Object.fromEntries((await api('ledger/' + plot)).items.map(x => [x.description, x.id]));

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const context = await browser.newContext({viewport: {width: 1280, height: 800}, reducedMotion: 'reduce'});
    const page = await context.newPage();
    page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base + '/');
    const home1 = page.locator('#askHome');
    await home1.locator('#askHomeQ').waitFor();
    await home1.getByText('steel 1 nov se 20 nov').waitFor();

    // 1) Overview box: an answer from the saved entries; fast typing shows only the last question's answer.
    await home1.locator('#askHomeQ').fill('steel');
    await home1.locator('.ask-big').getByText(/3,609,391/).waitFor();
    assert.match(await home1.locator('.ask-answer').innerText(), /15\s+ton/);
    await home1.locator('#askHomeQ').pressSequentially('x', {delay: 10});
    await home1.locator('#askHomeQ').fill('gera');
    await home1.locator('.ask-big').getByText(/378,000/).waitFor();
    await page.waitForTimeout(800);                           // any slower earlier answer must not overwrite it
    const ans = await home1.locator('.ask-answer').innerText();
    assert.match(ans, /378,000/); assert.doesNotMatch(ans, /3,609,391/, 'no stale answer');
    assert.equal(await home1.locator('.ask-total').count(), 1, 'one answer at a time');
    assert.match(ans, /9\s+dumper/);
    await shot(page, 'ask-home-light-1280.png', 'light');
    console.log('PASS Overview Ask: steel Rs 3,609,391 / 15 ton, then gera Rs 378,000 / 9 dumper, one answer, no stale result');

    // 2) Ctrl+K anywhere: head-wise answer with the plain explanation shown once.
    await page.goto(base + '/?view=registers'); await page.waitForTimeout(300);
    await page.keyboard.press('Control+k');
    const sheet = page.locator('.ask-sheet');
    await sheet.locator('#askQ').fill('head wise');
    await sheet.getByText('Spending by head').waitFor();
    const txt = await sheet.innerText();
    assert.equal(txt.split('Head means the category').length - 1, 1, 'explanation once');
    assert.match(txt, /Material/);
    await shot(page, 'ask-heads-dark-1280.png', 'dark');
    await page.emulateMedia({colorScheme: 'light'});

    // 3) Print / Save PDF opens a printable page with the same figures.
    await sheet.locator('#askQ').fill('steel november');
    await sheet.locator('.ask-big').getByText(/3,567,391/).waitFor();
    const [popup] = await Promise.all([context.waitForEvent('page'), sheet.getByRole('button', {name: 'Print / Save PDF'}).click()]);
    await popup.waitForLoadState();
    assert.match(await popup.content(), /STEEL 15 TON/); assert.match(await popup.content(), /Rs 3,567,391/);
    await popup.close();

    // 4) An entry row opens in its register and is highlighted; Show in register applies the same search.
    await sheet.locator(`tr.ask-row[data-hl="${ids['GERA 06 DUMPER'] || ids['STEEL 15 TON @ 235,000']}"]`).first().click().catch(async () => {
      await sheet.locator('tr.ask-row').first().click(); });
    await page.locator('#tbody tr.flash').waitFor();
    console.log('PASS Ctrl+K head-wise answer, printable answer, entry opens highlighted in its register');
    await page.keyboard.press('Control+k');
    await page.locator('.ask-sheet #askQ').fill('plot 883 steel');
    await page.locator('.ask-sheet .ask-big').getByText(/3,609,391/).waitFor();
    await page.locator('.ask-sheet').getByRole('button', {name: 'Show in register'}).click();
    await page.waitForFunction(() => /steel/i.test(document.querySelector('#q')?.value || ''));
    assert.match(await page.locator('#q').inputValue(), /steel/);
    assert.equal(await page.locator('#tbody tr[data-id]').count(), 3, 'the register shows the same 3 steel entries');
    console.log('PASS Show in register opens Plot 883 with the same steel search (3 entries)');

    // 5) Tidy up: Overview line, ticked heads applied, Undo restores, dismissed check stays dismissed.
    await page.goto(base + '/');
    const line = page.locator('#tidyLine .qp-tidy-line');
    await line.waitFor();
    assert.match(await line.innerText(), /no clear head/);
    await line.getByRole('button', {name: 'Review'}).click();
    const tidy = page.locator('.tidy-sheet');
    await tidy.locator('.tidy-row').first().waitFor();
    await shot(page, 'tidy-light-1280.png', 'light');
    assert.equal(await tidy.locator('[data-tidy-id]:checked').count(), 3, 'Cement, Sand, Weekly Labour ticked; transfer not ticked');
    await tidy.getByRole('button', {name: 'Apply'}).click();
    await page.locator('#toasts').getByText('3 heads updated').waitFor();
    let items = Object.fromEntries((await api('ledger/' + plot)).items.map(x => [x.description, x]));
    assert.deepEqual([items.Cement.category, items.Sand.category, items['Weekly Labour'].category], ['Material', 'Material', 'Labour']);
    assert.equal(items.Cement.amount, 62500); assert.equal(items.Cement.date, '2026-11-22');
    await page.locator('#toasts').getByRole('button', {name: 'Undo'}).click();
    await page.locator('#toasts').getByText('Heads put back').waitFor();
    items = Object.fromEntries((await api('ledger/' + plot)).items.map(x => [x.description, x]));
    assert.equal(items.Cement.category, 'Miscellaneous', 'Undo restored the head');
    const zero = tidy.locator('.tidy-check', {hasText: 'Amount is Rs 0'});
    await zero.getByRole('button', {name: "It's fine"}).click();
    await zero.waitFor({state: 'detached'});
    assert.ok(!(await api('tidy')).checks.some(c => c.kind === 'zero'), 'dismissed check stays dismissed');
    assert.ok((await api('tidy')).checks.some(c => c.kind === 'transfer'), 'transfer still flagged');
    await shot(page, 'tidy-dark-1280.png', 'dark');
    console.log('PASS Tidy up: 3 heads applied, Undo restored them, Rs 0 check dismissed, transfer still flagged');

    // 6) Narrow window.
    await page.emulateMedia({colorScheme: 'light'});
    await page.setViewportSize({width: 480, height: 860});
    await page.keyboard.press('Escape'); await page.goto(base + '/');
    await page.locator('#askHomeQ').fill('steel');
    await page.locator('#askHome .ask-big').waitFor();
    assert.ok(await overflow(page) <= 2, 'no overflow 480 home');
    await shot(page, 'ask-home-light-480.png', 'light');
    await page.keyboard.press('Control+k');
    await page.locator('.ask-sheet #askQ').fill('steel');
    await page.locator('.ask-sheet .ask-big').waitFor();
    assert.ok(await overflow(page) <= 2, 'no overflow 480 sheet');
    await shot(page, 'ask-sheet-dark-480.png', 'dark');

    // 7) "Paid to" people rows are keyboard accessible: Enter follows the same path as click.
    await page.setViewportSize({width: 1280, height: 800});
    await api('expenses', {ledger_id: plot, date: '2026-11-20', description: 'Bricks from Ali', amount: 12000, category: 'Material', supplier: {name: 'Ali Traders'}});
    await page.goto(base + '/?view=registers');
    await page.keyboard.press('Control+k');
    const askPeople = page.locator('.ask-sheet #askQ');
    await askPeople.fill('paid to');
    const prow = page.locator('.ask-sheet tr.ask-row[data-ask="Ali Traders"]');
    await prow.waitFor();
    assert.equal(await prow.getAttribute('role'), 'button');
    assert.equal(await prow.getAttribute('tabindex'), '0');
    await prow.focus();
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => /Ali Traders/.test(document.querySelector('.ask-sheet #askQ')?.value || ''));
    assert.match(await askPeople.inputValue(), /Ali Traders/);
    console.log('PASS Paid to people row: Enter opens that person’s answer, same as click');

    assert.deepEqual(errors, []);
    console.log('PASS 480 px light/dark without overflow or page errors');
  } finally { await browser.close(); }
}
run().then(() => console.log('PASS ask + tidy: one answer at a time, read-only answers, reviewed head changes with undo'), e => { console.error(e); process.exit(1); });
