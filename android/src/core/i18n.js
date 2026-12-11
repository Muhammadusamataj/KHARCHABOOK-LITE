// 2.9.2: English / Roman Urdu for the phone, the same rules as the computer (windows/static/i18n.js).
// Screens are written in English; in Roman Urdu mode every piece of screen text is looked up as it appears
// (a MutationObserver), so no screen can be missed. Values (numbers, amounts, dates, quoted names) stay as
// they are and go back into the Roman Urdu sentence; the owner's own data (not in the dictionary, or inside
// translate="no") is never changed. missing() lists text with no Roman Urdu yet: the tests fail on any.

const VALUE = new RegExp([
  '[“"][^”"]{1,80}[”"]', '(?:-?Rs\\.?\\s?|PKR\\s?)-?\\d[\\d,]*(?:\\.\\d+)?', '\\d{4}-\\d{2}-\\d{2}(?:[ T]\\d{2}:\\d{2}(?::\\d{2})?)?',
  '\\d{1,2}/\\d{1,2}/\\d{2,4}', '\\d{1,2}:\\d{2}(?:\\s?[AaPp][Mm])?', '\\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*(?: \\d{4})?',
  '(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \\d{4}', '\\d+(?:[.,]\\d+)*%?',
].join('|'), 'g');
const VALUE_ONLY = new RegExp('^(?:' + VALUE.source + '|\\s)+$');
const WEEKDAY = { Monday: 'Peer', Tuesday: 'Mangal', Wednesday: 'Budh', Thursday: 'Jumeraat', Friday: 'Jumma', Saturday: 'Hafta', Sunday: 'Itwaar' };
const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

let D = {}, DONE = new Set(), lang = 'en';
const missingSet = new Set();
const templ = core => { let i = 0; return core.replace(VALUE, () => `{${i++}}`); };

function lookup(core) {
  if (has(D, core)) return D[core];
  const vals = [];
  const key = core.replace(VALUE, v => { vals.push(v); return `{${vals.length - 1}}`; })
    .replace(/\b(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b/g, w => { vals.push(WEEKDAY[w]); return `{${vals.length - 1}}`; });
  const inner = v => { const m = /^([“"])(.*)([”"])$/.exec(v); return m && has(D, m[2]) ? m[1] + D[m[2]] + m[3] : v; };
  if (vals.length && has(D, key)) return D[key].replace(/\{(\d+)\}/g, (_, i) => vals[+i] === undefined ? '' : inner(vals[+i]));
  return null;
}
function piece(core) {
  let out = lookup(core);
  if (out === null && /[A-Z]{2}/.test(core) && core === core.toUpperCase()) {
    for (const f of [core[0] + core.slice(1).toLowerCase(), core.toLowerCase()]) { const t = lookup(f); if (t !== null) { out = t.toUpperCase(); break; } }
  }
  if (out === null) {
    const m = core.match(/^(.*?[A-Za-z].*?)\s*([:…›»]|\.\.\.|\s\*)$/);
    if (m) { const t = lookup(m[1]); if (t !== null) out = t + m[2]; }
  }
  if (out === null) {
    const parts = core.split(/(?<=[.!?:])\s+/);
    if (parts.length > 1) { const t = parts.map(p => /^([“"][^”"]*[”"][,.\s]*)+$/.test(p) ? p : lookup(p)); if (t.every(x => x !== null)) out = t.join(' '); }
  }
  return out;
}
/** Roman Urdu for one piece of English screen text; unknown text comes back unchanged. */
export function t(s) {
  if (lang !== 'ur' || !s || !/[A-Za-z]/.test(s)) return s;
  const lead = s.match(/^\s*/)[0], trail = s.match(/\s*$/)[0], core = s.trim().replace(/\s+/g, ' ');
  if (!core || !/[A-Za-z]{2}/.test(core) || DONE.has(core)) return s;
  let out = piece(core);
  if (out === null && core.includes(' · ')) {
    const parts = core.split(' · ');
    const tt = parts.map(p => /[A-Za-z]{2}/.test(p) && !VALUE_ONLY.test(p) ? piece(p) : p);
    if (tt.some((x, i) => x !== null && /[A-Za-z]{2}/.test(parts[i]))) { tt.forEach((x, i) => { if (x === null) missingSet.add(parts[i]); }); out = tt.map((x, i) => x === null ? parts[i] : x).join(' · '); }
  }
  if (out === null) {
    const bare = core.replace(/\s*([:…›»]|\.\.\.)$/, '');
    if (!DONE.has(templ(core)) && !DONE.has(bare) && !DONE.has(templ(bare))) missingSet.add(core);
    return s;
  }
  return lead + out + trail;
}
const ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
const skip = el => !el || el.closest('[translate="no"], script, style, textarea, code, pre');
function fix(n) {
  if (n.nodeType === 3) { const v = t(n.nodeValue); if (v !== n.nodeValue) n.nodeValue = v; return; }
  for (const a of ATTRS) if (n.hasAttribute(a)) { const v = n.getAttribute(a), w = t(v); if (w !== v) n.setAttribute(a, w); }
  if (n.tagName === 'INPUT' && /^(button|submit|reset)$/.test(n.type)) { const w = t(n.value); if (w !== n.value) n.value = w; }
}
function walk(root) {
  if (root.nodeType === 3) { if (!skip(root.parentElement)) fix(root); return; }
  if (root.nodeType !== 1 || skip(root)) return;
  fix(root);
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, { acceptNode: n => n.nodeType === 1 && skip(n) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  for (let n = w.nextNode(); n; n = w.nextNode()) fix(n);
}
/** Turn the language on for this window. dict: the Roman Urdu dictionary (bundled). */
export function startLanguage(which, dict) {
  lang = which === 'ur' ? 'ur' : 'en';
  if (lang !== 'ur') return;
  D = dict || {}; DONE = new Set(Object.values(D));
  document.documentElement.lang = 'ur-Latn';
  const OPTS = { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS };
  const obs = new MutationObserver(list => {
    obs.disconnect();
    for (const m of list) { if (m.type === 'childList') m.addedNodes.forEach(walk); else walk(m.target); }
    obs.observe(document.documentElement, OPTS);
  });
  walk(document.body); obs.observe(document.documentElement, OPTS);
}
export const language = () => lang;
export const missing = () => [...missingSet].sort();
