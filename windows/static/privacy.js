/* KharchaBook — PIN lock and demo mode (server side: privacy.py, demo.py).
   Lock: the whole window is covered and the server refuses every data request (423) until the PIN is entered.
   Demo: the real window locks and a second copy opens on a sample book; the real book is never opened there.
   Forgot PIN: Windows Hello, or the recovery code shown once when the PIN is made.
   Hide amounts: the app stays usable but every amount on screen shows as dots until the PIN is entered;
   with "Hide amounts when Diwan-e-Hisaab opens" each start begins hidden. */
'use strict';
(function(){
const K = window.KB;
const {$, $$, esc, I, api, toast, openSheet, closeSheet, render} = K;
I.lock = '<svg viewBox="0 0 20 20"><rect x="4.5" y="9" width="11" height="8" rx="2"/><path d="M7 9V6.6a3 3 0 0 1 6 0V9"/></svg>';
I.eyeOff = '<svg viewBox="0 0 20 20"><path d="M3 3l14 14M8.6 5.2A8.6 8.6 0 0 1 10 5c4.2 0 7 4 7.6 5-.3.6-1.2 1.9-2.6 3.1M12.1 14.6A7.6 7.6 0 0 1 10 15c-4.2 0-7-4-7.6-5 .4-.7 1.5-2.3 3.2-3.5"/><path d="M8.3 8.4a2.3 2.3 0 0 0 3.3 3.2"/></svg>';
I.eyeOpen = '<svg viewBox="0 0 20 20"><path d="M2.4 10c.6-1 3.4-5 7.6-5s7 4 7.6 5c-.6 1-3.4 5-7.6 5s-7-4-7.6-5Z"/><circle cx="10" cy="10" r="2.4"/></svg>';
I.demo = '<svg viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="10" rx="2"/><path d="M8 17h4M10 14v3M8.5 7.2v3.6L11.6 9 8.5 7.2Z"/></svg>';

const P = K.privacy = {state: null};
const desktop = () => !K.info.remote && !window.KB_MOCK;

/* ---------- start-up: decide before anything else is drawn ---------- */
K.privacyGate = async () => {
  if (!desktop()) return false;
  try { P.state = await api('privacy/status'); } catch(e){ if (e.status === 423) { showLock(); return true; } return false; }
  if (P.state.demo_mode){ document.documentElement.classList.add('kb-demo'); demoBanner(); return false; }
  if (P.state.locked){ showLock(); return true; }
  if (P.state.amounts_hidden) startMasking();
  return false;
};

/* ---------- hide amounts: every figure on screen becomes dots ---------- */
const DOTS = '•••••';
const RS = /(Rs\.?|PKR)(\s*)[−-]?\d[\d,]*(\.\d+)?/g;          // Rs 12,500  Rs. 500  PKR 1,000
const GROUPED = /(^|[^\w.,])[−-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w,])/g;   // 12,500 or 1,20,000 without "Rs"
const MONEY_CELLS = '.money,.amt,.bal,.ac-budget-left';    // cells that hold only an amount, even without "Rs"
const DIGITS = /[−-]?\d[\d,]*(\.\d+)?/g;                       // inside an element marked .money
function maskText(s, inMoney){
  if (!s || !/\d/.test(s)) return s;
  if (inMoney) return s.replace(DIGITS, DOTS);
  return s.replace(RS, (m, rs, sp) => rs + (sp || ' ') + DOTS).replace(GROUPED, (m, pre) => pre + DOTS);
}
const skip = el => !el || el.closest('script,style,textarea,#kbLock,.kb-sheet-pin,.sheet [data-kb-keep]');
function maskNode(n){
  if (n.nodeType === 3){
    const el = n.parentElement; if (skip(el)) return;
    const inMoney = !!el.closest(MONEY_CELLS) || !!(n.previousSibling && n.previousSibling.classList && n.previousSibling.classList.contains('cur'));
    const t = maskText(n.nodeValue, inMoney); if (t !== n.nodeValue) n.nodeValue = t;
    return;
  }
  if (n.nodeType !== 1 || skip(n)) return;
  for (const a of ['title', 'aria-label', 'data-tip']){ const v = n.getAttribute(a); if (v && /\d/.test(v)){ const t = maskText(v, false); if (t !== v) n.setAttribute(a, t); } }
  const w = document.createTreeWalker(n, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let c = w.nextNode(); c; c = w.nextNode()){
    if (c.nodeType === 3) maskNode(c);
    else for (const a of ['title', 'aria-label', 'data-tip']){ const v = c.getAttribute(a); if (v && /\d/.test(v)){ const t = maskText(v, false); if (t !== v) c.setAttribute(a, t); } }
  }
}
let observer = null;
function startMasking(){
  document.documentElement.classList.add('kb-hide-amounts');
  if (observer) return;
  maskNode(document.body);
  observer = new MutationObserver(list => {
    for (const m of list){
      if (m.type === 'characterData') maskNode(m.target);
      else if (m.type === 'attributes') maskNode(m.target);
      else m.addedNodes.forEach(maskNode);
    }
  });
  observer.observe(document.body, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['title', 'aria-label', 'data-tip']});
  const t = document.title; if (/\d/.test(t)) document.title = maskText(t, false);
}
function stopMasking(){
  document.documentElement.classList.remove('kb-hide-amounts');
  if (observer){ observer.disconnect(); observer = null; }
  if (document.title.includes(DOTS)) document.title = 'Diwan-e-Hisaab';
}
P.syncStatus = async () => {
  if (!desktop()) return;
  try {
    const prev = P.amountsHidden();
    P.state = await api('privacy/status');
    if (P.state.demo_mode) return;
    if (P.state.locked){ showLock(); return; }
    if (P.state.amounts_hidden){ startMasking(); if (!prev) render(); }
    else if (prev || observer || document.documentElement.classList.contains('kb-hide-amounts')){
      stopMasking();
      if (K.S?.led && K.invalidate) K.invalidate(K.S.led.id);
      render();
    }
  } catch(e){ if (e.status === 423) P.onLocked(); }
};
P.amountsHidden = () => !!(P.state && P.state.amounts_hidden);
P.maskText = maskText;
P.hideAmounts = async () => {
  if (!desktop() || (P.state && P.state.demo_mode)) return;
  try { if (!await ensurePin('Set a PIN first, so only you can show the amounts again.')) return; P.state = await post('privacy/hide', {}); startMasking(); render(); }
  catch(e){ toast({text: e.message, err: true}); }
};
P.showAmounts = () => {
  const sheet = openSheet(`<div class="sheet kb-sheet-pin" role="dialog" aria-labelledby="kbShowTitle"><div class="sheet-head"><h2 id="kbShowTitle">Show amounts</h2><button class="btn" data-close>Cancel</button></div>
    <form class="sheet-body" id="kbShowForm" autocomplete="off"><p>Enter your PIN to show the amounts.</p>
    <div class="field"><label for="kbShowPin">PIN</label><input id="kbShowPin" class="input kb-pin" type="password" inputmode="numeric" maxlength="12" autocomplete="off"></div>
    <div class="kb-lock-err" id="kbShowErr" role="alert"></div></form>
    <div class="sheet-foot"><button class="btn primary" id="kbShowGo">Show amounts</button></div></div>`);
  $('#kbShowPin', sheet).focus();
  const go = async e => {
    e && e.preventDefault();
    const btn = $('#kbShowGo', sheet);
    if (btn) btn.disabled = true;
    try {
      P.state = await post('privacy/show', {pin: $('#kbShowPin', sheet).value});
      stopMasking();
      closeSheet(true);
      if (K.S?.led && K.invalidate) K.invalidate(K.S.led.id);
      await render();
      toast({text: 'Amounts are visible again.'});
    } catch(x){
      if (btn) btn.disabled = false;
      $('#kbShowPin', sheet).value = '';
      $('#kbShowPin', sheet).focus();
      $('#kbShowErr', sheet).textContent = x.message;
    }
  };
  $('#kbShowForm', sheet).addEventListener('submit', go);
  $('#kbShowGo', sheet).onclick = go;
};
// A data request answered "locked" (for example the PIN was locked from another window): reload into the lock screen,
// so nothing already on screen stays visible.
P.onLocked = () => { if (P.reloading) return; P.reloading = true; location.replace(location.pathname); };

