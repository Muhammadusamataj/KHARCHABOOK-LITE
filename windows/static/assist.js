/* Smart entry help (AI Phase A). No AI model, no download, nothing leaves this PC.
   1. Description understanding: "Cement 50 bags @1250" -> 50 bags x Rs 1,250 = Rs 62,500 (offered, never applied by itself).
   2. Unusual amount: compares with this book's own history for the same item (one inline note).
   3. Receipt photo: Windows' built-in OCR suggests amount / date / shop / bill number.
   Every message lives in ONE slot per field: a new message replaces the old one, so nothing is ever shown twice. */
(function (root) {
'use strict';

const UNITS = 'bags?|bori(?:yan)?|kgs?|tons?|tonnes?|cft|sft|sq\\.?\\s?ft|rft|ft|feet|pcs|pc|pieces?|nag|trolle?y|trolleys|trucks?|dumpers?|loads?|ltrs?|litres?|liters?|bundles?|rolls?|coils?|boxe?s?|dozen|packets?|packs?|meters?|metres?|gaz|maunds?|mann|nos?|units?|days?|din';
const NUM = '(\\d[\\d,]*(?:\\.\\d+)?)';
const num = s => { const v = parseFloat(String(s).replace(/,/g, '')); return Number.isFinite(v) && v > 0 ? v : null; };

/* Pure: understand quantity, unit and rate written inside a description. Returns null unless BOTH
   a quantity and a rate are clearly present (nothing is guessed). A rate quoted per hundred or per
   thousand ("18000 per 1000", "x 18000/1000") comes back with basis 1000. A number after "per" / "/"
   that carries a unit is not a basis ("250000 per 1000 kg", "15000/2 trolley") unless it is the usual
   "per 1000 nos" quote. Sizes ("2x2", "12x24",
   "2x2 ft", "20 ft x 4 inch") are not a quantity times a rate. */
const SIZE_UNIT = '(?:inch(?:es)?|mm|cm|ft|feet|foot|sut|soot|"|\'|″|′)';
const BASIS = '(?:\\s*(?:/|per)\\s*(\\d[\\d,]*|hundred|sau|thousand|hazaa?r)(?![\\d.])(?:\\s*(' + UNITS + ')\\b)?)?';
const unitKey = u => String(u || '').toLowerCase().replace(/\s+/g, '').replace(/e?s$/, '');
const readBasis = (b, bUnit, unit) => {
  if (!b) return 1;
  const w = b.toLowerCase(), v = w === 'hundred' || w === 'sau' ? 100 : /^(thousand|hazaa?r)$/.test(w) ? 1000 : num(b);
  // A number with its own unit is a basis only for the usual "per 100 / per 1000 <same unit>" quote
  // ("18000 per 1000 nos"); "250000 per 1000 kg" on a ton quantity or "15000/2 trolley" is not.
  if (bUnit && (unitKey(bUnit) !== unitKey(unit) || ![100, 1000].includes(v))) return 1;
  return v;
};
function parseDescription(text) {
  const s = String(text || '');
  if (!s.trim()) return null;
  let qty = null, unit = '', rate = null, rawBasis = null, m, qtyAt = -1;
  // The first "number unit" that is not part of a size: "2x2 ft 100 sft" -> 100 sft, "20 ft x 4 inch" -> none.
  const qtyUnit = new RegExp(NUM + '\\s*(' + UNITS + ')\\b', 'gi');
  for (m of s.matchAll(qtyUnit)) {
    const footage = /^(?:ft|feet|foot)$/i.test(m[2]);
    if (footage && (/\d\s*[x×*]\s*$/.test(s.slice(0, m.index)) || /^\s*[x×*]\s*\d/.test(s.slice(m.index + m[0].length)))) continue;
    qty = num(m[1]); unit = m[2]; qtyAt = m.index; break;
  }
  // Rate: "@1250", "@ Rs 1,250", "rate 1250", "1250/bag", "1250 per bag", "x 1250" / "× 1250" after a quantity.
  // A basis may follow the rate: "@ 18000 per 1000", "rate 1800 / 100", "@ 18000 per thousand", "x 18000/1000".
  const rateAt = new RegExp('@\\s*(?:rs\\.?\\s*)?' + NUM + BASIS, 'i');
  const rateWord = new RegExp('\\b(?:rate|per\\s*unit)\\s*[:=]?\\s*(?:rs\\.?\\s*)?' + NUM + BASIS, 'i');
  const ratePer = new RegExp(NUM + '\\s*(?:/|per\\s+)\\s*(' + UNITS + ')\\b', 'i');
  const times = new RegExp(NUM + '\\s*(' + UNITS + ')?(\\s*)[x×*](\\s*)(?:rs\\.?\\s*)?' + NUM + BASIS + '(\\s*' + SIZE_UNIT + '(?![a-z])|\\s*[x×*]\\s*\\d)?', 'gi');
  if ((m = rateAt.exec(s)) || (m = rateWord.exec(s))) { rate = num(m[1]); rawBasis = [m[2], m[3]]; }
  else if ((m = ratePer.exec(s))) { rate = num(m[1]); if (!unit) unit = m[2]; }
  for (m of s.matchAll(times)) {
    // Measurements are not quantity x rate: "2x2" / "12x24" (no spaces, small numbers), "20 ft x 4 inch",
    // "2x2x4", and a size written before the real quantity ("Tiles 12x24 10 boxes").
    const compact = !m[2] && !m[3] && !m[4] && !m[6] && num(m[1]) <= 100 && num(m[5]) <= 100;
    if (compact || m[8] || (qtyAt >= 0 && m.index !== qtyAt)) continue;
    if (qty == null) { qty = num(m[1]); unit = unit || m[2] || ''; }
    if (rate == null) { rate = num(m[5]); rawBasis = [m[6], m[7]]; }
    break;
  }
  if (ratePer.test(s) && qty != null && rate === qty) return null;   // "1250/bag" alone is a rate, not a quantity
  const basis = rawBasis ? readBasis(rawBasis[0], rawBasis[1], unit) : 1;
  if (qty == null || rate == null || !(basis > 0)) return null;
  const amount = Math.round(qty * rate / basis);
  if (!(amount > 0) || amount > 1e12) return null;
  return basis === 1 ? {qty, unit: unit.trim(), rate, amount} : {qty, unit: unit.trim(), rate, basis, amount};
}

const api = {parseDescription};
if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }   // Node unit tests
const K = root.KB = root.KB || {};
K.assist = api;

const on = key => { const a = (K.prefs && K.prefs.assist) || {}; return a[key] !== false; };
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const fmt = n => K.money ? K.money(n) : 'Rs ' + Math.round(n).toLocaleString('en-PK');
const qfmt = (q, u) => (Number.isInteger(q) ? q.toLocaleString('en-PK') : String(+q.toFixed(3))) + (u ? ' ' + u : '');
const day = iso => K.fdate ? K.fdate(iso) : iso;

/* One slot = one message. set() replaces, clear() hides. */
function slot(host, name, after) {
  // after: place the line right below that element instead of inside host (for blocks that redraw themselves)
  if (!host) return {set() {}, clear() {}, el: null};
  let el = host.querySelector(':scope > .kb-assist[data-slot="' + name + '"]');
  if (!el) {
    el = document.createElement('div'); el.className = 'kb-assist'; el.dataset.slot = name; el.setAttribute('role', 'status'); el.setAttribute('aria-live', 'polite'); el.hidden = true;
    if (after) { el.classList.add('c6'); after.insertAdjacentElement('afterend', el); } else host.appendChild(el);
  }
  return {
    el,
    set(html, kind) { el.className = 'kb-assist' + (after ? ' c6' : '') + (kind ? ' ' + kind : ''); el.innerHTML = html; el.hidden = false; },
    clear() { el.hidden = true; el.innerHTML = ''; el.className = 'kb-assist' + (after ? ' c6' : ''); }
  };
}

/* Wire the expense form. ctx: {sheet, F, lid(), isPlot(), editId} */
api.mount = function (ctx) {
  const F = ctx.F;
  const descHost = F('exDesc') && F('exDesc').closest('.field');
  const amtRowEnd = F('exDateF') || (F('exAmt') && F('exAmt').closest('.field'));   // full-width line under amount / category / date
  const parseSlot = slot(descHost, 'parse'), amountSlot = amtRowEnd ? slot(amtRowEnd.parentElement, 'amount', amtRowEnd) : slot(null, 'amount'), receiptSlot = F('exAtt') ? slot(F('exAtt').parentElement, 'receipt', F('exAtt')) : slot(null, 'receipt');
  const fire = id => F(id).dispatchEvent(new Event('input', {bubbles: true}));
  let parseTimer = 0, amountTimer = 0, amountSeq = 0, receiptSeq = 0;
  const readFiles = new Map();       // same picked file is read once: no repeated work, no repeated message

  function refreshParse() {
    if (!on('parse')) return parseSlot.clear();
    const r = parseDescription(F('exDesc').value);
    const plot = ctx.isPlot(), basis = (F('exBasis') && F('exBasis').value || '').trim();
    const per = (r && r.basis) || 1;                        // "18000 per 1000": the rate basis the description states
    if (!r || (plot && basis && basis !== '1' && Number(basis.replace(/,/g, '')) !== per)) return parseSlot.clear();
    const amt = K.parseAmount ? K.parseAmount(F('exAmt').value) : Number(F('exAmt').value);
    const qtyNow = K.parseQty ? K.parseQty(F('exQty').value) : {qty: null};
    const rateNow = K.parseRate ? K.parseRate(F('exRate').value) : null;
    const filled = amt === r.amount && (!plot || (qtyNow.qty === r.qty && rateNow === r.rate && Number((basis || '1').replace(/,/g, '')) === per));
    if (filled) return parseSlot.clear();
    const what = `${esc(qfmt(r.qty, r.unit))} × ${esc(fmt(r.rate))}${per !== 1 ? ' per ' + esc(per.toLocaleString('en-PK')) : ''} = <b>${esc(fmt(r.amount))}</b>`;
    const differs = amt != null && !Number.isNaN(amt) && amt !== r.amount;
    parseSlot.set(`<span>${differs ? 'Description works out to ' + what + ' (amount says ' + esc(fmt(amt)) + ').' : 'Understood: ' + what}</span>
      <button type="button" class="btn sm" data-assist-fill>${plot ? 'Fill qty, rate &amp; amount' : 'Fill amount'}</button>`, differs ? 'warn' : '');
    parseSlot.el.querySelector('[data-assist-fill]').onclick = () => {
      if (plot) { F('exQty').value = qfmt(r.qty, r.unit).replace(/,/g, ''); fire('exQty'); F('exRate').value = String(r.rate); fire('exRate');
        if (per !== 1 && F('exBasis')) { F('exBasis').value = String(per); fire('exBasis'); } }
      F('exAmt').value = String(r.amount); fire('exAmt');
      parseSlot.clear(); scheduleAmount();
    };
  }

  async function refreshAmount() {
    if (!on('amount')) return amountSlot.clear();
    const desc = F('exDesc').value.trim();
    const amt = K.parseAmount ? K.parseAmount(F('exAmt').value) : Number(F('exAmt').value);
    if (!desc || amt == null || Number.isNaN(amt) || amt <= 0) return amountSlot.clear();
    const plot = ctx.isPlot();
    const qs = new URLSearchParams({description: desc, amount: String(amt)});
    if (plot) {
      const pq = K.parseQty ? K.parseQty(F('exQty').value) : {qty: null, unit: ''}; const q = pq.qty; const rt = K.parseRate ? K.parseRate(F('exRate').value) : null;
      if (q) qs.set('qty', String(q)); if (q && pq.unit) qs.set('unit', pq.unit); if (rt) qs.set('rate', String(rt)); if (F('exBasis').value.trim()) qs.set('basis', F('exBasis').value.trim());
    }
    if (ctx.editId) qs.set('exclude', ctx.editId);
    const my = ++amountSeq;
    let r; try { r = await K.api('assist/typical?' + qs.toString()); } catch (e) { return; }
    if (my !== amountSeq) return;                         // a newer check replaced this one
    if (!r || !r.flag) return amountSlot.clear();
    const last = (r.recent || [])[0];
    const unitWord = u => { u = String(u || '').trim(); return u.length > 3 && /s$/i.test(u) ? u.slice(0, -1) : (u || 'unit'); };
    const per = r.basis === 'unit' ? ' per ' + esc(unitWord(last && last.unit)) : ' per entry';
    amountSlot.set(`<span><b>Unusual amount.</b> Past “${esc(r.key)}” entries are about ${esc(fmt(r.typical))}${per} (${r.samples} entries); this one is ${esc(fmt(r.value))}${per}${r.flag === 'high' ? ' — an extra zero?' : ' — a missing zero?'}${last ? ` <span class="faint">Last: ${esc(day(last.date))}, ${esc(fmt(last.unit_price || last.amount))}${last.unit_price ? per : ''} in ${esc(last.ledger)}.</span>` : ''}</span>`, 'warn');
  }
  function scheduleAmount() { clearTimeout(amountTimer); amountTimer = setTimeout(refreshAmount, 450); }
  function scheduleParse() { clearTimeout(parseTimer); parseTimer = setTimeout(refreshParse, 250); }

  async function readReceipt(files) {
    if (!on('receipt') || K.info.remote) return;
    const f = (files || []).find(x => /^image\/(jpeg|png|webp|bmp)$/.test(x.type) || /\.(jpe?g|png|webp|bmp)$/i.test(x.name));
    if (!f) return;
    const key = [f.name, f.size, f.lastModified].join('|');
    const my = ++receiptSeq;
    if (readFiles.has(key)) { showReceipt(readFiles.get(key)); return; }
    receiptSlot.set('<span class="kb-assist-spin" aria-hidden="true"></span><span>Reading the receipt…</span>');
    let r;
    try {
      const res = await fetch('/api/receipts/read', {method: 'POST', headers: {'X-KB': '1', 'X-Filename': encodeURIComponent(f.name), 'Content-Type': 'application/octet-stream'}, body: f});
      r = await res.json(); if (!res.ok) r = {ok: false, reason: 'error', message: r.error};
    } catch (e) { r = {ok: false, reason: 'error'}; }
    if (my !== receiptSeq) return;
    readFiles.set(key, r);
    showReceipt(r);
  }
  function showReceipt(r) {
    if (!r || !r.ok) {
      const msg = r && r.reason === 'no_ocr' ? 'Receipt reading needs Windows text recognition (English), which is not available on this computer.'
        : r && r.message ? r.message : 'This photo could not be read. The receipt will still be attached.';
      receiptSlot.set(`<span>${esc(msg)}</span><button type="button" class="icon-btn sm" data-assist-x aria-label="Dismiss">×</button>`);
      receiptSlot.el.querySelector('[data-assist-x]').onclick = () => receiptSlot.clear();
      return;
    }
    const s = r.suggestions || {};
    const bits = [];
    if (s.amount) bits.push(`<b>${esc(fmt(s.amount))}</b>${s.amount_sure ? '' : ' <span class="faint">(check)</span>'}`);
    if (s.date) bits.push(esc(day(s.date)));
    if (s.shop) bits.push(esc(s.shop));
    if (s.bill_no) bits.push('Bill ' + esc(s.bill_no));
    if (!bits.length) {
      receiptSlot.set('<span>No total, date or shop name could be read from this photo. The receipt will still be attached.</span><button type="button" class="icon-btn sm" data-assist-x aria-label="Dismiss">×</button>');
      receiptSlot.el.querySelector('[data-assist-x]').onclick = () => receiptSlot.clear();
      return;
    }
    const amtNow = K.parseAmount ? K.parseAmount(F('exAmt').value) : null;
    const clash = s.amount && amtNow != null && !Number.isNaN(amtNow) && amtNow !== s.amount;
    receiptSlot.set(`<span>From the receipt: ${bits.join(' · ')}${clash ? ` <span class="faint">(form has ${esc(fmt(amtNow))})</span>` : ''}</span>
      <button type="button" class="btn sm primary" data-assist-use>Use these</button><button type="button" class="icon-btn sm" data-assist-x aria-label="Dismiss">×</button>`, clash ? 'warn' : '');
    receiptSlot.el.querySelector('[data-assist-x]').onclick = () => receiptSlot.clear();
    receiptSlot.el.querySelector('[data-assist-use]').onclick = () => {
      if (s.amount) { F('exAmt').value = String(s.amount); fire('exAmt'); }
      if (s.date && F('exDate')) { F('exDate').value = s.date; F('exDate').dispatchEvent(new Event('change', {bubbles: true})); }
      if (s.shop && F('supplier_name') && !F('supplier_name').value.trim()) { const d = F('exSupplierDetails'); if (d) d.open = true; F('supplier_name').value = s.shop; fire('supplier_name'); }
      if (s.bill_no && F('exNote')) {
        const line = 'Bill no ' + s.bill_no;
        if (!F('exNote').value.includes(line)) { F('exNote').value = (F('exNote').value.trim() ? F('exNote').value.trim() + '\n' : '') + line; fire('exNote'); }
      }
      receiptSlot.set('<span>Receipt details filled in — please check them before saving.</span>', 'ok');
      scheduleParse(); scheduleAmount();
    };
  }

  ['exDesc'].forEach(id => F(id) && F(id).addEventListener('input', () => { scheduleParse(); scheduleAmount(); }));
  ['exAmt', 'exQty', 'exRate', 'exBasis'].forEach(id => F(id) && F(id).addEventListener('input', () => { scheduleParse(); scheduleAmount(); }));
  if (F('exLedger')) F('exLedger').addEventListener('change', () => { scheduleParse(); scheduleAmount(); });
  scheduleParse(); scheduleAmount();
  return {
    readReceipt,
    reset() { clearTimeout(parseTimer); clearTimeout(amountTimer); amountSeq++; receiptSeq++; readFiles.clear(); parseSlot.clear(); amountSlot.clear(); receiptSlot.clear(); }
  };
};
})(typeof window !== 'undefined' ? window : globalThis);
