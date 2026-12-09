// Books Assistant on the phone (Android 1.0.22, owner decision 2026-12-09: "a separate Assistant inside the phone").
// Works offline from the phone's own copy of the register. It drafts PHONE ENTRIES only, the same register entries the
// computer's Assistant writes for the same words (windows/saathi.py row_purchase / row_labour):
//   purchase -> Material › <item>, "<item> <qty> <unit> @<rate>"; labour -> Labour, "<who> — <sub-stage>".
// The stage goes in the note as "Stage: <stage> - <sub-stage>", which the computer's "What is missing" reads.
// Stock movements, corrections and contracts live in Construction stock on the computer: the phone says so and
// keeps nothing half-done. Nothing is saved until the owner presses Save; Undo removes only phone entries the
// computer cannot have yet (store.canChange). Answers come from the register copy and say what they leave out.
import * as W from './saathi_words.js';

const t = W.t;
export const UNDO_WORDS = /\bundo\b|\b(?:wapas|wapis|vapas)\b(?=.*\b(?:save|saved|entry|entries|akhri|aakhri|abhi|last)\b)|\b(?:save|entry|entries|akhri|aakhri|abhi|last)\b.*\b(?:wapas|wapis|vapas)\b/i;
export const WEEK = /\b(?:hafte|hafta|haftay|hafty|week|weekly|weeks)\b/i;
const QUESTION = /\?|\b(?:kitna|kitni|kitne|kitny|kya|kaun|kaunsa|kahan|kab|how|what|which|who|when|batao|btao|bataen|bataein|dikhao|show|tell)\b/i;
const QTY_IN_TEXT = /(\d+(?:\.\d+)?)\s*(bags?|bori|tons?|kgs?|dumpers?|trucks?|trolley|trolly|bricks?|rolls?)\b/i;
const STAGE_NOTE = /Stage:\s*([^\n]+)/i;
const STEEL_KG_CHECK = 200;
export const MAX_LINES = 30;
const MONTH = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

// ---------------------------------------------------------------- display (as on the computer)
export function day(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ''));
  return m ? `${+m[3]} ${MONTH[+m[2] - 1]} ${m[1]}` : String(iso || '');
}
const plainNum = v => { const s = String(Math.round(v * 1e6) / 1e6); return s.includes('e') ? v.toFixed(6).replace(/\.?0+$/, '') : s; };
export function qty(value, unit) {
  let v = Number(value), u = unit;
  if (u === 'kg' && Math.abs(v) >= 1000) { v /= 1000; u = 'ton'; }
  const text = Number.isInteger(v) ? v.toLocaleString('en-US') : plainNum(v);
  return `${text} ${t({ bag: 'bori', brick: 'eenten' }[u] || u, v === 1 ? u : ({ bag: 'bags', brick: 'bricks' }[u] || u))}`;
}
export const rs = n => 'Rs ' + Math.trunc(Number(n) || 0).toLocaleString('en-US');
const halfUp = v => Math.sign(v) * Math.floor(Math.abs(v) + 0.5 + 1e-9);

