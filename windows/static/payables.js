/* Payables use booked expenses as payment evidence. */
(function(){
const K = window.KB;
const {$, $$, esc, money, api, openSheet, closeSheet, toast, today} = K;
const statuses = {unpaid:'Unpaid', partial:'Partially paid', paid:'Paid', needs_review:'Needs review', archived:'Archived'};
const moneyText = value => value == null ? '—' : money(value);
const billKey = ledger => '?ledger=' + encodeURIComponent(ledger);
const entryReference = item => [item.date, item.voucher || 'No voucher', item.description].join(' · ');
const entryName = item => entryReference(item) + ' · ' + money(item.amount);
const activeLink = row => !row.unlinked_at;
const POST = body => ({method:'POST', body:JSON.stringify(body)});

function sheet(title, register, body, footer) {
  return openSheet(''+
    '<div class="sheet wide qp-payables" role="dialog" aria-modal="true" aria-labelledby="payablesTitle">'+
    '<div class="sheet-head"><div><h2 id="payablesTitle">'+esc(title)+'</h2><p class="muted">'+esc(register)+'</p></div>'+
    '<button type="button" class="icon-btn" data-close aria-label="Close">'+K.I.x+'</button></div>'+
    '<div class="sheet-body" tabindex="0" role="region" aria-label="Payable details">'+body+'</div>'+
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
  const error = $('#payablesError', context);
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

function correction(id, ledger, current, link) {
  const form = sheet('Correct payment link', ledger.name,
    '<form id="payablesForm">'+
    '<p>The ledger entry and its receipt stay in the register. This action removes only its link to this bill.</p>'+
    field('payablesReason','Reason','','maxlength="500" required')+
    '<p id="payablesError" class="err" role="alert" tabindex="-1"></p></form>',
    '<button type="button" class="btn" id="payablesBack">Cancel</button>'+
    '<button class="btn primary" id="payablesSubmit" form="payablesForm">Remove link</button>');
  $('#payablesBack', form).onclick = () => K.openPayables(id, current.id);
  onSubmit(form, $('#payablesForm', form), $('#payablesSubmit', form), async request => {
    await api('payables/unlink'+billKey(id),POST(request({
      bill_id:current.id, settlement_id:link.id, reason:$('#payablesReason', form).value
    })));
    if (form.isConnected && !form.classList.contains('closing')) K.openPayables(id, current.id);
  });
  $('#payablesReason', form).focus();
}

async function editBill(id, ledger, current) {
  const agreements = ledger.type === 'plot' ? (await api('plot-commitments'+billKey(id))).items : [];
  const books = !current && K.accountingState ? await K.accountingState() : {accounts:[],parties:[]};
  const options = ['<option value="">No agreement</option>', ...agreements.map(row =>
    '<option value="'+esc(row.id)+'" '+(row.id === current?.agreement_id ? 'selected' : '')+'>'+esc(row.vendor+' · '+row.phase)+'</option>')];
  const form = sheet(current ? 'Edit payable bill' : 'New payable bill',ledger.name,
    '<form id="payablesForm">'+
    '<p>Record the amount owed. Add or link a payment separately.</p>'+
    field('payablesParty','Supplier or contractor',current?.party,'maxlength="150" required')+
    (!current ? '<div class="field"><label for="payablesPartyMaster">Party master record (optional)</label>'+
    '<select class="input" id="payablesPartyMaster">'+K.accountingPartyOptions(books.parties,'','Choose from the party master')+'</select>'+
    '<div class="hint">Selecting a party reviews this supplier name; same-name entries are never merged automatically.</div></div>'+
    '<div class="field"><label for="payablesAccount">Bill posting account (optional)</label>'+
    '<select class="input" id="payablesAccount">'+K.accountingAccountOptions(books.accounts,'','Use the reviewed bill account')+'</select></div>' : '')+
    field('payablesReference','Bill reference',current?.reference,'maxlength="120"')+
    field('payablesDescription','Description',current?.description,'maxlength="500" required')+
    '<div class="grid2">'+field('payablesInvoice','Invoice date',current?.invoice_date || today(),'type="date" required')+
    field('payablesDue','Due date',current?.due_date,'type="date"')+'</div>'+
    field('payablesAmount','Bill amount (Rs)',current?.amount,'type="number" inputmode="numeric" min="1" step="1" required')+
    (agreements.length ? '<div class="field"><label for="payablesAgreement">Contractor agreement (optional)</label>'+
      '<select class="input" id="payablesAgreement">'+options.join('')+'</select></div>' : '')+
    '<p id="payablesError" class="err" role="alert" tabindex="-1"></p></form>',
    '<button type="button" class="btn" id="payablesBack">Cancel</button>'+
    '<button class="btn primary" id="payablesSubmit" form="payablesForm">Save bill</button>');
  const value = key => $(key, form)?.value || '';
  $('#payablesPartyMaster', form)?.addEventListener('change', () => {
    const party = books.parties.find(row => row.id === value('#payablesPartyMaster'));
    if (party) $('#payablesParty', form).value = party.name;
  });
  $('#payablesBack', form).onclick = () => K.openPayables(id,current?.id);
  onSubmit(form, $('#payablesForm', form), $('#payablesSubmit', form), async request => {
    const draft = {
      party:value('#payablesParty'), reference:value('#payablesReference'), description:value('#payablesDescription'),
      invoice_date:value('#payablesInvoice'), due_date:value('#payablesDue'), amount:Number(value('#payablesAmount')),
      agreement_id:value('#payablesAgreement') || current?.agreement_id || null,
      ...(!current ? {party_id:value('#payablesPartyMaster') || null, account_id:value('#payablesAccount') || null} : {}),
    };
    if ($('#payablesAgreement',form)) draft.agreement_id = value('#payablesAgreement') || null;
    if (current) Object.assign(draft,{bill_id:current.id,revision:current.revision});
    const result = await api('payables'+(current ? '/edit' : '')+billKey(id),POST(request(draft)));
    if (form.isConnected && !form.classList.contains('closing')) K.openPayables(id,result.bill_id);
  });
  $('#payablesParty', form).focus();
}

async function payment(id, ledger, current, all, entries, original = null) {
  const books = K.accountingState ? await K.accountingState() : {accounts:[]};
  const occupied = new Set(all.flatMap(bill=>bill.settlements.filter(activeLink).map(row=>row.expense_id)));
  const direction = original ? 'adjustment' : 'expense';
  const candidates = entries.filter(row=>row.direction === direction && row.amount > 0 && !occupied.has(row.id));
  const title = original ? 'Reverse payment' : 'Record payment';
  const form = sheet(title, ledger.name,
    '<form id="payablesForm">'+
    '<p>'+esc(current.party+' · '+current.reference)+'<br>Outstanding '+esc(moneyText(current.outstanding))+'</p>'+
    '<div class="field"><label for="payablesMethod">Use existing entry or post a new one</label>'+
    '<select id="payablesMethod" class="input"><option value="link">Link existing '+(original?'adjustment':'expense')+
    '</option><option value="post">Post new '+(original?'adjustment':'expense')+'</option></select></div>'+
    '<div id="payablesExisting">'+field('payablesSearch','Find by date, voucher or description','','type="search"')+
    '<div class="field"><label for="payablesEntry">Ledger entry</label><select id="payablesEntry" class="input"></select></div></div>'+
    '<div id="payablesNew" hidden>'+field('payablesPayDate','Payment date',today(),'type="date"')+
    field('payablesVoucher','Voucher number','','maxlength="60"')+
    field('payablesPayDescription','Ledger description',current.description,'maxlength="500"')+
    field('payablesPayAmount','Amount (Rs)','','type="number" inputmode="numeric" min="1" step="1"')+'</div>'+
    '<div class="field"><label for="payablesPaymentAccount">Payment source account (optional)</label>'+
    '<select class="input" id="payablesPaymentAccount">'+
    K.accountingAccountOptions(books.accounts,'','Leave unresolved for review')+'</select>'+
    '<div class="hint">The register entry stays the original evidence. A blank source is reported for review, never assumed to be Cash.</div></div>'+
    '<p id="payablesError" class="err" role="alert" tabindex="-1"></p></form>',
    '<button type="button" class="btn" id="payablesBack">Cancel</button>'+
    '<button class="btn primary" id="payablesSubmit" form="payablesForm">Save payment</button>');
  const method = $('#payablesMethod', form), select = $('#payablesEntry',form);
  const search = $('#payablesSearch',form);
  const value = key => $(key, form)?.value || '';
  search.oninput = () => {
    const query = search.value.trim().toLowerCase();
    select.replaceChildren(new Option('Choose an existing entry',''), ...candidates
      .filter(item=>entryName(item).toLowerCase().includes(query)).map(item=>new Option(entryName(item),item.id)));
  };
  search.oninput();
  method.onchange = () => {
    const post = method.value === 'post';
    $('#payablesNew',form).hidden = !post;
    $('#payablesExisting',form).hidden = post;
    select.required = !post;
    for (const key of ['#payablesPayDate','#payablesPayDescription','#payablesPayAmount']) $(key,form).required = post;
  };
  method.onchange();
  $('#payablesBack',form).onclick = () => K.openPayables(id,current.id);
  onSubmit(form,$('#payablesForm',form),$('#payablesSubmit',form),async request => {
    const draft = {bill_id:current.id, payment_account_id:value('#payablesPaymentAccount') || null};
    if (original) draft.reverses = original.id;
    if (method.value === 'link') draft.expense_id = select.value;
    else draft.expense = {
      date:$('#payablesPayDate',form).value, voucher:$('#payablesVoucher',form).value,
      description:$('#payablesPayDescription',form).value, amount:Number($('#payablesPayAmount',form).value), direction,
    };
    const body = request(draft);
    const endpoint = 'payables/settle'+billKey(id);
    const result = draft.expense ? await K.saveWithDuplicateReview(endpoint,'POST',body) : await api(endpoint,POST(body));
    if (!result) return;
    if (draft.expense) {
      K.invalidate(id);
      K.render().catch(error=>toast({text:error.message,err:true}));
    }
    if (form.isConnected && !form.classList.contains('closing')) await K.openPayables(id,current.id);
  });
  method.focus();
}

K.openPayables = async function(id, selected) {
  try {
    const [{items}, {ledger,items:entries}, aging, stmt] = await Promise.all([
      api('payables'+billKey(id)), api('ledger/'+encodeURIComponent(id)),
      api('payables/aging'+billKey(id)).catch(()=>null),
      api('payables/statement-parties'+billKey(id)).catch(()=>({items:[]}))
    ]);
    if (K.route().id !== id) return;
    const current = items.find(bill=>bill.id===selected);
    if (!current) {
      const buttons = items.map(bill=>'<li><button type="button" class="link" data-payable="'+esc(bill.id)+'">'+
        esc([bill.party,bill.reference,bill.description].filter(Boolean).join(' · '))+'</button> · '+
        esc(statuses[bill.status])+(bill.outstanding==null?'':' · '+esc(moneyText(bill.outstanding))+' outstanding')+
        (bill.due_date?' · Due '+esc(K.fdate(bill.due_date)):'')+'</li>');
      const bucketLine = b => '<li><span>'+esc(b.label)+'</span><b>'+esc(b.count ? (b.amount==null || (b.key==='needs_review' && !b.amount) ? String(b.count)+' bill'+(b.count===1?'':'s') : moneyText(b.amount)+' ('+b.count+')') : '—')+'</b></li>';
      const agingHtml = aging && aging.total_count ? '<section class="qp-ar-aging" aria-label="Payable aging"><h3>Outstanding by age</h3>'+
        '<p class="muted">Based on each bill\'s due date. Bills with no due date or needing review are shown separately, not guessed.</p>'+
        '<ul class="qp-ar-buckets">'+aging.buckets.map(bucketLine).join('')+'</ul>'+
        '<p class="qp-ar-total">Total outstanding: <b>'+esc(moneyText(aging.total_outstanding))+'</b> <span class="muted">(needs review shown separately)</span>'+(aging.review_outstanding ? ' · Needing review: <b>'+esc(moneyText(aging.review_outstanding))+'</b> · All outstanding: <b>'+esc(moneyText(aging.grand_total))+'</b>' : '')+'</p></section>' : '';
      const parties = (stmt.items||[]).filter(p=>p.party_id);
      const stmtHtml = parties.length ? '<section class="qp-ar-statement" aria-label="Supplier statement"><h3>Supplier statement</h3>'+
        '<p class="muted">Download everything recorded with one supplier in this register (bills, payments, advances).</p>'+
        '<div class="qp-ar-stmt-row"><label for="payablesStatementParty" class="sr-only">Supplier</label>'+
        '<select class="input" id="payablesStatementParty">'+parties.map(p=>'<option value="'+esc(p.party)+'">'+esc(p.party_name || p.party)+'</option>').join('')+'</select>'+
        '<button type="button" class="btn" data-stmt="xlsx">Excel</button><button type="button" class="btn" data-stmt="pdf">PDF</button></div>'+
        '<p id="payablesStmtError" class="err" role="alert"></p></section>' : ((stmt.items||[]).length ? '<section class="qp-ar-statement" aria-label="Supplier statement"><h3>Supplier statement</h3><p class="muted">To download a supplier statement, first review this supplier name in Accounts so it links to one party record.</p></section>' : '');
      const list = sheet('Payables',ledger.name,'<p class="muted">Bills and outstanding balances are separate from register spending.</p>'+
        agingHtml+stmtHtml+
        (buttons.length?'<ul class="qp-payable-entries">'+buttons.join('')+'</ul>':'<p>No bills recorded for this register.</p>'),
        '<button type="button" class="btn" data-close>Close</button><button type="button" class="btn primary" id="payablesNewBill">New bill</button>');
      const button = $('#payablesNewBill',list);
      button.onclick = () => editBill(id,ledger).catch(error=>toast({text:error.message,err:true}));
      for (const row of $$('[data-payable]',list)) row.onclick = () => K.openPayables(id,row.dataset.payable);
      for (const b of $$('[data-stmt]',list)) b.onclick = () => {
        const party = $('#payablesStatementParty',list)?.value || '';
        const err = $('#payablesStmtError',list); if (err) err.textContent='';
        if (!party) { if (err) err.textContent='Choose a supplier.'; return; }
        K.download('/api/payables/statement?'+new URLSearchParams({ledger:id,party,format:b.dataset.stmt}), 'Supplier statement');
      };
      button.focus();
      return;
    }

    const records = new Map(entries.map(row=>[row.id,row]));
    const archived = current.status === 'archived';
    const review = current.status === 'needs_review';
    const linkReview = review && current.payment_review !== false;   // false: only the bill's posting was cancelled in the journal register
    const links = current.settlements.map(row=>{
      const entry = records.get(row.expense_id);
      const returned = -current.settlements.filter(item=>activeLink(item)&&item.reverses_id===row.id).reduce((sum,item)=>sum+item.amount,0);
      return '<li>'+ (entry?'<button type="button" class="link" data-payable-expense="'+esc(entry.id)+'">'+esc(entryReference(entry))+'</button>':'Ledger entry missing')+
      ' · '+esc(money(row.amount))+(row.unlinked_at?' · Unlinked: '+esc(row.unlink_reason):(!row.matches?' · Entry changed or missing':''))+
      (!archived&&activeLink(row)?' <button type="button" class="btn sm" data-payable-unlink="'+esc(row.id)+'">Correct link</button>':'')+
      (!review&&!archived&&activeLink(row)&&row.amount>returned?' <button type="button" class="btn sm" data-payable-reverse="'+esc(row.id)+'">Reverse</button>':'')+
      '</li>';
    });
    const flags = archived?'': '<button type="button" class="btn" id="payablesArchive">Archive bill</button>'+
      (!linkReview?'<button type="button" class="btn" id="payablesEdit">Edit bill</button>':'')+
      (!review&&current.outstanding>0?'<button type="button" class="btn primary" id="payablesPayment">Record payment</button>':'');
    const detail = sheet('Payable bill',ledger.name,'<h3>'+esc(current.party)+'</h3><p>'+esc(current.description)+'</p>'+
      '<dl class="qp-payable-meta"><div><dt>Status</dt><dd id="payablesStatus">'+esc(statuses[current.status])+'</dd></div>'+
      '<div><dt>Bill reference</dt><dd>'+esc(current.reference || '—')+'</dd></div>'+
      '<div><dt>Invoice date</dt><dd>'+esc(K.fdate(current.invoice_date))+'</dd></div>'+
      '<div><dt>Due date</dt><dd>'+esc(current.due_date?K.fdate(current.due_date):'—')+'</dd></div></dl>'+
      '<dl class="qp-payable-summary"><div><dt>Billed</dt><dd>'+esc(moneyText(current.amount))+'</dd></div>'+
      '<div><dt>Paid</dt><dd>'+esc(moneyText(current.paid))+'</dd></div>'+
      '<div><dt>Outstanding</dt><dd id="payablesOutstanding">'+esc(moneyText(current.outstanding))+'</dd></div></dl>'+
      (review&&!linkReview?'<p role="status" class="notice warn" data-payable-review>This bill was cancelled by a reviewed journal reversal in Accounts, so the books no longer count it as owed. Edit the bill to post it again, or archive it.</p>':'')+
      (linkReview?'<p role="status" class="notice warn" data-payable-review>A payment entry linked to this bill was changed or deleted. Cash still counts that payment until this is fixed: use “Correct link” below to link the right entry, or record the payment again.</p>':'')+
      '<h3>Payment history</h3>'+(links.length?'<ul class="qp-payable-entries">'+links.join('')+'</ul>':'<p>No payments linked.</p>')+
      '<p id="payablesError" class="err" role="alert" tabindex="-1"></p>',
      '<button type="button" class="btn" id="payablesBack">Back to payables</button>'+flags);
    $('#payablesBack',detail).onclick = () => K.openPayables(id);
    $('#payablesEdit',detail)?.addEventListener('click',()=>editBill(id,ledger,current).catch(error=>toast({text:error.message,err:true})));
    $('#payablesPayment',detail)?.addEventListener('click',()=>payment(id,ledger,current,items,entries).catch(error=>toast({text:error.message,err:true})));
    const request = pendingOperation();
    $('#payablesArchive',detail)?.addEventListener('click', async event => {
      if (!window.confirm('Archive this bill? Its ledger entries and payment history will be kept.')) return;
      event.currentTarget.disabled = true;
      try {
        await api('payables/archive'+billKey(id),POST(request({bill_id:current.id,confirmed:true})));
        if (detail.isConnected && !detail.classList.contains('closing')) K.openPayables(id,current.id);
      } catch(error) {
        $('#payablesError',detail).textContent = error.message;
        $('#payablesArchive',detail).disabled = false;
        $('#payablesError',detail).focus();
      }
    });
    for (const button of $$('[data-payable-expense]',detail)) button.onclick = () => K.openEntryPreview(records.get(button.dataset.payableExpense));
    for (const button of $$('[data-payable-unlink]',detail)) button.onclick = () => correction(id,ledger,current,current.settlements.find(row=>row.id===button.dataset.payableUnlink));
    for (const button of $$('[data-payable-reverse]',detail)) button.onclick = () => payment(id,ledger,current,items,entries,current.settlements.find(row=>row.id===button.dataset.payableReverse)).catch(error=>toast({text:error.message,err:true}));
    $('#payablesBack',detail).focus();
  } catch (error) {
    toast({text:error.message,err:true});
  }
};
})();
