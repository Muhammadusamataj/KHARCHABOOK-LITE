/* KharchaBook Lite 2.0 — client */
'use strict';
(function(){
const MOCK = window.KB_MOCK || null;
const K = window.KB = {views: {}, info: {remote: document.documentElement.dataset.remote === '1', version: document.documentElement.dataset.version}};
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const today = () => new Date().toLocaleDateString('en-CA');
const isMac = /Mac|iPhone|iPad/.test(navigator.platform);
const MOD = isMac ? '⌘' : 'Ctrl';

/* ---------- icons (original line drawings) ---------- */
const I = {
  clip:'<svg viewBox="0 0 20 20"><path d="M15.5 9.2 9.6 15a3.6 3.6 0 0 1-5.1-5.1l6.3-6.3a2.4 2.4 0 0 1 3.4 3.4l-6.2 6.2a1.2 1.2 0 0 1-1.7-1.7l5.7-5.7"/></svg>',
  overview:'<svg viewBox="0 0 20 20"><rect x="3" y="3" width="6" height="6" rx="1.6"/><rect x="11" y="3" width="6" height="6" rx="1.6"/><rect x="3" y="11" width="6" height="6" rx="1.6"/><rect x="11" y="11" width="6" height="6" rx="1.6"/></svg>',
  book:'<svg viewBox="0 0 20 20"><path d="M4 4.5A1.5 1.5 0 0 1 5.5 3H15v11.5H5.5A1.5 1.5 0 0 0 4 16V4.5Z"/><path d="M4 16a1.5 1.5 0 0 0 1.5 1.5H15V14.5"/><path d="M7.5 6.5h4"/></svg>',
  doc:'<svg viewBox="0 0 20 20"><path d="M11.5 2.8H6.2A1.7 1.7 0 0 0 4.5 4.5v11a1.7 1.7 0 0 0 1.7 1.7h7.6a1.7 1.7 0 0 0 1.7-1.7V6.8l-4-4Z"/><path d="M11.5 2.8v4h4M7.5 11h5M7.5 14h3.5"/></svg>',
  plus:'<svg viewBox="0 0 20 20"><path d="M10 4.5v11M4.5 10h11"/></svg>',
  gear:'<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="2.6"/><path d="M10 2.8v2M10 15.2v2M17.2 10h-2M4.8 10h-2M15.1 4.9l-1.4 1.4M6.3 13.7l-1.4 1.4M15.1 15.1l-1.4-1.4M6.3 6.3 4.9 4.9"/></svg>',
  search:'<svg viewBox="0 0 20 20"><circle cx="9" cy="9" r="5.5"/><path d="m13.2 13.2 3.6 3.6"/></svg>',
  down:'<svg viewBox="0 0 20 20"><path d="M10 3.5v9M6 8.8l4 4 4-4M4 16.5h12"/></svg>',
  table:'<svg viewBox="0 0 20 20"><rect x="3" y="3.5" width="14" height="13" rx="2"/><path d="M3 8h14M3 12.3h14M8 8v8.5"/></svg>',
  pdf:'<svg viewBox="0 0 20 20"><path d="M11.5 2.8H6.2A1.7 1.7 0 0 0 4.5 4.5v11a1.7 1.7 0 0 0 1.7 1.7h7.6a1.7 1.7 0 0 0 1.7-1.7V6.8l-4-4Z"/><path d="M11.5 2.8v4h4"/><path d="M7.5 13.5h5"/></svg>',
  chevL:'<svg viewBox="0 0 20 20"><path d="M12.5 4.5 7 10l5.5 5.5"/></svg>',
  chevR:'<svg viewBox="0 0 20 20"><path d="M7.5 4.5 13 10l-5.5 5.5"/></svg>',
  chevD:'<svg viewBox="0 0 20 20"><path d="M6 8l4 4 4-4"/></svg>',
  pencil:'<svg viewBox="0 0 20 20"><path d="M13.6 3.6a1.9 1.9 0 0 1 2.8 2.8L7.2 15.6l-3.7.9.9-3.7 9.2-9.2Z"/></svg>',
  more:'<svg viewBox="0 0 20 20"><circle cx="5" cy="10" r=".9" fill="currentColor"/><circle cx="10" cy="10" r=".9" fill="currentColor"/><circle cx="15" cy="10" r=".9" fill="currentColor"/></svg>',
  trash:'<svg viewBox="0 0 20 20"><path d="M4 6h12M8 6V4.5h4V6M5.5 6l.7 9.6a1.5 1.5 0 0 0 1.5 1.4h4.6a1.5 1.5 0 0 0 1.5-1.4L14.5 6"/></svg>',
  copy:'<svg viewBox="0 0 20 20"><rect x="7" y="7" width="9.5" height="9.5" rx="2"/><path d="M13 7V5a1.5 1.5 0 0 0-1.5-1.5h-6A1.5 1.5 0 0 0 4 5v6a1.5 1.5 0 0 0 1.5 1.5H7"/></svg>',
  check:'<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="7.5"/><path d="m6.8 10.2 2.2 2.2 4.3-4.6"/></svg>',
  alert:'<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="7.5"/><path d="M10 6.3v4.4M10 13.6v.1"/></svg>',
  x:'<svg viewBox="0 0 20 20"><path d="m5.5 5.5 9 9M14.5 5.5l-9 9"/></svg>',
  house:'<svg viewBox="0 0 20 20"><path d="M3.5 9 10 3.5 16.5 9v7a1 1 0 0 1-1 1h-11a1 1 0 0 1-1-1V9Z"/><path d="M8 17v-4.5h4V17"/></svg>',
  plot:'<svg viewBox="0 0 20 20"><path d="M3 16.5h14M5 16.5V8l5-4 5 4v8.5"/><path d="M8.5 16.5v-4h3v4"/></svg>',
  wallet:'<svg viewBox="0 0 20 20"><rect x="3" y="5" width="14" height="11" rx="2.2"/><path d="M3 8.5h14M13 12.2h1.2"/></svg>',
  open:'<svg viewBox="0 0 20 20"><path d="M11 3.5h5.5V9M16.5 3.5 9.5 10.5M14 12v3a1.5 1.5 0 0 1-1.5 1.5h-7A1.5 1.5 0 0 1 4 15V8a1.5 1.5 0 0 1 1.5-1.5h3"/></svg>',
  shield:'<svg viewBox="0 0 20 20"><path d="M10 2.8 4 5v4.6c0 3.6 2.5 6.3 6 7.6 3.5-1.3 6-4 6-7.6V5l-6-2.2Z"/><path d="m7.4 10 1.9 1.9 3.4-3.6"/></svg>',
  phone:'<svg viewBox="0 0 20 20"><rect x="5.5" y="2.5" width="9" height="15" rx="2.2"/><path d="M9 14.8h2"/></svg>',
  clock:'<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="7"/><path d="M10 6v4.2l2.8 1.7"/></svg>',
  info:'<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="7.5"/><path d="M10 9v4.5M10 6.4v.1"/></svg>',
  upload:'<svg viewBox="0 0 20 20"><path d="M10 13V4M6 7.5l4-4 4 4M4 16.5h12"/></svg>',
  cloud:'<svg viewBox="0 0 20 20"><path d="M6 15.5h8.2a3.3 3.3 0 0 0 .4-6.6A4.8 4.8 0 0 0 5.4 8.4 3.6 3.6 0 0 0 6 15.5Z"/></svg>',
  tools:'<svg viewBox="0 0 20 20"><rect x="3" y="3" width="5.5" height="5.5" rx="1.2"/><rect x="11.5" y="3" width="5.5" height="5.5" rx="1.2"/><rect x="3" y="11.5" width="5.5" height="5.5" rx="1.2"/><path d="M14.25 11.5v5.5M11.5 14.25h5.5"/></svg>',
  layers:'<svg viewBox="0 0 20 20"><path d="m10 3 7 3.8-7 3.8-7-3.8L10 3Z"/><path d="m3 10.2 7 3.8 7-3.8M3 13.6l7 3.8 7-3.8"/></svg>',
  offline:'<svg viewBox="0 0 20 20"><path d="M3 3l14 14M7.2 7.6A6.8 6.8 0 0 0 4 9.6M16 9.6a6.8 6.8 0 0 0-5.6-1.9M6.5 12.6a4.4 4.4 0 0 1 4.6-1.1M10 15.6h.01"/></svg>'
};

/* ---------- formatting ---------- */
const nf = new Intl.NumberFormat('en-US', {maximumFractionDigits: 0});
/* Display only: one negative convention everywhere in the UI. Stored amounts,
   exports and reports keep their existing values. */
const absMoney = n => nf.format(Math.abs(Math.round(Number(n) || 0)));
const money = n => (Number(n) < 0 ? '−' : '') + 'Rs ' + absMoney(n);
const moneyParts = n => `<span class="cur">${Number(n) < 0 ? '−' : ''}Rs</span>${absMoney(n)}`;
const signed = x => x.direction === 'expense' ? x.amount : -x.amount;
const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const fdate = s => { if (!s) return ''; const [y,m,d] = s.split('-'); return `${+d} ${MON[+m-1]} ${y}`; };
const dmy = s => { if (!s) return ''; const [y,m,d] = s.split('-'); return `${d}/${m}/${y}`; };
const fdateShort = s => { if (!s) return ''; const [y,m,d] = s.split('-'); return `${+d} ${MON[+m-1]}` + (y == new Date().getFullYear() ? '' : ` ${y}`); };
/* Quantity field: a number with an optional unit — "50", "50 bags", "1,500 cft", "2.5 ton".
   The unit is stored exactly as typed; nothing is ever guessed. Returns {qty, unit} (qty null if empty/invalid). */
function parseQty(raw){
  const m = /^\s*(\d[\d,]*(?:\.\d+)?|\.\d+)\s*([^\d\s][^\d]{0,19})?\s*$/.exec(String(raw ?? ''));
  if (!m) return {qty: null, unit: '', bad: !!String(raw || '').trim()};
  const valid = !m[1].includes(',') || /^\d{1,3}(?:,\d{3})+(?:\.\d+)?$/.test(m[1]);
  const qty = valid ? parseFloat(m[1].replace(/,/g, '')) : NaN;
  return {qty: Number.isFinite(qty) && qty > 0 ? qty : null, unit: (m[2] || '').trim().replace(/\s+/g, ' '), bad: !Number.isFinite(qty) || !(qty > 0)};
}
const qtyUnitFmt = (q, u) => qtyFmt(q).replace(/,/g, '') + (u ? ' ' + u : '');
const qtyFmt = q => { q = Number(q || 1); return Number.isInteger(q) ? nf.format(q) : String(+q.toFixed(3)); };
// Stuck on a phone (2.9.x): what each paired phone reported at its last sync as not reaching this computer.
function phoneAttentionPanel(phones) {
  if (!phones.length) return `<p class="qp-quiet-line" id="phoneAttentionQuiet"><b>Phone</b> Nothing is stuck on a paired phone. <button type="button" class="btn plain sm" data-tool-open="phone">Phone access</button></p>`;
  const kind = {receipt: 'Receipt', entry: 'Entry', edit: 'Proposed edit', voucher: 'No voucher number'};
  return `<section class="card qp-budget-alerts" aria-label="Stuck on a phone" id="phoneAttention">
      <div class="qp-section-head"><h2>Stuck on a phone</h2><span class="qp-section-context">Reported at the phone's last sync</span></div>
      ${phones.map(p => `<div class="list">${p.items.map(x => `<div class="row"><div class="main"><div class="t">${esc(x.description || kind[x.kind] || 'Item')}</div>
        <div class="s">${esc(p.name)} · ${esc(kind[x.kind] || '')}${x.register ? ' · ' + esc(x.register) : ''}${x.reason ? ' · ' + esc(x.reason) : ''}</div></div>
        <div class="end">${Number.isInteger(x.amount) ? `<div class="t money">${money(x.amount)}</div>` : ''}</div></div>`).join('')}</div>
        ${p.total > p.items.length ? `<div class="qp-panel-footer"><span class="faint">${p.total - p.items.length} more on ${esc(p.name)}</span></div>` : ''}`).join('')}
      <div class="qp-panel-footer"><span class="faint">Fix these on the phone: Home › Review › Needs attention.</span></div>
    </section>`;
}

// Budget alerts (2.9.x): budgets at 80% or past 100%, from the budgets already set (Plot, phase, head). Read only.
function budgetAlertsPanel(list) {
  // nothing to warn about: one quiet line, so the owner still knows budget alerts exist
  if (!list.length) return `<p class="qp-quiet-line" id="budgetAlertsQuiet"><b>Budget alerts</b> Every budget is under 80%. <button type="button" class="btn plain sm" data-tool-open="headbudget">Set head budgets</button></p>`;
  const kind = {project: 'Plot budget', phase: 'Phase', head: 'Head'};
  return `<section class="card qp-budget-alerts" aria-label="Budget alerts" id="budgetAlerts">
      <div class="qp-section-head"><h2>Budget alerts</h2><span class="qp-section-context">80% or more used</span></div>
      <div class="list">${list.slice(0, 8).map(a => `<div class="row link" data-ledger="${esc(a.ledger_id)}" role="link" tabindex="0">
        <div class="main"><div class="t">${esc(a.kind === 'project' ? a.ledger : a.name)}</div>
          <div class="s">${esc(a.kind === 'project' ? kind.project : kind[a.kind] + ' · ' + a.ledger)} · <span class="money">${money(a.spent)}</span> of <span class="money">${money(a.budget)}</span></div></div>
        <div class="end"><span class="pill ${a.level === 'over' ? 'bad' : 'warn'}">${a.level === 'over' ? 'Over' : 'Near'} · ${esc(String(Math.round(a.percent)))}%</span>
          <div class="s">${a.left < 0 ? `<span class="money">${money(-a.left)}</span> over` : `<span class="money">${money(a.left)}</span> left`}</div></div></div>`).join('')}</div>
      ${list.length > 8 ? `<div class="qp-panel-footer"><span class="faint">${list.length - 8} more</span></div>` : ''}
    </section>`;
}
const initials = s => (s || '?').replace(/[^A-Za-z0-9 ]/g,'').split(/\s+/).filter(Boolean).slice(0,2).map(w => w[0]).join('').toUpperCase() || '•';

/* Amount field accepts plain numbers, commas and simple arithmetic: "3*15500", "1,200+800". */
function parseAmount(raw, whole = true){
  let malformed=false;
  const s = String(raw ?? '').replace(/[x×]/gi,'*').replace(/rs\.?/i,'').replace(/\d[\d,.]*/g,token=>{
    if(token.includes(',')&&!/^\d{1,3}(?:,\d{3})+(?:\.\d+)?$/.test(token))malformed=true;
    return token.replace(/,/g,'');
  }).trim();
  if(malformed)return NaN;
  if (!s) return null;
  if (!/^[\d\s.+\-*/()]+$/.test(s)) return NaN;
  let i = 0;
  const peek = () => s[i], skip = () => { while (s[i] === ' ') i++; };
  function num(){ skip(); if (peek() === '('){ i++; const v = expr(); skip(); if (peek() !== ')') throw 0; i++; return v; }
    if (peek() === '-'){ i++; return -num(); }
    const m = /^\d*\.?\d+/.exec(s.slice(i)); if (!m) throw 0; i += m[0].length; return parseFloat(m[0]); }
  function term(){ let v = num(); for(;;){ skip(); const c = peek(); if (c === '*'){ i++; v *= num(); } else if (c === '/'){ i++; const d = num(); if (!d) throw 0; v /= d; } else return v; } }
  function expr(){ let v = term(); for(;;){ skip(); const c = peek(); if (c === '+'){ i++; v += term(); } else if (c === '-'){ i++; v -= term(); } else return v; } }
  try { const v = expr(); skip(); if (i < s.length || !isFinite(v)) return NaN; return whole && v >= 0 ? Math.round(v) : v; } catch(e){ return NaN; }
}

// Money is stored as whole rupees. Use integer arithmetic for percentage rounding.
function discountCalculation(gross, mode, raw){
  if (!Number.isSafeInteger(gross) || gross < 0 || gross > 10000000000000) throw Error('Enter a valid gross amount.');
  if (!mode) return {net:gross,discount:0,details:null};
  const value = String(raw).trim();
  if (!/^\d+(?:\.\d{1,2})?$/.test(value) || value.length > 18) throw Error('Enter a valid discount with up to two decimal places.');
  const [whole, fraction=''] = value.split('.');
  const scaled = BigInt(whole) * 100n + BigInt(fraction.padEnd(2,'0'));
  if (mode === 'fixed' && scaled % 100n !== 0n) throw Error('Fixed discount must be whole rupees.');
  if (mode === 'percent' && scaled > 10000n) throw Error('Percentage must be between 0 and 100.');
  if (!['fixed','percent'].includes(mode)) throw Error('Choose a discount type.');
  const discount = mode === 'fixed' ? scaled / 100n : (BigInt(gross) * scaled + 5000n) / 10000n;
  if (discount > BigInt(gross)) throw Error('Discount cannot exceed gross amount.');
  const d = Number(discount), net = gross-d;
  return {net,discount:d,details:{gross,mode,value}};
}

const parseRate = raw => parseAmount(raw, false);

/* ---------- storage (per-viewer conveniences only) ---------- */
const store = {
  get(k, d){ let v = null; try { v = localStorage.getItem('kb.' + k); } catch(e){ return d; } if (v === null) return d; try { return JSON.parse(v); } catch(e){ return v; } },
  set(k, v){ try { localStorage.setItem('kb.' + k, JSON.stringify(v)); } catch(e){} }
};

/* ---------- API ---------- */
function reportRecoveryWarning(response){
  if (response.headers.get('X-KB-Recovery-Warning')) toast({text:'Your change was saved, but recovery backup needs attention',sub:'Open Settings › Backup & Recovery.',err:true,duration:9000});
}
async function api(path, opts = {}){
  if (MOCK) return MOCK.api(path, opts);
  let r;
  try { r = await fetch('/api/' + path, {...opts, headers: {'Content-Type':'application/json', 'X-KB': '1', ...(opts.headers || {})}}); }
  catch(e){ const err = new Error(K.info.remote ? 'Can’t reach the computer running Diwan-e-Hisaab. Check that it’s on and on the same Wi‑Fi.' : 'Diwan-e-Hisaab isn’t responding. Close it and open it again.'); err.offline = true; throw err; }
  let data = {}; try { data = await r.json(); } catch(e){}
  if (r.status === 401 && data.auth){ location.href = '/login'; throw new Error('Please sign in'); }
  if (r.status === 423 && data.locked && K.privacy){ K.privacy.onLocked(); const err = new Error('Diwan-e-Hisaab is locked.'); err.status = 423; throw err; }
  if (r.status === 503 && data.recovery && !K.info.safe_mode){ K.info.safe_mode = data.error; setTimeout(boot, 0); }
  if (!r.ok){ const err = new Error(data.error || 'Something went wrong. Please try again.'); err.status = r.status; throw err; }
  reportRecoveryWarning(r);
  return data;
}
async function upload(path, file){
  if (MOCK) return MOCK.upload(path, file);
  let r;
  try { r = await fetch('/api/' + path, {method:'POST', body: file, headers: {'Content-Type':'application/octet-stream', 'X-KB':'1', 'X-Filename': encodeURIComponent(file.name)}}); }
  catch(e){ throw new Error('The file couldn’t be sent. Please try again.'); }
  let data = {}; try { data = await r.json(); } catch(e){}
  if (!r.ok) throw new Error(data.error || 'This file couldn’t be read.');
  reportRecoveryWarning(r);
  return data;
}
const ago = iso => { if (!iso) return ''; const s = (Date.now() - new Date(iso).getTime()) / 1000; if (s < 60) return 'just now'; if (s < 3600) return Math.round(s / 60) + ' min ago'; if (s < 86400) return Math.round(s / 3600) + (Math.round(s / 3600) === 1 ? ' hour ago' : ' hours ago'); const d = Math.round(s / 86400); return d === 1 ? 'yesterday' : d < 30 ? d + ' days ago' : fdate(iso.slice(0, 10)); };
const reveal = path => MOCK ? toast({text:'Available in the desktop app'}) : api('reveal', {method:'POST', body: JSON.stringify({path})}).catch(e => toast({text: e.message, err: true}));
const KW = [['Material',['cement','sand','bajri','crush','steel','sarya','saria','brick','gera','gaira','dumper','tile','marble','paint','pipe','wire','wood','door','glass','material','block']],['Labour',['labour','labor','mazdoor','mistri','mason','wage','dihari','helper','servant']],['Excavation',['excavation','digging']],['Water',['water','bouzer','bowser','tanker']],['Utilities',['electric','bijli','gas bill','sui','wapda','meter','internet','ptcl',' bill']],['Government Fees',['rda','cda','tax','challan','stamp','registry','mutation','fbr']],['Professional Fees',['architect','engineer','lawyer','consultant','soil test','design']],['Transport',['transport','fuel','petrol','diesel','rickshaw','taxi','careem','freight','loader']],['Food',['food','grocery','tea','chai','lunch','dinner','meal','milk','bakery']],['Education',['school','college','tuition','hostel','uniform','books','university','fee ']],['Salary',['salary']],['Security',['security','guard','chowkidar']],['Office',['stationery','photocopy','printing','office']],['Commission',['commission']],['Home',['home','kitchen','repair','furniture']]];
const guessCategory = d => { d = ' ' + String(d || '').toLowerCase() + ' '; for (const [c, w] of KW) if (w.some(x => d.includes(x))) return c; return 'Other'; };

/* ---------- state ---------- */
const S = { ledgers: [], led: null, items: [], meta: {}, lastDate: null, highlight: null, pending: new Map(), filters: {} };
const findLedger = id => S.ledgers.find(l => l.id === id);
async function loadLedgers(){ const d = await api('summary'); S.ledgers = d.ledgers; paintSide(); return d; }
// Register metadata (next voucher, last entry, keywords) can change from another
// device (phone sync) at any time, so a cached copy is only reused briefly.
const META_MAX_AGE_MS = 20000;
S.metaAt = S.metaAt || {};
async function getMeta(id, fresh){
  if (fresh || !S.meta[id] || Date.now() - (S.metaAt[id] || 0) > META_MAX_AGE_MS){
    S.meta[id] = await api('meta?ledger=' + encodeURIComponent(id)); S.metaAt[id] = Date.now();
  }
  return S.meta[id];
}
const invalidate = id => { delete S.meta[id]; delete S.metaAt[id]; };

/* ---------- routing ---------- */
function route(){ const p = new URLSearchParams(location.search); return {view: p.get('view') || 'dashboard', id: p.get('id')}; }
/** 2.9.2: switch English / Roman Urdu. Saved with the data (PDFs follow it), then the window reloads in that language. */
async function setLanguage(v){
  if (K.info.remote || (v !== 'en' && v !== 'ur')) return;
  if ((K.prefs?.language || 'en') === v) return;
  try { K.prefs = await api('prefs/set', {method: 'POST', body: JSON.stringify({language: v})}); location.reload(); }
  catch (e) { toast({text: e.message, err: true}); }
}
function go(view, id, replace, section){
  flushDeletes(); closeSheet(true);
  const url = view === 'dashboard' ? location.pathname : `${location.pathname}?view=${view}${id ? '&id=' + encodeURIComponent(id) : ''}${section ? '&section=' + encodeURIComponent(section) : ''}`;
  history[replace ? 'replaceState' : 'pushState']({}, '', url);
  currentUrl = location.href;
  return render();   // a promise: All Tools waits for the register to open before opening a tool on it
}
// Browser Back/Forward while an entry form is open: never silently leave an
// unsaved form over another screen (it could later save from stale context).
let currentUrl = location.href;
function sheetDirty(scrim){
  return $$('input,textarea,select', scrim).some(el => {
    if (el.type === 'hidden' || el.disabled || el.type === 'file') return false;
    if (el.type === 'checkbox' || el.type === 'radio') return el.checked !== el.defaultChecked;
    if (el.tagName === 'SELECT') return [...el.options].some(o => o.selected !== o.defaultSelected);
    return el.value !== el.defaultValue;
  });
}
window.addEventListener('popstate', () => {
  const scrim = $('#layer .scrim:not(.closing)');
  if (scrim){
    if (sheetDirty(scrim) && !confirm('You have an unsaved entry. Discard it and leave this screen?')){
      history.pushState({}, '', currentUrl);  // stay: form and its context are kept
      return;
    }
    closeSheet(true);
  }
  currentUrl = location.href;
  flushDeletes(); render();
});

const NAV = [['dashboard','Overview',I.overview,'1'],['registers','Registers',I.book,'2'],['tools','All Tools',I.tools,'4'],['report','Reports',I.doc,'3']];   // 2.9.3 (owner): Accounts and Needs Attention live in All Tools
function paintNav(){
  const r = route(); const cur = r.view === 'ledger' ? 'registers' : r.view;
  $('#sideNav').innerHTML = NAV.map(([k,t,ic,key]) => `<button class="side-item ${cur === k ? 'active' : ''}" data-go="${k}" ${cur === k ? 'aria-current="page"' : ''}>${ic}<span>${t}</span>${key ? `<span class="kbd">${key}</span>` : ''} </button>`).join('');
  $('#tabBar').innerHTML = [
    `<button class="tab ${cur==='dashboard'?'active':''}" data-go="dashboard">${I.overview}<span>Overview</span></button>`,
    `<button class="tab ${cur==='registers'?'active':''}" data-go="registers">${I.book}<span>Registers</span></button>`,
    `<button class="tab add" data-action="add" aria-label="Add expense"><span class="circle">${I.plus}</span></button>`,
    `<button class="tab ${cur==='report'?'active':''}" data-go="report">${I.doc}<span>Reports</span></button>`,
    `<button class="tab ${cur==='settings'?'active':''}" data-go="settings">${I.gear}<span>Settings</span></button>`].join('');
  const foot = $('.side-foot');
  if (foot){ const del = K.info.counts?.deleted || 0, b = K.info.backup;
    let st = '';
    if (b && !K.info.remote){ const late = !b.last_ok || (Date.now() - new Date(b.last_ok)) > 8 * 864e5;
      st = `<button class="side-status ${b.last_error || (b.enabled && late && (K.info.counts?.ledgers || 0)) ? 'warn' : ''}" data-go="settings" data-sec-link="backup" title="Backup & Transfer">${b.last_error ? I.alert : I.shield}<span>${b.last_error ? 'Backup needs attention' : b.last_ok ? 'Backed up ' + ago(b.last_ok) : (b.enabled ? 'Not backed up yet' : 'Automatic backup is off')}</span></button>`; }
    foot.innerHTML = st + (K.privacy ? K.privacy.navButtons(cur) : '') + `<button class="side-item ${cur==='deleted'?'active':''}" data-go="deleted">${I.trash}<span>Recently Deleted</span>${del ? `<span class="count">${del}</span>` : ''}</button><button class="side-item ${cur==='settings'?'active':''}" data-go="settings">${I.gear}<span>Settings</span><span class="kbd">,</span></button>${K.info.remote ? '' : `<button class="side-item side-lang" data-lang-switch="${(K.prefs?.language || 'en') === 'ur' ? 'en' : 'ur'}" translate="no" title="${(K.prefs?.language || 'en') === 'ur' ? 'Switch to English' : 'Roman Urdu mein dekhein'}">${I.doc}<span>${(K.prefs?.language || 'en') === 'ur' ? 'English' : 'Roman Urdu'}</span></button>`}`; }
  paintTopPill();
}
async function refreshStatus(){ try { Object.assign(K.info, await api('info')); paintNav(); } catch(e){} K.privacy?.syncStatus?.(); }
let updateNoticeShown = null;
function updateReadyNotice(){   // once per version; group 'update' so it never pushes away an Undo toast
  const u = K.info.update; if (!u || u.state !== 'ready' || updateNoticeShown === u.version) return;
  if (u.install_mode === 'off' || u.install_mode === 'auto') return;   // opt-in modes handle it themselves
  updateNoticeShown = u.version;
  toast({text: `Update ${u.version} is downloaded and verified`, sub: 'Install when you are ready — your data is backed up first', action: 'Install…', group: 'update', onAction: () => { history.pushState({}, '', '?view=settings&section=updates'); render(); }, duration: 10000});
}
function paintSide(){
  const r = route();
  $('#sideRegisters').innerHTML = S.ledgers.map(l => `<button class="side-reg ${r.view==='ledger' && r.id===l.id ? 'active' : ''}" data-ledger="${esc(l.id)}" title="${esc(l.name)}"><span class="dot ${l.type}"></span><span class="nm">${esc(l.name)}</span>${l.is_sample ? '<span class="tag xs">Sample</span>' : ''}</button>`).join('') ||
    `<div class="faint" style="padding:4px 10px;font-size:12.5px">No registers yet</div>`;
  if (K.paintPages) K.paintPages();   // My Pages (mypages.js)
  paintTopPill();
}

/* ---------- 2.9.11: Customizable top floating "Liquid Glass" Quick Pill + collapsible sidebar ---------- */
const PILL_CATALOG = [
  {id:'sidebar', label:'Sidebar toggle', desc:'Hide or show the left sidebar (Ctrl+\\)', def:true},
  {id:'registers', label:'Plot / Register switcher', desc:'Quickly switch between Overview and registers', def:true},
  {id:'ask', label:'Search & Ask', desc:'Open Spotlight search & Quick Jump (Ctrl+K)', def:true},
  {id:'new', label:'+ New entry', desc:'Add a new expense from anywhere', def:true},
  {id:'stock', label:'Stock & Materials', desc:'Open total bought and stock left on site', def:true},
  {id:'vouchers', label:'Fix vouchers', desc:'Fix voucher sequence or assign missing numbers', def:false},
  {id:'assistant', label:'Books Assistant', desc:'Draft entries from words or a bill/parchi photo', def:false},
  {id:'privacy', label:'Show / Hide amounts', desc:'Mask or reveal all amounts with your PIN', def:true},
  {id:'reports', label:'Reports', desc:'Open PDF & Excel reports', def:false},
  {id:'settings', label:'Settings', desc:'Open Preferences', def:false},
  {id:'lock', label:'Lock app', desc:'Lock Diwan-e-Hisaab with your PIN (Ctrl+L)', def:false},
];
const PILL_DEFAULT_ITEMS = PILL_CATALOG.filter(x => x.def).map(x => x.id);
const PILL_ICON_SIDE = '<svg viewBox="0 0 20 20" aria-hidden="true"><rect x="2.8" y="3.5" width="14.4" height="13" rx="2.4"/><path d="M7.5 3.5v13"/></svg>';
const PILL_ICON_SLIDERS = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 6h12M4 14h12"/><circle cx="7.5" cy="6" r="1.8" fill="var(--surface)"/><circle cx="12.5" cy="14" r="1.8" fill="var(--surface)"/></svg>';
function getPillPrefs(){
  const raw = K.prefs?.pill;
  const known = new Set(PILL_CATALOG.map(x => x.id));
  const enabled = raw && typeof raw.enabled === 'boolean' ? raw.enabled : true;
  const list = raw && Array.isArray(raw.items) ? raw.items.filter((x, i, a) => known.has(x) && a.indexOf(x) === i) : [...PILL_DEFAULT_ITEMS];
  return {enabled, items: list};
}
function toggleSidebar(force){
  const h = document.documentElement;
  const next = typeof force === 'boolean' ? force : !h.classList.contains('kb-side-collapsed');
  h.classList.toggle('kb-side-collapsed', next);
  try { localStorage.setItem('kb.sidebar.collapsed', next ? '1' : '0'); } catch(e){}
  const btn = $('#topPill [data-pill-act="sidebar"]');
  if (btn) btn.setAttribute('aria-pressed', String(!next));
}
function paintTopPill(){
  const wrap = $('#topPillWrap'), pill = $('#topPill');
  if (!wrap || !pill) return;
  const cfg = getPillPrefs();
  const show = cfg.enabled && !K.info.remote && !K.info.safe_mode && !document.body.classList.contains('kb-locked') && !(K.privacy?.state?.demo_mode);
  wrap.hidden = !show;
  if (!show) return;
  const r = route();
  const curLed = (r.view === 'ledger' && findLedger(r.id)) || S.led;
  const ledName = r.view === 'dashboard' ? 'Overview' : curLed ? curLed.name : (r.view === 'registers' ? 'Registers' : r.view === 'stock' ? 'Stock' : r.view === 'report' ? 'Reports' : 'Plots');
  const hiddenAmt = !!K.privacy?.amountsHidden?.();
  const sideCollapsed = document.documentElement.classList.contains('kb-side-collapsed');
  const renderItem = id => {
    if (id === 'sidebar') return `<button type="button" class="kb-pb kb-pb-icon" data-pill-act="sidebar" aria-pressed="${!sideCollapsed}" title="${sideCollapsed ? 'Show sidebar (Ctrl+\\)' : 'Hide sidebar (Ctrl+\\)'}" aria-label="${sideCollapsed ? 'Show sidebar' : 'Hide sidebar'}">${PILL_ICON_SIDE}</button>`;
    if (id === 'registers') return `<button type="button" class="kb-pb kb-pb-reg" data-pill-act="registers" aria-haspopup="menu" title="Switch plot or register"><span class="dot ${curLed?.type || 'plot'}"></span><span class="kb-pb-label" translate="no">${esc(ledName)}</span>${I.chevD}</button>`;
    if (id === 'ask') return `<button type="button" class="kb-pb kb-pb-ask" data-pill-act="ask" title="Search, jump or ask (Ctrl+K)">${I.search}<span>Search, jump or ask…</span><span class="kbd">Ctrl K</span></button>`;
    if (id === 'new') return `<button type="button" class="kb-pb kb-pb-new" data-pill-act="new" title="Add new expense (N)">${I.plus}<span>New</span></button>`;
    if (id === 'stock') return `<button type="button" class="kb-pb" data-pill-act="stock" title="Stock &amp; Materials bought">${I.layers}<span class="kb-pb-tx">Stock</span></button>`;
    if (id === 'vouchers') return `<button type="button" class="kb-pb" data-pill-act="vouchers" title="Fix voucher sequence">${I.doc}<span class="kb-pb-tx">Vouchers</span></button>`;
    if (id === 'assistant') return `<button type="button" class="kb-pb" data-pill-act="assistant" title="Books Assistant">${I.tools}<span class="kb-pb-tx">Assistant</span></button>`;
    if (id === 'privacy'){
      const eye = hiddenAmt ? (I.eyeOpen || I.info) : (I.eyeOff || I.info);
      return `<button type="button" class="kb-pb kb-pb-priv${hiddenAmt ? ' warn' : ' kb-pb-icon'}" data-pill-act="privacy" title="${hiddenAmt ? 'Show amounts (needs your PIN)' : 'Hide amounts'}" aria-label="${hiddenAmt ? 'Show amounts' : 'Hide amounts'}">${eye}${hiddenAmt ? '<span>Show amounts</span>' : ''}</button>`;
    }
    if (id === 'reports') return `<button type="button" class="kb-pb kb-pb-icon" data-pill-act="reports" title="Reports" aria-label="Reports">${I.pdf}</button>`;
    if (id === 'settings') return `<button type="button" class="kb-pb kb-pb-icon" data-pill-act="settings" title="Settings" aria-label="Settings">${I.gear}</button>`;
    if (id === 'lock') return `<button type="button" class="kb-pb kb-pb-icon" data-pill-act="lock" title="Lock app (Ctrl+L)" aria-label="Lock app">${I.lock || I.shield}</button>`;
    return '';
  };
  const body = cfg.items.map(renderItem).filter(Boolean).join('');
  pill.innerHTML = `${body}${body ? '<span class="kb-psep" aria-hidden="true"></span>' : ''}<button type="button" class="kb-pb kb-pb-icon kb-pb-cust" data-pill-act="customize" title="Customize top bar" aria-label="Customize top bar">${PILL_ICON_SLIDERS}</button>`;
}
document.addEventListener('click', e => {
  const b = e.target.closest('#topPill [data-pill-act]');
  if (!b) return;
  const act = b.dataset.pillAct;
  if (act === 'sidebar') toggleSidebar();
  else if (act === 'registers'){
    const items = `<button class="mi" data-pm-go="dashboard">${I.overview}Overview</button>`
      + (S.ledgers.length ? `<div class="sep"></div>` + S.ledgers.map(l => `<button class="mi" data-pm-led="${esc(l.id)}"><span class="dot ${l.type}" style="width:8px;height:8px;border-radius:50%;background:${l.type === 'plot' ? 'var(--accent)' : 'var(--text-3)'};flex:none"></span><span translate="no">${esc(l.name)}</span></button>`).join('') : '')
      + `<div class="sep"></div><button class="mi" data-pm-go="registers">${I.book}All Registers</button>`;
    const m = openMenu(b, items);
    m.onclick = ev => {
      const goBtn = ev.target.closest('[data-pm-go]'), ledBtn = ev.target.closest('[data-pm-led]');
      if (!goBtn && !ledBtn) return;
      closeMenu();
      if (goBtn) go(goBtn.dataset.pmGo);
      else go('ledger', ledBtn.dataset.pmLed);
    };
  } else if (act === 'ask') $('#askOpen')?.click();
  else if (act === 'new') openExpense({ledgerId: S.led?.id || defaultLedgerId()});
  else if (act === 'stock') go('stock', S.led?.type === 'plot' ? S.led.id : null);
  else if (act === 'vouchers'){
    const lid = S.led?.id || defaultLedgerId();
    if (!lid) return toast({text: 'Create a register first.'});
    K.openVoucherSequence ? K.openVoucherSequence(lid) : toast({text: 'Voucher tool is loading…'});
  } else if (act === 'assistant'){
    const plot = (S.led?.type === 'plot' && S.led) || S.ledgers.find(l => l.type === 'plot');
    if (!plot) return toast({text: 'Create a plot register first.'});
    K.openSaathi ? K.openSaathi(plot.id, b) : toast({text: 'Books Assistant is loading…'});
  } else if (act === 'privacy'){
    if (K.privacy?.amountsHidden?.()) K.privacy.showAmounts();
    else K.privacy?.hideAmounts?.();
  } else if (act === 'reports') go('report', S.led?.id || null);
  else if (act === 'settings') go('settings');
  else if (act === 'lock') K.privacy?.lockNow?.();
  else if (act === 'customize'){
    history.pushState({}, '', '?view=settings&section=general');
    Promise.resolve(render()).then(() => setTimeout(() => $('#stPillGroup')?.scrollIntoView({behavior: 'smooth', block: 'center'}), 80));
  }
});
window.addEventListener('scroll', () => { const w = $('#topPillWrap'); if (w) w.classList.toggle('scrolled', window.scrollY > 12); }, {passive: true});
document.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key === '\\' && !document.body.classList.contains('kb-locked') && !K.info.remote){
    e.preventDefault(); toggleSidebar();
  }
});

