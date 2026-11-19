/* Windows bank reconciliation. A bank statement line is external evidence: it
   never posts to the books or changes a register expense. Clearing is an
   explicit, replay-protected match to one reviewed cash/bank posting with the
   same amount and direction. Corrections reverse a match before archiving. */
(function(){
const K = window.KB;
const {$, $$, esc, money, api, openSheet, toast, today} = K;
const nf = new Intl.NumberFormat('en-US', {maximumFractionDigits: 0});
const moneyText = value => value == null ? '—' : money(value);
const key = ledger => '?ledger=' + encodeURIComponent(ledger);
const POST = body => ({method:'POST', body:JSON.stringify(body)});
const dirText = value => value === 'money_in' ? 'Money in' : 'Money out';

function sheet(title, register, body, footer) {
  return openSheet(''+
    '<div class="sheet wide qp-payables qp-bankrecon" role="dialog" aria-modal="true" aria-labelledby="bankReconTitle">'+
    '<div class="sheet-head"><div><h2 id="bankReconTitle">'+esc(title)+'</h2><p class="muted">'+esc(register)+'</p></div>'+
    '<button type="button" class="icon-btn" data-close aria-label="Close">'+K.I.x+'</button></div>'+
    '<div class="sheet-body" tabindex="0" role="region" aria-label="Bank reconciliation details">'+body+'</div>'+
    '<div class="sheet-foot">'+footer+'</div></div>');
}

function errorBox() {
  return '<p id="bankReconError" class="err" role="alert" tabindex="-1"></p>';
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
  const error = $('#bankReconError', form);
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

function lineRow(index) {
  return '<div class="qp-br-line" data-line="'+index+'">'
    +'<div class="grid2">'
    +'<div class="field"><label for="brDate'+index+'">Statement date</label>'
    +'<input class="input" id="brDate'+index+'" type="date" value="'+today()+'" required></div>'
    +'<div class="field"><label for="brAmount'+index+'">Amount (Rs)</label>'
    +'<input class="input" id="brAmount'+index+'" type="number" inputmode="numeric" min="1" step="1" required></div></div>'
    +'<div class="field"><label for="brDesc'+index+'">Description on statement</label>'
    +'<input class="input" id="brDesc'+index+'" maxlength="300" required></div>'
    +'<div class="grid2">'
    +'<div class="field"><label for="brDir'+index+'">Direction</label>'
    +'<select class="input" id="brDir'+index+'"><option value="money_out">Money out</option><option value="money_in">Money in</option></select></div>'
    +'<div class="field"><label for="brRef'+index+'">Statement reference</label>'
    +'<input class="input" id="brRef'+index+'" maxlength="120"></div></div>'
    +'</div>';
}

async function importStatement(id, ledger, account) {
  let count = 1;
  const form = sheet('Record bank statement', ledger.name,
    '<form id="bankReconForm">'
    +'<p>Enter lines exactly as they appear on the '+esc(account.name)+' statement. These are external evidence: recording them never posts to the books or changes register expenses.</p>'
    +'<div class="field"><label for="brStatementRef">Statement reference</label>'
    +'<input class="input" id="brStatementRef" maxlength="120" placeholder="e.g. January 2026"></div>'
    +'<div id="brLines">'+lineRow(0)+'</div>'
    +'<button type="button" class="btn sm" id="brAddLine">Add another line</button>'
    +errorBox()+'</form>',
    '<button type="button" class="btn" data-close>Cancel</button>'
    +'<button class="btn primary" id="bankReconSubmit" form="bankReconForm">Save statement lines</button>');
  $('#brAddLine', form).onclick = () => { $('#brLines', form).insertAdjacentHTML('beforeend', lineRow(count++)); };
  const value = sel => $(sel, form)?.value || '';
  onSubmit(form, $('#bankReconSubmit', form), async request => {
    const lines = $$('[data-line]', form).map(row => {
      const i = row.dataset.line;
      return {statement_date:value('#brDate'+i), amount:Number(value('#brAmount'+i)),
        description:value('#brDesc'+i), direction:value('#brDir'+i), reference:value('#brRef'+i)};
    });
    const draft = {account_id:account.id, statement_ref:value('#brStatementRef'), lines};
    await api('bankrecon/statements'+key(id), POST(request(draft)));
    if (form.isConnected && !form.classList.contains('closing')) K.openBankRecon(id, account.id);
  });
  $('#brAmount0', form).focus();
}

async function clearLine(id, ledger, account, line, report) {
  const candidates = (report.book_lines || []).filter(row => !row.cleared);
  const exact = candidates.filter(row => row.amount === line.amount && row.direction === line.direction);
  const ordered = [...exact, ...candidates.filter(row => !exact.includes(row))];
  if (!ordered.length) {
    toast({text:'There are no unreconciled postings on this account yet.',err:true});
    return;
  }
  const option = row =>
    '<li><button type="button" class="qp-br-post" data-post="'+esc(row.journal_line_id)+'"'
    +(row.amount === line.amount && row.direction === line.direction ? ' data-exact="1"' : '')+'>'
    +'<span>'+esc(K.fdate(row.source_date))+' · '+esc(row.description || row.source_kind)+'</span>'
    +'<span>'+esc(dirText(row.direction))+' · '+esc(moneyText(row.amount))+(row.amount === line.amount && row.direction === line.direction ? ' · exact' : '')+'</span></button></li>';
  const form = sheet('Clear statement line', ledger.name,
    '<p>Clearing links one statement line to one reviewed posting. The amounts and direction must agree; only an exact match is accepted by the server.</p>'
    +'<dl class="qp-payable-meta"><div><dt>Statement line</dt><dd>'+esc(line.description)+'</dd></div>'
    +'<div><dt>Amount</dt><dd>'+esc(dirText(line.direction))+' · '+esc(moneyText(line.amount))+'</dd></div></dl>'
    +'<h3>Choose a posting from '+esc(account.name)+'</h3>'
    +'<ul class="qp-br-posts">'+ordered.map(option).join('')+'</ul>'
    +errorBox(),
    '<button type="button" class="btn" id="brCancel">Cancel</button>');
  $('#brCancel', form).onclick = () => K.openBankRecon(id, account.id);
  const request = pendingOperation();
  const fail = error => { const box = $('#bankReconError', form); box.textContent = error.message; box.focus(); };
  for (const button of $$('[data-post]', form)) button.onclick = async event => {
    if (event.currentTarget.disabled) return;
    event.currentTarget.disabled = true;
    try {
      await api('bankrecon/match'+key(id), POST(request({account_id:account.id,
        statement_line_id:line.id, journal_line_id:button.dataset.post})));
      if (form.isConnected && !form.classList.contains('closing')) K.openBankRecon(id, account.id);
    } catch (error) { fail(error); event.currentTarget.disabled = false; }
  };
  $('#brCancel', form).focus();
}

K.openBankRecon = async function(id, selectedAccount) {
  try {
    const accounts = (await api('cashbank/accounts'+key(id))).items || [];
    const usable = accounts.filter(row => !row.archived_at);
    if (!usable.length) {
      toast({text:'Add a reviewed cash/bank account before reconciling.',err:true});
      return;
    }
    const account = usable.find(row => row.id === selectedAccount) || usable[0];
    const [report, ledgerResult] = await Promise.all([
      api('bankrecon/report'+key(id)+'&account_id='+encodeURIComponent(account.id)),
      api('ledger/'+encodeURIComponent(id))]);
    if (K.route().id !== id) return;
    const ledger = ledgerResult.ledger;
    const summary = report.summary || {};
    const accountOptions = usable.map(row =>
      '<option value="'+esc(row.id)+'"'+(row.id === account.id ? ' selected' : '')+'>'+esc(row.name)+' ('+esc(row.reference)+')</option>').join('');

    const summaryRows = [
      ['Book money in', summary.book_money_in], ['Book money out', summary.book_money_out],
      ['Statement money in', summary.statement_money_in], ['Statement money out', summary.statement_money_out],
      ['Cleared book lines', summary.matched_book_in != null ? (summary.matched_book_in + (summary.matched_book_out||0)) : 0],
      ['Unmatched book postings', summary.unmatched_book_lines],
      ['Uncleared statement lines', summary.uncleared_statement_lines],
      ['Unexplained difference', summary.unexplained_difference]];
    const summaryHtml = '<dl class="qp-payable-meta qp-br-summary">'+summaryRows.map(([k,v]) =>
      '<div><dt>'+esc(k)+'</dt><dd>'+esc(v == null ? '—' : nf.format(v))+'</dd></div>').join('')+'</dl>';

    const statementRows = (report.statement_lines || []).map(row =>
      '<li class="qp-br-line-item"><div><strong>'+esc(K.fdate(row.statement_date))+' · '+esc(row.description)+'</strong>'
      +'<div class="faint">'+esc(row.reference || row.statement_ref || '—')+' · '+esc(dirText(row.direction))
      +(row.needs_review ? ' · Needs review' : '')+'</div></div>'
      +'<div class="qp-br-actions"><span>'+esc(moneyText(row.amount))+(row.cleared ? ' · Cleared' : ' · Uncleared')+'</span>'
      +(row.cleared
        ? '<button type="button" class="btn sm" data-reverse="'+esc(row.match_id)+'">Reverse clearing</button>'
        : '<button type="button" class="btn sm primary" data-clear="'+esc(row.id)+'">Clear</button>'
          +'<button type="button" class="btn sm" data-archive="'+esc(row.id)+'">Archive</button>')+'</div></li>').join('');

    const body = '<p class="muted">A statement line is external evidence. Clearing never posts to the books or changes a register expense; a transfer is never silently reconciled.</p>'
      +'<div class="field"><label for="brAccount">Cash/bank account</label>'
      +'<select class="input" id="brAccount">'+accountOptions+'</select>'
      +(report.needs_review ? '<div class="hint">This account needs review in the accounting workspace before lines can be cleared.</div>' : '')+'</div>'
      +summaryHtml
      +'<h3>Bank statement lines</h3>'
      +(statementRows ? '<ul class="qp-payable-entries">'+statementRows+'</ul>' : '<p>No statement lines recorded for this account.</p>')
      +errorBox();
    const list = sheet('Bank Reconciliation', ledger.name, body,
      '<button type="button" class="btn" data-close>Close</button>'
      +'<button type="button" class="btn primary" id="brImport">Record statement lines</button>');
    $('#brAccount', list).onchange = event => K.openBankRecon(id, event.target.value);
    $('#brImport', list).onclick = () => importStatement(id, ledger, account).catch(error => toast({text:error.message,err:true}));
    const linesById = Object.fromEntries((report.statement_lines || []).map(row => [row.id, row]));
    for (const button of $$('[data-clear]', list)) button.onclick = () =>
      clearLine(id, ledger, account, linesById[button.dataset.clear], report).catch(error => toast({text:error.message,err:true}));
    const request = pendingOperation();
    const fail = error => { const box = $('#bankReconError', list); box.textContent = error.message; box.focus(); };
    for (const button of $$('[data-reverse]', list)) button.onclick = async event => {
      if (!window.confirm('Reverse this clearing? The statement line returns to uncleared and history is kept.')) return;
      event.currentTarget.disabled = true;
      try {
        await api('bankrecon/reverse'+key(id), POST(request({match_id:button.dataset.reverse})));
        if (list.isConnected && !list.classList.contains('closing')) K.openBankRecon(id, account.id);
      } catch (error) { fail(error); event.currentTarget.disabled = false; }
    };
    for (const button of $$('[data-archive]', list)) button.onclick = async event => {
      if (!window.confirm('Archive this statement line? Its history will be kept.')) return;
      event.currentTarget.disabled = true;
      try {
        await api('bankrecon/archive'+key(id), POST(request({statement_line_id:button.dataset.archive, confirmed:true})));
        if (list.isConnected && !list.classList.contains('closing')) K.openBankRecon(id, account.id);
      } catch (error) { fail(error); event.currentTarget.disabled = false; }
    };
    $('#brImport', list).focus();
  } catch (error) { toast({text:error.message,err:true}); }
};
})();
