'use strict';
// Fixes from the 2026-11-27 code review, checked on the real screens with disposable data:
// numeric voucher chip searches the voucher (not an amount), an update notice never pushes away an Undo toast,
// the AI settings page has its subtitle, and the dark-mode warning tag is readable.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
async function api(route, body) {
  const r = await fetch(base + '/api/' + route, {method: body === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  assert.ok(r.ok, route + ' HTTP ' + r.status + (r.ok ? '' : ' ' + await r.text()));
  return r.json();
}
const contrast = (a, b) => {
  const lum = c => { const [r, g, b] = c.match(/\d+(\.\d+)?/g).slice(0, 3).map(Number).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05);
};

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Review Plot', type: 'plot', opening: 0})).id;
  await api('expenses', {ledger_id: plot, date: '2026-11-01', description: 'Cement bags', amount: 9000, voucher: '45'});
  await api('expenses', {ledger_id: plot, date: '2026-11-02', description: 'Tea for labour', amount: 45, voucher: 'V2'});
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1280, height: 900}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', e => errors.push(String(e)));

    // 1. Voucher chip "45" shows voucher 45, not the Rs 45 entry.
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('.vchip[data-vfilter="45"]').click();
    assert.equal(await page.locator('#q').inputValue(), 'voucher:45');
    await page.waitForFunction(() => document.querySelectorAll('#tbody tr[data-id]').length === 1);
    assert.match(await page.locator('#tbody tr[data-id]').innerText(), /Cement bags/);

    // 2. Toast groups: an update notice and an Undo can be shown together; a new Undo replaces only the old Undo.
    await page.evaluate(() => {
      window.KB.toast({text: 'Entry deleted', action: 'Undo', duration: 30000, onAction: () => {}});
      window.KB.toast({text: 'Update 9.9.9 is downloaded and verified', action: 'Install…', group: 'update', duration: 30000, onAction: () => {}});
    });
    await page.waitForTimeout(300);
    const toasts = () => page.locator('#toasts .toast:not(.out)').allInnerTexts();
    let t = await toasts();
    assert.ok(t.some(x => /Entry deleted/.test(x)) && t.some(x => /Update 9\.9\.9/.test(x)), 'the update notice did not push away Undo: ' + t.join(' | '));
    await page.evaluate(() => window.KB.toast({text: 'Second entry deleted', action: 'Undo', duration: 30000, onAction: () => {}}));
    await page.waitForTimeout(300);
    t = await toasts();
    assert.ok(!t.some(x => /^Entry deleted/.test(x.trim())) && t.some(x => /Second entry deleted/.test(x)) && t.some(x => /Update 9\.9\.9/.test(x)), 'same group replaced, other kept: ' + t.join(' | '));
    await page.screenshot({path: path.join(root, 'toast-groups.png'), animations: 'disabled'});

    // 3. AI settings page has its subtitle.
    await page.goto(base + '/?view=settings&section=ai');
    await page.getByText('Recommended for this PC').waitFor();
    assert.match(await page.locator('body').innerText(), /An optional AI on this PC, or on your own AI server, that explains how Diwan-e-Hisaab works/);

    // 4. Dark mode: the warning tag reads at 4.5:1 or better.
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.evaluate(() => { window.KB.setTheme('dark'); const s = document.createElement('span'); s.className = 'tag warn'; s.id = 'warnProbe'; s.textContent = 'Needs review'; document.body.appendChild(s); });
    await page.waitForTimeout(400);   // theme transition
    const [fg, bg] = await page.evaluate(() => {
      const el = document.getElementById('warnProbe'); const cs = getComputedStyle(el);
      let node = el, back = 'rgba(0, 0, 0, 0)';
      while (node && /rgba\(0, 0, 0, 0\)|transparent/.test(back)) { back = getComputedStyle(node).backgroundColor; node = node.parentElement; }
      return [cs.color, getComputedStyle(document.querySelector('.view, main, body')).backgroundColor === 'rgba(0, 0, 0, 0)' ? getComputedStyle(document.body).backgroundColor : getComputedStyle(document.querySelector('.view, main, body')).backgroundColor];
    });
    const ratio = contrast(fg, bg);
    assert.ok(ratio >= 4.5, `dark warning tag contrast ${ratio.toFixed(2)} (${fg} on ${bg})`);
    assert.deepEqual(errors, []);
    console.log(`PASS review fixes: voucher chip, toast groups, AI subtitle, dark warning tag ${ratio.toFixed(1)}:1`);
  } finally { await browser.close(); }
}
run().catch(e => { console.error(e); process.exit(1); });
