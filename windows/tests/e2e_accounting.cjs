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
    headers: {'X-KB':'1', 'Content-Type':'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  if (!response.ok) assert.fail(route + ' HTTP ' + response.status + ' ' + await response.text());
  return response.json();
}

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const initial = await api('accounting/state');
  const ids = Object.fromEntries(initial.accounts.map(a => [a.system_key, a.id]));
  const ledger = (await api('ledgers', {name:'Disposable Accounting Plot', type:'plot', opening:500})).id;
  await api('expenses', {ledger_id:ledger, date:'2026-11-14', voucher:'ACC-1',
    description:'Cement for mapping', category:'Material', amount:1500});

  const browser = await chromium.launch({channel:'msedge', headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720}, reducedMotion:'reduce', acceptDownloads:true});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const button = name => page.getByRole('button', {name, exact:true});
    const row = text => page.locator('tr').filter({hasText:text});

    await page.goto(base + '/?view=ledger&id=' + ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name:'Account Ledger', exact:true}).click();
    await page.getByRole('heading', {name:/Accounts/}).waitFor();

    await page.getByRole('tab', {name:'Chart of Accounts'}).click();
    await button('New account').click();
    await page.fill('#acName', 'Disposable Site Account');
    await page.selectOption('#acParent', ids.expenses);
    await page.selectOption('#acType', 'expense');
    await button('Create account').click();
    await row('Disposable Site Account').waitFor();
    let state = await api('accounting/state');
    let custom = state.accounts.find(a => a.name === 'Disposable Site Account');
    assert.ok(custom && custom.code, 'A stable account code was assigned');
    const originalCode = custom.code;

    await row('Disposable Site Account').getByRole('button', {name:'Edit'}).click();
    await page.fill('#acName', 'Disposable Site Account Renamed');
    await button('Save changes').click();
    await row('Disposable Site Account Renamed').waitFor();
    state = await api('accounting/state');
    custom = state.accounts.find(a => a.id === custom.id);
    assert.equal(custom.code, originalCode, 'Rename kept the original code and identity');

    await row('Disposable Site Account Renamed').getByRole('button', {name:'Edit'}).click();
    await page.uncheck('#acActive');
    await button('Save changes').click();
    await row('Disposable Site Account Renamed').getByText('Inactive').waitFor();
    assert.equal((await api('accounting/state')).accounts.find(a => a.id === custom.id).active, 0);
    await row('Disposable Site Account Renamed').getByRole('button', {name:'Edit'}).click();
    await page.check('#acActive');
    await button('Save changes').click();
    await page.screenshot({path:path.join(root,'accounting-coa-light.png'), animations:'disabled'});

    await page.getByRole('tab', {name:'Mapping Review'}).click();
    const mappingRow = page.locator('.ac-card').filter({hasText:'Category classification'}).locator('tr').filter({hasText:'Material'});
    await mappingRow.locator('select').selectOption(custom.id);
    await mappingRow.getByRole('button', {name:'Save'}).click();
    await mappingRow.locator('.ac-chip.good').waitFor();
    const reviewed = (await api('accounting/state')).mappings.find(m => m.category === 'Material' && m.scope === 'plot');
    assert.equal(reviewed.account_id, custom.id);

    await page.getByRole('tab', {name:'Account Ledger'}).click();
    await page.selectOption('#acAccount', custom.id);
    await button('Apply').click();
    await row('ACC-1').waitFor();
    assert.match(await row('ACC-1').innerText(), /Rs 1,500/);
    const [download] = await Promise.all([page.waitForEvent('download'), button('Excel').click()]);
    assert.equal(download.suggestedFilename(), 'accounting-ledger.xlsx');
    await page.evaluate(() => window.KB.setTheme('dark'));
    await page.waitForTimeout(100);
    assert.equal(await page.evaluate(() => document.documentElement.dataset.theme), 'dark');
    await page.screenshot({path:path.join(root,'accounting-ledger-dark.png'), animations:'disabled'});
    await page.evaluate(() => window.KB.setTheme('light'));

    await page.getByRole('tab', {name:'Party Master'}).click();
    await button('New party').click();
    await page.fill('#pfName', 'Disposable Supplier');
    await page.selectOption('#pfKind', 'supplier');
    await page.fill('#pfMobile', '0300-0000000');
    await button('Create party').click();
    await row('Disposable Supplier').waitFor();
    state = await api('accounting/state');
    const party = state.parties.find(p => p.name === 'Disposable Supplier');
    assert.ok(party && /^P\d+$/.test(party.code));

    await page.goto(base + '/?view=ledger&id=' + ledger);
    await page.locator('[data-action="ledger-menu"]').click();
    await page.getByRole('menuitem', {name:'Payables', exact:true}).click();
    await button('New bill').click();
    await page.selectOption('#payablesPartyMaster', party.id);
    assert.equal(await page.locator('#payablesParty').inputValue(), 'Disposable Supplier');
    await page.selectOption('#payablesAccount', ids.trade_payables);
    await page.fill('#payablesReference', 'ACC-BILL-1');
    await page.fill('#payablesDescription', 'Disposable material invoice');
    await page.fill('#payablesInvoice', '2026-11-15');
    await page.fill('#payablesAmount', '1500');
    await button('Save bill').click();
    await page.locator('#payablesStatus').getByText('Unpaid', {exact:true}).waitFor();

    await button('Record payment').click();
    await page.selectOption('#payablesMethod', 'post');
    await page.selectOption('#payablesPaymentAccount', ids.cash);
    await page.fill('#payablesPayDate', '2026-11-18');
    await page.fill('#payablesVoucher', 'ACC-PAY-1');
    await page.fill('#payablesPayDescription', 'Disposable material payment');
    await page.fill('#payablesPayAmount', '1500');
    await button('Save payment').click();
    await page.locator('#payablesStatus').getByText('Paid', {exact:true}).waitFor();

    await page.goto(base + '/?view=accounting&section=party-ledger&id=' + party.id);
    await page.getByRole('heading', {name:'Disposable Supplier'}).waitFor();
    await row('ACC-BILL-1').waitFor();
    await row('ACC-PAY-1').waitFor();
    assert.match(await row('ACC-PAY-1').innerText(), /Cash & Bank/);
    assert.match(await row('ACC-PAY-1').innerText(), /Rs 0/);
    await page.screenshot({path:path.join(root,'accounting-party-ledger.png'), animations:'disabled'});

    const saved = await api('backup/save', {folder:path.join(root,'accounting-backups')});
    await page.goto(base);
    await page.evaluate(backupPath => window.KB.startRestore({path:backupPath}), saved.path);
    await page.locator('#rsAccounting').waitFor();
    assert.equal(await page.locator('#rsAccounting').isChecked(), false);
    await page.locator('#rsAccounting').focus();
    await page.keyboard.press('Escape');
    await page.locator('#rsAccounting').waitFor({state:'hidden'});

    const beforeMerge = await api('accounting/state');
    await page.evaluate(backupPath => window.KB.startRestore({path:backupPath}), saved.path);
    await page.locator('#rsAccounting').waitFor();
    await page.check('#rsAccounting');
    await page.click('#rsGo');
    await page.getByRole('heading', {name:'Merge complete'}).waitFor();
    await page.getByText('Journals already here', {exact:true}).waitFor();
    assert.deepEqual(await api('accounting/state'), beforeMerge);
    await page.screenshot({path:path.join(root,'accounting-merge-reviewed.png'), animations:'disabled'});
    await button('Done').click();

    await page.goto(base + '/?view=accounting&section=accounts');
    await button('New account').click();
    await page.setViewportSize({width:480,height:620});
    const body = page.locator('.qp-accounting-sheet .sheet-body');
    assert.equal(await body.evaluate(el => el.scrollWidth - el.clientWidth), 0);
    const save = await button('Create account').boundingBox();
    assert(save && save.y + save.height <= 620, 'Save stays reachable on a small window');
    await page.keyboard.press('Escape');

    assert.deepEqual(errors, []);
    console.log('PASS Edge Accounting UI: stable COA codes, category review, account ledger/export, party master, payment source selector, party ledger and reviewed Merge');
  } finally { await browser.close(); }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
