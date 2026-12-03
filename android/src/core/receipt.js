// Receipt photo -> suggestions (Android 1.0.15). The text comes from Google ML Kit text recognition running on the
// phone (no internet, nothing leaves the phone); these rules turn it into amount / date / shop / bill number.
// They are a line-for-line port of windows/receipt_reader.py (rows_from_words + extract), so the phone and the
// computer suggest the same things. test/receipt.mjs checks parity with the Python rules on the same text.
// Suggestions only: the owner must tap "Use these", and every value is optional (no total is better than a wrong one).

/** Group recognised words into visual rows (same line on the paper), left to right. words: [{t,x,y,w,h}] */
export function rowsFromWords(words) {
  const items = (words || []).filter(w => String(w.t || '').trim());
  items.sort((a, b) => (a.y + a.h / 2) - (b.y + b.h / 2) || a.x - b.x);
  const rows = [];
  for (const w of items) {
    const cy = w.y + w.h / 2;
    const row = rows.find(r => Math.abs(r.cy - cy) <= Math.max(r.h, w.h) * 0.55);
    if (row) { row.words.push(w); row.cy = (row.cy * (row.words.length - 1) + cy) / row.words.length; row.h = Math.max(row.h, w.h); }
    else rows.push({ cy, h: w.h, words: [w] });
  }
  rows.sort((a, b) => a.cy - b.cy);
  return rows.map(r => [...r.words].sort((a, b) => a.x - b.x).map(x => x.t).join(' '));
}