// ---------------------------------------------------------------- what the register copy says
const isExpense = e => e.direction !== 'adjustment' && Number(e.amount) > 0;
/** The stock item a register entry is about: 'Steel binding Wire' -> Binding Wire, 'STEEL 8 TON' -> Steel. */
export function itemOf(text) {
  const ws = String(text || '').toLowerCase().match(/[a-z]+/g) || [];
  if (ws.some(w => w === 'wire' || w === 'taar')) return 'Binding Wire';
  for (const w of ws) { const it = W.normItem(w); if (it && it !== 'Binding Wire') return it; }
  return null;
}
const entryItem = e => itemOf(`${e.description || ''} ${e.subcategory || ''}`);
/** [quantity, unit] of a register entry from its own quantity and unit or its description; else null. */
export function entryQuantity(e) {
  let unit = W.normUnit(e.unit);
  const q = Number(e.qty);
  if (q && q > 1) {
    if (!unit) { const m = QTY_IN_TEXT.exec(e.description || ''); unit = m && Number(m[1]) === q ? W.normUnit(m[2]) : W.DEFAULT_UNIT[entryItem(e)] || null; }
    return unit ? [q, unit] : null;
  }
  const m = QTY_IN_TEXT.exec(e.description || '');
  return m ? [Number(m[1]), W.normUnit(m[2])] : null;
}
/** People the books already know on this Plot: who was paid for labour ("Baber — Excavation"). */
export function knownNames(entries) {
  const names = new Set();
  for (const e of entries) {
    if ((e.category || '') === 'Labour' && String(e.description).includes(' — ')) names.add(String(e.description).split(' — ')[0].trim());
  }
  return [...names].filter(n => n.length > 2 && n.length <= 60).sort();
}
/** [spelling in the books, true when it differs from what was written]. 'babar' -> ['Baber', true]. */
export function samePerson(entries, who) {
  who = String(who || '').trim();
  if (!who) return [who, false];
  const names = knownNames(entries);
  for (const n of names) if (n.toLowerCase() === who.toLowerCase()) return [n, false];
  const close = names.filter(n => n[0].toLowerCase() === who[0].toLowerCase() && W.ratio(n.toLowerCase(), who.toLowerCase()) >= 0.8);
  return close.length === 1 ? [close[0], true] : [who, false];
}
/** The newest register price of this item in this unit: this Plot first, then the phone's other registers. */
export function lastRate(entries, others, item, unit) {
  unit = W.normUnit(unit);
  for (const list of [entries, others || []]) {
    const sorted = list.filter(isExpense).map((e, i) => [e, i]).sort((a, b) => (a[0].date < b[0].date ? 1 : a[0].date > b[0].date ? -1 : b[1] - a[1]));
    for (const [e] of sorted) {
      if (entryItem(e) !== item) continue;
      const got = entryQuantity(e);
      if (!got || got[1] !== unit || !got[0]) continue;
      return { rate: Math.round(Number(e.amount) / got[0] * 100) / 100, date: e.date, description: e.description, supplier: e.supplier || '' };
    }
  }
  return null;
}
function duplicate(entries, amount, date, category, words) {
  const d = Date.parse(date + 'T00:00:00Z'), lo = new Date(d - 3 * 864e5).toISOString().slice(0, 10), hi = new Date(d + 3 * 864e5).toISOString().slice(0, 10);
  return entries.find(e => Number(e.amount) === amount && e.date >= lo && e.date <= hi && (category === null
    || (e.category || '').toLowerCase() === category.toLowerCase()
    || (String(e.description).toLowerCase().match(/[a-z]+/g) || []).some(w => words.has(w)))) || null;
}
/** The (stage, sub-stage) pairs to offer: the default list plus any this Plot's notes use. */
export function stagePairs(entries) {
  const extra = [];
  for (const e of entries) {
    const m = STAGE_NOTE.exec(e.note || '');
    if (!m) continue;
    const [stage, sub] = m[1].split('+')[0].trim().split(' - ').map(s => s.trim());
    if (stage && sub && !extra.some(p => p[0] === stage && p[1] === sub)) extra.push([stage, sub]);
  }
  const out = [];
  for (const [, pair] of W.STAGE_WORDS) if (!out.some(p => p[0] === pair[0] && p[1] === pair[1])) out.push(pair);
  for (const p of extra) if (!out.some(x => x[0] === p[0] && x[1] === p[1])) out.push(p);
  return out;
}
function entryStage(e, pairs) {
  const m = STAGE_NOTE.exec(e.note || '');
  if (m) {
    const [stage, sub = ''] = m[1].split('+')[0].trim().split(' - ').map(s => s.trim());
    return pairs.find(p => p[0].toLowerCase() === stage.toLowerCase() && p[1].toLowerCase() === sub.toLowerCase()) || W.stageFor(sub, pairs);
  }
  if ((e.category || '') === 'Labour' && String(e.description).includes(' — ')) return W.stageFor(String(e.description).split(' — ').slice(1).join(' — ').trim(), pairs);
  return null;
}

// ---------------------------------------------------------------- one draft line
class Ask { constructor(field, text, options = [], kind = 'choice') { this.question = { field, text, kind, options: options.map(([label, value]) => ({ label, value })) }; } }
const askStage = (pairs, text) => new Ask('substage', text, pairs.filter(p => ['Foundation', 'Grey Structure', 'Finishing'].includes(p[0])).slice(0, 24).map(([s, sub]) => [sub, `${s}|${sub}`]));
const askItem = text => new Ask('item', text, W.STOCK_ITEMS.map(n => [n, n]));
function stageOf(intent, pairs) {
  if (intent.substage) {
    const hit = pairs.find(([s, sub]) => sub === intent.substage && (!intent.stage || s === intent.stage));
    return hit || W.stageFor(intent.substage, pairs);
  }
  return null;
}
function unitOf(intent) {
  const item = intent.item, unit = W.normUnit(intent.unit) || W.DEFAULT_UNIT[item];
  if (item === 'Steel' && !['kg', 'ton'].includes(unit)) throw new Ask('unit', t('Steel kg mein tha ya ton mein?', 'Was the steel in kg or tons?'), [['ton', 'ton'], ['kg', 'kg']]);
  if (!unit) throw new Ask('unit', t(`${item} kis unit mein? (bori, dumper, truck...)`, `What unit is the ${item} in? (bags, dumpers, trucks...)`), [], 'text');
  return unit;
}
function dateOf(intent, today) {
  const d = /^\d{4}-\d{2}-\d{2}$/.test(intent.date || '') ? intent.date : today;
  if (d > today) throw new Ask('date', t(`${day(d)} abhi aaya nahi. Sahi tareekh batayein.`, `${day(d)} has not come yet. Please give the right date.`), [], 'date');
  return d;
}
const noteOf = (intent, pair) => [pair ? `Stage: ${pair[0]} - ${pair[1]}` : '', intent.bill_no ? `Bill no ${intent.bill_no}` : '',
  `Hisaab Saathi: ${intent.words || ''}`.trim().slice(0, 300)].filter(Boolean).join('\n');

