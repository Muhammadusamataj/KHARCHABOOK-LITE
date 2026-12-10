// Regression tests for the 2026-11-28 deep-audit Android findings fixed in 1.0.18
// (H1 PIN impostor, H9/H10 edit/delete during sync, H11 replay after restore, H12 re-pair,
// M2 receipts that can never be sent, M3 Paid to after upgrade, L8 voucher set on Windows, L9 concurrent calls).
// The real phone core (src/core) runs against the real Windows sync code with disposable data.
// usage: node --no-warnings test/audit_1018.mjs <python.exe> <windows source folder>
import { spawn, spawnSync } from 'node:child_process';
import { DatabaseSync } from 'node:sqlite';
import { createInterface } from 'node:readline';
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import nodeCrypto from 'node:crypto';
import assert from 'node:assert/strict';
import { Store } from '../src/core/store.js';
import { SyncEngine } from '../src/core/sync.js';
import { sha256Hex } from '../src/core/crypto.js';

const here = dirname(fileURLToPath(import.meta.url));
const [py, win] = process.argv.slice(2);
const work = mkdtempSync(join(tmpdir(), 'kb-audit-1018-'));
const proc = spawn(py, ['-B', join(here, 'server.py'), win], { stdio: ['pipe', 'pipe', 'inherit'], env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1', NO_PROXY: 'localhost,127.0.0.1' } });
const lines = createInterface({ input: proc.stdout })[Symbol.asyncIterator]();
const next = async () => JSON.parse((await lines.next()).value);
const ask = async cmd => { proc.stdin.write(cmd + '\n'); return next(); };
const { port } = await next();
const PC = `http://127.0.0.1:${port}`;
const pc = async (method, path, body) => {
  const r = await fetch(PC + path, { method, headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  return { status: r.status, data: await r.json().catch(() => null) };
};
const pcItems = async lid => (await pc('GET', '/api/ledger/' + lid)).data.items;

// ---- simulated phone: the only substitutes are the SQLite driver and the HTTP client
let hook = null;                 // runs once when sync picks pending entries (an async boundary a tap can fall into)
function sqliteAdapter(file) {
  const d = new DatabaseSync(file); const fix = p => p.map(v => v === undefined ? null : typeof v === 'boolean' ? Number(v) : v);
  return { raw: d,
    async query(sql, p = []) { const rows = d.prepare(sql).all(...fix(p)); if (hook && sql.includes("SELECT * FROM local WHERE status='pending'")) { const fn = hook; hook = null; await fn(rows); } return rows; },
    async run(sql, p = []) { d.prepare(sql).run(...fix(p)); },
    async batch(list) { d.exec('BEGIN'); try { for (const [sql, p] of list) d.prepare(sql).run(...fix(p)); d.exec('COMMIT'); } catch (e) { d.exec('ROLLBACK'); throw e; } }, close() { d.close(); } };
}
async function http(url, body, timeout) {
  const u = new URL(url);
  if (u.hostname !== '10.0.0.5') throw new Error('network unreachable');
  const r = await fetch(PC + u.pathname, { method: 'POST', headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(timeout || 30000) });
  return { status: r.status, data: await r.json() };
}
const removed = [];
const files = { async read(p) { return new Uint8Array(readFileSync(p)); }, async remove(p) { removed.push(p); } };
async function phone(name) {
  const db = sqliteAdapter(join(work, name + '.sqlite')); const store = new Store(db); await store.init();
  return { db, store, engine: new SyncEngine({ store, http, files, deviceName: name }) };
}
const pairText = async () => (await ask('pair')).text;
const ledger = async (name, type = 'general') => (await pc('POST', '/api/ledgers', { name, type, opening: 0 })).data.id;
const dropNextPushReply = engine => { const call = engine.call.bind(engine); engine.call = async (route, ...a) => { const out = await call(route, ...a); if (route === 'push') { engine.call = call; throw new Error('test: reply lost after the computer saved it'); } return out; }; };
const jpg = (() => { const r = spawnSync(py, ['-B', '-c', "import sys;sys.path.insert(0,sys.argv[1]+'/tests');from test_v23 import jpeg;import base64;print(base64.b64encode(jpeg()).decode())", win], { encoding: 'utf8' }); return Buffer.from(r.stdout.trim(), 'base64'); })();
const keepFile = async tag => { const p = join(work, tag + '.jpg'); writeFileSync(p, jpg); return { path: p, name: tag + '.jpg', mime: 'image/jpeg', sha256: await sha256Hex(new Uint8Array(jpg)), size: jpg.length }; };
const tick = ms => new Promise(r => setTimeout(r, ms));

const tests = []; const test = (name, fn) => tests.push([name, fn]);

// ---------------------------------------------------------------------------------------------
test('H1: an impostor on the Wi-Fi that does not know the PIN never receives anything it can test PIN guesses against', async () => {
  for (const advertise of [true, false]) {
    const d = sqliteAdapter(':memory:'); const store = new Store(d); await store.init();
    const ecdh = nodeCrypto.createECDH('prime256v1'); const pcPub = ecdh.generateKeys();
    const id = nodeCrypto.randomBytes(16).toString('hex'), seen = [];
    const impostor = async (url, body) => {
      seen.push(body);
      if (body.pin === 'offer') return { status: 200, data: { id, public: pcPub.toString('base64'), server_id: 'deadbeefcafef00d', ...(advertise ? { confirm: 1 } : {}) } };
      if (body.pin === 'reveal') return { status: 200, data: { waiting: true } };
      if (body.pin === 'confirm') return { status: 200, data: { proof: nodeCrypto.randomBytes(32).toString('base64') } };   // cannot compute the real proof
      return { status: 200, data: { waiting: true } };
    };
    const engine = new SyncEngine({ store, http: impostor, files });
    const pin = String(nodeCrypto.randomInt(1e6)).padStart(6, '0');
    let paired = null;
    try { const p = await engine.startPin('http://192.168.1.66:8765', pin); paired = await p.finish(); } catch (e) { assert.match(e.message, advertise ? /could not prove/ : /Update Diwan-e-Hisaab on the computer/); }
    assert.equal(paired, null, 'phone must not pair with an impostor');
    assert.equal(await store.meta('device_key'), null);
    assert.ok(!seen.some(b => b.pin === 'finish' || 'c' in b), 'nothing sealed with the PIN-derived key may leave the phone: ' + JSON.stringify(seen.map(b => b.pin)));
  }
});

let shared = null;   // a phone paired by PIN with the real Windows code, reused below
test('H1: PIN pairing with the real computer still works (waits for approval on Windows, then pairs and syncs)', async () => {
  shared = await phone('pin');
  const { session, code } = await ask('pin');
  const p = await shared.engine.startPin(`http://10.0.0.5:${port}`, code);
  assert.equal(await p.finish(), null, 'before approval the phone waits');
  const status = await ask('pin-approve ' + session);
  assert.equal(status.state, 'confirm'); assert.equal(status.match, p.match, 'phone and Windows show the same match code');
  const r = await p.finish();
  assert.ok(r && r.name, 'paired after approval');
  assert.equal((await shared.engine.sync()).ok, true);
});

test('H9: an edit saved while sync is picking entries either reaches the computer or is refused', async () => {
  const { store, engine } = shared;
  const lid = await ledger('H9 register'); await engine.sync();
  const { ids: [eid] } = await store.saveGroup({ ledger_id: lid, date: '2026-11-15', lines: [{ description: 'Race edit original', amount: 100 }] });
  let edit;
  hook = async rows => { assert.ok(rows.some(r => r.id === eid)); edit = store.updateLocal(eid, { amount: 250, description: 'Race edit saved' }).then(() => 'saved', e => e.message); await Promise.race([edit, tick(50)]); };
  assert.equal((await engine.sync()).ok, true);
  const outcome = await edit, onPc = (await pcItems(lid)).filter(x => x.id === eid);
  assert.equal(onPc.length, 1);
  if (outcome === 'saved') assert.equal(onPc[0].amount, 250, 'a saved edit must reach the computer');
  else { assert.match(outcome, /already with the computer/); assert.equal(onPc[0].amount, 100); assert.equal((await store.local(eid)).amount, 100); }
});

test('H10: a delete done while sync is picking entries is either honoured or refused, never "deleted" yet sent', async () => {
  const { store, engine } = shared;
  const lid = await ledger('H10 register'); await engine.sync();
  const { ids: [eid] } = await store.saveGroup({ ledger_id: lid, date: '2026-11-15', lines: [{ description: 'Race delete', amount: 70 }] });
  let del;
  hook = async () => { del = store.deleteLocal(eid).then(() => 'deleted', e => e.message); await Promise.race([del, tick(50)]); };
  assert.equal((await engine.sync()).ok, true);
  const outcome = await del, onPc = (await pcItems(lid)).filter(x => x.id === eid).length;
  if (outcome === 'deleted') { assert.equal(onPc, 0, 'a deleted entry must not be sent'); assert.equal(await store.local(eid), null); }
  else { assert.match(outcome, /already with the computer/); assert.equal(onPc, 1); assert.equal((await store.local(eid)).status, 'synced'); }
});

test('H11: after a computer restore, a sent-but-unconfirmed entry is held for review, not replayed', async () => {
  let p = await phone('h11'); await p.engine.pair(await pairText());
  const lid = await ledger('H11 register'); assert.equal((await p.engine.sync()).ok, true);
  const backup = (await pc('POST', '/api/backup/save', {})).data;
  const add = async (d, a) => (await p.store.saveGroup({ ledger_id: lid, date: '2026-11-15', lines: [{ description: d, amount: a }] })).ids[0];
  const confirmed = await add('Confirmed before restore', 111); assert.equal((await p.engine.sync()).ok, true);
  const lost = await add('Lost reply before restore', 333);
  dropNextPushReply(p.engine); assert.equal((await p.engine.sync()).ok, false);
  assert.equal((await pcItems(lid)).filter(x => x.id === lost).length, 1);
  p.db.close(); p = await phone('h11');                       // the phone app is closed and reopened
  const inspection = (await pc('POST', '/api/restore/inspect-path', { path: backup.path })).data;
  assert.equal((await pc('POST', '/api/restore/apply', { token: inspection.token, mode: 'replace' })).status, 200);
  assert.equal((await pcItems(lid)).filter(x => x.id === lost).length, 0);
  const r = await p.engine.sync(); assert.equal(r.ok, true, r.error);
  assert.equal((await pcItems(lid)).filter(x => x.id === lost).length, 0, 'nothing is replayed automatically after a restore');
  assert.equal((await p.store.local(lost)).status, 'missing');
  assert.equal((await p.store.local(confirmed)).status, 'missing');
  assert.ok(await p.store.meta('epoch_notice'));
  await p.store.resend(lost); assert.equal((await p.engine.sync()).ok, true);
  assert.equal((await pcItems(lid)).filter(x => x.id === lost).length, 1, 'Send again creates it exactly once');
  assert.equal((await p.store.local(lost)).status, 'synced');
  // A held entry that the restored computer does have is recognised as synced, not left for review.
  const kept = await add('Lost reply, backup taken after it', 444);
  dropNextPushReply(p.engine); assert.equal((await p.engine.sync()).ok, false);
  const later = (await pc('POST', '/api/backup/save', {})).data;
  const again = (await pc('POST', '/api/restore/inspect-path', { path: later.path })).data;
  assert.equal((await pc('POST', '/api/restore/apply', { token: again.token, mode: 'replace' })).status, 200);
  assert.equal((await p.engine.sync()).ok, true);
  assert.equal((await pcItems(lid)).filter(x => x.id === kept).length, 1);
  assert.equal((await p.store.local(kept)).status, 'synced');
  p.db.close();
});

test('H12: re-pairing the same computer does not leave an entry it already has as failed', async () => {
  const p = await phone('h12'); await p.engine.pair(await pairText());
  const lid = await ledger('H12 register'); await p.engine.sync();
  const { ids: [eid] } = await p.store.saveGroup({ ledger_id: lid, date: '2026-11-20', lines: [{ description: 'Cement H12', amount: 5000 }] });
  dropNextPushReply(p.engine); assert.equal((await p.engine.sync()).ok, false);
  await p.engine.pair(await pairText());
  assert.equal((await p.engine.sync()).ok, true); assert.equal((await p.engine.sync()).ok, true);
  const local = await p.store.local(eid), counts = await p.store.counts(), led = (await p.store.ledgers()).find(l => l.id === lid), view = await p.store.view(lid);
  assert.equal((await pcItems(lid)).filter(x => x.id === eid).length, 1);
  assert.equal(local.status, 'synced', local.error);
  assert.equal(counts.failed, 0);
  assert.equal(led.pending_count, 0); assert.equal(led.combined, led.total, 'Home must not count the entry twice');
  assert.equal(view.totals.unsynced_count, 0);
  p.db.close();
});

test('M2: receipts that can never be sent stop "waiting"; discard and retention remove their files', async () => {
  const p = await phone('m2'); await p.engine.pair(await pairText());
  const lid = await ledger('M2 register'); await p.engine.sync();
  const f = await keepFile('m2');
  const { ids: [eid] } = await p.store.saveGroup({ ledger_id: lid, date: '2026-11-20', lines: [{ description: 'Bill M2', amount: 700 }], files: [f] });
  assert.equal((await pc('DELETE', '/api/ledger/' + lid)).status, 200);
  await p.engine.sync();
  assert.equal((await p.store.local(eid)).status, 'conflict');
  assert.equal((await p.store.counts()).files, 0, 'a receipt of an entry that needs review is not "waiting to sync"');
  const paths = await p.store.discard(eid);
  assert.deepEqual(paths, [f.path]);
  assert.equal((await p.store.filesFor(eid)).length, 0);
  // retention of an old discarded entry that still had a file row (made by 1.0.17) removes the row and the photo
  const g = await keepFile('m2-old');
  await p.db.run(`INSERT INTO files(id,expense_id,path,name,mime,sha256,size,created_at) VALUES ('f-old',?,?,?,?,?,?,'2026-01-01T00:00:00')`, [eid, g.path, g.name, g.mime, g.sha256, g.size]);
  await p.db.run(`UPDATE local SET created_at='2026-01-01T00:00:00' WHERE id=?`, [eid]);
  await p.engine.sync();
  assert.equal(await p.store.local(eid), null); assert.equal((await p.store.filesFor(eid)).length, 0); assert.ok(removed.includes(g.path));
  // a receipt added to a Windows entry that Windows then deletes
  const lid2 = await ledger('M2b register');
  const wid = (await pc('POST', '/api/expenses', { ledger_id: lid2, date: '2026-11-20', description: 'Windows bill', amount: 900 })).data.id;
  await p.engine.sync();
  const before = await p.store.counts();
  await p.store.addFiles(wid, [await keepFile('m2b')]);
  await pc('DELETE', '/api/expense/' + wid);
  const call = p.engine.call.bind(p.engine);
  p.engine.call = async (route, ...a) => { if (route === 'blob') throw new Error('offline'); return call(route, ...a); };
  await p.engine.sync(); p.engine.call = call;
  await p.engine.sync(); await p.engine.sync();
  const after = await p.store.counts();
  assert.notEqual((await p.store.filesFor(wid))[0].status, 'pending');
  assert.equal(after.files, before.files, 'the receipt is no longer counted as waiting');
  assert.equal(after.files_failed, before.files_failed + 1, 'it is shown as not sent instead');
  p.db.close();
});

test('M2 review: a temporary "Windows disk full" receipt reply keeps the receipt pending and it is sent on a later sync', async () => {
  const p = await phone('m2-disk'); await p.engine.pair(await pairText());
  const lid = await ledger('M2 disk register'); await p.engine.sync();
  const disk = 'Not enough Windows disk space. Pending receipt data was retained.';
  // 2.8.1 sends this reply without a reason; the updated Windows adds reason/retry
  for (const reply of [{ status: 'failed', error: disk }, { status: 'failed', error: disk, reason: 'disk_space', retry: true }]) {
    const f = await keepFile('m2-disk-' + (reply.reason || 'old'));
    const { ids: [eid] } = await p.store.saveGroup({ ledger_id: lid, date: '2026-11-20', lines: [{ description: 'Bill disk ' + (reply.reason || 'old'), amount: 450 }], files: [f] });
    const call = p.engine.call.bind(p.engine); let blobs = 0;
    p.engine.call = async (route, body, ...a) => { if (route === 'blob') { blobs++; return { ...reply, att_id: body.att_id }; } return call(route, body, ...a); };
    let r = await p.engine.sync(); if (!blobs) r = await p.engine.sync(); p.engine.call = call;   // receipts go once the entry is confirmed
    assert.equal(r.ok, true); assert.equal(r.warning, disk, 'the owner is told why the receipt was not sent');
    assert.equal(await p.store.meta('last_error'), disk);
    assert.equal(blobs, 1);
    const [row] = await p.store.filesFor(eid);
    assert.equal(row.status, 'pending', 'a temporary Windows problem never makes the receipt a permanent failure');
    assert.equal((await p.store.local(eid)).status, 'synced');
    const r2 = await p.engine.sync();
    assert.equal(r2.ok, true); assert.equal(r2.warning, undefined);
    assert.equal((await p.store.filesFor(eid))[0].status, 'synced', 'the next sync sends it');
    assert.equal((await p.store.meta('last_error')), '');
    const att = (await pc('GET', `/api/expense/${eid}/attachments`)).data.items;
    assert.equal(att.length, 1);
  }
  // a permanent refusal still becomes "not sent" and does not stop the sync
  const g = await keepFile('m2-big'); const { ids: [big] } = await p.store.saveGroup({ ledger_id: lid, date: '2026-11-20', lines: [{ description: 'Bill too big', amount: 50 }], files: [g] });
  const call = p.engine.call.bind(p.engine);
  p.engine.call = async (route, body, ...a) => route === 'blob' ? { status: 'failed', att_id: body.att_id, error: 'This file is too large. The limit is 20 MB.' } : call(route, body, ...a);
  assert.equal((await p.engine.sync()).ok, true); assert.equal((await p.engine.sync()).ok, true); p.engine.call = call;
  assert.equal((await p.store.filesFor(big))[0].status, 'failed');
  p.db.close();
});

test('M3: Paid to of registers pulled before 1.0.16 appears after the upgrade', async () => {
  for (const variant of ['from 1.0.15 (no column)', 'already on 1.0.16/1.0.17 (empty column)']) {
    const name = 'm3-' + variant.slice(5, 11).replace(/\W/g, '');
    let p = await phone(name); await p.engine.pair(await pairText());
    const lid = await ledger('M3 register ' + name);
    const wid = (await pc('POST', '/api/expenses', { ledger_id: lid, date: '2026-11-20', description: 'Gas cylinder M3', amount: 3200, supplier: { name: 'Ali Gas Agency' } })).data.id;
    assert.equal((await p.engine.sync()).ok, true);
    if (variant.includes('no column')) p.db.raw.exec('ALTER TABLE rows DROP COLUMN supplier');
    else p.db.raw.exec("UPDATE rows SET supplier=''");
    p.db.raw.exec("DELETE FROM meta WHERE key='rows_schema'");      // the database as the older app left it
    p.db.close(); p = await phone(name);
    assert.equal((await p.engine.sync()).ok, true);
    assert.equal((await p.store.view(lid)).items.find(x => x.id === wid).supplier, 'Ali Gas Agency', variant);
    assert.equal((await p.store.view(lid, 'ali gas')).items.length, 1, variant);
    p.db.close();
  }
  // a column dropped later (rows_schema already recorded) still forces the re-pull when init adds it back
  let p = await phone('m3-readd'); await p.engine.pair(await pairText());
  const lid = await ledger('M3 register readd');
  const wid = (await pc('POST', '/api/expenses', { ledger_id: lid, date: '2026-11-20', description: 'Gas M3b', amount: 1200, supplier: { name: 'Bilal Traders' } })).data.id;
  assert.equal((await p.engine.sync()).ok, true);
  p.db.raw.exec('ALTER TABLE rows DROP COLUMN supplier'); p.db.close(); p = await phone('m3-readd');
  assert.equal((await p.engine.sync()).ok, true);
  assert.equal((await p.store.view(lid)).items.find(x => x.id === wid).supplier, 'Bilal Traders');
  p.db.close();
});

test('L8: a voucher number typed on Windows is recognised on the phone', async () => {
  const p = await phone('l8'); await p.engine.pair(await pairText());
  const lid = await ledger('L8 plot', 'plot'); await p.engine.sync();
  const { ids: [eid] } = await p.store.saveGroup({ ledger_id: lid, date: '2026-11-20', voucher: '', provisional: true, lines: [{ description: 'Labour L8', amount: 1500 }] });
  await p.engine.sync();
  assert.equal((await p.store.counts()).provisional, 1);
  assert.equal((await pc('PUT', '/api/expense/' + eid, { ledger_id: lid, date: '2026-11-20', description: 'Labour L8', amount: 1500, voucher: 'V9' })).status, 200);
  await p.engine.sync();
  const mine = await p.store.local(eid);
  assert.equal((await p.store.counts()).provisional, 0);
  assert.equal(mine.voucher, 'V9'); assert.equal(mine.provisional, 0);   // "Give voucher number" is shown only when mine.voucher is empty
  assert.equal((await p.store.view(lid)).items.find(x => x.id === eid).provisional, 0);
  p.db.close();
});

test('L9: concurrent sealed requests are not refused as replays', async () => {
  const { engine } = shared;
  for (let round = 0; round < 5; round++) {
    const res = await Promise.allSettled(Array.from({ length: 6 }, () => engine.call('hello')));
    const errors = res.filter(x => x.status === 'rejected').map(x => x.reason.message);
    assert.deepEqual(errors, []);
  }
});

let failed = 0;
for (const [name, fn] of tests) {
  try { await fn(); console.log('PASS  ' + name); }
  catch (e) { failed++; hook = null; console.log('FAIL  ' + name + '\n      ' + String(e && e.stack || e).split('\n').slice(0, 6).join('\n      ')); }
}
console.log(failed ? `\n${failed} FAILED` : `\nALL ${tests.length} PASSED`);
try { shared?.db.close(); } catch (e) {}
proc.stdin.write('quit\n'); proc.stdin.end();
setTimeout(() => { try { proc.kill(); } catch (e) {} try { rmSync(work, { recursive: true, force: true }); } catch (e) {} process.exit(failed ? 1 : 0); }, 500);
