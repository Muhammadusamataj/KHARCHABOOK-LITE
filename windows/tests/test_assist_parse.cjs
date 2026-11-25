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
