/* Entries without a voucher number + Fix voucher sequence (2.9.x / 2.9.10, missing_vouchers.py):
   preview first, optional protection for older physical files, inline manual edit, then Confirm. */
(function(){
'use strict';
const K = window.KB;
if (!K) return;
const {$, $$, esc, money, api, toast, openSheet, closeSheet} = K;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const day = iso => { const [y, m, d] = String(iso).split('-').map(Number); return `${d} ${MONTHS[m - 1]} ${y}`; };

async function openMissingVouchers(lid, mode = 'by_date', tab = 'missing', opts = {}){
  if (tab === 'resequence') return openVoucherSequence(lid, {...opts, mode: opts.mode || mode});
  let p;
  try { p = await api(`missing-vouchers?ledger=${encodeURIComponent(lid)}&mode=${mode}`); }
  catch (e) { toast({text: e.message, err: true}); return; }
  const sh = openSheet(`<div class="sheet wide" role="dialog" aria-modal="true" aria-labelledby="mvTitle">
    <div class="sheet-head"><h2 id="mvTitle">Entries without a voucher number</h2><button class="icon-btn" data-close aria-label="Close">${K.I.x || '×'}</button></div>
    <div class="sheet-body">
      <div class="mv-tabs" role="tablist" aria-label="Voucher tools">
        <button type="button" class="btn sm primary" role="tab" aria-selected="true" data-mv-tab="missing">Missing vouchers</button>
        <button type="button" class="btn sm" role="tab" aria-selected="false" data-mv-tab="resequence">Fix voucher sequence</button>
      </div>
      ${p.items.length ? `<p class="faint"><b translate="no">${esc(p.ledger)}</b> · <span>${p.items.length} ${p.items.length === 1 ? 'entry' : 'entries'} would get ${p.vouchers} new number${p.vouchers === 1 ? '' : 's'}. Nothing is saved until you confirm.</span></p>
      <div class="seg" role="radiogroup" aria-label="How to number">
        <label><input type="radio" name="mvMode" value="by_date" ${p.mode === 'by_date' ? 'checked' : ''}> One number for each date</label>
        <label><input type="radio" name="mvMode" value="each" ${p.mode === 'each' ? 'checked' : ''}> One number for each entry</label>
      </div>
      <table class="mv-table"><thead><tr><th>Date</th><th>Entry</th><th class="num">Amount</th><th>New voucher</th></tr></thead><tbody>
        ${p.items.map(r => `<tr><td>${esc(day(r.date))}</td><td>${esc(r.description || '')}${r.category ? `<br><small class="faint">${esc(r.category)}</small>` : ''}</td><td class="num money">${money(r.amount)}</td><td><b>${esc(r.voucher)}</b></td></tr>`).join('')}
      </tbody></table>` : '<div class="empty"><b>Every entry has a voucher number</b></div>'}
    </div>
    <div class="sheet-foot"><button class="btn" data-close>Cancel</button>${p.items.length ? '<button class="btn primary" id="mvOk">Give these numbers</button>' : ''}</div>
  </div>`);
  $('[data-mv-tab="resequence"]', sh)?.addEventListener('click', () => { closeSheet(); openVoucherSequence(lid, {mode}); });
  $$('input[name="mvMode"]', sh).forEach(r => r.onchange = () => { closeSheet(); openMissingVouchers(lid, r.value, 'missing'); });
  const ok = $('#mvOk', sh);
  if (ok) ok.onclick = async () => {
    ok.disabled = true;
    try {
      const out = await api(`missing-vouchers/assign?ledger=${encodeURIComponent(lid)}`, {method: 'POST',
        body: JSON.stringify({mode: p.mode, plan: p.items.map(r => [r.id, r.voucher])})});
      closeSheet(); toast({text: `${out.saved} ${out.saved === 1 ? 'entry' : 'entries'} numbered (${out.vouchers} voucher${out.vouchers === 1 ? '' : 's'})`});
      K.invalidate(lid); await (K.refreshView ? K.refreshView({}) : K.render());
    } catch (e) { ok.disabled = false; toast({text: e.message, err: true}); }
  };
}

async function openVoucherSequence(lid, opts = {}){
  const cfg = {mode: opts.mode || 'by_date', keep_before: opts.keep_before || '', prefix: opts.prefix || 'V', start: opts.start || 1};
  const qs = new URLSearchParams({ledger: lid, mode: cfg.mode, keep_before: cfg.keep_before, prefix: cfg.prefix, start: String(cfg.start)});
  let p;
  try { p = await api('vouchers/resequence?' + qs.toString()); }
  catch (e) { toast({text: e.message, err: true}); return; }
  const sh = openSheet(`<div class="sheet xwide" role="dialog" aria-modal="true" aria-labelledby="mvSeqTitle">
    <div class="sheet-head"><h2 id="mvSeqTitle">Fix voucher sequence</h2><button class="icon-btn" data-close aria-label="Close">${K.I.x || '×'}</button></div>
    <div class="sheet-body">
      <div class="mv-tabs" role="tablist" aria-label="Voucher tools">
        <button type="button" class="btn sm" role="tab" aria-selected="false" data-mv-tab="missing">Missing vouchers</button>
        <button type="button" class="btn sm primary" role="tab" aria-selected="true" data-mv-tab="resequence">Fix voucher sequence</button>
      </div>
      <p class="faint"><b translate="no">${esc(p.ledger)}</b> · ${p.locked_count ? `<span>${p.locked_count} older ${p.locked_count === 1 ? 'entry' : 'entries'} protected.</span> ` : ''}<span>${p.changed_count} of ${p.total_count} ${p.total_count === 1 ? 'entry' : 'entries'} would change (${p.vouchers} voucher${p.vouchers === 1 ? '' : 's'}). Edit any box before applying. Undo stays in Change History.</span></p>
      <div class="mv-controls">
        <label class="field"><span>How to number</span><select class="input sm" id="mvSeqMode">
          <option value="by_date" ${p.mode === 'by_date' ? 'selected' : ''}>One number for each date</option>
          <option value="each" ${p.mode === 'each' ? 'selected' : ''}>One number for each entry</option>
        </select></label>
        <label class="field"><span>Protect physical files before date</span><input class="input sm" type="date" id="mvKeepBefore" value="${esc(p.keep_before || '')}"></label>
        <label class="field"><span>Prefix</span><input class="input sm" type="text" id="mvPrefix" maxlength="10" style="width:74px" value="${esc(p.prefix || 'V')}"></label>
        <label class="field"><span>Start #</span><input class="input sm" type="number" id="mvStart" min="1" max="999999" style="width:88px" value="${esc(String(p.start || 1))}"></label>
        <button type="button" class="btn sm" id="mvRefresh">Refresh preview</button>
      </div>
      ${p.items.length ? `<div class="tbl-wrap"><table class="mv-table"><thead><tr><th>Date</th><th>Entry</th><th class="num">Amount</th><th>Current</th><th>New voucher</th></tr></thead><tbody>
        ${p.items.map(r => `<tr class="${r.changed ? 'mv-changed' : ''}"><td>${esc(day(r.date))}</td><td>${esc(r.description || '')}${r.category ? `<br><small class="faint">${esc(r.category)}</small>` : ''}</td><td class="num money">${money(r.amount)}</td><td class="faint">${esc(r.old_voucher || '—')}</td><td><input class="input sm mv-edit" type="text" maxlength="40" data-mv-id="${esc(r.id)}" value="${esc(r.voucher)}" aria-label="New voucher for ${esc(r.description || r.date)}"></td></tr>`).join('')}
      </tbody></table></div>` : '<div class="empty"><b>No entries match this range</b></div>'}
    </div>
    <div class="sheet-foot"><button class="btn" data-close>Cancel</button>${p.items.length ? '<button class="btn primary" id="mvSeqOk">Apply voucher numbers</button>' : ''}</div>
  </div>`);
  $('[data-mv-tab="missing"]', sh)?.addEventListener('click', () => { closeSheet(); openMissingVouchers(lid, p.mode, 'missing'); });
  $('#mvRefresh', sh)?.addEventListener('click', () => {
    const next = {
      mode: $('#mvSeqMode', sh).value,
      keep_before: $('#mvKeepBefore', sh).value,
      prefix: $('#mvPrefix', sh).value.trim() || 'V',
      start: Number($('#mvStart', sh).value || 1),
    };
    closeSheet();
    openVoucherSequence(lid, next);
  });
  $('#mvSeqMode', sh)?.addEventListener('change', () => $('#mvRefresh', sh)?.click());
  const ok = $('#mvSeqOk', sh);
  if (ok) ok.onclick = async () => {
    const plan = $$('[data-mv-id]', sh).map(inp => [inp.dataset.mvId, inp.value.trim()]);
    ok.disabled = true;
    try {
      const out = await api(`vouchers/resequence?ledger=${encodeURIComponent(lid)}`, {method: 'POST', body: JSON.stringify({plan})});
      closeSheet();
      toast({text: `${out.saved} ${out.saved === 1 ? 'entry' : 'entries'} updated (${out.vouchers} voucher${out.vouchers === 1 ? '' : 's'})`});
      K.invalidate(lid); await (K.refreshView ? K.refreshView({}) : K.render());
    } catch (e) { ok.disabled = false; toast({text: e.message, err: true}); }
  };
}
K.openMissingVouchers = openMissingVouchers;
K.openVoucherSequence = openVoucherSequence;
})();
