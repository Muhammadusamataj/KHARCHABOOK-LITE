const assert = require('node:assert/strict');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const root = process.env.QP_URL;
assert.ok(/^http:\/\/127\.0\.0\.1:\d+$/.test(root) && process.env.QP_DISPOSABLE === '1');

async function api(endpoint, data) {
  const response = await fetch(root + '/api/' + endpoint, { method: data ? 'POST' : 'GET',
    headers: { 'Content-Type': 'application/json', 'X-KB': '1' }, body: data ? JSON.stringify(data) : undefined });
  assert.ok(response.ok, endpoint + ' ' + response.status);
  return response.json();
}

async function main() {
  const browser = await chromium.launch();
  const date = '2026-11-24';
  try {
    for (const type of ['plot', 'general']) {
      const fixture = await api('ledgers', { name: 'Synthetic journey ' + type, type, opening: 0 });
      const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      const writes = [];
      page.on('request', request => {
        if (request.method() === 'POST' && new URL(request.url()).pathname === '/api/expenses') writes.push(request.postDataJSON());
      });
      const verified = async (lane, description, expected, start, route) => {
        const items = (await api('ledger/' + fixture.id)).items;
        const row = items.find(x => x.description === description);
        assert.equal(row?.date, date);
        assert.equal(row?.amount, expected);
        assert.equal(items.filter(x => x.description === description).length, 1);
        assert.deepEqual(errors, []);
        console.log(JSON.stringify({ test: type + '-' + lane, expected: { date, amount: expected, count: 1 },
          actual: { date: row.date, amount: row.amount, count: 1, route, elapsedMs: Math.round(performance.now() - start) }, status: 'PASS' }));
      };
      await page.goto(root);
      const quick = page.locator('#qaForm');
      await quick.waitFor();
      await page.locator('#qaLedger').selectOption(fixture.id);
      await page.locator('#qaDate').fill(date);
      await page.locator('#qaDesc').fill('Quick fixture ' + type);
      await page.locator('#qaAmt').fill('475');
      const first = page.waitForResponse(r => r.url() === root + '/api/expenses' && r.request().method() === 'POST');
      const quickStart = performance.now();
      await page.locator('#qaAmt').press('Enter');
      assert.ok((await first).ok());
      await verified('quick-add-keyboard', 'Quick fixture ' + type, 475, quickStart, '#qaForm → #qaAmt Enter → ledger API');
      await page.goto(root + '/?view=ledger&id=' + fixture.id);
      const next = page.locator('#exAgain');
      await page.locator('.qp-register-heading [data-action=add]').click();
      await next.waitFor();
      await page.locator('#exDesc').fill('Full fixture ' + type);
      await page.locator('#exAmt').fill('640');
      await page.locator('#exDate').fill(date);
      const second = page.waitForResponse(r => r.url() === root + '/api/expenses' && r.request().method() === 'POST');
      const fullStart = performance.now();
      await next.click();
      assert.ok((await second).ok());
      await page.waitForFunction(() => document.activeElement?.id === 'exDesc' && !document.querySelector('#exDesc')?.value);
      await verified('save-and-new', 'Full fixture ' + type, 640, fullStart, '#exAgain → blank description with returned focus → ledger API');
      assert.equal(writes.length, 2);
      await page.close();
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
