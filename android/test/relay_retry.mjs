import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { RelayClient } from '../src/core/relay.js';
import { Store } from '../src/core/store.js';
import { b64, seal, sha256Hex } from '../src/core/crypto.js';

const sqlite = new DatabaseSync(':memory:');
const db = {
  async run(sql, args) { sqlite.prepare(sql).run(...args); },
  async query(sql, args) { return sqlite.prepare(sql).all(...args); },
};
const store = new Store(db);
await store.init();
const key = new Uint8Array(32).fill(17);
const device = 'phone', windows = 'windows', op_id = 'a'.repeat(32);
const encode = new TextEncoder();
let sends = [], ackAttempts = 0;
const result = { op_id, status: 'ok', data: { data: 'receipt bytes' } };
const bytes = encode.encode(JSON.stringify(await seal(key, result, 'kbrelay1|result|phone|' + op_id)));
const envelope = {
  sender: windows, operation: (await sha256Hex(encode.encode('result|windows|phone|' + op_id))).slice(0,32),
  ciphertext: b64(bytes), digest: await sha256Hex(bytes), lease: 'fixture',
};
const transport = async (route, body) => {
  if (route === '/enqueue') {
    sends.push(body);
    if (sends.length === 1) throw new Error('Lost enqueue response');
    return { delivery: 'queued' };
  }
  if (route === '/claim') return { envelope: ackAttempts ? null : envelope };
  if (++ackAttempts === 1) throw new Error('Lost acknowledgement response');
  return { delivery: 'delivered' };
};
const op = { op_id, kind: 'file_chunk', body: { id: 'fixture', index: 0 } };
await assert.rejects(new RelayClient(store, transport, device, windows, key).enqueue(op), /Lost enqueue/);
const client = new RelayClient(store, transport, device, windows, key);
assert.equal(await client.enqueue(op), 'delivered');
assert.deepEqual(sends[0], sends[1]);
const read = async () => (await db.query('SELECT wire,status,result FROM relay_outbox WHERE id=?',[op_id]))[0];
assert.equal((await read()).status, 'delivered');
await assert.rejects(client.claimResult(async value => assert.deepEqual(value,result)), /Lost acknowledgement/);
assert((await read()).wire);
assert.equal(await new RelayClient(store,transport,device,windows,key).claimResult(),true);
const final = await read();
assert.equal(final.wire,'');
assert.deepEqual(JSON.parse(final.result),result);
sqlite.close();
console.log('PASS Android relay adapter preserves the sealed request and file result across lost responses');
