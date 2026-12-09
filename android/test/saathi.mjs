// Books Assistant on the phone (1.0.22): the phone's parser must understand exactly what the computer's does.
// Runs windows/saathi_words.py itself on the same sentences (a fixed list plus every sentence the Windows
// Assistant tests use) and requires identical intents, language and name matching.
// usage: node test/saathi.mjs <python.exe> <windows source folder>
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import * as W from '../src/core/saathi_words.js';

const [py, win] = process.argv.slice(2);
assert.ok(py && win, 'usage: node test/saathi.mjs <python.exe> <windows source folder>');

const FIXED = [
  '130 bori cement aayi, 60 lean pe lagi', '376 bori raft pe lagi, 44 bachi', 'kuch lean pe lagi, 70 bachi',
  'mistri ko 25 hazar diye', 'raft pe mistri ko 25000 diye', 'mistri ko 25000 diye raft ke liye', 'paid the mason 25,000 for raft',
  'bought 500 bags cement at 1450', 'cement 500 bori liye 1450 rate', '500 bori cement 1450 rate pe kharidi, 60 bori lean pe lagi',
  '12 ton steel bacha tha woh aa gaya', '2 ton steel kharida', '2 ton steel 300000 rate pe kharida', 'steel 8 ton 30 nov ko aaya',
  '10 kg steel asal mein binding wire thi', 'gera lean ki bajaye compaction pe thi', 'gera was on compaction, not lean',
  'raft pe steel 8372 kg laga tha, 8382 nahi', '2 nov wali bricks entry stock se nikalo aur delete karo',
  'Baber ka theka excavation aur backfilling 5 lakh', 'contract with Baber for excavation, total 500000',
  'babar ko 50000 diye excavation ke liye', 'excavation pe babar ko 50000 diye', '1 lakh 20 hazar ki bajri aayi',
  'kal 3 dumper rait aaya', 'aaj 21000 eent aayi 3 trucks', '60 bags used on lean, 44 left', 'we used 60 bags on lean',
  '376 bags used, on raft', 'plinth beam pe 40 bori lagi', 'brick work mein 5000 eent lagi', '5/12 ko 100 bori aai',
  '2026-11-30 ko 50 bori aai', 'chhat pe 200 bori lagi', 'sariya 2 tan @235000', 'Rs 3800 binding wire 10 kg',
  'polythene 2 roll 1500 rupay', 'labour ko 12000 diye lean pe', 'shuttering wale ko 40 hazar diye columns',
  'cement 50 bori ka rate 1450', 'raft pe kitna kharcha hua?', 'cement kitna bacha?', 'Baber ko kitne diye?',
  'water bowser compaction ka tha', '2 nov wala water bowser compaction ka tha', 'compaction test compaction pe daalo',
  'is hafte ka hisaab', 'weekly check', 'check my entries', 'meri entries check karo', 'abhi wala save wapas karo',
  '', '   ', 'hello', '۱۰ بوری سیمنٹ', '1,450 rate pe 10.5 ton steel liya', '0 bori lagi', '99999999 bori aayi',
];

// every sentence the Windows Assistant tests type
const harvested = new Set();
for (const f of readdirSync(join(win, 'tests')).filter(f => /^test_saathi.*\.py$/.test(f))) {
  const src = readFileSync(join(win, 'tests', f), 'utf8');
  for (const m of src.matchAll(/(?:said|parse|say_and_save|text=|parse\()\(?\s*'((?:[^'\\]|\\.)*)'/g)) harvested.add(m[1].replace(/\\'/g, "'"));
  for (const m of src.matchAll(/text='((?:[^'\\]|\\.)*)'/g)) harvested.add(m[1].replace(/\\'/g, "'"));
}
const sentences = [...new Set([...FIXED, ...harvested])];
assert.ok(harvested.size >= 30, `expected to collect the Windows test sentences, got ${harvested.size}`);

const TODAY = '2026-12-09';
const STAGES = [['Foundation', 'Compaction'], ['Foundation', 'Water Tank']];
const PEOPLE = ['Baber', 'Akram'];
const pyScript = `
import sys, json, datetime
from decimal import Decimal
sys.path.insert(0, sys.argv[1])
import saathi_words as W
data = json.loads(sys.stdin.read())
def plain(v):
    if isinstance(v, Decimal): return float(v)
    if isinstance(v, tuple): return list(v)
    return v
today = datetime.date.fromisoformat(data['today'])
out = []
with W.knowing(data['people']):
    for s in data['sentences']:
        got = W.parse(s, today, [tuple(p) for p in data['stages']])
        out.append({'intents': [{k: plain(v) for k, v in i.items()} for i in got], 'lang': W.language_of(s),
                    'person': {w: W.person(w) for w in ('babar', 'baber', 'bab', 'akram', 'akrem', 'cement')}})
print(json.dumps(out))
`;
const pyOut = JSON.parse(execFileSync(py, ['-I', '-X', 'utf8', '-c', pyScript, win],
  { input: JSON.stringify({ sentences, today: TODAY, stages: STAGES, people: PEOPLE }), maxBuffer: 64 << 20 }).toString('utf8'));

