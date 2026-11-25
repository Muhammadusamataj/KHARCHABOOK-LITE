/* Tidy up: set heads for unclear entries (ticked rows only, one undoable batch) and plain data checks.
   Opened from Overview / Needs Attention. Nothing changes until the owner presses a button. */
(function () {
'use strict';
const K = window.KB;
const {esc} = K;
const money = n => K.money(n);
const day = iso => K.fdate(iso);
const KIND = {zero: 'Amount is Rs 0', transfer: 'Money moved, not spent?', duplicate: 'Entered twice?', future: 'Date in the future', receipt: 'No bill attached'};

function entryLine(e) {
  return `<span class="tidy-entry" data-ledger="${esc(e.ledger_id)}" data-hl="${esc(e.id)}" role="link" tabindex="0" title="Open in its register"><b>${esc(e.description)}</b>
    <span class="faint">${esc(day(e.date))} · ${esc(e.ledger)}</span><span class="money">${money(e.amount)}</span></span>`;
}

function render(d) {
  const lists = Object.entries(d.known_heads || {}).map(([s, names]) => `<datalist id="tidyHeads-${s}">${names.map(n => `<option value="${esc(n)}">`).join('')}</datalist>`).join('');
  const heads = d.heads.length ? `<section class="tidy-sec"><h3>Heads to set <span class="chip">${d.heads.length}</span></h3>
    <p class="muted">A head is the category of an expense, like Material or Labour. These entries are under Miscellaneous or Other. Tick the ones you agree with and press Apply; you can change a suggested head first. Only the head changes.</p>
    <div class="tidy-list">${d.heads.map(h => `<label class="tidy-row"><input type="checkbox" data-tidy-id="${esc(h.id)}" ${h.suggested && !h.weak ? 'checked' : ''} aria-label="Change head of ${esc(h.description)}">
      <span class="tidy-what"><b>${esc(h.description)}</b><span class="faint">${esc(day(h.date))} · ${esc(h.ledger)} · ${money(h.amount)}</span></span>
      <span class="tidy-head"><input class="input sm" list="tidyHeads-${esc(h.scope)}" data-tidy-head="${esc(h.id)}" value="${esc(h.suggested || '')}" placeholder="Choose head" aria-label="New head for ${esc(h.description)}">
      <span class="faint">${h.suggested ? (h.weak ? 'weak guess: ' : 'from ') + esc(h.reason) + (h.weak ? ' — tick only if right' : '') : h.reason ? esc(h.reason) : 'no suggestion'}</span></span></label>`).join('')}</div>
    <div class="tidy-foot"><span class="muted" id="tidyCount"></span><button type="button" class="btn primary sm" id="tidyApply">Apply</button></div></section>`
    : `<section class="tidy-sec"><h3>Heads</h3><p class="muted">Every entry has a clear head.</p></section>`;
  const checks = d.checks.length ? `<section class="tidy-sec"><h3>Things to check <span class="chip">${d.checks.length}</span></h3>
    <div class="tidy-check-tools"><label class="check"><input type="checkbox" id="tidyCheckAll"> Select all</label>
      <button type="button" class="btn sm" id="tidyDismissChecked" disabled>Dismiss selected</button>
      <button type="button" class="btn sm" id="tidyNoBillChecked" hidden>Receipt not required</button></div>
    ${d.checks.map(ch => `<div class="tidy-check" data-key="${esc(ch.key)}" data-kind="${esc(ch.kind)}"><div class="tidy-check-head"><label class="check"><input type="checkbox" data-tidy-check="${esc(ch.key)}" aria-label="Select check: ${esc(KIND[ch.kind] || ch.kind)}"> <b>${esc(KIND[ch.kind] || ch.kind)}</b></label>
      <button type="button" class="btn plain sm" data-tidy-dismiss="${esc(ch.key)}" title="Hides this check from this list only; no entry or backup is deleted">It's fine</button></div>
      <p class="muted">${esc(ch.text)}</p><p class="faint tidy-dismiss-note">“It’s fine” only hides this check here; no data is changed.</p><div class="tidy-entries">${ch.entries.map(entryLine).join('')}</div>
      ${ch.kind === 'receipt' ? `<button type="button" class="btn sm" data-tidy-receipt="${esc(ch.entries[0].id)}" data-ledger-id="${esc(ch.entries[0].ledger_id)}">Add bill</button>` : ''}</div>`).join('')}
    ${d.counts.receipts > 30 ? `<p class="faint">Showing the 30 largest entries without a bill (${d.counts.receipts} in all).</p>` : ''}</section>`
    : `<section class="tidy-sec"><h3>Things to check</h3><p class="muted">Nothing to check. Your entries look consistent.</p></section>`;
  return lists + heads + checks;
}

async function load(body) {
  body.innerHTML = '<p class="muted">Checking your entries…</p>';
  let d;
  let monthly = [];
  try { [d, monthly] = await Promise.all([K.api('tidy'), K.api('monthly-candidates').then(r => r.items).catch(() => [])]); } catch (e) { body.innerHTML = `<p class="ask-explain">${esc(e.message)}</p>`; return; }
  body.innerHTML = render(d) + (monthly.length ? `<section class="tidy-sec"><h3>Monthly payments <span class="chip">${monthly.length}</span></h3>
    <p class="muted">These look like payments you make every month. A reminder asks you each month to post it with one click; nothing is posted by itself.</p>
    ${monthly.map((m, i) => `<div class="tidy-check"><div class="tidy-check-head"><b>${esc(m.description)}</b><button type="button" class="btn sm" data-monthly="${i}">Remind me monthly</button></div>
      <p class="muted">${esc(m.ledger)} · ${K.money(m.amount)} · paid in ${esc(m.months.join(', '))} · around day ${m.day}</p></div>`).join('')}</section>` : '');
  body.querySelectorAll('[data-monthly]').forEach(b => b.onclick = async () => {
    b.disabled = true;
    try { await K.api('monthly-reminder', {method: 'POST', body: JSON.stringify({candidate: monthly[+b.dataset.monthly]})});
      K.toast({text: 'Monthly reminder added', sub: 'You will be asked each month. Nothing posts by itself.'}); load(body); }
    catch (e) { b.disabled = false; K.toast({text: e.message, err: true}); }
  });
  const count = () => { const n = body.querySelectorAll('[data-tidy-id]:checked').length; const c = body.querySelector('#tidyCount'); if (c) c.textContent = n ? `${n} ticked` : 'Nothing ticked'; const b = body.querySelector('#tidyApply'); if (b) b.disabled = !n; };
  const selectedChecks = () => [...body.querySelectorAll('[data-tidy-check]:checked')].map(x => x.dataset.tidyCheck);
  // 'No bill attached' checks that are ticked: their entries can be marked 'receipt not required' in one go.
  const selectedReceiptEntries = () => [...body.querySelectorAll('.tidy-check[data-kind="receipt"] [data-tidy-check]:checked')]
    .map(x => { const e = x.closest('.tidy-check').querySelector('.tidy-entry'); return e ? {id: e.dataset.hl, ledger: e.dataset.ledger} : null; }).filter(Boolean);
  const updChecks = () => {
    const boxes = [...body.querySelectorAll('[data-tidy-check]')], n = selectedChecks().length;
    const b = body.querySelector('#tidyDismissChecked'), all = body.querySelector('#tidyCheckAll');
    if (b){ b.disabled = !n; b.textContent = n ? `Dismiss selected (${n})` : 'Dismiss selected'; }
    const nb = body.querySelector('#tidyNoBillChecked'), bills = selectedReceiptEntries();
    if (nb){ nb.hidden = !bills.length; nb.textContent = `Receipt not required (${bills.length})`; }
    if (all){ all.disabled = !boxes.length; all.checked = !!boxes.length && boxes.every(x => x.checked); }
  };
  body.onchange = e => {                                  // assigned, so a reload never stacks handlers
    if (e.target.matches('[data-tidy-id]')) count();
    if (e.target.id === 'tidyCheckAll') body.querySelectorAll('[data-tidy-check]').forEach(x => { x.checked = e.target.checked; });
    if (e.target.matches('[data-tidy-check]') || e.target.id === 'tidyCheckAll') updChecks();
  };
  body.oninput = e => { if (e.target.matches('[data-tidy-head]')) { const box = body.querySelector(`[data-tidy-id="${CSS.escape(e.target.dataset.tidyHead)}"]`); if (box && e.target.value.trim()) box.checked = true; count(); } };
  count(); updChecks();
  const apply = body.querySelector('#tidyApply');
  if (apply) apply.onclick = async () => {
    const changes = [...body.querySelectorAll('[data-tidy-id]:checked')].map(b => ({id: b.dataset.tidyId, category: body.querySelector(`[data-tidy-head="${CSS.escape(b.dataset.tidyId)}"]`).value.trim()}));
    const empty = changes.filter(c => !c.category);
    if (empty.length) { K.toast({text: 'Choose a head for every ticked entry.', err: true}); return; }
    apply.disabled = true;
    try {
      const r = await K.api('tidy/heads', {method: 'POST', body: JSON.stringify({changes})});
      K.toast({text: `${r.updated} head${r.updated === 1 ? '' : 's'} updated`, sub: r.failed.length ? r.failed[0].error : 'Amounts, dates and vouchers are unchanged', err: !!r.failed.length,
        action: r.batch ? 'Undo' : null, duration: 9000,
        onAction: r.batch ? async () => { await K.api('batch/' + encodeURIComponent(r.batch) + '/undo', {method: 'POST'}); K.toast({text: 'Heads put back'}); load(body); } : null});
      K.loadLedgers && K.loadLedgers().catch(() => {});
      load(body);
    } catch (e) { apply.disabled = false; K.toast({text: e.message, err: true}); }
  };
  const dismissSel = body.querySelector('#tidyDismissChecked');
  if (dismissSel) dismissSel.onclick = async () => {
    const keys = selectedChecks(); if (!keys.length) return;
    dismissSel.disabled = true;
    try { const r = await K.api('tidy/dismiss', {method: 'POST', body: JSON.stringify({keys})});
      keys.forEach(k => body.querySelector(`.tidy-check[data-key="${CSS.escape(k)}"]`)?.remove());
      K.toast({text: `${r.count} check${r.count === 1 ? '' : 's'} hidden`, sub: 'No entry was changed'}); updChecks(); }
    catch (e) { K.toast({text: e.message, err: true}); updChecks(); }
  };
  const noBill = body.querySelector('#tidyNoBillChecked');
  if (noBill) noBill.onclick = async () => {
    const picked = selectedReceiptEntries(); if (!picked.length) return;
    noBill.disabled = true;
    const byLedger = {}; picked.forEach(p => (byLedger[p.ledger] = byLedger[p.ledger] || []).push(p.id));
    try {
      for (const [lid, ids] of Object.entries(byLedger)) await K.api('receipt-policy?' + new URLSearchParams({ledger: lid}), {method: 'PUT', body: JSON.stringify({ids, not_required: true})});
      K.toast({text: `${picked.length} entr${picked.length === 1 ? 'y' : 'ies'} marked “receipt not required”`, duration: 9000, action: 'Undo',
        onAction: async () => { for (const [lid, ids] of Object.entries(byLedger)) await K.api('receipt-policy?' + new URLSearchParams({ledger: lid}), {method: 'PUT', body: JSON.stringify({ids, not_required: false})}); load(body); }});
      load(body);
    } catch (e) { noBill.disabled = false; K.toast({text: e.message, err: true}); }
  };
  body.querySelectorAll('[data-tidy-dismiss]').forEach(b => b.onclick = async () => {
    b.disabled = true;
    try { await K.api('tidy/dismiss', {method: 'POST', body: JSON.stringify({key: b.dataset.tidyDismiss})}); b.closest('.tidy-check').remove(); updChecks(); }
    catch (e) { b.disabled = false; K.toast({text: e.message, err: true}); }
  });
  body.querySelectorAll('[data-tidy-receipt]').forEach(b => b.onclick = async () => {
    const lid = b.dataset.ledgerId, id = b.dataset.tidyReceipt;
    K.closeSheet(true);
    K.go('ledger', lid);
    for (let i = 0; i < 40 && !(K.S.items || []).some(x => x.id === id); i++) await new Promise(r => setTimeout(r, 100));
    const it = (K.S.items || []).find(x => x.id === id);
    if (it) K.openExpense({item: it, focusAtt: true});
  });
}

K.openTidy = function () {
  const s = K.openSheet(`<div class="sheet tidy-sheet" role="dialog" aria-modal="true" aria-labelledby="tidyT">
    <div class="sheet-head"><div><h2 id="tidyT">Tidy up</h2><div class="muted" style="font-size:13px;margin-top:3px">Suggestions only. Every change can be undone from History.</div></div>
      <button type="button" class="icon-btn" data-close aria-label="Close">${K.I.x}</button></div>
    <div class="sheet-body" id="tidyBody"></div></div>`);
  load(s.querySelector('#tidyBody'));
};

/* One quiet line where it helps (Overview, Needs Attention). Shown only when there is something to do. */
K.mountTidyLine = async function (hostId) {
  const host = document.getElementById(hostId);
  if (!host || K.info.remote || K.info.safe_mode) return;
  let d; try { d = await K.api('tidy'); } catch (e) { return; }
  const bits = [];
  if (d.counts.heads) bits.push(`${d.counts.heads} entr${d.counts.heads === 1 ? 'y has' : 'ies have'} no clear head`);
  const other = d.checks.filter(c => c.kind !== 'receipt').length;
  if (other) bits.push(`${other} thing${other === 1 ? '' : 's'} to check`);
  if (!bits.length && d.counts.receipts) bits.push(`${d.counts.receipts} large entr${d.counts.receipts === 1 ? 'y' : 'ies'} without a bill`);
  if (!bits.length || !document.getElementById(hostId)) { host.innerHTML = ''; return; }
  host.innerHTML = `<section class="card qp-tidy-line" role="status"><div><b>Tidy up:</b> ${esc(bits.join(' · '))}</div><button type="button" class="btn sm" data-tidy-open>Review</button></section>`;
  host.querySelector('[data-tidy-open]').onclick = () => K.openTidy();
};
})();
