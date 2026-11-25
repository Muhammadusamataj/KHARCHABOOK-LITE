const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const evidence = process.env.QP_IMAGES;

async function api(route, body) {
  const response = await fetch(base + '/api/' + route, {
    method: body ? 'POST' : 'GET',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: body ? JSON.stringify(body) : undefined,
  });
  assert(response.ok, route + ': HTTP ' + response.status);
  return response.json();
}

// Playwright click can scroll an overflow:hidden element into view. Use a
// real wheel gesture and check the viewport before clicking any lower control.
async function scrollByWheel(page, body) {
  const {x, y, width, height} = await body.boundingBox();
  await page.mouse.move(x + width / 2, Math.min(y + height / 2, page.viewportSize().height - 35));
  await page.mouse.wheel(0, 1500);
  return body.evaluate(el => new Promise(resolve => setTimeout(() => resolve(el.scrollTop), 250)));
}

function inView(locator) {
  return locator.evaluate(el => {
    const r = el.getBoundingClientRect();
    const visible = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return r.width > 0 && r.height > 0 && r.top >= 0 && r.bottom <= innerHeight &&
      (visible === el || el.contains(visible));
  });
}

async function main() {
  assert.equal(process.env.QP_DISPOSABLE, '1');
  assert.match(base, /^http:\/\/127[.]0[.]0[.]1:\d+$/);
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const {id} = await api('ledgers', {name: 'Synthetic General', type: 'general', opening: 1000});
  const entry = await api('expenses', {
    ledger_id: id, date: '2026-11-16', voucher: 'V8', description: 'Synthetic supplies',
    amount: 700, category: 'Material', supplier: {
      name: 'Example Shop', contact: 'Example Contact', mobile: '03001234567', address: 'Example road',
      market: 'Example market', notes: 'Example notes',
    },
  });
  const before = await api('ledger/' + id);
  const browser = await chromium.launch({channel: 'msedge', headless: true});
  const failures = [];
  try {
    for (const [width, height, colorScheme] of [[1280, 720, 'light'], [1024, 600, 'dark']]) {
      const page = await browser.newPage({viewport: {width, height}, colorScheme, reducedMotion: 'reduce'});
      await page.goto(base + '/?view=ledger&id=' + id);
      const row = page.locator(`tr[data-id="${entry.id}"]`);
      await row.locator('[data-preview]').click();
      const preview = page.getByRole('dialog', {name: 'Entry Preview'});
      const previewBody = preview.locator('.sheet-body');
      const previewClose = preview.locator('.sheet-foot [data-close]');
      await preview.waitFor();
      const initialVisible = await inView(previewClose);
      const canScroll = await scrollByWheel(page, previewBody);
      await page.screenshot({path: path.join(evidence, `preview-${width}.png`)});
      if (!initialVisible || canScroll <= 0 || !(await inView(previewClose))) {
        failures.push(`Preview at ${width}×${height}: Close visible on open=${initialVisible}, wheel scrollTop=${canScroll}`);
        await preview.locator('.sheet-head [data-close]').click();
      } else {
        await previewBody.focus();
        await page.keyboard.press('Home');
        await page.waitForFunction(el => el.scrollTop === 0, await previewBody.elementHandle());
        await page.keyboard.press('End');
        await page.waitForFunction(el => el.scrollTop > 0, await previewBody.elementHandle());
        assert(await inView(preview.getByRole('heading', {name: 'Change history'})));
        await previewClose.click();
      }
      await preview.waitFor({state: 'detached'});
      await page.locator('[data-action="add"]').first().click();
      const form = page.getByRole('dialog', {name: 'New Expense'});
      await form.waitFor();
      const amount = form.getByLabel('Amount (Rs)', {exact: true});
      const save = form.getByRole('button', {name: 'Save', exact: true});
      const cancel = form.getByRole('button', {name: 'Cancel', exact: true});
      const initialFields = (await inView(amount)) && (await inView(save)) && (await inView(cancel));
      const formScroll = await scrollByWheel(page, form.locator('.sheet-body'));
      await page.screenshot({path: path.join(evidence, `general-form-${width}.png`)});
      if (!initialFields || formScroll <= 0 || !(await inView(save)) || !(await inView(cancel))) {
        failures.push(`General form at ${width}×${height}: top fields and footer visible=${initialFields}, wheel scrollTop=${formScroll}`);
        await form.locator('.sheet-head [data-close]').click();
      } else {
        await form.locator('#exSupplierDetails summary').click();
        assert(await form.getByLabel('Supplier or shop').isEditable());
        assert(await form.getByLabel('Category', {exact: true}).isEditable());
        assert(await form.getByLabel('Voucher', {exact: true}).isEditable());
        await amount.fill('321.75');
        assert.equal(await amount.inputValue(), '321.75');
        await cancel.click();
      }
      await form.waitFor({state: 'detached'});
      await page.close();
    }
    const after = await api('ledger/' + id);
    assert.deepEqual(after, before);
    assert.equal(failures.length, 0, failures.join('\n'));
    console.log('PASS Entry Preview mouse/keyboard scroll, visible Close, General amount and other inputs, pinned Save/Cancel, unchanged ledger');
  } finally {
    await browser.close();
  }
}
fs.mkdirSync(evidence, {recursive: true});
main().catch(error => { console.error(error); process.exitCode = 1; });