async function render(){
  const r = route();
  paintNav(); paintSide();
  closeMenu();
  const views = {dashboard: viewDashboard, registers: viewRegisters, attention: viewAttention, ledger: viewLedger, report: viewReport, ...K.views};
  if (K.info.safe_mode){ const el = $('#view'); el.innerHTML = await K.recovery(); K.bindRecovery(); return; }
  if (r.view === 'new'){ history.replaceState({}, '', r.id ? `?view=ledger&id=${encodeURIComponent(r.id)}` : location.pathname); await render(); openExpense({ledgerId: r.id}); return; }
  const fn = views[r.view] || viewDashboard;
  const el = $('#view');
  const token = (render.t = (render.t || 0) + 1);
  const sk = setTimeout(() => { if (render.t === token) paint(skeleton(r.view), false); }, 140);
  try { const html = await fn(r); if (render.t !== token) return; clearTimeout(sk); paint(html, true); fn.after && fn.after(r); }
  catch(e){ clearTimeout(sk); if (render.t !== token) return; if (e.status === 404 && r.view === 'ledger'){ toast({text:'That register no longer exists', err: true}); go('registers', null, true); return; } paint(errorState(e), true); }
  if (r.view !== 'ledger' && r.view !== 'report' && document.activeElement === document.body) el.focus({preventScroll: true});
  function paint(html, anim){ el.innerHTML = html; el.classList.remove('enter'); if (anim){ void el.offsetWidth; el.classList.add('enter'); } }
}
function skeleton(view){
  const bar = (w, h = 14, m = 10) => `<div class="sk" style="width:${w};height:${h}px;margin-bottom:${m}px"></div>`;
  const card = (h) => `<div class="card card-pad" style="height:${h}px">${bar('35%')}${bar('60%',28,18)}${bar('90%')}${bar('80%')}</div>`;
  return `<div class="page-head"><div>${bar('90px',12)}${bar('260px',30,0)}</div></div>
    <div class="grid ${view==='dashboard'?'dash-top':''}">${card(260)}${view==='dashboard'?card(260):''}</div><div style="height:18px"></div>${card(300)}`;
}
function errorState(e){
  return `<div class="card"><div class="empty"><div class="ic">${e.offline ? I.offline : I.alert}</div><h3>${e.offline ? 'Can’t connect' : 'Something went wrong'}</h3><p>${esc(e.message)}</p><button class="btn primary" data-action="retry">Try Again</button></div></div>`;
}
const emptyState = (ic, title, text, btn) => `<div class="empty"><div class="ic">${ic}</div><h3>${title}</h3><p>${text}</p>${btn || ''}</div>`;

/* ---------- Dashboard ---------- */
function accountingNote(checks){
  if (!checks) return '';
  const items = [];
  if (checks.categories) items.push(checks.categories + (checks.categories === 1 ? ' new category needs' : ' categories need') + ' a quick check');
  const paymentRegisters = checks.unset_registers || [];
  if (paymentRegisters.length) items.push(`choose cash or bank for ${paymentRegisters.length} ${paymentRegisters.length === 1 ? 'register' : 'registers'}: ${paymentRegisters.map(n => '“' + n + '”').join(', ')}`);
  if ((checks.budget_messages || []).length) items.push(...checks.budget_messages);
  if ((checks.recurring_messages || []).length) items.push(...checks.recurring_messages);
  if (!items.length) return '';
  const rec = (checks.recurring_items || [])[0];
  const recLabel = rec ? `Post ${rec.name} for ${rec.period_label || rec.period || 'this month'}?` : '';
  const recBtn = rec ? ` <button type="button" class="btn sm" data-recurring-post="${esc(rec.id)}" data-recurring-period="${esc(rec.period)}" data-recurring-label="${esc(recLabel)}">Post ${esc(rec.period_label || 'this month')}</button> <button type="button" class="btn sm" data-recurring-skip="${esc(rec.id)}" data-recurring-period="${esc(rec.period)}">Skip this month</button>` : '';
  const detail = checks.recurring_due ? 'Recurring entries never post by themselves. Confirm before posting.' : 'One click each. Your entries stay as they are.';
  return `<section class="card qp-accounting-note" role="status"><div><b>Accounts: ${esc(items.join(' · '))}</b>
    <small>${esc(detail)}</small></div>
    <div class="actions"><button type="button" class="btn sm" data-accounting-open>Open</button>${recBtn}</div></section>`;
}
async function viewDashboard(){
  // Fetch the dashboard and the accounting checks together instead of one after the other.
  const checksP = K.info.remote ? Promise.resolve(null) : api('accounting/checks').catch(() => null);
  const d = await api('dashboard');
  const checks = d.ledgers.length ? await checksP : null;
  S.ledgers = d.ledgers; paintSide();
  S.dash = d;
  const t = d.totals;
  const now = new Date();
  const dateLine = now.toLocaleDateString('en-GB', {weekday:'long', day:'numeric', month:'long'});
  let delta = '';
  if (t.last_month > 0){ const p = (t.this_month - t.last_month) / t.last_month * 100; if (Math.abs(p) <= 500) delta = `<span class="delta ${p > 0 ? 'up' : 'down'}" title="Compared with last month">${p > 0 ? '↑' : '↓'} ${Math.abs(p).toFixed(0)}%</span>`; }
  if (!d.ledgers.length) return K.info.remote ? `<div class="card">${emptyState(I.book, 'No registers yet', 'Create a register on the main computer first.')}</div>` : K.onboarding();
  const maxL = Math.max(1, ...d.ledgers.map(l => Math.max(0, l.expenses)));
  const ledgersSorted = [...d.ledgers].sort((a, b) => b.expenses - a.expenses);
  const owed = d.owed || {total: 0, parties: 0, top: []};
  const relDay = iso => iso === today() ? 'Today' : iso === new Date(Date.now() - 864e5).toLocaleDateString('en-CA') ? 'Yesterday' : fdateShort(iso);
  return `
<div class="qp-home" data-qp-dashboard="2">
    <div class="page-head qp-home-heading">
      <div class="qp-home-intro">
        <div class="qp-home-date">${dateLine}</div>
        <h1 class="title">Overview</h1>
      </div>
      <div class="actions qp-home-actions">
        <button class="btn hide-m" data-action="export-menu">${I.down} Export ${I.chevD}</button>
        <button class="btn primary" data-action="add">${I.plus} Add Expense <span class="kbd">N</span></button>
      </div>
    </div>
    <section class="qp-mobile-spending-summary" aria-label="Spending at a glance">
      <div><span>Total spent</span><strong class="money" data-mobile-spending-total>${money(t.expenses)}</strong></div>
      <div><span>This month</span><strong class="money" data-mobile-spending-month>${money(t.this_month)}</strong></div>
    </section>
    ${K.sampleBanner(d.samples)}
    <section class="card qp-tasks" aria-label="To do">
      <div id="tidyLine"></div>
      <section class="qp-home-review" aria-label="Review entries requiring attention">
        <div class="qp-home-review-icon" aria-hidden="true">${I.alert}</div>
        <div><strong>Needs Attention</strong><p id="homeAttnText">Missing receipts, vouchers and sync conflicts.</p></div>
        <button class="btn" data-go="attention">Review now ${I.chevR}</button>
      </section>
      ${accountingNote(checks)}
    </section>
    <div id="askHome"></div>
    <section class="card hero qp-balance-hero" aria-label="Spending overview">
      <div class="qp-hero-main">
        <div class="qp-hero-label">Total spent</div>
        <div class="metric-big money qp-hero-value">${moneyParts(t.expenses)}</div>
        <div class="qp-hero-caption">${nf.format(t.entries)} ${t.entries === 1 ? 'entry' : 'entries'} in ${nf.format(d.ledgers.length)} ${d.ledgers.length === 1 ? 'register' : 'registers'}</div>
        <div class="qp-hero-mark" aria-hidden="true">${I.wallet}</div>
      </div>
      <div class="qp-hero-stat-grid" aria-label="Spending breakdown">
        <div class="qp-hero-stat"><span>This month</span><strong class="money">${money(t.this_month)}</strong><div class="qp-hero-stat-note">${delta || 'Nothing last month to compare'}</div></div>
        <div class="qp-hero-stat qp-owed-stat" title="Still owed on open supplier bills (Payables)"><span>Owed to suppliers</span><strong class="money">${money(owed.total)}</strong><div class="qp-hero-stat-note">${owed.parties ? `${nf.format(owed.parties)} ${owed.parties === 1 ? 'supplier' : 'suppliers'}` : 'No unpaid bills'}</div></div>
        ${Number.isFinite(t.today_expenses) ? `<div class="qp-hero-stat" title="Net expenses dated today"><span>Today</span><strong class="money">${money(t.today_expenses)}</strong><div class="qp-hero-stat-note">${fdateShort(today())}</div></div>` : ''}
      </div>
    </section>
    ${K.whatsNewCard ? K.whatsNewCard() : ''}
    ${budgetAlertsPanel(d.budget_alerts || [])}
    ${phoneAttentionPanel(d.phone_attention || [])}
    <div id="stockOverview"></div>
    ${!K.info.remote ? `<button type="button" class="card qp-weekly-card ${new Date().getDay() === 0 ? 'ready' : ''}" data-go="weekly" id="weeklyCard"><b>${new Date().getDay() === 0 ? 'This week\'s report is ready' : 'Weekly report'}</b><span>Spending, stock used on stages and entries still missing a voucher or category · Monday to Sunday</span>${I.chevR}</button>` : ''}
    <div class="qp-workspace-grid">
      <section class="card qp-registers-panel" aria-label="Spending by register">
        <div class="qp-section-head"><h2>Registers</h2><button class="btn plain sm" data-go="registers">See all ${I.chevR}</button></div>
        <div class="list">${ledgersSorted.map(l => `
          <div class="row link qp-reg-row" data-ledger="${esc(l.id)}" role="link" tabindex="0">
            <div class="avatar ${l.type}">${l.type === 'plot' ? I.plot : I.house}</div>
            <div class="main"><div class="t">${esc(l.name)}</div>
              <div class="s">${(l.top || []).length ? 'Most on: ' + l.top.map(x => `<span translate="no">${esc(x.name)}</span>`).join(' · ') : `${l.count} ${l.count === 1 ? 'entry' : 'entries'}`}</div>
              <div class="share ${l.type==='plot'?'':'gray'}"><i style="width:${Math.max(1.5, Math.max(0,l.expenses) / maxL * 100)}%"></i></div></div>
            <div class="end"><div class="t money">${money(l.expenses)}</div>
              <div class="s">${l.this_month ? `This month <span class="money">${money(l.this_month)}</span>` : `${l.count} ${l.count === 1 ? 'entry' : 'entries'}`}</div>
              ${Number.isFinite(l.total) && l.total !== l.expenses ? `<div class="s" title="Opening amount plus net spending">Balance <span class="money">${money(l.total)}</span></div>` : ''}
            </div>
          </div>`).join('')}</div>
      </section>
      <section class="card qp-quick-panel" aria-label="Quick add">
        <div class="qp-section-head"><h2>Quick Add</h2><span class="qp-section-context">Enter to save</span></div>
        ${quickAddForm()}
      </section>
    </div>
    <div class="qp-workspace-grid ${owed.top.length ? '' : 'qp-one'}">
      <section class="card qp-chart-panel" aria-label="Monthly spending">
        <div class="qp-section-head">
          <h2>Monthly spending</h2>
          <span class="qp-section-context">Last 12 months</span>
        </div>
        <div class="qp-chart-wrap"><div class="chart" id="chart">${barChart(d.monthly)}<div class="tip" id="tip"></div></div></div>
        <div class="qp-panel-footer"><span class="qp-chart-legend"><i aria-hidden="true"></i> Current month</span><button class="btn plain sm" data-go="report">Open reports ${I.chevR}</button></div>
      </section>
      ${owed.top.length ? `<section class="card qp-owed-panel" aria-label="Owed to suppliers">
        <div class="qp-section-head"><h2>Owed to suppliers</h2><span class="qp-section-context">Open bills</span></div>
        <div class="list">${owed.top.map(x => `<div class="row"><div class="avatar">${esc(initials(x.name))}</div><div class="main"><div class="t">${esc(x.name)}</div></div><div class="end"><div class="t money">${money(x.amount)}</div></div></div>`).join('')}</div>
        <div class="qp-panel-footer"><span class="faint">Pay from a register's Project Tools › Payables</span></div>
      </section>` : ''}
    </div>
    <section class="card qp-recent-panel">
      <div class="card-head"><h2>Recent Transactions</h2></div>
      ${d.recent.length ? `<div class="list">${d.recent.map(x => `
        <div class="row link" data-ledger="${esc(x.ledger_id)}" data-hl="${esc(x.id)}" role="link" tabindex="0">
          <div class="avatar">${esc(initials(x.category))}</div>
          <div class="main"><div class="t">${esc(x.description)}</div><div class="s">${esc(x.ledger_name)} · ${relDay(x.date)}</div></div>
          <div class="end"><div class="t money ${x.direction==='adjustment'?'adj':''}">${x.direction==='adjustment'?'−':''}${money(x.amount)}</div><div class="s">${esc(x.category)}</div></div>
        </div>`).join('')}</div>` : emptyState(I.wallet, 'No expenses yet', 'Use Quick Add to record your first expense.')}
    </section>
  </div>
  </div>`;
}
viewDashboard.after = () => { K.bindWhatsNew && K.bindWhatsNew(); K.stockOverview && K.stockOverview('stockOverview'); $$('[data-tool-open]').forEach(b => b.onclick = () => K.runTool(b.dataset.toolOpen)); bindChart(); bindQuickAdd(); K.bindOnboarding && K.bindOnboarding(); K.mountAskHome && K.mountAskHome(); K.mountTidyLine && K.mountTidyLine('tidyLine'); homeAttention(); };
// Needs Attention row on Overview: say how many things wait, per register, without slowing the page.
async function homeAttention(){
  const el = $('#homeAttnText'); if (!el || K.info.remote) return;
  let n = 0, regs = 0;
  await Promise.all(S.ledgers.map(async l => { try { const r = await api('needs-attention?ledger=' + encodeURIComponent(l.id)); const c = (r.items || []).length + (r.documents || []).length + (r.conflicts || []).length; n += c; if (c) regs++; } catch(e){} }));
  if (!document.contains(el)) return;
  el.textContent = n ? `${nf.format(n)} to review in ${nf.format(regs)} ${regs === 1 ? 'register' : 'registers'}: receipts, vouchers or sync conflicts.` : 'All clear: no missing receipts, vouchers or sync conflicts.';
}

function barChart(months){
  const W = 640, H = 150, top = 14, bottom = 22, n = months.length;
  const max = Math.max(1, ...months.map(m => m.total));
  const nice = niceMax(max);
  const gap = 10, bw = (W - gap * (n - 1)) / n, cur = today().slice(0, 7);
  const y = v => top + (H - top - bottom) * (1 - Math.max(0, v) / nice);
  let g = `<line class="grid-line" x1="0" x2="${W}" y1="${y(nice)}" y2="${y(nice)}"/><line class="grid-line" x1="0" x2="${W}" y1="${y(nice/2)}" y2="${y(nice/2)}"/>`;
  months.forEach((m, i) => {
    const x = i * (bw + gap), yy = y(m.total), h = Math.max(m.total > 0 ? 3 : 1.5, H - bottom - yy);
    const [yr, mo] = m.month.split('-');
    g += `<g class="col" data-i="${i}"><rect x="${x}" y="0" width="${bw}" height="${H}" fill="transparent"/><rect class="bar ${m.month === cur ? 'now' : ''}" x="${x}" y="${H - bottom - h}" width="${bw}" height="${h}" rx="${Math.min(5, bw/4)}"/><text class="axis" x="${x + bw/2}" y="${H - 5}" text-anchor="middle">${MON[+mo-1]}</text></g>`;
  });
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Monthly spending chart">${g}</svg>`;
}
function niceMax(v){ const p = Math.pow(10, Math.floor(Math.log10(v))); for (const m of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (m * p >= v) return m * p; return v; }
function bindChart(){
  const c = $('#chart'), tip = $('#tip'); if (!c || !S.dash) return;
  c.addEventListener('mousemove', e => {
    const g = e.target.closest('.col'); if (!g){ tip.classList.remove('show'); return; }
    const m = S.dash.monthly[+g.dataset.i]; const [yr, mo] = m.month.split('-');
    const r = c.getBoundingClientRect(), b = g.querySelector('.bar').getBoundingClientRect();
    tip.innerHTML = `${money(m.total)}<span>${MON[+mo-1]} ${yr}</span>`;
    tip.style.left = (b.left - r.left + b.width / 2) + 'px'; tip.style.top = (b.top - r.top - 6) + 'px'; tip.classList.add('show');
  });
  c.addEventListener('mouseleave', () => tip.classList.remove('show'));
}

/* ---------- Quick add (dashboard) ---------- */
function defaultLedgerId(){ const last = (!K.info.remote && K.info.local && K.info.local.last_ledger) || store.get('lastLedger'); return findLedger(last) ? last : S.ledgers[0]?.id; }
function quickAddForm(){
  const sel = defaultLedgerId();
  return `<form class="qa" id="qaForm" autocomplete="off" novalidate>
    <div class="field"><label for="qaLedger">Register</label><select class="input" id="qaLedger" name="ledger_id">${S.ledgers.map(l => `<option value="${esc(l.id)}" ${l.id===sel?'selected':''}>${esc(l.name)}</option>`).join('')}</select></div>
    <div class="field ac"><label for="qaDesc">Description</label><input class="input" id="qaDesc" name="description" placeholder="What was it for?" maxlength="500"><div class="ac-list"></div></div>
    <div class="row2">
      <div class="field"><label for="qaAmt">Amount</label><input class="input money" id="qaAmt" name="amount" inputmode="decimal" placeholder="0"></div>
      <div class="field"><label for="qaDate">Date</label><input class="input" type="date" id="qaDate" name="date" value="${defaultDate()}"></div>
    </div>
    <div class="amount-preview" id="qaPrev"></div>
    <div class="field"><label for="qaNote">Note (optional)</label><textarea class="input" id="qaNote" name="note" rows="2" maxlength="1000" placeholder="Not printed in reports"></textarea></div>
    <div class="qa-foot"><button type="button" class="btn plain sm" data-action="qa-more">More details…</button><button class="btn primary" type="submit">${I.plus} Add</button></div>
  </form>`;
}
function bindQuickAdd(){
  const f = $('#qaForm'); if (!f) return;
  const desc = $('#qaDesc'), amt = $('#qaAmt'), led = $('#qaLedger');
  let picked = null;
  attachAC(desc, async q => suggestionsFor(led.value, q), it => { picked = it; if (!amt.value && it.amount) amt.placeholder = nf.format(it.amount); amt.focus(); });
  getMeta(led.value).catch(() => {});
  led.onchange = () => { rememberLedger(led.value); getMeta(led.value).catch(() => {}); };
  amt.oninput = () => { const v = parseAmount(amt.value); amt.classList.toggle('invalid', Number.isNaN(v)); $('#qaPrev').textContent = v != null && !Number.isNaN(v) && /[+\-*/x×]/.test(amt.value) ? `= ${money(v)}` : ''; };
  let busy = false;
  f.onsubmit = async e => {
    e.preventDefault();
    if (busy) return;                       // a second Enter while saving must not add a duplicate
    const description = desc.value.trim(); const amount = parseAmount(amt.value); const note = $('#qaNote').value.trim();
    if (!description){ desc.classList.add('invalid'); desc.focus(); toast({text:'Add a description', err:true}); return; }
    if (note.length > 1000){ toast({text:'Note must be 1000 characters or fewer', err:true}); return; }
    if (amount == null || Number.isNaN(amount) || amount < 0){ amt.classList.add('invalid'); amt.focus(); toast({text:'Enter a valid amount', err:true}); return; }
    const meta = S.meta[led.value];
    const hit = picked && picked.label === description ? picked : meta?.suggestions.find(s => s.description.toLowerCase() === description.toLowerCase());
    const pc = hit ? parseCat(hit.category ? hit.category + (hit.subcategory ? ' › ' + hit.subcategory : '') : '') : {category: suggestCat(description, led.value), subcategory: ''};
    const body = {ledger_id: led.value, date: $('#qaDate').value || today(), description, note, amount, category: pc.category, subcategory: pc.subcategory, qty: 1, voucher: '', direction: 'expense'};
    const handoff = f._expenseDraft;
    busy = true;
    try {
      if (await saveExpense(body, null, {stay: true})){
        if (handoff && store.get('draft', null)?.at === handoff.at) store.set('draft', null);
        setLastDate(body.date);
      }
    } finally { busy = false; }
  };
  [desc, amt].forEach(x => x.addEventListener('input', () => x.classList.remove('invalid')));
}

/* ---------- Needs Attention overview (uses existing per-register review) ---------- */
async function viewAttention(){
  await loadLedgers();
  // QP3: show what actually needs review per register, so the owner knows where to go first.
  const counts = {};
  await Promise.all(S.ledgers.map(async l => {
    try {
      const r = await api('needs-attention?ledger=' + encodeURIComponent(l.id));
      counts[l.id] = (r.items || []).length + (r.documents || []).length + (r.conflicts || []).length;
    } catch(e){ counts[l.id] = null; }
  }));
  const countChip = id => counts[id] == null ? '' : counts[id] === 0
    ? `<span class="chip qp-attention-count ok">${I.check} All clear</span>`
    : `<span class="chip qp-attention-count warn">${nf.format(counts[id])} to review</span>`;
  return `<div class="qp-attention-page">
    <div class="page-head qp-attention-heading">
      <div><h1 class="title">Needs Attention</h1>
        <p class="subtitle">Choose a register to review receipts, vouchers and sync conflicts.</p></div>
      <button class="btn" data-go="dashboard">${I.chevL} Overview</button>
    </div>
    <div id="tidyLineAtt"></div>
    <div class="qp-attention-registers">
      ${S.ledgers.length ? S.ledgers.map(l => `<article class="card qp-attention-register">
        <div class="qp-attention-ledger-type">${l.type === 'plot' ? 'PROJECT REGISTER' : 'GENERAL REGISTER'}</div>
        <h2>${esc(l.name)}</h2><p>${nf.format(l.count || 0)} ${l.count === 1 ? 'entry' : 'entries'} recorded ${countChip(l.id)}</p>
        <button class="btn primary" data-attention-ledger="${esc(l.id)}">${I.alert} Review checks ${I.chevR}</button>
      </article>`).join('') : `<div class="card"><div class="empty"><h3>No registers yet</h3><p>Create a register first, then review entries here.</p></div></div>`}
    </div>
  </div>`;
}
viewAttention.after = () => {
  $$('[data-attention-ledger]').forEach(b => b.onclick = () => openNeedsAttention(b.dataset.attentionLedger));
  K.mountTidyLine && K.mountTidyLine('tidyLineAtt');
};

/* ---------- Registers ---------- */
async function viewRegisters(){
  await loadLedgers();
  const cards = S.ledgers.map(l => `
    <article class="card reg-card" data-ledger="${esc(l.id)}" tabindex="0" role="link" aria-label="${esc(l.name)}">
      <div><span class="tag ${l.type}">${l.type === 'plot' ? 'Project' : 'General'}</span><div class="nm">${esc(l.name)}</div><div class="muted" style="font-size:13px;margin-top:2px">${esc(l.address || ' ')}</div></div>
      <div><div class="metric-label">${l.type === 'plot' ? 'Total project cost' : 'Total expenses'}</div><div class="total money">${money(l.total)}</div></div>
      <div class="foot"><span class="muted" style="font-size:12.5px">${l.count} ${l.count === 1 ? 'entry' : 'entries'}${l.last_date ? ' · last ' + fdateShort(l.last_date) : ''}</span>
        <span class="actions"><button class="icon-btn sm" title="Add expense" aria-label="Add expense to “${esc(l.name)}”" data-add="${esc(l.id)}">${I.plus}</button><button class="icon-btn sm" title="Export Excel" data-xlsx="${esc(l.id)}">${I.table}</button><button class="icon-btn sm" title="Export PDF" data-pdf="${esc(l.id)}">${I.pdf}</button></span></div>
    </article>`).join('');
  return `<div class="page-head"><div><div class="eyebrow">${S.ledgers.length} ${S.ledgers.length === 1 ? 'register' : 'registers'}</div><h1 class="title">Registers</h1><div class="subtitle">A separate book for each plot, project and household.</div></div>
    <div class="actions"><button class="btn primary" data-action="new-register">${I.plus} New Register</button></div></div>
    <div class="reg-grid">${cards}<button class="card reg-card add" data-action="new-register">${I.plus}<span style="font-weight:550">New Register</span></button></div>`;
}

/* ---------- Ledger ---------- */
async function viewLedger(r){
  if (!r.id){ go('registers', null, true); return ''; }
  const [d] = await Promise.all([api('ledger/' + encodeURIComponent(r.id)), S.ledgers.length ? null : loadLedgers()]);
  S.led = d.ledger; S.items = d.items; S.filters = S.filters.ledger === r.id ? S.filters : {ledger: r.id};
  paintSide();
  const l = d.ledger, plot = l.type === 'plot';
  const f = S.filters;
  return `
  <div class="qp-register-page" data-qp-register="2">
  <div class="page-head qp-register-heading">
    <div class="qp-register-identity"><button class="crumb" data-go="registers">${I.chevL} All registers</button><h1 class="title">${esc(l.name)}</h1>${l.address ? `<div class="subtitle">${esc(l.address)}</div>` : ''}</div>
    <div class="actions qp-register-actions">
      ${plot && !K.info.remote ? `<button class="btn" data-go-stock="${esc(S.led.id)}" title="Stock left and each work">Stock</button><button class="btn" data-action="saathi" title="Hisaab Saathi">Books Assistant</button>` : ''}
      <button class="btn" data-action="register-work-menu" aria-haspopup="menu">${plot ? 'Construction' : 'Project'} ${I.chevD}</button>
      <button class="btn hide-m" data-action="register-export-menu" aria-haspopup="menu">${I.down} Export ${I.chevD}</button>
      <button class="btn" data-action="ledger-menu" aria-label="Project tools and more actions">${I.more} Project Tools</button>
      <button class="btn primary" data-action="add">${I.plus} Add Expense <span class="kbd">N</span></button>
    </div>
  </div>
  ${l.is_sample ? K.sampleBanner([{id: l.id, name: l.name, kind: l.is_sample}]) : ''}
  <div class="qp-register-stat-group"><div class="card strip qp-register-strip" id="strip"></div>

  </div>
  ${plot && !K.info.remote ? '<div id="regMatTotals"></div>' : ''}
  <section class="card qp-entries-workspace">
    <div class="qp-entries-heading"><h2>Entries</h2></div>
    <div class="toolbar qp-register-filters">
      <div class="search">${I.search}<input class="input" id="q" type="search" placeholder="Search description, note, date, voucher or amount" value="${esc(f.q || '')}" aria-label="Search entries" title="Search the whole register. Several words: all must match (gera material). Comma: either one (gera, gaira). A number finds that exact amount. For a numeric voucher, use voucher:123."><span class="kbd">/</span></div>
      <div class="range"><input class="input" type="date" id="from" value="${esc(f.from || '')}" aria-label="From date"><span class="faint">–</span><input class="input" type="date" id="to" value="${esc(f.to || '')}" aria-label="To date"></div>
      <select class="input" id="added" aria-label="Entry creation date">${Object.entries(ADDED_LABELS).map(([value,label]) => `<option value="${value}" ${(f.added || '') === value ? 'selected' : ''}>${label}</option>`).join('')}</select>
      <select class="input" id="entryType" aria-label="Entry type"><option value="" ${!f.direction?'selected':''}>All types</option><option value="expense" ${f.direction==='expense'?'selected':''}>Expenses</option><option value="adjustment" ${f.direction==='adjustment'?'selected':''}>Adjustments</option></select>
      <select class="input" id="entrySort" aria-label="Sort entries">${Object.entries(ENTRY_SORTS).map(([value,label]) => `<option value="${value}" ${(f.sort || 'date') === value ? 'selected' : ''}>${label}</option>`).join('')}</select>
      <button class="btn plain sm" id="clearDates" ${f.from || f.to || f.added ? '' : 'hidden'} title="Show matches from all dates, keeping your search">Clear date filters</button>
      <button class="btn plain sm" id="clearF" ${f.q || f.from || f.to || f.added || f.direction ? '' : 'hidden'}>Clear all</button>
      ${!K.info.remote ? '<button type="button" class="btn plain sm" id="savedFilters">Saved filters</button>' : ''}
      <span class="spacer"></span><span class="faint" id="count" style="font-size:12.5px"></span>
    </div>
    <form class="quick qp-register-quick" id="quick" autocomplete="off" novalidate aria-label="Quick entry">
      <span class="quick-label">${I.plus}<span>Quick entry</span><span class="kbd">Q</span></span>
      <input class="input" type="date" id="qkDate" value="${esc(defaultDate())}" aria-label="Date">
      ${plot ? `<input class="input qk-v" id="qkVch" placeholder="Voucher" maxlength="60" aria-label="Voucher">` : ''}
      <span class="ac qk-d"><input class="input" id="qkDesc" placeholder="Description" maxlength="500" aria-label="Description"><div class="ac-list"></div></span>
      <span class="qk-c"><input class="input" id="qkCat" placeholder="Category" aria-label="Category"></span>
      ${plot ? `<input class="input qk-q" id="qkQty" placeholder="Qty" aria-label="Quantity (number and optional unit, e.g. 50 bags)" title="Quantity — add a unit to include it in material totals, e.g. 50 bags"><input class="input qk-r money" id="qkRate" inputmode="decimal" placeholder="Rate" aria-label="Rate per unit" title="Qty × Rate fills the amount">` : ''}
      <input class="input qk-a money" id="qkAmt" inputmode="decimal" placeholder="Amount" aria-label="Amount">
      <button class="btn primary sm" aria-label="Add entry">Add</button>
    </form>
    <div id="stageCard"></div>
    <div class="tbl-wrap"><table class="tbl" id="tbl">
      <thead><tr><th>Date</th>${plot ? '<th>Voucher</th>' : ''}<th>Description</th><th>Category</th>${plot ? '<th class="r">Qty</th>' : ''}<th class="st">Status</th><th class="r">Amount</th><th class="r" id="balHead">Balance</th><th class="acts"><span class="sr">Actions</span></th></tr></thead>
      <tbody id="tbody"></tbody><tfoot id="tfoot"></tfoot></table></div>
    <div class="cards-list" id="mlist"></div>
  </section>
  </div>`;
}
viewLedger.after = () => {
  if (!S.led) return;
  paintStrip(); paintTable();
  if (S.led.type === 'plot' && K.mountRegisterMaterialTotals) K.mountRegisterMaterialTotals(S.led.id);
  const upd = () => {
    const f = S.filters;
    Object.assign(f, {q: $('#q').value, from: $('#from').value, to: $('#to').value, added: $('#added').value, direction: $('#entryType').value, sort: $('#entrySort').value});
    $('#clearF').hidden = !(f.q || f.from || f.to || f.added || f.direction);
    $('#clearDates').hidden = !(f.from || f.to || f.added);
    paintTable();
  };
  $('#q').oninput = upd;
  ['from', 'to', 'added', 'entryType', 'entrySort'].forEach(id => { $('#' + id).onchange = upd; });
  $('#clearDates').onclick = () => { $('#from').value = $('#to').value = $('#added').value = ''; upd(); };
  $('#clearF').onclick = () => { $('#q').value = $('#from').value = $('#to').value = $('#added').value = $('#entryType').value = ''; upd(); };
  $('#savedFilters')?.addEventListener('click', () => openSavedFilters(S.led.id, S.filters, preset => {
    for (const [key,id] of Object.entries(REGISTER_FILTER_INPUTS)) $('#' + id).value = preset[key];
    upd();
  }));
  bindTable(); bindQuick();
  $('#tbody').addEventListener('click', e => { const v = e.target.closest('[data-vfilter]'); if (v){ const vf = v.dataset.vfilter; $('#q').value = /^[\d,.\s]+$/.test(vf) ? 'voucher:' + vf : vf; upd(); } });   // a numeric voucher chip searches the voucher, not an amount
  if (S.highlight){ const tr = $(`tr[data-id="${CSS.escape(S.highlight)}"]`); if (tr){ tr.scrollIntoView({block:'center'}); tr.classList.add('flash'); } S.highlight = null; }
};
const REGISTER_FILTER_INPUTS = {q:'q',from:'from',to:'to',added:'added',direction:'entryType',sort:'entrySort'};

function readSavedFilters(ledger){
  const saved = store.get('saved_filters.' + ledger, []);
  if (!Array.isArray(saved)) return [];
  const validDate = value => {
    if (value === '') return true;
    if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const date = new Date(value + 'T00:00:00Z');
    return !Number.isNaN(date.valueOf()) && date.toISOString().slice(0,10) === value;
  };
  return saved.filter(item => {
    const f = item?.filters;
    return typeof item?.name === 'string' && item.name.trim() && item.name.length <= 80 &&
      f && typeof f.q === 'string' && validDate(f.from) && validDate(f.to) &&
      Object.hasOwn(ADDED_LABELS,f.added) && ['', 'expense','adjustment'].includes(f.direction) &&
      Object.hasOwn(ENTRY_SORTS,f.sort);
  });
}

function openSavedFilters(ledger, active, apply){
  let presets = readSavedFilters(ledger);
  const sheet = openSheet(`<div class="sheet qp-saved-filter-sheet" role="dialog" aria-modal="true" aria-labelledby="savedFilterTitle">
    <div class="sheet-head"><h2 id="savedFilterTitle">Saved filters</h2><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body">
      <div class="field"><label for="savedFilterSelect">Filter for this register</label><select class="input" id="savedFilterSelect"></select></div>
      <div class="actions">
        <button type="button" class="btn" id="savedFilterLoad">Load</button>
        <button type="button" class="btn plain" id="savedFilterDelete">Delete</button>
      </div>
      <div class="field"><label for="savedFilterName">Filter name</label><input class="input" id="savedFilterName" maxlength="80" autocomplete="off"></div>
      <p class="hint" id="savedFilterStatus" role="status"></p>
    </div>
    <div class="sheet-foot">
      <button type="button" class="btn" data-close>Close</button><span class="spacer"></span>
      <button type="button" class="btn" id="savedFilterRename">Rename</button>
      <button type="button" class="btn primary" id="savedFilterSave">Save current filters</button>
    </div>
  </div>`);
  const find = id => $('#' + id, sheet);
  const select = find('savedFilterSelect'), name = find('savedFilterName'), status = find('savedFilterStatus');
  const load = find('savedFilterLoad'), remove = find('savedFilterDelete'), rename = find('savedFilterRename');
  const selectedIndex = () => select.value === '' ? -1 : Number(select.value);
  const selectionChanged = () => {
    const index = selectedIndex();
    name.value = index < 0 ? '' : presets[index].name;
    load.disabled = remove.disabled = rename.disabled = index < 0;
    status.textContent = '';
  };
  const refresh = (index = -1) => {
    select.replaceChildren(new Option(presets.length ? 'Choose a saved filter' : 'No saved filters yet',''));
    presets.forEach((preset,i) => select.add(new Option(preset.name,String(i))));
    select.disabled = !presets.length;
    select.value = index < 0 ? '' : String(index);
    selectionChanged();
  };
  const write = (next,index,message) => {
    try { localStorage.setItem('kb.saved_filters.' + ledger, JSON.stringify(next)); }
    catch { status.textContent = 'Could not save filters in this browser.'; return; }
    presets = next;
    refresh(index);
    status.textContent = message;
  };
  const uniqueName = (except = -1) => {
    const label = name.value.trim();
    if (!label){ status.textContent = 'Enter a name for the filter.'; name.focus(); return ''; }
    if (presets.some((p,i) => i !== except && p.name.toLowerCase() === label.toLowerCase())){
      status.textContent = 'A filter with this name already exists.';
      name.focus();
      return '';
    }
    return label;
  };
  select.onchange = selectionChanged;
  find('savedFilterSave').onclick = () => {
    const label = uniqueName();
    if (!label) return;
    const filters = Object.fromEntries(Object.keys(REGISTER_FILTER_INPUTS).map(key => [key,active[key] || (key === 'sort' ? 'date' : '')]));
    write([...presets,{name:label,filters}],presets.length,'Filter saved');
  };
  load.onclick = () => {
    const index = selectedIndex();
    if (index < 0 || S.led?.id !== ledger) return;
    apply(presets[index].filters);
    closeSheet();
  };
  rename.onclick = () => {
    const index = selectedIndex();
    if (index < 0) return;
    const label = uniqueName(index);
    if (!label) return;
    write(presets.map((p,i) => i === index ? {...p,name:label} : p),index,'Filter renamed');
  };
  remove.onclick = () => {
    const index = selectedIndex();
    if (index >= 0 && confirm('Delete saved filter “' + presets[index].name + '”?')){
      write(presets.filter((_,i) => i !== index),-1,'Filter deleted');
      name.focus();
    }
  };
  refresh();
  (select.disabled ? name : select).focus({preventScroll:true});
}

function bindQuick(){
  const f = $('#quick'); if (!f) return;
  const L = S.led, plot = L.type === 'plot', q = id => $('#' + id, f);
  const isCurrentQuickEntry = () => {
    const current = route();
    return f.isConnected && current.view === 'ledger' && current.id === L.id;
  };
  const reviewedQuickAmounts=new Set();
  let catTouched = false, amtTouched = false, voucherTouched = false;
  q('qkVch')?.addEventListener('input', () => { voucherTouched = true; });
  getMeta(L.id).then(m => {
    if (!plot || voucherTouched || !isCurrentQuickEntry()) return;
    // A week's entries share one date and voucher: same date as the last entry -> its voucher; a new date -> the next number.
    if (!q('qkVch').value) q('qkVch').value = (m.last?.voucher && m.last.date === q('qkDate').value) ? m.last.voucher : (m.next_voucher || '');
  }).catch(() => {});
  q('qkDate')?.addEventListener('change', () => {   // a new date picks its voucher again, unless one was typed
    if (!plot || voucherTouched) return;
    getMeta(L.id).then(m => {
      if (voucherTouched || !isCurrentQuickEntry()) return;
      q('qkVch').value = (m.last?.voucher && m.last.date === q('qkDate').value) ? m.last.voucher : (m.next_voucher || '');
    }).catch(() => {});
  });
  const picker = attachCatPicker(q('qkCat'), () => L.id, () => { catTouched = true; (plot ? q('qkQty') : q('qkAmt')).focus(); });
  attachAC(q('qkDesc'), qq => suggestionsFor(L.id, qq), it => {
    if (!catTouched) q('qkCat').value = it.category || '';
    if (plot && it.rate && !q('qkRate').value) q('qkRate').placeholder = nf.format(it.rate);
    if (it.amount && !q('qkAmt').value) q('qkAmt').placeholder = nf.format(it.amount);
    q('qkAmt').focus();
  });
  q('qkDesc').addEventListener('change', () => { if (!catTouched && !q('qkCat').value) q('qkCat').placeholder = suggestCat(q('qkDesc').value, L.id); });
  q('qkCat').addEventListener('input', () => catTouched = true);
  const calc = () => { if (!plot || amtTouched) return; const qt = parseQty(q('qkQty').value).qty, rt = parseRate(q('qkRate').value);
    q('qkAmt').value = qt > 0 && rt !== null && rt >= 0 ? String(Math.round(qt * rt)) : ''; };
  if (plot){ q('qkQty').addEventListener('input', calc); q('qkRate').addEventListener('input', calc); }
  q('qkAmt').addEventListener('input', () => { amtTouched = !!q('qkAmt').value; });
  f.addEventListener('keydown', e => {
    if (e.key === 'Escape'){ e.target.blur(); return; }
    if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey && enterNext() && e.target.id !== 'qkAmt' && e.target.tagName === 'INPUT'){
      e.preventDefault(); const ins = $$('input', f).filter(x => x.offsetParent !== null); const n = ins[ins.indexOf(e.target) + 1]; (n || q('qkAmt')).focus();
    }
  });
  let busy = false;
  f.onsubmit = async e => {
    e.preventDefault();
    if (busy) return;                       // a second Enter while saving must not add a duplicate
    const description = q('qkDesc').value.trim(), amount = parseAmount(q('qkAmt').value);
    if (!description){ q('qkDesc').classList.add('invalid'); q('qkDesc').focus(); return; }
    if (amount == null || Number.isNaN(amount) || amount < 0){ q('qkAmt').classList.add('invalid'); q('qkAmt').focus(); toast({text:'Enter an amount (or Qty and Rate)', err: true}); return; }
    if (!picker.valid()){ q('qkCat').focus(); toast({text:'Choose a category from your list', err: true}); return; }
    const pc = parseCat(q('qkCat').value.trim() || (q('qkCat').placeholder !== 'Category' ? q('qkCat').placeholder : suggestCat(description, L.id)));
    const rate = plot ? parseRate(q('qkRate').value) : null;
    const pq=plot?parseQty(q('qkQty').value):{qty:1,unit:'',bad:false};
    if(pq.bad){q('qkQty').focus();toast({text:'Enter a positive quantity, optionally with a unit',err:true});return;}
    if(rate!==null&&(!Number.isFinite(rate)||rate<0)){q('qkRate').focus();toast({text:'Enter a valid non-negative rate, or leave it blank',err:true});return;}
    const body = {ledger_id: L.id, date: q('qkDate').value || today(), voucher: plot ? q('qkVch').value.trim() : '', description, category: pc.category, subcategory: pc.subcategory, qty: plot ? (pq.qty || 1) : 1, unit: plot ? pq.unit : '', rate, amount, direction: 'expense'};
    busy = true;
    try {
      if(!KBRateBasis.reviewAmount(body.qty,body.rate,1,body.amount,reviewedQuickAmounts,money))return;
      const r = await saveWithDuplicateReview('expenses', 'POST', body);
      if (!r) return;
      setLastDate(body.date); invalidate(L.id);
      toast({text: 'Added', sub: `${description} · ${money(amount)}`, action: 'Undo', onAction: async () => { await api('expense/' + r.id, {method:'DELETE'}); invalidate(L.id); render(); }});
      loadLedgers().catch(() => {});
      if (!isCurrentQuickEntry()) return;
      const d = await api('ledger/' + encodeURIComponent(L.id));
      if (!isCurrentQuickEntry()) return;
      S.items = d.items; S.led = d.ledger;
      paintStrip(); paintTable();
      const tr = $(`tr[data-id="${CSS.escape(r.id)}"]`); if (tr){ tr.classList.add('flash'); tr.scrollIntoView({block:'nearest'}); }
      q('qkDesc').value = ''; q('qkAmt').value = ''; q('qkAmt').placeholder = 'Amount'; q('qkCat').value = ''; q('qkCat').placeholder = 'Category';
      if (plot){ q('qkQty').value = ''; q('qkRate').value = ''; q('qkRate').placeholder = 'Rate'; }
      catTouched = false; amtTouched = false;
      q('qkDesc').focus();
    } catch(err){ toast({text: err.message, err: true}); }
    finally { busy = false; }
  };
  ['qkDesc','qkAmt'].forEach(id => q(id).addEventListener('input', () => q(id).classList.remove('invalid')));
}
function paintStrip(){
  const l = S.led, plot = l.type === 'plot';
  const exp = S.items.reduce((a, x) => a + signed(x), 0);
  // An entry linked to a supplier bill is tracked by the bill's own paid/remaining
  // figures; a marker left on it (older data or an API edit) must not count here too.
  const unpaidTotal = S.items.filter(x => x.unpaid && x.direction === 'expense' && !x.pay).reduce((a, x) => a + x.amount, 0);
  const unpaidStrip = unpaidTotal ? `<div><div class="metric-label">Unpaid</div><div class="metric warn money">${money(unpaidTotal)}</div></div>` : '';
  if (plot){
    // QP3: one summary row for a plot (it used to repeat the same story in two rows of 7 tiles).
    const fees = S.items.filter(x => x.plot_acquisition).reduce((a, x) => a + signed(x), 0);
    $('#strip').innerHTML = `
      <div><div class="metric-label">Total project cost</div><div class="metric accent money">${money(+l.opening + exp)}</div></div>
      <div><div class="metric-label">Plot acquisition</div><div class="metric money">${money(+l.opening + fees)}</div><div class="metric-sub">Price ${money(l.opening)} + fees ${money(fees)}</div></div>
      <div><div class="metric-label">Construction &amp; other</div><div class="metric money">${money(exp - fees)}</div></div>
      ${unpaidStrip}
      <div><div class="metric-label">Entries</div><div class="metric">${nf.format(S.items.length)}</div></div>`;
    return;
  }
  $('#strip').innerHTML = `
    <div><div class="metric-label">Opening balance</div><div class="metric money">${money(l.opening)}</div></div>
    <div><div class="metric-label">Expenses</div><div class="metric money">${money(exp)}</div></div>
    <div><div class="metric-label">Total</div><div class="metric accent money">${money(+l.opening + exp)}</div></div>
    ${unpaidStrip}
    <div><div class="metric-label">Entries</div><div class="metric">${nf.format(S.items.length)}</div></div>`;
  }
