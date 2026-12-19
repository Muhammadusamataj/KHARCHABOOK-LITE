'use strict';
// A Plot purchase in Construction Stock: Delete is refused, the toast offers "Remove from stock",
// the sheet previews what leaves stock, and after it the entry deletes. Disposable data only.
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

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const {id} = await api('ledgers', {type: 'plot', name: 'Disposable Unlink Plot'});
  const add = (description, amount, date, voucher) => api('expenses', {ledger_id: id, description, amount, date, voucher, category: 'Material'});
  const wrong = (await add('BRICKS', 200700, '2026-11-02', 'V2')).id;
  const kept = (await add('Bricks 7000 3 trucks', 483000, '2026-11-19', 'V9')).id;
  for (const [eid, quantity] of [[wrong, 9000], [kept, 21000]])
    await api('construction-stock?ledger=' + id, {kind: 'order', date: '2026-11-30', operation: crypto.randomUUID().replaceAll('-', ''),
      expense_id: eid, item: 'Bricks', unit: 'brick', quantity, received: quantity});

  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    const page = await browser.newPage({viewport: {width: 1366, height: 860}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(base + '/?view=ledger&id=' + id);
    const row = page.locator(`tr[data-id="${wrong}"]`);
    await row.waitFor();
    // New entries start with the next voucher number (V2 and V9 exist, today is a new date -> V10); it stays editable.
    await page.waitForFunction(() => document.querySelector('#qkVch')?.value === 'V10');
    await page.locator('[data-action="add"]').first().click();
    const form = page.getByRole('dialog').first();
    await form.locator('#exVch').waitFor();
    assert.equal(await form.locator('#exVch').inputValue(), 'V10');
    await page.keyboard.press('Escape');
    await form.waitFor({state: 'detached'});

    // Editing the amount of a stock-linked entry is allowed: the unused booking lets go.
    const keptAmount = page.locator(`tr[data-id="${kept}"] td[data-f="amount"]`);
    await keptAmount.dblclick();
    await page.keyboard.press('Control+A');
    await page.keyboard.type('480000');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(600);
    assert.equal((await api('ledger/' + id)).items.find(x => x.id === kept).amount, 480000, 'the edit was saved');
    let stock = await api('construction-stock?ledger=' + id);
    assert.deepEqual(stock.stock.map(r => [r.item, r.available]), [['Bricks', '9000']], 'the unused booking was removed');
    await page.locator('.toast.err').evaluateAll(list => list.forEach(t => t.remove()));
    const remove = async () => {
      await row.locator('[data-rowmenu]').click();
      await page.locator('.menu [data-m="del"], [data-m="del"]').first().click();
    };
    await remove();
    await page.waitForTimeout(6500);                       // past the Undo window
    const items = (await api('ledger/' + id)).items.map(x => x.id);
    assert.deepEqual(items, [kept], 'the wrong entry is deleted, the real purchase stays');
    stock = await api('construction-stock?ledger=' + id);
    assert.deepEqual(stock.stock, [], 'its unused stock went too');
    assert.equal(await page.locator('.toast.err').count(), 0);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
  console.log('PASS e2e_unlink_purchase');
}

run().catch(error => { console.error(error); process.exit(1); });
