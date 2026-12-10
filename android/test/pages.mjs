// My Pages: the phone (src/core/pages.js) must make the same page as the computer (windows/pages.py) from the same
// books and words. Runs pages.py itself on every case and compares the whole spec and page.
// usage: node test/pages.mjs <python.exe> <windows source folder>
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import * as P from '../src/core/pages.js';
import * as W from '../src/core/saathi_words.js';

const [py, win] = process.argv.slice(2);
assert.ok(py && win, 'usage: node test/pages.mjs <python.exe> <windows source folder>');

const LEDGERS = [{ id: 'plot', name: 'Plot 9', type: 'plot' }, { id: 'home', name: 'Ghar Kharcha', type: 'general' }];
const row = (id, date, description, amount, extra = {}) => ({ id, date, description, amount, voucher: '', category: '', subcategory: '',
  qty: 1, rate: null, unit: '', direction: 'expense', note: '', ...extra });
const ROWS = {
  plot: [
    row('a', '2026-11-02', 'Cement 50 bag @1380', 69000, { category: 'Material', subcategory: 'Cement', qty: 50, unit: 'bag', rate: 1380 }),
    row('b', '2026-11-20', 'Sariya 2.5 ton', 587500, { category: 'Material', subcategory: 'Steel', qty: 2.5, unit: 'ton' }),
    row('c', '2026-12-01', 'Baber — Excavation', 40000, { category: 'Labour', note: 'Stage: Foundation - Excavation\nHisaab Saathi: baber ko 40 hazar' }),
    row('d', '2026-12-03', 'Mistri — Raft', 25000, { category: 'Labour', note: 'Stage: Foundation - Raft' }),
    row('e', '2026-12-05', 'Cement 20 bag', 28000, { category: 'Material', subcategory: 'Cement', qty: 20, unit: 'bags' }),
    row('f', '2026-12-07', 'Bricks 4000', 76000, { category: 'Material', subcategory: 'Bricks', qty: 4000, unit: 'brick' }),
    row('g', '2026-12-08', 'Adjustment', 5000, { direction: 'adjustment', category: 'Other' }),
    row('h', '2026-12-09', 'Baber — Backfilling', 15000, { category: 'Labour', note: 'Stage: Foundation - Backfilling', origin: 'phone', confirmed: false }),
    row('i', '2025-12-30', 'Plot fee', 120000, { category: 'Fees', voucher: 'LDA-7' }),
    row('j', '2026-12-09', 'Cement 10 bag @1400', 14000, { category: 'Material', subcategory: 'Cement', qty: 10, unit: 'bag', origin: 'phone', confirmed: false }),
  ],
  home: [
    row('k', '2026-11-03', 'Bijli bill', 8000, { category: 'Utilities' }),
    row('l', '2026-12-03', 'Bijli bill', 9000, { category: 'Utilities' }),
    row('m', '2026-12-04', 'Doodh', 3333, { category: 'Grocery', subcategory: 'Dairy', qty: 12.3456, unit: 'litre' }),
    row('n', '2026-12-10', 'Gas bill', 2500, { category: 'Utilities' }),
  ],
};
const REPORT = {
  plot: [
    { stage: 'Foundation', substage: 'Raft', lines: [
      { kind: 'issue', date: '2026-12-02', item: 'Cement', unit: 'bag', quantity: '100', cost: 138000 },
      { kind: 'issue', date: '2026-12-06', item: 'Steel', unit: 'kg', quantity: '8372.5', cost: null, parts: [{ cost: 100000 }, { cost: null }] },
      { kind: 'labour', date: '2026-12-03', cost: 25000 }] },
    { stage: 'Foundation', substage: 'Lean / PCC', lines: [
      { kind: 'issue', date: '2026-11-25', item: 'cement', unit: 'bag', quantity: '60', cost: 82800 },
      { kind: 'transport', date: '2026-11-25', cost: 3000 }] },
  ],
};
const SENTENCES = [
  'cement ka stage-wise hisaab', 'cement ka stage-wise kharcha', 'is mahine ka kharcha category wise', 'har mahine ka kharcha',
  'pichle mahine ki entries', 'Spending by register this year', 'Baber ko kitne diye', 'Baber ko kitne diye har mahine',
  'kitni bori cement aayi', 'november ka kharcha', 'nov 2025 ka kharcha', 'top 2 items', 'top 3 category wise',
  '1 nov se 5 dec tak list', '5 dec se', '3 dec tak', 'pichle mahine ka kharcha', 'raft pe kya laga', 'raft ka kharcha',
  'cement kitni lagi stage wise', 'bijli bill har mahine', 'gas bill', 'is hafte ka kharcha', 'pichle hafte',
  'aaj ka kharcha', 'kal ka kharcha', 'is saal ka kharcha har mahine', 'pichle saal', 'labour shakhs wise',
  'kis ko kitne diye', 'kitni entries hain is mahine', 'material item wise', 'item wise quantity', 'har din ka kharcha',
  'hafte wise kharcha', 'Ghar Kharcha category wise', 'Plot 9 ka stage-wise hisaab', '"backfilling" wali entries',
  'show me the cement used by stage', 'what did I spend last month by category', 'utilities by month', 'dairy',
  'fees', 'stage wise', 'sub category wise kharcha', 'register wise', 'kuch bhi', '', 'steel ka hisaab tafseel',
];
const EDITS = [
  { group: 'week', period: 'all' }, { group: 'day', period: 'this_month' }, { group: 'person' }, { group: 'register' },
  { group: 'subcategory', measure: 'count' }, { group: 'item', measure: 'qty', items: ['cement', 'sariya'] },
  { period: 'custom', from: '2026-12-05', to: '2026-11-01', group: 'category' }, { period: 'custom', from: '2026-12-01' },
  { ledgers: ['home'], group: 'month', chart: true, entries: true }, { ledgers: ['gone', 'plot'], group: 'category' },
  { source: 'stages', group: 'month' }, { source: 'stages', items: ['Steel'], measure: 'qty' }, { source: 'stages', stages: ['lean / pcc'] },
  { source: 'stages', period: 'this_month', top: 1 }, { source: 'bad', group: 'x', measure: 'y', top: '7', words: ['BIJLI'] },
  { measure: 'qty', items: ['Cement'], group: 'stage' }, { group: 'month', top: 1 }, { title: '  My   own  title ', group: 'category' },
];
const TODAYS = ['2026-12-10', '2026-01-03'];
const rowsFor = lid => ROWS[lid] || [];
const stagesFor = lid => REPORT[lid] || [];
const known = P.knownFrom(LEDGERS, rowsFor, []);

