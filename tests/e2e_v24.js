// KharchaBook 2.4 acceptance tests (browser). Server 1: sample data + a few unit entries. Server 2: 10,000-entry register.
// Usage: node tests/e2e_v24.js <sample server> <10k server> <receipt jpg>
const { chromium } = require('playwright');
const [B, BIG, JPG] = process.argv.slice(2);
let fails = 0; const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };
const txt = s => s.replace(/\s+/g, ' ').trim();
(async () => {
  const b = await chromium.launch({executablePath:process.env.KB_CHROMIUM || undefined});
  const ctx = await b.newContext({viewport: {width: 1360, height: 860}, acceptDownloads: true});
  await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], {origin: B});
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  const data = async (base, id) => p.evaluate(async ([base, id]) => (await (await fetch(base + '/api/ledger/' + id)).json()), [base, id]);
  const sg = x => x.direction === 'expense' ? x.amount : -x.amount;
  const fmt = n => 'Rs ' + Math.round(Math.abs(n)).toLocaleString('en-US');

  await p.goto(B + '/?view=ledger&id=sample-plot'); await p.waitForSelector('#tbody td[data-sel="amt"]');
  let led = await data(B, 'sample-plot'); const byId = Object.fromEntries(led.items.map(x => [x.id, x]));
  const cells = await p.$$('#tbody td[data-sel="amt"]');
  const idOf = async td => td.evaluate(e => e.closest('tr').dataset.id);
  // 1. six adjacent amounts by one drag
  await cells[2].hover(); await p.mouse.down(); await cells[7].hover(); await p.mouse.up();
  let ids = []; for (const td of cells.slice(2, 8)) ids.push(await idOf(td));
  let want = ids.reduce((a, id) => a + sg(byId[id]), 0);
  let bar = txt(await p.textContent('#selbar'));
  ok(bar.includes('6 selected') && bar.includes('Sum' + fmt(want)), `1. drag 6 adjacent → ${fmt(want)} (independent) · bar: ${bar.slice(0, 70)}`);
  // 2. six non-adjacent incl. an adjustment (add one first)
  await p.evaluate(async () => { await fetch('/api/expenses', {method: 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({ledger_id: 'sample-plot', date: '2026-10-20', description: 'Refund (adjustment)', amount: 10000, direction: 'adjustment'})}); });
  await p.reload(); await p.waitForSelector('#tbody td[data-sel="amt"]'); led = await data(B, 'sample-plot');
  const by2 = Object.fromEntries(led.items.map(x => [x.id, x]));
  const c2 = await p.$$('#tbody td[data-sel="amt"]'); const adjIdx = (await Promise.all(c2.map(idOf))).findIndex(id => by2[id].direction === 'adjustment');
  const pick = [0, 3, 9, 14, adjIdx, c2.length - 1];
  await c2[pick[0]].click(); await p.keyboard.down('Control'); for (const i of pick.slice(1)) await c2[i].click(); await p.keyboard.up('Control');
  ids = []; for (const i of pick) ids.push(await idOf(c2[i])); want = ids.reduce((a, id) => a + sg(by2[id]), 0);
  bar = txt(await p.textContent('#selbar'));
  ok(bar.includes('6 selected') && bar.includes('Sum' + (want < 0 ? '−' : '') + fmt(want)) && bar.includes('1 adjustment subtracted'), `2. Ctrl-click 6 non-adjacent (one adjustment) → ${fmt(want)} · bar: ${bar.slice(0, 90)}`);
  // 4. selected vs filtered can't be confused: footer unchanged by selection, distinct labels
  const footBefore = txt(await p.textContent('#tfoot')); await p.keyboard.press('Escape');
  ok(!(await p.isVisible('#selbar.on')) && txt(await p.textContent('#tfoot')) === footBefore && footBefore.startsWith('Total'), '4. footer total is separate from the selection; Esc clears the selection');
  // Ctrl+C copies the selected values (one per line)
  await c2[0].click(); await p.keyboard.down('Shift'); await c2[2].click(); await p.keyboard.up('Shift'); await p.keyboard.press('Control+c'); await p.waitForTimeout(200);
  const clip = await p.evaluate(() => navigator.clipboard.readText()); const ids3 = []; for (const i of [0, 1, 2]) ids3.push(await idOf(c2[i]));
  ok(clip.replace(/\r\n/g, '\n') === ids3.map(id => String(sg(by2[id]))).join('\n'), 'Shift-click range + Ctrl+C copies the values, one per line: ' + JSON.stringify(clip));
  await p.click('#selbar .sb-fig'); await p.waitForTimeout(150); ok(await p.evaluate(() => navigator.clipboard.readText()) === String(ids3.reduce((a, id) => a + sg(by2[id]), 0)), 'clicking Sum copies the plain number');
  await p.keyboard.press('Escape');
  // 5/6. quantities: units never mixed; unverified Qty 1 never counted
  const q = await p.$$('#tbody td[data-sel="qty"]'); const qids = await Promise.all(q.map(idOf));
  const iUnit = qids.map((id, i) => by2[id].unit ? i : -1).filter(i => i >= 0), iUnver = qids.map((id, i) => !by2[id].unit && by2[id].rate == null && +by2[id].qty === 1 ? i : -1).filter(i => i >= 0);
  await q[iUnit[0]].click(); await p.keyboard.down('Control'); for (const i of [...iUnit.slice(1), iUnver[0], iUnver[1]]) await q[i].click(); await p.keyboard.up('Control');
  bar = txt(await p.textContent('#selbar'));
  ok(/bags\s?70/.test(bar) && /ton\s?2/.test(bar) && bar.includes('2 unverified Qty 1') && !/\b74\b|\b72\b/.test(bar), '5/6. bags and ton totalled separately; 2 unverified Qty 1 shown, not added: ' + bar.slice(0, 120));
  await p.keyboard.press('Escape');
  await q[iUnver[0]].click(); await p.keyboard.down('Control'); await q[iUnver[1]].click(); await p.keyboard.up('Control');
  bar = txt(await p.textContent('#selbar')); ok(bar.includes('No quantities with a unit') && bar.includes('2 unverified'), '6. only unverified quantities → no invented total');
  await p.keyboard.press('Escape');
  // 9. inline edit and shortcuts still work
  await c2[1].dblclick(); ok(!!(await p.$('#tbody td.editing input')), '9. double-click still edits the amount inline'); await p.keyboard.press('Escape'); await p.waitForTimeout(200);
  ok(!(await p.isVisible('#selbar.on')), '9. editing leaves no selection behind');
  await p.click('h1.title'); await p.keyboard.press('n'); ok(!!(await p.waitForSelector('#exForm', {timeout: 3000}).catch(() => null)), '9. N still opens New Expense'); await p.keyboard.press('Escape'); await p.waitForTimeout(250);
  // quantity with unit through the form, inline unit edit
  await p.evaluate(() => KB.openExpense({ledgerId: 'sample-plot'})); await p.waitForSelector('#exForm');
  await p.fill('#exDesc', 'Bricks Awan kiln'); await p.fill('#exQty', '5,000 bricks'); await p.fill('#exRate', '15'); await p.waitForTimeout(100);
  ok(await p.inputValue('#exAmt') === '75000', 'Qty "5,000 bricks" × Rate 15 fills 75,000');
  await p.click('#exSave'); await p.waitForTimeout(900); led = await data(B, 'sample-plot');
  const bk = led.items.find(x => x.description === 'Bricks Awan kiln'); ok(bk && bk.qty === 5000 && bk.unit === 'bricks' && bk.amount === 75000, 'saved qty 5000, unit "bricks"');
  // Gera search workflow: count, total, receipts, filtered export
  const gid = led.items.find(x => x.description.startsWith('GERA 3')).id;
  await p.evaluate(async ([id, b64]) => { const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0)); await fetch('/api/expense/' + id + '/attachments', {method: 'POST', headers: {'X-KB': '1', 'X-Filename': 'gera bill.jpg'}, body: bin}); }, [gid, require('fs').readFileSync(JPG).toString('base64')]);
  await p.reload(); await p.waitForSelector('#q'); await p.fill('#q', 'gera, gaira'); await p.waitForTimeout(250);
  led = await data(B, 'sample-plot'); const gm = led.items.filter(x => /gera|gaira/i.test(x.description));
  const cnt = txt(await p.textContent('#count'));
  ok(cnt === `${gm.length} of ${led.items.length} entries · ${fmt(gm.reduce((a, x) => a + sg(x), 0))}`, 'Gera search: count + combined amount: ' + cnt);
  ok((await p.$$('#tbody tr[data-id]')).length === gm.length && !!(await p.$(`#tbody [data-att="${gid}"]`)), 'every Gera entry listed, with its receipt paperclip');
  await p.click(`#tbody [data-att="${gid}"]`); ok(!!(await p.waitForSelector('.viewer', {timeout: 3000}).catch(() => null)), 'receipt opens from the search results'); await p.keyboard.press('Escape'); await p.waitForTimeout(200);
  ok(txt(await p.textContent('#tfoot')).startsWith(`Filtered total · ${gm.length} of`), 'footer labelled "Filtered total"');
  await p.click('[data-xlsx]'); ok(txt(await p.textContent('.menu')).includes(`Filtered — ${gm.length} entries`), 'Excel asks: Filtered or Full register');
  const [dl] = await Promise.all([p.waitForEvent('download', {timeout: 10000}).catch(() => null), p.evaluate(() => { const qs = new URLSearchParams({ledger: 'sample-plot', q: 'gera, gaira'}); const a = document.createElement('a'); a.href = '/export.xlsx?' + qs; a.download = 'x.xlsx'; document.body.appendChild(a); a.click(); })]);
  await p.keyboard.press('Escape');
  ok(dl && /filtered\.xlsx$/.test(dl.suggestedFilename()), 'filtered Excel downloaded: ' + (dl && dl.suggestedFilename()));
  await p.click('[data-action="ledger-menu"]'); await p.click('.menu [data-action="summary"]'); await p.waitForSelector('.sum-tbl');
  ok(txt(await p.textContent('.sum-tbl tfoot')).includes(fmt(gm.reduce((a, x) => a + sg(x), 0))), 'summary total = filtered total'); await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  ok(!(await p.$('#layer .scrim')), 'Esc closes the Summary sheet (focus moves into the dialog)');
  ok(errs.length === 0, 'no page errors ' + JSON.stringify(errs));

  // ---- 10,000 entries
  const p2 = await ctx.newPage(); const e2 = []; p2.on('pageerror', e => e2.push(e.message));
  let t0 = Date.now(); await p2.goto(BIG + '/?view=ledger&id=big'); await p2.waitForSelector('#tbody tr[data-id]'); const tLoad = Date.now() - t0;
  const big = await p2.evaluate(async () => (await (await fetch('/api/ledger/big')).json()));
  const tFilter = await p2.evaluate(async () => { const i = document.querySelector('#q'); const t = performance.now(); i.value = 'gera, gaira'; i.dispatchEvent(new Event('input', {bubbles: true})); return performance.now() - t; });
  const gw = big.items.filter(x => /gera|gaira/i.test(x.description)); const gsum = gw.reduce((a, x) => a + sg(x), 0);
  ok(txt(await p2.textContent('#count')) === `${gw.length.toLocaleString('en-US')} of 10,000 entries · ${fmt(gsum)}`, `3. 10k register: filter matches ${gw.length} (only ${(await p2.$$('#tbody tr[data-id]')).length} rendered) and the total includes every match`);
  const tSel = await p2.evaluate(() => { const t = performance.now(); document.querySelector('[data-action="select-all"]').click(); return performance.now() - t; });
  bar = txt(await p2.textContent('#selbar'));
  ok(bar.includes(`${gw.length.toLocaleString('en-US')} selected`) && bar.includes('Sum' + fmt(gsum)) && bar.includes('not on screen'), '3. Select all → all 2,500 matches incl. those not on screen');
  await p2.keyboard.press('Escape');
  const r1 = await p2.$$('#tbody td[data-sel="amt"]'); await r1[10].click(); await p2.keyboard.down('Shift');
  const tRange = await p2.evaluate(() => { const c = [...document.querySelectorAll('#tbody td[data-sel="amt"]')]; const t = performance.now(); c[510].dispatchEvent(new MouseEvent('mousedown', {bubbles: true, shiftKey: true, button: 0})); return performance.now() - t; });
  await p2.keyboard.up('Shift'); bar = txt(await p2.textContent('#selbar')); ok(bar.includes('501 selected'), '10. Shift-range of 501 cells');
  const tSum = await p2.evaluate(() => { const t = performance.now(); KB.openSummary(false); return performance.now() - t; });
  await p2.keyboard.press('Escape');
  console.log(`MEASURED (10,000 entries, Chromium): page load+render ${tLoad} ms · filter ${tFilter.toFixed(0)} ms · select-all 2,500 ${tSel.toFixed(0)} ms · Shift-range 501 ${tRange.toFixed(0)} ms · summary ${tSum.toFixed(0)} ms`);
  ok(tFilter < 150 && tSel < 300 && tRange < 100 && tSum < 300, '10. performance goals met (filter <150, select-all <300, range <100, summary <300 ms)');
  ok(e2.length === 0, '10k: no page errors ' + JSON.stringify(e2));

  // ---- phone
  const m = await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, deviceScaleFactor: 2});
  const mp = await m.newPage(); const e3 = []; mp.on('pageerror', e => e3.push(e.message));
  await mp.goto(BIG + '/?view=ledger&id=big'); await mp.waitForSelector('#mlist .m-row');
  ok((await mp.$$('#mlist .m-row')).length === 300 && await mp.isVisible('[data-action="m-more"]'), 'phone: newest 300 shown + "Show earlier entries"');
  await mp.tap('[data-action="m-more"]'); await mp.waitForTimeout(200); ok((await mp.$$('#mlist .m-row')).length === 800, 'phone: older entries reachable (800 after one tap)');
  await mp.evaluate(() => window.scrollTo(0, 0)); await mp.tap('#mlist .m-row');   // normal tap opens the entry
  ok(!!(await mp.waitForSelector('#exForm', {timeout: 3000}).catch(() => null)), 'phone: normal tap still opens the entry'); await mp.evaluate(() => KB.closeSheet(true)); await mp.waitForTimeout(200);
  // long-press via touch events
  await mp.evaluate(() => { const r = document.querySelectorAll('#mlist .m-row')[0]; const t = new Touch({identifier: 1, target: r, clientX: 60, clientY: r.getBoundingClientRect().top + 15}); r.dispatchEvent(new TouchEvent('touchstart', {touches: [t], bubbles: true})); });
  await mp.waitForTimeout(650); await mp.evaluate(() => { const r = document.querySelectorAll('#mlist .m-row')[0]; r.dispatchEvent(new TouchEvent('touchend', {touches: [], bubbles: true})); r.click(); });
  ok(await mp.evaluate(() => KB.selMode) && !!(await mp.$('#mlist .list.selmode')), 'phone: long-press enters selection mode');
  const mrows = await mp.$$('#mlist .m-row'); await mrows[1].click(); await mrows[2].click();
  const mids = await Promise.all([0, 1, 2].map(i => mrows[i].evaluate(e => e.dataset.mid))); const bigBy = Object.fromEntries(big.items.map(x => [x.id, x]));
  bar = txt(await mp.textContent('#selbar')); ok(bar.includes('3 selected') && bar.includes('Sum' + fmt(mids.reduce((a, id) => a + sg(bigBy[id]), 0))), 'phone: tap to add → 3 selected, correct sum');
  ok(!(await mp.$('#exForm')), 'phone: taps in selection mode don’t open entries');
  await mp.click('#selbar [data-act="clear"]'); ok(!(await mp.evaluate(() => KB.selMode)) && !(await mp.isVisible('#selbar.on')), 'phone: Done leaves selection mode');
  ok(e3.length === 0, 'phone: no page errors ' + JSON.stringify(e3));
  await b.close(); process.exit(fails ? 1 : 0);
})();