function rowLabour(intent, ctx, pairs) {
  const written = String(intent.who || 'Labour').trim().slice(0, 60) || 'Labour';
  const [who, respelled] = samePerson(ctx.entries, written);
  const pair = stageOf(intent, pairs);
  if (!pair) throw askStage(pairs, t(`${who} ka kaam kis stage par tha?`, `Which stage was ${who} working on?`));
  const [, substage] = pair;
  const amount = intent.amount;
  if (!amount || amount <= 0) throw new Ask('amount', t(`${substage} par ${who} ko kitne paise diye?`, `How much was paid to ${who} for ${substage}?`), [], 'number');
  const date = dateOf(intent, ctx.today);
  const dup = duplicate(ctx.entries, amount, date, 'Labour', new Set([who.toLowerCase()]));
  if (dup && !intent.duplicate_ok) throw new Ask('duplicate_ok', t(`Ye pehle se darj lagta hai: ‘${dup.description}’ ${rs(dup.amount)} (${day(dup.date)}). Phir bhi naya darj karun?`,
    `This looks recorded already: ‘${dup.description}’ ${rs(dup.amount)} (${day(dup.date)}). Record it again anyway?`), [[t('Haan, ye alag payment hai', 'Yes, this is a separate payment'), 'yes']]);
  const entry = { date, description: `${who} — ${substage}`, category: 'Labour', subcategory: '', qty: '', rate: '', unit: '', amount: String(amount), direction: 'expense', note: noteOf(intent, pair) };
  return { entry, title: `${who}: ${rs(amount)} — ${substage} (${day(date)})`,
    lines: [t(`Phone par nayi entry (Labour) ${rs(amount)}; note mein stage: ${substage}.`, `New phone entry (Labour) ${rs(amount)}; stage in the note: ${substage}.`)],
    notes: respelled ? [t(`‘${written}’ ko ‘${who}’ samjha (kitaabon mein yahi naam hai).`, `Read ‘${written}’ as ‘${who}’ (the name already in your books).`)] : [] };
}

function rowPurchase(intent, ctx, pairs) {
  const item = intent.item || null;
  if (!item) throw askItem(t('Kya kharida?', 'What was bought?'));
  const q = Number(intent.quantity);
  if (!q || q <= 0) throw new Ask('quantity', t(`Kitna ${item} kharida?`, `How much ${item} was bought?`), [], 'number');
  const unit = unitOf(intent);
  if (item === 'Steel' && unit === 'kg' && q < STEEL_KG_CHECK && !intent.unit_ok) {
    const n = plainNum(q);
    throw new Ask('unit', t(`${n} kg steel bohat kam lagta hai. ${n} ton tha ya ${n} kg?`, `${n} kg of steel looks very low. Was it ${n} tons or ${n} kg?`), [[`${n} ton`, 'ton'], [t(`${n} kg (theek hai)`, `${n} kg (correct)`), 'kg!']]);
  }
  const rate = intent.rate === null || intent.rate === undefined || intent.rate === '' ? null : Number(intent.rate);
  let amount = intent.amount ?? null;
  const worked = rate !== null ? halfUp(q * rate) : null;
  if (amount === null && worked === null) {
    const last = lastRate(ctx.entries, ctx.others, item, unit);
    if (last) {
      const total = halfUp(q * last.rate), rateTxt = `${plainNum(last.rate)}/${unit}`, from = `${day(last.date)}${last.supplier ? ', ' + last.supplier : ''}`;
      throw new Ask('amount', t(`${qty(q, unit)} ${item} ki kul raqam? Pichla rate ${rateTxt} tha (${from}).`, `Total amount for ${qty(q, unit)} ${item}? The last rate was ${rateTxt} (${from}).`),
        [[t(`Wahi rate: ${rs(total)}`, `Same rate: ${rs(total)}`), String(total)]], 'number');
    }
    throw new Ask('amount', t(`${qty(q, unit)} ${item} ki kul raqam kitni thi?`, `What was the total amount for ${qty(q, unit)} ${item}?`), [], 'number');
  }
  if (amount !== null && worked !== null && amount !== worked) {
    throw new Ask('amount', t(`${qty(q, unit)} × ${plainNum(rate)} = ${rs(worked)}, magar aap ne ${rs(amount)} likha. Sahi kul raqam?`,
      `${qty(q, unit)} × ${plainNum(rate)} = ${rs(worked)}, but you wrote ${rs(amount)}. Which total is right?`), [[rs(worked), String(worked)], [rs(amount), String(amount)]]);
  }
  amount = amount !== null ? amount : worked;
  const date = dateOf(intent, ctx.today);
  const dup = duplicate(ctx.entries, amount, date, null, new Set([item.toLowerCase()]));
  if (dup && !intent.duplicate_ok) throw new Ask('duplicate_ok', t(`Ye kharidari pehle se darj lagti hai: ‘${dup.description}’ ${rs(dup.amount)} (${day(dup.date)}). Phir bhi naya darj karun?`,
    `This purchase looks recorded already: ‘${dup.description}’ ${rs(dup.amount)} (${day(dup.date)}). Record it again anyway?`), [[t('Haan, ye alag kharidari hai', 'Yes, this is a separate purchase'), 'yes']]);
  const notes = [];
  if (rate !== null) {
    const last = lastRate(ctx.entries, ctx.others, item, unit);
    if (last && last.rate && Math.abs(rate - last.rate) / last.rate > 0.25) notes.push(t(`Dhyan dein: pichla rate ${plainNum(last.rate)}/${unit} tha (${day(last.date)}), ab ${plainNum(rate)}.`,
      `Check: the last rate was ${plainNum(last.rate)}/${unit} (${day(last.date)}), now ${plainNum(rate)}.`));
  }
  const pair = stageOf(intent, pairs);
  const entry = { date, description: `${item} ${plainNum(q)} ${unit}` + (rate !== null ? ` @${plainNum(rate)}` : ''), category: 'Material', subcategory: item,
    qty: String(q), rate: rate !== null ? String(rate) : '', unit, amount: String(amount), direction: 'expense', note: noteOf(intent, pair), paid_to: intent.supplier || '' };
  return { entry, bill: !!intent.bill, title: t('Kharidari', 'Purchase') + `: ${item} ${qty(q, unit)} — ${rs(amount)} (${day(date)})`,
    lines: [t(`Phone par nayi entry (Material › ${item}) ${rs(amount)}.`, `New phone entry (Material › ${item}) ${rs(amount)}.`)],
    notes: [...notes, t('Stock mein lane ke liye sync ke baad computer ke Assistant mein “Kya missing hai” dabayein.', 'To bring it into stock, press “What is missing” in the computer’s Assistant after sync.')] };
}

