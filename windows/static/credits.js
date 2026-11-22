/* Customer credit notes. A credit reduces a receivable against a reviewed
   income account with no cash movement, and is applied to explicit invoices. */
(function(){
const K = window.KB;
const {$, $$, esc, money, api, openSheet, toast, today} = K;
const statuses = {active:'Active', reversed:'Reversed', archived:'Archived', needs_review:'Needs review'};
const moneyText = value => value == null ? '—' : money(value);
const billKey = ledger => '?ledger=' + encodeURIComponent(ledger);
const POST = body => ({method:'POST', body:JSON.stringify(body)});

function sheet(title, register, body, footer) {
  return openSheet(''+
    '<div class="sheet wide qp-payables" role="dialog" aria-modal="true" aria-labelledby="creditsTitle">'+
    '<div class="sheet-head"><div><h2 id="creditsTitle">'+esc(title)+'</h2><p class="muted">'+esc(register)+'</p></div>'+
    '<button type="button" class="icon-btn" data-close aria-label="Close">'+K.I.x+'</button></div>'+
    '<div class="sheet-body" tabindex="0" role="region" aria-label="Credit note details">'+body+'</div>'+
    '<div class="sheet-foot">'+footer+'</div></div>');
}

function field(id, label, value='', options='') {
  return '<div class="field"><label for="'+id+'">'+label+'</label><input class="input" id="'+id+'" value="'+esc(value ?? '')+'" '+options+'></div>';
}

function pendingOperation() {
  let key, operation;
  return data => {
    const signature = JSON.stringify(data);
    if (signature !== key) {
      key = signature;
      operation = crypto.randomUUID().replaceAll('-','');
    }
    return {...data, op_id:operation};
  };
}

function onSubmit(context, submit, action) {
  const error = $('#creditsError', context);
  const request = pendingOperation();
  $('#creditsForm', context).onsubmit = async event => {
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
  return K.accountingState ? await K.accountingState() : {accounts:[],parties:[]};
}

async function newCredit(id, ledger) {
  const [b, receivable] = await Promise.all([books(), api('receivables'+billKey(id))]);
  const accounts = (b.accounts || []).filter(row => row.account_type === 'income' && !row.grouping && row.active);
  const open = (receivable.items || []).filter(row => row.outstanding > 0 && row.status !== 'archived');
  const rows = open.map(row =>
    '<li class="qp-credit-alloc"><div><strong>'+esc([row.party,row.reference].filter(Boolean).join(' · '))+'</strong>'+
    '<div class="faint">Outstanding '+esc(moneyText(row.outstanding))+' · '+esc(K.fdate(row.invoice_date))+'</div></div>'+
    '<input class="input" type="number" inputmode="numeric" min="1" step="1" data-credit-invoice="'+esc(row.id)+'" aria-label="Amount for '+esc(row.reference || row.id)+'"></li>').join('');
  const form = sheet('New credit note', ledger.name,
    '<form id="creditsForm">'+
    '<p>A credit reduces what the customer owes without any cash movement. Allocate it to one or more invoices.</p>'+
    field('creditsParty','Customer','','maxlength="150" required')+
    '<div class="field"><label for="creditsPartyMaster">Party master record (optional)</label>'+
    '<select class="input" id="creditsPartyMaster">'+K.accountingPartyOptions(b.parties,'','Choose from the party master')+'</select>'+
    '<div class="hint">Selecting a party reviews this name; same-name entries are never merged automatically.</div></div>'+
    '<div class="field"><label for="creditsAccount">Income posting account (optional)</label>'+
    '<select class="input" id="creditsAccount">'+K.accountingAccountOptions(accounts,'','Use the reviewed income account')+'</select>'+
    '<div class="hint">This is the income account reduced by the credit. A blank account is reported for review.</div></div>'+
    field('creditsReference','Credit reference','','maxlength="120"')+
    field('creditsDescription','Description','','maxlength="500" required')+
    '<div class="grid2">'+field('creditsAmount','Credit amount (Rs)','','type="number" inputmode="numeric" min="1" step="1" required')+
    field('creditsDate','Credit date',today(),'type="date" required')+'</div>'+
    '<h3>Apply to invoices</h3>'+(rows?'<ul class="qp-credit-allocs">'+rows+'</ul>':'<p>No invoices with an outstanding balance. Record an invoice first.</p>')+
    '<p class="hint" id="creditsAllocHint">Allocated 0 of 0.</p>'+
    '<p id="creditsError" class="err" role="alert" tabindex="-1"></p></form>',
    '<button type="button" class="btn" data-close>Cancel</button>'+
    '<button class="btn primary" id="creditsSubmit" form="creditsForm">Save credit note</button>');
  const value = key => $(key, form)?.value || '';
  $('#creditsPartyMaster', form)?.addEventListener('change', () => {
    const party = b.parties.find(row => row.id === value('#creditsPartyMaster'));
    if (party) $('#creditsParty', form).value = party.name;
  });
  const syncHint = () => {
    const allocated = $$('[data-credit-invoice]', form).reduce((sum,input) => sum + (Number(input.value) || 0), 0);
    $('#creditsAllocHint', form).textContent = 'Allocated '+money(allocated)+' of '+money(Number(value('#creditsAmount')) || 0)+'.';
  };
  form.addEventListener('input', syncHint);
  onSubmit(form, $('#creditsSubmit', form), async request => {
    const allocations = $$('[data-credit-invoice]', form)
      .map(input => ({invoice_id:input.dataset.creditInvoice, amount:Number(input.value) || 0}))
      .filter(row => row.amount > 0);
    const draft = {
      party:value('#creditsParty'), reference:value('#creditsReference'), description:value('#creditsDescription'),
      credit_date:value('#creditsDate'), amount:Number(value('#creditsAmount')),
      party_id:value('#creditsPartyMaster') || null, income_account_id:value('#creditsAccount') || null,
      allocations,
    };
    const result = await api('credits'+billKey(id), POST(request(draft)));
    if (form.isConnected && !form.classList.contains('closing')) K.openCredits(id, result.credit_id);
  });
  $('#creditsParty', form).focus();
}

K.openCredits = async function(id, selected) {
  try {
    const {items} = await api('credits'+billKey(id));
    if (K.route().id !== id) return;
    const ledger = (await api('ledger/'+encodeURIComponent(id))).ledger;
    const current = items.find(credit => credit.id === selected);
    if (!current) {
      const buttons = items.map(credit => '<li><button type="button" class="link" data-credit="'+esc(credit.id)+'">'+
        esc([credit.party,credit.reference,credit.description].filter(Boolean).join(' · '))+'</button> · '+
        esc(statuses[credit.status])+' · '+esc(moneyText(credit.amount))+
        (credit.needs_review?' · Needs review':'')+'</li>');
      const list = sheet('Credit notes', ledger.name, '<p class="muted">Credits are separate documents. No cash is recorded by a credit note.</p>'+
        (buttons.length?'<ul class="qp-payable-entries">'+buttons.join('')+'</ul>':'<p>No credit notes recorded for this register.</p>'),
        '<button type="button" class="btn" data-close>Close</button><button type="button" class="btn primary" id="creditsNew">New credit note</button>');
      $('#creditsNew', list).onclick = () => newCredit(id,ledger).catch(error => toast({text:error.message,err:true}));
      for (const row of $$('[data-credit]', list)) row.onclick = () => K.openCredits(id, row.dataset.credit);
      $('#creditsNew', list).focus();
      return;
    }

    const request = pendingOperation();
    const allocations = current.allocations.map(row =>
      '<li>'+esc(row.invoice_reference || row.invoice_id)+' · '+esc(row.invoice_party)+
      ' · '+esc(money(row.amount))+(row.reversed_at?' · Released':'')+'</li>').join('');
    const review = !!current.needs_review;
    const flags = current.status === 'active'
      ? '<button type="button" class="btn" id="creditsReverse">Reverse credit</button>'
      : current.status === 'reversed'
        ? '<button type="button" class="btn" id="creditsArchive">Archive credit</button>' : '';
    const detail = sheet('Customer credit note', ledger.name,
      '<h3>'+esc(current.party)+'</h3><p>'+esc(current.description)+'</p>'+
      '<dl class="qp-payable-meta"><div><dt>Status</dt><dd>'+esc(statuses[current.status])+'</dd></div>'+
      '<div><dt>Reference</dt><dd>'+esc(current.reference || '—')+'</dd></div>'+
      '<div><dt>Credit date</dt><dd>'+esc(K.fdate(current.credit_date))+'</dd></div></dl>'+
      '<dl class="qp-payable-summary"><div><dt>Credit amount</dt><dd>'+esc(moneyText(current.amount))+'</dd></div>'+
      '<div><dt>Applied to invoices</dt><dd>'+esc(moneyText(current.applied))+'</dd></div></dl>'+
      (review?'<p role="status">This credit’s income classification is marked for review in the accounting workspace.</p>':'')+
      '<h3>Invoice allocations</h3>'+(allocations?'<ul class="qp-payable-entries">'+allocations+'</ul>':'<p>No allocations recorded.</p>')+
      '<p id="creditsError" class="err" role="alert" tabindex="-1"></p>',
      '<button type="button" class="btn" id="creditsBack">Back to credit notes</button>'+flags);
    $('#creditsBack', detail).onclick = () => K.openCredits(id);
    const fail = error => { $('#creditsError', detail).textContent = error.message; $('#creditsError', detail).focus(); };
    $('#creditsReverse', detail)?.addEventListener('click', async event => {
      if (!window.confirm('Reverse this credit note? Its original posting stays in history.')) return;
      event.currentTarget.disabled = true;
      try {
        await api('credits/reverse'+billKey(id), POST(request({credit_id:current.id})));
        if (detail.isConnected && !detail.classList.contains('closing')) K.openCredits(id,current.id);
      } catch (error) { fail(error); $('#creditsReverse', detail).disabled = false; }
    });
    $('#creditsArchive', detail)?.addEventListener('click', async event => {
      if (!window.confirm('Archive this credit note? Its history will be kept.')) return;
      event.currentTarget.disabled = true;
      try {
        await api('credits/archive'+billKey(id), POST(request({credit_id:current.id,confirmed:true})));
        if (detail.isConnected && !detail.classList.contains('closing')) K.openCredits(id,current.id);
      } catch (error) { fail(error); $('#creditsArchive', detail).disabled = false; }
    });
    $('#creditsBack', detail).focus();
  } catch (error) {
    toast({text:error.message,err:true});
  }
};
})();
