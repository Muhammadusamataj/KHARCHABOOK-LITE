import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parsePairing, manualBase, SyncEngine, SyncStop } from '../src/core/sync.js';
import { parsePairing as parsePairingB81b649 } from './fixtures/parse_pairing_b81b649.mjs';
import { seal, unseal, b64 } from '../src/core/crypto.js';

const key = Buffer.alloc(32, 7).toString('base64');
const code = `kbpair1|abcdef12|100.64.0.5:8765|${key}|Home PC|100.64.0.5:8765`;
const parsed = parsePairing(code);
assert.equal(parsed.base, 'http://100.64.0.5:8765');
assert.equal(parsed.tail, 'http://100.64.0.5:8765');
assert.equal(manualBase(parsed.tail), parsed.tail);

const old = parsePairing(`kbpair1|abcdef12|10.0.0.5:8765|${key}|Home PC`);
assert.equal(old.tail, '', 'older pairing codes still work');
assert.throws(() => parsePairing(`kbpair1|abcdef12|10.0.0.5:8765|${key}|Home PC|10.0.0.5:8765`), /Tailscale address/);
console.log('PASS pairing code carries the tailnet address');

// The exact 6-field code Windows 2.8.4 builds (windows/tests/test_tailscale_sync.py checks it against app.pair_code).
const golden = readFileSync(new URL('./fixtures/windows_pairing_6field.txt', import.meta.url), 'utf8').trim();
assert.equal(golden.split('|').length, 6);
const g = parsePairing(golden);
assert.equal(g.tail, 'http://100.64.0.10:8765');
assert.equal(g.base, 'http://192.168.1.20:8765');
assert.equal(g.name, 'Home-PC');
assert.equal(g.key.length, 32);
console.log('PASS Windows golden 6-field pairing code parses with the tailnet address');

// The oldest Android parser (snapshot b81b649) needs only 4+ fields and reads p[0..4]: p[5] is ignored.
const o = parsePairingB81b649(golden);
assert.deepEqual(Object.keys(o).sort(), ['base', 'key', 'name', 'server_id']);
assert.equal(o.base, 'http://192.168.1.20:8765');
assert.equal(o.name, 'Home-PC');
assert.equal(o.server_id, '0123456789abcdef');
console.log('PASS the oldest Android parser ignores the 6th field and pairs over Wi-Fi');

// connect(): Windows answers 503 tailscale_off on the tailnet address when its switch is off. That must fall back to the
// Wi-Fi address; 'disabled' (Phone Access off) must still stop.
async function connectWith(tailReply) {
  const deviceKey = new Uint8Array(32).fill(3), deviceId = 'ab'.repeat(16), serverId = 'cd'.repeat(8);
  const meta = { device_key: b64(deviceKey), device_id: deviceId, server_id: serverId, base: 'http://192.168.1.20:8765', manual_base: 'http://100.64.0.10:8765', ctr: 0 };
  const store = { metaAll: async () => ({ ...meta }), meta: async k => meta[k] ?? null, setMeta: async (k, v) => { meta[k] = v; } };
  const calls = [];
  const http = async (url, body) => {
    calls.push(url);
    if (url.startsWith(meta.manual_base)) return tailReply;
    const req = await unseal(deviceKey, body, 'kbsync1|req|' + deviceId);
    assert.equal(req.route, 'hello');
    return { status: 200, data: await seal(deviceKey, { server_id: serverId }, 'kbsync1|res|' + deviceId + '|' + body.n) };
  };
  const engine = new SyncEngine({ store, http, files: null });
  return { engine, calls, result: await engine.connect().then(h => ({ h }), e => ({ e })) };
}
{
  const { engine, calls, result } = await connectWith({ status: 503, data: { error: 'tailscale_off' } });
  assert.ok(result.h, 'tailscale_off falls back: ' + (result.e && result.e.message));
  assert.equal(engine.activeBase, 'http://192.168.1.20:8765');
  assert.deepEqual(calls.map(u => new URL(u).hostname), ['100.64.0.10', '192.168.1.20']);
}
{
  const { calls, result } = await connectWith({ status: 403, data: { error: 'disabled' } });
  assert.ok(result.e instanceof SyncStop && result.e.code === 'disabled', 'disabled still stops');
  assert.equal(calls.length, 1, 'no Wi-Fi attempt after disabled');
}
console.log('PASS 503 tailscale_off falls back to Wi-Fi while disabled still stops');