const PC_ONLY = {
  receive: ['Aamad (stock mein aana)', 'A delivery into stock'], use: ['Stock ka istemal', 'Stock used on a stage'], count: ['Stock ki ginti', 'A stock count'],
  move: ['Stage badalna', 'Moving to another stage'], rename: ['Cheez badalna', 'Changing the item'], fix_qty: ['Miqdaar theek karna', 'Correcting a quantity'],
  unstock: ['Stock se nikalna', 'Taking out of stock'], contract: ['Theka', 'A contract'],
};
/** One intent -> {status:'ready', entry, title, lines, notes} | {status:'ask', question, title} | {status:'pc', title, lines}. */
export function row(intent, ctx) {
  const pairs = ctx.pairs || stagePairs(ctx.entries);
  if (PC_ONLY[intent.type]) {
    const [ur, en] = PC_ONLY[intent.type];
    return { status: 'pc', title: t(ur, en) + (intent.words ? `: “${intent.words}”` : ''),
      lines: [t('Ye Construction stock ka kaam hai jo computer par hai. Computer ke Books Assistant mein yahi likh dein; phone par kuch save nahi hoga.',
        'This belongs to Construction stock, which is on the computer. Write the same in the computer’s Books Assistant; nothing is saved on the phone.')] };
  }
  try {
    const r = intent.type === 'labour' ? rowLabour(intent, ctx, pairs) : rowPurchase(intent, ctx, pairs);
    return { status: 'ready', ...r };
  } catch (e) {
    if (!(e instanceof Ask)) throw e;
    return { status: 'ask', question: e.question, title: intent.words ? `“${intent.words}”` : t('Nayi line', 'New line') };
  }
}

/** A button or a typed answer to the line's question. Throws Error with the owner's-language message when not usable. */
export function applyAnswer(intent, field, value) {
  value = value === null || value === undefined ? '' : String(value).trim();
  if (field === 'item') intent.item = W.normItem(value) || value.slice(0, 60);
  else if (field === 'unit') { if (value.endsWith('!')) { intent.unit = value.slice(0, -1); intent.unit_ok = true; } else { intent.unit = W.normUnit(value) || value.slice(0, 20); intent.unit_ok = true; } }
  else if (field === 'quantity') { const n = W.dec(value); if (n === null || n <= 0) throw new Error(t('Number likhein.', 'Write a number.')); intent.quantity = n; }
  else if (field === 'amount') { const n = W.dec(value); if (n === null || n <= 0) throw new Error(t('Raqam likhein.', 'Write an amount.')); intent.amount = halfUp(n); }
  else if (field === 'substage') { const [stage, sub] = value.split('|'); if (sub) { intent.stage = stage; intent.substage = sub; } else { const p = W.stageFor(value); [intent.stage, intent.substage] = p || [null, value.slice(0, 60)]; } }
  else if (field === 'date') { if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || isNaN(Date.parse(value))) throw new Error(t('Tareekh chunein.', 'Choose a date.')); intent.date = value; }
  else if (field === 'duplicate_ok') intent.duplicate_ok = true;
  else throw new Error(t('Ye jawab samajh nahi aaya.', 'I did not understand that answer.'));
}