let n = 0;
W.knowing(PEOPLE, () => {
  sentences.forEach((s, i) => {
    const want = pyOut[i];
    const got = W.parse(s, TODAY, STAGES);
    assert.deepEqual(JSON.parse(JSON.stringify(got)), want.intents, `parse differs for: ${JSON.stringify(s)}`);
    assert.equal(W.languageOf(s), want.lang, `language differs for: ${JSON.stringify(s)}`);
    for (const [w, p] of Object.entries(want.person)) assert.equal(W.person(w), p, `person(${w})`);
    n++;
  });
});
console.log(`PASS phone parser matches windows/saathi_words.py on ${n} sentences (${harvested.size} from the Windows tests)`);

// difflib.SequenceMatcher parity on name pairs
const pairs = [['baber', 'babar'], ['akram', 'akrem'], ['mistri', 'mistry'], ['abc', 'xyz'], ['ahmad', 'ahmed'], ['raft', 'rafat']];
const pyRatio = JSON.parse(execFileSync(py, ['-I', '-c', 'import sys,json,difflib; print(json.dumps([difflib.SequenceMatcher(None,a,b).ratio() for a,b in json.loads(sys.argv[1])]))', JSON.stringify(pairs)]).toString());
pairs.forEach(([a, b], i) => assert.ok(Math.abs(W.ratio(a, b) - pyRatio[i]) < 1e-12, `ratio(${a},${b})`));
console.log('PASS name similarity matches difflib');

// ---------------------------------------------------------------- the planner, save and undo on the real phone store
import { DatabaseSync } from 'node:sqlite';
import { Store, cleanLine } from '../src/core/store.js';
import * as S from '../src/core/saathi.js';
import { extract } from '../src/core/receipt.js';

function sqliteAdapter() {
  const d = new DatabaseSync(':memory:'); const fix = p => p.map(v => v === undefined ? null : typeof v === 'boolean' ? Number(v) : v);
  return { raw: d, async query(sql, p = []) { return d.prepare(sql).all(...fix(p)); }, async run(sql, p = []) { d.prepare(sql).run(...fix(p)); },
    async batch(list) { d.exec('BEGIN'); try { for (const [sql, p] of list) d.prepare(sql).run(...fix(p)); d.exec('COMMIT'); } catch (e) { d.exec('ROLLBACK'); throw e; } } };
}
const db = sqliteAdapter(), store = new Store(db);
await store.init();
await db.run(`INSERT INTO ledgers(id,name,type) VALUES ('P1','Plot 1','plot'),('G1','Home','general')`);
let seq = 0;
const pcRow = (lid, date, description, category, subcategory, qty, unit, amount, note = '') => db.run(
  `INSERT INTO rows(id,ledger_id,seq,date,description,category,subcategory,qty,unit,amount,direction,created_at,note) VALUES (?,?,?,?,?,?,?,?,?,?,'expense',?,?)`,
  ['r' + (++seq), lid, seq, date, description, category, subcategory, qty, unit, amount, date + 'T10:00:00', note]);
await pcRow('P1', '2026-11-20', 'Baber — Excavation', 'Labour', '', 1, '', 150000);
await pcRow('P1', '2026-11-25', 'Cement 500 bag @1450', 'Material', 'Cement', 500, 'bag', 725000);
await pcRow('P1', '2026-12-05', 'Mistri — Lean / PCC', 'Labour', '', 1, '', 30000);
await pcRow('G1', '2026-10-01', 'Steel 2 ton', 'Material', 'Steel', 2, 'ton', 470000);
const TODAY2 = '2026-12-09';
const ctxOf = async () => ({ today: TODAY2, entries: (await store.view('P1')).items, others: (await store.view('G1')).items });
const ledger = await store.ledger('P1');
const draft = async (text, s = S.newSession()) => { const ctx = await ctxOf(); const got = S.say(s, text, ctx); return { s, got, ctx, v: S.view(s, ctx), last: s.messages[s.messages.length - 1]?.text }; };