/* ---------- lock screen ---------- */
function showLock(){
  document.body.classList.add('kb-locked');
  const demo = P.state && P.state.demo;
  const box = document.createElement('div');
  box.id = 'kbLock'; box.className = 'kb-lock'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-labelledby', 'kbLockTitle');
  box.innerHTML = `<div class="kb-lock-card">
    <span class="kb-lock-icon" aria-hidden="true">${I.lock}</span>
    <h1 id="kbLockTitle">Diwan-e-Hisaab is locked</h1>
    <p class="kb-lock-sub">${demo ? 'The demo is closed. Enter your PIN to return to your books.' : 'Enter your PIN to open your books.'}</p>
    <form id="kbUnlock" class="kb-lock-form" autocomplete="off">
      <label for="kbPin" class="sr-only">PIN</label>
      <input id="kbPin" class="input kb-pin" type="password" inputmode="numeric" pattern="[0-9]*" maxlength="12" placeholder="PIN" autocomplete="off" autofocus>
      <button class="btn primary lg" id="kbUnlockBtn">Unlock</button>
      <div class="kb-lock-err" id="kbLockErr" role="alert"></div>
    </form>
    <button type="button" class="btn plain sm" id="kbForgot">Forgot PIN?</button>
    <div id="kbForgotBox" class="kb-forgot" hidden>
      <button type="button" class="btn" id="kbHello" hidden>${I.shield}<span>Use Windows Hello</span></button>
      <form id="kbRecover" class="kb-lock-form" autocomplete="off">
        <label for="kbCode">Recovery code</label>
        <input id="kbCode" class="input" placeholder="XXXX-XXXX-XXXX-XXXX" maxlength="24" spellcheck="false" autocomplete="off">
        <button class="btn">Unlock with code</button>
      </form>
      <p class="kb-lock-note">You were shown the recovery code when you made the PIN.</p>
    </div>
  </div>`;
  document.body.appendChild(box);
  const err = $('#kbLockErr'), pin = $('#kbPin');
  let timer = null;
  const fail = e => {
    err.textContent = e.message;
    const wait = e.wait || 0;
    if (wait > 0){
      $('#kbUnlockBtn').disabled = true; clearInterval(timer);
      let left = wait; timer = setInterval(() => { left--; if (left <= 0){ clearInterval(timer); $('#kbUnlockBtn').disabled = false; err.textContent = ''; } else err.textContent = `Too many wrong tries. Try again in ${left} seconds.`; }, 1000);
    }
  };
  if (P.state && P.state.wait) fail({message: `Too many wrong tries. Try again in ${P.state.wait} seconds.`, wait: P.state.wait});
  $('#kbUnlock').addEventListener('submit', async e => {
    e.preventDefault(); err.textContent = '';
    try { await post('privacy/unlock', {pin: pin.value}); location.replace(location.pathname); }
    catch(x){ pin.value = ''; pin.focus(); fail(x); }
  });
  $('#kbForgot').onclick = async () => {
    $('#kbForgotBox').hidden = false; $('#kbForgot').hidden = true; $('#kbCode').focus();
    try { if ((await api('privacy/hello')).available) $('#kbHello').hidden = false; } catch(e){}
  };
  $('#kbHello').onclick = async () => {
    err.textContent = 'Confirm in the Windows Hello window…'; $('#kbHello').disabled = true;
    try { const r = await post('privacy/hello', {}); err.textContent = ''; newPinAfterReset(box, r.reset); }
    catch(x){ fail(x); } finally { $('#kbHello').disabled = false; }
  };
  $('#kbRecover').addEventListener('submit', async e => {
    e.preventDefault(); err.textContent = '';
    try { const r = await post('privacy/recover', {code: $('#kbCode').value}); newPinAfterReset(box, r.reset); }
    catch(x){ fail(x); }
  });
  setTimeout(() => pin.focus(), 50);
}

