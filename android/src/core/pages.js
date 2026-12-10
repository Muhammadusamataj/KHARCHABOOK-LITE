// My Pages on the phone (Android 1.0.24): a line-for-line port of windows/pages.py (normalize, compute, the
// built-in word rules). The phone works a page out from its own copy of the registers plus its unsynced entries;
// stage pages ("stages" source) show the computer's figures from the last sync, since Construction Stock lives there.
// test/pages.mjs runs windows/pages.py on the same books and words and requires the same page.
import * as W from './saathi_words.js';

const { t } = W;
export const VERSION = 1;
export const MAX_PAGES = 60;
export const MAX_ENTRIES = 300;
export const SOURCES = ['register', 'stages'];
export const PERIODS = ['all', 'today', 'yesterday', 'this_week', 'last_week', 'this_month', 'last_month', 'this_year', 'last_year', 'custom'];
export const GROUPS = ['none', 'category', 'subcategory', 'item', 'stage', 'month', 'week', 'day', 'person', 'register'];
export const MEASURES = ['amount', 'qty', 'count', 'rate'];
const STAGE_NOTE = /Stage:\s*([^\n]+)/i;
const MONTH_ABBR = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const BREAKDOWN = ['Stock issued', 'Direct material', 'Labour', 'Transport', 'Services'];
const KIND_PART = { issue: 'Stock issued', direct: 'Direct material', labour: 'Labour', transport: 'Transport', service: 'Services' };

const low = s => String(s ?? '').toLowerCase();
const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
const set = a => new Set(a);
const union = (...xs) => new Set(xs.flatMap(x => [...x]));
const has = (s, x) => s.has(x);
const meets = (a, b) => [...a].some(x => b.has(x));

// ---------------------------------------------------------------- dates (ISO strings, no time zone)
const isISO = v => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) && isoOf(dayOf(v)) === v;
const dayOf = iso => { const [y, m, d] = iso.split('-').map(Number); return new Date(Date.UTC(y, m - 1, d)); };
const isoOf = d => d.toISOString().slice(0, 10);
const addDays = (d, n) => new Date(d.getTime() + n * 86400000);
const weekday = d => (d.getUTCDay() + 6) % 7;   // Monday 0, as Python's weekday()
const ymd = (y, m, d) => new Date(Date.UTC(y, m - 1, d));
const pad = n => String(n).padStart(2, '0');

// ---------------------------------------------------------------- the spec
const text = (v, limit) => String(v ?? '').split(/\s+/).filter(Boolean).join(' ').slice(0, limit);
const date = v => (isISO(String(v ?? '')) ? String(v) : null);
function names(values, limit = 12, size = 60) {
  const out = [];
  for (const v0 of Array.isArray(values) ? values : []) {
    const v = text(v0, size);
    if (v && !out.some(o => low(o) === low(v))) out.push(v);
  }
  return out.slice(0, limit);
}

export function normalize(spec) {
  const s = spec && typeof spec === 'object' && !Array.isArray(spec) ? spec : {};
  const top = /^\d+$/.test(String(s.top || 0)) ? Math.max(0, Math.min(50, parseInt(s.top || 0, 10))) : 0;
  const out = {
    v: VERSION,
    title: text(s.title, 80),
    source: SOURCES.includes(s.source) ? s.source : 'register',
    ledgers: names(s.ledgers, 40, 64),
    period: PERIODS.includes(s.period) ? s.period : 'all',
    from: date(s.from),
    to: date(s.to),
    categories: names(s.categories),
    subcategories: names(s.subcategories),
    items: names(s.items).map(x => W.normItem(x)).filter(Boolean),
    words: names(s.words, 6, 40).map(low),
    stages: names(s.stages),
    group: GROUPS.includes(s.group) ? s.group : 'none',
    measure: MEASURES.includes(s.measure) ? s.measure : 'amount',
    chart: Boolean(s.chart),
    entries: Boolean(s.entries),
    top,
    lang: ['ur', 'en'].includes(s.lang) ? s.lang : W.currentLang(),
  };
  out.items = [...new Set(out.items)];
  if (out.period !== 'custom') { out.from = null; out.to = null; }
  else if (!out.from && !out.to) out.period = 'all';
  else if (out.from && out.to && out.from > out.to) [out.from, out.to] = [out.to, out.from];
  if (out.source === 'stages') {
    if (!['stage', 'none'].includes(out.group)) out.group = 'stage';
    if (['count', 'rate'].includes(out.measure)) out.measure = 'amount';
    if (out.measure === 'qty' && !out.items.length) out.measure = 'amount';
  }
  if (out.group === 'none') out.chart = false;
  if (!out.title) out.title = W.speaking(out.lang, () => titleFor(out));
  return out;
}

