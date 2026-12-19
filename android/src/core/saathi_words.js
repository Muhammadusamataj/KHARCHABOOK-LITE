// Books Assistant on the phone (Android 1.0.22): the owner's own words (Roman Urdu / English) -> simple intents.
// A line-for-line port of windows/saathi_words.py (parse, language_of, numbers). test/saathi.mjs runs the Python
// file itself on the same sentences and requires the same intents, so the phone and the computer understand the
// same things (architecture point 5, 2026-12-02). Change both together.
// Numbers are plain JS numbers here (Decimal in Python); the parity test compares them as numbers.

const set = a => new Set(a);
const union = (...sets) => new Set(sets.flatMap(s => [...s]));
const has = (s, w) => s.has(w);
const inter = (a, b) => [...a].filter(x => b.has(x));

export const EN_MARK = set(['the', 'was', 'were', 'on', 'for', 'of', 'and', 'it', 'my', 'not', 'wrong', 'actually', 'should', 'with',
  'from', 'instead', 'please', 'what', 'how', 'came', 'arrived', 'received', 'paid', 'bought', 'used', 'left',
  'are', 'at', 'has', 'have', 'been', 'we', 'i', 'our', 'into', 'out', 'bags', 'total', 'this', 'that', 'there',
  'which', 'where', 'when', 'did', 'do', 'mistakes', 'errors', 'books', 'remove', 'take', 'be', 'all', 'show',
  'week', 'weekly', 'much', 'many', 'spent', 'cost']);
export const UR_MARK = set(['hai', 'hain', 'hn', 'hy', 'ka', 'ki', 'ke', 'ko', 'ne', 'se', 'pe', 'py', 'par', 'mein', 'mn', 'nahi', 'nahin',
  'nhi', 'ni', 'tha', 'thi', 'thay', 'laga', 'lagi', 'lage', 'aaya', 'aya', 'aai', 'aayi', 'ai', 'aaye', 'aye',
  'diye', 'diya', 'bori', 'bacha', 'bachi', 'karo', 'kro', 'krdo', 'kardo', 'wala', 'wali', 'wale', 'aur', 'orr',
  'asal', 'bajaye', 'kitna', 'kitni', 'kya', 'ye', 'yeh', 'woh', 'wo', 'gaya', 'gai', 'gya', 'agaya', 'hua',
  'huwa', 'meri', 'mera', 'mere', 'sab', 'bhi', 'abhi', 'jo', 'kis', 'kaun', 'theek', 'batao', 'dekho', 'hazar',
  'nikalo', 'jorro', 'joro', 'dalo', 'daalo', 'kal', 'aaj', 'kuch', 'phir', 'fir', 'liye', 'lagao', 'dein']);

let LANG = 'ur';
/** Books Assistant text in the owner's language: Roman Urdu (default) or English. */
export const t = (ur, en) => LANG === 'en' ? en : ur;
export const currentLang = () => LANG;
export function speaking(lang, fn) {
  const before = LANG; LANG = lang === 'en' ? 'en' : 'ur';
  try { return fn(); } finally { LANG = before; }
}
let PEOPLE = [];
/** One-word names the books already know (Baber, ...), for the duration of fn. */
export function knowing(names, fn) {
  const before = PEOPLE; PEOPLE = (names || []).filter(n => !String(n).trim().includes(' '));
  try { return fn(); } finally { PEOPLE = before; }
}

const words = text => String(text || '').toLowerCase().match(/[a-z]+/g) || [];
export function languageOf(text) {
  const ws = words(text);
  const en = ws.filter(w => EN_MARK.has(w)).length, ur = ws.filter(w => UR_MARK.has(w)).length;
  return en > ur ? 'en' : ur > en ? 'ur' : null;
}

