/* People and money (2.7.19): project picture, money received and what is left, monthly reminders,
   and the "people" answer in Ask. Plain words; every change is in History; nothing posts by itself. */
(function () {
'use strict';
const K = window.KB;
const {esc} = K;
const money = n => K.money(n);
const day = iso => K.fdate(iso);
const MON = m => { const [y, mm] = m.split('-'); return new Date(+y, +mm - 1, 1).toLocaleDateString('en-GB', {month: 'short', year: 'numeric'}); };

function bars(rows, key, label) {
  if (!rows.length) return '<p class="muted">Nothing recorded yet.</p>';
  const max = Math.max(...rows.map(r => Math.abs(r.amount))) || 1;
  return `<div class="mp-bars">${rows.map(r => `<div class="mp-bar-row"><span class="mp-bar-label">${esc(label(r[key]))}</span>
    <span class="mp-bar" aria-hidden="true"><i style="width:${Math.max(2, Math.round(100 * Math.abs(r.amount) / max))}%"></i></span><span class="money">${money(r.amount)}</span></div>`).join('')}</div>`;
}

async function render(body, lid) {
  let p, f;
  try { [p, f] = await Promise.all([K.api('project-picture?ledger=' + encodeURIComponent(lid)), K.api('funds?ledger=' + encodeURIComponent(lid))]); }
  catch (e) { body.innerHTML = `<p class="ask-explain">${esc(e.message)}</p>`; return; }
  const plot = p.register.type === 'plot';
  const est = p.estimate ? `<div class="mp-est"><div class="mp-est-top"><span>Construction so far <b class="money">${money(p.construction)}</b> of estimated <b class="money">${money(p.estimate)}</b></span><b>${p.estimate_used}%</b></div>
      <span class="mp-bar big" aria-hidden="true"><i style="width:${Math.min(100, p.estimate_used)}%" class="${p.estimate_used > 100 ? 'over' : ''}"></i></span>
      ${p.estimate_used > 100 ? '<p class="mp-warn">Spending is above the estimate.</p>' : ''}</div>` : '';
  body.innerHTML = `
    ${plot ? `<section class="mp-sec"><h3>Project cost so far</h3><div class="mp-grid">
      <div><span class="faint">Plot price</span><b class="money">${money(p.plot_price)}</b></div>
      <div><span class="faint">Plot fees (registry, transfer…)</span><b class="money">${money(p.acquisition)}</b></div>
      <div><span class="faint">Construction &amp; other</span><b class="money">${money(p.construction)}</b></div>
      <div class="mp-total"><span class="faint">Total project cost</span><b class="money">${money(p.total)}</b></div></div>
      ${est}
      <form class="mp-inline" id="mpEstForm"><label for="mpEst">Construction estimate (Rs)</label><input class="input sm money" id="mpEst" inputmode="numeric" value="${p.estimate || ''}" placeholder="e.g. 9000000">
        <button class="btn sm" type="submit">${p.estimate ? 'Update' : 'Set'}</button>${p.estimate ? '<button class="btn sm plain" type="button" id="mpEstOff">Remove</button>' : ''}</form></section>` : ''}
    <section class="mp-sec"><h3>Money in and what is left</h3>
      <div class="mp-grid three"><div><span class="faint">Money received</span><b class="money">${money(f.received)}</b></div>
        <div><span class="faint">Spent (entries)</span><b class="money">${money(f.spent)}</b></div>
        <div class="mp-total ${f.balance < 0 ? 'neg' : ''}"><span class="faint">${f.balance < 0 ? 'Spent more than received' : 'Left'}</span><b class="money">${money(Math.abs(f.balance))}</b></div></div>
      <p class="muted">Write down money given for this ${plot ? 'project' : 'register'} (for example by family or a partner). It is a simple list: entries and reports do not change.</p>
      ${f.items.length ? `<table class="tbl mp-tbl"><thead><tr><th>Date</th><th>From</th><th>Note</th><th class="r">Amount</th><th></th></tr></thead><tbody>
        ${f.items.map(x => `<tr><td>${esc(day(x.date))}</td><td><b>${esc(x.source)}</b></td><td class="muted">${esc(x.note)}</td><td class="r money">${money(x.amount)}</td>
          <td class="r"><button type="button" class="btn sm plain" data-fund-remove="${esc(x.id)}" data-source="${esc(x.source)}" aria-label="Remove money from ${esc(x.source)}">Remove</button></td></tr>`).join('')}</tbody></table>` : ''}
      <form class="mp-add" id="mpFundForm"><input class="input sm" type="date" id="mpDate" value="${new Date().toISOString().slice(0, 10)}" aria-label="Date received" required>
        <input class="input sm" id="mpFrom" placeholder="From (e.g. Abbu, partner)" maxlength="120" aria-label="Received from" required>
        <input class="input sm money" id="mpAmt" inputmode="numeric" placeholder="Amount" aria-label="Amount received" required>
        <input class="input sm" id="mpNote" placeholder="Note (optional)" maxlength="300" aria-label="Note">
        <button class="btn sm primary" type="submit">Add</button></form></section>
    <section class="mp-sec"><h3>${plot ? 'Construction by head' : 'Spending by head'} <span class="faint">(head = category)</span></h3>${bars(p.heads.slice(0, 10), 'head', h => h)}</section>
    <section class="mp-sec"><h3>By month</h3>${bars(p.months.slice(-12), 'month', MON)}</section>`;
  const toastErr = e => K.toast({text: e.message, err: true});
  const estForm = body.querySelector('#mpEstForm');
  if (estForm) estForm.onsubmit = async ev => { ev.preventDefault(); const v = K.parseAmount(body.querySelector('#mpEst').value);
    if (!v || v <= 0 || Number.isNaN(v)) return K.toast({text: 'Enter the estimate in rupees.', err: true});
    try { await K.api('project-estimate?ledger=' + encodeURIComponent(lid), {method: 'POST', body: JSON.stringify({amount: v})}); K.toast({text: 'Estimate saved'}); render(body, lid); } catch (e) { toastErr(e); } };
  body.querySelector('#mpEstOff')?.addEventListener('click', async () => { try { await K.api('project-estimate?ledger=' + encodeURIComponent(lid), {method: 'POST', body: JSON.stringify({amount: null})}); render(body, lid); } catch (e) { toastErr(e); } });
  body.querySelector('#mpFundForm').onsubmit = async ev => {
    ev.preventDefault();
    const amount = K.parseAmount(body.querySelector('#mpAmt').value);
    if (!amount || amount <= 0 || Number.isNaN(amount)) return K.toast({text: 'Enter the amount received.', err: true});
    const item = {date: body.querySelector('#mpDate').value, source: body.querySelector('#mpFrom').value.trim(), amount, note: body.querySelector('#mpNote').value.trim()};
    try { await K.api('funds?ledger=' + encodeURIComponent(lid), {method: 'POST', body: JSON.stringify({op: 'add', item})}); K.toast({text: `Rs ${amount.toLocaleString('en-PK')} from ${item.source} added`}); render(body, lid); } catch (e) { toastErr(e); }
  };
  body.querySelectorAll('[data-fund-remove]').forEach(b => {
    const label = 'Remove money from ' + (b.dataset.source || '');
    let timer = 0;
    const reset = () => { delete b.dataset.sure; b.textContent = 'Remove'; b.setAttribute('aria-label', label); };
    b.onclick = async () => {
      if (!b.dataset.sure) {
        b.dataset.sure = '1'; b.textContent = 'Confirm';
        b.setAttribute('aria-label', 'Confirm removal of money from ' + (b.dataset.source || ''));
        clearTimeout(timer); timer = setTimeout(() => { if (b.dataset.sure) reset(); }, 8000);
        return;
      }
      clearTimeout(timer);
      try { await K.api('funds?ledger=' + encodeURIComponent(lid), {method: 'POST', body: JSON.stringify({op: 'remove', item: {id: b.dataset.fundRemove}})}); K.toast({text: 'Removed (kept in History)'}); render(body, lid); } catch (e) { reset(); toastErr(e); }
    };
  });
}

K.openProject = function (lid) {
  const L = (K.S.ledgers || []).find(x => x.id === lid) || {};
  const s = K.openSheet(`<div class="sheet mp-sheet" role="dialog" aria-modal="true" aria-labelledby="mpT">
    <div class="sheet-head"><div><h2 id="mpT">${L.type === 'plot' ? 'Project picture' : 'Money in & left'}</h2><div class="muted" style="font-size:13px;margin-top:3px">${esc(L.name || '')}</div></div>
      <button type="button" class="icon-btn" data-close aria-label="Close">${K.I.x}</button></div>
    <div class="sheet-body" id="mpBody"><p class="muted">Loading…</p></div></div>`);
  render(s.querySelector('#mpBody'), lid);
};
document.addEventListener('click', e => { const b = e.target.closest('[data-action="project-picture"]'); if (b && K.S.led) K.openProject(K.S.led.id); });

/* Ask: the "people" answer (who was paid how much). */
K.renderPeople = function (a) {
  if (!a.people || !a.people.length) return '';
  return `<div class="ask-total"><div class="faint">Paid to people and shops</div><div class="ask-big money">${money(a.amount)}</div><div class="muted">${a.people.length} names · ${a.count} entries</div></div>
    <table class="tbl ask-tbl"><thead><tr><th>Paid to</th><th>Registers</th><th class="r">Entries</th><th class="r">Paid</th><th class="r">Agreed / left</th></tr></thead><tbody>
    ${a.people.map(p => `<tr class="ask-row" data-ask="${esc(p.name)}" tabindex="0" role="button" aria-label="Ask about ${esc(p.name)}"><td><b>${esc(p.name)}</b><div class="faint">${esc(day(p.first))}${p.last !== p.first ? ' – ' + esc(day(p.last)) : ''}</div></td><td>${esc(p.registers.join(', '))}</td>
      <td class="r">${p.count}</td><td class="r money">${money(p.amount)}</td><td class="r">${p.agreed ? `${money(p.agreed)} / <b class="money">${money(p.remaining)}</b>` : '<span class="faint">—</span>'}</td></tr>`).join('')}</tbody></table>
    <p class="faint">Click or press Enter on a name to see that person's entries. “Agreed / left” comes from Contractor Agreements.</p>`;
};
/* The people rows are inside the Ask answer, so bind once here. Enter/Space follows the
   same path as a mouse click (ask.js handles [data-ask] on the host). Space must not scroll. */
document.addEventListener('keydown', e => {
  if (e.key !== 'Enter' && e.key !== ' ') return;
  const row = e.target.closest && e.target.closest('tr.ask-row[data-ask][role="button"]');
  if (!row) return;
  e.preventDefault(); e.stopPropagation(); row.click();
});
})();