// Numbers split only by a space ("Total 3 750") are separate figures: often a quantity next to the amount.
const MONEY = /(?<![\d/.:-])(\d{1,3}(?:,\s?\d{3})+|\d+)(?:\.(\d{1,2}))?(?![\d/:])(?![,.]\s?(?!\d))/g;
const JOINED = /(?<![\d/.:,-])(\d{1,3}(?:\s\d{3})+)(?:\.(\d{1,2}))?(?![\d/:])(?![,.]\s?(?!\d))/g;
const TOTAL_STRONG = /\b(grand\s*total|net\s*(?:total|amount|payable)|total\s*(?:amount|payable|bill)|amount\s*(?:due|payable)|balance\s*due|bill\s*amount|payable)\b/i;
const TOTAL_WEAK = /\btotal\b/i;
const NOT_TOTAL = /\b(sub\s*-?\s*total|total\s*(?:qty|quantity|items?)|discount|tax|gst|change|cash\s*tendered|paid|received)\b/i;
// Phone numbers (mobile and landline "042 35761234") and tax numbers (NTN / STRN) are never amounts.
const PHONE = /(\+?92|0)3\d{2}[-\s]?\d{7}|\bph(?:one)?\b|\btel\b|\bmob(?:ile)?\b|\bcell\b|\bwhats\s*app\b|\bntn\b|\bstrn\b|(?<![\d,.])(?:\+92[\s-]?|\(?0)\d{2,4}\)?[\s-]?\d{3,4}[\s-]?\d{4}(?!\d)/i;
// "Total Bill 12500" is a total, not bill number 12500.
const BILL = /(?<!total\s)\b(?:bill|invoice|inv|receipt|memo|slip|challan)\s*(?:no\.?|number|num|#)?\s*[:#.\-]?\s*([A-Z0-9][A-Z0-9\-/]{0,19})/i;
const MONTHS = Object.fromEntries(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'].map((m, i) => [m, i + 1]));
const DATE_NUM = /(?<!\d)(\d{1,4})[/.\-](\d{1,2})[/.\-](\d{2,4})(?!\d)/g;
const DATE_TXT = /(?<!\d)(\d{1,2})(?:st|nd|rd|th)?[\s\-.,]*([A-Za-z]{3,9})[\s\-.,]*(\d{2,4})(?!\d)/g;
const DATE_TXT2 = /\b([A-Za-z]{3,9})[\s\-.]*(\d{1,2})(?:st|nd|rd|th)?,?[\s\-.]*(\d{2,4})(?!\d)/g;
const SHOP_SKIP = /\b(bill|invoice|receipt|memo|date|time|ntn|strn|gst|address|cash|customer|order|table|counter|cashier|tel|ph|mob|phone|www|http|email|thank)\b|@/i;

function moneyValues(text, pattern = MONEY) {
  if (PHONE.test(text)) return [];
  const out = [];
  for (const m of text.matchAll(pattern)) {
    const whole = m[1].replace(/[,\s]/g, '');
    if (whole.length > 9) continue;
    const v = parseFloat(whole + (m[2] ? '.' + m[2] : ''));
    if (Number.isFinite(v) && v > 0) out.push(v);
  }
  return out;
}
// OCR reads the letter O as zero inside words ("T0TAL"): fix that for keyword matching only.
const label = row => row.replace(/(?<=[A-Za-z])0|0(?=[A-Za-z])/g, 'o');
// Python's round(): halves go to the even neighbour.
const pyRound = v => { const f = Math.floor(v), d = v - f; return d > 0.5 ? f + 1 : d < 0.5 ? f : (f % 2 === 0 ? f : f + 1); };

function amount(rows) {
  let largest = 0;
  const hasDate = new RegExp(DATE_NUM.source);   // stateless copy: a global regex keeps its position between calls
  // Bill / invoice numbers and dates are not amounts: they must not make the real total look like a misread.
  for (const r of rows) { if (hasDate.test(r) || BILL.test(label(r))) continue; for (const v of moneyValues(r)) largest = Math.max(largest, v); }
  const spaced = rows.filter(r => moneyValues(r, JOINED).length).length >= 2;
  for (const pattern of [TOTAL_STRONG, TOTAL_WEAK]) {
    let best = null, sure = pattern === TOTAL_STRONG;
    rows.forEach((row, i) => {
      const l = label(row);
      if (!pattern.test(l) || (pattern === TOTAL_WEAK && NOT_TOTAL.test(l))) return;
      let src = row, vals = moneyValues(row);
      if (!vals.length && i + 1 < rows.length) { src = rows[i + 1]; vals = moneyValues(src); }   // label on one line, figure on the next
      if (vals.length) {
        best = Math.max(...vals); sure = pattern === TOTAL_STRONG;                 // the last strong total wins
        const joined = moneyValues(src, JOINED);
        // "3 750": a quantity and an amount, or "3,750" with the comma lost. Never sure; one figure when other
        // rows also write figures that way, or when the split reading is a misread and the joined one fits.
        if (joined.length) { sure = false; if (spaced || (best < largest * 0.5 && largest * 0.5 <= Math.max(...joined))) best = Math.max(...joined); }
      }
    });
    if (best && best >= largest * 0.5) return { value: pyRound(best), sure };   // far below the rest = a misread
  }
  return null;
}

const dayNumber = (y, m, d) => Date.UTC(y, m - 1, d) / 86400000;
function validDate(y, m, d, today) {
  if (y < 100) y += 2000;
  if (y < 1 || y > 9999 || m < 1 || m > 12 || d < 1) return null;
  const t = new Date(Date.UTC(y, m - 1, d));
  if (t.getUTCFullYear() !== y || t.getUTCMonth() !== m - 1 || t.getUTCDate() !== d) return null;   // 31/02 is not a date
  const [ty, tm, td] = today.split('-').map(Number), n = dayNumber(y, m, d), now = dayNumber(ty, tm, td);
  if (n > now + 1 || n < now - 3 * 366) return null;
  return `${String(y).padStart(4, '0')}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
}
function date(rows, today) {
  const text = rows.join('\n');
  for (const m of text.matchAll(DATE_NUM)) {
    const [a, b, c] = [m[1], m[2], m[3]].map(Number);
    const day = m[1].length === 4 ? validDate(a, b, c, today) : validDate(c, b, a, today);   // Pakistan writes day/month/year
    if (day) return day;
  }
  for (const [rx, order] of [[DATE_TXT, 'dmy'], [DATE_TXT2, 'mdy']]) {
    for (const m of text.matchAll(rx)) {
      const [dd, mon, yy] = order === 'dmy' ? [m[1], m[2], m[3]] : [m[2], m[1], m[3]];
      const mm = MONTHS[mon.slice(0, 3).toLowerCase()];
      if (!mm) continue;
      const day = validDate(Number(yy), mm, Number(dd), today);
      if (day) return day;
    }
  }
  return null;
}
const strip = (s, chars) => { let a = 0, b = s.length; while (a < b && chars.includes(s[a])) a++; while (b > a && chars.includes(s[b - 1])) b--; return s.slice(a, b); };
function shop(rows) {
  for (const row of rows.slice(0, 5)) {
    const letters = (row.match(/\p{L}/gu) || []).length;
    if (letters < 3 || SHOP_SKIP.test(label(row)) || PHONE.test(row)) continue;
    if (moneyValues(row).length && letters < row.length / 2) continue;
    return [...strip(row.replace(/\s+/g, ' '), ' -:|')].slice(0, 150).join('');
  }
  return null;
}
function billNo(rows) {
  for (const row of rows) {
    const m = BILL.exec(label(row));
    if (m && /\d/.test(m[1])) return strip(m[1], '-/');
  }
  return null;
}
const isoToday = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

/** Suggestions from recognised rows. Every value is optional; nothing is guessed when unsure. today: 'YYYY-MM-DD'. */
export function extract(rows, today = isoToday()) {
  rows = (rows || []).map(r => String(r ?? '').trim()).filter(Boolean);
  const a = amount(rows);
  return { amount: a ? a.value : null, amount_sure: !!(a && a.sure), date: date(rows, today), shop: shop(rows), bill_no: billNo(rows) };
}
