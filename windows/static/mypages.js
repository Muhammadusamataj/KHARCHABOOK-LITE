/* My Pages (2.8.15): the owner writes what they want to see; the app makes a read-only page from the books
   (pages.py; the AI helps understand the words when it is on). Saved pages sit under "My Pages" in the sidebar.
   Page titles and notes are in the language the owner wrote in, like Books Assistant answers. */
(function(){
'use strict';
const K = window.KB;
if (!K) return;
const {$, $$, esc, money, api, toast, route, I, openSheet, closeSheet} = K;
const NUM = new Intl.NumberFormat('en-US', {maximumFractionDigits: 3});
const nf = v => NUM.format(Number(v) || 0);
const POST = body => ({method: 'POST', body: JSON.stringify(body)});
const EXAMPLES = ['cement ka stage-wise hisaab', 'is mahine ka kharcha category wise', 'har mahine ka kharcha',
  'pichle mahine ki entries', 'Spending by register this year'];
const GROUP_LABEL = {none: 'No grouping', category: 'Category', subcategory: 'Sub-category', item: 'Item', stage: 'Stage',
  month: 'Month', week: 'Week', day: 'Day', person: 'Person (labour)', register: 'Register'};
const PERIOD_LABEL = {all: 'All time', today: 'Today', yesterday: 'Yesterday', this_week: 'This week', last_week: 'Last week',
  this_month: 'This month', last_month: 'Last month', this_year: 'This year', last_year: 'Last year', custom: 'Dates…'};
const MEASURE_LABEL = {amount: 'Amount (Rs)', qty: 'Quantity', count: 'Number of entries', rate: 'Rate (Rs per unit)'};
const PARTS = ['Stock issued', 'Direct material', 'Labour', 'Transport', 'Services'];
const chartIcon = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 16V9M8.7 16V4.5M13.3 16v-5M18 16H2"/></svg>';

let saved = [];          // [{id, title, spec}]
let draft = null;        // the page being made or changed: {spec, page, via, request, id, dirty}
let options = null;

const hidden = () => !!(K.privacy && K.privacy.amountsHidden && K.privacy.amountsHidden());
function fmt(page, v, unit){
  if (v === null || v === undefined) return '—';
  if (page.measure === 'qty') return nf(v) + (unit ? ' ' + unit : '');
  if (page.measure === 'count') return nf(v) + (v === 1 ? ' entry' : ' entries');
  if (page.measure === 'rate') return money(v) + (unit ? ' per ' + unit : '');
  return money(v);
}

/* ---------- sidebar ---------- */
async function loadList(){
  if (K.info.remote) return;
  try { saved = (await api('pages')).pages; } catch(e){ saved = []; }
  paintList();
}
function paintList(){
  const box = $('#sidePages'); if (!box) return;
  const sec = box.closest('.side-section'); if (sec) sec.hidden = !!K.info.remote || !saved.length;
  const r = route();
  box.innerHTML = saved.map(p => `<button class="side-reg side-page ${r.view === 'pages' && r.id === p.id ? 'active' : ''}" data-page-open="${esc(p.id)}" title="${esc(p.title)}">${chartIcon}<span class="nm">${esc(p.title)}</span></button>`).join('');
}
K.paintPages = paintList;
document.addEventListener('click', e => {
  const open = e.target.closest('[data-page-open]');
  if (open){ e.preventDefault(); draft = null; K.go('pages', open.dataset.pageOpen); return; }
  if (e.target.closest('[data-page-new]')){ e.preventDefault(); draft = null; K.go('pages'); }
});

/* ---------- the page ---------- */
function pageHtml(page, via){
  const sub = [page.period, page.registers.length > 2 ? page.registers.length + ' registers' : page.registers.join(', '), via ? 'made by ' + via : '']
    .filter(Boolean).map(esc).join(' · ');
  const tot = page.total || {};
  const kpis = [`<div class="mp-kpi"><span>${page.measure === 'rate' ? 'Average rate' : 'Total'}</span><b>${esc(fmt(page, tot.value, tot.unit))}</b><small>${nf(tot.count || 0)} ${page.stage_report ? 'stage lines' : (tot.count === 1 ? 'entry' : 'entries')}</small></div>`];
  if (page.measure === 'rate' && tot.qty) kpis.push(`<div class="mp-kpi"><span>Bought</span><b>${esc(nf(tot.qty))} ${esc(tot.unit || '')}</b><small>for ${esc(money(tot.amount || 0))}</small></div>`);
  if (page.stage_report && page.measure === 'qty') kpis.push(`<div class="mp-kpi"><span>Cost of it</span><b>${esc(money(tot.amount || 0))}</b><small>from the stage report</small></div>`);
  const big = page.groups.length > 1 ? page.groups.reduce((m, g) => (g.value || 0) > (m.value || 0) ? g : m) : null;
  if (big) kpis.push(`<div class="mp-kpi"><span>${page.measure === 'rate' ? 'Highest rate' : 'Biggest'}</span><b>${esc(big.label)}</b><small>${esc(fmt(page, big.value, big.unit))}</small></div>`);
  return `<article class="mp-page card" aria-label="${esc(page.title)}">
    <header class="mp-head"><h2>${esc(page.title)}</h2><div class="mp-sub">${sub}</div></header>
    <div class="mp-kpis">${kpis.join('')}</div>
    ${page.spec.chart && page.groups.length ? chartHtml(page) : ''}
    ${page.groups.length ? groupsHtml(page) : ''}
    ${page.entries.length ? entriesHtml(page) : ''}
    ${page.notes.length ? `<ul class="mp-notes">${page.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul>` : ''}
  </article>`;
}
function chartHtml(page){
  if (hidden()) return '<p class="mp-hint">The chart is hidden while amounts are hidden.</p>';
  const rows = page.groups.slice(0, 24), max = Math.max(...rows.map(g => g.value || 0), 1);
  return `<figure class="mp-chart" aria-label="Bar chart: ${esc(page.title)}">
    ${rows.map(g => `<div class="mp-bar-row" title="${esc(g.label)}: ${esc(fmt(page, g.value, g.unit))}">
      <span class="mp-bar-label">${esc(g.label)}${g.unit && page.measure === 'qty' && rows.some(x => x.unit !== g.unit) ? ` <small>(${esc(g.unit)})</small>` : ''}</span>
      <span class="mp-bar-track"><span class="mp-bar" style="width:${Math.max(0.5, (g.value || 0) / max * 100).toFixed(1)}%"></span></span>
      <span class="mp-bar-val">${esc(fmt(page, g.value, g.unit))}</span></div>`).join('')}
    ${page.groups.length > rows.length ? `<figcaption>${page.groups.length - rows.length} more in the table below</figcaption>` : ''}
  </figure>`;
}
function groupsHtml(page){
  const total = page.groups.reduce((s, g) => s + (g.value || 0), 0) || 1;
  const parts = page.stage_report && page.measure === 'amount';
  const qtyCost = page.stage_report && page.measure === 'qty';
  const head = GROUP_LABEL[page.spec.group] || 'Group';
  return `<div class="tbl-wrap mp-table"><table class="tbl"><thead><tr><th>${esc(head)}</th>${page.stage_report ? '<th>Stage</th>' : ''}
    <th class="num">${esc(MEASURE_LABEL[page.measure])}</th>${qtyCost ? '<th class="num">Cost</th>' : ''}${parts ? PARTS.map(p => `<th class="num">${esc(p)}</th>`).join('') : ''}
    <th class="num">${page.stage_report ? 'Lines' : 'Entries'}</th>${!['qty', 'rate'].includes(page.measure) ? '<th class="num">Share</th>' : ''}</tr></thead><tbody>
    ${page.groups.map(g => `<tr><td data-label="${esc(head)}"><b>${esc(g.label)}</b></td>${page.stage_report ? `<td data-label="Stage">${esc(g.stage || '')}</td>` : ''}
      <td class="num" data-label="${esc(MEASURE_LABEL[page.measure])}">${esc(fmt(page, g.value, g.unit))}</td>
      ${qtyCost ? `<td class="num" data-label="Cost">${esc(money(g.amount || 0))}</td>` : ''}
      ${parts ? PARTS.map(p => `<td class="num" data-label="${esc(p)}">${esc(money((g.parts || {})[p] || 0))}</td>`).join('') : ''}
      <td class="num" data-label="Entries">${nf(g.count)}</td>${!['qty', 'rate'].includes(page.measure) ? `<td class="num" data-label="Share">${((g.value || 0) / total * 100).toFixed(0)}%</td>` : ''}</tr>`).join('')}
    </tbody></table></div>`;
}
function entriesHtml(page){
  return `<details class="mp-entries" ${page.spec.group === 'none' ? 'open' : ''}><summary>Entries (${nf(page.entries.length + page.more_entries)})</summary>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>Date</th><th>Register</th><th>Description</th><th>Category</th><th class="num">Qty</th><th class="num">Amount</th></tr></thead><tbody>
    ${page.entries.map(e => `<tr><td data-label="Date">${esc(K.fdate ? K.fdate(e.date) : e.date)}</td><td data-label="Register">${esc(e.register)}</td>
      <td class="desc" data-label="Description">${esc(e.description)}${e.phone ? ' <span class="tag xs">Phone</span>' : ''}</td>
      <td data-label="Category">${esc([e.category, e.subcategory].filter(Boolean).join(' › '))}</td>
      <td class="num" data-label="Qty">${e.unit ? esc(nf(e.qty) + ' ' + e.unit) : ''}</td><td class="num" data-label="Amount">${esc(money(e.amount))}</td></tr>`).join('')}
    </tbody></table></div>${page.more_entries ? `<p class="mp-hint">${nf(page.more_entries)} older entries are not listed.</p>` : ''}</details>`;
}

/* ---------- change a page without the AI ---------- */
function editorHtml(spec){
  const o = options || {ledgers: [], groups: Object.keys(GROUP_LABEL), periods: Object.keys(PERIOD_LABEL), measures: Object.keys(MEASURE_LABEL)};
  const sel = (id, label, values, cur, names) => `<label class="mp-field"><span>${label}</span><select class="input" id="${id}">${values.map(v => `<option value="${esc(v)}" ${v === cur ? 'selected' : ''}>${esc(names[v] || v)}</option>`).join('')}</select></label>`;
  const regs = {'': 'All registers'}; o.ledgers.forEach(l => { regs[l.id] = l.name; });
  const reg = spec.ledgers.length === 1 ? spec.ledgers[0] : spec.ledgers.length ? 'several' : '';
  if (reg === 'several') regs.several = spec.ledgers.length + ' registers';
  return `<div class="mp-editor" role="group" aria-label="Change this page">
    ${sel('mpPeriod', 'Period', o.periods, spec.period, PERIOD_LABEL)}
    <span class="mp-dates" ${spec.period === 'custom' ? '' : 'hidden'}><label class="mp-field"><span>From</span><input class="input" type="date" id="mpFrom" value="${esc(spec.from || '')}"></label>
    <label class="mp-field"><span>To</span><input class="input" type="date" id="mpTo" value="${esc(spec.to || '')}"></label></span>
    ${sel('mpGroup', 'Group by', spec.source === 'stages' ? ['stage'] : o.groups, spec.group, GROUP_LABEL)}
    ${sel('mpMeasure', 'Show', spec.source === 'stages' ? (spec.items.length ? ['qty', 'amount'] : ['amount']) : (spec.items.length ? o.measures : ['amount', 'count']), spec.measure, MEASURE_LABEL)}
    ${sel('mpReg', 'Registers', Object.keys(regs), reg, regs)}
    <label class="mp-check"><input type="checkbox" id="mpChart" ${spec.chart ? 'checked' : ''} ${spec.group === 'none' ? 'disabled' : ''}> Chart</label>
    <label class="mp-check"><input type="checkbox" id="mpEntries" ${spec.entries ? 'checked' : ''}> Entries</label>
  </div>`;
}
function readEditor(spec){
  const s = {...spec};
  s.period = $('#mpPeriod').value; s.from = $('#mpFrom').value || null; s.to = $('#mpTo').value || null;
  s.group = $('#mpGroup').value; s.measure = $('#mpMeasure').value;
  const reg = $('#mpReg').value; if (reg !== 'several') s.ledgers = reg ? [reg] : [];
  s.chart = $('#mpChart').checked || (spec.group === 'none' && s.group !== 'none');
  s.entries = $('#mpEntries').checked;
  if (s.group !== spec.group || s.period !== spec.period || s.measure !== spec.measure || reg !== (spec.ledgers.length === 1 ? spec.ledgers[0] : spec.ledgers.length ? 'several' : '')) s.title = '';   // a fresh title for the new shape
  return s;
}

/* ---------- the screen ---------- */
async function viewPages(r){
  if (K.info.remote) return `<div class="card">${K.emptyState(I.alert, 'My Pages are on the computer', 'Open My Pages on the main computer.')}</div>`;
  if (!options) try { options = await api('pages/options'); } catch(e){}
  if (r.id && (!draft || draft.id !== r.id)){
    const page = await api('pages/open?id=' + encodeURIComponent(r.id));
    draft = {spec: page.spec, page, id: r.id, dirty: false};
  }
  if (!r.id && draft && draft.id) draft = null;
  const head = `<div class="page-head"><div><div class="eyebrow">My Pages</div><h1 class="title">${draft && draft.id ? esc(draft.page.title) : 'Make a page'}</h1>
    <div class="subtitle">Read only: a page shows your books and never changes an entry.</div></div>
    ${draft && draft.id ? `<div class="actions"><button class="btn" data-mp="up" title="Move up in the sidebar">↑</button><button class="btn" data-mp="down" title="Move down in the sidebar">↓</button><button class="btn" data-mp="rename">Rename</button><button class="btn danger" data-mp="delete">Remove page</button></div>` : ''}</div>`;
  const maker = `<form class="card card-pad mp-maker" id="mpForm">
    <label for="mpText"><b>What do you want to see?</b> <span class="faint">Write it in Roman Urdu or English.</span></label>
    <div class="mp-ask"><textarea class="input" id="mpText" rows="2" maxlength="500" placeholder="e.g. cement ka stage-wise hisaab">${esc(draft && !draft.id ? draft.request || '' : '')}</textarea>
    <button class="btn primary" id="mpMake">Make page</button></div>
    <div class="mp-examples" aria-label="Examples">${EXAMPLES.map(x => `<button type="button" class="chip" data-mp-example="${esc(x)}">${esc(x)}</button>`).join('')}</div></form>`;
  const body = draft ? `<section class="mp-work">${editorHtml(draft.spec)}
      <div class="mp-save">${draft.id ? (draft.dirty ? '<button class="btn primary" data-mp="update">Save changes</button><button class="btn" data-mp="revert">Undo changes</button>' : '') : '<button class="btn primary" data-mp="save">Save to My Pages</button>'}</div>
      <div id="mpPage">${pageHtml(draft.page, draft.by === 'ai' ? draft.ai_name : draft.by === 'rules' ? 'the app rules' : '')}</div></section>` : '';
  return head + (draft && draft.id ? '' : maker) + body;
}
viewPages.after = r => {
  paintList();
  const form = $('#mpForm');
  if (form){
    form.onsubmit = e => { e.preventDefault(); make($('#mpText').value); };
    $('#mpText').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey){ e.preventDefault(); make($('#mpText').value); } };
    $$('[data-mp-example]').forEach(b => b.onclick = () => { $('#mpText').value = b.dataset.mpExample; make(b.dataset.mpExample); });
    if (!draft) $('#mpText').focus();
  }
  const ed = $('.mp-editor');
  if (ed) ed.onchange = async e => {
    if (!draft) return;
    if (e.target.id === 'mpPeriod') $('.mp-dates').hidden = e.target.value !== 'custom';
    if (e.target.id === 'mpPeriod' && e.target.value === 'custom' && !$('#mpFrom').value && !$('#mpTo').value) return;
    await recompute(readEditor(draft.spec));
  };
  $$('[data-mp]').forEach(b => b.onclick = () => action(b.dataset.mp, b));
};
K.views.pages = viewPages;

async function make(text){
  text = String(text || '').trim();
  if (!text){ $('#mpText').focus(); return; }
  const btn = $('#mpMake'); if (btn){ btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> Making…'; }
  try {
    const r = await api('pages/preview', POST({text}));
    draft = {...r, id: null, dirty: false};
    K.render();
  } catch(e){ toast({text: e.message, err: true}); if (btn){ btn.disabled = false; btn.textContent = 'Make page'; } }
}
async function recompute(spec){
  try {
    const page = await api('pages/compute', POST({spec, id: draft.id}));
    draft = {...draft, spec: page.spec, page, dirty: !!draft.id};
    K.render();
  } catch(e){ toast({text: e.message, err: true}); }
}
async function action(what){
  try {
    if (what === 'save'){
      const r = await api('pages/save', POST({spec: draft.spec}));
      saved = r.pages; draft = {...draft, id: r.id, dirty: false};   // 2.9.3: the open editor keeps working while the saved page opens
      toast({text: 'Saved to My Pages', sub: 'It opens from the sidebar and works itself out from the books each time.'});
      K.go('pages', r.id);
    } else if (what === 'update'){
      const r = await api('pages/save', POST({spec: draft.spec, id: draft.id}));
      saved = r.pages; draft = {...draft, dirty: false}; toast({text: 'Page saved'}); K.render();
    } else if (what === 'revert'){ draft = null; K.render(); }
    else if (what === 'up' || what === 'down'){
      saved = (await api('pages/move', POST({id: draft.id, step: what === 'up' ? -1 : 1}))).pages; paintList();
    } else if (what === 'rename') rename();
    else if (what === 'delete') removePage();
  } catch(e){ toast({text: e.message, err: true}); }
}
function rename(){
  const sheet = openSheet(`<div class="sheet" role="dialog" aria-labelledby="mpRenameT"><div class="sheet-head"><h2 id="mpRenameT">Rename page</h2><button class="btn" data-close>Cancel</button></div>
    <form class="sheet-body" id="mpRenameF"><div class="field"><label for="mpRenameI">Title</label><input class="input" id="mpRenameI" maxlength="80" value="${esc(draft.spec.title)}"></div></form>
    <div class="sheet-foot"><button class="btn primary" id="mpRenameGo">Save</button></div></div>`);
  $('#mpRenameI').select();
  const go = async e => {
    e && e.preventDefault();
    const title = $('#mpRenameI').value.trim(); if (!title) return;
    try { const r = await api('pages/save', POST({spec: {...draft.spec, title}, id: draft.id})); saved = r.pages; draft = null; closeSheet(); K.render(); }
    catch(x){ toast({text: x.message, err: true}); }
  };
  $('#mpRenameF', sheet).onsubmit = go; $('#mpRenameGo', sheet).onclick = go;
}
function removePage(){
  const sheet = openSheet(`<div class="sheet" role="dialog" aria-labelledby="mpDelT"><div class="sheet-head"><h2 id="mpDelT">Remove this page?</h2><button class="btn" data-close>Cancel</button></div>
    <div class="sheet-body"><p>“${esc(draft.spec.title)}” leaves My Pages. Your entries are not touched.</p></div>
    <div class="sheet-foot"><button class="btn danger" id="mpDelGo">Remove page</button></div></div>`);
  $('#mpDelGo', sheet).onclick = async () => {
    try { saved = (await api('pages/remove', POST({id: draft.id}))).pages; draft = null; closeSheet(); K.go('pages'); }
    catch(x){ toast({text: x.message, err: true}); }
  };
}

// Loaded by boot() in app.js after the PIN-lock gate: asking while locked would send the window back to the lock screen.
K.loadPages = loadList;
window.addEventListener('popstate', () => setTimeout(paintList, 0));
})();