/* Keep register filters in step with store.search_matcher for exports. */
const AMOUNT_QUERY = String.raw`(?:rs\.?\s*)?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?`;
function amountKey(raw){
  const [mantissa, exponent = '0'] = String(raw).split('e');
  const [whole, fraction = ''] = mantissa.split('.');
  const digits = (whole + fraction).replace(/^0+/, '');
  const significant = digits.replace(/0+$/, '');
  return significant ? significant + ':' + (+exponent - fraction.length + digits.length - significant.length) : '0';
}
function searchMatcher(raw){
  const q = String(raw || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const parts = new RegExp(String.raw`\s*(${AMOUNT_QUERY}(?=\s*(?:[,|]|$))|[^,|]+)`, 'g');
  const alts = Array.from(q.matchAll(parts), m => m[1].trim()).filter(Boolean);
  if (!alts.length) return () => true;
  const numeric = new RegExp('^' + AMOUNT_QUERY + '$');
  const tests = alts.map(a => {
    if (numeric.test(a)){
      const key = amountKey(a.replace(/^rs\.?\s*/, '').replace(/,/g, ''));
      return x => amountKey(x.amount) === key;
    }
    if (a.startsWith('voucher:')){
      const voucher = a.slice(8).trim();
      return x => String(x.voucher || '').trim().toLowerCase() === voucher;
    }
    const words = a.split(' ');
    return (x, t) => words.every(w => t.includes(w));
  });
  return x => {
    const t = [x.description, x.note, x.voucher, x.category, x.subcategory, x.date, dmy(x.date), ...Object.values(x.supplier || {})].join(' ').toLowerCase();
    return tests.some(f => f(x, t));
  };
}
const ADDED_LABELS = {'': 'All Entries', today: 'Today Added', yesterday: 'Yesterday Added', week: 'Last 7 Days Added'};
const ENTRY_SORTS = {date: 'Expense Date', recent: 'Recently Added First', high: 'Amount: Highest First', low: 'Amount: Lowest First'};
function entryTimestamp(raw){
  if (typeof raw !== 'string' || !/^\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)?$/.test(raw)) return NaN;
  const day = new Date(raw.slice(0, 10) + 'T00:00:00Z');
  if (!Number.isFinite(+day) || day.toISOString().slice(0, 10) !== raw.slice(0, 10)) return NaN;
  // SQLite CURRENT_TIMESTAMP uses UTC. Existing Android and edit timestamps use local wall time.
  const sqlite = raw[10] === ' ' && !/(?:Z|[+-]\d\d:\d\d)$/.test(raw);
  if (+raw.slice(11, 13) > 23) return NaN;
  return Date.parse(raw.replace(' ', 'T') + (sqlite ? 'Z' : ''));
}
function entryTimestampLabel(raw){
  const value = entryTimestamp(raw);
  return Number.isFinite(value) ? new Date(value).toLocaleString() : 'Unknown';
}
function addedBounds(filter, now = new Date()){
  const day = now.getDate();
  const start = new Date(now.getFullYear(), now.getMonth(), day - ({today: 0, yesterday: 1, week: 6}[filter]));
  const end = new Date(now.getFullYear(), now.getMonth(), day + (filter === 'yesterday' ? 0 : 1));
  return [+start, +end];
}
function visibleRows(){
  const l = S.led, f = S.filters, m = searchMatcher(f.q);
  const [start, end] = f.added ? addedBounds(f.added) : [0, 0];
  let run = +l.opening; const out = [];
  for (const x of S.items){
    run += signed(x);
    if ((f.from && x.date < f.from) || (f.to && x.date > f.to) || (f.direction && x.direction !== f.direction) || !m(x)) continue;
    const created = f.added || f.sort === 'recent' ? entryTimestamp(x.created_at) : NaN;
    if (f.added && !(created >= start && created < end)) continue;
    out.push({...x, running: run, created});
  }
  if (f.sort === 'recent') out.sort((a, b) => (Number.isFinite(b.created) ? b.created : -Infinity) - (Number.isFinite(a.created) ? a.created : -Infinity));
  if (f.sort === 'high') out.sort((a, b) => b.amount - a.amount);
  if (f.sort === 'low') out.sort((a, b) => a.amount - b.amount);
  return out;
}
// Status pill per entry (owner 2026-12-09, FreshBooks-like tables). Every register entry is money paid out;
// a part payment of a supplier bill (udhaar) and an adjustment get their own pill.
function statusPill(x){
  if (x.direction === 'adjustment') return '<span class="pill neutral" title="Subtracts from the register total">Adjustment</span>';
  if (x.pay === 'partial') return '<span class="pill warn" title="Part of a supplier bill; the rest is still owed (see Payables)">Part paid</span>';
  if (x.pay === 'needs_review') return '<span class="pill bad" title="The supplier bill for this payment needs a check (see Payables)">Check bill</span>';
  if (x.unpaid && !x.pay) return '<span class="pill warn" title="Amount not yet paid to supplier">Unpaid</span>';
  return '<span class="pill ok">Paid</span>';
}
function filteredQtySummary(rows){
  const normUnit = u => {
    const k = String(u || '').trim().toLowerCase();
    if (/^(bags?|bori|boriyan)$/.test(k)) return 'bag';
    if (/^(tons?|tonnes?)$/.test(k)) return 'ton';
    if (/^kgs?$/.test(k)) return 'kg';
    if (/^(dumpers?|dumpar)$/.test(k)) return 'dumper';
    if (/^(bouzers?|bowsers?|bozers?|tankers?)$/.test(k)) return 'bowser';
    if (/^(bricks?|eent|eint)$/.test(k)) return 'brick';
    if (/^(trolleys?|trolly)$/.test(k)) return 'trolley';
    if (/^trucks?$/.test(k)) return 'truck';
    if (/^(pcs?|pieces?)$/.test(k)) return 'pc';
    if (/^rolls?$/.test(k)) return 'roll';
    if (/^box(es)?$/.test(k)) return 'box';
    return k;
  };
  const inferUnit = text => {
    const s = ' ' + String(text || '').toLowerCase() + ' ';
    if (/\b(bouzer|bowser|bozer|tanker)s?\b/.test(s)) return 'bowser';
    if (/\b(bricks?|eent|eint)\b/.test(s)) return 'brick';
    if (/\b(cement|siment|semint)\b/.test(s)) return 'bag';
    if (/\b(rait|sand|crush|bajri|gravel|gera|gaira)\b/.test(s)) return 'dumper';
    if (/\b(steel|sariya|saria|sarya|rebar|binding wire|wire|taar)\b/.test(s)) return 'kg';
    return '';
  };
  const descQtyRe = /(\d+(?:\.\d+)?)\s*(bags?|boriyan|bori|dumpers?|dumpar|tons?|tonne|kgs?|bricks?|eent|trolleys?|trolly|trucks?|bouzers?|bowsers?|bozers?|tankers?)\b/i;
  const totals = new Map();
  for (const x of rows){
    if (x.direction === 'adjustment') continue;
    let q = Number(x.qty || 0), u = normUnit(x.unit);
    const desc = `${x.description || ''} ${x.subcategory || ''}`;
    if (!u){
      const m = descQtyRe.exec(x.description || '');
      if (m){ u = normUnit(m[2]); if (!(q > 1)) q = Number(m[1]); }
      else if (q > 1){ u = inferUnit(desc); }
      else if (/\b(bouzer|bowser|bozer|tanker)s?\b/i.test(x.description || '')){ u = 'bowser'; q = q > 0 ? q : 1; }
    }
    if (u && q > 0) totals.set(u, (totals.get(u) || 0) + q);
  }
  if (!totals.size) return '';
  return [...totals.entries()].sort((a, b) => b[1] - a[1]).slice(0, 3)
    .map(([u, v]) => `${(Math.round(v * 1000) / 1000).toLocaleString('en-US', {maximumFractionDigits: 3})} ${u}`).join(' + ');
}
function paintTable(){
  const l = S.led, plot = l.type === 'plot', all = visibleRows(), f = S.filters;
  const filtered = !!(f.q || f.from || f.to || f.added || f.direction);
  const sorted = f.sort && f.sort !== 'date';
  const balHead = $('#balHead');
  if (balHead){ balHead.textContent = sorted ? 'Balance (by date)' : 'Balance'; balHead.title = sorted ? 'Running balance in date order, not in this sort order' : ''; }
  const cols = plot ? 9 : 7;
  // Very long books: render the most recent 1,000 rows first (fast), earlier rows on request.
  const hidden = !S.showAll && all.length > 1500 ? all.length - 1000 : 0;
  const rows = hidden ? (sorted ? all.slice(0, 1000) : all.slice(hidden)) : all;
  const more = hidden ? `<tr class="more-row"><td colspan="${cols}"><button class="btn plain sm" data-action="show-all">Show ${nf.format(hidden)} more entries</button></td></tr>` : '';
  const opening = !sorted && !filtered && !hidden && +l.opening ? `<tr class="opening"><td class="date">—</td>${plot ? '<td></td>' : ''}<td class="desc"><i>${plot ? 'Plot purchase (opening)' : 'Opening balance'}</i></td><td></td>${plot ? '<td></td>' : ''}<td class="st"></td><td class="r"></td><td class="r bal money">${nf.format(l.opening)}</td><td></td></tr>` : '';
  $('#tbody').innerHTML = rows.length || opening ? more + opening + rows.map(x => `
    <tr tabindex="0" data-id="${esc(x.id)}">
      <td class="date edit" data-f="date">${fdate(x.date)}</td>
      ${plot ? `<td class="vch edit" data-f="voucher">${x.voucher ? `<span class="vchip" data-vfilter="${esc(x.voucher)}" title="Show voucher ${esc(x.voucher)}">${esc(x.voucher)}</span>` : '<span class="faint">—</span>'}</td>` : ''}
      <td class="desc edit" data-f="description">${esc(x.description)}${x.att ? `<button type="button" class="att-clip" data-att="${esc(x.id)}" title="${x.att} bill${x.att > 1 ? 's' : ''} / receipt${x.att > 1 ? 's' : ''} — click to view" aria-label="View ${x.att} attachment${x.att > 1 ? 's' : ''}">${I.clip}${x.att > 1 ? `<span>${x.att}</span>` : ''}</button>` : ''}</td>
      <td class="cat edit" data-f="category">${esc(x.category)}${x.subcategory ? `<span class="sub"> · ${esc(x.subcategory)}</span>` : ''}</td>
      ${plot ? `<td class="r num edit sel-c ${K.selHas && K.selHas(x.id, 'qty') ? 'sel' : ''}" data-f="qty" data-sel="qty">${qtyFmt(x.qty)}${x.unit ? `<span class="unit"> ${esc(x.unit)}</span>` : ''}</td>` : ''}
      <td class="st">${statusPill(x)}</td>
      <td class="r amt edit sel-c ${x.direction==='adjustment'?'adj':''} ${K.selHas && K.selHas(x.id, 'amt') ? 'sel' : ''}" data-f="amount" data-sel="amt">${x.direction==='adjustment'?'−':''}${nf.format(x.amount)}</td>
      <td class="r bal" title="${sorted ? 'Running balance in date order, not in this sort order' : ''}">${nf.format(x.running)}</td>
      <td class="acts"><span class="wrap"><button class="btn plain sm" data-preview="${esc(x.id)}">Preview</button><button class="icon-btn sm" data-edit="${esc(x.id)}" aria-label="Edit" title="Edit (Enter)">${I.pencil}</button><button class="icon-btn sm" data-rowmenu="${esc(x.id)}" aria-label="More actions">${I.more}</button></span></td>
    </tr>`).join('')
    : `<tr><td colspan="${cols}">${filtered ? emptyState(I.search, 'No matching entries', 'Check the expense date and entry creation filters, or try another search.') : emptyState(I.wallet, 'No expenses yet', 'Add the first expense to this register.', `<button class="btn primary" data-action="add">${I.plus} Add Expense</button>`)}</td></tr>`;
  const sub = all.reduce((a, x) => a + signed(x), 0);
  const qtyText = filtered ? filteredQtySummary(all) : '';
  const matchingIds = new Set(all.map(row => row.id));
  const lastId = S.items.findLast(row => matchingIds.has(row.id))?.id;
  const last = all.find(row => row.id === lastId)?.running ?? +l.opening;
  const footLeft = `${filtered ? `Filtered total · ${nf.format(all.length)} of ${nf.format(S.items.length)} entries` : 'Total'} <button type="button" class="btn plain sm foot-sel" data-action="select-all" title="Select every amount ${filtered ? 'shown by this filter' : 'in this register'} (Ctrl+A)">Select all</button>`;
  $('#tfoot').innerHTML = rows.length ? `<tr>${plot && qtyText ? `<td colspan="4">${footLeft}</td><td class="r num"><b>${esc(qtyText)}</b></td><td></td>` : `<td colspan="${plot ? 6 : 4}">${footLeft}</td>`}<td class="r money">${nf.format(sub)}</td><td class="r money">${nf.format(last)}</td><td></td></tr>` : '';
  const hiddenMatches = f.q && (f.from || f.to || f.added) ? S.items.filter(searchMatcher(f.q)).length - all.length : 0;
  K.paintStageCard?.();   // stagesearch.js: a stage or sub-stage name shows that stage's materials and cost
  $('#count').textContent = filtered ? `${nf.format(all.length)} of ${nf.format(S.items.length)} entries${qtyText ? ` · ${qtyText}` : ''} · ${money(sub)}` : `${nf.format(S.items.length)} entries`;
  if (f.from || f.to || f.added){
    const active = [f.from && `from ${fdate(f.from)}`, f.to && `to ${fdate(f.to)}`, f.added && ADDED_LABELS[f.added]].filter(Boolean);
    $('#count').textContent += ` · Active: ${active.join(', ')}`;
  }
  if (hiddenMatches) $('#count').textContent += ` · ${nf.format(hiddenMatches)} hidden by filters`;
  const mShow = S.mShow || 300, mRows = sorted ? rows.slice(0, mShow) : rows.slice(-mShow).reverse();
  $('#mlist').innerHTML = rows.length ? `<div class="list ${K.selMode ? 'selmode' : ''}" style="padding:4px 0">${mRows.map(x => `
    <button class="m-row ${K.selHas && K.selHas(x.id, 'amt') ? 'sel' : ''}" data-edit="${esc(x.id)}" data-mid="${esc(x.id)}"><div class="main"><div class="t">${esc(x.description)}</div><div class="s">${fdate(x.date)}${x.voucher ? ' · ' + esc(x.voucher) : ''} · ${esc(x.category)}${x.att ? ` · <span class="att-clip m" role="button" tabindex="0" data-att="${esc(x.id)}" aria-label="View ${x.att} attachment${x.att > 1 ? 's' : ''}">${I.clip}${x.att}</span>` : ''}</div></div>
    <div class="end"><div class="${x.direction==='adjustment'?'adj':''}" style="font-weight:600">${x.direction==='adjustment'?'−':''}${money(x.amount)}</div><div class="b">${money(x.running)}</div></div></button>`).join('')}</div>${rows.length > mShow ? `<div class="m-more"><button type="button" class="btn sm" data-action="m-more">Show ${nf.format(Math.min(500, rows.length - mShow))} earlier entries</button><div class="faint">${nf.format(rows.length - mShow)} more · or search to find an older entry</div></div>` : ''}`
    : (filtered ? emptyState(I.search, 'No matching entries', 'Check the expense date and entry creation filters, or try another search.') : emptyState(I.wallet, 'No expenses yet', 'Tap + to add the first expense.'));
}
function bindTable(){
  const tb = $('#tbody');
  tb.addEventListener('dblclick', e => { if (e.target.closest('.att-clip')) return; const td = e.target.closest('td.edit'); if (td){ K.selClear && K.selClear(); inlineEdit(td); } });
  tb.addEventListener('keydown', e => {
    const tr = e.target.closest('tr[data-id]'); if (!tr || e.target !== tr) return;
    if (e.key === 'Enter'){ e.preventDefault(); openExpense({item: itemById(tr.dataset.id)}); }
    else if (e.key === 'Delete' || e.key === 'Backspace'){ e.preventDefault(); const n = tr.nextElementSibling || tr.previousElementSibling; deleteItem(tr.dataset.id); n && n.dataset.id && setTimeout(() => $(`tr[data-id="${CSS.escape(n.dataset.id)}"]`)?.focus(), 30); }
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp'){ e.preventDefault(); const n = e.key === 'ArrowDown' ? tr.nextElementSibling : tr.previousElementSibling; if (n && n.dataset.id) n.focus(); }
    else if (e.key.toLowerCase() === 'd' && !e.ctrlKey && !e.metaKey){ e.preventDefault(); duplicateItem(tr.dataset.id); }
  });
}
const itemById = id => S.items.find(x => x.id === id);

function inlineEdit(td){
  if (td.classList.contains('editing')) return;
  const tr = td.closest('tr'), item = itemById(tr.dataset.id), f = td.dataset.f; if (!item) return;
  const val = f === 'amount' ? String(item.amount) : f === 'qty' ? qtyUnitFmt(item.qty, item.unit) : f === 'category' ? catLabel(item.category, item.subcategory) : (item[f] || '');
  td.classList.add('editing');
  const type = f === 'date' ? 'date' : 'text';
  td.innerHTML = f === 'description' ? `<textarea class="input" rows="1" maxlength="500" aria-label="${f}">${esc(val)}</textarea>`
    : `<input class="input" type="${type}" value="${esc(val)}" ${f === 'amount' ? 'inputmode="decimal"' : ''} aria-label="${f}">`;
  const cpick = f === 'category' ? attachCatPicker(td.querySelector('input'), () => S.led.id) : null;
  const inp = td.querySelector('.input');
  if (f === 'description'){ const fit = () => { inp.style.height = 'auto'; inp.style.height = inp.scrollHeight + 2 + 'px'; }; inp.addEventListener('input', fit); fit(); }
  inp.focus(); inp.select && type === 'text' && inp.select();
  let done = false;
  const finish = async (commit, move) => {
    if (done) return; done = true;
    let nv = inp.value.trim(); if (f === 'description') nv = nv.replace(/\s+/g, ' ');
    if (commit){
      if (f === 'amount'){ nv = parseAmount(nv); if (nv == null || Number.isNaN(nv) || nv < 0){ toast({text:'Enter a valid amount', err:true}); commit = false; } }
      else if (f === 'qty'){ const pq = parseQty(nv); if (!pq.qty){ toast({text:'Quantity should be a number above zero, optionally with a unit — e.g. 50 bags', err:true}); commit = false; } else nv = pq; }
      else if (f === 'description' && !nv){ toast({text:'Description can’t be empty', err:true}); commit = false; }
      else if (f === 'date' && !/^\d{4}-\d{2}-\d{2}$/.test(nv)){ commit = false; }
      else if (f === 'category'){ if (!nv) nv = 'Miscellaneous'; if (cpick && !cpick.valid()){ toast({text:'Choose a category from your list', err:true}); commit = false; } }
    }
    const cur = f === 'amount' ? item.amount : f === 'qty' ? qtyUnitFmt(item.qty, item.unit) : f === 'category' ? catLabel(item.category, item.subcategory) : (item[f] || '');
    const changed = commit && (f === 'qty' ? qtyUnitFmt(nv.qty, nv.unit) : String(nv)) !== String(cur);
    if (changed){
      const upd = f === 'category' ? {...item, ...parseCat(nv)} : f === 'qty' ? {...item, qty: nv.qty, unit: nv.unit} : {...item, [f]: nv};
      try {
        const result = await saveWithDuplicateReview('expense/' + encodeURIComponent(item.id), 'PUT', upd);
        if (!result){ done = false; inp.focus(); return; }
        Object.assign(item, upd);
        if (f === 'category'){ const fresh = (await api('ledger/' + encodeURIComponent(S.led.id))).items.find(x => x.id === item.id); if (fresh) Object.assign(item, fresh); } if (f === 'date'){ const d = await api('ledger/' + encodeURIComponent(S.led.id)); S.items = d.items; } invalidate(S.led.id); toast({text:'Saved'}); }
      catch(e){ linkedErrorToast(e, item); }
    }
    paintTable(); paintStrip(); loadLedgers().catch(() => {});
    const ntr = $(`tr[data-id="${CSS.escape(item.id)}"]`);
    if (ntr){ if (changed) ntr.classList.add('flash');
      if (move){ const cells = $$('td.edit', ntr); const i = cells.findIndex(c => c.dataset.f === f) + move; if (cells[i]) inlineEdit(cells[i]); else ntr.focus(); }
      else ntr.focus(); }
  };
  inp.addEventListener('keydown', e => {
    if (e.key === 'Enter'){ e.preventDefault(); finish(true); }
    else if (e.key === 'Escape'){ e.preventDefault(); e.stopPropagation(); finish(false); }
    else if (e.key === 'Tab'){ e.preventDefault(); finish(true, e.shiftKey ? -1 : 1); }
  });
  inp.addEventListener('blur', () => setTimeout(() => finish(true), 0));
}

/* A Plot purchase in Construction Stock refuses delete and amount/date/quantity edits; the error toast
   then offers "Remove from stock" (construction_stock.js), allowed while none of that stock is used. */
