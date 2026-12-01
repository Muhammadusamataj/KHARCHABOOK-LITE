// One set of rules for both apps (architecture point 5, 2026-12-02).
// The phone must compute exactly what the computer computes. Where the phone still has its own copy of a
// Windows rule, this test runs the Windows file itself next to the phone copy on the same inputs.
// usage: node test/shared_rules.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import * as phoneRate from '../src/core/rate_basis.js';
import { parseDescription } from '../src/core/assist.js';

const win = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', 'windows', 'static');

// 1. Description understanding: the phone uses the Windows code itself (no copy).
const windowsAssist = createRequire(import.meta.url)(resolve(win, 'assist.js'));
assert.equal(parseDescription, windowsAssist.parseDescription, 'phone must use the Windows parseDescription, not a copy');
console.log('PASS description understanding is the Windows code itself');

// 2. Rate basis arithmetic: the phone copy must give the same rupees, and the same refusals, as Windows.
const sandbox = { window: {}, BigInt, Number, String, JSON, Math, Error };
vm.runInNewContext(readFileSync(resolve(win, 'rate_basis.js'), 'utf8'), sandbox);
const winRate = sandbox.window.KBRateBasis;
const outcome = fn => { try { return ['ok', fn()]; } catch (e) { return ['error', e.message]; } };
const qtys = [1, 2, 2.5, 3.333, 50, 100, 0.125, 1e-3, 12345.678, 1e9];
const rates = [1, 1.5, 45, 99.5, 1250, 265000, 0.01, 7.777, 1e6];
const bases = [null, '', 1, 10, 100, 1000, 40, 0, -1, 1.5, 'x', 1e13];
let n = 0;
for (const q of qtys) for (const r of rates) for (const b of bases) {
  assert.deepEqual(outcome(() => phoneRate.purchaseGross(q, r, b)), outcome(() => winRate.purchaseGross(q, r, b)), `purchaseGross(${q}, ${r}, ${b})`);
  n++;
}
for (const b of bases) assert.deepEqual(outcome(() => phoneRate.readBasis(b)), outcome(() => winRate.readBasis(b)), `readBasis(${b})`);
console.log(`PASS rate basis: ${n} quantity x rate x basis cases give the same result on phone and Windows`);
console.log('ALL SHARED RULE TESTS PASSED');
