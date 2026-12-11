'use strict';
// 2.9.2 Roman Urdu: with the language set to Roman Urdu, every screen, menu, form and tool is opened and no
// English screen text may be left (KBLang.missing()). The owner's own data is never translated: synthetic
// names here all carry the marker "Zq" and are taken out before the check.
// KB_I18N_HARVEST=<file> writes the English text still missing instead of failing (used to build the dictionary).
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b, m) => { const x = await fetch(base + '/api/' + r, {method: m || (b === undefined ? 'GET' : 'POST'), headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };
const harvest = process.env.KB_I18N_HARVEST;

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Zq Plot 7', type: 'plot', opening: 0})).id;
  const home = (await api('ledgers', {name: 'Zq Home', type: 'general', opening: 0})).id;
  await api('expenses', {ledger_id: plot, date: '2026-11-01', voucher: '12', description: 'Zq cement bags', amount: 62500, category: 'Material', qty: 50, unit: 'bag', rate: 1250});
  await api('expenses', {ledger_id: plot, date: '2026-11-03', description: 'Zq mason work', amount: 18000, category: 'Labour'});
  await api('expenses', {ledger_id: home, date: '2026-11-02', description: 'Zq groceries', amount: 4000, category: 'Food'});
  await api('prefs/set', {language: 'ur'});

  const browser = await chromium.launch({channel: 'msedge'});
  const seen = new Set();
  try {
    const page = await (await browser.newContext({viewport: {width: 1366, height: 860}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(20000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    page.on('dialog', d => d.dismiss());
    const collect = async () => { for (const s of await page.evaluate(() => window.KBLang ? window.KBLang.missing() : [])) seen.add(s); };
    const settle = async () => { await page.waitForLoadState('networkidle').catch(() => {}); await page.waitForTimeout(250); await collect(); };
    const visit = async url => { await page.goto(base + url); await page.locator('#view').waitFor(); await settle(); };

    await visit('/');
    assert.equal(await page.evaluate(() => window.KBLang.lang), 'ur', 'the window opens in Roman Urdu');
    for (const url of ['/?view=registers', `/?view=ledger&id=${plot}`, `/?view=ledger&id=${home}`, '/?view=tools', `/?view=report&id=${plot}`,
                       '/?view=attention', '/?view=accounting', '/?view=weekly', '/?view=pages', '/?view=history', '/?view=deleted']) await visit(url);
    for (const sec of ['general', 'categories', 'assist', 'ai', 'backup', 'phone', 'privacy', 'branding', 'data', 'updates', 'about']) await visit(`/?view=settings&section=${sec}`);

    // menus in a plot register
    for (const act of ['ledger-menu', 'register-work-menu', 'register-export-menu']) {
      await visit(`/?view=ledger&id=${plot}`);
      const b = page.locator(`[data-action="${act}"]`).first();
      if (await b.count()) { await b.click(); await settle(); await page.keyboard.press('Escape'); }
    }
    await visit('/'); await page.locator('#sideNew').click(); await settle(); await page.keyboard.press('Escape');
    // forms: new expense, voucher, register, an entry's preview, the quick-add row
    for (const key of ['n', 'v']) { await visit(`/?view=ledger&id=${plot}`); await page.keyboard.press(key); await page.waitForTimeout(700); await settle(); await page.keyboard.press('Escape'); await page.waitForTimeout(200); }
    await visit('/'); await page.locator('[data-action="new-register"]').first().click(); await settle(); await page.keyboard.press('Escape');
    await visit(`/?view=ledger&id=${plot}`);
    const row = page.locator('#view tbody tr, #view .row.link').first();
    if (await row.count()) { await row.dblclick().catch(() => {}); await page.waitForTimeout(500); await settle(); await page.keyboard.press('Escape'); }
    // empty-state and error words: a register with nothing in it, a bad search
    await visit(`/?view=ledger&id=${home}`); await page.fill('#q', 'zzzz no such entry').catch(() => {}); await page.waitForTimeout(300); await settle();

    // every tool, opened on the plot
    const ids = await (async () => { await visit('/?view=tools'); return page.locator('#toolGroups [data-tool]').evaluateAll(xs => xs.map(x => x.dataset.tool)); })();
    for (const id of ids) {
      if (id === 'receipts-zip') continue;
      await visit('/?view=tools'); await page.selectOption('#toolReg', plot);
      await page.locator(`[data-tool="${id}"]`).click(); await page.waitForTimeout(600); await settle();
      await page.keyboard.press('Escape'); await page.waitForTimeout(100);
    }
    await page.screenshot({path: path.join(root, 'roman-urdu-last.png')});
    await visit('/'); await page.screenshot({path: path.join(root, 'roman-urdu-overview.png')});
    await visit('/?view=tools'); await page.screenshot({path: path.join(root, 'roman-urdu-tools.png'), fullPage: true});
    assert.deepEqual(errors, [], 'no page errors in Roman Urdu');
  } finally { await browser.close(); }

  // the owner's data is not screen text: drop what is only synthetic data
  // seeded category names are the owner's own data too (editable, stored in the books), like "Material › Cement"
  const SEEDED = /\b(Water bill|Other|Material|Labour|Excavation|Registry|Government Fees|Professional Fees|Utilities|Water|Security|Office|Commission|Home|Salary|Education|Transport|Food|Machinery|Miscellaneous|Household|Groceries|Hostel|Medical|Maintenance|Personal|Cement|Steel|Sand|Crush|Bricks|Electricity|Gas|Internet)\b/g;
  // dates, money and sizes are values; "1110 · Cash in Hand" is an account of the chart of accounts (its name is data)
  const VALUES = /\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*( \d{4})?\b|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b|-?Rs [\d,]+|\b\d+(\.\d+)? ?(KB|MB|GB)\b|^\d{4} · .*$/g;
  const left = [...seen].filter(s => s.replace(/Zq[\w ]*/g, '').replace(VALUES, '').replace(SEEDED, '').replace(/[^A-Za-z]+/g, '').length > 1).sort();
  if (harvest) { fs.writeFileSync(harvest, JSON.stringify(left, null, 1)); console.log(`HARVEST ${left.length} strings -> ${harvest}`); return; }
  assert.deepEqual(left, [], `English left on Roman Urdu screens:\n${left.join('\n')}`);
  console.log('PASS every screen, menu and tool in Roman Urdu, no English left, owner data untouched');
}
run().catch(e => { console.error(e); process.exit(1); });