function linkedErrorToast(error, item, after){
  const linked = item?.ledger_id && /construction stock|construction costing/i.test(error.message || '') && K.openUnlinkPurchase && !K.info.remote;
  toast({text: error.message, err:true, ...(linked ? {action: 'Remove from stock', duration: 9000,
    onAction: () => K.openUnlinkPurchase(item.ledger_id, item.id, item, () => { invalidate(item.ledger_id); after ? after() : refreshView(); })} : {})});
}
/* Keep the existing Undo window before committing a single expense deletion. */
function deleteItem(id, item = itemById(id)){
  const ledgerId = item?.ledger_id;
  if (!item || !ledgerId || S.pending.has(id)) return;
  if (item.shared_group && item.shared_group.id && !confirm('This entry is part of a Shared Bill. Deleting it lowers that bill’s total; its other items and the original receipt stay. Continue?')) return;
  const origin = location.href;
  const registerIsVisible = () => {
    const current = route();
    return current.view === 'ledger' && current.id === ledgerId && S.led?.id === ledgerId && !!$('#tbody');
  };
  const removeVisibleRow = () => {
    if (!registerIsVisible()) return -1;
    const index = S.items.findIndex(entry => entry.id === id);
    if (index >= 0){ S.items.splice(index, 1); paintTable(); paintStrip(); }
    return index;
  };
  const index = removeVisibleRow();
  const restoreVisibleRow = () => {
    if (index < 0 || !registerIsVisible() || itemById(id)) return;
    S.items.splice(Math.min(index, S.items.length), 0, item);
    paintTable(); paintStrip();
    $(`tr[data-id="${CSS.escape(id)}"]`)?.classList.add('flash');
  };
  let committing = false;
  const commit = async () => {
    if (!S.pending.has(id) || committing) return;
    committing = true;
    try {
      await api('expense/' + encodeURIComponent(id), {method:'DELETE', keepalive: true});
    } catch(error){
      restoreVisibleRow();
      linkedErrorToast(error, item);
      return;
    } finally { S.pending.delete(id); }
    invalidate(ledgerId);
    if (registerIsVisible()) removeVisibleRow();
    else if (location.href === origin && !sheetOpen()) render();
    loadLedgers().catch(() => {});
    refreshStatus();
  };
  const timer = setTimeout(commit, 5200);
  S.pending.set(id, {commit, timer});
  toast({text: index < 0 ? 'Entry will move to Recently Deleted' : 'Entry removed from register', sub: item.description, action: 'Undo', duration: 5000, onAction(){
    if (!S.pending.has(id) || committing) return;
    clearTimeout(timer);
    S.pending.delete(id);
    restoreVisibleRow();
  }});
}
function flushDeletes(){ for (const [id, p] of S.pending){ clearTimeout(p.timer); p.commit(); } }
window.addEventListener('pagehide', flushDeletes);
async function duplicateItem(id){
  const x = itemById(id); if (!x) return;
  await saveExpense({ledger_id: S.led.id, date: x.date, voucher: x.voucher, description: x.description, note: x.note || '', category: x.category, subcategory: x.subcategory || '', qty: x.qty, rate: x.rate, rate_basis: x.rate_basis, amount: x.amount, discount: x.discount || null, direction: x.direction}, null, {stay: true, label: 'Duplicated'});
}

/* ---------- Expense sheet ---------- */
async function suggestionsFor(ledgerId, q){
  q = q.trim().toLowerCase();
  let m; try { m = await getMeta(ledgerId); } catch(e){ return []; }
  if (!q) return m.suggestions.slice(0, 6).map(s => ({label: s.description, hint: catLabel(s.category, s.subcategory), category: catLabel(s.category, s.subcategory), amount: s.amount, rate: s.rate, q: '', recent: true}));
  const pool = m.suggestions;
  const starts = [], has = [];
  for (const s of pool){ const d = s.description.toLowerCase(); if (d === q) continue; if (d.startsWith(q)) starts.push(s); else if (d.includes(q)) has.push(s); if (starts.length > 7) break; }
  return [...starts, ...has].slice(0, 7).map(s => ({label: s.description, hint: catLabel(s.category, s.subcategory), category: catLabel(s.category, s.subcategory), amount: s.amount, rate: s.rate, q}));
}
function attachAC(input, source, onPick){
  const list = input.parentElement.querySelector('.ac-list');
  let items = [], on = -1, seq = 0;
  const close = () => { list.classList.remove('open'); input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); on = -1; items = []; };
  const draw = () => {
    if (!items.length){ close(); return; }
    list.innerHTML = items.map((it, i) => { const lab = esc(it.label); const qi = it.label.toLowerCase().indexOf(it.q); const hl = qi >= 0 ? esc(it.label.slice(0, qi)) + '<mark>' + esc(it.label.slice(qi, qi + it.q.length)) + '</mark>' + esc(it.label.slice(qi + it.q.length)) : lab;
      return `${i === 0 && it.recent ? '<div class="ac-head">Recent</div>' : ''}<div class="ac-item ${i === on ? 'on' : ''}" data-i="${i}" role="option" id="${lid}-${i}" aria-selected="${i === on}"><span>${hl}</span><span>${esc(it.hint || '')}</span></div>`; }).join('');
    list.classList.add('open'); input.setAttribute('aria-expanded', 'true'); if (on >= 0) input.setAttribute('aria-activedescendant', `${lid}-${on}`);
  };
  const pick = i => { const it = items[i]; if (!it) return; input.value = it.label; close(); onPick && onPick(it); };
  const lid = 'ac-' + Math.random().toString(36).slice(2, 8); list.id = lid; list.setAttribute('role', 'listbox');
  input.setAttribute('autocomplete', 'off'); input.setAttribute('role', 'combobox'); input.setAttribute('aria-autocomplete', 'list'); input.setAttribute('aria-controls', lid); input.setAttribute('aria-expanded', 'false');
  input.addEventListener('input', async () => { const my = ++seq; const r = await source(input.value); if (my !== seq) return; items = r; on = -1; draw(); });
  const showRecent = async () => { if (input.value.trim()) return; const my = ++seq; const r = await source(''); if (my !== seq || document.activeElement !== input || input.value.trim()) return; items = r; on = -1; draw(); };
  input.addEventListener('mousedown', () => { if (document.activeElement === input && !list.classList.contains('open')) showRecent(); else setTimeout(showRecent, 0); });
  input.addEventListener('keydown', e => {
    if (!list.classList.contains('open')){ if (e.key === 'ArrowDown' && !input.value.trim()){ e.preventDefault(); showRecent(); } return; }
    if (e.key === 'ArrowDown'){ e.preventDefault(); on = (on + 1) % items.length; draw(); }
    else if (e.key === 'ArrowUp'){ e.preventDefault(); on = (on - 1 + items.length) % items.length; draw(); }
    else if ((e.key === 'Enter' || e.key === 'Tab') && on >= 0){ e.preventDefault(); e.stopPropagation(); pick(on); }
    else if (e.key === 'Escape'){ e.stopPropagation(); close(); }
  });
  list.addEventListener('mousedown', e => { const el = e.target.closest('.ac-item'); if (el){ e.preventDefault(); pick(+el.dataset.i); } });
  input.addEventListener('blur', () => setTimeout(close, 120));
}

/* ---------- Category picker: searchable, keyboard-first, recent first ----------
   Value format in the box: "Category" or "Category › Subcategory". */
const catLabel = (c, s) => s ? `${c} › ${s}` : (c || '');
const parseCat = v => { const [c, ...rest] = String(v || '').split(/\s*[›>]\s*/); return {category: (c || '').trim(), subcategory: rest.join(' ').trim()}; };
function catOptions(m){
  const out = [];
  for (const t of (m.tree || [])){ out.push({label: t.name, cat: t.name, sub: ''}); for (const sb of t.subs) out.push({label: catLabel(t.name, sb), cat: t.name, sub: sb, child: true}); }
  return out;
}
function attachCatPicker(input, ledgerIdFn, onPick){
  let list = input.parentElement.querySelector('.ac-list.cat');
  if (!list){ list = document.createElement('div'); list.className = 'ac-list cat'; input.parentElement.classList.add('ac'); input.parentElement.appendChild(list); }
  const lid = 'cp-' + Math.random().toString(36).slice(2, 8); list.id = lid; list.setAttribute('role', 'listbox');
  input.setAttribute('role', 'combobox'); input.setAttribute('aria-autocomplete', 'list'); input.setAttribute('aria-controls', lid); input.setAttribute('aria-expanded', 'false'); input.setAttribute('autocomplete', 'off');
  let items = [], on = -1, meta = null;
  const fixed = () => !!(meta && meta.prefs && meta.prefs.entry && meta.prefs.entry.fixed_categories);
  const close = () => { list.classList.remove('open'); input.setAttribute('aria-expanded', 'false'); on = -1; };
  const draw = (q) => {
    if (!items.length){ list.innerHTML = `<div class="ac-empty">${fixed() ? 'Not in your list — add it in Settings › Categories' : 'Press Enter to add “' + esc(input.value) + '” as a new category'}</div>`; list.classList.add('open'); return; }
    list.innerHTML = items.map((it, i) => it.header ? `<div class="ac-head">${esc(it.header)}</div>` : `<div class="ac-item ${it.child ? 'child' : ''} ${i === on ? 'on' : ''}" data-i="${i}" role="option" id="${lid}-${i}" aria-selected="${i === on}"><span>${esc(it.child ? it.sub : it.label)}</span>${it.hint ? `<span>${esc(it.hint)}</span>` : ''}</div>`).join('');
    list.classList.add('open'); input.setAttribute('aria-expanded', 'true');
    if (on >= 0){ input.setAttribute('aria-activedescendant', `${lid}-${on}`); list.querySelector('.on')?.scrollIntoView({block: 'nearest'}); }
  };
  const build = async () => {
    try { meta = await getMeta(ledgerIdFn()); } catch(e){ meta = {tree: []}; }
    const q = input.value.trim().toLowerCase(); const all = catOptions(meta);
    if (!q){
      const rec = (meta.recent_categories || []).map(r => ({label: catLabel(r.category, r.subcategory), cat: r.category, sub: r.subcategory, hint: ''}));
      items = [...(rec.length ? [{header: 'Recent'}, ...rec, {header: 'All categories'}] : []), ...all];
    } else {
      const starts = all.filter(o => o.label.toLowerCase().startsWith(q) || (o.sub && o.sub.toLowerCase().startsWith(q)));
      const has = all.filter(o => !starts.includes(o) && o.label.toLowerCase().includes(q));
      items = [...starts, ...has].slice(0, 30).map(o => ({...o, child: false}));
    }
    on = items.findIndex(it => !it.header && q && it.label.toLowerCase() === q); if (on < 0 && q) on = items.findIndex(it => !it.header);
    draw(q);
  };
  const pick = i => { const it = items[i]; if (!it || it.header) return; input.value = it.label; input.classList.remove('invalid'); close(); input.dataset.picked = '1'; onPick && onPick(it); };
  const move = d => { if (!items.length) return; let i = on; do { i = (i + d + items.length) % items.length; } while (items[i].header && i !== on); on = i; draw(); };
  input.addEventListener('focus', build);
  input.addEventListener('input', () => { delete input.dataset.picked; build(); });
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown'){ e.preventDefault(); if (!list.classList.contains('open')) build(); else move(1); }
    else if (e.key === 'ArrowUp'){ e.preventDefault(); move(-1); }
    else if ((e.key === 'Enter' || e.key === 'Tab') && list.classList.contains('open') && on >= 0 && input.value.trim()){ if (e.key === 'Enter') e.preventDefault(); pick(on); if (e.key === 'Enter') e.stopPropagation(); }
    else if (e.key === 'Escape' && list.classList.contains('open')){ e.stopPropagation(); close(); }
  });
  list.addEventListener('mousedown', e => { const el = e.target.closest('.ac-item'); if (el){ e.preventDefault(); pick(+el.dataset.i); } });
  input.addEventListener('blur', () => setTimeout(close, 150));
  return {
    valid(){ // Fixed Categories Only: the box must match an item in the list
      const v = input.value.trim(); if (!v || !fixed()) return true;
      const ok = catOptions(meta || {}).some(o => o.label.toLowerCase() === v.toLowerCase());
      input.classList.toggle('invalid', !ok); return ok;
    }
  };
}
function suggestCat(desc, lid){
  const m = S.meta[lid]; const kw = m && m.keywords ? m.keywords : KW; const d = ' ' + String(desc || '').toLowerCase() + ' ';
  for (const [c, w] of kw) if (w.some(x => d.includes(x))) return c;
  return 'Miscellaneous';
}
/* "Last used date" is kept only for the same calendar day: after midnight (or the next morning,
   with the app left open) new entries default to today again, never silently to yesterday. */
function setLastDate(d){ S.lastDate = d; S.lastDateOn = today(); }
const defaultDate = () => (K.prefs?.entry?.date_default === 'today' || S.lastDateOn !== today()) ? today() : (S.lastDate || today());
const enterNext = () => K.prefs?.entry?.enter === 'next';
function rememberLedger(id){ store.set('lastLedger', id); if (!K.info.remote && !MOCK){ K.info.local = {...(K.info.local || {}), last_ledger: id}; api('local-state', {method:'POST', body: JSON.stringify({last_ledger: id})}).catch(() => {}); } }

/* ---------- Expense Templates (local to this Windows browser profile) ---------- */
const TEMPLATE_STORE_KEY = 'expense_templates';
const TEMPLATE_LIMIT = 20;
const supplierKeys = ['name','contact','mobile','whatsapp','market','address','notes'];

function normalizeExpenseTemplate(value){
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const field = (input, limit) => typeof input === 'string' ? input.trim().slice(0,limit) : '';
  const number = input => typeof input === 'string' || typeof input === 'number' ? String(input).trim() : '';
  const name = field(value.name,80), description = field(value.description,500);
  if (!name || !description) return null;
  const amount = number(value.amount), gross = parseAmount(amount);
  const rate = number(value.rate), parsedRate = parseRate(rate);
  const qty = number(value.qty) || '1', parsedQty = parseQty(qty);
  const rate_basis = number(value.rate_basis);
  const mode = field(value.discount?.mode,10), discountValue = number(value.discount?.value);
  if ((amount && (!Number.isSafeInteger(gross) || gross < 0)) ||
      (rate && (!Number.isFinite(parsedRate) || parsedRate < 0)) || parsedQty.bad ||
      (value.direction && !['expense','adjustment'].includes(value.direction))) return null;
  try {
    if (gross !== null || mode) discountCalculation(gross,mode,discountValue);
    if (rate_basis && (parsedRate === null || gross !== KBRateBasis.purchaseGross(parsedQty.qty,parsedRate,rate_basis))) return null;
  } catch { return null; }
  const supplierLimits=[150,150,60,60,200,500,2000];
  const decimal = n => new Intl.NumberFormat('en-US',{useGrouping:false,maximumSignificantDigits:21}).format(n);
  return {name, description, category:field(value.category,200),
    amount:gross === null ? '' : String(gross),
    qty:decimal(parsedQty.qty) + (parsedQty.unit ? ' ' + parsedQty.unit : ''),
    rate:parsedRate === null ? '' : decimal(parsedRate),rate_basis,
    discount:{mode,value:mode ? discountValue : ''}, direction:value.direction || 'expense',
    plot_acquisition:value.plot_acquisition === true,
    supplier:Object.fromEntries(supplierKeys.map((key,i)=>[key,field(value.supplier?.[key],supplierLimits[i])]))};
}

function readBrowserExpenseTemplates(){
  // The unfinished local build used the already-prefixed key through store.get().
  const raw = store.get(TEMPLATE_STORE_KEY,undefined) ?? store.get('kb.expense_templates',[]);
  return Array.isArray(raw) ? raw.slice(0,TEMPLATE_LIMIT).map(normalizeExpenseTemplate).filter(Boolean) : [];
}

