import { purchaseGross, reviewAmount } from './core/rate_basis.js';
import { parseDescription, itemKey, typical } from './core/assist.js';
import { extract as receiptSuggestions, rowsFromWords } from './core/receipt.js';
import * as Saathi from './core/saathi.js';
import * as Pages from './core/pages.js';
import { reportPdf, setPdfTranslator } from './core/report_pdf.js';
import { startLanguage, t as trUi, missing as langMissing, language } from './core/i18n.js';
import UR from './i18n_ur.json';
import * as W from './core/saathi_words.js';
// KharchaBook Lite for Android — screens. All data comes from the phone's own database (src/core/store.js).
import { Store, today, signed, defaultCategory, cleanLine } from './core/store.js';
import { SyncEngine, SyncUnavailable, RELAY_RELEASE_ENABLED, syncMessage } from './core/sync.js';
import { readSnapshot, refreshSnapshot, refreshAllSnapshots, hasSnapshot } from './core/insights.js';
import { verifyManifest, selectRelease, checkApk, checkApkFile, checkPackageFacts, githubReleaseFeed, updateFeed as feedOf, MANIFEST, SIGNATURE } from './core/update.js';
import { TRUSTED_UPDATE_KEYS } from './update_key.js';
import { b64, unb64, sha256Hex, newId } from './core/crypto.js';
import { openDb, http, files, takePhoto, shareFile, scanQr, discoverPairing, discoverLan, appInfo, App, KbUpdate, Filesystem, Directory, readReceiptText } from './platform.js';
import { readZipEntries, zipName } from './core/zipread.js';
import { zipSync } from 'fflate';
import { offlineXlsx, offlinePdf, offlineExportName, exportStamp, receiptZipNames, needsReview } from './core/export.js';

const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const money = n => 'Rs ' + Math.round(Number(n) || 0).toLocaleString('en-PK');
const moneyOrUnknown = (n, unknown = 'Not known') => n === null || n === undefined ? unknown : money(n);
// Same date style as Windows ("10 Nov 2026"): 10/11/2026 could be read as 10 Nov or 11 Oct (UX review 2026-12-05).
// Exports keep dd/mm/yyyy (core/export.js); search still accepts dd/mm/yyyy.
const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const dmy = d => { const [y, m, dd] = String(d || '').split('-'); return y && MONTHS[+m - 1] ? `${+dd} ${MONTHS[+m - 1]} ${y}` : ''; };
const ago = iso => { if (!iso) return 'never'; const s = (Date.now() - new Date(iso).getTime()) / 1000; if (s < 90) return 'just now'; if (s < 3600) return Math.round(s / 60) + ' min ago'; if (s < 86400) return Math.round(s / 3600) + ' h ago'; return dmy(iso.slice(0, 10)); };
const I = {
  back: '<svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg>', gear: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-2.9 1.2V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-2.9-1.2l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00-1.2-2.9H3a2 2 0 110-4h.1a1.7 1.7 0 001.2-2.9l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 002.9-1.2V3a2 2 0 114 0v.1a1.7 1.7 0 002.9 1.2l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 001.2 2.9h.1a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z"/></svg>',
  sync: '<svg viewBox="0 0 24 24"><path d="M20 11a8 8 0 00-14.5-4.5L4 8M4 4v4h4M4 13a8 8 0 0014.5 4.5L20 16m0 4v-4h-4"/></svg>',
  ask: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M9.6 9.2a2.5 2.5 0 114 2c-.9.6-1.6 1.1-1.6 2.3M12 17h.01"/></svg>',
};
let store, engine, info = { version: '0', build: 0 }, route = { name: 'home' }, lastAuto = 0, previewGeneration = 0, previewObjectUrl = null;

function toast(text, bad) { const t = $('#toast'); t.innerHTML = `<div class="${bad ? 'bad' : ''}">${esc(text)}</div>`; clearTimeout(toast.t); toast.t = setTimeout(() => { t.innerHTML = ''; }, bad ? 5000 : 2600); }
let updateMoreOpen = false;   // "More update options" stays open when sync redraws Settings
let pendingAnswer = null;   // 1.0.17: a question closed with Back or by another sheet answers "no"
const answerNo = () => { if (pendingAnswer) { const r = pendingAnswer; pendingAnswer = null; r(false); } };
async function applyAppearance() {
  if (!store) return;
  const [theme, density] = await Promise.all([store.meta('ui_theme'), store.meta('ui_density')]);
  document.documentElement.dataset.theme = theme && theme !== 'system' ? theme : '';
  document.documentElement.classList.toggle('density-compact', density === 'compact');
}
function sheet(html) { answerNo(); if (previewObjectUrl) { URL.revokeObjectURL(previewObjectUrl); previewObjectUrl = null; } const l = $('#layer'); l.innerHTML = `<div class="sheet" role="dialog" aria-modal="true">${html}</div>`; l.onclick = e => { if (e.target === l || e.target.closest('[data-close]')) closeSheet(); }; return l.firstChild; }
function closeSheet() { answerNo(); if (previewObjectUrl) { URL.revokeObjectURL(previewObjectUrl); previewObjectUrl = null; } $('#layer').innerHTML = ''; }
function confirmSheet(title, text, yes, danger) { return new Promise(res => { const s = sheet(`<h2>${esc(title)}</h2><p class="muted" style="margin-bottom:14px">${esc(text)}</p><div class="row-btns"><button class="btn" data-close style="flex:1">Cancel</button><button class="btn ${danger ? 'danger' : 'primary'}" id="cfYes" style="flex:1">${esc(yes)}</button></div>`); pendingAnswer = res; $('#cfYes', s).onclick = () => { pendingAnswer = null; closeSheet(); res(true); }; $('#layer').addEventListener('click', e => { if (e.target.id === 'layer' || e.target.closest('[data-close]')) res(false); }, { once: true }); }); }
const go = (name, p = {}) => { route = { name, ...p }; forcedInsight = null; updateMoreOpen = false; render(); window.scrollTo(0, 0); };
async function render() { try { await ({ home: Home, ledger: Ledger, entry: Entry, settings: Settings, hisab: Hisab, udhaar: Udhaar, party: PartyLedger, projects: ProjectSummary, stages: StageHisaab, weekly: WeeklyReport, assistant: Assistant, pages: MyPages, page: MyPage, attention: Attention }[route.name] || Home)(); } catch (e) { $('#app').innerHTML = `<div class="page"><div class="notice bad">${esc(e.message || e)}</div><button class="btn" id="rh">Back to registers</button></div>`; $('#rh').onclick = () => go('home'); } }

// ---- sync
// 2.9.x: after each sync, tell the computer what is stuck on this phone, so the owner sees it there too.
// Only to a computer that asks for it (hello.phone_attention); each report replaces the last.
async function reportAttention() {
  if (!await store.meta('pc_phone_attention')) return;
  const a = await store.attention(), nv = await store.missingVouchers();
  const items = [
    ...a.files.map(x => ({ kind: 'receipt', description: x.description || x.name, register: x.register, reason: x.error || x.status })),
    ...a.entries.map(x => ({ kind: 'entry', description: x.description, date: x.date, amount: Number.isInteger(x.amount) ? x.amount : undefined, register: x.register, reason: x.error || x.status })),
    ...a.edits.map(x => ({ kind: 'edit', description: x.description, date: x.date, amount: Number.isInteger(x.amount) ? x.amount : undefined, register: x.register, reason: x.error || x.status })),
    ...nv.items.map(x => ({ kind: 'voucher', description: x.description, date: x.date, amount: Number.isInteger(x.amount) ? x.amount : undefined, register: x.register, reason: 'No voucher number yet' })),
  ];
  await engine.call('phone_attention', { items: items.slice(0, 60), total: items.length });
}
async function syncNow(manual) {
  const st = await engine.state(); if (!st.paired) { if (manual) toast('Pair this phone with the computer first.', true); return; }
  lastAuto = Date.now(); const p = engine.sync(); refreshBar(); const r = await p;
  if (manual) toast(r.ok ? 'Up to date with the computer' : r.error, !r.ok);
  const views = ['home', 'ledger', 'settings', 'hisab', 'udhaar', 'party', 'projects', 'stages', 'weekly', 'pages', 'page', 'attention'];
  const canRender = () => views.includes(route.name) && !$('#layer').firstChild;
  if (r.ok) reportAttention().catch(() => {});
  // Settings shows no snapshot, and re-drawing it would wipe an answer on screen (Check the computer, update state).
  if (r.ok) refreshAllSnapshots(store, engine).then(() => { if (canRender() && route.name !== 'settings') render(); }).catch(() => {});
  if (r.ok) Pages.refreshPcPages(store, engine).then(() => { if (['pages', 'page'].includes(route.name) && !$('#layer').firstChild) render(); }).catch(() => {});
  if (canRender()) render(); else refreshBar();
}
const autoSync = () => { if (Date.now() - lastAuto > 20000) syncNow(false); };
async function barHtml() {
  const st = await engine.state(), c = await store.counts();
  if (!st.paired) return `<div class="sync"><span class="dot"></span><div class="t"><b>Not paired with a computer</b><span>Entries are saved on this phone until you pair.</span></div><button class="btn sm primary" data-go="settings">Pair</button></div>`;
  const waiting = c.pending + c.files + c.edits_waiting, parts = [];
  if (c.edits_waiting) parts.push(`${c.edits_waiting} proposed edits waiting`);
  if (c.pending) parts.push(`${c.pending} ${c.pending === 1 ? 'entry' : 'entries'} waiting`); if (c.files) parts.push(`${c.files} receipt${c.files === 1 ? '' : 's'} waiting`);
  if (c.failed + c.files_failed) parts.push(`${c.failed + c.files_failed} failed`); if (c.attention) parts.push(`${c.attention} need review`);
  const needsReview = c.failed + c.files_failed + c.attention;
  const cls = st.syncing ? 'busy' : st.last_error || needsReview ? 'bad' : 'ok';
  const title = st.syncing ? (st.progress || 'Syncing…') : needsReview ? 'Needs attention' :
    st.last_error ? (waiting ? 'Saved locally · waiting for connection' : 'Computer unavailable') :
    waiting ? 'Waiting to sync' : st.last_sync ? 'Synced to Windows' : 'Ready to sync';
  const sub = st.syncing ? '' : (st.last_error ? esc(st.last_error) + ' · ' : '') + 'Last sync ' + esc(ago(st.last_sync)) + (parts.length ? ' · ' + esc(parts.join(', ')) : '');
  return `<div class="sync"><span class="dot ${cls}"></span><div class="t"><b>${esc(title)}</b><span>${sub}</span></div>${needsReview && !st.syncing ? '<button class="btn sm primary" id="attBtn">Review</button>' : ''}<button class="btn sm" id="syncBtn" ${st.syncing ? 'disabled' : ''}>Sync now</button></div>`
    + (st.epoch_notice ? `<div class="notice">${esc(st.epoch_notice)} <button class="btn sm" id="epochOk">OK</button></div>` : '');
}
async function refreshBar() { const el = $('#syncBar'); if (!el) return; el.innerHTML = await barHtml(); bindBar(); }
function bindBar() {
  $('#syncBtn')?.addEventListener('click', () => syncNow(true));
  $('#attBtn')?.addEventListener('click', () => go('attention'));
  $('#epochOk')?.addEventListener('click', async () => { await store.setMeta('epoch_notice', ''); refreshBar(); });
  $$('[data-go]').forEach(b => b.onclick = () => go(b.dataset.go));
}
const statusChip = r => r.status === 'pending' ? `<span class="chip pending">${r.sent ? 'Waiting for Windows confirmation' : 'Saved locally'}</span>` : r.status === 'failed' ? '<span class="chip bad">Failed</span>' : r.status === 'conflict' ? '<span class="chip bad">Conflict</span>'
  : r.status === 'missing' ? '<span class="chip bad">Not on computer</span>' : r.unpaid ? '<span class="chip warn">Unpaid</span>' : r.confirmed ? '' : '<span class="chip ok">Synced</span>';

// ---- registers
/* Quiet Precision: persistent mobile navigation using existing routes only. */
function mobileTabs(active, addLedger, chooseRegister = false){
  const items=[
    ['home','⌂','Home'],['registers','▤','Registers'],['add','+','Add'],['settings','⚙','Settings']
  ];
  return `<nav class="qp-mobile-tabs" aria-label="Main navigation">${items.map(([name,icon,label])=>`
    <button type="button" data-qp-nav="${name}" ${name==='add' ? `data-add-ledger="${esc(addLedger||'')}" ${addLedger || chooseRegister ? '' : 'disabled'}` : ''}
      ${active===name?'aria-current="page"':''} aria-label="${label}" class="${name==='add'?'qp-mobile-tab-add':''}">
      <span class="qp-tab-icon" aria-hidden="true">${icon}</span><span>${label}</span>
    </button>`).join('')}</nav>`;
}
function bindMobileTabs(registers = []){
  document.querySelectorAll('[data-qp-nav]').forEach(button => button.onclick=()=>{
    switch(button.dataset.qpNav){
      case 'home': go('home'); break;
      case 'registers': go('home',{focusRegisters:true}); break;
      case 'add':
        if (button.dataset.addLedger) go('entry', { ledger: button.dataset.addLedger });
        else if (registers.length) {
          const chooser = sheet(`<h2>Choose a register</h2><div class="card">${registers.map(l => `<button class="item" data-add-register="${esc(l.id)}"><span class="m"><b>${esc(l.name)}</b><span>${l.type === 'plot' ? 'Plot register' : 'General register'}</span></span></button>`).join('')}</div><button class="btn" data-close>Cancel</button>`);
          $$('[data-add-register]', chooser).forEach(choice => choice.onclick = () => {
            closeSheet(); go('entry', { ledger: choice.dataset.addRegister });
          });
          $('[data-add-register]', chooser)?.focus();
        }
        break;
      case 'settings': go('settings'); break;
    }
  });
}

async function Home() {
  const homeRoute = route;
  const ls = await store.ledgers();
  const groups = [['Plot registers', ls.filter(l => l.type === 'plot')], ['General registers', ls.filter(l => l.type !== 'plot')]];
  const primary = ls[0] || null, plots = ls.filter(l => l.type === 'plot');
  const pending = ls.reduce((sum,l) => sum + Number(l.pending_count || 0),0);
  const recent = await store.recentEntries();
  const syncBar = await barHtml(), upd = await knownUpdate();
  // Budget alerts (2.9.x): from the computer's Stage Hisaab copy saved at the last sync; nothing is worked out here.
  const alerts = ((await readSnapshot(store, engine, 'stages')).data?.alerts) || [];
  const noVoucher = (await store.missingVouchers()).items.length;
  if (route !== homeRoute) return;
  const hasEntries = ls.some(l => l.count || l.pending_count || l.attention);
  $('#app').innerHTML = `<div class="bar qp-mobile-topbar">
    <div class="qp-mobile-brand"><span class="qp-mobile-logo" aria-hidden="true"></span><h1>Diwan-e-Hisaab</h1></div>
    <div class="qp-mobile-top-actions"><button class="icon-btn" id="hAsk" aria-label="Ask the guide">${I.ask}</button><button class="icon-btn" id="hSet" aria-label="Settings">${I.gear}</button></div>
  </div>
  <div class="page qp-mobile-home">
    <div id="syncBar">${syncBar}</div>
    ${ls.length ? (() => { const sum = list => list.reduce((s, l) => s + Number(l.total || 0), 0);   // summary cards (FreshBooks-like layout)
      return `<section class="fb-kpis" aria-label="Summary"><div class="fb-kpi wide"><span>Total across registers</span><b class="num">${money(sum(ls))}</b><small>${ls.length} ${ls.length === 1 ? 'register' : 'registers'}</small></div><div class="fb-kpi"><span>Projects</span><b class="num">${money(sum(groups[0][1]))}</b></div><div class="fb-kpi"><span>General</span><b class="num">${money(sum(groups[1][1]))}</b></div>${pending ? `<div class="fb-kpi wide warn"><span>Waiting to sync</span><b>${pending} ${pending === 1 ? 'entry' : 'entries'}</b><small>Saved on this phone</small></div>` : ''}</section>`; })() : ''}
    ${plots.length ? `<button type="button" class="card assistant-entry" id="hAssistant"><b>Books Assistant</b><span>Likh kar ya bill ki photo se entry · write it or take a bill photo · works offline</span></button>` : ''}
    ${ls.length ? `<section class="qp-mobile-quick"><div class="qp-mobile-section-title"><div><span class="qp-mobile-kicker">QUICK ENTRY</span><h3>Add an expense</h3></div></div><form id="qkForm" class="card qp-settings-card">
      <div class="field"><label for="qkLedger">Register</label><select class="input" id="qkLedger">${ls.map(l => `<option value="${esc(l.id)}">${esc(l.name)}</option>`).join('')}</select></div>
      <div class="field"><label for="qkDesc">Description</label><input class="input" id="qkDesc" maxlength="500" required placeholder="e.g. Bricks"></div>
      <div class="grid2"><div class="field"><label for="qkAmt">Amount (Rs)</label><input class="input" id="qkAmt" inputmode="numeric" required></div><div class="field"><label for="qkDate">Date</label><input class="input" id="qkDate" type="date" value="${today()}"></div></div>
      <div class="row-btns" style="margin-top:10px"><button class="btn" data-close-form type="button">Clear</button><button class="btn primary" type="submit">Quick add</button></div><p id="qkMsg" class="small muted" role="status"></p></form></section>` : ''}
    ${upd ? `<button type="button" class="kb-update-ready" id="hUpdate"><strong>Diwan-e-Hisaab ${esc(upd.version)} is available</strong><span>Signed update checked automatically. Tap to download (${(upd.size / 1048576).toFixed(1)} MiB); Android asks before installing.</span></button>` : ''}
    ${primary ? `<section class="qp-mobile-feature" aria-label="Register summary">
      <div class="qp-mobile-feature-top"><span class="qp-mobile-feature-label">Confirmed balance</span></div>
      <h3>${esc(primary.name)}</h3><div class="qp-mobile-feature-total num">${money(primary.total)}</div>
      <p>${primary.count} ${primary.count === 1 ? 'entry' : 'entries'} on computer${primary.pending_count ? ` · ${primary.pending_count} pending sync` : ''}</p>
      <button class="qp-mobile-feature-action" id="hOpenPrimary">Open register <span aria-hidden="true">→</span></button>
    </section>` : ''}
    ${alerts.length ? `<button type="button" class="card sg-alerts" id="hAlerts" data-go="stages"><b>Budget alert${alerts.length === 1 ? '' : 's'}</b>${alerts.slice(0, 3).map(a => `<span class="sg-alert ${a.level}"><i>${a.level === 'over' ? 'Over' : 'Near'} ${esc(String(Math.round(a.percent)))}%</i> ${esc(a.kind === 'project' ? 'Plot budget · ' + a.ledger : a.name + ' · ' + a.ledger)}</span>`).join('')}${alerts.length > 3 ? `<span class="small muted">${alerts.length - 3} more in Stage Hisaab</span>` : ''}</button>` : ''}
    ${noVoucher ? `<button type="button" class="card sg-alerts nv-home" id="hNoVoucher" data-go="attention"><b>${noVoucher} ${noVoucher === 1 ? 'entry' : 'entries'} without a voucher number</b><span class="small muted">Give them numbers in one go</span></button>` : ''}
    ${pending ? `<div class="qp-mobile-pending"><strong>${pending} ${pending === 1 ? 'entry' : 'entries'} awaiting sync</strong><span>Saved locally; amounts will be confirmed after syncing with Windows.</span></div>` : ''}
    <div class="qp-mobile-section-title" id="qpHomeInsights"><div><span class="qp-mobile-kicker">WINDOWS HISAB</span><h3>Financial views</h3></div><span class="qp-mobile-count">READ ONLY</span></div>
    <div class="qp-insight-grid" id="qbInsightMenu">
      <button class="qp-insight-tile" data-go="hisab"><span class="qp-insight-icon">∑</span><b>Mera Hisaab</b><span>Expenses, Cash/Bank, balances</span></button>
      <button class="qp-insight-tile" data-go="udhaar"><span class="qp-insight-icon">₨</span><b>Udhaar</b><span>Supplier bills and remaining</span></button>
      <button class="qp-insight-tile" data-go="party"><span class="qp-insight-icon">◎</span><b>Party Ledger</b><span>Every supplier transaction</span></button>
      <button class="qp-insight-tile" data-go="projects"><span class="qp-insight-icon">▦</span><b>Project Summary</b><span>Project-wise spending</span></button>
      <button class="qp-insight-tile sg-tile" data-go="stages" id="hStages"><span class="qp-insight-icon">▤</span><b>Stage Hisaab</b><span>Stage cost, material on site, budget</span></button>
      <button class="qp-insight-tile sg-tile" data-go="weekly" id="hWeekly"><span class="qp-insight-icon">7</span><b>${new Date().getDay() === 0 ? 'This week\'s report is ready' : 'Weekly report'}</b><span>Spent, stock used, entries not complete · Monday to Sunday</span></button>
    </div>
    <button type="button" class="card assistant-entry mp-entry" data-go="pages" id="hPages"><b>My Pages</b><span>Pages you make from words: kharcha by month, category, stage · computer and phone · read only</span></button>
    <div class="qp-mobile-section-title" id="qpHomeRegisters"><div><span class="qp-mobile-kicker">YOUR REGISTERS</span><h3>All registers</h3></div><span class="qp-mobile-count">${ls.length}</span></div>
    ${ls.length ? groups.filter(g => g[1].length).map(([t, list]) => `<section class="qp-mobile-group"><div class="qp-mobile-group-label">${t}</div><div class="card qp-mobile-registers">${list.map(l => `<button class="item" data-l="${esc(l.id)}"><div class="m"><b>${esc(l.name)}</b><span>${l.count} entries on computer${l.pending_count ? ` · <b style="display:inline">${l.pending_count} not yet on computer</b>` : ''}${l.attention ? ` · ${l.attention} need review` : ''}</span></div>
      <div class="e"><b class="num">${money(l.total)}</b>${l.pending_count ? `<span class="num">${l.pending_net < 0 ? '−' : '+'} ${money(Math.abs(l.pending_net))} on phone</span>` : ''}</div></button>`).join('')}</div></section>`).join('')
      : `<div class="empty"><b>No registers yet</b>Pair this phone with Diwan-e-Hisaab on your computer, then sync. Your registers will be kept here for offline use.</div>`}
    ${recent.length ? `<div class="label">Recently added</div><div class="card" id="hRecentList">${recent.map(row => rowHtml(row, row.register_name)).join('')}</div>` : hasEntries ? '<div class="label">Recently added</div><div class="empty">No entries have a recorded creation time. Open a register to see them.</div>' : ''}
  </div>${mobileTabs(homeRoute.focusRegisters ? 'registers' : 'home', ls.length === 1 ? primary.id : '', ls.length > 1)}`;
  $('#hAssistant')?.addEventListener('click', () => {
    if (plots.length === 1) return go('assistant', { id: plots[0].id });
    const chooser = sheet(`<h2>Books Assistant</h2><div class="card">${plots.map(l => `<button class="item" data-assistant="${esc(l.id)}"><span class="m"><b>${esc(l.name)}</b><span>Plot register</span></span></button>`).join('')}</div><button class="btn" data-close>Cancel</button>`);
    $$('[data-assistant]', chooser).forEach(choice => choice.onclick = () => { closeSheet(); go('assistant', { id: choice.dataset.assistant }); });
  });
  $('#hUpdate')?.addEventListener('click', () => go('settings', { startDownload: true })); $('#hSet').onclick = () => go('settings'); $('#hAsk').onclick = () => askGuide();
  $('#qkForm')?.addEventListener('submit', async e => {
    e.preventDefault();
    const msg = $('#qkMsg'); const button = $('[type=submit]', $('#qkForm'));
    button.disabled = true;
    try {
      const l = ls.find(x => x.id === $('#qkLedger').value) || primary;
      const amount = Number(String($('#qkAmt').value).replace(/,/g, '').trim());
      if (!Number.isFinite(amount) || amount <= 0) throw new Error('Enter an amount greater than zero.');
      const cats = await store.categories(l.type);
      const line = { description: $('#qkDesc').value.trim(), category: defaultCategory(cats), subcategory: '', qty: '', unit: '', rate: '', amount: String(amount), direction: 'expense', manual: true };
      if (!line.description) throw new Error('Enter a description.');
      await store.saveGroup({ ledger_id: l.id, date: $('#qkDate').value || today(), voucher: '', provisional: l.type === 'plot', lines: [line] });
      $('#qkDesc').value = ''; $('#qkAmt').value = ''; msg.textContent = 'Saved on this phone.';
      toast('Saved on this phone'); syncNow(false); render();
    } catch (err) { msg.textContent = err.message || String(err); }
    finally { button.disabled = false; }
  });
  $('[data-close-form]')?.addEventListener('click', () => { $('#qkDesc').value = ''; $('#qkAmt').value = ''; $('#qkMsg').textContent = ''; });
  $('#hOpenPrimary')?.addEventListener('click', () => go('ledger', { id: primary.id }));
  $$('[data-l]').forEach(b => b.onclick = () => go('ledger', { id: b.dataset.l }));
  $$('#hRecentList [data-e]').forEach(button => button.onclick = async () => {
    const summary = recent.find(row => row.id === button.dataset.e);
    button.disabled = true;
    try {
      const view = await store.view(summary.ledger_id);
      if (!button.isConnected || route !== homeRoute) return;
      const row = view.items.find(item => item.id === summary.id);
      if (row && view.ledger) await detail(row.id, row, view.ledger);
      else { toast('This entry is no longer available.', true); render(); }
    } catch (error) { toast(error.message || String(error), true); }
    finally { button.disabled = false; }
  });
  bindBar(); bindMobileTabs(ls);
  if(route.focusRegisters) $('#qpHomeRegisters')?.scrollIntoView({block:'start'});
}

