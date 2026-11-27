/* Reviewed cash/bank accounts and transfers. A transfer moves money between
   two reviewed accounts through one balanced journal and never changes a
   register expense. Corrections post compensating reversals. */
(function(){
const K = window.KB;
const {$, $$, esc, money, api, openSheet, toast, today} = K;
const statuses = {active:'Active', reversed:'Reversed', archived:'Archived'};
const moneyText = value => value == null ? '—' : money(value);
const key = ledger => '?ledger=' + encodeURIComponent(ledger);
const POST = body => ({method:'POST', body:JSON.stringify(body)});

function sheet(title, register, body, footer) {
  return openSheet(''+
    '<div class="sheet wide qp-payables" role="dialog" aria-modal="true" aria-labelledby="cashbankTitle">'+
    '<div class="sheet-head"><div><h2 id="cashbankTitle">'+esc(title)+'</h2><p class="muted">'+esc(register)+'</p></div>'+
    '<button type="button" class="icon-btn" data-close aria-label="Close">'+K.I.x+'</button></div>'+
    '<div class="sheet-body" tabindex="0" role="region" aria-label="Cash and bank details">'+body+'</div>'+
    '<div class="sheet-foot">'+footer+'</div></div>');
}

function field(id, label, value='', options='') {
  return '<div class="field"><label for="'+id+'">'+label+'</label><input class="input" id="'+id+'" value="'+esc(value ?? '')+'" '+options+'></div>';
}

function pendingOperation() {
  let last, operation;
  return data => {
    const signature = JSON.stringify(data);
    if (signature !== last) { last = signature; operation = crypto.randomUUID().replaceAll('-',''); }
    return {...data, op_id:operation};
  };
}

function onSubmit(form, submit, action) {
  const error = $('#cashbankError', form);
  const request = pendingOperation();
  form.onsubmit = async event => {
    event.preventDefault();
    if (submit.disabled) return;
    submit.disabled = true;
    error.textContent = '';
    try { await action(request); }
    catch (err) { error.textContent = err.message; error.focus(); }
    finally { submit.disabled = false; }
  };
}

async function books() {
  return K.accountingState ? await K.accountingState() : {accounts:[]};
}

function errorBox() {
  return '<p id="cashbankError" class="err" role="alert" tabindex="-1"></p>';
}

async function newAccount(id, ledger) {
  const b = await books();
  const assets = (b.accounts || []).filter(row => row.account_type === 'asset'
    && !row.grouping && row.active && row.system_key !== 'unresolved_source'
    && row.system_key !== 'unresolved_classification' && row.system_key !== 'opening_balance_offset');
  const form = sheet('New cash/bank account', ledger.name,
    '<form id="cashbankForm">'
    +'<p>Add an account that holds money for this register and choose the reviewed asset account it posts to.</p>'
    +field('cbReference','Account reference','','maxlength="60" required')
    +field('cbName','Account name','','maxlength="120" required')
    +'<div class="field"><label for="cbType">Account type</label>'
    +'<select class="input" id="cbType"><option value="cash">Cash</option><option value="bank">Bank</option></select></div>'
    +'<div class="field"><label for="cbGl">Posting account in the Chart of Accounts</label>'
    +'<select class="input" id="cbGl">'+K.accountingAccountOptions(assets,'','Choose a reviewed asset account')+'</select>'
    +'<div class="hint">This account is reviewed when you select its posting account. Names are never merged automatically.</div></div>'
    +errorBox()+'</form>',
    '<button type="button" class="btn" data-close>Cancel</button>'
    +'<button class="btn primary" id="cashbankSubmit" form="cashbankForm">Save account</button>');
  const value = selector => $(selector, form)?.value || '';
  onSubmit(form, $('#cashbankSubmit', form), async request => {
    const draft = {reference:value('#cbReference'), name:value('#cbName'),
      account_type:value('#cbType'), account_id:value('#cbGl')};
    await api('cashbank/accounts'+key(id), POST(request(draft)));
    if (form.isConnected && !form.classList.contains('closing')) K.openCashBank(id);
  });
  $('#cbReference', form).focus();
}

async function newTransfer(id, ledger, accounts) {
  const usable = accounts.filter(row => !row.needs_review && !row.archived_at);
  if (usable.length < 2) {
    toast({text:'Review at least two cash/bank accounts before making a transfer.',err:true});
    return;
  }
  const options = accounts => accounts.map(row =>
    '<option value="'+esc(row.id)+'">'+esc(row.name)+' ('+esc(row.reference)+')</option>').join('');
  const form = sheet('New cash/bank transfer', ledger.name,
    '<form id="cashbankForm">'
    +'<p>A transfer moves money between two reviewed accounts. It never changes a register expense.</p>'
    +'<div class="grid2">'
    +'<div class="field"><label for="cbFrom">From account</label><select class="input" id="cbFrom">'+options(usable)+'</select></div>'
    +'<div class="field"><label for="cbTo">To account</label><select class="input" id="cbTo">'+options(usable).replace('value="'+esc(usable[1].id)+'"','value="'+esc(usable[1].id)+'" selected')+'</select></div></div>'
    +'<div class="grid2">'+field('cbAmount','Amount (Rs)','','type="number" inputmode="numeric" min="1" step="1" required')
    +field('cbDate','Transfer date',today(),'type="date" required')+'</div>'
    +field('cbReference','Reference','','maxlength="120"')
    +field('cbDescription','Description','','maxlength="500" required')
    +errorBox()+'</form>',
    '<button type="button" class="btn" data-close>Cancel</button>'
    +'<button class="btn primary" id="cashbankSubmit" form="cashbankForm">Save transfer</button>');
  const value = selector => $(selector, form)?.value || '';
  onSubmit(form, $('#cashbankSubmit', form), async request => {
    const draft = {from_account_id:value('#cbFrom'), to_account_id:value('#cbTo'),
      amount:Number(value('#cbAmount')), transfer_date:value('#cbDate'),
      reference:value('#cbReference'), description:value('#cbDescription')};
    const result = await api('cashbank/transfers'+key(id), POST(request(draft)));
    if (form.isConnected && !form.classList.contains('closing')) K.openCashBank(id, result.transfer_id);
  });
  $('#cbAmount', form).focus();
}

K.openCashBank = async function(id, selected) {
  try {
    const [a, t] = await Promise.all([api('cashbank/accounts'+key(id)), api('cashbank/transfers'+key(id))]);
    if (K.route().id !== id) return;
    const ledger = (await api('ledger/'+encodeURIComponent(id))).ledger;
    const accounts = a.items || [], transfers = t.items || [];

    const accountRows = accounts.map(row =>
      '<li class="qp-cb-account"><div><strong>'+esc(row.name)+'</strong> <span class="faint">'+esc(row.reference)+' · '+esc(row.account_type)+'</span>'
      +'<div class="faint">'+esc(row.gl_name || 'No posting account')+(row.needs_review?' · Needs review':'')+'</div></div>'
      +'<span title="Full balance of this account across all registers: opening balance, entries paid from it, receipts and transfers">'+esc(moneyText(row.balance))+'</span></li>').join('');
    const transferRows = transfers.map(row =>
      '<li><button type="button" class="link" data-transfer="'+esc(row.id)+'">'
      +esc(row.from_name)+' → '+esc(row.to_name)+'</button> · '+esc(statuses[row.status]||row.status)
      +' · '+esc(moneyText(row.amount))+(row.needs_review?' · Needs review':'')+'</li>').join('');

    if (!selected) {
      const body = '<p class="muted">Transfers are separate documents. They move money between reviewed accounts without touching register expenses.</p>'
        +'<h3>Accounts</h3>'+(accountRows?'<ul class="qp-payable-entries">'+accountRows+'</ul>':'<p>No cash/bank accounts yet. Add one to begin.</p>')
        +'<h3>Transfers</h3>'+(transferRows?'<ul class="qp-payable-entries">'+transferRows+'</ul>':'<p>No transfers recorded for this register.</p>');
      const list = sheet('Cash & Bank', ledger.name, body,
        '<button type="button" class="btn" data-close>Close</button>'
        +'<button type="button" class="btn" id="cbNewAccount">New account</button>'
        +'<button type="button" class="btn primary" id="cbNewTransfer">New transfer</button>');
      $('#cbNewAccount', list).onclick = () => newAccount(id,ledger).catch(error => toast({text:error.message,err:true}));
      $('#cbNewTransfer', list).onclick = () => newTransfer(id,ledger,accounts).catch(error => toast({text:error.message,err:true}));
      for (const row of $$('[data-transfer]', list)) row.onclick = () => K.openCashBank(id, row.dataset.transfer);
      $('#cbNewAccount', list).focus();
      return;
    }

    const current = transfers.find(row => row.id === selected);
    if (!current) { K.openCashBank(id); return; }
    const request = pendingOperation();
    const flags = current.status === 'active'
      ? '<button type="button" class="btn" id="cbReverse">Reverse transfer</button>'
      : current.status === 'reversed'
        ? '<button type="button" class="btn" id="cbArchive">Archive transfer</button>' : '';
    const detail = sheet('Cash/bank transfer', ledger.name,
      '<h3>'+esc(current.from_name)+' → '+esc(current.to_name)+'</h3><p>'+esc(current.description)+'</p>'
      +'<dl class="qp-payable-meta"><div><dt>Status</dt><dd>'+esc(statuses[current.status]||current.status)+'</dd></div>'
      +'<div><dt>Reference</dt><dd>'+esc(current.reference || '—')+'</dd></div>'
      +'<div><dt>Transfer date</dt><dd>'+esc(K.fdate(current.transfer_date))+'</dd></div></dl>'
      +'<dl class="qp-payable-summary"><div><dt>Amount moved</dt><dd>'+esc(moneyText(current.amount))+'</dd></div></dl>'
      +(current.needs_review?'<p role="status">This transfer is marked for review in the accounting workspace.</p>':'')
      +errorBox(),
      '<button type="button" class="btn" id="cbBack">Back to accounts &amp; transfers</button>'+flags);
    $('#cbBack', detail).onclick = () => K.openCashBank(id);
    const fail = error => { $('#cashbankError', detail).textContent = error.message; $('#cashbankError', detail).focus(); };
    $('#cbReverse', detail)?.addEventListener('click', async event => {
      if (!window.confirm('Reverse this transfer? Its original posting stays in history.')) return;
      event.currentTarget.disabled = true;
      try {
        await api('cashbank/transfers/reverse'+key(id), POST(request({transfer_id:current.id})));
        if (detail.isConnected && !detail.classList.contains('closing')) K.openCashBank(id,current.id);
      } catch (error) { fail(error); $('#cbReverse', detail).disabled = false; }
    });
    $('#cbArchive', detail)?.addEventListener('click', async event => {
      if (!window.confirm('Archive this transfer? Its history will be kept.')) return;
      event.currentTarget.disabled = true;
      try {
        await api('cashbank/transfers/archive'+key(id), POST(request({transfer_id:current.id,confirmed:true})));
        if (detail.isConnected && !detail.classList.contains('closing')) K.openCashBank(id,current.id);
      } catch (error) { fail(error); $('#cbArchive', detail).disabled = false; }
    });
    $('#cbBack', detail).focus();
  } catch (error) { toast({text:error.message,err:true}); }
};
})();
