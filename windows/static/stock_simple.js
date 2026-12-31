/* 2.9.2 Stock, the simple way (site_stock.py). Everything on one page the moment it opens:
   what is left of each material, what each piece of work took (material, cost, labour, total), and the entries
   it was read from. Two buttons: "Used on work" and "Site count". Came is read from the register's entries. */
'use strict';
(function(){
const K = window.KB;
const {$, $$, esc, I, api, toast, openSheet, closeSheet, go, S, loadLedgers, findLedger, money, nf, fdate, today} = K;
const n = s => (Math.round(Number(s || 0) * 1000) / 1000).toLocaleString('en-US', {maximumFractionDigits: 3});   // 1.5 dumper stays 1.5
const fmtRateNum = v => {
  const num = Number(v);
  if (!Number.isFinite(num)) return '';
  return num.toLocaleString('en-US', {maximumFractionDigits: Math.abs(num) >= 10000 ? 0 : 2});
};
const fmtRate = r => {
  const val = r.display_rate || r.average_rate;
  if (!val) return '—';
  const unit = r.rate_unit || r.unit || '';
  const main = `Rs ${fmtRateNum(val)}${unit ? ` / ${esc(unit)}` : ''}`;
  return r.alt_rate ? `${main}<div class="faint" style="font-size:11px">Rs ${fmtRateNum(r.alt_rate)} / ${esc(r.alt_unit || '')}</div>` : main;
};
const fmtQtyCell = r => r.display_qty
  ? `<b>${n(r.display_qty)}</b> ${esc(r.display_unit)}<div class="faint" style="font-size:11px">${n(r.qty)} ${esc(r.unit)}</div>`
  : `<b>${n(r.qty)}</b> ${esc(r.unit)}`;
const fmtQtyChip = r => r.display_qty
  ? `<b>${n(r.display_qty)}</b> <span translate="no">${esc(r.display_unit)}</span>`
  : `<b>${n(r.qty)}</b> <span translate="no">${esc(r.unit)}</span>`;
const q = lid => 'site-stock?ledger=' + encodeURIComponent(lid);
const post = (lid, act, body) => api('site-stock/' + act + '?ledger=' + encodeURIComponent(lid), {method: 'POST', body: JSON.stringify(body)});

async function viewStock(r){
  if (!S.ledgers.length) await loadLedgers();
  const plots = S.ledgers.filter(l => l.type === 'plot');
  const L = (findLedger(r.id) && findLedger(r.id).type === 'plot') ? findLedger(r.id) : plots[0];
  if (!L) return `<div class="page-head"><div><h1 class="title">Stock</h1></div></div><div class="card"><p class="empty">Stock is kept for plot registers. Create a plot register first.</p></div>`;
  let d; try { d = await api(q(L.id)); } catch (e) { return `<div class="card"><p class="empty">${esc(e.message)}</p></div>`; }
  S.siteStock = {L, d};
  const mats = d.materials.filter(m => Number(m.came) || Number(m.used) || Number(m.left));
  const totals = d.totals_from_entries || [];
  const totalAmt = totals.reduce((a, r) => a + Number(r.amount || 0), 0);
  const totalEnt = totals.reduce((a, r) => a + Number(r.entries || 0), 0);
  const totalsCard = totals.length ? `<section class="card ss-card" id="ssEntryTotals"><h2>Total bought (from your entries)</h2>
      <p class="hint">Total quantity and rupees read directly from your register entries, regardless of what was used on site. Click any row to view its entries.</p>
      <table class="ss-table"><thead><tr><th>Material</th><th class="num">Entries</th><th class="num">Total quantity</th><th class="num">Avg rate</th><th class="num">Total amount</th></tr></thead>
      <tbody>${totals.map((r, i) => `<tr class="ss-row ss-summary-row" data-ss-search="${esc(r.search || r.item)}" tabindex="0">
        <td><b translate="no">${esc(r.item)}</b></td><td class="num">${nf.format(r.entries)}</td>
        <td class="num" translate="no">${fmtQtyCell(r)}</td>
        <td class="num" translate="no">${fmtRate(r)}</td>
        <td class="num"><b>${money(r.amount)}</b></td></tr>`).join('')}</tbody>
      <tfoot><tr><td><b>Total</b></td><td class="num"><b>${nf.format(totalEnt)}</b></td><td></td><td></td><td class="num"><b>${money(totalAmt)}</b></td></tr></tfoot></table></section>` : '';
  return `<div class="page-head"><div><h1 class="title">Stock</h1><div class="subtitle">Total bought from your entries, what each work took, and what is left on site.</div></div>
      <div class="actions"><button class="btn primary" id="ssUse">${I.plus} Used on work</button><button class="btn" id="ssCount">Site count</button></div></div>
    ${plots.length > 1 ? `<div class="ss-plot"><select class="input" id="ssPlot" aria-label="Plot">${plots.map(l => `<option value="${esc(l.id)}" ${l.id === L.id ? 'selected' : ''} translate="no">${esc(l.name)}</option>`).join('')}</select></div>` : ''}
    ${d.check.length ? `<section class="card ss-check"><h2>Check these entries</h2><p class="hint">The app could not be sure what these entries brought. Confirm once; it is remembered.</p>
      ${d.check.map((x, i) => `<div class="ss-check-row"><div><b translate="no">${esc(x.description)}</b> <span class="faint">${esc(fdate(x.date))}${x.voucher ? ' · ' + esc(x.voucher) : ''}</span>
        <div class="hint">${x.why.includes('maybe_not_arrived') ? 'This entry says the delivery may be pending. It is not counted until you confirm it arrived.' : 'Read as'} <span translate="no">${esc(x.item)} ${n(x.qty)} ${esc(x.unit)}</span></div></div>
        <button class="btn sm" data-ss-confirm="${i}">Confirm</button></div>`).join('')}</section>` : ''}
    ${totalsCard}
    <section class="ss-mats">${mats.length ? mats.map(m => `<div class="card ss-mat"><div class="ss-mat-name" translate="no">${esc(m.item)}</div>
        <div class="ss-left"><b>${n(m.left)}</b> <span translate="no">${esc(m.unit)}</span></div><div class="ss-left-label">left on site</div>
        <div class="ss-mat-line"><span>Came</span><b>${n(m.came)}</b></div><div class="ss-mat-line"><span>Used</span><b>${n(m.used)}</b></div>
        ${Number(m.out) ? `<div class="ss-mat-line"><span>Returned / wasted</span><b>${n(m.out)}</b></div>` : ''}
        ${Number(m.count_difference) ? `<div class="ss-mat-line"><span>Site count difference</span><b>${n(m.count_difference)}</b></div>` : ''}
        ${m.average_rate ? `<div class="ss-mat-line"><span>Average rate</span><b translate="no" style="text-align:right">${fmtRate(m)}</b></div>` : ''}
        ${m.total_amount ? `<div class="ss-mat-line"><span>Total spent</span><b>${money(m.total_amount)}</b></div>` : ''}</div>`).join('')
      : '<div class="card"><p class="empty">No material entries yet in this register.</p></div>'}</section>
    <section class="card ss-card"><h2>Each work</h2>
      ${d.works.length ? `<table class="ss-table"><thead><tr><th>Work</th><th>Material used</th><th class="num">Material cost</th><th class="num">Labour</th><th class="num">Total</th></tr></thead>
        <tbody>${d.works.map((w, i) => `<tr class="ss-row" data-ss-work="${i}" tabindex="0"><td><b translate="no">${esc(w.work)}</b><div class="faint">${w.first ? esc(fdate(w.first)) + (w.last !== w.first ? ' – ' + esc(fdate(w.last)) : '') : ''}</div></td>
          <td translate="no">${w.materials.map(m => `${esc(m.item)} ${n(m.qty)} ${esc(m.unit)}`).join(' · ') || '—'}</td>
          <td class="num">${money(w.material_cost)}${w.unpriced ? ' *' : ''}</td><td class="num">${w.labour ? money(w.labour) : '—'}</td><td class="num"><b>${money(w.total)}</b></td></tr>
          <tr class="ss-detail" data-ss-wd="${i}" hidden><td colspan="5">${useList(d, w.work)}</td></tr>`).join('')}</tbody></table>
        ${d.works.some(w => w.unpriced) ? '<p class="hint">* A material with no purchase rate yet is not in the cost.</p>' : ''}`
        : '<p class="empty">Nothing recorded yet. Press Used on work when material goes into a piece of work.</p>'}
    </section>
    <details class="card ss-card"><summary><b>Came, from your entries</b> <span class="faint">(${d.came.length})</span></summary>
      <table class="ss-table"><thead><tr><th>Date</th><th>Entry</th><th>Read as</th><th class="num">Amount</th><th></th></tr></thead><tbody>
      ${d.came.map((c, i) => `<tr><td>${esc(fdate(c.date))}</td><td translate="no">${esc(c.description)}</td><td translate="no">${esc(c.item)} ${n(c.qty)} ${esc(c.unit)}</td><td class="num">${c.amount ? money(c.amount) : '—'}</td>
        <td class="num">${c.expense_id ? `<button class="btn plain sm" data-ss-change="${i}">Change</button>` : `<button class="btn plain sm" data-ss-counted="${esc(c.id)}" data-count="0">Don't count</button>`}</td></tr>`).join('')}
      </tbody></table></details>
    ${(d.not_counted || []).length ? `<details class="card ss-card" id="ssNotCounted"><summary><b>Earlier stock records, not counted</b> <span class="faint">(${d.not_counted.length})</span></summary>
      <p class="hint">What came is read from your entries, so deliveries saved earlier in Construction Stock are not counted again. Count one only if it has no entry.</p>
      <table class="ss-table"><tbody>${d.not_counted.map(c => `<tr><td>${esc(fdate(c.date))}</td><td translate="no">${esc(c.item)} ${n(c.qty)} ${esc(c.unit)}</td><td class="num">${c.amount ? money(c.amount) : '—'}</td>
        <td class="num"><button class="btn plain sm" data-ss-counted="${esc(c.id)}" data-count="1">Count it too</button></td></tr>`).join('')}</tbody></table></details>` : ''}
    ${(d.uses_off || []).length ? `<details class="card ss-card" id="ssUsesOff"><summary><b>Earlier uses you removed</b> <span class="faint">(${d.uses_off.length})</span></summary>
      <ul class="ss-uses">${d.uses_off.map(u => `<li><b>${esc(fdate(u.date))}</b> <span translate="no">${esc(u.work)}: ${u.lines.map(l => `${esc(l.item)} ${n(l.qty)} ${esc(l.unit)}`).join(' · ')}</span> <button class="btn plain sm" data-ss-counted="${esc(u.id)}" data-count="1">Count again</button></li>`).join('')}</ul></details>` : ''}
    <p class="hint ss-foot">Full Construction Stock (bookings, receipts, corrections) is still in the plot's Construction menu. <button class="btn plain sm" id="ssFull">Open it</button></p>`;
}
function useList(d, work){
  const rows = d.uses.filter(u => u.work.trim().toLowerCase() === work.trim().toLowerCase());
  return `<ul class="ss-uses">${rows.map(u => `<li><b>${esc(fdate(u.date))}</b> <span translate="no">${u.lines.map(l => `${esc(l.item)} ${n(l.qty)} ${esc(l.unit)}`).join(' · ')}</span>${u.labour ? ` · labour ${money(u.labour)}` : ''}${u.note ? ` · <span translate="no">${esc(u.note)}</span>` : ''}
    ${u.source ? ' <span class="faint">(earlier stock record)</span>' : ''} <button class="btn plain sm" data-ss-edit="${esc(u.id)}">Edit</button> <button class="btn plain sm" ${u.source ? `data-ss-counted="${esc(u.id)}" data-count="0"` : `data-ss-del="${esc(u.id)}"`}>Remove</button></li>`).join('')}</ul>`;
}
viewStock.after = () => {
  const st = S.siteStock; if (!st) return;
  $('#ssPlot')?.addEventListener('change', e => go('stock', e.target.value));
  $('#ssFull')?.addEventListener('click', () => K.openConstructionStock(st.L.id));
  $('#ssUse')?.addEventListener('click', () => useSheet(st));
  $('#ssCount')?.addEventListener('click', () => countSheet(st));
  $$('[data-ss-search]').forEach(r => { const open = () => { S.filters = {ledger: st.L.id, q: r.dataset.ssSearch, from: '', to: '', added: '', direction: '', sort: 'date'}; go('ledger', st.L.id); }; r.onclick = open; r.onkeydown = e => { if (e.key === 'Enter') open(); }; });
  $$('[data-ss-work]').forEach(r => { const t = () => { const x = $(`[data-ss-wd="${r.dataset.ssWork}"]`); x.hidden = !x.hidden; }; r.onclick = e => { if (!e.target.closest('button')) t(); }; r.onkeydown = e => { if (e.key === 'Enter') t(); }; });
  $$('[data-ss-edit]').forEach(b => b.onclick = () => useSheet(st, st.d.uses.find(u => u.id === b.dataset.ssEdit)));
  $$('[data-ss-del]').forEach(b => b.onclick = async () => { try { await post(st.L.id, 'use/delete', {id: b.dataset.ssDel}); toast({text: 'Removed. Undo from Change history.'}); go('stock', st.L.id, true); } catch (e) { toast({text: e.message, err: true}); } });
  $$('[data-ss-confirm]').forEach(b => b.onclick = () => confirmSheet(st, st.d.check[+b.dataset.ssConfirm]));
  $$('[data-ss-change]').forEach(b => b.onclick = () => confirmSheet(st, st.d.came[+b.dataset.ssChange]));
  $$('[data-ss-counted]').forEach(b => b.onclick = async () => { try { await post(st.L.id, 'counted', {id: b.dataset.ssCounted, count: b.dataset.count === '1'}); toast({text: b.dataset.count === '1' ? 'Counted.' : 'Not counted. Undo from Change history.'}); go('stock', st.L.id, true); } catch (e) { toast({text: e.message, err: true}); } });
};
K.views.stock = viewStock;

const unitsFor = (d, item) => (d.units[item] || []).length ? d.units[item] : [];
function lineHtml(d, l = {}){
  return `<div class="ss-line"><input class="input" data-l-item list="ssItems" placeholder="Material" value="${esc(l.item || '')}" aria-label="Material">
    <input class="input" data-l-qty inputmode="decimal" placeholder="Qty" value="${esc(l.qty || '')}" aria-label="Quantity">
    <input class="input" data-l-unit list="ssUnits" placeholder="Unit" value="${esc(l.unit || '')}" aria-label="Unit">
    <button type="button" class="icon-btn sm" data-l-del aria-label="Remove line">${I.x}</button></div>`;
}
function bindLines(sh, d){
  const fill = row => { const it = $('[data-l-item]', row), un = $('[data-l-unit]', row); it.onchange = () => { const u = unitsFor(d, it.value.trim()); if (u.length && !un.value) un.value = u[0]; }; $('[data-l-del]', row).onclick = () => { if ($$('.ss-line', sh).length > 1) row.remove(); }; };
  $$('.ss-line', sh).forEach(fill);
  $('#ssAddLine', sh).onclick = () => { $('#ssLines', sh).insertAdjacentHTML('beforeend', lineHtml(d)); fill($$('.ss-line', sh).at(-1)); $$('.ss-line', sh).at(-1).querySelector('[data-l-item]').focus(); };
}
const datalists = d => `<datalist id="ssItems">${d.items.map(x => `<option value="${esc(x)}">`).join('')}</datalist><datalist id="ssUnits">${[...new Set(Object.values(d.units).flat())].map(x => `<option value="${esc(x)}">`).join('')}</datalist>`;

function useSheet(st, edit){
  const d = st.d;
  const sh = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="ssUT"><div class="sheet-head"><h2 id="ssUT">Used on work</h2><button class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><form id="ssUF" class="form-grid">${datalists(d)}
      <div class="field c4"><label for="ssWork">Work</label><input class="input" id="ssWork" list="ssWorks" required placeholder="e.g. Retaining wall" value="${esc(edit?.work || '')}"><datalist id="ssWorks">${d.known_works.map(x => `<option value="${esc(x)}">`).join('')}</datalist></div>
      <div class="field c2"><label for="ssDate">Date</label><input class="input" type="date" id="ssDate" required value="${esc(edit?.date || today())}"></div>
      <div class="field c6"><span class="lbl">Material used</span><div id="ssLines">${(edit?.lines || [{}]).map(l => lineHtml(d, l)).join('')}</div><button type="button" class="btn plain sm" id="ssAddLine">${I.plus} Another material</button></div>
      <div class="field c3"><label for="ssLabour">Labour for this work (Rs, optional)</label><input class="input money" id="ssLabour" inputmode="decimal" value="${esc(edit?.labour || '')}"></div>
      <div class="field c3"><label for="ssNote">Note (optional)</label><input class="input" id="ssNote" maxlength="300" value="${esc(edit?.note || '')}"></div>
      <p class="hint c6">Only the stock record changes. Entries and money are not touched.</p></form></div>
    <div class="sheet-foot"><span class="spacer"></span><button class="btn" data-close>Cancel</button><button class="btn primary" id="ssSave">Save</button></div></div>`);
  bindLines(sh, d); $('#ssWork', sh).focus();
  $('#ssSave', sh).onclick = async () => {
    if (!$('#ssUF', sh).reportValidity()) return;
    const lines = $$('.ss-line', sh).map(r => ({item: $('[data-l-item]', r).value.trim(), qty: $('[data-l-qty]', r).value.trim(), unit: $('[data-l-unit]', r).value.trim()})).filter(l => l.item || l.qty);
    try {
      await post(st.L.id, 'use', {id: edit?.source ? undefined : edit?.id, replaces: edit?.source ? edit.id : undefined, work: $('#ssWork', sh).value, date: $('#ssDate', sh).value, lines, labour: K.parseAmount($('#ssLabour', sh).value) || 0, note: $('#ssNote', sh).value});
      closeSheet(); toast({text: 'Stock updated.'}); go('stock', st.L.id, true);
    } catch (e) { toast({text: e.message, err: true}); }
  };
}
function countSheet(st){
  const d = st.d;
  const sh = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="ssCT"><div class="sheet-head"><h2 id="ssCT">Site count</h2><button class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><form id="ssCF" class="form-grid">${datalists(d)}
      <p class="hint c6">Write what is really on site now. From this date the app follows your count.</p>
      <div class="ss-line c6">${lineHtml(d).replace('<button type="button" class="icon-btn sm" data-l-del aria-label="Remove line">' + I.x + '</button>', '')}</div>
      <div class="field c3"><label for="ssCDate">Date</label><input class="input" type="date" id="ssCDate" required value="${esc(today())}"></div>
      <div class="field c3"><label for="ssCNote">Note (optional)</label><input class="input" id="ssCNote" maxlength="300"></div></form></div>
    <div class="sheet-foot"><span class="spacer"></span><button class="btn" data-close>Cancel</button><button class="btn primary" id="ssCSave">Save</button></div></div>`);
  const it = $('[data-l-item]', sh), un = $('[data-l-unit]', sh); it.onchange = () => { const u = unitsFor(d, it.value.trim()); if (u.length && !un.value) un.value = u[0]; }; it.focus();
  $('#ssCSave', sh).onclick = async () => {
    try { await post(st.L.id, 'count', {item: it.value.trim(), qty: $('[data-l-qty]', sh).value.trim(), unit: un.value.trim(), date: $('#ssCDate', sh).value, note: $('#ssCNote', sh).value});
      closeSheet(); toast({text: 'Stock updated.'}); go('stock', st.L.id, true); } catch (e) { toast({text: e.message, err: true}); }
  };
}
function confirmSheet(st, x){
  const d = st.d;
  const sh = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="ssKT"><div class="sheet-head"><h2 id="ssKT">Confirm entry</h2><button class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><form class="form-grid">${datalists(d)}<p class="c6"><b translate="no">${esc(x.description)}</b> · ${esc(fdate(x.date))}</p>
      <div class="c6"><span class="lbl">What came on site</span>${lineHtml(d, {item: x.item, qty: x.qty, unit: x.unit}).replace('<button type="button" class="icon-btn sm" data-l-del aria-label="Remove line">' + I.x + '</button>', '')}</div></form></div>
    <div class="sheet-foot"><button class="btn" id="ssKSkip">Not stock / not arrived yet</button><span class="spacer"></span><button class="btn" data-close>Cancel</button><button class="btn primary" id="ssKSave">Confirm</button></div></div>`);
  const send = async body => { try { await post(st.L.id, 'confirm', {expense_id: x.expense_id, ...body}); closeSheet(); toast({text: 'Stock updated.'}); go('stock', st.L.id, true); } catch (e) { toast({text: e.message, err: true}); } };
  $('#ssKSave', sh).onclick = () => send({item: $('[data-l-item]', sh).value.trim(), qty: $('[data-l-qty]', sh).value.trim(), unit: $('[data-l-unit]', sh).value.trim()});
  $('#ssKSkip', sh).onclick = () => send({skip: true});
}

/** In-register summary (2.9.9): "Materials bought" right at the top of every Plot register,
 *  so the owner sees total qty and rupees for Bricks, Cement, Steel, Water Bowsers etc. without
 *  having to remember Stock, My Pages or Books Assistant. Click any row to filter the table below. */
K.mountRegisterMaterialTotals = async lid => {
  const el = document.getElementById('regMatTotals');
  if (!el || K.info.remote || !lid) return;
  let d;
  try { d = await api(q(lid)); } catch (e) { return; }
  if (!document.getElementById('regMatTotals') || S.led?.id !== lid) return;
  const totals = d.totals_from_entries || [];
  if (!totals.length) { el.innerHTML = ''; return; }
  const totalAmt = totals.reduce((a, r) => a + Number(r.amount || 0), 0);
  const totalEnt = totals.reduce((a, r) => a + Number(r.entries || 0), 0);
  el.innerHTML = `<details class="card ss-reg-totals"><summary><b>Materials bought</b>
      <span class="ss-reg-chips">${totals.slice(0, 7).map(r =>
        `<span class="ss-reg-chip"><span translate="no">${esc(r.item)}</span> ${fmtQtyChip(r)}</span>`).join('')}</span>
      <span class="ss-reg-toggle">Full table ▾</span></summary>
    <p class="hint" style="margin:0 0 8px">Read directly from this register’s entries, regardless of what was used on site. Click any row to filter the entries below.</p>
    <div class="tbl-wrap"><table class="ss-table"><thead><tr><th>Material</th><th class="num">Entries</th><th class="num">Total quantity</th><th class="num">Avg rate</th><th class="num">Total amount</th></tr></thead>
    <tbody>${totals.map(r => `<tr class="ss-row ss-summary-row" data-ss-filter="${esc(r.search || r.item)}" tabindex="0">
      <td><b translate="no">${esc(r.item)}</b></td><td class="num">${nf.format(r.entries)}</td>
      <td class="num" translate="no">${fmtQtyCell(r)}</td>
      <td class="num" translate="no">${fmtRate(r)}</td>
      <td class="num"><b>${money(r.amount)}</b></td></tr>`).join('')}</tbody>
    <tfoot><tr><td><b>Total</b></td><td class="num"><b>${nf.format(totalEnt)}</b></td><td></td><td></td><td class="num"><b>${money(totalAmt)}</b></td></tr></tfoot></table></div></details>`;
  $$('[data-ss-filter]', el).forEach(row => {
    const apply = () => {
      const inp = document.getElementById('q');
      const term = row.dataset.ssFilter;
      S.filters = {...S.filters, q: term};
      if (inp) { inp.value = term; inp.dispatchEvent(new Event('input', {bubbles: true})); inp.scrollIntoView({behavior: 'smooth', block: 'center'}); }
    };
    row.onclick = apply;
    row.onkeydown = e => { if (e.key === 'Enter') apply(); };
  });
};

/** Overview card: what was bought (from entries) and what is left on each plot, one look (2.9.2 / 2.9.9). */
K.stockOverview = async host => {
  const el = document.getElementById(host); if (!el || K.info.remote) return;
  if (!S.ledgers.length) await loadLedgers();
  const plots = S.ledgers.filter(l => l.type === 'plot'); if (!plots.length) return;
  const parts = [];
  for (const L of plots.slice(0, 3)) {
    try {
      const d = await api(q(L.id));
      const m = d.materials.filter(x => Number(x.came) || Number(x.left));
      const bought = d.totals_from_entries || [];
      if (m.length || bought.length) {
        const boughtLine = bought.length ? `<div class="ss-ov-bought"><span class="faint">Total bought:</span>${bought.slice(0, 8).map(x => `<span class="ss-ov-mat"><span translate="no">${esc(x.item)}</span> ${fmtQtyChip(x)}</span>`).join('')}</div>` : '';
        parts.push(`<div class="ss-ov-plot"><b translate="no">${esc(L.name)}</b><div class="ss-ov-mats">${m.map(x => `<span class="ss-ov-mat"><span translate="no">${esc(x.item)}</span> <b>${n(x.left)}</b> <span translate="no">${esc(x.unit)}</span></span>`).join('')}</div>${boughtLine}<button class="btn plain sm" data-go-stock="${esc(L.id)}">Stock and each work ${I.chevR}</button></div>`);
      }
    } catch (e) { /* the page itself shows the reason */ }
  }
  if (!parts.length || !document.getElementById(host)) return;
  el.innerHTML = `<section class="card ss-overview"><div class="qp-section-head"><h2>Stock left on site</h2></div>${parts.join('')}</section>`;
  $$('[data-go-stock]', el).forEach(b => b.onclick = () => go('stock', b.dataset.goStock));
};
})();
