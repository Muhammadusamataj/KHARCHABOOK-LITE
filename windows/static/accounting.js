/* Accounting workspace: Chart of Accounts, account/party ledgers and reviewed mappings.
   Extends the existing Quiet Precision shell without replacing registers or receipts. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
(function(){
'use strict';
const K = window.KB;
if (!K) return;
const {$, $$, esc, money, api, openSheet, closeSheet, toast, today, nf, fdateShort} = K;
const POST = body => ({method:'POST', body:JSON.stringify(body)});
const op = () => crypto.randomUUID().replaceAll('-', '');
const SECTIONS = [
  ['summary','Summary'], ['accounts','Chart of Accounts'], ['opening','Opening Balances'], ['account-ledger','Account Ledger'],
  ['trial-balance','Trial Balance'], ['profit-loss','Profit & Loss'], ['balance-sheet','Balance Sheet'], ['project-report','Project Report'], ['journal-correction','Journal Corrections'],
  ['inventory','Stock Count'], ['payroll','Payroll'], ['parties','Party Master'], ['party-ledger','Party Ledger'], ['review','Mapping Review'], ['audit-log','Audit Log']
];
// The same sections, grouped by who uses them: the owner's daily view first,
// read-only reports next, and the accountant's setup and correction tools last.
const SECTION_GROUPS = [
  ['Daily', ['summary','inventory','payroll']],
  ['Reports', ['profit-loss','balance-sheet','project-report','trial-balance','account-ledger','party-ledger']],
  ['For your accountant', ['accounts','opening','parties','review','journal-correction','audit-log']]
];
const SOURCE_LABELS = {expense:'Register entry', bill:'Payable bill', settlement:'Payment',
  settlement_unlink:'Corrected link', advance:'Advance', bill_correction:'Bill correction',
  opening_balance:'Reviewed opening balance', opening_balance_reversal:'Opening balance correction',
  invoice:'Customer invoice', invoice_correction:'Invoice correction', invoice_repost:'Invoice repost',
  receipt:'Customer receipt', receipt_unlink:'Corrected receipt link',
  credit:'Customer credit note', credit_reversal:'Credit note reversal',
  cash_bank_transfer:'Cash/bank transfer', cash_bank_transfer_reversal:'Cash/bank transfer reversal',
  journal_reversal:'Reviewed journal reversal'};
const KIND_LABELS = {bill:'Bill', payment:'Payment', refund:'Refund', advance:'Advance',
  advance_reversal:'Advance returned', invoice:'Invoice', receipt:'Receipt',
  credit:'Credit note', credit_reversal:'Credit reversed',
  cash_bank_transfer:'Transfer', cash_bank_transfer_reversal:'Transfer reversed',
  journal_reversal:'Reviewed journal reversal'};
// Plain-language names for the two review accounts (stored names and codes stay unchanged).
const PLAIN_NAMES = {'9100':'Paid from: not set yet', '9200':'Category not checked yet'};
function acctName(code, name){ return PLAIN_NAMES[code] || name; }
const SECTION_HELP = {
  'summary':'Your money in simple words. Start here.',
  'accounts':'The list of "boxes" your money is sorted into (cash, material, labour…). Codes never change.',
  'opening':'How much money or debt an account had before you started using Diwan-e-Hisaab.',
  'account-ledger':'Every entry in one account, with a running balance, like a bank statement.',
  'trial-balance':'A check that both sides of every entry add up. "Balanced" only means debits equal credits; it does not prove every entry is complete or in the right account. Clear the review items and have an accountant check before relying on these figures.',
  'profit-loss':'Money earned minus running costs for a period. Plot purchases are not costs; they stay as property.',
  'balance-sheet':'What you own (cash, plot, advances) and what you owe, on a date.',
  'project-report':'Income and costs for one register (one plot or project).',
  'journal-correction':'Undo an accountant entry safely: the app adds an opposite entry and keeps the original.',
  'inventory':'Simple stock count for a register: material in, used, and left. No costing and no accounting posting.',
  'payroll':'Simple payroll: monthly salary, payment, and advance/loan deduction. No attendance, overtime, or tax.',
  'parties':'People and shops you pay or get money from, kept as one record each.',
  'party-ledger':'Everything with one person or shop: bills, payments, advances.',
  'review':'Tell the app which account each of your categories belongs to. Usually one click.',
  'audit-log':'A read-only record of changes already saved (who/what/when). It does not change anything.'
};
let stateCache = null;
let journalRows = [];
let currentState = {accounts:[], parties:[], mappings:[], party_mappings:[], opening_balances:[]};

function qs(params){
  return new URLSearchParams(Object.entries(params).filter(([,v]) => v !== '' && v !== null && v !== undefined)).toString();
}
function moneyText(value){ return value == null ? '—' : money(value); }
function chip(text, tone){
  return '<span class="ac-chip ' + esc(tone || 'neutral') + '">' + esc(text) + '</span>';
}
async function accountingState(force){
  if (force || !stateCache) stateCache = await api('accounting/state');
  currentState = stateCache;
  return stateCache;
}
K.accountingState = accountingState;

function postingAccounts(list, {includeInactive=false, allowGrouping=false}={}){
  return (list || []).filter(a => (includeInactive || a.active) && (allowGrouping || !a.grouping));
}
function accountOptions(list, selected='', placeholder='Choose an account', opts={}){
  const rows = postingAccounts(list, opts);
  return '<option value="">' + esc(placeholder) + '</option>' + rows.map(a =>
    '<option value="' + esc(a.id) + '"' + (a.id === selected ? ' selected' : '') + '>' +
    esc(a.code + ' · ' + acctName(a.code, a.name) + (a.active ? '' : ' · inactive')) + '</option>').join('');
}
function partyOptions(list, selected='', placeholder='Choose a party', includeInactive=true){
  const rows = (list || []).filter(p => includeInactive || p.active);
  return '<option value="">' + esc(placeholder) + '</option>' + rows.map(p =>
    '<option value="' + esc(p.id) + '"' + (p.id === selected ? ' selected' : '') + '>' +
    esc(p.code + ' · ' + p.name + (p.active ? '' : ' · inactive')) + '</option>').join('');
}
K.accountingAccountOptions = accountOptions;
K.accountingPartyOptions = partyOptions;

function openSection(section, id, extra){
  const params = {view:'accounting', section};
  if (id) params.id = id;
  Object.assign(params, extra || {});
  history.pushState({}, '', '?' + qs(params));
  K.render();
}
K.openAccounting = openSection;

function emptyState(message, action){
  return '<div class="ac-empty"><span>' + K.I.info + '</span><p>' + esc(message) + '</p>' +
    (action || '') + '</div>';
}
function tableWrap(head, body, label){
  return '<div class="tbl-wrap"><table class="tbl ac-table" aria-label="' + esc(label) + '"><thead><tr>' + head +
    '</tr></thead><tbody>' + body + '</tbody></table></div>';
}
function summaryCards(cards){
  return '<div class="ac-summary">' + cards.map(([label,value,note]) =>
    '<div class="ac-summary-card"><span>' + esc(label) + '</span><strong>' + esc(value) + '</strong>' +
    (note ? '<small>' + esc(note) + '</small>' : '') + '</div>').join('') + '</div>';
}
function filterBar(inner){
  return '<form class="toolbar ac-filters" id="acFilters">' + inner +
    '<button type="submit" class="btn primary" id="acApply">Apply</button>' +
    '<button type="button" class="btn" id="acReset">Reset</button></form>';
}
function bindFilterBar(section, extra){
  const form = $('#acFilters');
  if (!form) return;
  form.onsubmit = event => {
    event.preventDefault();
    const details = {from:$('#acFrom')?.value || '', to:$('#acTo')?.value || ''};
    if ($('#acAsOf')) details.as_of = $('#acAsOf').value;
    if ($('#acAccount')) details.id = $('#acAccount').value;
    if ($('#acParty')) details.id = $('#acParty').value;
    if ($('#acLedger')) details.ledger = $('#acLedger').value;
    if ($('#acKind')) details.kind = $('#acKind').value;
    if ($('#acAction')) details.action = $('#acAction').value;
    if ($('#acEntity')) details.entity = $('#acEntity').value;
    if ($('#acQ')) details.q = $('#acQ').value;
    if ($('#acReview')) details.review = $('#acReview').checked ? '1' : '';
    if (section === 'trial-balance') details.register = new URLSearchParams(location.search).get('register') || '';
    openSection(section, details.id, {...extra, ...Object.fromEntries(Object.entries(details).filter(([k]) => k !== 'id'))});
  };
  $('#acReset').onclick = () => openSection(section, '', {});
  document.querySelectorAll('[data-ac-reset]').forEach(b => b.onclick = () => openSection(section, '', {}));
}
function registerOptions(selected=''){
  return '<option value="">All registers</option>' + (K.S.ledgers || []).map(l =>
    '<option value="' + esc(l.id) + '"' + (l.id === selected ? ' selected' : '') + '>' + esc(l.name) + '</option>').join('');
}
function dateFilters(from, to){
  return '<div class="field ac-date"><label for="acFrom">From</label><input class="input" type="date" id="acFrom" value="' + esc(from || '') + '"></div>' +
    '<div class="field ac-date"><label for="acTo">To</label><input class="input" type="date" id="acTo" value="' + esc(to || '') + '"></div>';
}

async function viewAccounting(route){
  if (K.info.remote) return '<div class="qp-accounting-page"><div class="page-head"><div>' +
    '<div class="qp-accounting-overline">BOOKS / ACCOUNTING</div><h1 class="title">Accounts<span class="qp-title-accent">.</span></h1>' +
    '<div class="subtitle">Chart of Accounts and ledgers stay on the host computer.</div></div></div>' +
    emptyState('Ask the person at the host computer to open Accounts. Phone access remains read-only for these books.') + '</div>';
  if (!(K.S.ledgers || []).length) { try { await K.loadLedgers(); } catch(e){} }
  const params = new URLSearchParams(location.search);
  const section = SECTIONS.some(s => s[0] === params.get('section')) ? params.get('section') : 'summary';
  const state = await accountingState();
  currentState = state;
  const body = section === 'summary' ? await summaryHtml(params)
    : section === 'account-ledger' ? await accountLedgerHtml(route, params, state)
    : section === 'trial-balance' ? await trialBalanceHtml(params)
    : section === 'profit-loss' ? await profitLossHtml(params)
    : section === 'balance-sheet' ? await balanceSheetHtml(params)
    : section === 'project-report' ? await projectReportHtml(params)
    : section === 'journal-correction' ? await journalCorrectionHtml(params)
    : section === 'inventory' ? await inventoryHtml(params)
    : section === 'payroll' ? await payrollHtml()
    : section === 'audit-log' ? await auditLogHtml(params)
    : section === 'party-ledger' ? await partyLedgerHtml(route, params, state)
    : section === 'parties' ? partiesHtml(state)
    : section === 'review' ? reviewHtml(state)
    : section === 'opening' ? openingHtml(state)
    : accountsHtml(state);
  const sectionActions = K.info.remote ? chip('Host computer only','warn')
    : ['accounts','opening','parties'].includes(section)
      ? '<button class="btn" data-ac-section="review">Mapping Review</button>' +
        '<button class="btn primary" data-ac-new="' + (section === 'parties' ? 'party' : section === 'opening' ? 'opening' : 'account') + '">' +
        (section === 'parties' ? 'New party' : section === 'opening' ? 'Review opening balance' : 'New account') + '</button>'
      : '';
  const tabGroups = SECTION_GROUPS.map(([title, keys]) => {
    const groupId = 'acg-' + keys[0];
    const tabs = keys.map(key => {
      const label = (SECTIONS.find(s => s[0] === key) || [key, key])[1];
      return '<button type="button" role="tab" data-ac-section="' + key + '"' + (key === section ? ' aria-selected="true"' : '') +
        '>' + esc(label) + '</button>';
    }).join('');
    if (title === 'Daily') {
      return '<div class="ac-tabgroup"><span class="ac-tabgroup-title" id="' + groupId + '">' + esc(title) + '</span>' +
        '<div class="ac-tabs" role="tablist" aria-labelledby="' + groupId + '">' + tabs + '</div></div>';
    }
    const group = title === 'Reports' ? 'reports' : 'accountant';
    return '<details class="ac-tabgroup ac-tabgroup-disclosure" data-ac-group="' + group + '"' +
      (keys.includes(section) ? ' open' : '') + '><summary class="ac-tabgroup-title" id="' + groupId + '">' +
      esc(title) + '<span class="ac-tabgroup-count">' + keys.length + '</span></summary>' +
      '<div class="ac-tabs" role="tablist" aria-labelledby="' + groupId + '">' + tabs + '</div></details>';
  }).join('');
  return '<div class="qp-accounting-page' + (section === 'trial-balance' ? ' qp-trial-balance' : '') + (section === 'profit-loss' ? ' qp-profit-loss' : '') + (section === 'balance-sheet' ? ' qp-balance-sheet' : '') + (section === 'project-report' ? ' qp-project-report' : '') + (section === 'journal-correction' ? ' qp-journal-correction' : '') + (section === 'audit-log' ? ' qp-audit-log' : '') + '" data-ac-page="' + esc(section) + '">' +
    '<div class="page-head qp-accounting-heading"><div><div class="qp-accounting-overline">BOOKS / ACCOUNTING</div>' +
    '<h1 class="title">Accounts<span class="qp-title-accent">.</span></h1>' +
    '<div class="subtitle">Stable accounts, reviewed parties and ledgers that keep every original voucher visible.</div></div>' +
    (sectionActions ? '<div class="actions">' + sectionActions + '</div>' : '') + '</div>' +
    '<nav class="ac-tabgroups" aria-label="Accounting sections">' + tabGroups + '</nav>' + '<p class="ac-help">' + esc(SECTION_HELP[section] || '') + '</p>' +
    '<section class="ac-body" aria-label="' + esc(SECTIONS.find(s => s[0] === section)[1]) + '">' + body + '</section></div>';
}

viewAccounting.after = () => {
  const page = $('.qp-accounting-page');
  const section = page?.dataset.acPage;
  $$('[data-ac-section]', page).forEach(button => button.onclick = () => {
    const extra = {};
    if (button.dataset.acLedgerId) extra.ledger = button.dataset.acLedgerId;
    openSection(button.dataset.acSection, button.dataset.acId || '', extra);
  });
  $$('[data-ac-new]', page).forEach(button => button.onclick = () => {
    if (button.dataset.acNew === 'party') partySheet(null, currentState);
    else if (button.dataset.acNew === 'opening') openingSheet(null, currentState);
    else accountSheet(null, currentState);
  });
  bindFilterBar(section === 'summary' ? 'summary' : section === 'account-ledger' ? 'account-ledger' : section === 'party-ledger' ? 'party-ledger' : section === 'trial-balance' ? 'trial-balance' : section === 'profit-loss' ? 'profit-loss' : section === 'balance-sheet' ? 'balance-sheet' : section === 'project-report' ? 'project-report' : section === 'journal-correction' ? 'journal-correction' : section === 'audit-log' ? 'audit-log' : 'accounts');
  bindAccountingActions();
};
K.views.accounting = viewAccounting;

function accountsHtml(state){
  const rows = state.accounts.map(a =>
    '<tr><td data-label="Code"><b>' + esc(a.code) + '</b></td>' +
    '<td data-label="Account">' + (a.grouping ? '<b>' : '') + esc(acctName(a.code, a.name)) + (a.grouping ? '</b>' : '') +
    (a.parent_name ? '<small>' + esc(a.parent_name) + '</small>' : '') + '</td>' +
    '<td data-label="Type">' + esc(a.account_type) + '</td>' +
    '<td data-label="Normal">' + esc(a.normal_balance) + '</td>' +
    '<td data-label="Role">' + chip(a.grouping ? 'Group' : 'Posting', a.grouping ? 'group' : 'post') + '</td>' +
    '<td data-label="Status">' + chip(a.active ? 'Active' : 'Inactive', a.active ? 'good' : 'warn') + '</td>' +
    '<td data-label="Actions"><div class="actions">' +
    '<button type="button" class="btn sm" data-ac-account="' + esc(a.id) + '">Ledger</button>' +
    (a.grouping ? '' : '<button type="button" class="btn sm" data-ac-opening-for="' + esc(a.id) + '">Opening</button>') +
    '<button type="button" class="btn sm" data-ac-edit-account="' + esc(a.id) + '">Edit</button></div></td></tr>').join('');
  return '<div class="ac-intro"><div><span class="ac-eyebrow">CHART OF ACCOUNTS</span>' +
    '<h2>Every account has a stable identity.</h2><p>Codes are assigned once and never reused. Rename an account without moving its history; deactivate it instead of deleting a referenced account.</p></div>' +
    '<div class="ac-count">' + nf.format(state.accounts.length) + '<span>accounts</span></div></div>' +
    tableWrap('<th>Code</th><th>Account</th><th>Type</th><th>Normal</th><th>Role</th><th>Status</th><th>Actions</th>',
      rows, 'Chart of Accounts');
}

function openingHtml(state){
  const rows = (state.opening_balances || []).map(row =>
    '<tr><td data-label="Account"><b>' + esc(row.account_code) + '</b> · ' + esc(row.account_name) + '</td>' +
    '<td data-label="As of">' + esc(fdateShort(row.effective_date)) + '</td>' +
    '<td data-label="Side">' + chip(row.side === 'debit' ? 'Debit' : 'Credit', row.side === 'debit' ? 'post' : 'group') + '</td>' +
    '<td data-label="Amount"><b>' + moneyText(row.amount) + '</b></td>' +
    '<td data-label="Review">' + esc(row.note || 'Reviewed opening balance') +
    (row.reviewed_at ? '<small>' + esc(row.reviewed_at.slice(0,10)) + '</small>' : '') + '</td>' +
    '<td data-label="Revision">' + esc('#' + row.revision) + '</td>' +
    '<td data-label="Action"><button type="button" class="btn sm" data-ac-edit-opening="' + esc(row.id) + '">Correct</button></td></tr>').join('');
  return '<div class="ac-intro"><div><span class="ac-eyebrow">OPENING BALANCES</span>' +
    '<h2>Opening balances are reviewed, never guessed.</h2><p>Each saved balance posts one balanced journal against a visible reconciliation counterpart. A correction reverses the earlier review instead of overwriting it.</p></div>' +
    '<div class="ac-count">' + nf.format((state.opening_balances || []).length) + '<span>reviewed</span></div></div>' +
    '<div class="ac-card"><h3>Reviewed balances <span>' + nf.format((state.opening_balances || []).length) + '</span></h3>' +
    tableWrap('<th>Account</th><th>As of</th><th>Side</th><th>Amount</th><th>Review note</th><th>Revision</th><th>Action</th>',
      rows || '<tr><td colspan="7">No reviewed opening balances yet. Choose an account and record the amount the owner has confirmed.</td></tr>',
      'Reviewed opening balances') + '</div>' +
    '<p class="faint ac-footnote">No cash, capital or balancing entry is inferred from register totals. The counterpart account exists only to keep each reviewed posting visible and balanced.</p>';
}

function partiesHtml(state){
  const rows = state.parties.map(p =>
    '<tr><td data-label="Code"><b>' + esc(p.code) + '</b></td>' +
    '<td data-label="Party">' + esc(p.name) + (p.market ? '<small>' + esc(p.market) + '</small>' : '') + '</td>' +
    '<td data-label="Type">' + esc(p.kind) + '</td>' +
    '<td data-label="Contact">' + esc([p.contact,p.mobile].filter(Boolean).join(' · ') || '—') + '</td>' +
    '<td data-label="Status">' + chip(p.active ? 'Active' : 'Inactive', p.active ? 'good' : 'warn') + '</td>' +
    '<td data-label="Actions"><div class="actions">' +
    '<button type="button" class="btn sm" data-ac-party="' + esc(p.id) + '">Ledger</button>' +
    '<button type="button" class="btn sm" data-ac-edit-party="' + esc(p.id) + '">Edit</button></div></td></tr>').join('');
  return '<div class="ac-intro"><div><span class="ac-eyebrow">PARTY MASTER</span>' +
    '<h2>One reviewed identity per party.</h2><p>Same-name entries are only proposals. A party is attached to a bill or payment after a person reviews the free-text name.</p></div>' +
    '<div class="ac-count">' + nf.format(state.parties.length) + '<span>parties</span></div></div>' +
    tableWrap('<th>Code</th><th>Party</th><th>Type</th><th>Contact</th><th>Status</th><th>Actions</th>',
      rows || '<tr><td colspan="6">No parties yet. Add one, or review a proposed name on the Mapping Review tab.</td></tr>',
      'Party master');
}

function reviewHtml(state){
  const accounts = postingAccounts(state.accounts);
  const accountRows = state.mappings.map((m,index) =>
    '<tr><td data-label="Source">' + esc(m.category || 'Unclassified') +
    (m.subcategory ? '<small>' + esc(m.subcategory) + '</small>' : '') +
    (m.plot_acquisition ? '<small>Plot acquisition</small>' : '') + '</td>' +
    '<td data-label="Register">' + esc(m.scope) + '</td>' +
    '<td data-label="Entries">' + nf.format(m.count) + '</td>' +
    '<td data-label="Suggested">' + esc(m.account_name) + '</td>' +
    '<td data-label="Status">' + chip(m.status, m.status === 'reviewed' ? 'good' : 'warn') + '</td>' +
    '<td data-label="Review"><select class="input ac-inline" data-ac-map-account="' + index + '">' +
    accountOptions(accounts, m.account_id, 'Choose posting account') + '</select></td>' +
    '<td data-label="Action"><button type="button" class="btn sm primary" data-ac-save-map="' + index + '">Save</button></td></tr>').join('');
  const partyRows = state.party_mappings.map((m,index) =>
    '<tr><td data-label="Saved name">' + esc(m.source_value) + '</td>' +
    '<td data-label="Status">' + chip(m.status, m.status === 'reviewed' ? 'good' : 'warn') + '</td>' +
    '<td data-label="Review"><select class="input ac-inline" data-ac-map-party="' + index + '">' +
    partyOptions(state.parties, m.party_id, 'Choose one party', false) + '</select></td>' +
    '<td data-label="Action"><button type="button" class="btn sm primary" data-ac-save-party="' + index + '">Save</button></td></tr>').join('');
  return '<div class="ac-intro"><div><span class="ac-eyebrow">REVIEW QUEUE</span>' +
    '<h2>Nothing is posted from a guess.</h2><p>Category proposals and same-name party matches stay unresolved until saved here. Reviewed choices never rewrite the original entry.</p></div></div>' +
    '<div class="ac-card"><h3>Category classification <span>' + nf.format(state.mappings.length) + '</span></h3>' +
    tableWrap('<th>Saved category</th><th>Register type</th><th>Entries</th><th>Suggested account</th><th>Status</th><th>Posting account</th><th>Action</th>',
      accountRows || '<tr><td colspan="7">No historical categories to review yet.</td></tr>', 'Category mapping review') + '</div>' +
    '<div class="ac-card"><h3>Free-text party names <span>' + nf.format(state.party_mappings.length) + '</span></h3>' +
    tableWrap('<th>Saved name</th><th>Status</th><th>Party master record</th><th>Action</th>',
      partyRows || '<tr><td colspan="4">No saved party names are waiting for review.</td></tr>', 'Party mapping review') + '</div>';
}

async function accountLedgerHtml(route, params, state){
  const accountId = params.get('id') || postingAccounts(state.accounts, {includeInactive:true, allowGrouping:true})[0]?.id || '';
  const filters = {account_id:accountId, from:params.get('from') || '', to:params.get('to') || '',
                   ledger_id:params.get('ledger') || ''};
  const data = accountId ? await api('accounting/ledger?' + qs(filters)) : {opening:0, rows:[], totals:{debit:0,credit:0}, closing:0};
  const register = id => (K.S.ledgers || []).find(l => l.id === id)?.name || '';
  const rows = data.rows.map(row =>
    '<tr><td data-label="Date">' + esc(fdateShort(row.date)) + '</td>' +
    '<td data-label="Voucher">' + (row.source_kind === 'expense'
      ? '<button type="button" class="link" data-ac-entry="' + esc(row.source_id) + '" data-ac-ledger="' + esc(row.ledger_id) + '">' + esc(row.reference) + '</button>'
      : (row.source_kind === 'bill' || row.source_kind === 'settlement'
        ? '<button type="button" class="link" data-ac-payables="' + esc(row.ledger_id) + '">' + esc(row.reference) + '</button>'
        : esc(row.reference))) + '</td>' +
    '<td data-label="Details">' + esc(row.description) +
    (row.party ? '<small>' + esc(row.party) + '</small>' : '') + '</td>' +
    '<td data-label="Register">' + esc(row.ledger || register(row.ledger_id)) + '</td>' +
    '<td data-label="Source">' + esc(SOURCE_LABELS[row.source_kind] || row.source_kind) +
    (row.posted ? '' : '<small>Derived, not posted</small>') + '</td>' +
    '<td class="r" data-label="Debit">' + (row.debit ? money(row.debit) : '—') + '</td>' +
    '<td class="r" data-label="Credit">' + (row.credit ? money(row.credit) : '—') + '</td>' +
    '<td class="r" data-label="Balance"><b>' + money(row.running) + '</b></td>' +
    '<td data-label="Receipt">' + (row.source_kind === 'expense'
      ? '<button type="button" class="btn sm" data-ac-receipt="' + esc(row.source_id) + '">View</button>' : '—') + '</td></tr>').join('');
  return '<div class="ac-intro"><div><span class="ac-eyebrow">ACCOUNT LEDGER</span>' +
    '<h2>' + esc((data.account || {}).name || 'Choose an account') + '</h2>' +
    '<p>Brought forward, every voucher and a running balance. Grouping accounts can be opened too, but only posting accounts receive entries.</p></div>' +
    '<div class="actions"><button type="button" class="btn" data-ac-export="xlsx">Excel</button>' +
    '<button type="button" class="btn" data-ac-export="pdf">PDF</button></div></div>' +
    summaryCards([['Opening', moneyText(data.opening), 'brought forward'],
      ['Debit', moneyText(data.totals.debit), 'this period'],
      ['Credit', moneyText(data.totals.credit), 'this period'],
      ['Closing', moneyText(data.closing), data.review_required ? data.review_required + ' need review' : 'reconciled view']]) +
    filterBar('<div class="field ac-wide"><label for="acAccount">Account</label><select class="input" id="acAccount">' +
      accountOptions(state.accounts, accountId, 'Choose any account', {includeInactive:true, allowGrouping:true}) + '</select></div>' +
      dateFilters(filters.from, filters.to) +
      '<div class="field"><label for="acLedger">Register</label><select class="input" id="acLedger">' +
      registerOptions(filters.ledger_id) + '</select></div>') +
    tableWrap('<th>Date</th><th>Voucher</th><th>Details</th><th>Register</th><th>Source</th><th class="r">Debit</th><th class="r">Credit</th><th class="r">Balance</th><th>Receipt</th>',
      rows || '<tr><td colspan="9">No entries for this account and period. The account still keeps its opening balance.</td></tr>',
      'Account ledger') +
    '<p class="faint ac-footnote">' + nf.format(data.unposted || 0) + ' rows are derived from historical register entries and are not posted journals. Nothing here invents a cash or balancing entry.</p>';
}

async function partyLedgerHtml(route, params, state){
  const partyId = params.get('id') || state.parties.find(p => p.active)?.id || '';
  const filters = {party_id:partyId, from:params.get('from') || '', to:params.get('to') || '',
                   ledger_id:params.get('ledger') || ''};
  const data = partyId ? await api('accounting/party-ledger?' + qs(filters)) : {opening:0, rows:[], closing:0, unresolved:0};
  const kind = params.get('kind') || '';
  const rows = data.rows.filter(row => !kind || row.kind === kind).map(row =>
    '<tr><td data-label="Date">' + esc(fdateShort(row.date)) + '</td>' +
    '<td data-label="Voucher">' + esc(row.reference) + '</td>' +
    '<td data-label="Type">' + chip(KIND_LABELS[row.kind] || row.kind, row.kind === 'bill' ? 'group' : row.kind.includes('reversal') ? 'warn' : 'post') + '</td>' +
    '<td data-label="Details">' + esc(row.description) + '</td>' +
    '<td data-label="Register">' + esc(row.ledger || '—') + '</td>' +
    '<td data-label="Accounts">' + esc(row.accounts || 'Unresolved') + '</td>' +
    '<td class="r" data-label="Amount">' + money(row.amount) + '</td>' +
    '<td class="r" data-label="Balance"><b>' + money(row.running) + '</b></td>' +
    '<td data-label="Status">' + chip(row.status, row.status === 'reviewed' ? 'good' : 'warn') + '</td></tr>').join('');
  return '<div class="ac-intro"><div><span class="ac-eyebrow">PARTY LEDGER</span>' +
    '<h2>' + esc((data.party || {}).name || 'Choose a party') + '</h2>' +
    '<p>Bills increase what is owed; payments, refunds and advances reduce or return it. Each row keeps its register and posting-account breakdown.</p></div>' +
    '<div class="actions"><button type="button" class="btn" data-ac-export-party="xlsx">Excel</button>' +
    '<button type="button" class="btn" data-ac-export-party="pdf">PDF</button>' +
    '<button type="button" class="btn primary" data-ac-advance="1">Record advance</button></div></div>' +
    summaryCards([['Opening', moneyText(data.opening), 'brought forward'],
      ['Rows', nf.format(data.rows.length), 'in this period'],
      ['Unresolved', nf.format(data.unresolved), 'need review'],
      ['Balance', moneyText(data.closing), 'outstanding after period']]) +
    filterBar('<div class="field ac-wide"><label for="acParty">Party</label><select class="input" id="acParty">' +
      partyOptions(state.parties, partyId, 'Choose a party') + '</select></div>' +
      dateFilters(filters.from, filters.to) +
      '<div class="field"><label for="acLedger">Register</label><select class="input" id="acLedger">' +
      registerOptions(filters.ledger_id) + '</select></div>' +
      '<div class="field"><label for="acKind">Type</label><select class="input" id="acKind">' +
      '<option value=""' + (kind ? '' : ' selected') + '>All types</option>' +
      ['bill','payment','refund','advance','advance_reversal'].map(k =>
        '<option value="' + k + '"' + (k === kind ? ' selected' : '') + '>' + esc(KIND_LABELS[k]) + '</option>').join('') +
      '</select></div>') +
    tableWrap('<th>Date</th><th>Voucher</th><th>Type</th><th>Details</th><th>Register</th><th>Accounts</th><th class="r">Amount</th><th class="r">Balance</th><th>Status</th>',
      rows || '<tr><td colspan="9">No bills, payments or advances match this party and period.</td></tr>',
      'Party ledger') +
    '<p class="faint ac-footnote">A bill is an invoice liability. A payment is a separate booked event; opening a ledger never counts either twice.</p>';
}

async function trialBalanceHtml(params){
  const from = params.get('from') || '', to = params.get('to') || '';
  const withRegister = params.get('register') !== '0';
  const data = await api('accounting/trial-balance?' + qs({from, to, register: withRegister ? '1' : ''}));
  const rows = data.rows.map(row =>
    '<tr><td data-label="Account"><b>' + esc(row.code) + '</b> · ' + esc(acctName(row.code, row.name)) +
    (row.register_lines ? '<small>' + nf.format(row.register_lines) + ' from register entries</small>' : '') + '</td>' +
    '<td data-label="Type">' + esc(row.account_type) + '</td>' +
    '<td data-label="Normal">' + esc(row.normal_balance) + '</td>' +
    '<td class="r" data-label="Debit">' + (row.debit ? money(row.debit) : '—') + '</td>' +
    '<td class="r" data-label="Credit">' + (row.credit ? money(row.credit) : '—') + '</td>' +
    '<td class="r" data-label="Balance"><b>' + money(row.balance) + '</b></td>' +
    '<td class="r" data-label="Lines">' + nf.format(row.lines) + '</td>' +
    '<td data-label="Review">' + (row.needs_review ? chip(row.needs_review + ' to review','warn') : chip('clear','good')) + '</td></tr>').join('');
  const status = data.balanced ? chip('Balanced','good') : chip('Difference ' + money(data.totals.difference),'warn');
  const totalRow = '<tr class="ac-tb-total"><td data-label="Total"><b>Total</b></td>' +
    '<td></td><td></td>' +
    '<td class="r" data-label="Debit"><b>' + money(data.totals.debit) + '</b></td>' +
    '<td class="r" data-label="Credit"><b>' + money(data.totals.credit) + '</b></td>' +
    '<td class="r" data-label="Balance"><b>' + money(data.totals.debit - data.totals.credit) + '</b></td>' +
    '<td class="r" data-label="Lines">' + nf.format(data.postings) + '</td>' +
    '<td>' + status + '</td></tr>';
  const toggle = '<div class="seg ac-tb-toggle" role="group" aria-label="What to include">' +
    '<button type="button" data-ac-tb-register="1" aria-pressed="' + withRegister + '">With register entries</button>' +
    '<button type="button" data-ac-tb-register="0" aria-pressed="' + !withRegister + '">Journals only</button></div>';
  return '<div class="ac-intro"><div><span class="ac-eyebrow">TRIAL BALANCE</span>' +
    '<h2>Debits equal credits' + (withRegister ? ', including your register entries.' : ', straight from the journals.') + '</h2>' +
    '<p>' + (withRegister
      ? 'Each register entry is counted once as a matching debit and credit, together with balanced journal lines. Nothing here posts or changes an entry.'
      : 'Only balanced journal lines (bills, payments, invoices, transfers) are summed. Ordinary register entries are not journals, so they are left out here.') +
    '</p>' + toggle + '</div>' +
    '<div class="ac-count">' + nf.format(data.postings + (withRegister ? (data.register_lines || 0) / 2 : 0)) +
      '<span>' + (withRegister ? 'postings + entries' : 'postings') + '</span></div></div>' +
    summaryCards([['Debit', moneyText(data.totals.debit), withRegister ? 'journals + register' : 'journal source'],
      ['Credit', moneyText(data.totals.credit), withRegister ? 'journals + register' : 'journal source'],
      ['Difference', moneyText(data.totals.difference), data.balanced ? 'balanced' : 'investigate'],
      ['Needs review', nf.format(data.review_required), 'lines']]) +
    filterBar(dateFilters(from, to)) +
    tableWrap('<th>Account</th><th>Type</th><th>Normal</th><th class="r">Debit</th><th class="r">Credit</th><th class="r">Balance</th><th class="r">Lines</th><th>Review</th>',
      rows + totalRow, 'Trial balance') +
    '<p class="faint ac-footnote">Historical bills and payments appear through their reviewed journals. ' +
    nf.format(data.review_required) + ' journal lines came from ambiguous classifications and still need review; they remain visible and counted once.</p>';
}

async function profitLossHtml(params){
  const from = params.get('from') || '', to = params.get('to') || '';
  const data = await api('accounting/profit-loss?' + qs({from, to}));
  const line = row => '<tr><td data-label="Account"><b>' + esc(row.code) + '</b> · ' + esc(row.name) + '</td>' +
    '<td class="r" data-label="Amount">' + money(row.amount) + '</td>' +
    '<td class="r" data-label="Lines">' + nf.format(row.lines) + '</td>' +
    '<td data-label="Review">' + (row.needs_review ? chip(row.needs_review + ' to review','warn') : chip('clear','good')) + '</td></tr>';
  const revenueRows = data.revenue.map(line).join('') || '<tr><td colspan="4">' + emptyState('No revenue posted for this period.') + '</td></tr>';
  const expenseRows = data.expenses.map(line).join('') || '<tr><td colspan="4">' + emptyState('No reviewed expenses for this period.') + '</td></tr>';
  const head = '<th>Account</th><th class="r">Amount</th><th class="r">Lines</th><th>Review</th>';
  const net = data.totals.net;
  const netTone = net > 0 ? 'good' : net < 0 ? 'warn' : 'neutral';
  const reviewNote = data.review_required || data.unclassified_lines
    ? '<p class="faint ac-footnote">' + nf.format(data.review_required) + ' posted income/expense line(s) still need review. ' +
      nf.format(data.unclassified_lines) + ' ambiguous register line(s) worth ' + money(data.unclassified) +
      ' stay in a review account and are not counted as expenses until classified.</p>' : '';
  return '<div class="ac-intro"><div><span class="ac-eyebrow">PROFIT &amp; LOSS</span>' +
    '<h2>What the books earned and spent, straight from the ledgers.</h2>' +
    '<p>Revenue comes from posted income journals. Expenses come from reviewed expense classifications and posted bills. ' +
    'No cash, capital or balancing figure is inferred from register totals, and nothing here posts or changes a journal.</p></div></div>' +
    summaryCards([['Revenue', moneyText(data.totals.revenue), 'income journals'],
      ['Expenses', moneyText(data.totals.expenses), 'reviewed ledger rows'],
      ['Net', moneyText(net), net > 0 ? 'profit' : net < 0 ? 'loss' : 'break even'],
      ['Needs review', nf.format(data.review_required + data.unclassified_lines), 'lines']]) +
    filterBar(dateFilters(from, to)) +
    '<div class="qp-pl-section"><h3 class="qp-pl-head">Revenue</h3>' + tableWrap(head, revenueRows, 'Revenue') + '</div>' +
    '<div class="qp-pl-section"><h3 class="qp-pl-head">Expenses</h3>' + tableWrap(head, expenseRows, 'Expenses') + '</div>' +
    '<div class="qp-pl-net">' + chip('NET ' + (net >= 0 ? 'PROFIT' : 'LOSS'), netTone) +
    '<b>' + money(net) + '</b><span>= revenue ' + money(data.totals.revenue) + ' − expenses ' + money(data.totals.expenses) + '</span></div>' +
    reviewNote +
    '<p class="faint ac-footnote">Every figure reconciles line for line with its account ledger. ' +
    nf.format(data.posted_lines) + ' posted and ' + nf.format(data.derived_lines) + ' derived ledger rows were read for this period.</p>';
}

async function balanceSheetHtml(params){
  const asOf = params.get('as_of') || '';
  const data = await api('accounting/balance-sheet?' + qs({as_of:asOf}));
  const row = r => '<tr><td data-label="Account"><b>' + esc(r.code) + '</b> · ' + esc(r.name) +
    (r.review ? ' ' + chip('review','warn') : '') + '</td>' +
    '<td class="r" data-label="Debit">' + nf.format(r.debit) + '</td>' +
    '<td class="r" data-label="Credit">' + nf.format(r.credit) + '</td>' +
    '<td class="r" data-label="Balance">' + money(r.balance) + '</td></tr>';
  const head = '<th>Account</th><th class="r">Debit</th><th class="r">Credit</th><th class="r">Balance</th>';
  const section = (title, rows, empty) =>
    '<div class="qp-bs-section"><h3 class="qp-bs-head">' + title + '</h3>' +
    tableWrap(head, rows.map(row).join('') || '<tr><td colspan="4">' + emptyState(empty) + '</td></tr>', title) + '</div>';
  const equityRows = data.equity.slice();
  if (data.totals.retained_earnings) equityRows.push({code:'RE', name:'Retained earnings (income − expenses)',
    debit:0, credit:0, balance:data.totals.retained_earnings, review:false});
  const t = data.totals;
  const review = data.review;
  const notes = [];
  if (review.needs_review) notes.push(nf.format(review.needs_review) + ' line(s) still need review.');
  if (review.unresolved_classification) notes.push(nf.format(review.unresolved_classification) +
    ' sits in an unreviewed classification and is disclosed, never guessed as an expense.');
  if (review.unresolved_source) notes.push('An unresolved payment counterpart of ' + money(review.unresolved_source) +
    ' is shown within assets.');
  return '<div class="ac-intro"><div><span class="ac-eyebrow">BALANCE SHEET</span>' +
    '<h2>What the books own and owe, straight from the ledgers.</h2>' +
    '<p>Assets, liabilities and equity are read from the same reviewed account-ledger source as the P&L. ' +
    'The equation holds because every posted journal and reviewed row balances — no plug, cash, capital or ' +
    'balancing figure is inferred from register totals. Nothing here posts or changes a journal.</p></div></div>' +
    summaryCards([['Assets', moneyText(t.assets), 'what the books own'],
      ['Liabilities', moneyText(t.liabilities), 'what the books owe'],
      ['Equity', moneyText(t.equity), 'capital + retained'],
      ['Difference', moneyText(t.difference), t.difference === 0 ? 'balanced' : 'investigate']]) +
    filterBar('<label class="ac-inline">As of<input type="date" id="acAsOf" value="' + esc(asOf) + '"></label>') +
    section('Assets', data.assets, 'No asset balances for this date.') +
    section('Liabilities', data.liabilities, 'No liability balances for this date.') +
    section('Equity', equityRows, 'No equity balances for this date.') +
    '<div class="qp-bs-net">' + chip(t.difference === 0 ? 'BALANCED' : 'OUT OF BALANCE', t.difference === 0 ? 'good' : 'warn') +
    '<b>Assets ' + money(t.assets) + ' = Liabilities ' + money(t.liabilities) + ' + Equity ' + money(t.equity) + '</b></div>' +
    (notes.length ? '<p class="faint ac-footnote">' + notes.join(' ') + '</p>' : '') +
    '<p class="faint ac-footnote">' + nf.format(review.posted_lines) + ' posted and ' +
    nf.format(review.derived_lines) + ' derived ledger rows were read as of this date.</p>';
}

async function projectReportHtml(params){
  const ledgers = K.S.ledgers || [];
  const selected = params.get('ledger') || (ledgers[0] && ledgers[0].id) || '';
  const from = params.get('from') || '', to = params.get('to') || '';
  if (!selected) return '<div class="ac-intro"><div><span class="ac-eyebrow">PROJECT REPORT</span>' +
    '<h2>One project, straight from the ledgers.</h2></div></div>' +
    emptyState('Add a register first, then open its project report.');
  const data = await api('accounting/project-report?' + qs({ledger:selected, from, to}));
  const line = r => '<tr><td data-label="Account"><b>' + esc(r.code) + '</b> · ' + esc(r.name) + '</td>' +
    '<td class="r" data-label="Amount">' + money(r.amount) + '</td>' +
    '<td class="r" data-label="Lines">' + nf.format(r.lines) + '</td>' +
    '<td data-label="Review">' + (r.needs_review ? chip(r.needs_review + ' to review','warn') : chip('clear','good')) + '</td></tr>';
  const head = '<th>Account</th><th class="r">Amount</th><th class="r">Lines</th><th>Review</th>';
  const block = (title, rows, empty) =>
    '<div class="qp-pr-section"><h3 class="qp-pr-head">' + title + '</h3>' +
    tableWrap(head, rows.map(line).join('') || '<tr><td colspan="4">' + emptyState(empty) + '</td></tr>', title) + '</div>';
  const t = data.totals;
  const notes = [];
  if (data.review_required) notes.push(nf.format(data.review_required) + ' line(s) still need review.');
  if (data.unclassified) notes.push(money(data.unclassified) + ' sits in an unreviewed classification and is disclosed, never guessed as an expense.');
  const hb = data.head_budgets || {};
  const hbRows = (hb.items || []).map(h => {
    const tone = h.over ? 'bad' : h.near ? 'warn' : 'good';
    const pct = h.percent == null ? '—' : (nf.format(h.percent) + '%');
    const leftLabel = h.over ? ('Over by ' + money(h.spent - h.budget)) : money(h.left);
    return '<tr><td data-label="Head"><b>' + esc(h.code || '') + '</b> · ' + esc(h.name || '') + '</td>' +
      '<td class="r" data-label="Budget">' + money(h.budget) + '</td>' +
      '<td class="r" data-label="Spent"><b>' + money(h.spent) + '</b></td>' +
      '<td class="r ac-budget-left ' + tone + '" data-label="Left">' + esc(leftLabel) + '</td>' +
      '<td class="r ac-budget-pct ' + tone + '" data-label="%">' + esc(pct) + '</td></tr>';
  }).join('');
  const hbPeriod = (hb.from || hb.to) ? '<p class="faint ac-footnote">Budget and spent shown for ' + esc([hb.from, hb.to].filter(Boolean).join(' to ')) + '.</p>' : '';
  const hbBlock = hb.set_count ? '<div class="qp-pr-section"><h3 class="qp-pr-head">Budget vs actual (by head)</h3>' +
    tableWrap('<th>Head</th><th class="r">Budget</th><th class="r">Spent</th><th class="r">Left</th><th class="r">%</th>',
      hbRows || '<tr><td colspan="5">' + emptyState('No head budgets set for this period.') + '</td></tr>', 'Budget vs actual by head') +
    hbPeriod + '</div>' : '';
  return '<div class="ac-intro"><div><span class="ac-eyebrow">PROJECT REPORT</span>' +
    '<h2><span translate="no">' + esc(data.project.name) + '</span> — income, expenses and advances.</h2>' +
    '<p>Scoped to this register from the same reviewed account-ledger rows the P&L and balance sheet use, so every figure reconciles with ' +
    'the project account ledger. No cash, capital or balancing figure is inferred from register totals, and nothing here posts or changes a journal.</p></div></div>' +
    summaryCards([['Income', moneyText(t.income), 'invoices less credits'],
      ['Expenses', moneyText(t.expenses), 'reviewed ledger rows'],
      ['Net', moneyText(t.net), t.net > 0 ? 'surplus' : t.net < 0 ? 'deficit' : 'break even'],
      ['Advances', moneyText(t.advances), 'outstanding']]) +
    filterBar('<div class="field"><label for="acLedger">Project register</label><select class="input" id="acLedger">' +
      registerOptions(selected) + '</select></div>' + dateFilters(from, to)) +
    hbBlock +
    block('Income', data.income, 'No income posted for this project.') +
    block('Expenses', data.expenses, 'No reviewed expenses for this project.') +
    block('Contractor advances (outstanding)', data.advances, 'No outstanding advances for this project.') +
    (notes.length ? '<p class="faint ac-footnote">' + notes.join(' ') + '</p>' : '') +
    '<p class="faint ac-footnote">' + nf.format(data.posted_lines) + ' posted and ' +
    nf.format(data.derived_lines) + ' derived ledger rows were read for this project.</p>';
}

async function journalCorrectionHtml(params){
  const ledgerId = params.get('ledger') || '', from = params.get('from') || '', to = params.get('to') || '';
  const kind = params.get('kind') || '', review = params.get('review') || '';
  const data = await api('accounting/journals?' + qs({ledger:ledgerId, from, to, kind, review}));
  journalRows = data.journals;
  const label = k => SOURCE_LABELS[k] || (k || '').replaceAll('_', ' ');
  const line = r => '<tr><td data-label="Account">' + (r.code ? '<b>' + esc(r.code) + '</b> · ' : '') + esc(r.name) + '</td>' +
    '<td class="r" data-label="Debit">' + (r.debit ? money(r.debit) : '—') + '</td>' +
    '<td class="r" data-label="Credit">' + (r.credit ? money(r.credit) : '—') + '</td>' +
    '<td data-label="Narration">' + esc(r.narration) + '</td></tr>';
  const jrow = j => {
    const canReverse = !j.is_reversal && !j.corrected;
    const lines = '<div class="tbl-wrap"><table class="tbl ac-table" aria-label="Journal lines"><thead><tr>' +
      '<th>Account</th><th class="r">Debit</th><th class="r">Credit</th><th>Narration</th></tr></thead><tbody>' +
      j.lines.map(line).join('') + '</tbody></table></div>';
    return '<div class="qp-jc-journal' + (j.corrected ? ' qp-jc-corrected' : '') + '">' +
      '<div class="qp-jc-head"><div><span class="ac-eyebrow">' + esc(label(j.source_kind)) + '</span>' +
      '<h3>' + esc(j.description || label(j.source_kind)) + '</h3>' +
      '<p class="faint">' + esc(j.date) + (j.ledger ? ' · ' + esc(j.ledger) : '') +
      (j.party ? ' · ' + esc(j.party) : '') + '</p></div>' +
      '<div class="qp-jc-side">' +
      (j.balanced ? chip('Balanced','good') : chip('Unbalanced','warn')) +
      (j.needs_review ? chip('Needs review','warn') : '') +
      (j.is_reversal ? chip('Reversal','neutral') : '') +
      (j.corrected ? chip('Corrected','neutral') : '') +
      (K.info.remote ? '' : '<button type="button" class="btn" data-ac-reverse="' + esc(j.id) + '"' +
        (canReverse ? '' : ' disabled') + '>Reverse</button>') +
      '</div></div>' + lines + '</div>';
  };
  const rows = data.journals.map(jrow).join('') ||
    '<div class="ac-empty"><p>No posted journals match these filters.</p></div>';
  return '<div class="ac-intro"><div><span class="ac-eyebrow">JOURNAL CORRECTIONS</span>' +
    '<h2>Every posted journal, exactly as booked.</h2>' +
    '<p>These are the real journal lines behind the ledgers. A correction posts one compensating reversal with every debit and credit swapped, ' +
    'marked for review. The original journal is never rewritten, and no figure is inferred or invented. Ledgers reconcile because both versions stay visible.</p></div>' +
    '<div class="ac-count">' + nf.format(data.count) + '<span>journals</span></div></div>' +
    summaryCards([['Journals', nf.format(data.count), data.from || data.to ? 'filtered' : 'all posted'],
      ['Needs review', nf.format(data.review_required), 'journal lines'],
      ['Unbalanced', nf.format(data.unbalanced), 'must stay zero'],
      ['Reversals', nf.format(data.journals.filter(j => j.is_reversal).length), 'compensating']]) +
    filterBar('<div class="field"><label for="acLedger">Register</label><select class="input" id="acLedger">' +
      registerOptions(ledgerId) + '</select></div>' + dateFilters(from, to) +
      '<div class="field"><label for="acKind">Source</label><select class="input" id="acKind">' +
      '<option value="">All sources</option>' +
      Object.keys(SOURCE_LABELS).map(k => '<option value="' + esc(k) + '"' + (k === kind ? ' selected' : '') + '>' +
        esc(label(k)) + '</option>').join('') + '</select></div>' +
      '<label class="check"><input type="checkbox" id="acReview"' + (review ? ' checked' : '') + '> Needs review only</label>') +
    rows +
    '<p class="faint ac-footnote">Only balanced journals can be reversed; a journal already corrected, or a reversal itself, cannot be reversed again. ' +
    'Reversals carry their own operation ID and cannot double-post on retry.</p>';
}

function journalReverseSheet(journal){
  const id = journal.id;
  const form = openSheet('<div class="sheet qp-accounting-sheet" role="dialog" aria-modal="true" aria-labelledby="jcTitle">' +
    '<div class="sheet-head"><div><h2 id="jcTitle">Reverse this journal</h2>' +
    '<p class="muted">' + esc(journal.date) + ' · ' + esc(journal.description || journal.source_kind) + '</p></div>' +
    '<button type="button" class="icon-btn" data-close aria-label="Close">' + K.I.x + '</button></div>' +
    '<div class="sheet-body" tabindex="0"><form id="jcForm">' +
    '<p class="hint">A compensating journal will post every line below with its debit and credit swapped, marked for review. ' +
    'The original journal stays visible and unchanged; both cancel in the ledger.</p>' +
    '<div class="tbl-wrap"><table class="tbl ac-table" aria-label="Reversal preview"><thead><tr>' +
    '<th>Account</th><th class="r">Debit</th><th class="r">Credit</th></tr></thead><tbody>' +
    journal.lines.map(r => '<tr><td>' + (r.code ? '<b>' + esc(r.code) + '</b> · ' : '') + esc(r.name) + '</td>' +
      '<td class="r">' + money(r.credit) + '</td><td class="r">' + money(r.debit) + '</td></tr>').join('') +
    '</tbody></table></div>' +
    '<div class="field"><label for="jcReason">Review reason</label><input class="input" id="jcReason" maxlength="200" required placeholder="Why this journal is being reversed"></div>' +
    '<p id="jcError" class="err" role="alert" tabindex="-1"></p></form></div>' +
    '<div class="sheet-foot"><button type="button" class="btn" data-close>Cancel</button>' +
    '<button type="submit" class="btn primary" form="jcForm">Post reviewed reversal</button></div></div>');
  const F = id2 => $('#' + id2, form);
  $('#jcForm', form).onsubmit = async event => {
    event.preventDefault();
    const submit = $('[type=submit]', form); submit.disabled = true; F('jcError').textContent = '';
    try {
      await api('accounting/journals/reverse', POST({op_id:op(), journal_id:id, reason:F('jcReason').value.trim()}));
      toast({text:'Reviewed reversal posted; original journal unchanged'});
      closeSheet(); K.render();
    } catch(e){ F('jcError').textContent = e.message; F('jcError').focus(); submit.disabled = false; }
  };
  F('jcReason').focus();
}

function auditActionChip(action){
  const a = String(action || '').toLowerCase();
  const kind = a === 'delete' || a === 'reversal' || a === 'reverse' ? 'warn' : a === 'create' || a === 'restore' ? 'good' : 'neutral';
  return chip(action || 'event', kind);
}

function auditSourceLabel(source){
  if (!source) return '—';
  if (String(source).indexOf('phone:') === 0) return 'Phone ' + source.slice(6, 14);
  if (source === 'desktop') return 'This computer';
  if (source === 'recovery') return 'Recovery';
  return source;
}

async function inventoryHtml(params){
  const ledger = params.get('ledger') || '';
  const ledgers = (K.S.ledgers && K.S.ledgers.length) ? K.S.ledgers : ((await api('summary'))?.ledgers || []);
  const lid = ledger || (ledgers[0] && ledgers[0].id) || '';
  if (!lid) return '<div class="qp-empty card"><div class="qp-empty-title">No register found</div><div class="qp-empty-copy">Create a register first, then track stock here.</div></div>';
  const data = await api('inventory?ledger=' + encodeURIComponent(lid));
  const items = data.items || [];
  const rows = items.map(it => {
    const moves = (it.moves || []).map(m => `<tr><td>${esc(m.date||'')}</td><td>${esc(m.kind==='in'?'In':m.kind==='used'?'Used':'Adjust')}</td><td>${esc(String(m.qty))}</td><td>${esc(m.note||'')}</td><td>${m.link_missing && !m.expense_id ? '<span class="chip warn" title="The register entry linked to this movement was deleted. The stock movement is kept.">Linked entry deleted</span>' : esc(m.expense_id||'')}</td></tr>`).join('');
    return `<details class="card" style="margin:10px 0;padding:12px"><summary style="cursor:pointer"><b>${esc(it.name||'Item')}</b> ${it.unit?'<span class="muted">('+esc(it.unit)+')</span>':''} — <span class="chip">In ${esc(String(it.in_qty||0))}</span> <span class="chip">Used ${esc(String(it.used_qty||0))}</span> <span class="chip ${Number(it.left_qty||0)<0?'warn':''}">Left ${esc(String(it.left_qty||0))}</span></summary>
      <div style="margin-top:10px"><div class="muted" style="margin-bottom:6px">Movements</div>
      <div class="table-wrap"><table><thead><tr><th>Date</th><th>Type</th><th>Qty</th><th>Note</th><th>Linked entry</th></tr></thead><tbody>${moves || '<tr><td colspan="5" class="muted">No movements yet.</td></tr>'}</tbody></table></div>
      <div class="actions" style="margin-top:10px"><button class="btn sm" data-inv-add-move="${esc(it.id)}" data-kind="in">+ In</button><button class="btn sm" data-inv-add-move="${esc(it.id)}" data-kind="used">+ Used</button><button class="btn sm" data-inv-add-move="${esc(it.id)}" data-kind="adjust">+ Adjust</button><button class="btn sm danger" data-inv-del-item="${esc(it.id)}">Delete item</button></div></div></details>`;
  }).join('');
  const ledgerOpts = ledgers.map(l => `<option value="${esc(l.id)}"${l.id===lid?' selected':''}>${esc(l.name||'Register')}</option>`).join('');
  const loadWarn = data.load_error ? '<div class="card warn" role="alert" style="padding:12px;margin-bottom:10px"><b>Saved stock for this register could not be read.</b> Nothing was changed or deleted. Editing is blocked here until the data is restored from a backup.</div>' : '';
  return loadWarn + `${ledgers.find(l=>l.id===lid)?.type==='plot' && K.stockButton ? K.stockButton(lid) : ''}<div class="card" style="padding:14px"><div class="row" style="gap:10px;align-items:end;flex-wrap:wrap">
    <div class="field" style="min-width:220px"><label for="invLedger">Register</label><select class="input" id="invLedger">${ledgerOpts}</select></div>
    <div class="field" style="min-width:220px"><label for="invNewName">New item name</label><input class="input" id="invNewName" placeholder="e.g. Cement"></div>
    <div class="field" style="min-width:140px"><label for="invNewUnit">Unit</label><input class="input" id="invNewUnit" placeholder="bags"></div>
    <button class="btn primary" id="invAddItem">Add item</button>
  </div><div class="muted" style="margin-top:8px">Simple stock count only. No costing, no accounting posting. Linked entry ID is optional.</div></div>
  <div id="invList">${rows || '<div class="qp-empty card"><div class="qp-empty-title">No stock items yet</div><div class="qp-empty-copy">Add an item to start tracking in, used, and left.</div></div>'}</div>
  <script type="application/json" id="invData">${JSON.stringify(data).replace(/</g, '\\u003c')}</script>`;
}

async function auditLogHtml(params){
  const ledger = params.get('ledger') || params.get('ledger_id') || '';
  const from = params.get('from') || '';
  const to = params.get('to') || '';
  const action = params.get('action') || '';
  const entity = params.get('entity') || '';
  const q = params.get('q') || '';
  const before = params.get('before') || '';
  const data = await api('accounting/audit-log?' + qs({ledger, from, to, action, entity, q, before, limit: 200}));
  const items = data.items || [];
  const rows = items.map(h =>
    '<tr>' +
    '<td data-label="When"><b>' + esc((h.at || '').slice(0, 16).replace('T', ' ')) + '</b></td>' +
    '<td data-label="What">' + esc(h.summary || '') + '</td>' +
    '<td data-label="Action">' + auditActionChip(h.action) + '</td>' +
    '<td data-label="Record">' + esc(h.entity || '—') + (h.entity_id ? '<small>' + esc(String(h.entity_id).slice(0, 12)) + '</small>' : '') + '</td>' +
    '<td data-label="Register">' + esc(h.ledger_name || '—') + '</td>' +
    '<td data-label="Source">' + esc(auditSourceLabel(h.source)) + '</td>' +
    '</tr>'
  ).join('');
  const actionOptions = ['<option value="">All actions</option>'].concat((data.actions || []).map(a =>
    '<option value="' + esc(a) + '"' + (a === action ? ' selected' : '') + '>' + esc(a) + '</option>')).join('');
  const entityOptions = ['<option value="">All records</option>'].concat((data.entities || []).map(e =>
    '<option value="' + esc(e) + '"' + (e === entity ? ' selected' : '') + '>' + esc(e) + '</option>')).join('');
  const more = data.next_before ? '<div class="actions" style="margin-top:12px"><button type="button" class="btn" id="acAuditMore" data-before="' + esc(String(data.next_before)) + '">Show earlier</button></div>' : '';
  const filters = filterBar(
    '<div class="field"><label for="acLedger">Register</label><select class="input" id="acLedger">' + registerOptions(ledger) + '</select></div>' +
    dateFilters(from, to) +
    '<div class="field"><label for="acAction">Action</label><select class="input" id="acAction">' + actionOptions + '</select></div>' +
    '<div class="field"><label for="acEntity">Record</label><select class="input" id="acEntity">' + entityOptions + '</select></div>' +
    '<div class="field"><label for="acQ">Search</label><input class="input" id="acQ" type="search" value="' + esc(q) + '" placeholder="Summary, action, source"></div>'
  );
  const body = (items.length
    ? tableWrap('<th>When</th><th>What</th><th>Action</th><th>Record</th><th>Register</th><th>Source</th>', rows, 'Audit log')
    : emptyState('No activity found for these filters.', '<button type="button" class="btn sm" data-ac-reset>Clear filters</button>')) + more;
  return '<div class="ac-intro"><div><span class="ac-eyebrow">AUDIT LOG</span>' +
    '<h2>Read-only activity record.</h2>' +
    '<p>Shows changes already recorded in History. Nothing here can be edited, posted, or deleted; corrections still happen from the normal screens.</p></div>' +
    '<div class="ac-count">' + nf.format(data.count || items.length) + '<span>events</span></div></div>' +
    filters +
    '<div class="ac-card">' + body + '</div>' +
    '<p class="faint ac-footnote">This is a read-only view of existing recorded history. It does not create or change any entry.</p>';
}

async function summaryHtml(params){
  params = params || new URLSearchParams(location.search);
  const from = params.get('from') || '';
  const to = params.get('to') || '';
  const s = await api('accounting/summary?' + qs({from, to}));
  const ok = s.reconciles;
  const periodNote = (s.period && (s.period.from || s.period.to))
    ? '<p class="faint ac-footnote">Budget and spent shown for ' + esc([s.period.from, s.period.to].filter(Boolean).join(' to ')) + '. Registers and totals above still include all entries.</p>'
    : '';
  const health = '<div class="ac-card ac-health' + (ok ? ' ok' : ' warn') + '">' +
    '<h3>' + (ok ? '✓ Everything adds up' : 'Totals do not match — please check') + '</h3>' +
    '<p>Your registers total <b>' + money(s.register_total) + '</b> across ' + nf.format(s.entries) + ' entries. ' +
    (ok ? 'Every entry is counted exactly once below.' : 'Counted below: ' + money(s.counted_total) + ' (difference ' + money(s.difference) + ').') + '</p>' +
    (s.checks.length ? '<ul class="ac-checks">' + s.checks.map(c =>
      '<li class="' + esc((c.key === 'budget_over' || c.key === 'budget_near') ? 'ac-check-' + c.key : '') + '"><div><b>' + esc(c.title) + '</b><small>' + esc(c.detail) + '</small></div><div class="actions">' +
      (c.key === 'categories'
        ? '<button type="button" class="btn primary sm" data-ac-approve-all>Use suggested accounts</button>' +
          '<button type="button" class="btn sm" data-ac-section="review">Check one by one</button>'
        : c.key === 'money_negative'
        ? '<button type="button" class="btn primary sm" data-ac-opening-for="' + esc(c.account_id) + '">Enter starting balance</button>'
        : (c.key === 'budget_over' || c.key === 'budget_near')
        ? '<button type="button" class="btn sm" data-ac-section="project-report" data-ac-ledger-id="' + esc(c.ledger_id || '') + '">Open project report</button>'
        : c.key === 'recurring_due'
        ? '<button type="button" class="btn primary sm" data-ac-recurring-post="' + esc(c.recurring_id || '') + '" data-ac-recurring-period="' + esc(c.period || '') + '" data-ac-recurring-label="' + esc(c.title || 'Post this month?') + '">Post this month</button>' +
          '<button type="button" class="btn sm" data-ac-recurring-skip="' + esc(c.recurring_id || '') + '" data-ac-recurring-period="' + esc(c.period || '') + '">Skip this month</button>'
        : '') + '</div>' +
      (c.key === 'paid_from' && (c.registers || []).length ? '<div class="ac-paid-registers">' + c.registers.map(r =>
        '<label class="ac-paid-row"><span>' + esc(r.name) + '</span><select class="input" data-ac-paid-register="' + esc(r.id) + '">' +
        '<option value="">Choose…</option>' + s.paid_from_options.map(o => '<option value="' + esc(o.id) + '">' + esc(o.name) + '</option>').join('') +
        '</select></label>').join('') + '<button type="button" class="btn primary sm" data-ac-paid-save>Save</button></div>' : '') +
      ((c.key === 'paid_from' && s.paid_from_entries && s.paid_from_entries.length)
        ? '<div class="ac-paid-review"><button type="button" class="btn sm" data-ac-paid-review>Check one by one</button>' +
          '<span class="faint">' + nf.format(s.paid_from_unknown) + ' to check</span></div>' : '') +
      '</li>').join('') + '</ul>'
      : '<p class="faint">Nothing needs your attention right now.</p>') + '</div>';
  const cards = summaryCards([
    ['Total spent', money(s.register_total), nf.format(s.entries) + ' register entries'],
    ['Running costs', money(s.spending_total), 'shown in Profit & Loss'],
    ['Plot / property bought', money(s.asset_total), 'kept as property, not a cost'],
    ['Not checked yet', money(s.unchecked_total), nf.format(s.unchecked_entries) + ' entries'],
    ['Owed to suppliers', money(s.owed_to_suppliers), nf.format(s.open_bills) + ' open bills'],
    ['Owed by customers', money(s.owed_by_customers), nf.format(s.open_invoices) + ' open invoices'],
    ['Money received', money(s.income_total), 'from invoices']]);
  const summaryLead = '<div class="ac-summary-lead' + (ok ? ' reconciled' : '') + '">' +
    (ok ? cards + health : health + cards) + '</div>';
  const regRows = s.registers.map(r => '<tr><td data-label="Register"><b>' + esc(r.name) + '</b><small>' +
    esc(r.type === 'plot' ? 'Plot' : 'General') + '</small></td><td class="r" data-label="Entries">' + nf.format(r.entries) +
    '</td><td class="r" data-label="Spent"><b>' + money(r.spent) + '</b></td></tr>').join('');
  const headRows = list => list.map(h => '<tr><td data-label="Head">' + esc(h.name) + '</td><td class="r" data-label="Entries">' +
    nf.format(h.entries) + '</td><td class="r" data-label="Amount"><b>' + money(h.amount) + '</b></td>' +
    '<td data-label="Details"><button type="button" class="btn sm" data-ac-account="' + esc(h.account_id) + '">See entries</button></td></tr>').join('');
  const budgetRows = list => list.map(h => {
    const tone = h.over ? 'bad' : h.near ? 'warn' : 'good';
    const pct = h.percent == null ? '—' : (nf.format(h.percent) + '%');
    const leftLabel = h.over ? ('Over by ' + money(h.spent - h.budget)) : money(h.left);
    return '<tr><td data-label="Head">' + esc(h.name) + (h.ledger_name ? '<small>' + esc(h.ledger_name) + '</small>' : '') + '</td>' +
      '<td class="r" data-label="Budget">' + money(h.budget) + '</td>' +
      '<td class="r" data-label="Spent"><b>' + money(h.spent) + '</b></td>' +
      '<td class="r ac-budget-left ' + tone + '" data-label="Left">' + esc(leftLabel) + '</td>' +
      '<td class="r ac-budget-pct ' + tone + '" data-label="%">' + esc(pct) + '</td></tr>';
  }).join('');
  const hbCard = (s.head_budgets && s.head_budgets.length)
    ? '<div class="ac-card"><h3>Budget vs actual (by head)</h3>' +
      tableWrap('<th>Head</th><th class="r">Budget</th><th class="r">Spent</th><th class="r">Left</th><th class="r">%</th>',
        budgetRows(s.head_budgets), 'Budget vs actual by head') + periodNote + '</div>'
    : '';
  const periodBar = filterBar(dateFilters(from, to));
  return '<div class="ac-intro"><div><span class="ac-eyebrow">SUMMARY</span>' +
    '<h2>Your money in simple words.</h2><p>Where the money went, what is still owed, and anything that needs a quick check. ' +
    'Reports and accountant tools are grouped above for when you need them.</p></div></div>' +
    periodBar +
    summaryLead +
    '<div class="ac-card"><h3>Spent per register</h3>' + tableWrap('<th>Register</th><th class="r">Entries</th><th class="r">Spent</th>',
      regRows || '<tr><td colspan="3">No registers yet.</td></tr>', 'Spent per register') + '</div>' +
    hbCard +
    '<div class="ac-card"><h3>Where the money went</h3>' + tableWrap('<th>Head</th><th class="r">Entries</th><th class="r">Amount</th><th>Details</th>',
      headRows(s.spending_heads) || '<tr><td colspan="4">' + (s.unchecked_entries ? 'Check your categories first, then the heads appear here.' : 'No spending yet.') + '</td></tr>',
      'Where the money went') + '</div>' +
    '<div class="ac-card"><h3>Cash &amp; bank</h3>' + tableWrap('<th>Account</th><th class="r">Balance</th><th>Paid from by default</th>',
      (s.money_accounts.length ? s.money_accounts.map(m => '<tr><td data-label="Account"><b>' + esc(m.name) + '</b></td>' +
        '<td class="r" data-label="Balance"><b>' + money(m.balance) + '</b></td><td data-label="Registers">' +
        esc(s.registers.filter(r => s.paid_from_defaults[r.id] === m.id).map(r => r.name).join(', ') || '—') + '</td></tr>').join('')
        : '<tr><td colspan="3">Not set yet. Choose which account each register is paid from (above), or pick it on an entry.</td></tr>'),
      'Cash and bank') +
      '<div class="ac-paid-change"><span class="faint">Change a register:</span> ' + s.registers.filter(r => r.entries).map(r =>
        '<label class="ac-paid-row"><span>' + esc(r.name) + '</span><select class="input" data-ac-paid-register="' + esc(r.id) + '">' +
        '<option value="">Not set</option>' + s.paid_from_options.map(o => '<option value="' + esc(o.id) + '"' +
        (s.paid_from_defaults[r.id] === o.id ? ' selected' : '') + '>' + esc(o.name) + '</option>').join('') + '</select></label>').join('') +
      '<button type="button" class="btn sm" data-ac-paid-save>Save</button></div></div>' +
    (s.asset_purchases.length ? '<div class="ac-card"><h3>Plot / property bought</h3>' + tableWrap('<th>Head</th><th class="r">Entries</th><th class="r">Amount</th><th>Details</th>',
      headRows(s.asset_purchases), 'Plot and property purchases') + '</div>' : '') +
    (s.pending_categories.length ? '<div class="ac-card"><h3>Categories to check <span>' + nf.format(s.pending_categories.length) + '</span></h3>' +
      tableWrap('<th>Category</th><th class="r">Entries</th><th>Suggested account</th>', s.pending_categories.map(p =>
        '<tr><td data-label="Category"><b>' + esc(p.category || '(no category)') + '</b>' + (p.subcategory ? ' / ' + esc(p.subcategory) : '') +
        '<small>' + esc(p.scope === 'plot' ? 'Plot register' : 'General register') + (p.plot_purchase ? ' · plot purchase' : '') + '</small></td>' +
        '<td class="r" data-label="Entries">' + nf.format(p.entries) + '</td>' +
        '<td data-label="Suggested">' + esc(p.suggested_account || 'Choose on Mapping Review') + '</td></tr>').join(''),
        'Categories to check') + '</div>' : '') +
    recurringSummaryCard(s.recurring, s.registers || []);
}

function paidFromReviewSheet(summary){
  const options = summary.paid_from_options || [];
  const entries = summary.paid_from_entries || [];
  const choosing = choice => options.map(o => '<option value="' + esc(o.id) + '"' +
    (o.id === choice ? ' selected' : '') + '>' + esc(o.name) + '</option>').join('');
  const rows = entries.map(e => {
    const label = e.description || e.voucher || e.id;
    const sub = [e.date, e.voucher && e.voucher !== e.id ? 'Voucher ' + e.voucher : '', e.ledger].filter(Boolean).join(' · ');
    return '<tr data-ac-pf-row="' + esc(e.id) + '"><td data-label="Entry"><b>' + esc(label) + '</b><small>' + esc(sub) +
      '</small></td><td class="r" data-label="Amount">' + money(e.amount) + '</td>' +
      '<td data-label="Paid from"><select class="input" data-ac-pf-pick="' + esc(e.id) + '">' +
      '<option value="">Not sure yet</option>' + choosing(e.choice) + '</select></td></tr>';
  }).join('');
  const more = summary.paid_from_unknown > entries.length
    ? '<p class="faint">Showing ' + nf.format(entries.length) + ' of ' + nf.format(summary.paid_from_unknown) +
      ' entries. Choose a register default above, or refresh after saving, to see the rest.</p>' : '';
  const form = openSheet('<div class="sheet qp-accounting-sheet" role="dialog" aria-modal="true" aria-labelledby="acPfTitle">' +
    '<div class="sheet-head"><div><h2 id="acPfTitle">Check paid from, one by one</h2>' +
    '<p class="muted">Only entries where the payment source is not known yet</p></div>' +
    '<button type="button" class="icon-btn" data-close aria-label="Close">' + K.I.x + '</button></div>' +
    '<div class="sheet-body" tabindex="0"><form id="acPfForm">' +
    '<p class="hint">Leave "Not sure yet" where you do not know. Pick Cash or a bank where you do. ' +
    'Nothing is guessed, and saved choices can be changed later from History.</p>' +
    '<div class="tbl-wrap"><table class="tbl ac-table"><thead><tr><th>Entry</th><th class="r">Amount</th><th>Paid from</th></tr></thead>' +
    '<tbody>' + rows + '</tbody></table></div>' + more +
    '<p id="acPfError" class="err" role="alert" tabindex="-1"></p></form></div>' +
    '<div class="sheet-foot"><button type="button" class="btn" data-close>Cancel</button>' +
    '<button type="submit" class="btn primary" form="acPfForm">Save checked entries</button></div></div>');
  $('#acPfForm', form).onsubmit = async event => {
    event.preventDefault();
    const picks = $$('[data-ac-pf-pick]', form);
    let byAccount = {}, cleared = 0;
    picks.forEach(sel => {
      if (sel.value) (byAccount[sel.value] = byAccount[sel.value] || []).push(sel.dataset.acPfPick);
      else cleared++;
    });
    const groups = Object.entries(byAccount);
    const submit = $('[type=submit]', form), err = $('#acPfError', form);
    err.textContent = '';
    if (!groups.length) {
      toast({text: 'Nothing to save — leave "Not sure yet" for unknown sources'});
      closeSheet(); return;
    }
    submit.disabled = true;
    try {
      let saved = 0;
      for (const [accountId, expenseIds] of groups) {
        await api('accounting/paid-from', POST({expense_ids: expenseIds, account_id: accountId}));
        saved += expenseIds.length;
      }
      toast({text: 'Saved ' + nf.format(saved) + ' entr' + (saved === 1 ? 'y' : 'ies') +
        '. ' + nf.format(cleared) + ' left for later.'});
      closeSheet(); K.render();
    } catch(e){ err.textContent = e.message; err.focus(); submit.disabled = false; }
  };
}

function recurringSummaryCard(rec, registers){
  const due = (rec && rec.due) || [];
  const escOpt = v => esc(String(v == null ? '' : v));
  const regOpts = (registers || []).map(r => '<option value="' + escOpt(r.id) + '">' + escOpt(r.name) + '</option>').join('');
  const dueRows = due.length ? due.map(item =>
    '<tr><td data-label="Name"><b>' + esc(item.name) + '</b><small>' + esc(item.period_label || item.period || '') + '</small></td>' +
    '<td data-label="Register">' + esc(item.ledger_name || '') + '</td>' +
    '<td class="r" data-label="Amount">' + money(item.amount) + '</td>' +
    '<td data-label="Action"><div class="actions">' +
      '<button type="button" class="btn primary sm" data-ac-recurring-post="' + esc(item.id) + '" data-ac-recurring-period="' + esc(item.period || '') + '" data-ac-recurring-label="' + esc('Post ' + item.name + ' for ' + (item.period_label || item.period || 'this month') + '?') + '">Post ' + esc(item.period_label || 'this month') + '</button> ' +
      '<button type="button" class="btn sm" data-ac-recurring-skip="' + esc(item.id) + '" data-ac-recurring-period="' + esc(item.period || '') + '">Skip this month</button>' +
    '</div><small class="faint">Posts only if you confirm. Undo from History if needed.</small></td></tr>').join('')
    : '<tr><td colspan="4">No recurring entries due this month.</td></tr>';
  return '<div class="ac-card" id="acRecurringCard"><h3>Recurring entries <span>' + nf.format(due.length) + ' due</span></h3>' +
    '<p class="faint">For things like rent or salary. The app reminds you here and on Overview, but never posts by itself.</p>' +
    tableWrap('<th>Name</th><th>Register</th><th class="r">Amount</th><th>Action</th>', dueRows, 'Recurring entries due') +
    '<div class="ac-recurring-manage"><button type="button" class="btn sm" id="acRecurringManage">Manage recurring entries</button>' +
    '<div id="acRecurringPanel" hidden>' +
      '<form id="acRecurringForm" class="ac-recurring-form">' +
        '<div class="grid2"><div class="field"><label for="recName">Name</label><input class="input" id="recName" maxlength="80" placeholder="e.g. Office rent" required></div>' +
        '<div class="field"><label for="recLedger">Register</label><select class="input" id="recLedger" required><option value="">Choose a register</option>' + regOpts + '</select></div></div>' +
        '<div class="grid2"><div class="field"><label for="recAmount">Amount</label><input class="input" id="recAmount" type="number" min="1" step="1" required></div>' +
        '<div class="field"><label for="recDay">Day of month (1-28)</label><input class="input" id="recDay" type="number" min="1" max="28" value="1" required></div></div>' +
        '<div class="field"><label for="recDesc">Description</label><input class="input" id="recDesc" maxlength="500" placeholder="What this entry is for" required></div>' +
        '<div class="field"><label for="recCat">Category (optional)</label><input class="input" id="recCat" maxlength="200" placeholder="e.g. Rent"></div>' +
        '<p class="faint">Saved as a reminder only. It posts a real entry only when you confirm “Post this month”.</p>' +
        '<div class="actions"><button type="submit" class="btn primary sm">Save recurring entry</button></div>' +
      '</form>' +
      '<div id="acRecurringList" class="ac-recurring-list faint">Loading…</div>' +
    '</div></div></div>';
}

async function approveSuggested(button){
  if (button.dataset.confirm !== '1') {
    button.dataset.confirm = '1';
    button.textContent = 'Confirm: use suggested accounts';
    return;
  }
  button.disabled = true;
  try {
    const s = await api('accounting/summary');
    let done = 0;
    for (const p of s.pending_categories) {
      if (!p.suggested_account_id) continue;
      await api('accounting/mappings/review', POST({op_id:op(), source_kind:p.source_kind, scope:p.scope,
        source_value:p.source_value, account_id:p.suggested_account_id}));
      done++;
    }
    toast({text: done + ' categor' + (done === 1 ? 'y' : 'ies') + ' checked'});
    await accountingState(true); K.render();
  } catch(e){ button.disabled = false; toast({text:e.message, err:true}); }
}

async function loadRecurringPanel(page){
  const box = $('#acRecurringList', page);
  if (!box) return;
  try {
    const st = await api('recurring');
    const items = st.items || [];
    if (!items.length) { box.innerHTML = '<p>No recurring entries saved yet.</p>'; return; }
    box.innerHTML = '<div class="tbl-wrap"><table class="tbl ac-table" aria-label="Saved recurring entries"><thead><tr><th>Name</th><th>Day</th><th class="r">Amount</th><th>Active</th><th></th></tr></thead><tbody>' +
      items.map(it => '<tr><td data-label="Name"><b>' + esc(it.name) + '</b><small>' + esc(it.description || '') + '</small></td>' +
        '<td data-label="Day">' + esc(String(it.day || 1)) + '</td>' +
        '<td class="r" data-label="Amount">' + money(it.amount) + '</td>' +
        '<td data-label="Active">' + (it.active ? 'Yes' : 'No') + '</td>' +
        '<td data-label="Action"><button type="button" class="btn sm" data-ac-recurring-toggle="' + esc(it.id) + '">' + (it.active ? 'Turn off' : 'Turn on') + '</button></td></tr>').join('') +
      '</tbody></table></div>';
    $$('[data-ac-recurring-toggle]', box).forEach(b => b.onclick = async () => {
      b.disabled = true;
      try {
        const cur = await api('recurring');
        const next = (cur.items || []).map(x => x.id === b.dataset.acRecurringToggle ? Object.assign({}, x, {active: !x.active}) : x);
        await api('recurring', POST({revision: cur.revision, items: next}));
        toast({text: 'Recurring entry updated.'});
        await loadRecurringPanel(page);
        K.render();
      } catch(e){ toast({text:e.message, err:true}); b.disabled = false; }
    });
  } catch(e){ box.textContent = e.message; }
}

function bindAccountingActions(){
  const page = $('.qp-accounting-page');
  if (!page) return;
  bindInventoryActions(page);
  bindPayrollActions(page);
  const auditMore = $('#acAuditMore', page);
  if (auditMore && !auditMore.dataset.bound) {
    auditMore.dataset.bound = '1';
    auditMore.onclick = () => openSection('audit-log', '', {
      ledger: $('#acLedger', page)?.value || '',
      from: $('#acFrom', page)?.value || '',
      to: $('#acTo', page)?.value || '',
      action: $('#acAction', page)?.value || '',
      entity: $('#acEntity', page)?.value || '',
      q: $('#acQ', page)?.value || '',
      before: auditMore.dataset.before || ''
    });
  }
  $$('[data-ac-recurring-post]', page).forEach(b => b.onclick = async () => {
    const label = b.dataset.acRecurringLabel || ('Post this month' + (b.dataset.acRecurringPeriod ? ' (' + b.dataset.acRecurringPeriod + ')' : '') + '?');
    if (b.dataset.confirm !== '1') { b.dataset.confirm = '1'; b.textContent = 'Confirm: ' + label; return; }
    b.disabled = true;
    try {
      const r = await api('recurring/post', POST({id: b.dataset.acRecurringPost, period: b.dataset.acRecurringPeriod || ''}));
      toast({text: (r.posted && r.posted.name ? r.posted.name : 'Recurring entry') + ' posted for ' + (r.posted && r.posted.period_label ? r.posted.period_label : 'this month') + '. Undo from History if needed.'});
      K.render();
    } catch(e){ b.disabled = false; b.dataset.confirm = ''; b.textContent = b.dataset.acRecurringLabel ? b.dataset.acRecurringLabel.replace(/\?$/,'') : 'Post this month'; toast({text:e.message, err:true}); }
  });
  $$('[data-ac-recurring-skip]', page).forEach(b => b.onclick = async () => {
    if (b.dataset.confirm !== '1') { b.dataset.confirm = '1'; b.textContent = 'Confirm: Skip this month'; return; }
    b.disabled = true;
    try {
      const r = await api('recurring/skip', POST({id: b.dataset.acRecurringSkip, period: b.dataset.acRecurringPeriod || ''}));
      toast({text: 'Skipped for ' + (r.skipped && r.skipped.period_label ? r.skipped.period_label : 'this month') + '.'});
      K.render();
    } catch(e){ b.disabled = false; b.dataset.confirm = ''; b.textContent = 'Skip this month'; toast({text:e.message, err:true}); }
  });
  const recManage = $('#acRecurringManage', page);
  if (recManage && !recManage.dataset.bound) {
    recManage.dataset.bound = '1';
    recManage.onclick = async () => {
      const panel = $('#acRecurringPanel', page);
      if (!panel) return;
      panel.hidden = !panel.hidden;
      if (!panel.hidden) await loadRecurringPanel(page);
    };
    const recForm = $('#acRecurringForm', page);
    if (recForm) recForm.onsubmit = async e => {
      e.preventDefault();
      const btn = $('[type=submit]', recForm); if (btn) btn.disabled = true;
      try {
        const st = await api('recurring');
        const items = (st.items || []).slice();
        items.push({
          name: ($('#recName', recForm).value || '').trim(),
          ledger_id: $('#recLedger', recForm).value,
          amount: Number($('#recAmount', recForm).value),
          day: Number($('#recDay', recForm).value),
          description: ($('#recDesc', recForm).value || '').trim(),
          category: (($('#recCat', recForm).value || '').trim() || 'Other'),
          active: true
        });
        await api('recurring', POST({revision: st.revision, items}));
        toast({text: 'Recurring entry saved. It will remind you, and post only if you confirm.'});
        recForm.reset();
        await loadRecurringPanel(page);
        K.render();
      } catch(err){ toast({text: err.message, err: true}); }
      finally { if (btn) btn.disabled = false; }
    };
  }
  const section = page.dataset.acSection;
  const state = currentState;
  $$('[data-ac-approve-all]', page).forEach(b => b.onclick = () => approveSuggested(b));
  $$('[data-ac-paid-save]', page).forEach(b => b.onclick = async () => {
    const box = b.parentElement;
    const picks = $$('[data-ac-paid-register]', box);
    b.disabled = true;
    try {
      let saved = 0;
      for (const sel of picks) {
        if (sel.dataset.original === undefined) sel.dataset.original = sel.querySelector('option[selected]')?.value || '';
        if (sel.value === sel.dataset.original) continue;
        await api('accounting/paid-from/default', POST({ledger_id:sel.dataset.acPaidRegister, account_id:sel.value}));
        saved++;
      }
      toast({text: saved ? 'Saved. New entries in these registers follow it automatically.' : 'Nothing changed'});
      K.render();
    } catch(e){ b.disabled = false; toast({text:e.message, err:true}); }
  });
  $$('[data-ac-paid-review]', page).forEach(b => b.onclick = () => {
    b.disabled = true;
    api('accounting/summary?' + qs({from:new URLSearchParams(location.search).get('from') || '',
      to:new URLSearchParams(location.search).get('to') || ''})).then(s => paidFromReviewSheet(s))
      .catch(e => toast({text:e.message, err:true})).finally(() => { b.disabled = false; });
  });
  $$('[data-ac-tb-register]', page).forEach(b => b.onclick = () => {
    const p = new URLSearchParams(location.search);
    openSection('trial-balance', null, {from:p.get('from') || '', to:p.get('to') || '', register:b.dataset.acTbRegister === '0' ? '0' : ''});
  });
  $$('[data-ac-account]', page).forEach(b => b.onclick = () => openSection('account-ledger', b.dataset.acAccount));
  $$('[data-ac-party]', page).forEach(b => b.onclick = () => openSection('party-ledger', b.dataset.acParty));
  $$('[data-ac-edit-account]', page).forEach(b => b.onclick = () =>
    accountSheet(state.accounts.find(a => a.id === b.dataset.acEditAccount), state));
  $$('[data-ac-edit-party]', page).forEach(b => b.onclick = () =>
    partySheet(state.parties.find(p => p.id === b.dataset.acEditParty), state));
  $$('[data-ac-opening-for]', page).forEach(b => b.onclick = () => {
    const accountId = b.dataset.acOpeningFor;
    const reviewed = (state.opening_balances || []).find(row => row.account_id === accountId);
    openingSheet(reviewed || {account_id:accountId}, state, true);
  });
  $$('[data-ac-edit-opening]', page).forEach(b => b.onclick = () =>
    openingSheet((state.opening_balances || []).find(r => r.id === b.dataset.acEditOpening), state));
  $$('[data-ac-save-map]', page).forEach(b => b.onclick = async () => {
    const index = Number(b.dataset.acSaveMap), m = state.mappings[index];
    const accountId = $('[data-ac-map-account="' + index + '"]', page)?.value;
    if (!accountId) return toast({text:'Choose a posting account first', err:true});
    b.disabled = true;
    try {
      await api('accounting/mappings/review', POST({op_id:op(), source_kind:m.source_kind, scope:m.scope,
        source_value:m.source_value, account_id:accountId}));
      toast({text:'Classification reviewed'});
      await accountingState(true); K.render();
    } catch(e){ b.disabled = false; toast({text:e.message, err:true}); }
  });
  $$('[data-ac-save-party]', page).forEach(b => b.onclick = async () => {
    const index = Number(b.dataset.acSaveParty), m = state.party_mappings[index];
    const partyId = $('[data-ac-map-party="' + index + '"]', page)?.value;
    if (!partyId) return toast({text:'Choose one party first', err:true});
    b.disabled = true;
    try {
      await api('accounting/parties/link', POST({op_id:op(), source_value:m.source_value, party_id:partyId}));
      toast({text:'Party name reviewed'});
      await accountingState(true); K.render();
    } catch(e){ b.disabled = false; toast({text:e.message, err:true}); }
  });
  $$('[data-ac-export]', page).forEach(b => b.onclick = () => {
    const params = new URLSearchParams(location.search);
    K.download('/api/accounting/export?' + qs({account_id:params.get('id') || $('#acAccount')?.value,
      from:params.get('from') || $('#acFrom')?.value, to:params.get('to') || $('#acTo')?.value,
      ledger_id:params.get('ledger') || $('#acLedger')?.value, format:b.dataset.acExport}), 'Accounting ledger');
  });
  $$('[data-ac-export-party]', page).forEach(b => b.onclick = () => {
    const params = new URLSearchParams(location.search);
    K.download('/api/accounting/export?' + qs({party_id:params.get('id') || $('#acParty')?.value,
      from:params.get('from') || $('#acFrom')?.value, to:params.get('to') || $('#acTo')?.value,
      ledger_id:params.get('ledger') || $('#acLedger')?.value, kind:'party', format:b.dataset.acExportParty}), 'Party ledger');
  });
  $$('[data-ac-entry]', page).forEach(b => b.onclick = async () => {
    try {
      const result = await api('ledger/' + encodeURIComponent(b.dataset.acLedger));
      const item = result.items.find(x => x.id === b.dataset.acEntry);
      if (item) K.openEntryPreview(item); else toast({text:'The original register entry is no longer available', err:true});
    } catch(e){ toast({text:e.message, err:true}); }
  });
  $$('[data-ac-receipt]', page).forEach(b => b.onclick = async () => {
    try {
      const result = await api('expense/' + encodeURIComponent(b.dataset.acReceipt) + '/attachments');
      if ((result.items || []).length) K.viewAttachments(result.items, 0, {readOnly:true});
      else toast({text:'No receipt is attached to this entry'});
    } catch(e){ toast({text:e.message, err:true}); }
  });
  $$('[data-ac-payables]', page).forEach(b => b.onclick = () => K.openPayables(b.dataset.acPayables));
  $$('[data-ac-reverse]', page).forEach(b => b.onclick = () => {
    const j = journalRows.find(x => x.id === b.dataset.acReverse);
    if (j) journalReverseSheet(j);
  });
  $$('[data-ac-advance]', page).forEach(b => b.onclick = () => {
    const params = new URLSearchParams(location.search);
    advanceSheet(params.get('id') || $('#acParty')?.value, state);
  });
}

function accountSheet(account, state){
  const isNew = !account;
  const groups = state.accounts.filter(a => a.grouping && a.active);
  const fields = isNew ?
    '<div class="grid2"><div class="field"><label for="acName">Account name</label><input class="input" id="acName" maxlength="120" required autocomplete="off"></div>' +
    '<div class="field"><label for="acType">Account type</label><select class="input" id="acType">' +
    ['asset','liability','equity','income','expense'].map(t => '<option value="' + t + '">' + t + '</option>').join('') + '</select></div></div>' +
    '<div class="grid2"><div class="field"><label for="acParent">Parent group</label><select class="input" id="acParent">' +
    '<option value="">Top-level group</option>' + groups.map(a =>
      '<option value="' + esc(a.id) + '">' + esc(a.code + ' · ' + a.name) + '</option>').join('') + '</select></div>' +
    '<div class="field"><label for="acNormal">Normal balance</label><select class="input" id="acNormal">' +
    '<option value="debit">Debit</option><option value="credit">Credit</option></select></div></div>' +
    '<label class="check"><input type="checkbox" id="acGrouping"> This is a grouping account (no postings)</label>' +
    '<p class="hint">The code is assigned automatically under the parent and is never reused.</p>' :
    '<div class="ac-static"><span>Code</span><b>' + esc(account.code) + '</b><small>Identity and code are permanent.</small></div>' +
    '<div class="field"><label for="acName">Account name</label><input class="input" id="acName" maxlength="120" value="' + esc(account.name) + '" required></div>' +
    '<div class="ac-static"><span>Type</span><b>' + esc(account.account_type) + '</b><span>Normal balance</span><b>' + esc(account.normal_balance) + '</b></div>' +
    '<label class="check"><input type="checkbox" id="acActive"' + (account.active ? ' checked' : '') + '> Active (can receive new postings)</label>';
  const form = openSheet('<div class="sheet qp-accounting-sheet" role="dialog" aria-modal="true" aria-labelledby="acFormTitle">' +
    '<div class="sheet-head"><div><h2 id="acFormTitle">' + (isNew ? 'New account' : 'Edit account') + '</h2>' +
    '<p class="muted">Chart of Accounts</p></div><button type="button" class="icon-btn" data-close aria-label="Close">' + K.I.x + '</button></div>' +
    '<div class="sheet-body" tabindex="0"><form id="acAccountForm">' + fields +
    '<p id="acError" class="err" role="alert" tabindex="-1"></p></form></div>' +
    '<div class="sheet-foot"><button type="button" class="btn" data-close>Cancel</button>' +
    '<button type="submit" class="btn primary" form="acAccountForm">' + (isNew ? 'Create account' : 'Save changes') + '</button></div></div>');
  const F = id => $('#' + id, form);
  $('#acAccountForm', form).onsubmit = async event => {
    event.preventDefault();
    const body = {name:F('acName').value.trim(), active:isNew ? true : F('acActive').checked};
    if (isNew) Object.assign(body, {op_id:op(), account_type:F('acType').value, normal_balance:F('acNormal').value,
      parent_id:F('acParent').value, grouping:F('acGrouping').checked});
    else body.id = account.id;
    const submit = $('[type=submit]', form); submit.disabled = true; F('acError').textContent = '';
    try {
      await api('accounting/accounts' + (isNew ? '' : '/update'), POST(body));
      toast({text:isNew ? 'Account created' : 'Account updated'});
      closeSheet(); await accountingState(true); K.render();
    } catch(e){ F('acError').textContent = e.message; F('acError').focus(); submit.disabled = false; }
  };
  F('acName').focus();
}

function openingSheet(row, state, fromMoneyCheck = false){
  const existing = !!(row && row.account_id && row.revision);
  const accounts = postingAccounts(state.accounts);
  if (!accounts.length && !existing) return toast({text:'Create a posting account before reviewing an opening balance', err:true});
  const accountId = row?.account_id || '';
  const fields = '<div class="grid2"><div class="field"><label for="obAccount">Account</label>' +
    (existing ? '<input class="input" id="obAccount" value="' + esc(row.account_code + ' · ' + row.account_name) + '" disabled>' :
      '<select class="input" id="obAccount" required>' + accountOptions(accounts, accountId, 'Choose an account') + '</select>') +
    '</div><div class="field"><label for="obDate">As of date</label><input class="input" type="date" id="obDate" value="' +
    esc(row?.effective_date || today()) + '" required></div></div>' +
    '<div class="grid2"><div class="field"><label for="obSide">Side</label><select class="input" id="obSide">' +
    '<option value="debit"' + (row?.side !== 'credit' ? ' selected' : '') + '>Debit</option>' +
    '<option value="credit"' + (row?.side === 'credit' ? ' selected' : '') + '>Credit</option></select></div>' +
    '<div class="field"><label for="obAmount">Amount</label><input class="input" type="number" min="1" step="1" id="obAmount" value="' +
    esc(row?.amount ?? '') + '" required></div></div>' +
    '<div class="field"><label for="obNote">Review note</label><input class="input" id="obNote" maxlength="200" value="' +
    esc(row?.note || '') + '" placeholder="Source of this confirmed balance"></div>' +
    '<p class="hint">' + (existing ? 'Saving posts a reversal of review #' + esc(row.revision) +
      ' and a new balanced journal. The earlier review stays in history.' :
      'Nothing is inferred from register totals. The reviewed amount posts once with a visible counterpart.') + '</p>' +
    (fromMoneyCheck ? '<p class="hint">Use the actual starting amount and date from your cash record or bank statement. The amount shown as minus in Summary is not your starting balance.</p>' : '');
  const form = openSheet('<div class="sheet qp-accounting-sheet" role="dialog" aria-modal="true" aria-labelledby="obTitle">' +
    '<div class="sheet-head"><div><h2 id="obTitle">' + (existing ? 'Correct opening balance' : 'Review opening balance') + '</h2>' +
    '<p class="muted">Chart of Accounts · balanced journal</p></div>' +
    '<button type="button" class="icon-btn" data-close aria-label="Close">' + K.I.x + '</button></div>' +
    '<div class="sheet-body" tabindex="0"><form id="obForm">' + fields +
    '<p id="obError" class="err" role="alert" tabindex="-1"></p></form></div>' +
    '<div class="sheet-foot"><button type="button" class="btn" data-close>Cancel</button>' +
    '<button type="submit" class="btn primary" form="obForm">' + (existing ? 'Save correction' : 'Save reviewed balance') + '</button></div></div>');
  const F = id => $('#' + id, form);
  $('#obForm', form).onsubmit = async event => {
    event.preventDefault();
    const body = {op_id:op(), account_id:existing ? row.account_id : F('obAccount').value,
      effective_date:F('obDate').value, side:F('obSide').value, amount:Number(F('obAmount').value),
      note:F('obNote').value.trim()};
    const submit = $('[type=submit]', form); submit.disabled = true; F('obError').textContent = '';
    try {
      await api('accounting/opening-balances', POST(body));
      toast({text:existing ? 'Opening balance corrected' : 'Opening balance reviewed'});
      closeSheet(); await accountingState(true); K.render();
    } catch(e){ F('obError').textContent = e.message; F('obError').focus(); submit.disabled = false; }
  };
  (existing ? F('obDate') : F('obAccount')).focus();
}

function partySheet(party, state){
  const isNew = !party;
  const value = key => esc((party || {})[key] || '');
  const pfId = key => 'pf' + key.charAt(0).toUpperCase() + key.slice(1);
  const details = [['contact','Contact person',150],['mobile','Mobile',60],['whatsapp','WhatsApp',60],
    ['market','Market / location',200],['address','Address',500],['notes','Notes',2000]];
  const form = openSheet('<div class="sheet qp-accounting-sheet" role="dialog" aria-modal="true" aria-labelledby="acPartyFormTitle">' +
    '<div class="sheet-head"><div><h2 id="acPartyFormTitle">' + (isNew ? 'New party' : 'Edit party') + '</h2>' +
    '<p class="muted">Party master</p></div><button type="button" class="icon-btn" data-close aria-label="Close">' + K.I.x + '</button></div>' +
    '<div class="sheet-body" tabindex="0"><form id="acPartyForm">' +
    (isNew ? '' : '<div class="ac-static"><span>Code</span><b>' + esc(party.code) + '</b><small>Identity and code are permanent.</small></div>') +
    '<div class="grid2"><div class="field"><label for="pfName">Party name</label><input class="input" id="pfName" maxlength="150" value="' + value('name') + '" required autocomplete="off"></div>' +
    '<div class="field"><label for="pfKind">Type</label><select class="input" id="pfKind">' +
    ['supplier','contractor','customer','owner','other'].map(k =>
      '<option value="' + k + '"' + (party?.kind === k ? ' selected' : '') + '>' + k + '</option>').join('') + '</select></div></div>' +
    details.map(([key,label,limit]) => '<div class="field"><label for="' + pfId(key) + '">' + esc(label) +
      '</label><input class="input" id="' + pfId(key) + '" maxlength="' + limit + '" value="' + value(key) + '"></div>').join('') +
    (isNew ? '' : '<label class="check"><input type="checkbox" id="pfActive"' + (party.active ? ' checked' : '') + '> Active</label>') +
    '<p class="hint">A duplicate name is kept separate until a person reviews the mapping. Nothing is merged automatically.</p>' +
    '<p id="acError" class="err" role="alert" tabindex="-1"></p></form></div>' +
    '<div class="sheet-foot"><button type="button" class="btn" data-close>Cancel</button>' +
    '<button type="submit" class="btn primary" form="acPartyForm">' + (isNew ? 'Create party' : 'Save changes') + '</button></div></div>');
  const F = id => $('#' + id, form);
  $('#acPartyForm', form).onsubmit = async event => {
    event.preventDefault();
    const body = {name:F('pfName').value.trim(), kind:F('pfKind').value};
    details.forEach(([key]) => body[key] = F(pfId(key)).value.trim());
    if (isNew) body.op_id = op(); else Object.assign(body, {id:party.id, active:F('pfActive').checked});
    const submit = $('[type=submit]', form); submit.disabled = true; F('acError').textContent = '';
    try {
      const result = await api('accounting/parties' + (isNew ? '' : '/update'), POST(body));
      toast({text:result.possible_duplicate ? 'Party saved · same name already exists and was kept separate' :
        (isNew ? 'Party created' : 'Party updated')});
      closeSheet(); await accountingState(true); K.render();
    } catch(e){ F('acError').textContent = e.message; F('acError').focus(); submit.disabled = false; }
  };
  F('pfName').focus();
}

async function advanceSheet(partyId, state){
  if (!partyId) return toast({text:'Choose a party before recording an advance', err:true});
  try {
    const parties = (state || await accountingState()).parties;
    const form = openSheet('<div class="sheet qp-accounting-sheet" role="dialog" aria-modal="true" aria-labelledby="acAdvanceTitle">' +
      '<div class="sheet-head"><div><h2 id="acAdvanceTitle">Record advance</h2><p class="muted">Uses an existing ledger entry; no second expense is created.</p></div>' +
      '<button type="button" class="icon-btn" data-close aria-label="Close">' + K.I.x + '</button></div>' +
      '<div class="sheet-body" tabindex="0"><form id="acAdvanceForm">' +
      '<div class="grid2"><div class="field"><label for="avLedger">Register</label><select class="input" id="avLedger">' +
      (K.S.ledgers || []).map(l => '<option value="' + esc(l.id) + '">' + esc(l.name) + '</option>').join('') + '</select></div>' +
      '<div class="field"><label for="avParty">Party</label><select class="input" id="avParty">' +
      partyOptions(parties, partyId, 'Choose a party', false) + '</select></div></div>' +
      '<div class="field"><label for="avEntry">Booked expense entry</label><select class="input" id="avEntry" required></select></div>' +
      '<div class="grid2"><div class="field"><label for="avAccount">Payment account (optional)</label><select class="input" id="avAccount">' +
      accountOptions([], '', 'Leave unresolved for review') +
      '</select></div><div class="field"><label for="avReverses">Returns an earlier advance (optional)</label><select class="input" id="avReverses"></select></div></div>' +
      '<p id="avAmount" class="ac-amount" role="status"></p><p class="hint">Leave the payment account blank when the source is not proven. Review it later instead of inventing Cash.</p>' +
      '<p id="acError" class="err" role="alert" tabindex="-1"></p></form></div>' +
      '<div class="sheet-foot"><button type="button" class="btn" data-close>Cancel</button>' +
      '<button type="submit" class="btn primary" form="acAdvanceForm">Record advance</button></div></div>');
    const F = id => $('#' + id, form);
    let entries = [], advances = [];
    const paint = () => {
      F('avEntry').innerHTML = '<option value="">Choose an entry</option>' + entries.map(e =>
        '<option value="' + esc(e.id) + '">' + esc([e.date, e.voucher || 'No voucher', e.description, money(e.amount)].join(' · ')) + '</option>').join('');
      F('avReverses').innerHTML = '<option value="">Not a return</option>' + advances.map(a =>
        '<option value="' + esc(a.source_id) + '">' + esc([a.date, a.description, money(a.amount)].join(' · ')) + '</option>').join('');
      updateAmount();
    };
    const updateAmount = () => {
      const chosen = entries.find(e => e.id === F('avEntry').value);
      F('avAmount').textContent = chosen ? 'Advance amount · ' + money(chosen.amount) : 'Choose a booked expense entry.';
    };
    const load = async () => {
      const [led, book, books] = await Promise.all([
        api('ledger/' + encodeURIComponent(F('avLedger').value)),
        api('accounting/party-ledger?' + qs({party_id:F('avParty').value})),
        accountingState()
      ]);
      entries = led.items.filter(e => e.direction === 'expense' && e.amount > 0);
      advances = book.rows.filter(r => r.kind === 'advance');
      F('avAccount').innerHTML = accountOptions(postingAccounts(books.accounts), '', 'Leave unresolved for review');
      paint();
    };
    F('avLedger').onchange = () => load().catch(e => toast({text:e.message, err:true}));
    F('avParty').onchange = () => load().catch(e => toast({text:e.message, err:true}));
    F('avEntry').onchange = updateAmount;
    $('#acAdvanceForm', form).onsubmit = async event => {
      event.preventDefault();
      const submit = $('[type=submit]', form); submit.disabled = true; F('acError').textContent = '';
      try {
        await api('accounting/advances', POST({op_id:op(), expense_id:F('avEntry').value,
          party_id:F('avParty').value, ledger_id:F('avLedger').value, payment_account_id:F('avAccount').value,
          reverses:F('avReverses').value || null}));
        toast({text:'Advance recorded from the original entry'});
        closeSheet(); await accountingState(true); K.render();
      } catch(e){ F('acError').textContent = e.message; F('acError').focus(); submit.disabled = false; }
    };
    await load();
    F('avEntry').focus();
  } catch(e){ toast({text:e.message, err:true}); }
}

})();


async function payrollHtml(){
  const K = window.KB || window.K;
  const {api, esc} = K;
  const data = await api('payroll');
  const ledgers = (K.S && K.S.ledgers && K.S.ledgers.length) ? K.S.ledgers : ((await api('summary'))?.ledgers || []);
  let lastRegister = '';
  try { lastRegister = localStorage.getItem('kb.payroll.register') || ''; } catch {}
  if (!ledgers.some(l => l.id === lastRegister)) lastRegister = ledgers[0]?.id || '';
  const ledgerName = id => (ledgers.find(l => l.id === id) || {}).name || 'register';
  const fmt = n => 'Rs ' + Number(n||0).toLocaleString('en-PK', {maximumFractionDigits:2});
  const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const fmonth = m => { const [y, mo] = String(m||'').split('-'); return y && mo ? MON[+mo-1] + ' ' + y : esc(m||''); };
  const KIND = {salary:'Salary due', payment:'Payment', advance:'Advance/Loan'};
  const used = new Set((data.entries||[]).map(r => r.employee_id));
  const thisMonth = K.today().slice(0,7);
  const rows = (data.employees||[]).map(e => `<tr>
    <td data-label="Employee"><b>${esc(e.name)}</b>${e.role?`<small>${esc(e.role)}</small>`:''}<div class="pay-acts"><button type="button" class="btn sm" data-pay-edit="${esc(e.id)}">Edit</button>
      <button type="button" class="btn sm" data-pay-active="${esc(e.id)}">${e.active?'Mark inactive':'Mark active'}</button>
      ${used.has(e.id)?'':`<button type="button" class="btn sm" data-pay-remove-emp="${esc(e.id)}">Remove</button>`}</div></td>
    <td class="r" data-label="Monthly">${fmt(e.monthly_salary)}</td><td class="r" data-label="Salary due">${fmt(e.salary_due)}</td>
    <td class="r" data-label="Paid">${fmt(e.paid)}</td><td class="r" data-label="Advance">${fmt(e.advance)}</td>
    <td class="r" data-label="Balance"><strong>${fmt(e.balance)}</strong></td>
    <td data-label="Status"><span class="pill ${e.active?'good':'warn'}">${e.active?'Active':'Inactive'}</span></td></tr>`).join('');
  const ents = (data.entries||[]).slice().reverse().slice(0,50).map(r => {
    const emp=(data.employees||[]).find(e=>e.id===r.employee_id);
    const where = r.register_entry_missing ? '<span class="pill warn">Register entry deleted</span>'
      : r.expense_id ? '<span class="pill good">In '+esc(ledgerName(r.ledger_id))+'</span>'
      : (r.kind === 'salary' ? '<span class="muted">Salary due only</span>' : '<span class="muted">Payroll only</span>');
    const act = r.expense_id ? '<small>Change it in the register</small>'
      : `<div class="pay-acts"><button type="button" class="btn sm" data-pay-remove-entry="${esc(r.id)}">Remove</button></div>`;
    return `<tr><td data-label="Date">${esc(K.fdate(r.date||''))}</td><td data-label="Employee">${esc(emp?.name||r.employee_id)}</td><td data-label="Type">${esc(KIND[r.kind]||r.kind)}</td><td data-label="Month">${fmonth(r.month)}</td><td class="r" data-label="Amount">${fmt(r.amount)}</td><td data-label="Note">${esc(r.note||'')}</td><td data-label="Register">${where}${act}</td></tr>`;
  }).join('');
  return `<div class="qp-payroll"><div class="card pay-card"><h3 id="payFormTitle">Add employee</h3><div class="pay-form">
    <div class="field"><label for="payName">Employee name</label><input class="input" id="payName"></div>
    <div class="field"><label for="payRole">Role</label><input class="input" id="payRole"></div>
    <div class="field"><label for="paySalary">Monthly salary</label><input class="input" id="paySalary" type="number" min="0" step="0.01"></div>
    <div class="pay-buttons"><button class="btn primary" id="payAddEmp">Add employee</button><button type="button" class="btn" id="payCancelEdit" hidden>Cancel</button></div>
  </div><p class="muted pay-note">Salary due stays in payroll. A payment or advance can also be added to a register, so cash and expense reports include it once.</p></div>
  <div class="card pay-card"><h3>Add entry</h3><div class="pay-form">
    <div class="field"><label for="payEmp">Employee</label><select class="input" id="payEmp">${(data.employees||[]).filter(e=>e.active).map(e=>`<option value="${esc(e.id)}">${esc(e.name)}</option>`).join('')}</select></div>
    <div class="field"><label for="payKind">Type</label><select class="input" id="payKind"><option value="salary">Salary due</option><option value="payment">Payment</option><option value="advance">Advance/Loan</option></select></div>
    <div class="field"><label for="payMonth">Month</label><input class="input" id="payMonth" type="month" value="${thisMonth}"></div>
    <div class="field"><label for="payDate">Date</label><input class="input" id="payDate" type="date" value="${K.today()}"></div>
    <div class="field"><label for="payAmt">Amount</label><input class="input" id="payAmt" type="number" min="0" step="0.01"></div>
    <div class="field"><label for="payNote">Note</label><input class="input" id="payNote"></div>
    <div class="field" id="payRegisterWrap"><label><input type="checkbox" id="payPostRegister" checked> Also add to register</label>
      <select class="input" id="payRegister" aria-label="Register for this payment">${ledgers.map(l=>`<option value="${esc(l.id)}"${l.id===lastRegister?' selected':''}>${esc(l.name||'Register')}</option>`).join('')}</select></div>
    <div class="pay-buttons"><button class="btn primary" id="payAddEntry">Add entry</button></div>
  </div></div>
  <div class="card pay-card"><h3>Employees</h3><div class="pay-table"><table class="tbl ac-table" aria-label="Employees"><thead><tr><th>Employee</th><th class="r">Monthly</th><th class="r">Salary due</th><th class="r">Paid</th><th class="r">Advance</th><th class="r">Balance</th><th>Status</th></tr></thead><tbody>${rows||'<tr><td colspan="7" class="muted">No employees yet.</td></tr>'}</tbody></table></div></div>
  <div class="card pay-card"><h3>Recent entries</h3><div class="pay-table"><table class="tbl ac-table" aria-label="Recent payroll entries"><thead><tr><th>Date</th><th>Employee</th><th>Type</th><th>Month</th><th class="r">Amount</th><th>Note</th><th>Register</th></tr></thead><tbody>${ents||'<tr><td colspan="7" class="muted">No entries yet.</td></tr>'}</tbody></table></div></div></div>
  <script type="application/json" id="payData">${JSON.stringify(data).replace(/</g, '\\u003c')}</script>`;
}
function bindPayrollActions(page){
  const K = window.KB || window.K;
  const {$, $$, api, toast} = K;
  const raw = document.getElementById('payData')?.textContent || '{}';
  let data; try { data = JSON.parse(raw); } catch { K.toast({text: 'This payroll page could not be read. Reload it before making changes.', err: true}); return; }
  const reload = () => K.openAccounting('payroll', '');
  const plainEmployees = () => (data.employees||[]).map(({salary_due,paid,advance,balance,...e})=>e);
  const plainEntries = () => (data.entries||[]).map(({register_entry_missing,...r})=>r);
  const save = async (next, text) => {
    await api('payroll/save', {method:'POST', body: JSON.stringify({revision:data.revision, ...next})});
    toast({text: text || 'Payroll saved'});
    reload();
  };
  let editing = '';
  const addBtn = $('#payAddEmp', page), cancelBtn = $('#payCancelEdit', page), title = $('#payFormTitle', page);
  const resetForm = () => {
    editing = '';
    ['#payName','#payRole','#paySalary'].forEach(s => { const i = $(s, page); if (i) i.value = ''; });
    if (addBtn) addBtn.textContent = 'Add employee';
    if (title) title.textContent = 'Add employee';
    if (cancelBtn) cancelBtn.hidden = true;
  };
  cancelBtn?.addEventListener('click', resetForm);
  addBtn?.addEventListener('click', async () => {
    try {
      const name=$('#payName',page).value.trim(); if(!name) throw new Error('Enter employee name');
      const role=$('#payRole',page).value.trim();
      const monthly_salary=Number($('#paySalary',page).value||0);
      const employees = editing
        ? plainEmployees().map(e => e.id === editing ? {...e, name, role, monthly_salary} : e)
        : [...plainEmployees(), {id:crypto.randomUUID?.()||String(Date.now()), name, role, monthly_salary, active:true}];
      await save({employees, entries:plainEntries()}, editing ? 'Employee updated' : 'Payroll saved');
    } catch(e){ K.toast({text: e.message||'Could not save', err: true}); }
  });
  $$('[data-pay-edit]', page).forEach(b => b.addEventListener('click', () => {
    const e = (data.employees||[]).find(x => x.id === b.dataset.payEdit); if (!e) return;
    editing = e.id;
    $('#payName',page).value = e.name; $('#payRole',page).value = e.role || ''; $('#paySalary',page).value = e.monthly_salary || '';
    addBtn.textContent = 'Save changes'; title.textContent = 'Edit ' + e.name; cancelBtn.hidden = false;
    title.scrollIntoView({block:'start'}); $('#payName',page).focus();
  }));
  $$('[data-pay-active]', page).forEach(b => b.addEventListener('click', async () => {
    b.disabled = true;
    try {
      const employees = plainEmployees().map(e => e.id === b.dataset.payActive ? {...e, active: !e.active} : e);
      await save({employees, entries:plainEntries()}, 'Employee updated');
    } catch(e){ K.toast({text: e.message||'Could not save', err: true}); b.disabled = false; }
  }));
  const twoStep = (b, label, run) => b.addEventListener('click', async () => {
    if (b.dataset.confirm !== '1') { b.dataset.confirm = '1'; b.textContent = label; return; }
    b.disabled = true;
    try { await run(); } catch(e){ K.toast({text: e.message||'Could not save', err: true}); b.disabled = false; }
  });
  $$('[data-pay-remove-emp]', page).forEach(b => twoStep(b, 'Confirm: remove', () =>
    save({employees: plainEmployees().filter(e => e.id !== b.dataset.payRemoveEmp), entries: plainEntries()}, 'Employee removed')));
  $$('[data-pay-remove-entry]', page).forEach(b => twoStep(b, 'Confirm: remove', () =>
    save({employees: plainEmployees(), entries: plainEntries().filter(r => r.id !== b.dataset.payRemoveEntry)}, 'Payroll entry removed')));
  const syncRegister = () => { const w=$('#payRegisterWrap',page); if (w) w.hidden = ($('#payKind',page)?.value === 'salary'); };
  $('#payKind', page)?.addEventListener('change', syncRegister); syncRegister();
  $('#payAddEntry', page)?.addEventListener('click', async () => {
    try {
      const employee_id=$('#payEmp',page).value; if(!employee_id) throw new Error('Select employee');
      const kind=$('#payKind',page).value; const month=$('#payMonth',page).value; const date=$('#payDate',page).value;
      const amount=Number($('#payAmt',page).value||0); if(!(amount>0)) throw new Error('Enter amount');
      const note=$('#payNote',page).value.trim();
      const entry={id:crypto.randomUUID?.()||String(Date.now()+Math.random()), employee_id, kind, month, date, amount, note};
      const register_id=$('#payRegister',page)?.value||'';
      if (kind!=='salary' && $('#payPostRegister',page)?.checked) {
        if (!register_id) throw new Error('Choose a register, or untick "Also add to register"');
        Object.assign(entry, {post_register:true, register_id});
        try { localStorage.setItem('kb.payroll.register', register_id); } catch {}
      }
      await save({employees: plainEmployees(), entries: [...plainEntries(), entry]});
    } catch(e){ K.toast({text: e.message||'Could not save', err: true}); }
  });
}

function bindInventoryActions(page){
  const K = window.KB || window.K;   // this function sits outside the block above, like the payroll one
  const {api, toast} = K;            // (without these, every Stock Count button failed: "api is not defined")
  const dataEl = $('#invData', page);
  if (!dataEl) return;
  let data = {};
  try { data = JSON.parse(dataEl.textContent || '{}'); } catch { K.toast({text: 'This stock page could not be read. Reload it before making changes.', err: true}); return; }
  const lid = data.ledger_id || $('#invLedger', page)?.value || '';
  const reload = () => K.openAccounting('inventory', '', {ledger: $('#invLedger', page)?.value || lid});
  $('#invLedger', page)?.addEventListener('change', reload);
  $('[data-construction-stock]',page)?.addEventListener('click',()=>K.openConstructionStock(lid));
  $('#invAddItem', page)?.addEventListener('click', async () => {
    const name = ($('#invNewName', page)?.value || '').trim();
    const unit = ($('#invNewUnit', page)?.value || '').trim();
    if (!name) return toast({text: 'Enter the item name.', err: true});
    const items = (data.items || []).slice();
    items.push({id: crypto.randomUUID().replaceAll('-',''), name, unit, moves: []});
    try {
      await api('inventory/save?ledger=' + encodeURIComponent(lid), {method:'POST', body: JSON.stringify({revision:data.revision, items})});
      toast({text: 'Stock item added.'});
      reload();
    } catch (e) { K.toast({text: e.message || 'Could not save stock.', err: true}); }
  });
  $$('[data-inv-add-move]', page).forEach(btn => btn.addEventListener('click', async () => {
    const id = btn.getAttribute('data-inv-add-move');
    const kind = btn.getAttribute('data-kind') || 'in';
    const qty = prompt('Quantity for ' + kind + '?');
    if (qty === null) return;
    const date = prompt('Date (YYYY-MM-DD)?', K.today()) || '';
    const note = prompt('Note (optional)?', '') || '';
    const expense_id = prompt('Linked entry ID (optional)?', '') || '';
    const items = (data.items || []).map(it => {
      if (it.id !== id) return {id:it.id,name:it.name,unit:it.unit,moves:(it.moves||[]).map(m=>({id:m.id,kind:m.kind,qty:m.qty,date:m.date,note:m.note,expense_id:m.expense_id,link_missing:m.link_missing||''}))};
      const moves = (it.moves||[]).map(m=>({id:m.id,kind:m.kind,qty:m.qty,date:m.date,note:m.note,expense_id:m.expense_id,link_missing:m.link_missing||''}));
      moves.push({id:crypto.randomUUID().replaceAll('-',''), kind, qty:Number(qty), date, note, expense_id});
      return {id:it.id,name:it.name,unit:it.unit,moves};
    });
    try {
      await api('inventory/save?ledger=' + encodeURIComponent(lid), {method:'POST', body: JSON.stringify({revision:data.revision, items})});
      toast({text: 'Stock updated.'});
      reload();
    } catch (e) { K.toast({text: e.message || 'Could not save stock.', err: true}); }
  }));
  $$('[data-inv-del-item]', page).forEach(btn => btn.addEventListener('click', async () => {
    const id = btn.getAttribute('data-inv-del-item');
    if (!confirm('Delete this stock item and its movements?')) return;
    const items = (data.items || []).filter(it => it.id !== id).map(it => ({id:it.id,name:it.name,unit:it.unit,moves:(it.moves||[]).map(m=>({id:m.id,kind:m.kind,qty:m.qty,date:m.date,note:m.note,expense_id:m.expense_id,link_missing:m.link_missing||''}))}));
    try {
      await api('inventory/save?ledger=' + encodeURIComponent(lid), {method:'POST', body: JSON.stringify({revision:data.revision, items})});
      toast({text: 'Stock item deleted.'});
      reload();
    } catch (e) { K.toast({text: e.message || 'Could not save stock.', err: true}); }
  }));
}