const pyScript = `
import sys, json, datetime
sys.path.insert(0, sys.argv[1])
import pages as P
import saathi_words as W
d = json.loads(sys.stdin.read())
rows = d['rows']; rep = d['report']
rf = lambda lid: rows.get(lid, [])
sf = lambda lid: rep.get(lid, [])
known = P.known_from(d['ledgers'], rf, [])
known_out = {**known, 'stages': [list(p) for p in known['stages']]}
out = {'known': known_out, 'cases': []}
for today_s in d['todays']:
    today = datetime.date.fromisoformat(today_s)
    for lang in ('ur', 'en'):
        with W.speaking(lang):
            for s in d['sentences']:
                for ctx in (None, 'plot'):
                    spec = P.from_words(s, today, known, ctx)
                    out['cases'].append({'spec': spec, 'page': P.compute(spec, d['ledgers'], rf, today, None),
                                         'pc': P.compute(spec, d['ledgers'], rf, today, sf)})
            for e in d['edits']:
                spec = P.normalize(e)
                out['cases'].append({'spec': spec, 'page': P.compute(e, d['ledgers'], rf, today, None),
                                     'pc': P.compute(e, d['ledgers'], rf, today, sf)})
print(json.dumps(out))
`;
const want = JSON.parse(execFileSync(py, ['-I', '-X', 'utf8', '-c', pyScript, win], {
  input: JSON.stringify({ ledgers: LEDGERS, rows: ROWS, report: REPORT, sentences: SENTENCES, edits: EDITS, todays: TODAYS }),
  maxBuffer: 64 << 20,
}).toString('utf8'));