// api() that keeps the server's "wait" seconds on the error
async function post(path, body){
  let r;
  try { r = await fetch('/api/' + path, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-KB': '1'}, body: JSON.stringify(body)}); }
  catch(e){ throw new Error('Diwan-e-Hisaab isn’t responding. Close it and open it again.'); }
  let d = {}; try { d = await r.json(); } catch(e){}
  if (!r.ok){ const err = new Error(d.error || 'Something went wrong.'); err.wait = d.wait || 0; err.status = r.status; throw err; }
  return d;
}

function newPinAfterReset(box, reset){
  box.querySelector('.kb-lock-card').innerHTML = `<span class="kb-lock-icon" aria-hidden="true">${I.lock}</span>
    <h1>Choose a new PIN</h1><p class="kb-lock-sub">Your books are open again. Choose a new PIN now; you will get a new recovery code.</p>
    ${pinFields()}<div class="kb-lock-err" id="kbNewErr" role="alert"></div>
    <button class="btn primary lg" id="kbNewSave">Save PIN</button>`;
  $('#kbNew1').focus();
  $('#kbNewSave').onclick = async () => {
    const e = checkPins(); if (e){ $('#kbNewErr').textContent = e; return; }
    try { const r = await post('privacy/pin', {pin: $('#kbNew1').value, reset}); showCode(box.querySelector('.kb-lock-card'), r.recovery, () => location.replace(location.pathname)); }
    catch(x){ $('#kbNewErr').textContent = x.message; }
  };
}

const pinFields = (current) => `<div class="kb-pin-fields">
  ${current ? `<div class="field"><label for="kbOld">Current PIN</label><input id="kbOld" class="input kb-pin" type="password" inputmode="numeric" maxlength="12" autocomplete="off"></div>` : ''}
  <div class="field"><label for="kbNew1">New PIN (4 to 12 digits)</label><input id="kbNew1" class="input kb-pin" type="password" inputmode="numeric" maxlength="12" autocomplete="off"></div>
  <div class="field"><label for="kbNew2">Type it again</label><input id="kbNew2" class="input kb-pin" type="password" inputmode="numeric" maxlength="12" autocomplete="off"></div></div>`;
function checkPins(){
  const a = $('#kbNew1').value.trim(), b = $('#kbNew2').value.trim();
  if (!/^\d{4,12}$/.test(a)) return 'The PIN must be 4 to 12 digits.';
  if (a !== b) return 'The two PINs are not the same.';
  return '';
}

// The recovery code, shown once. "Done" stays off until the owner says it is kept safe.
function showCode(el, code, done){
  el.innerHTML = `<span class="kb-lock-icon" aria-hidden="true">${I.shield}</span>
    <h1 class="kb-code-title">Your recovery code</h1>
    <p class="kb-lock-sub">If you forget the PIN and Windows Hello is not available, this code is the only way back in. It is shown only now.</p>
    <div class="kb-code" id="kbCodeText">${esc(code)}</div>
    <div class="kb-code-actions"><button type="button" class="btn" id="kbCodeCopy">Copy</button><button type="button" class="btn" id="kbCodePrint">Print</button></div>
    <label class="check kb-code-check"><input type="checkbox" id="kbCodeKept"> I have written it down or printed it</label>
    <button class="btn primary lg" id="kbCodeDone" disabled>Done</button>`;
  $('#kbCodeKept').onchange = e => { $('#kbCodeDone').disabled = !e.target.checked; };
  $('#kbCodeCopy').onclick = async () => { try { await navigator.clipboard.writeText(code); toast({text: 'Recovery code copied'}); } catch(e){ toast({text: 'Copy didn’t work. Write the code down instead.', err: true}); } };
  $('#kbCodePrint').onclick = () => {
    const w = window.open('', '_blank', 'width=560,height=420');
    if (!w){ toast({text: 'Printing was blocked. Write the code down instead.', err: true}); return; }
    w.document.write(`<!doctype html><title>Diwan-e-Hisaab recovery code</title><body style="font-family:Segoe UI,Arial,sans-serif;padding:40px">
      <h2>Diwan-e-Hisaab recovery code</h2><p>Use this if you forget your PIN. Keep it somewhere safe.</p>
      <p style="font:700 28px Consolas,monospace;letter-spacing:.08em">${esc(code)}</p><p>Made on ${esc(new Date().toLocaleString('en-GB'))}</p>
      <script>window.onload=()=>{window.print();}<\/script></body>`);
    w.document.close();
  };
  $('#kbCodeDone').onclick = done;
}

/* ---------- PIN sheet (Settings, or before the first lock / demo) ---------- */
P.openPinSheet = (opts = {}) => new Promise(resolve => {
  const change = !!(P.state && P.state.pin_set);
  const sheet = openSheet(`<div class="sheet kb-pin-sheet" role="dialog" aria-labelledby="kbPinTitle">
    <div class="sheet-head"><h2 id="kbPinTitle">${change ? 'Change PIN' : 'Set a PIN'}</h2><button class="btn" data-close>Cancel</button></div>
    <div class="sheet-body" id="kbPinBody">
      <p class="muted">${opts.why ? esc(opts.why) + ' ' : ''}The PIN locks Diwan-e-Hisaab on this computer. Only you should know it.</p>
      ${pinFields(change)}<div class="kb-lock-err" id="kbNewErr" role="alert"></div>
    </div>
    <div class="sheet-foot"><button class="btn primary" id="kbNewSave">Save PIN</button></div></div>`);
  sheet._onClose = () => resolve(false);
  (change ? $('#kbOld') : $('#kbNew1')).focus();
  $('#kbNewSave').onclick = async () => {
    const e = checkPins(); if (e){ $('#kbNewErr').textContent = e; return; }
    try {
      const r = await post('privacy/pin', {pin: $('#kbNew1').value, current: change ? $('#kbOld').value : undefined});
      P.state = r;
      $('.sheet-foot', sheet)?.remove(); $('[data-close]', sheet)?.remove();
      showCode($('#kbPinBody'), r.recovery, () => { sheet._onClose = null; closeSheet(); resolve(true); });
    } catch(x){ $('#kbNewErr').textContent = x.message; }
  };
});

async function ensurePin(why){
  if (!P.state) P.state = await api('privacy/status');
  if (P.state.pin_set) return true;
  return P.openPinSheet({why});
}
P.lockNow = async () => {
  if (!desktop() || (P.state && P.state.demo_mode)) return;
  try { if (!await ensurePin('Set a PIN first, so only you can unlock.')) return; await post('privacy/lock', {}); location.replace(location.pathname); }
  catch(e){ toast({text: e.message, err: true}); }
};
P.startDemo = async () => {
  if (!desktop() || (P.state && P.state.demo_mode)) return;
  try {
    if (!await ensurePin('Set a PIN first, so only you can leave the demo.')) return;
    toast({text: 'Opening the demo…'});
    const r = await post('privacy/demo', {});
    location.replace(r.url);        // this same window shows the demo; End demo brings it back here
  } catch(e){
    if (e.status === 400 || e.status === 423){ toast({text: e.message, err: true}); setTimeout(() => location.replace(location.pathname), 2500); }
    else toast({text: e.message, err: true});
  }
};

/* ---------- inside the demo copy ---------- */
function demoBanner(){
  const bar = document.createElement('div');
  bar.className = 'kb-demo-bar'; bar.setAttribute('role', 'status');
  bar.innerHTML = `<span class="kb-demo-tag">DEMO</span><span class="kb-demo-text">Sample book. Every name and amount here is made up; your real books are closed.</span>
    <button type="button" class="btn sm" id="kbDemoEnd">End demo</button>`;
  document.body.prepend(bar);
  $('#kbDemoEnd').onclick = async () => {
    const back = K.info && K.info.demo_return;
    try { await post('demo/end', {}); } catch(e){}
    if (/^http:\/\/127\.0\.0\.1:\d+\/$/.test(back || '')) { setTimeout(() => location.replace(back), 600); return; }
    document.body.innerHTML = '<div class="empty" style="height:100vh;justify-content:center"><h3>The demo is closed.</h3><p>Go back to the Diwan-e-Hisaab window and enter your PIN.</p></div>';
  };
}

/* ---------- sidebar + shortcut ---------- */
P.navButtons = cur => desktop() && !(P.state && P.state.demo_mode)
  ? (P.amountsHidden()
      ? `<button class="side-item" data-privacy="show" title="Show the amounts (needs your PIN)">${I.eyeOpen}<span>Show amounts</span></button>`
      : `<button class="side-item" data-privacy="hide" title="Hide every amount on screen">${I.eyeOff}<span>Hide amounts</span></button>`)
    + `<button class="side-item" data-privacy="demo" title="Show the app on a sample book">${I.demo}<span>Show demo</span></button><button class="side-item" data-privacy="lock" title="Lock now (Ctrl+L)">${I.lock}<span>Lock</span><span class="kbd">Ctrl L</span></button>` : '';
document.addEventListener('click', e => {
  const b = e.target.closest('[data-privacy]'); if (!b) return;
  const what = b.dataset.privacy;
  if (what === 'lock') P.lockNow(); else if (what === 'demo') P.startDemo(); else if (what === 'hide') P.hideAmounts(); else if (what === 'show') P.showAmounts();
});
document.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && (e.key === 'l' || e.key === 'L') && !document.body.classList.contains('kb-locked')){
    if (!desktop() || (P.state && P.state.demo_mode)) return;
    e.preventDefault(); P.lockNow();
  }
});

