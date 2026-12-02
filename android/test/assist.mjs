// Smart entry help on the phone (1.0.14): the same answers as Windows, and the phone's history query.
// usage: node test/assist.mjs <python.exe> <windows source folder>
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import { DatabaseSync } from 'node:sqlite';
import { join, resolve } from 'node:path';
import { parseDescription, itemKey, unitPrice, typical, quantity } from '../src/core/assist.js';
import { Store, cleanPaidTo } from '../src/core/store.js';

const [py, win] = process.argv.slice(2);
assert.ok(py && win, 'usage: node test/assist.mjs <python.exe> <windows source folder>');
const windowsAssist = createRequire(import.meta.url)(resolve(win, 'static', 'assist.js'));

// 1. Description understanding: identical to Windows for its own cases and for plain descriptions.
const cases = ['Cement 50 bags @1250', 'Cement 50 bags @ Rs 1,250', '50 bag cement 1250/bag', 'Steel 2 ton rate 265000', 'Bajri 2 trolley x 18000',
  'Labour 3 x 1500', 'Labour 3 days × 1,500', 'Sand 1,200 cft @ 45', 'Paint 2.5 ltr @880', 'Bricks 3 trucks 1250 per truck',
  '', 'School fee', 'Cement 50 bags', 'Cement @1250', '1250/bag', 'Electricity bill 3,200', 'Plot 883 registry', 'Paid Ali 5000',
  'Diesel 20 ltr @280', 'سیمنٹ 50 bags @1250', 'Rs 0 x 0', 'Steel 0 ton @100', '7 nag @ 99.5', 'tiles 120 sft per sft 85',
  'Marble 2x2 100 sft', 'Tiles 12x24 10 boxes', 'PVC pipe 20 ft x 4 inch', 'Bricks 5000 nos @ 18000 per 1000'];
for (const c of cases) assert.deepEqual(parseDescription(c), windowsAssist.parseDescription(c), 'same as Windows: ' + c);
assert.deepEqual(parseDescription('Cement 50 bags @1250'), { qty: 50, unit: 'bags', rate: 1250, amount: 62500 });
assert.equal(parseDescription('Paid Ali 5000'), null);
console.log(`PASS description understanding matches Windows on ${cases.length} descriptions`);

// 2. Item key and unit price: identical to windows/assist.py.
const descs = ['Cement 50 bags @1250', 'Steel bar 2 ton', 'Bricks 3 trucks', 'Rs 500 for the dumpers', 'سیمنٹ کی بوری', 'X', '', 'Labour ka kharcha 3 din', 'Pcs of TILE'];
const prices = [[62500, 50, 1250, null], [62500, 50, null, null], [5000, 1, null, null], [1000, 2, 300, 3], [1000, '', '', ''], [100, 0.5, null, null], [0, 1, 0, null]];
const pyOut = JSON.parse(execFileSync(py, ['-I', '-X', 'utf8', '-c', `import sys, json; sys.path.insert(0, sys.argv[1]); import assist
d = json.loads(sys.stdin.read())
print(json.dumps({'keys': [assist.item_key(x) for x in d['descs']], 'prices': [assist.unit_price(*p) for p in d['prices']]}))`, resolve(win)],
  { input: JSON.stringify({ descs, prices }), encoding: 'utf8' }));
assert.deepEqual(descs.map(itemKey), pyOut.keys);
assert.deepEqual(prices.map(p => unitPrice(...p)), pyOut.prices);
console.log('PASS item names and unit prices match Windows');

// 3. Unusual amount: needs 3 past entries; 4x / 0.25x of the median; per unit when the price per unit is known.
const hist = [280, 285, 290].map((rate, i) => ({ date: `2026-11-0${3 - i}`, description: `Diesel ${10 + i} ltr`, amount: rate * 10, qty: 10, rate, rate_basis: null, unit: 'ltr', ledger: 'Home' }));
assert.equal(typical(hist.slice(0, 2), { description: 'Diesel', amount: 28500, qty: 10, rate: 2850 }).flag, null, 'two past entries are not enough');
let r = typical(hist, { description: 'Diesel', amount: 28500, qty: 10, rate: 2850 });
assert.deepEqual([r.flag, r.basis, r.typical, r.value, r.samples], ['high', 'unit', 285, 2850, 3]);
r = typical(hist, { description: 'diesel', amount: 285, qty: 10, rate: 28.5 }); assert.equal(r.flag, 'low');
r = typical(hist, { description: 'Diesel', amount: 3000, qty: 10, rate: 300 }); assert.equal(r.flag, null, 'normal price movement is fine');
r = typical(hist, { description: 'Diesel', amount: 30000 }); assert.deepEqual([r.flag, r.basis, r.typical], ['high', 'entry', 2850]);
r = typical(hist, { description: 'Petrol', amount: 30000 }); assert.equal(r.flag, null, 'other items do not count');
r = typical(hist, { description: 'Diesel', amount: 2000, qty: 10, rate: 200, basis: 1 }); assert.equal(r.flag, null);
assert.equal(typical(hist, { description: 'Rs 500' }).key, '');
console.log('PASS unusual amount rules (samples, high, low, per unit, per entry)');

// 3b. Deep audit M6: quantities written in the description count, and a ton is never compared with a kilogram.
const qtyCases = [[1, '', 'GERA 06 DUMPER'], [1, '', 'STEEL 15 TON @ 235,000'], [50, 'bags', 'Cement'], [1, '', 'School fee'], [100, '', 'Steel 100 kg'],
  [null, null, 'Cement 100 Bags'], [2, 'Tonnes', 'x'], ['', '', 'Diesel 1,200 ltrs'], [1, 'kgs', ''], [3, '', 'Labour 3 din']];