export const ITEM_WORDS = {
  cement: 'Cement', siment: 'Cement', cemant: 'Cement', simint: 'Cement',
  steel: 'Steel', sariya: 'Steel', sarya: 'Steel', saria: 'Steel', sarria: 'Steel', rebar: 'Steel', loha: 'Steel', saryia: 'Steel',
  brick: 'Bricks', bricks: 'Bricks', eent: 'Bricks', eenten: 'Bricks', ent: 'Bricks', inten: 'Bricks', eentain: 'Bricks', eentein: 'Bricks',
  rait: 'Rait', ret: 'Rait', reet: 'Rait', sand: 'Rait', raet: 'Rait',
  crush: 'Crush', bajri: 'Crush', kankar: 'Crush', gravel: 'Crush',
  gera: 'Gera', geera: 'Gera',
  wire: 'Binding Wire', tar: 'Binding Wire', taar: 'Binding Wire',
  polythene: 'Polythene', polithene: 'Polythene', shopper: 'Polythene',
};
export const DEFAULT_UNIT = { Cement: 'bag', Steel: 'kg', Bricks: 'brick', Rait: 'dumper', Crush: 'dumper', Gera: 'dumper', 'Binding Wire': 'kg', Polythene: 'roll' };
export const STOCK_ITEMS = Object.keys(DEFAULT_UNIT);
export const UNIT_WORDS = {
  bag: 'bag', bags: 'bag', bori: 'bag', boriyan: 'bag', boryan: 'bag', boriya: 'bag', thaila: 'bag', thele: 'bag', thaile: 'bag', bora: 'bag', borian: 'bag',
  ton: 'ton', tons: 'ton', tonne: 'ton', tonnes: 'ton', tan: 'ton',
  kg: 'kg', kgs: 'kg', kilo: 'kg', kilos: 'kg',
  dumper: 'dumper', dumpers: 'dumper', dampar: 'dumper', dumpar: 'dumper',
  truck: 'truck', trucks: 'truck', trak: 'truck', trolley: 'trolley', trolly: 'trolley', tralli: 'trolley',
  brick: 'brick', pcs: 'piece', piece: 'piece', pieces: 'piece', nag: 'piece',
  cft: 'cft', sft: 'sft', roll: 'roll', rolls: 'roll', length: 'length', lengths: 'length',
};
export const STAGE_WORDS = [
  [['lean', 'leen', 'pcc', 'lean/pcc', 'lin'], ['Foundation', 'Lean / PCC']],
  [['raft', 'raaft', 'rafat', 'raft.'], ['Foundation', 'Raft']],
  [['excavation', 'khudai', 'khodai', 'khudayi'], ['Foundation', 'Excavation']],
  [['footing', 'footings', 'futing'], ['Foundation', 'Footings']],
  [['plinth beam', 'plinth-beam'], ['Foundation', 'Plinth Beam']],
  [['dpc'], ['Foundation', 'DPC']],
  [['backfill', 'backfilling', 'bharai', 'bharayi'], ['Foundation', 'Backfilling']],
  [['termite', 'deemak', 'dimak'], ['Foundation', 'Anti-termite Treatment']],
  [['compaction', 'compection', 'compacton', 'kompaction'], ['Foundation', 'Compaction']],
  [['plinth layout'], ['Foundation', 'Plinth Layout']],
  [['chinai', 'brickwork', 'brick work', 'chunai'], ['Grey Structure', 'Brick Work']],
  [['column', 'columns', 'pillar', 'pillars', 'kalam'], ['Grey Structure', 'Columns']],
  [['beam', 'beams', 'shateer', 'shatir'], ['Grey Structure', 'Beams']],
  [['slab', 'roof', 'chhat', 'chat', 'chhatt', 'lenter', 'linter', 'lintel'], ['Grey Structure', 'Slab / Roof']],
  [['stairs', 'seerhi', 'seerhiyan', 'sirhi', 'stair'], ['Grey Structure', 'Stairs']],
  [['plaster', 'palaster', 'plastar'], ['Finishing', 'Plaster']],
  [['tiles', 'tile', 'floor', 'flooring', 'farsh'], ['Finishing', 'Flooring / Tiles']],
  [['plumbing', 'pipe', 'pipes'], ['Finishing', 'Plumbing']],
  [['wiring', 'electrical', 'bijli'], ['Finishing', 'Electrical']],
  [['paint', 'rang', 'pent'], ['Finishing', 'Paint']],
  [['door', 'doors', 'window', 'windows', 'darwaza', 'khirki'], ['Finishing', 'Doors / Windows']],
];
export const LABOUR_WORDS = {
  mistri: 'Mistri', mistry: 'Mistri', mestri: 'Mistri', raj: 'Mistri', mason: 'Mistri',
  mazdoor: 'Mazdoor', mazdor: 'Mazdoor', mazdur: 'Mazdoor', labour: 'Labour', labor: 'Labour',
  lebar: 'Labour', dihari: 'Labour', dihadi: 'Labour', karigar: 'Mistri', thekedar: 'Contractor',
  theekedar: 'Contractor', contractor: 'Contractor', fixer: 'Steel fixing', shuttering: 'Shuttering',
  shatring: 'Shuttering', plumber: 'Plumber', electrician: 'Electrician', painter: 'Painter',
};
const LABOUR = set(Object.keys(LABOUR_WORDS));
const CORRECT = set(['asal', 'asl', 'asli', 'galat', 'ghalat', 'glt', 'galti', 'ghalti', 'sahi', 'correct', 'durust', 'badlo',
  'badal', 'badldo', 'change', 'theek', 'thik', 'actually', 'wrong', 'mistake', 'should', 'correction']);
