"use strict";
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
    await page.locator('td', {hasText:'Ali Mason'}).first().waitFor();
    await shot(page, 'payroll-light.png', 'light');
    await page.setViewportSize({width:480,height:900});
    await shot(page, 'payroll-mobile-light.png', 'light');
    await page.setViewportSize({width:1280,height:720});
    await shot(page, 'payroll-dark.png', 'dark');
    // 2026-11-28 audit: a save used to end with an error, a blank message and no refresh.
    await page.emulateMedia({colorScheme: 'light'});
    await page.fill('#payName', 'Audit Mason'); await page.locator('#payAddEmp').click();
    await page.locator('#toasts .toast', {hasText: 'Payroll saved'}).first().waitFor();
    await page.locator('td', {hasText: 'Audit Mason'}).first().waitFor();   // the page refreshed with the new employee
    const names = (await api('payroll')).employees.map(e => e.name).sort();
    assert.deepEqual(names, ['Ali Mason', 'Audit Mason'], 'adding from the screen keeps the existing employees (it used to save only the new one)');
    assert.equal(await page.locator('#toasts .toast', {hasText: /^\s*$/}).count(), 0, 'no empty message');
    await page.locator('#payAddEmp').click();                               // no name: a readable error, not "undefined"
    await page.locator('#toasts .toast.err', {hasText: 'Enter employee name'}).first().waitFor();

    // UX review 2026-12-04: mistakes can be corrected from the screen (edit, inactive, remove),
    // the tables use the Accounts table style, and the phone layout does not overflow.
    const row = name => page.locator('tbody tr', {hasText: name}).first();
    await row('Audit Mason').getByRole('button', {name: 'Edit', exact: true}).click();
    assert.equal(await page.locator('#payName').inputValue(), 'Audit Mason');
    await page.fill('#payName', 'Audit Mason Senior'); await page.fill('#paySalary', '30000');
    await page.getByRole('button', {name: 'Save changes'}).click();
    await page.locator('#toasts .toast', {hasText: 'Employee updated'}).first().waitFor();
    await row('Audit Mason Senior').waitFor();
    let st = await api('payroll');
    const senior = st.employees.find(e => e.name === 'Audit Mason Senior');
    assert.equal(senior && senior.monthly_salary, 30000, 'edit saves the new name and salary');
    assert.equal(st.entries.length, 3, 'editing an employee keeps every payroll entry');

    await row('Ali Mason').getByRole('button', {name: 'Mark inactive'}).click();
    await row('Ali Mason').getByRole('button', {name: 'Mark active'}).waitFor();
    assert.equal((await api('payroll')).employees.find(e => e.id === 'e1').active, false);
    assert.equal(await page.locator('#payEmp option', {hasText: 'Ali Mason'}).count(), 0, 'an inactive employee is not offered for new entries');
    await row('Ali Mason').getByRole('button', {name: 'Mark active'}).click();
    await row('Ali Mason').getByRole('button', {name: 'Mark inactive'}).waitFor();
    assert.equal(await row('Ali Mason').getByRole('button', {name: 'Remove'}).count(), 0, 'an employee with entries cannot be removed (mark inactive instead)');

    const advance = page.locator('tbody tr', {hasText: '10 Nov 2026'}).first();
    assert.match(await advance.innerText(), /Advance\/Loan/, 'entry types read like the form, not "advance"');
    await advance.getByRole('button', {name: 'Remove'}).click();
    await advance.getByRole('button', {name: 'Confirm: remove'}).click();   // two steps, no browser dialog
    await page.locator('#toasts .toast', {hasText: 'Payroll entry removed'}).first().waitFor();
    st = await api('payroll');
    assert.deepEqual(st.entries.map(r => r.id).sort(), ['r1', 'r3'], 'only the removed entry is gone');
    assert.equal(st.employees.find(e => e.id === 'e1').balance, 5000, 'balance follows the removed advance');

    await row('Audit Mason Senior').getByRole('button', {name: 'Remove'}).click();
    await row('Audit Mason Senior').getByRole('button', {name: 'Confirm: remove'}).click();
    await page.locator('#toasts .toast', {hasText: 'Employee removed'}).first().waitFor();
    assert.deepEqual((await api('payroll')).employees.map(e => e.name), ['Ali Mason']);

    await page.locator('.qp-payroll table.tbl.ac-table').nth(1).waitFor();   // the page re-renders after each save
    assert.equal(await page.locator('.qp-payroll table.tbl.ac-table').count(), 2, 'payroll tables use the Accounts table style');
    for (const width of [480, 390]) {
      await page.setViewportSize({width, height: 844});
      await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
      const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      assert.ok(over <= 0, `no sideways scrolling at ${width}px (was ${over}px)`);
    }
    await shot(page, 'payroll-phone-after-light.png', 'light');
    assert.deepEqual(errors, [], 'no page errors: ' + errors.join('; '));
  } finally { await browser.close(); }
  console.log('PASS e2e_payroll');
}
run().catch(e => { console.error(e && e.stack || e); process.exit(1); });
