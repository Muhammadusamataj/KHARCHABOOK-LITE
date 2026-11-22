'use strict';
// F6 audit log view: read-only over existing recorded history (disposable server only).
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);

const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
fs.mkdirSync(root, { recursive: true });

async function api(route, body) {
  const response = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'X-KB': '1', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const text = await response.text();
  let json;
  try { json = text ? JSON.parse(text) : null; } catch { json = { raw: text }; }
  if (!response.ok) assert.fail(route + ' HTTP ' + response.status + ' ' + text);
  return json;
}

async function shot(page, name) {
  await page.screenshot({ path: path.join(root, name), animations: 'disabled', fullPage: true });
}

async function run() {
  const info = await api('info');
  assert.equal(info.db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', { name: 'Synthetic Audit Plot', type: 'plot', opening: 0 })).id;
  await api('expenses', { ledger_id: plot, date: '2026-11-10', voucher: 'A1', description: 'Cement audit sample', amount: 1200, category: 'Material' });
  await api('expenses', { ledger_id: plot, date: '2026-11-11', voucher: 'A2', description: 'Steel audit sample', amount: 3400, category: 'Material' });
  const beforeLog = await api('accounting/audit-log');
  const beforeCount = beforeLog.count;
  assert(beforeCount >= 2, 'expected recorded history events');

  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, reducedMotion: 'reduce' });
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));

    await page.goto(base + '/?view=accounting&section=audit-log');
    await page.getByRole('heading', { name: /Accounts/i }).waitFor();
    await page.getByText('Read-only activity record.').waitFor();
    await page.locator('.qp-audit-log .ac-table, .qp-audit-log .tbl').first().waitFor();
    const bodyText = await page.locator('.qp-audit-log').innerText();
    assert.match(bodyText, /Cement audit sample|Steel audit sample|expense/i);
    await shot(page, 'audit-log-view.png');

    // filter by search term (read-only)
    await page.fill('#acQ', 'Cement audit sample');
    await page.getByRole('button', { name: 'Apply' }).click();
    await page.getByText('Cement audit sample').waitFor();
    const filteredText = await page.locator('.qp-audit-log').innerText();
    assert.match(filteredText, /Cement audit sample/);
    await shot(page, 'audit-log-filter.png');

    assert.deepEqual(errors, [], 'page errors: ' + errors.join(' | '));
  } finally {
    await browser.close();
  }

  const afterLog = await api('accounting/audit-log');
  assert.equal(afterLog.count, beforeCount, 'viewing audit log must not create history');
  const ledger = await api('ledger/' + plot);
  assert.equal((ledger.items || []).length, 2, 'existing data unchanged');
  console.log('PASS Edge Audit log view: read-only over existing history, filters, no mutation');
}

run().catch(e => { console.error(e); process.exit(1); });
