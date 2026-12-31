/* 2.9.2: every capability of the app in one place.
   K.TOOLS is the single list: the All Tools page, the Reports library and the "New in this update" card all read it,
   so a new feature added here is findable everywhere. Opening a register tool first opens that register, so the
   owner also learns where the tool lives. Nothing here changes data by itself. */
'use strict';
(function(){
const K = window.KB;
const {$, $$, esc, I, go, S, loadLedgers, findLedger, defaultLedgerId, toast} = K;
const local = () => !K.info.remote;

// scope: 'any' (no register needed), 'register' (any register), 'plot' (plot registers only)
// isNew: the release that added it (shown with a "New" mark until the next minor release)
const T = (id, group, title, desc, scope, run, extra = {}) => ({id, group, title, desc, scope, run, ...extra});
K.TOOL_GROUPS = [
  ['entry', 'Entries & registers', 'Add, import and fix entries'],
  ['plot', 'Plot & construction', 'Stock, rates, stages, budgets and contracts for a plot'],
  ['reports', 'Reports', 'Statements, weekly report, project report and exports'],
  ['accounts', 'Accounts & money owed', 'Payables, bank and accounting statements'],
  ['check', 'Checks & clean-up', 'Find what is missing or needs a look'],
  ['phone', 'Phone, backup & safety', 'Phone access, backups, PIN and updates'],
];
K.TOOLS = [
  T('add', 'entry', 'Add expense', 'Record one expense, with a receipt photo if you have one.', 'any', () => K.tool.openExpense()),
  T('voucher', 'entry', 'Multi-line voucher', 'One voucher with several lines, for example one bill with many items.', 'register', L => K.openVoucher({ledgerId: L.id})),
  T('import', 'entry', 'Import from Excel', 'Bring entries in from an Excel sheet, with a preview before anything is saved.', 'any', L => K.openImport({ledgerId: L?.id || null}), {local: true}),
  T('new-register', 'entry', 'New register', 'Start a new register for a plot, a project or general spending.', 'any', () => K.tool.openRegister(), {local: true}),
  T('assistant', 'entry', 'Books Assistant', 'Type in Roman Urdu or English, or give a bill photo: it prepares entries and answers questions from your books.', 'plot', L => K.openSaathi(L.id), {local: true}),
  T('ask', 'entry', 'Ask your books', 'Ask a question such as "cement kitna laga" and get the answer from your entries.', 'any', () => K.openAsk && K.openAsk(), {local: true}),

  T('stock-simple', 'plot', 'Stock', 'Simple daily stock: what came from entries, used on work, and left on site.', 'plot', L => go('stock', L.id), {local: true, isNew: '2.9', report: true, inPage: true}),
  T('stock', 'plot', 'Construction stock', 'Detailed stage-wise costing: batches, rates, and per-stage material usage.', 'plot', L => K.openConstructionStock(L.id), {local: true}),
  T('rates', 'plot', 'Rate summary', 'Cement, steel and other rates: latest, monthly average and supplier comparison.', 'plot', L => K.openConstructionStock(L.id, {focus: 'rates'}), {local: true, isNew: '2.9', report: true}),
  T('schedule', 'plot', 'Construction schedule', 'Stages with start and finish dates.', 'plot', L => K.openConstructionSchedule(L.id)),
  T('budget', 'plot', 'Project budget', 'The plot budget and how much of it is spent.', 'plot', L => K.tool.openPlotBudget(L.id), {report: true}),
  T('headbudget', 'plot', 'Head budgets', 'A budget for each head (material, labour...) with alerts at 80% and 100%.', 'register', L => K.tool.openHeadBudgets(L.id), {report: true}),
  T('contractors', 'plot', 'Contractor agreements', 'Agreed work and payments for each contractor.', 'plot', L => K.tool.openContractorAgreements(L.id)),
  T('picture', 'plot', 'Project picture', 'Money in, money spent and what is left for the project.', 'register', L => K.openProject(L.id), {local: true, report: true}),
  T('project-file', 'plot', 'Project file', 'Everything about the project in one file: details, documents and figures.', 'register', L => K.openProjectFile(L.id)),
  T('documents', 'plot', 'Supporting documents', 'Agreements, maps and other papers kept with the register.', 'register', L => K.openProjectFile(L.id, {supporting: true})),

  T('statement', 'reports', 'Register statement', 'A PDF or Excel statement for any period, with category summary.', 'register', L => go('report', L.id), {report: true, inPage: true}),
  T('weekly', 'reports', 'Weekly report', 'Monday to Sunday: spending, stock used on stages and entries still missing a voucher.', 'any', () => go('weekly'), {local: true, isNew: '2.9', report: true}),
  T('project-report', 'reports', 'Project report', 'The full project report as a PDF.', 'register', L => K.openAccounting('project-report', '', {ledger: L.id}), {local: true, report: true}),
  T('summary', 'reports', 'Summary by category', 'Totals for each category and subcategory of this register.', 'register', () => K.openSummary(false), {report: true}),
  T('pages', 'reports', 'My Pages', 'Your own pages from your words, for example "cement ka rate mahine-wise".', 'any', () => go('pages'), {local: true, report: true}),
  T('bills', 'reports', 'Print bills (PDF)', 'All bill photos of a period in voucher order, ready to print.', 'register', L => { S.rep = {...(S.rep || {}), book: 'bills'}; go('report', L.id); }, {local: true, report: true}),
  T('receipts-zip', 'reports', 'Export receipts (ZIP)', 'Every receipt file of the register in one ZIP.', 'register', L => K.exportReceipts(L.id), {report: true}),

  T('accounting', 'accounts', 'Accounts overview', 'Cash, bank, payables and receivables of all registers on one page.', 'any', () => go('accounting')),
  T('payables', 'accounts', 'Payables', 'What you owe to suppliers and contractors.', 'register', L => K.openPayables(L.id), {local: true, report: true}),
  T('receivables', 'accounts', 'Receivables', 'What others owe you.', 'register', L => K.openReceivables(L.id), {local: true, report: true}),
  T('credits', 'accounts', 'Credit notes', 'Returns and credits from suppliers.', 'register', L => K.openCredits(L.id), {local: true}),
  T('cashbank', 'accounts', 'Cash & bank', 'Cash and bank accounts and transfers between them.', 'register', L => K.openCashBank(L.id), {local: true}),
  T('bankrecon', 'accounts', 'Bank reconciliation', 'Match your entries with the bank statement.', 'register', L => K.openBankRecon(L.id), {local: true}),
  T('party-ledger', 'accounts', 'Party ledger', 'The full hisaab of one supplier or contractor.', 'any', () => K.openAccounting('party-ledger'), {local: true, report: true}),
  T('account-ledger', 'accounts', 'Account ledger', 'Every posting of one account.', 'any', () => K.openAccounting('account-ledger'), {local: true, report: true}),
  T('trial-balance', 'accounts', 'Trial balance', 'All accounts with debit and credit totals.', 'any', () => K.openAccounting('trial-balance'), {local: true, report: true}),
  T('profit-loss', 'accounts', 'Profit & loss', 'Income and expenses for a period.', 'any', () => K.openAccounting('profit-loss'), {local: true, report: true}),
  T('balance-sheet', 'accounts', 'Balance sheet', 'What you own and owe on a date.', 'any', () => K.openAccounting('balance-sheet'), {local: true, report: true}),
  T('journal', 'accounts', 'Journal corrections', 'Correct an accounting posting with a clear record.', 'register', L => K.openAccounting('journal-correction', '', {ledger: L.id}), {local: true}),

  T('attention', 'check', 'Needs attention', 'Entries with something missing or unusual.', 'any', () => go('attention')),
  T('novoucher', 'check', 'Entries without a voucher number', 'List them and give numbers to all of them at once, after a preview.', 'register', L => K.openMissingVouchers(L.id), {local: true, isNew: '2.9'}),
  T('voucher-seq', 'check', 'Fix voucher sequence', 'Re-number entries in date order, protect older physical files, or edit voucher numbers inline.', 'register', L => K.openVoucherSequence(L.id), {local: true, isNew: '2.9.10'}),
  T('phone-stuck', 'check', 'Stuck on the phone', 'Entries the phone could not send to this computer.', 'any', () => go('dashboard'), {isNew: '2.9'}),
  T('tidy', 'check', 'Tidy up', 'Finds duplicates and spelling differences and suggests fixes for you to approve.', 'any', () => K.openTidy && K.openTidy(), {local: true}),
  T('supplier-history', 'check', 'Supplier history', 'All purchases from one supplier with their rates.', 'register', L => K.tool.openSupplierHistory(L, S.items)),
  T('history', 'check', 'Change history', 'Who changed what and when, with undo.', 'register', L => go('history', L.id)),
  T('deleted', 'check', 'Recently deleted', 'Bring back a deleted entry or register.', 'any', () => go('deleted'), {local: true}),

  T('phone', 'phone', 'Phone access', 'Pair the phone app and see what it sent.', 'any', () => go('settings', null, false, 'phone'), {local: true}),
  T('backup', 'phone', 'Backup & recovery', 'Automatic backups, encryption and restore.', 'any', () => go('settings', null, false, 'backup'), {local: true}),
  T('privacy', 'phone', 'PIN lock & demo', 'Lock the app with a PIN, hide amounts and show a demo on sample data.', 'any', () => go('settings', null, false, 'privacy'), {local: true}),
  T('updates', 'phone', 'Software updates', 'Check for signed updates.', 'any', () => go('settings', null, false, 'updates'), {local: true}),
];

const available = t => !(t.local && !local());
const plotOk = (t, L) => t.scope !== 'plot' || L?.type === 'plot';
K.toolById = id => K.TOOLS.find(t => t.id === id);

/** Run a tool. A register tool opens that register first, then the tool on top of it. */
K.runTool = async (id, lid) => {
  const t = K.toolById(id); if (!t) return;
  if (t.scope === 'any') return t.run(lid ? findLedger(lid) : null);
  if (!S.ledgers.length) await loadLedgers();
  const L = findLedger(lid) || (S.led && findLedger(S.led.id)) || findLedger(defaultLedgerId());
  if (!L) return toast({text: 'Create a register first.', err: true});
  if (!plotOk(t, L)) return toast({text: `${t.title} is for plot registers. Choose a plot register.`, err: true});
  if (!t.inPage && K.route().id !== L.id) await go('ledger', L.id);
  return t.run(S.led?.id === L.id ? S.led : L);
};

function toolCard(t, L){
  const off = L !== undefined && !plotOk(t, L);   // undefined: no register chosen, nothing is greyed out
  return `<button type="button" class="tool-card${off ? ' off' : ''}" data-tool="${esc(t.id)}" ${off ? 'aria-disabled="true"' : ''}>
    <span class="tool-title">${esc(t.title)}${t.isNew ? ' <span class="tool-new">New</span>' : ''}</span>
    <span class="tool-desc">${esc(t.desc)}</span>
    ${off ? '<span class="tool-scope">Plot registers only</span>' : ''}</button>`;
}
function registerPicker(id, sel){
  return `<label class="tool-reg" for="${id}"><span>Register</span><select class="input" id="${id}">${S.ledgers.map(l => `<option value="${esc(l.id)}" ${l.id === sel ? 'selected' : ''}>${esc(l.name)}</option>`).join('')}</select></label>`;
}
function bindCards(root, regSel){
  $$('[data-tool]', root).forEach(b => b.onclick = () => {
    if (b.getAttribute('aria-disabled') === 'true') return toast({text: 'This tool is for plot registers. Choose a plot register above.'});
    K.runTool(b.dataset.tool, $(regSel)?.value);
  });
}
const chosen = () => (S.toolsReg && findLedger(S.toolsReg)) || (S.led && findLedger(S.led.id)) || findLedger(defaultLedgerId());

async function viewTools(){
  if (!S.ledgers.length) await loadLedgers();
  const L = chosen();
  const groups = K.TOOL_GROUPS.map(([g, title, sub]) => {
    const items = K.TOOLS.filter(t => t.group === g && available(t));
    return items.length ? `<section class="tool-group" data-group="${g}"><h2>${esc(title)}</h2><p class="faint">${esc(sub)}</p><div class="tool-grid">${items.map(t => toolCard(t, L)).join('')}</div></section>` : '';
  }).join('');
  return `<div class="page-head"><div><h1 class="title">All Tools</h1><div class="subtitle">Everything Diwan-e-Hisaab can do, grouped by the job. Search, then open.</div></div></div>
    <div class="card tool-bar"><input class="input" id="toolQ" type="search" placeholder="Search tools, for example: rate, voucher, backup" aria-label="Search tools">${S.ledgers.length ? registerPicker('toolReg', L?.id) : ''}</div>
    <div id="toolGroups">${groups}</div><p class="empty" id="toolNone" hidden>No tool matches this search.</p>`;
}
viewTools.after = () => {
  bindCards($('#toolGroups'), '#toolReg');
  $('#toolReg')?.addEventListener('change', e => { S.toolsReg = e.target.value; K.render(); });
  const q = $('#toolQ');
  q.oninput = () => {
    const s = q.value.trim().toLowerCase();
    let any = false;
    $$('#toolGroups .tool-group').forEach(g => {
      let shown = 0;
      $$('[data-tool]', g).forEach(b => { const hit = !s || b.textContent.toLowerCase().includes(s); b.hidden = !hit; if (hit) shown++; });
      g.hidden = !shown; if (shown) any = true;
    });
    $('#toolNone').hidden = any;
  };
  q.focus();
};
K.views.tools = viewTools;

/** Reports library at the top of the Reports page: every report the app can make, one click away. */
K.reportLibrary = L => {
  const items = K.TOOLS.filter(t => t.report && available(t) && t.id !== 'statement');
  return `<section class="card report-library" aria-label="All reports"><div class="qp-report-panel-heading"><div class="qp-section-kicker">ALL REPORTS</div><h2>Choose a report</h2>
    <p>The register statement is built below. Other reports open for the register chosen here.</p></div>
    ${registerPicker('libReg', L?.id)}
    ${K.TOOL_GROUPS.map(([g, title]) => { const own = items.filter(t => t.group === g); return own.length ? `<h3 class="lib-group">${esc(title)}</h3><div class="tool-grid">${own.map(t => toolCard(t, L)).join('')}</div>` : ''; }).join('')}</section>`;
};
K.bindReportLibrary = () => {
  const root = $('.report-library'); if (!root) return;
  bindCards(root, '#libReg');
  $('#libReg')?.addEventListener('change', e => { const L = findLedger(e.target.value); $$('[data-tool]', root).forEach(b => { const off = !plotOk(K.toolById(b.dataset.tool), L); b.classList.toggle('off', off); b.toggleAttribute('aria-disabled', off); }); });
};

/** "New in this update" card on the Overview, until the owner closes it. */
const minor = () => String(K.info.version || '').split('.').slice(0, 2).join('.');
K.whatsNewCard = () => {
  const v = minor(), items = K.TOOLS.filter(t => t.isNew === v && available(t));
  let closed = ''; try { closed = localStorage.getItem('kb.whatsnew') || ''; } catch(e) {}
  if (!items.length || closed === v) return '';
  return `<section class="card whats-new" id="whatsNew"><div class="wn-head"><b>New in this update</b><button class="icon-btn" id="wnClose" aria-label="Close">${I.x}</button></div>
    <div class="tool-grid">${items.map(t => toolCard(t, undefined)).join('')}</div>
    <button class="btn plain sm" data-go="tools">See all tools</button></section>`;
};
K.bindWhatsNew = () => {
  const box = $('#whatsNew'); if (!box) return;
  $$('[data-tool]', box).forEach(b => b.onclick = () => K.runTool(b.dataset.tool));
  $('#wnClose').onclick = () => { try { localStorage.setItem('kb.whatsnew', minor()); } catch(e) {} box.remove(); };
};
})();
