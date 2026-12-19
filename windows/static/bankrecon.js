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


async function uploadFile(path, file) {
  let response;
  try {
    response = await fetch('/api/' + path, {method:'POST', body:file,
      headers:{'Content-Type':'application/octet-stream','X-KB':'1','X-Filename':encodeURIComponent(file.name)}});
  } catch (e) {
    throw new Error('The file could not be sent. Please try again.');
  }
  let data = {};
  try { data = await response.json(); } catch (e) {}
  if (!response.ok) throw new Error(data.error || 'This file could not be read.');
  return data;
}

const STMT_LABEL = {date:'Date', description:'Description', reference:'Reference', money_in:'Money in', money_out:'Money out', amount:'Amount (signed or single column)'};

async function importStatementFile(id, ledger, account) {
  const pickSheet = sheet('Import bank statement', ledger.name,
    '<div><p>Select a CSV or Excel bank statement file for <b>'+esc(account.name)+'</b>. Imported lines are external evidence only: they never post to the books and are never matched automatically.</p>'
    +'<label class="drop" id="brFileDrop"><input type="file" id="brStmtFile" accept=".xlsx,.xlsm,.csv,.txt">'+K.I.upload+'<b>Choose a statement file</b><span>or drop it here</span></label>'
    +errorBox()+'</div>',
    '<button type="button" class="btn" data-close>Cancel</button>');
  const pick = async file => {
    $('.sheet-body', pickSheet).innerHTML = '<div class="empty"><span class="spinner"></span><p>Reading '+esc(file.name)+'...</p></div>';
    try {
      const ins = await uploadFile('bankrecon/import/inspect?ledger='+encodeURIComponent(id), file);
      if (pickSheet.isConnected && !pickSheet.classList.contains('closing')) statementImportStep2(id, ledger, account, ins);
    } catch (e) {
      $('.sheet-body', pickSheet).innerHTML = '<div class="notice warn">'+K.I.alert+'<div>'+esc(e.message)+'</div></div>'
        +'<label class="drop"><input type="file" id="brStmtFile2" accept=".xlsx,.xlsm,.csv,.txt">'+K.I.upload+'<b>Choose another file</b></label>';
      $('#brStmtFile2', pickSheet).onchange = ev => ev.target.files[0] && pick(ev.target.files[0]);
    }
  };
  $('#brStmtFile', pickSheet).onchange = e => e.target.files[0] && pick(e.target.files[0]);
  const drop = $('#brFileDrop', pickSheet);
  ['dragenter','dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
  ['dragleave','drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
  drop.addEventListener('drop', e => { const f = e.dataTransfer.files[0]; if (f) pick(f); });
}

function statementImportStep2(id, ledger, account, ins) {
  const det = ins.detected || {header_row:-1, mapping:{}, headers:[]};
  let mapping = Object.assign({}, det.mapping || {});
  let items = [], previewId = null, show = 300, seq = 0, busy = false, filter = 'all';
  const chosen = new Set();
  let applyOp = (window.crypto && window.crypto.randomUUID) ? window.crypto.randomUUID().replace(/-/g, '') : (String(Date.now()) + Math.random().toString(16).slice(2));
  const headers = (det.headers && det.headers.length) ? det.headers : ((ins.preview_rows && ins.preview_rows[0]) || []).map((_, i) => 'Column ' + (i + 1));
  const labels = {new:'New', possible:'Possible duplicate / review', error:'Invalid'};
  const form = sheet('Import bank statement', ledger.name + ' - ' + account.name,
    '<div class="form-grid">'
    +'<div class="field c4"><label for="brStmtSheet">Worksheet</label><select class="input" id="brStmtSheet">'+((ins.sheets||['CSV']).map(v=>'<option'+(v===(ins.sheet||(ins.sheets&&ins.sheets[0]))?' selected':'')+'>'+esc(v)+'</option>').join(''))+'</select></div>'
    +'<div class="field c4"><label for="brStmtDateOrder">Text date format</label><select class="input" id="brStmtDateOrder"><option value="auto">Unambiguous dates only</option><option value="dmy">DD/MM/YYYY (day first)</option><option value="mdy">MM/DD/YYYY (month first)</option></select></div>'
    +'<div class="field c4"><label for="brStmtRef">Statement reference</label><input class="input" id="brStmtRef" maxlength="120" placeholder="e.g. January 2026"></div>'
    +'</div>'
    +'<p class="muted">Map columns, preview, and confirm. Possible duplicates and warnings require your review. Importing adds external statement evidence only; nothing is posted or matched automatically.</p>'
    +'<details class="mapping"><summary>Columns - change if needed</summary><div class="map-grid">'+Object.keys(STMT_LABEL).map(f=>'<div class="field"><label for="brMap_'+f+'">'+esc(STMT_LABEL[f])+'</label><select class="input sm" id="brMap_'+f+'" data-map="'+f+'"><option value="">-</option>'+headers.map((c,i)=>'<option value="'+i+'"'+(mapping[f]===i?' selected':'')+'>'+esc(c||('Column '+(i+1)))+'</option>').join('')+'</select></div>').join('')+'</div></details>'
    +'<div class="im-bar"><div class="seg" id="brStmtFilter">'+['all','new','possible','error'].map(v=>'<button type="button" data-v="'+v+'" aria-pressed="'+(v==='all')+'">'+(v==='all'?'All':labels[v])+'</button>').join('')+'</div><span class="faint" id="brStmtCounts"></span></div>'
    +'<div class="tbl-wrap"><table class="tbl" aria-label="Statement import preview"><thead><tr><th><input type="checkbox" id="brStmtAll" aria-label="Select all safe rows"></th><th>Row</th><th>Date</th><th>Description</th><th>Reference</th><th>Direction</th><th class="r">Amount</th><th>Status</th></tr></thead><tbody id="brStmtRows"></tbody></table></div>'
    +'<button type="button" class="btn sm" id="brStmtMore" hidden>Show more rows</button>'
    +'<label class="check" style="margin-top:12px"><input type="checkbox" id="brStmtReviewed"> I reviewed the flagged rows and possible duplicates against the statement and existing lines.</label>'
    +errorBox(),
    '<span class="faint" id="brStmtSel"></span><span class="spacer"></span><button type="button" class="btn" data-close>Cancel</button><button type="button" class="btn primary" id="brStmtGo" disabled>Import</button>');

  const T = sel => $(sel, form);
  const draw = () => {
    const vis = items.filter(i => filter === 'all' || i.status === filter);
    T('#brStmtRows').innerHTML = vis.slice(0, show).map(i => {
      const disabled = i.status === 'error';
      const checked = chosen.has(i.row) ? ' checked' : '';
      const warn = (i.warnings || []).length ? '<div class="warnline">'+esc(i.warnings.join(' | '))+'</div>' : '';
      const cand = (i.candidates || []).length ? '<details><summary>Compare '+i.candidates.length+' existing line(s)</summary>'+(i.candidates.map(x=>'<div>'+esc(K.fdate(x.statement_date))+' | '+esc(x.description||'')+' | '+esc(x.reference||'')+' | '+esc(dirText(x.direction))+' | '+esc(moneyText(x.amount))+(x.cleared?' | Cleared':'')+'</div>').join(''))+'</details>' : '';
      const err = (i.errors || []).length ? '<div class="warnline">'+esc(i.errors.join(' | '))+'</div>' : '';
      const pillClass = i.status === 'error' ? 'bad' : (i.status === 'new' && !i.requires_review ? 'ok' : '');
      return '<tr class="'+esc(i.status)+'"><td><input type="checkbox" data-row="'+i.row+'"'+checked+(disabled?' disabled':'')+' aria-label="Select statement row '+i.row+'"></td>'
        +'<td class="faint">'+i.row+'</td><td>'+esc(i.raw_date || '(blank)')+'<br><b>'+ (i.statement_date ? K.fdate(i.statement_date) : 'Unresolved') +'</b></td>'
        +'<td>'+esc(i.description || '-')+warn+cand+'</td><td>'+esc(i.reference || '')+'</td>'
        +'<td>'+esc(i.direction ? dirText(i.direction) : '-')+'</td>'
        +'<td class="r">'+(i.amount == null ? '-' : nf.format(i.amount))+'</td>'
        +'<td><span class="pill '+pillClass+'">'+esc(labels[i.status] || i.status)+(i.status==='new' && i.requires_review ? ' - review' : '')+'</span>'+err+'</td></tr>';
    }).join('') || '<tr><td colspan="8">No rows in this group.</td></tr>';
    T('#brStmtMore').hidden = vis.length <= show;
    const selected = items.filter(i => chosen.has(i.row));
    const n = selected.length;
    T('#brStmtSel').textContent = n + ' selected';
    const needsReview = selected.some(i => i.requires_review);
    T('#brStmtGo').disabled = busy || !previewId || !n || (needsReview && !T('#brStmtReviewed').checked);
    T('#brStmtGo').textContent = busy ? 'Importing...' : ('Import ' + n);
  };

  async function refresh() {
    const my = ++seq; previewId = null; chosen.clear(); T('#brStmtReviewed').checked = false; draw();
    try {
      const r = await api('bankrecon/import/preview'+key(id), POST({
        token: ins.token, account_id: account.id, header_row: det.header_row, mapping,
        date_order: T('#brStmtDateOrder').value
      }));
      if (my !== seq) return;
      items = r.items || []; previewId = r.preview_id;
      items.forEach(i => { if (i.status === 'new' && !i.requires_review) chosen.add(i.row); });
      T('#brStmtCounts').textContent = Object.keys(labels).map(k => (r.counts[k] || 0) + ' ' + labels[k]).join(' | ');
      draw();
    } catch (e) {
      if (my === seq) { items = []; chosen.clear(); draw(); toast({text:e.message,err:true}); }
    }
  }

  T('#brStmtDateOrder').onchange = refresh;
  T('#brStmtSheet').onchange = async () => {
    ++seq; previewId = null; chosen.clear(); draw();
    try {
      const result = await api('bankrecon/import/sheet'+key(id), POST({token:ins.token, sheet:T('#brStmtSheet').value}));
      if (form.isConnected && !form.classList.contains('closing')) statementImportStep2(id, ledger, account, Object.assign({}, ins, result));
    } catch (e) { toast({text:e.message,err:true}); }
  };
  T('#brStmtFilter').onclick = e => { const b = e.target.closest('button'); if (!b) return; filter = b.dataset.v; $$('#brStmtFilter button', form).forEach(x=>x.setAttribute('aria-pressed', x===b)); show = 300; draw(); };
  $$('[data-map]', form).forEach(el => el.onchange = () => { if (el.value === '') delete mapping[el.dataset.map]; else mapping[el.dataset.map] = +el.value; refresh(); });
  T('#brStmtRows').onchange = e => { const el = e.target.closest('[data-row]'); if (!el) return; if (el.checked) chosen.add(+el.dataset.row); else chosen.delete(+el.dataset.row); T('#brStmtReviewed').checked = false; draw(); };
  T('#brStmtAll').onchange = e => { items.filter(i => (i.status === 'new' && !i.requires_review) && (filter === 'all' || i.status === filter)).forEach(i => e.target.checked ? chosen.add(i.row) : chosen.delete(i.row)); draw(); };
  T('#brStmtReviewed').onchange = draw; T('#brStmtMore').onclick = () => { show += 300; draw(); };

  T('#brStmtGo').onclick = async () => {
    if (busy) return; busy = true; draw();
    const body = {op_id: applyOp, token: ins.token, preview_id: previewId, account_id: account.id,
      statement_ref: T('#brStmtRef').value, rows: Array.from(chosen),
      reviewed_rows: T('#brStmtReviewed').checked ? items.filter(i => chosen.has(i.row) && i.requires_review).map(i => i.row) : []};
    try {
      await api('bankrecon/import/apply'+key(id), POST(body));
      K.closeSheet();
      toast({text: 'Statement lines imported as evidence. Nothing was posted or matched.'});
      K.openBankRecon(id, account.id);
    } catch (e) { busy = false; draw(); toast({text:e.message,err:true}); }
  };

  refresh();
}

K.openBankRecon = async function(id, selectedAccount) {
  try {
    const accounts = (await api('cashbank/accounts'+key(id))).items || [];
    const usable = accounts.filter(row => !row.archived_at);
    if (!usable.length) {
      // QP3: guide instead of a dead-end error toast.
      const ledgerName = (await api('ledger/'+encodeURIComponent(id))).ledger.name;
      const empty = sheet('Bank reconciliation', ledgerName,
        '<div class="qp-empty-state"><h3>Add a cash or bank account first</h3>'+
        '<p class="muted">Reconciliation compares a bank statement with one cash or bank account of this register. '+
        'Set up the account once (for example HBL or Cash box); nothing in your entries changes.</p></div>',
        '<button type="button" class="btn" data-close>Close</button>'+
        '<button type="button" class="btn primary" id="bankReconSetup">Set up cash/bank account</button>');
      $('#bankReconSetup', empty).onclick = () => { K.closeSheet && K.closeSheet(true); K.openCashBank(id); };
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

    const exactCounts = new Map();
    const matchKey = row => `${row.direction}:${row.amount}`;
    for (const row of (report.book_lines || [])){
      if (!row.cleared){
        const key = matchKey(row);
        exactCounts.set(key, (exactCounts.get(key) || 0) + 1);
      }
    }
    const statementRows = (report.statement_lines || []).map(row =>
      '<li class="qp-br-line-item"><div><strong>'+esc(K.fdate(row.statement_date))+' · '+esc(row.description)+'</strong>'
      +'<div class="faint">'+esc(row.reference || row.statement_ref || '—')+' · '+esc(dirText(row.direction))
      +(row.needs_review ? ' · Needs review' : '')+'</div></div>'
      +'<div class="qp-br-actions"><span>'+esc(moneyText(row.amount))+(row.cleared ? ' · Cleared' : ' · Uncleared')+'</span>'
      +(row.cleared
        ? '<button type="button" class="btn sm" data-reverse="'+esc(row.match_id)+'">Reverse clearing</button>'
        : (exactCounts.get(matchKey(row)) === 1 ? '<span class="tag">One exact match</span>' : '')
          +'<button type="button" class="btn sm primary" data-clear="'+esc(row.id)+'">Clear</button>'
          +'<button type="button" class="btn sm" data-archive="'+esc(row.id)+'">Archive</button>')+'</div></li>').join('');

    const body = '<p class="muted">A statement line is external evidence. Clearing never posts to the books or changes a register expense; a transfer is never silently reconciled.</p>'
      +'<div class="field"><label for="brAccount">Cash/bank account</label>'
      +'<select class="input" id="brAccount">'+accountOptions+'</select>'
      +(report.needs_review ? '<div class="hint">This account needs review in the accounting workspace before lines can be cleared.</div>' : '')+'</div>'
      +summaryHtml
      +((report.orphan_matches || []).length ? '<div class="hint" role="status"><b>'+report.orphan_matches.length+' cleared line'+(report.orphan_matches.length === 1 ? '' : 's')+' no longer match a book posting.</b> The entry behind '+(report.orphan_matches.length === 1 ? 'it was' : 'them was')+' changed or deleted after clearing. Use Reverse clearing on '+(report.orphan_matches.length === 1 ? 'that line' : 'those lines')+'.</div>' : '')
      +'<h3>Bank statement lines</h3>'
      +(statementRows ? '<ul class="qp-payable-entries">'+statementRows+'</ul>' : '<p>No statement lines recorded for this account.</p>')
      +errorBox();
    const list = sheet('Bank Reconciliation', ledger.name, body,
      '<button type="button" class="btn" data-close>Close</button>'
      +'<button type="button" class="btn" id="brImportFile">Import statement file</button>'
      +'<button type="button" class="btn primary" id="brImport">Record statement lines</button>');
    $('#brAccount', list).onchange = event => K.openBankRecon(id, event.target.value);
    $('#brImport', list).onclick = () => importStatement(id, ledger, account).catch(error => toast({text:error.message,err:true}));
    $('#brImportFile', list).onclick = () => importStatementFile(id, ledger, account).catch(error => toast({text:error.message,err:true}));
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