const NOT = set(['nahi', 'nahin', 'ni', 'nai', 'nhi', 'na', 'not']);
const INSTEAD = set(['bajaye', 'bajae', 'bjaye', 'bajay', 'instead', 'jagah', 'rather']);
const WRONG_BEFORE = set(['not', 'instead', 'rather']);
const WAS = set(['tha', 'thi', 'the', 'thy', 'thay', 'hai', 'he', 'hy', 'was', 'were']);
const EN_FILLER = set(['the', 'a', 'an', 'with', 'for', 'from', 'into', 'to', 'of', 'on', 'at', 'in', 'my', 'our', 'his', 'her',
  'their', 'it', 'its', 'was', 'were', 'is', 'are', 'be', 'been', 'this', 'that', 'we', 'i', 'he', 'she',
  'they', 'all', 'should', 'actually', 'wrong', 'had', 'has', 'have', 'by', 'as', 's', 'more', 'please',
  'some', 'than', 'out', 'up', 'there', 'did', 'do', 'take']);
const MOVE = set(['daalo', 'dalo', 'dal', 'daal', 'jodo', 'jorro', 'joro', 'jor', 'lagao', 'shift', 'move', 'moved', 'shifted',
  'karo', 'krdo', 'kardo', 'kro', 'kr', 'liye', 'ka', 'ki', 'ke']);
const OUT_OF_STOCK = set(['nikalo', 'nikal', 'nikaal', 'nikaalo', 'nikaldo', 'remove']);
const DELETE = set(['delete', 'mitao', 'mita', 'mitado', 'hatao', 'hata', 'hatado', 'khatam']);
const ENTRY = set(['entry', 'entri', 'entries', 'entriyan', 'bill', 'voucher']);
const CONTRACT = set(['theka', 'theeka', 'thekay', 'theke', 'thika', 'theka.', 'contract', 'thaika']);
export const RECEIVE = set(['aya', 'aaya', 'ai', 'aai', 'aayi', 'ayi', 'aye', 'aaye', 'ayee', 'agya', 'agaya', 'aagaya', 'aagya', 'agai',
  'aagai', 'agayi', 'mila', 'mili', 'mile', 'received', 'receive', 'recieve', 'recieved', 'recive', 'pohancha',
  'pohanchi', 'pohanch', 'pahuncha', 'pahunchi', 'delivered', 'utra', 'utri', 'utre', 'arrived', 'came']);
export const USE = set(['laga', 'lagi', 'lage', 'lgi', 'lg', 'lga', 'lgy', 'lgay', 'lagay', 'lagaya', 'lagai', 'lagaye', 'used', 'use',
  'istemal', 'istamal', 'dali', 'dala', 'dale', 'dalay', 'daali', 'daala', 'khapat', 'kharch', 'consumed']);
export const LEFT = set(['bacha', 'bachi', 'bache', 'bach', 'bachay', 'bachy', 'left', 'pari', 'para', 'pare', 'pada', 'padi', 'parri']);
const LEFT_MARK = set(['baqi', 'baki', 'baqaya', 'remain', 'remaining', 'raminaing', 'remaning', 'balance']);
export const PAY = set(['diye', 'diya', 'di', 'dia', 'dye', 'diay', 'paid', 'pay', 'ada', 'adaigi', 'adayegi', 'payment', 'dey']);
export const BUY = set(['kharida', 'kharidi', 'kharide', 'khareeda', 'khareedi', 'khareede', 'bought', 'purchased', 'purchase',
  'liya', 'liye', 'mangwaya', 'mangwai', 'mangwaye', 'order']);
const NONE_WORDS = set(['kuch', 'thora', 'thori', 'some']);
const SPLIT = set(['phir', 'fir', 'then', 'aur', 'or', 'orr', 'and', 'phr', 'uske', 'baad']);
export const MONTHS = { jan: 1, january: 1, feb: 2, february: 2, mar: 3, march: 3, apr: 4, april: 4, may: 5, mai: null, jun: 6, june: 6,
  jul: 7, july: 7, aug: 8, august: 8, sep: 9, sept: 9, september: 9, oct: 10, october: 10, nov: 11, november: 11, nawambar: 11,
  dec: 12, december: 12, disambar: 12 };
const MULTIPLIER = { hazar: 1000, hazaar: 1000, hzar: 1000, hajar: 1000, thousand: 1000, k: 1000, lakh: 100000, lac: 100000, lak: 100000,
  'lakh.': 100000, crore: 10000000, karor: 10000000 };
export const MONEY_MARK = set(['rs', 'rs.', 'rupay', 'rupees', 'rupee', 'rupaye', 'pkr']);
export const RATE_MARK = set(['rate', '@', 'per', 'fi', 'at']);

const NUM = String.raw`\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?`;
const TOKEN = new RegExp(String.raw`(${NUM})([a-z]+)?|@|[a-z؀-ۿ]+(?:[./][a-z]+)?`, 'gi');

