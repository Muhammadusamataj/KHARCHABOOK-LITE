/* 2.9.2: English / Roman Urdu for the whole app.
   The screens are written in English. In Roman Urdu mode every piece of screen text is looked up in
   i18n_ur.json as it appears (a MutationObserver), so no screen can be missed by forgetting a call.
   - Exact text first, then the same text with its numbers, amounts, dates and quoted names taken out
     ("2 entries in 3 registers" -> "{0} entries in {1} registers"), then sentence by sentence.
   - Your own data is never translated: anything inside translate="no", form fields' typed values,
     and text that is not in the dictionary stays exactly as it is.
   - KBLang.missing() lists screen text with no Roman Urdu yet; the tests fail on any. */
'use strict';
(function(){
const html = document.documentElement;
const lang = html.dataset.lang === 'ur' ? 'ur' : 'en';
let D = {};
if (lang === 'ur') {
  try { const x = new XMLHttpRequest(); x.open('GET', '/static/i18n_ur.json', false); x.send(); if (x.status === 200) D = JSON.parse(x.responseText); }
  catch (e) { /* no dictionary: the screens stay in English rather than half-translated */ }
}
const missing = new Set();
const DONE = new Set(Object.values(D));   // text already in Roman Urdu (a later change to the same element)
const WEEKDAY = {Monday: 'Peer', Tuesday: 'Mangal', Wednesday: 'Budh', Thursday: 'Jumeraat', Friday: 'Jumma', Saturday: 'Hafta', Sunday: 'Itwaar'};
// pieces that are values, not words: kept as they are and put back into the Roman Urdu sentence
const VALUE = new RegExp([
  '[“"][^”"]{1,80}[”"]',                                   // quoted names: “Plot 12”
  '(?:-?Rs\\.?\\s?|PKR\\s?)-?\\d[\\d,]*(?:\\.\\d+)?',          // money
  '\\d{4}-\\d{2}-\\d{2}(?:[ T]\\d{2}:\\d{2}(?::\\d{2})?)?',    // ISO dates
  '\\d{1,2}/\\d{1,2}/\\d{2,4}',                               // 11/12/2026
  '\\d{1,2}:\\d{2}(?:\\s?[AaPp][Mm])?',                       // times
  '\\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*(?: \\d{4})?',
  '(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \\d{4}',
  '\\d+(?:[.,]\\d+)*%?',                                      // counts, percentages
].join('|'), 'g');

const VALUE_ONLY = new RegExp('^(?:' + VALUE.source + '|\\s)+$');
const templ = core => { let i = 0; return core.replace(VALUE, () => `{${i++}}`); };
function lookup(core){
  if (Object.prototype.hasOwnProperty.call(D, core)) return D[core];
  const vals = [];
  const key = core.replace(VALUE, v => { vals.push(v); return `{${vals.length - 1}}`; })
                  .replace(/\b(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b/g, w => { vals.push(WEEKDAY[w]); return `{${vals.length - 1}}`; });
  // a quoted word that is itself screen text (a field name such as “amount”) is translated too; a quoted name is not
  const inner = v => { const m = /^([“"])(.*)([”"])$/.exec(v); return m && Object.prototype.hasOwnProperty.call(D, m[2]) ? m[1] + D[m[2]] + m[3] : v; };
  if (vals.length && Object.prototype.hasOwnProperty.call(D, key)) return D[key].replace(/\{(\d+)\}/g, (_, i) => vals[+i] === undefined ? '' : inner(vals[+i]));
  return null;
}
/** One piece of text: exact or with values out, then "Label:" marks, then sentence by sentence. */
function piece(core){
  let out = lookup(core);
  if (out === null) {
    // "Label:" / "Import…" / "Open ›": the words without the mark, then the mark back
    const m = core.match(/^(.*?[A-Za-z].*?)\s*([:…›»]|\.\.\.|\s\*)$/);
    if (m) { const t = lookup(m[1]); if (t !== null) out = t + m[2]; }
  }
  if (out === null) {
    // several sentences in one piece of text: each must be known; a part that is only quoted names is kept
    const parts = core.split(/(?<=[.!?:])\s+/);
    if (parts.length > 1) { const t = parts.map(p => /^([“"][^”"]*[”"][,.\s]*)+$/.test(p) ? p : lookup(p)); if (t.every(x => x !== null)) out = t.join(' '); }
  }
  return out;
}
function tr(s){
  if (lang !== 'ur' || !s || !/[A-Za-z]/.test(s)) return s;
  const lead = s.match(/^\s*/)[0], trail = s.match(/\s*$/)[0], core = s.trim().replace(/\s+/g, ' ');
  if (!core || !/[A-Za-z]{2}/.test(core) || DONE.has(core) || /^[A-Za-z]:\\/.test(core)) return s;   // done, or a folder path
  let out = piece(core);
  if (out === null && core.includes(' · ')) {
    // "1 Nov 2026 · 12 · Material": each part on its own; a part that is not screen text (a name) stays
    const parts = core.split(' · ');
    const t = parts.map(p => /[A-Za-z]{2}/.test(p) && !VALUE_ONLY.test(p) ? piece(p) : p);
    if (t.some((x, i) => x !== null && /[A-Za-z]{2}/.test(parts[i]))) { t.forEach((x, i) => { if (x === null) missing.add(parts[i]); }); out = t.map((x, i) => x === null ? parts[i] : x).join(' · '); }
  }
  if (out === null) { const bare = core.replace(/\s*([:…›»]|\.\.\.)$/, ''); if (!DONE.has(templ(core)) && !DONE.has(bare) && !DONE.has(templ(bare))) missing.add(core); return s; }   // a Roman Urdu sentence with new numbers is done too
  return lead + out + trail;
}
const ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
const skip = el => !el || el.closest('[translate="no"], script, style, textarea, code, pre, .kb-data');
function walk(root){
  if (root.nodeType === 3) { if (!skip(root.parentElement)) { const t = tr(root.nodeValue); if (t !== root.nodeValue) root.nodeValue = t; } return; }
  if (root.nodeType !== 1 || skip(root)) return;
  for (const a of ATTRS) if (root.hasAttribute(a)) { const v = root.getAttribute(a), t = tr(v); if (t !== v) root.setAttribute(a, t); }
  if (root.tagName === 'INPUT' && /^(button|submit|reset)$/.test(root.type)) { const t = tr(root.value); if (t !== root.value) root.value = t; }
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {acceptNode: n => n.nodeType === 1 && skip(n) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT});
  let n = w.nextNode();
  while (n) {
    if (n.nodeType === 3) { const t = tr(n.nodeValue); if (t !== n.nodeValue) n.nodeValue = t; }
    else {
      for (const a of ATTRS) if (n.hasAttribute(a)) { const v = n.getAttribute(a), t = tr(v); if (t !== v) n.setAttribute(a, t); }
      if (n.tagName === 'INPUT' && /^(button|submit|reset)$/.test(n.type)) { const t = tr(n.value); if (t !== n.value) n.value = t; }
    }
    n = w.nextNode();
  }
}
if (lang === 'ur') {
  html.lang = 'ur-Latn';
  const obs = new MutationObserver(list => {
    obs.disconnect();
    for (const m of list) {
      if (m.type === 'childList') m.addedNodes.forEach(walk);
      else if (m.type === 'characterData') walk(m.target);
      else if (m.type === 'attributes') walk(m.target);
    }
    obs.observe(html, OPTS);
  });
  const OPTS = {childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS};
  const start = () => { walk(document.body); obs.observe(html, OPTS); document.title = tr(document.title); };
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
  // native dialogs (confirm/alert/prompt) show text that never reaches the page
  for (const f of ['alert', 'confirm', 'prompt']) { const orig = window[f].bind(window); window[f] = (msg, ...rest) => orig(tr(String(msg ?? '')), ...rest); }
}
window.KBLang = {lang, t: tr, missing: () => [...missing].sort(), clearMissing: () => missing.clear()};
})();