const titleCase = s => low(s).replace(/(^|[^a-z])([a-z])/g, (m, p, c) => p + c.toUpperCase());

export function titleFor(spec) {
  let what = (spec.items.length ? spec.items : spec.subcategories.length ? spec.subcategories
    : spec.categories.length ? spec.categories : spec.words.map(titleCase)).join(', ');
  if (!what) what = spec.measure === 'amount' ? t('Kharcha', 'Spending') : t('Entries', 'Entries');
  if (spec.measure === 'rate') what = (spec.items.length || spec.subcategories.length || spec.categories.length || spec.words.length ? what + ' ' : '') + t('rate', 'rate');
  const parts = [what];
  const group = {
    category: t('category-wise', 'by category'), subcategory: t('sub-category-wise', 'by sub-category'),
    item: t('item-wise', 'by item'), stage: t('stage-wise', 'by stage'), month: t('mahine-wise', 'by month'),
    week: t('hafte-wise', 'by week'), day: t('din-wise', 'by day'), person: t('shakhs-wise', 'by person'),
    register: t('register-wise', 'by register'),
  }[spec.group];
  if (group) parts.push(group);
  if (spec.stages.length) parts.push(spec.stages.join(', '));
  if (spec.period !== 'all') parts.push(periodLabel(spec));
  return parts.join(' · ').slice(0, 80);
}

export function periodLabel(spec) {
  const p = spec.period;
  if (p === 'custom') {
    const a = spec.from, b = spec.to;
    if (a && b) return `${fdate(a)} – ${fdate(b)}`;
    return a ? t(`${fdate(a)} se`, `from ${fdate(a)}`) : t(`${fdate(b)} tak`, `until ${fdate(b)}`);
  }
  return {
    all: t('shuru se ab tak', 'all time'), today: t('aaj', 'today'), yesterday: t('kal', 'yesterday'),
    this_week: t('is hafte', 'this week'), last_week: t('pichle hafte', 'last week'),
    this_month: t('is mahine', 'this month'), last_month: t('pichle mahine', 'last month'),
    this_year: t('is saal', 'this year'), last_year: t('pichle saal', 'last year'),
  }[p];
}

