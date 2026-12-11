/* KharchaBook 2.3 — bill & receipt attachments: expense-sheet section, viewer, register clip. */
(function(){
const K = window.KB, MOCK = window.KB_MOCK || null;
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const MAX = 25 * 1024 * 1024, OK_EXT = /\.(jpe?g|png|webp|pdf)$/i, OK_TYPE = /^(image\/(jpeg|png|webp)|application\/pdf)$/;
const touch = () => K.info.remote || matchMedia('(pointer: coarse)').matches;
const size = n => n < 1024 ? n + ' B' : n < 1048576 ? Math.round(n / 1024) + ' KB' : (n / 1048576).toFixed(n < 10485760 ? 1 : 0) + ' MB';
const ico = {
  clip:'<svg viewBox="0 0 20 20"><path d="M15.5 9.2 9.6 15a3.6 3.6 0 0 1-5.1-5.1l6.3-6.3a2.4 2.4 0 0 1 3.4 3.4l-6.2 6.2a1.2 1.2 0 0 1-1.7-1.7l5.7-5.7"/></svg>',
  cam:'<svg viewBox="0 0 20 20"><path d="M3 7.2A1.7 1.7 0 0 1 4.7 5.5h1.8l1.2-1.7h4.6l1.2 1.7h1.8A1.7 1.7 0 0 1 17 7.2v7.1a1.7 1.7 0 0 1-1.7 1.7H4.7A1.7 1.7 0 0 1 3 14.3Z"/><circle cx="10" cy="10.6" r="2.9"/></svg>',
  file:'<svg viewBox="0 0 20 20"><path d="M11.5 2.8H6.2A1.7 1.7 0 0 0 4.5 4.5v11a1.7 1.7 0 0 0 1.7 1.7h7.6a1.7 1.7 0 0 0 1.7-1.7V6.8l-4-4Z"/><path d="M11.5 2.8v4h4"/></svg>',
  pdf:'<svg viewBox="0 0 32 40"><path d="M20 1H5a4 4 0 0 0-4 4v30a4 4 0 0 0 4 4h22a4 4 0 0 0 4-4V12Z" fill="var(--surface)" stroke="currentColor" stroke-width="1.6"/><path d="M20 1v11h11" fill="none" stroke="currentColor" stroke-width="1.6"/><text x="16" y="30" text-anchor="middle" font-size="8.5" font-weight="700" fill="#d70015" font-family="Inter,system-ui">PDF</text></svg>',
  dl:'<svg viewBox="0 0 20 20"><path d="M10 3.5v9M6.2 9l3.8 3.8L13.8 9M4 16.5h12"/></svg>',
  x:'<svg viewBox="0 0 20 20"><path d="m5.5 5.5 9 9M14.5 5.5l-9 9"/></svg>',
  left:'<svg viewBox="0 0 20 20"><path d="m12.5 4.5-5.5 5.5 5.5 5.5"/></svg>',
  right:'<svg viewBox="0 0 20 20"><path d="m7.5 4.5 5.5 5.5-5.5 5.5"/></svg>',
  expand:'<svg viewBox="0 0 20 20"><path d="M11.5 3.5h5v5M8.5 16.5h-5v-5M16.5 3.5 11 9M3.5 16.5 9 11"/></svg>',
  swap:'<svg viewBox="0 0 20 20"><path d="M4 7h10.5l-3-3M16 13H5.5l3 3"/></svg>',
  trash:'<svg viewBox="0 0 20 20"><path d="M4 6h12M8 6V4.5h4V6M6 6l.7 10h6.6L14 6"/></svg>'
};
K.attIcon = ico;

async function req(path, opts = {}){
  if (MOCK) return MOCK.api(path, opts);
  const r = await fetch('/api/' + path, {...opts, headers: {'X-KB': '1', ...(opts.headers || {})}});
  let d = {}; try { d = await r.json(); } catch(e){}
  if (r.status === 401 && d.auth){ location.href = '/login'; throw new Error('Please sign in'); }
  if (!r.ok) throw new Error(d.error || 'Something went wrong. Please try again.');
  return d;
}
const list = id => req('expense/' + encodeURIComponent(id) + '/attachments').then(d => d.items || []);
function send(path, file, name, extra = {}){
  if (MOCK) return MOCK.api(path, {method:'POST', body: JSON.stringify({name, size: file.size, type: file.type, preview: URL.createObjectURL(file)})});
  return req(path, {method:'POST', body: file, headers: {'Content-Type': file.type || 'application/octet-stream', 'X-Filename': encodeURIComponent(name), ...extra}});
}
const fileUrl = (a, dl) => MOCK ? (a.preview || '') : '/api/attachment/' + encodeURIComponent(a.id) + (dl ? '?download=1' : '');
const thumbUrl = a => MOCK ? (a.preview || '') : '/api/attachment/' + encodeURIComponent(a.id) + '/thumb';

function check(f){
  if (!(OK_TYPE.test(f.type) || OK_EXT.test(f.name))) return /\.hei[cf]$/i.test(f.name) ? 'iPhone HEIC photos aren’t supported — use Take Photo, or set the camera to “Most Compatible”.' : 'Only JPG, PNG, WEBP photos and PDF files can be attached.';
  if (!f.size) return 'This file is empty.';
  return null;
}
/* Optional on-device compression for photos: long side ≤ 2400 px, JPEG 85 %. Only used when it
   really saves space; receipts stay readable. */
async function compress(f){
  if (!/^image\/(jpeg|png|webp)$/.test(f.type) || f.size < 600 * 1024) return f;
  try {
    const bmp = await createImageBitmap(f, {imageOrientation: 'from-image'});
    const k = Math.min(1, 2400 / Math.max(bmp.width, bmp.height));
    const c = document.createElement('canvas'); c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
    const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(bmp, 0, 0, c.width, c.height); bmp.close && bmp.close();
    const blob = await new Promise(r => c.toBlob(r, 'image/jpeg', 0.85));
    if (!blob || blob.size >= f.size * 0.9) return f;
    return new File([blob], f.name.replace(/\.(png|webp|jpe?g)$/i, '') + '.jpg', {type: 'image/jpeg'});
  } catch(e){ return f; }
}
async function saveOne(a){
  if (MOCK) return K.toast({text: 'Downloads work in the desktop app', sub: 'This is a browser preview'});
  if (K.info.remote){ const l = document.createElement('a'); l.href = fileUrl(a, true); l.download = a.name; document.body.appendChild(l); l.click(); l.remove(); return; }
  try { const r = await req('attachment/' + encodeURIComponent(a.id) + '/save', {method:'POST'});
    K.toast({text: 'Saved to Downloads', sub: r.name, action: 'Show in Folder', onAction: () => K.reveal && K.reveal(r.path), icon: 'check', duration: 7000}); }
  catch(e){ K.toast({text: e.message, err: true}); }
}
async function removeOne(a, after){
  try { const r = await req('attachment/' + encodeURIComponent(a.id), {method:'DELETE'});
    K.toast({text: 'Receipt removed', sub: a.name, action: r.history_id ? 'Undo' : null, onAction: async () => { try { await req('history/' + r.history_id + '/restore', {method:'POST'}); K.toast({text: 'Receipt restored'}); after && after(); K.refreshAtt && K.refreshAtt(); } catch(e){ K.toast({text: e.message, err: true}); } }});
    after && after(); K.refreshAtt && K.refreshAtt();
    return true;
  } catch(e){ K.toast({text: e.message, err: true}); return false; }
}

/* ---------------- Expense sheet section ---------------- */
K.attachSection = function(host, {expenseId, groupId, billId, single = false, label, autoUpload = false, afterUpload = null, onAdded = null} = {}){
  const multi = touch();
  const shared = !!groupId;
  let currentBillId = billId || null;   // unpaid-bill receipts: owner is `bill:<id>` until first payment
  // Phone camera photos are compressed by default (they are large); files added on the PC keep their
  // original bytes unless the user ticks the box.
  const st = {items: [], pending: [], compress: multi, confirm: null, busy: false,
    aid: shared ? (crypto.randomUUID ? crypto.randomUUID().replace(/-/g,'') : Math.random().toString(16).slice(2)+Math.random().toString(16).slice(2)) : null};
  host.innerHTML = `<div class="att" aria-label="${shared ? 'Shared bill or receipt' : 'Bills and receipts'}">
    <div class="att-head"><span class="lbl">${label ? esc(label) : (shared ? 'Shared Bill / Receipt' : 'Bills &amp; Receipts')} <span class="att-count" hidden></span></span><span class="spacer"></span>
      ${multi && !single ? `<button type="button" class="btn sm att-btn" data-open-picker="camera">${ico.cam}<span>Take Photo</span></button><input type="file" accept="image/*" capture="environment" hidden data-pick="camera">` : ''}
      <button type="button" class="btn sm att-btn" data-open-picker="files">${multi ? ico.file : ico.clip}<span>${shared ? (multi ? 'Choose Bill' : 'Add Shared Bill') : (multi ? 'Choose File' : 'Add Bill or Receipt')}</span></button><input type="file" accept="image/jpeg,image/png,image/webp,application/pdf,.jpg,.jpeg,.png,.webp,.pdf" ${single ? '' : 'multiple'} hidden data-pick="files"></div>
    <div class="att-grid" role="list"></div>
    <div class="att-foot" hidden><label class="check"><input type="checkbox" data-compress ${multi ? 'checked' : ''}> <span>Compress photos <span class="muted">— smaller files, receipt stays readable</span></span></label><span class="muted att-note"></span></div>
    <div class="att-drop" hidden>Drop bills or receipts here</div></div>`;
  const grid = $('.att-grid', host), foot = $('.att-foot', host), cnt = $('.att-count', host);
  const draw = () => {
    const n = st.items.length + st.pending.length;
    cnt.hidden = !n; cnt.textContent = n;
    grid.innerHTML = st.items.map((a, i) => tile(a, i, false)).join('') + st.pending.map((p, i) => tile(p, i, true)).join('');
    grid.hidden = !n;
    const imgs = st.pending.filter(p => p.file.type.startsWith('image/'));
    foot.hidden = !imgs.length;
    $('.att-note', host).textContent = st.pending.length ? `${st.pending.length} to upload when you save` : '';
  };
  const tile = (a, i, pend) => {
    const img = pend ? a.file.type.startsWith('image/') : a.mime.startsWith('image/');
    const name = pend ? a.file.name : a.name, sz = pend ? a.file.size : a.size, key = pend ? 'p' + i : 'a' + i;
    if (!pend && st.confirm === a.id) return `<div class="att-tile confirm" role="listitem"><div class="att-q">Remove “${esc(name)}”?<small>You can restore it from Recently Deleted.</small></div><div class="att-qa"><button type="button" class="btn sm" data-keep>Keep</button><button type="button" class="btn sm danger" data-rm-yes="${esc(a.id)}">Remove</button></div></div>`;
    return `<div class="att-tile ${pend ? 'pending' : ''}" role="listitem">
      <button type="button" class="att-thumb" data-view="${key}" aria-label="View ${esc(name)}">${img ? `<img alt="" loading="lazy" src="${pend ? a.url : thumbUrl(a)}">` : `<span class="att-pdf">${ico.pdf}</span>`}${pend ? '<span class="att-new">New</span>' : ''}</button>
      <div class="att-meta"><div class="att-name" title="${esc(name)}">${esc(name)}${!pend && a.shared_group ? '<span class="att-shared">Shared</span>' : ''}</div><div class="att-size">${size(sz)}${pend && a.err ? ` · <span class="att-err">${esc(a.err)}</span>` : ''}</div></div>
      <div class="att-acts">${pend ? `<button type="button" class="icon-btn sm" data-drop="${i}" aria-label="Don’t attach ${esc(name)}" title="Don’t attach">${ico.x}</button>`
        : `<button type="button" class="icon-btn sm" data-dl="${i}" aria-label="Download “${esc(name)}”" title="Download">${ico.dl}</button><button type="button" class="icon-btn sm" data-rm="${i}" aria-label="Remove ${esc(name)}" title="Remove">${ico.trash}</button>`}</div></div>`;
  };
  const add = files => {
    const accepted = [];
    for (const f of files){
      if (single && st.items.length + st.pending.length >= 1){ K.toast({text: 'This purchase has one shared bill. Remove it first to replace it.', err: true}); continue; }
      const bad = check(f); if (bad){ K.toast({text: bad, err: true}); continue; }
      if (f.size > MAX && !f.type.startsWith('image/')){ K.toast({text: `“${f.name}” is larger than 25 MB.`, err: true}); continue; }
      st.pending.push({file: f, url: f.type.startsWith('image/') ? URL.createObjectURL(f) : ''}); accepted.push(f);
    }
    draw();
    if (accepted.length && onAdded) onAdded(accepted);   // e.g. smart entry help reads a receipt photo
  };
  host.onchange = e => { if (e.target.matches('[data-pick]')){ add([...e.target.files]); e.target.value = ''; if (autoUpload && api.pendingCount) api.upload(groupId); } if (e.target.matches('[data-compress]')) st.compress = e.target.checked; };
  host.onclick = e => {
    const t = e.target.closest('button'); if (!t) return;
    if (t.dataset.openPicker){ $(`[data-pick="${t.dataset.openPicker}"]`, host).click(); return; }
    if (t.dataset.view){ const all = [...st.items, ...st.pending.map(p => ({id: null, name: p.file.name, size: p.file.size, mime: p.file.type || (/\.pdf$/i.test(p.file.name) ? 'application/pdf' : 'image/jpeg'), local: p.url || URL.createObjectURL(p.file)}))];
      const idx = t.dataset.view[0] === 'a' ? +t.dataset.view.slice(1) : st.items.length + +t.dataset.view.slice(1);
      K.viewAttachments(all, idx, {onChange: reload}); }
    if (t.dataset.drop != null){ const p = st.pending.splice(+t.dataset.drop, 1)[0]; p && p.url && URL.revokeObjectURL(p.url); draw(); }
    if (t.dataset.dl != null) saveOne(st.items[+t.dataset.dl]);
    if (t.dataset.rm != null){ st.confirm = st.items[+t.dataset.rm].id; draw(); $('[data-keep]', grid)?.focus(); }
    if (t.hasAttribute('data-keep')){ st.confirm = null; draw(); }
    if (t.dataset.rmYes){ const a = st.items.find(x => x.id === t.dataset.rmYes); st.confirm = null; removeOne(a, reload); }
  };
  // drag & drop onto the sheet section (desktop)
  host.ondragover = e => { if ([...e.dataTransfer.types].includes('Files')){ e.preventDefault(); e.stopPropagation(); host.classList.add('drag'); } };
  host.ondragleave = e => { if (!host.contains(e.relatedTarget)) host.classList.remove('drag'); };
  host.ondrop = e => { if (e.dataTransfer.files.length){ e.preventDefault(); e.stopPropagation(); host.classList.remove('drag'); add([...e.dataTransfer.files]); } };
  async function reload(){
    try {
      if (shared){
        const d = await req('purchase-group/' + encodeURIComponent(groupId) + '/bill');
        st.items = d.items || [];
      } else if (currentBillId){
        const d = await req('payables/' + encodeURIComponent(currentBillId) + '/attachments');
        st.items = d.items || [];
      } else if (expenseId) st.items = await list(expenseId);
    } catch(e){}
    draw();
  }
  reload();
  const api = {
    get pendingCount(){ return st.pending.length; },
    /* Upload what was added, after the expense/voucher is saved. Returns {ok, failed}. */
    async upload(eid, bill){
      if (bill !== undefined) currentBillId = bill || null;   // explicit on each save: null for paid/partial, bill id for unpaid
      if (!st.pending.length) return {ok: 0, failed: 0};
      const todo = st.pending.slice(); let ok = 0; const failed = [];
      const kind = shared ? 'shared bill' : currentBillId ? 'bill receipt' : `${todo.length} receipt${todo.length > 1 ? 's' : ''}`;
      const t = K.toast({text: `Uploading ${kind}…`, spinner: true, duration: 0});
      for (const p of todo){
        try {
          let f = st.compress ? await compress(p.file) : p.file;
          if (f.size > MAX) throw new Error(`“${p.file.name}” is larger than 25 MB${f.type.startsWith('image/') && !st.compress ? ' — turn on Compress photos' : ''}.`);
          if (shared) await send('purchase-group/' + encodeURIComponent(groupId) + '/bill', f, f.name, {'X-Attachment-Id': st.aid});
          else if (currentBillId) await send('payables/' + encodeURIComponent(currentBillId) + '/attachment', f, f.name);
          else await send('expense/' + encodeURIComponent(eid) + '/attachments', f, f.name);
          ok++; st.pending.splice(st.pending.indexOf(p), 1); p.url && URL.revokeObjectURL(p.url);
        } catch(e){ p.err = e.message; failed.push(e.message); }
      }
      if (failed.length) t.update({
        text: bill ? `Bill saved · ${ok} attached, ${failed.length} not attached` : shared ? 'Items saved · shared bill not attached yet' : `Entry saved · ${ok} attached, ${failed.length} not attached`,
        sub: failed[0], err: true, icon: 'alert', duration: 12000,
        action: bill ? 'Retry' : shared ? 'Retry bill' : 'Open Entry',
        onAction: bill ? () => this.upload(eid, bill) : shared ? () => this.upload(groupId) : () => { const it = K.S.items && K.S.items.find(x => x.id === eid); if (it) K.openExpense({item: it, focusAtt: true}); }});
      else t.update({text: bill ? `${ok} bill receipt${ok > 1 ? 's' : ''} saved · will attach to first payment` : shared ? 'Shared bill attached to all items' : `${ok} receipt${ok > 1 ? 's' : ''} attached`, icon: 'check', duration: 3000});
      expenseId = eid; await reload();
      if (ok && afterUpload) afterUpload();
      return {ok, failed: failed.length};
    }
  };
  return api;
};

/* ---------------- Viewer ---------------- */
K.viewAttachments = function(items, start = 0, {onChange, readOnly = false} = {}){
  if (!items.length) return;
  $('.viewer')?.remove();
  let i = Math.max(0, Math.min(start, items.length - 1)), zoom = false, confirm = false, busy = false;
  const v = document.createElement('div'); v.className = 'viewer'; v.setAttribute('role', 'dialog'); v.setAttribute('aria-modal', 'true'); v.setAttribute('aria-label', 'Receipt viewer'); v.tabIndex = -1;
  const ret = document.activeElement;
  const close = () => { document.removeEventListener('keydown', key, true); v.classList.add('closing'); setTimeout(() => v.remove(), 160); ret && document.contains(ret) && ret.focus(); };
  const draw = () => {
    const a = items[i], img = a.mime.startsWith('image/'), src = a.local || fileUrl(a), saved = !!a.id;
    const phonePdf = !img && touch();
    v.innerHTML = `<div class="vw-bar">
        <div class="vw-title"><div class="vw-name">${esc(a.name)}</div><div class="vw-sub">${size(a.size)}${a.width ? ` · ${a.width}×${a.height}` : ''}${items.length > 1 ? ` · ${i + 1} of ${items.length}` : ''}${saved ? '' : ' · not uploaded yet'}</div></div>
        <div class="vw-acts">
          ${img ? `<button type="button" class="vw-btn" data-zoom title="${zoom ? 'Fit to screen' : 'View original size'}">${ico.expand}<span>${zoom ? 'Fit' : 'Original'}</span></button>` : `<a class="vw-btn" href="${esc(src)}" target="_blank" rel="noopener" title="Open the PDF">${ico.expand}<span>Open</span></a>`}
          ${saved ? `<button type="button" class="vw-btn" data-dl title="Download the original">${ico.dl}<span>Download</span></button>
          ${readOnly ? '' : `<button type="button" class="vw-btn" data-replace-picker aria-label="Replace receipt">${ico.swap}<span>Replace</span></button><input type="file" accept="image/jpeg,image/png,image/webp,application/pdf,.jpg,.jpeg,.png,.webp,.pdf" hidden data-replace>
          <button type="button" class="vw-btn danger" data-rm title="Remove">${ico.trash}<span>Remove</span></button>`}` : ''}
          <button type="button" class="vw-btn icon" data-x aria-label="Close" title="Close (Esc)">${ico.x}</button></div></div>
      <div class="vw-stage ${zoom ? 'zoom' : ''}">
        ${items.length > 1 ? `<button type="button" class="vw-nav l" data-prev aria-label="Previous">${ico.left}</button><button type="button" class="vw-nav r" data-next aria-label="Next">${ico.right}</button>` : ''}
        ${img ? `<img class="vw-img" src="${esc(src)}" alt="${esc(a.name)}" data-zoom>`
          : phonePdf ? `<div class="vw-pdfcard"><span class="att-pdf big">${ico.pdf}</span><div>${esc(a.name)}</div><a class="btn primary" href="${esc(src)}" target="_blank" rel="noopener">Open PDF</a></div>`
          : `<iframe class="vw-pdf" src="${esc(src)}" title="${esc(a.name)}"></iframe>`}
      </div>
      ${confirm ? `<div class="vw-confirm" role="alertdialog" aria-label="Remove receipt"><div><b>Remove this receipt?</b><span>You can restore it from Recently Deleted.</span></div><button type="button" class="btn" data-keep>Keep</button><button type="button" class="btn danger" data-rm-yes>Remove</button></div>` : ''}`;
    if (confirm) setTimeout(() => $('[data-keep]', v)?.focus(), 0);
  };
  const go = d => { i = (i + d + items.length) % items.length; zoom = false; confirm = false; draw(); };
  const key = e => {
    if (!document.contains(v)) return;
    if (busy && ['Escape','ArrowLeft','ArrowRight'].includes(e.key)){ e.preventDefault(); e.stopPropagation(); return; }
    if (e.key === 'Escape'){ e.preventDefault(); e.stopPropagation(); confirm ? (confirm = false, draw()) : close(); }
    else if (e.key === 'ArrowLeft' && items.length > 1){ e.preventDefault(); e.stopPropagation(); go(-1); }
    else if (e.key === 'ArrowRight' && items.length > 1){ e.preventDefault(); e.stopPropagation(); go(1); }
  };
  document.addEventListener('keydown', key, true);
  v.addEventListener('click', async e => {
    if (busy) return;
    const t = e.target.closest('[data-x],[data-prev],[data-next],[data-zoom],[data-dl],[data-rm],[data-keep],[data-rm-yes],[data-replace-picker]');
    if (!t){ if (e.target === v || e.target.classList.contains('vw-stage')) close(); return; }
    if (t.hasAttribute('data-x')) close();
    else if (t.hasAttribute('data-prev')) go(-1);
    else if (t.hasAttribute('data-next')) go(1);
    else if (t.hasAttribute('data-zoom')){ zoom = !zoom; draw(); }
    else if (t.hasAttribute('data-dl')) saveOne(items[i]);
    else if (t.hasAttribute('data-replace-picker')) $('[data-replace]', v).click();
    else if (t.hasAttribute('data-rm')){ confirm = true; draw(); }
    else if (t.hasAttribute('data-keep')){ confirm = false; draw(); }
    else if (t.hasAttribute('data-rm-yes')){
      busy = true;
      try {
        if (!await removeOne(items[i], onChange)) return;
        items.splice(i, 1); confirm = false;
        if (!items.length) close();
        else { i = Math.min(i, items.length - 1); draw(); v.focus(); }
      } finally { busy = false; }
    }
  });
  v.addEventListener('change', async e => {
    if (busy || !e.target.matches('[data-replace]')) return;
    const f = e.target.files[0]; e.target.value = ''; if (!f) return; const bad = check(f); if (bad) return K.toast({text: bad, err: true});
    const old = items[i];
    busy = true;
    try { const a = await send('attachment/' + encodeURIComponent(old.id) + '/replace', f, f.name);
      items[i] = a; K.toast({text: 'Receipt replaced', sub: 'The old file is in Recently Deleted', icon: 'check'}); draw(); $('[data-replace-picker]', v)?.focus(); onChange && onChange(); K.refreshAtt && K.refreshAtt(); }
    catch(err){ K.toast({text: err.message, err: true}); }
    finally { busy = false; }
  });
  document.body.appendChild(v); draw(); v.focus();
};

/* ---------------- Group previously saved entries under one bill ---------------- */
const newGid = () => {
  try { if (window.crypto && crypto.randomUUID) return crypto.randomUUID().replace(/-/g, ''); } catch(e){}
  let s = ''; for (let i = 0; i < 32; i++) s += Math.floor(Math.random() * 16).toString(16); return s;
};
async function receiptsFor(ids){
  const out = [];
  await Promise.all(ids.map(async id => {
    try { for (const a of (await req('expense/' + encodeURIComponent(id) + '/attachments')).items || []) out.push({aid: a.id, name: a.name, size: a.size, mime: a.mime, item: id}); } catch(e){}
  }));
  return out;
}
K.groupSelectedAsBill = async function(ids){
  if (!K.S.led){ K.toast({text: 'Open a register first.', err: true}); return; }
  ids = [...new Set(ids || [])];
  if (ids.length < 2){ K.toast({text: 'Select two or more saved items first.', err: true}); return; }
  const byId = new Map((K.S.items || []).map(x => [x.id, x]));
  const items = ids.map(id => byId.get(id)).filter(Boolean);
  if (items.length !== ids.length){ K.toast({text: 'Refresh the register and select the items again.', err: true}); return; }
  K.selClear && K.selClear();   // the bar must not cover the sheet's buttons; ids are already captured
  const cash = K.money || (n => String(n));
  const lines = items.map(x => `<tr><td>${esc(x.description || '—')}</td><td class="r money">${cash(K.signed ? K.signed(x) : x.amount)}</td></tr>`).join('');
  const atts = await receiptsFor(ids);
  const receiptOpts = atts.map((a, i) => `<label class="grp-opt"><input type="radio" name="grpBill" value="${esc(a.aid)}"><span><b>${esc(a.name)}</b><small>Receipt saved on ${esc((byId.get(a.item) || {}).description || a.item)} · ${size(a.size)}</small></span></label>`).join('');
  const sheet = K.openSheet(`
    <div class="sheet group-bill-sheet" role="dialog" aria-modal="true" aria-labelledby="grpT">
      <div class="sheet-head"><div><h2 id="grpT">Group Under One Bill</h2>
        <div class="muted" style="font-size:13px;margin-top:3px">${items.length} saved items · one physical receipt</div></div>
        <button type="button" class="icon-btn" data-close aria-label="Close">${ico.x}</button></div>
      <div class="sheet-body">
        <div class="sb-original"><span class="muted">These are already saved entries. Grouping only links them — their IDs, amounts, vouchers, quantities and history stay exactly as they are, and nothing is counted twice.</span></div>
        <div class="tbl-wrap"><table class="tbl"><thead><tr><th>Item</th><th class="r">Amount</th></tr></thead><tbody>${lines}</tbody></table></div>
        <div class="field" style="margin-top:12px"><label for="grpName">Bill name (optional)</label><input class="input" id="grpName" maxlength="60" value="One shared bill"></div>
        <div class="sb-items-head" style="margin-top:12px"><b>Choose the one original receipt</b><span class="muted">optional — you can add it later</span></div>
        <label class="grp-opt"><input type="radio" name="grpBill" value="" checked><span><b>No receipt yet</b><small>Link a saved receipt later from the shared bill</small></span></label>
        ${receiptOpts}
      </div>
      <div class="sheet-foot"><span class="muted">No expense, payment or journal is created by grouping.</span><span class="spacer"></span>
        <button type="button" class="btn" data-close>Cancel</button><button type="button" class="btn primary" id="grpCreate">Create Shared Bill</button></div>
    </div>`);
  $('#grpCreate', sheet).onclick = async () => {
    const btn = $('#grpCreate', sheet); btn.disabled = true;
    try {
      const gid = newGid();
      const voucher = ($('#grpName', sheet).value || '').trim() || 'One shared bill';
      const made = await K.api('purchase-group/from-existing', {method: 'POST', body: JSON.stringify({id: gid, ledger_id: K.S.led.id, expense_ids: ids, voucher})});
      const aid = $('input[name="grpBill"]:checked', sheet)?.value;
      if (aid) await K.api('purchase-group/' + gid + '/reuse-bill', {method: 'POST', body: JSON.stringify({attachment_id: aid})});
      K.closeSheet && K.closeSheet(); K.selClear && K.selClear(); K.refreshAtt && K.refreshAtt();
      K.toast({text: 'Saved items grouped under one bill', sub: 'Amounts and entries are unchanged'});
      K.openSharedBill && K.openSharedBill(gid);
      return made;
    } catch(e){ btn.disabled = false; K.toast({text: e.message || 'Could not create the shared bill.', err: true}); }
  };
};

/* ---------- Add one forgotten saved entry to an existing Shared Bill ---------- */
function showAddExistingPreview(gid, item, preview){
  const cash = K.money || (n => String(n));
  const rows = (preview.items || []).map(x => `<tr${x.id === item.id ? ' data-new-item="1"' : ''}>
      <td>${esc(x.description || '—')}${x.id === item.id ? ' <span class="att-shared">NEW</span>' : ''}</td>
      <td>${esc(x.category || '—')}</td><td class="r money">${cash(x.amount)}</td></tr>`).join('');
  const receipt = preview.bill
    ? `<b>${esc(preview.bill.name)}</b> · ${size(preview.bill.size)} · unchanged`
    : 'No receipt yet — unchanged';
  const sheet = K.openSheet(`
    <div class="sheet add-shared-bill-sheet" role="dialog" aria-modal="true" aria-labelledby="asbConfirmT">
      <div class="sheet-head"><div><h2 id="asbConfirmT">Confirm Shared Bill Change</h2>
        <div class="muted" style="font-size:13px;margin-top:3px">Adding 1 saved entry to ${esc(preview.voucher || 'One shared bill')}</div></div>
        <button type="button" class="icon-btn" data-close aria-label="Close">${ico.x}</button></div>
      <div class="sheet-body">
        <div class="sb-original"><span class="muted">Only the Shared Bill list changes. Entries, vouchers, amounts, quantities and the original receipt stay exactly as they are — the register is not counted twice.</span></div>
        <div class="sb-total"><div><div class="faint" style="font-size:12px">Updated group total</div>
          <div class="vtotal money">${cash(preview.total || 0)}</div></div>
          <span class="muted">${preview.item_count || 0} items after this change · no second expense was posted</span></div>
        <div class="sb-items-head"><b>Entries after the change</b><span class="muted">the added entry is marked NEW</span></div>
        <div class="tbl-wrap"><table class="tbl"><thead><tr><th>Item</th><th>Category</th><th class="r">Amount</th></tr></thead>
          <tbody>${rows || '<tr><td colspan="3">No active items in this group.</td></tr>'}</tbody>
          <tfoot><tr><td colspan="2">Group total</td><td class="r money">${cash(preview.total || 0)}</td></tr></tfoot></table></div>
        <div class="sb-original"><b>Original receipt</b><div class="muted" style="font-size:13px;margin-top:3px">${receipt}</div></div>
      </div>
      <div class="sheet-foot"><span class="muted">Confirm creates no expense, payment or journal.</span><span class="spacer"></span>
        <button type="button" class="btn" data-close>Cancel</button><button type="button" class="btn primary" id="asbConfirm">Confirm Add</button></div>
    </div>`);
  const confirm = $('#asbConfirm', sheet);
  confirm.onclick = async () => {
    confirm.disabled = true;
    try {
      await req('purchase-group/' + encodeURIComponent(gid) + '/add-existing',
        {method: 'POST', body: JSON.stringify({ledger_id: K.S.led.id, expense_ids: [item.id]})});
      K.closeSheet && K.closeSheet(); K.selClear && K.selClear(); K.refreshAtt && K.refreshAtt();
      K.toast({text: 'Entry added to the shared bill', sub: 'Vouchers, amounts and the original receipt are unchanged'});
      setTimeout(() => K.openSharedBill && K.openSharedBill(gid), 250);
    } catch(e){ confirm.disabled = false; K.toast({text: e.message || 'Could not add this entry to the shared bill.', err: true}); }
  };
}

K.addSelectedToSharedBill = async function(eid){
  if (!K.S.led){ K.toast({text: 'Open a register first.', err: true}); return; }
  const item = (K.S.items || []).find(x => x.id === eid);
  if (!item){ K.toast({text: 'Refresh the register and select the entry again.', err: true}); return; }
  if (item.shared_group && item.shared_group.id){ K.toast({text: 'This entry is already in a shared bill.'}); return; }
  K.selClear && K.selClear();
  const cash = K.money || (n => String(n)), day = K.fdate || (s => s);
  let groups = [];
  try { groups = (await req('purchase-groups?ledger=' + encodeURIComponent(K.S.led.id))).groups || []; }
  catch(e){ K.toast({text: e.message || 'Could not load this register’s shared bills.', err: true}); return; }
  if (!groups.length){ K.toast({text: 'No Shared Bill in this register yet', sub: 'Select two or more entries to create one first.'}); return; }
  const opts = groups.map((g, i) => {
    const receipt = g.bill ? g.bill.name : 'No receipt yet';
    return `<label class="grp-opt"><input type="radio" name="asbGroup" value="${esc(g.id)}" ${i === 0 ? 'checked' : ''}>
      <span><b>${esc(g.voucher || 'One shared bill')}</b><small>${esc(day(g.date))} · ${g.item_count} items · ${cash(g.total || 0)} · ${esc(receipt)}</small></span></label>`;
  }).join('');
  const sheet = K.openSheet(`
    <div class="sheet add-shared-bill-sheet" role="dialog" aria-modal="true" aria-labelledby="asbPickT">
      <div class="sheet-head"><div><h2 id="asbPickT">Add to Shared Bill</h2>
        <div class="muted" style="font-size:13px;margin-top:3px">Choose an existing Shared Bill in this register</div></div>
        <button type="button" class="icon-btn" data-close aria-label="Close">${ico.x}</button></div>
      <div class="sheet-body">
        <div class="sb-original"><span class="muted">This saved entry is only linked. Its amount, voucher, quantity and any receipt on it stay as they are.</span></div>
        <div class="sb-items-head"><b>Choose the existing bill</b><span class="muted">${groups.length} in this register</span></div>
        ${opts}
      </div>
      <div class="sheet-foot"><span class="muted">No expense, payment or journal is created.</span><span class="spacer"></span>
        <button type="button" class="btn" data-close>Cancel</button><button type="button" class="btn primary" id="asbChoose">Preview Change</button></div>
    </div>`);
  $('#asbChoose', sheet).onclick = async () => {
    const gid = $('input[name="asbGroup"]:checked', sheet)?.value;
    if (!gid){ K.toast({text: 'Choose a Shared Bill first.', err: true}); return; }
    const btn = $('#asbChoose', sheet); btn.disabled = true;
    try {
      const preview = await req('purchase-group/' + encodeURIComponent(gid) + '?ledger=' + encodeURIComponent(K.S.led.id) + '&preview_expense=' + encodeURIComponent(item.id));
      K.closeSheet && K.closeSheet();
      showAddExistingPreview(gid, item, preview);
    } catch(e){ btn.disabled = false; K.toast({text: e.message || 'Could not prepare the preview.', err: true}); }
  };
};

async function pickReceiptForGroup(gid, items){
  const atts = await receiptsFor(items);
  if (!atts.length){ K.toast({text: 'None of these items has a saved receipt yet. Add one to an item first.'}); return; }
  const opts = atts.map((a, i) => `<label class="grp-opt"><input type="radio" name="pickBill" value="${esc(a.aid)}" ${i === 0 ? 'checked' : ''}><span><b>${esc(a.name)}</b><small>Saved on ${esc(a.item)} · ${size(a.size)}</small></span></label>`).join('');
  const sheet = K.openSheet(`
    <div class="sheet group-bill-sheet" role="dialog" aria-modal="true" aria-labelledby="pickT">
      <div class="sheet-head"><div><h2 id="pickT">Choose One Original Receipt</h2><div class="muted" style="font-size:13px;margin-top:3px">The file is stored once and shared by every item</div></div>
        <button type="button" class="icon-btn" data-close aria-label="Close">${ico.x}</button></div>
      <div class="sheet-body">${opts}</div>
      <div class="sheet-foot"><span class="muted">No file is copied or changed for the individual item.</span><span class="spacer"></span>
        <button type="button" class="btn" data-close>Cancel</button><button type="button" class="btn primary" id="pickUse">Use This Receipt</button></div>
    </div>`);
  $('#pickUse', sheet).onclick = async () => {
    const btn = $('#pickUse', sheet); btn.disabled = true;
    try {
      await K.api('purchase-group/' + gid + '/reuse-bill', {method: 'POST', body: JSON.stringify({attachment_id: $('input[name="pickBill"]:checked', sheet).value})});
      K.closeSheet && K.closeSheet(); K.refreshAtt && K.refreshAtt(); K.openSharedBill && K.openSharedBill(gid);
    } catch(e){ btn.disabled = false; K.toast({text: e.message || 'Could not link that receipt.', err: true}); }
  };
}

/* ---------------- One shared bill, reachable from any member item ---------------- */
K.openSharedBill = async function(gid){
  if (!gid) return;
  let g;
  try { g = await req('purchase-group/' + encodeURIComponent(gid)); }
  catch(err){ K.toast({text: err.message, err: true}); return; }
  const cash = K.money || (n => String(n)), day = K.fdate || (s => s);
  const rows = (g.items || []).map(x => `<tr>
      <td><button type="button" class="link" data-open-item="${esc(x.id)}">${esc(x.description)}</button></td>
      <td>${esc(x.category || '—')}</td><td class="r money">${cash(x.amount)}</td></tr>`).join('');
  const bill = g.bill;
  const sheet = K.openSheet(`
    <div class="sheet shared-bill-sheet" role="dialog" aria-modal="true" aria-labelledby="sbTitle">
      <div class="sheet-head"><div><h2 id="sbTitle">Shared Bill / Receipt</h2>
        <div class="muted" style="font-size:13px;margin-top:3px">Voucher ${esc(g.voucher || '—')} · ${esc(day(g.date))} · ${g.item_count || 0} items</div></div>
        <button type="button" class="icon-btn" data-close aria-label="Close">${ico.x}</button></div>
      <div class="sheet-body">
        <div class="sb-total"><div><div class="faint" style="font-size:12px">Purchase group total</div>
          <div class="vtotal money">${cash(g.total || 0)}</div></div>
          <span class="muted">Recorded once as the individual items below. No second expense was posted.</span></div>
        <div class="sb-original">
          ${bill ? `<button type="button" class="sb-thumb" id="sbView" aria-label="View original bill">
              ${bill.mime && bill.mime.startsWith('image/') ? `<img alt="" src="${thumbUrl(bill)}">` : `<span class="att-pdf">${ico.pdf}</span>`}
              <span><b>${esc(bill.name)}</b><small>${size(bill.size)} · original file</small></span></button>`
            : `<div class="sb-missing">No original bill is attached yet.
                 <button type="button" class="btn sm" id="sbPick" style="margin-top:8px">Use a receipt from these items</button>
                 <div class="muted" style="font-size:12px;margin-top:10px">or upload a new one for this shared bill:</div>
                 <div id="sbAddBill" style="margin-top:6px"></div></div>`}
        </div>
        <div class="sb-items-head"><b>Items in this purchase</b><span class="muted">open any line to view or edit it</span></div>
        <div class="tbl-wrap"><table class="tbl"><thead><tr><th>Item</th><th>Category</th><th class="r">Amount</th></tr></thead>
          <tbody>${rows || '<tr><td colspan="3">No active items in this group.</td></tr>'}</tbody>
          <tfoot><tr><td colspan="2">Group total</td><td class="r money">${cash(g.total || 0)}</td></tr></tfoot></table></div>
      </div>
      <div class="sheet-foot"><span class="muted">One original bill · shared by ${g.item_count || 0} items · stored once</span>
        <span class="spacer"></span><button type="button" class="btn sm" id="sbUngroup">Ungroup</button><button type="button" class="btn" data-close>Close</button></div>
    </div>`);
  const view = $('#sbView', sheet);
  if (view) view.onclick = () => K.viewAttachments([bill], 0, {readOnly: true});
  const pick = $('#sbPick', sheet);
  if (pick) pick.onclick = () => pickReceiptForGroup(gid, (g.items || []).map(x => x.id));
  const addHost = $('#sbAddBill', sheet);
  if (addHost && K.attachSection) K.attachSection(addHost, {groupId: gid, single: true, autoUpload: true, label: 'Add Shared Bill',
    afterUpload: () => { K.closeSheet && K.closeSheet(true); K.refreshAtt && K.refreshAtt();
      // Wait for the sheet-close animation before reopening, otherwise the viewer re-renders stale.
      setTimeout(() => K.openSharedBill && K.openSharedBill(gid), 250); }});
  const ungroup = $('#sbUngroup', sheet);
  if (ungroup) ungroup.onclick = async () => {
    if (!window.confirm('Ungroup these items? Every entry, amount and the receipt stays exactly as it is — only the shared link is removed.')) return;
    ungroup.disabled = true;
    try {
      await K.api('purchase-group/' + encodeURIComponent(gid) + '/ungroup', {method: 'POST', body: '{}'});
      K.closeSheet && K.closeSheet(); K.refreshAtt && K.refreshAtt();
      K.toast({text: 'Items ungrouped', sub: 'All entries and the receipt are unchanged'});
    } catch(e){ ungroup.disabled = false; K.toast({text: e.message || 'Could not ungroup these items.', err: true}); }
  };
  $$('[data-open-item]', sheet).forEach(b => b.onclick = () => {
    const it = K.S.items && K.S.items.find(x => x.id === b.dataset.openItem);
    if (it) { K.closeSheet && K.closeSheet(); K.openExpense({item: it}); }
    else K.toast({text: 'Refresh the register and try again.', err: true});
  });
  $('.qp-preview-body, .sheet-body', sheet)?.focus?.({preventScroll: true});
};

/* ---------------- Register: paperclip opens the receipts of that entry ---------------- */
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-att]'); if (!b) return;
  e.preventDefault(); e.stopPropagation();
  try {
    const item = K.S.items && K.S.items.find(x => x.id === b.dataset.att);
    if (item && item.shared_group && item.shared_group.id) return K.openSharedBill(item.shared_group.id);
    const items = await list(b.dataset.att); if (!items.length) return K.toast({text: 'No receipts attached'});
    K.viewAttachments(items, 0, {onChange: () => K.refreshAtt && K.refreshAtt()});
  }
  catch(err){ K.toast({text: err.message, err: true}); }
}, true);

/* Receipts of a register as one ZIP (optionally the current date range). */
K.exportReceipts = async function(ledgerId, q = {}){
  if (MOCK) return K.toast({text: 'Receipt export works in the desktop app', sub: 'This is a browser preview'});
  const qs = new URLSearchParams({ledger: ledgerId, ...q}).toString();
  if (!K.info.remote){
    const t = K.toast({text: 'Preparing receipts…', spinner: true, duration: 0});
    try { const r = await req('receipts/save', {method:'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ledger: ledgerId, ...q})});
      t.update({text: 'Receipts saved to Downloads', sub: r.name, action: 'Show in Folder', onAction: () => K.reveal && K.reveal(r.path), icon: 'check', duration: 7000}); }
    catch(e){ t.update({text: e.message, err: true, icon: 'alert', duration: 5000}); }
    return;
  }
  const l = document.createElement('a'); l.href = '/export.receipts.zip?' + qs; document.body.appendChild(l); l.click(); l.remove();
};
})();
