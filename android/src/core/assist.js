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

// Quantity written in a description ("Cement 100 bags"): the same units and rules as windows/ask.py
// (UNITS, unit_name, quantity), so the phone and the computer compare the same prices.
const QTY_UNITS = ['bags', 'bag', 'boriyan', 'bori', 'kgs', 'kg', 'tons', 'ton', 'tonnes', 'tonne', 'cft', 'sft', 'rft', 'ft', 'feet', 'pcs', 'pc',
  'pieces', 'piece', 'nag', 'trolleys', 'trolley', 'trolly', 'trucks', 'truck', 'dumpers', 'dumper', 'loads', 'load', 'ltrs', 'ltr',
  'litres', 'litre', 'liters', 'liter', 'bundles', 'bundle', 'rolls', 'roll', 'coils', 'coil', 'boxes', 'box', 'dozen', 'packets',
  'packet', 'meters', 'meter', 'metres', 'metre', 'gaz', 'maunds', 'maund', 'mann', 'days', 'day', 'din'];
const QTY = new RegExp('(\\d[\\d,]*(?:\\.\\d+)?)\\s*(' + QTY_UNITS.join('|') + ')\\b', 'i');
const SAME_UNIT = { tonnes: 'ton', tonne: 'ton', tons: 'ton', boriyan: 'bori', kgs: 'kg', trolly: 'trolley', litres: 'litre', liters: 'litre',
  liter: 'litre', ltrs: 'litre', ltr: 'litre', metres: 'meter', metre: 'meter', pieces: 'pc', piece: 'pc', pcs: 'pc', maunds: 'maund' };
/** 'Bags' -> 'bag', 'tonnes' -> 'ton' (windows/ask.py unit_name). */
export function unitName(u) {
  u = String(u ?? '').trim().toLowerCase();
  if (SAME_UNIT[u]) return SAME_UNIT[u];
  if (u.length > 3 && u.endsWith('s') && QTY_UNITS.includes(u.slice(0, -1))) return u.slice(0, -1);
  return u;
}
/** [qty, unit] from the quantity fields, else as written in the description; [null, ''] if unknown. */
export function quantity(qty, unit, description) {
  const u = String(unit ?? '').trim();
  let q = null, name = '';
  if (u || (!blank(qty) && Number(qty) !== 1)) {
    q = Number(qty || 1); name = unitName(u);
    if (!Number.isFinite(q)) return [null, ''];
  } else {
    const m = QTY.exec(String(description || ''));
    const v = m ? Number(m[1].replace(/,/g, '')) : 0;
    if (v) { q = v; name = unitName(m[2]); }
  }
  if (!name) { const m = QTY.exec(String(description || '')); name = m ? unitName(m[2]) : ''; }
  return [q, name];
}
function perUnit(amount, qty, unit, rate, basis) {
  const up = unitPrice(amount, qty, rate, basis);
  if (up == null && unit && qty && !blank(amount) && Number.isFinite(Number(amount))) return Number(amount) / Number(qty);   // "Steel 1 ton"
  return up;
}

const median = list => { const s = [...list].sort((x, y) => x - y), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
const r2 = v => Math.round(v * 100) / 100;

/** history: newest first, [{date, description, amount, qty, rate, rate_basis, unit, ledger}] (expenses only). */
// Prices are compared per unit when the quantity is known (fields or description), and only between entries
// of the same unit: a ton is not a kilogram (windows/assist.py typical).
export function typical(history, { description, amount = null, qty = null, rate = null, basis = null, unit = null, limit = 200 } = {}) {
  const key = itemKey(description), out = { key, samples: 0, flag: null };
  if (!key) return out;
  const [newQty, newUnit] = quantity(qty, unit, description);
  const unitHist = [], entryHist = [], recent = [];
  for (const h of history || []) {
    if (itemKey(h.description) !== key) continue;
    const [rowQty, rowUnit] = quantity(h.qty, h.unit, h.description);
    const up = newUnit && rowUnit && newUnit !== rowUnit ? null : perUnit(h.amount, rowQty, rowUnit, h.rate, h.rate_basis);
    if (up) unitHist.push(up);
    entryHist.push(Number(h.amount));
    if (recent.length < 3) recent.push({ date: h.date, description: h.description, amount: h.amount, unit_price: up ? r2(up) : null, unit: h.unit || rowUnit || '', ledger: h.ledger || '' });
    if (entryHist.length >= limit) break;
  }
  const newUp = perUnit(amount, newQty, newUnit, rate, basis);
  let base, value, kind, samples;
  if (newUp && unitHist.length >= MIN_SAMPLES) { base = median(unitHist); value = newUp; kind = 'unit'; samples = unitHist.length; }
  else if (!blank(amount) && entryHist.length >= MIN_SAMPLES && !newUp) { base = median(entryHist); value = Number(amount); kind = 'entry'; samples = entryHist.length; }
  else return { ...out, samples: entryHist.length, recent };
  const ratio = base ? value / base : null;
  const flag = ratio == null ? null : ratio >= HIGH ? 'high' : ratio <= LOW ? 'low' : null;
  return { ...out, samples, typical: r2(base), value: r2(value), basis: kind, ratio: ratio ? r2(ratio) : null, flag, recent };
}
