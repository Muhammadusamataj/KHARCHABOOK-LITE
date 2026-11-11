// 2.4 features in the installed exe (desktop + phone layout). Usage: node v24_exe.js <server>
const { chromium } = require('playwright');
const B = process.argv[2]; let fails = 0; const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };
const txt = s => s.replace(/\s+/g, ' ').trim(); const fmt = n => 'Rs ' + Math.round(Math.abs(n)).toLocaleString('en-US');
const sg = x => x.direction === 'expense' ? x.amount : -x.amount;
(async () => {
  const b = await chromium.launch(); const p = await (await b.newContext({viewport: {width: 1360, height: 860}})).newPage();
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto(B + '/?view=ledger&id=sample-plot'); await p.waitForSelector('#tbody td[data-sel="amt"]');
  const led = await p.evaluate(async () => (await (await fetch('/api/ledger/sample-plot')).json()));
  const by = Object.fromEntries(led.items.map(x => [x.id, x]));
  const c = await p.$$('#tbody td[data-sel="amt"]'); await c[1].hover(); await p.mouse.down(); await c[4].hover(); await p.mouse.up();
  const ids = []; for (const td of c.slice(1, 5)) ids.push(await td.evaluate(e => e.closest('tr').dataset.id));
  const want = ids.reduce((a, id) => a + sg(by[id]), 0);
  ok(txt(await p.textContent('#selbar')).includes('Sum' + fmt(want)), `drag-select 4 amounts → ${fmt(want)} (independent)`);
  await p.keyboard.press('Escape');
  await p.fill('#q', 'gera, gaira'); await p.waitForTimeout(300);
  const gm = led.items.filter(x => /gera|gaira/i.test(x.description));
  ok(txt(await p.textContent('#count')) === `${gm.length} of ${led.items.length} entries · ${fmt(gm.reduce((a, x) => a + sg(x), 0))}`, 'Gera search count + total: ' + txt(await p.textContent('#count')));
  ok(!!(await p.$('#tbody [data-att]')), 'receipt paperclip shown in search results');
  await p.click('[data-action="ledger-menu"]'); await p.click('.menu [data-action="summary"]'); await p.waitForSelector('.sum-tbl');
  ok(txt(await p.textContent('.sum-tbl tfoot')).includes(fmt(gm.reduce((a, x) => a + sg(x), 0))), 'Summary by Category total = filtered total');
  await p.keyboard.press('Escape');
  const m = await (await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true})).newPage();
  await m.goto(B + '/?view=ledger&id=sample-plot'); await m.waitForSelector('#mlist .m-row');
  ok(await m.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'phone layout: no horizontal scroll');
  ok(!errs.length, 'no page errors ' + JSON.stringify(errs));
  await b.close(); process.exit(fails ? 1 : 0);
})();