// ---- read-only Windows financial views (issue #79)
// A refresh can fail while a verified copy still exists. Carry the failed refresh into the
// next render so the screen shows the cached figures together with the offline/stale warning.
let forcedInsight = null;
/* Ask the guide (Android 1.0.19 + Windows 2.8.4): how-to questions answered by the computer's accounting guide and
   the AI it uses (its own model or the owner's AI server over Tailscale). ONE answer at a time; a new question or
   closing the sheet stops the previous one. Amount questions point to Hisab. Read-only. */
const pause = ms => new Promise(r => setTimeout(r, ms));
function guideError(err) {
  const m = String(err && err.message || err);
  if (/unknown_route/.test(m)) return 'Update Diwan-e-Hisaab on the computer (2.8.4 or later) to ask from the phone.';
  if (err instanceof SyncUnavailable) return 'The computer could not be reached. Open Diwan-e-Hisaab on the computer and connect to the same Wi‑Fi, or turn on Tailscale.';
  return syncMessage(err);
}
function paintGuide(out, a) {
  const live = a.state === 'starting' || a.state === 'writing';
  const routine = a.route === 'chat' || a.route === 'explain';   // Windows 2.8.5+: the owner's AI server, any question
  const useModel = !!a.model && (routine || !(a.state === 'error' && !a.text));
  const server = a.source === 'server';
  const head = a.route === 'explain' ? 'Your figures, explained · your AI server' : a.route === 'chat' ? 'AI answer · your AI server'
    : useModel ? (server ? 'AI guide · your AI server' : 'AI guide · on the computer') : 'Accounting guide';
  const note = a.state === 'starting' ? `<p class="small muted">${server ? 'Asking your AI server…' : 'Starting the AI on the computer…'} the first answer can take a few seconds.</p>`
    : a.state === 'error' ? `<p class="small muted">The AI could not answer (${esc(a.error || 'engine problem')})${/[.?!]$/.test(a.error || '') ? '' : '.'}${routine ? '' : ' The built-in guide is shown instead.'}</p>`
    : a.state === 'stopped' ? '<p class="small muted">Stopped.</p>' : '';
  const rate = a.state !== 'done' || !a.model || !a.text ? ''
    : a.rated ? `<p class="small muted ag-rated">${a.rated === 'good' ? 'Marked as right' : 'Marked as wrong'}. Saved on the computer to teach the AI.</p>`
    : `<div class="ag-rate"><span class="small muted">Was this answer right?</span><button type="button" class="btn sm" id="agGood">Right</button><button type="button" class="btn sm" id="agBad">Wrong</button></div>
       <form class="ag-fix" id="agFix" hidden><label class="small muted" for="agFixText">The right answer (optional). The AI will use it for similar questions.</label>
       <textarea class="input" id="agFixText" rows="3" maxlength="1000"></textarea><div class="ag-rate"><button type="submit" class="btn sm primary">Save</button><button type="button" class="btn sm" id="agFixCancel">Cancel</button></div></form>`;
  out.innerHTML = `<div class="card ag-answer" data-ag="${esc(a.id || '')}"><div class="ag-head"><b>${head}</b>${live ? '<button type="button" class="btn sm" id="agStop">Stop</button>' : ''}</div>
    <p class="ag-text">${esc(useModel ? (a.text || '') : a.guide)}${live ? '<span class="ag-caret" aria-hidden="true"></span>' : ''}</p>
    ${a.removed ? '<p class="small muted">Some amounts were left out because they did not come from your entries.</p>' : ''}
    ${a.route === 'explain' ? '<p class="small muted">Figures calculated on the computer from your entries. Open <strong>Hisab</strong> for the full list.</p>' : ''}
    ${a.route === 'chat' ? '<p class="small muted">General advice. Confirm rates and site decisions locally; ask an engineer about the structure.</p>' : ''}
    ${note}<p class="small muted">Guidance only — nothing in your books was changed.</p>${rate}</div>`;
  const stop = $('#agStop', out); if (stop) stop.onclick = () => engine.aiStop(a.id).catch(() => {});
  const save = async (good, better) => {
    try { const r = await engine.aiRate(a.id, good, better); if (r && r.ok === false) throw new Error(r.error || 'Could not save.'); a.rated = good ? 'good' : 'wrong'; paintGuide(out, a); }
    catch (err) { toast(/unknown_route/.test(String(err && err.message || err)) ? 'Update Diwan-e-Hisaab on the computer (2.8.5 or later) to rate answers.' : guideError(err), true); }
  };
  const good = $('#agGood', out), fix = $('#agFix', out);
  if (good) {
    good.onclick = () => save(true, '');
    $('#agBad', out).onclick = () => { fix.hidden = false; $('#agFixText', out).focus(); };
    $('#agFixCancel', out).onclick = () => { fix.hidden = true; };
    fix.onsubmit = e => { e.preventDefault(); save(false, $('#agFixText', out).value.trim()); };
  }
}
function askGuide() {
  const s = sheet(`<h2>Ask the guide</h2><p class="muted small" style="margin-bottom:10px">Ask how to record something, why spending went up, or any building question. The computer answers; nothing in your books is changed.</p>
    <form id="agForm" class="ag-form"><input class="input" id="agQ" maxlength="500" autocomplete="off" enterkeyhint="send" placeholder="e.g. advance kaise likhun · is mahine kharcha zyada kyun" aria-label="Your question"><button class="btn primary" type="submit">Ask</button></form>
    <div id="agOut" role="status" aria-live="polite"></div>
    <div class="row-btns" style="margin-top:12px"><button class="btn" data-close style="flex:1">Close</button></div>`);
  const out = $('#agOut', s);
  let seq = 0, cur = null;
  $('#agForm', s).onsubmit = async e => {
    e.preventDefault();
    const q = $('#agQ', s).value.trim(); if (!q) return;
    const my = ++seq; if (cur) { engine.aiStop(cur).catch(() => {}); cur = null; }
    out.innerHTML = '<p class="small muted">Asking the computer…</p>';
    let a;
    try { a = await engine.aiAsk(q); } catch (err) { if (my === seq && out.isConnected) out.innerHTML = `<div class="notice bad">${esc(guideError(err))}</div>`; return; }
    if (my !== seq || !out.isConnected) { if (a && a.id) engine.aiStop(a.id).catch(() => {}); return; }
    if (a.route === 'data') { out.innerHTML = '<div class="notice">This looks like a question about your amounts. Open <strong>Hisab</strong> on the home screen for totals by head, month and register.</div>'; return; }
    cur = a.id; paintGuide(out, a);
    while (a.state === 'starting' || a.state === 'writing') {
      await pause(600);
      if (my !== seq || !out.isConnected) { engine.aiStop(a.id).catch(() => {}); return; }   // newer question, or the sheet was closed
      try { a = await engine.aiAnswer(a.id); } catch (err) { if (my === seq && out.isConnected) out.innerHTML = `<div class="notice bad">${esc(guideError(err))}</div>`; return; }
      if (my !== seq || !out.isConnected) return;
      if (a.state === 'replaced') { out.innerHTML = '<div class="notice">Another question was asked on the computer at the same time. Ask again.</div>'; return; }
      paintGuide(out, a);
    }
    cur = null;
  };
  setTimeout(() => $('#agQ', s)?.focus(), 60);
  return s;
}

async function insightSnapshot(view, body = {}, refresh = false) {
  const key = view + ':' + JSON.stringify(body || {});
  // The result of the last Refresh stays shown until the screen is left or refreshed again. It used to be
  // used once, so a render started by the sync bar at the same time could paint the older cached copy
  // and hide the Offline notice (found by the UX review, 2026-12-05).
  if (!refresh && forcedInsight && forcedInsight.key === key) return forcedInsight.snap;
  const snap = await readSnapshot(store, engine, view, { body, refresh });
  // A Refresh that finished while this read was waiting wins: the screen is painted right after this returns.
  if (!refresh && forcedInsight && forcedInsight.key === key) return forcedInsight.snap;
  return snap;
}

function insightShell({ title, sub, snap, content }) {
  const stamp = snap.generated_at ? `Windows data ${dmy(snap.generated_at.slice(0, 10))}` : 'No saved Windows data';
  const last = snap.last_synced ? `Last synced ${ago(snap.last_synced)}` : 'Never synced on this phone';
  const notice = snap.stale || snap.offline || snap.error
    ? `<div class="notice ${snap.offline || snap.error ? 'bad' : ''}" id="iStale"><b>${snap.offline ? 'Offline / no fresh Windows answer' : 'This snapshot may be outdated'}</b><span>${esc(last)} · ${esc(stamp)}. ${snap.error ? esc(snap.error) : 'Figures are the last verified copy from Windows; do not treat them as current until sync succeeds.'}</span></div>`
    : `<div class="notice" id="iFresh"><b>Read-only Windows snapshot</b><span>${esc(last)} · ${esc(stamp)}. Calculated on the computer, not on this phone.</span></div>`;
  return `<div class="bar qp-mobile-topbar">
    <button class="icon-btn" id="iBack" aria-label="Back">${I.back}</button>
    <h1>${esc(title)}</h1><span class="qp-readonly">READ ONLY</span>
  </div>
  <div class="page qp-mobile-home">
    <div id="syncBar"></div>
    <div class="qp-insight-head"><div><span class="qp-mobile-kicker">WINDOWS HISAB</span><h2>${esc(sub)}</h2></div><button class="btn sm" id="iRefresh">Refresh</button></div>
    ${notice}
    ${content}
  </div>${mobileTabs('home')}`;
}

async function bindInsightShell(snap) {
  $('#iBack').onclick = () => go('home');
  $('#iRefresh').onclick = async () => {
    const button = $('#iRefresh'); button.disabled = true; button.textContent = 'Refreshing…';
    try {
      forcedInsight = { key: snap.view + ':' + JSON.stringify(snap.body || {}),
        snap: await readSnapshot(store, engine, snap.view, { body: snap.body || {}, refresh: true }) };
      render();
    } catch (error) {
      forcedInsight = null; toast(error.message || String(error), true);
      button.disabled = false; button.textContent = 'Refresh';
    }
  };
  await refreshBar(); bindMobileTabs();
}

function emptyInsight(title, detail) {
  return `<div class="empty"><b>${esc(title)}</b>${esc(detail)}</div>`;
}

// Stage Hisaab (2.9.x): each Plot's stages, what they cost, material on site and the budget, from the computer's
// Construction Stock at the last sync. Read only; works offline from the saved copy.
async function StageHisaab() {
  const here = route;
  const snap = await insightSnapshot('stages', {}, Boolean(route.refresh));
  if (route !== here) return;
  if (/unknown insights view/i.test(snap.error || '')) snap.error = 'Update Diwan-e-Hisaab on the computer to see Stage Hisaab on the phone.';
  const plots = (snap.data && snap.data.plots) || [];
  const plot = plots.find(p => p.id === route.plot) || plots[0];
  // Construction Stock keeps names and units in a plain form (cement, bag); show them as the owner writes them.
  const name = s => String(s || '').replace(/^\p{Ll}/u, c => c.toUpperCase());
  const unit = (u, n) => { u = String(u || ''); return Number(n) !== 1 && /^(bag|ton|dumper|truck|length|brick|trolley|piece)$/i.test(u) ? u + 's' : u; };
  const monthName = m => { const [y, mo] = String(m).split('-').map(Number); return mo ? ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][mo - 1] + ' ' + y : String(m); };
  const qty = q => { const n = q.quantity ?? q.available; return `${esc(String(n))} ${esc(unit(q.unit, n))}`; };
  let content;
  if (!snap.data) content = emptyInsight('No Stage Hisaab yet', 'Pair and sync once to load the stages from the computer.');
  else if (!plot) content = emptyInsight('No Plot registers', 'Stages show for Plot registers that use Construction Stock on the computer.');
  else {
    const b = plot.budget || {};
    const used = b.target ? Math.round(b.used_percent || 0) : null;
    const groups = [];
    for (const r of plot.stages) { let g = groups.find(x => x.stage === r.stage); if (!g) groups.push(g = { stage: r.stage, rows: [], cost: 0 }); g.rows.push(r); g.cost += r.cost; }
    content = `${plots.length > 1 ? `<div class="sg-plots" role="tablist">${plots.map(p => `<button class="chip ${p.id === plot.id ? 'ok' : ''}" data-sg-plot="${esc(p.id)}" role="tab" aria-selected="${p.id === plot.id}">${esc(p.name)}</button>`).join('')}</div>` : ''}
    <section class="qp-insight-hero">
      <span class="qp-insight-kicker">${esc(plot.name)} · cost on stages</span>
      <div class="qp-insight-total num">${money(plot.stage_cost)}</div>
      <p>${plot.stages.length} stage line${plot.stages.length === 1 ? '' : 's'}${plot.current_stage ? ` · now on ${esc(plot.current_stage.stage)} – ${esc(plot.current_stage.substage)}` : ''}</p>
      ${plot.unpriced_lines ? `<span class="chip bad">${plot.unpriced_lines} line${plot.unpriced_lines === 1 ? '' : 's'} without a price</span>` : ''}
    </section>
    ${used !== null ? `<div class="card sg-budget" id="sgBudget"><div class="sg-row"><b>Plot budget</b><span class="num">${money(b.actual)} of ${money(b.target)}</span></div>
      <div class="sg-meter" role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.min(used, 100)}" aria-label="Budget used"><i style="width:${Math.min(used, 100)}%" class="${used >= 100 ? 'over' : used >= 80 ? 'near' : ''}"></i></div>
      <div class="sg-row small"><span>${used}% used</span><span class="num">${b.remaining < 0 ? `${money(-b.remaining)} over` : `${money(b.remaining)} left`}</span></div></div>` : ''}
    ${groups.length ? groups.map(g => `<div class="label sg-label"><span>${esc(g.stage)}</span><span class="num">${money(g.cost)}</span></div><div class="card">${g.rows.map(r => `<div class="item sg-item" data-sg-stage="${esc(r.stage + ' - ' + r.substage)}"><div class="m">
        <b>${esc(r.substage)}${r.completed_on ? ` <span class="chip ok">Done ${dmy(r.completed_on)}</span>` : ''}</b>
        <span>${Object.entries(r.breakdown).map(([k, v]) => `${esc(k)} ${money(v)}`).join(' · ') || 'No cost yet'}</span>
        ${r.quantities.length ? `<span>${r.quantities.map(q => `${esc(name(q.item))} ${qty(q)}`).join(' · ')}</span>` : ''}
        ${r.work_unit_costs.filter(w => w.cost_per_unit).map(w => `<span>${money(Number(w.cost_per_unit))} per ${esc(w.unit)} of ${esc(name(w.item))}</span>`).join('')}
        ${r.unpriced_lines ? `<span class="sg-warn">${r.unpriced_lines} line${r.unpriced_lines === 1 ? '' : 's'} without a price: cost is at least this</span>` : ''}
      </div><div class="e"><b class="num">${money(r.cost)}</b></div></div>`).join('')}</div>`).join('')
      : emptyInsight('No stage costs yet', 'Issue material or record labour to a stage in Construction Stock on the computer.')}
    ${(plot.rates || []).length ? `<div class="label">Rates</div><div class="card" id="sgRates">${plot.rates.map(r => {
        const up = r.change_percent === null ? '' : Number(r.change_percent) > 0 ? 'bad' : Number(r.change_percent) < 0 ? 'ok' : '';
        const cheapest = r.suppliers.length > 1 ? r.suppliers[0] : null;
        return `<details class="item sg-rate" data-sg-rate="${esc(r.item)}"><summary><div class="m"><b>${esc(name(r.item))}</b>
          <span>${money(Number(r.latest_rate))} per ${esc(r.per)} · ${dmy(r.latest_date)}${r.latest_supplier ? ` · ${esc(r.latest_supplier)}` : ''}</span>
          <span>Average ${money(Number(r.average_rate))} over ${r.buys} purchase${r.buys === 1 ? '' : 's'}${cheapest ? ` · lowest: ${esc(cheapest.supplier || 'No supplier name')}` : ''}</span></div>
          <div class="e">${r.change_percent !== null ? `<span class="chip ${up}">${Number(r.change_percent) > 0 ? '+' : ''}${esc(r.change_percent)}%</span>` : ''}</div></summary>
          <div class="sg-rate-body"><b>By month</b>${r.months.map(m => `<div class="sg-row small"><span>${esc(monthName(m.month))} · ${esc(String(m.quantity))} ${esc(unit(r.unit, m.quantity))}</span><span class="num">${money(Number(m.rate))}</span></div>`).join('')}
          <b>By supplier</b>${r.suppliers.map(s => `<div class="sg-row small"><span>${esc(s.supplier || 'No supplier name')} · ${s.buys} purchase${s.buys === 1 ? '' : 's'}</span><span class="num">${money(Number(s.rate))}</span></div>`).join('')}</div></details>`; }).join('')}</div>`
      : ''}
    <div class="label">Material on site</div>
    ${plot.stock.length ? `<div class="card" id="sgStock">${plot.stock.map(s => `<div class="item"><div class="m"><b>${esc(name(s.item))}${s.specification ? ` · ${esc(s.specification)}` : ''}</b>${Number(s.reserved) ? `<span>${esc(String(s.reserved))} ${esc(unit(s.unit, s.reserved))} kept for a stage · ${esc(String(s.free))} ${esc(unit(s.unit, s.free))} free</span>` : ''}</div><div class="e"><b class="num">${qty(s)}</b></div></div>`).join('')}</div>`
      : emptyInsight('No material on site', 'Stock bought but not yet used shows here.')}
    ${(b.items || []).length ? `<div class="label">Budget by head</div><div class="card" id="sgHeads">${b.items.map(i => { const p = i.budget ? Math.round(i.actual * 100 / i.budget) : null;
        return `<div class="item"><div class="m"><b>${esc(i.phase)}</b><span>${i.budget ? `${money(i.actual)} of ${money(i.budget)} · ${p}%` : `${money(i.actual)} spent`}${i.committed ? ` · ${money(i.committed)} still owed on agreements` : ''}</span></div><div class="e">${p !== null ? `<span class="chip ${p >= 100 ? 'bad' : p >= 80 ? 'pending' : 'ok'}">${p >= 100 ? 'Over' : p >= 80 ? 'Near' : 'Within'}</span>` : ''}</div></div>`; }).join('')}</div>` : ''}`;
  }
  $('#app').innerHTML = insightShell({ title: 'Stage Hisaab', sub: 'Stage-wise cost, material on site, budget', snap, content });
  bindInsightShell(snap);
  document.querySelectorAll('[data-sg-plot]').forEach(btn => { btn.onclick = () => go('stages', { plot: btn.dataset.sgPlot }); });
}