async function openExpense({ledgerId, item, prefill, focusAtt, quickAdd} = {}){
  if (!S.ledgers.length){ try { await loadLedgers(); } catch(e){} }
  if (!S.ledgers.length){ openRegister(); toast({text:'Create a register first'}); return; }
  let books = null;
  if (!K.info.remote && K.accountingState){ try { books = await K.accountingState(true); } catch(e){} }
  let paidFrom = null;     // {options, defaults, entries} — host computer only
  if (!K.info.remote){ try { paidFrom = await api('accounting/paid-from'); } catch(e){} }
  const r = route();
  let lid = item?.ledger_id || ledgerId || (r.view === 'ledger' ? r.id : null) || defaultLedgerId();
  if (!findLedger(lid)) lid = S.ledgers[0].id;
  const edit = !!item;
  // 2.9.2: a saved plain Paid expense can become Unpaid (udhaar) or Part payment; a part payment can pay the rest
  const canPay = !K.info.remote && (!edit || (item.direction !== 'adjustment' && !item.pay && !item.plot_acquisition));
  const partOfBill = edit && !K.info.remote && item.pay === 'partial';
  // An entry that was being typed when the sheet was dismissed (or the app closed) comes back once.
  let draft = !edit && !prefill ? store.get('draft', null) : null;
  if (draft && (!draft.at || Date.now() - draft.at > 7 * 86400e3 || !findLedger(draft.ledger_id))){ store.set('draft', null); draft = null; }
  if (draft) lid = draft.ledger_id;
  const v = item ? {...item, category: catLabel(item.category, item.subcategory)} : draft ? {date: draft.date || defaultDate(), voucher: draft.voucher || '', description: draft.description || '', category: draft.category || '', qty: parseQty(draft.qty).qty || 1, unit: parseQty(draft.qty).unit, rate: draft.rate || '', amount: draft.amount || '', direction: draft.direction || 'expense', plot_acquisition: draft.plot_acquisition, supplier: draft.supplier, rate_basis: draft.rate_basis, note: draft.note || ''} : {date: defaultDate(), voucher: '', description: '', category: '', qty: 1, rate: '', amount: '', direction: 'expense', note: '', ...(prefill || {})};
  const html = `
  <form class="sheet qp-expense-sheet" id="exForm" novalidate autocomplete="off" role="dialog" aria-modal="true" aria-labelledby="exTitle">
    <div class="sheet-head qp-expense-sheet-head"><div><h2 id="exTitle">${edit ? 'Edit Expense' : 'New Expense'}</h2>${edit ? '' : '<div class="qp-expense-lede">Enter the essentials. Add voucher, quantity or bill details when needed.</div>'}
      ${draft ? `<div class="draft-note" id="exDraft">Unsaved entry restored · <button type="button" class="link" id="exDraftX">Discard</button></div>` : ''}
      <div class="muted" style="font-size:13px;margin-top:3px">in <span class="reg-pick"><span id="exLedName"></span>${I.chevD}<select id="exLedger" aria-label="Register">${S.ledgers.map(l => `<option value="${esc(l.id)}" ${l.id === lid ? 'selected' : ''}>${esc(l.name)}</option>`).join('')}</select></span></div></div>
      <button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><div class="form-grid qp-expense-fields">
      <div class="field ac c6"><label for="exDesc">Description</label><input class="input" id="exDesc" name="description" maxlength="500" placeholder="e.g. Cement 50 bags, School fee" value="${esc(v.description)}" required><div class="ac-list" role="listbox"></div></div>
      <div class="field c2 m-full qp-amount-field"><label for="exAmt">Amount (Rs)</label><input class="input big money" id="exAmt" name="amount" inputmode="decimal" placeholder="0" value="${v.amount === '' ? '' : esc(v.discount?.gross ?? v.amount)}"><div class="amount-preview" id="exPrev"></div></div>
      <div class="field c2 m-full"><label for="exCat">Category</label><input class="input" id="exCat" name="category" placeholder="Miscellaneous" value="${esc(v.category)}" style="height:48px"><div class="hint" id="exCatHint"></div></div>
      <div class="field c2 m-full" id="exDateF"><label for="exDate">Date</label><input class="input" type="date" id="exDate" name="date" value="${esc(v.date)}" required></div>
      <div class="field c6 m-full" id="exPaidToF"><label for="exPaidTo">Paid to <span class="faint">(optional — person, shop or contractor)</span></label><input class="input" id="exPaidTo" list="exPaidToList" maxlength="150" autocomplete="off" placeholder="e.g. Ali Traders, Mistri Aslam" value="${esc(v.supplier?.name || '')}"><datalist id="exPaidToList"></datalist><div class="hint" id="exPaidToPartyHint" role="status"></div></div>
      <div class="field c6"><span class="lbl">Type</span><div class="seg full" role="group" aria-label="Type" id="exDir">
        <button type="button" data-v="expense" aria-pressed="${v.direction !== 'adjustment'}">Expense</button><button type="button" data-v="adjustment" aria-pressed="${v.direction === 'adjustment'}">Adjustment (subtract)</button></div></div>
      ${v.direction !== 'adjustment' && !item?.pay ? `<div class="field c6" id="exPaidStatusF"><span class="lbl">Payment status</span><div class="seg full" role="group" aria-label="Payment status" id="exPaidStatus">
        <button type="button" data-ps="false" aria-pressed="${!v.unpaid}">Paid ✓</button><button type="button" data-ps="true" aria-pressed="${!!v.unpaid}">Unpaid</button></div>
        ${v.unpaid ? '<div class="hint warn">Amount not yet paid to supplier — counted in register total.</div>' : ''}</div>` : ''}
      ${partOfBill ? `<div class="c6 ex-paid-part" id="exPartOfBill"><span class="lbl">Payment</span><div class="hint">Part of a supplier bill: the rest is still owed.</div><button type="button" class="btn sm" id="exPayRest">Pay the rest now</button></div>` : ''}
      ${canPay ? `<div class="c6" id="exPaymentField"><span class="lbl">Payment</span><div class="seg full" role="group" aria-label="Payment" id="exPayMode">
        <button type="button" data-v="paid" aria-pressed="true">Paid now</button><button type="button" data-v="unpaid" aria-pressed="false">Unpaid (udhaar)</button><button type="button" data-v="partial" aria-pressed="false">Part payment</button></div>
        <div class="hint" id="exPayHint">Paid at the time of purchase. Supplier name is optional.</div>
        <div class="field" id="exPayNowF" hidden><label for="exPayNow">Paying now (Rs)</label><input class="input money" id="exPayNow" inputmode="decimal" placeholder="0"><div class="hint">The rest stays as unpaid balance for this supplier.</div></div>
      </div>` : ''}
      ${paidFrom ? `<div class="field c6" id="exPaidFromF"><label for="exPaidFrom">Paid from</label><select class="input" id="exPaidFrom">
        <option value="">Same as register</option>${paidFrom.options.map(o => `<option value="${esc(o.id)}"${(edit && paidFrom.entries[item.id] === o.id) ? ' selected' : ''}>${esc(o.name)}</option>`).join('')}
        <option value="__new">+ Add a bank or cash account…</option></select>
        <div class="field qp-paid-new" id="exPaidNewF" hidden><input class="input" id="exPaidNew" maxlength="120" placeholder="e.g. Meezan Bank"><button type="button" class="btn sm" id="exPaidNewSave">Add</button></div>
        <div class="hint" id="exPaidHint"></div></div>` : ''}
       ${!K.info.remote ? '<div class="c6" id="exConstruction"></div>' : ''}
       <div class="c6" id="exAtt"></div>
      <details class="c6 qp-expense-more" id="exMore"><summary>Voucher, note, quantity, rate &amp; discount <span class="faint">(optional)</span></summary><div class="form-grid">
      <div class="field c2" id="exVchF"><label for="exVch">Voucher</label><input class="input" id="exVch" name="voucher" maxlength="60" placeholder="Optional" value="${esc(v.voucher)}"></div>
      <div class="field c6" id="exNoteF"><label for="exNote">Note</label><textarea class="input" id="exNote" name="note" rows="2" maxlength="1000" placeholder="Optional note (not printed in reports)">${esc(v.note || '')}</textarea></div>
      <div class="field c1" id="exQtyF"><label for="exQty">Qty</label><input class="input" id="exQty" name="qty" value="${esc(draft ? draft.qty : qtyUnitFmt(v.qty, v.unit))}" title="Quantity with an optional unit, e.g. 50 bags" aria-label="Quantity with an optional unit"></div>
      <div class="field c1" id="exRateF"><label for="exRate">Rate</label><input class="input money" id="exRate" name="rate" inputmode="decimal" placeholder="—" value="${v.rate !== null && v.rate !== undefined ? esc(v.rate) : ''}" title="Qty × Rate fills the amount"></div>
      <div class="field c2" id="exBasisF"><label for="exBasis">Rate basis</label><input class="input" id="exBasis" list="exBasisOptions" inputmode="numeric" placeholder="Per 1 item" value="${esc(v.rate_basis ?? '')}"><datalist id="exBasisOptions"><option value="1"><option value="10"><option value="100"><option value="1000"></datalist><small>Items covered by the quoted rate</small></div>
      <div class="c6 chips" id="exChips"></div>
      <div class="field c3"><label for="exDiscountMode">Discount (optional)</label><select class="input" id="exDiscountMode"><option value="">No discount</option><option value="fixed">Fixed Rs</option><option value="percent">Percentage %</option></select></div>
      <div class="field c3"><label for="exDiscountValue">Discount value</label><input class="input" id="exDiscountValue" inputmode="decimal" placeholder="0"><div class="hint" id="exDiscountPreview"></div></div>
      <div class="c6" id="exPlotCostField"><label class="check"><input type="checkbox" id="exPlotCost" ${v.plot_acquisition ? 'checked' : ''}> Include in Plot Cost</label><div class="hint">For acquisition costs such as registry, stamp duty and transfer fees.</div></div>
      </div></details>
      ${!K.info.remote ? `<details class="c6 qp-expense-templates" id="exTemplates">
        <summary>Expense templates</summary>
        <div class="form-grid">
          <div class="field c6"><label for="exTplSelect">Saved template</label><select class="input" id="exTplSelect"></select></div>
          <div class="actions c6"><button type="button" class="btn sm" id="exTplLoad" disabled>Load Template</button>
            <button type="button" class="btn plain sm danger" id="exTplClear" disabled>Clear All Templates</button></div>
          <div class="field c6"><label for="exTplName">Template name</label><input class="input" id="exTplName" maxlength="80"></div>
          <div class="actions c6"><button type="button" class="btn sm" id="exTplSave" disabled>Save as Template</button>
            <button type="button" class="btn plain sm" id="exTplImport" hidden>Import browser templates</button></div>
          <p class="hint c6" id="exTplStatus" role="status"></p>
        </div>
      </details>` : ''}
      ${!K.info.remote && !edit ? `<details class="c6 qp-expense-accounting" id="exAccountingDetails"><summary>Accounting links (optional)</summary><div class="form-grid">
        <div class="field c6"><label for="exPartyPick">Party master record</label><select class="input" id="exPartyPick">${K.accountingPartyOptions(books?.parties || [], '', 'Choose from the party master')}</select><div class="hint">Selecting a party fills the supplier fields and reviews this saved name when the entry is saved.</div></div>
        <div class="field c6"><label for="exAccountPick">Posting account for this category</label><select class="input" id="exAccountPick">${K.accountingAccountOptions(books?.accounts || [], '', 'Use the reviewed category mapping')}</select><div class="hint">Choosing one reviews this category for matching historical entries. Leave blank to keep the proposal.</div></div>
      </div></details>` : ''}
      ${edit ? `<div class="c6 hint" id="exTimestamps">Created at · ${esc(entryTimestampLabel(v.created_at))}<br>Updated at · ${esc(entryTimestampLabel(v.updated_at))} <button type="button" class="btn plain sm" id="exHistory">View History</button><div id="exHistoryItems" hidden></div></div>` : ''}
      <details class="c6" id="exSupplierDetails"><summary>Supplier and purchase details (optional)</summary><div class="form-grid">
      <div class="field c6"><label for="exSupplierPick">Use a supplier from this register</label><select id="exSupplierPick" class="input"><option value="">Choose an existing supplier</option></select><div class="hint" id="exSupplierStatus" role="status"></div></div>
      ${[['name','Supplier or shop'],['contact','Contact person'],['mobile','Mobile number'],['whatsapp','WhatsApp number'],['market','Market or location'],['address','Full address'],['notes','Purchase notes']].map(([key,label])=>`<div class="field c3"><label for="supplier_${key}">${label}</label><input class="input" id="supplier_${key}" value="${esc(v.supplier?.[key]||'')}"></div>`).join('')}</div></details>
    </div></div>
    <div class="sheet-foot qp-expense-sheet-foot">
      ${edit ? `<button type="button" class="btn danger" id="exDel">${I.trash} Delete</button>` : `<button type="button" class="btn plain sm" id="exVoucherLink" title="Several items under one voucher (V)">${I.layers} Several items?</button>`}
      <span class="spacer"></span>
      <button type="button" class="btn" data-close>Cancel</button>
      ${edit ? '' : `<button type="button" class="btn" id="exAgain">Save &amp; New</button>`}
      <button type="submit" class="btn primary" id="exSave">${edit ? 'Save Changes' : 'Save'}</button>
    </div>
  </form>`;
  const sheet = openSheet(html);
  const F = id => $('#' + id, sheet);
  const construction = F('exConstruction') && K.bindConstructionExpense?.(F, item, parseAmount, discountCalculation);
  if (edit) F('exHistory').onclick = async () => {
    const panel = F('exHistoryItems'), button = F('exHistory');
    if (!panel.hidden){ panel.hidden = true; button.textContent = 'View History'; return; }
    button.disabled = true;
    try {
      const history = await api('expense/' + encodeURIComponent(item.id) + '/history');
      const label = key => ({qty:'Quantity',direction:'Type',subcategory:'Subcategory'}[key] || key[0].toUpperCase() + key.slice(1));
      const historyValue = (key,value) => key==='discount' && value ? `Gross ${money(value.gross)}, discount ${money(value.discount)}, net ${money(value.net)}` : key==='supplier' && value ? Object.entries(value).map(([k,v])=>k+': '+v).join(', ') : value ?? '—';
      panel.innerHTML = history.items.length ? `<ul>${history.items.map(event => `<li><b>${esc(event.summary)}</b><br>${esc(entryTimestampLabel(event.at))} · ${esc(event.source || 'Unknown')}${event.changes?.length ? `<ul>${event.changes.map(change => `<li>${esc(label(change.field))}: ${esc(historyValue(change.field,change.before))} → ${esc(historyValue(change.field,change.after))}</li>`).join('')}</ul>` : ''}</li>`).join('')}</ul>${history.more ? '<p>Showing the latest 100 events.</p>' : ''}` : '<p>No history recorded for this entry.</p>';
      panel.hidden = false; button.textContent = 'Hide History';
    } catch (err) { toast({text:err.message,err:true}); }
    finally { button.disabled = false; }
  };
  const supplierDetails = F('exSupplierDetails');
  const supplierPick = F('exSupplierPick');
  const supplierStatus = F('exSupplierStatus');
  const suppliersByLedger = new Map();
  let knownSuppliers = [], pickerRequest = null;
  function clearSupplierFields(){
    for (const key of supplierKeys) F('supplier_' + key).value = '';
    supplierPick.value = '';
    if (F('exPaidTo')) F('exPaidTo').value = '';
    F('exPaidToPartyHint').textContent = '';
  }
  function showReviewedParty(){
    const key = F('supplier_name').value.trim().replace(/\s+/g, ' ').toLowerCase();
    const mapping = books?.party_mappings.find(row => key && row.source_kind === 'party_name' &&
      row.status === 'reviewed' && row.source_value === key);
    const party = books?.parties.find(row => row.active && row.id === mapping?.party_id);
    F('exPaidToPartyHint').textContent = party ? `Reviewed party: ${party.name}` : '';
  }
  // "Paid to" is the supplier name shown up front; both stay in sync (it is saved as the supplier name).
  F('exPaidTo')?.addEventListener('input', () => {
    F('supplier_name').value = F('exPaidTo').value;
    showReviewedParty();
  });
  F('supplier_name').addEventListener('input', () => {
    if (F('exPaidTo')) F('exPaidTo').value = F('supplier_name').value;
    showReviewedParty();
  });
  showReviewedParty();
  api('people/names').then(r => { const dl = F('exPaidToList'); if (dl && sheet.isConnected) dl.innerHTML = (r.names || []).map(n => `<option value="${esc(n)}">`).join(''); }).catch(() => {});
  function resetSupplierPicker(){
    pickerRequest = null;
    knownSuppliers = [];
    supplierPick.replaceChildren(new Option('Choose an existing supplier', ''));
    supplierPick.disabled = false;
    supplierStatus.textContent = '';
  }
  async function loadSupplierPicker(){
    if (!supplierDetails.open || pickerRequest?.ledger === lid) return;
    const selectedLedger = lid;
    const request = {ledger: selectedLedger};
    pickerRequest = request;
    supplierPick.disabled = true;
    supplierStatus.textContent = 'Loading suppliers…';
    try {
      if (!suppliersByLedger.has(selectedLedger)){
        const {items} = await api('ledger/' + encodeURIComponent(selectedLedger));
        if (!sheet.isConnected || pickerRequest !== request) return;
        const distinct = new Map();
        for (const entry of items){
          const supplier = entry.supplier;
          if (!supplier?.name?.trim()) continue;
          const identity = JSON.stringify(supplierKeys.map(key => String(supplier[key] ?? '').trim().toLowerCase()));
          if (!distinct.has(identity)) distinct.set(identity, supplier);
        }
        suppliersByLedger.set(selectedLedger, [...distinct.values()]);
      }
      if (!sheet.isConnected || pickerRequest !== request) return;
      knownSuppliers = suppliersByLedger.get(selectedLedger);
      knownSuppliers.forEach((supplier, index) => {
        const label = [supplier.name, supplier.market || supplier.address, supplier.contact || supplier.mobile]
          .filter(Boolean).join(' · ');
        supplierPick.add(new Option(label, String(index)));
      });
      supplierStatus.textContent = knownSuppliers.length ? '' : 'No saved suppliers in this register yet.';
    } catch {
      if (!sheet.isConnected || pickerRequest !== request) return;
      pickerRequest = null;
      supplierStatus.textContent = 'Could not load suppliers. You can still enter the details below.';
    }
    supplierPick.disabled = false;
  }
  supplierDetails.addEventListener('toggle', loadSupplierPicker);
  supplierPick.onchange = () => {
    if (supplierPick.value === '' || pickerRequest?.ledger !== lid) return;
    const supplier = knownSuppliers[Number(supplierPick.value)];
    if (supplier) for (const key of supplierKeys) F('supplier_' + key).value = supplier[key] || '';
    if (F('exPaidTo')) F('exPaidTo').value = F('supplier_name').value;
    showReviewedParty();
  };
  if (F('exPartyPick')) F('exPartyPick').onchange = () => {
    const party = (books?.parties || []).find(row => row.id === F('exPartyPick').value);
    if (!party) return;
    F('supplier_name').value = party.name || '';
    F('supplier_contact').value = party.contact || '';
    F('supplier_mobile').value = party.mobile || '';
    F('supplier_whatsapp').value = party.whatsapp || '';
    F('supplier_market').value = party.market || '';
    F('supplier_address').value = party.address || '';
    F('supplier_notes').value = party.notes || '';
    if (F('exPaidTo')) F('exPaidTo').value = F('supplier_name').value;
    showReviewedParty();
  };
  F('exDiscountMode').value = v.discount?.mode || draft?.discount?.mode || '';
  F('exDiscountValue').value = v.discount?.value || draft?.discount?.value || '';
  const discountPreview = () => {
    const gross = parseAmount(F('exAmt').value), mode = F('exDiscountMode').value;
    F('exDiscountValue').disabled = !mode;
    if (gross == null || Number.isNaN(gross)){ F('exDiscountPreview').textContent = 'Enter gross amount.'; return; }
    if (!mode){ F('exDiscountPreview').textContent = `Gross ${money(gross)} · Discount ${money(0)} · Net payable ${money(gross)}`; return; }
    try { const d = discountCalculation(gross,mode,F('exDiscountValue').value); F('exDiscountPreview').textContent = `Gross ${money(gross)} · Discount ${money(d.discount)} · Net payable ${money(d.net)}`; }
    catch (err){ F('exDiscountPreview').textContent = err.message; }
  };
  ['exAmt','exDiscountValue'].forEach(id => F(id).addEventListener('input',discountPreview));
  F('exDiscountMode').addEventListener('change',discountPreview); discountPreview();
  // Smart entry help: one message slot per field (description, amount, receipt); suggestions only.
  const assist = K.assist && K.assist.mount ? K.assist.mount({F, lid: () => lid, isPlot: () => findLedger(lid)?.type === 'plot', editId: edit ? item.id : null}) : null;
  const onAdded = files => assist && assist.readReceipt(files);
  let att = K.attachSection ? K.attachSection(F('exAtt'), {expenseId: edit ? item.id : null, onAdded}) : null;
  let saved = false;
  if (!edit) sheet._onClose = () => {
    if (saved) return;
    const d = {ledger_id: lid, description: F('exDesc').value.trim(), amount: F('exAmt').value.trim(), category: F('exCat').value.trim(), date: F('exDate').value, voucher: F('exVch').value.trim(), note: F('exNote').value.trim(), qty: F('exQty').value, rate: F('exRate').value, rate_basis: F('exBasis').value, direction: dir, plot_acquisition: F('exPlotCost').checked, discount: {mode:F('exDiscountMode').value,value:F('exDiscountValue').value}, supplier:Object.fromEntries(supplierKeys.map(key=>[key,F('supplier_'+key).value.trim()])), at: Date.now()};
    const draft = d.description || d.amount ? d : null;
    store.set('draft', draft);
    if (quickAdd) quickAdd.form._expenseDraft = draft ? {at:draft.at, key:quickAdd.key} : null;
  };
  let dir = v.direction || 'expense', catTouched = !!v.category;
  let automaticVoucher = null, voucherTouched = false, ledgerRequest = 0;
  const setDirection = value => {
    const wasAdjustment = dir === 'adjustment';
    dir = value;
    $$('button[data-v]', F('exDir')).forEach(button => button.setAttribute('aria-pressed', button.dataset.v === dir));
    const flag = F('exPaidStatusF');
    if (flag) flag.style.display = value === 'adjustment' ? 'none' : '';   // an adjustment has no paid/unpaid marker
    if (!F('exPayMode')) return;
    const isAdjustment = value === 'adjustment';
    $$('button[data-v]', F('exPayMode')).forEach(b => { b.disabled = isAdjustment; });
    if (isAdjustment || wasAdjustment){
      // Adjustment is always paid now. Force/restore the paid UI; never touch pay UI on a normal expense->expense click.
      $$('button[data-v]', F('exPayMode')).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === 'paid')));
      if (F('exPayNowF')) F('exPayNowF').hidden = true;
      if (F('exPayHint')) F('exPayHint').textContent = isAdjustment
        ? 'Adjustment (subtract) is always paid now; udhaar/part payment is not available.'
        : 'Paid at the time of purchase. Supplier name is optional.';
    }
  };
  if (dir === 'adjustment') setDirection('adjustment');   // drafts/templates that open as adjustment start in the safe paid state
  F('exDraftX') && (F('exDraftX').onclick = () => { store.set('draft', null); F('exDraft').remove(); ['exDesc','exAmt','exCat','exVch','exNote','exRate','exBasis'].forEach(id => F(id).value = ''); automaticVoucher = null; voucherTouched = true; F('exQty').value = '1'; clearSupplierFields(); setDirection('expense'); F('exPlotCost').checked = false; F('exDiscountMode').value = ''; F('exDiscountValue').value = ''; discountPreview(); F('exDate').value = defaultDate(); F('exDesc').focus(); });
  const voucher = F('exVch');
  voucher.addEventListener('input', () => { automaticVoucher = null; voucherTouched = true; });
  const setLedger = async () => {
    const selectedLedger = F('exLedger').value;
    const request = ++ledgerRequest;
    const chipsList = F('exChips');
    if (selectedLedger !== lid){
      if (automaticVoucher && voucher.value === automaticVoucher.value) voucher.value = '';
      automaticVoucher = null;
      chipsList.replaceChildren();
      chipsList.style.display = 'none';
    }
    lid = selectedLedger; const L = findLedger(lid); const plot = L.type === 'plot';
    F('exLedName').textContent = L.name;
    if (paidFrom && F('exPaidHint')){
      const def = paidFrom.options.find(o => o.id === paidFrom.defaults[lid]);
      F('exPaidHint').textContent = def ? 'This register is paid from ' + def.name + '. Choose another only if this entry was different.'
        : 'Optional. Choose once in Accounts › Summary to set it for the whole register.';
    }
    F('exQtyF').style.display = plot ? '' : 'none'; F('exRateF').style.display = plot ? '' : 'none'; F('exBasisF').style.display = plot ? '' : 'none';
    F('exVchF').className = 'field ' + (plot ? 'c2' : 'c6');
    F('exPlotCostField').hidden = !plot;
    // Optional details (voucher, qty/rate, discount, paid-from) stay folded until needed.
    // Plot registers open them by default (vouchers and quantities are daily there);
    // the owner's last choice per register type wins; any filled value opens them.
    const more = F('exMore');
    if (more){
      const filled = !!(F('exVch').value || F('exRate').value || F('exBasis').value || F('exDiscountMode').value ||
        F('exPlotCost').checked || (parseQty(F('exQty').value).qty || 1) !== 1);
      let pref = null; try { pref = localStorage.getItem('kb.exMore.' + L.type); } catch(e){}
      more.open = filled || (pref === null ? plot : pref === '1');
      if (!more._kbBound){ more._kbBound = true; more.addEventListener('toggle', () => { if (more._kbAuto) return; try { localStorage.setItem('kb.exMore.' + findLedger(lid).type, more.open ? '1' : '0'); } catch(e){} }); }
    }
    try {
      const m = await getMeta(selectedLedger);
      if (!sheet.isConnected || request !== ledgerRequest) return;
      showCategorySuggestion();
      const chips = [];
      if (!edit && plot){ if (m.vouchers[0]) chips.push([m.vouchers[0], 'Same voucher']); chips.push([m.next_voucher, 'Next voucher']); }
      chipsList.innerHTML = chips.length ? chips.map(([vv, lab]) => `<button type="button" class="chip" data-vch="${esc(vv)}">${esc(lab)} · ${esc(vv)}</button>`).join('') : '';
      chipsList.style.display = chips.length ? '' : 'none';
      // A week's entries share one date and voucher: same date as the last entry -> its voucher; a new date -> the next number.
      const suggested = m.last?.voucher && m.last.date === F('exDate').value ? m.last.voucher : m.next_voucher;
      if (!edit && plot && !voucherTouched && !voucher.value && suggested){
        voucher.value = suggested;
        automaticVoucher = {value: voucher.value};
      }
    } catch(e){}
  };
  F('exLedger').onchange = () => {
    rememberLedger(F('exLedger').value);
    resetSupplierPicker();
    setLedger();
    loadSupplierPicker();
  };
  setLedger();
  F('exDate').addEventListener('change', async () => {   // a new date picks its voucher again, unless one was typed
    if (edit || voucherTouched || (voucher.value && voucher.value !== automaticVoucher?.value)) return;
    const L = findLedger(lid);
    if (L?.type !== 'plot') return;
    try {
      const m = await getMeta(lid);
      if (!sheet.isConnected || voucherTouched) return;
      const suggested = m.last?.voucher && m.last.date === F('exDate').value ? m.last.voucher : m.next_voucher;
      if (suggested){ voucher.value = suggested; automaticVoucher = {value: suggested}; }
    } catch(e){}
  });
  F('exChips').addEventListener('click', e => {
    const chip = e.target.closest('[data-vch]');
    if (!chip) return;
    automaticVoucher = null;
    voucherTouched = true;
    voucher.value = chip.dataset.vch;
    voucher.focus();
  });
  F('exDir').addEventListener('click', e => { const b = e.target.closest('button[data-v]'); if (b) setDirection(b.dataset.v); });
  F('exCat').addEventListener('input', () => { catTouched = true; F('exCatHint').textContent = ''; });
  const picker = attachCatPicker(F('exCat'), () => lid, () => {
    catTouched = true; acceptedHead = null; F('exCatHint').textContent = '';
    showCategorySuggestion(); F('exDate').focus();
  });
  const acceptedAmounts = new Set();
  let amtTouched = edit || !!draft?.amount;
  const calc = () => { if (amtTouched) return; const qt = parseQty(F('exQty').value).qty, rt = parseRate(F('exRate').value); if (qt > 0 && rt !== null && rt >= 0){ try { F('exAmt').value = String(KBRateBasis.purchaseGross(qt,rt,F('exBasis').value)); amtPrev(); discountPreview(); } catch(err){ F('exAmt').value=''; F('exDiscountPreview').textContent=err.message; } } };
  F('exBasis').addEventListener('input', () => {amtTouched=false;calc();}); for(const key of ['exQty','exRate'])F(key).addEventListener('input',()=>{if(edit && F('exBasis').value)amtTouched=false;calc();}); F('exAmt').addEventListener('input', () => { amtTouched = !!F('exAmt').value; });
  const categorySuggestion = document.createElement('div');
  categorySuggestion.className = 'hint';
  categorySuggestion.setAttribute('role', 'status');
  F('exCatHint').after(categorySuggestion);
  let acceptedHead = null;
  const categoryContext = () => {
    const scope = findLedger(lid).type;
    const {category, subcategory} = parseCat(F('exCat').value || (!catTouched && F('exDesc').value.trim() && suggestCat(F('exDesc').value, lid)) || '');
    return {scope, category, subcategory, acquisition: scope === 'plot' && F('exPlotCost').checked};
  };
  function showCategorySuggestion(){
    categorySuggestion.replaceChildren();
    if (!books || edit || payMode() !== 'paid') return;
    const {scope, category, subcategory, acquisition} = categoryContext();
    if (!category || category === 'Miscellaneous') return;
    const mapping = books.mappings.find(m => m.scope === scope && m.category === category &&
      m.subcategory === subcategory && m.plot_acquisition === acquisition);
    const rule = books.category_accounts?.find(r => r.scope === scope && r.category === category);
    const account = books.accounts.find(a => a.active && !a.grouping && (mapping ?
      a.id === mapping.account_id : a.system_key === (acquisition ? 'plot_acquisition' : rule?.key)));
    const label = catLabel(category, subcategory);
    if (F('exAccountPick').value) return;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'btn sm';
    button.dataset.useCategoryHint = '';
    const review = account && mapping?.status !== 'reviewed';
    button.textContent = review ? 'Use category and head' : 'Use category';
    button.onclick = () => {
      F('exCat').value = label;
      F('exCat').dispatchEvent(new Event('input', {bubbles:true}));
      if (review) acceptedHead = {id:account.id, context:JSON.stringify(categoryContext())};
      categorySuggestion.textContent = review ? `Head: ${account.name}. Saving approves this head for matching entries.` :
        account ? `Head: ${account.name} (already approved).` : '';
    };
    categorySuggestion.append(`Suggested category: ${label}${account ? ` · Head: ${account.name}` : ''} `, button);
  }
  for (const id of ['exDesc', 'exCat', 'exPlotCost', 'exLedger', 'exAccountPick']){
    F(id)?.addEventListener(id === 'exDesc' || id === 'exCat' ? 'input' : 'change', () => {
      acceptedHead = null;
      showCategorySuggestion();
    });
  }
  F('exDesc').addEventListener('change', () => {
    if (!F('exCat').value && F('exDesc').value.trim()){
      const g = suggestCat(F('exDesc').value, lid);
      F('exCat').placeholder = g;
      F('exCatHint').textContent = !books && g !== 'Miscellaneous' ? 'Suggested: ' + g : '';
    }
  });
  F('exVoucherLink') && (F('exVoucherLink').onclick = () => { closeSheet(true); K.openVoucher({ledgerId: lid}); });
  attachAC(F('exDesc'), q => suggestionsFor(lid, q), it => {
    if (!catTouched || !F('exCat').value){ F('exCat').value = it.category || ''; F('exCatHint').textContent = it.category ? 'Category from your history' : ''; }
    showCategorySuggestion();
    if (it.amount && !F('exAmt').value) F('exAmt').placeholder = nf.format(it.amount);
    if (it.rate && !F('exRate').value) F('exRate').placeholder = nf.format(it.rate);
    F('exAmt').focus();
  });
  const amtPrev = () => { const a = parseAmount(F('exAmt').value); F('exAmt').classList.toggle('invalid', Number.isNaN(a)); F('exPrev').textContent = Number.isNaN(a) ? 'Use numbers and + − × ÷ only' : (a != null && /[+\-*/x×]/.test(F('exAmt').value) ? '= ' + money(a) : a != null && /\.\d*[1-9]/.test(F('exAmt').value) ? 'Saved as ' + money(a) + ' (whole rupees)' : ''); };
  F('exAmt').addEventListener('input', amtPrev); amtPrev();
  ['exDesc','exAmt'].forEach(id => F(id).addEventListener('input', () => F(id).classList.remove('invalid')));
  if (F('exTemplates')){
    const name = F('exTplName'), select = F('exTplSelect'), load = F('exTplLoad'), clear = F('exTplClear'), save = F('exTplSave');
    const importButton = F('exTplImport'), status = F('exTplStatus');
    const browserTemplates = readBrowserExpenseTemplates();
    let revision = null, templates = [], busy = false;
    const refreshControls = () => {
      select.disabled = clear.disabled = busy || !templates.length;
      load.disabled = busy || select.value === '';
      save.disabled = importButton.disabled = busy || revision === null;
    };
    const reloadTemplates = async () => {
      busy = true; refreshControls();
      // Keep the owner's current choice: a background refresh must not silently
      // clear a template that was just selected (it left Load disabled).
      const chosen = select.value === '' ? null : templates[Number(select.value)];
      try {
        const saved = await api('expense-templates');
        revision = saved.revision; templates = saved.items;
        const keep = chosen ? templates.findIndex(t => t.name === chosen.name) : -1;
        refreshTemplates(keep >= 0 ? String(keep) : '');
      } catch (err){
        revision = null;
        status.textContent = err.message;
      } finally { busy = false; refreshControls(); }
    };
    const writeTemplates = async (next,selected,message) => {
      if (busy || revision === null) return false;
      busy = true; refreshControls();
      try {
        const saved = await api('expense-templates',{method:'POST',body:JSON.stringify({revision,items:next})});
        revision = saved.revision; templates = saved.items;
        refreshTemplates(selected);
        status.textContent = message;
        return true;
      } catch (err){
        if (err.status === 409) await reloadTemplates();
        status.textContent = err.message;
        return false;
      } finally { busy = false; refreshControls(); }
    };
    const refreshTemplates = (selected = '') => {
      select.replaceChildren(new Option(templates.length ? 'Choose a template' : 'No saved templates',''));
      templates.forEach((template,index)=>select.add(new Option(template.name,String(index))));
      select.value = selected;
      refreshControls();
    };
    refreshTemplates();
    importButton.hidden = !browserTemplates.length;
    F('exTemplates').addEventListener('toggle', () => {
      if (F('exTemplates').open && !busy) reloadTemplates();
    });
    select.onchange = refreshControls;
    save.onclick = async () => {
      if (busy || revision === null) return;
      if (!name.value.trim()){ name.focus(); return; }
      const plot = findLedger(lid).type === 'plot';
      const template = normalizeExpenseTemplate({
        name:name.value,description:F('exDesc').value,category:F('exCat').value,amount:F('exAmt').value,
        qty:plot ? F('exQty').value : '1',rate:plot ? F('exRate').value : '',rate_basis:plot ? F('exBasis').value : '',
        discount:{mode:F('exDiscountMode').value,value:F('exDiscountValue').value},
        direction:dir,plot_acquisition:plot && F('exPlotCost').checked,
        supplier:Object.fromEntries(supplierKeys.map(key=>[key,F('supplier_'+key).value]))
      });
      if (!template){ toast({text:'Check the description, amount, discount and rate fields before saving a template.',err:true}); return; }
      const updated = [...templates];
      const existing = updated.findIndex(t=>t.name.toLowerCase() === template.name.toLowerCase());
      if (existing >= 0 && !confirm('Replace template “' + updated[existing].name + '”?')) return;
      if (existing < 0 && updated.length >= TEMPLATE_LIMIT){
        toast({text:'You can keep up to 20 templates. Choose an existing name to replace it.',err:true});
        return;
      }
      if (existing < 0) updated.unshift(template); else updated[existing] = template;
      await writeTemplates(updated,String(Math.max(existing,0)),'Template saved');
    };
    load.onclick = () => {
      const template = select.value === '' ? null : templates[Number(select.value)];
      if (!template) return;
      const plot = findLedger(lid).type === 'plot';
      F('exDesc').value = template.description;
      F('exCat').value = template.category;
      F('exCatHint').textContent = '';
      catTouched = !!template.category;
      F('exAmt').value = template.amount;
      F('exDiscountMode').value = template.discount.mode;
      F('exDiscountValue').value = template.discount.value;
      F('exQty').value = plot ? template.qty : '1';
      F('exRate').value = plot ? template.rate : '';
      F('exBasis').value = plot ? template.rate_basis : '';
      F('exPlotCost').checked = plot && template.plot_acquisition;
      setDirection(template.direction);
      supplierPick.value = '';
      for (const key of supplierKeys) F('supplier_'+key).value = template.supplier[key];
      amtTouched = !!template.amount && !F('exBasis').value;
      acceptedAmounts.clear();
      amtPrev();
      discountPreview();
      F('exDesc').classList.remove('invalid');
      name.value = template.name;
      F('exTemplates').open = false;
      F('exDesc').focus({preventScroll:true});
    };
    clear.onclick = async () => {
      if (confirm('Delete all expense templates from these books?') &&
          await writeTemplates([],'','Templates cleared')){
        name.value = '';
        F('exTemplates').querySelector('summary').focus();
      }
    };
    importButton.onclick = async () => {
      if (busy || revision === null) return;
      const next = [...templates];
      for (const template of browserTemplates){
        if (next.length < TEMPLATE_LIMIT &&
            !next.some(t=>t.name.toLowerCase()===template.name.toLowerCase())) next.push(template);
      }
      const count = next.length-templates.length;
      if (!count){ status.textContent = 'No new browser templates to import.'; return; }
      if (confirm('Import '+count+' browser templates? Existing templates and browser originals will be kept.')){
        await writeTemplates(next,'','Imported '+count+' browser templates.');
      }
    };
    name.addEventListener('keydown', event => {
      if (event.key !== 'Enter') return;
      event.preventDefault();
      event.stopPropagation();
      save.click();
    });
  }
  // Field-linked, screen-reader-announced correction text for an invalid field.
  const fieldError = (id, msg) => {
    const el = F(id); if (!el) return null;
    const fold = el.closest('details'); if (fold && !fold.open){ fold._kbAuto = true; fold.open = true; setTimeout(() => { fold._kbAuto = false; }, 0); }
    el.classList.add('invalid'); el.setAttribute('aria-invalid', 'true');
    let m = document.getElementById(id + 'Err');
    if (!m){ m = document.createElement('div'); m.id = id + 'Err'; m.className = 'danger field-msg'; m.setAttribute('role', 'alert'); m.style.fontSize = '12px'; m.style.marginTop = '4px'; el.insertAdjacentElement('afterend', m); }
    m.textContent = msg; m.hidden = false;
    el.setAttribute('aria-describedby', m.id);
    const clear = () => { el.classList.remove('invalid'); el.removeAttribute('aria-invalid'); el.removeAttribute('aria-describedby'); m.hidden = true; el.removeEventListener('input', clear); el.removeEventListener('change', clear); };
    el.addEventListener('input', clear); el.addEventListener('change', clear);
    el.focus();
    return null;
  };
  const collect = () => {
    const description = F('exDesc').value.trim(); const note = F('exNote').value.trim(); const gross = parseAmount(F('exAmt').value); const pq = parseQty(F('exQty').value), qty = pq.qty || 1;
    if (!description) return fieldError('exDesc', 'Add a description, e.g. Cement 50 bags.');
    if (note.length > 1000) return fieldError('exNote', 'Note must be 1000 characters or fewer.');
    if (findLedger(lid)?.type === 'plot' && pq.bad) return fieldError('exQty', 'Quantity should be a number, optionally with a unit, e.g. 50 bags.');
    if (gross == null || Number.isNaN(gross) || gross < 0) return fieldError('exAmt', 'Enter the amount in rupees, e.g. 25000 (you can also type 50*500).');
    let calculated;
    try { calculated = discountCalculation(gross,F('exDiscountMode').value,F('exDiscountValue').value); }
    catch (err){ return fieldError('exDiscountValue', err.message); }
    const amount = calculated.net;
    if (!F('exDate').value) return fieldError('exDate', 'Choose the date of this entry.');
    if (!picker.valid()){ F('exCat').focus(); F('exCatHint').textContent = 'Choose a category from your list (Fixed Categories Only is on).'; return null; }
    const pc = parseCat(F('exCat').value.trim() || F('exCat').placeholder || 'Miscellaneous');
    const plotL = findLedger(lid)?.type === 'plot'; const rate = plotL ? parseRate(F('exRate').value) : null;
    if(rate!==null&&(!Number.isFinite(rate)||rate<0))return fieldError('exRate','Enter a valid non-negative rate, or leave it blank.');
    let rate_basis;
    try { rate_basis=plotL?KBRateBasis.readBasis(F('exBasis').value):null; if(rate_basis!==null && rate===null)throw Error('Enter the quoted rate.'); if(rate_basis!==null && (!edit || qty!==v.qty || rate!==v.rate || rate_basis!==v.rate_basis || gross!==(v.discount?.gross??v.amount)) && gross!==KBRateBasis.purchaseGross(qty,rate,rate_basis))throw Error('Gross must match quantity × quoted rate ÷ rate basis. Clear the basis to record a manual amount.'); if((!edit || qty!==v.qty || rate!==v.rate || rate_basis!==(v.rate_basis??null) || amount!==v.amount) && !KBRateBasis.reviewAmount(qty,rate,rate_basis,amount,acceptedAmounts,money))return null; } catch(err){toast({text:err.message,err:true});return null;}
    return {rate_basis, ledger_id: lid, date: F('exDate').value, voucher: F('exVch').value.trim(), description, note, category: pc.category, subcategory: pc.subcategory, qty: plotL ? qty : 1, unit: plotL ? pq.unit : '', rate, amount, discount:calculated.details, supplier:Object.fromEntries(supplierKeys.map(key=>[key,F('supplier_'+key).value.trim()])), direction: dir, plot_acquisition: plotL && F('exPlotCost').checked, party_id:!edit ? (F('exPartyPick')?.value || '') : '', account_id:!edit ? (F('exAccountPick')?.value || '') : '',
       unpaid: dir !== 'adjustment' && payMode() === 'paid' && F('exPaidStatus')?.querySelector('button[aria-pressed="true"]')?.dataset.ps === 'true',
       ...(payMode() === 'paid' && acceptedHead?.context === JSON.stringify(categoryContext()) ? {suggested_account_id: acceptedHead.id} : {}),
       ...(F('exPaidFrom') && F('exPaidFrom').value !== '__new' && (edit || F('exPaidFrom').value) ? {paid_from: F('exPaidFrom').value} : {})};
  };
  const payMode = () => F('exPayMode')?.querySelector('button[aria-pressed="true"]')?.dataset.v || 'paid';
  const setPayMode = mode => {
    if (!F('exPayMode')) return;
    $$('#exPayMode button', sheet).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === mode)));
    F('exPayNowF').hidden = mode !== 'partial';
    const flag = F('exPaidStatusF'); if (flag) flag.style.display = mode === 'paid' ? '' : 'none';   // a bill (udhaar/part) already tracks what is owed
    F('exPayHint').textContent = mode === 'paid' ? 'Paid at the time of purchase. Supplier name is optional.'
      : mode === 'unpaid' ? 'Supplier bill is saved as unpaid. Add the supplier name below; the full amount stays outstanding.'
      : 'Supplier bill is saved for the full amount. Only the amount entered here is paid now.';
  };
  let busy = false;
  let payOps = null;   // one stable operation per save session; retries must not mint new bills/payments
  const purchaseOps = () => payOps || (payOps = {bill: crypto.randomUUID().replaceAll('-',''), settle: crypto.randomUUID().replaceAll('-','')});
  const submit = async again => {
    if (busy) return;                       // Enter / Ctrl+Enter twice must not save twice
    const body = collect(); if (!body) return;
    const mode = payMode();
    try {
      const details = construction?.collect(body);
      if (details) body.construction = details;
    } catch (err) { toast({text:err.message,err:true}); return; }
    if (mode !== 'paid' && body.direction === 'adjustment'){
      toast({text:'Adjustment (subtract) ke saath udhaar ya part payment nahi hota. Type Expense chunain.', err:true}); return;
    }
    const payNow = mode === 'partial' ? parseAmount(F('exPayNow').value) : null;
    if (mode === 'partial' && (payNow == null || payNow <= 0 || payNow >= Math.round(body.amount))){
      F('exPayNow').classList.add('invalid'); F('exPayNow').focus();
      toast({text:'Abhi diye gaye paise 0 se bade aur bill se kam hone chahiye.', err:true}); return;
    }
    busy = true;
    const btn = again ? F('exAgain') : F('exSave'); btn.disabled = true;
    let ok, uploadId, uploadBill = null;
    if (mode === 'paid'){
      ok = await saveExpense(body, edit ? item.id : null, {again});
      uploadId = edit ? item.id : ok;
    } else if (edit){
      const party = (body.supplier?.name || '').trim();
      if (!party){ toast({text: 'Write the supplier name: the unpaid amount is owed to them.', err: true}); btn.disabled = false; busy = false; return; }
      ok = await saveExpense(body, item.id, {again: false});
      if (ok){
        try {
          await api('payables/convert-paid?ledger=' + encodeURIComponent(body.ledger_id), {method: 'POST', body: JSON.stringify({
            op_id: crypto.randomUUID().replaceAll('-', ''), expense_id: item.id, mode, party, paid_now: payNow,
            payment_account_id: body.paid_from || paidFrom?.defaults?.[body.ledger_id] || null})});
          invalidate(body.ledger_id);
          toast({text: mode === 'unpaid' ? 'Now unpaid: a supplier bill holds the full amount' : 'Now part paid: the rest is owed to the supplier',
            sub: 'Payables shows what is still owed. Undo from Change history.'});
          await refreshView({});
        } catch (e){ toast({text: e.message, err: true}); ok = false; }
      }
      uploadId = mode === 'partial' ? item.id : null;
    } else {
      const result = await saveSupplierPurchase(body, mode, payNow, paidFrom, {again, ops: purchaseOps()});
      ok = result.ok; uploadId = result.expenseId; uploadBill = result.billId || null;
    }
    // Unpaid bill: receipts are stored against the bill and move to the first real payment later.
    if (ok && att && att.pendingCount && (uploadId || uploadBill)){ await att.upload(uploadId, uploadBill); invalidate(lid); await refreshView({again}); }
    btn.disabled = false; busy = false;
    if (!ok) return;
    saved = true; if (!edit) store.set('draft', null); setLastDate(body.date); rememberLedger(lid);
    if (again){
      F('exDesc').value = ''; F('exAmt').value = ''; F('exAmt').placeholder = '0'; F('exCat').value = ''; F('exCat').placeholder = 'Miscellaneous'; F('exCatHint').textContent = ''; F('exNote').value = ''; F('exQty').value = '1'; F('exRate').value = ''; F('exBasis').value=''; acceptedAmounts.clear(); catTouched = false; amtTouched = false; amtPrev();
      acceptedHead = null; categorySuggestion.replaceChildren();
      setDirection('expense'); setPayMode('paid'); if (F('exPayNow')) F('exPayNow').value = '';
      clearSupplierFields();
      suppliersByLedger.delete(body.ledger_id);
      resetSupplierPicker();
      F('exPlotCost').checked = false; F('exDiscountMode').value = ''; F('exDiscountValue').value = ''; discountPreview(); if (F('exPartyPick')) F('exPartyPick').value = ''; if (F('exAccountPick')) F('exAccountPick').value = ''; F('exDesc').focus(); invalidate(lid); setLedger(); assist && assist.reset(); att = K.attachSection ? K.attachSection(F('exAtt'), {onAdded}) : null; saved = false; F('exDraft')?.remove();
      loadSupplierPicker();
      payOps = null;   // new entry gets fresh bill/payment operation IDs
      construction?.reset();
    } else closeSheet();
  };
  F('exPayRest')?.addEventListener('click', async () => {
    try {
      const enc = encodeURIComponent(item.ledger_id);
      const bills = (await api('payables?ledger=' + enc)).items || [];
      const bill = bills.find(b => (b.settlements || []).some(s => s.expense_id === item.id && !s.unlinked_at));
      if (!bill || !(bill.outstanding > 0)) throw Error('Nothing is left to pay on this bill.');
      if (!confirm(`Pay the rest now? ${money(bill.outstanding)} to “${bill.party}”, dated today. A payment entry is added to this register.`)) return;
      await api('payables/settle?ledger=' + enc, {method: 'POST', body: JSON.stringify({op_id: crypto.randomUUID().replaceAll('-', ''), bill_id: bill.id,
        payment_account_id: paidFrom?.defaults?.[item.ledger_id] || null, review_duplicates: false,
        expense: {date: today(), voucher: item.voucher ? 'P-' + item.voucher : 'PAY', description: item.description + ' — payment', amount: bill.outstanding,
                  category: item.category, subcategory: item.subcategory || '', supplier: item.supplier || {name: bill.party}}})});
      invalidate(item.ledger_id); closeSheet(); toast({text: 'Paid in full', sub: `${money(bill.outstanding)} · ${bill.party}`}); await refreshView({});
    } catch (e){ toast({text: e.message, err: true}); }
  });
  if (F('exPayMode')) F('exPayMode').addEventListener('click', e => {
    const b = e.target.closest('button[data-v]'); if (!b) return;
    setPayMode(b.dataset.v);
    acceptedHead = null;
    showCategorySuggestion();
    if (b.dataset.v === 'partial') F('exPayNow').focus();
  });
  if (F('exPaidStatus')) F('exPaidStatus').addEventListener('click', e => {
    const b = e.target.closest('button[data-ps]'); if (!b) return;
    $$('button[data-ps]', F('exPaidStatus')).forEach(x => x.setAttribute('aria-pressed', String(x === b)));
  });
  if (F('exPaidFrom')){
    const pick = F('exPaidFrom');
    let lastPick = pick.value;
    pick.addEventListener('change', () => {
      const adding = pick.value === '__new';
      F('exPaidNewF').hidden = !adding;
      if (adding) F('exPaidNew').focus(); else lastPick = pick.value;
    });
    F('exPaidNewSave').onclick = async () => {
      const name = F('exPaidNew').value.trim();
      if (!name){ F('exPaidNew').focus(); return; }
      try {
        const made = await api('accounting/paid-from/new', {method:'POST', body:JSON.stringify({op_id:crypto.randomUUID().replaceAll('-',''), name})});
        const id = made.id || made.account_id;
        paidFrom.options.push({id, name});
        pick.insertBefore(new Option(name, id), pick.querySelector('option[value="__new"]'));
        pick.value = id; lastPick = id; F('exPaidNewF').hidden = true; F('exPaidNew').value = '';
        toast({text: name + ' added'});
      } catch(err){ toast({text: err.message, err: true}); }
    };
    F('exPaidNew').addEventListener('keydown', e => {
      if (e.key === 'Enter'){ e.preventDefault(); e.stopPropagation(); F('exPaidNewSave').click(); }
      if (e.key === 'Escape'){ e.stopPropagation(); pick.value = lastPick; F('exPaidNewF').hidden = true; }
    });
  }
  sheet.querySelector('form').addEventListener('submit', e => { e.preventDefault(); submit(false); });
  F('exAgain') && (F('exAgain').onclick = () => submit(true));
  sheet.querySelector('form').addEventListener('keydown', e => {
    if (e.key !== 'Enter' || e.isComposing) return;
    if (e.ctrlKey || e.metaKey){ e.preventDefault(); submit(!edit); return; }
    if (enterNext() && e.target.matches('input:not(#exAmt)')){
      e.preventDefault();
      const supplierInputs = supplierKeys.map(key => F('supplier_' + key));
      const supplierIndex = supplierInputs.indexOf(e.target);
      if (supplierIndex >= 0){ (supplierInputs[supplierIndex + 1] || F('exSave')).focus(); return; }
      if (e.target === F('exDiscountValue')){ F('exCat').focus(); return; }
      const order = ['exDesc','exAmt','exCat','exDate','exVch','exQty','exRate','exBasis'].map(F).filter(x => x && x.offsetParent !== null); const n = order[order.indexOf(e.target) + 1]; if (n) n.focus(); else submit(false); }
  });
  F('exDel') && (F('exDel').onclick = () => { closeSheet(); deleteItem(item.id, item); });
  if (focusAtt){ F('exAtt').scrollIntoView({block: 'nearest'}); $('.att-btn', F('exAtt'))?.focus(); }
  else (edit ? F('exAmt') : F('exDesc')).focus({preventScroll: true});
}