// ---------------------------------------------------------------- a conversation
export const newSession = () => ({ lang: 'ur', intents: [], messages: [] });
/** The draft as the screen shows it. ctx: {today, entries (this Plot: computer rows + phone entries), others}. */
export function view(s, ctx) {
  return W.speaking(s.lang, () => {
    const pairs = stagePairs(ctx.entries), c = { ...ctx, pairs };
    return { lang: s.lang, messages: s.messages.slice(-40), rows: s.intents.map((i, n) => ({ n, ...row(i, c) })) };
  });
}
const say1 = (s, role, text, extra = {}) => s.messages.push({ role, text, ...extra });
/** The owner's message. Returns {kind: 'undo'|'answer'|'draft'}; the reply is in s.messages. */
export function say(s, text, ctx) {
  text = String(text || '').split(/\s+/).filter(Boolean).join(' ');
  s.lang = W.languageOf(text) || s.lang || 'ur';
  return W.speaking(s.lang, () => W.knowing(knownNames(ctx.entries), () => {
    if (!text) throw new Error(t('Kuch likhein.', 'Write something.'));
    if (text.length > 2000) throw new Error(t('Message bohat lamba hai (2000 harf tak).', 'The message is too long (up to 2,000 letters).'));
    say1(s, 'owner', text);
    const pairs = stagePairs(ctx.entries);
    if (UNDO_WORDS.test(text)) return { kind: 'undo' };
    const parsed = W.parse(text, ctx.today, pairs, [...s.intents].reverse().find(i => i.item)?.item || null);
    if (WEEK.test(text) && !parsed.length) { say1(s, 'saathi', weekly(ctx), { via: t('phone ki kitaab se', 'from the phone’s copy') }); return { kind: 'answer' }; }
    if (QUESTION.test(text)) {
      const found = answer(text, ctx);
      if (found) { say1(s, 'saathi', found, { via: t('phone ki kitaab se', 'from the phone’s copy') }); return { kind: 'answer' }; }
    }
    let add = parsed;
    const room = MAX_LINES - s.intents.length;
    let reply = '';
    if (add.length > room) { add = add.slice(0, Math.max(room, 0)); reply = t(`Ek dafa mein ${MAX_LINES} lines tak. Pehle ye save kar dein. `, `Up to ${MAX_LINES} lines at a time. Save these first. `); }
    s.intents.push(...add);
    const v = view(s, ctx);
    if (add.length) {
      reply += t(`${add.length} baat samajh aayi. Neeche check karein.`, `I understood ${add.length} ${add.length === 1 ? 'thing' : 'things'}. Please check below.`);
      const asks = v.rows.filter(r => r.status === 'ask').length;
      if (asks) reply += t(` ${asks} sawal ka jawab chahiye.`, ` ${asks} ${asks === 1 ? 'question needs' : 'questions need'} an answer.`);
    } else if (QUESTION.test(text)) {
      reply += t('Is sawal ka jawab phone ki kitaab mein nahi mila. Stock aur stage ke sawal computer ke Assistant se poochein.',
        'The phone’s copy cannot answer this. Ask stock and stage questions in the computer’s Assistant.');
    } else {
      reply += t('Is mein koi kharidari ya payment samajh nahi aayi. Misaal: “500 bori cement 1450 rate pe kharidi” ya “mistri ko 25 hazar diye raft pe”.',
        'I found no purchase or payment in this. Example: “bought 500 bags cement at 1450” or “paid the mason 25,000 for raft”.');
    }
    say1(s, 'saathi', reply, { via: t('app ke qaide', 'app rules') });
    return { kind: 'draft' };
  }));
}
/** The owner answered line n's question. */
export function reply(s, n, field, value, ctx) {
  const intent = s.intents[n];
  if (!intent) throw new Error('Line not found.');
  W.speaking(s.lang, () => applyAnswer(intent, field, value));
  return view(s, ctx);
}
export function drop(s, n) { s.intents.splice(n, 1); }
/** The lines ready to save; pc lines are dropped by save. Throws while a question is open. */
export function ready(s, ctx) {
  const v = view(s, ctx);
  const open = v.rows.filter(r => r.status === 'ask').length;
  if (open) throw new Error(W.speaking(s.lang, () => t(`Pehle ${open} sawal ka jawab dein.`, `Answer ${open} ${open === 1 ? 'question' : 'questions'} first.`)));
  return v.rows.filter(r => r.status === 'ready');
}