// Hafte ki report (2.9.x): the computer's weekly report (Monday to Sunday) saved at the last sync. Read only.
async function WeeklyReport() {
  const here = route;
  const back = Math.max(0, Number(route.back) || 0);
  const body = back ? { back } : {};
  const snap = await insightSnapshot('weekly', body, Boolean(route.refresh) || (back > 0 && !(await hasSnapshot(store, 'weekly', body))));
  if (route !== here) return;
  if (/unknown insights view/i.test(snap.error || '')) snap.error = 'Update Diwan-e-Hisaab on the computer to see the weekly report on the phone.';
  const w = snap.data;
  const name = s => String(s || '').replace(/^\p{Ll}/u, c => c.toUpperCase());
  const change = (now, before) => !before ? '' : `${Math.round((now - before) * 100 / Math.abs(before)) > 0 ? '+' : ''}${Math.round((now - before) * 100 / Math.abs(before))}% on the week before`;
  let content;
  if (!w) content = emptyInsight('No weekly report yet', 'Pair and sync once to load the week from the computer.');
  else content = `<div class="wk-nav-row"><button class="btn sm" id="wkPrev">‹ Week before</button>${back ? '<button class="btn sm" id="wkNext">Next week ›</button>' : ''}</div>
    <section class="qp-insight-hero">
      <span class="qp-insight-kicker">${esc(Pages.fdate(w.from))} – ${esc(Pages.fdate(w.to))}${w.complete ? '' : ' · so far'}</span>
      <div class="qp-insight-total num">${money(w.total)}</div>
      <p>${w.entries} ${w.entries === 1 ? 'entry' : 'entries'}${w.previous ? ' · ' + esc(change(w.total, w.previous)) : ''}</p>
      ${w.incomplete_count ? `<span class="chip bad">${w.incomplete_count} not complete yet</span>` : '<span class="chip ok">All entries complete</span>'}
    </section>
    ${w.registers.length ? w.registers.map(x => `<div class="label sg-label"><span>${esc(x.name)}</span><span class="num">${money(x.spent)}</span></div><div class="card wk-card" data-wk-register="${esc(x.id)}">
      ${x.top.map(t => `<div class="item"><div class="m"><b>${esc(t.name)}</b></div><div class="e"><b class="num">${money(t.amount)}</b></div></div>`).join('')}
      ${x.stock_used.length ? `<div class="item"><div class="m"><b>Stock used</b>${x.stock_used.map(s => `<span>${esc(s.substage)}: ${esc(name(s.item))} ${esc(s.quantity)} ${esc(s.unit)}</span>`).join('')}</div></div>` : ''}
      ${x.no_labour.length ? `<div class="item"><div class="m"><span class="sg-warn">Stock used but no labour recorded: ${x.no_labour.map(esc).join(', ')}</span></div></div>` : ''}
      ${x.owed.map(o => `<div class="item"><div class="m"><b>${esc(o.vendor)}</b><span>${esc(o.phase)} · still owed</span></div><div class="e"><b class="num">${money(o.outstanding)}</b></div></div>`).join('')}
      ${x.incomplete.map(e => `<div class="item"><div class="m"><b>${esc(e.description || 'Entry')}</b><span class="sg-warn">${esc(Pages.fdate(e.date))} · no ${e.missing.map(m => m === 'voucher' ? 'voucher number' : m).join(', no ')}</span></div><div class="e"><b class="num">${money(e.amount)}</b></div></div>`).join('')}
    </div>`).join('') : emptyInsight('Nothing this week', 'No entries, stock used or money owed for this week.')}`;
  $('#app').innerHTML = insightShell({ title: 'Weekly report', sub: 'Monday to Sunday, from the computer', snap, content });
  bindInsightShell(snap);
  $('#wkPrev')?.addEventListener('click', () => go('weekly', { back: back + 1 }));
  $('#wkNext')?.addEventListener('click', () => go('weekly', back - 1 ? { back: back - 1 } : {}));
}

async function Hisab() {
  const here = route;
  const body = route.from || route.to ? { from: route.from || '', to: route.to || '' } : {};
  // A period filter has its own snapshot key. Fetch it from Windows the first time it is
  // chosen instead of rendering an empty screen from a key that was never cached.
  const missingPeriod = Boolean(body.from || body.to) && !(await hasSnapshot(store, 'hisab', body));
  const snap = await insightSnapshot('hisab', body, Boolean(route.refresh) || missingPeriod);
  if (route !== here) return;
  const d = snap.data;
  let content;
  if (!d) content = emptyInsight('No Mera Hisaab snapshot yet', 'Pair with the computer and sync once. Unknown balances are never filled in on the phone.');
  else {
    const period = d.period_totals || {};
    const accounts = d.money_accounts || [];
    const flags = d.flags || [];
    content = `<section class="qp-insight-hero">
      <span class="qp-insight-kicker">Total expenses · verified on Windows</span>
      <div class="qp-insight-total num">${money(d.register_total)}</div>
      <p>${d.entries || 0} entries ${d.reconciles ? '· totals reconcile' : '· needs review'}</p>
      <span class="chip ${d.reconciles ? 'ok' : 'bad'}">${d.reconciles ? 'Verified figures' : 'Review needed'}</span>
    </section>
    <div class="card"><div class="totals">
      <div><div class="k">Counted by accounts</div><div class="v num">${money(d.counted_total)}</div></div>
      <div><div class="k">Difference</div><div class="v num">${money(d.difference)}</div></div>
      <div><div class="k">Spending heads</div><div class="v num">${money(d.spending_total)}</div></div>
      <div><div class="k">Income</div><div class="v num">${money(d.income_total)}</div></div>
      ${d.paid_from_unknown ? `<div class="wide"><div class="k">Payment source unknown</div><div class="v num">${d.paid_from_unknown} entries</div></div>` : ''}
      ${d.unchecked_entries ? `<div class="wide"><div class="k">Unclassified entries</div><div class="v num">${money(d.unchecked_total)} · ${d.unchecked_entries} entries</div></div>` : ''}
    </div></div>
    <div class="card" style="padding:12px"><div class="qp-insight-period"><label>From <input type="date" id="hFrom" value="${esc(body.from || '')}"></label><label>To <input type="date" id="hTo" value="${esc(body.to || '')}"></label><button class="btn sm primary" id="hApply">Apply</button></div>
      ${body.from || body.to ? `<p class="small muted" style="margin:10px 0 0">Windows period report: expenses ${money(period.expenses)} · income ${money(period.income)} · net ${money(period.net)}</p>` : '<p class="small muted" style="margin:10px 0 0">All-time figures. Choose dates for a Windows period report.</p>'}
    </div>
    <div class="label">Cash / Bank</div>
    ${accounts.length ? `<div class="card">${accounts.map(a => `<div class="item"><div class="m"><b>${esc(a.name || 'Cash/Bank')}</b><span>${esc(a.register || '')}${a.needs_review ? ' · needs review' : ''}</span></div><div class="e"><b class="num">${a.needs_review ? 'Not known' : moneyOrUnknown(a.balance)}</b></div></div>`).join('')}</div>`
      : '<div class="notice">No verified Cash/Bank balance has been recorded on Windows yet. Nothing is assumed here.</div>'}
    ${flags.length ? `<div class="label">Needs review</div><div class="card">${flags.map(f => `<div class="item"><div class="m"><b>${esc(f.title || f.key)}</b><span>${esc(f.detail || '')}</span></div><div class="e"><span class="chip pending">${f.count || 1}</span></div></div>`).join('')}</div>` : ''}
    ${(d.spending_heads || []).length ? `<div class="label">Where money went</div><div class="card">${d.spending_heads.map(h => `<div class="item"><div class="m"><b>${esc(h.name)}</b><span>${h.entries || 0} entries</span></div><div class="e"><b class="num">${money(h.amount)}</b></div></div>`).join('')}</div>` : ''}`;
  }
  $('#app').innerHTML = insightShell({ title: 'Mera Hisaab', sub: 'Total expenses and verified balances', snap, content });
  bindInsightShell(snap);
  $('#hApply')?.addEventListener('click', () => go('hisab', { from: $('#hFrom').value, to: $('#hTo').value }));
}

async function Udhaar() {
  const here = route;
  const snap = await insightSnapshot('udhaar');
  if (route !== here) return;
  const d = snap.data;
  let content;
  if (!d) content = emptyInsight('No Udhaar snapshot yet', 'Pair and sync once to see supplier bills from Windows.');
  else {
    const bills = d.bills || [];
    content = `<section class="qp-insight-hero">
      <span class="qp-insight-kicker">Total remaining · Windows payables</span>
      <div class="qp-insight-total num">${d.verified ? money(d.total_outstanding) : 'Not known'}</div>
      <p>${bills.length} supplier bill${bills.length === 1 ? '' : 's'}${d.unknown_count ? ` · ${d.unknown_count} need review` : ''}</p>
      <span class="chip ${d.verified ? 'ok' : 'bad'}">${d.verified ? 'Windows verified' : 'Some facts unknown'}</span>
    </section>
    ${d.unknown_count ? '<div class="notice bad">Some bills are archived or need review. Their paid/remaining figures are intentionally not guessed.</div>' : ''}
    ${bills.length ? `<div class="label">Supplier bills</div><div class="card" id="uBills">${bills.map(b => `<div class="item"><div class="m"><b>${esc(b.party || 'Unknown supplier')}</b><span>${esc(b.description || b.reference || '')}${b.register ? ` · ${esc(b.register)}` : ''}${b.reference ? ` · ${esc(b.reference)}` : ''}</span><span>${b.invoice_date ? dmy(b.invoice_date) : 'No invoice date'}${b.due_date ? ` · due ${dmy(b.due_date)}` : ''}</span><span>Bill ${money(b.amount)} · paid ${moneyOrUnknown(b.paid, 'review')}</span><span class="chip ${b.status === 'paid' ? 'ok' : b.verified ? 'pending' : 'bad'}">${esc(b.status)}</span></div><div class="e"><b class="num">${b.verified ? money(b.remaining) : 'Not known'}</b><span>${b.verified ? 'remaining' : 'needs review'}</span></div></div>`).join('')}</div>`
      : emptyInsight('No supplier bills on Windows', 'Bills and part payments will appear here after the next sync.')}`;
  }
  $('#app').innerHTML = insightShell({ title: 'Udhaar', sub: 'Who is owed, paid and remaining', snap, content });
  bindInsightShell(snap);
}

// 2.9.x: send a supplier's hisaab, a page or a register as a PDF through the Android share menu (WhatsApp and others).
// Amounts in the PDF are the figures on the screen; nothing is worked out again.
const shareName = (s, ext) => (String(s || 'Hisaab').replace(/[^A-Za-z0-9 _.-]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 60) || 'Hisaab') + ' ' + today() + '.' + ext;
const plainMoney = n => 'Rs ' + Math.round(Number(n) || 0).toLocaleString('en-US');
async function sendPdf(doc, text) {
  try { await shareFile(reportPdf(doc), shareName(doc.title, 'pdf'), 'application/pdf', { text, title: doc.title }); }
  catch (err) { toast(err.message || String(err), true); }
}
function pageDoc(page, origin) {
  const v = (x, unit) => x === null || x === undefined ? '-' : page.measure === 'qty' ? `${x} ${unit || ''}`.trim()
    : page.measure === 'count' ? String(x) : page.measure === 'rate' ? `${plainMoney(x)}${unit ? ' per ' + unit : ''}` : plainMoney(x);
  const tot = page.total || {}, what = page.stage_report ? 'Stage lines' : 'Entries';
  const sections = [];
  if (page.groups.length) sections.push({ heading: 'Summary', columns: [{ label: 'Group', w: 55 }, { label: page.measure === 'rate' ? 'Average rate' : 'Total', w: 28, align: 'right' }, { label: what, w: 17, align: 'right' }],
    rows: page.groups.map(g => [g.label, v(g.value, g.unit), String(g.count)]) });
  if (page.entries.length) sections.push({ heading: 'Entries', columns: [{ label: 'Date', w: 14 }, { label: 'Register', w: 22 }, { label: 'Description', w: 46 }, { label: 'Amount', w: 18, align: 'right' }],
    rows: page.entries.map(e => [Pages.fdate(e.date), e.register, e.description, plainMoney(e.amount)]) });
  return { title: page.title, subtitle: [[page.period, page.registers.join(', ')].filter(Boolean).join(' - ')],
    summary: [[page.measure === 'rate' ? 'Average rate' : 'Total', v(tot.value, tot.unit)], [what, String(tot.count || 0)]],
    notes: [origin, ...page.notes], sections, footer: `${page.title} - Diwan-e-Hisaab` };
}

