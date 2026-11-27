/* KharchaBook 2.4 — register analysis: Excel-style selection with an instant calculation bar, and a
   read-only summary by category/material. Explicit Delete Selected opens a separate confirmation; selection itself never changes records.

   Rules (financial safety):
   • Only the Amount and Qty columns can be selected — never the running Balance.
   • Amounts are signed: adjustments count as negative, exactly like the register total.
   • Quantities are only added up within the same unit. A quantity is "with unit" when a unit was
     typed. Without a unit it is shown separately: "entered" (a rate was given or the quantity is not
     1 — clearly typed) or "unverified" (Qty 1, no rate, no unit — may be real or the automatic
     default). Unverified quantities are never added into any total. Nothing is guessed or rewritten. */
(function(){
const K = window.KB;
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nf = new Intl.NumberFormat('en-US', {maximumFractionDigits: 0});
const nq = new Intl.NumberFormat('en-US', {maximumFractionDigits: 3});
const nr = new Intl.NumberFormat('en-US', {maximumFractionDigits: 2});
const money = n => (n < 0 ? '−' : '') + 'Rs ' + nf.format(Math.abs(Math.round(n)));
const plain = n => String(Math.round(n));

/* ---------- quantity classification (shared by the bar and the summary) ---------- */
const unitKey = u => { let k = String(u || '').trim().toLowerCase().replace(/\.$/, ''); if (k.length > 2 && /[^s]s$/.test(k)) k = k.slice(0, -1); return k; };
function qtyStatus(x){
  if (x.unit && String(x.unit).trim()) return 'unit';
  return (x.rate != null && x.rate !== '') || Number(x.qty || 1) !== 1 ? 'entered' : 'unverified';
}
function qtyGroups(items){
  const units = new Map(); let enteredQty = 0, entered = 0, unverified = 0, adj = 0;
  for (const x of items){
    if (x.direction === 'adjustment'){ adj++; continue; }
    const st = qtyStatus(x), q = Number(x.qty || 1);
    if (st === 'unit'){ const k = unitKey(x.unit); const g = units.get(k) || {qty: 0, amount: 0, n: 0, names: new Map()};
      g.qty += q; g.amount += Number(x.amount); g.n++; g.names.set(x.unit.trim(), (g.names.get(x.unit.trim()) || 0) + 1); units.set(k, g); }
    else if (st === 'entered'){ entered++; enteredQty += q; }
    else unverified++;
  }
  const list = [...units.values()].map(g => ({...g, unit: [...g.names.entries()].sort((a, b) => b[1] - a[1])[0][0], avg: g.qty ? g.amount / g.qty : null})).sort((a, b) => b.amount - a.amount);
  return {units: list, entered, enteredQty, unverified, adj};
}
K.qtyStatus = qtyStatus; K.qtyGroups = qtyGroups;

/* ---------- selection state ---------- */
const sel = {col: null, ids: new Set(), anchor: null, base: null, drag: null, ledger: null};
K.selHas = (id, col) => sel.col === col && sel.ids.has(id);
K.selMode = false;
const clear = () => { sel.col = null; sel.ids.clear(); sel.anchor = null; sel.drag = null; update(); };
K.selClear = clear;
K.selectedIds = () => ({col: sel.col, ids: [...sel.ids]});
const renderedIds = () => $$('#tbody tr[data-id]').map(tr => tr.dataset.id);
function range(a, b){ const ids = renderedIds(); let i = ids.indexOf(a), j = ids.indexOf(b); if (i < 0 || j < 0) return [b]; if (i > j) [i, j] = [j, i]; return ids.slice(i, j + 1); }
function setCol(col){ if (sel.col !== col){ sel.ids.clear(); sel.col = col; } }

/* ---------- copy ---------- */
async function copy(text, what){
  let ok = false;
  try { if (navigator.clipboard && window.isSecureContext){ await navigator.clipboard.writeText(text); ok = true; } } catch(e){}
  if (!ok){ const t = document.createElement('textarea'); t.value = text; t.style.cssText = 'position:fixed;opacity:0;top:0'; document.body.appendChild(t); t.select(); try { ok = document.execCommand('copy'); } catch(e){} t.remove(); }
  K.toast(ok ? {text: `Copied ${what}`, sub: text.length > 60 ? text.slice(0, 60) + '…' : text} : {text: 'Copy didn’t work here', err: true});
}

/* ---------- calculation bar ---------- */
let idx = {src: null, map: null};
const byId = () => { if (idx.src !== K.S.items){ idx = {src: K.S.items, map: new Map(K.S.items.map(x => [x.id, x]))}; } return idx.map; };   // O(1) lookups on big registers
function selectedItems(){ const m = byId(); return [...sel.ids].map(id => m.get(id)).filter(Boolean); }
function stats(){
  const items = selectedItems();
  if (sel.col === 'qty') return {items, q: qtyGroups(items)};
  const v = items.map(K.signed);
  return {items, n: v.length, sum: v.reduce((a, b) => a + b, 0), min: Math.min(...v), max: Math.max(...v), adj: items.filter(x => x.direction === 'adjustment').length};
}
function bar(){
  let b = $('#selbar');
  if (!b){ b = document.createElement('div'); b.id = 'selbar'; b.className = 'selbar'; b.setAttribute('role', 'region'); b.setAttribute('aria-label', 'Selection'); b.setAttribute('aria-live', 'polite'); document.body.appendChild(b);
    b.addEventListener('click', e => {
      const t = e.target.closest('[data-copy],[data-act]'); if (!t) return;
      if (t.dataset.copy) return copy(t.dataset.copy, t.dataset.what || 'value');
      const a = t.dataset.act;
      if (a === 'clear'){ if (K.selMode){ K.selMode = false; K.paintTable(); } clear(); }
      if (a === 'all') selectAll();
      if (a === 'summary') openSummary(true);
      if (a === 'delete') K.openBulkDelete(K.S.led.id,[...sel.ids]);
      if (a === 'group-bill') K.groupSelectedAsBill && K.groupSelectedAsBill([...sel.ids]);
      if (a === 'add-shared-bill') K.addSelectedToSharedBill && K.addSelectedToSharedBill([...sel.ids][0]);
      if (a === 'bills'){ const qs = new URLSearchParams({ledger: K.S.led.id, ids: [...sel.ids].join(','), book: 'bills', inline: '1'}); window.open('/export.pdf?' + qs, '_blank'); }
      if (a === 'list') copy(listText(), `${sel.ids.size} values`);
    }); }
  return b;
}
function listText(){
  const ids = renderedIds().filter(id => sel.ids.has(id)); const rest = [...sel.ids].filter(id => !ids.includes(id));
  const m = byId(); return [...ids, ...rest].map(id => m.get(id)).filter(Boolean).map(x => sel.col === 'qty' ? `${nq.format(x.qty || 1).replace(/,/g, '')}${x.unit ? '\t' + x.unit : ''}` : plain(K.signed(x))).join('\n');
}
function update(){
  if (K.route().view !== 'ledger' && (sel.ids.size || K.selMode)){ sel.ids.clear(); sel.col = null; K.selMode = false; }
  // keep only entries that are still in the register / current filter
  if (sel.ids.size && K.S.led){ const vis = new Set(K.visibleRows().map(x => x.id)); for (const id of [...sel.ids]) if (!vis.has(id)) sel.ids.delete(id); }
  $$('#tbody td.sel').forEach(td => td.classList.remove('sel'));
  $$('#mlist .m-row.sel').forEach(r => r.classList.remove('sel'));
  let onScreen = 0;
  if (sel.ids.size){
    for (const tr of $$('#tbody tr[data-id]')) if (sel.ids.has(tr.dataset.id)){ onScreen++; tr.querySelector(`td[data-sel="${sel.col}"]`)?.classList.add('sel'); }
    let mOn = 0; for (const r of $$('#mlist .m-row[data-mid]')) if (sel.ids.has(r.dataset.mid)){ mOn++; r.classList.add('sel'); }
    onScreen = Math.max(onScreen, mOn);
  }
  const b = bar(), n = sel.ids.size;
  const oneItem = n === 1 ? byId().get([...sel.ids][0]) : null;
  const canAddShared = !!(oneItem && !(oneItem.shared_group && oneItem.shared_group.id));
  const groupBtn = n ? `<button type="button" class="btn sm" data-act="group-bill" title="Put these saved items under one shared bill — no amount is changed">Group Under One Bill</button>` : '';
  const addBtn = canAddShared ? `<button type="button" class="btn sm" data-act="add-shared-bill" title="Add this saved entry to an existing Shared Bill in this register — no amount is changed">Add to Shared Bill</button>` : '';
  document.body.classList.toggle('has-selbar', !!n || K.selMode);
  if (!n && !K.selMode){ b.classList.remove('on'); b.innerHTML = ''; return; }
  const offscreen = n - onScreen;
  const fig = (label, val, raw, what) => `<button type="button" class="sb-fig" data-copy="${esc(raw)}" data-what="${esc(what)}" title="Copy ${esc(what)}"><span>${label}</span><b>${val}</b></button>`;
  let body;
  if (!n) body = `<span class="sb-n">Tap entries to select</span>`;
  else if (sel.col === 'qty'){
    const {q} = stats();
    const parts = q.units.map(g => fig(esc(g.unit), nq.format(g.qty), nq.format(g.qty).replace(/,/g, '') + ' ' + g.unit, `total ${g.unit}`)).join('');
    body = `<span class="sb-n"><b>${nf.format(n)}</b> quantities</span>${parts || '<span class="sb-note">No quantities with a unit</span>'}
      ${q.entered ? `<span class="sb-note" title="A quantity was typed but without a unit — it can’t be added to unit totals">${nf.format(q.entered)} without unit (Qty ${nq.format(q.enteredQty)})</span>` : ''}
      ${q.unverified ? `<span class="sb-note warn" title="Qty 1 with no unit or rate — may be a real 1 or the automatic default. Not added to any total.">${nf.format(q.unverified)} unverified Qty 1</span>` : ''}
      ${q.adj ? `<span class="sb-note">${q.adj} adjustment${q.adj > 1 ? 's' : ''} not counted</span>` : ''}`;
  } else {
    const s = stats();
    body = `<span class="sb-n"><b>${nf.format(s.n)}</b> selected</span>${fig('Sum', money(s.sum), plain(s.sum), 'sum')}${n > 1 ? fig('Average', money(s.sum / s.n), plain(s.sum / s.n), 'average') + fig('Min', money(s.min), plain(s.min), 'minimum') + fig('Max', money(s.max), plain(s.max), 'maximum') : ''}${s.adj ? `<span class="sb-note">${s.adj} adjustment${s.adj > 1 ? 's' : ''} subtracted</span>` : ''}`;
  }
  b.innerHTML = `<div class="sb-in">${body}${offscreen ? `<span class="sb-note">${nf.format(offscreen)} not on screen</span>` : ''}<span class="sb-sp"></span>
    ${K.selMode ? `<button type="button" class="btn sm" data-act="all">All</button>` : ''}
    ${n ? `${addBtn}${groupBtn}<button type="button" class="btn sm danger" data-act="delete" title="Review an exact deletion preview before confirming">Delete Selected…</button>${K.info.remote ? '' : `<button type="button" class="btn sm" data-act="bills" title="Open a printable PDF of receipts for these selected entries">Print Bills</button>`}<button type="button" class="btn sm" data-act="summary" title="Summary by category of the selected entries">Summary</button><button type="button" class="btn sm" data-act="list" title="Copy the selected values, one per line (Ctrl+C) — paste into Excel">Copy</button>` : ''}
    <button type="button" class="btn sm ${K.selMode ? 'primary' : 'icon-only'}" data-act="clear" aria-label="${K.selMode ? 'Done' : 'Clear selection'}" title="${K.selMode ? 'Done' : 'Clear selection (Esc)'}">${K.selMode ? 'Done' : '✕'}</button></div>`;
  b.classList.add('on');
}
K.selUpdate = update;
function selectAll(){
  if (!K.S.led) return;
  setCol(sel.col === 'qty' ? 'qty' : 'amt'); K.visibleRows().forEach(x => sel.ids.add(x.id)); update();
}

/* ---------- desktop: click, Ctrl/Shift-click, drag, keyboard ---------- */
document.addEventListener('mousedown', e => {
  if (e.button !== 0) return;
  const td = e.target.closest('#tbody td[data-sel]');
  if (!td){
    if (sel.ids.size && !e.target.closest('#selbar,.menu,.toasts,#layer,.viewer,#tfoot,.att-clip') && !K.selMode) clear();
    return;
  }
  if (td.classList.contains('editing') || e.target.closest('input,textarea')) return;
  const id = td.closest('tr').dataset.id, col = td.dataset.sel;
  e.preventDefault();                                   // no text highlight while selecting
  td.closest('tr').focus({preventScroll: true});
  if (e.shiftKey && sel.anchor && sel.col === col){ sel.ids = new Set([...(sel.base || []), ...range(sel.anchor, id)]); }
  else if (e.ctrlKey || e.metaKey){ setCol(col); sel.ids.has(id) ? sel.ids.delete(id) : sel.ids.add(id); sel.anchor = id; sel.base = new Set(sel.ids); }
  else { setCol(col); sel.ids = new Set([id]); sel.anchor = id; sel.base = new Set(); }
  sel.drag = {col, from: id, base: new Set(e.ctrlKey || e.metaKey ? sel.ids : (e.shiftKey ? sel.base || [] : []))};
  update();
});
document.addEventListener('mouseover', e => {
  if (!sel.drag || !(e.buttons & 1)) return;
  const td = e.target.closest(`#tbody td[data-sel="${sel.drag.col}"]`); if (!td) return;
  const id = td.closest('tr').dataset.id;
  sel.ids = new Set([...sel.drag.base, ...range(sel.drag.from, id)]); update();
});
document.addEventListener('mouseup', () => { if (sel.drag){ sel.drag = null; sel.base = new Set(sel.ids); } });

document.addEventListener('keydown', e => {
  if (K.route().view !== 'ledger') return;
  const typing = e.target.closest('input,textarea,select,[contenteditable]'), overlay = $('#layer .scrim, .viewer, .menu');
  if (e.key === 'Escape' && (sel.ids.size || K.selMode) && !typing && !overlay){ e.preventDefault(); e.stopPropagation(); if (K.selMode){ K.selMode = false; K.paintTable(); } clear(); return; }
  if (typing || overlay) return;
  const k = e.key.toLowerCase();
  if ((e.ctrlKey || e.metaKey) && k === 'c' && sel.ids.size && !String(window.getSelection())){ e.preventDefault(); copy(listText(), `${sel.ids.size} values`); return; }
  if ((e.ctrlKey || e.metaKey) && k === 'a' && $('#tbody')){ e.preventDefault(); selectAll(); return; }
  if (e.shiftKey && (e.key === 'ArrowDown' || e.key === 'ArrowUp')){
    const tr = e.target.closest('#tbody tr[data-id]'); if (!tr) return;
    const nxt = e.key === 'ArrowDown' ? tr.nextElementSibling : tr.previousElementSibling; if (!nxt || !nxt.dataset.id) return;
    if (!sel.ids.size || sel.col !== 'amt'){ setCol('amt'); sel.anchor = tr.dataset.id; sel.base = new Set(); }
    sel.ids = new Set([...(sel.base || []), ...range(sel.anchor, nxt.dataset.id)]); update();   // the register's own handler moves the focus
  }
}, true);

/* ---------- phone: long-press to select, tap to toggle ---------- */
let lp = null;
document.addEventListener('touchstart', e => {
  const r = e.target.closest('#mlist .m-row'); if (!r || K.selMode) return;
  const t = e.touches[0]; lp = {r, x: t.clientX, y: t.clientY, timer: setTimeout(() => {
    lp.fired = true; K.selMode = true; setCol('amt'); sel.ids.add(r.dataset.mid); navigator.vibrate && navigator.vibrate(12); K.paintTable(); update(); }, 480)};
}, {passive: true});
document.addEventListener('touchmove', e => { if (!lp) return; const t = e.touches[0]; if (Math.abs(t.clientX - lp.x) > 10 || Math.abs(t.clientY - lp.y) > 10){ clearTimeout(lp.timer); lp = null; } }, {passive: true});
document.addEventListener('touchend', () => { if (!lp) return; if (!lp.fired){ clearTimeout(lp.timer); lp = null; } else { const done = lp; setTimeout(() => { if (lp === done) lp = null; }, 400); } }, {passive: true});
document.addEventListener('contextmenu', e => { if (e.target.closest('#mlist .m-row')) e.preventDefault(); });
document.addEventListener('click', e => {
  const r = e.target.closest('#mlist .m-row');
  if (r && (K.selMode || (lp && lp.fired))){
    e.preventDefault(); e.stopPropagation();
    if (lp && lp.fired){ lp = null; return; }            // the click that ends the long-press
    setCol('amt'); sel.ids.has(r.dataset.mid) ? sel.ids.delete(r.dataset.mid) : sel.ids.add(r.dataset.mid); update(); return;
  }
  const a = e.target.closest('[data-action="select-all"],[data-action="m-more"],[data-action="summary"]');
  if (a){ e.preventDefault(); e.stopPropagation();
    if (a.dataset.action === 'select-all') selectAll();
    if (a.dataset.action === 'm-more'){ K.S.mShow = (K.S.mShow || 300) + 500; K.paintTable(); }
    if (a.dataset.action === 'summary'){ K.closeMenu && K.closeMenu(); openSummary(false); } }
}, true);

/* keep the selection in step with repaints (filter changes, edits, another register) */
let lastLedger = null;
new MutationObserver(() => {
  const id = K.S.led && K.S.led.id;
  if (id !== lastLedger){ lastLedger = id; K.S.mShow = 300; K.selMode = false; sel.col = null; sel.ids.clear(); }
  update();
}).observe(document.getElementById('view') || document.body, {childList: true, subtree: true, attributes: false});
window.addEventListener('popstate', () => { K.selMode = false; clear(); });

/* ---------- summary by category / material (read-only) ---------- */
function openSummary(fromSelection){
  const L = K.S.led; if (!L) return;
  const plot = L.type === 'plot', f = K.S.filters;
  const items = fromSelection && sel.ids.size ? selectedItems() : K.visibleRows();
  const scope = fromSelection && sel.ids.size ? `${nf.format(items.length)} selected ${items.length === 1 ? 'entry' : 'entries'}`
    : (f.q || f.from || f.to) ? `Filter: ${[f.q ? '“' + f.q.trim() + '”' : '', f.from || f.to ? `${f.from ? K.fdate(f.from) : 'start'} – ${f.to ? K.fdate(f.to) : 'latest'}` : ''].filter(Boolean).join(' · ')} · ${nf.format(items.length)} entries`
    : `Whole register · ${nf.format(items.length)} entries`;
  const groups = new Map();
  for (const x of items){ const k = x.category + '\u0000' + (x.subcategory || ''); const g = groups.get(k) || {cat: x.category, sub: x.subcategory || '', items: [], amount: 0}; g.items.push(x); g.amount += K.signed(x); groups.set(k, g); }
  const rows = [...groups.values()].sort((a, b) => b.amount - a.amount);
  const total = rows.reduce((a, g) => a + g.amount, 0);
  const qtyCell = g => {
    const q = qtyGroups(g.items); const out = [];
    q.units.forEach(u => out.push(`<div class="qline"><b>${nq.format(u.qty)}</b> ${esc(u.unit)} <span class="faint">· avg ${money(u.avg).replace('Rs ', 'Rs ')}/${esc(u.unit)}</span></div>`));
    if (q.entered) out.push(`<div class="qline faint" title="Quantity typed without a unit — not added to unit totals">${nq.format(q.enteredQty)} without unit (${q.entered})</div>`);
    if (q.unverified) out.push(`<div class="qline warn" title="Qty 1 with no unit or rate — may be a real 1 or the automatic default; not counted">${q.unverified} unverified Qty 1</div>`);
    return out.join('') || '<span class="faint">—</span>';
  };
  const tsv = () => {
    const head = ['Category', 'Sub-category', 'Entries', 'Amount'].concat(plot ? ['Quantity', 'Unit', 'Average rate', 'Without unit (entries)', 'Unverified Qty 1 (entries)'] : []);
    const lines = [head.join('\t')];
    for (const g of rows){
      const base = [g.cat, g.sub, g.items.length, plain(g.amount)];
      if (!plot){ lines.push(base.join('\t')); continue; }
      const q = qtyGroups(g.items);
      if (!q.units.length) lines.push(base.concat(['', '', '', q.entered || '', q.unverified || '']).join('\t'));
      q.units.forEach((u, i) => lines.push((i ? ['', '', '', ''] : base).concat([u.qty, u.unit, nr.format(u.avg).replace(/,/g, ''), i ? '' : (q.entered || ''), i ? '' : (q.unverified || '')]).join('\t')));
    }
    lines.push(['Total', '', items.length, plain(total)].join('\t'));
    return lines.join('\n');
  };
  const sh = K.openSheet(`<div class="sheet wide" role="dialog" aria-modal="true" aria-labelledby="smT">
    <div class="sheet-head"><div><h2 id="smT">Summary by Category</h2><div class="muted" style="font-size:13px;margin-top:3px">${esc(L.name)} · ${esc(scope)}</div></div><button type="button" class="icon-btn" data-close aria-label="Close">${K.I.x}</button></div>
    <div class="sheet-body">
      ${rows.length ? `<div class="tbl-wrap"><table class="tbl sum-tbl"><thead><tr><th>Category</th><th class="r">Entries</th><th class="r">Amount</th>${plot ? '<th>Quantity · average rate</th>' : ''}</tr></thead><tbody>
        ${rows.map(g => `<tr><td class="desc">${esc(g.cat)}${g.sub ? `<span class="sub"> › ${esc(g.sub)}</span>` : ''}</td><td class="r">${nf.format(g.items.length)}</td><td class="r amt">${money(g.amount)}</td>${plot ? `<td class="qcell">${qtyCell(g)}</td>` : ''}</tr>`).join('')}
        </tbody><tfoot><tr><td>Total</td><td class="r">${nf.format(items.length)}</td><td class="r money">${money(total)}</td>${plot ? '<td></td>' : ''}</tr></tfoot></table></div>
        ${plot ? `<p class="muted sum-note">Quantities are added only within the same unit; the average rate is amount ÷ quantity for those entries. Quantities without a unit and <b>unverified Qty 1</b> entries (no unit, no rate — may be genuine or the automatic default) are listed separately and never counted. Type a unit with the quantity (e.g. <i>50 bags</i>) to include an entry. Nothing here changes your data.</p>` : ''}`
        : K.emptyState(K.I.search, 'Nothing to summarise', 'No entries match.')}
    </div>
    <div class="sheet-foot"><span class="spacer"></span><button type="button" class="btn" data-close>Close</button>${rows.length ? '<button type="button" class="btn primary" id="smCopy">Copy Table</button>' : ''}</div></div>`);
  $('#smCopy', sh)?.addEventListener('click', () => copy(tsv(), 'summary table'));
  ($('#smCopy', sh) || $('.sheet-foot [data-close]', sh))?.focus();   // focus inside the dialog: Esc closes, Tab stays in it
}
K.openSummary = openSummary;
})();
