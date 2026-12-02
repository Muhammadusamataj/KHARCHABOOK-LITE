// Receipt rules on the phone (1.0.15) give exactly the same suggestions as Windows (windows/receipt_reader.py).
// usage: node test/receipt.mjs <python.exe> <windows source folder>
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { extract, rowsFromWords } from '../src/core/receipt.js';

const [py, win] = process.argv.slice(2);
assert.ok(py && win, 'usage: node test/receipt.mjs <python.exe> <windows source folder>');
const TODAY = '2026-11-25';

const receipts = [
  ['ITTEFAQ STEEL & CEMENT', 'Main Bazar, Lahore', 'Bill No: 4521', 'Date: 20/11/2026', 'Cement 50 bags @1250 62, 500', 'Sub Total 67,000', 'Discount 500', 'GRAND T0TAL Rs 66,500', 'Thank you'],
  ['ITTEFAQ STEEL', 'Cement 50 bags @1250 62, see', 'Steel 3,800', 'GRAND TOTAL Rs 66,'],
  ['Ali Traders', 'Ph: 0300-1234567', 'Date 05-11-2026', 'Total 4,250'],
  ['Shop', 'Net Amount', '12,300'],
  ['x', 'Date: 20/11/2026'], ['x', 'Date: 2026-11-20'], ['x', 'Date: 20 Nov 2026'], ['x', 'Date: Nov 20, 2026'], ['x', 'Date: 3.11.26'],
  ['x', 'Date: 31/02/2026'], ['x', 'Date: 20/12/2027'], ['x', 'Date: 29/02/2024'], ['x', 'Date: 01/01/2020'],
  ['Shop', 'Total qty 12', 'Total 1,800'],
  ['Ali Traders', 'Cement 2 bags'],
  ['MADINA HARDWARE', 'Invoice # INV-2026/118', 'Tel 042-1234567', '22nd Nov 2026', 'Paint 2 ltr 1,760', 'Brush 250', 'Total Amount 2,010.50', 'Cash 3,000', 'Change 990'],
  ['   ', 'مدینہ ہارڈویئر', 'Receipt No 77', 'Amount Due', 'Rs. 4,500.00', 'Paid 4,500'],
  ['12345', 'WWW.SHOP.PK', 'Sharif Builders', 'Memo #A-19', 'Balance due 18 500', 'Total 1,850'],
  ['Bilal Electric', 'Date 10/11/26 Time 14:35', 'Wire 3 coil @ 4500', 'Payable', '', '13,500'],
  ['GST 17% 2,040', 'Total 12,000', 'Grand Total 14,040', 'Thanks for shopping'],
  ['Shop', 'Total 1,234,567,890'],
  ['Super Store', 'Total 99.50'], ['Super Store', 'Total 100.50'],
  ['Cash Memo', 'Khan Sanitary', 'Challan No: 0042', 'Net Payable 7,250'],
  [], [''], ['T0TAL 5,000', 'Sub-Total 4,000'],
  // deep audit M8: tax numbers, landlines, "Total Bill", a quantity column next to the total
  ['Madina Hardware', 'NTN 1234567-8', 'Cement 10 bags 12,500', 'Total 12,500'], ['Madina Hardware', 'STRN 32-77-8761-234-56', 'Grand Total 12,500'],
  ['Madina Hardware', '042 35761234', 'Cement 10 bags 12,500', 'Grand Total 12,500'], ['Madina Hardware', '(042) 3576 1234', 'Total 4,000'],
  ['Madina Hardware', '+92 42 35761234', 'Total 4,000'], ['Madina Hardware', 'Cement 10 bags 12500', 'Total Bill 12500'],
  ['Madina Hardware', 'Bill No: 77', 'Steel 5000', 'Bill 5000'], ['Madina Hardware', 'Total 3 750'], ['Shop', 'Cement 62 500', 'Steel 3 800', 'GRAND TOTAL 66 500'],
  ['MADINA HARDWARE', 'Bill No: 7781', 'Date: 25/11/2026', 'Paint 2 Itr 1,760', 'Brush 250', 'Sub Total 2,010', 'NET TOTAL Rs 2,010', 'Thank you'],   // read on the real phone
];
const words = [
  [{ t: '66,500', x: 400, y: 100, w: 80, h: 20 }, { t: 'TOTAL', x: 10, y: 102, w: 60, h: 20 }, { t: 'GRAND', x: 0, y: 98, w: 8, h: 20 }, { t: 'Thanks', x: 10, y: 160, w: 60, h: 20 }],
  [{ t: 'Ali', x: 5, y: 10, w: 30, h: 18 }, { t: 'Traders', x: 40, y: 12, w: 70, h: 18 }, { t: ' ', x: 0, y: 40, w: 5, h: 5 }, { t: 'Total', x: 5, y: 60, w: 40, h: 18 }, { t: '4,250', x: 200, y: 66, w: 50, h: 18 }],
];

const out = JSON.parse(execFileSync(py, ['-I', '-X', 'utf8', '-c', `import sys, json, datetime; sys.path.insert(0, sys.argv[1]); import receipt_reader as rr
d = json.loads(sys.stdin.read()); t = datetime.date.fromisoformat(d['today'])
print(json.dumps({'ex': [rr.extract(r, t) for r in d['receipts']], 'rows': [rr.rows_from_words(w) for w in d['words']]}))`, resolve(win)],
  { input: JSON.stringify({ today: TODAY, receipts, words }), encoding: 'utf8' }));

receipts.forEach((r, i) => assert.deepEqual(extract(r, TODAY), out.ex[i], 'same as Windows: ' + JSON.stringify(r)));
words.forEach((w, i) => assert.deepEqual(rowsFromWords(w), out.rows[i]));
console.log(`PASS receipt suggestions match Windows on ${receipts.length} receipts and ${words.length} word layouts`);

assert.deepEqual(extract(receipts[0], TODAY), { amount: 66500, amount_sure: true, date: '2026-11-20', shop: 'ITTEFAQ STEEL & CEMENT', bill_no: '4521' });
assert.equal(extract(receipts[1], TODAY).amount, null, 'a cut-off total is not offered');
assert.equal(extract(['Ali Traders', 'Ph: 0300-1234567'], TODAY).amount, null, 'phone numbers are never amounts');
assert.equal(extract(receipts.at(-1), TODAY).amount, 2010, 'a bill number is not mistaken for the largest amount (phone check 2026-11-26)');
console.log('PASS known receipts: grand total, cut-off total refused, phone number ignored');
assert.equal(extract(['Madina Hardware', 'NTN 1234567-8', 'Cement 10 bags 12,500', 'Total 12,500'], TODAY).amount, 12500, 'a tax number does not hide the total');
assert.equal(extract(['Madina Hardware', '042 35761234', 'Cement 10 bags 12,500', 'Grand Total 12,500'], TODAY).amount, 12500, 'a landline does not hide the total');
assert.deepEqual(['amount', 'bill_no'].map(k => extract(['Madina Hardware', 'Cement 10 bags 12500', 'Total Bill 12500'], TODAY)[k]), [12500, null], '"Total Bill" is not a bill number');
assert.deepEqual(['amount', 'amount_sure'].map(k => extract(['Madina Hardware', 'Total 3 750'], TODAY)[k]), [750, false], 'a quantity next to the total is not joined to it');
console.log('PASS tax numbers, landlines, "Total Bill" and a quantity column (deep audit M8)');
console.log('ALL RECEIPT TESTS PASSED');