function reviewDuplicateDialog(matches, count, batch){
  return new Promise(resolve => {
    const dialog = document.createElement('dialog');
    dialog.className = 'duplicate-review';
    dialog.setAttribute('aria-labelledby', 'duplicateTitle');
    dialog.innerHTML = `<form method="dialog">
      <div class="sheet-head"><h2 id="duplicateTitle">Possible duplicate</h2></div>
      <div class="sheet-body"><p class="muted">Review the existing ${count === 1 ? 'entry' : 'entries'} before saving.</p>
        <div class="duplicate-matches">${matches.map(x => `<details><summary><strong>${batch ? 'Line ' + x.line + ' · ' : ''}${esc(x.description)}</strong>
          <span>${esc(dmy(x.date))} · ${esc(x.voucher ? 'Voucher ' + x.voucher : 'No voucher')} · ${esc(money(x.amount))}</span></summary>
          <p>${x.direction === 'adjustment' ? 'Adjustment' : 'Expense'} · Qty ${esc(qtyUnitFmt(x.qty, x.unit))}${x.rate == null ? '' : ' · Rate Rs ' + esc(String(x.rate))}</p></details>`).join('')}</div>
        ${count > matches.length ? `<p class="muted">${count - matches.length} more matching entries.</p>` : ''}
      </div>
      <div class="sheet-foot"><button class="btn" value="cancel" autofocus>Back to entry</button><span class="spacer"></span><button class="btn primary" value="save">Save anyway</button></div>
    </form>`;
    dialog.addEventListener('keydown', e => e.stopPropagation());
    dialog.addEventListener('close', () => {
      const confirmed = dialog.returnValue === 'save';
      dialog.remove();
      resolve(confirmed);
    }, {once:true});
    document.body.append(dialog);
    dialog.showModal();
  });
}
async function saveWithDuplicateReview(path, method, body){
  const data = {...body, review_duplicates:true};
  for (;;){
    const result = await api(path, {method, body: JSON.stringify(data)});
    if (!result.duplicates) return result;
    if (!await reviewDuplicateDialog(result.duplicates, result.duplicate_count, path === 'expenses/batch')) return null;
    data.reviewed_duplicates = result.duplicate_review;
  }
}

async function saveSupplierPurchase(body, mode, payNow, paidFrom, opts = {}){
  try {
    if (body.direction === 'adjustment'){
      toast({text:'Adjustment (subtract) ke saath udhaar ya part payment nahi hota. Type Expense chunain.', err:true}); return {ok:false};
    }
    const supplierName = (body.supplier?.name || '').trim();
    if (!supplierName){ toast({text:'Udhaar/part payment ke liye supplier ka naam likhein (Supplier and purchase details).', err:true}); return {ok:false}; }
    const total = Math.round(body.amount);
    if (!(total > 0)) throw Error('Bill amount 0 se bada hona chahiye.');
    const ops = opts.ops || {bill: crypto.randomUUID().replaceAll('-',''), settle: crypto.randomUUID().replaceAll('-','')};
    const billFields = {party: supplierName, reference: body.voucher || '', description: body.description, invoice_date: body.date, amount: total,
      party_id: body.party_id || null, account_id: body.account_id || null, ...(body.construction ? {construction:body.construction} : {})};
    const newOp = () => crypto.randomUUID().replaceAll('-','');
    let bill;
    if (ops.created){   // saved by an earlier try in this form; reusing its operation with new details would be refused
      if (JSON.stringify(ops.created.fields) !== JSON.stringify(billFields)){
        const enc = encodeURIComponent(body.ledger_id);
        const cur = ((await api('payables?ledger=' + enc)).items || []).find(x => x.id === ops.created.id);
        if (!cur) throw Error('The bill saved a moment ago was not found. Open Payables to check it.');
        await api('payables/edit?ledger=' + enc, {method:'POST', body:JSON.stringify({op_id: newOp(), bill_id: cur.id, revision: cur.revision,
          party: billFields.party, reference: billFields.reference, description: billFields.description,
          invoice_date: billFields.invoice_date, due_date: cur.due_date || null, amount: billFields.amount})});
        ops.created.fields = billFields;
      }
      bill = {bill_id: ops.created.id};
    } else {
      bill = await api('payables?ledger=' + encodeURIComponent(body.ledger_id), {method:'POST', body:JSON.stringify({op_id: ops.bill, ...billFields})});
      ops.created = {id: bill.bill_id, fields: billFields};
    }
    let expenseId = null;
    if (mode === 'partial'){
      const source = body.paid_from || paidFrom?.defaults?.[body.ledger_id] || null;
      const payload = {
        op_id: ops.settle, bill_id: bill.bill_id, payment_account_id: source,
        expense: {date: body.date, voucher: body.voucher ? 'P-' + body.voucher : 'PAY',
                  description: body.description + ' — payment', amount: Math.round(payNow),
                  category: body.category, subcategory: body.subcategory, supplier: body.supplier},
        review_duplicates: true,
      };
      // Same payment details: same operation (a lost reply never pays twice). Changed details: a new operation.
      const paySig = JSON.stringify([payload.bill_id, payload.payment_account_id, payload.expense]);
      if (ops.paySig && ops.paySig !== paySig) payload.op_id = ops.settle = newOp();
      ops.paySig = paySig;
      for (;;){
        const result = await api('payables/settle?ledger=' + encodeURIComponent(body.ledger_id),
          {method:'POST', body:JSON.stringify(payload)});
        if (!result.duplicates){ expenseId = result.expense_id; break; }
        if (!await reviewDuplicateDialog(result.duplicates, result.duplicate_count, false)) return {ok:false};
        payload.reviewed_duplicates = result.duplicate_review;
      }
    }
    invalidate(body.ledger_id);
    const L = findLedger(body.ledger_id);
    toast({text: mode === 'unpaid' ? 'Supplier bill saved as unpaid' : 'Part payment saved',
      sub: mode === 'unpaid' ? `${money(total)} · ${L ? L.name : ''} · receipt will attach to the first payment` : `${money(total)} · ${L ? L.name : ''}`});
    await refreshView(opts);
    return {ok:true, expenseId, billId: mode === 'unpaid' ? bill.bill_id : null};
  } catch(e){ toast({text:e.message, err:true}); return {ok:false}; }
}
async function saveExpense(body, id, opts = {}){
  try {
    const res = await saveWithDuplicateReview(id ? 'expense/' + encodeURIComponent(id) : 'expenses', id ? 'PUT' : 'POST', body);
    if (!res) return false;
    invalidate(body.ledger_id);
    const L = findLedger(body.ledger_id);
    const newId = res.id;
    toast({text: id ? 'Changes saved' : (opts.label || 'Expense saved'), sub: `${money(body.amount)} · ${L ? L.name : ''}`,
      action: id ? null : 'Undo', onAction: id ? null : async () => { try { await api('expense/' + encodeURIComponent(newId), {method:'DELETE'}); invalidate(body.ledger_id); toast({text:'Expense removed'}); refreshView(); } catch(e){ toast({text: e.message, err:true}); } }});
    S.highlight = newId;
    await refreshView(opts);
    return newId || id || true;
  } catch(e){ id ? linkedErrorToast(e, {...body, id}) : toast({text: e.message, err:true}); return false; }
}
async function refreshView(opts = {}){
  const r = route();
  if (r.view === 'dashboard' && opts.stay){
    // keep the quick-add form in place; refresh everything around it
    const keepDate = $('#qaDate')?.value;
    await render(); const qd = $('#qaDate'); if (qd && keepDate) qd.value = keepDate; $('#qaDesc')?.focus(); return;
  }
  await render();
}

/* ---------- Register sheet ---------- */
function openRegister(l){
  const edit = !!l; let type = l?.type || 'plot';
  const sheet = openSheet(`
  <form class="sheet" id="rgForm" novalidate autocomplete="off" role="dialog" aria-modal="true" aria-labelledby="rgTitle">
    <div class="sheet-head"><h2 id="rgTitle">${edit ? 'Edit Register' : 'New Register'}</h2><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body">
      ${edit ? '' : `<div class="seg full" id="rgType" role="group" aria-label="Register type"><button type="button" data-v="plot" aria-pressed="true">Plot / Project</button><button type="button" data-v="general" aria-pressed="false">General / Home</button></div>`}
      <div class="field"><label for="rgName">Name</label><input class="input" id="rgName" maxlength="150" placeholder="e.g. Plot No. 884" value="${esc(l?.name || '')}"></div>
      <div class="field"><label for="rgAddr">Address or note</label><input class="input" id="rgAddr" maxlength="500" placeholder="Location or purpose" value="${esc(l?.address || '')}"></div>
      <div class="field"><label for="rgOpen" id="rgOpenL"></label><input class="input money" id="rgOpen" inputmode="decimal" placeholder="0" value="${l && +l.opening ? esc(l.opening) : ''}"><div class="hint" id="rgOpenH"></div></div>
    </div>
    <div class="sheet-foot"><span class="spacer"></span><button type="button" class="btn" data-close>Cancel</button><button class="btn primary" type="submit">${edit ? 'Save Changes' : 'Create Register'}</button></div>
  </form>`);
  const lab = () => { $('#rgOpenL', sheet).textContent = type === 'plot' ? 'Plot purchase cost (PKR)' : 'Opening balance (PKR)'; $('#rgOpenH', sheet).textContent = type === 'plot' ? 'Shown as the first line in reports and Excel.' : 'Leave empty to start from zero.'; };
  lab();
  $('#rgType', sheet)?.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; type = b.dataset.v; $$('#rgType button', sheet).forEach(x => x.setAttribute('aria-pressed', x === b)); lab(); });
  $('form', sheet).addEventListener('submit', async e => {
    e.preventDefault();
    const name = $('#rgName', sheet).value.trim(); const opening = parseAmount($('#rgOpen', sheet).value) ?? 0;
    if (!name){ $('#rgName', sheet).classList.add('invalid'); $('#rgName', sheet).focus(); return; }
    if (Number.isNaN(opening) || opening < 0){ $('#rgOpen', sheet).classList.add('invalid'); $('#rgOpen', sheet).focus(); return; }
    try {
      const body = {name, type, address: $('#rgAddr', sheet).value.trim(), opening};
      const res = edit ? await api('ledger/' + encodeURIComponent(l.id), {method:'PUT', body: JSON.stringify(body)}) : await api('ledgers', {method:'POST', body: JSON.stringify(body)});
      closeSheet(); toast({text: edit ? 'Register updated' : 'Register created', sub: name});
      await loadLedgers(); go('ledger', res.id || l.id, edit);
    } catch(err){ toast({text: err.message, err:true}); }
  });
  $('#rgName', sheet).focus({preventScroll: true});
}

/* ---------- Theme ----------
   Bug fixed in 2.1: the theme was written as JSON and then overwritten as a raw string, so
   reading it back failed and every launch reset to "System". The choice is now saved with
   the data on the computer (and in localStorage on phones), and applied before first paint. */
function themePref(){
  const d = document.documentElement.dataset.themePref;
  if (!K.info.remote && d) return d;
  let t = null; try { t = localStorage.getItem('kb.theme'); } catch(e){}
  return ['light','dark','system'].includes(t) ? t : 'system';
}
function applyTheme(t){ if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme; }
function setTheme(t, persist){
  applyTheme(t); document.documentElement.dataset.themePref = t;
  try { localStorage.setItem('kb.theme', t); } catch(e){}
  if (persist && !K.info.remote && !MOCK) api('settings', {method:'PUT', body: JSON.stringify({theme: t})}).catch(err => toast({text: err.message, err: true}));
}

/* ---------- Reports ---------- */
const PERIODS = [['all','All Time'],['month','This Month'],['last','Last Month'],['year','This Year'],['custom','Custom']];
function periodRange(p, from, to){
  const d = new Date(), y = d.getFullYear(), m = d.getMonth();
  const iso = x => x.toLocaleDateString('en-CA');
  if (p === 'month') return [iso(new Date(y, m, 1)), iso(new Date(y, m + 1, 0))];
  if (p === 'last') return [iso(new Date(y, m - 1, 1)), iso(new Date(y, m, 0))];
  if (p === 'year') return [`${y}-01-01`, `${y}-12-31`];
  if (p === 'custom') return [from || '', to || ''];
  if (/^m:\d{4}-\d{2}$/.test(p)){ const [yy, mm] = p.slice(2).split('-').map(Number); return [iso(new Date(yy, mm - 1, 1)), iso(new Date(yy, mm, 0))]; }
  return ['', ''];
}
/* Period list: the fixed choices plus every earlier month that has entries (newest first), so a
   month-end statement for any past month is one pick away. */
function periodOptions(items){
  const d = new Date(), cur = d.toLocaleDateString('en-CA').slice(0, 7), last = new Date(d.getFullYear(), d.getMonth() - 1, 1).toLocaleDateString('en-CA').slice(0, 7);
  const months = [...new Set((items || []).map(x => x.date.slice(0, 7)))].filter(m => m !== cur && m !== last).sort().reverse().slice(0, 36);
  if (/^m:/.test(S.rep?.period || '') && !months.includes(S.rep.period.slice(2))) months.push(S.rep.period.slice(2));
  const label = m => { const [y, mo] = m.split('-'); return `${MON_LONG[+mo - 1]} ${y}`; };
  return [...PERIODS.slice(0, 3), ...months.map(m => ['m:' + m, label(m)]), ...PERIODS.slice(3)];
}
const MON_LONG = ['January','February','March','April','May','June','July','August','September','October','November','December'];
async function viewReport(r){
  if (!S.ledgers.length) await loadLedgers();
  if (!S.ledgers.length) return `<div class="page-head"><div><h1 class="title">Reports</h1></div></div><div class="card">${emptyState(I.doc, 'No registers yet', 'Create a register to produce statements.', `<button class="btn primary" data-action="new-register">${I.plus} New Register</button>`)}</div>`;
  const id = findLedger(r.id) ? r.id : (S.rep?.id && findLedger(S.rep.id) ? S.rep.id : defaultLedgerId());
  const ex = K.prefs?.export || {}, rp = K.prefs?.report || {};
  S.rep = {period: 'all', summary: ex.pdf_summary !== false, vouchers: !!ex.pdf_vouchers, receipts: !!ex.pdf_receipts, mode: rp.mode || 'full', notes: '', ...(S.rep || {}), id};
  const d = await api('ledger/' + encodeURIComponent(id));
  S.rep.data = d;
  return `
  <div class="page-head qp-report-heading"><div><div class="qp-report-overline">FINANCIAL DOCUMENTS / EXPORTS</div><h1 class="title">Reports<span class="qp-title-accent">.</span></h1><div class="subtitle">Build a clear statement while preserving your original Excel and PDF formats.</div></div><div class="qp-report-heading-actions"><button class="btn primary lg" id="rpPdf">${I.pdf} Download PDF</button></div></div>
  ${K.reportLibrary ? K.reportLibrary(findLedger(id)) : ''}
  <div class="qp-report-workspace"><div class="report-layout qp-report-layout">
    <section class="card report-side qp-report-side"><div class="qp-report-panel-heading"><div class="qp-section-kicker">REPORT BUILDER</div><h2>Prepare a statement</h2><p>Choose what to include, then preview or download.</p></div>
      <div class="qp-report-control-group"><div class="qp-report-control-heading"><span>01</span> SOURCE & PERIOD</div>
      <div class="field"><label for="rpLedger">Register</label><select class="input" id="rpLedger">${S.ledgers.map(l => `<option value="${esc(l.id)}" ${l.id === id ? 'selected' : ''}>${esc(l.name)}</option>`).join('')}</select></div>
      <div class="field"><label for="rpPeriod">Period</label><select class="input" id="rpPeriod">${periodOptions(d.items).map(([k, t]) => `<option value="${k}" ${S.rep.period === k ? 'selected' : ''}>${t}</option>`).join('')}</select></div>
      <div class="form-grid" id="rpCustom" style="grid-template-columns:1fr 1fr;${S.rep.period === 'custom' ? '' : 'display:none'}">
        <div class="field"><label for="rpFrom">From</label><input class="input" type="date" id="rpFrom" value="${esc(S.rep.from || '')}"></div>
        <div class="field"><label for="rpTo">To</label><input class="input" type="date" id="rpTo" value="${esc(S.rep.to || '')}"></div></div>
      </div><div class="qp-report-control-group"><div class="qp-report-control-heading"><span>02</span> FORMAT & CONTENT</div>
      ${K.info.remote ? '' : `<div class="field"><label for="rpOutput">PDF output</label><select class="input" id="rpOutput"><option value="" ${!S.rep.book ? 'selected' : ''}>Financial report</option><option value="bills" ${S.rep.book === 'bills' ? 'selected' : ''}>Print Bills (PDF)</option><option value="combined" ${S.rep.book === 'combined' ? 'selected' : ''}>Project Report + Bills</option><option value="handover" ${S.rep.book === 'handover' ? 'selected' : ''}>Final Project Handover</option></select></div>`}
      <p class="faint" id="rpBillHelp" ${S.rep.book ? '' : 'hidden'}>Bills follow voucher order. Every attachment reference is retained. The PDF index shows included, missing and unreadable counts; check warnings before printing.</p>
      <div class="field" id="rpReportType"><span class="lbl">Report</span><div class="seg full" id="rpMode" role="group" aria-label="Report type"><button type="button" data-v="full" aria-pressed="${S.rep.mode !== 'summary'}">Full statement</button><button type="button" data-v="summary" aria-pressed="${S.rep.mode === 'summary'}">One-page summary</button></div></div>
      <div class="field" id="rpIncludeOptions"><span class="lbl">Include</span>
        <label class="check"><input type="checkbox" id="rpSum" ${S.rep.summary !== false ? 'checked' : ''}> Summary by category</label>
        ${S.ledgers.find(l => l.id === id)?.type === 'plot' ? `<label class="check"><input type="checkbox" id="rpVch" ${S.rep.vouchers ? 'checked' : ''}> Voucher subtotals</label>` : ''}
        <label class="check"><input type="checkbox" id="rpRcpt" ${S.rep.receipts ? 'checked' : ''}> Mark entries that have receipts</label>
        ${K.info.remote ? '' : `<button class="btn plain sm" data-go="settings" data-sec-link="branding" style="align-self:flex-start;padding:0">Business name, logo &amp; signatures…</button>`}</div>
      <div class="field" id="rpNoteField"><label for="rpNotes">Notes on this report <span class="faint">(optional)</span></label><textarea class="input" id="rpNotes" rows="2" maxlength="600" placeholder="e.g. Figures checked against site vouchers.">${esc(S.rep.notes || '')}</textarea></div>
      </div><div class="qp-report-control-group qp-report-export-group"><div class="qp-report-control-heading"><span>03</span> PREVIEW & DOWNLOAD</div>
      <div class="report-figs" id="rpFigs" aria-live="polite"></div>
      <p class="faint qp-report-narrow-hint">Preview appears on wide screens. Use Open &amp; Print to view the PDF here.</p>
      <div style="display:flex;flex-direction:column;gap:8px">
        <button class="btn primary lg" id="rpPdfBottom">${I.pdf} Download PDF</button>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px"><button class="btn" id="rpXlsx">${I.table} Excel</button><button class="btn" id="rpOpen">${I.open} Open &amp; Print</button></div>
        <button class="btn" id="rpShare" hidden>${I.upload} Share PDF…</button>
      </div>
      <div class="faint qp-report-footnote">Excel keeps your original simple register layout. The PDF is a formatted statement with category summary and running balance.</div></div>
    </section>
    <section class="card preview qp-report-preview" id="rpPreview" aria-label="PDF statement preview">${MOCK ? `<div class="loading">${emptyState(I.doc, 'Statement preview', 'The live PDF preview appears here in the desktop app.')}</div>` : `<div class="loading"><span class="spinner"></span></div><iframe id="rpFrame" title="PDF preview"></iframe>`}</section>
  </div></div>`;
}
viewReport.after = () => {
  K.bindReportLibrary && K.bindReportLibrary();
  if (!S.rep?.data) return;
  const sync = () => {
    const [from, to] = periodRange(S.rep.period, S.rep.from, S.rep.to);
    const d = S.rep.data, l = d.ledger;
    $('#rpReportType').hidden = !!S.rep.book;
    $('#rpSum').disabled = S.rep.book === 'handover';
    $('#rpSum').checked = S.rep.book === 'handover' || S.rep.summary !== false;
    $('#rpIncludeOptions').hidden = S.rep.book === 'bills';
    $('#rpNoteField').hidden = S.rep.book === 'bills';
    const pdfLabel = I.pdf + (S.rep.book === 'bills' ? ' Download Bills PDF' : S.rep.book === 'handover' ? ' Download Final Handover' : S.rep.book === 'combined' ? ' Download Report + Bills' : ' Download PDF');
    $('#rpPdf').innerHTML = pdfLabel;
    $('#rpPdfBottom').innerHTML = pdfLabel;
    // A custom period whose From is after To is contradictory: show a clear,
    // field-linked error, hide provisional figures and block every export.
    const reversed = S.rep.period === 'custom' && !!(from && to && from > to);
    let err = $('#rpDateErr');
    if (!err){ err = document.createElement('p'); err.id = 'rpDateErr'; err.className = 'field-error danger'; err.style.margin = '6px 0 0'; err.setAttribute('role', 'alert'); $('#rpCustom').after(err); }
    err.textContent = reversed ? 'From date must be on or before To date. Change one of the dates to see figures and download.' : '';
    err.hidden = !reversed;
    ['rpFrom', 'rpTo'].forEach(k => { const f = $('#' + k); f.classList.toggle('invalid', reversed); if (reversed){ f.setAttribute('aria-invalid', 'true'); f.setAttribute('aria-describedby', 'rpDateErr'); } else { f.removeAttribute('aria-invalid'); f.removeAttribute('aria-describedby'); } });
    ['rpPdf', 'rpPdfBottom', 'rpXlsx', 'rpOpen', 'rpShare'].forEach(k => { const b = $('#' + k); if (b) b.disabled = reversed; });
    const fr = $('#rpFrame');
    $('#rpPreview').hidden = reversed;
    if (reversed){
      $('#rpFigs').innerHTML = '<div class="muted">Figures appear once the dates are in order.</div>';
      S.rep.qs = '';
      clearTimeout(sync.t);
      clearTimeout(sync.f);
      if (fr?.hasAttribute('src')){
        fr.onload = null;
        fr.removeAttribute('src');
      }
      return;
    }
    const before = d.items.filter(x => from && x.date < from).reduce((a, x) => a + signed(x), 0);
    const items = d.items.filter(x => (!from || x.date >= from) && (!to || x.date <= to));
    const sum = items.reduce((a, x) => a + signed(x), 0);
    const bf = +l.opening + before;
    $('#rpFigs').innerHTML = `<div><span class="muted">${from ? 'Brought forward' : (l.type === 'plot' ? 'Plot purchase price' : 'Opening')}</span><b>${money(bf)}</b></div><div><span class="muted">Expenses (${items.length})</span><b>${money(sum)}</b></div><div style="border-top:1px solid var(--line);padding-top:10px"><span style="font-weight:600">Closing total</span><b style="color:var(--accent-text)">${money(bf + sum)}</b></div>`;
    const qs = `ledger=${encodeURIComponent(l.id)}${from ? '&from=' + from : ''}${to ? '&to=' + to : ''}${S.rep.summary === false ? '&summary=0' : ''}${S.rep.vouchers ? '&vouchers=1' : ''}${S.rep.receipts ? '&receipts=1' : ''}${S.rep.mode === 'summary' ? '&mode=summary' : ''}${S.rep.book ? '&book=' + S.rep.book : ''}${S.rep.notes ? '&notes=' + encodeURIComponent(S.rep.notes) : ''}`;
    S.rep.qs = qs;
    if (fr && window.matchMedia('(min-width: 861px)').matches){ clearTimeout(sync.t); sync.t = setTimeout(() => { fr.style.opacity = .4; fr.onload = () => { fr.style.opacity = 1; clearTimeout(sync.f); $('#rpPreview .loading')?.remove(); }; fr.src = '/export.pdf?' + qs + '&inline=1#view=FitH&toolbar=0&navpanes=0'; clearTimeout(sync.f); sync.f = setTimeout(() => { const ld = $('#rpPreview .loading'); if (ld) ld.innerHTML = emptyState(I.doc, 'Preview unavailable', 'Your browser can’t show PDFs inline. Use Open PDF or Download PDF.'); }, 8000); }, 250); }
  };
  if ($('#rpOutput')) $('#rpOutput').onchange = e => { S.rep.book = e.target.value; $('#rpBillHelp').hidden = !S.rep.book; sync(); };
  $('#rpLedger').onchange = e => { S.rep.focusLedger = true; go('report', e.target.value, true); };
  // Keep keyboard position on the Register selector after the report re-renders.
  if (S.rep.focusLedger){ S.rep.focusLedger = false; $('#rpLedger').focus(); }
  $('#rpPeriod').onchange = e => { S.rep.period = e.target.value; $('#rpCustom').style.display = S.rep.period === 'custom' ? '' : 'none'; sync(); };
  $('#rpFrom').onchange = e => { S.rep.from = e.target.value; sync(); };
  $('#rpTo').onchange = e => { S.rep.to = e.target.value; sync(); };
  const savePref = patch => { if (K.info.remote || MOCK) return; api('prefs/set', {method:'POST', body: JSON.stringify(patch)}).then(p => { K.prefs = p; }).catch(() => {}); };
  $('#rpSum').onchange = e => { S.rep.summary = e.target.checked; savePref({export: {pdf_summary: e.target.checked}}); sync(); };
  $('#rpVch') && ($('#rpVch').onchange = e => { S.rep.vouchers = e.target.checked; savePref({export: {pdf_vouchers: e.target.checked}}); sync(); });
  $('#rpRcpt') && ($('#rpRcpt').onchange = e => { S.rep.receipts = e.target.checked; savePref({export: {pdf_receipts: e.target.checked}}); sync(); });
  $('#rpMode').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; S.rep.mode = b.dataset.v; $$('#rpMode button').forEach(x => x.setAttribute('aria-pressed', x === b)); savePref({report: {mode: b.dataset.v}}); sync(); });
  let nt = null;
  const flushNotes = () => { if (nt){ clearTimeout(nt); nt = null; sync(); } };
  $('#rpNotes').oninput = e => { S.rep.notes = e.target.value; clearTimeout(nt); nt = setTimeout(() => { nt = null; sync(); }, 700); };
  if (navigator.canShare && !MOCK){ try { if (navigator.canShare({files: [new File(['x'], 'x.pdf', {type:'application/pdf'})]})){ $('#rpShare').hidden = false;
    $('#rpShare').onclick = async () => { flushNotes(); try { const b = await (await fetch('/export.pdf?' + S.rep.qs)).blob(); await navigator.share({files: [new File([b], (S.rep.data.ledger.name.replace(/[^\w\- ]/g, '') || 'Statement') + ' statement.pdf', {type:'application/pdf'})], title: S.rep.data.ledger.name + ' — statement'}); } catch(e){ if (e.name !== 'AbortError') toast({text:'Sharing didn’t work on this device', err: true}); } }; } } catch(e){} }
  const downloadPdf = () => { flushNotes(); if (S.rep.qs) download('/export.pdf?' + S.rep.qs, S.rep.book ? 'Bill book PDF' : 'PDF statement'); };
  $('#rpPdf').onclick = downloadPdf;
  $('#rpPdfBottom').onclick = downloadPdf;
  $('#rpXlsx').onclick = () => { flushNotes(); if (S.rep.qs) download('/export.xlsx?' + S.rep.qs, 'Excel file'); };
  $('#rpOpen').onclick = () => { if (MOCK) return download('', 'PDF'); flushNotes(); if (S.rep.qs) window.open('/export.pdf?' + S.rep.qs + '&inline=1', '_blank'); };
  sync();
};

/* ---------- Exports ---------- */
async function download(url, label){
  if (MOCK){ toast({text: `${label} export works in the desktop app`, sub: 'This is a browser preview'}); return; }
  const t = toast({text: `Preparing ${label}…`, spinner: true, duration: 0});
  const m = /^\/export\.(xlsx|pdf)\?(.*)$/.exec(url);
  if (m && !K.info.remote){
    try { const q = Object.fromEntries(new URLSearchParams(m[2])); const r = await api('export/save', {method:'POST', body: JSON.stringify({kind: m[1], ...q})});
      t.update({text: `${label} saved to Downloads`, sub: r.name, action: 'Show in Folder', onAction: () => reveal(r.path), icon: 'check', duration: 7000}); }
    catch(e){ t.update({text: e.message, err: true, icon: 'alert', duration: 5000}); }
    return;
  }
  try {
    const r = await fetch(url); if (!r.ok){ let m = 'Export failed'; try { m = (await r.json()).error || m; } catch(e){} throw new Error(m); }
    const blob = await r.blob();
    const cd = r.headers.get('Content-Disposition') || ''; const name = (/filename="([^"]+)"/.exec(cd) || [])[1] || 'KharchaBook-export';
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    t.update({text: `${label} saved to Downloads`, sub: name, icon: 'check', duration: 3800});
  } catch(e){ t.update({text: e.offline ? 'Can’t reach Diwan-e-Hisaab' : e.message, err: true, icon: 'alert', duration: 4500}); }
}
/* Register exports. With a search or date filter active you choose: the filtered entries (with a
   correct brought-forward / running total) or the full register (the original format, unchanged). */
function exportFiltered(kind, id){
  const f = S.filters, qs = new URLSearchParams({ledger: id}); ['from','to','q','direction'].forEach(k => { if (f[k]) qs.set(k, f[k].trim ? f[k].trim() : f[k]); });
  if (f.added) {
    const [start, end] = addedBounds(f.added);
    for (const [key, value] of [['created_from', start], ['created_to', end]]) {
      const date = new Date(value);
      qs.set(key, date.toISOString());
      qs.set(key + '_local', date.toLocaleDateString('en-CA'));
    }
  }
  download(`/export.${kind}?` + qs, kind === 'xlsx' ? 'Filtered Excel file' : 'Filtered PDF statement');
}
function exportChoice(kind, id, anchor){
  const f = S.filters, active = route().view === 'ledger' && S.led?.id === id && (f.q || f.from || f.to || f.added || f.direction);
  const full = () => download(`/export.${kind}?ledger=` + encodeURIComponent(id), kind === 'xlsx' ? 'Excel file' : 'PDF statement');
  if (!active) return full();
  const n = visibleRows().length, label = kind === 'xlsx' ? 'Excel' : 'PDF';
  const desc = [f.direction ? (f.direction==='expense'?'Expenses':'Adjustments') : '', f.added ? ADDED_LABELS[f.added] : '', f.q ? `“${f.q.trim()}”` : '', f.from || f.to ? `${f.from ? fdate(f.from) : 'start'} – ${f.to ? fdate(f.to) : 'latest'}` : ''].filter(Boolean).join(' · ');
  const m = openMenu(anchor || $(`[data-${kind}="${CSS.escape(id)}"]`) || $('[data-action="ledger-menu"]'), `
    <div class="menu-head" aria-hidden="true">Export ${label}</div>
    <button class="mi" data-ex="f">${kind === 'xlsx' ? I.table : I.pdf}<span class="mi-2"><b>Filtered — ${nf.format(n)} ${n === 1 ? 'entry' : 'entries'}</b><small>${esc(desc)}</small></span></button>
    <button class="mi" data-ex="a">${kind === 'xlsx' ? I.table : I.pdf}<span class="mi-2"><b>Full register — ${nf.format(S.items.length)} entries</b><small>${kind === 'xlsx' ? 'Your original Excel layout' : 'Complete statement'}</small></span></button>`);
  m.onclick = ev => { const b = ev.target.closest('[data-ex]'); if (!b) return; closeMenu(); b.dataset.ex === 'f' ? exportFiltered(kind, id) : full(); };
}
const exportXlsx = (id, anchor) => exportChoice('xlsx', id, anchor);
const exportPdf = (id, anchor) => exportChoice('pdf', id, anchor);

