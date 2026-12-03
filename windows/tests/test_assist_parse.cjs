// Smart entry help: description understanding. Offered only when BOTH a quantity and a rate are clearly written.
const assert = require('node:assert/strict');
const {parseDescription: p} = require('../static/assist.js');
const eq = (text, qty, unit, rate, amount) => assert.deepEqual(p(text), {qty, unit, rate, amount}, text);

eq('Cement 50 bags @1250', 50, 'bags', 1250, 62500);
eq('Cement 50 bags @ Rs 1,250', 50, 'bags', 1250, 62500);
eq('50 bag cement 1250/bag', 50, 'bag', 1250, 62500);
eq('Steel 2 ton rate 265000', 2, 'ton', 265000, 530000);
eq('Bajri 2 trolley x 18000', 2, 'trolley', 18000, 36000);
eq('Labour 3 x 1500', 3, '', 1500, 4500);
eq('Labour 3 days × 1,500', 3, 'days', 1500, 4500);
eq('Sand 1,200 cft @ 45', 1200, 'cft', 45, 54000);
eq('Paint 2.5 ltr @880', 2.5, 'ltr', 880, 2200);
eq('Bricks 3 trucks 1250 per truck', 3, 'trucks', 1250, 3750);

for (const none of ['', 'School fee', 'Cement 50 bags', 'Cement @1250', '1250/bag', 'Electricity bill 3,200', 'Plot 883 registry', 'Paid Ali 5000'])
  assert.equal(p(none), null, 'no guess for: ' + none);
console.log('PASS description understanding: 10 written forms understood, 8 plain descriptions left alone');

// Deep audit C18: sizes are not a rate, and a rate quoted per hundred / per thousand is divided by that basis.
for (const size of ['Marble 2x2 100 sft', 'Tiles 12x24 10 boxes', 'PVC pipe 20 ft x 4 inch', 'Tiles 600x600 mm', 'Slab 2x2x4 10 nos'])
  assert.equal(p(size), null, 'a size is not quantity x rate: ' + size);
eq('Marble 2x2 100 sft @ 250', 100, 'sft', 250, 25000);
eq('Tiles 12x24 10 boxes x 850', 10, 'boxes', 850, 8500);
eq('5000x18 bricks', 5000, '', 18, 90000);
assert.deepEqual(p('Bricks 5000 nos @ 18000 per 1000'), {qty: 5000, unit: 'nos', rate: 18000, basis: 1000, amount: 90000});
assert.deepEqual(p('Bricks 5000 nos rate 1800/100'), {qty: 5000, unit: 'nos', rate: 1800, basis: 100, amount: 90000});
assert.deepEqual(p('Bricks 5000 nos @ 18,000 per thousand'), {qty: 5000, unit: 'nos', rate: 18000, basis: 1000, amount: 90000});
eq('Cement 50 bags @1250 per bag', 50, 'bags', 1250, 62500);
console.log('PASS sizes (2x2, 12x24, 20 ft x 4 inch) are not rates; "per 1000" rates are divided by 1000');

// Review of C18: the basis is read on the "x" form too; a number after "per" / "/" that carries its own
// unit is not a basis (unless it is the usual "per 1000 nos"); a size with a unit before the real quantity is skipped.
assert.deepEqual(p('Bricks 5000 nos x 18000/1000'), {qty: 5000, unit: 'nos', rate: 18000, basis: 1000, amount: 90000});
assert.deepEqual(p('Bricks 5000 nos x 18000 per 1000'), {qty: 5000, unit: 'nos', rate: 18000, basis: 1000, amount: 90000});
assert.deepEqual(p('Bricks 5000 nos @ 18000 per 1000 nos'), {qty: 5000, unit: 'nos', rate: 18000, basis: 1000, amount: 90000});
eq('Steel 2 ton @ 250000 per 1000 kg', 2, 'ton', 250000, 500000);
eq('Sand 2 trolley @ 15000/2 trolley', 2, 'trolley', 15000, 30000);
eq('Marble 2x2 ft 100 sft @ 250', 100, 'sft', 250, 25000);
eq('Tiles 2 x 2 feet 10 boxes @ 900', 10, 'boxes', 900, 9000);
eq('Pipe 10 ft x 250', 10, 'ft', 250, 2500);
assert.equal(p('Marble 2x2 ft 100 sft'), null, 'a size with a unit is not quantity x rate');
console.log('PASS per-1000 basis on the "x" form; "per 1000 kg" / "/2 trolley" are not a basis; "2x2 ft" sizes are skipped');