export function fdate(iso) {
  const d = dayOf(iso);
  return `${d.getUTCDate()} ${MONTH_ABBR[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
}

/** [from, to] ISO dates, either end null when open. today: 'YYYY-MM-DD'. */
export function dateRange(spec, todayISO) {
  const p = spec.period, today = dayOf(todayISO);
  if (p === 'custom') return [spec.from, spec.to];
  if (p === 'all') return [null, null];
  if (p === 'today' || p === 'yesterday') { const d = isoOf(addDays(today, p === 'today' ? 0 : -1)); return [d, d]; }
  if (p === 'this_week' || p === 'last_week') {
    const start = addDays(today, -(weekday(today) + (p === 'last_week' ? 7 : 0)));
    return [isoOf(start), isoOf(addDays(start, 6))];
  }
  if (p === 'this_month' || p === 'last_month') {
    let y = today.getUTCFullYear(), m = today.getUTCMonth() + 1;
    if (p === 'last_month') [y, m] = m === 1 ? [y - 1, 12] : [y, m - 1];
    const nxt = ymd(y + (m === 12 ? 1 : 0), m === 12 ? 1 : m + 1, 1);
    return [isoOf(ymd(y, m, 1)), isoOf(addDays(nxt, -1))];
  }
  const y = today.getUTCFullYear() - (p === 'last_year' ? 1 : 0);
  return [`${y}-01-01`, `${y}-12-31`];
}

// ---------------------------------------------------------------- reading a row
export function rowStage(row) {
  const m = STAGE_NOTE.exec(String(row.note ?? ''));
  if (!m) return null;
  const first = m[1].split('+')[0].trim();
  const at = first.indexOf(' - ');
  const stage = (at < 0 ? first : first.slice(0, at)).trim(), sub = (at < 0 ? '' : first.slice(at + 3)).trim();
  return stage ? [stage, sub || stage] : null;
}
export function rowItem(row) {
  const item = W.normItem(row.subcategory);
  if (item) return item;
  for (const w of low(row.description).match(/[a-z]+/g) || []) { const i = W.normItem(w); if (i) return i; }
  return null;
}
export function rowPerson(row) {
  const desc = String(row.description ?? '');
  const at = desc.indexOf(' — ');
  return at >= 0 ? desc.slice(0, at).trim() || null : null;
}

function matches(row, spec, lo, hi) {
  if ((row.direction ?? 'expense') !== 'expense') return false;
  const d = String(row.date ?? '');
  if ((lo && d < lo) || (hi && d > hi)) return false;
  if (spec.categories.length && !spec.categories.map(low).includes(low(row.category))) return false;
  if (spec.subcategories.length && !spec.subcategories.map(low).includes(low(row.subcategory))) return false;
  if (spec.items.length && !spec.items.includes(rowItem(row))) return false;
  if (spec.stages.length) {
    const st = rowStage(row), want = spec.stages.map(low);
    if (!st || !(want.includes(low(st[0])) || want.includes(low(st[1])))) return false;
  }
  if (spec.words.length) {
    const hay = low(['description', 'subcategory', 'category', 'note', 'voucher'].map(k => String(row[k] ?? '')).join(' '));
    if (!spec.words.every(w => hay.includes(w))) return false;
  }
  return true;
}

function keyOf(row, group, register) {
  if (group === 'category') { const v = String(row.category || '') || t('Bina category', 'No category'); return [low(v), v]; }
  if (group === 'subcategory') { const v = String(row.subcategory || '') || t('Bina sub-category', 'No sub-category'); return [low(v), v]; }
  if (group === 'item') { const v = rowItem(row); return v ? [low(v), v] : ['~', t('Koi aur', 'Other')]; }
  if (group === 'stage') { const st = rowStage(row); return st ? [low(`${st[0]} - ${st[1]}`), st[1]] : ['~', t('Kisi stage par nahi', 'On no stage')]; }
  if (group === 'person') { const v = rowPerson(row); return v ? [low(v), v] : ['~', t('Koi naam nahi', 'No name')]; }
  if (group === 'register') return [low(register), register];
  const d = dayOf(String(row.date).slice(0, 10));
  if (group === 'month') return [`${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}`, `${MONTH_ABBR[d.getUTCMonth()]} ${d.getUTCFullYear()}`];
  if (group === 'week') {
    const start = isoOf(addDays(d, -weekday(d)));
    return [start, t(`Hafta ${fdate(start)}`, `Week of ${fdate(start)}`)];
  }
  return [isoOf(d), fdate(isoOf(d))];
}

/** Quantities to 3 decimals, half up, the same as pages.num on the computer. */
export const num = x => Math.floor(Number(x || 0) * 1000 + 0.5) / 1000;

// ---------------------------------------------------------------- the page
/** ledgers: [{id, name, type}]; rowsFor(lid) -> register rows (PC copy + phone entries);
 *  stagesFor: null on the phone (Construction Stock is on the computer). */
export function compute(spec0, ledgers, rowsFor, todayISO, stagesFor = null) {
  const spec = normalize(spec0);
  return W.speaking(spec.lang, () => computeIn(spec, ledgers, rowsFor, todayISO, stagesFor));
}

function computeIn(spec, ledgers, rowsFor, todayISO, stagesFor) {
  const [lo, hi] = dateRange(spec, todayISO);
  const chosen = ledgers.filter(l => !spec.ledgers.length || spec.ledgers.includes(l.id));
  const page = {
    title: spec.title, spec, period: periodLabel(spec), from: lo, to: hi, measure: spec.measure,
    registers: chosen.map(l => l.name), groups: [], entries: [], more_entries: 0, notes: [],
    total: { value: 0, count: 0, unit: '' },
  };
  if (spec.ledgers.length && chosen.length < spec.ledgers.length) page.notes.push(t('Is page ka koi register ab nahi raha.', 'A register of this page no longer exists.'));
  if (spec.source === 'stages') return stagesPage(page, spec, chosen, stagesFor);
  const groups = new Map(), entries = [], units = new Set();
  let count = 0, total = 0;
  let paid = 0;   // rate pages: the rupees behind the quantity (rate = rupees / quantity)
  for (const led of chosen) {
    for (const row of rowsFor(led.id)) {
      if (!matches(row, spec, lo, hi)) continue;
      const amount = Math.trunc(Number(row.amount || 0));
      const qty = Number(row.qty || 0);
      const unit = String(row.unit || '');
      if (spec.measure === 'rate' && qty <= 0) continue;   // a rate needs a quantity
      const value = spec.measure === 'amount' ? amount : ['qty', 'rate'].includes(spec.measure) ? qty : 1;
      if (['qty', 'rate'].includes(spec.measure)) units.add(low(unit));
      count += 1;
      total += value;
      paid += amount;
      if (spec.group !== 'none') {
        let [key, label] = keyOf(row, spec.group, led.name);
        let sort = key;
        if (['qty', 'rate'].includes(spec.measure)) { sort = key + '\u0001' + low(unit); key = sort; }
        if (!groups.has(key)) groups.set(key, { label, unit: ['qty', 'rate'].includes(spec.measure) ? unit : '', value: 0, count: 0, sort, paid: 0 });
        const g = groups.get(key);
        g.value += value;
        g.count += 1;
        g.paid += amount;
      }
      entries.push({
        date: row.date, register: led.name, description: row.description || '', category: row.category || '',
        subcategory: row.subcategory || '', qty: num(qty), unit, amount,
        phone: Boolean(row.origin === 'phone' && !row.confirmed),
      });
    }
  }
  page.total = { value: spec.measure === 'qty' ? num(total) : total, count, unit: units.size === 1 ? [...units][0] : '' };
  if (spec.measure === 'rate') Object.assign(page.total, { value: rateOf(paid, total), qty: num(total), amount: paid });
  if (['qty', 'rate'].includes(spec.measure) && units.size > 1) {
    page.total.value = null;
    page.notes.push(t('In entries ki units alag alag hain, is liye kul miqdar nahi jori. Har unit alag dikhayi hai.',
      'These entries use different units, so no single total is shown. Each unit is shown on its own.'));
  }
  for (const g of groups.values()) {
    if (spec.measure === 'rate') { g.qty = num(g.value); g.amount = g.paid; g.value = rateOf(g.paid, g.value); }
    delete g.paid;
  }
  const timeGroup = ['month', 'week', 'day'].includes(spec.group);
  let out = [...groups.values()].sort(timeGroup ? (a, b) => cmp(a.sort, b.sort)
    : spec.measure === 'rate' ? (a, b) => (a.value - b.value) || cmp(low(a.label), low(b.label))   // lowest rate first: the cheaper supplier on top
    : (a, b) => (b.value - a.value) || cmp(low(a.label), low(b.label)));
  for (const g of out) { if (spec.measure === 'qty') g.value = num(g.value); delete g.sort; }
  if (spec.top && out.length > spec.top) {
    page.notes.push(t(`Sirf upar ke ${spec.top} dikhaye; kul ${out.length} hain.`, `Showing the top ${spec.top} of ${out.length}.`));
    out = out.slice(0, spec.top);
  }
  page.groups = out;
  entries.sort((a, b) => cmp(String(b.date), String(a.date)) || cmp(b.description, a.description));
  if (spec.entries || spec.group === 'none') {
    page.entries = entries.slice(0, MAX_ENTRIES);
    page.more_entries = Math.max(0, entries.length - MAX_ENTRIES);
  }
  if (!count) page.notes.push(t('Is page ke liye koi entry nahi mili.', 'No entries match this page.'));
  if (spec.group === 'stage' && out.some(g => g.label === t('Kisi stage par nahi', 'On no stage'))) {
    page.notes.push(t('Register mein stage sirf un entries par likha hota hai jo Books Assistant ne ya note mein “Stage:” ke saath likhi gayi hon.',
      'The register knows the stage only for entries the Books Assistant wrote or with “Stage:” in the note.'));
  }
  return page;
}

/** Rupees per unit to 2 decimals, half up, the same as rate_of() on the computer. */
export function rateOf(paid, qty) {
  if (!qty) return null;
  const v = Math.floor(Number(paid) * 100 / Number(qty) + 0.5);
  return v / 100;
}

function lineCost(line) {
  if (line.cost !== null && line.cost !== undefined) return [Math.trunc(Number(line.cost)), false];
  return [Math.trunc((line.parts || []).reduce((s, p) => s + Number(p.cost || 0), 0)), true];
}

function stagesPage(page, spec, chosen, stagesFor) {
  const plots = chosen.filter(l => l.type === 'plot');
  if (!plots.length) { page.notes.push(t('Stage ka hisaab sirf Plot register mein hota hai.', 'Stage figures exist only in Plot registers.')); return page; }
  if (!stagesFor) { page.notes.push(t('Stage ka hisaab computer par Construction Stock se aata hai.', 'Stage figures come from Construction Stock on the computer.')); return page; }
  const lo = page.from, hi = page.to, want = new Set(spec.stages.map(low));
  const groups = new Map();
  let unpriced = 0;
  for (const led of plots) {
    for (const r of stagesFor(led.id) || []) {
      if (want.size && !want.has(low(r.stage)) && !want.has(low(r.substage))) continue;
      for (const line of r.lines || []) {
        const d = String(line.date ?? '');
        if ((lo && d < lo) || (hi && d > hi)) continue;
        const item = W.normItem(line.item) || line.item;
        if (spec.items.length && !spec.items.includes(item)) continue;
        const [cost, partial] = lineCost(line);
        const unit = spec.items.length ? String(line.unit || '') : '';
        const key = [low(r.stage), low(r.substage), low(unit)].join('\u0001');
        if (!groups.has(key)) groups.set(key, { label: r.substage, stage: r.stage, unit, value: 0, qty: 0, amount: 0, count: 0, parts: Object.fromEntries(BREAKDOWN.map(b => [b, 0])) });
        const g = groups.get(key);
        g.qty += Number(line.quantity || 0);
        g.amount += cost;
        g.count += 1;
        g.parts[KIND_PART[line.kind] || 'Services'] += cost;
        unpriced += partial ? 1 : 0;
      }
    }
  }
  let out = [...groups.values()].sort((a, b) => ((spec.measure === 'qty' ? b.qty - a.qty : b.amount - a.amount)) || cmp(low(a.label), low(b.label)));
  for (const g of out) {
    g.qty = num(g.qty);
    g.value = spec.measure === 'qty' ? g.qty : g.amount;
    if (!spec.items.length) delete g.qty;
  }
  const units = new Set(out.map(g => low(g.unit)));
  const total = out.reduce((s, g) => s + g.value, 0);
  page.total = { value: spec.measure === 'qty' ? num(total) : total, count: out.reduce((s, g) => s + g.count, 0),
    unit: units.size === 1 && out.length ? out[0].unit : '', amount: out.reduce((s, g) => s + g.amount, 0) };
  if (spec.measure === 'qty' && units.size > 1) page.total.value = null;
  if (spec.top && out.length > spec.top) out = out.slice(0, spec.top);
  page.groups = out;
  page.stage_report = true;
  if (unpriced) page.notes.push(t(`${unpriced} stage line(s) ki poori qeemat abhi nahi likhi; kul mein sirf likhi hui raqam hai.`, `${unpriced} stage line(s) have no full price yet; only the priced part is in the total.`));
  if (!out.length) page.notes.push(t('Construction Stock mein is ke liye abhi kuch nahi likha.', 'Construction Stock has nothing recorded for this yet.'));
  page.notes.push(t('Ye figures Construction Stock ki stage report se hain: stage par lagaya gaya stock, mazdoori aur seedha saman.',
    'These figures are from the Construction Stock stage report: stock used on the stage, labour and direct material.'));
  return page;
}

// ---------------------------------------------------------------- words -> spec (the built-in rules)
const GROUP_WORDS = {
  stage: set(['stage', 'stages', 'stagewise', 'marhala', 'marhalay', 'marahil', 'phase']),
  month: set(['mahine', 'mahina', 'mahinay', 'maheene', 'maheena', 'month', 'months', 'monthly', 'mahana']),
  week: set(['hafte', 'hafta', 'haftay', 'week', 'weeks', 'weekly']),
  day: set(['din', 'roz', 'rozana', 'day', 'days', 'daily']),
  category: set(['category', 'categories', 'qisam', 'kisam', 'categorywise']),
  subcategory: set(['subcategory', 'subcategories', 'sub']),
  item: set(['item', 'items', 'cheez', 'cheezein', 'cheezon', 'saman', 'samaan', 'material', 'materials']),
  person: set(['person', 'people', 'shakhs', 'log', 'logon', 'naam', 'contractor', 'contractors', 'theekedar', 'thekedar', 'who', 'kisko', 'kis', 'supplier', 'suppliers', 'dukan', 'dukandar', 'vendor', 'vendors']),
  register: set(['register', 'registers', 'plots', 'khata', 'khatay']),
};
const WISE = set(['wise', 'by', 'per', 'har', 'hr', 'each', 'every', 'mutabiq', 'hisaab', 'hisab']);
const THIS = set(['is', 'iss', 'this', 'current', 'yeh', 'ye', 'abhi']);
const LAST = set(['pichle', 'pichla', 'pichli', 'pichlay', 'pichhle', 'pechle', 'last', 'previous', 'guzishta', 'pichly']);
const YEAR = set(['saal', 'sal', 'year', 'baras']);
const QTY_WORDS = set(['quantity', 'qty', 'miqdar', 'kitni', 'kitne', 'bori', 'boriyan', 'bags', 'bag', 'kg', 'ton', 'tons',
  'dumper', 'trolley', 'laga', 'lagi', 'lage', 'used', 'istemal', 'consumed', 'lagaya']);
const COUNT_WORDS = set(['entries', 'entry', 'count', 'dafa', 'martaba', 'times', 'ginti']);
const RATE_WORDS = set(['rate', 'rates', 'bhao', 'bhaao', 'bhav', 'bhaav', 'ausat', 'average', 'avg']);
const CHART_WORDS = set(['chart', 'graph', 'grafh', 'graf', 'bar', 'bars', 'diagram']);
const LIST_WORDS = set(['list', 'entries', 'tafseel', 'detail', 'details', 'sab', 'saari', 'sari', 'all']);
const TOP = set(['top', 'zyada', 'ziada', 'zyadah', 'biggest', 'largest']);
const MONEY_WORDS = set(['kharcha', 'kharch', 'kharchay', 'kharche', 'cost', 'rupay', 'rupees', 'rs', 'paisa', 'paise', 'paisay',
  'raqam', 'amount', 'spent', 'spending', 'lagat', 'qeemat', 'price']);
const STOP = union(MONEY_WORDS, WISE, THIS, LAST, YEAR, QTY_WORDS, COUNT_WORDS, RATE_WORDS, CHART_WORDS, LIST_WORDS, TOP, set([
  'ka', 'ki', 'ke', 'ko', 'se', 'pe', 'py', 'par', 'mein', 'mn', 'me', 'aur', 'or', 'and', 'the', 'of', 'for',
  'in', 'on', 'to', 'show', 'dikhao', 'dikhaao', 'batao', 'btao', 'bataen', 'page', 'banao', 'bnao', 'chahiye',
  'kya', 'kitna', 'kitni', 'kitne', 'hai', 'hain', 'tha', 'thi', 'hua', 'hue', 'hui', 'wala', 'wali', 'wale',
  'diye', 'diya', 'paid', 'aaya', 'aayi', 'aaye', 'ayi', 'aya', 'kharida', 'kharidi', 'kharide', 'bought',
  'tak', 'until', 'from', 'since', 'aaj', 'kal', 'today', 'yesterday', 'my', 'mera', 'meri', 'mere', 'all',
  'total', 'kul', 'sab', 'what', 'how', 'much', 'many', 'spend', 'pay', 'payments', 'payment', 'entries']));
const DETAIL = set(['list', 'tafseel', 'detail', 'details']);
const isDigits = w => /^\d+$/.test(w);

export const wordsOf = s => low(s).replace(/-/g, ' ').match(/[a-z]+|\d+/g) || [];

/** The built-in rules: a spec from the owner's words. known: what the books on this device hold (knownFrom). */
export function fromWords(raw0, todayISO, known = {}, contextLedger = null) {
  const raw = String(raw0 ?? '');
  const words = wordsOf(raw);
  const ws = new Set(words);
  const spec = { source: 'register', period: 'all', group: 'none', measure: 'amount', items: [], categories: [], subcategories: [], stages: [], words: [], ledgers: [] };
  spec.words = [...raw.matchAll(/["“”]([^"“”]{2,40})["“”]/g)].map(m => m[1].trim()).filter(Boolean).map(low);
  Object.assign(spec, period(words, todayISO));
  words.forEach((w, i) => {
    for (const [group, vocab] of Object.entries(GROUP_WORDS)) {
      if (!vocab.has(w)) continue;
      const prev = i ? words[i - 1] : '';
      const nxt = i + 1 < words.length ? words[i + 1] : '';
      if (['month', 'week', 'day'].includes(group) && (THIS.has(prev) || LAST.has(prev))) continue;
      if (group === 'person' && ['kis', 'kisko', 'who'].includes(w) && !WISE.has(nxt) && !WISE.has(prev)) {
        if (w === 'kis' && !['ko', 'kisko'].includes(nxt)) continue;
      }
      if (['month', 'week', 'day', 'subcategory'].includes(group) && !WISE.has(prev) && !WISE.has(nxt)
          && !['monthly', 'weekly', 'daily', 'mahana', 'rozana'].includes(w)) continue;
      if (spec.group === 'none' || WISE.has(prev) || WISE.has(nxt)) spec.group = group;
    }
  });
  const lowered = ' ' + words.join(' ') + ' ';
  const taken = new Set();
  for (const led of known.ledgers || []) {
    const name = wordsOf(led.name).join(' ');
    if (name && lowered.includes(' ' + name + ' ')) { spec.ledgers.push(led.id); name.split(' ').forEach(x => taken.add(x)); }
  }
  if (!spec.ledgers.length && contextLedger) spec.ledgers = [contextLedger];
  const plots = (known.ledgers || []).filter(l => l.type === 'plot' && (!spec.ledgers.length || spec.ledgers.includes(l.id)));
  for (const w of words) {
    const item = W.normItem(w);
    if (item) { taken.add(w); if (!spec.items.includes(item)) spec.items.push(item); }
  }
  for (const name of known.categories || []) {
    if (lowered.includes(' ' + wordsOf(name).join(' ') + ' ') && !spec.categories.includes(name) && !W.normItem(name)) {
      spec.categories.push(name); wordsOf(name).forEach(x => taken.add(x));
    }
  }
  for (const name of known.subcategories || []) {
    if (W.normItem(name)) continue;
    if (lowered.includes(' ' + wordsOf(name).join(' ') + ' ') && !spec.subcategories.includes(name) && !spec.categories.includes(name)) {
      spec.subcategories.push(name); wordsOf(name).forEach(x => taken.add(x));
    }
  }
  if (plots.length) {
    const pairs = (known.stages || []).map(p => [p[0], p[1]]);
    for (const w of words) {
      if (GROUP_WORDS.stage.has(w)) continue;
      const pair = W.stageFor(w, pairs);
      if (pair && pairs.some(p => p[0] === pair[0] && p[1] === pair[1])) {
        taken.add(w);
        if (!spec.stages.includes(pair[1])) spec.stages.push(pair[1]);
      }
    }
  }
  for (const person of known.people || []) {
    const p = low(person);
    if (ws.has(p) && !spec.words.includes(p)) { spec.words.push(p); taken.add(p); }
  }
  const vocab = new Set(known.words || []);
  for (const w of words) {
    if (vocab.has(w) && !taken.has(w) && !STOP.has(w) && !isDigits(w) && !spec.words.includes(w)
        && !Object.values(GROUP_WORDS).some(v => v.has(w))) spec.words.push(w);
  }
  if (meets(ws, COUNT_WORDS) && !meets(ws, DETAIL) && meets(set(['kitni', 'kitne', 'how', 'count']), ws)) spec.measure = 'count';
  else if (spec.items.length && meets(ws, RATE_WORDS)) spec.measure = 'rate';   // "cement ka rate mahine-wise": rupees per bag in each month
  else if (spec.items.length && meets(ws, QTY_WORDS) && !meets(ws, MONEY_WORDS)) spec.measure = 'qty';
  if ((spec.group === 'stage' || spec.stages.length) && plots.length && !spec.categories.length && spec.measure !== 'rate'
      && !spec.subcategories.length && !spec.words.length && ['stage', 'none'].includes(spec.group)) {
    spec.source = 'stages';
    spec.group = 'stage';
    if (spec.items.length && spec.measure === 'amount' && !meets(ws, MONEY_WORDS)) spec.measure = 'qty';
  }
  words.forEach((w, i) => {
    if (!TOP.has(w)) return;
    const n = words.slice(Math.max(0, i - 2), i + 3).find(x => isDigits(x) && parseInt(x, 10) > 0 && parseInt(x, 10) <= 50);
    if (n) spec.top = parseInt(n, 10);
  });
  spec.chart = spec.group !== 'none';
  spec.entries = spec.group === 'none' || meets(ws, DETAIL);
  return normalize(spec);
}

function period(words, todayISO) {
  const ws = new Set(words), today = dayOf(todayISO);
  const ty = today.getUTCFullYear(), tm = today.getUTCMonth() + 1;
  for (let i = 0; i < words.length; i++) {
    const w = words[i], prev = i ? words[i - 1] : '';
    if (w === 'aaj' || w === 'today') return { period: 'today' };
    if (w === 'yesterday' || (w === 'kal' && !ws.has('se') && !ws.has('tak'))) return { period: 'yesterday' };
    if (GROUP_WORDS.week.has(w) && (THIS.has(prev) || LAST.has(prev))) return { period: LAST.has(prev) ? 'last_week' : 'this_week' };
    if (GROUP_WORDS.month.has(w) && (THIS.has(prev) || LAST.has(prev))) return { period: LAST.has(prev) ? 'last_month' : 'this_month' };
    if (YEAR.has(w) && (THIS.has(prev) || LAST.has(prev))) return { period: LAST.has(prev) ? 'last_year' : 'this_year' };
  }
  for (let i = 0; i < words.length; i++) {
    const m = Object.hasOwn(W.MONTHS, words[i]) ? W.MONTHS[words[i]] : null;
    if (!m) continue;
    const nxt = i + 1 < words.length ? words[i + 1] : '';
    if (i && isDigits(words[i - 1]) && parseInt(words[i - 1], 10) <= 31) continue;
    const year = isDigits(nxt) && parseInt(nxt, 10) >= 2000 && parseInt(nxt, 10) <= 2100 ? parseInt(nxt, 10) : ty - (m > tm ? 1 : 0);
    const last = isoOf(addDays(ymd(year + (m === 12 ? 1 : 0), m === 12 ? 1 : m + 1, 1), -1));
    return { period: 'custom', from: `${year}-${pad(m)}-01`, to: last };
  }
  const days = [];
  for (let i = 0; i < words.length - 1; i++) {
    const w = words[i], m = Object.hasOwn(W.MONTHS, words[i + 1]) ? W.MONTHS[words[i + 1]] : null;
    if (isDigits(w) && m && parseInt(w, 10) >= 1 && parseInt(w, 10) <= 31) {
      const year = ty - (m > tm ? 1 : 0), iso = `${year}-${pad(m)}-${pad(parseInt(w, 10))}`;
      if (isISO(iso)) days.push([i, iso]);
    }
  }
  if (days.length) {
    const [fi, first] = days[0];
    const after = new Set(words.slice(fi + 2, fi + 4));
    if (days.length > 1) { const b = days[1][1]; return { period: 'custom', from: first < b ? first : b, to: first < b ? b : first }; }
    if (meets(after, set(['tak', 'until', 'till'])) || (fi && ['until', 'till'].includes(words[fi - 1]))) return { period: 'custom', to: first };
    if (meets(after, set(['se', 'since'])) || (fi && ['from', 'since'].includes(words[fi - 1]))) return { period: 'custom', from: first };
    return { period: 'custom', from: first, to: first };
  }
  return { period: 'all' };
}

/** What the rules may match against: names already in the books on this device. */
export function knownFrom(ledgers, rowsFor, stages = []) {
  const cats = new Map(), subs = new Map(), people = new Map(), vocab = new Set();
  const pairs = stages.map(p => [p[0], p[1]]);
  for (const led of ledgers) {
    for (const r of rowsFor(led.id)) {
      const st = led.type === 'plot' ? rowStage(r) : null;
      if (st && !pairs.some(p => p[0] === st[0] && p[1] === st[1])) pairs.push(st);
      for (const w of wordsOf(r.description)) if (w.length >= 3 && !isDigits(w)) vocab.add(w);
      for (const [bag, value] of [[cats, r.category], [subs, r.subcategory], [people, rowPerson(r)]]) {
        const v = String(value ?? '').trim();
        if (v && v.length <= 60 && !bag.has(low(v))) bag.set(low(v), v);
      }
    }
  }
  const byLow = (a, b) => cmp(low(a), low(b));
  const single = [...people.values()].filter(p => !p.includes(' ') && p.length >= 3);
  return {
    ledgers: ledgers.map(l => ({ id: l.id, name: l.name, type: l.type })),
    categories: [...cats.values()].sort(byLow), subcategories: [...subs.values()].sort(byLow),
    stages: pairs, people: single.sort(byLow), words: [...vocab].sort(cmp),
  };
}

// ---------------------------------------------------------------- pages kept on this phone (meta), and the computer's
export const PHONE_KEY = 'my_pages';
export const PC_KEY = 'my_pages_pc';

export async function phonePages(store) {
  const items = await store.meta(PHONE_KEY);
  return (Array.isArray(items) ? items : []).filter(p => p && /^[0-9a-f]{32}$/.test(String(p.id || '')))
    .map(p => ({ id: p.id, spec: normalize(p.spec), created_at: p.created_at, updated_at: p.updated_at }));
}
const newId = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('');

export async function savePhonePage(store, spec, id = null) {
  const items = await phonePages(store);
  const now = new Date().toISOString().slice(0, 19);
  let hit;
  if (id) {
    hit = items.find(p => p.id === id);
    if (!hit) throw new Error(t('Ye page nahi mila.', 'That page was not found.'));
    Object.assign(hit, { spec: normalize(spec), updated_at: now });
  } else {
    if (items.length >= MAX_PAGES) throw new Error(t(`Zyada se zyada ${MAX_PAGES} pages save ho sakte hain. Koi purana page hatayein.`, `At most ${MAX_PAGES} pages can be saved. Remove an old page first.`));
    hit = { id: newId(), spec: normalize(spec), created_at: now, updated_at: now };
    items.push(hit);
  }
  await store.setMeta(PHONE_KEY, items);
  return hit;
}

export async function removePhonePage(store, id) {
  const items = await phonePages(store);
  await store.setMeta(PHONE_KEY, items.filter(p => p.id !== id));
}

/** The computer's saved pages, as of the last sync (route pages_list; older Windows: none). */
export async function pcPages(store) {
  const d = await store.meta(PC_KEY);
  return d && Array.isArray(d.pages) ? d : { pages: [], fetched_at: '' };
}

export async function refreshPcPages(store, engine) {
  let out;
  try { out = await engine.call('pages_list', {}, { timeout: 60000 }); }
  catch (err) {
    if (/unknown_route/.test(String(err && err.message || err))) { await store.setMeta(PC_KEY, { pages: [], fetched_at: new Date().toISOString(), old_windows: true }); return pcPages(store); }
    throw err;
  }
  const pages = (out && Array.isArray(out.pages) ? out.pages : []).slice(0, MAX_PAGES)
    .filter(p => p && /^[0-9a-f]{32}$/.test(String(p.id || '')))
    .map(p => ({ id: p.id, spec: normalize(p.spec), updated_at: p.updated_at || '', snapshot: p.snapshot && typeof p.snapshot === 'object' ? p.snapshot : null }));
  await store.setMeta(PC_KEY, { pages, fetched_at: new Date().toISOString() });
  return pcPages(store);
}