/* ---------- Sheets ---------- */
let sheetReturn = null;
async function openContractorAgreements(lid){
  try {
    const endpoint = 'plot-commitments?' + new URLSearchParams({ledger:lid});
    let data = await api(endpoint), selected = null;
    const sheet = openSheet(`<div class="sheet qp-contractor-sheet" role="dialog" aria-modal="true" aria-labelledby="contractorTitle">
      <div class="sheet-head qp-contractor-header"><div><div class="qp-contractor-kicker">PROJECT WORKSPACE / AGREEMENTS</div><h2 id="contractorTitle">Contractor Agreements</h2></div><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
      <div class="sheet-body qp-contractor-body" tabindex="0" role="region" aria-label="Agreements and payments"><div class="qp-contractor-intro"><div class="qp-contractor-kicker">AGREEMENTS & PAYMENTS</div><h3>Keep quotes separate from expenses.</h3><p>Choose an agreement, record its terms and link payments already in your register. Your ledger totals are not changed by agreements.</p></div><form id="contractorForm" class="form-grid qp-contractor-form"><div class="qp-contractor-step c6"><span>01</span><div><strong>Agreement details</strong><p>Contractor, scope and contract value</p></div></div>
      <div class="field c6"><label for="contractorPick">Agreement</label><select class="input" id="contractorPick"></select><div id="contractorSummary" class="qp-contractor-metrics" aria-live="polite"></div></div>
      <div class="field c3"><label for="contractorName">Contractor</label><input class="input" id="contractorName" maxlength="120" required></div>
      <div class="field c3"><label for="contractorPhase">Work / scope or category</label><input class="input" id="contractorPhase" maxlength="120" required></div>
      <details class="c6 qp-contractor-contact"><summary>Contractor contact details (optional)</summary><div class="form-grid">${[['person','Contact person'],['mobile','Mobile number'],['whatsapp','WhatsApp number'],['address','Address']].map(([key,label])=>`<div class="field c3"><label for="contractor_${key}">${label}</label><input class="input" id="contractor_${key}"></div>`).join('')}</div></details>
      <div class="qp-contractor-step c6"><span>02</span><div><strong>Commercial terms</strong><p>Gross quote, discounts and certified work</p></div></div><div class="field c2 qp-contractor-amount"><label for="contractorAgreed">Gross agreement (Rs)</label><input class="input" id="contractorAgreed" type="number" min="0" step="1" required></div>
      <div class="field c2"><label for="contractorDiscountMode">Discount</label><select class="input" id="contractorDiscountMode"><option value="">None</option><option value="fixed">Fixed Rs</option><option value="percent">Percentage %</option></select></div>
      <div class="field c2"><label for="contractorDiscountValue">Discount value</label><input class="input" id="contractorDiscountValue" inputmode="decimal"><div class="hint" id="contractorDiscountPreview"></div></div>
      <div class="field c6 hint">Agreement amounts are quotes, not cash expenses. Link recorded payments below.</div>
      <div class="field c2"><label for="contractorCertified">Certified work amount (optional)</label><input class="input" id="contractorCertified" type="number" min="0" step="1"></div>
      <div class="field c2"><label for="contractorAdjustment">Agreement adjustment (optional)</label><input class="input" id="contractorAdjustment" type="number" step="1"></div>
      <div class="qp-contractor-step c6"><span>03</span><div><strong>Linked payments & advances</strong><p>Choose existing payments without creating any new expense</p></div></div><div class="field c6 qp-contractor-payments"><label for="contractorSearch">Find existing payments by voucher, description or amount</label><input class="input" id="contractorSearch" type="search"><div id="contractorPayments" class="list"></div></div>
      <button type="submit" class="btn primary c6 qp-contractor-save">Save agreement</button></form></div>
      <div class="sheet-foot qp-contractor-footer"><button type="button" class="btn" data-close>Close</button></div></div>`);
    const F = id => $('#' + id, sheet);
    let payments = {};
    function paintPayments(){
      const query=F('contractorSearch').value.trim(); const visible = query ? data.expenses.filter(searchMatcher(query)) : data.expenses.filter(row=>payments[row.id]);
      F('contractorPayments').innerHTML = visible.slice(0,40).map(row =>
        `<div class="settings-row"><div class="main">${esc([row.voucher,row.description,money(signed(row))].filter(Boolean).join(' · '))}</div><select class="input" data-payment="${esc(row.id)}" aria-label="Payment type for ${esc(row.description)}"><option value="">Not linked</option><option value="payment" ${payments[row.id]==='payment'?'selected':''}>Payment</option><option value="advance" ${payments[row.id]==='advance'?'selected':''}>Advance</option></select></div>`).join('') + (visible.length>40 ? '<p class="muted">Showing the first 40 matches. Narrow your search to find more.</p>' : '');
    }
    function choose(id){
      selected = data.items.find(row => row.id===id) || null;
      payments = {...selected?.payments};
      F('contractorName').value = selected?.vendor ?? '';
      F('contractorPhase').value = selected?.phase ?? '';
      for(const key of ['person','mobile','whatsapp','address'])F('contractor_'+key).value=selected?.contact?.[key]||'';
      F('contractorAgreed').value = selected?.discount?.gross ?? selected?.agreed ?? '';
      F('contractorDiscountMode').value = selected?.discount?.mode ?? '';
      F('contractorDiscountValue').value = selected?.discount?.value ?? '';
      agreementPreview();
      F('contractorCertified').value = selected?.certified ?? '';
      F('contractorAdjustment').value = selected?.adjustment ?? 0;
      F('contractorSummary').innerHTML = selected ? `<div class="qp-contractor-summary-grid">
        <div><span>Cash paid</span><strong class="money">${money(selected.paid)}</strong></div>
        <div><span>Includes advances</span><strong class="money">${money(selected.advance)}</strong></div>
        <div><span>Agreement remaining</span><strong class="money">${money(selected.outstanding)}</strong></div>
        <div><span>Certified payable</span><strong class="money">${selected.due==null?'Unknown':money(selected.due)}</strong></div>
      </div>${selected.missing.length?'<p class="qp-contractor-summary-warning">Some linked payments are unavailable. Check the original register before relying on totals.</p>':''}` : '<span class="qp-contractor-summary-empty">Choose an agreement to view its payment status, or create a new one below.</span>';
      paintPayments();
    }
    function paintPicker(id=''){
      F('contractorPick').innerHTML = '<option value="">New agreement</option>' + data.items.map(row => `<option value="${esc(row.id)}">${esc(row.vendor)} · ${esc(row.phase)}</option>`).join('');
      F('contractorPick').value = id;
      choose(id);
    }
    function agreementPreview(){
      const mode=F('contractorDiscountMode').value, gross=F('contractorAgreed').valueAsNumber;
      F('contractorDiscountValue').disabled=!mode;
      if (!Number.isFinite(gross)){ F('contractorDiscountPreview').textContent=''; return; }
      if (!mode){ F('contractorDiscountPreview').textContent=`Discount ${money(0)} · Net agreement ${money(gross)}`; return; }
      try { const d=discountCalculation(gross,mode,F('contractorDiscountValue').value); F('contractorDiscountPreview').textContent=`Discount ${money(d.discount)} · Net agreement ${money(d.net)}`; }
      catch(err){ F('contractorDiscountPreview').textContent=err.message; }
    }
    ['contractorAgreed','contractorDiscountValue'].forEach(id=>F(id).addEventListener('input',agreementPreview));
    F('contractorDiscountMode').addEventListener('change',agreementPreview);
    F('contractorPick').onchange = () => choose(F('contractorPick').value);
    F('contractorSearch').oninput = paintPayments;
    F('contractorPayments').onchange = event => {
      const select = event.target.closest('[data-payment]');
      if (!select) return;
      if (select.value) payments[select.dataset.payment] = select.value;
      else delete payments[select.dataset.payment];
    };
    F('contractorForm').onsubmit = async event => {
      event.preventDefault();
      const button = F('contractorForm').querySelector('[type="submit"]');
      const read = id => F(id).value === '' ? null : F(id).valueAsNumber;
      button.disabled = true;
      try {
        const previous = new Set(data.items.map(row => row.id));
        const calculation=discountCalculation(read('contractorAgreed'),F('contractorDiscountMode').value,F('contractorDiscountValue').value);
        data = await api(endpoint,{method:'PUT',body:JSON.stringify({id:selected?.id,vendor:F('contractorName').value,phase:F('contractorPhase').value,
          agreed:calculation.net,discount:calculation.details,certified:read('contractorCertified'),adjustment:read('contractorAdjustment') ?? 0,contact:Object.fromEntries(['person','mobile','whatsapp','address'].map(key=>[key,F('contractor_'+key).value.trim()])),payments})});
        paintPicker(selected?.id || data.items.find(row => !previous.has(row.id))?.id);
        toast({text:'Agreement saved'});
      } catch (err) { toast({text:err.message,err:true}); }
      finally { button.disabled = false; }
    };
    paintPicker();
  } catch (err) { toast({text:err.message,err:true}); }
}


async function openHeadBudgets(lid){
  try {
    let period = {from:'', to:''};
    const load = async () => api('plot-budget?' + new URLSearchParams({ledger: lid, scope: 'head', ...(period.from?{from:period.from}:{}), ...(period.to?{to:period.to}:{})}));
    let data = await load();
    const state = await (K.accountingState ? K.accountingState(true) : api('accounting/state'));
    const heads = (state.accounts || []).filter(a => a.account_type === 'expense' && !a.grouping && a.active);
    const sheet = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="headBudgetTitle">
      <div class="sheet-head"><h2 id="headBudgetTitle">Head budgets</h2><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
      <div class="sheet-body"><p class="muted">Set a simple budget for each expense head in this register. Spent comes from the same reviewed entries as Profit &amp; Loss and Project Report. Plot purchases stay property, not expense.</p>
      <form id="hbPeriod" class="form-grid qp-budget-target-form" style="margin-bottom:12px"><div class="field c3"><label for="hbFrom">From (optional)</label><input class="input" id="hbFrom" type="date"></div><div class="field c3"><label for="hbTo">To (optional)</label><input class="input" id="hbTo" type="date"></div><button type="submit" class="btn c3">Show period</button></form>
      <div id="hbRows"></div>
      <form id="hbForm" class="form-grid" style="margin-top:12px">
        <div class="field c6"><label for="hbHead">Expense head</label><select class="input" id="hbHead" required><option value="">Choose a head</option>${heads.map(a => `<option value="${esc(a.id)}">${esc((a.code ? a.code + '  ' : '') + (a.name || ''))}</option>`).join('')}</select></div>
        <div class="field c3"><label for="hbAmount">Budget (Rs)</label><input class="input" id="hbAmount" type="number" min="0" max="1000000000000" step="1" placeholder="blank to remove"></div>
        <button type="submit" class="btn primary c3">Save head budget</button>
      </form></div>
      <div class="sheet-foot"><button type="button" class="btn" data-close>Close</button></div></div>`);
    const F = id => $('#' + id, sheet);
    const render = () => {
      const hb = data.head_budgets || data || {};
      const items = hb.items || [];
      const periodNote = (hb.from || hb.to) ? `<p class="faint ac-footnote">Budget and spent shown for ${esc([hb.from, hb.to].filter(Boolean).join(' to '))}.</p>` : '';
      F('hbRows').innerHTML = `<div class="tbl-wrap"><table class="tbl ac-table" aria-label="Budget vs actual by head"><thead><tr><th>Head</th><th class="r">Budget</th><th class="r">Spent</th><th class="r">Left</th><th class="r">%</th><th></th></tr></thead><tbody>${items.length ? items.map(r => {
        const tone = r.over ? 'bad' : r.near ? 'warn' : 'good';
        const pct = r.percent == null ? '—' : (nf.format(r.percent) + '%');
        const leftLabel = r.over ? ('Over by ' + money(r.spent - r.budget)) : money(r.left);
        return `<tr><td data-label="Head"><b>${esc(r.code || '')}</b> ${esc(r.name || '')}</td><td class="r" data-label="Budget">${money(r.budget)}</td><td class="r" data-label="Spent"><b>${money(r.spent)}</b></td><td class="r ac-budget-left ${tone}" data-label="Left">${esc(leftLabel)}</td><td class="r ac-budget-pct ${tone}" data-label="%">${esc(pct)}</td><td data-label="Edit"><button type="button" class="btn sm" data-hb-edit="${esc(r.account_id)}" data-hb-budget="${r.budget}">Edit</button></td></tr>`;
      }).join('') : '<tr><td colspan="6">No head budgets set yet. Choose a head below and save a budget.</td></tr>'}</tbody></table></div>${periodNote}`;
    };
    F('hbPeriod').onsubmit = async e => {
      e.preventDefault();
      try { period = {from: F('hbFrom').value || '', to: F('hbTo').value || ''}; data = await load(); render(); }
      catch (err) { toast({text:err.message,err:true}); }
    };
    F('hbRows').onclick = e => {
      const b = e.target.closest('[data-hb-edit]'); if (!b) return;
      F('hbHead').value = b.dataset.hbEdit || '';
      F('hbAmount').value = b.dataset.hbBudget || '';
      F('hbAmount').focus();
    };
    F('hbForm').onsubmit = async e => {
      e.preventDefault();
      const btn = e.submitter || F('hbForm').querySelector('button[type=submit]');
      if (btn) btn.disabled = true;
      try {
        const account_id = F('hbHead').value;
        const v = F('hbAmount').value === '' ? null : F('hbAmount').valueAsNumber;
        await api('plot-budget?' + new URLSearchParams({ledger: lid}), {method:'PUT', body: JSON.stringify({scope:'head', head_budgets: {[account_id]: v}})});
        data = await load();
        render();
        toast({text:'Head budget saved'});
      } catch (err) { toast({text:err.message,err:true}); }
      finally { if (btn) btn.disabled = false; }
    };
    render();
  } catch (err) { toast({text:err.message,err:true}); }
}

async function openPlotBudget(lid){
  try {
    const endpoint = 'plot-budget?' + new URLSearchParams({ledger:lid});
    let data = await api(endpoint);
    const sheet = openSheet(`<div class="sheet qp-project-budget" role="dialog" aria-modal="true" aria-labelledby="budgetTitle">
      <div class="sheet-head qp-budget-header"><div><div class="qp-budget-overline">PROJECT WORKSPACE / BUDGET</div><h2 id="budgetTitle">Project Budget</h2></div><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
      <div class="sheet-body qp-budget-body"><div class="qp-budget-intro"><span class="qp-budget-intro-label">FINANCIAL PLAN</span><h3>One target. A clear view of actual spending.</h3><p>Plot acquisition and construction are shown separately, without counting either twice.</p></div><form id="projectBudgetForm" class="form-grid qp-budget-target-form"><div class="field c3"><label for="projectBudget">Total project budget (Rs)</label><input class="input" id="projectBudget" type="number" min="0" max="1000000000000" step="1"></div><button type="submit" class="btn primary c3">Save project budget</button></form><div id="projectBudgetSummary" class="qp-budget-summary" aria-live="polite"></div><details class="qp-budget-advanced"><summary>Advanced: category budgets and commitments</summary><p class="muted">Forecast uses the larger of estimated remaining cost or outstanding commitments.</p>
      <div id="budgetRows"></div><form id="budgetForm" class="form-grid">
      <div class="field c6"><label for="budgetPhase">Phase or expense category</label><input class="input" id="budgetPhase" list="budgetPhases" maxlength="120" required><datalist id="budgetPhases"></datalist></div>
      <div class="field c3"><label for="budgetAmount">Budget (Rs)</label><input class="input" id="budgetAmount" type="number" min="0" max="1000000000000" step="1"></div>
      <div class="field c3"><label for="budgetRemaining">Estimated remaining (Rs)</label><input class="input" id="budgetRemaining" type="number" min="0" max="1000000000000" step="1"></div>
      <button type="submit" class="btn primary c6">Save assumptions</button></form></details></div>
      <div class="sheet-foot qp-budget-footer"><button type="button" class="btn" data-close>Close</button></div></div>`);
    const F = id => $('#' + id, sheet);
    const value = amount => amount == null ? '—' : money(amount);
    const renderBudget = () => {
      F('projectBudget').value=data.target ?? '';
      const percent = data.used_percent == null ? '—' : data.used_percent.toFixed(1)+'%';
      const progressWidth = data.used_percent == null ? 0 : Math.max(0,Math.min(100,data.used_percent));
      F('projectBudgetSummary').innerHTML = `
        <div class="qp-budget-kpis">
          <div class="qp-budget-kpi primary"><span>Actual total project cost</span><strong class="money">${value(data.actual)}</strong><small>All project spending</small></div>
          <div class="qp-budget-kpi"><span>Budget target</span><strong class="money">${value(data.target)}</strong><small>Set using the field above</small></div>
          <div class="qp-budget-kpi"><span>Budget remaining</span><strong class="money">${value(data.remaining)}</strong><small>Against the overall target</small></div>
        </div>
        <div class="qp-budget-utilization" aria-label="Budget used: ${percent}">
          <div class="qp-budget-utilization-head"><span>Budget used</span><strong>${percent}</strong></div>
          <div class="qp-budget-track"><i style="width:${progressWidth}%"></i></div>
        </div>
        <div class="qp-budget-breakdown">
          <div><span>Plot purchase price</span><strong class="money">${value(data.purchase_price)}</strong></div>
          <div><span>Acquisition fees</span><strong class="money">${value(data.acquisition_fees)}</strong></div>
          <div><span>Total plot acquisition</span><strong class="money">${value(data.plot_cost)}</strong></div>
          <div><span>Construction &amp; other expenses</span><strong class="money">${value(data.construction_cost)}</strong></div>
        </div>`;

      F('budgetRows').innerHTML = `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>Phase</th><th>Budget</th><th>Actual</th><th>Outstanding commitments</th><th>Estimated remaining</th><th>Forecast</th></tr></thead><tbody>${data.items.map((row,index) =>
        `<tr><td><button type="button" class="link" data-budget-index="${index}">${esc(row.phase)}</button></td><td>${value(row.budget)}</td><td>${value(row.actual)}</td><td>${value(row.committed)}</td><td>${value(row.remaining)}</td><td>${value(row.forecast)}</td></tr>`).join('')}</tbody></table></div>`;
      F('budgetPhases').innerHTML = data.items.map(row => `<option value="${esc(row.phase)}"></option>`).join('');
    };
    F('projectBudgetForm').onsubmit=async event=>{event.preventDefault();const button=event.submitter;button.disabled=true;try{const field=F('projectBudget');data=await api(endpoint,{method:'PUT',body:JSON.stringify({scope:'project',target:field.value===''?null:field.valueAsNumber})});renderBudget();toast({text:'Project budget saved'});}catch(err){toast({text:err.message,err:true});}finally{button.disabled=false;}};
    F('budgetRows').onclick = event => {
      const button = event.target.closest('[data-budget-index]');
      if (!button) return;
      const row = data.items[Number(button.dataset.budgetIndex)];
      F('budgetPhase').value = row.phase;
      F('budgetAmount').value = row.budget ?? '';
      F('budgetRemaining').value = row.remaining ?? '';
    };
    F('budgetForm').onsubmit = async event => {
      event.preventDefault();
      const button = F('budgetForm').querySelector('button');
      button.disabled = true;
      const read = id => F(id).value === '' ? null : F(id).valueAsNumber;
      try {
        data = await api(endpoint, {method:'PUT', body:JSON.stringify({phase:F('budgetPhase').value,budget:read('budgetAmount'),remaining:read('budgetRemaining')})});
        renderBudget(); toast({text:'Budget assumptions saved'});
      } catch (err) { toast({text:err.message,err:true}); }
      finally { button.disabled = false; }
    };
    renderBudget();
  } catch (err) { toast({text:err.message,err:true}); }
}

async function openNeedsAttention(lid, opener = document.activeElement){
  try {
    const result = await api('needs-attention?' + new URLSearchParams({ledger:lid}));
    const sheet = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="attentionTitle">
      <div class="sheet-head"><h2 id="attentionTitle">Needs Attention</h2><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
      <div class="sheet-body"><p class="muted">Review suggested checks for this register. Missing receipts or vouchers can be intentional.</p>
      <label for="attentionKind">Show</label> <select class="input" id="attentionKind" aria-label="Review type"></select>
      <div class="na-bulk" id="naBulk" hidden><label class="check"><input type="checkbox" id="naAll"> Select all shown</label>
        <span id="naSelected" class="muted" role="status"></span>
        <button type="button" class="btn sm" id="naNoBill" disabled>Receipt not required</button></div>
      <div id="attentionRows"></div></div>
      <div class="sheet-foot"><button type="button" class="btn" data-close>Close</button></div></div>`, opener);
    const all = [...result.items, ...result.documents, ...result.conflicts, ...(result.optional || [])];
    const groups = {'Missing Receipts':['No receipt attached','Receipt file missing or damaged'], 'No Voucher':['No voucher assigned'], 'Possible Duplicates':['Possible duplicate expense','Same receipt file linked to another entry'], 'Sync Conflicts':['Android sync conflict'], 'Receipt Not Required':['Receipt not required']};
    const kind = $('#attentionKind', sheet), rows = $('#attentionRows', sheet);
    kind.innerHTML = '<option value="">All checks</option>' + Object.keys(groups).map(name => `<option>${esc(name)}</option>`).join('');
    const openReviewedEntry = async (id, focusAtt = false) => {
      try {
        const {items} = await api('ledger/' + encodeURIComponent(lid));
        if (!sheet.isConnected) return;
        const entry = items.find(item => item.id === id);
        if (!entry) { toast({text:'This entry is no longer in the register.',err:true}); return; }
        closeSheet(true);
        await openExpense({ledgerId:lid,item:entry,focusAtt});
      } catch (err) {
        if (sheet.isConnected) toast({text:err.message,err:true});
      }
    };
    const paint = () => {
      const found = all.filter(row => kind.value ? row.flags.some(flag => groups[kind.value]?.includes(flag)) : !row.flags.includes('Receipt not required'));
      rows.replaceChildren();
      $('#naBulk', sheet).hidden = !found.length;
      if (!found.length) { rows.textContent = 'No entries or documents to review.'; return; }
      const fragment = document.createDocumentFragment();
      for (const row of found){
        const pick = document.createElement('label'); pick.className = 'na-pick';
        const box = document.createElement('input'); box.type = 'checkbox'; box.dataset.naId = row.id;
        if (!row.title && row.flags.includes('No receipt attached')) box.dataset.naMissingReceipt = '';
        box.setAttribute('aria-label', 'Select ' + (row.title || row.description || 'entry'));
        pick.append(box);
        // One group per entry: checkbox, details, then that entry's own actions (they used to wrap onto
        // the neighbouring entry's line, so a checkbox looked as if it belonged to the row above).
        const item = document.createElement('div'); item.className = 'na-item';
        const acts = document.createElement('div'); acts.className = 'na-actions';
        item.append(pick); fragment.append(item);
        const button = document.createElement('button');
        button.type = 'button'; button.className = 'm-row';
        const title = document.createElement('b'), detail = document.createElement('div');
        title.textContent = row.title || [row.voucher, row.description, row.amount == null ? '' : money(signed(row))].filter(Boolean).join(' · ');
        detail.className = 'muted'; detail.textContent = [...row.flags, row.detail].filter(Boolean).join(' · ');
        button.append(title, detail);
        button.onclick = () => {
          if (row.title){ closeSheet(true); K.openProjectFile(lid, {supporting:true}); return; }
          openReviewedEntry(row.id);
        };
        item.append(button);
        if (row.flags.includes('No receipt attached')){
          const add=document.createElement('button');add.type='button';add.className='btn sm';add.textContent='Add receipt';
          add.onclick=()=>openReviewedEntry(row.id,true);acts.append(add);
        }
        if (row.flags.includes('No receipt attached') || row.flags.includes('Receipt not required')){
          const optional=row.flags.includes('Receipt not required'), action=document.createElement('button');
          action.type='button';action.className='btn sm';action.textContent=optional?'Receipt required again':'Mark receipt not required';
           action.onclick=async()=>{action.disabled=true;try{await api('receipt-policy?'+new URLSearchParams({ledger:lid}),{method:'PUT',body:JSON.stringify({id:row.id,not_required:!optional})});closeSheet(true);await openNeedsAttention(lid, opener);}catch(err){action.disabled=false;toast({text:err.message,err:true});}};
          acts.append(action);
        }
        if (acts.childElementCount) item.append(acts);
      }
      rows.append(fragment);
    };
    const picked = () => $$('[data-na-missing-receipt]:checked', sheet).map(x => x.dataset.naId);
    const updBulk = () => {
      const selected = $$('[data-na-id]:checked', sheet).length;
      const shown = $$('[data-na-id]', sheet).length;
      const eligible = picked().length;
      const action = $('#naNoBill', sheet);
      action.hidden = !$('[data-na-missing-receipt]', sheet);
      action.disabled = !eligible || eligible > 500;
      action.textContent = eligible ? `Receipt not required (${eligible})` : 'Receipt not required';
      $('#naSelected', sheet).textContent = eligible > 500 ? 'Choose up to 500 missing receipts for one action.' : `${selected} selected`;
      const selectAll = $('#naAll', sheet);
      selectAll.checked = shown > 0 && selected === shown;
      selectAll.indeterminate = selected > 0 && selected < shown;
    };
    sheet.addEventListener('change', e => {
      if (e.target.id === 'naAll') $$('[data-na-id]', sheet).forEach(x => { x.checked = e.target.checked; });
      if (e.target.id === 'naAll' || e.target.matches('[data-na-id]')) updBulk();
    });
    $('#naNoBill', sheet).onclick = async () => {
      const ids = picked(); if (!ids.length) return;
      const btn = $('#naNoBill', sheet); btn.disabled = true;
      try {
        await api('receipt-policy?' + new URLSearchParams({ledger: lid}), {method: 'PUT', body: JSON.stringify({ids, not_required: true})});
        toast({text: `${ids.length} entr${ids.length === 1 ? 'y' : 'ies'} marked “receipt not required”`, sub: 'They no longer show as missing a receipt', duration: 9000, action: 'Undo',
           onAction: async () => { await api('receipt-policy?' + new URLSearchParams({ledger: lid}), {method: 'PUT', body: JSON.stringify({ids, not_required: false})}); closeSheet(true); openNeedsAttention(lid, opener); }});
         closeSheet(true); await openNeedsAttention(lid, opener);
      } catch (err) { btn.disabled = false; toast({text: err.message, err: true}); }
    };
    kind.onchange = () => { paint(); updBulk(); }; paint(); updBulk(); kind.focus();
  } catch (err) { toast({text:err.message,err:true}); }
}

function openSheet(html, opener){
  closeSheet(true);
  sheetReturn = opener || document.activeElement;
  const scrim = document.createElement('div'); scrim.className = 'scrim'; scrim.innerHTML = html;
  scrim.addEventListener('mousedown', e => { if (e.target === scrim) closeSheet(); });
  scrim.addEventListener('click', e => { if (e.target.closest('[data-close]')) closeSheet(); });
  scrim.addEventListener('keydown', e => {
    if (e.key === 'Escape'){ e.preventDefault(); closeSheet(); }
    if (e.key === 'Tab'){ const f = $$('input:not([type=hidden]),select,button,textarea,[tabindex]:not([tabindex="-1"])', scrim).filter(x => !x.disabled && x.offsetParent !== null); if (!f.length) return;
      if (e.shiftKey && document.activeElement === f[0]){ e.preventDefault(); f[f.length - 1].focus(); } else if (!e.shiftKey && document.activeElement === f[f.length - 1]){ e.preventDefault(); f[0].focus(); } }
  });
  $('#layer').appendChild(scrim);
  document.body.style.overflow = 'hidden';
  return scrim;
}
function closeSheet(instant){
  const s = $('#layer .scrim:not(.closing)'); if (!s) return;
  try { s._onClose && s._onClose(); } catch(e){}
  document.body.style.overflow = '';
  if (instant){ s.remove(); return; }
  s.classList.add('closing'); setTimeout(() => s.remove(), 170);
  if (sheetReturn && document.contains(sheetReturn)) sheetReturn.focus();
}
const sheetOpen = () => !!$('#layer .scrim:not(.closing)');

/* ---------- Menus ---------- */
function openMenu(anchor, html){
  closeMenu();
  const m = document.createElement('div'); m.className = 'menu'; m.setAttribute('role', 'menu'); m.innerHTML = html;
  m.querySelectorAll('.mi').forEach(b => b.setAttribute('role', 'menuitem')); const head = m.querySelector('.menu-head'); if (head) m.setAttribute('aria-label', head.textContent.trim());
  document.body.appendChild(m);
  const r = anchor.getBoundingClientRect(), w = m.offsetWidth, h = m.offsetHeight;
  let left = Math.min(window.innerWidth - w - 12, Math.max(12, r.right - w)); let top = r.bottom + 6; if (top + h > window.innerHeight - 12) top = Math.max(12, r.top - h - 6);
  m.style.left = left + 'px'; m.style.top = top + 'px';
  setTimeout(() => m.querySelector('.mi')?.focus(), 10);
  m.addEventListener('keydown', e => { const items = $$('.mi', m); const i = items.indexOf(document.activeElement);
    if (e.key === 'ArrowDown'){ e.preventDefault(); items[(i + 1) % items.length].focus(); } else if (e.key === 'ArrowUp'){ e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); } else if (e.key === 'Escape'){ closeMenu(); anchor.focus(); } });
  return m;
}
function closeMenu(){ $$('.menu').forEach(m => m.remove()); }
document.addEventListener('mousedown', e => { if (!e.target.closest('.menu') && !e.target.closest('[data-action$="menu"],[data-rowmenu]')) closeMenu(); });

async function toggleEntryUnpaid(id){
  const item = itemById(id); if (!item || item.direction === 'adjustment' || item.pay) return;
  try {
    const result = await api('expense/toggle-unpaid', {method: 'POST', body: JSON.stringify({expense_id: id})});
    item.unpaid = result.unpaid;
    invalidate(S.led.id);
    paintTable(); paintStrip();
    toast({text: result.unpaid ? 'Marked as Unpaid' : 'Marked as Paid'});
  } catch(e){ toast({text: e.message || String(e), err: true}); }
}

/* ---------- Toasts ---------- */
function toast(o){
  const box = $('#toasts');
  const el = document.createElement('div'); el.className = 'toast'; el.setAttribute('role', 'status'); el.dataset.group = o.group || 'action';
  let timer;
  const paint = () => {
    el.className = 'toast' + (o.err ? ' err' : '');
    el.innerHTML = `${o.spinner ? '<span class="spinner"></span>' : (o.err ? I.alert : I.check)}<span>${esc(o.text)}${o.sub ? ` <span class="s">· ${esc(o.sub)}</span>` : ''}</span>${o.action ? `<button type="button">${esc(o.action)}</button>` : ''}`;
    const b = el.querySelector('button'); if (b) b.onclick = () => { o.onAction && o.onAction(); remove(); };
    clearTimeout(timer); const dur = o.duration ?? (o.err ? 4200 : 2600); if (dur) timer = setTimeout(remove, dur);
  };
  const remove = () => { clearTimeout(timer); el.classList.add('out'); setTimeout(() => el.remove(), 200); };
  if (o.action) $$('.toast', box).forEach(t => { if (t.querySelector('button') && t.dataset.group === el.dataset.group) t.remove(); });   // 2026-11-27: only the same group
  paint(); box.appendChild(el);
  while (box.children.length > 3) box.firstElementChild.remove();
  return {update(n){ o = {...o, spinner: false, action: null, ...n}; paint(); }, remove};
}

function openSupplierHistory(ledger, items){
  const groups = new Map();
  const normalized = value => String(value || '').trim().replace(/\s+/g,' ').toLowerCase();
  const phone = value => normalized(value).replace(/[\s().-]/g,'');
  const groupIdentity = supplier => JSON.stringify([
    normalized(supplier.name), normalized(supplier.market), normalized(supplier.address),
    phone(supplier.mobile), phone(supplier.whatsapp)
  ]);
  for (const item of items){
    const supplier = item.supplier;
    if (!normalized(supplier?.name)) continue;
    const key = groupIdentity(supplier);
    if (!groups.has(key)) groups.set(key,{supplier,items:[]});
    groups.get(key).items.push(item);
  }
  const options = [...groups.values()];
  const label = ({supplier}) => [supplier.name,supplier.market,supplier.address,supplier.mobile,
    supplier.whatsapp && supplier.whatsapp !== supplier.mobile ? 'WhatsApp '+supplier.whatsapp : ''].filter(Boolean).join(' · ');
  options.sort((a,b) => label(a).localeCompare(label(b)));
  const sh = openSheet(`<div class="sheet xwide qp-supplier-history" role="dialog" aria-modal="true" aria-labelledby="supplierHistoryTitle">
    <div class="sheet-head"><div><h2 id="supplierHistoryTitle">Supplier History</h2><p class="muted">${esc(ledger.name)}</p></div>
      <button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body" tabindex="0" role="region" aria-label="Supplier entries">
      ${options.length ? `<div class="field"><label for="supplierHistorySelect">Supplier</label>
        <select id="supplierHistorySelect" class="input">${options.map((group,i)=>`<option value="${i}">${esc(label(group))}</option>`).join('')}</select></div>
        <div id="supplierHistoryRows"></div>` : '<p>No entries with a supplier name in this register.</p>'}
    </div>
    <div class="sheet-foot"><button type="button" class="btn" data-close>Close</button></div>
  </div>`);
  if (!options.length){ $('.sheet-head [data-close]',sh).focus(); return; }
  const select = $('#supplierHistorySelect',sh), panel = $('#supplierHistoryRows',sh);
  const fmt = money; // one negative-number convention; BigInt values convert safely
  const render = () => {
    const rows = [...options[Number(select.value)].items].sort((a,b) => b.date.localeCompare(a.date) ||
      String(b.created_at || '').localeCompare(String(a.created_at || '')));
    let expenses = 0n, adjustments = 0n;
    for (const row of rows){
      if (row.direction === 'adjustment') adjustments += BigInt(row.amount);
      else expenses += BigInt(row.amount);
    }
    panel.innerHTML = `<dl class="qp-supplier-history-totals">
      <div><dt>Recorded expenses</dt><dd>${fmt(expenses)}</dd></div>
      <div><dt>Adjustments</dt><dd>${fmt(adjustments)}</dd></div>
      <div><dt>Net expense</dt><dd>${fmt(expenses-adjustments)}</dd></div>
    </dl>
    <div class="tbl-wrap"><table class="tbl" aria-label="Supplier entries">
      <thead><tr><th scope="col">Date</th><th scope="col">Voucher</th><th scope="col">Description</th><th scope="col">Type</th><th scope="col" class="r">Amount</th></tr></thead>
      <tbody>${rows.map(row=>`<tr><td>${esc(fdate(row.date))}</td><td>${esc(row.voucher || '—')}</td>
        <td><button type="button" class="link" data-supplier-entry="${esc(row.id)}">${esc(row.description)}</button></td>
        <td>${row.direction === 'adjustment' ? 'Adjustment' : 'Expense'}</td><td class="r money">${fmt(BigInt(signed(row)))}<small class="qp-supplier-entry-type">${row.direction === 'adjustment' ? 'Adjustment' : 'Expense'}</small></td></tr>`).join('')}</tbody>
    </table></div>`;
  };
  select.onchange = render;
  panel.onclick = event => {
    const button = event.target.closest('[data-supplier-entry]');
    const row = options[Number(select.value)].items.find(item => item.id === button?.dataset.supplierEntry);
    if (row) openEntryPreview(row);
  };
  render();
  select.focus({preventScroll:true});
}

