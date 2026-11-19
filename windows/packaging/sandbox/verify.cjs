'use strict';
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {spawn,execFileSync} = require('node:child_process');
const input = 'C:\\KB-Test-Input';
const output = 'C:\\KB-Test-Output';
const install = 'C:\\KB-Disposable-Install';
const exe = path.join(install, 'KharchaBook.exe');
const home = 'C:\\KB-Disposable-Ledger';
const db = path.join(home, 'kharchabook.sqlite3');
const base = 'http://127.0.0.1:19140';
const env = {...process.env, KHARCHABOOK_HOME:home, KHARCHABOOK_PORT:'19140'};
// versions.json: {"old":"2.7.1","new":"2.7.2","old_schema":12,"schema":12} written by prepare_sandbox.py
const V = JSON.parse(fs.readFileSync(path.join(input,'versions.json'),'utf8'));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const fileHash = file => sha(fs.readFileSync(file));
const wait = ms => new Promise(resolve => setTimeout(resolve,ms));

async function api(route, payload, filename) {
  const headers = {'X-KB':'1'};
  if (payload !== undefined) headers['Content-Type'] = filename ? 'application/octet-stream' : 'application/json';
  if (filename) headers['X-Filename'] = filename;
  const result = await fetch(base + '/api/' + route, {
    headers, method:payload === undefined ? 'GET' : 'POST',
    body:payload === undefined || filename ? payload : JSON.stringify(payload),
    signal:AbortSignal.timeout(12000),
  });
  assert(result.ok, route + ': ' + result.status);
  return result.headers.get('content-type')?.includes('json') ? result.json() : Buffer.from(await result.arrayBuffer());
}

async function start(version) {
  const app = spawn(exe, ['--server'], {env, windowsHide:true, stdio:'ignore'});
  for (let attempt = 0; attempt < 100; attempt++) {
    try {
      const current = await api('info');
      if (current.version === version && current.db === db) return {app,current};
    } catch {}
    await wait(300);
  }
  throw Error('Test instance missing: ' + version);
}

function setup(version, name) {
  const expected = fs.readFileSync(path.join(input, version + '.sha256'),'utf8').trim().toLowerCase();
  assert.equal(fileHash(path.join(input,name)),expected);
  execFileSync(path.join(input,name), ['/S','/D=' + install], {env,windowsHide:true,timeout:120000});
}

async function main() {
  assert.equal(process.env.KB_UNSIGNED_TEST, '1');
  setup(V.old,'old.exe');
  const baseline = await start(V.old);
  assert.equal(baseline.current.counts.ledgers,0);
  const {id:ledger} = await api('ledgers',{name:'Synthetic upgrade plot',type:'plot',opening:10000});
  const {id:entry} = await api('expenses',{ledger_id:ledger,date:'2026-02-18',voucher:'V8',description:'Cement',amount:1250});
  await api('expenses',{ledger_id:ledger,date:'2026-03-05',voucher:'V8',description:'Return',amount:200,direction:'adjustment'});
  const receipt = fs.readFileSync(path.join(input,'receipt.png'));
  const support = fs.readFileSync(path.join(input,'support.png'));
  const {id:attachment} = await api('expense/' + entry + '/attachments',receipt,'receipt.png');
  await api('project-file/upload?ledger=' + ledger + '&title=Plans',support,'support.png');
  const doc = (await api('project-file?ledger=' + ledger)).documents[0];
  const before = await api('ledger/' + ledger);
  assert.equal(before.total,11050);
  const oldAppHash = fileHash(exe);
  setup(V.new,'candidate.exe');
  const updated = await start(V.new);
  assert.equal((await api('updates')).previous,V.old);
  assert.equal((await api('updates')).schema,V.schema);
  assert.equal(fileHash(path.join(install,'previous','KharchaBook.exe')),oldAppHash);
  assert.equal(fileHash(exe),fs.readFileSync(path.join(input,'candidate-app.sha256'),'utf8').trim().toLowerCase());
  const after = await api('ledger/' + ledger);
  assert.deepEqual(after.items,before.items);
  assert.equal(after.total,11050);
  assert.equal(after.ledger.id,before.ledger.id);
  assert.equal(sha(await api('attachment/' + attachment)),sha(receipt));
  const restoredDoc = (await api('project-file?ledger=' + ledger)).documents[0];
  assert.equal(restoredDoc.id,doc.id);
  assert.equal(restoredDoc.attachment.id,doc.attachment.id);
  assert.equal(sha(await api('attachment/' + restoredDoc.attachment.id)),sha(support));
  const safety = path.join(home,'Backups','Safety');
  const beforeSetup = fs.readdirSync(safety).find(file => file.startsWith('Before Setup ' + V.new + ' ') && file.endsWith('.kbackup'));
  assert.ok(beforeSetup,'The Setup safety copy is missing');
  const verified = await api('backup/verify',{path:path.join(safety,beforeSetup)});
  assert.equal(verified.ok,true);
  assert.equal(verified.counts.expenses,2);
  const tb = await api('accounting/trial-balance');
  assert.equal(tb.balanced,true);
  assert.equal(tb.totals.difference,0);
  await api('accounting/profit-loss');
  await api('accounting/balance-sheet');
  await api('accounting/journals');
  if (V.old_schema && V.old_schema < V.schema) {
    const migration = fs.readdirSync(safety).find(file => file.startsWith('Before upgrade (data v' + V.old_schema + ') ') && file.endsWith('.sqlite3'));
    assert.ok(migration, 'The data-format migration safety copy is missing');
    console.log('PASS data format ' + V.old_schema + ' -> ' + V.schema + ' migration safety copy present');
  }
  const summary = await api('accounting/summary');
  assert.equal(summary.reconciles,true);
  assert.equal(summary.register_total,1250 - 200);
  const paidFrom = await api('accounting/paid-from');
  assert.ok(paidFrom.options.some(o => o.name === 'Cash in Hand'));
  const checks = await api('accounting/checks');
  assert.deepEqual(checks.unset_registers,['Synthetic upgrade plot']);
  console.log('PASS ' + V.new + ' Summary reconciles, paid-from choices and Overview checks respond');
  console.log('PASS data format ' + V.schema + '; trial balance balanced; P&L, balance sheet and journal register respond');
  console.log('PASS unsigned Setup over ' + V.old + '; same database, IDs, vouchers, timestamps, Rs 11,050, receipt/document SHA-256, verified pre-upgrade backup and original rollback binary');

  const scrollEnv = {...env, QP_DISPOSABLE:'1', QP_URL:base, QP_EXPECT_DB:db,
    QP_IMAGES:output, QP_PLAYWRIGHT:path.join(input,'playwright','package')};
  execFileSync(process.execPath,[path.join(input,'scroll.cjs')],{env:scrollEnv,windowsHide:true,stdio:'inherit',timeout:120000});
  updated.app.kill();
  console.log('PASS packaged candidate dialog acceptance');
}
main().catch(error => {console.error(error);process.exitCode=1;});