// ---------------------------------------------------------------- answers from the register copy
const nameOf = (words, entries) => {
  const skip = new Set(['kitna', 'kitni', 'kitne', 'kitny', 'kis', 'kisko', 'kisne', 'abhi', 'tak', 'hain', 'baki', 'pay', 'left', 'much', 'many', 'how', 'paid', 'diye', 'diya', 'kharcha', 'total', 'kul', 'payment', 'payments']);
  for (const w of words) {
    if (w.length < 3 || W.NOT_A_NAME.has(w) || W.stageFor(w) || W.normItem(w) || skip.has(w) || W.LABOUR_WORDS[w] || WEEK.test(w)) continue;
    const [name] = samePerson(entries, w);
    const re = new RegExp(`\\b${name.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`);
    const rows = entries.filter(e => isExpense(e) && re.test(String(e.description).toLowerCase()));
    if (rows.length) return [name, rows];
  }
  return null;
};
/** The reply for a question about this Plot from the phone's register copy, or null. */
export function answer(text, ctx) {
  const words = String(text || '').toLowerCase().match(/[a-z]+/g) || [];
  const entries = ctx.entries.filter(isExpense).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
  const pairs = stagePairs(ctx.entries);
  const unsynced = entries.filter(e => e.origin === 'phone' && !e.confirmed).length;
  const tail = unsynced ? t(unsynced === 1 ? ' (is mein 1 phone entry shamil hai jo abhi computer par nahi gayi)' : ` (is mein ${unsynced} phone entries shamil hain jo abhi computer par nahi gayin)`, ` (includes ${unsynced} phone ${unsynced === 1 ? 'entry' : 'entries'} not yet on the computer)`) : '';
  // 1. a person
  const who = nameOf(words, entries);
  if (who) {
    const [name, rows] = who, total = rows.reduce((a, e) => a + Number(e.amount), 0), last = rows[rows.length - 1];
    return t(`${name} ke naam register mein ${rows.length} payment, kul ${rs(total)}. Aakhri: ‘${last.description}’ ${rs(last.amount)} (${day(last.date)}). Theka computer par hota hai, is liye baaki raqam wahan dekhein.`,
      `${rows.length} ${rows.length === 1 ? 'payment' : 'payments'} name ${name} in the register, total ${rs(total)}. Last: ‘${last.description}’ ${rs(last.amount)} (${day(last.date)}). Contracts are kept on the computer; see the amount left to pay there.`);
  }
  // 2. a stage: labour and noted entries for it
  const stages = [];
  for (const w of words) { const p = W.stageFor(w, pairs); if (p && !stages.some(x => x[1] === p[1])) stages.push(p); }
  const joined = words.join(' ');
  for (const [list, pair] of W.STAGE_WORDS) if (list.some(s => s.includes(' ') && joined.includes(s)) && !stages.some(x => x[1] === pair[1])) stages.push(pair);
  if (stages.length) {
    return stages.slice(0, 3).map(pair => {
      const rows = entries.filter(e => { const p = entryStage(e, pairs); return p && p[1] === pair[1]; });
      if (!rows.length) return t(`${pair[1]}: phone ki kitaab mein is stage ki koi entry nahi.`, `${pair[1]}: no entry for this stage in the phone’s copy.`);
      const labour = rows.filter(e => e.category === 'Labour').reduce((a, e) => a + Number(e.amount), 0), total = rows.reduce((a, e) => a + Number(e.amount), 0);
      return t(`${pair[1]}: ${rows.length} entries, kul ${rs(total)} (mazdoori ${rs(labour)}).`, `${pair[1]}: ${rows.length} ${rows.length === 1 ? 'entry' : 'entries'}, total ${rs(total)} (labour ${rs(labour)}).`);
    }).join('\n') + '\n' + t('Stock ka laga hua maal computer ke Construction stock mein hai; poori lagat computer ke Assistant se poochein.',
      'Stock used on a stage is in Construction stock on the computer; ask the computer’s Assistant for the full cost.') + tail;
  }
  // 3. an item: purchases in the register
  const items = [];
  for (const w of words) { const it = W.normItem(w); if (it && !items.includes(it)) items.push(it); }
  if (items.length) {
    return items.slice(0, 3).map(item => {
      const rows = entries.filter(e => entryItem(e) === item);
      if (!rows.length) return t(`${item}: register mein koi kharidari nahi.`, `${item}: no purchase in the register.`);
      const units = {};
      for (const e of rows) { const q = entryQuantity(e); if (q && q[1]) units[q[1]] = (units[q[1]] || 0) + q[0]; }
      const amount = rows.reduce((a, e) => a + Number(e.amount), 0), last = rows[rows.length - 1];
      const bought = Object.entries(units).map(([u, q]) => qty(q, u)).join(' + ');
      const lr = Object.keys(units).length ? lastRate(ctx.entries, [], item, Object.keys(units)[0]) : null;
      return t(`${item}: register mein ${rows.length} kharidari${bought ? `, ${bought}` : ''}, kul ${rs(amount)}. Aakhri ${day(last.date)}${lr ? `, rate ${plainNum(lr.rate)}/${Object.keys(units)[0]}` : ''}.`,
        `${item}: ${rows.length} ${rows.length === 1 ? 'purchase' : 'purchases'} in the register${bought ? `, ${bought}` : ''}, total ${rs(amount)}. Last ${day(last.date)}${lr ? `, rate ${plainNum(lr.rate)}/${Object.keys(units)[0]}` : ''}.`);
    }).join('\n') + '\n' + t('Kitna bacha aur kahan laga, ye computer ke Construction stock mein hai.', 'What is left and where it was used is in Construction stock on the computer.') + tail;
  }
  // 4. the whole Plot
  if (words.some(w => ['kharcha', 'kharch', 'cost', 'spent', 'total', 'kul', 'sab', 'all', 'overall', 'paisa', 'paise'].includes(w))) {
    if (!entries.length) return t('Is register mein abhi koi kharcha nahi.', 'No spending in this register yet.');
    const by = {};
    for (const e of entries) { const k = e.category || t('Baqi', 'Other'); by[k] = (by[k] || 0) + Number(e.amount); }
    const total = entries.reduce((a, e) => a + Number(e.amount), 0);
    const top = Object.entries(by).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([k, v]) => `${k} ${rs(v)}`).join(', ');
    return t(`Kul kharcha ${rs(total)} (${entries.length} entries) — ${top}.`, `Total spent ${rs(total)} (${entries.length} ${entries.length === 1 ? 'entry' : 'entries'}) — ${top}.`) + tail;
  }
  return null;
}
/** 'Is hafte ka hisaab' / 'weekly check': the last 7 days from the phone's copy. */
export function weekly(ctx) {
  const hi = ctx.today, lo = new Date(Date.parse(ctx.today + 'T00:00:00Z') - 6 * 864e5).toISOString().slice(0, 10);
  const entries = ctx.entries.filter(isExpense), rows = entries.filter(e => e.date >= lo && e.date <= hi);
  const span = `${day(lo)} – ${day(hi)}`, lines = [];
  if (rows.length) {
    const by = {};
    for (const e of rows) { const k = e.category || t('Baqi', 'Other'); by[k] = (by[k] || 0) + Number(e.amount); }
    const total = rows.reduce((a, e) => a + Number(e.amount), 0), top = Object.entries(by).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([k, v]) => `${k} ${rs(v)}`).join(', ');
    lines.push(t(`Is hafte (${span}): ${rows.length} entries, kul ${rs(total)} — ${top}.`, `This week (${span}): ${rows.length} ${rows.length === 1 ? 'entry' : 'entries'}, total ${rs(total)} — ${top}.`));
    const material = rows.filter(e => e.category === 'Material'), labour = rows.filter(e => e.category === 'Labour');
    if (material.length && !labour.length) lines.push(t('Is hafte maal aaya magar koi mazdoori darj nahi. Kaam hua tha to mazdoori likh dein.', 'Material came this week but no labour is recorded. If work happened, record the labour.'));
  } else {
    const last = entries.reduce((m, e) => (e.date > m ? e.date : m), '');
    lines.push(t(`Is hafte (${span}) koi entry nahi.` + (last ? ` Aakhri entry: ${day(last)}.` : ''), `No entries this week (${span}).` + (last ? ` Last entry: ${day(last)}.` : '')));
  }
  const waiting = entries.filter(e => e.origin === 'phone' && !e.confirmed).length;
  if (waiting) lines.push(t(waiting === 1 ? '1 phone entry abhi computer par nahi gayi; sync karein.' : `${waiting} phone entries abhi computer par nahi gayin; sync karein.`, `${waiting} phone ${waiting === 1 ? 'entry is' : 'entries are'} not on the computer yet; sync.`));
  lines.push(t('Stock aur thekon ki poori jaanch computer ke Assistant mein “Kya missing hai” se hoti hai.', 'The full check of stock and contracts is “What is missing” in the computer’s Assistant.'));
  return lines.join('\n');
}

