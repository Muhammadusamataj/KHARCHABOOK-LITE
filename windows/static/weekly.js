/* Hafte ki report (2.9.x): one read-only page for a week, Monday to Sunday (weekly_report.py).
   What was spent and on what, stock used on each stage, stages with no labour recorded, what is owed on
   contractor agreements, and the week's entries still missing a voucher number or a category. */
(function(){
'use strict';
const K = window.KB;
if (!K) return;
const {$, $$, esc, money, api, go} = K;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const day = iso => { const [y, m, d] = String(iso).split('-').map(Number); return `${d} ${MONTHS[m - 1]} ${y}`; };
const name = s => String(s || '').replace(/^\p{Ll}/u, c => c.toUpperCase());

function change(now, before){
  if (!before) return now ? 'Nothing the week before' : '';
  const p = Math.round((now - before) * 100 / Math.abs(before));
  return `${p > 0 ? '+' : ''}${p}% on the week before (<span class="money">${money(before)}</span>)`;
}

async function viewWeekly(r){
  const back = Math.max(0, Number(r.id) || 0);
  const w = await api('/api/weekly-report?back=' + back);
  const regs = w.registers.map(x => `<section class="card wk-reg" data-wk-register="${esc(x.id)}">
      <div class="qp-section-head"><h2>${esc(x.name)}</h2><span class="qp-section-context">${x.entries} ${x.entries === 1 ? 'entry' : 'entries'}</span></div>
      <div class="wk-kpis"><div><span>Spent</span><strong class="money">${money(x.spent)}</strong><small>${change(x.spent, x.previous)}</small></div></div>
      ${x.top.length ? `<h3>On what</h3><div class="list">${x.top.map(t => `<div class="row"><div class="main"><div class="t">${esc(t.name)}</div></div><div class="end"><div class="t money">${money(t.amount)}</div></div></div>`).join('')}</div>` : ''}
      ${x.stock_used.length ? `<h3>Stock used on stages</h3><div class="list">${x.stock_used.map(s => `<div class="row"><div class="main"><div class="t">${esc(s.stage)} › ${esc(s.substage)}</div></div><div class="end"><div class="t">${esc(name(s.item))} ${esc(s.quantity)} ${esc(s.unit)}</div></div></div>`).join('')}</div>` : ''}
      ${x.no_labour.length ? `<p class="wk-warn">Stock was used but no labour was recorded this week on: ${x.no_labour.map(esc).join(', ')}.</p>` : ''}
      ${x.owed.length ? `<h3>Still owed on agreements</h3><div class="list">${x.owed.map(o => `<div class="row"><div class="main"><div class="t">${esc(o.vendor)}</div><div class="s">${esc(o.phase)}</div></div><div class="end"><div class="t money">${money(o.outstanding)}</div></div></div>`).join('')}</div>` : ''}
      ${x.incomplete_count ? `<h3>Not complete yet (${x.incomplete_count})</h3><div class="list">${x.incomplete.map(e => `<div class="row link" data-ledger="${esc(x.id)}" data-hl="${esc(e.id)}" role="link" tabindex="0"><div class="main"><div class="t">${esc(e.description || 'Entry')}</div><div class="s">${esc(day(e.date))} · no ${e.missing.map(m => m === 'voucher' ? 'voucher number' : m).join(', no ')}</div></div><div class="end"><div class="t money">${money(e.amount)}</div></div></div>`).join('')}</div>` : ''}
    </section>`).join('');
  return `<div class="page-head wk-head">
      <div><h1>Weekly report</h1><p class="faint">${esc(day(w.from))} – ${esc(day(w.to))}${w.complete ? '' : ' · so far, up to ' + esc(day(w.through))}</p></div>
      <div class="wk-nav"><button class="btn" data-wk-back="${back + 1}">‹ Week before</button>${back ? `<button class="btn" data-wk-back="${back - 1}">Next week ›</button>` : ''}</div>
    </div>
    <section class="card wk-total"><div class="wk-kpis">
      <div><span>Spent this week</span><strong class="money">${money(w.total)}</strong><small>${change(w.total, w.previous)}</small></div>
      <div><span>Entries</span><strong>${w.entries}</strong><small>${w.registers.length} register${w.registers.length === 1 ? '' : 's'}</small></div>
      <div><span>Not complete yet</span><strong>${w.incomplete_count}</strong><small>no voucher number or category</small></div>
    </div></section>
    ${regs || '<div class="empty card"><b>Nothing this week</b><p class="faint">No entries, stock used or money owed for this week.</p></div>'}`;
}
viewWeekly.after = () => {
  $$('[data-wk-back]').forEach(b => b.onclick = () => go('weekly', b.dataset.wkBack === '0' ? null : b.dataset.wkBack));
};
K.views.weekly = viewWeekly;
})();
