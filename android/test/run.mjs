// Integration tests: the real phone data layer and sync engine (src/core) against the real
// KharchaBook Lite server code, on Windows, with disposable data. The only substitutes are the
// SQLite driver (node:sqlite instead of the Android plugin) and the HTTP client.
// usage: node test/run.mjs <python.exe> <windows source folder>
import { spawn } from 'node:child_process';
import { DatabaseSync } from 'node:sqlite';
import { createInterface } from 'node:readline';
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { Store, signed } from '../src/core/store.js';
import { SyncEngine, manualBase, PROTOCOL } from '../src/core/sync.js';
import { sha256Hex } from '../src/core/crypto.js';
import { readSnapshot, refreshSnapshot, refreshAllSnapshots } from '../src/core/insights.js';

const here = dirname(fileURLToPath(import.meta.url));
const [py, win] = process.argv.slice(2);
const work = mkdtempSync(join(tmpdir(), 'kb-phone-'));
const proc = spawn(py, ['-B', join(here, 'server.py'), win], { stdio: ['pipe', 'pipe', 'inherit'], env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1', NO_PROXY: 'localhost,127.0.0.1' } });
const lines = createInterface({ input: proc.stdout })[Symbol.asyncIterator]();
const next = async () => JSON.parse((await lines.next()).value);
const { port, home: pcHome } = await next();
const PC = `http://127.0.0.1:${port}`;
// Build metadata must describe the shipped 1.1.3 build 128. Release builds still pass explicit -P values.
const gradle = readFileSync(join(here, '..', 'android', 'app', 'build.gradle'), 'utf8');
assert.match(gradle, /versionCode\(\(project\.findProperty\('kbVersionCode'\) \?: '128'\) as Integer\)/, 'default versionCode must be 128');
assert.match(gradle, /versionName\(project\.findProperty\('kbVersionName'\) \?: '1\.1\.3'\)/, 'default versionName must be 1.1.3');
const pkg = JSON.parse(readFileSync(join(here, '..', 'package.json'), 'utf8'));
assert.equal(pkg.version, '1.1.3', 'npm package version must match the shipped Android release');
const pc = async (method, path, body, raw) => {
  const r = await fetch(PC + path, { method, headers: { 'X-KB': '1', 'Content-Type': raw ? 'application/octet-stream' : 'application/json', ...(raw ? { 'X-Filename': raw.name } : {}) }, body: raw ? raw.data : body === undefined ? undefined : JSON.stringify(body) });
  const ct = r.headers.get('content-type') || ''; return { status: r.status, data: ct.includes('json') ? await r.json() : new Uint8Array(await r.arrayBuffer()) };
};
const pairText = async () => { proc.stdin.write('pair\n'); return (await next()).text; };

// ---- the simulated phone
function sqliteAdapter(file) {
  const d = new DatabaseSync(file); const fix = p => p.map(v => v === undefined ? null : typeof v === 'boolean' ? Number(v) : v);
  return { raw: d, async query(sql, p = []) { return d.prepare(sql).all(...fix(p)); }, async run(sql, p = []) { d.prepare(sql).run(...fix(p)); },
    async batch(list) { d.exec('BEGIN'); try { for (const [sql, p] of list) d.prepare(sql).run(...fix(p)); d.exec('COMMIT'); } catch (e) { d.exec('ROLLBACK'); throw e; } }, close() { d.close(); } };
}
const net = { up: true, address: '10.0.0.5', dropReplies: 0, failAfter: Infinity, calls: 0, seen: [], urls: [], discoverEnabled: true };   // the "Wi-Fi"
async function http(url, body, timeout) {
  const u = new URL(url); net.calls++; net.seen.push(JSON.stringify(body)); net.urls.push(url);
  if (!net.up || u.hostname !== net.address) throw new Error('network unreachable');
  if (net.calls > net.failAfter) throw new Error('connection lost');
  let r;
  try {
    r = await fetch(PC + u.pathname, { method: 'POST', headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(timeout || 30000) });
    net.lastReachable = String(r.status);
  } catch (error) {
    net.lastReachable = error.name;
    throw error;
  }
  const data = await r.json();
  if (net.dropReplies > 0) { net.dropReplies--; throw new Error('reply lost'); }
  return { status: r.status, data };
}
const files = { async read(p) { return new Uint8Array(readFileSync(p)); }, async remove() {} };
let dbFile = join(work, 'phone.sqlite'), db, store, engine;
async function openPhone() { db = sqliteAdapter(dbFile); store = new Store(db); await store.init(); engine = new SyncEngine({ store, http, files, deviceName: 'Test phone',
  discover: async () => (net.discoverEnabled === false || net.address.startsWith('100.')) ? [] : ['http://' + net.address + ':' + port] }); }
async function restartPhone() { db.close(); await openPhone(); }     // same as force-stop + reopen: only what is on disk survives
const sync = async () => { net.calls = 0; return engine.sync(); };
const pcLedger = async id => (await pc('GET', '/api/ledger/' + id)).data;
const tests = []; const test = (name, fn) => tests.push([name, fn]);
const jpeg = () => { const r = spawnSyncPy("import sys;sys.path.insert(0,sys.argv[1]+'/tests');from test_v23 import jpeg,pdf;import base64,json;print(json.dumps({'j':base64.b64encode(jpeg()).decode(),'p':base64.b64encode(pdf()).decode()}))"); return r; };
import { spawnSync } from 'node:child_process';
function spawnSyncPy(code) { const r = spawnSync(py, ['-B', '-c', code, win], { encoding: 'utf8' }); const o = JSON.parse(r.stdout); return { jpg: Buffer.from(o.j, 'base64'), pdf: Buffer.from(o.p, 'base64') }; }

let plot, home, sample;
test('pair with one-time code; used code is refused', async () => {
  await openPhone(); sample = jpeg();
  plot = (await pc('POST', '/api/ledgers', { name: 'Plot 883', type: 'plot', opening: 100000 })).data.id;
  home = (await pc('POST', '/api/ledgers', { name: 'Home', type: 'general', opening: 0 })).data.id;
  for (const [i, v] of [['Bricks', 'V1'], ['Steel', 'V2'], ['Sand', 'V3']].entries()) await pc('POST', '/api/expenses', { ledger_id: plot, date: '2026-11-01', description: v[0], amount: 1000 * (i + 1), voucher: v[1] });
  assert.equal((await engine.sync()).code, 'not_paired');
  const text = await pairText(); await engine.pair(text);
  await assert.rejects(new SyncEngine({ store: new Store(sqliteAdapter(':memory:')), http, files }).pair(text), /expired or was already used/);
  const r = await sync(); assert.equal(r.ok, true, r.error);
  const v = await store.view(plot); assert.equal(v.items.length, 3); assert.equal(v.totals.computer, 106000);
});
test('nothing on the wire is readable', async () => {
  await store.saveGroup({ ledger_id: home, date: '2026-11-02', lines: [{ description: 'SECRET-MARKER groceries', amount: 4321, note: 'NOTE-MARKER private\nmemo' }] });
  net.seen = []; assert.equal((await sync()).ok, true);
  const wire = net.seen.join(''); assert.ok(wire.length > 500); assert.ok(!wire.includes('SECRET-MARKER') && !wire.includes('NOTE-MARKER') && !wire.includes('4321') && !wire.includes('Home'));
});
test('Ask the guide: the computer answers how-to questions over the sealed channel (1.0.19 + Windows 2.8.4)', async () => {
  net.seen = [];
  const a = await engine.aiAsk('advance kaise likhun');
  assert.equal(a.route, 'guide'); assert.equal(a.state, 'done', 'no AI set up on the computer: the built-in guide answers at once');
  assert.equal(a.model, null); assert.equal(a.topic, 'advance'); assert.match(a.guide, /Contractor Agreements/);
  assert.deepEqual(await engine.aiAsk('steel november'), { route: 'data' }, 'amount questions are not answered by the guide');
  const wire = net.seen.join(''); assert.ok(!/advance kaise|steel november|Contractor Agreements/.test(wire), 'questions and answers are sealed');
  assert.equal((await engine.aiAnswer(a.id)).state, 'done');
  assert.deepEqual(await engine.aiStop(a.id), { ok: true });
  await assert.rejects(engine.aiAsk('   '), /Type a question/);
});
test('Ask the guide: routine questions and Right / Wrong with the computer’s AI server (1.0.20 + Windows 2.8.5)', async () => {
  const { createServer } = await import('node:http');
  const bodies = [];
  const ollama = createServer((req, res) => {
    if (req.method === 'GET' && req.url === '/v1/models') { res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify({ object: 'list', data: [{ id: 'qwen2.5:7b' }] })); }
    let b = ''; req.on('data', c => b += c); req.on('end', () => {
      bodies.push(JSON.parse(b)); res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      const words = ['Use ', 'light colours. ', 'They keep it cool. ']; let i = 0;   // a short pause between words, like a real server (the speed test needs it)
      const step = () => { if (i >= words.length) return res.end('data: [DONE]\n\n'); res.write('data: ' + JSON.stringify({ choices: [{ index: 0, delta: { content: words[i++] } }] }) + '\n\n'); setTimeout(step, 20); };
      step();
    });
  });
  await new Promise(r => ollama.listen(0, '127.0.0.1', r));
  try {
    assert.equal((await pc('POST', '/api/ai/server-use', { url: '127.0.0.1:' + ollama.address().port, model: 'qwen2.5:7b' })).status, 200);
    for (let i = 0; i < 100 && !(await pc('GET', '/api/ai/status')).data.server.on; i++) await new Promise(r => setTimeout(r, 100));
    assert.equal((await pc('GET', '/api/ai/status')).data.server.on, true, 'the computer uses the AI server');
    net.seen = [];
    let a = await engine.aiAsk('ghar ka rang kaun sa acha hai');
    assert.equal(a.route, 'chat', 'no entries match: a general answer from the AI server');
    for (let i = 0; i < 100 && ['starting', 'writing'].includes(a.state); i++) { await new Promise(r => setTimeout(r, 100)); a = await engine.aiAnswer(a.id); }
    assert.equal(a.state, 'done'); assert.equal(a.text.trim(), 'Use light colours. They keep it cool.');
    assert.ok(!/ghar ka rang|light colours/.test(net.seen.join('')), 'question and answer are sealed');
    assert.deepEqual(await engine.aiRate(a.id, false, 'Light colours keep the house cool.'), { ok: true, rated: 'wrong' });
    assert.deepEqual((await pc('GET', '/api/ai/status')).data.feedback.corrections, 1, 'saved on the computer');
    await assert.rejects(engine.aiRate('nope', true), /can no longer be rated/, 'an old answer is refused with a plain message');
  } finally {
    await pc('POST', '/api/ai/server-off', {}); ollama.close();
  }
});
test('optional note reaches the computer and stays searchable on the phone', async () => {
  const row = (await pcLedger(home)).items.find(x => x.description === 'SECRET-MARKER groceries');
  assert.equal(row.note, 'NOTE-MARKER private\nmemo');
  const v = await store.view(home, 'NOTE-MARKER');
  assert.deepEqual(v.items.map(x => x.description), ['SECRET-MARKER groceries']);
  assert.equal(v.items[0].note, 'NOTE-MARKER private\nmemo');
});
test('Paid to typed on Windows shows on the phone and is searchable (1.0.16)', async () => {
  const own = (await pc('POST', '/api/ledgers', { name: 'Paid to check', type: 'general' })).data.id;   // its own register: other tests count Home
  const made = (await pc('POST', '/api/expenses', { ledger_id: own, date: '2026-11-03', description: 'Gas cylinder', amount: 3200, supplier: { name: 'Ali Gas Agency' } })).data.id;
  assert.equal((await sync()).ok, true);
  const row = (await store.view(own)).items.find(x => x.id === made);
  assert.equal(row.supplier, 'Ali Gas Agency', 'Paid to from the computer is stored on the phone');
  assert.deepEqual((await store.view(own, 'ali gas')).items.map(x => x.id), [made], 'phone search finds Paid to');
  await restartPhone();
  assert.equal((await store.view(own)).items.find(x => x.id === made).supplier, 'Ali Gas Agency', 'kept after a restart');
});
test('new phone keeps notes safely when the PC is too old to store them', async () => {
  const register = (await pc('POST','/api/ledgers',{name:'Old PC notes',type:'general'})).data.id;
  const {ids:[notedId,plainId]} = await store.saveGroup({ledger_id:register,date:'2026-11-16',lines:[
    {description:'With note',amount:100,note:'Keep me on the phone'},
    {description:'No note',amount:200},
  ]});
  const call = engine.call.bind(engine);
  const oldPc = async (route,...args) => { const report = await call(route,...args); if(route==='hello') delete report.note; return report; };
  engine.call = oldPc;
  assert.equal((await sync()).code,'note');
  assert.equal((await store.local(notedId)).status,'pending');
  assert.equal((await pcLedger(register)).items.length,0);
  engine.call = call;
  assert.equal((await sync()).ok,true);
  assert.equal((await pcLedger(register)).items.find(x=>x.id===notedId).note,'Keep me on the phone');
  const row = (await store.view(register)).items.find(x=>x.id===plainId);
  await store.queueCommittedEdit(row,{date:row.date,description:'No note edited'});
  engine.call = oldPc;
  assert.equal((await sync()).ok,true,'a plain edit must still work on an old PC');
  assert.equal((await pcLedger(register)).items.find(x=>x.id===plainId).description,'No note edited');
  engine.call = call;
});
test('works with the computer offline; view and totals stay available', async () => {
  net.up = false;
  const r = await sync(); assert.equal(r.ok, false); assert.equal(r.code, 'unreachable');
  const v = await store.view(plot, 'steel'); assert.deepEqual(v.items.map(x => x.description), ['Steel']);
  assert.equal((await store.view(plot, '2000')).items.length, 1); assert.equal((await store.view(plot, 'bricks, sand')).items.length, 2);
  assert.deepEqual((await store.view(home, 'NOTE-MARKER')).items.map(x => x.description), ['SECRET-MARKER groceries']);
  assert.equal((await store.ledgers()).find(l => l.id === plot).total, 106000);
});
let offlineIds = [];
test('20 offline entries (Plot + General, multi-line voucher, adjustment) are held across a restart', async () => {
  await store.setMeta('active_ledgers', [plot]);
  const before = (await store.view(plot)).totals;
  for (let i = 0; i < 7; i++) offlineIds.push(...(await store.saveGroup({ ledger_id: plot, date: '2026-11-05', voucher: '', provisional: true, lines: [{ description: `Site item ${i}`, amount: 500 + i, qty: 2, rate: (500 + i) / 2, unit: 'bag', category: 'Material' }] })).ids);
  offlineIds.push(...(await store.saveGroup({ ledger_id: plot, date: '2026-11-06', voucher: 'V50', lines: [{ description: 'Cement', amount: 62500, qty: 50, rate: 1250, unit: 'bag' }, { description: 'Cartage', amount: 1500 }, { description: 'Return of bags', amount: 400, direction: 'adjustment' }] })).ids);
  for (let i = 0; i < 10; i++) offlineIds.push(...(await store.saveGroup({ ledger_id: home, date: '2026-11-07', lines: [{ description: `Home item ${i}`, amount: 100 * (i + 1) }] })).ids);
  assert.equal(offlineIds.length, 20);
  await restartPhone();
  const v = await store.view(plot); assert.equal(v.totals.unsynced_count, 10); assert.equal(v.totals.computer, before.computer, 'computer total is unchanged by phone entries');
  assert.equal(v.totals.unsynced_net, [0, 1, 2, 3, 4, 5, 6].reduce((t, i) => t + 500 + i, 0) + 62500 + 1500 - 400);
  assert.ok(v.items.filter(x => !x.confirmed).every(x => x.status === 'pending'));
  await assert.rejects(store.saveGroup({ ledger_id: plot, date: '2026-11-06', lines: [{ description: '', amount: 5 }] }), /description/);
  await assert.rejects(store.saveGroup({ ledger_id: plot, date: '2026-11-06', lines: [{ description: 'x', amount: 5, unit: '12kg' }] }), /Unit/);
});
test('interrupted sync and lost replies never duplicate or lose entries', async () => {
  net.up = true; net.failAfter = 1;                         // hello succeeds, the push dies on the wire
  let r = await sync(); assert.equal(r.ok, false);
  net.failAfter = Infinity; net.dropReplies = 0;
  assert.equal((await pcLedger(home)).items.length, 1, 'nothing was written by the failed attempt');
  const sent = await db.query(`SELECT count(*) n FROM local WHERE sent=1 AND status='pending'`); assert.equal(sent[0].n, 20);
  await assert.rejects(store.updateLocal(offlineIds[0], { amount: 1 }), /already with the computer/);
  // now the computer applies the batch but the phone never hears back
  const realHttp = net; let first = true;
  engine.http = async (u, b, t) => { const out = await http(u, b, t); if (first && net.calls === 2) { first = false; throw new Error('reply lost'); } return out; };
  r = await sync(); assert.equal(r.ok, false);
  assert.equal((await pcLedger(home)).items.length + (await pcLedger(plot)).items.length, 1 + 3 + 20, 'the computer has them');
  assert.equal((await db.query(`SELECT count(*) n FROM local WHERE status='pending'`))[0].n, 20, 'the phone still thinks they are pending');
  engine.http = http; await restartPhone();
  for (let i = 0; i < 3; i++) { r = await sync(); assert.equal(r.ok, true, r.error); }
  const all = [...(await pcLedger(home)).items, ...(await pcLedger(plot)).items];
  assert.equal(all.length, 24); assert.equal(new Set(all.map(x => x.id)).size, 24);
  assert.deepEqual(offlineIds.filter(id => !all.some(x => x.id === id)), []);
});
test('totals agree with an independent sum and nothing is double counted', async () => {
  for (const id of [plot, home]) {
    const server = await pcLedger(id), v = await store.view(id), led = (await store.ledgers()).find(l => l.id === id);
    const independent = server.ledger.opening + server.items.reduce((t, x) => t + (x.direction === 'adjustment' ? -x.amount : x.amount), 0);
    assert.equal(server.total, independent); assert.equal(v.totals.computer, independent); assert.equal(led.combined, independent);
    assert.equal(v.totals.unsynced_count, 0); assert.equal(v.items.length, server.items.length);
    assert.deepEqual(v.items.map(x => [x.id, x.date, x.voucher, x.description, x.amount, x.direction, x.qty, x.rate, x.unit]), server.items.map(x => [x.id, x.date, x.voucher, x.description, x.amount, x.direction, x.qty, x.rate, x.unit || '']));
  }
  const multi = (await pcLedger(plot)).items.filter(x => x.voucher === 'V50'); assert.equal(multi.length, 3); assert.deepEqual(multi.map(x => x.direction).sort(), ['adjustment', 'expense', 'expense']);
});
test('reserved voucher numbers: no collision with the desktop, provisional entries get a real number once', async () => {
  const free = await store.freeVouchers(plot); assert.deepEqual(free, ['V51', 'V52', 'V53', 'V54', 'V55']);
  assert.equal((await pc('GET', '/api/meta?ledger=' + plot)).data.next_voucher, 'V56', 'desktop skips numbers held by the phone');
  await pc('POST', '/api/expenses', { ledger_id: plot, date: '2026-11-08', description: 'Desktop bill', amount: 10, voucher: 'V56' });
  const prov = (await store.view(plot)).items.find(x => x.description === 'Site item 0'); assert.equal(prov.voucher, '');
  const mine = await store.local(prov.id); assert.equal(mine.provisional, 1);
  await store.assignVoucher(prov.id, free[0]);
  assert.deepEqual(await store.freeVouchers(plot), ['V52', 'V53', 'V54', 'V55'], 'a number in use is no longer offered');
  await store.saveGroup({ ledger_id: plot, date: '2026-11-08', voucher: 'V52', lines: [{ description: 'Used reserved', amount: 77 }] });
  assert.equal((await sync()).ok, true);
  const rows = (await pcLedger(plot)).items; const vs = rows.map(x => x.voucher).filter(Boolean);
  assert.equal(rows.find(x => x.id === prov.id).voucher, 'V51');
  assert.equal(vs.filter(v => v === 'V51').length, 1); assert.equal(vs.filter(v => v === 'V52').length, 1); assert.equal(vs.filter(v => v === 'V56').length, 1);
  assert.deepEqual(await store.freeVouchers(plot), ['V53', 'V54', 'V55', 'V57', 'V58']);
  assert.deepEqual(rows.filter(x => ['Bricks', 'Steel', 'Sand'].includes(x.description)).map(x => x.voucher), ['V1', 'V2', 'V3'], 'existing numbers untouched');
  await assert.rejects(store.assignVoucher(prov.id, 'V99'), /already has a voucher/);
});
test('receipts (JPG and PDF) arrive byte-identical and attach to the right entry', async () => {
  const { ids } = await store.saveGroup({ ledger_id: plot, date: '2026-11-09', voucher: 'V53', lines: [{ description: 'With bills', amount: 900 }] });
  const big = Buffer.concat([sample.jpg, Buffer.alloc(0)]); const added = [];
  for (const [name, mime, data] of [['cam.jpg', 'image/jpeg', big], ['invoice.pdf', 'application/pdf', sample.pdf]]) {
    const p = join(work, name); writeFileSync(p, data); added.push([await store.addFile(ids[0], { path: p, name, mime, sha256: await sha256Hex(data), size: data.length }), data]);
  }
  assert.equal((await sync()).ok, true);
  for (const [id, data] of added) assert.equal(Buffer.compare(Buffer.from((await pc('GET', '/api/attachment/' + id)).data), data), 0);
  assert.equal((await pc('GET', `/api/expense/${ids[0]}/attachments`)).data.items.length, 2);
  assert.deepEqual((await store.filesFor(ids[0])).map(f => f.status), ['synced', 'synced']);
  assert.equal((await sync()).ok, true); assert.equal((await pc('GET', `/api/expense/${ids[0]}/attachments`)).data.items.length, 2, 'no repeat upload');
  // a receipt whose bytes changed on the phone is never sent
  const { ids: i2 } = await store.saveGroup({ ledger_id: plot, date: '2026-11-09', lines: [{ description: 'Damaged photo', amount: 5 }] });
  const p = join(work, 'bad.jpg'); writeFileSync(p, big); await store.addFile(i2[0], { path: p, name: 'bad.jpg', mime: 'image/jpeg', sha256: await sha256Hex(big), size: big.length }); writeFileSync(p, Buffer.concat([big.subarray(0, big.length - 1), Buffer.from([0])]));
  assert.equal((await sync()).ok, true); assert.equal((await store.filesFor(i2[0]))[0].status, 'failed');
  assert.equal((await pc('GET', `/api/expense/${i2[0]}/attachments`)).data.items.length, 0);
});
test('computer address change follows the same authenticated computer', async () => {
  net.address = '10.0.0.77';
  net.discoverEnabled = false;   // prove the older subnet scan still works when discovery finds nothing
  net.lastReachable = null;
  const r = await sync(); assert.equal(r.ok, true, `${r.error} (reachable address: ${net.lastReachable || 'never probed'})`); assert.equal(await store.meta('base'), `http://10.0.0.77:${port}`);
  assert.ok(net.calls > 20, 'the subnet was searched');
  const persisted = await store.meta('ctr');
  await restartPhone();
  assert.equal((await sync()).ok, true, 'the paired computer accepts counters after a restart');
  assert.ok(await store.meta('ctr') > persisted);
  assert.ok(net.calls < 20, 'restart reused the authenticated address');
  net.discoverEnabled = true;
});
test('desktop edit, delete, undo, bulk delete and import-style inserts all reach the phone', async () => {
  const same = async () => { assert.equal((await sync()).ok, true); const s = await pcLedger(plot), v = await store.view(plot); assert.deepEqual(v.items.filter(x => x.confirmed).map(x => [x.id, x.amount, x.voucher, x.description]), s.items.map(x => [x.id, x.amount, x.voucher, x.description])); assert.equal(v.totals.computer, s.total); return s; };
  let s = await same(); const bricks = s.items.find(x => x.description === 'Bricks');
  await pc('PUT', '/api/expense/' + bricks.id, { ledger_id: plot, date: bricks.date, description: 'Bricks first class', amount: 1500, voucher: 'V1' }); await same();
  await pc('DELETE', '/api/expense/' + bricks.id); s = await same(); assert.ok(!s.items.some(x => x.id === bricks.id));
  const del = (await pc('GET', '/api/deleted')).data; const hid = (del.items || del)[0].history_id ?? (del.items || del)[0].id;
  await pc('POST', `/api/history/${hid}/restore`); s = await same(); assert.ok(s.items.some(x => x.id === bricks.id), 'undo restored it');
  const two = s.items.slice(0, 2).map(x => x.id); const pv = (await pc('POST', '/api/expenses/delete-preview', { ledger_id: plot, ids: two })).data;
  const bd = await pc('POST', '/api/expenses/delete-selected', { token: pv.token, confirmation: 'delete-selected', count: pv.count }); assert.equal(bd.status, 200, JSON.stringify(bd.data));
  s = await same(); assert.ok(!s.items.some(x => two.includes(x.id)), 'bulk delete reached the phone');
  await pc('POST', '/api/expenses/batch', { ledger_id: plot, date: '2026-11-10', voucher: 'V60', lines: [{ description: 'Imported A', amount: 11 }, { description: 'Imported B', amount: 22 }] }); await same();
});
test('entry deleted on the computer is shown as deleted, not silently resent', async () => {
  const { ids } = await store.saveGroup({ ledger_id: home, date: '2026-11-11', lines: [{ description: 'Will be deleted on PC', amount: 55 }] });
  assert.equal((await sync()).ok, true); await pc('DELETE', '/api/expense/' + ids[0]); assert.equal((await sync()).ok, true);
  assert.equal((await store.local(ids[0])).status, 'deleted_pc'); assert.ok(!(await store.view(home)).items.some(x => x.id === ids[0]));
  assert.equal((await sync()).ok, true); assert.ok(!(await pcLedger(home)).items.some(x => x.id === ids[0]));
});
test('restore to an older backup: missing entries are listed for review; resend creates each exactly once', async () => {
  const bk = (await pc('POST', '/api/backup/save', {})).data;
  const { ids } = await store.saveGroup({ ledger_id: home, date: '2026-11-12', lines: [{ description: 'After backup A', amount: 70 }, { description: 'After backup B', amount: 80 }] });
  assert.equal((await sync()).ok, true); const before = (await pcLedger(home)).items.length;
  const ins = (await pc('POST', '/api/restore/inspect-path', { path: bk.path })).data; assert.equal((await pc('POST', '/api/restore/apply', { token: ins.token, mode: 'replace' })).status, 200);
  assert.equal((await pcLedger(home)).items.length, before - 2);
  assert.equal((await sync()).ok, true);
  assert.deepEqual((await Promise.all(ids.map(id => store.local(id)))).map(r => r.status), ['missing', 'missing']);
  assert.ok((await store.meta('epoch_notice')).includes('restored'));
  const v = await store.view(home); assert.equal(v.totals.attention, 2); assert.equal(v.totals.unsynced_net, 0, 'entries needing review are not added to totals');
  assert.equal((await pcLedger(home)).items.length, before - 2, 'nothing was replayed automatically');
  await store.resend(ids[0]); await store.discard(ids[1]);
  for (let i = 0; i < 2; i++) assert.equal((await sync()).ok, true);
  const rows = (await pcLedger(home)).items; assert.equal(rows.filter(x => x.id === ids[0]).length, 1); assert.equal(rows.filter(x => x.id === ids[1]).length, 0); assert.equal(rows.length, before - 1);
});
test('unsynced entries can be edited and deleted; confirmed ones cannot', async () => {
  const { ids } = await store.saveGroup({ ledger_id: home, date: '2026-11-13', lines: [{ description: 'Typo', amount: 10 }, { description: 'Remove me', amount: 20 }] });
  await store.updateLocal(ids[0], { description: 'Fixed', amount: 15 }); await store.deleteLocal(ids[1]);
  assert.equal((await sync()).ok, true);
  const rows = (await pcLedger(home)).items; assert.equal(rows.find(x => x.id === ids[0]).amount, 15); assert.ok(!rows.some(x => x.id === ids[1]));
  await assert.rejects(store.updateLocal(ids[0], { amount: 1 }), /only be changed there/); await assert.rejects(store.deleteLocal(ids[0]), /only be deleted there/);
});
test('a receipt for a Windows entry is sent (2.8.16), an old refused one is sent again, and a later receipt on this phone’s own entry syncs exactly once', async () => {
  // 2.8.16 / 1.0.25 (owner): a paired phone may add a receipt to an entry made on the computer. The entry itself is not changed.
  const created=(await pc('POST','/api/expenses',{ledger_id:plot,date:'2026-11-13',voucher:'V91',description:'PC receipt target',amount:456})).data.id;
  assert.equal((await sync()).ok,true);
  const pcFile=join(work,'later-pc-receipt.pdf');writeFileSync(pcFile,sample.pdf);
  const sent=await store.addFile(created,{path:pcFile,name:'later-pc-receipt.pdf',mime:'application/pdf',size:sample.pdf.length,sha256:await sha256Hex(sample.pdf)});
  assert.equal((await sync()).ok,true);
  assert.equal((await store.filesFor(created))[0].status,'synced');
  assert.equal((await pc('GET','/api/attachment/'+sent)).status,200);
  let pcRow=(await pcLedger(plot)).items.find(x=>x.id===created);assert.equal(pcRow.att,1);assert.equal(pcRow.voucher,'V91');assert.equal(pcRow.amount,456);
  // A receipt an older Windows refused for that reason goes back into the queue once and is sent; it shows on Needs attention until then.
  const old=(await pc('POST','/api/expenses',{ledger_id:plot,date:'2026-11-13',description:'Refused earlier',amount:111})).data.id;
  assert.equal((await sync()).ok,true);
  const oldFile=join(work,'refused-earlier.pdf');writeFileSync(oldFile,sample.pdf);
  const oldId=await store.addFile(old,{path:oldFile,name:'refused-earlier.pdf',mime:'application/pdf',size:sample.pdf.length,sha256:await sha256Hex(sample.pdf)});
  await store.db.run("UPDATE files SET status='conflict', error='This receipt can only be attached to an entry recorded on this phone.' WHERE id=?",[oldId]);
  const listed=(await store.attention()).files.find(f=>f.id===oldId);assert.ok(listed,'listed on Needs attention');assert.equal(listed.description,'Refused earlier');assert.match(listed.error,/recorded on this phone/);
  const failedBefore=(await store.counts()).files_failed;
  assert.equal((await sync()).ok,true);
  assert.equal((await store.filesFor(old))[0].status,'synced','sent once Windows says it takes these receipts');
  assert.equal((await store.attention()).files.some(f=>f.id===oldId),false);assert.equal((await store.counts()).files_failed,failedBefore-1);
  pcRow=(await pcLedger(plot)).items.find(x=>x.id===old);assert.equal(pcRow.att,1);
  // Any other refusal stays, and Send again puts it back into the queue.
  const other=join(work,'other.pdf');writeFileSync(other,sample.pdf);
  const otherId=await store.addFile(old,{path:other,name:'other.pdf',mime:'application/pdf',size:sample.pdf.length,sha256:await sha256Hex(sample.pdf)});
  await store.db.run("UPDATE files SET status='failed', error='Some other reason' WHERE id=?",[otherId]);
  await sync();assert.equal((await store.filesFor(old)).find(f=>f.id===otherId).status,'failed','other refusals are not retried by themselves');
  await store.retryFile(otherId);assert.equal((await store.filesFor(old)).find(f=>f.id===otherId).status,'pending');
  await store.removeFile(otherId);assert.equal((await store.filesFor(old)).some(f=>f.id===otherId),false);

  // The same receipt flow on an entry this phone recorded: held offline, then stored exactly once.
  const {ids}=await store.saveGroup({ledger_id:plot,date:'2026-11-13',lines:[{description:'Phone receipt target',amount:457}]});
  assert.equal((await sync()).ok,true);
  const before=await pcLedger(plot), file=join(work,'later-phone-receipt.pdf');writeFileSync(file,sample.pdf);
  const f={path:file,name:'later-phone-receipt.pdf',mime:'application/pdf',size:sample.pdf.length,sha256:await sha256Hex(sample.pdf)};
  net.up=false;const aid=await store.addFile(ids[0],f);await restartPhone();
  assert.equal((await store.filesFor(ids[0]))[0].status,'pending');assert.equal((await sync()).ok,false);
  net.up=true;assert.equal((await sync()).ok,true);assert.equal((await sync()).ok,true);
  const after=await pcLedger(plot);assert.equal(after.total,before.total,'a receipt never changes the register total');
  assert.equal(after.items.filter(x=>x.id===ids[0]).length,1);assert.equal(after.items.filter(x=>x.id===ids[0])[0].att,1);
  const attached=await pc('GET','/api/attachment/'+aid);assert.equal(attached.status,200);
  assert.equal(Buffer.compare(Buffer.from(attached.data),sample.pdf),0);
  assert.equal((await store.filesFor(ids[0]))[0].status,'synced');
});
test('receipt insertion with a new or edited entry is atomic', async () => {
  const before=(await db.query('SELECT count(*) n FROM local'))[0].n;
  await assert.rejects(store.saveGroup({ledger_id:plot,date:'2026-11-13',lines:[{description:'Bad attachment transaction',amount:1}],files:[{path:null,name:'bad',mime:'image/png',sha256:'a'.repeat(64),size:1}]}));
  assert.equal((await db.query('SELECT count(*) n FROM local'))[0].n,before);
  const fpath=join(work,'edit-receipt.pdf');writeFileSync(fpath,sample.pdf);
  const f={path:fpath,name:'edit-receipt.pdf',mime:'application/pdf',size:sample.pdf.length,sha256:await sha256Hex(sample.pdf)};
  const {ids}=await store.saveGroup({ledger_id:home,date:'2026-11-13',lines:[{description:'Pending edit with receipt',amount:11}]});
  await store.updateLocal(ids[0],{description:'Pending edit saved',amount:12},[f]);
  assert.equal((await store.filesFor(ids[0])).length,1);assert.equal((await sync()).ok,true);
  const row=(await pcLedger(home)).items.find(x=>x.id===ids[0]);assert.equal(row.amount,12);assert.equal(row.att,1);
});
test('receipt queued for Windows entry is held for review after Windows restore', async () => {
  const created=(await pc('POST','/api/expenses',{ledger_id:home,date:'2026-11-13',description:'Restore receipt target',amount:71})).data.id;
  assert.equal((await sync()).ok,true);
  const bk=(await pc('POST','/api/backup/save',{})).data;
  const fpath=join(work,'restore-receipt.pdf');writeFileSync(fpath,sample.pdf);
  const id=await store.addFile(created,{path:fpath,name:'restore.pdf',mime:'application/pdf',size:sample.pdf.length,sha256:await sha256Hex(sample.pdf)});
  const ins=(await pc('POST','/api/restore/inspect-path',{path:bk.path})).data;
  assert.equal((await pc('POST','/api/restore/apply',{token:ins.token,mode:'replace'})).status,200);
  assert.equal((await sync()).ok,true);
  const f=(await store.filesFor(created)).find(x=>x.id===id);assert.equal(f.status,'conflict');
  assert.equal((await pc('GET','/api/attachment/'+id)).status,404);
  assert.equal(Buffer.compare(readFileSync(fpath),sample.pdf),0);
});
test('a removed phone cannot sync and its queued entries stay safely on the phone', async () => {
  const id = await store.meta('device_id');
  await store.saveGroup({ ledger_id: home, date: '2026-11-14', lines: [{ description: 'Queued while revoked', amount: 999 }] });
  const n = (await pcLedger(home)).items.length;
  assert.equal((await pc('POST', '/api/lan/sync/revoke', { id })).status, 200);
  const r = await sync(); assert.equal(r.ok, false); assert.equal(r.code, 'revoked');
  assert.equal((await pcLedger(home)).items.length, n);
  assert.equal((await db.query(`SELECT count(*) n FROM local WHERE status='pending'`))[0].n, 1, 'still queued on the phone');
  assert.equal((await pc('GET', '/api/meta?ledger=' + plot)).data.reserved_vouchers.length, 0, 'held voucher numbers were released');
  // pairing again (same phone data) delivers the queued entry exactly once
  net.address = '10.0.0.5'; await engine.pair(await pairText());
  assert.equal((await sync()).ok, true); assert.equal((await pcLedger(home)).items.filter(x => x.description === 'Queued while revoked').length, 1);
});
test('realistic size: 3,000-entry register and 150 queued entries', async () => {
  const lines = Array.from({ length: 500 }, (_, i) => ({ description: `Bulk ${i}`, amount: i + 1 }));
  const big = (await pc('POST', '/api/ledgers', { name: 'Big plot', type: 'plot', opening: 0 })).data.id;
  for (let k = 0; k < 6; k++) assert.equal((await pc('POST', '/api/expenses/batch', { ledger_id: big, date: `2026-0${k + 1}-15`, voucher: `V${k + 1}`, lines })).status, 200);
  let t = Date.now(); assert.equal((await sync()).ok, true); const pull = Date.now() - t;
  const v = await store.view(big); assert.equal(v.items.length, 3000); assert.equal(v.totals.computer, 6 * (500 * 501 / 2));
  for (let i = 0; i < 150; i++) await store.saveGroup({ ledger_id: big, date: '2026-11-15', lines: [{ description: `Queued ${i}`, amount: 3 }] });
  t = Date.now(); assert.equal((await sync()).ok, true); const push = Date.now() - t;
  assert.equal((await pcLedger(big)).items.length, 3150); assert.equal((await store.view(big)).totals.unsynced_count, 0);
  console.log(`      3,000-entry pull ${pull} ms; 150-entry push + refresh ${push} ms`);
});
test('200 queued entries fit Windows 2.7.10 MAX_OPS without loss', async () => {
  const limit = (await pc('POST', '/api/ledgers', { name: 'Bulk limit plot', type: 'plot', opening: 0 })).data.id;
  for (let i = 0; i < 200; i++) await store.saveGroup({ ledger_id: limit, date: '2026-11-16', lines: [{ description: `Limit ${i}`, amount: i + 1 }] });
  const t = Date.now();
  assert.equal((await sync()).ok, true);
  const ms = Date.now() - t;
  const server = (await pcLedger(limit)).items;
  const view = await store.view(limit);
  assert.equal(server.length, 200, 'Windows received all 200 entries');
  assert.equal(view.totals.computer, 200 * 201 / 2, 'phone total matches the exact sum');
  assert.equal(view.totals.unsynced_count, 0, 'nothing was left queued');
  assert.equal(new Set(server.map(x => x.id)).size, 200, 'every entry has a distinct id');
  console.log(`      200-entry push + refresh ${ms} ms`);
});
test('Windows 2.7.10 wire protocol and row fields have not drifted from the phone', async () => {
  const w = readFileSync(join(win, 'sync.py'), 'utf8').replace(/\r\n/g, '\n');
  const a = readFileSync(join(here, '..', 'src', 'core', 'sync.js'), 'utf8').replace(/\r\n/g, '\n');
  assert.match(w, /^PROTOCOL=1;MIN_PROTOCOL=1$/m, 'Windows protocol must stay 1');
  assert.match(w, /^MAX_OPS=200$/m, 'Windows operation limit must stay 200');
  assert.match(w, /^CHUNK_MAX=600_000\b/m, 'Windows receipt chunk limit must stay 600000');
  assert.equal(w.match(/^ROW_FIELDS=\((.*)\)$/m)?.[1], "'id','date','voucher','description','category','subcategory','qty','rate','unit','amount','direction','created_at','updated_at','rate_basis','note'", 'pulled row fields must match exactly');
  assert.equal(PROTOCOL, 1, 'phone protocol must stay 1');
  assert.match(a, /const CHUNK = 256 \* 1024/, 'phone receipt chunks must stay below the Windows limit');
});
test('Shared Bill from phone: sealed list/preview/add is metadata-only and replay-safe', async () => {
  const lid = (await pc('POST', '/api/ledgers', { name: 'Phone shared bill plot', type: 'plot', opening: 0 })).data.id;
  const ids = [];
  for (const [d, a, v] of [['Bill item 1', 15000, 'SB1'], ['Bill item 2', 8500, 'SB2'], ['Forgotten item', 2750, 'SB3']])
    ids.push((await pc('POST', '/api/expenses', { ledger_id: lid, date: '2026-11-20', description: d, amount: a, voucher: v, category: 'Material', qty: 2 })).data.id);
  const gid = 'c'.repeat(32);
  const created = await pc('POST', '/api/purchase-group/from-existing', { id: gid, ledger_id: lid, expense_ids: ids.slice(0, 2), voucher: 'SB-1' });
  assert.equal(created.status, 200, JSON.stringify(created.data));
  // One group-owned receipt, plus a separate receipt on the forgotten entry.
  const sourceAtt = (await pc('POST', `/api/expense/${ids[0]}/attachments`, undefined, { name: 'group-source.jpg', data: sample.jpg })).data;
  const reused = await pc('POST', `/api/purchase-group/${gid}/reuse-bill`, { attachment_id: sourceAtt.id });
  assert.equal(reused.status, 200, JSON.stringify(reused.data));
  const ownAtt = (await pc('POST', `/api/expense/${ids[2]}/attachments`, undefined, { name: 'own.jpg', data: sample.jpg })).data;
  assert.ok(ownAtt.id && ownAtt.id !== sourceAtt.id, 'the new entry keeps its own receipt row');
  assert.equal((await sync()).ok, true, 'phone pulls the confirmed rows');

  const fields = ['id', 'date', 'voucher', 'description', 'category', 'subcategory', 'qty', 'unit', 'rate', 'amount', 'direction', 'created_at', 'updated_at', 'rate_basis'];
  const shape = x => Object.fromEntries(fields.map(k => [k, x[k] ?? null]));
  // The group receipt is shown read-only on every member; classify it separately
  // from a receipt that actually belongs to the entry.
  const counts = async () => Object.fromEntries(await Promise.all(ids.map(async id => {
    const items = (await pc('GET', `/api/expense/${id}/attachments`)).data.items;
    const own = items.filter(x => !x.shared_group), shared = items.filter(x => x.shared_group);
    return [id, { ownIds: own.map(x => x.id), sharedIds: shared.map(x => x.id) }];
  })));
  const before = (await pcLedger(lid)).items.map(shape);
  const groupBefore = (await pc('GET', '/api/purchase-group/' + gid)).data;
  assert.ok(groupBefore.bill && groupBefore.bill.id, 'the existing group already owns its receipt');
  const receiptSha = await sha256Hex(sample.jpg);
  assert.equal(groupBefore.bill.sha256, receiptSha);
  const beforeCounts = await counts();
  assert.equal(before.length, 3);
  assert.deepEqual(beforeCounts, {
    [ids[0]]: { ownIds: [sourceAtt.id], sharedIds: [groupBefore.bill.id] },
    [ids[1]]: { ownIds: [], sharedIds: [groupBefore.bill.id] },
    [ids[2]]: { ownIds: [ownAtt.id], sharedIds: [] },
  });

  const entry = await engine.sharedBillForEntry(ids[2]);
  assert.equal(entry.ledger_id, lid);
  assert.equal(entry.group, null, 'Windows confirms the forgotten entry is ungrouped');
  assert.equal((await engine.sharedBillForEntry(ids[0])).group.id, gid, 'existing members stay grouped');
  const list = await engine.sharedBillList(lid);
  assert.equal(list.groups.length, 1);
  assert.equal(list.groups[0].id, gid);
  assert.equal(list.groups[0].item_count, 2);
  assert.equal(list.groups[0].total, 23500);

  const preview = (await engine.sharedBillPreview(gid, lid, [ids[2]])).preview;
  assert.equal(preview.item_count, 3);
  assert.equal(preview.total, 26250);
  assert.deepEqual(preview.new_expense_ids, [ids[2]]);
  assert.equal(preview.bill.id, groupBefore.bill.id, 'preview keeps the original group receipt');
  assert.equal(preview.attachment_id, groupBefore.attachment_id);
  assert.deepEqual(preview.items.map(x => x.id), [...ids.slice(0, 2), ids[2]], 'preview appends in order');
  assert.deepEqual((await pcLedger(lid)).items.map(shape), before, 'preview wrote nothing');
  assert.deepEqual((await pc('GET', '/api/purchase-group/' + gid)).data, groupBefore, 'preview changed no group metadata');

  const opId = 'd'.repeat(32);
  const added = await engine.sharedBillAdd(gid, lid, [ids[2]], opId);
  assert.equal(added.replayed, false);
  assert.equal(added.group.item_count, 3);
  const replay = await engine.sharedBillAdd(gid, lid, [ids[2]], opId);
  assert.equal(replay.replayed, true, 'same op id returns the stored result');
  assert.equal(replay.group.item_count, 3);
  await assert.rejects(engine.sharedBillAdd(gid, lid, [ids[0]], opId), /different bill or entry/i, 'same op id cannot add a different entry');
  // A collision with a normal push op must never replay as a shared-bill success.
  const foreignOp = 'e'.repeat(32);
  const meta = await store.metaAll();
  const sql = "import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);c.execute('INSERT INTO sync_ops(op_id,device_id,kind,entity_id,result,at) VALUES (?,?,?,?,?,?)',(sys.argv[2],sys.argv[3],'expense_add','foreign','{}',''));c.commit();c.close()";
  const seeded = spawnSync(py, ['-B', '-c', sql, join(pcHome, 'kharchabook.sqlite3'), foreignOp, meta.device_id], { encoding: 'utf8' });
  assert.equal(seeded.status, 0, seeded.stderr);
  await assert.rejects(engine.sharedBillAdd(gid, lid, [ids[2]], foreignOp), /different operation/i, 'a push op id cannot be replayed as a shared-bill add');
  assert.deepEqual((await engine.sharedBillPreview(gid, lid, [ids[2]])).preview.new_expense_ids, [], 'no duplicate link');

  assert.deepEqual((await pcLedger(lid)).items.map(shape), before, 'no row, voucher, amount or date changed on Windows');
  const afterCounts = await counts();
  for (const id of ids) assert.deepEqual(afterCounts[id].ownIds, beforeCounts[id].ownIds, 'no own receipt moved between entries');
  assert.deepEqual(afterCounts[ids[0]].sharedIds, beforeCounts[ids[0]].sharedIds);
  assert.deepEqual(afterCounts[ids[1]].sharedIds, beforeCounts[ids[1]].sharedIds);
  assert.deepEqual(afterCounts[ids[2]].sharedIds, [groupBefore.bill.id], 'the new member only gains the read-only group-bill clip');
  const group = (await pc('GET', '/api/purchase-group/' + gid)).data;
  assert.equal(group.item_count, 3);
  assert.equal(group.total, 26250);
  assert.deepEqual(group.expense_ids, [...ids.slice(0, 2), ids[2]], 'original ids stay in order and only the new id is appended');
  assert.deepEqual(group.items.map(x => x.id), [...ids.slice(0, 2), ids[2]]);
  assert.equal(group.bill.id, groupBefore.bill.id, 'original group receipt id is unchanged');
  assert.equal(group.bill.sha256, receiptSha, 'original group receipt bytes are unchanged');
  assert.equal(await sha256Hex(new Uint8Array((await pc('GET', '/api/attachment/' + group.bill.id)).data)), receiptSha);
  const same = (await engine.sharedBillPreview(gid, lid, [ids[0]])).preview;
  assert.deepEqual(same.new_expense_ids, [], 'an existing member is a harmless replay, not a duplicate link');
  assert.equal(same.replayed, true);
  // Adding an entry that is already a member records 'added: []'. Retrying that same op id (lost reply)
  // must replay the stored result, not fail as 'a different bill or entry'.
  const memberOp = 'f'.repeat(32);
  const memberAdd = await engine.sharedBillAdd(gid, lid, [ids[0]], memberOp);
  assert.deepEqual(memberAdd.added, [], 'an existing member adds nothing');
  const memberRetry = await engine.sharedBillAdd(gid, lid, [ids[0]], memberOp);
  assert.equal(memberRetry.replayed, true, 'retry of a no-change add replays cleanly');
  await assert.rejects(engine.sharedBillAdd(gid, lid, [ids[1]], memberOp), /different bill or entry/i, 'that op id still cannot be reused for another entry');
  assert.equal((await pc('GET', '/api/purchase-group/' + gid)).data.item_count, 3, 'still exactly three items');
});
test('201 provisional voucher numbers reach Windows in bounded batches, none lost', async () => {
  const bulk = (await pc('POST', '/api/ledgers', { name: 'Voucher batch plot', type: 'plot', opening: 0 })).data.id;
  const ids = [];
  for (let i = 0; i < 201; i++) ids.push((await store.saveGroup({ ledger_id: bulk, date: '2026-11-17', provisional: true, lines: [{ description: `Provisional ${i}`, amount: 7 }] })).ids[0]);
  assert.equal((await sync()).ok, true, 'entries reach Windows with the voucher still blank');
  for (const [i, id] of ids.entries()) await store.assignVoucher(id, `B${1000 + i}`);
  const t = Date.now();
  const result = await sync();
  assert.equal(result.ok, true, 'assignment must not be rejected by the Windows 200-op limit: ' + JSON.stringify(result));
  const ms = Date.now() - t;
  const rows = (await pcLedger(bulk)).items;
  assert.equal(rows.length, 201, 'Windows still has exactly one row per entry');
  for (const [i, id] of ids.entries()) assert.equal(rows.find(x => x.id === id)?.voucher, `B${1000 + i}`, 'original entry id keeps its assigned voucher');
  assert.equal(new Set(rows.map(x => x.voucher)).size, 201, 'every voucher is distinct');
  assert.equal((await db.query('SELECT count(*) n FROM local WHERE voucher_op IS NOT NULL'))[0].n, 0, 'no assignment is left queued');
  assert.equal((await sync()).ok, true, 'a second sync is harmless');
  assert.equal((await pcLedger(bulk)).items.length, 201, 'no duplicate rows');
  console.log(`      201-voucher assignment + refresh ${ms} ms`);
});

import { readBasis, purchaseGross, reviewAmount } from '../src/core/rate_basis.js';
import vm from 'node:vm';

test('rate basis, rounding, and confirmation agree across both apps', async () => {
  const context = {window: {}};
  globalThis.window = {};
  vm.runInNewContext(readFileSync(join(win, 'static', 'rate_basis.js'), 'utf8'), context);
  for (const [basis, gross, review, scope] of [
    [readBasis, purchaseGross, reviewAmount, globalThis],
    [context.window.KBRateBasis.readBasis, context.window.KBRateBasis.purchaseGross,
      context.window.KBRateBasis.reviewAmount, context],
  ]) {
    assert.equal(gross(7000, 23000, 1000), 161000);
    assert.equal(gross(7000, 23000, 1), 161000000);
    assert.equal(gross(3, 0.25, 1), 1);
    assert.equal(gross(2, 10, 8), 3);
    assert.equal(basis(''), null);
    assert.throws(() => basis('0'), /whole quantity/);
    assert.throws(() => basis('1.5'), /whole quantity/);
    let calls = 0;
    scope.window.confirm = message => { assert.match(message, /rate basis/); return ++calls > 1; };
    const unchanged = new Set();
    assert.equal(review(7000, 23000, 1000, 161000, unchanged, String), true);
    assert.equal(review(7000, 23000, 1, 161000000, unchanged, String), false);
    assert.equal(review(7000, 23000, 1, 161000000, unchanged, String), true);
    assert.equal(review(7000, 23000, 1, 161000000, unchanged, String), true);
    assert.equal(calls, 2);
  }
});

test('issue 79: old Windows without the insights route keeps verified figures and never guesses', async () => {
  net.up = true; net.dropReplies = 0; net.failAfter = Infinity;
  const fresh = await refreshSnapshot(store, engine, 'hisab');
  assert.ok(fresh.data && typeof fresh.data.register_total === 'number');

  // A pre-route Windows PC seals back {error:'unknown_route'} (sync.py::_route on old builds);
  // SyncEngine surfaces that as Error('unknown_route'). Reproduce that reply without faking money.
  const realCall = engine.call.bind(engine);
  const oldPc = new SyncEngine({ store, http, files, deviceName: 'Test phone' });
  oldPc.call = async (route, body, opts) => {
    if (route === 'insights_snapshot') throw new Error('unknown_route');
    return realCall(route, body, opts);
  };

  const stale = await readSnapshot(store, oldPc, 'hisab', { refresh: true });
  assert.equal(stale.cached, true);
  assert.equal(stale.stale, true);
  assert.match(stale.error, /unknown_route/);
  assert.equal(stale.data.register_total, fresh.data.register_total, 'last verified figures must be retained');

  // A view with no saved snapshot yields an empty, clearly-marked result — never a crash or a guessed number.
  const never = await readSnapshot(store, oldPc, 'party_detail', { refresh: true, body: { party_key: 'missing-' + Date.now() } });
  assert.equal(never.data, null);
  assert.equal(never.stale, true);
  assert.match(never.error, /unknown_route/);

  // Sync-time refresh reports all four views but never overwrites a good saved snapshot.
  assert.equal((await refreshAllSnapshots(store, oldPc)).length, 6);   // every view, Stage Hisaab and the weekly report included
  const stillGood = await readSnapshot(store, engine, 'hisab');
  assert.equal(stillGood.data.register_total, fresh.data.register_total);
  assert.equal(stillGood.error, '', 'a transient old-PC error must not be stored as a financial value');
});

test('Android offline multiline, restart, older PC safeguard, sync and edit', async () => {
  const register = (await pc('POST', '/api/ledgers', { name:'Rate basis test', type:'plot' })).data.id;
  await openPhone();
  await engine.pair(await pairText());
  assert.equal((await sync()).ok, true);
  net.up = false;
  const date = '2026-11-14';
  const {ids: [id, feeId]} = await store.saveGroup({ledger_id:register,date,voucher:'V42',lines:[
    {description:'Bricks', qty:7000, rate:23000, rate_basis:1000, amount:161000},
    {description:'Cartage', amount:500},
  ]});
  await restartPhone();
  assert.equal((await store.local(id)).rate_basis,1000);
  assert.equal((await pcLedger(register)).items.length,0);
  net.up = true;
  const call = engine.call.bind(engine);
  engine.call = async (route,...args) => {
    const report = await call(route,...args);
    if(route==='hello') delete report.rate_basis;
    return report;
  };
  assert.equal((await sync()).code,'rate_basis');
  assert.equal((await store.local(id)).status,'pending');
  assert.equal((await pcLedger(register)).items.length,0);
  engine.call = call;
  const result = await sync();
  assert.equal(result.ok,true,result.error);
  const view = await store.view(register);
  const original = view.items.find(r=>r.id===id);
  assert.deepEqual([original.amount,original.rate_basis,original.voucher],[161000,1000,'V42']);
  assert.equal(view.items.find(r=>r.id===feeId).voucher,'V42');
  await store.queueCommittedEdit(original,{date,qty:6000,amount:138000});
  assert.equal((await sync()).ok,true);
  assert.equal((await sync()).ok,true);
  const rows=(await pcLedger(register)).items;
  assert.equal(rows.length,2);
  const edited=rows.find(r=>r.id===id);
  assert.deepEqual([edited.amount,edited.rate_basis,edited.voucher,edited.created_at],
    [138000,1000,'V42',original.created_at]);
});

test('Windows register permission, offline edit restart, old server and Windows conflict', async () => {
  await openPhone();
  const lid=(await pc('POST','/api/ledgers',{name:'Historical',type:'plot'})).data.id;
  const exp=(await pc('POST','/api/expenses',{ledger_id:lid,date:'2026-10-05',voucher:'V8',
    description:'Material',qty:7000,rate:23000,rate_basis:1000,amount:161000})).data;
  await engine.pair(await pairText());
  assert.equal((await sync()).ok,true);
  let row=(await store.view(lid)).items[0];
  assert.equal(await store.canEditCommitted(row),false);
  assert.equal((await pc('POST','/api/lan/sync/register-edit',{id:await store.meta('device_id'),allowed:true})).status,200);
  assert.equal((await sync()).ok,true);
  row=(await store.view(lid)).items[0];
  assert.equal(await store.canEditCommitted(row),true);
  net.up=false;
  await store.queueCommittedEdit(row,{date:row.date,qty:6000,amount:138000});
  await restartPhone();
  assert.equal((await store.view(lid)).totals.computer,161000);
  const op=(await store.committedEdit(exp.id)).op_id;
  const call=engine.call.bind(engine);
  net.up=true;
  engine.call=async(route,...args)=>{
    const result=await call(route,...args);
    if(route==='hello')delete result.register_edits;
    return result;
  };
  assert.equal((await sync()).ok,true);
  assert.equal((await store.committedEdit(exp.id)).op_id,op);
  assert.match((await store.committedEdit(exp.id)).error,/allow register edits/i);
  engine.call=call;
  assert.equal((await sync()).ok,true);
  assert.equal(await store.committedEdit(exp.id),null);
  const current=(await store.view(lid)).items[0];
  assert.deepEqual([current.amount,current.voucher,current.created_at,current.rate_basis],[138000,'V8',row.created_at,1000]);
  await store.queueCommittedEdit(current,{date:row.date,description:'Phone edit'});
  const existing=(await pcLedger(lid)).items[0];
  assert.equal((await pc('PUT','/api/expense/'+exp.id,{...existing,description:'Windows newer edit'})).status,200);
  assert.equal((await sync()).ok,true);
  assert.equal((await store.committedEdit(exp.id)).status,'conflict');
  assert.equal((await pcLedger(lid)).items[0].description,'Windows newer edit');
});

test('issue 79: sealed Windows snapshots, offline stale cache and no local mutation', async () => {
  net.up = true; net.dropReplies = 0; net.failAfter = Infinity;
  const opId = (await import('node:crypto')).randomUUID().replaceAll('-', '');
  const insightLedger = (await pc('POST', '/api/ledgers', { name: 'Insights Test Ledger', type: 'plot', opening: 0 })).data.id;
  const made = await pc('POST', '/api/payables?ledger=' + insightLedger, {
    op_id: opId, party: 'Integrity Suppliers', reference: 'INS-1',
    description: 'Test timber bill', invoice_date: '2026-11-13', amount: 18000,
  });
  assert.equal(made.status, 200, JSON.stringify(made.data));
  const before = (await pc('GET', '/api/ledger/' + insightLedger)).data;
  const summary = (await pc('GET', '/api/accounting/summary')).data;
  assert.deepEqual(await refreshAllSnapshots(store, engine), []);

  const hisab = await readSnapshot(store, engine, 'hisab');
  assert.equal(hisab.data.register_total, summary.register_total);
  assert.equal(hisab.data.reconciles, summary.reconciles);
  const udhaar = await readSnapshot(store, engine, 'udhaar');
  const bill = udhaar.data.bills.find(b => b.id === made.data.bill_id);
  assert.deepEqual([bill.party, bill.amount, bill.remaining], ['Integrity Suppliers', 18000, 18000]);
  const parties = await readSnapshot(store, engine, 'parties');
  const party = parties.data.parties.find(p => p.name === 'Integrity Suppliers');
  assert.ok(party, 'supplier from Windows payables must be listed');
  const detail = await refreshSnapshot(store, engine, 'party_detail', { party_key: party.id });
  assert.ok(detail.data.rows.some(r => r.kind === 'bill' && r.reference === 'INS-1'));
  const projects = await readSnapshot(store, engine, 'projects');
  assert.ok(projects.data.projects.some(p => p.id === insightLedger && typeof p.expenses === 'number'));
  assert.ok(!net.seen.join('').includes('Integrity Suppliers'), 'sealed wire must not expose a supplier name');

  net.up = false;
  const cached = await readSnapshot(store, engine, 'hisab', { refresh: true });
  assert.equal(cached.stale, true); assert.equal(cached.offline, true);
  assert.equal(cached.data.register_total, summary.register_total);
  await restartPhone();
  const persisted = await readSnapshot(store, engine, 'hisab');
  assert.equal(persisted.cached, true); assert.equal(persisted.data.register_total, summary.register_total);
  net.up = true;
  assert.deepEqual((await pc('GET', '/api/ledger/' + insightLedger)).data, before, 'snapshots never touched the Windows register');
});

test('tailscale address is validated and used before Wi-Fi discovery', async () => {
  assert.equal(manualBase('  http://100.64.0.5:8765/  '), 'http://100.64.0.5:8765');
  assert.equal(manualBase('http://pc.tail123.ts.net:8765'), 'http://pc.tail123.ts.net:8765');
  assert.throws(() => manualBase('http://192.168.1.5:8765'), /Tailscale address/);
  assert.throws(() => manualBase('https://100.64.0.5:8765'), /http:\/\//);
  assert.throws(() => manualBase('http://100.64.0.5:8765/extra'), /no extra path/);
  net.address = '100.64.0.5';
  await store.setMeta('manual_base', 'http://100.64.0.5:' + port);
  net.calls = 0;
  const r = await sync(); assert.equal(r.ok, true, r.error);
  assert.ok(net.calls < 8, 'the tailnet address was used directly, without a /24 scan');
  assert.equal((await engine.state()).manual_base, 'http://100.64.0.5:' + port);
});
test('an unreachable tailscale address falls back to the LAN, never scans the tailnet', async () => {
  await store.setMeta('manual_base', 'http://100.64.9.9:' + port);
  net.calls = 0; net.urls = [];
  const r = await sync(); assert.equal(r.code, 'unreachable');
  const dead = 'http://100.64.9.9:' + port + '/api/sync';
  const probes = net.urls.filter(u => u !== dead);
  assert.ok(!probes.some(u => new URL(u).hostname.startsWith('100.')), 'no tailnet subnet was scanned');
  assert.ok(probes.some(u => new URL(u).hostname.startsWith('10.0.0.')), 'only the saved LAN subnet was searched');
  await store.setMeta('manual_base', ''); net.address = '10.0.0.5';
  assert.equal((await sync()).ok, true, 'Wi-Fi discovery still works after clearing the address');
});
test('one pairing works on Tailscale and on local Wi-Fi without re-pairing', async () => {
  await store.setMeta('manual_base', 'http://100.64.0.5:' + port);
  net.address = '10.0.0.5';                        // away from the tailnet, back on home Wi-Fi
  net.seen = [];
  assert.equal((await sync()).ok, true, 'the LAN address saved by the same pairing still works');
  assert.ok(net.seen.length > 0, 'hello used one of the two saved addresses');
  assert.ok(net.seen.some(x => x.length > 200), 'sealed requests were sent');
  await store.setMeta('manual_base', '');
});

test('a different Wi-Fi subnet is found automatically with the same pairing', async () => {
  await store.setMeta('manual_base', '');
  await store.setMeta('base', 'http://10.0.0.5:' + port);
  net.address = '192.168.2.5';                 // ghar/office alag subnet, Tailscale off
  const r = await sync(); assert.equal(r.ok, true, r.error);
  assert.equal(await store.meta('base'), 'http://192.168.2.5:' + port);
  net.address = '10.0.0.5';
});
const selected = process.argv.includes('--register-edits') ? tests.filter(([n]) => /rate basis|Android offline multiline|Windows register permission/.test(n))
  : process.argv.includes('--kb22') ? tests.filter(([n]) => /rate basis|Android offline multiline/.test(n))
  : process.argv.includes('--address-move') ? [tests[0], ...tests.filter(([name]) => name.startsWith('computer address change'))]
  : tests;
let failed = 0;
for (const [name, fn] of selected) {
  try { await fn(); console.log('PASS  ' + name); }
  catch (e) { failed++; console.log('FAIL  ' + name + '\n      ' + String(e && e.stack || e).split('\n').slice(0, 5).join('\n      ')); break; }
}
console.log(failed ? '\nSTOPPED AT FIRST FAILURE' : `\nALL ${selected.length} PASSED`);
try { db.close(); } catch (e) {}
proc.stdin.write('quit\n'); proc.stdin.end();
setTimeout(() => { try { proc.kill(); } catch (e) {} try { rmSync(work, { recursive: true, force: true }); } catch (e) {} process.exit(failed ? 1 : 0); }, 500);
