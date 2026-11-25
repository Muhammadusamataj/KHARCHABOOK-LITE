'use strict';
// Complete Entry Preview in the real app: note, supplier, receipt thumbnail, plain accounting, same-item facts,
// Print voucher, See all -> Ask, Edit. Disposable server + fresh Edge profile; nothing is changed by viewing.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };
const shot = async (page, name, scheme) => { await page.emulateMedia({colorScheme: scheme}); await page.waitForTimeout(150); await page.screenshot({path: path.join(root, name), animations: 'disabled'}); };

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Plot 883', type: 'plot', opening: 0})).id;
  for (const r of [1250, 1240, 1260]) await api('expenses', {ledger_id: plot, date: '2026-11-02', description: 'Cement 10 bags', amount: r * 10, qty: 10, unit: 'bags', rate: r, category: 'Material'});
  const e = await api('expenses', {ledger_id: plot, date: '2026-11-22', description: 'Cement 50 bags', amount: 62500, qty: 50, unit: 'bags', rate: 1250, category: 'Material', voucher: 'V41',
    note: 'Delivered to site, 2nd floor slab\nBalance bags kept in store', supplier: {name: 'Ittefaq Steel & Cement', mobile: '0300-0000000', market: 'Main Bazar'}});
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const art = await browser.newPage({viewport: {width: 420, height: 300}});
    await art.setContent('<body style="margin:0;background:#fff;font:22px Arial;padding:20px">ITTEFAQ STEEL<br>GRAND TOTAL Rs 62,500</body>');
    const img = path.join(root, 'synthetic-receipt.png'); await art.screenshot({path: img}); await art.close();
    const up = await fetch(base + '/api/expense/' + e.id + '/attachments', {method: 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/octet-stream', 'X-Filename': 'receipt.png'}, body: fs.readFileSync(img)});
    assert.ok(up.ok);
    // The entry is one item of a Shared Bill with a second, delivery item.
    const delivery = await api('expenses', {ledger_id: plot, date: '2026-11-22', description: 'Cement delivery', amount: 1500, category: 'Transport'});
    await api('purchase-group/from-existing', {id: 'f'.repeat(32), ledger_id: plot, date: '2026-11-22', voucher: 'SB-1', expense_ids: [e.id, delivery.id]});
    const before = await api('ledger/' + plot);

    const context = await browser.newContext({viewport: {width: 1280, height: 860}, reducedMotion: 'reduce'});
    const page = await context.newPage(); page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator(`[data-preview="${e.id}"]`).click();
    const pv = page.locator('.pv-full');
    await pv.locator('.pv-amount').waitFor();
    await pv.locator('.pv-acc').waitFor();
    const text = await pv.innerText();
    assert.match(text, /Rs\s?62,500/); assert.match(text, /50 bags × Rs\s?1,250 = Rs\s?62,500/);
    assert.equal(text.split('Delivered to site, 2nd floor slab').length - 1, 1, 'note shown once');
    assert.match(text, /Ittefaq Steel & Cement/); assert.match(text, /0300-0000000/);
    assert.match(text, /Accounting, in plain words/); assert.match(text, /Cash or bank not chosen yet/);
    assert.match(text, /Past “cement” entries are about Rs\s?1,250 per bag \(3 entries\)/);
    assert.match(text, /All “cement” entries: 5 entries, Rs\s?101,500/);
    assert.equal(await pv.locator('.pv-thumb img').count(), 1);
    const sb = pv.locator('.pv-shared');
    assert.equal(await sb.locator('tr').count(), 3, 'both shared-bill items and the total');
    assert.match(await sb.locator('tr.pv-this').innerText(), /Cement 50 bags.*this entry/s);
    assert.match(await sb.locator('tr.pv-total').innerText(), /Rs\s?64,000/);
    assert.doesNotMatch(text, /description: — →/, 'creation event does not repeat every field');
    await shot(page, 'preview-light-1280.png', 'light');
    await pv.locator('.pv-acc').scrollIntoViewIfNeeded(); await shot(page, 'preview-accounting-dark-1280.png', 'dark');
    await page.emulateMedia({colorScheme: 'light'});
    console.log('PASS preview shows amount, qty × rate, note once, supplier, receipt thumbnail, plain accounting and same-item facts');

    const [popup] = await Promise.all([context.waitForEvent('page'), pv.getByRole('button', {name: 'Print'}).click()]);
    await popup.waitForLoadState();
    const html = await popup.content();
    assert.match(html, /Rs 62,500/); assert.match(html, /22 Nov 2026/); assert.match(html, /\/api\/attachment\//);
    await popup.close();
    await pv.locator('#pvAsk').click();
    await page.locator('.ask-sheet .ask-big').waitFor();
    assert.equal(await page.locator('.ask-sheet #askQ').inputValue(), 'cement');
    assert.match(await page.locator('.ask-sheet .ask-big').innerText(), /101,500/, 'See all shows the same entries as the preview line');
    await page.keyboard.press('Escape');
    console.log('PASS Print opens a voucher with the receipt image; See all opens Ask with the same 5 cement entries (Rs 101,500)');

    await page.locator(`[data-preview="${e.id}"]`).click();
    await page.locator('.pv-full #entryPreviewEdit').click();
    const form = page.getByRole('dialog', {name: 'Edit Expense'});
    await form.waitFor();
    assert.equal(await form.locator('#exDesc').inputValue(), 'Cement 50 bags');
    await form.locator('[data-close]').first().click();

    await page.setViewportSize({width: 480, height: 900});
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('#tbody').waitFor({state: 'attached'});
    await page.evaluate(id => window.KB.openEntryPreview(window.KB.S.items.find(x => x.id === id)), e.id);
    await page.locator('.pv-full .pv-amount').waitFor();
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 2);
    await shot(page, 'preview-light-480.png', 'light');
    assert.deepEqual(await api('ledger/' + plot), before, 'viewing, printing and asking changed nothing');
    assert.deepEqual(errors, []);
    console.log('PASS 480 px without overflow; Edit opens the entry; no page errors; data unchanged');
  } finally { await browser.close(); }
}
run().then(() => console.log('PASS complete entry preview'), x => { console.error(x); process.exit(1); });
