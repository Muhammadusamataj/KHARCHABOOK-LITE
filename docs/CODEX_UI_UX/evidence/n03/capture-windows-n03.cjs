const assert = require('node:assert/strict');
const { mkdirSync, readFileSync } = require('node:fs');
const { createHash } = require('node:crypto');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const url = process.env.QP_URL;
const dest = process.env.KB_N03_IMAGES;
assert.ok(/^http:\/\/127\.0\.0\.1:\d+$/.test(url) && dest && process.env.QP_DISPOSABLE === '1');
mkdirSync(dest, { recursive: true });

async function api(endpoint, data) {
  const response = await fetch(url + '/api/' + endpoint, {
    method: data ? 'POST' : 'GET',
    headers: { 'Content-Type': 'application/json', 'X-KB': '1' },
    body: data ? JSON.stringify(data) : undefined,
  });
  assert.ok(response.ok, endpoint + ' ' + response.status);
  return response.json();
}

async function fixtures() {
  const result = {};
  for (const type of ['plot', 'general']) {
    result[type] = {};
    for (const [state, count] of [['empty', 0], ['populated', 6], ['dense', 360]]) {
      const name = (type === 'plot' ? 'Plot 08 · Foundation' : 'General · Home & Office') + ' — ' + state;
      const ledger = await api('ledgers', { name, type, opening: 0 });
      result[type][state] = { ...ledger, name, count };
      for (let start = 0; start < count; start += 4) {
        await Promise.all(Array.from({ length: Math.min(4, count - start) }, (_, offset) => {
          const n = start + offset + 1;
          const title = type === 'plot'
            ? ['Cement delivery', 'Foundation labour', 'Sand and aggregate', 'Transport', 'Site supplies', 'Rebar']
            : ['Household supplies', 'Electricity', 'Local transport', 'Office stationery', 'Groceries', 'Internet'];
          return api('expenses', { ledger_id: ledger.id, date: '2026-11-' + String((n - 1) % 24 + 1).padStart(2, '0'),
            description: title[(n - 1) % title.length] + ' · batch ' + String(n).padStart(3, '0') +
              (n % 6 === 1 ? ' · extended synthetic description to check narrow register layout' : ''),
            voucher: 'SYN-' + String(n).padStart(4, '0'), amount: n % 17 === 0 ? 9876543 : (n * 137) % 95000 + 150,
            category: n % 2 ? 'Materials' : 'Other', direction: n % 13 ? 'expense' : 'adjustment',
            ...(type === 'plot' ? { qty: (n % 16) + 1, unit: 'bag' } : {}) });
        }));
      }
      const saved = await api('ledger/' + ledger.id);
      assert.equal(saved.items.length, count);
    }
  }
  return result;
}

const link = id => url + '/?view=ledger&id=' + encodeURIComponent(id);
const sha = file => createHash('sha256').update(readFileSync(file)).digest('hex');
const readyCount = (page, count) => page.locator('#count').filter({ hasText: new RegExp('^' + count + ' entries') }).waitFor({ state: 'attached' });

async function main() {
  const sample = await fixtures();
  const browser = await chromium.launch();
  let cases = 0, failures = 0;
  try {
    for (const width of [480, 768, 1280, 1440]) {
      for (const theme of ['light', 'dark']) {
        const page = await browser.newPage({ viewport: { width, height: 800 }, colorScheme: theme, deviceScaleFactor: 1, reducedMotion: 'reduce' });
        page.setDefaultTimeout(10000);
        for (const [type, states] of Object.entries(sample)) {
          for (const state of ['empty', 'populated', 'dense', 'error']) {
            const file = type + '-' + state + '-' + width + '-' + theme + '.png';
            const target = path.join(dest, file);
            const ledger = states[state === 'error' ? 'populated' : state];
            const endpoint = url + '/api/ledger/' + encodeURIComponent(ledger.id);
            const issues = [];
            const fault = error => issues.push(error.message);
            page.on('pageerror', fault);
            let calls = 0, recovered = null, actual = null, firstCapture = false;
            const failOnce = async request => {
              calls++;
              if (calls === 1) await request.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Synthetic register service interruption (503). Try again.' }) });
              else await request.continue();
            };
            try {
              if (state === 'error') await page.route(endpoint, failOnce);
              await page.goto(link(ledger.id));
              if (state === 'error') {
                await page.locator('#view h3').getByText('Something went wrong', { exact: true }).waitFor();
                await page.locator('#view').getByText('Synthetic register service interruption (503). Try again.', { exact: true }).waitFor();
              } else {
                await readyCount(page, ledger.count);
                await page.getByRole('heading', { name: ledger.name, exact: true }).waitFor();
                if (state === 'empty') await page.getByRole('heading', { name: 'No expenses yet', exact: true }).waitFor();
              }
              await page.screenshot({ path: target, animations: 'disabled' });
              firstCapture = true;
              actual = await page.evaluate(() => {
                const table = document.querySelector('#tbody');
                const cards = document.querySelector('#mlist');
                const visible = node => Boolean(node?.getClientRects().length);
                return { viewport: [innerWidth, innerHeight], documentWidth: document.documentElement.scrollWidth,
                  scheme: getComputedStyle(document.documentElement).colorScheme,
                  desktopRows: table?.querySelectorAll('tr[data-id]').length || 0,
                  mobileCards: cards?.querySelectorAll('.m-row').length || 0,
                  presentation: visible(table) ? 'table' : visible(cards) ? 'cards' : 'error',
                  mobileMore: visible(cards?.querySelector('[data-action=m-more]')),
                  tableInnerWidth: table?.closest('.tbl-wrap')?.scrollWidth || null,
                  tableClientWidth: table?.closest('.tbl-wrap')?.clientWidth || null,
                  countText: document.querySelector('#count')?.textContent || null };
              });
              if (state === 'error') {
                await page.locator('#view [data-action=retry]').click();
                await readyCount(page, ledger.count);
                recovered = calls === 2;
              }
              assert.equal(actual.scheme, theme);
              assert.deepEqual(actual.viewport, [width, 800]);
              assert.ok(actual.documentWidth <= width, 'Document exceeds viewport');
              assert.deepEqual(issues, [], 'Uncaught page errors');
              if (state === 'error') assert.equal(recovered, true);
              else {
                assert.equal(actual.desktopRows, ledger.count);
                assert.equal(actual.mobileCards, Math.min(300, ledger.count));
                if (state === 'dense' && actual.presentation === 'cards') assert.equal(actual.mobileMore, true);
              }
            } catch (error) {
              issues.push(error.message.split('\n')[0]);
              if (!firstCapture) await page.screenshot({ path: target, animations: 'disabled' });
            } finally {
              if (state === 'error') await page.unroute(endpoint, failOnce);
              page.off('pageerror', fault);
            }
            cases++;
            if (issues.length) failures++;
            console.log(JSON.stringify({ type, state, width, height: 800, theme, source: '93eaff01960aaf100a8b33d3d899e3c8eacf5a22',
              file, pngSha256: sha(target), status: issues.length ? 'FAIL' : 'PASS', recovered, requests: state === 'error' ? calls : null, actual, issues }));
          }
        }
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
  console.log(JSON.stringify({ summary: { cases, pass: cases - failures, fail: failures, engine: 'Chromium ' + browser.version() } }));
  if (failures || cases !== 64) process.exitCode = 1;
}
main().catch(error => { console.error(error); process.exitCode = 1; });
