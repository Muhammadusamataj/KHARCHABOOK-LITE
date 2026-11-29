'use strict';
// Smart entry help (AI Phase A) in the real expense form, disposable server + fresh Edge profile.
// Checks: description understanding, unusual-amount note, receipt photo suggestions, Settings switch,
// every message shown exactly once, nothing saved or posted until the owner presses Save.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);

async function api(route, body) {
  const r = await fetch(base + '/api/' + route, {method: body === undefined ? 'GET' : 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: body === undefined ? undefined : JSON.stringify(body)});
  const t = await r.text(); let d; try { d = JSON.parse(t); } catch { d = t; }
  if (!r.ok) throw new Error(route + ' HTTP ' + r.status + ' ' + t);
  return d;
}
const noOverflow = async (page, label) => {
  const o = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(o <= 2, 'no horizontal overflow: ' + label + ' got ' + o);
};
const shot = async (page, name, colorScheme) => {
  await page.emulateMedia({colorScheme});
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.screenshot({path: path.join(root, name), animations: 'disabled'});
};
// One message per field: exactly one slot element, visible, and the text appears once in the whole form.
async function once(form, slotName, pattern) {
  const slots = form.locator(`.kb-assist[data-slot="${slotName}"]`);
  await form.locator(`.kb-assist[data-slot="${slotName}"]`, {hasText: pattern}).waitFor({state: 'visible'});
  assert.equal(await slots.count(), 1, slotName + ': one slot');
  const txt = await form.innerText();
  const hits = txt.split(pattern).length - 1;
  assert.equal(hits, 1, slotName + ': message shown once, got ' + hits);
  return slots.first();
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Synthetic AI plot', type: 'plot', opening: 0})).id;
  for (const [i, rate] of [1250, 1240, 1260, 1255].entries())
    await api('expenses', {ledger_id: plot, date: `2026-11-0${i + 1}`, description: `Cement ${10 + i} bags`, amount: rate * (10 + i), qty: 10 + i, unit: 'bags', rate, category: 'Material'});
  const startCount = (await api('ledger/' + plot)).items.length;

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    // A synthetic receipt photo, rendered by the browser itself (no real bill is used).
    const art = await browser.newPage({viewport: {width: 640, height: 640}});
    await art.setContent(`<body style="margin:0;background:#fff;font:24px Arial;color:#000;padding:24px;line-height:52px">
      <b style="font-size:28px">ITTEFAQ STEEL &amp; CEMENT</b><br>Main Bazar, Lahore<br>Bill No: 4521<br>Date: 20/11/2026<br>
      Cement 50 bags &nbsp;@1250 &nbsp; 62,500<br>Sub Total &nbsp;&nbsp;&nbsp;&nbsp; 67,000<br>Discount &nbsp;&nbsp;&nbsp;&nbsp; 500<br><b style="font-size:28px">GRAND TOTAL &nbsp; Rs &nbsp;66,500</b><br>Thank you</body>`);
    const receipt = path.join(root, 'synthetic-receipt.png');
    await art.screenshot({path: receipt}); await art.close();

    const context = await browser.newContext({viewport: {width: 1280, height: 800}, reducedMotion: 'reduce', colorScheme: 'light'});
    const page = await context.newPage();
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('#tbody').waitFor();
    await page.locator('.page-head [data-action="add"]').click();
    const form = page.getByRole('dialog', {name: 'New Expense'});
    await form.waitFor();

    // 1) Description understanding: offered, never applied by itself.
    await form.locator('#exDesc').fill('Cement 50 bags');
    const useHead = form.getByRole('button', {name: 'Use category and head'});
    await useHead.waitFor();
    assert.match(await useHead.locator('..').innerText(), /Material · Head: Construction Material/);
    assert.equal(await form.locator('#exCat').inputValue(), '');
    await useHead.click();
    assert.equal(await form.locator('#exCat').inputValue(), 'Material');
    assert.ok((await api('accounting/summary')).pending_categories.some(row => row.category === 'Material'),
      'accepting a hint in an unsaved form does not approve the mapping');
    await form.locator('#exDesc').fill('Cement 50 bags @1250');
    const parse = await once(form, 'parse', 'Understood:');
    assert.match(await parse.innerText(), /50 bags × Rs\s?1,250 = Rs\s?62,500/);
    assert.equal(await form.locator('#exAmt').inputValue(), '', 'nothing filled before the owner clicks');
    await parse.getByRole('button', {name: /Fill qty, rate/}).click();
    assert.equal(await form.locator('#exAmt').inputValue(), '62500');
    assert.equal(await form.locator('#exRate').inputValue(), '1250');
    assert.match(await form.locator('#exQty').inputValue(), /^50 bags$/);
    await form.locator('.kb-assist[data-slot="parse"]').waitFor({state: 'hidden'});
    await page.waitForTimeout(900);
    assert.equal(await form.locator('.kb-assist[data-slot="amount"]').isVisible(), false, 'a normal rate gets no warning');
    console.log('PASS description understanding offers 50 bags × 1,250 = 62,500 and fills only on click');

    // 2) Unusual amount: one inline note, even when the amount is typed again.
    await form.locator('#exRate').fill('12500');
    await form.locator('#exAmt').fill('625000');
    const warn = await once(form, 'amount', 'Unusual amount.');
    assert.match(await warn.innerText(), /about Rs\s?1,25\d per bag \(4 entries\).*Rs\s?12,500 per bag — an extra zero\?/s);
    await warn.scrollIntoViewIfNeeded();
    await form.locator('#exAmt').fill('625001'); await form.locator('#exAmt').fill('625000'); await page.waitForTimeout(900);
    await once(form, 'amount', 'Unusual amount.');
    await noOverflow(page, 'form with notes');
    await shot(page, 'smart-help-amount-light-1280.png', 'light');
    await shot(page, 'smart-help-amount-dark-1280.png', 'dark');
    await form.locator('#exRate').fill('1250'); await form.locator('#exAmt').fill('62500');
    await form.locator('.kb-assist[data-slot="amount"]').waitFor({state: 'hidden'});
    console.log('PASS unusual amount note appears once for a 10x rate and clears when corrected');

    // 3) Receipt photo: suggestions only; Use these fills; the same photo again does not add a message.
    await form.locator('#exAtt [data-pick="files"]').setInputFiles(receipt);
    const rec = await once(form, 'receipt', 'From the receipt:');
    const recText = await rec.innerText();
    assert.match(recText, /Rs\s?66,500/); assert.match(recText, /20 Nov 2026/); assert.match(recText, /ITTEFAQ STEEL & CEMENT/); assert.match(recText, /Bill 4521/);
    assert.equal(await form.locator('#exAmt').inputValue(), '62500', 'reading a receipt changes nothing by itself');
    await form.locator('#exAtt [data-pick="files"]').setInputFiles(receipt);   // same file again (read from cache)
    await page.waitForTimeout(600);
    await once(form, 'receipt', 'From the receipt:');
    await form.locator('#exAtt .att-tile.pending [data-drop]').last().click();   // keep one copy of the photo
    assert.equal(await form.locator('#exAtt .att-tile.pending').count(), 1);
    await rec.scrollIntoViewIfNeeded();
    await shot(page, 'smart-help-receipt-light-1280.png', 'light');
    await shot(page, 'smart-help-receipt-dark-1280.png', 'dark');
    await rec.getByRole('button', {name: 'Use these'}).click();
    assert.equal(await form.locator('#exAmt').inputValue(), '66500');
    assert.equal(await form.locator('#exDate').inputValue(), '2026-11-20');
    assert.equal(await form.locator('#supplier_name').inputValue(), 'ITTEFAQ STEEL & CEMENT');
    assert.match(await form.locator('#exNote').inputValue(), /Bill no 4521/);
    await once(form, 'receipt', 'please check them before saving');
    console.log('PASS receipt photo suggests Rs 66,500 · 20 Nov 2026 · shop · bill 4521, fills only on Use these, once');

    // Nothing was saved yet; Save stores exactly the reviewed values plus the one photo.
    assert.equal((await api('ledger/' + plot)).items.length, startCount, 'no entry before Save');
    await form.locator('#exDesc').fill('Cement and delivery (receipt 4521)');
    await form.locator('#exQty').fill('1'); await form.locator('#exRate').fill('');
    await form.locator('#exAmt').fill('66500');
    await form.locator('#exSave').click();
    await page.locator('#toasts').getByText(/receipt.*attached/i).waitFor();
    const items = (await api('ledger/' + plot)).items;
    assert.equal(items.length, startCount + 1, 'exactly one new entry');
    const saved = items.find(x => x.description === 'Cement and delivery (receipt 4521)');
    assert.equal(saved.amount, 66500); assert.equal(saved.date, '2026-11-20'); assert.match(saved.note, /Bill no 4521/);
    const full = await api('expense/' + saved.id + '/attachments');
    assert.equal(full.items.length, 1, 'one receipt attached');
    console.log('PASS Save stores the reviewed values and one receipt; nothing else was posted');

    // 4) Settings > Smart help: switching receipt reading off really stops it.
    await page.goto(base + '/?view=settings&section=assist');
    const sw = page.getByRole('switch', {name: 'Read receipt photos'});
    await sw.waitFor();
    assert.equal(await sw.getAttribute('aria-checked'), 'true');
    await sw.click();
    await page.waitForFunction(() => document.querySelector('[data-assist-key="receipt"]').getAttribute('aria-checked') === 'false');
    assert.equal((await api('info')).prefs.assist.receipt, false);
    await shot(page, 'smart-help-settings-light-1280.png', 'light');
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('#tbody').waitFor();
    await page.locator('.page-head [data-action="add"]').click();
    const form2 = page.getByRole('dialog', {name: 'New Expense'});
    await form2.locator('#exAtt [data-pick="files"]').setInputFiles(receipt);
    await page.waitForTimeout(2500);
    assert.equal(await form2.locator('.kb-assist[data-slot="receipt"]').isVisible(), false, 'switched off: no reading');
    await form2.locator('[data-close]').first().click();
    await page.goto(base + '/?view=settings&section=assist');
    await page.getByRole('switch', {name: 'Read receipt photos'}).click();
    await page.waitForFunction(() => document.querySelector('[data-assist-key="receipt"]').getAttribute('aria-checked') === 'true');
    console.log('PASS Settings switch turns receipt reading off and on');

    // 5) Narrow window: notes wrap inside the form, 44 px buttons, no page overflow.
    await page.setViewportSize({width: 480, height: 860});
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('#tbody').waitFor({state: 'attached'});      // narrow layout shows cards, not the table
    await page.locator('[data-action="add"]:visible').first().click();
    const form3 = page.getByRole('dialog', {name: 'New Expense'});
    await form3.locator('#exDesc').fill('Cement 20 bags @1250');
    const p3 = await once(form3, 'parse', 'Understood:');
    const h = await p3.getByRole('button').boundingBox();
    assert.ok(h.height >= 43, 'touch-size button at 480 px, got ' + h.height);
    await noOverflow(page, '480 form');
    await shot(page, 'smart-help-parse-light-480.png', 'light');
    await shot(page, 'smart-help-parse-dark-480.png', 'dark');
    assert.deepEqual(errors, []);
    console.log('PASS 480 px light/dark: wrapped notes, 44 px buttons, no overflow, no page errors');
  } finally { await browser.close(); }
}
run().then(() => console.log('PASS smart entry help: suggestions only, one message each, nothing saved until Save'), e => { console.error(e); process.exit(1); });