async function openEntryPreview(item){
  try {
    const [receipts,history,info,construction]=await Promise.all([
      api('expense/'+encodeURIComponent(item.id)+'/attachments'),
      api('expense/'+encodeURIComponent(item.id)+'/history'),
      api('expense/'+encodeURIComponent(item.id)+'/insight').catch(()=>null),
      !K.info.remote && findLedger(item.ledger_id)?.type==='plot' && K.constructionExpense?.(item.ledger_id,item.id)
    ]);
    let shared=null;
    if (!K.info.remote && item.shared_group && item.shared_group.id){
      try { shared=await api('purchase-group/'+encodeURIComponent(item.shared_group.id)); } catch(err){}
    }
    const adj=item.direction==='adjustment';
    const details=item.supplier||{};
    const kv=(label,value,wrap)=>value==null||value===''?'':`<div class="qp-preview-kv"><dt>${esc(label)}</dt><dd${wrap?' style="white-space:pre-line"':''}>${esc(value)}</dd></div>`;
    const register=info&&info.register?info.register.name:(findLedger(item.ledger_id)||{}).name||'';
    const head=catLabel(item.category,item.subcategory)||'Uncategorized';
    // Quantity × rate = gross; discount; net
    const basis=Number(item.rate_basis)||1;
    const qtyLine=item.rate!=null&&item.rate!==''
      ? `${esc(qtyUnitFmt(item.qty,item.unit))} × ${money(item.rate)}${basis!==1?' per '+nf.format(basis):''} = <b class="money">${money(item.discount?.gross??item.amount)}</b>`
      : (item.qty&&(Number(item.qty)!==1||item.unit)?esc(qtyUnitFmt(item.qty,item.unit)):'');
    const disc=item.discount&&item.discount.discount?`<div class="qp-preview-amount-breakdown">
        <div><span>Gross</span><strong class="money">${money(item.discount.gross)}</strong></div>
        <div><span>Discount</span><strong class="money">${money(item.discount.discount)}</strong></div>
        <div><span>Net paid</span><strong class="money">${money(item.amount)}</strong></div></div>`:'';
    // Accounting in plain words
    const acc=info&&info.accounting;
    const acct=a=>a?`${esc(a.code)} ${esc(a.name)}`:'';
    const accHtml=acc&&!acc.error?`<section class="qp-preview-section"><h4>Accounting, in plain words</h4>
      <div class="pv-acc"><div class="pv-acc-row"><span class="pv-acc-sign ${adj?'down':'up'}">${adj?'−':'+'}</span><div><b>${acc.charged_unresolved?'Head not linked to an account yet':acct(acc.charged)}</b>
          <span class="faint">${adj?'goes down by':'goes up by'} ${money(item.amount)}${acc.charged_unresolved?' · link “'+esc(head)+'” once in Accounts › Summary':''}</span></div></div>
        <div class="pv-acc-row"><span class="pv-acc-sign ${adj?'up':'down'}">${adj?'+':'−'}</span><div><b>${acc.paid_unresolved?'Cash or bank not chosen yet':acct(acc.paid_from)}</b>
          <span class="faint">${adj?'goes up by':'goes down by'} ${money(item.amount)}${acc.paid_unresolved?' · choose “Paid from” in the entry or for the whole register':acc.paid_from_source==='register default'?' · the register’s usual account':''}</span></div></div></div>
      <p class="faint">Every entry has two sides: what it was spent on, and where the money came from. Reports add these up.</p></section>`:'';
    const links=info&&info.links&&info.links.length?`<section class="qp-preview-section"><h4>Linked to</h4><ul class="pv-links">${info.links.map(l=>`<li>${esc(l.label)}${l.amount?` · <span class="money">${money(l.amount)}</span>`:''}${l.agreed?` · agreed <span class="money">${money(l.agreed)}</span>`:''}</li>`).join('')}</ul></section>`:'';
    const sm=info&&info.smart||{};
    const smart=[];
    if (sm.typical) smart.push(`Past “${esc(sm.key)}” entries are about <b class="money">${money(sm.typical.value)}</b> ${sm.typical.basis==='unit'?'per '+esc((sm.quantity&&sm.quantity.unit)||'unit'):'per entry'} (${sm.typical.samples} entries)${sm.typical.flag?` — <b>this one is ${sm.typical.flag==='high'?'much higher':'much lower'}</b>`:''}.`);
    if (sm.item) smart.push(`All “${esc(sm.item.question)}” entries: ${sm.item.count} entries, <b class="money">${money(sm.item.amount)}</b>. <button type="button" class="link" id="pvAsk">See all</button>`);
    const smartHtml=(construction?.length ? `<section class="qp-preview-section"><h4>Construction</h4>${construction.map(r=>`<p>${esc(r.item)} ${esc(r.quantity||'')} ${esc(r.unit||'')} · ${r.kind==='order' ? `${esc(r.received)} received · ${esc(r.pending)} pending · ${esc(r.payment)}` : `${esc(r.stage)} → ${esc(r.substage)}`}${r.kind==='order' && r.stage ? ` · Set aside for ${esc(r.substage)}` : ''}</p>`).join('')}</section>`:'')+
      (smart.length?`<section class="qp-preview-section pv-smart"><h4>Same item in your book</h4>${smart.map(s=>`<p>${s}</p>`).join('')}</section>`:'');
    const tiles=receipts.items.slice(0,6).map((a,i)=>/^image\//.test(a.mime||'')
      ?`<button type="button" class="pv-thumb" data-pv-att="${i}" aria-label="Open ${esc(a.name)}"><img src="/api/attachment/${encodeURIComponent(a.id)}/thumb" alt="" loading="lazy"></button>`
      :`<button type="button" class="pv-thumb pv-file" data-pv-att="${i}" aria-label="Open ${esc(a.name)}">${I.doc}<span>${esc(a.name)}</span></button>`).join('');
    const historyRows=history.items.length ? history.items.map(e=>`
      <li class="qp-preview-history-item">
        <span class="qp-preview-history-dot" aria-hidden="true"></span>
        <div><strong>${esc(e.summary)}</strong><span>${esc(entryTimestampLabel(e.at))} · ${esc(e.source||'Unknown')}</span>
          ${e.changes?.length && e.action!=='create' ? `<div class="qp-preview-changes">${e.changes.map(c=>`
            <p>${esc(c.field)}: ${esc(typeof c.before==='object'?JSON.stringify(c.before):c.before??'—')} → ${esc(typeof c.after==='object'?JSON.stringify(c.after):c.after??'—')}</p>`).join('')}</div>` : ''}
        </div>
      </li>`).join('') : '<li class="qp-preview-history-empty">No history recorded.</li>';
    const supplierRows=[kv('Name',details.name),kv('Contact',details.contact),kv('Mobile',details.mobile),kv('WhatsApp',details.whatsapp),
      kv('Market / location',details.market),kv('Address',details.address,true),kv('Purchase notes',details.notes,true)].join('');
    const sheet=openSheet(`
      <div class="sheet qp-entry-preview pv-full" role="dialog" aria-modal="true" aria-label="Entry Preview: ${esc(item.description)}">
        <div class="sheet-head qp-preview-topbar">
          <div><h2 id="entryPreviewTitle">${esc(item.description)}</h2>
            <div class="muted pv-sub">${esc(register)} · ${esc(fdate(item.date))}${item.voucher?' · Voucher '+esc(item.voucher):''}</div></div>
          <button class="icon-btn" data-close aria-label="Close">${I.x}</button>
        </div>
        <div class="sheet-body qp-preview-body" tabindex="0" role="region" aria-label="Entry details">
          <section class="pv-hero">
            <div class="pv-amount money">${adj?'− ':''}${money(item.amount)}</div>
            <div class="pv-chips"><span class="chip">${adj?'Adjustment (subtract)':'Expense'}</span><span class="chip">Head: ${esc(head)}</span>
              ${acc&&!acc.paid_unresolved&&acc.paid_from?`<span class="chip">Paid from ${esc(acc.paid_from.name)}</span>`:''}${item.plot_acquisition?'<span class="chip">Part of plot cost</span>':''}
              ${receipts.items.length?`<span class="chip">${receipts.items.length} bill${receipts.items.length===1?'':'s'}</span>`:'<span class="chip warn">No bill attached</span>'}</div>
            ${qtyLine?`<div class="pv-qty">${qtyLine}</div>`:''}${disc}
          </section>
          ${item.note?`<section class="qp-preview-section pv-note"><h4>Note</h4><p style="white-space:pre-line">${esc(item.note)}</p></section>`:''}
          ${supplierRows?`<section class="qp-preview-section"><h4>Paid to / supplier</h4><dl class="qp-preview-details">${supplierRows}</dl></section>`:''}
          <section class="qp-preview-section qp-preview-receipts">
            <div class="qp-preview-section-head"><div><h4>Bills &amp; receipts</h4><p>${receipts.items.length?receipts.items.length+' attached':'None attached yet'}</p></div>
              <span class="pv-btns"><button class="btn sm" id="entryPreviewReceipts" ${receipts.items.length?'':'disabled'}>View receipts</button><button class="btn sm" id="entryPreviewAddBill">${receipts.items.length?'Add another':'Add bill'}</button></span></div>
            ${tiles?`<div class="pv-thumbs">${tiles}</div>`:''}
          </section>
          ${shared ? `<section class="qp-preview-section">
            <div class="qp-preview-section-head"><div><h4>Shared bill · one purchase</h4><p>${shared.item_count || 0} items · group total ${money(shared.total || 0)}${shared.bill ? ' · bill “' + esc(shared.bill.name) + '”' : ' · no bill yet'} · no second expense posted</p></div>
              <button class="btn sm" id="entryPreviewShared">Open bill</button></div>
            <table class="tbl pv-shared"><tbody>${(shared.items || []).map(x => `<tr class="${x.id === item.id ? 'pv-this' : ''}"><td>${esc(x.description)}${x.id === item.id ? ' <span class="chip">this entry</span>' : ''}</td><td class="muted">${esc(x.date ? fdate(x.date) : '')}</td><td class="r money">${money(x.amount)}</td></tr>`).join('')}
              <tr class="pv-total"><td colspan="2">Group total</td><td class="r money">${money(shared.total || 0)}</td></tr></tbody></table>
          </section>` : ''}
          ${accHtml}${links}${smartHtml}
          <section class="qp-preview-section">
            <h4>Change history</h4><dl class="qp-preview-details">
              ${kv('Created',item.created_at?entryTimestampLabel(item.created_at):'')}${kv('Last changed',item.updated_at?entryTimestampLabel(item.updated_at):'')}
              ${kv('Changes',history.items.length?String(history.items.length)+' recorded':'')}</dl>
            <ol class="qp-preview-history">${historyRows}</ol>
          </section>
        </div>
        <div class="sheet-foot qp-preview-foot">
          ${K.info.remote?'':`<button class="btn" id="entryPreviewEdit">Edit</button><button class="btn" id="entryPreviewDup">Duplicate</button>`}
          <button class="btn" id="entryPreviewPrint">Print</button><span class="spacer"></span><button class="btn primary" data-close>Close</button></div>
      </div>`);
    $$('[data-pv-att]',sheet).forEach(b=>b.onclick=()=>K.viewAttachments(receipts.items,+b.dataset.pvAtt,{readOnly:true}));
    $('#entryPreviewReceipts',sheet).onclick=()=>K.viewAttachments(receipts.items,0,{readOnly:true});
    if (shared) $('#entryPreviewShared',sheet).onclick=()=>K.openSharedBill && K.openSharedBill(shared.id);
    $('#entryPreviewAddBill',sheet).onclick=()=>{ closeSheet(true); openExpense({item, focusAtt:true}); };
    $('#entryPreviewEdit',sheet)?.addEventListener('click',()=>{ closeSheet(true); openExpense({item}); });
    $('#entryPreviewDup',sheet)?.addEventListener('click',()=>{ closeSheet(true); duplicateItem(item.id); });
    $('#entryPreviewPrint',sheet).onclick=()=>window.open('/entry/print?id='+encodeURIComponent(item.id),'_blank');
    $('#pvAsk',sheet)?.addEventListener('click',()=>{ closeSheet(true); K.openAsk && K.openAsk(sm.item.question); });
    $('.qp-preview-body',sheet).focus({preventScroll:true});
  } catch(err) { toast({text:err.message,err:true}); }
}

/* ---------- Global events ---------- */
document.addEventListener('click', async e => {
  const t = e.target;
  const g = t.closest('[data-go]'); if (g){ e.preventDefault(); if (g.dataset.secLink){ history.pushState({}, '', '?view=settings&section=' + g.dataset.secLink); render(); return; } go(g.dataset.go); return; }
  const x = t.closest('[data-xlsx]'); if (x){ e.stopPropagation(); exportXlsx(x.dataset.xlsx, x); return; }
  const p = t.closest('[data-pdf]'); if (p){ e.stopPropagation(); exportPdf(p.dataset.pdf, p); return; }
  const ad = t.closest('[data-add]'); if (ad){ e.stopPropagation(); openExpense({ledgerId: ad.dataset.add}); return; }
  const recPost = t.closest('[data-recurring-post]');
  if (recPost){
    e.stopPropagation();
    const label = recPost.dataset.recurringLabel || ('Post this month' + (recPost.dataset.recurringPeriod ? ' (' + recPost.dataset.recurringPeriod + ')' : '') + '?');
    if (recPost.dataset.confirm !== '1') { recPost.dataset.confirm = '1'; recPost.textContent = 'Confirm: ' + label; return; }
    recPost.disabled = true;
    try {
      const r = await api('recurring/post', {method:'POST', body: JSON.stringify({id: recPost.dataset.recurringPost, period: recPost.dataset.recurringPeriod || ''})});
      toast({text: (r.posted && r.posted.name ? r.posted.name : 'Recurring entry') + ' posted for ' + (r.posted && r.posted.period_label ? r.posted.period_label : 'this month') + '. Undo from History if needed.'});
      render();
    } catch(err){ recPost.disabled = false; recPost.dataset.confirm = ''; recPost.textContent = recPost.dataset.recurringLabel ? recPost.dataset.recurringLabel.replace(/^Post /,'Post ').replace(/\?$/,'') : 'Post this month'; toast({text: err.message, err: true}); }
    return;
  }
  const recSkip = t.closest('[data-recurring-skip]');
  if (recSkip){
    e.stopPropagation();
    if (recSkip.dataset.confirm !== '1') { recSkip.dataset.confirm = '1'; recSkip.textContent = 'Confirm: Skip this month'; return; }
    recSkip.disabled = true;
    try {
      const r = await api('recurring/skip', {method:'POST', body: JSON.stringify({id: recSkip.dataset.recurringSkip, period: recSkip.dataset.recurringPeriod || ''})});
      toast({text: 'Skipped for ' + (r.skipped && r.skipped.period_label ? r.skipped.period_label : 'this month') + '.'});
      render();
    } catch(err){ recSkip.disabled = false; recSkip.dataset.confirm = ''; recSkip.textContent = 'Skip this month'; toast({text: err.message, err: true}); }
    return;
  }
  if (t.closest('[data-accounting-open]')){ e.stopPropagation(); K.openAccounting ? K.openAccounting('summary') : go('accounting'); return; }
  const preview = t.closest('[data-preview]'); if (preview){ e.stopPropagation(); const it=itemById(preview.dataset.preview);if(it)openEntryPreview(it);return; }
  const ed = t.closest('[data-edit]'); if (ed){ e.stopPropagation(); const it = itemById(ed.dataset.edit); if (it) openExpense({item: it}); return; }
  const rm = t.closest('[data-rowmenu]'); if (rm){ e.stopPropagation(); const id = rm.dataset.rowmenu;
    const item = itemById(id);
    const toggleLabel = item && item.unpaid ? `${I.check || '✓'} Mark as Paid` : `Mark as Unpaid`;
    const m = openMenu(rm, `<button class="mi" data-m="edit">${I.pencil}Edit<span class="end"><span class="kbd">↵</span></span></button><button class="mi" data-m="dup">${I.copy}Duplicate<span class="end"><span class="kbd">D</span></span></button><button class="mi" data-m="att">${I.clip}Bills &amp; Receipts…</button>${item && item.direction !== 'adjustment' && !item.pay ? `<button class="mi" data-m="toggle-unpaid">${toggleLabel}</button>` : ''}<div class="sep"></div><button class="mi danger" data-m="del">${I.trash}Delete<span class="end"><span class="kbd">⌫</span></span></button>`);
    m.onclick = ev => { const b = ev.target.closest('[data-m]'); if (!b) return; closeMenu(); if (b.dataset.m === 'edit') openExpense({item: itemById(id)}); if (b.dataset.m === 'dup') duplicateItem(id); if (b.dataset.m === 'del') deleteItem(id); if (b.dataset.m === 'att') openExpense({item: itemById(id), focusAtt: true}); if (b.dataset.m === 'toggle-unpaid') toggleEntryUnpaid(id); };
    return; }
  const a = t.closest('[data-action]');
  if (a){
    const act = a.dataset.action;
    if (act === 'add') openExpense();
    else if (act === 'new-register') openRegister();
    else if (act === 'settings') go('settings');
    else if (act === 'construction-schedule' && S.led?.type === 'plot') K.openConstructionSchedule(S.led.id);
    else if (act === 'construction-stock' && S.led?.type === 'plot') K.openConstructionStock(S.led.id);
    else if (act === 'construction-rates' && S.led?.type === 'plot') K.openConstructionStock(S.led.id, {focus: 'rates'});
    else if (act === 'saathi' && S.led?.type === 'plot') K.openSaathi(S.led.id);
    else if (act === 'voucher') K.openVoucher();
    else if (act === 'import-excel') K.openImport({ledgerId: route().view === 'ledger' ? route().id : null});
    else if (act === 'load-sample'){ await api('sample/load', {method:'POST'}); await loadLedgers(); toast({text:'Sample registers added', sub:'Marked “Sample” everywhere'}); render(); }
    else if (act === 'remove-samples') K.removeSamples();
    else if (act === 'keep-samples'){ await api('sample/keep', {method:'POST'}); await loadLedgers(); toast({text:'Kept as your records'}); render(); }
    else if (act === 'show-all'){ S.showAll = true; paintTable(); }
    else if (act === 'retry') render();
    else if (act === 'qa-more'){
      const form = $('#qaForm'), ledgerId = $('#qaLedger').value;
      const prefill = {description: $('#qaDesc').value, amount: $('#qaAmt').value, date: $('#qaDate').value, note: $('#qaNote')?.value || ''};
      const key = JSON.stringify([ledgerId,prefill]), handoff = form._expenseDraft;
      const resume = handoff?.key === key && store.get('draft', null)?.at === handoff.at;
      openExpense({ledgerId, prefill:resume ? undefined : prefill, quickAdd:{form,key}});
    }
    else if (act === 'new-menu'){   // sidebar + New: every way to start something, in one place
      const local = !K.info.remote, inLedger = route().view === 'ledger' && S.led;
      const m = openMenu(a, `<div class="mh">Create</div><button class="mi" data-n="add">${I.plus}Expense<span class="end"><span class="kbd">N</span></span></button>`
        + (inLedger ? `<button class="mi" data-n="voucher">${I.layers}Multi-line Voucher<span class="end"><span class="kbd">V</span></span></button>` : '')
        + (local ? `<button class="mi" data-n="register">${I.book}Register</button><button class="mi" data-n="page">${I.doc}Page (My Pages)</button><button class="mi" data-n="import">${I.upload}Import from Excel…</button>` : ''));
      m.classList.add('menu-new');
      m.onclick = ev => { const b = ev.target.closest('[data-n]'); if (!b) return; closeMenu();
        ({add: () => openExpense(), voucher: () => K.openVoucher(), register: () => openRegister(), page: () => go('pages'), import: () => K.openImport({ledgerId: inLedger ? S.led.id : null})})[b.dataset.n](); };
    }
    else if (act === 'export-menu'){
      const m = openMenu(a, S.ledgers.map(l => `<div class="mh">${esc(l.name)}</div><button class="mi" data-x="${esc(l.id)}">${I.table}Excel (original format)</button><button class="mi" data-p="${esc(l.id)}">${I.pdf}PDF statement</button>`).join('<div class="sep"></div>'));
      m.onclick = ev => { const b = ev.target.closest('.mi'); if (!b) return; closeMenu(); b.dataset.x ? exportXlsx(b.dataset.x) : exportPdf(b.dataset.p); };
    }
    else if (act === 'supporting-documents' && S.led) K.openProjectFile(S.led.id, {supporting:true});
    else if ((act === 'register-work-menu' || act === 'register-export-menu') && S.led){
      const L = S.led, plot = L.type === 'plot', it = (attr, icon, label, k) => `<button class="mi" ${attr}>${icon || ''}<span>${label}</span>${k ? `<span class="k">${k}</span>` : ''}</button>`;
      const html = act === 'register-export-menu'
        ? `<div class="menu-head">Export</div>${it(`data-xlsx="${esc(L.id)}"`, I.table, 'Excel', 'E')}${it(`data-pdf="${esc(L.id)}"`, I.pdf, 'PDF', 'P')}`
        : `<div class="menu-head">${plot ? 'Construction' : 'Project'}</div>`
          + (plot && !K.info.remote ? it('data-action="construction-stock"', '', 'Construction Stock') + it('data-action="construction-rates"', '', 'Rate summary') + it(`data-go-stock="${esc(L.id)}"`, '', 'Stock (simple)') : '')
          + (plot ? it('data-action="construction-schedule"', '', 'Construction Schedule') : '')
          + (K.info.remote ? '' : it('data-action="project-picture"', '', plot ? 'Project picture' : 'Money in &amp; left'))
          + it('data-action="supporting-documents"', I.clip, 'Supporting Documents');
      const m = openMenu(a, html); m.classList.add('menu-register');
      m.addEventListener('click', ev => { if (ev.target.closest('.mi')) setTimeout(closeMenu); });
    }
    else if (act === 'ledger-menu' && S.led){
      const plot = S.led.type === 'plot', local = !K.info.remote;
      const mi = (k, icon, label, kbd) => `<button class="mi" data-m="${k}">${icon || ''}${label}${kbd ? `<span class="end"><span class="kbd">${kbd}</span></span>` : ''}</button>`;
      const grp = (title, items) => { items = items.filter(Boolean); return items.length ? `<div class="tools-group" role="group" aria-label="${title}"><div class="mh">${title}</div>${items.join('')}</div>` : ''; };
      const m = openMenu(a, `<div class="tools-grid"><div class="tools-col">
        ${grp('Add', [mi('voucher', I.layers, 'New Multi-line Voucher', 'V'), local && mi('import', I.upload, 'Import from Excel…')])}
        ${grp('Print &amp; export', [mi('x', I.table, 'Export Excel', 'E'), mi('p', I.pdf, 'Export PDF', 'P'), mi('report', I.doc, 'Report &amp; Preview'),
          `<button class="mi" data-action="summary">${I.layers}Summary by Category…</button>`, local && mi('bills', I.pdf, 'Print Bills (PDF)'), mi('rcpt', I.clip, 'Export Receipts (ZIP)')])}
        ${grp('Project', [mi('project-file', I.book, 'Project File'), plot && mi('budget', I.table, 'Project Budget'), plot && mi('contractors', I.layers, 'Contractor Agreements'),
          mi('headbudget', I.layers, 'Head Budgets'), local && mi('project-report', I.doc, 'Project Report')])}
      </div><div class="tools-col">
        ${grp('Check', [mi('attention', I.alert, 'Needs Attention'), local && mi('novoucher', I.layers, 'Entries without a voucher number'), local && mi('voucherseq', I.layers, 'Fix voucher sequence'), mi('supplier-history', I.clock, 'Supplier History'), mi('hist', I.clock, 'Change History')])}
        ${local ? grp('Money owed &amp; bank', [mi('payables', I.table, 'Payables'), mi('receivables', I.table, 'Receivables'), mi('credits', I.table, 'Credit Notes'),
          mi('cashbank', I.table, 'Cash &amp; Bank'), mi('bankrecon', I.table, 'Bank Reconciliation')]) : ''}
        ${local ? grp('Accounting reports', [mi('account-ledger', I.book, 'Account Ledger'), mi('party-ledger', I.book, 'Party Ledger'), mi('trial-balance', I.book, 'Trial Balance'),
          mi('profit-loss', I.book, 'Profit &amp; Loss'), mi('balance-sheet', I.book, 'Balance Sheet'), mi('journal-correction', I.book, 'Journal Corrections')]) : ''}
      </div><div class="tools-foot">${mi('edit', I.pencil, 'Edit Register…')}${local ? `<button class="mi danger" data-m="del">${I.trash}Delete Register…</button>` : ''}</div></div>`);
      m.onclick = ev => { const b = ev.target.closest('[data-m]'); if (!b) return; closeMenu(); const k = b.dataset.m, L = S.led;
        if (k === 'project-file') K.openProjectFile(L.id);
        if (k === 'supplier-history') openSupplierHistory(L, S.items);
        if (k === 'payables') K.openPayables(L.id); if (k === 'receivables') K.openReceivables(L.id); if (k === 'credits') K.openCredits(L.id); if (k === 'cashbank') K.openCashBank(L.id); if (k === 'bankrecon') K.openBankRecon(L.id); if (k === 'account-ledger') K.openAccounting('account-ledger'); if (k === 'party-ledger') K.openAccounting('party-ledger'); if (k === 'trial-balance') K.openAccounting('trial-balance'); if (k === 'profit-loss') K.openAccounting('profit-loss'); if (k === 'balance-sheet') K.openAccounting('balance-sheet'); if (k === 'project-report') K.openAccounting('project-report', '', {ledger:L.id}); if (k === 'journal-correction') K.openAccounting('journal-correction', '', {ledger:L.id});
        if (k === 'edit') openRegister(L); if (k === 'report') go('report', L.id); if (k === 'x') exportXlsx(L.id); if (k === 'p') exportPdf(L.id);
         if (k === 'voucher') K.openVoucher({ledgerId: L.id}); if (k === 'import') K.openImport({ledgerId: L.id}); if (k === 'hist') go('history', L.id); if (k === 'attention') openNeedsAttention(L.id, a); if (k === 'budget') openPlotBudget(L.id); if (k === 'headbudget') openHeadBudgets(L.id); if (k === 'contractors') openContractorAgreements(L.id);
        if (k === 'novoucher') K.openMissingVouchers(L.id);
        if (k === 'voucherseq') K.openVoucherSequence(L.id);
        if (k === 'del') confirmDeleteRegister(L);
        if (k === 'bills'){ S.rep = {...(S.rep || {}), book: 'bills', period: (S.filters.from || S.filters.to) ? 'custom' : 'all', from: S.filters.from, to: S.filters.to}; go('report', L.id); }
        if (k === 'rcpt') K.exportReceipts(L.id, Object.fromEntries(Object.entries({from: S.filters.from, to: S.filters.to}).filter(([, v]) => v))); };
    }
    return;
  }
  const lg = t.closest('[data-ledger]');
  if (lg){ if (lg.dataset.hl) S.highlight = lg.dataset.hl; go('ledger', lg.dataset.ledger); }
});
function confirmDeleteRegister(L){
  const sh = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="drT"><div class="sheet-head"><h2 id="drT">Delete “${esc(L.name)}”?</h2><button class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><p>The register and its ${nf.format(S.items.length)} ${S.items.length === 1 ? 'entry' : 'entries'} will move to Recently Deleted. You can bring everything back from there.</p></div>
    <div class="sheet-foot"><span class="spacer"></span><button class="btn" data-close>Cancel</button><button class="btn primary danger-fill" id="drGo">Delete Register</button></div></div>`);
  $('#drGo', sh).onclick = async () => { try { await api('ledger/' + encodeURIComponent(L.id), {method:'DELETE'}); closeSheet(); await loadLedgers(); refreshStatus();
    toast({text:'Register deleted', sub: L.name, action: 'Undo', duration: 8000, onAction: async () => { const d = (await api('deleted')).items.find(x => x.entity_id === L.id); if (d){ await api(`history/${d.id}/restore`, {method:'POST'}); await loadLedgers(); refreshStatus(); go('ledger', L.id); } }});
    go('registers', null, true); } catch(e){ toast({text: e.message, err: true}); } };
}
document.addEventListener('click', e => { const b = e.target.closest('[data-lang-switch]'); if (b) setLanguage(b.dataset.langSwitch); const s = e.target.closest('[data-go-stock]'); if (s && !s.closest('#stockOverview')) go('stock', s.dataset.goStock); });
document.addEventListener('keydown', e => {
  if (document.body.classList.contains('kb-locked')) return;
  if (e.key === 'Enter' && e.target.matches('[role=link][data-ledger]')){ e.preventDefault(); e.target.click(); return; }
  const typing = e.target.closest('input,select,textarea,[contenteditable]');
  if (e.key === 'Escape' && $('.menu')){ closeMenu(); return; }
  if (typing || sheetOpen() || e.ctrlKey || e.metaKey || e.altKey) return;
  const k = e.key.toLowerCase(), r = route();
  if (k === 'n'){ e.preventDefault(); openExpense(); }
  else if (k === 'v'){ e.preventDefault(); K.openVoucher(); }
  else if (k === 'q' && $('#qkDesc')){ e.preventDefault(); $('#qkDesc').focus(); }
  else if (k === '/' && $('#q')){ e.preventDefault(); $('#q').focus(); $('#q').select(); }
  else if (k === '1') go('dashboard'); else if (k === '2') go('registers'); else if (k === '4') go('tools'); else if (k === '3') go('report', r.view === 'ledger' ? r.id : null);
  else if (k === 'e' && r.view === 'ledger') exportXlsx(r.id);
  else if (k === 'p' && r.view === 'ledger') exportPdf(r.id);
  else if (k === ',' || k === '?') go('settings');
});
window.matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', () => {});

/* ---------- reliability: report unexpected errors to the local log, keep the app usable ---------- */
let errCount = 0;
function reportError(msg){ if (errCount++ > 20 || MOCK) return; try { fetch('/api/client-error', {method:'POST', headers: {'Content-Type':'application/json','X-KB':'1'}, body: JSON.stringify({message: String(msg).slice(0, 500)})}); } catch(e){} }
window.addEventListener('error', e => { reportError(e.message + ' @ ' + (e.filename || '').split('/').pop() + ':' + e.lineno); });
window.addEventListener('unhandledrejection', e => { const m = e.reason && e.reason.message || String(e.reason); if (!/sign in/i.test(m)) { reportError(m); toast({text: m, err: true}); } });
window.addEventListener('online', () => K.info.remote && render());

/* ---------- native-app feel: no browser context menu, no accidental file navigation ---------- */
document.addEventListener('contextmenu', e => { if (!e.target.closest('input,textarea,[contenteditable]') && !String(window.getSelection())) e.preventDefault(); });
['dragover','drop'].forEach(ev => window.addEventListener(ev, e => { if (!e.target.closest('.drop')) { e.preventDefault(); if (e.dataTransfer) e.dataTransfer.dropEffect = 'none'; } }));
document.addEventListener('keydown', e => {
  if (document.body.classList.contains('kb-locked')) return;
  if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k === 'f' && $('#q')){ e.preventDefault(); $('#q').focus(); $('#q').select(); }
  else if (k === 'n' && !e.shiftKey){ e.preventDefault(); if (!sheetOpen()) openExpense(); }
  else if (['s','o','u','g','j','h','d','e','l'].includes(k) && !e.target.closest('input,textarea')) e.preventDefault();   // Save page, view source, history, bookmarks…
  else if (k === 's') e.preventDefault();
}, true);
document.addEventListener('auxclick', e => { if (e.button === 1) e.preventDefault(); });
// F5 / Ctrl+R refresh the current screen's data in place instead of reloading the whole page
// (no white flash, no lost scroll). With a form open nothing happens, so unsaved typing is safe.
document.addEventListener('keydown', e => {
  if (document.body.classList.contains('kb-locked')) return;
  const reload = e.key === 'F5' || ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 'r');
  if (!reload || K.info.remote) return;
  e.preventDefault();
  if (sheetOpen() || e.repeat) return;
  if (S.led) invalidate(S.led.id);
  K.privacy?.syncStatus?.();
  loadLedgers().catch(() => {}); render();
}, true);
// Links and pictures cannot be dragged out of the window like web page content.
document.addEventListener('dragstart', e => { if (e.target.closest && e.target.closest('a,img') && !e.target.closest('[draggable=true]')) e.preventDefault(); });

/* ---------- remember the window's size/position (this computer only) ---------- */
let winTimer = null, lastWin = '';
function reportWindow(final){
  if (K.info.remote || MOCK || !window.screen) return;
  const sc = screen, maximized = window.outerWidth >= sc.availWidth - 8 && window.outerHeight >= sc.availHeight - 8;
  const w = {x: window.screenX, y: window.screenY, w: window.outerWidth, h: window.outerHeight, maximized};
  const key = JSON.stringify(w); if (key === lastWin) return; lastWin = key;
  try { fetch('/api/window', {method:'POST', keepalive: !!final, headers: {'Content-Type':'application/json','X-KB':'1'}, body: key}); } catch(e){}
}
window.addEventListener('resize', () => { clearTimeout(winTimer); winTimer = setTimeout(reportWindow, 800); });
window.addEventListener('pagehide', () => reportWindow(true));
setInterval(() => { if (document.visibilityState === 'visible') reportWindow(); }, 15000);
/* When the calendar day changes while KharchaBook stays open (overnight, or across month-end), refresh
   the view so "This month", the dashboard and default dates follow — but never while typing. */
let viewDay = today();
const dayCheck = () => { if (today() === viewDay || MOCK) return; if (sheetOpen() || document.activeElement?.matches('input,textarea,select')) return; viewDay = today(); render(); };
setInterval(dayCheck, 60000); document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') dayCheck(); }); window.addEventListener('focus', dayCheck);   // catches window moves (no move event in browsers)

/* ---------- boot ---------- */
async function boot(){
  applyTheme(themePref());
  // PIN lock / demo copy (privacy.js): when locked, only the lock screen is drawn and no data is asked for.
  if (K.privacyGate && await K.privacyGate()) return;
  // Ask for the register list while the app info loads (both are read-only).
  const summaryP = api('summary').catch(() => null);
  try { Object.assign(K.info, await api('info')); } catch(e){ K.info.boot_error = e; }
  if (!K.info.remote && K.info.prefs && K.info.prefs.theme){ document.documentElement.dataset.themePref = K.info.prefs.theme; applyTheme(K.info.prefs.theme); }
  if (K.info.safe_mode){ paintNav(); render(); return; }
  K.prefs = K.info.prefs || {};
  document.documentElement.classList.toggle('compact', K.prefs.table?.density === 'compact');
  try { if (!K.info.remote && localStorage.getItem('kb.sidebar.collapsed') === '1') document.documentElement.classList.add('kb-side-collapsed'); } catch(e){}
  const summary = await summaryP;
  if (summary){ S.ledgers = summary.ledgers; paintSide(); } else { try { await loadLedgers(); } catch(e){} }
  render();
  if (K.loadPages) K.loadPages();
  const ur = K.info.update_result;
  if (ur){ toast(ur.ok ? {text: `Diwan-e-Hisaab updated to ${ur.to}`, sub: 'Your data was backed up first', duration: 7000} : {text: `The update to ${ur.to} didn’t finish`, sub: `You’re still on ${K.info.version}. Your data is safe.`, err: true, duration: 10000});
    api('updates/ack', {method:'POST'}).catch(() => {}); }
  if (K.info.update && K.info.update.state === 'available') toast({text: `Update available: ${K.info.update.version}`, action: 'View', onAction: () => { history.pushState({}, '', '?view=settings&section=updates'); render(); }, duration: 8000});
  updateReadyNotice();
  setInterval(async () => { if (!K.info.remote){ await refreshStatus(); updateReadyNotice(); } }, 60 * 1000);   // 2.9.3: updates are checked every minute
  let autoInstallTried = null;
  setInterval(async () => {   // opt-in auto install: only while no entry/form sheet is open
    const u = K.info.update;
    if (K.info.remote || !u || u.install_mode !== 'auto' || u.state !== 'ready' || autoInstallTried === u.version) return;
    if ($('#layer .scrim:not(.closing)')) return;
    try { await api('updates/install', {method:'POST', body: JSON.stringify({auto:true})});
      document.body.innerHTML = '<div class="empty" style="height:100vh;justify-content:center"><span class="spinner"></span><h3>Installing the update…</h3><p>Diwan-e-Hisaab will open again in a moment.</p></div>';
    } catch(e){ autoInstallTried = u.version; toast({text: e.message, err: true}); }
  }, 60 * 1000);
  setTimeout(reportWindow, 2000);
}
K.refreshAtt = () => { const r = route(); if (r.view === 'ledger' && S.led){ invalidate(S.led.id); refreshView({}); } };
async function toggleDensity(){
  const cur = K.prefs?.table?.density === 'compact' ? 'compact' : 'comfortable';
  const next = cur === 'compact' ? 'comfortable' : 'compact';
  document.documentElement.classList.toggle('compact', next === 'compact');
  K.prefs = {...(K.prefs || {}), table: {...(K.prefs?.table || {}), density: next}};
  toast({text: next === 'compact' ? 'Compact rows enabled' : 'Comfortable rows enabled'});
  if (!K.info.remote && !MOCK){
    try { K.prefs = await api('prefs/set', {method: 'POST', body: JSON.stringify({table: {density: next}})}); } catch(e){}
  }
}
Object.assign(K, {saveWithDuplicateReview, parseQty, qtyUnitFmt, searchMatcher, visibleRows, paintTable, itemById, signed, exportFiltered, setLastDate, defaultDate, $, $$, esc, I, money, nf, fdate, fdateShort, api, upload, toast, openSheet, closeSheet, openMenu, closeMenu, go, route, S, loadLedgers, findLedger,
  emptyState, render, download, store, setTheme, themePref, getMeta, invalidate, attachAC, suggestionsFor, parseAmount, parseRate, today, qtyFmt, defaultLedgerId,
  MOD, ago, reveal, guessCategory, refreshStatus, refreshView, boot, openRegister, openExpense, setLanguage, toggleDensity, paintTopPill, toggleSidebar, getPillPrefs, PILL_CATALOG, tool: {openExpense, openRegister, openSupplierHistory, openNeedsAttention, openPlotBudget, openHeadBudgets, openContractorAgreements, exportXlsx, exportPdf}, attachCatPicker, catLabel, parseCat, suggestCat, defaultDate, enterNext, rememberLedger, openEntryPreview});
applyTheme(themePref());
document.addEventListener('DOMContentLoaded', boot);
})();