export function dec(value) {
  const d = Number(String(value).replace(/,/g, ''));
  return Number.isFinite(d) ? d : null;
}
export function normItem(text) {
  const x = String(text || '').trim().toLowerCase();
  if (!x) return null;
  if (Object.hasOwn(ITEM_WORDS, x)) return ITEM_WORDS[x];
  return STOCK_ITEMS.find(name => x === name.toLowerCase()) || null;
}
export function normUnit(text) {
  const x = String(text || '').trim().toLowerCase().replace(/\.+$/, '');
  return (Object.hasOwn(UNIT_WORDS, x) && UNIT_WORDS[x]) || (Object.values(UNIT_WORDS).includes(x) ? x : null);
}
export function stageFor(text, extra = []) {
  const x = String(text || '').toLowerCase().split(/\s+/).filter(Boolean).join(' ');
  if (!x) return null;
  for (const [stage, sub] of extra) if (x === sub.toLowerCase() || x === `${stage} ${sub}`.toLowerCase()) return [stage, sub];
  for (const [ws, pair] of STAGE_WORDS) if (ws.includes(x) || x === pair[1].toLowerCase()) return pair;
  return null;
}
const samePair = (a, b) => !!a && !!b && a[0] === b[0] && a[1] === b[1];

/** difflib.SequenceMatcher(None, a, b).ratio() for short words (no junk heuristics apply below 200 letters). */
export function ratio(a, b) {
  const matches = (alo, ahi, blo, bhi) => {
    let best = [alo, blo, 0];
    const b2j = {};
    for (let j = blo; j < bhi; j++) (b2j[b[j]] ||= []).push(j);
    let lens = {};
    for (let i = alo; i < ahi; i++) {
      const next = {};
      for (const j of b2j[a[i]] || []) {
        const k = (lens[j - 1] || 0) + 1; next[j] = k;
        if (k > best[2]) best = [i - k + 1, j - k + 1, k];
      }
      lens = next;
    }
    const [i, j, k] = best;
    if (!k) return 0;
    return k + matches(alo, i, blo, j) + matches(i + k, ahi, j + k, bhi);
  };
  const total = a.length + b.length;
  return total ? 2 * matches(0, a.length, 0, b.length) / total : 1;
}

export function person(word) {
  if (word.length < 4 || NOT_A_NAME.has(word) || normItem(word) || LABOUR.has(word)) return null;
  for (const n of PEOPLE) if (n.toLowerCase() === word) return n;
  const close = PEOPLE.filter(n => n.slice(0, 1).toLowerCase() === word.slice(0, 1) && ratio(n.toLowerCase(), word) >= 0.8);
  return close.length === 1 ? close[0] : null;
}

function tokens(text) {
  const out = [];
  for (const m of String(text || '').toLowerCase().matchAll(TOKEN)) {
    if (m[1]) {
      out.push(['num', dec(m[1])]);
      const tail = m[2];
      if (tail) out.push(Object.hasOwn(MULTIPLIER, tail) ? ['mult', MULTIPLIER[tail]] : ['word', tail]);
    } else {
      const w = m[0];
      if (Object.hasOwn(MULTIPLIER, w) && out.length && out[out.length - 1][0] === 'num') out.push(['mult', MULTIPLIER[w]]);
      else out.push(['word', w]);
    }
  }
  return out;
}

const iso = d => `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}-${String(d.getUTCDate()).padStart(2, '0')}`;
const day = s => new Date(s + 'T00:00:00Z');
function dateFrom(ws, today) {
  for (let i = 0; i < ws.length; i++) {
    const [kind, value] = ws[i];
    if (kind !== 'word') continue;
    if (['aaj', 'aj', 'today'].includes(value)) return [today, new Set([i])];
    if (['kal', 'yesterday'].includes(value)) return [iso(new Date(day(today) - 864e5)), new Set([i])];
    if (['parson', 'parso'].includes(value)) return [iso(new Date(day(today) - 2 * 864e5)), new Set([i])];
    const month = Object.hasOwn(MONTHS, value) ? MONTHS[value] : null;
    if (month) {
      let d = null, used;
      if (i > 0 && ws[i - 1][0] === 'num') { d = ws[i - 1][1]; used = new Set([i - 1, i]); }
      else if (i + 1 < ws.length && ws[i + 1][0] === 'num') { d = ws[i + 1][1]; used = new Set([i, i + 1]); }
      if (d !== null && Number.isInteger(d) && d >= 1 && d <= 31) {
        // An explicit year beside the month wins (ISO dates arrive as "30 nov 2026").
        let explicit = null;
        for (let j = Math.max(0, i - 1); j < Math.min(ws.length, i + 3); j++) {
          if (used.has(j) || ws[j][0] !== 'num') continue;
          const y = ws[j][1];
          if (Number.isInteger(y) && y >= 1900 && y <= 2100) { explicit = y; used.add(j); break; }
        }
        let year = explicit ?? Number(today.slice(0, 4));
        const make = y => { const x = new Date(Date.UTC(y, month - 1, d)); return x.getUTCMonth() === month - 1 ? x : null; };
        let x = make(year);
        if (x) {
          if (explicit === null && iso(x) > today) x = make(year - 1);
          if (x) return [iso(x), used];
        }
      }
    }
  }
  return [null, new Set()];
}

