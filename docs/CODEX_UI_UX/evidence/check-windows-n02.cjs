const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const root = process.env.QP_URL;
assert.ok(/^http:\/\/127\.0\.0\.1:\d+$/.test(root) && process.env.QP_DISPOSABLE === '1');
const dest = process.env.KB_N02_IMAGES;
assert.ok(dest);
fs.mkdirSync(dest, { recursive: true });
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const receipt = fs.readFileSync(process.env.KB_N02_RECEIPT);

async function api(endpoint, json) {
  const response = await fetch(root + '/api/' + endpoint, {
    method: json ? 'POST' : 'GET',
    headers: { 'Content-Type': 'application/json', 'X-KB': '1' },
    body: json ? JSON.stringify(json) : undefined,
  });
  assert.ok(response.ok, endpoint + ': ' + response.status);
  return response.json();
}

const testResults = [];
async function check(page, key, selector, expected, run, capture = false) {
  let actual = null, status = 'PASS', error = null;
  try {
    actual = await run();
    if (!actual.ok) status = 'FAIL';
  } catch (problem) {
    status = 'FAIL';
    error = problem.message.split('\n')[0];
  }
  let image = null;
  if (capture || status === 'FAIL') {
    image = key + '.png';
    await page.screenshot({ path: path.join(dest, image), animations: 'disabled', timeout: 8000 });
  }
  const record = { key, selector, expected, status, actual, error, image };
  testResults.push(record);
  console.log(JSON.stringify(record));
}

function keyboardPaint(element) {
  const css = getComputedStyle(element);
  return { focused: document.activeElement === element, focusVisible: element.matches(':focus-visible'),
    outline: css.outlineStyle, outlineWidth: css.outlineWidth, outlineColor: css.outlineColor };
}

function sheetGeometry(sheet) {
  const record = element => {
    const rect = element.getBoundingClientRect();
    return { left: Math.round(rect.left), right: Math.round(rect.right), top: Math.round(rect.top),
      bottom: Math.round(rect.bottom), horizontalTextOverflow: element.scrollWidth > element.clientWidth };
  };
  function rgba(css) {
    const numbers = css.match(/[\d.]+/g)?.map(Number);
    return numbers?.length >= 3 ? [numbers[0], numbers[1], numbers[2], numbers[3] ?? 1] : null;
  }
  function blend(a, b) {
    return a.slice(0, 3).map((x, i) => x * a[3] + b[i] * (1 - a[3])).concat(1);
  }
  const luma = value => value.slice(0, 3).map(x => x / 255)
    .map(x => x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)
    .reduce((sum, x, i) => sum + x * [0.2126, 0.7152, 0.0722][i], 0);
  const contrast = node => {
    const layers = [];
    for (let p = node; p; p = p.parentElement) {
      const css = getComputedStyle(p);
      if (css.backgroundImage !== 'none' || css.opacity !== '1') return null;
      const background = rgba(css.backgroundColor);
      if (background) layers.unshift(background);
      if (background?.[3] === 1) break;
    }
    const ink = rgba(getComputedStyle(node).color);
    if (!ink) return null;
    const bg = layers.reduce((base, layer) => blend(layer, base), [255, 255, 255, 1]);
    const values = [luma(blend(ink, bg)), luma(bg)].sort((a, b) => a - b);
    return +((values[1] + 0.05) / (values[0] + 0.05)).toFixed(2);
  };
  return { viewport: { width: innerWidth, height: innerHeight }, documentWidth: document.documentElement.scrollWidth,
    sheet: record(sheet), active: document.activeElement.id,
    targets: ['#exDesc', '#exAmt', '#exAgain', '#exSave', '.sheet-foot [data-close]'].map(selector => {
      const element = sheet.querySelector(selector);
      return { selector, ...record(element), contrast: contrast(element) };
    }) };
}

