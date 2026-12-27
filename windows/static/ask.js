/* Ask KharchaBook (Ctrl+K, sidebar, Overview). A plain question is answered from the saved entries:
   no AI model, read-only, ONE answer at a time (a new question replaces the previous answer). */
(function () {
'use strict';
const K = window.KB;
const {esc} = K;
const money = n => K.money(n);
const day = iso => K.fdate(iso);
const EXAMPLES = ['steel', 'cement november', 'steel 1 nov se 20 nov', 'head wise', 'is mahine total', 'pichle mahine labour'];
const qn = n => (Number.isInteger(n) ? n.toLocaleString('en-PK') : String(+Number(n).toFixed(3)));
let sheetEl = null;
const sleep = ms => new Promise(r => setTimeout(r, ms));

/* AI guide (Phase C). How-to and accounting questions get ONE answer box: the built-in guide while typing, or the
   AI's fuller answer after Enter when a model is set up. Data questions never reach it. */
function paintAi(out, a) {
  const live = a.state === 'starting' || a.state === 'writing';
  const routine = a.route === 'chat' || a.route === 'explain';   // a routine question on the owner's AI server (2026-12-04)
  const useModel = !!a.model && (routine || !(a.state === 'error' && !a.text));
  const body = useModel ? (a.text || '') : a.guide;
  const server = a.source === 'server';
  const head = a.route === 'explain' ? 'AI explains these figures · your AI server' : a.route === 'chat' ? 'AI answer · your AI server'
    : useModel ? (server ? 'AI guide · your AI server' : 'AI guide · on this PC') : 'Accounting guide';
  const note = a.state === 'starting' ? `<p class="faint ask-ai-note">${server ? 'Asking your AI server…' : 'Starting the AI on this PC…'} the first answer can take a few seconds.</p>`
    : a.state === 'error' ? `<p class="faint ask-ai-note">The AI could not answer (${esc(a.error || 'engine problem')})${/[.?!]$/.test(a.error || '') ? '' : '.'}${routine ? '' : ' The built-in guide is shown instead.'}</p>`
    : a.state === 'stopped' ? '<p class="faint ask-ai-note">Stopped.</p>'
    : !a.model && a.ai_available ? `<p class="faint ask-ai-note">Press Enter for a fuller answer from ${a.ai_source === 'server' ? 'your AI server' : 'the AI on this PC'}.</p>` : '';
  out.innerHTML = `<div class="ask-ai" data-ai-answer="${esc(a.id)}"><div class="ask-ai-head"><b>${head}</b>${live ? '<button type="button" class="btn sm" data-ai-stop>Stop</button>' : ''}</div>
    <div class="ask-ai-text">${esc(body).replace(/\n/g, '<br>')}${live ? '<span class="ask-caret" aria-hidden="true"></span>' : ''}</div>
    ${a.removed ? '<p class="faint ask-ai-note">Some amounts were left out because they did not come from your entries. For exact totals, ask about the item (e.g. “steel november”).</p>' : ''}
    ${a.route === 'chat' ? '<p class="faint ask-ai-note">General advice. Confirm rates and site decisions locally; ask an engineer about the structure.</p>' : ''}
    ${note}<p class="faint ask-ai-note">Guidance only — nothing in your books was changed.</p>${rateHtml(a)}</div>`;
  const stop = out.querySelector('[data-ai-stop]');
  if (stop) stop.onclick = () => K.api('ai/stop', {method: 'POST', body: JSON.stringify({id: a.id})}).catch(() => {});
  bindRate(out, a);
}

/* The owner's verdict on an AI answer (2026-12-04): saved only on this PC, to teach the AI later. */
function rateHtml(a) {
  if (a.state !== 'done' || !a.model || !a.text) return '';
  if (a.rated) return `<p class="faint ask-ai-note ask-ai-rated">${a.rated === 'good' ? 'Marked as right' : 'Marked as wrong'}. Saved on this PC to teach the AI.</p>`;
  return `<div class="ask-ai-rate"><span class="faint">Was this answer right?</span>
    <button type="button" class="btn sm" data-ai-rate="good">Right</button><button type="button" class="btn sm" data-ai-rate="wrong">Wrong</button></div>
    <form class="ask-ai-fix" hidden><label class="faint" for="aiFix-${esc(a.id)}">The right answer (optional). The AI will use it for similar questions.</label>
    <textarea class="input" id="aiFix-${esc(a.id)}" rows="3" maxlength="1000"></textarea>
    <div class="ask-ai-rate"><button type="submit" class="btn sm primary">Save</button><button type="button" class="btn sm" data-ai-fix-cancel>Cancel</button></div></form>`;
}

function bindRate(out, a) {
  const box = out.querySelector('.ask-ai'), form = out.querySelector('.ask-ai-fix');
  if (!box || !form) return;
  const save = async (good, better) => {
    try { await K.api('ai/rate', {method: 'POST', body: JSON.stringify({id: a.id, good, better})}); a.rated = good ? 'good' : 'wrong'; paintAi(out, a); }
    catch (e) { K.toast({text: e.message || 'Could not save.', err: true}); }
  };
  box.querySelector('[data-ai-rate="good"]').onclick = () => save(true, '');
  box.querySelector('[data-ai-rate="wrong"]').onclick = () => { form.hidden = false; form.querySelector('textarea').focus(); };
  form.querySelector('[data-ai-fix-cancel]').onclick = () => { form.hidden = true; };
  form.onsubmit = e => { e.preventDefault(); save(false, form.querySelector('textarea').value.trim()); };
}

async function aiAnswer(q, out, my, opts) {
  let a;
  try { a = await K.api('ai/ask', {method: 'POST', body: JSON.stringify({q, force: !!opts.force, model: !!opts.model, mode: opts.mode})}); } catch (e) { return false; }
  if (a.route === 'data') { askNow.server = a; return false; }   // Ask answers; a.chat / a.explain say whether the AI server can add to it
  if (my !== askNow.seq) return true;
  paintAi(out, a);
  while (a.state === 'starting' || a.state === 'writing') {
    await sleep(250);
    if (my !== askNow.seq || !out.isConnected) { K.api('ai/stop', {method: 'POST', body: JSON.stringify({id: a.id})}).catch(() => {}); return true; }   // newer question, or the sheet was closed
    try { a = await K.api('ai/answer?id=' + encodeURIComponent(a.id)); } catch (e) { return true; }
    if (a.state === 'replaced' || my !== askNow.seq) return true;
    paintAi(out, a);
  }
  return true;
}

function chips(u) {
  const c = [];
  if (u.item_words.length) c.push(['Item', u.item_words.join(' ')]);
  c.push(['Period', u.period ? u.period.label : 'All dates']);
  c.push(['Register', u.ledger ? u.ledger.name : 'All registers']);
  return `<div class="ask-chips">${c.map(([k, v]) => `<span class="chip"><span class="faint">${esc(k)}:</span> ${esc(v)}</span>`).join('')}</div>`;
}

function headsTable(a) {
  if (!a.by_head || !a.by_head.length) return '';
  return `<div class="ask-sec"><h3>By head <span class="faint">(head = category)</span></h3><table class="tbl ask-tbl"><thead><tr><th>Head</th><th>Main items</th><th class="r">Entries</th><th class="r">Amount</th><th class="r">Share</th></tr></thead><tbody>
    ${a.by_head.map(h => `<tr><td><b>${esc(h.head)}</b></td><td class="muted">${esc(h.items.map(i => i.item).join(', '))}</td><td class="r">${h.count}</td><td class="r money">${money(h.amount)}</td>
      <td class="r"><span class="ask-bar" style="--w:${Math.max(2, Math.min(100, h.share))}%"></span>${h.share}%</td></tr>`).join('')}</tbody></table></div>`;
}

function entriesTable(a) {
  if (!a.entries || !a.entries.length) return '';
  return `<div class="ask-sec"><h3>Entries <span class="faint">— click one to open it in its register</span></h3><div class="tbl-wrap"><table class="tbl ask-tbl"><thead><tr><th>Date</th><th>Register</th><th>Description</th><th class="r">Qty</th><th class="r">Amount</th></tr></thead><tbody>
    ${a.entries.map(x => `<tr class="ask-row" data-ledger="${esc(x.ledger_id)}" data-hl="${esc(x.id)}" role="link" tabindex="0"><td>${esc(day(x.date))}</td><td>${esc(x.ledger)}</td><td>${esc(x.description)}</td>
      <td class="r">${x.qty ? esc(qn(x.qty) + ' ' + x.unit) : ''}</td><td class="r money">${money(x.amount)}</td></tr>`).join('')}</tbody></table></div>
    ${a.truncated ? `<p class="faint">Showing the latest 300 of ${a.truncated + 300}. Use Print for the full list.</p>` : ''}</div>`;
}

function render(a) {
  const u = a.understood || {item_words: [], period: null, ledger: null, question: ''};
  if (a.kind === 'empty') return `<div class="ask-help"><p>Type what you want to know, in your own words.</p>${examples()}</div>`;
  const explain = (a.explain || []).map(t => `<p class="ask-explain">${esc(t)}</p>`).join('');
  if (a.kind === 'nothing') return `${chips(u)}<div class="ask-help"><p>No entries match <b>“${esc(u.question)}”</b>${u.period ? ' in ' + esc(u.period.label) : ''}. Try a shorter word, another spelling, or one of these:</p>${examples()}</div>`;
  if (a.kind === 'people') return `${chips(u)}${explain}${(K.renderPeople && K.renderPeople(a)) || '<div class="ask-help"><p>No “Paid to” names yet.</p></div>'}`;
  if (a.kind === 'owed') {
    return `${chips(u)}${explain}${a.owed.length ? `<div class="ask-total"><div class="faint">Still to pay</div><div class="ask-big money">${money(a.amount)}</div><div class="muted">${a.count} unpaid bill${a.count === 1 ? '' : 's'}</div></div>
      <table class="tbl ask-tbl"><thead><tr><th>Supplier</th><th>Registers</th><th class="r">Bills</th><th class="r">To pay</th></tr></thead><tbody>${a.owed.map(o => `<tr><td><b>${esc(o.party)}</b></td><td>${esc(o.registers.join(', '))}</td><td class="r">${o.bills}</td><td class="r money">${money(o.outstanding)}</td></tr>`).join('')}</tbody></table>` : ''}`;
  }
  const cap = s => s.replace(/\b\w/g, c => c.toUpperCase());
  const head = a.kind === 'item' ? esc(cap(u.item_words.join(' '))) : a.kind === 'heads' ? 'Spending by head' : 'Total spending';
  const range = a.first ? `${esc(day(a.first))}${a.last !== a.first ? ' – ' + esc(day(a.last)) : ''}` : '';
  let html = `${chips(u)}${explain}<div class="ask-total"><div class="faint">${head}</div><div class="ask-big money">${money(a.amount)}</div>
    <div class="muted">${a.count} entr${a.count === 1 ? 'y' : 'ies'}${range ? ' · ' + range : ''}${a.plot_price ? ` · with plot price ${money(a.plot_price + a.amount)}` : ''}</div></div>`;
  if (a.kind === 'item' && a.quantities && a.quantities.length)
    html += `<div class="ask-sec"><h3>Quantity</h3><div class="ask-qty">${a.quantities.map(q => `<span><b>${esc(qn(q.qty))}</b> ${esc(q.unit)}</span>`).join('')}</div>
      <p class="faint">Counted from the quantity field or from the description (e.g. “3 dumper”). Entries without a quantity are not counted.</p></div>`;
  if (a.kind === 'item' && a.rates && a.rates.length)
    html += `<div class="ask-sec"><h3>Rates paid</h3><table class="tbl ask-tbl"><tbody>${a.rates.map(r => `<tr><td>${esc(day(r.date))}</td><td class="r money"><b>${money(r.price)}</b>${r.unit ? ' / ' + esc(r.unit) : ''}</td><td class="muted">${esc(r.description)}</td></tr>`).join('')}</tbody></table></div>`;
  if (a.by_ledger && a.by_ledger.length > 1)
    html += `<div class="ask-sec"><h3>By register</h3><div class="ask-qty">${a.by_ledger.map(l => `<span>${esc(l.name)}: <b class="money">${money(l.amount)}</b> <span class="faint">(${l.count})</span></span>`).join('')}</div></div>`;
  if (a.kind !== 'item') html += headsTable(a);
  if (a.kind !== 'heads') html += entriesTable(a);
  return html;
}

function examples() {
  return `<div class="ask-examples">${EXAMPLES.map(x => `<button type="button" class="chip ask-ex" data-ask="${esc(x)}">${esc(x)}</button>`).join('')}</div>`;
}

async function askNow(input, out, actions, viaEnter) {
  const q = input.value.trim();
  const my = (askNow.seq = (askNow.seq || 0) + 1);
  askNow.server = null;
  const busy = out.parentElement && out.parentElement.querySelector('.ask-loading');
  if (!q) { out.innerHTML = render({kind: 'empty'}); actions.hidden = true; if (busy) busy.hidden = true; return; }
  if (busy) busy.hidden = false;
  out.setAttribute('aria-busy', 'true');
  if (!K.info.remote && await aiAnswer(q, out, my, {model: !!viaEnter})) {   // a how-to / accounting question: the guide answers
    if (my === askNow.seq) { actions.hidden = true; out.removeAttribute('aria-busy'); if (busy) busy.hidden = true; }
    return;
  }
  if (my !== askNow.seq) return;
  let a;
  try { a = await K.api('ask?q=' + encodeURIComponent(q)); }
  catch (e) { if (my === askNow.seq) { out.innerHTML = `<p class="ask-explain">${esc(e.message || 'Could not answer right now.')}</p>`; out.removeAttribute('aria-busy'); if (busy) busy.hidden = true; } return; }
  if (my !== askNow.seq) return;                      // a newer question replaced this one: show only the latest answer
  out.innerHTML = render(a);
  const srv = (!K.info.remote && askNow.server) || {};
  const extra = srv.chat && (a.kind === 'nothing' ? 'chat' : srv.explain && ['item', 'heads', 'total', 'people', 'owed'].includes(a.kind) ? 'explain' : '');
  if (extra) {
    // The owner's AI server adds to Ask's answer: a general answer when no entries match, or an explanation of the
    // exact figures shown above. Only after Enter, so typing never starts it.
    const slot = document.createElement('div'); slot.className = 'ask-ai-slot';
    if (extra === 'chat') { out.innerHTML = ''; out.appendChild(slot); }
    else { const total = out.querySelector('.ask-total'); total ? total.after(slot) : out.prepend(slot); }
    if (viaEnter) aiAnswer(q, slot, my, {mode: extra, model: true});
    else slot.innerHTML = `<p class="faint ask-ai-note">Press Enter to ${extra === 'chat' ? 'ask your AI server' : 'have your AI server explain these figures'}.</p>`;
  } else if (a.kind === 'nothing' && !K.info.remote) out.insertAdjacentHTML('beforeend', '<p class="ask-ai-offer"><button type="button" class="btn sm" data-ask-ai>Ask the guide instead</button></p>');
  out.removeAttribute('aria-busy');
  if (busy) busy.hidden = true;
  actions.hidden = !['item', 'heads', 'total'].includes(a.kind) || !a.count;
  const single = a.understood.ledger ? a.understood.ledger.id : (a.by_ledger && a.by_ledger.length === 1 ? a.by_ledger[0].id : null);
  const showReg = actions.querySelector('[data-ask-register]');
  showReg.hidden = !single;
  showReg.onclick = () => {
    const p = a.understood.period;
    K.S.filters = {ledger: single, q: a.understood.search || '', from: p ? p.from : '', to: p ? p.to : ''};
    K.go('ledger', single);
  };
  actions.querySelector('[data-ask-print]').onclick = () => window.open('/ask/print?q=' + encodeURIComponent(q), '_blank');
}

function quickJumpItems(q) {
  const s = (q || '').trim().toLowerCase();
  if (!s) return [];
  const out = [];
  const add = (label, kind, run) => { if (out.length < 5) out.push({label, kind, run}); };
  for (const l of (K.S && K.S.ledgers) || []) {
    if (String(l.name || '').toLowerCase().includes(s)) add(l.name, 'Register', () => K.go('ledger', l.id));
  }
  const acts = [
    {k: 'new expense add entry kharcha', label: 'New Expense', kind: 'Action', run: () => K.openExpense()},
    {k: 'overview home dashboard', label: 'Overview', kind: 'Go', run: () => K.go('dashboard')},
    {k: 'updates software update check', label: 'Software Updates', kind: 'Settings', run: () => K.go('settings', null, false, 'updates')},
    {k: 'backup recovery restore', label: 'Backup & Recovery', kind: 'Settings', run: () => K.go('settings', null, false, 'backup')},
    {k: 'compact comfortable density rows', label: 'Toggle Table Density', kind: 'View', run: () => K.toggleDensity && K.toggleDensity()},
    {k: 'roman urdu english language zaban', label: (K.prefs?.language || 'en') === 'ur' ? 'Switch to English' : 'Switch to Roman Urdu', kind: 'Language', run: () => K.setLanguage((K.prefs?.language || 'en') === 'ur' ? 'en' : 'ur')},
  ];
  for (const a of acts) {
    if (a.k.includes(s) || a.label.toLowerCase().includes(s)) {
      if (a.kind === 'Language' && K.info.remote) continue;
      if (a.kind === 'Settings' && K.info.remote) continue;
      add(a.label, a.kind, a.run);
    }
  }
  for (const t of (K.TOOLS || [])) {
    if (t.local && K.info.remote) continue;
    if (String(t.title || '').toLowerCase().includes(s)) add(t.title, 'Tool', () => K.runTool(t.id));
  }
  return out;
}

function paintQuickJump(host, q) {
  const box = host.querySelector('.ask-jump');
  if (!box) return;
  const items = quickJumpItems(q);
  if (!items.length) { box.hidden = true; box.innerHTML = ''; box._items = []; return; }
  box._items = items;
  box.hidden = false;
  box.innerHTML = `<span class="ask-jump-label">Jump</span>` + items.map((it, i) =>
    `<button type="button" class="chip ask-jump-btn" data-jump-idx="${i}"><b>${esc(it.label)}</b> <span class="faint">${esc(it.kind)}</span></button>`).join('');
}

function bindAsk(host, input) {
  const out = host.querySelector('.ask-answer'), actions = host.querySelector('.ask-actions');
  const jump = host.querySelector('.ask-jump');
  if (jump) jump.addEventListener('click', e => {
    const b = e.target.closest('[data-jump-idx]'); if (!b) return;
    const it = (jump._items || [])[Number(b.dataset.jumpIdx)]; if (!it) return;
    if (sheetEl && sheetEl.isConnected) { K.closeSheet(); sheetEl = null; }
    it.run();
  });
  let t = 0;
  input.addEventListener('input', () => { paintQuickJump(host, input.value); clearTimeout(t); t = setTimeout(() => askNow(input, out, actions), 320); });
  input.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); clearTimeout(t); askNow(input, out, actions, true); } });
  out.addEventListener('click', e => { if (e.target.closest('[data-ask-ai]')) { const my = (askNow.seq = (askNow.seq || 0) + 1); actions.hidden = true; aiAnswer(input.value.trim(), out, my, {force: true, model: true}); } });
  host.addEventListener('click', e => { const ex = e.target.closest('[data-ask]'); if (ex) { input.value = ex.dataset.ask; paintQuickJump(host, input.value); askNow(input, out, actions); input.focus(); } });
  paintQuickJump(host, input.value);
  askNow(input, out, actions);
}