const monthName = m => { const n = parseInt(m, 10); if (String(n) !== String(m).replace(/^0+(?=\d)/, '')) return m; return Object.keys(MONTHS).find(k => MONTHS[k] === n && k.length === 3) || m; };
const isVerb = w => RECEIVE.has(w) || USE.has(w) || LEFT.has(w) || PAY.has(w) || BUY.has(w);

function clauses(text) {
  // ISO dates first: the day/month rule below would read "2026-11-30" as 26 Nov.
  let raw = String(text || '').replace(/(\d{4})-(\d{2})-(\d{2})/g, (_, y, mo, d) => ` ${parseInt(d, 10)} ${monthName(mo)} ${y} `);
  raw = raw.replace(/(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?/g, (_, a, b, y) => ` ${a} ${monthName(b)}${y ? ' ' + y : ''} `);
  raw = raw.replace(/\b(?:aa|a)\s+(?:gaya|gya|gai|gayi|gyi|gye|gaye|gy|gae)\b/gi, ' agaya ');
  raw = raw.replace(/\b(?:lag|lg)\s+(?:gaya|gya|gai|gayi|gyi|gye|gaye|gy|gae)\b/gi, ' laga ');
  raw = raw.replace(/\b(?:ke|ki|k|kay)\s+(?:liye|liay|lie|liya)\b/gi, ' pe ');   // "raft ke liye" = for raft
  const out = [];
  for (const piece of raw.split(/,(?!\d)|;/)) {
    let current = [];
    for (const tok of tokens(piece)) {
      current.push(tok);
      if (tok[0] === 'word' && isVerb(tok[1])) { out.push(current); current = []; }
    }
    if (current.length) out.push(current);
  }
  return mergeLoneVerbs(out);
}

function priceOnly(clause) {
  const ws = new Set(clause.filter(([k]) => k === 'word').map(([, v]) => v));
  return clause.some(([k]) => k === 'num') && ![...ws].some(w => normItem(w)) &&
    [...ws].some(w => RATE_MARK.has(w) || MONEY_MARK.has(w) || ['rate', 'total', 'kul'].includes(w));
}

function mergeLoneVerbs(cls) {
  const out = []; let carry = [];
  cls.forEach((c, n) => {
    const clause = [...carry, ...c]; carry = [];
    const nxt = n + 1 < cls.length ? cls[n + 1] : null;
    const figures = clause.some(([k, v]) => k === 'num' || (k === 'word' && normItem(v)));
    const place = clause.some(([k, v]) => k === 'word' && stageFor(v));
    const verb = clause.some(([k, v]) => k === 'word' && isVerb(v));
    const nextVerb = nxt !== null && nxt.some(([k, v]) => k === 'word' && isVerb(v));
    const acts = clause.some(([k, v]) => k === 'word' && (RECEIVE.has(v) || USE.has(v) || PAY.has(v) || BUY.has(v)));
    if (nxt !== null && verb && !figures && !place && !nextVerb) carry = clause;
    else if (nxt !== null && !verb && figures && nextVerb) carry = clause;
    else if (out.length && !verb && !figures && place) out[out.length - 1] = [...out[out.length - 1], ...clause];
    else if (out.length && !verb && !place && priceOnly(clause)) out[out.length - 1] = [...out[out.length - 1], ...clause];
    else if (out.length && acts && !figures && !place) out[out.length - 1] = [...out[out.length - 1].filter(([k, v]) => !(k === 'word' && LEFT.has(v))), ...clause];
    else out.push(clause);
  });
  if (carry.length) out.push(carry);
  return out;
}

const QUESTION = set(['kitna', 'kitni', 'kitne', 'kya', 'kaun', 'kaunsa', 'kab', 'kahan', 'how', 'what', 'which']);
export const NOT_A_NAME = union(RECEIVE, USE, LEFT, LEFT_MARK, PAY, BUY, SPLIT, CORRECT, NOT, INSTEAD, WAS, MOVE, OUT_OF_STOCK,
  DELETE, ENTRY, CONTRACT, QUESTION, set(Object.keys(MULTIPLIER)), MONEY_MARK,
  set(['ko', 'ne', 'se', 'pe', 'py', 'par', 'mein', 'mn', 'wala', 'wali', 'wale', 'aur', 'or', 'orr', 'ye', 'yeh',
    'woh', 'wo', 'is', 'us', 'ab', 'abhi', 'kul', 'total', 'tak', 'hua', 'huwa', 'diya', 'stock', 'payment',
    'advance', 'qist', 'baqi', 'baki', 'excavator', 'machine', 'sab', 'bhi', 'kaam', 'kam', 'shuru',
    'mukammal', 'start', 'hogaya', 'hogya', 'gaya', 'gya', 'hua', 'tha', 'thi']), EN_FILLER);

/** Python's int(Decimal.quantize(1)): whole numbers stay, halves go to the even neighbour. */
export function whole(v) {
  if (v === null || v === undefined) return null;
  if (Number.isInteger(v)) return v;
  const f = Math.floor(v), diff = v - f;
  return diff > 0.5 ? f + 1 : diff < 0.5 ? f : (f % 2 === 0 ? f : f + 1);
}

function figures(ws, used) {
  let amount = null, unit = null; const quantities = [];
  ws.forEach(([kind, value], i) => {
    if (used.has(i) || kind !== 'num') return;
    const nxt = i + 1 < ws.length ? ws[i + 1] : null, prev = i ? ws[i - 1] : null;
    if (nxt && nxt[0] === 'mult') {
      amount = amount !== null && prev && prev[0] === 'mult' ? (amount || 0) + value * nxt[1] : value * nxt[1];
      return;
    }
    if ((prev && prev[0] === 'word' && MONEY_MARK.has(prev[1])) || (nxt && nxt[0] === 'word' && MONEY_MARK.has(nxt[1]))) { amount = value; return; }
    const after = ws.slice(i + 1, i + 4).filter(([k]) => k === 'word').map(([, v]) => v);
    if (after.length && normUnit(after[0])) unit = unit || normUnit(after[0]);
    const before = ws.slice(Math.max(0, i - 2), i).filter(([k]) => k === 'word').map(([, v]) => v);
    quantities.push([value, after.some(w => (NOT.has(w) && !WRONG_BEFORE.has(w)) || ['galat', 'ghalat', 'glt', 'wrong'].includes(w))
      || before.some(w => WRONG_BEFORE.has(w))]);
  });
  return [amount !== null ? whole(amount) : null, quantities, unit];
}

const isAlpha = s => /^\p{L}+$/u.test(s);
const title = s => s.replace(/\p{L}+/gu, w => w[0].toUpperCase() + w.slice(1).toLowerCase());

function special(text, today, stages) {
  const ws = tokens(text);
  const [date, used] = dateFrom(ws, today);
  const plain = ws.filter(([k]) => k === 'word').map(([, v]) => v);
  const wset = new Set(plain);
  if (inter(wset, QUESTION).length || String(text).includes('?')) return null;
  const joined = plain.join(' ');
  const items = [];
  for (const w of plain) { const it = normItem(w); if (it && !items.includes(it)) items.push(it); }
  const found = [];
  plain.forEach((w, i) => { const pair = stageFor(w, stages); if (pair && !found.some(([, p]) => samePair(p, pair))) found.push([i, pair]); });
  for (const [list, pair] of STAGE_WORDS) for (const s of list) {
    if (s.includes(' ') && ` ${joined} `.includes(` ${s} `) && !found.some(([, p]) => samePair(p, pair))) {
      found.push([joined.slice(0, ` ${joined} `.indexOf(` ${s} `)).split(/\s+/).filter(Boolean).length, pair]);
    }
  }
  found.sort((a, b) => a[0] - b[0] || (a[1][0] < b[1][0] ? -1 : a[1][0] > b[1][0] ? 1 : a[1][1] < b[1][1] ? -1 : a[1][1] > b[1][1] ? 1 : 0));
  const [amount, quantities, unit] = figures(ws, used);
  const verbs = new Set(inter(wset, union(RECEIVE, USE, LEFT, PAY, BUY)));
  const said = wordsOf(ws);
  const base = { type: null, item: null, quantity: null, unit, left_after: null, amount: null, rate: null, stage: null, substage: null, who: null, date, words: said };
  const wrongAfter = position => {
    for (const w of plain.slice(position + 1, position + 4)) {
      if (normItem(w) || stageFor(w, stages)) return false;
      if ((NOT.has(w) || INSTEAD.has(w)) && !WRONG_BEFORE.has(w)) return true;
    }
    return false;
  };
  const wrongBefore = position => {
    for (const w of plain.slice(Math.max(0, position - 3), position).reverse()) {
      if (normItem(w) || stageFor(w, stages)) return false;
      if (WRONG_BEFORE.has(w)) return true;
    }
    return false;
  };
  if (inter(wset, CONTRACT).length) {
    let who = null;
    const i = plain.findIndex(w => CONTRACT.has(w));
    const skip = union(set(['ka', 'ki', 'ke', 'ko', 'ne', 'wala', 'wale']), EN_FILLER);
    const before = plain.slice(0, i).filter(x => !skip.has(x)), after = plain.slice(i + 1).filter(x => !skip.has(x));
    for (const x of [...before.slice(-1), ...after.slice(0, 1)]) {
      if (isAlpha(x) && x.length >= 3 && !NOT_A_NAME.has(x) && !normItem(x) && !stageFor(x, stages) && !LABOUR.has(x)) { who = title(x); break; }
    }
    const fig = amount !== null ? amount : (quantities.find(([q]) => q >= 1000) ? whole(quantities.find(([q]) => q >= 1000)[0]) : null);
    return { ...base, type: 'contract', who, amount: fig, unit: null, phase: found.map(([, p]) => p[1]).join(' + ') || null };
  }
  if ((inter(wset, OUT_OF_STOCK).length && wset.has('stock')) || (inter(wset, DELETE).length && inter(wset, ENTRY).length)) {
    const q = quantities.find(([x]) => x < 1000 || unit);
    const big = quantities.find(([x]) => x >= 1000 && !unit);
    return { ...base, type: 'unstock', item: items[0] || null, quantity: q ? q[0] : null,
      amount: amount !== null ? amount : (big ? whole(big[0]) : null), delete: !!(inter(wset, DELETE).length && inter(wset, ENTRY).length) };
  }
  const corrected = inter(wset, union(CORRECT, INSTEAD)).length > 0 || quantities.some(([, f]) => f);
  if (found.length >= 2 && (corrected || inter(wset, NOT).length || inter(wset, set(['move', 'moved', 'shift', 'shifted'])).length)) {
    const source = found.find(([i]) => wrongAfter(i)) || found.find(([i]) => wrongBefore(i)) || found[0];
    const target = found.find(([, p]) => !samePair(p, source[1]))[1];
    return { ...base, type: 'move', item: items[0] || null, quantity: quantities.length ? quantities[0][0] : null,
      stage: source[1][0], substage: source[1][1], to_stage: target[0], to_substage: target[1] };
  }
  const verbsNotUse = [...verbs].filter(v => !USE.has(v));
  if (items.length >= 2 && !verbsNotUse.length && (corrected || inter(wset, NOT).length || (inter(wset, WAS).length && !verbs.size))) {
    const positions = {};
    for (const it of items.slice(0, 2)) positions[it] = Math.max(...plain.map((w, i) => normItem(w) === it ? i : -1));
    const old = items.slice(0, 2).find(it => wrongAfter(positions[it])) || items.slice(0, 2).find(it => wrongBefore(positions[it])) || items[0];
    const nu = items.slice(0, 2).find(it => it !== old);
    return { ...base, type: 'rename', item: old, new_item: nu, quantity: quantities.length ? quantities[0][0] : null,
      stage: found.length ? found[0][1][0] : null, substage: found.length ? found[0][1][1] : null };
  }
  if (items.length && found.length && quantities.length && corrected) {
    const right = quantities.filter(([, w]) => !w).map(([q]) => q), wrong = quantities.filter(([, f]) => f).map(([q]) => q);
    if (right.length) return { ...base, type: 'fix_qty', item: items[0], quantity: right[0], old_quantity: wrong.length ? wrong[0] : null,
      stage: found[0][1][0], substage: found[0][1][1] };
  }
  const subject = items.length ? items : plain.filter(w => w.length >= 3 && !NOT_A_NAME.has(w) && !stageFor(w, stages)
    && !STAGE_WORDS.some(([s]) => s.some(x => x.includes(w))) && !Object.hasOwn(MONTHS, w));
  if (found.length === 1 && !verbs.size && !quantities.length && amount === null && !inter(wset, LABOUR).length
      && subject.length && inter(wset, union(CORRECT, MOVE, WAS)).length) {
    return { ...base, type: 'move', item: items[0] || null, to_stage: found[0][1][0], to_substage: found[0][1][1] };
  }
  return null;
}

/** The owner's message -> intents. stages: [stage, substage] pairs this Plot uses. today: 'YYYY-MM-DD'. */
export function parse(text, today, stages = [], lastItem = null) {
  const out = [], plain = [];
  const flush = () => {
    if (!plain.length) return;
    const got = parsePlain(plain.join(' . '), today, stages, lastItem);
    out.push(...got);
    lastItem = [...got].reverse().find(i => i.item)?.item || lastItem;
    plain.length = 0;
  };
  for (const sentence of String(text || '').split(/[;\n]+|\.(?!\d)/)) {
    if (!sentence.trim()) continue;
    const sp = special(sentence, today, stages);
    if (sp) { flush(); out.push(sp); } else plain.push(sentence);
  }
  flush();
  return out;
}

function parsePlain(text, today, stages, lastItem) {
  const intents = [];
  let itemBefore = lastItem;
  for (const ws of clauses(text)) {
    const [date, used] = dateFrom(ws, today);
    let item = null, unit = null, verb = null, stage = null, who = null, rate = null, amount = null, pendingMult = null;
    const quantities = [];
    let hasLeft = false, hasNone = false;
    ws.forEach(([kind, value], i) => {
      if (used.has(i)) return;
      if (kind === 'num') {
        const nxt = i + 1 < ws.length ? ws[i + 1] : null;
        if (nxt && nxt[0] === 'mult') {
          const money = value * nxt[1];
          if (amount !== null && pendingMult && pendingMult > nxt[1]) amount += money; else amount = money;
          pendingMult = nxt[1];
          return;
        }
        const prev = i ? ws[i - 1] : null;
        if (prev && prev[0] === 'word' && RATE_MARK.has(prev[1])) { rate = value; return; }
        if (prev && prev[0] === 'word' && MONEY_MARK.has(prev[1])) { amount = value; return; }
        if (nxt && nxt[0] === 'word' && MONEY_MARK.has(nxt[1])) { amount = value; return; }
        if (nxt && nxt[0] === 'word' && (nxt[1] === 'rate' || (['ka', 'ke', 'ki'].includes(nxt[1]) && i + 2 < ws.length
            && ws[i + 2][0] === 'word' && ws[i + 2][1] === 'rate'))) { rate = value; return; }
        quantities.push(value);
        return;
      }
      if (kind !== 'word') return;
      const w = value;
      if (Object.hasOwn(ITEM_WORDS, w) || normItem(w)) item = normItem(w);
      else if (normUnit(w) && quantities.length) unit = unit || normUnit(w);
      else if (LABOUR.has(w)) who = who || LABOUR_WORDS[w];
      else if (person(w)) who = who || title(w);   // as written; the planner shows the books' spelling and says so
      else if (LEFT_MARK.has(w)) hasLeft = true;
      else if (NONE_WORDS.has(w)) hasNone = true;
      if (RECEIVE.has(w)) verb = 'receive';
      else if (USE.has(w)) verb = 'use';
      else if (LEFT.has(w)) verb = 'left';
      else if (PAY.has(w)) verb = 'pay';
      else if (BUY.has(w)) verb = 'buy';
      const pair = stageFor(w, stages);
      if (pair && !(w === 'chat' && verb)) stage = pair;
    });
    const joined = ws.filter(([k]) => k === 'word').map(([, v]) => v).join(' ');
    for (const [list, pair] of STAGE_WORDS) if (list.some(s => s.includes(' ') && joined.includes(s))) stage = pair;
    if (verb === null && !(quantities.length || amount)) {
      if (date && intents.length && !intents[intents.length - 1].date) intents[intents.length - 1].date = date;
      continue;
    }
    if (hasLeft && verb === null && quantities.length && !hasNone) verb = 'left';
    if (who && (verb === 'pay' || verb === null)) {
      if (amount === null && quantities.length && !unit) amount = quantities.shift();
      intents.push(intent('labour', null, null, null, { amount: whole(amount), substage: stage, who: who || 'Labour', date, words: wordsOf(ws) }));
      continue;
    }
    if (item === null && unit === null && !quantities.length && ['receive', 'use', 'left'].includes(verb) && itemBefore === null) continue;
    item = item || ((unit === null || unit === DEFAULT_UNIT[itemBefore] || (itemBefore === 'Steel' && ['kg', 'ton'].includes(unit))) ? itemBefore : null);
    const quantity = quantities.length ? quantities[0] : null;
    if (verb === 'buy' || (rate !== null && [null, 'receive', 'buy'].includes(verb)) || (amount !== null && ['receive', 'buy'].includes(verb))) {
      intents.push(intent('purchase', item, quantity, unit, { amount: whole(amount), rate, substage: stage, date, words: wordsOf(ws) }));
    } else if (verb === 'receive') {
      intents.push(intent('receive', item, quantity, unit, { date, words: wordsOf(ws) }));
    } else if (verb === 'use') {
      intents.push(intent('use', item, hasNone ? null : quantity, unit, { substage: stage, date, words: wordsOf(ws) }));
    } else if (verb === 'left') {
      const prev = intents.length ? intents[intents.length - 1] : null;
      if (prev && prev.type === 'use' && prev.quantity === null && prev.left_after === null && (item === null || [null, item].includes(prev.item))) {
        prev.left_after = quantity; prev.item = prev.item || item; prev.unit = prev.unit || unit; prev.words += ' · ' + wordsOf(ws);
      } else intents.push(intent('count', item, quantity, unit, { date, words: wordsOf(ws) }));
    } else if (verb === null && quantity !== null && stage) {
      intents.push(intent('use', item, quantity, unit, { substage: stage, date, words: wordsOf(ws) }));
    } else continue;
    if (item) itemBefore = item;
  }
  return intents;
}

const LEAD_FILLER = set(['gai', 'gaya', 'gya', 'gy', 'gayi', 'gye', 'hai', 'he', 'hy', 'tha', 'thi', 'phir', 'fir', 'or', 'orr',
  'aur', 'and', 'then', 'hogya', 'hogaya', 'ho', 'gae']);
function wordsOf(ws) {
  let i = 0;
  while (i < ws.length && ws[i][0] === 'word' && LEAD_FILLER.has(ws[i][1])) i++;
  return ws.slice(i).map(([k, v]) => k === 'mult' ? ({ 1000: 'hazar', 100000: 'lakh', 10000000: 'crore' }[v] || String(v)) : String(v)).join(' ');
}
function intent(kind, item, quantity, unit, { left_after = null, amount = null, rate = null, substage = null, who = null, date = null, words = '' } = {}) {
  const [stage, sub] = Array.isArray(substage) ? substage : [null, null];
  return { type: kind, item, quantity, unit, left_after, amount, rate, stage, substage: sub, who, date, words };
}