{ // a purchase with rate: the same entry the computer writes
  const { v } = await draft('500 bori cement 1450 rate pe kharidi');
  assert.equal(v.rows.length, 1); const r = v.rows[0];
  assert.equal(r.status, 'ready');
  assert.deepEqual({ d: r.entry.description, c: r.entry.category, sc: r.entry.subcategory, q: r.entry.qty, u: r.entry.unit, a: r.entry.amount, rt: r.entry.rate },
    { d: 'Cement 500 bag @1450', c: 'Material', sc: 'Cement', q: '500', u: 'bag', a: '725000', rt: '1450' });
  assert.match(r.title, /Kharidari: Cement 500 bori — Rs 725,000 \(9 Dec 2026\)/);
  assert.match(r.entry.note, /^Hisaab Saathi: 500 bori cement 1450 rate pe kharidi$/);
}
{ // labour with a stage: stage in the note for the computer's "What is missing"
  const { v } = await draft('mistri ko 25 hazar diye raft pe');
  const r = v.rows[0];
  assert.equal(r.status, 'ready');
  assert.equal(r.entry.description, 'Mistri — Raft'); assert.equal(r.entry.category, 'Labour'); assert.equal(r.entry.amount, '25000');
  assert.match(r.entry.note, /^Stage: Foundation - Raft\nHisaab Saathi: /);
}
{ // a known name with a spelling slip
  const { v } = await draft('babar ko 50000 diye excavation ke liye');
  const r = v.rows[0];
  assert.equal(r.entry.description, 'Baber — Excavation');
  assert.ok(r.notes.some(n => /‘Babar’ ko ‘Baber’ samjha/.test(n)), JSON.stringify(r.notes));
}
{ // no stage: asks with the stage list
  const { v, s, ctx } = await draft('mistri ko 20000 diye');
  assert.equal(v.rows[0].status, 'ask'); assert.equal(v.rows[0].question.field, 'substage');
  assert.ok(v.rows[0].question.options.some(o => o.value === 'Foundation|Raft'));
  const after = S.reply(s, 0, 'substage', 'Foundation|Raft', ctx);
  assert.equal(after.rows[0].status, 'ready'); assert.equal(after.rows[0].entry.description, 'Mistri — Raft');
}
{ // remembers the last rate and offers it
  const { v, s, ctx } = await draft('100 bori cement kharidi');
  const q = v.rows[0].question;
  assert.equal(q.field, 'amount'); assert.match(q.text, /Pichla rate 1450\/bag tha \(25 Nov 2026\)/);
  assert.deepEqual(q.options, [{ label: 'Wahi rate: Rs 145,000', value: '145000' }]);
  assert.equal(S.reply(s, 0, 'amount', '145000', ctx).rows[0].entry.amount, '145000');
}
{ // the last rate from another register when this Plot has none; a far rate is flagged
  const { v } = await draft('3 ton steel kharida');
  assert.match(v.rows[0].question.text, /Pichla rate 235000\/ton/);
  const far = (await draft('100 bori cement 2000 rate pe kharidi')).v.rows[0];
  assert.ok(far.notes.some(n => /pichla rate 1450\/bag tha \(25 Nov 2026\), ab 2000/.test(n)), JSON.stringify(far.notes));
}
{ // steel in kg that looks like tons; a duplicate payment
  assert.equal((await draft('8 kg steel 235 rate pe kharida')).v.rows[0].question.field, 'unit');
  const { v, s, ctx } = await draft('kal mistri ko 30000 diye lean pe');
  assert.equal(v.rows[0].question.field, 'duplicate_ok');
  assert.equal(S.reply(s, 0, 'duplicate_ok', 'yes', ctx).rows[0].status, 'ready');
}
{ // stock movements and corrections are computer-only, said plainly
  const { v } = await draft('376 bori raft pe lagi, 44 bachi');
  assert.equal(v.rows[0].status, 'pc'); assert.match(v.rows[0].lines[0], /Computer ke Books Assistant/);
  assert.equal((await draft('gera lean ki bajaye compaction pe thi')).v.rows[0].status, 'pc');
}
{ // English in, English out
  const { v, last, s } = await draft('bought 10 bags cement at 1450');
  assert.equal(s.lang, 'en'); assert.match(v.rows[0].title, /^Purchase: Cement 10 bags — Rs 14,500/); assert.match(last, /I understood 1 thing/);
}
{ // answers from the phone's copy
  assert.match((await draft('Baber ko kitne diye?')).last, /^Baber ke naam register mein 1 payment, kul Rs 150,000/);
  assert.match((await draft('cement kitna kharida?')).last, /^Cement: register mein 1 kharidari, 500 bori, kul Rs 725,000\. Aakhri 25 Nov 2026, rate 1450\/bag\./);
  assert.match((await draft('lean pe kitna kharcha hua?')).last, /^Lean \/ PCC: 1 entries, kul Rs 30,000 \(mazdoori Rs 30,000\)\./);
  assert.match((await draft('kul kharcha kitna hua?')).last, /^Kul kharcha Rs 905,000 \(3 entries\) — Material Rs 725,000, Labour Rs 180,000\./);
  assert.match((await draft('how much did we pay Baber?')).last, /^1 payment name Baber in the register, total Rs 150,000/);
  const wk = (await draft('is hafte ka hisaab')).last;
  assert.match(wk, /^Is hafte \(3 Dec 2026 – 9 Dec 2026\): 1 entries, kul Rs 30,000 — Labour Rs 30,000\./);
  assert.match((await draft('abhi wala save wapas karo')).got.kind, /^undo$/);
}
{ // save: one phone entry per line, provisional voucher, then undo while still only on the phone
  const { s, ctx } = await draft('500 bori cement 1450 rate pe kharidi aur mistri ko 25 hazar diye raft pe');
  assert.equal(S.view(s, ctx).rows.length, 2);
  const { ids } = await S.save(store, ledger, s, ctx, cleanLine);
  assert.equal(ids.length, 2); assert.equal(s.intents.length, 0);
  const saved = await Promise.all(ids.map(id => store.local(id)));
  assert.deepEqual(saved.map(r => [r.description, r.category, r.subcategory, r.amount, r.provisional, r.voucher, r.status]),
    [['Cement 500 bag @1450', 'Material', 'Cement', 725000, 1, '', 'pending'], ['Mistri — Raft', 'Labour', '', 25000, 1, '', 'pending']]);
  assert.match(saved[1].note, /^Stage: Foundation - Raft\n/);
  assert.equal((await S.undoPreview(store, 'P1')).can, true);
  await S.undo(store, 'P1');
  assert.equal((await Promise.all(ids.map(id => store.local(id)))).filter(Boolean).length, 0);
  assert.equal((await S.undoPreview(store, 'P1')).can, false);
}
{ // undo is refused once the computer may have the entries
  const { s, ctx } = await draft('mistri ko 12000 diye columns');
  const { ids } = await S.save(store, ledger, s, ctx, cleanLine);
  await db.run('UPDATE local SET sent=1 WHERE id=?', [ids[0]]);
  const p = await S.undoPreview(store, 'P1');
  assert.equal(p.can, false); assert.match(p.reason, /computer ko ja chuka hai/);
  await assert.rejects(S.undo(store, 'P1'), /computer ko ja chuka hai/);
  assert.ok(await store.local(ids[0]));
}
{ // a save that cannot be checked saves nothing
  const s = S.newSession(), ctx = await ctxOf();
  S.say(s, 'mistri ko 20000 diye', ctx);
  await assert.rejects(S.save(store, ledger, s, ctx, cleanLine), /Pehle 1 sawal ka jawab dein/);
}
{ // a bill photo: rows as ML Kit gives them -> draft -> saved with the photo on the first bill line
  const rows = ['ABC Cement Traders', 'Bill No 4471', 'Date 07/12/2026', 'Cement 50 bags 1460 73000', 'Total 73000'];
  const sugg = extract(rows, TODAY2);
  const s = S.newSession(), ctx = await ctxOf();
  assert.equal(S.addBill(s, rows, sugg, ctx), 1);
  const v = S.view(s, ctx);
  assert.equal(v.rows[0].status, 'ready', JSON.stringify(v.rows[0]));
  assert.equal(v.rows[0].entry.description, 'Cement 50 bag @1460'); assert.equal(v.rows[0].entry.amount, '73000');
  assert.match(v.rows[0].entry.note, /Bill no 4471/); assert.equal(v.rows[0].entry.date, sugg.date);
  assert.match(s.messages[0].text, /^Bill parha/);
  const photo = { path: 'kb/receipts/x.jpg', name: 'bill.jpg', mime: 'image/jpeg', sha256: 'a'.repeat(64), size: 10 };
  const { ids, photoUsed } = await S.save(store, ledger, s, ctx, cleanLine, [photo]);
  assert.equal(photoUsed, true);
  const att = await db.query('SELECT expense_id, path FROM files WHERE expense_id=?', [ids[0]]);
  assert.equal(att.length, 1);
  const local = await store.local(ids[0]);
  assert.equal(local.voucher, ''); assert.equal(local.supplier, sugg.shop ? sugg.shop.slice(0, 150) : '');
  assert.deepEqual(await S.undo(store, 'P1'), ['kb/receipts/x.jpg']);
  const [none, why] = S.billIntents(['hello world'], {}, TODAY2);
  assert.equal(none.length, 0); assert.match(why, /Haath se likha bill/);
}
console.log('PASS phone Assistant: drafts, asks, remembers, answers, saves, undoes and reads bills on the phone store');