assert.deepEqual(JSON.parse(JSON.stringify(known)), want.known, 'knownFrom differs');
let n = 0;
const plain = v => JSON.parse(JSON.stringify(v));
for (const today of TODAYS) {
  for (const lang of ['ur', 'en']) {
    W.speaking(lang, () => {
      for (const s of SENTENCES) {
        for (const ctx of [null, 'plot']) {
          const w = want.cases[n++];
          const spec = P.fromWords(s, today, known, ctx);
          assert.deepEqual(plain(spec), w.spec, `spec differs for ${JSON.stringify(s)} (${today}, ${lang}, ${ctx})`);
          assert.deepEqual(plain(P.compute(spec, LEDGERS, rowsFor, today, null)), w.page, `phone page differs for ${JSON.stringify(s)} (${today}, ${lang}, ${ctx})`);
          assert.deepEqual(plain(P.compute(spec, LEDGERS, rowsFor, today, stagesFor)), w.pc, `stage page differs for ${JSON.stringify(s)} (${today}, ${lang}, ${ctx})`);
        }
      }
      for (const e of EDITS) {
        const w = want.cases[n++];
        assert.deepEqual(plain(P.normalize(e)), w.spec, `normalize differs for ${JSON.stringify(e)}`);
        assert.deepEqual(plain(P.compute(e, LEDGERS, rowsFor, today, null)), w.page, `page differs for ${JSON.stringify(e)} (${today}, ${lang})`);
        assert.deepEqual(plain(P.compute(e, LEDGERS, rowsFor, today, stagesFor)), w.pc, `stage page differs for ${JSON.stringify(e)} (${today}, ${lang})`);
      }
    });
  }
}
assert.equal(n, want.cases.length);
console.log(`PASS  the phone makes the same ${n} pages as the computer (words, edits, stage report, two dates, two languages)`);

// a few pages by hand, so a shared mistake on both sides is still caught
const today = '2026-12-10';
const pg = s => P.compute(P.fromWords(s, today, known), LEDGERS, rowsFor, today, null);
let p = pg('is mahine ka kharcha category wise');
assert.deepEqual(p.groups.map(g => [g.label, g.value]), [['Material', 118000], ['Labour', 80000], ['Utilities', 11500], ['Grocery', 3333]]);
assert.equal(p.total.value, 212833);
p = pg('Baber ko kitne diye');
assert.deepEqual([p.total.value, p.entries.map(e => e.phone)], [55000, [true, false]]);
p = pg('kitni bori cement aayi');
assert.equal(p.total.value, null, 'bag and bags are different units');
assert.deepEqual(p.groups, []);
p = pg('bijli bill har mahine');
assert.deepEqual(p.groups.map(g => [g.label, g.value]), [['Nov 2026', 8000], ['Dec 2026', 9000]]);
p = P.compute(P.fromWords('cement ka stage-wise hisaab', today, known), LEDGERS, rowsFor, today, stagesFor);
assert.deepEqual(p.groups.map(g => [g.label, g.value, g.amount]), [['Raft', 100, 138000], ['Lean / PCC', 60, 82800]]);
p = P.compute(P.fromWords('cement ka stage-wise hisaab', today, known), LEDGERS, rowsFor, today, null);
assert.match(p.notes.join(' '), /computer par Construction Stock/);
console.log('PASS  hand-checked pages: categories, a person, mixed units, months, stage report');

// pages kept on the phone and the computer's pages from sync
const meta = new Map();
const store = { meta: async k => (meta.has(k) ? structuredClone(meta.get(k)) : null), setMeta: async (k, v) => { meta.set(k, structuredClone(v)); } };
const a = await P.savePhonePage(store, P.fromWords('har mahine ka kharcha', today, known));
await P.savePhonePage(store, { title: 'Second', group: 'category' });
await P.savePhonePage(store, { ...a.spec, title: 'Mahana kharcha' }, a.id);
assert.deepEqual((await P.phonePages(store)).map(x => x.spec.title), ['Mahana kharcha', 'Second']);
await P.removePhonePage(store, a.id);
assert.deepEqual((await P.phonePages(store)).map(x => x.spec.title), ['Second']);
await assert.rejects(P.savePhonePage(store, {}, 'f'.repeat(32)), /not found|nahi mila/);
const engine = { call: async route => { assert.equal(route, 'pages_list'); return { pages: [{ id: 'a'.repeat(32), spec: { title: 'PC page', source: 'stages', evil: 1 }, snapshot: { title: 'PC page', groups: [] } }, { id: 'bad', spec: {} }] }; } };
const got = await P.refreshPcPages(store, engine);
assert.deepEqual(got.pages.map(x => [x.spec.title, x.spec.source, 'evil' in x.spec, !!x.snapshot]), [['PC page', 'stages', false, true]]);
const old = await P.refreshPcPages(store, { call: async () => { throw new Error('unknown_route'); } });
assert.deepEqual([old.pages, old.old_windows], [[], true]);
console.log('PASS  phone pages save, rename, remove; computer pages arrive checked; older Windows is handled');
