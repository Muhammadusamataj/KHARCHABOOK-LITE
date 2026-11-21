\"use strict\";
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);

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
  let st = await api('payroll');
  assert.ok(Array.isArray(st.employees));
  st = await api('payroll/save', {revision: st.revision, employees:[{id:'e1',name:'Ali Mason',role:'Mason',monthly_salary:50000,active:true}], entries:[]});
  st = await api('payroll/save', {revision: st.revision, employees: st.employees.map(({salary_due,paid,advance,balance,...e})=>e), entries:[
    {id:'r1',employee_id:'e1',kind:'salary',month:'2026-11',date:'2026-11-01',amount:50000,note:''},
    {id:'r2',employee_id:'e1',kind:'advance',month:'2026-11',date:'2026-11-10',amount:5000,note:'advance'},
    {id:'r3',employee_id:'e1',kind:'payment',month:'2026-11',date:'2026-11-30',amount:45000,note:'paid'}
  ]});
  assert.equal(st.employees[0].balance, 0);
  let conflict = false;
  try { await api('payroll/save', {revision:'bad', employees:[], entries:[]}); } catch(e) { conflict = /changed|reload/i.test(String(e)); }
  assert.ok(conflict, 'revision conflict');

  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720}, reducedMotion:'reduce', colorScheme:'light'});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base + '/?view=accounting&section=payroll', {waitUntil:'domcontentloaded'});
    await page.locator('#payAddEmp').waitFor();
    await page.getByText('Ali Mason').waitFor();
    await page.getByText('Rs 0').first().waitFor();
    await shot(page, 'payroll-light.png', 'light');
    await page.setViewportSize({width:480,height:900});
    await shot(page, 'payroll-mobile-light.png', 'light');
    await page.setViewportSize({width:1280,height:720});
    await shot(page, 'payroll-dark.png', 'dark');
    assert.deepEqual(errors, [], 'no page errors: ' + errors.join('; '));
  } finally { await browser.close(); }
  console.log('PASS e2e_payroll');
}
run().catch(e => { console.error(e && e.stack || e); process.exit(1); });
