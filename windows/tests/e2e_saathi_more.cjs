'use strict';
// Books Assistant 2026-12-09, in the real screen on disposable data with no cloud key:
// a question is answered from the books (nothing drafted), a weekly check, a purchase that offers the last rate,
// a save, and "Ye save wapas karo" -> "Haan, wapas karo" puts the books back exactly as they were.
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
  const {id} = await api('ledgers', {type: 'plot', name: 'Disposable Assistant Plot'});
  await api('expenses', {ledger_id: id, description: 'Cement 100 bags', amount: 145000, qty: 100, unit: 'bag',
                         date: '2026-11-03', category: 'Material', subcategory: 'Cement'});

  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    for (const viewport of [{width: 390, height: 844}, {width: 1366, height: 860}]) {   // phone first: the desktop run saves
      const page = await browser.newPage({viewport});
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(base + '/?view=ledger&id=' + id);
      await page.locator('[data-action="saathi"]:visible').first().click();
      const d = page.getByRole('dialog', {name: 'Books Assistant'});
      await d.waitFor();
      const say = async text => { await d.locator('textarea').fill(text); await d.locator('textarea').press('Enter'); };

      await say('cement kitna bacha?');
      await d.locator('.saathi-msg.theirs', {hasText: 'Register mein 1 kharidari stock mein nahi aayi'}).waitFor();
      await d.getByText('aap ki kitaabon se').first().waitFor();
      assert.equal(await d.locator('.saathi-row').count(), 0, 'a question drafts nothing');

      await say('weekly check');
      await d.locator('.saathi-msg.theirs', {hasText: 'This week ('}).or(d.locator('.saathi-msg.theirs', {hasText: 'No entries this week'})).first().waitFor();
      const wide = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
      assert.equal(wide, false, `no sideways scroll at ${viewport.width}px`);
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, `assistant-answers-${viewport.width}.png`)});
      if (viewport.width < 800) {
        assert.deepEqual(errors, []);
        await page.close();
        continue;
      }

      await say('50 bori cement kharidi');
      const row = d.locator('.saathi-row', {hasText: 'Cement'});
      await row.getByText('Pichla rate 1450/bag').waitFor();
      await row.getByRole('button', {name: 'Wahi rate: Rs 72,500'}).click();
      const save = d.locator('[data-save]');
      await d.locator('.saathi-row.ok', {hasText: 'Cement'}).waitFor();
      await save.click();
      await page.getByText('Save ho gaya (', {exact: false}).waitFor();
      let state = await api('construction-stock?ledger=' + id);
      assert.equal(state.orders.length, 1, 'the purchase is in stock');

      await d.getByRole('button', {name: 'Ye save wapas karo'}).click();
      await d.locator('.saathi-msg.theirs', {hasText: 'Ye wapas hoga'}).waitFor();
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, 'assistant-undo-ask.png')});
      await d.getByRole('button', {name: 'Haan, wapas karo'}).click();
      await page.getByText('Wapas ho gaya. Nayi entries Recently Deleted mein hain.').waitFor();
      state = await api('construction-stock?ledger=' + id);
      assert.equal(state.orders.length, 0, 'the purchase is out of stock again');
      assert.equal(await d.getByRole('button', {name: 'Haan, wapas karo'}).count(), 0);
      assert.equal(await d.getByRole('button', {name: 'Ye save wapas karo'}).count(), 0, 'nothing left to undo');
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, 'assistant-undone.png')});

      // a bill photo (drawn here, read by Windows OCR on the server) becomes draft lines; saving attaches the photo
      const png = await page.evaluate(() => {
        const c = document.createElement('canvas'); c.width = 640; c.height = 420;
        const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 640, 420); g.fillStyle = '#000';
        [['bold 28px Arial', 'AL-MADINA TRADERS'], ['24px Arial', 'Bill No: 77'], ['24px Arial', 'Date: 05/12/2026'],
         ['24px Arial', 'Cement 50 bags  @1450   72,500'], ['24px Arial', 'Steel 2 ton  235,000  470,000'],
         ['bold 28px Arial', 'GRAND TOTAL     Rs  542,500']].forEach(([font, line], n) => { g.font = font; g.fillText(line, 24, 50 + n * 56); });
        return c.toDataURL('image/png').split(',')[1];
      });
      await d.locator('[data-bill-file]').setInputFiles({name: 'bill.png', mimeType: 'image/png', buffer: Buffer.from(png, 'base64')});
      await d.locator('.saathi-msg.theirs', {hasText: 'Bill parha: AL-MADINA TRADERS'}).waitFor({timeout: 60000});
      await d.locator('.saathi-row.ok', {hasText: 'Steel'}).waitFor();
      await page.screenshot({path: path.join(process.env.QP_EVIDENCE_DIR, 'assistant-bill.png')});
      await save.click();
      await page.getByText('Bill ki photo entry ke saath lag gayi.').waitFor();
      const items = (await api('ledger/' + id)).items.filter(e => e.voucher === '77');
      assert.equal(items.length, 2, 'two entries from the bill');
      const photos = await Promise.all(items.map(e => api('expense/' + encodeURIComponent(e.id) + '/attachments')));
      assert.equal(photos.flatMap(p => p.items).length, 1, 'the photo is attached once');
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally {
    await browser.close();
  }
  console.log('PASS e2e_saathi_more');
}

run().catch(error => { console.error(error); process.exit(1); });
