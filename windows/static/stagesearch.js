/* Stage search: in a Plot register, typing a stage or sub-stage name (raft, lean, foundation)
   shows that stage's materials, quantities and known cost, read from Construction Stock's own
   stage report. Read-only; nothing is saved. Desktop only (the phone cannot open Construction Stock). */
(() => {
  'use strict';
  const K = window.KB;
  const {esc, nf} = K;
  const dec = new Intl.NumberFormat('en-US', {maximumFractionDigits: 2});
  const cache = {};                       // ledger id -> {at, report}
  const FRESH_MS = 15000;
  let painted = '';                       // ledger + query last shown, to drop late answers

  const norm = s => String(s || '').toLowerCase().replace(/\s+/g, ' ').trim();
  const words = s => norm(s).split(/[^a-z0-9]+/).filter(Boolean);
  const title = s => String(s || '').replace(/\b\p{L}/gu, c => c.toUpperCase());

  async function report(lid){
    const hit = cache[lid];
    if (hit && Date.now() - hit.at < FRESH_MS) return hit.report;
    const st = await K.api('construction-stock?ledger=' + encodeURIComponent(lid));
    cache[lid] = {at: Date.now(), report: Array.isArray(st.report) ? st.report : []};
    return cache[lid].report;
  }

  /* A plain search (no comma, voucher: or amount) whose every word starts a word of the stage
     name or of a sub-stage name. A stage-name match wins: "foundation" is the whole stage. */
  function match(rows, q){
    q = norm(q);
    if (!q || /[,|]|voucher:|^(rs\.?\s*)?[\d,.]+$/.test(q)) return null;
    const qw = words(q);
    if (!qw.length) return null;
    const fits = name => { const w = words(name); return qw.every(x => w.some(y => y.startsWith(x))); };
    const stageRows = rows.filter(r => fits(r.stage));
    if (stageRows.length){
      const stages = [...new Set(stageRows.map(r => r.stage))];
      if (stages.length === 1) return {label: stages[0], rows: stageRows, whole: true};
    }
    const subRows = rows.filter(r => fits(r.substage));
    if (!subRows.length) return null;
    const names = [...new Set(subRows.map(r => r.stage + ' › ' + r.substage))];
    return {label: names.length === 1 ? names[0] : names.join(', '), rows: subRows, whole: false};
  }

  function qtyText(q, unit){
    const n = Number(q);
    const base = `${dec.format(n)} ${esc(unit)}`;
    return unit === 'kg' && n >= 1000 ? `${base} <span class="faint">(${dec.format(n / 1000)} ton)</span>` : base;
  }

  function card(m){
    const qty = new Map();
    let cost = 0, unpriced = 0;
    const kinds = {};
    for (const r of m.rows){
      cost += Number(r.known_cost) || 0;
      unpriced += Number(r.unpriced_lines) || 0;
      for (const [k, v] of Object.entries(r.breakdown || {})) kinds[k] = (kinds[k] || 0) + (Number(v) || 0);
      for (const q of r.quantities || []){
        const key = norm(q.item) + '|' + q.unit + '|' + norm(q.specification);
        const was = qty.get(key) || {item: q.item, unit: q.unit, spec: q.specification, n: 0};
        was.n += Number(q.quantity) || 0;
        qty.set(key, was);
      }
    }
    const items = [...qty.values()].filter(x => Math.abs(x.n) > 1e-9).sort((a, b) => norm(a.item).localeCompare(norm(b.item)));
    const parts = Object.entries(kinds).filter(([, v]) => v).map(([k, v]) => `<span>${esc(k)} <b>${K.money(v)}</b></span>`).join('');
    const subs = m.whole && m.rows.length > 1
      ? `<div class="stage-card-subs">${m.rows.slice().sort((a, b) => b.known_cost - a.known_cost).map(r =>
          `<button type="button" class="stage-card-sub" data-stage-q="${esc(r.substage)}"><span>${esc(r.substage)}</span><b>${K.money(r.known_cost)}</b></button>`).join('')}</div>` : '';
    return `<section class="card stage-card" aria-label="Stage cost">
      <div class="stage-card-head"><div><span class="faint">${m.whole ? 'Stage' : 'Sub-stage'}</span><h3>${esc(m.label)}</h3></div>
        <div class="stage-card-total"><span class="faint">Total cost</span><strong>${K.money(cost)}</strong></div></div>
      ${items.length ? `<ul class="stage-card-items">${items.map(x => `<li><span>${esc(title(x.item))}${x.spec ? ` <span class="faint">${esc(x.spec)}</span>` : ''}</span><b>${qtyText(x.n, x.unit)}</b></li>`).join('')}</ul>`
        : '<p class="faint">No material quantities recorded for this stage yet.</p>'}
      ${parts ? `<div class="stage-card-parts">${parts}</div>` : ''}
      ${subs}
      ${unpriced ? `<p class="faint">${nf.format(unpriced)} line${unpriced > 1 ? 's have' : ' has'} no cost yet and ${unpriced > 1 ? 'are' : 'is'} not in the total.</p>` : ''}
      <p class="faint stage-card-note">From Construction Stock: material issued or booked to this stage, labour, transport and services. The entries below are the register search.</p>
    </section>`;
  }

  K.paintStageCard = async function(){
    const box = document.getElementById('stageCard');
    if (!box) return;
    const l = K.S.led, q = K.S.filters?.q || '';
    const key = (l?.id || '') + '\n' + norm(q);
    painted = key;
    if (!l || l.type !== 'plot' || K.info.remote || !norm(q)){ box.innerHTML = ''; return; }
    let rows;
    try { rows = await report(l.id); } catch { rows = []; }
    if (painted !== key) return;          // the search changed while loading
    const m = match(rows, q);
    box.innerHTML = m ? card(m) : '';
  };
  K.stageSearchForTest = {match};

  document.addEventListener('click', e => {
    const b = e.target.closest('[data-stage-q]');
    const input = document.getElementById('q');
    if (!b || !input) return;
    input.value = b.dataset.stageQ;
    input.dispatchEvent(new Event('input', {bubbles: true}));
  });
})();