// ---------------------------------------------------------------- a bill photo (rows read on the phone by ML Kit)
/** [{item, quantity, unit, rate, amount, words}] from OCR rows that name a stock item (windows/saathi_bill.py lines). */
export function billLines(rows) {
  const out = [];
  for (let r of rows || []) {
    r = String(r || '');
    const ws = r.toLowerCase().match(/[a-z]+/g) || [];
    let item = ws.map(w => W.normItem(w)).find(Boolean) || null;
    if (!item && ws.some(w => w === 'wire' || w === 'taar')) item = 'Binding Wire';
    const nums = (r.match(/\d[\d,]*(?:\.\d+)?/g) || []).map(n => Number(n.replace(/,/g, ''))).filter(n => Number.isFinite(n) && n > 0);
    if (!item || !nums.length) continue;
    const unit = ws.map(w => W.normUnit(w)).find(Boolean) || W.DEFAULT_UNIT[item];
    let q = nums[0], rate = null, amount = null;
    if (nums.length >= 3 && Math.abs(nums[0] * nums[1] - nums[nums.length - 1]) <= nums[0]) { rate = nums[1]; amount = nums[nums.length - 1]; }
    else if (nums.length === 2 && nums[1] > nums[0]) amount = nums[1];
    out.push({ item, quantity: q, unit, rate, amount: amount !== null ? Math.trunc(amount) : null, words: r.trim().slice(0, 160) });
  }
  return out.slice(0, 10);
}
/** Draft intents and the reply for a read bill. s = receipt.js extract(rows). The bill number goes in the note:
 *  the phone never sets a voucher number by itself. */
