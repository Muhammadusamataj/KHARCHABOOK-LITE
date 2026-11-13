// Real LAN listener check against the disposable server: pair + sync over the PC's Wi-Fi address.
import { DatabaseSync } from 'node:sqlite'; import assert from 'node:assert/strict';
import { Store } from '../src/core/store.js'; import { SyncEngine } from '../src/core/sync.js';
const local = process.argv[2];
const d = new DatabaseSync(':memory:'), fix = p => (p || []).map(v => v === undefined ? null : v);
const db = { async query(s, p) { return d.prepare(s).all(...fix(p)); }, async run(s, p) { d.prepare(s).run(...fix(p)); }, async batch(l) { d.exec('BEGIN'); try { for (const [s, p] of l) d.prepare(s).run(...fix(p)); d.exec('COMMIT'); } catch (e) { d.exec('ROLLBACK'); throw e; } } };
const http = async (url, body, t) => { const r = await fetch(url, { method: 'POST', headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(t || 8000) }); return { status: r.status, data: await r.json() }; };
const store = new Store(db); await store.init(); const engine = new SyncEngine({ store, http, files: { read: async () => new Uint8Array() }, deviceName: 'LAN check' });
const pair = await (await fetch(local + '/api/lan/sync/pair', { method: 'POST', headers: { 'X-KB': '1' } })).json();
assert.ok(/^kbpair1\|[0-9a-f]+\|192\.168\.|^kbpair1\|[0-9a-f]+\|10\.|^kbpair1\|[0-9a-f]+\|172\./.test(pair.text), 'pairing text uses the LAN address');
await engine.pair(pair.text);
let r = await engine.sync(); assert.equal(r.ok, true, r.error);
const led = (await store.ledgers())[0]; assert.equal(led.name, 'Sample Plot 883');
await store.saveGroup({ ledger_id: led.id, date: '2026-11-12', voucher: '', provisional: true, lines: [{ description: 'LAN check entry', amount: 123 }] });
r = await engine.sync(); assert.equal(r.ok, true, r.error);
const pc = await (await fetch(local + '/api/ledger/' + led.id)).json(); assert.equal(pc.items.filter(x => x.description === 'LAN check entry').length, 1);
// the LAN listener still refuses everything else without the browser passcode, and admin routes entirely
const base = await store.meta('base');
for (const [m, p] of [['GET', '/api/summary'], ['POST', '/api/lan/sync/pair'], ['POST', '/api/backup/save'], ['GET', '/api/ledger/' + led.id]]) { const x = await fetch(base + p, { method: m, headers: { 'X-KB': '1' } }); assert.ok([401, 403].includes(x.status), p + ' -> ' + x.status); }
console.log('PASS  paired and synced through ' + base + '; other LAN routes refused without sign-in');