async function main() {
  const ledgers = {};
  for (const type of ['plot', 'general']) {
    ledgers[type] = await api('ledgers', { name: 'N02 synthetic ' + type + ' / long register caption for wrapping', type, opening: 0 });
    await api('expenses', { ledger_id: ledgers[type].id, description: 'Synthetic original ' + type + ' / deliberately long material description to exercise wrapping', amount: 9876543, date: '2026-11-10', voucher: 'AUDIT-001' });
  }
  const browser = await chromium.launch();
  try {
    for (const [type, ledger] of Object.entries(ledgers)) {
      const target = root + '/?view=ledger&id=' + encodeURIComponent(ledger.id);
      for (const colorScheme of ['light', 'dark']) {
        for (const width of [480, 768, 1280, 1440]) {
          const key = type + '-' + colorScheme + '-' + width;
          const page = await browser.newPage({ viewport: { width, height: 800 }, colorScheme, reducedMotion: 'reduce' });
          page.setDefaultTimeout(7000);
          const dialog = page.locator('form.sheet[role=dialog]').filter({ has: page.locator('#exDesc') });
          const opener = page.locator('.qp-register-heading [data-action=add]:visible');
          const tools = page.locator('.qp-register-heading [data-action=ledger-menu]:visible');
          await page.goto(target);
          await opener.waitFor();

          await check(page, key + '-layout', '.qp-register-heading, form.sheet, #exAgain, #exSave, .sheet-foot [data-close]',
            'Register and expense sheet stay within viewport; Save and Cancel can be scrolled into view without horizontal clipping; sampled text contrast ≥ 4.5; keyboard opener shows focus and lands on description.', async () => {
              const registerWidth = await page.evaluate(() => document.documentElement.scrollWidth);
              await opener.focus();
              const focus = await opener.evaluate(keyboardPaint);
              await page.keyboard.press('Enter');
              await dialog.waitFor();
              await dialog.evaluate(async element => {
                const transitions = element.getAnimations({ subtree: true }).filter(x => Number.isFinite(x.effect?.getComputedTiming().endTime));
                await Promise.allSettled(transitions.map(x => x.finished));
              });
              const geometry = await dialog.evaluate(sheetGeometry);
              const actions = [];
              for (const selector of ['#exAgain', '#exSave', '.sheet-foot [data-close]']) {
                const button = dialog.locator(selector);
                await button.scrollIntoViewIfNeeded();
                actions.push(await button.evaluate(element => {
                  const rect = element.getBoundingClientRect(), hit = document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2);
                  return { text: element.textContent.trim(), within: rect.left >= 0 && rect.right <= innerWidth && rect.top >= 0 && rect.bottom <= innerHeight,
                    hit: hit === element || element.contains(hit) };
                }));
              }
              const clipped = geometry.targets.filter(x => x.horizontalTextOverflow).map(x => x.selector);
              const lowContrast = geometry.targets.filter(x => x.contrast !== null && x.contrast < 4.5).map(x => x.selector);
              return { ok: registerWidth <= width && geometry.documentWidth <= width && geometry.sheet.left >= 0 &&
                geometry.sheet.right <= width && focus.focusVisible && focus.outline !== 'none' && geometry.active === 'exDesc' &&
                actions.every(x => x.within && x.hit) && !clipped.length && !lowContrast.length,
                registerWidth, focus, geometry, actions, clipped, lowContrast };
            }, true);

          await check(page, key + '-escape', 'form.sheet #exDesc → Escape → .qp-register-heading [data-action=add]',
            'Escape closes expense dialog and restores focus to its opener.', async () => {
              await page.keyboard.press('Escape');
              await dialog.waitFor({ state: 'hidden' });
              const restored = await opener.evaluate(el => document.activeElement === el);
              return { ok: restored, closed: true, restored };
            });

          await check(page, key + '-tools', '[data-action=ledger-menu] → .menu .mi',
            'Keyboard opens Tools, first item takes focus, Down changes item, Escape returns focus, and only Plot shows Budget and Contractors.', async () => {
              await tools.focus();
              await page.keyboard.press('Enter');
              const menu = page.getByRole('menu');
              await menu.waitFor();
              await page.waitForFunction(() => document.activeElement.matches('.menu .mi'));
              const first = await page.evaluate(() => document.activeElement.dataset.m);
              await page.keyboard.press('ArrowDown');
              const second = await page.evaluate(() => document.activeElement.dataset.m);
              const keys = await menu.locator('.mi').evaluateAll(items => items.map(item => item.dataset.m || item.dataset.action));
              await page.keyboard.press('Escape');
              await menu.waitFor({ state: 'hidden' });
              const restored = await tools.evaluate(el => document.activeElement === el);
              return { ok: first === 'voucher' && second === 'import' && restored &&
                keys.includes('budget') === (type === 'plot') && keys.includes('contractors') === (type === 'plot'),
                first, second, restored, count: new Set(keys).size, keys };
            });

          if (width === 1280 && colorScheme === 'light') {
            const read = () => api('ledger/' + encodeURIComponent(ledger.id));
            await check(page, key + '-tab-loop', 'form.sheet tabbable controls, Tab, Shift+Tab',
              'Tab wraps from the final control to the first, and Shift+Tab wraps back to the final control.', async () => {
                await opener.click();
                await dialog.waitFor();
                const bounds = await dialog.evaluate(element => {
                  const focusables = [...element.querySelectorAll('input:not([type=hidden]),select,button,textarea,[tabindex]:not([tabindex="-1"])')]
                    .filter(item => !item.disabled && item.offsetParent !== null);
                  focusables.at(-1).focus();
                  return focusables.length;
                });
                const atBound = (position) => dialog.evaluate((element, where) => {
                  const focusables = [...element.querySelectorAll('input:not([type=hidden]),select,button,textarea,[tabindex]:not([tabindex="-1"])')]
                    .filter(item => !item.disabled && item.offsetParent !== null);
                  return document.activeElement === focusables.at(where);
                }, position);
                await page.keyboard.press('Tab');
                const wrappedForward = await atBound(0);
                await page.keyboard.press('Shift+Tab');
                const wrappedBackward = await atBound(-1);
                await page.keyboard.press('Escape');
                await dialog.waitFor({ state: 'hidden' });
                return { ok: wrappedForward && wrappedBackward, bounds, wrappedForward, wrappedBackward };
              });

            await check(page, key + '-cancel', '#exDesc, #exAmt, .sheet-foot [data-close]',
              'Cancel closes the filled form, returns focus and leaves the same saved entry IDs.', async () => {
                const before = (await read()).items.map(x => x.id);
                await opener.click();
                await dialog.locator('#exDesc').fill('N02 synthetic cancel ' + type);
                await dialog.locator('#exAmt').fill('87');
                await dialog.locator('.sheet-foot [data-close]').click();
                await dialog.waitFor({ state: 'hidden' });
                const after = (await read()).items.map(x => x.id);
                const restored = await opener.evaluate(el => document.activeElement === el);
                return { ok: JSON.stringify(before) === JSON.stringify(after) && restored, before: before.length, after: after.length, restored };
              });

            let saved;
            await check(page, key + '-save', '#exDesc, #exAmt, #exVch, [data-pick=files], #exSave',
              'Save posts one synthetic row to the selected register and attaches the unchanged receipt bytes, then closes the editor.', async () => {
                const before = (await read()).items.length;
                const description = 'N02 synthetic saved ' + type;
                await opener.click();
                await dialog.locator('#exDesc').fill(description);
                await dialog.locator('#exAmt').fill('91');
                await dialog.locator('#exVch').fill('AUDIT-002');
                await dialog.locator('[data-pick=files]').setInputFiles({ name: 'N02-synthetic-receipt.png', mimeType: 'image/png', buffer: receipt });
                await dialog.locator('.att-tile.pending').waitFor();
                await dialog.locator('#exSave').click();
                await page.locator('#tbody tr').filter({ hasText: description }).locator('[data-att]').waitFor();
                await dialog.waitFor({ state: 'hidden' });
                const after = (await read()).items;
                saved = after.find(x => x.description === description);
                const response = await api('expense/' + encodeURIComponent(saved.id) + '/attachments');
                const items = Array.isArray(response) ? response : response.items;
                const original = await fetch(root + '/api/attachment/' + encodeURIComponent(items[0].id));
                const servedHash = digest(Buffer.from(await original.arrayBuffer()));
                return { ok: after.length === before + 1 && saved.amount === 91 && items.length === 1 && original.ok && servedHash === digest(receipt),
                  before, after: after.length, amount: saved.amount, attachments: items.length, inputSha256: digest(receipt), servedSha256: servedHash };
              }, true);

            await check(page, key + '-receipt', 'tr[data-id] [data-att], .viewer .vw-img, .viewer [data-zoom], .viewer [data-dl]',
              'A saved attachment opens the original image, shows matching filename, permits Original/Fit, and Escape closes it with focus returned.', async () => {
                assert.ok(saved, 'Saved fixture row unavailable');
                const clip = page.locator('#tbody [data-att="' + saved.id + '"]');
                await clip.click();
                const viewer = page.getByRole('dialog', { name: 'Receipt viewer' });
                await viewer.waitFor();
                await page.waitForFunction(() => document.querySelector('.viewer .vw-img')?.naturalWidth > 0);
                const open = await viewer.locator('.vw-name').textContent();
                await viewer.locator('button[data-zoom]').click();
                const zoom = await viewer.locator('.vw-stage').evaluate(el => el.classList.contains('zoom'));
                await viewer.locator('button[data-zoom]').click();
                const fit = await viewer.locator('.vw-stage').evaluate(el => !el.classList.contains('zoom'));
                const download = await viewer.locator('[data-dl]').isVisible();
                await page.screenshot({ path: path.join(dest, key + '-receipt-open.png'), animations: 'disabled' });
                await page.keyboard.press('Escape');
                await viewer.waitFor({ state: 'hidden' });
                const restored = await clip.evaluate(el => document.activeElement === el);
                return { ok: open === 'N02-synthetic-receipt.png' && zoom && fit && download && restored, name: open, zoom, fit, download, restored,
                  viewerImage: key + '-receipt-open.png' };
              });

            await check(page, key + '-back', '.crumb[data-go=registers], [data-m=trial-balance], browser Back',
              'Breadcrumb goes to Registers; Back restores the same ledger. Accounts drilldown Back returns to the same ledger.', async () => {
                await page.locator('.crumb[data-go=registers]').click();
                await page.waitForURL('**/?view=registers');
                await page.goBack();
                await opener.waitFor();
                const fromCrumb = page.url() === target;
                await tools.click();
                await page.locator('.menu [data-m=trial-balance]').click();
                await page.locator('[data-ac-page=trial-balance]').waitFor();
                await page.goBack();
                await opener.waitFor();
                return { ok: fromCrumb && page.url() === target, fromCrumb, fromAccounts: page.url() === target };
              });

            await check(page, key + '-back-with-modal', '.crumb[data-go=registers], [data-action=add], form.sheet, browser Back',
              'Browser Back from the register restores Registers without leaving the editor overlay open.', async () => {
                await page.goto(root + '/?view=registers');
                await page.locator('#view [data-ledger="' + ledger.id + '"]').first().click();
                await opener.click();
                await dialog.waitFor();
                await page.goBack();
                await page.waitForURL('**/?view=registers');
                await page.getByRole('heading', { name: 'Registers', exact: true }).waitFor();
                const overlayStillVisible = await dialog.isVisible();
                return { ok: !overlayStillVisible, destination: new URL(page.url()).searchParams.get('view'), destinationHeadingRendered: true, overlayStillVisible };
              });
          }
          await page.close();
        }
      }
    }
  } finally {
    await browser.close();
  }
  const failures = testResults.filter(test => test.status === 'FAIL');
  console.log(JSON.stringify({ summary: { cases: testResults.length, pass: testResults.length - failures.length, fail: failures.length, failures: failures.map(x => x.key) } }));
  if (failures.length) process.exitCode = 1;
}

main().catch(error => { console.error(error); process.exitCode = 1; });