/* ---------- Settings › Privacy & Demo ---------- */
P.sectionHtml = async () => {
  P.state = await api('privacy/status');
  const s = P.state;
  const row = (t, sub, end) => `<div class="settings-row"><div class="main"><div class="t">${t}</div>${sub ? `<div class="s">${sub}</div>` : ''}</div>${end || ''}</div>`;
  const grp = (label, rows, foot) => `<div class="group-label">${label}</div><div class="settings-group">${rows}</div>${foot ? `<div class="group-foot">${foot}</div>` : ''}`;
  if (!s.pin_set) return grp('PIN', row('Set a PIN', 'Lock Diwan-e-Hisaab with one click, and show a demo on sample data without showing your books.', '<button class="btn primary" id="kbSetPin">Set a PIN…</button>'),
      'Nothing leaves this computer. The PIN is stored only as a secure hash.');
  const hidden = s.amounts_hidden;
  return grp('Hide amounts', row('Hide amounts when Diwan-e-Hisaab opens', hidden ? 'Show the amounts with your PIN to change this.' : 'Every start begins with the amounts hidden; your PIN shows them.',
        `<button class="switch" role="switch" id="kbHideOpen" aria-checked="${!!s.hide_on_open}" aria-label="Hide amounts when Diwan-e-Hisaab opens"${hidden ? ' disabled' : ''}></button>`)
      + row(hidden ? 'Amounts are hidden' : 'Hide amounts now', hidden ? 'Every amount shows as •••••. Saving or printing a PDF or Excel file waits until they are shown.' : 'You can keep working; every amount shows as •••••, and your PIN shows them again.',
        hidden ? '<button class="btn primary" id="kbShowNow">Show amounts…</button>' : '<button class="btn" id="kbHideNow">Hide amounts</button>'))
    + grp('Demo', row('Show a demo', 'Shows Diwan-e-Hisaab on a sample book in this window. Your books are not opened in the demo, and the sample is new each time. End demo brings you back to the PIN screen.', '<button class="btn primary" id="kbDemo">Show demo</button>'))
    + grp('Lock', row('Lock now', 'Covers this window until the PIN is entered. Shortcut: Ctrl+L.', '<button class="btn" id="kbLockNow">Lock now</button>'))
    + grp('PIN', row('Change PIN', s.set_at ? 'Set on ' + esc(s.set_at) : '', '<button class="btn" id="kbChange">Change PIN…</button>')
      + row('Turn off the PIN', 'Removes the lock and the demo button’s protection.', '<button class="btn danger" id="kbRemove">Turn off…</button>'),
      'Forgot the PIN? On the lock screen choose “Forgot PIN?” and use Windows Hello or your recovery code. Phones signed in through Phone Access keep working while this window is locked. The lock covers the app; it does not encrypt your data file, so anyone who can open the data folder with other software could still read it.');
};
P.sectionBind = () => {
  $('#kbSetPin')?.addEventListener('click', async () => { if (await P.openPinSheet()) render(); });
  $('#kbChange')?.addEventListener('click', async () => { if (await P.openPinSheet()) render(); });
  $('#kbDemo')?.addEventListener('click', P.startDemo);
  $('#kbHideNow')?.addEventListener('click', async () => { await P.hideAmounts(); render(); });
  $('#kbShowNow')?.addEventListener('click', P.showAmounts);
  $('#kbHideOpen')?.addEventListener('click', async e => {
    const b = e.currentTarget, on = b.getAttribute('aria-checked') !== 'true';
    try { P.state = await post('privacy/hide-on-open', {on}); b.setAttribute('aria-checked', String(!!P.state.hide_on_open)); toast({text: on ? 'Amounts will be hidden each time Diwan-e-Hisaab opens' : 'Amounts will show when Diwan-e-Hisaab opens'}); }
    catch(x){ toast({text: x.message, err: true}); }
  });
  $('#kbLockNow')?.addEventListener('click', P.lockNow);
  $('#kbRemove')?.addEventListener('click', () => {
    const sheet = openSheet(`<div class="sheet" role="dialog" aria-labelledby="kbRmTitle"><div class="sheet-head"><h2 id="kbRmTitle">Turn off the PIN</h2><button class="btn" data-close>Cancel</button></div>
      <div class="sheet-body"><p>Anyone at this computer will be able to open your books, and the demo will no longer need a PIN to leave.</p>
      <div class="field"><label for="kbRmPin">Current PIN</label><input id="kbRmPin" class="input kb-pin" type="password" inputmode="numeric" maxlength="12" autocomplete="off"></div>
      <div class="kb-lock-err" id="kbRmErr" role="alert"></div></div>
      <div class="sheet-foot"><button class="btn danger-fill" id="kbRmGo">Turn off</button></div></div>`);
    $('#kbRmPin').focus();
    $('#kbRmGo', sheet).onclick = async () => {
      try { P.state = await post('privacy/remove', {pin: $('#kbRmPin').value}); closeSheet(); toast({text: 'PIN turned off'}); render(); }
      catch(x){ $('#kbRmErr').textContent = x.message; }
    };
  });
};
})();
