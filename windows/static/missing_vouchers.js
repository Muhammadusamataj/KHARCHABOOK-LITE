/* Entries without a voucher number (2.9.x, missing_vouchers.py): the list with the numbers they would get,
   then Confirm. Nothing is saved until Confirm, and the numbers saved are the ones shown. */
(function(){
'use strict';
const K = window.KB;
if (!K) return;
const {$, $$, esc, money, api, toast, openSheet, closeSheet} = K;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const day = iso => { const [y, m, d] = String(iso).split('-').map(Number); return `${d} ${MONTHS[m - 1]} ${y}`; };

async function openMissingVouchers(lid, mode = 'by_date'){
  let p;
  try { p = await api(`missing-vouchers?ledger=${encodeURIComponent(lid)}&mode=${mode}`); }
  catch (e) { toast({text: e.message, err: true}); return; }
  const sh = openSheet(`<div class="sheet wide" role="dialog" aria-modal="true" aria-labelledby="mvTitle">
    <div class="sheet-head"><h2 id="mvTitle">Entries without a voucher number</h2><button class="icon-btn" data-close aria-label="Close">${K.I.x || '×'}</button></div>
    <div class="sheet-body">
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
  $$('input[name="mvMode"]', sh).forEach(r => r.onchange = () => { closeSheet(); openMissingVouchers(lid, r.value); });
  const ok = $('#mvOk', sh);
  if (ok) ok.onclick = async () => {
    ok.disabled = true;
    try {
      const out = await api(`missing-vouchers/assign?ledger=${encodeURIComponent(lid)}`, {method: 'POST',
        body: JSON.stringify({mode: p.mode, plan: p.items.map(r => [r.id, r.voucher])})});
      closeSheet(); toast({text: `${out.saved} ${out.saved === 1 ? 'entry' : 'entries'} numbered (${out.vouchers} voucher${out.vouchers === 1 ? '' : 's'})`});
      K.invalidate(lid); K.refreshView({});
    } catch (e) { ok.disabled = false; toast({text: e.message, err: true}); }
  };
}
K.openMissingVouchers = openMissingVouchers;
})();