async function PartyLedger() {
  const here = route;
  const detail = Boolean(route.party_key);
  const body = detail ? { party_key: route.party_key } : {};
  const missing = detail && !(await hasSnapshot(store, 'party_detail', body));
  const snap = await insightSnapshot(detail ? 'party_detail' : 'parties', body, Boolean(route.refresh) || missing);
  if (route !== here) return;
  const d = snap.data;
  let content;
  if (!d) content = emptyInsight('No Party Ledger snapshot yet', 'Pair and sync once to load supplier history from Windows.');
  else if (!detail) {
    const list = d.parties || [];
    content = `<div class="card" style="padding:12px"><input class="search" id="pSearch" type="search" placeholder="Search supplier or voucher" aria-label="Search parties"></div>
      ${list.length ? `<div class="card" id="pList">${list.map(p => `<button class="item" data-party="${esc(p.id)}"><div class="m"><b>${esc(p.name)}</b><span>${p.entries || 0} transaction${p.entries === 1 ? '' : 's'}${p.registered ? '' : ' · name not matched'}</span><span class="chip ${p.verified ? 'ok' : 'bad'}">${p.verified ? 'reviewed' : 'needs review'}</span></div><div class="e"><b class="num">${moneyOrUnknown(p.balance)}</b><span>balance</span></div></button>`).join('')}</div>`
        : emptyInsight('No parties in the Windows books', 'Bills, payments and invoices will appear here when present.')}`;
  } else {
    const rows = d.rows || [];
    content = `<section class="qp-insight-hero">
      <span class="qp-insight-kicker">Supplier history · Windows ledger</span>
      <div class="qp-insight-total num">${moneyOrUnknown(d.closing)}</div>
      <p>${esc(d.party || 'Party')} · ${rows.length} transaction${rows.length === 1 ? '' : 's'}</p>
      <span class="chip ${d.verified ? 'ok' : 'bad'}">${d.verified ? 'Windows verified' : 'Needs review'}</span>
    </section>
    ${rows.length ? '<button class="btn block" id="pShare">Send this hisaab (PDF, WhatsApp)</button>' : ''}
    <div class="card" style="padding:12px"><div class="qp-insight-period"><input id="pQ" type="search" placeholder="Search date, voucher, detail" aria-label="Search transactions"><select id="pKind" aria-label="Filter type"><option value="">All types</option>${[...new Set(rows.map(r => r.kind).filter(Boolean))].map(k => `<option value="${esc(k)}">${esc(k)}</option>`).join('')}</select></div></div>
    ${rows.length ? `<div class="card" id="pRows"></div>` : emptyInsight('No transactions for this party', 'The Windows ledger has no rows for this supplier yet.')}`;
  }
  $('#app').innerHTML = insightShell({ title: 'Party Ledger', sub: detail ? d.party || 'Supplier history' : 'Supplier-wise transaction history', snap, content });
  bindInsightShell(snap);
  $('#pShare')?.addEventListener('click', () => {
    const rows = d.rows || [], title = `${d.party || 'Party'} hisaab`;
    sendPdf({ title, subtitle: [`From the computer's ledger${snap.generated_at ? ', as of ' + dmy(snap.generated_at.slice(0, 10)) : ''}`],
      summary: [['Balance', plainMoney(d.closing)], ['Transactions', String(rows.length)]],
      sections: [{ columns: [{ label: 'Date', w: 13 }, { label: 'Reference', w: 13 }, { label: 'Detail', w: 34 }, { label: 'Type', w: 12 }, { label: 'Amount', w: 14, align: 'right' }, { label: 'Balance', w: 14, align: 'right' }],
        rows: rows.map(r => [r.date ? dmy(r.date) : '-', r.reference || '-', r.description || '', r.kind || '', plainMoney(r.amount), plainMoney(r.running)]),
        totals: [['Balance', plainMoney(d.closing)]] }],
      footer: `${title} - Diwan-e-Hisaab` }, `${title}: balance ${plainMoney(d.closing)} (${rows.length} transactions).`);
  });
  if (!detail) {
    $$('#pList [data-party]').forEach(b => b.onclick = () => go('party', { party_key: b.dataset.party }));
    $('#pSearch')?.addEventListener('input', event => {
      const q = event.target.value.toLowerCase();
      $$('#pList [data-party]').forEach(row => { row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none'; });
    });
  } else if (d && d.rows) {
    const paint = () => {
      const q = ($('#pQ')?.value || '').toLowerCase(), kind = $('#pKind')?.value || '';
      const rows = d.rows.filter(r => (!kind || r.kind === kind) && (!q || [r.date, r.reference, r.description, r.kind, r.ledger].join(' ').toLowerCase().includes(q)));
      $('#pRows').innerHTML = rows.length ? rows.map(r => `<div class="item"><div class="m"><b>${esc(r.description || r.kind || 'Transaction')}</b><span>${r.date ? dmy(r.date) : 'No date'} · ${esc(r.reference || r.source_id || '')} · ${esc(r.kind || '')}</span><span>${esc(r.ledger || '')}${r.status && r.status !== 'reviewed' ? ` · ${esc(r.status)}` : ''}</span><span class="chip ${r.posted ? 'ok' : 'pending'}">${r.posted ? 'posted' : 'derived'}</span></div><div class="e"><b class="num">${money(r.amount)}</b><span class="num">running ${money(r.running)}</span></div></div>`).join('')
        : '<div class="empty">No transactions match this filter.</div>';
    };
    $('#pQ')?.addEventListener('input', paint); $('#pKind')?.addEventListener('change', paint); paint();
  }
}

async function ProjectSummary() {
  const here = route;
  const body = route.from || route.to ? { from: route.from || '', to: route.to || '' } : {};
  const missingPeriod = Boolean(body.from || body.to) && !(await hasSnapshot(store, 'projects', body));
  const snap = await insightSnapshot('projects', body, Boolean(route.refresh) || missingPeriod);
  if (route !== here) return;
  const d = snap.data;
  let content;
  if (!d) content = emptyInsight('No Project Summary snapshot yet', 'Pair and sync once to load project totals from Windows.');
  else {
    const projects = d.projects || [];
    content = `<section class="qp-insight-hero">
      <span class="qp-insight-kicker">All projects · Windows report</span>
      <div class="qp-insight-total num">${money(d.total_expenses)}</div>
      <p>${projects.length} project${projects.length === 1 ? '' : 's'} · income ${money(d.total_income)}</p>
      <span class="chip ${d.unknown_count ? 'bad' : 'ok'}">${d.unknown_count ? `${d.unknown_count} need review` : 'Windows verified'}</span>
    </section>
    <div class="card" style="padding:12px"><div class="qp-insight-period"><label>From <input type="date" id="jFrom" value="${esc(body.from || '')}"></label><label>To <input type="date" id="jTo" value="${esc(body.to || '')}"></label><button class="btn sm primary" id="jApply">Apply</button></div></div>
    ${projects.length ? projects.map(p => `<div class="label">${esc(p.name)}</div><div class="card"><div class="totals">
      <div><div class="k">Expenses</div><div class="v num">${money(p.expenses)}</div></div>
      <div><div class="k">Income</div><div class="v num">${money(p.income)}</div></div>
      <div><div class="k">Net</div><div class="v num">${money(p.net)}</div></div>
      <div><div class="k">Advances</div><div class="v num">${money(p.advances)}</div></div>
      ${p.review_required || p.unclassified ? `<div class="wide"><div class="k">Review</div><div class="v small">${p.review_required} rows · ${money(p.unclassified)} unclassified</div></div>` : ''}
    </div>${(p.expense_heads || []).length ? `<div style="padding:10px 12px">${p.expense_heads.map(h => `<span class="chip">${esc(h.name)} · ${money(h.amount)}</span>`).join('')}</div>` : ''}</div>`).join('')
      : emptyInsight('No projects on Windows', 'Registers will appear here after the next sync.')}`;
  }
  $('#app').innerHTML = insightShell({ title: 'Project Summary', sub: 'Project-wise totals and categories', snap, content });
  bindInsightShell(snap);
  $('#jApply')?.addEventListener('click', () => go('projects', { from: $('#jFrom').value, to: $('#jTo').value }));
}

function createdTime(raw) {
  if (typeof raw !== 'string' || !/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}/.test(raw)) return NaN;
  return Date.parse(raw.includes(' ') ? raw.replace(' ', 'T') + 'Z' : raw);
}
function createdLabel(raw) {
  const time = createdTime(raw);
  return Number.isFinite(time) ? new Date(time).toLocaleString('en-PK') : 'Unknown';
}
async function Ledger() {
  const registerRoute = route;
  const q = registerRoute.q || '', v = await store.view(registerRoute.id, q);
  if (route !== registerRoute) return;
  if (!v.ledger) return go('home');
  const act = await store.meta('active_ledgers', []);
  if (route !== registerRoute) return;
  if (v.ledger.type === 'plot' && !act.includes(registerRoute.id)) { await store.setMeta('active_ledgers', [...act.filter(x => x !== registerRoute.id).slice(-7), registerRoute.id]); setTimeout(() => syncNow(false), 0); }   // voucher numbers are reserved (on the next sync, started now) only for registers you actually use
  const t = v.totals, added = registerRoute.added || '';
  const midnight = new Date(); midnight.setHours(0,0,0,0);
  const unpaidTotal = v.items.filter(r => r.unpaid && r.direction === 'expense' && r.confirmed).reduce((s, r) => s + r.amount, 0);
  const start = new Date(midnight), end = new Date(midnight);
  start.setDate(start.getDate() - ({today:0,yesterday:1,week:6}[added] ?? 0));
  end.setDate(end.getDate() + (added === 'yesterday' ? 0 : 1));
  const list = v.items.filter(row => {
    if (!added) return true;
    const created = createdTime(row.created_at);
    return created >= +start && created < +end;
  }).reverse();
  const sortTime = row => {
    const time = createdTime(row.created_at);
    return Number.isFinite(time) ? time : -Infinity;
  };
  const order = registerRoute.order || (registerRoute.recent ? 'recent' : 'date');
  if (order === 'recent') list.sort((a,b) => sortTime(b) - sortTime(a));
  if (order === 'amount') list.sort((a,b) => Number(b.amount) - Number(a.amount) || sortTime(b) - sortTime(a));
  const filtered = v.filtered || !!added;
  const syncBar = await barHtml();
  if (route !== registerRoute || q !== (registerRoute.q || '')) return;
  $('#app').innerHTML = `<div class="bar qp-ledger-topbar"><button class="icon-btn" id="lBack" aria-label="Back">${I.back}</button><h1>${esc(v.ledger.name)}</h1></div>
    <div class="page qp-ledger-page"><div class="qp-ledger-context">EXPENSE REGISTER · ${v.ledger.type === 'plot' ? 'PROJECT' : 'GENERAL'}</div><div id="syncBar">${syncBar}</div>
    <div class="card qp-ledger-balance"><div class="totals"><div><div class="k">On the computer (confirmed)</div><div class="v num">${money(t.computer)}</div></div>
      <div><div class="k">Not yet on the computer</div><div class="v num">${t.unsynced_count ? (t.unsynced_net < 0 ? '−' : '+') + ' ' + money(Math.abs(t.unsynced_net)) : '—'}</div></div>
      ${t.unsynced_count ? `<div class="wide"><div class="k">Expected total after sync (${t.unsynced_count} phone ${t.unsynced_count === 1 ? 'entry' : 'entries'})</div><div class="v num">${money(t.computer + t.unsynced_net)}</div></div>` : ''}
      ${unpaidTotal ? `<div class="wide"><div class="k">Unpaid (not yet paid to supplier)</div><div class="v num bad">${money(unpaidTotal)}</div></div>` : ''}
      ${t.attention ? `<div class="wide"><span class="chip bad">${t.attention} need review</span> <span class="small muted">not included in any total</span></div>` : ''}</div></div>
    <section class="qp-ledger-transactions"><div class="qp-ledger-heading"><div><div class="qp-ledger-eyebrow">REGISTER ACTIVITY</div><h2>Entries</h2></div><span class="qp-ledger-count">${v.items.length} total</span></div>
    <input class="search" id="lQ" type="search" placeholder="Search note, date, voucher, amount" value="${esc(q)}" aria-label="Search this register by description, note, date, voucher or amount">
    <div class="register-controls qp-ledger-controls" role="group" aria-label="Sort and filter register">
      <label class="register-control" for="lOrder"><span>Sort by</span><select class="input" id="lOrder"><option value="date" ${order === 'date' ? 'selected' : ''}>Expense date</option><option value="recent" ${order === 'recent' ? 'selected' : ''}>Recently added first</option><option value="amount" ${order === 'amount' ? 'selected' : ''}>Amount (highest first)</option></select></label>
      <label class="register-control" for="lAdded"><span>Entry creation date</span><select class="input" id="lAdded">${[['','All entries'],['today','Today added'],['yesterday','Yesterday added'],['week','Last 7 days']].map(([value,label]) => `<option value="${value}" ${value===added?'selected':''}>${label}</option>`).join('')}</select></label>
    </div>
    ${filtered ? `<p class="small muted">${list.length} matching · net ${money(list.filter(row => !needsReview(row)).reduce((sum,row) => sum + signed(row),0))}${added && v.items.length>list.length ? ` · ${v.items.length-list.length} hidden by creation date` : ''} <button class="btn" id="lClear">Clear filters</button></p>` : ''}
    <div class="qp-ledger-actions">${v.ledger.type === 'plot' ? '<button class="btn" id="lAssistant">Books Assistant</button><button class="btn" id="lStages">Stage Hisaab</button>' : ''}<button class="btn" id="lDocs">Supporting Documents</button><button class="btn" id="lExport">Export offline</button><button class="btn" id="lShare">Send (WhatsApp)</button></div><div class="card qp-ledger-list" id="lList">${list.length ? list.slice(0, route.limit || 300).map(row => rowHtml(row)).join('') : `<div class="empty"><b>${filtered ? 'Nothing matches' : 'No entries yet'}</b>${filtered ? 'Try another search or creation date.' : 'Tap Add to record the first one.'}</div>`}</div>
    ${list.length > (route.limit || 300) ? `<button class="btn block" id="lMore">Show older entries (${list.length - (route.limit || 300)} more)</button>` : ''}</section></div>
    <div class="fab qp-register-fab"><button class="btn" id="lReceipt">Photo first</button> <button class="btn primary" id="lAdd">+ Add</button></div>${mobileTabs('registers',route.id)}`;
  $('#lBack').onclick = () => go('home'); $('#lAdd').onclick = () => go('entry', { ledger: route.id });
  $('#lDocs').onclick = () => openComputerFiles(v.ledger.id); $('#lAssistant')?.addEventListener('click', () => go('assistant', { id: v.ledger.id })); $('#lStages')?.addEventListener('click', () => go('stages', { plot: v.ledger.id }));
  const addedLabel = { today: 'Today added', yesterday: 'Yesterday added', week: 'Added in the last 7 days' }[added] || '';
  $('#lShare').onclick = () => {
    const label = [q.trim() ? `search "${q.trim()}"` : '', addedLabel].filter(Boolean).join(', ');
    shareFile(offlinePdf(list, v.ledger.name, { generated: today(), filter: label }), shareName(v.ledger.name, 'pdf'), 'application/pdf',
      { text: `${v.ledger.name}: ${list.length} entries`, title: v.ledger.name }).catch(err => toast(err.message || String(err), true));
  };
  $('#lExport').onclick = () => openOfflineExport(list, v.ledger.name, [q.trim() ? `search "${q.trim()}"` : '', addedLabel].filter(Boolean).join(', '));
  $('#lReceipt').onclick = async event => {
    const button = event.currentTarget;
    button.disabled = true;
    try {
      const receipt = await takePhoto();
      if (route === registerRoute) go('entry', { ledger: registerRoute.id, firstReceipt: receipt });
      else await files.remove(receipt.path);
    } catch (err) {
      if (!/cancel/i.test(err.message || '')) toast(err.message || String(err),true);
    } finally { button.disabled = false; }
  };
  $('#lAdded').onchange = e => { route.added = e.target.value; render(); };
  $('#lClear')?.addEventListener('click', () => { route.q = ''; route.added = ''; render(); });
  $('#lOrder').onchange = e => { route.order = e.target.value; route.recent = route.order === 'recent'; render(); };
  $('#lMore')?.addEventListener('click', () => { route.limit = (route.limit || 300) + 600; render(); });
  const search = $('#lQ');
  let searchTimer;
  search.oninput = () => {
    clearTimeout(searchTimer);
    registerRoute.q = search.value;
    searchTimer = setTimeout(async () => {
      if (route !== registerRoute || !search.isConnected) return;
      const wasFocused = document.activeElement === search;
      const { selectionStart, selectionEnd } = search;
      await render();
      if (route !== registerRoute || !wasFocused) return;
      const nextSearch = $('#lQ');
      if (nextSearch && nextSearch !== search && document.activeElement === document.body) {
        nextSearch.focus();
        nextSearch.setSelectionRange(selectionStart, selectionEnd);
      }
    }, 250);
  };
  $$('#lList [data-e]').forEach(b => b.onclick = () => detail(b.dataset.e, v.items.find(x => x.id === b.dataset.e))); bindBar(); bindMobileTabs();
}
function rowHtml(r, registerName = '') {
  const adj = r.direction === 'adjustment', meta = [esc(registerName), dmy(r.date), r.voucher ? esc(r.voucher) : '', esc(r.category || '') + (r.subcategory ? ' › ' + esc(r.subcategory) : ''), r.qty && (r.qty !== 1 || r.unit) ? `${r.qty} ${esc(r.unit || '')}`.trim() : '', r.note ? esc(r.note.replace(/\s+/g, ' ').slice(0, 80)) : ''].filter(Boolean).join(' · ');
  return `<button class="item" data-e="${esc(r.id)}"><div class="m"><b>${esc(r.description)}</b><span>${meta}</span><div>${statusChip(r)}${!r.voucher && r.provisional ? `<span class="chip pending">${r.voucher_new ? 'Voucher ' + esc(r.voucher_new) + ' sending' : 'Voucher number pending'}</span>` : ''}${r.att ? `<span class="chip">${r.att} receipt${r.att === 1 ? '' : 's'}${r.files_open ? ' · sending' : ''}</span>` : ''}${r.origin === 'phone' && r.confirmed ? '<span class="chip acc">From this phone</span>' : ''}</div></div>
    <div class="e"><b class="num ${adj ? 'adj' : ''}">${adj ? '−' : ''}${money(r.amount)}</b>${adj ? '<span>adjustment</span>' : ''}</div></button>`;
}
// Offline exports from the phone's last-synced copy (src/core/export.js). Read-only: never changes PC or local transaction records.
// Android 8-10 need storage permission to write in Documents (Android 11+ does not ask). Returns false when it is refused.
async function documentsAllowed() {
  let state;
  try { state = await Filesystem.checkPermissions(); if (state.publicStorage !== 'granted') state = await Filesystem.requestPermissions(); }
  catch (err) { return true; }   // the permission API is unavailable: the write itself reports any problem
  if (state.publicStorage === 'granted') return true;
  toast('Storage permission was not allowed, so nothing was saved. Allow Files and media for Diwan-e-Hisaab in Android Settings, then try again.', true);
  return false;
}
async function saveToDocuments(path, bytes) { await Filesystem.writeFile({ path, directory: Directory.Documents, data: b64(bytes), recursive: true }); }
async function openOfflineExport(rows, name, filter = '') {
  try {
    if (!await documentsAllowed()) return;
    const opts = { generated: today(), filter }, stamp = exportStamp();
    for (const [ext, bytes] of [['xlsx', offlineXlsx(rows, name, opts)], ['pdf', offlinePdf(rows, name, opts)]]) await saveToDocuments(offlineExportName(name, ext, stamp), bytes);
    toast(`Offline Excel and PDF saved: Documents/${offlineExportName(name, 'xlsx', stamp).replace(/\.xlsx$/, '')} (.xlsx and .pdf)`);
  } catch (err) { toast(err.message || String(err), true); }
}
async function showReceiptPreview(item, bytes, target) {
  if (bytes.length!==item.size || await sha256Hex(bytes)!==item.sha256) throw new Error('The receipt failed its integrity check.');
  if (previewObjectUrl) { URL.revokeObjectURL(previewObjectUrl); previewObjectUrl=null; }
  if (['image/jpeg','image/png','image/webp'].includes(item.mime)) {
    previewObjectUrl=URL.createObjectURL(new Blob([bytes],{type:item.mime}));
    const img=document.createElement('img'); img.src=previewObjectUrl; img.alt=item.name || 'Receipt';
    img.style.cssText='display:block;max-width:100%;height:auto;margin:12px auto;border-radius:8px';
    target.replaceChildren(img); return;
  }
  const ext=String(item.name || '').match(/\.[a-z0-9]{1,8}$/i)?.[0] || '.bin';
  const path='pc-preview/preview'+ext;
  try { await Filesystem.rmdir({path:'pc-preview',directory:Directory.Cache,recursive:true}); } catch {}
  await Filesystem.mkdir({path:'pc-preview',directory:Directory.Cache,recursive:true});
  const step=384*1024;
  await Filesystem.writeFile({path,directory:Directory.Cache,data:b64(bytes.subarray(0,step))});
  for(let offset=step;offset<bytes.length;offset+=step)
    await Filesystem.appendFile({path,directory:Directory.Cache,data:b64(bytes.subarray(offset,offset+step))});
  const {uri}=await Filesystem.getUri({path,directory:Directory.Cache});
  await KbUpdate.openPreview({path:uri,mime:item.mime});
  target.textContent='Verified and opened.';
}
async function openComputerFiles(ledger, expense){
  try {
    const {items,relayed} = await engine.requestFile('files_list',{ledger_id:ledger,expense_id:expense});
    const s = sheet(`<h2>${expense ? 'Receipts on Windows' : 'Supporting Documents'}</h2><div class="list">${items.map((item,i) =>
      `<button class="item" data-file-index="${i}">${esc(item.title || item.name)} · ${Math.ceil(item.size/1024)} KB</button>`).join('') || '<p>No files attached.</p>'}</div><p id="pcFileStatus" role="status"></p><div id="pcPreview"></div><button class="btn" data-close>Close</button>`);
    // Download state belongs to this sheet. Reopening the sheet starts a new
    // generation: an older download stops at its next chunk and its result is
    // never shown, so it can't block or overwrite the newer selection.
    const generation = ++previewGeneration;
    let busy = false;
    const current = () => generation === previewGeneration && s.isConnected;
    $$('[data-file-index]',s).forEach(button => button.onclick = async () => {
      const item=items[Number(button.dataset.fileIndex)], status=$('#pcFileStatus',s), target=$('#pcPreview',s);
      if (busy){ status.textContent='A file is already downloading.'; return; }
      busy = true;
      // Clear the previous receipt before anything else, so a failed new
      // selection can never leave the old image looking like the chosen one.
      if (previewObjectUrl) { URL.revokeObjectURL(previewObjectUrl); previewObjectUrl=null; }
      target.replaceChildren();
      $$('[data-file-index]',s).forEach(b => b.disabled=true);
      try {
        if (!Number.isSafeInteger(item.size) || item.size<=0 || item.size>25*1024*1024) throw new Error('File exceeds the phone viewing limit.');
        const bytes=new Uint8Array(item.size);
        const download = async useRelay => {
          const chunkSize=useRelay ? 384*1024 : 600000, total=Math.ceil(item.size/chunkSize);
          for (let index=0;index<total;index++){
            if (!current()) throw new Error('Download stopped.');
            status.textContent=`${item.title || item.name}: downloading ${index+1} of ${total}…`;
            const request={ledger_id:ledger,id:item.id,index};
            const part=useRelay ? await engine.requestFile('file_chunk',request,true) : await engine.call('file_chunk',request);
            const data=unb64(part.data);
            if (part.index!==index || part.total!==total || part.size!==item.size || data.length!==Math.min(chunkSize,item.size-index*chunkSize))
              throw new Error('The downloaded file was incomplete.');
            bytes.set(data,index*chunkSize);
          }
        };
        if (relayed) await download(true);
        else {
          try { await download(false); }
          catch (err) {
            if (!(err instanceof SyncUnavailable) || !await engine.relayClient()) throw err;
            status.textContent='Direct download interrupted. Restarting through the relay…';
            await download(true);
          }
        }
        if (!current()) return;
        await showReceiptPreview(item,bytes,target);
        status.textContent=(item.title || item.name)+': '+(item.mime.startsWith('image/') ? 'verified receipt' : 'verified and opened.');
      } catch (e) {
        if (!current()) return;
        target.replaceChildren();
        status.textContent=(item.title || item.name)+': '+(e.message || String(e));
      }
      finally { busy = false; if (s.isConnected) $$('[data-file-index]',s).forEach(b => b.disabled=false); }
    });
  } catch (e) { toast(e.message || String(e),true); }
}
async function addToSharedBill(expenseId, led) {
  let seq = 0;
  const active = token => token === seq;
  const live = (token, node) => token === seq && !!node && node.isConnected;
  const say = (node, token, msg) => {
    if (!live(token, node)) return;
    const el = $('#sbStatus', node); if (el) el.textContent = msg || '';
  };
  const token = ++seq;
  try {
    const current = await engine.sharedBillForEntry(expenseId);
    if (!active(token)) return;
    if (current.ledger_id !== led.id) throw new Error('Open the register that contains this entry.');
    if (current.group) { toast('This entry is already in a shared bill on Windows.'); closeSheet(); return; }
    const { groups } = await engine.sharedBillList(led.id);
    if (!active(token)) return;
    if (!groups.length) { toast('Make a shared bill on Windows first, then add this entry here.'); closeSheet(); return; }
    const picker = sheet(`<h2>Add to Shared Bill</h2>
      <p class="muted small">Choose the existing bill. The entry stays in this register; only the bill gets one more item.</p>
      <div class="list sb-list">${groups.map(g => `<button class="item sb-opt" data-g="${esc(g.id)}"><b>${esc(g.voucher || 'Bill without number')}</b><span>${esc(g.date || '')} · ${g.item_count} item${g.item_count === 1 ? '' : 's'} · ${money(g.total)}</span></button>`).join('')}</div>
      <p id="sbStatus" class="small muted" role="status"></p><button class="btn" data-close>Cancel</button>`);
    const buttons = $$('[data-g]', picker);
    buttons.forEach(button => button.onclick = () => previewOn(button.dataset.g));
    async function previewOn(gid) {
      const pt = ++seq;
      buttons.forEach(b => b.disabled = true);
      say(picker, pt, 'Loading the exact preview…');
      try {
        const { preview } = await engine.sharedBillPreview(gid, led.id, [expenseId]);
        if (!live(pt, picker)) return;
        if (!preview || preview.ledger_id !== led.id) throw new Error('That bill is no longer in this register.');
        if (!preview.new_expense_ids.length) { toast('This entry is already on that bill.'); closeSheet(); return; }
        const opId = newId();   // one id per Confirm, so a retry cannot add twice
        const review = sheet(`<h2>Confirm shared bill</h2>
          <p class="muted small">One forgotten entry will be added. The entry is not posted again.</p>
          <div class="sb-summary"><div><span>Items after this change</span><b>${preview.item_count}</b></div><div><span>Bill total after this change</span><b class="num">${money(preview.total)}</b></div><div><span>Original receipt</span><b>${preview.bill ? 'stays attached' : 'no receipt yet'}</b></div></div>
          <div class="list sb-items">${preview.items.map(item => `<div class="item sb-item"><b>${esc(item.description)}</b><span>${esc(item.voucher || '—')} · ${money(item.amount)}</span></div>`).join('')}</div>
          <p id="sbStatus" class="small muted" role="status"></p>
          <div class="row-btns"><button class="btn" data-close>Cancel</button><button class="btn primary" id="sbConfirm">Confirm</button></div>`);
        let busy = false;
        $('#sbConfirm', review).onclick = async event => {
          if (!live(pt, review) || busy) return;
          busy = true; event.currentTarget.disabled = true;
          say(review, pt, 'Adding to the bill on Windows…');
          try {
            const result = await engine.sharedBillAdd(gid, led.id, [expenseId], opId);
            if (!live(pt, review)) return;
            toast(result.replayed ? 'Already on this bill — no change made.' : 'Added to the shared bill on Windows.');
            closeSheet();
          } catch (err) {
            if (!live(pt, review)) return;
            busy = false; event.currentTarget.disabled = false;
            say(review, pt, err.message || String(err));
          }
        };
      } catch (err) {
        say(picker, pt, err.message || String(err));
        if (live(pt, picker)) buttons.forEach(b => b.disabled = false);
      }
    }
  } catch (err) {
    if (!active(token)) return;
    const old = /unknown_route/.test(String(err && err.message));
    toast(old ? 'Update Diwan-e-Hisaab on the computer to use Add to Shared Bill.' : (err.message || String(err)), true); closeSheet();
  }
}
async function detail(id, r, led) {
  const detailRoute = route;
  led ??= await store.ledger(r.ledger_id);
  if (!led) return;
  const mine = await store.local(id), fs = await store.filesFor(id), can = store.canChange(mine);
  const queued = r.confirmed ? await store.committedEdit(id) : null;
  const mayEdit = r.confirmed && !queued && await store.canEditCommitted(r, mine);
  if (route !== detailRoute) return;
  const s = sheet(`<div class="qp-detail"><header class="qp-detail-heading"><div class="qp-detail-kicker">ENTRY / READ-ONLY PREVIEW</div><h2>${esc(r.description)}</h2></header>
    <div class="qp-detail-amount"><span>Recorded amount</span><strong class="num">${r.direction === 'adjustment' ? '− ' : ''}${money(r.amount)}</strong><p>${r.confirmed ? 'Confirmed on the computer' : statusChip(r)}</p></div>
    <section class="qp-detail-information"><h3>Entry information</h3><dl class="kv"><dt>Expense date</dt><dd>${dmy(r.date)}</dd><dt>Created at</dt><dd>${esc(createdLabel(r.created_at))}</dd>${led.type === 'plot' ? `<dt>Voucher</dt><dd>${r.voucher ? esc(r.voucher) : mine && mine.voucher_new ? esc(mine.voucher_new) + ' <span class="chip pending">sending</span>' : '<span class="chip pending">No number yet</span>'}</dd>` : ''}
    <dt>Amount</dt><dd class="num">${r.direction === 'adjustment' ? '− ' : ''}${money(r.amount)}${r.direction === 'adjustment' ? ' (adjustment)' : ''}</dd><dt>Category</dt><dd>${esc(r.category || '—')}${r.subcategory ? ' › ' + esc(r.subcategory) : ''}</dd>
     ${r.supplier ? `<dt>Paid to</dt><dd>${esc(r.supplier)}</dd>` : ''}${r.note ? `<dt>Note</dt><dd style="white-space:pre-line">${esc(r.note)}</dd>` : ''}
    ${r.qty && (r.qty !== 1 || r.unit || r.rate) ? `<dt>Quantity</dt><dd>${r.qty} ${esc(r.unit || '')}${r.rate != null ? ' @ ' + r.rate + ' per ' + (r.rate_basis ?? 1) : ''}</dd>` : ''}
    <dt>Status</dt><dd>${r.confirmed ? 'On the computer' + (r.origin === 'phone' ? ' (added from this phone)' : '') : statusChip(r)}${mine && mine.error ? `<div class="small" style="color:var(--danger)">${esc(mine.error)}</div>` : ''}</dd></dl></section>
    <section class="qp-detail-files"><h3>Receipts & documents</h3>
    ${r.confirmed ? '<button class="btn" id="dPcFiles">View Windows receipts</button>' : ''}
    ${fs.length ? `<div class="thumbs" style="margin-bottom:12px">${fs.map((f,i) => `<button type="button" class="thumb" data-local-receipt="${i}" aria-label="View ${esc(f.name)}">${f.mime.startsWith('image/') ? `<img src="${esc(files.src(f.path))}" alt="">` : 'PDF'}<span class="chip ${f.status === 'synced' ? 'ok' : f.status === 'pending' ? 'pending' : 'bad'}" style="position:absolute;bottom:2px;left:2px;margin:0">${f.status === 'synced' ? 'Sent' : f.status === 'pending' ? 'Waiting' : 'Failed'}</span></button>`).join('')}</div>` : ''}
    ${fs.filter(f => ['failed', 'conflict'].includes(f.status)).map(f => `<div class="att-item att-inline"><span class="small"><b>${esc(f.name)}</b> was not taken by the computer:</span><p class="att-reason">${esc(f.error || 'Not accepted by the computer.')}</p>
      <div class="row-btns"><button type="button" class="btn sm primary" data-file-retry="${esc(f.id)}">Send again</button><button type="button" class="btn sm danger" data-file-remove="${esc(f.id)}">Remove from phone</button></div></div>`).join('')}
    ${!r.confirmed && !can && mine && mine.status === 'pending' ? '<p class="small muted" style="margin-bottom:10px">This entry was sent and is waiting for the computer to confirm. It can be changed again after the next sync.</p>' : ''}
    <div id="dReceiptPreview"></div><p id="dReceiptStatus" class="small muted" role="status"></p>
    <div class="row-btns"><button type="button" class="btn" id="dAddPhoto">Take photo</button><button type="button" class="btn" id="dAddFile">Add receipt file</button>${fs.length ? '<button type="button" class="btn" id="dZip">Save receipts ZIP</button>' : ''}</div>
    </section>
    <div class="qp-detail-actions">
    ${queued ? `<p role="status">${!['conflict','failed'].includes(queued.status)?(queued.error ? esc(queued.error) : 'Edit saved locally. Waiting for Windows confirmation.'):esc(queued.error)}</p>${!['conflict','failed'].includes(queued.status)?'':'<button class="btn" id="dDiscardEdit">Discard proposed edit</button>'}` : ''}
    ${mayEdit ? '<button class="btn" id="dCommittedEdit">Edit</button>' : ''}
    ${r.confirmed && !queued ? '<button class="btn" id="dAddShared">Add to Shared Bill</button>' : ''}
    <div class="row-btns">${can ? '<button class="btn" id="dEdit">Edit</button><button class="btn danger" id="dDel">Delete</button>' : ''}
    ${mine && led.type === 'plot' && !mine.voucher && !mine.voucher_new && !['discarded', 'deleted_pc', 'conflict', 'missing'].includes(mine.status) ? '<button class="btn" id="dV">Give voucher number</button>' : ''}
    ${mine && mine.status === 'missing' ? '<button class="btn primary" id="dResend">Send again</button>' : ''}${mine && ['missing', 'conflict'].includes(mine.status) ? '<button class="btn danger" id="dDiscard">Remove from phone</button>' : ''}
    <button class="btn" data-close style="margin-left:auto">Close</button></div></div>`);
  $('#dPcFiles',s)?.addEventListener('click', () => openComputerFiles(led.id,id));
  $('#dAddShared',s)?.addEventListener('click', () => addToSharedBill(id, led));
  $$('[data-file-retry]',s).forEach(b => b.onclick = async () => { await store.retryFile(b.dataset.fileRetry); closeSheet(); toast('It will be sent on the next sync'); render(); syncNow(false); });
  $$('[data-file-remove]',s).forEach(b => b.onclick = async () => {
    if (!await confirmSheet('Remove this receipt from the phone?', 'It will not be sent to the computer. The entry stays.', 'Remove', true)) return;
    const p = await store.removeFile(b.dataset.fileRemove); if (p) await files.remove(p).catch(() => {}); closeSheet(); toast('Receipt removed from this phone'); render();
  });
  $$('[data-local-receipt]',s).forEach(button => button.onclick=async()=>{
    const f=fs[Number(button.dataset.localReceipt)], status=$('#dReceiptStatus',s);
    try { status.textContent='Opening receipt…'; await showReceiptPreview(f,await files.read(f.path),$('#dReceiptPreview',s)); status.textContent='Verified receipt'; }
    catch(err){ status.textContent=err.message || String(err); }
  });
  let attaching=false;
  const attachReceipts=async makeFiles=>{
    if(attaching)return; attaching=true;
    const status=$('#dReceiptStatus',s); status.textContent='Saving receipt…';
    try {
      const additions=await makeFiles(); if(!additions.length){status.textContent='';return;}
      try { await store.addFiles(id,additions); } catch(err) { for (const a of additions) await files.remove(a.path).catch(() => {}); throw err; }   // 1.0.17: no unused file
      closeSheet(); await render(); toast('Receipt saved on phone and queued for Windows'); syncNow(false);
    } catch(err){ status.textContent=/cancel/i.test(err.message||'') ? '' : (err.message || String(err)); }
    finally { attaching=false; }
  };
  $('#dZip',s)?.addEventListener('click', async () => {
    try {
      if (!await documentsAllowed()) return;
      const entries = {};
      const names = receiptZipNames(fs.map(f => f.name));   // every receipt gets its own name: none can overwrite another
      for (const [i, f] of fs.entries()) entries[names[i]] = await files.read(f.path);
      const bytes = zipSync(entries, { level: 6 });
      const path = `Diwan-e-Hisaab/receipts-${id.slice(0,8)}_${exportStamp()}.zip`;
      await saveToDocuments(path, bytes);
      toast(`${fs.length} receipt${fs.length === 1 ? '' : 's'} saved: Documents/${path}`);
    } catch (err) { toast(err.message || String(err), true); }
  });
  $('#dAddPhoto',s).onclick=()=>attachReceipts(async()=>[await takePhoto()]);
  $('#dAddFile',s).onclick=()=>{
    const picker=$('#pick');picker.value='';picker.onchange=()=>attachReceipts(async()=>{
      const result=[];for(const f of picker.files) result.push(await files.keep(new Uint8Array(await f.arrayBuffer()),f.name));return result;
    });picker.click();
  };

  const editEpoch = mayEdit ? await store.meta('epoch') : undefined;
  $('#dCommittedEdit',s)?.addEventListener('click', () => {
    closeSheet();
    go('entry',{ledger:r.ledger_id,committed:{...r,editEpoch}});
  });
  $('#dDiscardEdit',s)?.addEventListener('click', async () => {
    if (!await confirmSheet('Discard proposed edit?', 'The Windows entry will stay as it is.', 'Discard', true)) return;
    await store.discardCommittedEdit(id); await render();
  });
  $('#dEdit', s)?.addEventListener('click', () => { closeSheet(); go('entry', { ledger: led.id, edit: id }); });
  $('#dDel', s)?.addEventListener('click', async () => { if (!await confirmSheet('Delete this entry?', 'It has not reached the computer, so it will be removed completely.', 'Delete', true)) return; let paths; try { paths = await store.deleteLocal(id); } catch (e) { toast(e.message, true); render(); return; } for (const p of paths) await files.remove(p).catch(() => {}); toast('Entry deleted'); render(); });
  $('#dResend', s)?.addEventListener('click', async () => { await store.resend(id); closeSheet(); toast('It will be sent on the next sync'); render(); syncNow(false); });
  $('#dDiscard', s)?.addEventListener('click', async () => { if (!await confirmSheet('Remove from this phone?', 'The entry will not be sent to the computer.', 'Remove', true)) return; for (const p of await store.discard(id)) await files.remove(p).catch(() => {}); render(); });
  $('#dV', s)?.addEventListener('click', async () => {
    const free = await store.freeVouchers(led.id);
    const v = sheet(`<h2>Voucher number</h2><p class="muted small" style="margin-bottom:10px">Use the number you write on the paper bill. Numbers shown below are reserved for this phone by the computer.</p><input class="input" id="vIn" placeholder="e.g. V125" maxlength="60">
      <div class="vchips">${free.map(x => `<button data-v="${esc(x)}">${esc(x)}</button>`).join('') || '<span class="small muted">No reserved numbers yet. Sync with the computer to get some.</span>'}</div><div class="err" id="vErr"></div>
      <div class="row-btns"><button class="btn" data-close style="flex:1">Cancel</button><button class="btn primary" id="vOk" style="flex:1">Save</button></div>`);
    $$('[data-v]', v).forEach(b => b.onclick = () => { $('#vIn', v).value = b.dataset.v; });
    $('#vOk', v).onclick = async () => { try { await store.assignVoucher(id, $('#vIn', v).value); closeSheet(); render(); syncNow(false); } catch (e) { $('#vErr', v).textContent = e.message; } };
  });
}

// ---- add / edit
async function Entry() {
  const led = await store.ledger(route.ledger); if (!led) return go('home');
  const plot = led.type === 'plot', editing = route.committed || (route.edit ? await store.local(route.edit) : null);
  const cats = await store.categories(led.type), sugg = await store.suggestions(), free = plot ? await store.freeVouchers(led.id) : [];
  const assistOn = (await store.meta('assist_off', false)) !== true;   // Settings › Smart entry help
  const paidToNames = route.committed ? [] : await store.paidToNames();
  const lastV = plot ? ((await store.db.query(`SELECT voucher FROM local WHERE ledger_id=? AND voucher<>'' ORDER BY created_at DESC, rowid DESC LIMIT 1`, [led.id]))[0]?.voucher || '') : '';
  // `neutral` MUST be defined before `st`: creating the form state calls blank(), which reads it.
  // (1.0.0/1.0.1 candidates had these two statements the other way round: "Cannot access 'neutral' before initialization".)
  const neutral = defaultCategory(cats);
  const st = route.form || (route.form = { date: editing ? editing.date : today(), voucher: editing ? editing.voucher : (free[0] || ''), lines: [editing ? { ...editing, manual:true } : blank()], files: route.firstReceipt ? [route.firstReceipt] : [] });
  function blank() { return { description: '', note: '', category: neutral, subcategory: '', qty: '', unit: '', rate: '', amount: '', direction: 'expense', manual: false }; }
  st.acceptedAmounts ??= new Set();
  st.paidTo ??= editing && !route.committed ? (editing.supplier || '') : '';
  const snapForm = () => JSON.stringify([st.date, st.voucher, st.paidTo, st.lines.map(l => ['description', 'note', 'category', 'subcategory', 'qty', 'unit', 'rate', 'rate_basis', 'amount', 'direction'].map(k => l[k] ?? ''))]);
  st.initial ??= snapForm();   // 1.0.17: what the form held when it opened, so changes to an entry are not lost without asking
  // ---- receipt reading (1.0.15). One slot, drawn from st.ocr, so a redraw never shows it twice or reads again.
  const ocrX = '<button type="button" class="icon-btn sm" data-ocr="x" aria-label="Dismiss">×</button>';
  const ocrHtml = () => {
    const o = st.ocr; if (!o || !assistOn || o.state === 'dismissed') return '';
    if (o.state === 'reading') return '<div class="kb-assist" role="status" aria-live="polite"><span class="kb-assist-spin" aria-hidden="true"></span><span>Reading the receipt…</span></div>';
    if (o.state === 'failed') return `<div class="kb-assist" role="status"><span>This photo could not be read. The receipt will still be attached.</span>${ocrX}</div>`;
    if (o.state === 'applied') return '<div class="kb-assist ok" role="status"><span>Receipt details filled in — please check them before saving.</span></div>';
    const s = o.s || {}, bits = [];
    if (s.amount) bits.push(`<b>${esc(money(s.amount))}</b>${s.amount_sure ? '' : ' <span class="faint">(check)</span>'}`);
    if (s.date) bits.push(esc(dmy(s.date)));
    if (s.shop) bits.push(esc(s.shop));
    if (s.bill_no) bits.push('Bill ' + esc(s.bill_no));
    if (!bits.length) return `<div class="kb-assist" role="status"><span>No total, date or shop name could be read from this photo. The receipt will still be attached.</span>${ocrX}</div>`;
    const one = st.lines.length === 1, now = Number(st.lines[0].amount);
    const clash = one && s.amount && st.lines[0].amount !== '' && Number.isFinite(now) && now !== s.amount;
    return `<div class="kb-assist${clash ? ' warn' : ''}" role="status"><span>From the receipt: ${bits.join(' · ')}${clash ? ` <span class="faint">(form has ${esc(money(now))})</span>` : ''}${!one && s.amount ? ' <span class="faint">(total for the whole voucher)</span>' : ''}</span>
      <span class="kb-assist-actions"><button type="button" class="btn sm primary" data-ocr="use">${one || !s.amount ? 'Use these' : 'Use date, shop and bill no'}</button>${ocrX}</span></div>`;
  };
  const lineHtml = (ln, i) => `<div class="line qp-entry-line" data-i="${i}">${st.lines.length > 1 ? `<div class="line-head"><span>Line ${i + 1}</span><button class="btn sm danger" data-rm="${i}">Remove</button></div>` : ''}
    <div class="field"><label for="d${i}">Description</label><input class="input" id="d${i}" data-f="description" list="sugg" maxlength="500" autocomplete="off" value="${esc(ln.description)}"><div class="kb-assist" id="ap${i}" data-slot="parse" role="status" aria-live="polite" hidden></div></div>
    <div class="field"><label for="n${i}">Note (optional)</label><textarea class="input" id="n${i}" data-f="note" rows="2" maxlength="1000" placeholder="Not printed in reports">${esc(ln.note || '')}</textarea></div>
    <div class="grid2 qp-entry-amount-row"><div class="field"><label for="a${i}">Amount (Rs)</label><input class="input" id="a${i}" data-f="amount" inputmode="numeric" value="${esc(ln.amount ?? '')}"></div>
      <div class="field"><label>Type</label><div class="seg" role="group" aria-label="Entry type"><button type="button" data-dir="expense" aria-pressed="${ln.direction !== 'adjustment'}">Expense</button><button type="button" data-dir="adjustment" aria-pressed="${ln.direction === 'adjustment'}">Adjustment</button></div></div></div>
    <div class="kb-assist" id="aa${i}" data-slot="amount" role="status" aria-live="polite" hidden></div>
    <div class="grid2"><div class="field"><label for="c${i}">Category</label><select class="input" id="c${i}" data-f="category">${[...new Set([...cats.map(c => c.name), ln.category].filter(Boolean))].map(c => `<option ${c === ln.category ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></div>
      <div class="field"><label for="s${i}">Sub-category</label><select class="input" id="s${i}" data-f="subcategory"><option value="">—</option>${[...new Set([...(cats.find(c => c.name === ln.category)?.subs || []), ln.subcategory].filter(Boolean))].map(c => `<option ${c === ln.subcategory ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></div></div>
    <div class="grid3"><div class="field"><label for="q${i}">Qty</label><input class="input" id="q${i}" data-f="qty" inputmode="decimal" placeholder="1" value="${esc(ln.qty ?? '')}"></div>
      <div class="field"><label for="u${i}">Unit</label><input class="input" id="u${i}" data-f="unit" maxlength="20" placeholder="bag" autocapitalize="none" value="${esc(ln.unit || '')}"></div>
      <div class="field"><label for="r${i}">Rate</label><input class="input" id="r${i}" data-f="rate" inputmode="decimal" value="${esc(ln.rate ?? '')}"></div></div><div class="field"><label for="basis${i}">Rate basis (items per quoted rate)</label><input class="input" id="basis${i}" data-f="rate_basis" list="rateBasisOptions" placeholder="Per 1 item" inputmode="numeric" value="${esc(ln.rate_basis ?? '')}"></div></div>`;
  const total = () => st.lines.reduce((t, l) => t + (Number(l.amount) || 0) * (l.direction === 'adjustment' ? -1 : 1), 0);
  $('#app').innerHTML = `<div class="bar qp-entry-topbar"><button class="icon-btn" id="eBack" aria-label="Back">${I.back}</button><h1>${editing ? 'Edit entry' : 'New entry'} · ${esc(led.name)}</h1></div>
    <div class="page qp-entry-page"><datalist id="sugg">${sugg.slice(0, 300).map(s => `<option value="${esc(s.description)}">`).join('')}</datalist>
    <section class="qp-entry-section qp-entry-line-workspace"><div class="qp-entry-section-header"><h2>Expense details</h2></div><div class="card qp-entry-lines" id="eLines">${st.lines.map(lineHtml).join('')}</div>
    ${editing ? '' : '<button class="btn block" id="eAddLine" style="margin-bottom:12px">+ Add another line to this voucher</button>'}</section>
    <section class="qp-entry-section qp-entry-reference"><div class="qp-entry-section-header"><h2>${plot ? 'Date and voucher' : 'Expense date'}</h2></div><div class="grid2"><div class="field"><label for="eDate">Date</label><input class="input" id="eDate" type="date" value="${esc(st.date)}"></div>
      ${plot ? `<div class="field"><label for="eV">Voucher number</label><input class="input" id="eV" ${route.committed?'readonly':''} maxlength="60" placeholder="No number yet" value="${esc(st.voucher)}"></div>` : '<div></div>'}</div>
    ${plot && !route.committed ? `<div class="vchips" style="margin:-6px 0 6px">${free.slice(0, 5).map(x => `<button type="button" data-v="${esc(x)}" aria-pressed="${st.voucher === x}">${esc(x)}</button>`).join('')}${lastV && !free.includes(lastV) ? `<button type="button" data-v="${esc(lastV)}" aria-pressed="${st.voucher === lastV}">Same: ${esc(lastV)}</button>` : ''}<button type="button" data-v="" aria-pressed="${!st.voucher}">No number yet</button></div>
      <p class="hint" id="vHint" style="margin-bottom:12px"></p>` : ''}
    ${route.committed ? '' : `<div class="field"><label for="ePaidTo">Paid to (optional)</label><input class="input" id="ePaidTo" list="paidToList" maxlength="150" autocomplete="off" placeholder="Person or shop" value="${esc(st.paidTo)}"><datalist id="paidToList">${paidToNames.map(n => `<option value="${esc(n)}">`).join('')}</datalist></div>`}
    </section><section class="qp-entry-section qp-entry-receipts"><div class="qp-entry-section-header"><h2>Receipts</h2></div>
    ${`<div class="thumbs" id="eThumbs" style="margin-bottom:8px">${st.files.map((f, i) => `<div class="thumb">${f.mime.startsWith('image/') ? `<img src="${esc(files.src(f.path))}" alt="">` : 'PDF<br>' + esc(f.name.slice(0, 14))}<button data-rf="${i}" aria-label="Remove receipt">×</button></div>`).join('')}</div>
    <div id="eOcr">${ocrHtml()}</div>
    <div class="row-btns" style="margin-bottom:12px"><button class="btn" id="eCam">Take photo</button><button class="btn" id="eFile">Choose file</button></div>`}
    </section><div class="err" id="eErr" role="alert"></div>
    <div class="sticky-foot qp-entry-savebar"><button class="btn" id="eCancel">Cancel</button><button class="btn primary" id="eSave">Save${st.lines.length > 1 ? ` ${st.lines.length} lines` : ''} · <span class="num" id="eTot">${money(total())}</span></button></div></div>`;
  const hint = () => { const h = $('#vHint'); if (!h) return; const v = st.voucher.trim();
    h.textContent = !v ? 'Saved without a number and marked “voucher number pending”. Give it a number later; it is never invented for you.' : free.includes(v) ? 'Reserved for this phone by the computer — safe to write on the bill.' : 'Not one of this phone’s reserved numbers. Use it only if the bill already has this number.'; };
  hint();
  const leave = async () => { for (const f of st.files) await files.remove(f.path).catch(() => {}); route.form = null; go('ledger', { id: led.id }); };
  $('#eBack').onclick = async () => { const dirty = editing ? (st.files.length || snapForm() !== st.initial) : (st.files.length || st.paidTo || st.lines.some(l => l.description || l.amount)); if (dirty && !await confirmSheet('Discard unsaved changes?', 'New receipts and changes in this form will not be saved.', 'Discard', true)) return; leave(); };
  $('#eCancel').onclick = $('#eBack').onclick;
  $('#eDate').onchange = e => { st.date = e.target.value; };
  $('#ePaidTo')?.addEventListener('input', e => { st.paidTo = e.target.value; });
  if (plot) { $('#eV').oninput = e => { st.voucher = e.target.value; $$('[data-v]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === st.voucher))); hint(); }; $$('[data-v]').forEach(b => b.onclick = () => { st.voucher = b.dataset.v; $('#eV').value = st.voucher; $$('[data-v]').forEach(x => x.setAttribute('aria-pressed', String(x === b))); hint(); }); }
  $('#eLines').addEventListener('input', e => {
    const i = Number(e.target.closest('.line').dataset.i), f = e.target.dataset.f, ln = st.lines[i]; if (!f) return; ln[f] = e.target.value;
    if (f === 'amount') ln.manual = e.target.value !== '';
    if (f === 'description') { const s = sugg.find(x => x.description === ln.description); if (s) { if (s.category) ln.category = s.category; ln.subcategory = s.subcategory || ''; if (!ln.unit && s.unit) ln.unit = s.unit; if (!ln.rate && s.rate != null) ln.rate = s.rate; render(); setTimeout(() => $(`#q${i}`)?.focus(), 0); return; } }
    if (f === 'category') { ln.subcategory = ''; render(); return; }
    if(f==='rate_basis' || ((f==='qty'||f==='rate') && editing && ln.rate_basis!=null && ln.rate_basis!==''))ln.manual=false;
    if (['qty','rate','rate_basis'].includes(f) && !ln.manual && ln.rate !== '' && ln.rate != null) { try {const q = ln.qty === '' || ln.qty == null ? 1 : Number(ln.qty); if (!(q > 0)) throw new Error('Quantity must be more than zero.'); ln.amount=String(purchaseGross(q,ln.rate,ln.rate_basis)); $(`#a${i}`).value=ln.amount; $('#eErr').textContent='';}catch(err){ln.amount='';$(`#a${i}`).value='';$('#eErr').textContent=err.message;} }
    $('#eTot').textContent = money(total());
    if (['description','amount','qty','rate','rate_basis'].includes(f)) helpLater(i);
  });
  // ---- smart entry help (1.0.14; same rules as Windows). One message slot per line and kind: a new message
  // replaces the old one, and an answer that arrives after a newer edit is dropped, so nothing shows twice.
  const formNode = $('#eLines'), timers = {}, seqs = {};
  const slotSet = (id, html, warn) => { const el = $('#' + id); if (!el || !formNode.isConnected) return; el.className = 'kb-assist' + (warn ? ' warn' : ''); el.innerHTML = html; el.hidden = false; };
  const slotClear = id => { const el = $('#' + id); if (el && formNode.isConnected) { el.hidden = true; el.innerHTML = ''; el.className = 'kb-assist'; } };
  const numOf = v => { if (v === '' || v == null) return null; const n = Number(String(v).replace(/,/g, '')); return Number.isFinite(n) ? n : NaN; };
  const qfmt = (q, u) => (Number.isInteger(q) ? q.toLocaleString('en-PK') : String(+q.toFixed(3))) + (u ? ' ' + u : '');
  function parseHelp(i) {
    const ln = st.lines[i]; if (!ln || !formNode.isConnected) return;
    const r = assistOn ? parseDescription(ln.description) : null, basis = String(ln.rate_basis ?? '').trim();
    const per = (r && r.basis) || 1;                        // "18000 per 1000": the rate basis the description states
    if (!r || (basis && basis !== '1' && numOf(basis) !== per)) return slotClear('ap' + i);
    const amt = numOf(ln.amount);
    if (amt === r.amount && numOf(ln.qty) === r.qty && numOf(ln.rate) === r.rate && (numOf(basis) || 1) === per) return slotClear('ap' + i);
    const what = `${esc(qfmt(r.qty, r.unit))} × ${esc(money(r.rate))}${per !== 1 ? ' per ' + esc(per.toLocaleString('en-PK')) : ''} = <b>${esc(money(r.amount))}</b>`;
    const differs = amt != null && !Number.isNaN(amt) && amt !== r.amount;
    slotSet('ap' + i, `<span>${differs ? `Description works out to ${what} (amount says ${esc(money(amt))}).` : 'Understood: ' + what}</span><button type="button" class="btn sm" data-assist-fill="${i}">Fill qty, rate &amp; amount</button>`, differs);
  }
  async function amountHelp(i) {
    const ln = st.lines[i]; if (!ln || !formNode.isConnected) return;
    const my = seqs[i] = (seqs[i] || 0) + 1, amt = numOf(ln.amount), desc = String(ln.description || '').trim(), key = itemKey(desc);
    if (!assistOn || !key || ln.direction === 'adjustment' || amt == null || Number.isNaN(amt) || amt <= 0) return slotClear('aa' + i);
    let hist; try { hist = await store.assistHistory(key.split(' ')[0], editing?.id || ''); } catch { return; }
    if (my !== seqs[i] || !formNode.isConnected) return;     // a newer check replaced this one
    const r = typical(hist, { description: desc, amount: amt, qty: numOf(ln.qty), rate: numOf(ln.rate), basis: numOf(ln.rate_basis), unit: ln.unit || null });
    if (!r.flag) return slotClear('aa' + i);
    const last = (r.recent || [])[0];
    const unitWord = u => { u = String(u || '').trim(); return u.length > 3 && /s$/i.test(u) ? u.slice(0, -1) : (u || 'unit'); };
    const per = r.basis === 'unit' ? ' per ' + esc(unitWord(last && last.unit)) : ' per entry';
    slotSet('aa' + i, `<span><b>Unusual amount.</b> Past “${esc(r.key)}” entries are about ${esc(money(r.typical))}${per} (${r.samples} entries); this one is ${esc(money(r.value))}${per}${r.flag === 'high' ? ' — an extra zero?' : ' — a missing zero?'}${last ? ` <span class="faint">Last: ${esc(dmy(last.date))}, ${esc(money(last.unit_price || last.amount))}${last.unit_price ? per : ''}${last.ledger ? ' in ' + esc(last.ledger) : ''}.</span>` : ''}</span>`, true);
  }
  function helpLater(i) { clearTimeout(timers['p' + i]); clearTimeout(timers['a' + i]); timers['p' + i] = setTimeout(() => parseHelp(i), 250); timers['a' + i] = setTimeout(() => amountHelp(i), 450); }
  st.lines.forEach((_, i) => helpLater(i));
  $('#eLines').addEventListener('click', e => { const fill = e.target.closest('[data-assist-fill]');
    if (fill) { const i = Number(fill.dataset.assistFill), ln = st.lines[i], r = ln && parseDescription(ln.description); if (!r) return;
      ln.qty = String(r.qty); if (!ln.unit) ln.unit = r.unit; ln.rate = String(r.rate); if (r.basis) ln.rate_basis = String(r.basis); ln.manual = false;
      try { ln.amount = String(purchaseGross(r.qty, r.rate, ln.rate_basis)); } catch { ln.amount = String(r.amount); }
      render(); return; } });
  $('#eLines').addEventListener('click', e => { const d = e.target.closest('[data-dir]'), rm = e.target.closest('[data-rm]');
    if (d) { st.lines[Number(d.closest('.line').dataset.i)].direction = d.dataset.dir; render(); } if (rm) { st.lines.splice(Number(rm.dataset.rm), 1); render(); } });
  $('#eAddLine')?.addEventListener('click', () => { st.lines.push({ ...blank(), category: st.lines[st.lines.length - 1].category }); render(); setTimeout(() => $(`#d${st.lines.length - 1}`)?.focus(), 0); });
  // Save is held back while a receipt is still being copied and hashed, so an entry can never be saved without it.
  const busy = on => { st.busy = Math.max(0, (st.busy || 0) + (on ? 1 : -1)); const b = $('#eSave'); if (b) b.disabled = st.busy > 0; };
  if (st.busy) $('#eSave').disabled = true;
  const addFile = async fn => { busy(true); try { const kept = await fn(); if (route.form !== st || route.name !== 'entry') { await files.remove(kept.path).catch(() => {}); return; } st.files.push(kept); } catch (e) { if (!/cancel/i.test(e.message || '')) toast(e.message || String(e), true); } finally { busy(false); if (route.name === 'entry') render(); } };   // 1.0.17: a photo finished after the form was left is not kept
  $('#eCam')?.addEventListener('click', () => addFile(takePhoto));
  $('#eFile')?.addEventListener('click', () => { const p = $('#pick'); p.value = ''; p.onchange = async () => { for (const f of p.files) await addFile(async () => files.keep(new Uint8Array(await f.arrayBuffer()), f.name)); }; p.click(); });
  const paintOcr = () => { if (route.form === st && route.name === 'entry') { const el = $('#eOcr'); if (el) el.innerHTML = ocrHtml(); } };
  async function readReceipt() {
    if (!assistOn) return;
    const f = [...st.files].reverse().find(x => /^image\//.test(x.mime || ''));
    if (!f) { if (st.ocr) { st.ocr = null; paintOcr(); } return; }
    if (st.ocr && st.ocr.path === f.path) return;                       // this photo was already read (or is being read)
    st.ocr = { path: f.path, state: 'reading' }; paintOcr();
    let next;
    try { next = { path: f.path, state: 'done', s: receiptSuggestions(rowsFromWords((await readReceiptText(f.path)).words)) }; }
    catch (e) { next = { path: f.path, state: 'failed' }; }
    if (st.ocr?.path !== f.path) return;                                 // a newer photo replaced this one
    st.ocr = next; paintOcr();
  }
  $('#eOcr').addEventListener('click', e => {
    const b = e.target.closest('[data-ocr]'); if (!b || !st.ocr) return;
    if (b.dataset.ocr === 'x') { st.ocr = { ...st.ocr, state: 'dismissed' }; return paintOcr(); }
    const s = st.ocr.s || {}, ln = st.lines[0], one = st.lines.length === 1;
    if (s.amount && one) { ln.amount = String(s.amount); ln.manual = true; }
    if (s.date) st.date = s.date;
    if (s.shop && !route.committed && !String(st.paidTo || '').trim()) st.paidTo = s.shop;
    if (s.bill_no) { const line = 'Bill no ' + s.bill_no; if (!String(ln.note || '').includes(line)) ln.note = String(ln.note || '').trim() ? String(ln.note).trim() + '\n' + line : line; }
    st.ocr = { ...st.ocr, state: 'applied' }; render();
  });
  readReceipt();
  $$('[data-rf]').forEach(b => b.onclick = async () => { const [f] = st.files.splice(Number(b.dataset.rf), 1); await files.remove(f.path).catch(() => {}); render(); });
  $('#eSave').onclick = async event => {
    const button = event.currentTarget;
    button.disabled = true;
    try {
      for(const [i,line] of st.lines.entries()){const x=cleanLine(line,i+1); if(x.rate_basis!==null && (!editing || ['qty','rate','rate_basis','amount'].some(k=>editing[k]!==x[k])) && x.amount!==purchaseGross(x.qty,x.rate,x.rate_basis))throw Error('Amount must match quantity × rate ÷ rate basis. Clear the basis to record a manual amount.'); if((!editing || ['qty','rate','rate_basis','amount'].some(k=>(editing[k]??null)!==(x[k]??null))) && !reviewAmount(x.qty,x.rate,x.rate_basis,x.amount,st.acceptedAmounts,money)){button.disabled=false;return;}}
      if (route.committed) await store.queueCommittedEdit(route.committed,{...st.lines[0],date:st.date},st.files);
      else if (editing) await store.updateLocal(editing.id, { ...st.lines[0], date: st.date, voucher: plot ? st.voucher : '', paid_to: st.paidTo },st.files);
      else await store.saveGroup({ ledger_id: led.id, date: st.date, voucher: plot ? st.voucher : '', provisional: plot && !st.voucher.trim(), lines: st.lines, files:st.files, paid_to: st.paidTo });
      route.form = null; toast(route.committed ? 'Edit saved locally for Windows review' : editing ? 'Saved' : 'Saved on this phone'); go('ledger', { id: led.id }); syncNow(false);
    } catch (e) { $('#eErr').textContent = e.message || String(e); $('#eErr').scrollIntoView({ block: 'center' }); button.disabled = false; }
  };
}

// ---- Books Assistant on the phone (1.0.22): words or a bill photo -> a draft of phone entries the owner checks,
// then saves. Works offline from this phone's copy (src/core/saathi.js). One conversation per Plot while the app runs.
const SAATHI_TEXT = {   // [Roman Urdu, English]: the screen follows the language the owner writes in
  title: ['Books Assistant', 'Books Assistant'],
  hello: ['Assalam o alaikum. Likhiye kya kharida aur kis ko kitne diye; ya bill ki photo lein. Main draft bana kar dikhaunga, save aap karenge. (You can also write in English.)',
    'Hello. Write what was bought and who was paid how much, or take a bill photo. I will make a draft; you save it.'],
  hint: ['Phone par ye kharidari aur mazdoori ki entries banata hai, aur register se sawalon ke jawab deta hai: “raft pe kitna kharcha hua?”, “Baber ko kitne diye?”, “is hafte ka hisaab”. Stock ka istemal, ginti aur galti theek karna computer ke Assistant mein hota hai. Ghalat save ho jaye to “abhi wala save wapas karo”. Internet ki zaroorat nahi.',
    'On the phone it makes purchase and labour entries, and answers from the register: “how much was spent on raft?”, “how much did we pay Baber?”, “weekly check”. Stock use, counts and corrections are done in the computer’s Assistant. Saved something wrong? “undo the last save”. No internet needed.'],
  placeholder: ['Jaise: 500 bori cement 1450 rate pe kharidi. Raft pe mistri ko 25 hazar diye.', 'For example: bought 500 bags cement at 1450. Paid the mason 25,000 for raft.'],
  send: ['Bhejo', 'Send'], bill: ['Bill ki photo', 'Bill photo'], billReading: ['Bill parh raha hoon (phone par)…', 'Reading the bill (on the phone)…'],
  save: ['Theek hai, save karo', 'Looks right, save'], clear: ['Sab hatao', 'Clear all'], remove: ['Hatao', 'Remove'],
  ok: ['Save hoga', 'Will be saved'], ask: ['Jawab chahiye', 'Needs an answer'], pc: ['Computer par karein', 'Do this on the computer'],
  answer: ['Jawab do', 'Answer'], undoLast: ['Akhri save wapas karo', 'Undo the last save'], undoIt: ['Haan, wapas karo', 'Yes, undo it'],
  undoTitle: ['Ye entries phone se hat jayengi', 'These entries will be removed from the phone'], cancel: ['Rehne do', 'Cancel'],
  undone: ['Wapas ho gaya. Entries phone se hat gayin.', 'Undone. The entries were removed from the phone.'], saved: ['Phone par save', 'Saved on this phone'],
  noRead: ['Photo parhi nahi ja saki. Saaf, seedhi photo lein, ya baat likh dein.', 'The photo could not be read. Take a clear, straight photo, or type it instead.'],
};
const saathiSessions = new Map();
async function Assistant() {
  const myRoute = route, lid = myRoute.id;
  const led = await store.ledger(lid);
  if (route !== myRoute) return;
  if (!led || led.type !== 'plot') return go('home');
  if (!saathiSessions.has(lid)) saathiSessions.set(lid, { ...Saathi.newSession(), photos: [] });
  const s = saathiSessions.get(lid);
  const L = key => SAATHI_TEXT[key][s.lang === 'en' ? 1 : 0];
  let busy = false;
  const ctx = async () => {
    const all = await store.ledgers();
    const others = [];
    for (const l of all) if (l.id !== lid) others.push(...(await store.view(l.id)).items);
    return { today: today(), entries: (await store.view(lid)).items, others };
  };
  const dropPhotos = async () => { for (const f of s.photos.splice(0)) await files.remove(f.path).catch(() => {}); };
  const message = m => `<div class="assistant-msg ${m.role === 'owner' ? 'mine' : ''}"><p translate="no">${esc(m.text)}</p>${m.via ? `<span class="small faint">${esc(m.via)}</span>` : ''}</div>`;
  const rowCard = r => {
    const chip = r.status === 'ready' ? `<span class="chip ok">${L('ok')}</span>` : r.status === 'ask' ? `<span class="chip pending">${L('ask')}</span>` : `<span class="chip">${L('pc')}</span>`;
    const q = r.question;
    const askHtml = q ? `<p class="assistant-q">${esc(q.text)}</p><div class="assistant-opts">${q.options.map(o => `<button type="button" class="btn sm" data-opt="${r.n}" data-field="${esc(q.field)}" data-value="${esc(o.value)}">${esc(o.label)}</button>`).join('')}</div>
      ${q.kind !== 'choice' ? `<form class="assistant-answer" data-answer="${r.n}" data-field="${esc(q.field)}"><input class="input" ${q.kind === 'number' ? 'inputmode="decimal"' : q.kind === 'date' ? `type="date" max="${today()}"` : ''} aria-label="${esc(q.text)}" required><button class="btn sm primary" type="submit">${L('answer')}</button></form>` : ''}` : '';
    return `<div class="card assistant-row ${r.status}"><div class="assistant-row-head"><b>${esc(r.title)}</b>${chip}</div>
      ${(r.lines || []).map(x => `<p class="small">${esc(x)}</p>`).join('')}${(r.notes || []).map(x => `<p class="small assistant-note">${esc(x)}</p>`).join('')}${askHtml}
      <button type="button" class="btn sm assistant-remove" data-drop="${r.n}" aria-label="${L('remove')}">${L('remove')}</button></div>`;
  };
  async function paint(focus = false) {
    const c = await ctx();
    if (route !== myRoute) return;
    const v = Saathi.view(s, c), undo = await Saathi.undoPreview(store, lid, s.lang);
    if (route !== myRoute) return;
    const ready = v.rows.filter(r => r.status === 'ready').length, open = v.rows.filter(r => r.status === 'ask').length;
    $('#app').innerHTML = `<div class="bar"><button class="icon-btn" id="aBack" aria-label="Back">${I.back}</button><h1>${L('title')} · ${esc(led.name)}</h1></div>
      <div class="page assistant-page">
        <div class="assistant-chat" id="aChat" role="log" aria-live="polite">${message({ role: 'saathi', text: L('hello') })}${v.messages.map(message).join('')}</div>
        ${v.rows.length ? `<div class="assistant-rows">${v.rows.map(rowCard).join('')}</div>
          <div class="row-btns assistant-actions"><button class="btn" id="aClear">${L('clear')}</button><button class="btn primary" id="aSave" ${ready && !open ? '' : 'disabled'}>${L('save')}${ready ? ` (${ready})` : ''}</button></div>` : ''}
        ${undo.can && !v.rows.length ? `<button class="btn block" id="aUndo">${L('undoLast')}</button>` : ''}
        <form class="assistant-form" id="aForm"><textarea class="input" id="aText" rows="2" maxlength="2000" placeholder="${esc(L('placeholder'))}" aria-label="${esc(L('placeholder'))}"></textarea>
          <div class="row-btns"><button class="btn" type="button" id="aBill">${L('bill')}</button><button class="btn primary" type="submit">${L('send')}</button></div></form>
        <p class="small muted assistant-hint">${esc(L('hint'))}</p>
      </div>`;
    $('#aBack').onclick = () => go('ledger', { id: lid });
    const chat = $('#aChat'); chat.scrollTop = chat.scrollHeight;
    if (focus) $('#aText').focus();
    const run = async fn => { if (busy) return; busy = true; try { await fn(); } catch (e) { toast(e.message || String(e), true); } finally { busy = false; } if (route === myRoute) await paint(); };
    $('#aForm').onsubmit = e => { e.preventDefault(); const text = $('#aText').value.trim(); if (!text) return;
      run(async () => { const got = Saathi.say(s, text, await ctx()); if (got.kind === 'undo') await askUndo(); }); };
    $('#aText').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('#aForm').requestSubmit(); } };
    $$('[data-opt]').forEach(b => b.onclick = () => run(async () => Saathi.reply(s, Number(b.dataset.opt), b.dataset.field, b.dataset.value, await ctx())));
    $$('[data-answer]').forEach(f => f.onsubmit = e => { e.preventDefault(); run(async () => Saathi.reply(s, Number(f.dataset.answer), f.dataset.field, $('input', f).value, await ctx())); });
    $$('[data-drop]').forEach(b => b.onclick = () => run(async () => { Saathi.drop(s, Number(b.dataset.drop)); if (!s.intents.some(i => i.bill)) await dropPhotos(); }));
    $('#aClear')?.addEventListener('click', () => run(async () => { s.intents = []; await dropPhotos(); }));
    $('#aSave')?.addEventListener('click', () => run(async () => {
      const { photoUsed } = await Saathi.save(store, led, s, await ctx(), cleanLine, s.photos);
      if (photoUsed) s.photos = []; else await dropPhotos();
      toast(L('saved')); syncNow(false);
    }));
    $('#aUndo')?.addEventListener('click', () => run(askUndo));
    $('#aBill').onclick = () => run(async () => {
      let photo;
      try { photo = await takePhoto(); } catch (e) { if (/cancel/i.test(e.message || '')) return; throw e; }
      if (route !== myRoute) { await files.remove(photo.path).catch(() => {}); return; }
      toast(L('billReading'));
      let rows;
      try { rows = rowsFromWords((await readReceiptText(photo.path)).words); }
      catch { await files.remove(photo.path).catch(() => {}); throw new Error(L('noRead')); }
      const added = Saathi.addBill(s, rows, receiptSuggestions(rows, today()), await ctx());
      if (added) s.photos.push(photo); else await files.remove(photo.path).catch(() => {});
    });
  }
  async function askUndo() {
    const p = await Saathi.undoPreview(store, lid, s.lang);
    if (!p.can) { s.messages.push({ role: 'saathi', text: p.reason }); return; }
    const yes = await confirmSheet(L('undoTitle'), p.titles.join(' · '), L('undoIt'), true);
    if (!yes) return;
    for (const path of await Saathi.undo(store, lid, s.lang)) await files.remove(path).catch(() => {});
    s.messages.push({ role: 'saathi', text: L('undone') });
    toast(L('undone'));
  }
  await paint(true);
}

// ---- settings, pairing, software updates
async function Settings() {
  const settingsRoute = route;
  const st = await engine.state(), c = await store.counts(), updateFeed = await store.meta('github_update_feed', ''), feed = feedOf(updateFeed), relay = await store.meta('relay_config');
  const uiTheme = await store.meta('ui_theme') || 'system', uiDensity = await store.meta('ui_density') || 'comfortable', uiLang = await store.meta('ui_language') || 'en';
  const registers = await store.ledgers(), assistOn = (await store.meta('assist_off', false)) !== true, updateAuto = (await store.meta('update_auto_off', false)) !== true;
  const syncBar = await barHtml();
  if (route !== settingsRoute) return;
  $('#app').innerHTML = `<div class="bar qp-settings-topbar"><button class="icon-btn" id="sBack" aria-label="Back">${I.back}</button><h1>Settings</h1></div>
    <div class="page qp-mobile-settings"><div id="syncBar">${syncBar}</div>
    <section class="qp-settings-section"><div class="qp-settings-section-head"><h2>Computer</h2></div><div class="card qp-settings-card"><div class="item"><div class="m"><b>${st.paired ? esc(st.pc_name || 'Paired computer') : 'Not paired'}</b><span>${st.paired ? 'Reconnects automatically on the same Wi-Fi.' : 'On the computer open Settings › Phone Access › Diwan-e-Hisaab Android app › Pair.'}</span></div></div>
      <div class="item"><div class="row-btns"><button class="btn primary" id="sScan">Scan pairing code</button><button class="btn" id="sPin">Use PIN</button></div></div></div></section>
    ${RELAY_RELEASE_ENABLED && st.paired ? `<div class="label">Remote sync</div><div class="card"><div class="item"><div class="m"><b>${relay ? 'Relay configured' : 'Direct connection only'}</b><span>Uses the relay when Windows cannot be reached directly.</span></div><button class="btn" id="sRelay">Configure</button></div></div>` : ''}
    <section class="qp-settings-section"><div class="qp-settings-section-head"><h2>On this phone</h2></div><div class="card qp-settings-card"><div class="item"><div class="m"><b>${c.pending} entries and ${c.files} receipts waiting to sync</b><span>${c.failed + c.files_failed} failed · ${c.attention} need review · ${c.provisional} without a voucher number</span></div></div></div></section>
    <section class="qp-settings-section"><div class="qp-settings-section-head"><h2>Smart entry help</h2></div><div class="card qp-settings-card"><label class="item kb-assist-toggle" for="sAssist"><div class="m"><b>Check descriptions and amounts</b><span>Understands “Cement 50 bags @1250” and warns when an amount looks like an extra or missing zero. Works offline; nothing is sent anywhere.</span></div><input type="checkbox" id="sAssist" ${assistOn ? 'checked' : ''}></label></div></section>
        <section class="qp-settings-section"><div class="qp-settings-section-head"><h2>Appearance</h2></div><div class="card qp-settings-card">
      <div class="item"><div class="m"><b>Theme</b><span>System follows the phone setting.</span></div></div>
      <div class="item"><div class="row-btns">${[['system','System'],['light','Light'],['dark','Dark']].map(([v,l]) => `<button class="btn sm" data-ui-theme="${v}" ${uiTheme === v ? 'disabled' : ''}>${l}</button>`).join('')}</div></div>
      <div class="item"><div class="m"><b>Language</b><span>Every screen and the PDFs you send. Your entries and names stay as you typed them.</span></div></div>
      <div class="item"><div class="row-btns" translate="no">${[['en','English'],['ur','Roman Urdu']].map(([v,l]) => `<button class="btn sm" data-ui-lang="${v}" ${uiLang === v ? 'disabled' : ''}>${l}</button>`).join('')}</div></div>
      <div class="item"><div class="m"><b>Row density</b><span>Compact fits more entries.</span></div></div>
      <div class="item"><div class="row-btns">${[['comfortable','Comfortable'],['compact','Compact']].map(([v,l]) => `<button class="btn sm" data-ui-density="${v}" ${uiDensity === v ? 'disabled' : ''}>${l}</button>`).join('')}</div></div></div></section>
    <section class="qp-settings-section"><div class="qp-settings-section-head"><h2>Software updates</h2></div><div class="card qp-settings-card"><div class="item"><div class="m"><b>Diwan-e-Hisaab ${esc(info.version)}</b><span id="uState">Updates are checked for a valid Diwan-e-Hisaab signature before Android is asked to install them.</span></div></div>
      <div class="item"><div class="row-btns"><button class="btn primary" id="uOnline">Check for updates</button></div></div>
      <details class="item kb-more" id="uMore" ${updateMoreOpen ? 'open' : ''}><summary>More update options</summary>
      <label class="kb-assist-toggle kb-more-row" for="uAuto"><div class="m"><b>Check automatically</b><span>15 seconds after the app opens, then every minute while it is on screen; only a tiny signed file is read. Android asks you to tap Install.</span></div><input type="checkbox" id="uAuto" ${updateAuto ? 'checked' : ''}></label>
      <div class="row-btns kb-more-row"><button class="btn" id="uFile">Choose update file</button><button class="btn" id="uPc" ${st.paired ? '' : 'disabled'}>Check the computer</button><button class="btn" id="uFeed">Update address</button></div></details></div></section>
    <p class="small muted qp-settings-disclosure" style="margin:14px 4px">The computer keeps the main books. This phone keeps a copy for offline use and sends new entries and receipts when both are on the same Wi‑Fi. Everything sent is encrypted for your computer only.</p></div>${mobileTabs('settings', registers.length === 1 ? registers[0].id : '', registers.length > 1)}`;
  $('#sBack').onclick = () => go('home'); bindBar(); bindMobileTabs(registers);
  $$('[data-ui-theme]').forEach(b => b.onclick = async () => { await store.setMeta('ui_theme', b.dataset.uiTheme); await applyAppearance(); render(); });
  $$('[data-ui-density]').forEach(b => b.onclick = async () => { await store.setMeta('ui_density', b.dataset.uiDensity); await applyAppearance(); render(); });
  $$('[data-ui-lang]').forEach(b => b.onclick = async () => { await store.setMeta('ui_language', b.dataset.uiLang); location.reload(); });
  $('#uMore').ontoggle = e => { updateMoreOpen = e.target.open; };
  $('#uAuto').onchange = async e => { await store.setMeta('update_auto_off', !e.target.checked); if (e.target.checked) autoUpdateCheck(true); };
  $('#sAssist').onchange = async e => { await store.setMeta('assist_off', !e.target.checked); toast(e.target.checked ? 'Smart entry help is on' : 'Smart entry help is off'); };
  $('#sRelay')?.addEventListener('click', () => {
    const form=sheet(`<h2>Remote sync relay</h2><form id="relayForm">
      <div class="field"><label for="relayUrl">HTTPS relay address</label><input class="input" id="relayUrl" type="url" required value="${esc(relay?.url || '')}"></div>
      <div class="field"><label for="relayPc">Windows relay ID</label><input class="input" id="relayPc" required value="${esc(relay?.windows || '')}"></div>
      <div class="field"><label for="relayToken">Phone relay token</label><input class="input" id="relayToken" type="password" autocomplete="new-password" ${relay?'':'required'}></div>
      <p id="relayError" role="status"></p><button class="btn primary">Save</button>
      ${relay?'<button type="button" class="btn" id="relayDisable">Disable</button>':''}
      <button type="button" class="btn" data-close>Cancel</button></form>`);
    $('#relayForm',form).onsubmit=async event=>{
      event.preventDefault();
      try {
        const url=new URL($('#relayUrl',form).value.trim());
        if (url.protocol!=='https:' || url.username || url.password || url.search || url.hash) throw new Error('Enter an HTTPS relay address.');
        const windows=$('#relayPc',form).value.trim(), token=$('#relayToken',form).value.trim();
        if (relay && (url.href.replace(/\/$/,'')!==relay.url || windows!==relay.windows)) throw new Error('Disable the current relay before changing its address or Windows ID.');
        if (!/^[a-zA-Z0-9_-]{1,64}$/.test(windows)) throw new Error('Enter the Windows relay ID.');
        await store.setMeta('relay_config',{url:url.href.replace(/\/$/,''),windows,token:token || relay.token});
        closeSheet();render();
      } catch (err) { $('#relayError',form).textContent=err.message; }
    };
    $('#relayDisable',form)?.addEventListener('click',async()=>{
      const [{n}]=await store.db.query("SELECT count(*) n FROM relay_outbox WHERE wire<>''",[]);
      if(n){$('#relayError',form).textContent='Wait for Windows to confirm outstanding relay requests before disabling.';return;}
      await store.setMeta('relay_config',null);closeSheet();render();
    });
  });
  const paired = async r => { closeSheet(); toast('Paired with ' + r.name + (r.discarded ? `. ${r.discarded} proposed edit${r.discarded === 1 ? '' : 's'} for the previous computer ${r.discarded === 1 ? 'was' : 'were'} discarded.` : '')); await render(); syncNow(true); };
  // 1.0.18: pairing with a DIFFERENT computer drops proposed edits made for the old one; ask first
  const confirmLoss = n => confirmSheet('Pair with a different computer?', `${n} proposed edit${n === 1 ? '' : 's'} on this phone ${n === 1 ? 'is' : 'are'} waiting for the previous computer. ${n === 1 ? 'It' : 'They'} will be discarded if you pair with this computer. Entries saved on this phone are kept.`, 'Discard and pair', true);
  const pairFailed = e => toast(e.message || String(e), e?.code !== 'pair_cancelled');
  const pair = async text => { try { await paired(await engine.pair(text, confirmLoss)); } catch (e) { pairFailed(e); } };
  const scan = async (alternate = false) => {
    let text;
    try { text = await scanQr(alternate); } catch (e) { /* The native scanner can reject on cancel or camera errors. */ }
    if (text) return pair(text);
    const s = sheet(`<h2>QR code was not scanned</h2><p class="muted small">Check camera permission and keep all four corners visible. Move the phone slightly farther from the screen if it cannot focus.</p><div class="row-btns" style="margin-top:12px"><button class="btn" data-close>Close</button><button class="btn" id="sTryPin">Use PIN</button>${alternate ? '' : '<button class="btn primary" id="sAltScan">Try alternate scanner</button>'}</div>`);
    $('#sTryPin', s).onclick = () => openPin();
    const retry = $('#sAltScan', s);
    if (retry) retry.onclick = () => { closeSheet(); scan(true); };
  };
  $('#sScan').onclick = () => scan();
  const openPin = () => {
    const s = sheet(`<h2>Pair with PIN</h2><p class="muted small">On Windows, open Pair Phone and select Use PIN.</p><form><label for="pT">Six-digit PIN</label><input class="input" id="pT" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required autocomplete="off"><p id="pMsg" class="small muted" role="status"></p><div class="row-btns"><button type="button" class="btn" data-close>Cancel</button><button class="btn primary" id="pOk">Continue</button></div></form>`);
    $('form', s).onsubmit = async e => {
      e.preventDefault();
      const button = $('#pOk', s), msg = $('#pMsg', s);
      button.disabled = true; msg.textContent = 'Finding the computer on Wi-Fi…';
      try {
        const computers = await discoverPairing();
        if (!computers.length) throw new Error('No computer showing a PIN was found. Check that both devices are on the same Wi-Fi and that the PIN is still open.');
        if (computers.length > 1) throw new Error('More than one computer is showing a PIN. Close Pair Phone on the other computers.');
        const pin = await engine.startPin(computers[0], $('#pT', s).value);
        if (!s.isConnected) return;
        const lost = await engine.editsLostOnRepair(pin.server_id);
        if (lost && !await confirmLoss(lost)) return toast('Pairing was cancelled. Nothing was changed on this phone.');
        const verify = sheet(`<h2>Confirm this phone</h2><p class="muted small">Compare this number with the number on Windows. Approve the phone on Windows only if they match, then tap Connect here.</p><p class="pair-match">${pin.match.slice(0, 4)} ${pin.match.slice(4)}</p><p id="pWait" role="status" class="small muted"></p><div class="row-btns"><button class="btn" data-close>Cancel</button><button class="btn primary" id="pConfirm">Connect</button></div>`);
        const finish = $('#pConfirm', verify);
        finish.onclick = async () => {
          finish.disabled = true;
          try {
            const r = await pin.finish();
            if (r) return paired(r);
            $('#pWait', verify).textContent = 'Waiting for approval on Windows.';
          } catch (err) { $('#pWait', verify).textContent = err.message; }
          finally { finish.disabled = false; }
        };
      } catch (err) { msg.textContent = err.message; }
      finally { button.disabled = false; }
    };
  };
  $('#sPin').onclick = openPin;
  const say = (t, bad) => { const el = $('#uState'); if (el) { el.textContent = t; el.style.color = bad ? 'var(--danger)' : ''; } };
  $('#uFeed').onclick = () => {
    const form = sheet(`<h2>Update address</h2><p class="muted">Leave blank to use the official Diwan-e-Hisaab updates. Every update is still checked for the Diwan-e-Hisaab signature.</p><input class="input" id="uAddress" type="url" aria-label="Update address" value="${esc(updateFeed)}"><p id="uAddressError" role="status"></p><div class="row-btns"><button class="btn" data-close>Cancel</button><button class="btn primary" id="uSaveFeed">Save</button></div>`);
    $('#uSaveFeed', form).onclick = async () => {
      try {
        const address = $('#uAddress', form).value.trim();
        await store.setMeta('github_update_feed', address ? githubReleaseFeed(address) : '');
        await store.setMeta('update_available', null); autoUpdateCheck(true);
        closeSheet(); await render();
      } catch (e) { $('#uAddressError', form).textContent = e.message || String(e); }
    };
  };
  $('#uOnline').onclick = async () => {
    const button = $('#uOnline'); button.disabled = true;
    const get = async (name, maxBytes) => unb64((await KbUpdate.getHttpsAsset({url: feed + '/' + name, maxBytes})).data);
    try {
      say('Checking for updates…');
      const [manifest, signature] = await Promise.all([get(MANIFEST, 1000000), get(SIGNATURE, 10000)]);
      // The APK goes straight to a file natively; it never passes through memory as text.
      await offerUpdate(manifest, signature, rel => KbUpdate.downloadHttpsFile({url: feed + '/' + rel.apk, name: rel.apk, maxBytes: rel.size}), say, true);
    } catch (e) { say(e.message || String(e), true); }
    finally { button.disabled = false; }
  };
  if (settingsRoute.startDownload) { settingsRoute.startDownload = false; $('#uOnline').click(); }
  $('#uFile').onclick = () => { const p = $('#pickZip'); p.value = ''; p.onchange = async () => { const f = p.files[0]; if (!f) return; try { say('Reading the update file…'); const pick = (z, n) => { const k = Object.keys(z).find(zipName(n)); return k ? z[k] : null; };   // 1.0.17: only the needed files are read, never the whole ZIP
      const head = await readZipEntries(f, n => zipName(MANIFEST)(n) || zipName(SIGNATURE)(n)); const find = n => pick(head, n);
      await offerUpdate(find(MANIFEST), find(SIGNATURE), async rel => { say('Reading the app from the update file…'); return pick(await readZipEntries(f, zipName(rel.apk)), rel.apk); }, say); } catch (e) { say(e.message || String(e), true); } }; p.click(); };
  $('#uPc').onclick = async () => { try { say('Asking the computer…'); const m = await engine.call('apk_manifest'); if (!m.available) return say('The computer has no Android update files. Put the extracted update folder in its “AndroidUpdates” data folder.');
      await offerUpdate(unb64(m.manifest), unb64(m.sig), async rel => { const name = rel.apk, path = `update/${name}`, first = await engine.call('apk_chunk', { apk: name, index: 0 });
        // Each chunk is appended to the file as it arrives, so the whole APK is never held in memory.
        await Filesystem.mkdir({ path: 'update', directory: Directory.Cache, recursive: true }).catch(() => {});
        await Filesystem.writeFile({ path, directory: Directory.Cache, data: first.data });
        for (let i = 1; i < first.total; i++) { say(`Downloading update… ${Math.round(i / first.total * 100)}%`); await Filesystem.appendFile({ path, directory: Directory.Cache, data: (await engine.call('apk_chunk', { apk: name, index: i })).data }); }
        return { path: (await Filesystem.getUri({ path, directory: Directory.Cache })).uri }; }, say); } catch (e) { say(e.message || String(e), true); } };
}
async function offerUpdate(manifest, sig, getApk, say, online = false) {
  if (!manifest || !sig) throw new Error('This file is not a Diwan-e-Hisaab Android update package.');
  const m = await verifyManifest(manifest, sig, TRUSTED_UPDATE_KEYS), self = await KbUpdate.selfInfo();
  const rel = selectRelease(m, { packageName: self.packageName, versionCode: Number(self.versionCode), lastSequence: await store.meta('update_sequence', 0) });
  await store.setMeta('update_sequence', Math.max(m.sequence, await store.meta('update_sequence', 0)));
  if (online) await rememberUpdate(rel);
  if (!rel) return say(`Diwan-e-Hisaab ${info.version} is up to date.`);
  if (online && !await confirmSheet(
    `Download Diwan-e-Hisaab ${rel.version}?`,
    `${(rel.size / (1024 * 1024)).toFixed(1)} MiB. ${rel.notes || ''}`,
    'Download'
  )) return say(`Version ${rel.version} is available.`);
  say(online ? 'Downloading and verifying the update…' : `Version ${rel.version} found. Checking the file…`);
  const apk = await getApk(rel); if (!apk) throw new Error('The update file named in the signed list is missing from this package.');
  let uri;
  if (apk instanceof Uint8Array) {
    await checkApk(rel, apk);
    const path = `update/${rel.apk}`; await Filesystem.mkdir({ path: 'update', directory: Directory.Cache, recursive: true }).catch(() => {});
    const step = 384 * 1024; await Filesystem.writeFile({ path, directory: Directory.Cache, data: b64(apk.subarray(0, step)) }); for (let i = step; i < apk.length; i += step) await Filesystem.appendFile({ path, directory: Directory.Cache, data: b64(apk.subarray(i, i + step)) });
    uri = (await Filesystem.getUri({ path, directory: Directory.Cache })).uri;
  } else {
    // Streamed to a file: size and SHA-256 are recomputed natively from the saved file and must match the signed list.
    uri = apk.path; checkApkFile(rel, await KbUpdate.fileFacts({ path: uri }));
  }
  const facts = checkPackageFacts(rel, await KbUpdate.apkInfo({ path: uri }), self);
  say(`Version ${rel.version} is verified${facts.certChecked ? ' (signature, file and signing certificate)' : ' (signature and file; Android checks the signing certificate during install)'}.`);
  const s = sheet(`<h2>Install Diwan-e-Hisaab ${esc(rel.version)}?</h2><p class="muted" style="margin-bottom:8px">${esc(rel.notes || '')}</p><p class="small muted" style="margin-bottom:14px">Your entries, receipts and settings stay on this phone. Android will ask you to confirm the installation.</p><div class="row-btns"><button class="btn" data-close style="flex:1">Not now</button><button class="btn primary" id="uGo" style="flex:1">Install</button></div>`);
  $('#uGo', s).onclick = async () => { closeSheet(); if (!(await KbUpdate.canInstall()).allowed) { toast('Allow Diwan-e-Hisaab to install updates, then tap Install again.'); await KbUpdate.openInstallPermission(); return; } await KbUpdate.install({ path: uri }); };
}

// ---- automatic update check (1.0.14). Only the small signed list is fetched, at most once a day, and only when a
// Settings › Check automatically is on (the official address unless another is set). The list must pass the same signature, package and
// sequence checks as a manual check. Nothing is downloaded or installed here.
const rememberUpdate = rel => store.setMeta('update_available', rel ? { version: rel.version, version_code: rel.version_code, size: rel.size } : null);
// Android's Back button (a named function so the screen tests can press it too).
// ---- My Pages (1.0.24): pages made from words, worked out from this phone's copy of the books (core/pages.js).
// The computer's saved pages come with sync; stage pages show the computer's figures from the last sync.
const PAGE_EXAMPLES = ['har mahine ka kharcha', 'is mahine ka kharcha category wise', 'pichle mahine ki entries', 'Spending by register this year'];
let pageDraft = null;   // {spec, page, request}
async function pageBooks() {
  const ls = await store.ledgers(), rows = new Map();
  for (const l of ls) rows.set(l.id, (await store.view(l.id)).items);
  return { ledgers: ls.map(l => ({ id: l.id, name: l.name, type: l.type })), rowsFor: lid => rows.get(lid) || [] };
}
const pageNum = new Intl.NumberFormat('en-US', { maximumFractionDigits: 3 });
function pageValue(page, v, unit) {
  if (v === null || v === undefined) return '—';
  if (page.measure === 'qty') return pageNum.format(v) + (unit ? ' ' + unit : '');
  if (page.measure === 'count') return pageNum.format(v) + (v === 1 ? ' entry' : ' entries');
  if (page.measure === 'rate') return money(v) + (unit ? ' per ' + unit : '');
  return money(v);
}
function pageHtml(page, origin) {
  const tot = page.total || {};
  const big = page.groups.length > 1 ? page.groups.reduce((m, g) => (g.value || 0) > (m.value || 0) ? g : m) : null;
  const max = Math.max(1, ...page.groups.map(g => g.value || 0));
  const bars = page.spec.chart && page.groups.length ? `<div class="mp-chart" role="img" aria-label="Bar chart: ${esc(page.title)}">${page.groups.slice(0, 24).map(g => `<div class="mp-bar-row"><span class="mp-bar-label">${esc(g.label)}</span><span class="mp-bar-val num">${esc(pageValue(page, g.value, g.unit))}</span><span class="mp-bar-track"><span class="mp-bar" style="width:${Math.max(0.5, (g.value || 0) / max * 100).toFixed(1)}%"></span></span></div>`).join('')}</div>` : '';
  const groups = page.groups.length && !page.spec.chart ? `<div class="card">${page.groups.map(g => `<div class="item"><div class="m"><b>${esc(g.label)}</b><span>${g.count} ${page.stage_report ? 'lines' : g.count === 1 ? 'entry' : 'entries'}${g.stage ? ' · ' + esc(g.stage) : ''}</span></div><div class="e"><b class="num">${esc(pageValue(page, g.value, g.unit))}</b>${page.stage_report && page.measure === 'qty' ? `<span class="num">${money(g.amount || 0)}</span>` : ''}</div></div>`).join('')}</div>` : '';
  const entries = page.entries.length ? `<details class="mp-entries" ${page.spec.group === 'none' ? 'open' : ''}><summary>Entries (${page.entries.length + page.more_entries})</summary><div class="card">${page.entries.map(e => `<div class="item"><div class="m"><b>${esc(e.description)}</b><span>${esc(Pages.fdate(e.date))} · ${esc(e.register)}${e.category ? ' · ' + esc(e.category) : ''}${e.phone ? ' · on phone' : ''}</span></div><div class="e"><b class="num">${money(e.amount)}</b>${e.unit ? `<span class="num">${esc(pageNum.format(e.qty) + ' ' + e.unit)}</span>` : ''}</div></div>`).join('')}</div></details>` : '';
  return `<article class="mp-page">
    <h2>${esc(page.title)}</h2><p class="small muted">${esc([page.period, page.registers.length > 2 ? page.registers.length + ' registers' : page.registers.join(', '), origin].filter(Boolean).join(' · '))}</p>
    <section class="fb-kpis" aria-label="Summary"><div class="fb-kpi wide"><span>${page.measure === 'rate' ? 'Average rate' : 'Total'}</span><b class="num">${esc(pageValue(page, tot.value, tot.unit))}</b><small>${tot.count || 0} ${page.stage_report ? 'stage lines' : tot.count === 1 ? 'entry' : 'entries'}</small></div>
      ${page.measure === 'rate' && tot.qty ? `<div class="fb-kpi"><span>Bought</span><b class="num">${esc(pageNum.format(tot.qty))} ${esc(tot.unit || '')}</b><small class="num">for ${money(tot.amount || 0)}</small></div>` : ''}
      ${page.stage_report && page.measure === 'qty' ? `<div class="fb-kpi"><span>Cost of it</span><b class="num">${money(tot.amount || 0)}</b></div>` : ''}
      ${big ? `<div class="fb-kpi"><span>${page.measure === 'rate' ? 'Highest rate' : 'Biggest'}</span><b>${esc(big.label)}</b><small class="num">${esc(pageValue(page, big.value, big.unit))}</small></div>` : ''}</section>
    ${bars}${groups}${entries}
    ${page.notes.length ? `<ul class="mp-notes">${page.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul>` : ''}
  </article>`;
}
async function MyPages() {
  const myRoute = route;
  const [mine, pc] = await Promise.all([Pages.phonePages(store), Pages.pcPages(store)]);
  if (route !== myRoute) return;
  const item = (p, from) => `<button class="item" data-page="${esc(p.id)}" data-from="${from}"><div class="m"><b>${esc(p.spec.title)}</b><span>${from === 'pc' ? (p.spec.source === 'stages' ? 'Computer figures' : 'Made on the computer') : 'Made on this phone'}</span></div><span class="e" aria-hidden="true">›</span></button>`;
  $('#app').innerHTML = `<div class="bar"><button class="icon-btn" id="pgBack" aria-label="Back">${I.back}</button><h1>My Pages</h1></div>
    <div class="page mp-list">
      <form class="card mp-maker" id="pgForm"><label for="pgText"><b>What do you want to see?</b> <span class="small muted">Roman Urdu or English · works offline · never changes an entry</span></label>
        <textarea class="input" id="pgText" rows="2" maxlength="500" placeholder="e.g. har mahine ka kharcha">${esc(pageDraft?.request || '')}</textarea>
        <div class="mp-examples">${PAGE_EXAMPLES.map(x => `<button type="button" class="chip" data-example="${esc(x)}">${esc(x)}</button>`).join('')}</div>
        <button class="btn primary block" type="submit">Make page</button></form>
      ${pageDraft ? `<div class="row-btns"><button class="btn" id="pgDrop">Close</button><button class="btn primary" id="pgSave">Save on this phone</button></div>${pageHtml(pageDraft.page, 'made by the app rules')}` : ''}
      ${pc.pages.length ? `<div class="label">From the computer${pc.fetched_at ? ' · ' + esc(Pages.fdate(pc.fetched_at.slice(0, 10))) : ''}</div><div class="card">${pc.pages.map(p => item(p, 'pc')).join('')}</div>` : ''}
      ${mine.length ? `<div class="label">On this phone</div><div class="card">${mine.map(p => item(p, 'phone')).join('')}</div>` : ''}
      ${!pc.pages.length && !mine.length && !pageDraft ? `<p class="small muted">Pages saved in My Pages on the computer come here when the phone syncs.${pc.old_windows ? ' Update Diwan-e-Hisaab on the computer (2.8.15 or later) for that.' : ''}</p>` : ''}
    </div>`;
  $('#pgBack').onclick = () => { pageDraft = null; go('home'); };
  const make = async text => {
    text = String(text || '').trim(); if (!text) return;
    const books = await pageBooks();
    const known = Pages.knownFrom(books.ledgers, books.rowsFor, []);
    const doIt = () => { const spec = Pages.fromWords(text, today(), known); return { spec, page: Pages.compute(spec, books.ledgers, books.rowsFor, today(), null) }; };
    const w = W.languageOf(text);
    pageDraft = { ...(w ? W.speaking(w, doIt) : doIt()), request: text };
    if (route === myRoute) await MyPages();
    document.querySelector('.mp-page')?.scrollIntoView({ block: 'start' });
  };
  $('#pgForm').onsubmit = e => { e.preventDefault(); make($('#pgText').value).catch(err => toast(err.message || String(err), true)); };
  $('#pgText').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('#pgForm').requestSubmit(); } };
  $$('[data-example]').forEach(b => b.onclick = () => { $('#pgText').value = b.dataset.example; $('#pgForm').requestSubmit(); });
  $('#pgDrop')?.addEventListener('click', () => { pageDraft = null; MyPages(); });
  $('#pgSave')?.addEventListener('click', async () => {
    try { const saved = await Pages.savePhonePage(store, pageDraft.spec); pageDraft = null; toast('Saved on this phone'); go('page', { id: saved.id, from: 'phone' }); }
    catch (err) { toast(err.message || String(err), true); }
  });
  $$('[data-page]').forEach(b => b.onclick = () => go('page', { id: b.dataset.page, from: b.dataset.from }));
}
async function MyPage() {
  const myRoute = route;
  const list = route.from === 'pc' ? (await Pages.pcPages(store)).pages : await Pages.phonePages(store);
  const hit = list.find(p => p.id === myRoute.id);
  if (route !== myRoute) return;
  if (!hit) return go('pages');
  let page, origin;
  if (hit.spec.source === 'stages') {
    page = hit.snapshot || Pages.compute(hit.spec, [], () => [], today(), null);
    origin = hit.snapshot ? `computer figures from ${Pages.fdate(String(hit.snapshot.computed_at || '').slice(0, 10) || today())}` : '';
  } else {
    const books = await pageBooks();
    page = Pages.compute(hit.spec, books.ledgers, books.rowsFor, today(), null);
    origin = 'worked out on this phone, with entries not yet synced';
  }
  if (route !== myRoute) return;
  $('#app').innerHTML = `<div class="bar"><button class="icon-btn" id="pgBack" aria-label="Back">${I.back}</button><h1>${esc(hit.spec.title)}</h1></div>
    <div class="page">${pageHtml(page, origin)}
      <button class="btn block" id="pgShare">Send this page (PDF, WhatsApp)</button>
      ${myRoute.from === 'phone' ? '<button class="btn block danger" id="pgRemove">Remove this page</button>' : '<p class="small muted">Change or remove this page in My Pages on the computer.</p>'}</div>`;
  $('#pgBack').onclick = () => go('pages');
  $('#pgShare').onclick = () => {
    const tot = page.total || {};
    sendPdf(pageDoc(page, origin), `${page.title} (${page.period}): ${tot.value === null || tot.value === undefined ? '' : page.measure === 'amount' ? plainMoney(tot.value) : page.measure === 'rate' ? `average ${plainMoney(tot.value)}${tot.unit ? ' per ' + tot.unit : ''}` : `${tot.value}${tot.unit ? ' ' + tot.unit : ''}`}`);
  };
  $('#pgRemove')?.addEventListener('click', async () => {
    if (!await confirmSheet('Remove this page?', `“${hit.spec.title}” leaves this phone. Your entries are not touched.`, 'Remove page', true)) return;
    await Pages.removePhonePage(store, hit.id); toast('Page removed'); go('pages');
  });
}

// ---- Needs attention (1.0.25): every entry, proposed edit and receipt the computer did not take, with its reason and what to do.
async function Attention() {
  const myRoute = route, a = await store.attention();
  if (route !== myRoute) return;
  const where = x => [x.register || 'Register not on this phone', x.date ? Pages.fdate(x.date) : ''].filter(Boolean).join(' · ');
  const reason = x => `<p class="att-reason">${esc(x.error || (x.status === 'missing' ? 'The computer does not have this entry any more.' : 'Not accepted by the computer.'))}</p>`;
  const entry = x => `<div class="att-item"><div class="att-head"><b>${esc(x.description || 'Entry')}</b>${x.amount != null ? `<span class="num">${money(x.amount)}</span>` : ''}</div>
    <span class="small muted">Entry · ${esc(where(x))}</span>${reason(x)}
    <div class="row-btns">${x.register ? `<button class="btn sm" data-att-open="${esc(x.id)}" data-att-ledger="${esc(x.ledger_id)}">Open</button>` : ''}
      ${x.status === 'missing' ? `<button class="btn sm primary" data-att-resend="${esc(x.id)}">Send again</button>` : ''}
      ${['missing', 'conflict'].includes(x.status) ? `<button class="btn sm danger" data-att-discard="${esc(x.id)}">Remove from phone</button>` : ''}</div></div>`;
  const edit = x => `<div class="att-item"><div class="att-head"><b>${esc(x.description || 'Entry')}</b>${x.amount != null ? `<span class="num">${money(x.amount)}</span>` : ''}</div>
    <span class="small muted">Proposed edit · ${esc(where(x))}</span>${reason(x)}
    <div class="row-btns"><button class="btn sm danger" data-att-edit="${esc(x.id)}">Discard proposed edit</button></div></div>`;
  const file = x => `<div class="att-item"><div class="att-head"><b>${esc(x.name || 'Receipt')}</b></div>
    <span class="small muted">Receipt for ${esc(x.description || 'an entry')}${x.register ? ' · ' + esc(x.register) : ''}</span>${reason(x)}
    <div class="row-btns"><button class="btn sm primary" data-att-retry="${esc(x.id)}">Send again</button><button class="btn sm danger" data-att-remove="${esc(x.id)}">Remove from phone</button></div></div>`;
  const total = a.entries.length + a.edits.length + a.files.length;
    const nv = await store.missingVouchers();
  const vouchers = nv.items.length ? `<div class="label">No voucher number yet</div><div class="card" id="nvList">${nv.items.map(x => `<div class="item"><div class="m"><b>${esc(x.description || 'Entry')}</b><span>${esc(Pages.fdate(x.date))} · ${esc(x.register)} · ${money(x.amount)}</span></div><div class="e"><b>${x.voucher ? esc(x.voucher) : '<span class="small muted">none free</span>'}</b></div></div>`).join('')}
      <div style="padding:10px 12px">${nv.short.length ? `<p class="small muted">Not enough numbers reserved for ${nv.short.map(n => '“' + esc(n) + '”').join(', ')}. Sync with the computer to get more.</p>` : ''}
      ${nv.items.some(x => x.voucher) ? '<button class="btn primary block" id="nvOk">Give these numbers</button>' : ''}<p class="small muted">One number for each date, from the numbers the computer keeps for this phone. Entries made on the computer are numbered there (register menu › Entries without a voucher number).</p></div></div>` : '';
  $('#app').innerHTML = `<div class="bar"><button class="icon-btn" id="atBack" aria-label="Back">${I.back}</button><h1>Needs attention</h1></div>
    <div class="page att-page">
      ${total ? `<p class="small muted">The computer did not take these. Each one says why. Nothing here changes the computer's books until it is sent again.</p>` : '<p class="muted">Nothing needs attention. Everything on this phone has reached the computer or is waiting to sync.</p>'}
      ${a.files.length ? `<div class="label">Receipts</div><div class="card">${a.files.map(file).join('')}</div>` : ''}
      ${a.entries.length ? `<div class="label">Entries</div><div class="card">${a.entries.map(entry).join('')}</div>` : ''}
      ${a.edits.length ? `<div class="label">Proposed edits</div><div class="card">${a.edits.map(edit).join('')}</div>` : ''}
      ${vouchers}
    </div>`;
  $('#atBack').onclick = () => go('home');
  const act = fn => async ev => { const b = ev.currentTarget; b.disabled = true; try { await fn(b); } catch (e) { toast(e.message || String(e), true); } if (route === myRoute) await Attention(); };
  $('#nvOk')?.addEventListener('click', act(async () => {
    const n = await store.assignMissingVouchers(nv.items.map(x => [x.id, x.voucher]));
    toast(`${n} ${n === 1 ? 'entry' : 'entries'} numbered`); syncNow(false);
  }));
  $$('[data-att-retry]').forEach(b => b.onclick = act(async b => { await store.retryFile(b.dataset.attRetry); toast('It will be sent on the next sync'); syncNow(false); }));
  $$('[data-att-remove]').forEach(b => b.onclick = act(async b => {
    if (!await confirmSheet('Remove this receipt from the phone?', 'It will not be sent to the computer. The entry stays.', 'Remove', true)) return;
    const p = await store.removeFile(b.dataset.attRemove); if (p) await files.remove(p).catch(() => {}); toast('Receipt removed from this phone');
  }));
  $$('[data-att-resend]').forEach(b => b.onclick = act(async b => { await store.resend(b.dataset.attResend); toast('It will be sent on the next sync'); syncNow(false); }));
  $$('[data-att-discard]').forEach(b => b.onclick = act(async b => {
    if (!await confirmSheet('Remove from this phone?', 'The entry will not be sent to the computer.', 'Remove', true)) return;
    for (const p of await store.discard(b.dataset.attDiscard)) await files.remove(p).catch(() => {});
  }));
  $$('[data-att-edit]').forEach(b => b.onclick = act(async b => { await store.discardCommittedEdit(b.dataset.attEdit); toast('Proposed edit discarded'); }));
  $$('[data-att-open]').forEach(b => b.onclick = async () => {
    const lid = b.dataset.attLedger, item = (await store.view(lid)).items.find(x => x.id === b.dataset.attOpen);
    if (item) await detail(item.id, item); else toast('This entry is not in the register on this phone.', true);
  });
}

function androidBack() { if ($('#layer').firstChild) return closeSheet(); if (route.name === 'entry') return $('#eBack')?.click(); if (route.name === 'assistant') return go('ledger', { id: route.id }); if (route.name === 'page') return go('pages'); if (route.name !== 'home') return go('home'); App.minimizeApp(); }
async function knownUpdate() {
  const u = await store.meta('update_available', null);
  return u && Number(u.version_code) > Number(info.build || 0) ? u : null;   // already installed -> nothing to show
}
let updateTry = 0, updateBusy = false;
// 2.9.3 (owner decision): checked 15 s after the app opens, then every minute while it is on screen. Each
// minute reads only the small signature file (about 100 bytes); the signed list is read again when that
// changed, when the app opens, and at least every 6 hours. Installing still needs Android's own Install tap.
async function autoUpdateCheck(now = false) {
  if (updateBusy) return;
  updateBusy = true;
  try {
    const feed = feedOf(await store.meta('github_update_feed', ''));
    if ((await store.meta('update_auto_off', false)) === true) return;
    const raw = async (name, maxBytes) => (await KbUpdate.getHttpsAsset({ url: feed + '/' + name, maxBytes })).data;
    if (!now) {
      if (Date.now() - updateTry < 55e3) return;
      updateTry = Date.now();
      const fresh = Date.now() - (Date.parse(await store.meta('update_last_check', '')) || 0) < 6 * 3600e3;
      if (fresh && (await raw(SIGNATURE, 10000)) === (await store.meta('update_last_sig', ''))) return;
    }
    updateTry = Date.now();
    const [manifestB64, signatureB64] = await Promise.all([raw(MANIFEST, 1000000), raw(SIGNATURE, 10000)]);
    const m = await verifyManifest(unb64(manifestB64), unb64(signatureB64), TRUSTED_UPDATE_KEYS), self = await KbUpdate.selfInfo();
    const rel = selectRelease(m, { packageName: self.packageName, versionCode: Number(self.versionCode), lastSequence: await store.meta('update_sequence', 0) });
    await store.setMeta('update_sequence', Math.max(m.sequence, await store.meta('update_sequence', 0)));
    await rememberUpdate(rel); await store.setMeta('update_last_check', new Date().toISOString()); await store.setMeta('update_last_sig', signatureB64);
    if (route.name === 'home' && !$('#layer').firstChild) render();
  } catch (e) { /* offline, GitHub unreachable or a list that fails the checks: nothing is shown, try again later */ }
  finally { updateBusy = false; }
}

// ---- start
(async () => {
  try {
    store = new Store(await openDb()); await store.init(); info = await appInfo(); await applyAppearance();
    // 2.9.2: English or Roman Urdu for every screen and the PDFs this phone sends (Settings > Appearance)
    startLanguage(await store.meta('ui_language') || 'en', UR); if (language() === 'ur') setPdfTranslator(trUi);
    engine = new SyncEngine({ discover: discoverLan, store, http, files, appVersion: info.version, deviceName: 'Android phone', onChange: refreshBar });
    // USB acceptance harness only. Enabled by the debug test package after an explicit
    // session flag; normal launches (including release builds) never create this object.
    if (localStorage.getItem('kbtest') === '1') window.__kbTest = { store, engine, files, appVersion: info.version, deviceName: 'Android phone', syncNow, go, render, lang: { missing: langMissing, language, start: l => { startLanguage(l, UR); if (l === 'ur') setPdfTranslator(trUi); render(); } }, barHtml, back: androidBack, readReceiptText, receiptSuggestions, rowsFromWords, saathi: Saathi, cleanLine, pages: Pages };
    window.addEventListener('error', e => toast(e.message || 'Something went wrong', true));
    App.addListener('resume', () => { autoSync(); autoUpdateCheck(); }); App.addListener('backButton', androidBack);
    setInterval(() => { if (!document.hidden) autoSync(); }, 60000);
    await render(); autoSync(); setTimeout(() => autoUpdateCheck(true), 15000);
    setInterval(() => { if (document.visibilityState === 'visible') autoUpdateCheck(); }, 60e3);
  } catch (e) { $('#app').innerHTML = `<div class="page"><div class="notice bad">Diwan-e-Hisaab could not open its data on this phone: ${esc(e.message || e)}</div></div>`; }
})();