const pyQty = JSON.parse(execFileSync(py, ['-I', '-X', 'utf8', '-c', `import sys, json; sys.path.insert(0, sys.argv[1]); import assist
print(json.dumps([list(assist._quantity(*c)) for c in json.loads(sys.stdin.read())]))`, resolve(win)], { input: JSON.stringify(qtyCases), encoding: 'utf8' }));
assert.deepEqual(qtyCases.map(c => quantity(...c)), pyQty, 'quantity and unit read exactly as on Windows');
const steel = [1, 2, 3].map(i => ({ date: `2026-1${i - 1}-01`, description: 'Steel 2 ton', amount: 500000, qty: 2, rate: 250000, rate_basis: null, unit: 'ton', ledger: 'Plot 9' }));
assert.equal(typical(steel, { description: 'Steel 100 kg', amount: 25000, qty: 100, rate: 250 }).flag, null, 'kg is not compared with ton');
assert.equal(typical(steel, { description: 'Steel', amount: 25000, qty: 100, rate: 250, unit: 'kg' }).flag, null, 'unit from the line');
assert.equal(typical(steel, { description: 'Steel 2 ton', amount: 5000000, qty: 2, rate: 2500000 }).flag, 'high', 'same unit: extra zero caught');
const cement = [1, 2, 3].map(i => ({ date: `2026-1${i - 1}-02`, description: 'Cement 10 bags', amount: 12500, qty: 1, rate: null, rate_basis: null, unit: '', ledger: 'Home' }));
r = typical(cement, { description: 'Cement 100 bags', amount: 125000 });
assert.deepEqual([r.flag, r.basis, r.typical, r.value], [null, 'unit', 1250, 1250], '100 bags at the usual bag price is not "an extra zero"');
assert.equal(typical(cement, { description: 'Cement 10 bags', amount: 125000 }).flag, 'high');
console.log('PASS quantities in descriptions and different units (ton vs kg) handled as on Windows');

// 4. The phone's history: computer rows + phone entries not yet on it; never discarded/conflict/duplicate; edit excluded.
const d = new DatabaseSync(':memory:');
const fix = p => p.map(v => v === undefined ? null : v);
const db = { async query(sql, p = []) { return d.prepare(sql).all(...fix(p)); }, async run(sql, p = []) { d.prepare(sql).run(...fix(p)); },
  async batch(list) { d.exec('BEGIN'); try { for (const [sql, p] of list) d.prepare(sql).run(...fix(p)); d.exec('COMMIT'); } catch (e) { d.exec('ROLLBACK'); throw e; } } };
const store = new Store(db); await store.init();
await db.run(`INSERT INTO ledgers(id,name,type) VALUES ('L1','Home','general')`);
const row = (id, desc, amt, date, dir = 'expense') => db.run(`INSERT INTO rows(id,ledger_id,seq,date,description,amount,direction,qty,rate,unit,created_at) VALUES (?,?,?,?,?,?,?,10,?,'ltr',?)`, [id, 'L1', 1, date, desc, amt, dir, amt / 10, date]);
await row('r1', 'Diesel 10 ltr', 2800, '2026-11-01'); await row('r2', 'Diesel return', 500, '2026-11-02', 'adjustment'); await row('dup', 'Diesel dup', 2900, '2026-11-03');
const { ids } = await store.saveGroup({ ledger_id: 'L1', date: '2026-11-04', lines: [{ description: 'Diesel 12 ltr', amount: 3480 }, { description: 'Diesel discard', amount: 1 }, { description: 'Diesel conflict', amount: 2 }, { description: 'Diesel dup', amount: 2900 }], paid_to: '  Ali   Fuel ' });
await db.run(`UPDATE local SET status='discarded' WHERE id=?`, [ids[1]]); await db.run(`UPDATE local SET status='conflict' WHERE id=?`, [ids[2]]);
await db.run(`UPDATE local SET id='dup', status='synced' WHERE id=?`, [ids[3]]);
const got = await store.assistHistory('diesel');
assert.deepEqual(got.map(x => x.description), ['Diesel 12 ltr', 'Diesel dup', 'Diesel 10 ltr'], 'newest first; adjustments, discarded, conflicts and duplicates left out');
assert.equal(got[0].ledger, 'Home');
assert.deepEqual((await store.assistHistory('diesel', ids[0])).map(x => x.description), ['Diesel dup', 'Diesel 10 ltr'], 'the entry being edited is not compared with itself');
assert.deepEqual(await store.assistHistory('%'), [], 'only letters are searched');

// 5. Paid to: stored once per voucher, cleaned, offered back, editable while still on the phone.
assert.equal((await store.local(ids[0])).supplier, 'Ali Fuel');
assert.deepEqual(await store.paidToNames(), ['Ali Fuel']);
await store.updateLocal(ids[0], { paid_to: 'Bilal Traders' }); assert.equal((await store.local(ids[0])).supplier, 'Bilal Traders');
await store.updateLocal(ids[0], { note: 'x' }); assert.equal((await store.local(ids[0])).supplier, 'Bilal Traders', 'an edit without the field keeps it');
assert.throws(() => cleanPaidTo('x'.repeat(151)), /too long/); assert.equal(cleanPaidTo(null), '');
console.log('PASS phone history for the check, and Paid to stored on the phone');
console.log('ALL ASSIST TESTS PASSED');
