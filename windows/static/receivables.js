/* Customer invoices and receipts. Income is recognised only from an explicit
   invoice; cash only from an explicit receipt — never from expense totals. */
(function(){
const K = window.KB;
const {$, $$, esc, money, api, openSheet, toast, today} = K;
const statuses = {unpaid:'Unpaid', partial:'Partially paid', paid:'Paid', needs_review:'Needs review', archived:'Archived'};
const moneyText = value => value == null ? '—' : money(value);
const billKey = ledger => '?ledger=' + encodeURIComponent(ledger);
const activeLink = row => !row.unlinked_at;
const POST = body => ({method:'POST', body:JSON.stringify(body)});

function sheet(title, register, body, footer) {
  return openSheet(''+
    '<div class="sheet wide qp-payables" role="dialog" aria-modal="true" aria-labelledby="receivablesTitle">'+
    '<div class="sheet-head"><div><h2 id="receivablesTitle">'+esc(title)+'</h2><p class="muted">'+esc(register)+'</p></div>'+
    '<button type="button" class="icon-btn" data-close aria-label="Close">'+K.I.x+'</button></div>'+
    '<div class="sheet-body" tabindex="0" role="region" aria-label="Receivable details">'+body+'</div>'+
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

function onSubmit(context, form, submit, action) {
  const error = $('#receivablesError', context);
  const request = pendingOperation();
  form.onsubmit = async event => {
    event.preventDefault();
    if (submit.disabled) return;
    submit.disabled = true;
    error.textContent = '';
    try {
      await action(request);
    } catch (err) {
      error.textContent = err.message;
      error.focus();
    } finally {
      submit.disabled = false;
    }
  };
}

async function books() {
  return K.accountingState ? await K.accountingState() : {accounts:[],parties:[]};
}

async function editInvoice(id, ledger, current) {
  const b = await books();
  const accounts = (b.accounts || []).filter(row => row.account_type === 'income' && !row.grouping && row.active);
  const form = sheet(current ? 'Edit customer invoice' : 'New customer invoice', ledger.name,
    '<form id="receivablesForm">'+
    '<p>Record the amount a customer owes. Add or link a receipt separately.</p>'+
    field('receivablesParty','Customer',current?.party,'maxlength="150" required')+
    (!current ? '<div class="field"><label for="receivablesPartyMaster">Party master record (optional)</label>'+
    '<select class="input" id="receivablesPartyMaster">'+K.accountingPartyOptions(b.parties,'','Choose from the party master')+'</select>'+
    '<div class="hint">Selecting a party reviews this customer name; same-name entries are never merged automatically.</div></div>'+
    '<div class="field"><label for="receivablesAccount">Income posting account (optional)</label>'+
    '<select class="input" id="receivablesAccount">'+K.accountingAccountOptions(accounts,'','Use the reviewed income account')+'</select>'+
    '<div class="hint">Revenue is posted only from this invoice. A blank account is reported for review, never assumed.</div></div>' : '')+
    field('receivablesReference','Invoice reference',current?.reference,'maxlength="120"')+
    field('receivablesDescription','Description',current?.description,'maxlength="500" required')+
    '<div class="grid2">'+field('receivablesInvoice','Invoice date',current?.invoice_date || today(),'type="date" required')+
    field('receivablesDue','Due date',current?.due_date,'type="date"')+'</div>'+
    field('receivablesAmount','Invoice amount (Rs)',current?.amount,'type="number" inputmode="numeric" min="1" step="1" required')+
    '<p id="receivablesError" class="err" role="alert" tabindex="-1"></p></form>',
    '<button type="button" class="btn" id="receivablesBack">Cancel</button>'+
    '<button class="btn primary" id="receivablesSubmit" form="receivablesForm">Save invoice</button>');
  const value = key => $(key, form)?.value || '';
  $('#receivablesPartyMaster', form)?.addEventListener('change', () => {
    const party = b.parties.find(row => row.id === value('#receivablesPartyMaster'));
    if (party) $('#receivablesParty', form).value = party.name;
  });
  $('#receivablesBack', form).onclick = () => K.openReceivables(id,current?.id);
  onSubmit(form, $('#receivablesForm', form), $('#receivablesSubmit', form), async request => {
    const draft = {
      party:value('#receivablesParty'), reference:value('#receivablesReference'), description:value('#receivablesDescription'),
      invoice_date:value('#receivablesInvoice'), due_date:value('#receivablesDue'), amount:Number(value('#receivablesAmount')),
      ...(!current ? {party_id:value('#receivablesPartyMaster') || null, income_account_id:value('#receivablesAccount') || null} : {}),
    };
    if (current) Object.assign(draft,{invoice_id:current.id,revision:current.revision});
    const result = await api('receivables'+(current ? '/edit' : '')+billKey(id),POST(request(draft)));
    if (form.isConnected && !form.classList.contains('closing')) K.openReceivables(id,result.invoice_id);
  });
  $('#receivablesParty', form).focus();
}

async function receipt(id, ledger, current, original = null) {
  const b = await books();
  const accounts = (b.accounts || []).filter(row => !row.grouping && row.active && row.account_type === 'asset');
  const title = original ? 'Record refund' : 'Record receipt';
  const form = sheet(title, ledger.name,
    '<form id="receivablesForm">'+
    '<p>'+esc(current.party+' · '+current.reference)+'<br>Outstanding '+esc(moneyText(current.outstanding))+'</p>'+
    field('receivablesReceipt','Amount (Rs)',original?Math.abs(original.amount):current.outstanding,'type="number" inputmode="numeric" min="1" step="1" required')+
    field('receivablesReceiptDate','Receipt date',today(),'type="date" required')+
    field('receivablesReceiptRef','Receipt reference','','maxlength="120"')+
    '<div class="field"><label for="receivablesDeposit">Deposit account (optional)</label>'+
    '<select class="input" id="receivablesDeposit">'+K.accountingAccountOptions(accounts,'','Leave unresolved for review')+'</select>'+
    '<div class="hint">A blank deposit account is reported for review, never assumed to be Cash.</div></div>'+
    '<p id="receivablesError" class="err" role="alert" tabindex="-1"></p></form>',
    '<button type="button" class="btn" id="receivablesBack">Cancel</button>'+
    '<button class="btn primary" id="receivablesSubmit" form="receivablesForm">Save receipt</button>');
  $('#receivablesBack',form).onclick = () => K.openReceivables(id,current.id);
  onSubmit(form,$('#receivablesForm',form),$('#receivablesSubmit',form),async request => {
    const draft = {
      invoice_id:current.id,
      amount:Number($('#receivablesReceipt',form).value),
      receipt_date:$('#receivablesReceiptDate',form).value,
      reference:$('#receivablesReceiptRef',form).value,
      payment_account_id:$('#receivablesDeposit',form).value || null,
    };
    if (original) draft.reverses = original.id;
    await api('receivables/settle'+billKey(id),POST(request(draft)));
    if (form.isConnected && !form.classList.contains('closing')) await K.openReceivables(id,current.id);
  });
  $('#receivablesReceipt', form).focus();
}

function correction(id, ledger, current, link) {
  const form = sheet('Correct receipt link', ledger.name,
    '<form id="receivablesForm">'+
    '<p>The receipt stays in the history. This action removes only its link to this invoice. Its journal is reversed.</p>'+
    field('receivablesReason','Reason','','maxlength="500" required')+
    '<p id="receivablesError" class="err" role="alert" tabindex="-1"></p></form>',
    '<button type="button" class="btn" id="receivablesBack">Cancel</button>'+
    '<button class="btn primary" id="receivablesSubmit" form="receivablesForm">Remove link</button>');
  $('#receivablesBack', form).onclick = () => K.openReceivables(id, current.id);
  onSubmit(form, $('#receivablesForm', form), $('#receivablesSubmit', form), async request => {
    await api('receivables/unlink'+billKey(id),POST(request({
      invoice_id:current.id, receipt_id:link.id, reason:$('#receivablesReason', form).value
    })));
    if (form.isConnected && !form.classList.contains('closing')) K.openReceivables(id, current.id);
  });
  $('#receivablesReason', form).focus();
}

const estStatuses = {draft:'Draft', converted:'Converted to invoice', archived:'Archived'};

async function editEstimate(id, ledger, current) {
  const b = await books();
  const accounts = (b.accounts || []).filter(row => row.account_type === 'income' && !row.grouping && row.active);
  const form = sheet(current ? 'Edit estimate' : 'New estimate', ledger.name,
    '<form id="receivablesForm">'+
    '<p>An estimate is a quote for a customer. Nothing is posted to accounts or revenue until you convert it to an invoice.</p>'+
    field('receivablesParty','Customer',current?.party,'maxlength="150" required')+
    (!current ? '<div class="field"><label for="receivablesPartyMaster">Party master record (optional)</label>'+
    '<select class="input" id="receivablesPartyMaster">'+K.accountingPartyOptions(b.parties,'','Choose from the party master')+'</select></div>'+
    '<div class="field"><label for="receivablesAccount">Income posting account (optional)</label>'+
    '<select class="input" id="receivablesAccount">'+K.accountingAccountOptions(accounts,'','Use the reviewed income account')+'</select>'+
    '<div class="hint">Used when you convert this estimate to an invoice. A blank account is reported for review, never assumed.</div></div>' : '')+
    field('receivablesReference','Estimate reference',current?.reference,'maxlength="120"')+
    field('receivablesDescription','Description',current?.description,'maxlength="500" required')+
    '<div class="grid2">'+field('receivablesInvoice','Estimate date',current?.estimate_date || today(),'type="date" required')+
    field('receivablesDue','Valid until (optional)',current?.valid_until,'type="date"')+'</div>'+
    field('receivablesAmount','Estimate amount (Rs)',current?.amount,'type="number" inputmode="numeric" min="1" step="1" required')+
    '<p id="receivablesError" class="err" role="alert" tabindex="-1"></p></form>',
    '<button type="button" class="btn" id="receivablesBack">Cancel</button>'+
    '<button class="btn primary" id="receivablesSubmit" form="receivablesForm">Save estimate</button>');
  const value = key => $(key, form)?.value || '';
  $('#receivablesPartyMaster', form)?.addEventListener('change', () => {
    const party = b.parties.find(row => row.id === value('#receivablesPartyMaster'));
    if (party) $('#receivablesParty', form).value = party.name;
  });
  $('#receivablesBack', form).onclick = () => K.openReceivables(id);
  onSubmit(form, $('#receivablesForm', form), $('#receivablesSubmit', form), async request => {
    const draft = {
      party:value('#receivablesParty'), reference:value('#receivablesReference'), description:value('#receivablesDescription'),
      estimate_date:value('#receivablesInvoice'), valid_until:value('#receivablesDue') || null, amount:Number(value('#receivablesAmount')),
      ...(!current ? {party_id:value('#receivablesPartyMaster') || null, income_account_id:value('#receivablesAccount') || null} : {}),
    };
    if (current) Object.assign(draft,{estimate_id:current.id, revision:current.revision});
    await api('receivables/estimates'+(current ? '/edit' : '')+billKey(id),POST(request(draft)));
    if (form.isConnected && !form.classList.contains('closing')) K.openReceivables(id);
  });
  $('#receivablesParty', form).focus();
}

async function viewEstimate(id, ledger, est) {
  const converted = !!est.converted_invoice_id;
  const archived = est.status === 'archived';
  const flags = converted ? '<button type="button" class="btn primary" id="receivablesOpenInvoice">Open invoice</button>'
    : (archived ? '' : '<button type="button" class="btn" id="receivablesArchive">Archive estimate</button>'+
      '<button type="button" class="btn" id="receivablesEdit">Edit estimate</button>'+
      '<button type="button" class="btn primary" id="receivablesConvert">Convert to invoice</button>');
  const detail = sheet('Estimate', ledger.name,
    '<p class="muted">An estimate does not affect accounts, revenue, or cash until it is converted to an invoice.</p>'+
    '<h3>'+esc(est.party)+'</h3><p>'+esc(est.description)+'</p>'+
    '<dl class="qp-payable-meta"><div><dt>Status</dt><dd>'+esc(estStatuses[est.status] || est.status)+'</dd></div>'+
    '<div><dt>Estimate reference</dt><dd>'+esc(est.reference || '—')+'</dd></div>'+
    '<div><dt>Estimate date</dt><dd>'+esc(K.fdate(est.estimate_date))+'</dd></div>'+
    '<div><dt>Valid until</dt><dd>'+esc(est.valid_until?K.fdate(est.valid_until):'—')+'</dd></div></dl>'+
    '<dl class="qp-payable-summary"><div><dt>Amount</dt><dd>'+esc(moneyText(est.amount))+'</dd></div></dl>'+
    (converted ? '<p role="status">This estimate was converted to an invoice. Revenue and cash are recorded on the invoice, not the estimate.</p>' : '')+
    '<p id="receivablesError" class="err" role="alert" tabindex="-1"></p>',
    '<button type="button" class="btn" id="receivablesBack">Back to receivables</button>'+flags);
  $('#receivablesBack', detail).onclick = () => K.openReceivables(id);
  $('#receivablesOpenInvoice', detail)?.addEventListener('click', () => K.openReceivables(id, est.converted_invoice_id));
  $('#receivablesEdit', detail)?.addEventListener('click', () => editEstimate(id, ledger, est).catch(error=>toast({text:error.message,err:true})));
  const request = pendingOperation();
  $('#receivablesArchive', detail)?.addEventListener('click', async event => {
    if (!window.confirm('Archive this estimate? It will be kept for records but cannot be converted later.')) return;
    event.currentTarget.disabled = true;
    try {
      await api('receivables/estimates/archive'+billKey(id), POST(request({estimate_id: est.id, confirmed: true})));
      if (detail.isConnected && !detail.classList.contains('closing')) K.openReceivables(id);
    } catch(error) {
      $('#receivablesError',detail).textContent = error.message; $('#receivablesArchive',detail).disabled = false; $('#receivablesError',detail).focus();
    }
  });
  $('#receivablesConvert', detail)?.addEventListener('click', async event => {
    event.currentTarget.disabled = true;
    try {
      const result = await api('receivables/estimates/convert'+billKey(id), POST(request({estimate_id: est.id, invoice_date: today(), op_id: crypto.randomUUID().replaceAll('-','')})));
      if (detail.isConnected && !detail.classList.contains('closing')) K.openReceivables(id, result.invoice_id);
    } catch(error) {
      $('#receivablesError',detail).textContent = error.message; $('#receivablesConvert',detail).disabled = false; $('#receivablesError',detail).focus();
    }
  });
  $('#receivablesBack', detail).focus();
}

K.openReceivables = async function(id, selected) {
  try {
    const [{items}, ledgerRes, aging, stmt, estRes] = await Promise.all([
      api('receivables'+billKey(id)), api('ledger/'+encodeURIComponent(id)),
      api('receivables/aging'+billKey(id)).catch(()=>null),
      api('receivables/statement-parties'+billKey(id)).catch(()=>({items:[]})),
      api('receivables/estimates'+billKey(id)).catch(()=>({items:[]}))
    ]);
    if (K.route().id !== id) return;
    const ledger = ledgerRes.ledger;
    const current = items.find(invoice=>invoice.id===selected);
    const estimates = (estRes && estRes.items) || [];
    if (!current) {
      const estButtons = estimates.map(est=>'<li><button type="button" class="link" data-estimate="'+esc(est.id)+'">'+
        esc([est.party,est.reference,est.description].filter(Boolean).join(' · '))+'</button> · '+
        esc(estStatuses[est.status] || est.status)+' · '+esc(moneyText(est.amount))+
        (est.estimate_date?' · '+esc(K.fdate(est.estimate_date)):'')+
        (est.converted_invoice_id?' · <button type="button" class="link" data-est-invoice="'+esc(est.converted_invoice_id)+'">Open invoice</button>':'')+
        '</li>');
      const buttons = items.map(invoice=>'<li><button type="button" class="link" data-receivable="'+esc(invoice.id)+'">'+
        esc([invoice.party,invoice.reference,invoice.description].filter(Boolean).join(' · '))+'</button> · '+
        esc(statuses[invoice.status])+(invoice.outstanding==null?'':' · '+esc(moneyText(invoice.outstanding))+' outstanding')+
        (invoice.due_date?' · Due '+esc(K.fdate(invoice.due_date)):'')+'</li>');
      const bucketLine = b => '<li><span>'+esc(b.label)+'</span><b>'+esc(b.count ? (b.amount==null || (b.key==='needs_review' && !b.amount) ? String(b.count)+' invoice'+(b.count===1?'':'s') : moneyText(b.amount)+' ('+b.count+')') : '—')+'</b></li>';
      const agingHtml = aging && aging.total_count ? '<section class="qp-ar-aging" aria-label="Receivable aging"><h3>Outstanding by age</h3>'+
        '<p class="muted">Based on each invoice\'s due date. Invoices with no due date or needing review are shown separately, not guessed.</p>'+
        '<ul class="qp-ar-buckets">'+aging.buckets.map(bucketLine).join('')+'</ul>'+
        '<p class="qp-ar-total">Total outstanding: <b>'+esc(moneyText(aging.total_outstanding))+'</b> <span class="muted">(needs review shown separately)</span>'+(aging.review_outstanding ? ' · Needing review: <b>'+esc(moneyText(aging.review_outstanding))+'</b> · All outstanding: <b>'+esc(moneyText(aging.grand_total))+'</b>' : '')+'</p></section>' : '';
      const parties = (stmt.items||[]).filter(p=>p.party_id);
      const stmtHtml = parties.length ? '<section class="qp-ar-statement" aria-label="Customer statement"><h3>Customer statement</h3>'+
        '<p class="muted">Download everything recorded with one customer in this register (invoices, receipts, credits).</p>'+
        '<div class="qp-ar-stmt-row"><label for="receivablesStatementParty" class="sr-only">Customer</label>'+
        '<select class="input" id="receivablesStatementParty">'+parties.map(p=>'<option value="'+esc(p.party)+'">'+esc(p.party_name || p.party)+'</option>').join('')+'</select>'+
        '<button type="button" class="btn" data-stmt="xlsx">Excel</button><button type="button" class="btn" data-stmt="pdf">PDF</button></div>'+
        '<p id="receivablesStmtError" class="err" role="alert"></p></section>' : ((stmt.items||[]).length ? '<section class="qp-ar-statement" aria-label="Customer statement"><h3>Customer statement</h3><p class="muted">To download a customer statement, first review this customer name in Accounts so it links to one party record.</p></section>' : '');
      const estimatesHtml = '<section class="qp-ar-estimates" aria-label="Estimates"><h3>Estimates (quotes)</h3>'+
        '<p class="muted">Draft quotes for customers. No revenue or cash is recorded until you convert an estimate to an invoice.</p>'+
        (estButtons.length?'<ul class="qp-payable-entries">'+estButtons.join('')+'</ul>':'<p>No estimates recorded for this register.</p>')+
        '<p><button type="button" class="btn" id="receivablesNewEstimate">New estimate</button></p></section>';
      const list = sheet('Receivables',ledger.name,'<p class="muted">Invoices and outstanding balances are separate from register spending.</p>'+
        estimatesHtml+agingHtml+stmtHtml+'<section aria-label="Invoices"><h3>Invoices</h3>'+
        (buttons.length?'<ul class="qp-payable-entries">'+buttons.join('')+'</ul>':'<p>No customer invoices recorded for this register.</p>')+'</section>',
        '<button type="button" class="btn" data-close>Close</button><button type="button" class="btn primary" id="receivablesNewInvoice">New invoice</button>');
      $('#receivablesNewInvoice',list).onclick = () => editInvoice(id,ledger).catch(error=>toast({text:error.message,err:true}));
      $('#receivablesNewEstimate',list).onclick = () => editEstimate(id,ledger).catch(error=>toast({text:error.message,err:true}));
      for (const row of $$('[data-receivable]',list)) row.onclick = () => K.openReceivables(id,row.dataset.receivable);
      for (const row of $$('[data-estimate]',list)) row.onclick = () => { const est=estimates.find(e=>e.id===row.dataset.estimate); if (est) viewEstimate(id,ledger,est).catch(error=>toast({text:error.message,err:true})); };
      for (const row of $$('[data-est-invoice]',list)) row.onclick = (e) => { e.stopPropagation(); K.openReceivables(id,row.dataset.estInvoice); };
      for (const b of $$('[data-stmt]',list)) b.onclick = () => {
        const party = $('#receivablesStatementParty',list)?.value || '';
        const err = $('#receivablesStmtError',list); if (err) err.textContent='';
        if (!party) { if (err) err.textContent='Choose a customer.'; return; }
        K.download('/api/receivables/statement?'+new URLSearchParams({ledger:id,party,format:b.dataset.stmt}), 'Customer statement');
      };
      $('#receivablesNewInvoice',list).focus();
      return;
    }

    const archived = current.status === 'archived';
    const review = !!current.needs_review;
    const links = current.receipts.map(row=>{
      const returned = -current.receipts.filter(item=>activeLink(item)&&item.reverses_id===row.id).reduce((sum,item)=>sum+item.amount,0);
      return '<li>'+esc(row.reference || 'Receipt')+
        ' · '+esc(K.fdate(row.receipt_date))+' · '+esc(money(row.amount))+
        (row.unlinked_at?' · Unlinked: '+esc(row.unlink_reason):'')+
        (!archived&&activeLink(row)?' <button type="button" class="btn sm" data-receivable-unlink="'+esc(row.id)+'">Correct link</button>':'')+
        (!archived&&activeLink(row)&&row.amount>0&&row.amount>returned?' <button type="button" class="btn sm" data-receivable-reverse="'+esc(row.id)+'">Reverse</button>':'')+
        '</li>';
    });
    const flags = archived?'': '<button type="button" class="btn" id="receivablesArchive">Archive invoice</button>'+
      '<button type="button" class="btn" id="receivablesEdit">Edit invoice</button>'+
      (current.outstanding>0?'<button type="button" class="btn primary" id="receivablesReceipt">Record receipt</button>':'');
    const detail = sheet('Customer invoice',ledger.name,'<h3>'+esc(current.party)+'</h3><p>'+esc(current.description)+'</p>'+
      '<dl class="qp-payable-meta"><div><dt>Status</dt><dd id="receivablesStatus">'+esc(statuses[current.status])+'</dd></div>'+
      '<div><dt>Invoice reference</dt><dd>'+esc(current.reference || '—')+'</dd></div>'+
      '<div><dt>Invoice date</dt><dd>'+esc(K.fdate(current.invoice_date))+'</dd></div>'+
      '<div><dt>Due date</dt><dd>'+esc(current.due_date?K.fdate(current.due_date):'—')+'</dd></div></dl>'+
      '<dl class="qp-payable-summary"><div><dt>Invoiced</dt><dd>'+esc(moneyText(current.amount))+'</dd></div>'+
      '<div><dt>Received</dt><dd>'+esc(moneyText(current.received))+'</dd></div>'+
      '<div><dt>Outstanding</dt><dd id="receivablesOutstanding">'+esc(moneyText(current.outstanding))+'</dd></div></dl>'+
      (review?'<p role="status">This invoice’s income classification is marked for review in the accounting workspace. You can still record receipts.</p>':'')+
      '<h3>Receipt history</h3>'+(links.length?'<ul class="qp-payable-entries">'+links.join('')+'</ul>':'<p>No receipts recorded.</p>')+
      '<p id="receivablesError" class="err" role="alert" tabindex="-1"></p>',
      '<button type="button" class="btn" id="receivablesBack">Back to receivables</button>'+flags);
    $('#receivablesBack',detail).onclick = () => K.openReceivables(id);
    $('#receivablesEdit',detail)?.addEventListener('click',()=>editInvoice(id,ledger,current).catch(error=>toast({text:error.message,err:true})));
    $('#receivablesReceipt',detail)?.addEventListener('click',()=>receipt(id,ledger,current).catch(error=>toast({text:error.message,err:true})));
    const request = pendingOperation();
    $('#receivablesArchive',detail)?.addEventListener('click', async event => {
      if (!window.confirm('Archive this invoice? Its receipt history will be kept.')) return;
      event.currentTarget.disabled = true;
      try {
        await api('receivables/archive'+billKey(id),POST(request({invoice_id:current.id,confirmed:true})));
        if (detail.isConnected && !detail.classList.contains('closing')) K.openReceivables(id,current.id);
      } catch(error) {
        $('#receivablesError',detail).textContent = error.message;
        $('#receivablesArchive',detail).disabled = false;
        $('#receivablesError',detail).focus();
      }
    });
    for (const button of $$('[data-receivable-unlink]',detail)) button.onclick = () => correction(id,ledger,current,current.receipts.find(row=>row.id===button.dataset.receivableUnlink));
    for (const button of $$('[data-receivable-reverse]',detail)) button.onclick = () => receipt(id,ledger,current,current.receipts.find(row=>row.id===button.dataset.receivableReverse)).catch(error=>toast({text:error.message,err:true}));
    $('#receivablesBack',detail).focus();
  } catch (error) {
    toast({text:error.message,err:true});
  }
};
})();
