'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);

async function api(route, body) {
  const response = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const text = await response.text();
  let data; try { data = JSON.parse(text); } catch { data = text; }
  if (!response.ok) throw new Error(route + ' HTTP ' + response.status + ' ' + text);
  return data;
}
async function shot(page, name, colorScheme) {
  await page.emulateMedia({colorScheme});
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.screenshot({path: path.join(root, name), animations: 'disabled'});
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const ledger = (await api('ledgers', {name: 'Synthetic Plot 1', type: 'plot', opening: 0})).id;
  const exp = await api('expenses', {ledger_id: ledger, date: '2026-11-21', description: 'Cement bags', amount: 5000, category: 'Material'});
  const eid = exp.id || exp.item?.id || exp.expense?.id;
  assert.ok(eid, 'expense id');

  // API: save stock with linked expense
  let st = await api('inventory?ledger=' + encodeURIComponent(ledger));
  assert.equal(st.items.length, 0);
  st = await api('inventory/save?ledger=' + encodeURIComponent(ledger), {
    revision: st.revision,
    items: [{id:'i1',name:'Cement',unit:'bags',moves:[
      {id:'m1',kind:'in',qty:10,date:'2026-11-20',note:'bought',expense_id:eid},
      {id:'m2',kind:'used',qty:3,date:'2026-11-21',note:'slab',expense_id:''}
    ]}]
  });
  assert.equal(st.items[0].left_qty, 7);
  assert.equal(st.items[0].in_qty, 10);
  assert.equal(st.items[0].used_qty, 3);

  // revision conflict
  let conflict = false;
  try { await api('inventory/save?ledger=' + encodeURIComponent(ledger), {revision:'bad', items: st.items}); }
  catch (e) { conflict = /changed|reload|conflict/i.test(String(e)); }
  assert.ok(conflict, 'revision conflict');

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce', colorScheme: 'light'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base + '/?view=accounting&section=inventory&ledger=' + encodeURIComponent(ledger), {waitUntil: 'domcontentloaded'});
    await page.waitForTimeout(1500);
    const bodyText = await page.locator('body').innerText().catch(()=>'');
    console.log('BODY', bodyText.slice(0,400));
    await page.locator('#invAddItem').waitFor();
    await page.getByText('Cement').waitFor();
    await page.getByText('Left 7').waitFor();
    await shot(page, 'inventory-light.png', 'light');
    await page.setViewportSize({width: 480, height: 900});
    await shot(page, 'inventory-mobile-light.png', 'light');
    await page.setViewportSize({width: 1280, height: 720});
    await shot(page, 'inventory-dark.png', 'dark');
    assert.deepEqual(errors, [], 'no page errors: ' + errors.join('; '));
  } finally { await browser.close(); }

  const final = await api('inventory?ledger=' + encodeURIComponent(ledger));
  assert.equal(final.items[0].left_qty, 7);
  console.log('PASS e2e_inventory_stock');
}

run().catch(e => { console.error(e && e.stack || e); process.exit(1); });
