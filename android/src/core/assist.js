// Smart entry help on the phone (Android 1.0.14), the same rules as Windows 2.7.17+ (windows/assist.py and
// windows/static/assist.js). No AI model, no download, nothing leaves the phone.
// 1. parseDescription: "Cement 50 bags @1250" -> 50 bags x Rs 1,250 = Rs 62,500 (offered, never applied by itself).
// 2. typical: compares a new amount with this phone's copy of the book for the same item (rows from the computer
//    plus phone entries not yet on it). An extra or missing zero is the usual cause of a flag.
// Shared with Windows: parseDescription is imported from windows/static/assist.js (one copy for both apps).

// parseDescription is NOT copied here: it is the Windows code itself (windows/static/assist.js), bundled into
// the phone app at build time, so the phone and the computer can never read a description differently.
import windowsAssist from '../../../windows/static/assist.js';
/** Understand quantity, unit and rate written inside a description. Null unless BOTH are clearly present. */
export const parseDescription = windowsAssist.parseDescription;

const FILLER = new Set(['rs', 'pkr', 'per', 'each', 'x', 'no', 'nos', 'qty', 'rate', 'for', 'of', 'and', 'the', 'ka', 'ki', 'ke',
  'bag', 'bags', 'bori', 'boriyan', 'kg', 'kgs', 'ton', 'tons', 'tonne', 'cft', 'sft', 'sqft', 'ft', 'feet', 'rft',
  'pcs', 'pc', 'piece', 'pieces', 'nag', 'trolley', 'trolly', 'truck', 'dumper', 'load', 'litre', 'liter', 'ltr',
  'meter', 'metre', 'm', 'mm', 'inch', 'dozen', 'packet', 'pack', 'box', 'roll', 'coil', 'gaz', 'maund', 'mann']);
export const MIN_SAMPLES = 3, HIGH = 4.0, LOW = 0.25;

/** 'Cement 50 bags @1250' -> 'cement'; 'Steel bar 2 ton' -> 'steel bar'. First two meaningful words. */
export function itemKey(description) {
  const words = (String(description || '').toLowerCase().match(/[a-z\u0600-\u06ff]+/g) || [])
    .filter(w => !FILLER.has(w) && !(w.endsWith('s') && FILLER.has(w.slice(0, -1))) && w.length > 1);
  return words.slice(0, 2).join(' ');
}

const blank = v => v === null || v === undefined || v === '';
/** Price for ONE unit when it can be known, else null. */
export function unitPrice(amount, qty, rate, basis) {
  const r = Number(rate), q = Number(qty), a = Number(amount), b = Number(basis);
  if (!blank(rate) && Number.isFinite(r) && r > 0) return r / (!blank(basis) && Number.isFinite(b) && b > 0 ? b : 1);
  if (!blank(qty) && Number.isFinite(q) && q > 1 && !blank(amount) && Number.isFinite(a)) return a / q;
  return null;
}

const median = list => { const s = [...list].sort((x, y) => x - y), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
const r2 = v => Math.round(v * 100) / 100;

/** history: newest first, [{date, description, amount, qty, rate, rate_basis, unit, ledger}] (expenses only). */
export function typical(history, { description, amount = null, qty = null, rate = null, basis = null, limit = 200 } = {}) {
  const key = itemKey(description), out = { key, samples: 0, flag: null };
  if (!key) return out;
  const unitHist = [], entryHist = [], recent = [];
  for (const h of history || []) {
    if (itemKey(h.description) !== key) continue;
    const up = unitPrice(h.amount, h.qty, h.rate, h.rate_basis);
    if (up) unitHist.push(up);
    entryHist.push(Number(h.amount));
    if (recent.length < 3) recent.push({ date: h.date, description: h.description, amount: h.amount, unit_price: up ? r2(up) : null, unit: h.unit || '', ledger: h.ledger || '' });
    if (entryHist.length >= limit) break;
  }
  const newUp = unitPrice(amount, qty, rate, basis);
  let base, value, kind, samples;
  if (newUp && unitHist.length >= MIN_SAMPLES) { base = median(unitHist); value = newUp; kind = 'unit'; samples = unitHist.length; }
  else if (!blank(amount) && entryHist.length >= MIN_SAMPLES && !newUp) { base = median(entryHist); value = Number(amount); kind = 'entry'; samples = entryHist.length; }
  else return { ...out, samples: entryHist.length, recent };
  const ratio = base ? value / base : null;
  const flag = ratio == null ? null : ratio >= HIGH ? 'high' : ratio <= LOW ? 'low' : null;
  return { ...out, samples, typical: r2(base), value: r2(value), basis: kind, ratio: ratio ? r2(ratio) : null, flag, recent };
}