const panel = (id) => `<div class="ask-box"><span class="ask-icon">${K.I.search}</span><input class="input ask-input" id="${id}" type="search" autocomplete="off" placeholder="Ask or jump: steel, cement november, updates, backup…" aria-label="Ask Diwan-e-Hisaab"></div>
  <div class="ask-jump" hidden></div>
  <div class="ask-actions" hidden><button type="button" class="btn sm" data-ask-register hidden>Show in register</button><button type="button" class="btn sm" data-ask-print>Print / Save PDF</button></div>
  <div class="ask-answer" aria-live="polite"></div>
  <div class="ask-loading faint" role="status" hidden>Answering…</div>`;

K.openAsk = function (q) {
  if (sheetEl && sheetEl.isConnected) { const i = sheetEl.querySelector('#askQ'); if (q != null) { i.value = q; i.dispatchEvent(new Event('input')); } i.focus(); return; }
  sheetEl = K.openSheet(`<div class="sheet ask-sheet" role="dialog" aria-modal="true" aria-labelledby="askT">
    <div class="sheet-head"><div><h2 id="askT">Ask Diwan-e-Hisaab</h2><div class="muted" style="font-size:13px;margin-top:3px">Answers come from your saved entries. Nothing is changed.</div></div>
      <button type="button" class="icon-btn" data-close aria-label="Close">${K.I.x}</button></div>
    <div class="sheet-body">${panel('askQ')}</div></div>`);
  const input = sheetEl.querySelector('#askQ');
  if (q) input.value = q;
  bindAsk(sheetEl, input);
  setTimeout(() => input.focus(), 30);
};

/* Overview: the same box inline at the top. */
K.mountAskHome = function () {
  const host = document.getElementById('askHome');
  if (!host || K.info.safe_mode) return;
  host.innerHTML = `<section class="card qp-ask-home" aria-label="Ask Diwan-e-Hisaab"><div class="ask-home-head"><b>Ask Diwan-e-Hisaab</b><span class="faint">Ctrl+K from any screen</span></div>${panel('askHomeQ')}</section>`;
  bindAsk(host, host.querySelector('#askHomeQ'));
};

document.addEventListener('keydown', e => {
  if (document.body.classList.contains('kb-locked')) return;
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'k') { e.preventDefault(); K.openAsk(); }
}, true);
document.addEventListener('click', e => { if (e.target.closest('#askOpen')) K.openAsk(); });
})();
