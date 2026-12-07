'use strict';
// Bulk actions (2.7.19): Tidy weak guess unticked, Dismiss selected, Receipt not required (+Undo); Needs Attention
// select several "No receipt attached" -> Receipt not required. Disposable server + fresh Edge profile.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b, m) => { const x = await fetch(base + '/api/' + r, {method: m || (b === undefined ? 'GET' : 'POST'), headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };
const shot = async (page, name, scheme) => { await page.emulateMedia({colorScheme: scheme}); await page.waitForTimeout(150); await page.screenshot({path: path.join(root, name), animations: 'disabled'}); };

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Plot 9', type: 'plot', opening: 0})).id;
  for (let i = 0; i < 3; i++) await api('expenses', {ledger_id: plot, date: `2026-11-0${i + 1}`, description: 'Zubair khata', amount: 1000 + i, category: 'Material'});
  await api('expenses', {ledger_id: plot, date: '2026-11-05', description: 'Zubair visit', amount: 500, category: 'Miscellaneous'});
  const z1 = await api('expenses', {ledger_id: plot, date: '2026-11-06', description: 'Stamp A', amount: 0, category: 'Registry'});
  const z2 = await api('expenses', {ledger_id: plot, date: '2026-11-07', description: 'Stamp B', amount: 0, category: 'Registry'});
  const l1 = await api('expenses', {ledger_id: plot, date: '2026-11-08', description: 'Labour cash week 1', amount: 30000, category: 'Labour'});
  const l2 = await api('expenses', {ledger_id: plot, date: '2026-11-09', description: 'Labour cash week 2', amount: 31000, category: 'Labour'});
  const l3 = await api('expenses', {ledger_id: plot, date: '2026-11-10', description: 'Labour cash week 3', amount: 32000, category: 'Labour'});
  const before = await api('ledger/' + plot);
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1280, height: 900}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    await page.goto(base + '/');
    await page.evaluate(() => window.KB.openTidy());
    const tidy = page.locator('.tidy-sheet');
    await tidy.locator('.tidy-row').first().waitFor();

    // 1) A weak guess (shared name only) is shown but NOT ticked.
    const weakRow = tidy.locator('.tidy-row', {hasText: 'Zubair visit'});
    assert.match(await weakRow.innerText(), /weak guess: similar to past zubair entries/);
    assert.equal(await weakRow.locator('[data-tidy-id]').isChecked(), false, 'weak guess left unticked');
    assert.equal(await weakRow.locator('[data-tidy-head]').inputValue(), 'Material');
    console.log('PASS weak head guess is shown, labelled and left unticked');

    // 2) Dismiss selected: two Rs 0 checks hidden together; nothing changed.
    await tidy.locator(`[data-tidy-check="zero:${z1.id}"]`).check();
    await tidy.locator(`[data-tidy-check="zero:${z2.id}"]`).check();
    await tidy.getByRole('button', {name: 'Dismiss selected (2)'}).click();
    await page.locator('#toasts').getByText('2 checks hidden').waitFor();
    assert.equal(await tidy.locator(`[data-key="zero:${z1.id}"]`).count(), 0);
    console.log('PASS Dismiss selected hides two checks at once');

    // 3) Receipt not required for two "No bill attached" checks, then Undo.
    await tidy.locator(`[data-tidy-check="receipt:${l1.id}"]`).check();
    await tidy.locator(`[data-tidy-check="receipt:${l2.id}"]`).check();
    await shot(page, 'tidy-bulk-light-1280.png', 'light');
    await tidy.getByRole('button', {name: 'Receipt not required (2)'}).click();
    await page.locator('#toasts').getByText(/2 entries marked “receipt not required”/).waitFor();
    await tidy.locator(`[data-tidy-check="receipt:${l3.id}"]`).waitFor();
    assert.equal(await tidy.locator(`[data-key="receipt:${l1.id}"]`).count(), 0, 'no longer flagged');
    await page.locator('#toasts').getByRole('button', {name: 'Undo'}).click();
    await tidy.locator(`[data-key="receipt:${l1.id}"]`).waitFor();
    console.log('PASS Receipt not required for two entries, Undo brings them back');
    await page.keyboard.press('Escape');

    // 4) Needs Attention: select all entries without a receipt -> Receipt not required.
    await page.goto(base + '/?view=ledger&id=' + plot);
    await page.locator('#tbody').waitFor({state: 'attached'});
    await page.evaluate(id => { document.querySelector('[data-action="ledger-menu"]').click(); }, plot);
    await page.getByRole('menuitem', {name: 'Needs Attention'}).click();
    const na = page.getByRole('dialog', {name: 'Needs Attention'});
    await na.locator('#naBulk').waitFor();
    const boxes = na.locator('[data-na-missing-receipt]');
    const n = await boxes.count();
    assert.ok(n >= 3, 'each entry without a receipt can be ticked, got ' + n);
    await na.locator('#naAll').check();
    await na.getByRole('button', {name: `Receipt not required (${n})`}).click();
    await page.locator('#toasts').getByText(new RegExp(`${n} entries marked “receipt not required”`)).waitFor();
    await page.getByRole('dialog', {name: 'Needs Attention'}).waitFor();
    assert.equal(await boxes.count(), 0, 'none left without a receipt');
    await shot(page, 'needs-attention-bulk-dark-1280.png', 'dark');
    assert.deepEqual(await api('ledger/' + plot), before, 'no entry, amount or date changed');
    await page.keyboard.press('Escape');
    const single = (await api('ledgers', {name:'Single receipt check', type:'general', opening:0})).id;
    const expense = await api('expenses', {ledger_id:single, date:'2026-11-11', description:'One missing receipt', amount:500});
    await page.goto(base + '/?view=ledger&id=' + single);
    await page.locator('#tbody').waitFor({state:'attached'});
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name:'Needs Attention'}).click();
    await na.locator('#naAll').waitFor({timeout:5000});
    await na.locator('#naAll').check();
    assert.deepEqual(await na.locator('[data-na-id]:checked').evaluateAll(rows => rows.map(r => r.dataset.naId)), [expense.id]);
    // UI audit 2026-12-02: each checkbox sits in one group with its own entry and that entry's actions,
    // beside the entry (it used to wrap onto the previous entry's action line).
    const groups = await na.locator('#attentionRows .na-item').evaluateAll(items => items.map(item => {
      const box = item.querySelector('[data-na-id]').getBoundingClientRect(), entry = item.querySelector('.m-row').getBoundingClientRect();
      return {id: item.querySelector('[data-na-id]').dataset.naId, actions: [...item.querySelectorAll('.na-actions button')].map(b => b.textContent),
        beside: box.right <= entry.left + 1 && box.top < entry.bottom && box.bottom > entry.top};
    }));
    assert.deepEqual(groups, [{id: expense.id, actions: ['Add receipt', 'Mark receipt not required'], beside: true}]);
    await na.locator('#attentionKind').selectOption('Possible Duplicates');
    await na.locator('#naAll').waitFor({state:'hidden'});
    await na.locator('#attentionKind').selectOption('Missing Receipts');
    assert.equal(await na.locator('#naAll').isChecked(), false, 'changing filters clears selection');
    await na.locator('#naAll').check();
    await na.getByRole('button', {name:'Receipt not required (1)'}).click();
    await page.locator('#toasts').getByText(/1 entry marked “receipt not required”/).waitFor();
    await na.locator('#naAll').waitFor({state:'hidden'});
    await page.keyboard.press('Escape');
    const vouchers = (await api('ledgers', {name:'Missing voucher checks', type:'plot', opening:0})).id;
    const voucherIds = [];
    for (let i = 0; i < 11; i++){
      const row = await api('expenses', {ledger_id:vouchers, date:'2026-11-12', description:`Voucher check ${i}`, amount:600+i});
      voucherIds.push(row.id);
    }
    await api('receipt-policy?ledger=' + vouchers, {ids:voucherIds, not_required:true}, 'PUT');
    await page.goto(base + '/?view=ledger&id=' + vouchers);
    await page.locator('#tbody').waitFor({state:'attached'});
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name:'Needs Attention'}).click();
    await na.locator('#attentionKind').selectOption('No Voucher');
    await na.getByRole('checkbox', {name:'Select all shown'}).check();
    await na.getByText('11 selected', {exact:true}).waitFor();
    assert.deepEqual(await na.locator('[data-na-id]:checked').evaluateAll(rows => rows.map(r => r.dataset.naId).sort()),
      voucherIds.sort(), 'only the current register’s visible rows are selected');
    assert.equal(await na.locator('#naNoBill').isVisible(), false, 'voucher-only checks do not offer a receipt action');
    await na.locator('[data-na-id]').first().uncheck();
    assert.equal(await na.locator('#naAll').evaluate(box => box.indeterminate), true);
    await na.getByText('10 selected', {exact:true}).waitFor();
    assert.deepEqual(errors, []);
    console.log('PASS Needs Attention: select all without a receipt -> Receipt not required; entries unchanged');
  } finally { await browser.close(); }
}
run().then(() => console.log('PASS tidy + needs attention bulk actions'), x => { console.error(x); process.exit(1); });
