'use strict';
// 2.9.2 All Tools: every capability in one searchable page, the Reports library, the "New in this update" card,
// quiet lines for empty Overview panels, and Rate summary one click from the plot's Construction menu.
// Every tool on the page is opened once on a disposable plot register: it must open something and throw no error.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Synthetic Plot 7', type: 'plot', opening: 0})).id;
  const home = (await api('ledgers', {name: 'Synthetic Home', type: 'general', opening: 0})).id;
  await api('expenses', {ledger_id: plot, date: '2026-11-01', description: 'Cement 50 bags', amount: 62500, category: 'Material'});
  await api('expenses', {ledger_id: home, date: '2026-11-02', description: 'Groceries', amount: 4000, category: 'Food'});
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1366, height: 800}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(20000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    // 2.9.3: a screen that asks the server for a wrong address ("Not found") fails here too
    page.on('response', r => { if (r.status() === 404 && r.url().includes('/api/')) errors.push('404 ' + r.url()); });
    page.on('dialog', d => d.dismiss());

    // Overview: "New in this update" card and quiet lines
    await page.goto(base + '/');
    await page.locator('#whatsNew').waitFor();
    assert.match(await page.locator('#whatsNew').innerText(), /Rate summary[\s\S]*Weekly report/);
    assert.ok(await page.locator('#budgetAlertsQuiet').isVisible(), 'budget alerts say all clear instead of vanishing');
    assert.ok(await page.locator('#phoneAttentionQuiet').isVisible(), 'phone panel says nothing is stuck instead of vanishing');
    await page.screenshot({path: path.join(root, 'overview-whats-new.png')});
    await page.locator('#wnClose').click();
    await page.reload(); await page.locator('#budgetAlertsQuiet').waitFor();
    assert.equal(await page.locator('#whatsNew').count(), 0, 'closed card stays closed');

    // Sidebar entry and the page
    await page.locator('.side-item[data-go="tools"]').click();
    await page.locator('#toolGroups').waitFor();
    const groups = await page.locator('.tool-group h2').allInnerTexts();
    assert.deepEqual(groups, ['Entries & registers', 'Plot & construction', 'Reports', 'Accounts & money owed', 'Checks & clean-up', 'Phone, backup & safety']);
    const ids = await page.locator('#toolGroups [data-tool]').evaluateAll(xs => xs.map(x => x.dataset.tool));
    const catalog = await page.evaluate(() => window.KB.TOOLS.map(t => t.id));
    assert.deepEqual(ids, catalog, 'every tool in the list is on the page (local app)');
    await page.screenshot({path: path.join(root, 'all-tools.png'), fullPage: true});
    await page.fill('#toolQ', 'rate');
    const shown = await page.locator('#toolGroups [data-tool]:visible').allInnerTexts();
    assert.ok(shown.some(s => /Rate summary/.test(s)), 'search "rate" finds Rate summary');
    assert.ok(shown.length < ids.length);
    await page.fill('#toolQ', 'zzzz-no-such-tool');
    assert.ok(await page.locator('#toolNone').isVisible());

    // Plot-only tools are greyed for a general register
    await page.fill('#toolQ', '');
    await page.selectOption('#toolReg', home);
    await page.locator('[data-tool="stock"].off').waitFor();
    await page.selectOption('#toolReg', plot);
    await page.locator('[data-tool="stock"]:not(.off)').waitFor();

    // Every tool opens something without an error
    const skip = new Set(['receipts-zip']);   // a download, checked elsewhere
    for (const id of ids) {
      if (skip.has(id)) continue;
      await page.goto(base + '/?view=tools'); await page.locator('#toolGroups').waitFor();
      await page.selectOption('#toolReg', plot);
      await page.locator('#toolGroups').waitFor();
      const before = page.url();
      await page.locator(`[data-tool="${id}"]`).click();
      await page.waitForFunction(b => location.href !== b || document.querySelector('#layer .scrim, .sheet, .menu, [role=dialog]'), before, {timeout: 15000})
        .catch(() => { throw new Error(`tool ${id} opened nothing`); });
      await page.waitForTimeout(150);
      assert.deepEqual(errors, [], `no page error after opening ${id}`);
      await page.keyboard.press('Escape');
    }

    // 2.9.5 regression: an account sheet must open from All Tools even when its register is already open
    // (the sheet used to return silently because the All Tools page has no register id in the address).
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('#view tbody tr').first().waitFor();
    await page.locator('.side-item[data-go="tools"]').click();
    await page.locator('#toolGroups').waitFor();
    await page.selectOption('#toolReg', plot);
    await page.locator('[data-tool="payables"]').click();
    await page.getByRole('dialog', {name: 'Payables', exact: true}).waitFor();
    await page.keyboard.press('Escape');
    assert.deepEqual(errors, [], 'no page error after opening Payables from All Tools on its own register');

    // Rate summary: the Construction menu opens the stock sheet at the rates
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('[data-action="register-work-menu"]').click();
    await page.locator('.menu [data-action="construction-rates"]').click();
    await page.locator('#csRates').waitFor();
    assert.equal(await page.evaluate(() => document.activeElement?.id), 'csRates', 'rate summary heading has focus');

    // Reports page: library of every report above the statement builder
    await page.goto(base + '/?view=report&id=' + plot);
    await page.locator('.report-library').waitFor();
    const reports = await page.locator('.report-library [data-tool]').evaluateAll(xs => xs.map(x => x.dataset.tool));
    for (const r of ['rates', 'weekly', 'project-report', 'budget', 'payables', 'party-ledger', 'profit-loss', 'pages']) assert.ok(reports.includes(r), `report ${r} in the library`);
    await page.screenshot({path: path.join(root, 'reports-library.png')});
    await page.locator('.report-library [data-tool="weekly"]').click();
    await page.waitForURL(/view=weekly/);
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
  console.log('PASS All Tools page, search, plot-only greying, every tool opens, Rate summary shortcut, Reports library, New card, quiet lines');
}
run().catch(e => { console.error(e); process.exit(1); });
