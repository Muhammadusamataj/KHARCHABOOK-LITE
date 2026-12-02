import assert from 'node:assert/strict';
import { parsePairing, manualBase } from '../src/core/sync.js';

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