export function billIntents(rows, s, today, lang = 'ur') {
  return W.speaking(lang, () => {
    s = s || {};
    const date = s.date || today;
    const extra = { date, supplier: String(s.shop || '').slice(0, 120) || null, bill_no: String(s.bill_no || '').slice(0, 40) || null, bill: true };
    const found = billLines(rows), out = found.map(x => ({ type: 'purchase', item: x.item, quantity: x.quantity, unit: x.unit, left_after: null, amount: x.amount, rate: x.rate,
      stage: null, substage: null, who: null, words: 'Bill: ' + x.words, ...extra }));
    const total = s.amount;
    if (!out.length && total) out.push({ type: 'purchase', item: null, quantity: null, unit: null, left_after: null, amount: Math.trunc(total), rate: null, stage: null, substage: null, who: null,
      words: t('Bill ka kul', 'Bill total') + ' ' + Math.trunc(total).toLocaleString('en-US'), ...extra });
    if (!out.length) return [[], t('Bill mein koi cheez ya raqam samajh nahi aayi. Haath se likha bill aksar parha nahi jata; baat likh dein.',
      'No item or amount could be read from the bill. Handwritten bills often cannot be read; type it instead.')];
    const head = [extra.supplier, extra.bill_no && 'bill ' + extra.bill_no].filter(Boolean).join(', ');
    let reply = t(`Bill parha${head ? ': ' + head : ''} (${day(date)}). ${out.length} line draft mein — har line check karein.`,
      `Bill read${head ? ': ' + head : ''} (${day(date)}). ${out.length} ${out.length === 1 ? 'line' : 'lines'} in the draft — check each one.`);
    const summed = found.reduce((a, x) => a + (x.amount || 0), 0);
    if (found.length && total && found.every(x => x.amount) && Math.abs(summed - total) > 1) reply += ' ' + t(`Dhyan dein: lines ka jor ${rs(summed)} hai magar bill ka kul ${rs(total)} likha hai.`, `Check: the lines add up to ${rs(summed)} but the bill total says ${rs(total)}.`);
    if (!s.date) reply += ' ' + t('Bill par tareekh nahi mili, aaj ki lagayi hai.', 'No date found on the bill; today is used.');
    return [out, reply];
  });
}
/** Add a read bill to the conversation. */
export function addBill(s, rows, suggestions, ctx) {
  const [add, text] = billIntents(rows, suggestions, ctx.today, s.lang);
  const room = MAX_LINES - s.intents.length;
  s.intents.push(...add.slice(0, Math.max(room, 0)));
  say1(s, 'saathi', text, { via: t('bill ki photo', 'bill photo') });
  return add.length;
}

// ---------------------------------------------------------------- save and undo (phone entries only)
const UNDO_KEY = lid => 'saathi_undo:' + lid;
/** Save the ready lines as phone entries, one entry each (as the computer's Assistant does). All lines are checked
 *  first; if one still fails, the ones already saved are taken back so nothing is half-saved. The bill photo is kept
 *  with the first line read from the bill. Returns {ids, photoUsed}. */
export async function save(store, ledger, s, ctx, cleanLine, photos = []) {
  const lines = ready(s, ctx);
  if (!lines.length) throw new Error(W.speaking(s.lang, () => t('Save karne ko koi line nahi.', 'There is no line to save.')));
  lines.forEach((r, i) => cleanLine(r.entry, i + 1));
  const ids = [];
  let photoUsed = false;
  try {
    for (const r of lines) {
      const { paid_to, date, ...line } = r.entry;
      const withPhoto = r.bill && !photoUsed && photos.length;
      const got = await store.saveGroup({ ledger_id: ledger.id, date, voucher: '', provisional: ledger.type === 'plot', lines: [line], paid_to: paid_to || '', files: withPhoto ? photos : [] });
      if (withPhoto) photoUsed = true;
      ids.push(...got.ids);
    }
  } catch (e) {
    for (const id of ids) await store.deleteLocal(id).catch(() => {});
    throw e;
  }
  await store.setMeta(UNDO_KEY(ledger.id), { ids, titles: lines.map(r => r.title), lang: s.lang });
  W.speaking(s.lang, () => say1(s, 'saathi', t(`${ids.length} ${ids.length === 1 ? 'entry' : 'entries'} phone par save. Sync par computer ko chali jayengi.`,
    `${ids.length} ${ids.length === 1 ? 'entry' : 'entries'} saved on the phone. They go to the computer on sync.`), { saved: true }));
  s.intents = [];   // saved lines are done; computer-only lines were told to the owner and are not kept
  return { ids, photoUsed };
}
/** What "undo" would take back: {titles, can, reason}. Only while every entry is still only on this phone. */
export async function undoPreview(store, lid, lang = 'ur') {
  return W.speaking(lang, async () => {
    const last = await store.meta(UNDO_KEY(lid), null);
    if (!last || !last.ids?.length) return { can: false, titles: [], reason: t('Wapas karne ko Assistant ka koi save nahi.', 'There is no Assistant save to undo.') };
    const rows = await Promise.all(last.ids.map(id => store.local(id)));
    const gone = rows.filter(r => !r).length, sent = rows.filter(r => r && !store.canChange(r)).length;
    if (gone === rows.length) return { can: false, titles: last.titles, reason: t('Ye entries pehle hi hata di gayi hain.', 'These entries were already removed.') };
    if (sent) return { can: false, titles: last.titles, reason: t('Ye save computer ko ja chuka hai. Computer ke Books Assistant mein “undo” likhein, ya register mein entry delete karein.',
      'This save has already gone to the computer. Write “undo” in the computer’s Books Assistant, or delete the entry in the register there.') };
    return { can: true, titles: last.titles, reason: '' };
  });
}
/** Take the last Assistant save back. Returns the receipt file paths to remove. */
export async function undo(store, lid, lang = 'ur') {
  const check = await undoPreview(store, lid, lang);
  if (!check.can) throw new Error(check.reason);
  const last = await store.meta(UNDO_KEY(lid), null), paths = [];
  for (const id of last.ids) if (await store.local(id)) paths.push(...await store.deleteLocal(id));
  await store.setMeta(UNDO_KEY(lid), null);
  return paths;
}
