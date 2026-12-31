/* KharchaBook Lite 2.1 — settings, backup & transfer, restore, phone access, Excel import,
   multi-line vouchers, change history, recently deleted, onboarding and recovery. */
'use strict';
(function(){
const K = window.KB;
const {$, $$, esc, I, money, nf, fdate, fdateShort, api, toast, openSheet, closeSheet, go, route, S, loadLedgers, findLedger,
       emptyState, render, download, store, setTheme, getMeta, invalidate, attachAC, suggestionsFor, parseAmount, today, qtyFmt,
       defaultLedgerId, MOD, upload, ago, reveal, guessCategory} = K;
const REMOTE = () => K.info.remote;
const plural = (n, a, b) => `${nf.format(n)} ${n === 1 ? a : (b || a + 's')}`;
const dt = s => { if (!s) return ''; const d = new Date(s); return d.toLocaleDateString('en-GB', {day:'numeric', month:'short', year:'numeric'}) + ' · ' + d.toLocaleTimeString('en-GB', {hour:'2-digit', minute:'2-digit'}); };
const kb = n => n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';

/* =====================================================================
   Settings
   ===================================================================== */
const SECTIONS = [
  ['general','General',I.gear], ['categories','Categories',I.layers], ['assist','Smart help',I.check], ['ai','AI assistant',I.layers], ['backup','Backup & Recovery',I.shield], ['phone','Phone Access',I.phone],
  ['privacy','Privacy & Demo',I.lock || I.shield], ['branding','Reports & Branding',I.doc], ['data','Data & History',I.clock], ['updates','Software Updates',I.down], ['about','About',I.info]];
async function viewSettings(r){
  const p = new URLSearchParams(location.search);
  let sec = p.get('section') || 'general';
  const allowed = REMOTE() ? ['general','phone','about'] : K.info.demo ? SECTIONS.map(s => s[0]).filter(k => !['backup','phone','updates','privacy','ai'].includes(k)) : SECTIONS.map(s => s[0]);
  if (!allowed.includes(sec)) sec = 'general';
  const body = await SECTION[sec].html();
  const title = SECTIONS.find(s => s[0] === sec)?.[1] || 'General';
  const descriptions = {
    general: 'Appearance and everyday entry preferences.',
    categories: 'Keep expense categories clear and consistent.',
    assist: 'Suggestions while you enter expenses. Nothing is saved or changed for you.',
    ai: 'An optional AI on this PC, or on your own AI server, that explains how Diwan-e-Hisaab works. Your figures always come from the app.',
    backup: 'Protect your books and manage recovery options.',
    phone: 'Manage companion access and trusted connections.',
    privacy: 'Lock Diwan-e-Hisaab with a PIN, and show a demo on sample data.',
    branding: 'Control how your reports are presented.',
    data: 'Review the history of your financial records.',
    updates: 'Check signed software updates and their status.',
    about: 'Details about this Diwan-e-Hisaab installation.'
  };
  return `<div class="qp-settings-page">
    <div class="page-head qp-settings-heading">
      <div><div class="qp-settings-overline">YOUR WORKSPACE / PREFERENCES</div><h1 class="title">Settings<span class="qp-title-accent">.</span></h1>
        <div class="subtitle">Personalize your experience without changing your financial records.</div></div>
    </div>
    <div class="settings-layout qp-settings-layout">
      <nav class="settings-nav qp-settings-nav" aria-label="Settings sections">
        <div class="qp-settings-nav-label">PREFERENCES</div>
        ${SECTIONS.filter(s => allowed.includes(s[0])).map(([k,t,ic]) => `<button class="side-item ${k===sec?'active':''}" data-sec="${k}" ${k===sec?'aria-current="page"':''}>${ic}<span>${t}</span></button>`).join('')}
      </nav>
      <section class="qp-settings-main" aria-label="${esc(title)} settings">
        <div class="qp-settings-section-heading"><div><div class="qp-settings-eyebrow">SETTINGS / ${esc(title.toUpperCase())}</div>
          <h2>${esc(title)}</h2><p>${esc(descriptions[sec] || '')}</p></div></div>
        <div class="settings-body" id="secBody" data-current="${sec}">${body}</div>
      </section>
    </div>
  </div>`;
}
viewSettings.after = () => {
  $$('.settings-nav [data-sec]').forEach(b => b.onclick = () => { history.replaceState({}, '', `?view=settings&section=${b.dataset.sec}`); render(); });
  const sec = $('#secBody')?.dataset.current; SECTION[sec]?.bind?.();
};
K.views.settings = viewSettings;

const group = (label, rows, foot) => `<div class="group-label">${label}</div><div class="settings-group">${rows}</div>${foot ? `<div class="group-foot">${foot}</div>` : ''}`;
const srow = (title, sub, end, id) => `<div class="settings-row" ${id ? `id="${id}"` : ''}><div class="main"><div class="t">${title}</div>${sub ? `<div class="s">${sub}</div>` : ''}</div>${end || ''}</div>`;

const SECTION = {};
SECTION.privacy = {html: () => K.privacy ? K.privacy.sectionHtml() : '', bind: () => K.privacy && K.privacy.sectionBind()};
SECTION.general = {
  async html(){
    const t = K.themePref();
    const pr = K.prefs || {}, en = pr.entry || {}, tb = pr.table || {};
    const mode = REMOTE() ? null : await api('window-mode').catch(() => null);
    const seg = (id, label, opts, cur) => `<div class="seg" id="${id}" role="group" aria-label="${label}">${opts.map(([v, t]) => `<button type="button" data-v="${v}" aria-pressed="${cur === v}">${t}</button>`).join('')}</div>`;
    const lang = pr.language === 'ur' ? 'ur' : 'en';
    return (REMOTE() ? '' : group('Language', srow('Language', 'Every screen and the PDFs you make. Your own entries and names are never changed.',
      `<div class="seg" id="stLang" role="group" aria-label="Language" translate="no"><button type="button" data-v="en" aria-pressed="${lang === 'en'}">English</button><button type="button" data-v="ur" aria-pressed="${lang === 'ur'}">Roman Urdu</button></div>`)))
    + group('Appearance', srow('Theme', REMOTE() ? 'Applies to this device' : 'Saved with your data, so it follows you to another computer',
      `<div class="seg" id="stTheme" role="group" aria-label="Theme">${['system','light','dark'].map(x => `<button type="button" data-v="${x}" aria-pressed="${t===x}">${x[0].toUpperCase()+x.slice(1)}</button>`).join('')}</div>`)
      + (REMOTE() ? '' : srow('Table rows', 'Compact fits more entries on screen', seg('stDensity', 'Table rows', [['comfortable','Comfortable'],['compact','Compact']], tb.density || 'comfortable'))))
    + (REMOTE() ? '' : (() => {
      const pp = K.getPillPrefs ? K.getPillPrefs() : {enabled: true, items: []};
      const cat = K.PILL_CATALOG || [];
      const ordered = [...pp.items.map(id => cat.find(c => c.id === id)).filter(Boolean), ...cat.filter(c => !pp.items.includes(c.id))];
      const rows = ordered.map(c => {
        const idx = pp.items.indexOf(c.id), on = idx >= 0;
        return `<div class="pill-cfg-row${on ? ' on' : ''}">
          <div class="main"><div class="t">${esc(c.label)}</div><div class="s">${esc(c.desc)}</div></div>
          <div class="actions">
            ${on ? `<button type="button" class="icon-btn sm" data-pill-mv="${esc(c.id)}" data-dir="-1" ${idx === 0 ? 'disabled' : ''} aria-label="Move ${esc(c.label)} left">↑</button><button type="button" class="icon-btn sm" data-pill-mv="${esc(c.id)}" data-dir="1" ${idx === pp.items.length - 1 ? 'disabled' : ''} aria-label="Move ${esc(c.label)} right">↓</button>` : ''}
            <button type="button" class="switch sm" role="switch" data-pill-tog="${esc(c.id)}" aria-checked="${on}" aria-label="${esc(c.label)} in top bar"></button>
          </div></div>`;
      }).join('');
      return `<div id="stPillGroup">` + group('Top floating bar (Quick Pill)',
        srow('Show top floating bar', 'A frosted glass quick bar at the top of the screen for your everyday buttons.',
          `<button type="button" class="switch" role="switch" id="stPillOn" aria-checked="${pp.enabled}" aria-label="Show top floating bar"></button>`)
        + (pp.enabled ? `<div class="pill-cfg-list">${rows}</div><div class="settings-row"><span class="faint" style="font-size:12.5px">Changes apply immediately at the top of the window.</span><button type="button" class="btn sm" id="stPillReset">Reset to default</button></div>` : ''),
        'Tip: press Ctrl+\\ anytime to hide or show the left sidebar for a wide Excel-style view.') + `</div>`;
    })())
    + (REMOTE() ? '' : group('Entering expenses',
        srow('Enter key', 'In the quick-entry row and expense form', seg('stEnter', 'Enter key', [['save','Saves'],['next','Next field']], en.enter || 'save'))
      + srow('New entries start on', '', seg('stDate', 'Default date', [['last','Last date used'],['today','Today']], en.date_default || 'last')),
        'Tip: in Amount you can type sums like 50*1350. With Qty and Rate filled, the amount is worked out for you.'))
    + (mode?.supported ? group('Windows background', srow('When closing the window', 'Keep the authorized phone connection available while Windows is awake.', seg('stCloseMode', 'When closing the window', [['exit','Exit'],['tray','Keep in tray']], mode.close_to_tray ? 'tray' : 'exit'))
        + (mode.can_startup ? srow('Start with Windows', 'Start in the notification area when you sign in.', seg('stStartup', 'Start with Windows', [['off','Off'],['on','On']], mode.startup ? 'on' : 'off')) : '')) : '')
    + group('Keyboard shortcuts', `<div class="settings-row"><div class="shortcuts" style="width:100%">
        <span>New expense</span><span><span class="kbd">N</span></span>
        <span>New multi-line voucher</span><span><span class="kbd">V</span></span>
        <span>Quick entry row (in a register)</span><span><span class="kbd">Q</span></span>
        <span>Save · save &amp; add another</span><span><span class="kbd">↵</span><span class="kbd">${MOD}</span><span class="kbd">↵</span></span>
        <span>Search entries</span><span><span class="kbd">/</span></span>
        <span>Overview · Registers · Reports</span><span><span class="kbd">1</span><span class="kbd">2</span><span class="kbd">3</span></span>
        <span>Export Excel · PDF (in a register)</span><span><span class="kbd">E</span><span class="kbd">P</span></span>
        <span>Edit cell · row actions</span><span><span class="kbd">Double-click</span><span class="kbd">↵</span><span class="kbd">⌫</span><span class="kbd">D</span></span>
        <span>Toggle sidebar</span><span><span class="kbd">Ctrl</span><span class="kbd">\</span></span>
        <span>Settings</span><span><span class="kbd">,</span></span>
      </div></div>`);
  },
  bind(){
    $('#stTheme').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; setTheme(b.dataset.v, true); $$('#stTheme button').forEach(x => x.setAttribute('aria-pressed', x === b)); toast({text:'Theme saved'}); });
    const pref = (id, build) => $('#' + id)?.addEventListener('click', async e => { const b = e.target.closest('button'); if (!b) return; $$('#' + id + ' button').forEach(x => x.setAttribute('aria-pressed', x === b));
      try { K.prefs = await api('prefs/set', {method:'POST', body: JSON.stringify(build(b.dataset.v))}); K.info.prefs = K.prefs; document.documentElement.classList.toggle('compact', K.prefs.table.density === 'compact'); S.meta = {}; toast({text:'Saved'}); } catch(err){ toast({text: err.message, err: true}); } });
    const windowPref = (id, build) => $('#' + id)?.addEventListener('click', async e => {
      const button = e.target.closest('button'); if (!button) return;
      try {
        await api('window-mode', {method:'PUT', body:JSON.stringify(build(button.dataset.v))});
        $$('#' + id + ' button').forEach(b => b.setAttribute('aria-pressed', b === button));
        toast({text:'Windows preference saved'});
      } catch (err) { toast({text:err.message, err:true}); }
    });
    $('#stLang')?.addEventListener('click', e => { const b = e.target.closest('button'); if (b) K.setLanguage(b.dataset.v); });
    windowPref('stCloseMode', v => ({close_to_tray:v === 'tray'}));
    windowPref('stStartup', v => ({startup:v === 'on'}));
    pref('stDensity', v => ({table: {density: v}})); pref('stEnter', v => ({entry: {enter: v}})); pref('stDate', v => ({entry: {date_default: v}}));
    const savePill = async patch => {
      try {
        K.prefs = await api('prefs/set', {method: 'POST', body: JSON.stringify({pill: patch})});
        K.info.prefs = K.prefs;
        K.paintTopPill?.();
        await render();
      } catch (err) { toast({text: err.message, err: true}); }
    };
    $('#stPillOn')?.addEventListener('click', () => { const cur = K.getPillPrefs(); savePill({...cur, enabled: !cur.enabled}); });
    $('#stPillReset')?.addEventListener('click', () => { const def = (K.PILL_CATALOG || []).filter(x => x.def).map(x => x.id); savePill({enabled: true, items: def}); toast({text: 'Top bar reset to default'}); });
    $$('[data-pill-tog]').forEach(b => b.onclick = () => {
      const id = b.dataset.pillTog, cur = K.getPillPrefs();
      const items = cur.items.includes(id) ? cur.items.filter(x => x !== id) : [...cur.items, id];
      savePill({...cur, items});
    });
    $$('[data-pill-mv]').forEach(b => b.onclick = () => {
      const id = b.dataset.pillMv, dir = Number(b.dataset.dir), cur = K.getPillPrefs();
      const items = [...cur.items], i = items.indexOf(id), j = i + dir;
      if (i < 0 || j < 0 || j >= items.length) return;
      [items[i], items[j]] = [items[j], items[i]];
      savePill({...cur, items});
    });
  }
};

/* ---------- Backup & Transfer (several destinations at once) ---------- */
const CLOUD_TXT = {none: '', pending: 'Google Drive for Desktop isn’t running, so the upload is waiting. Start Google Drive to upload it.', unknown: 'Saved in your Google Drive folder. Google Drive for Desktop uploads it in the background — Diwan-e-Hisaab can’t see when the upload finishes; check the Drive icon in the taskbar.'};
function destCard(d, cloud){
  const st = d.last_error ? `<span class="st warn">${I.alert} ${esc(d.last_error)}${d.failures > 1 ? ` · ${d.failures} tries` : ''} — will retry automatically</span>`
    : d.in_progress ? `<span class="st"><span class="spinner"></span> Copying…</span>`
    : d.last_ok ? `<span class="st ok">${I.check} Last saved ${esc(ago(d.last_ok))}</span>` : `<span class="st">${d.enabled ? 'No backup here yet' : 'Off'}</span>`;
  const avail = d.folder && d.available === false ? `<div class="s warn-text">This folder isn’t reachable right now (drive disconnected or not signed in). Other destinations still back up.</div>` : '';
  const cl = d.kind === 'gdrive' && d.enabled && d.cloud && CLOUD_TXT[d.cloud] ? `<div class="s cloud-note">${I.cloud} ${CLOUD_TXT[d.cloud]}</div>` : '';
  return `<div class="dest ${d.enabled ? 'on' : ''}" data-dest="${esc(d.id)}">
    <div class="dest-head"><span class="dest-ic ${d.kind}">${d.kind === 'gdrive' ? I.cloud : I.shield}</span>
      <div class="main"><div class="t">${esc(d.label)}</div><div class="s path">${d.folder ? esc(d.folder) : 'No folder chosen'}</div></div>
      <button class="switch" role="switch" data-dtoggle aria-checked="${d.enabled}" aria-label="Back up to ${esc(d.label)}"></button></div>
    <div class="dest-status">${st}</div>${avail}${cl}
    ${d.stored && d.stored.count ? `<div class="s faint">${plural(d.stored.count, 'automatic backup')} in this folder · ${kb(d.stored.bytes)}${d.stored.count >= 2 ? ` · about ${kb(d.stored.bytes / d.stored.count)} each` : ''}</div>` : ''}
    <div class="dest-actions"><button class="btn sm" data-dfolder>${d.folder ? 'Change Folder…' : 'Choose Folder…'}</button>${d.folder ? `<button class="btn sm" data-dopen>Open</button>` : ''}
      ${d.kind === 'gdrive' && !d.folder && cloud.length ? cloud.map(c => `<button class="chip strong" data-dcloud="${esc(c.path)}">${I.cloud} Use ${esc(c.label)}</button>`).join('') : ''}
      <span class="spacer"></span>
      <label class="mini-sel">Keep <select class="input sm" data-dkeep aria-label="Backups to keep">${[...new Set([5,10,20,30,90,365,+d.keep])].sort((a, b) => a - b).map(n => `<option value="${n}" ${+d.keep === n ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
      <label class="check sm"><input type="checkbox" data-denc ${d.encrypt ? 'checked' : ''}> Password-protect</label></div>
  </div>`;
}
SECTION.backup = {
  async html(){
    // Status first (fast); the list of available backups fills in right after, so the tab opens at once.
    const [b, cf] = await Promise.all([api('backups?list=0'), api('cloud-folders').catch(() => ({folders: []}))]);
    SECTION.backup.data = b; SECTION.backup.cloud = cf.folders;
    const en = b.destinations.filter(d => d.enabled), oks = en.map(d => d.last_ok).filter(Boolean).sort(), errs = en.filter(d => d.last_error);
    const last = oks[oks.length - 1];
    const status = b.running ? `<span class="status"><span class="spinner"></span></span><div class="main"><div class="t">Backing up…</div><div class="s">You can keep working.</div></div>`
      : !en.length ? `<span class="status warn">${I.alert}</span><div class="main"><div class="t">Backups are off</div><div class="s">Turn on at least one destination below.</div></div>`
      : errs.length && errs.length === en.length ? `<span class="status warn">${I.alert}</span><div class="main"><div class="t">Last backup didn’t work</div><div class="s">${esc(errs[0].label)}: ${esc(errs[0].last_error)}</div></div>`
      : last ? `<span class="status ${errs.length ? 'warn' : 'ok'}">${errs.length ? I.alert : I.check}</span><div class="main"><div class="t">Backed up ${esc(ago(last))}</div><div class="s">${errs.length ? esc(errs.map(d => d.label).join(', ')) + ' needs attention — the other destinations are fine.' : en.map(d => esc(d.label)).join(' + ')}</div></div>`
      : `<span class="status">${I.shield}</span><div class="main"><div class="t">No backup yet</div><div class="s">Make your first backup now — it takes a second.</div></div>`;
    const sch = b.schedule, recovery = b.change_recovery || {};
    return `
    <div class="card backup-hero">${status}<button class="btn primary" id="bkNow" ${b.running ? 'disabled' : ''}>${I.shield} Back Up Now</button></div>
    ${group('After-save recovery', srow(recovery.error ? 'Latest recovery backup failed' : recovery.last_ok ? 'Last verified recovery copy ' + dt(recovery.last_ok) : 'Waiting for the first saved change',
      recovery.error || 'Local recovery copies are kept after every committed change, with daily and weekly retention.', ''))}
    <div class="group-label">Where backups go</div>
    <div class="dests">${b.destinations.map(d => destCard(d, SECTION.backup.cloud)).join('')}</div>
    <div class="group-foot">Each destination gets its own verified copy. If one is unavailable (USB unplugged, Google Drive not running), the others still back up, and the missed one is retried automatically. Diwan-e-Hisaab never syncs its live database — only finished backup files are written.</div>
    ${group('Schedule',
      srow('Back up automatically', 'Only when something changed', `<div class="seg" id="bkEvery" role="group" aria-label="How often">${[['hourly','Hourly'],['daily','Daily'],['weekly','Weekly'],['off','Off']].map(([k,t]) => `<button type="button" data-v="${k}" aria-pressed="${sch.every===k}">${t}</button>`).join('')}</div>`) +
      srow('Also when closing Diwan-e-Hisaab', 'If something changed since the last backup', `<button class="switch" role="switch" id="bkExit" aria-checked="${!!sch.on_exit}" aria-label="Back up when closing"></button>`))}
    ${group('Backup password',
      srow(b.has_password ? 'Password is set' : 'No password set', b.has_password ? 'Destinations marked “Password-protect” are encrypted (AES-256). Keep the password safe — backups can’t be opened without it.' : 'Optional. Recommended for Google Drive copies. Stored protected by Windows for this user.',
        `<span class="actions"><button class="btn sm" id="bkPw">${b.has_password ? 'Change…' : 'Set Password…'}</button>${b.has_password ? '<button class="btn sm danger" id="bkPwOff">Remove</button>' : ''}</span>`))}
    ${group('Move to another computer',
      srow('Save a transfer file', 'One file with all registers, entries, vouchers, bills &amp; receipts, categories, history and preferences. Copy it by USB, email, WhatsApp or Google Drive.', `<button class="btn sm" id="bkTransfer">${I.down} Save Transfer File…</button>`) +
      srow('Restore or bring in data', 'Open a backup or transfer file. You can merge it with what’s here or replace everything.', `<label class="btn sm primary file-btn">${I.upload} Choose File…<input type="file" id="bkFile" accept=".kbackup,.sqlite3,.db"></label>`))}
    ${group('Available backups', '<div id="bkAvail" aria-live="polite">' + srow('Loading backups…', 'Reading the backup folders.') + '</div>')}`;
  },
  availRows(list){
    return list.length ? list.slice(0, 12).map(x => srow(
        `${esc(x.kind === 'safety' ? x.name.replace(/\.kbackup$/,'') : dt(x.modified))}`,
        `${x.kind === 'safety' ? 'Safety copy · ' + esc(dt(x.modified)) : x.kind === 'gdrive' ? 'Google Drive folder' : 'Backup'}${x.entries != null ? ' · ' + plural(x.entries, 'entry', 'entries') : ''} · ${kb(x.size)}`,
        `<span class="row-acts"><button class="btn sm plain" data-verify-path="${esc(x.path)}" title="Test-restore this backup in a temporary folder — your data isn’t touched">Verify</button><button class="btn sm" data-restore-path="${esc(x.path)}">Restore…</button></span>`)).join('') : srow('No backups yet', 'They’ll appear here after the first backup.');
  },
  bind(){
    const B = SECTION.backup;
    // A background backup (for example the automatic after-save copy) may be running when
    // this section opens. Re-enable "Back Up Now" as soon as it finishes instead of leaving
    // it disabled until the owner leaves and reopens the section.
    if (B.data && B.data.running){
      const token = B.pollToken = {};
      const check = async () => {
        if (B.pollToken !== token || !document.querySelector('#secBody[data-current="backup"]')) return;
        let running = true; try { running = !!(await api('backups?list=0')).running; } catch(e){}
        if (B.pollToken !== token) return;
        if (running) setTimeout(check, 1000); else if (document.querySelector('#secBody[data-current="backup"]')) render();
      };
      setTimeout(check, 1000);
    }
    const save = async (patch, msg) => { try { await api('backup/config', {method:'PUT', body: JSON.stringify(patch)}); if (msg) toast({text: msg}); K.refreshStatus(); render(); } catch(e){ toast({text: e.message, err: true}); render(); } };
    const pickFolder = async (cur, title) => { let path = null;
      try { path = (await api('pick-folder', {method:'POST', body: JSON.stringify({title})})).path; } catch(e){}
      if (path === null && K.info.platform !== 'nt') path = prompt('Folder for backups (full path):', cur || '');
      return path; };
    $$('[data-dest]').forEach(card => { const id = card.dataset.dest, d = B.data.destinations.find(x => x.id === id);
      $('[data-dtoggle]', card).onclick = async e => { const on = e.currentTarget.getAttribute('aria-checked') !== 'true';
        if (on && !d.folder){ const p = await pickFolder('', `Choose a folder for ${d.label} backups`); if (!p) return; return save({destinations: [{id, folder: p, enabled: true}]}, `${d.label} backups on`); }
        save({destinations: [{id, enabled: on}]}, on ? `${d.label} backups on` : `${d.label} backups off`); };
      $('[data-dfolder]', card).onclick = async () => { const p = await pickFolder(d.folder, `Choose a folder for ${d.label} backups`); if (p) save({destinations: [{id, folder: p}]}, 'Folder changed'); };
      $('[data-dopen]', card)?.addEventListener('click', () => reveal(d.folder));
      $$('[data-dcloud]', card).forEach(b => b.onclick = () => save({destinations: [{id, folder: b.dataset.dcloud, enabled: true}]}, 'Google Drive backups on'));
      $('[data-dkeep]', card).onchange = e => save({destinations: [{id, keep: +e.target.value}]});
      $('[data-denc]', card).onchange = e => { if (e.target.checked && !B.data.has_password){ e.target.checked = false; askPassword(true); return; } save({destinations: [{id, encrypt: e.target.checked}]}, e.target.checked ? 'Backups here will be password-protected' : 'Password protection off for this destination'); };
    });
    $('#bkEvery').addEventListener('click', e => { const b = e.target.closest('button'); if (b) save({schedule: {every: b.dataset.v}}, b.dataset.v === 'off' ? 'Automatic backups off' : 'Schedule saved'); });
    $('#bkExit').onclick = e => { const on = e.currentTarget.getAttribute('aria-checked') !== 'true'; save({schedule: {on_exit: on}}); };
    $('#bkNow').onclick = async e => { const b = e.currentTarget; b.disabled = true; b.innerHTML = '<span class="spinner"></span> Backing up…';
      try { await api('backup/now', {method:'POST', body: '{}'});
        for (let i = 0; i < 240; i++){ await new Promise(r => setTimeout(r, 500)); const st = await api('backups?list=0'); if (!st.running){
          const en = st.destinations.filter(d => d.enabled), bad = en.filter(d => d.last_error), good = en.filter(d => !d.last_error && d.last_ok);
          toast(bad.length ? {text: good.length ? `Backed up to ${good.map(d => d.label).join(' and ')}` : 'Backup didn’t work', sub: bad.map(d => `${d.label}: ${d.last_error}`).join(' · '), err: !good.length, duration: 8000}
            : {text: 'Backup complete', sub: en.map(d => d.label).join(' + '), action: 'Show', onAction: () => reveal(en[0].last_path)});
          break; } }
      } catch(err){ toast({text: err.message, err: true}); }
      K.refreshStatus(); render(); };
    $('#bkPw').onclick = () => askPassword(false);
    $('#bkPwOff')?.addEventListener('click', async () => { if (!confirm('Remove the backup password? New backups will not be encrypted. Backups already made with the password still need it to open.')) return; await api('backup/password', {method:'POST', body: JSON.stringify({password: ''})}); toast({text:'Backup password removed. New backups are not encrypted.'}); render(); });
    $('#bkTransfer').onclick = () => saveTransfer();
    $('#bkFile').onchange = e => { const f = e.target.files[0]; e.target.value = ''; if (f) startRestore({file: f}); };
    const bindList = () => {
    $$('#bkAvail [data-restore-path]').forEach(b => b.onclick = () => startRestore({path: b.dataset.restorePath}));
    $$('#bkAvail [data-verify-path]').forEach(b => b.onclick = async () => {
      b.disabled = true; const t = toast({text: 'Verifying backup…', spinner: true, duration: 0});
      try { const r = await api('backup/verify', {method: 'POST', body: JSON.stringify({path: b.dataset.verifyPath})});
        if (r.ok) t.update({text: 'Backup verified — it can be restored', sub: `${plural(r.counts.ledgers, 'register')} · ${plural(r.counts.expenses, 'entry', 'entries')}${r.attachments ? ' · ' + plural(r.attachments, 'receipt') : ''}${r.encrypted ? ' · password OK' : ''}`, icon: 'check', duration: 7000});
        else t.update({text: r.needs_password ? 'This backup needs its password — use Restore… to open it' : 'This backup can’t be restored', sub: r.needs_password ? '' : r.error, err: true, icon: 'alert', duration: 9000}); }
      catch(e){ t.update({text: e.message, err: true, icon: 'alert', duration: 6000}); }
      b.disabled = false; });
    };
    api('backups').then(full => { const box = $('#bkAvail'); if (!box) return; box.innerHTML = B.availRows(full.backups || []); B.data = {...B.data, backups: full.backups}; bindList(); })
      .catch(e => { const box = $('#bkAvail'); if (box) box.innerHTML = srow('Backups could not be listed', esc(e.message)); });
    const open = new URLSearchParams(location.search).get('open');
    if (open){ history.replaceState({}, '', '?view=settings&section=backup'); startRestore({path: open}); }
  }
};
function askPassword(thenEncrypt){
  const sh = openSheet(`<form class="sheet" role="dialog" aria-modal="true" aria-labelledby="pwT"><div class="sheet-head"><h2 id="pwT">Backup Password</h2><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><p class="muted" style="margin:0">Used to encrypt backups for destinations you mark “Password-protect”. <b>Without this password those backups can’t be opened</b> — write it down somewhere safe.</p>
    <div class="field"><label for="pw1">Password (at least 6 characters)</label><input class="input" type="password" id="pw1" autocomplete="new-password"></div>
    <div class="field"><label for="pw2">Repeat password</label><input class="input" type="password" id="pw2" autocomplete="new-password"><div class="hint" id="pwErr"></div></div></div>
    <div class="sheet-foot"><span class="spacer"></span><button type="button" class="btn" data-close>Cancel</button><button class="btn primary">Save Password</button></div></form>`);
  $('#pw1', sh).focus();
  $('form', sh).onsubmit = async e => { e.preventDefault(); const a = $('#pw1', sh).value, b = $('#pw2', sh).value;
    if (a !== b){ $('#pwErr', sh).textContent = 'The passwords don’t match.'; return; }
    try { await api('backup/password', {method:'POST', body: JSON.stringify({password: a})}); closeSheet(); toast({text: 'Backup password saved'}); render(); }
    catch(err){ $('#pwErr', sh).textContent = err.message; } };
}
function saveTransfer(){
  const sh = openSheet(`<form class="sheet" role="dialog" aria-modal="true" aria-labelledby="trT"><div class="sheet-head"><h2 id="trT">Save Transfer File</h2><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><p class="muted" style="margin:0">One file with everything: registers, entries, vouchers, opening balances, categories, history, theme and report branding. Settings that belong to this computer (window, phone access, backup folders) aren’t included.</p>
    <label class="check"><input type="checkbox" id="trProt"> Protect with a password</label>
    <div class="field" id="trPwF" hidden><label for="trPw">Password for this file</label><input class="input" type="password" id="trPw" autocomplete="new-password"><div class="hint">Tell the other person the password separately (e.g. by phone).</div></div></div>
    <div class="sheet-foot"><span class="spacer"></span><button type="button" class="btn" data-close>Cancel</button><button class="btn primary">${I.down} Save to Downloads</button></div></form>`);
  $('#trProt', sh).onchange = e => { $('#trPwF', sh).hidden = !e.target.checked; if (e.target.checked) $('#trPw', sh).focus(); };
  $('form', sh).onsubmit = async e => { e.preventDefault(); const pw = $('#trProt', sh).checked ? $('#trPw', sh).value : '';
    if ($('#trProt', sh).checked && pw.length < 6){ toast({text:'Use a password of at least 6 characters', err: true}); return; }
    closeSheet(); const t = toast({text:'Saving transfer file…', spinner: true, duration: 0});
    try { const r = await api('backup/save', {method:'POST', body: JSON.stringify({transfer: true, password: pw || undefined})});
      t.update({text: r.encrypted ? 'Protected transfer file saved to Downloads' : 'Transfer file saved to Downloads', sub: r.name, action: 'Show', onAction: () => reveal(r.path), duration: 9000}); }
    catch(err){ t.update({text: err.message, err: true, icon: 'alert'}); } };
}

/* ---------- Restore / merge flow ---------- */
async function startRestore({file, path}){
  const t = toast({text:'Checking backup…', spinner: true, duration: 0});
  let res;
  try { res = file ? await upload('restore/inspect', file) : await api('restore/inspect-path', {method:'POST', body: JSON.stringify({path})}); t.remove(); }
  catch(e){ t.update({text: e.message, err: true, icon: 'alert', duration: 7000}); return; }
  if (res.needs_password) return unlockBackup(res);
  openRestoreSheet(res);
}
function unlockBackup(res){
  const sh = openSheet(`<form class="sheet" role="dialog" aria-modal="true" aria-labelledby="ulT"><div class="sheet-head"><h2 id="ulT">Password Needed</h2><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><p class="muted" style="margin:0">“${esc(res.file || 'This backup')}” is protected with a password.</p>
    <div class="field"><label for="ulPw">Password</label><input class="input" type="password" id="ulPw" autocomplete="off"><div class="hint" id="ulErr">${esc(res.error || '')}</div></div></div>
    <div class="sheet-foot"><span class="spacer"></span><button type="button" class="btn" data-close>Cancel</button><button class="btn primary" id="ulGo">Open</button></div></form>`);
  $('#ulPw', sh).focus();
  $('form', sh).onsubmit = async e => { e.preventDefault(); $('#ulGo', sh).disabled = true;
    try { const r = await api('restore/unlock', {method:'POST', body: JSON.stringify({token: res.token, password: $('#ulPw', sh).value})});
      if (r.needs_password){ $('#ulErr', sh).textContent = r.error || 'That password isn’t right.'; $('#ulPw', sh).select(); $('#ulGo', sh).disabled = false; res.token = r.token; return; }
      closeSheet(true); openRestoreSheet(r); }
    catch(err){ $('#ulErr', sh).textContent = err.message; $('#ulGo', sh).disabled = false; } };
}
K.startRestore = startRestore;
function openRestoreSheet(res){
  const inf = res.info, plan = res.plan, cur = res.current, safe = res.safe_mode;
  const c = plan ? plan.counts : {};
  let mode = safe ? 'replace' : 'merge';
  const regRows = (inf.registers || []).map(r => { const m = plan ? plan.registers.find(x => x.id === r.id) : null;
    const badge = !m ? '' : m.match === 'new' ? '<span class="tag plot">New</span>' : m.match === 'name' ? `<span class="tag">Matches “${esc(m.target_name)}”</span>` : m.match === 'deleted_here' ? '<span class="tag warn">Deleted here</span>' : '<span class="tag">Already here</span>';
    return `<div class="mini-row"><span>${esc(r.name)}</span><span class="faint">${plural(r.n, 'entry', 'entries')} · ${money(+r.opening + +r.total)}${r.first_date ? ' · ' + esc(fdateShort(r.first_date)) + ' – ' + esc(fdateShort(r.last_date)) : ''}</span>${badge}</div>`; }).join('');
  const FL = {date:'date', voucher:'voucher', description:'description', category:'category', subcategory:'subcategory', qty:'qty', rate:'rate', amount:'amount', direction:'type', note:'note', register:'register'};
  const show = (x, f) => f === 'amount' || f === 'rate' ? money(x[f]) : f === 'date' ? fdateShort(x[f]) : esc(x[f] ?? '');
  const conflictList = plan && plan.samples.conflict.length ? `<details class="conflicts" open><summary>${plural(c.conflict, 'entry was', 'entries were')} changed on both computers — choose which to keep</summary>
    <div class="cf-list">${plan.samples.conflict.map(x => `<div class="cf" data-cf="${esc(x.id)}"><div class="cf-t">${esc(x.mine.description)} <span class="faint">· ${(x.fields || []).map(f => FL[f] || f).join(', ')} differ</span></div>
      <div class="cf-opts"><label><input type="radio" name="cf-${esc(x.id)}" value="keep" checked> This computer: ${(x.fields || ['amount']).filter(f => f !== 'register').map(f => show(x.mine, f)).join(' · ')}</label>
      <label><input type="radio" name="cf-${esc(x.id)}" value="theirs"> Backup: ${(x.fields || ['amount']).filter(f => f !== 'register').map(f => show(x.theirs, f)).join(' · ')}</label></div></div>`).join('')}</div>
    ${c.conflict > plan.samples.conflict.length ? `<div class="faint" style="font-size:12px;margin-top:6px">Showing the first ${plan.samples.conflict.length}. The rest use the choice below.</div>` : ''}</details>` : '';
  const sheet = openSheet(`
  <div class="sheet wide" role="dialog" aria-modal="true" aria-labelledby="rsTitle">
    <div class="sheet-head"><div><h2 id="rsTitle">${safe ? 'Recover Your Data' : 'Restore or Transfer'}</h2><div class="muted" style="font-size:13px;margin-top:3px">${esc(inf.file || 'Backup')}</div></div><button class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body">
      <div class="info-card"><div><div class="lbl">This backup</div><div class="big">${plural(inf.counts.ledgers, 'register')} · ${plural(inf.counts.expenses, 'entry', 'entries')}</div>
        ${inf.attachments && inf.attachments.count ? `<div class="s">${plural(inf.attachments.count, 'attachment')}${inf.counts.documents ? ' including ' + plural(inf.counts.documents, 'supporting document') : ''} · verified</div>` : ''}
        <div class="s">${inf.computer ? 'From ' + esc(inf.computer) + ' · ' : ''}${esc(dt(inf.created_at))}${inf.app_version ? ' · Diwan-e-Hisaab ' + esc(inf.app_version) : ''}</div></div>
        ${cur ? `<div><div class="lbl">On this computer now</div><div class="big">${plural(cur.ledgers, 'register')} · ${plural(cur.expenses, 'entry', 'entries')}</div></div>` : ''}</div>
       <div class="reg-list">${regRows}</div>
       ${inf.construction_stock?.plots ? `<p class="hint">This backup includes linked construction stock for ${plural(inf.construction_stock.plots,'Plot')}. Merge keeps complete matching timelines together. ${inf.construction_stock.linked_bills ? 'Include payable bills and payment links below.' : ''}</p>` : ''}
      ${safe ? `<div class="notice warn">${I.alert}<div>Your current data can’t be opened, so this backup will <b>replace</b> it. The damaged file is kept aside, not deleted.</div></div>` : `
      <div class="mode-cards" role="radiogroup" aria-label="How to restore">
        <label class="mode-card"><input type="radio" name="rsMode" value="merge" checked><div><div class="t">Merge <span class="tag plot">Recommended</span></div>
          <div class="s">Adds what’s new from the backup. Nothing on this computer is removed.</div>
          <div class="counts">${!c.new && !plan.new_registers && !c.conflict && !c.duplicate && !c.deleted_here ? (plan.extras?.total ? '<b>All entries are already here.</b> ' : '<b>Everything in this backup is already here.</b> ') : ''}<b>${nf.format(c.new)}</b> new ${c.new === 1 ? 'entry' : 'entries'}${plan.new_registers ? ` · <b>${plan.new_registers}</b> new ${plan.new_registers === 1 ? 'register' : 'registers'}` : ''} · ${nf.format(c.same)} already here${c.duplicate ? ` · ${nf.format(c.duplicate)} possible ${c.duplicate === 1 ? 'duplicate' : 'duplicates'}` : ''}${c.conflict ? ` · ${nf.format(c.conflict)} changed on both` : ''}${c.deleted_here ? ` · ${nf.format(c.deleted_here)} deleted here` : ''}</div></div></label>
        <label class="mode-card"><input type="radio" name="rsMode" value="replace"><div><div class="t">Replace everything</div>
          <div class="s">This computer will match the backup exactly${cur ? ` — the current ${plural(cur.expenses, 'entry', 'entries')} are replaced` : ''}. Expense templates and payables are also replaced.</div></div></label>
      </div>
      <div id="rsMergeOpts" class="opts">
        ${c.duplicate ? `<label class="check"><input type="checkbox" id="rsDup"> Also add the ${plural(c.duplicate, 'possible duplicate')} <span class="faint">(same date, description and amount already here)</span></label>` : ''}
        ${c.deleted_here ? `<label class="check"><input type="checkbox" id="rsDel"> Bring back ${plural(c.deleted_here, 'entry', 'entries')} you deleted on this computer</label>` : ''}
        ${c.conflict ? `${conflictList}<div class="check-group"><span class="lbl">${c.conflict > plan.samples.conflict.length ? 'For the remaining changed entries' : 'Set all changed entries to'}</span><div class="seg" id="rsConf"><button type="button" data-v="keep" aria-pressed="true">Keep this computer’s</button><button type="button" data-v="theirs" aria-pressed="false">Use the backup’s</button></div></div>` : ''}
        ${plan && plan.attachments_new ? `<div class="faint" style="font-size:12.5px">${plural(plan.attachments_new, 'receipt')} from the backup will be attached to their entries.</div>` : ''}
        ${plan && plan.documents_new ? `<div class="faint">${plan.documents_new} supporting documents will be added to Project File.</div>` : ''}
        ${plan && plan.documents_if_restoring_projects ? `<div class="faint">${plan.documents_if_restoring_projects} supporting documents belong to deleted projects and return only if you choose to bring those projects back.</div>` : ''}
        ${plan && plan.document_conflicts ? `<div class="notice warn">${plan.document_conflicts} supporting-document records differ. This computer’s details will be kept; the original incoming records remain in the backup.</div>` : ''}
        ${plan && plan.categories_new ? `<div class="faint" style="font-size:12.5px">${plural(plan.categories_new, 'category', 'categories')} from the backup will be added to your lists.</div>` : ''}
        ${plan?.payables?.bills ? `<label class="check"><input type="checkbox" id="rsPayables"> Include ${plural(plan.payables.bills,'payable bill')} with ${plural(plan.payables.links,'payment link')} <span class="faint">(local changes are kept and unmatched bills stay in the backup)</span></label>` : ''}
        ${(plan?.accounting?.parties || plan?.accounting?.journals || plan?.accounting?.opening_balances) ? `<label class="check"><input type="checkbox" id="rsAccounting"> Include ${plural(plan.accounting.parties,'party')}, ${plural(plan.accounting.journals,'journal')} and ${plural(plan.accounting.opening_balances,'reviewed opening balance')} <span class="faint">(stable IDs; repeated restores never add the same event twice)</span></label>` : ''}
        ${plan?.receivables?.invoices ? `<label class="check"><input type="checkbox" id="rsReceivables"> Include ${plural(plan.receivables.invoices,'customer invoice')} with ${plural(plan.receivables.receipts,'receipt')} <span class="faint">(stable IDs; repeated restores never add the same event twice)</span></label>` : ''}
        ${plan?.credits?.credit_notes ? `<label class="check"><input type="checkbox" id="rsCredits"> Include ${plural(plan.credits.credit_notes,'credit note')} with ${plural(plan.credits.credit_allocations,'invoice allocation')} <span class="faint">(stable IDs; repeated restores never add the same event twice)</span></label>` : ''}
        ${plan?.cashbank?.cash_bank_transfers ? `<label class="check"><input type="checkbox" id="rsCashBank"> Include ${plural(plan.cashbank.cash_bank_accounts,'cash/bank account')} with ${plural(plan.cashbank.cash_bank_transfers,'transfer')} <span class="faint">(stable IDs; repeated restores never add the same event twice)</span></label>` : ''}
        ${plan?.bankrecon?.bank_statement_lines ? `<label class="check"><input type="checkbox" id="rsBankRecon"> Include ${plural(plan.bankrecon.bank_statement_lines,'bank statement line')} with ${plural(plan.bankrecon.bank_recon_matches,'reconciliation match')} <span class="faint">(stable IDs; repeated restores never add the same event twice)</span></label>` : ''}
        ${plan?.expense_templates?.new ? `<label class="check"><input type="checkbox" id="rsTemplates"> Add ${plural(plan.expense_templates.new,'expense template')} from the backup</label>` : ''}
        ${plan?.expense_templates?.conflicts?.length ? `<div class="notice warn">Same-name templates kept on this computer: ${esc(plan.expense_templates.conflicts.join(', '))}.</div>` : ''}
        ${plan?.expense_templates?.at_limit ? `<div class="faint">${plural(plan.expense_templates.at_limit,'expense template')} excluded by the 20-template limit.</div>` : ''}
        ${plan?.expense_templates?.unreadable ? '<div class="notice warn">Expense templates could not be read. They will be skipped during Merge.</div>' : ''}
        ${plan?.recurring?.new ? `<label class="check"><input type="checkbox" id="rsRecurring"> Add ${plural(plan.recurring.new,'recurring entry')} from the backup</label>` : ''}
        ${plan?.recurring?.conflicts?.length ? `<div class="notice warn">Same-name recurring entries kept on this computer: ${esc(plan.recurring.conflicts.join(', '))}.</div>` : ''}
        ${plan?.recurring?.at_limit ? `<div class="faint">${plural(plan.recurring.at_limit,'recurring entry')} excluded by the 20-entry limit.</div>` : ''}
        ${plan?.recurring?.unreadable ? '<div class="notice warn">Recurring entries could not be read. They will be skipped during Merge.</div>' : ''}
        ${plan?.purchase_groups?.new ? `<label class="check"><input type="checkbox" id="rsPurchaseGroups"> Add ${plural(plan.purchase_groups.new,'shared bill group')} from the backup <span class="faint">(stable group ID and exact items; local groups are kept)</span></label>` : ''}
        ${plan?.purchase_groups?.already_here ? `<div class="faint">Already here: ${plural(plan.purchase_groups.already_here,'shared bill group')}.</div>` : ''}
        ${plan?.purchase_groups?.conflicts?.length ? `<div class="faint">Different or unmatched: ${plural(plan.purchase_groups.conflicts.length,'shared bill group')}. Local details are kept.</div>` : ''}
        ${plan?.extras?.total ? `<label class="check"><input type="checkbox" id="rsExtras" checked> Add ${[['stock','stock item or movement','stock items or movements'],['payroll','payroll employee or payment','payroll employees or payments'],['funds','money-received row','money-received rows'],['project_estimate','project estimate','project estimates'],['estimates','customer estimate','customer estimates']].filter(([k]) => plan.extras[k].new).map(([k, one, many]) => plan.extras[k].new + ' ' + (plan.extras[k].new === 1 ? one : many)).join(', ')} from the backup <span class="faint">(only adds; nothing here is changed)</span></label>` : ''}
        ${plan?.extras?.project_estimate?.kept ? `<div class="faint">${plural(plan.extras.project_estimate.kept,'project estimate')} differ${plan.extras.project_estimate.kept === 1 ? 's' : ''} from this computer’s; this computer’s amount is kept.</div>` : ''}
        ${['stock','payroll','estimates','funds','project_estimate'].some(k => plan?.extras?.[k]?.unreadable) ? '<div class="notice warn">Some stock, payroll, money-received or estimate data in the backup could not be read. It will be skipped during Merge.</div>' : ''}
        ${inf.branding || inf.prefs ? `<label class="check"><input type="checkbox" id="rsSet"> Also use the backup’s theme and report branding</label>` : ''}
      </div>
      <label class="check danger-check" id="rsConfirmRow" hidden><input type="checkbox" id="rsConfirm"> I understand the current data on this computer will be replaced</label>`}
      <div class="faint" style="font-size:12.5px">${I.shield} A safety copy of your current data is saved first, so you can undo this.</div>
    </div>
    <div class="sheet-foot"><span class="spacer"></span><button class="btn" data-close>Cancel</button><button class="btn primary" id="rsGo">${safe ? 'Recover' : 'Merge'}</button></div>
  </div>`);
  let conf = 'keep';
  $('#rsConf', sheet)?.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; conf = b.dataset.v; $$('#rsConf button', sheet).forEach(x => x.setAttribute('aria-pressed', x === b));
    if (!(c.conflict > (plan?.samples.conflict.length || 0))) $$('.cf input[value="' + conf + '"]', sheet).forEach(r => r.checked = true); });
  $$('[name=rsMode]', sheet).forEach(r => r.onchange = () => { mode = r.value; $('#rsMergeOpts', sheet).hidden = mode !== 'merge'; $('#rsConfirmRow', sheet).hidden = mode !== 'replace'; $('#rsGo', sheet).textContent = mode === 'merge' ? 'Merge' : 'Replace'; $('#rsGo', sheet).classList.toggle('danger-fill', mode === 'replace'); });
  $('#rsGo', sheet).onclick = async e => {
    if (mode === 'replace' && !safe && !$('#rsConfirm', sheet).checked){ $('#rsConfirmRow', sheet).classList.add('shake'); setTimeout(() => $('#rsConfirmRow', sheet)?.classList.remove('shake'), 500); return; }
    const btn = e.currentTarget; btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> Working…';
    try {
      let conflicts = conf;
      if ($$('.cf', sheet).length){ conflicts = {}; $$('.cf', sheet).forEach(cf => { conflicts[cf.dataset.cf] = $('input:checked', cf).value; }); }
      const r = await api('restore/apply', {method:'POST', body: JSON.stringify({token: res.token, mode, conflicts, conflicts_default: conf, include_duplicates: !!$('#rsDup', sheet)?.checked, include_deleted: !!$('#rsDel', sheet)?.checked, include_expense_templates: !!$('#rsTemplates', sheet)?.checked, include_recurring: !!$('#rsRecurring', sheet)?.checked, include_purchase_groups: !!$('#rsPurchaseGroups', sheet)?.checked, include_extras: !!$('#rsExtras', sheet)?.checked, include_payables: !!$('#rsPayables', sheet)?.checked, include_accounting: !!$('#rsAccounting', sheet)?.checked, include_receivables: !!$('#rsReceivables', sheet)?.checked, include_credits: !!$('#rsCredits', sheet)?.checked, include_cashbank: !!$('#rsCashBank', sheet)?.checked, include_bankrecon: !!$('#rsBankRecon', sheet)?.checked, apply_settings: !!$('#rsSet', sheet)?.checked})});
      closeSheet(true); S.meta = {};
      if (K.accountingState) K.accountingState(true).catch(() => {});
      showRestoreDone(r);
    } catch(err){ btn.disabled = false; btn.textContent = mode === 'merge' ? 'Merge' : 'Replace'; toast({text: err.message, err: true, duration: 7000}); }
  };
}
function showRestoreDone(r){
  const txt = r.mode === 'merge' ? `${plural(r.added, 'entry', 'entries')} added${r.new_registers ? `, ${plural(r.new_registers, 'new register')}` : ''}${r.updated ? `, ${nf.format(r.updated)} updated` : ''}.` : r.counts ? `This computer now has ${plural(r.counts.ledgers, 'register')} and ${plural(r.counts.expenses, 'entry', 'entries')}.` : 'Your data has been recovered.';
  const rows = r.mode === 'merge' ? [['Added', r.added], ['Updated (you chose the backup’s version)', r.updated], ['Already here — skipped', r.skipped_same], ['Possible duplicates — skipped', r.skipped_duplicates], ['Deleted on this computer — skipped', r.skipped_deleted], ['Changed on both — kept this computer’s', r.conflicts_kept], ['New registers', r.new_registers], ['Categories added', r.categories_added], ['Receipts attached', r.attachments_added], ['Expense templates added', r.templates_added], ['Same-name templates kept', r.templates_conflicts], ['Templates at capacity — skipped', r.templates_at_limit], ['Recurring entries added', r.recurring_added], ['Same-name recurring entries kept', r.recurring_conflicts], ['Recurring entries at capacity — skipped', r.recurring_at_limit], ['Shared bill groups added', r.purchase_groups_added], ['Shared bill groups kept local', r.purchase_group_conflicts], ['Payable bills added', r.payables_added], ['Payable payment links added', r.payable_links_added], ['Payable bills already here', r.payables_already_here], ['Payable conflicts kept local', r.payables_conflicted], ['Payable bills skipped — unmatched register or payment', r.payables_unmatched], ['Customer invoices added', r.receivables_added], ['Customer receipts added', r.receivable_receipts_added], ['Customer invoices already here', r.receivables_already_here], ['Receivable conflicts kept local', r.receivables_conflicted], ['Receivable invoices skipped — unmatched register or receipt', r.receivables_unmatched], ['Credit notes added', r.credits_added], ['Credit allocations added', r.credit_allocations_added], ['Credit notes already here', r.credits_already_here], ['Credit conflicts kept local', r.credits_conflicted], ['Credit notes skipped — unmatched register or invoice', r.credits_unmatched], ['Cash/bank accounts added', r.cash_bank_accounts_added], ['Cash/bank transfers added', r.cash_bank_transfers_added], ['Cash/bank accounts already here', r.cash_bank_accounts_already_here], ['Cash/bank transfers already here', r.cash_bank_transfers_already_here], ['Cash/bank conflicts kept local', r.cash_bank_accounts_conflicted + r.cash_bank_transfers_conflicted], ['Cash/bank entries skipped — unmatched register or account', r.cash_bank_accounts_unmatched + r.cash_bank_transfers_unmatched], ['Bank statement lines added', r.bank_statement_lines_added], ['Bank reconciliation matches added', r.bank_recon_matches_added], ['Bank statement lines already here', r.bank_statement_lines_already_here], ['Bank reconciliation matches already here', r.bank_recon_matches_already_here], ['Bank reconciliation conflicts kept local', r.bank_statement_lines_conflicted + r.bank_recon_matches_conflicted], ['Bank reconciliation entries skipped — unmatched register, account or posting', r.bank_statement_lines_unmatched + r.bank_recon_matches_unmatched], ['Accounts added', r.accounts_added], ['Accounts already here', r.accounts_already_here], ['Parties added', r.parties_added], ['Parties already here', r.parties_already_here], ['Mappings added', r.mappings_added], ['Mappings already here', r.mappings_already_here], ['Journals added', r.journals_added], ['Journals already here', r.journals_already_here], ['Opening balances added', r.opening_balances_added], ['Opening balances already here', r.opening_balances_already_here], ['Advances added', r.advances_added], ['Advances already here', r.advances_already_here], ['Accounting conflicts kept local', (r.accounts_conflicted || 0)+(r.parties_conflicted || 0)+(r.mappings_conflicted || 0)+(r.journals_conflicted || 0)+(r.advances_conflicted || 0)+(r.opening_balances_conflicted || 0)]].filter(x => x[1]) : [];
  if (r.mode === 'merge' && r.purchase_groups_already_here) rows.push(['Shared bill groups already here', r.purchase_groups_already_here]);
  const sheet = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="rdTitle">
    <div class="sheet-body done"><div class="done-ic">${I.check}</div><h2 id="rdTitle">${r.mode === 'merge' ? 'Merge complete' : 'Restore complete'}</h2><p>${txt}</p>
    ${r.construction_added ? '<p>Linked construction records were restored together.</p>' : ''}
    ${rows.length ? `<div class="result-table">${rows.map(([k, v]) => `<div><span>${k}</span><b>${nf.format(v)}</b></div>`).join('')}</div>` : ''}
    <p class="faint" style="font-size:12.5px">Changed your mind? You can put everything back exactly as it was.</p></div>
    <div class="sheet-foot">${r.safety && !r.recovered ? `<button class="btn" id="rdUndo">Undo</button>` : ''}<span class="spacer"></span><button class="btn primary" id="rdDone">Done</button></div></div>`);
  $('#rdDone', sheet).onclick = () => { closeSheet(); K.boot(); };
  $('#rdUndo', sheet)?.addEventListener('click', async () => { try { await api('restore/undo', {method:'POST', body: JSON.stringify({path: r.safety})}); closeSheet(); toast({text:'Your previous data is back'}); K.boot(); } catch(e){ toast({text: e.message, err: true}); } });
}

/* ---------- Phone access ---------- */
// Away-from-home sync over the owner's own Tailscale network (2.8.4). Messages: docs/TAILSCALE_SYNC_DESIGN.md section 8.
const TS_REASON = {
  not_installed: 'Tailscale isn’t installed on this computer. Install it from tailscale.com, sign in, then turn this on again.',
  not_connected: 'Tailscale isn’t connected on this computer. Open Tailscale and sign in; Diwan-e-Hisaab will retry every minute.',
  mismatch: 'Diwan-e-Hisaab couldn’t confirm the Tailscale address. Restart Tailscale; Diwan-e-Hisaab will retry every minute.',
  exit_node: 'Tailscale is using an exit node; away-from-home sync is paused. Turn off the exit node on this computer.',
};
const tailscaleStatus = t => !t.enabled ? 'Off: phones sync only on the same Wi‑Fi.'
  : t.running ? `Ready at ${t.ip}:${t.port}. On each phone, scan a new pairing code once.`
  : t.reason === 'bind_error' ? `Away-from-home sync couldn’t start (${t.error || 'unknown error'}). Diwan-e-Hisaab will retry every minute.`
  : TS_REASON[t.reason] || TS_REASON.not_connected;
const tailscaleGroup = t => group('Away from home',
  srow('Sync away from home (Tailscale)', `<span id="tsStatus">${esc(tailscaleStatus(t))}</span>`, `<button class="switch" role="switch" id="tsSwitch" aria-checked="${!!t.enabled}" aria-label="Sync away from home (Tailscale)"></button>`) +
  (t.enabled && t.ip_changed ? `<div class="settings-row"><div class="notice warn" role="status" id="tsChanged">Your Tailscale address changed. Scan a new pairing code on each phone to sync away from home; Wi‑Fi sync still works.</div></div>` : '') +
  `<details class="settings-row trouble"><summary>Away-from-home sync not working?</summary><p>Away from home the phone needs the Tailscale app connected, and this computer must be on, awake and running Diwan-e-Hisaab. If it still fails, open Windows Security › Firewall › Allow an app and allow Diwan-e-Hisaab on Private networks.</p></details>`,
  'Use Scan pairing code, not PIN, to set up away-from-home sync. Phones paired before turning this on need one new scan.');
SECTION.phone = {
  async html(){
    if (REMOTE()) return group('This device', srow('Signed in', 'You’re using the Diwan-e-Hisaab data on the main computer over Wi‑Fi.', `<button class="btn sm" id="phOut">Sign Out</button>`));
    const s = await api('lan'); SECTION.phone.data = s;
    if (!s.enabled) return `
      <div class="card phone-intro"><div class="ph-art">${I.phone}</div><div><h3>Use Diwan-e-Hisaab on your phone</h3><p class="muted">Phones on the same Wi‑Fi can add and look up expenses in this computer’s books. A passcode keeps other devices out. Nothing goes to the internet.</p></div></div>
      ${group('Turn on phone access', `<div class="settings-row col"><div class="field" style="width:100%"><label for="phPass">Choose a passcode (at least 6 characters)</label>
        <div class="pass-row"><input class="input" type="password" id="phPass" autocomplete="new-password" minlength="6" placeholder="Passcode for your phones"><button class="btn primary" id="phOn">Turn On</button></div><div class="hint" id="phErr"></div></div></div>`,
        'Use only on a Wi‑Fi you trust, such as your home or office. Phone browser access isn’t encrypted, so anyone else on the same Wi‑Fi could take over a signed-in phone’s session. Don’t turn it on at cafés, hotels or other shared networks. Windows may ask once to allow Diwan-e-Hisaab on private networks — choose Allow.')}`;
    return `
      <div class="card phone-on">${s.qr ? `<div class="qr" aria-hidden="true">${s.qr}</div>` : ''}<div class="main">
        <div class="lbl">${s.running ? '<span class="dot-live"></span> Phone access is on' : 'Phone access is on, but not running'}</div>
        ${s.url ? `<div class="url">${esc(s.url)}</div><p class="muted">Scan the code with your phone’s camera, or type the address into the phone’s browser. Then enter your passcode. Tip: “Add to Home Screen” to open it like an app.</p>` : `<p class="danger">${esc(s.error || 'Not connected to a network.')}</p>`}
        <div class="actions"><button class="btn sm" id="phCopy" ${s.url ? '' : 'disabled'}>${I.copy} Copy Address</button><button class="btn sm" id="phPassChg">Change Passcode…</button><button class="btn sm danger" id="phOff">Turn Off</button></div></div></div>
      ${group('Connection', srow('Status', s.running ? `Listening on ${esc(s.url)}${s.ip_changed ? ' — this PC’s network address just changed; Diwan-e-Hisaab will switch to the new one within a minute' : ''}` : esc(s.error || 'Not running'), `<button class="btn sm" id="phTest" ${s.url ? '' : 'disabled'}>Test Connection</button>`) +
        `<details class="settings-row trouble"><summary>Phone can’t connect?</summary><ol>
          <li>Phone and computer must be on the <b>same Wi‑Fi</b> (not mobile data, not a “Guest” network — guest networks block devices from seeing each other).</li>
          <li>When Windows asked about Diwan-e-Hisaab and the firewall, it needs <b>Allow on private networks</b>. Fix: Windows Security › Firewall › Allow an app › Diwan-e-Hisaab › tick Private.</li>
          <li>Your Wi‑Fi should be set to <b>Private</b> in Windows (Settings › Network › Wi‑Fi › your network › Private network).</li>
          <li>If the computer’s address changed (after a restart of the router), scan the new QR code.</li>
          <li>This is local-network access only. It doesn’t sync to the cloud and doesn’t work over the internet.</li></ol></details>`,
        'Trusted Wi‑Fi only: phone browser access isn’t encrypted on the network. If you think someone else on this Wi‑Fi may have seen the traffic, click Turn Off to sign out every phone, or change the passcode. Sync with the Android app is encrypted separately.')}
      ${group('Signed-in devices', s.sessions.length ? s.sessions.slice().reverse().map(x => srow(esc(x.device), `Signed in ${esc(ago(x.created))} · last used ${esc(ago(x.last_seen))}`, `<button class="btn sm" data-revoke="${esc(x.id)}">Sign Out</button>`)).join('') : srow('No devices yet', 'Phones appear here after they sign in.'),
        `Phones can add, edit and export entries. Backups, restore, categories and settings can only be changed on this computer. Phones are signed out after ${s.session_days?.idle || 7} days without use (or ${s.session_days?.max || 30} days after sign-in).`)}
      ${group('Diwan-e-Hisaab Android app', (s.sync_devices || []).filter(d => !d.revoked_at).map(d => srow(esc(d.name), `Paired ${esc(ago(d.created))} · last sync ${esc(ago(d.last_seen))}${d.last_route === 'tailscale' ? ' over Tailscale' : d.last_route === 'wifi' ? ' on Wi‑Fi' : ''}${d.attention && d.attention.total ? ` · ${d.attention.total} not reaching this computer (listed on the Overview)` : ''}`,`<button class="btn sm" data-syedit="${esc(d.id)}" data-allowed="${!d.edit_register_entries}">${d.edit_register_entries ? "Disable register edits" : "Allow register edits"}</button> <button class="btn sm" data-syrevoke="${esc(d.id)}">Remove</button>`)).join('') + srow('Pair a phone', s.running ? 'Shows a one-time QR code to scan in the Android app.' : 'Turn on phone access first.', `<button class="btn sm" id="syPair" ${s.running ? '' : 'disabled'}>Pair Phone</button>`),
        'The Android app keeps a copy of your registers for offline use and can add new entries and receipts. Everything it sends is encrypted for this computer only. It cannot edit or delete existing entries.')}
      ${tailscaleGroup(s.tailscale || {})}`;
  },
  bind(){
    $('#phOut')?.addEventListener('click', async () => { await api('logout', {method:'POST'}).catch(() => {}); location.href = '/login'; });
    $('#phOn')?.addEventListener('click', async () => { const p = $('#phPass').value; try { await api('lan/enable', {method:'POST', body: JSON.stringify({passcode: p})}); toast({text:'Phone access is on'}); render(); } catch(e){ $('#phErr').textContent = e.message; $('#phPass').classList.add('invalid'); $('#phPass').focus(); } });
    $('#phPass')?.addEventListener('keydown', e => { if (e.key === 'Enter') $('#phOn').click(); });
    $('#phOff')?.addEventListener('click', async () => { await api('lan/disable', {method:'POST'}); toast({text:'Phone access is off. All phones were signed out.'}); render(); });
    $('#tsSwitch')?.addEventListener('click', async e => {
      const b = e.currentTarget, on = b.getAttribute('aria-checked') !== 'true';
      b.disabled = true; if (on) $('#tsStatus').textContent = 'Checking Tailscale…';
      try {
        const s = await api('lan/tailscale/' + (on ? 'enable' : 'disable'), {method:'POST'});
        toast({text: on ? tailscaleStatus(s.tailscale || {}) : 'Away-from-home sync is off. Phones still sync on the same Wi‑Fi.', err: on && !(s.tailscale || {}).running, duration: 8000});
      } catch (err) { toast({text: err.message, err: true}); }
      render();
    });
    $('#phCopy')?.addEventListener('click', async () => { try { await navigator.clipboard.writeText(SECTION.phone.data.url); toast({text:'Address copied'}); } catch(e){ toast({text: SECTION.phone.data.url}); } });
    $('#phPassChg')?.addEventListener('click', () => {
      const sh = openSheet(`<form class="sheet" role="dialog" aria-modal="true" aria-labelledby="pcT"><div class="sheet-head"><h2 id="pcT">Change Passcode</h2><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
        <div class="sheet-body"><div class="field"><label for="pcNew">New passcode</label><input class="input" type="password" id="pcNew" autocomplete="new-password"><div class="hint">All phones will need to sign in again.</div></div></div>
        <div class="sheet-foot"><span class="spacer"></span><button type="button" class="btn" data-close>Cancel</button><button class="btn primary">Change</button></div></form>`);
      $('#pcNew', sh).focus();
      $('form', sh).onsubmit = async e => { e.preventDefault(); try { await api('lan/passcode', {method:'POST', body: JSON.stringify({passcode: $('#pcNew', sh).value})}); closeSheet(); toast({text:'Passcode changed'}); render(); } catch(err){ toast({text: err.message, err: true}); } };
    });
    $('#phTest')?.addEventListener('click', async e => { const b = e.currentTarget; b.disabled = true; b.innerHTML = '<span class="spinner"></span> Testing…';
      const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 5000);
      try { await fetch(SECTION.phone.data.url + '/health', {mode: 'no-cors', signal: ctl.signal, cache: 'no-store'}); toast({text: 'Phone access is reachable on this network', sub: 'If a phone still can’t connect, see “Phone can’t connect?”'}); }
      catch(err){ toast({text: 'Not reachable at ' + SECTION.phone.data.url, sub: 'Check the Windows firewall (see tips below)', err: true, duration: 8000}); }
      clearTimeout(t); b.disabled = false; b.textContent = 'Test Connection'; });
    $('#syPair')?.addEventListener('click', async () => {
      let d; try { d = await api('lan/sync/pair', {method:'POST'}); } catch(e){ toast({text: e.message, err: true}); return; }
      const sh = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="syT"><div class="sheet-head"><h2 id="syT">Pair Phone</h2></div>
        <div class="sheet-body" style="text-align:center"><p class="muted" style="margin-top:0">On the phone open Diwan-e-Hisaab › Settings › Scan pairing code. Keep the whole QR code in the frame.</p>
        ${d.tailscale ? '<p class="muted" id="syTail">This code also sets up away-from-home sync over Tailscale.</p>' : ''}
        ${d.qr ? `<div class="qr-pair"><img src="${esc(d.qr)}" alt="Diwan-e-Hisaab phone pairing QR code"></div>` : '<p role="alert">The QR code could not be generated. Choose Use PIN below.</p>'}
        ${SECTION.phone.data?.tailscale?.enabled ? '<p class="faint" id="syPinTail">PIN pairing works on the same Wi‑Fi only and turns off away-from-home sync on that phone.</p>' : ''}
        <div id="syPinBox" hidden><p>Enter this six-digit PIN on the phone within two minutes.</p><p class="pair-match" id="syPinCode"></p></div>
        <div id="syConfirm" hidden><p>Compare this number with the one on the phone. Approve only if they match.</p><p class="pair-match" id="syMatch"></p><button type="button" class="btn" id="syReject">Reject</button> <button type="button" class="btn primary" id="syApprove">Approve phone</button></div>
        <p id="syStatus" class="muted" role="status"></p></div>
        <div class="sheet-foot"><button type="button" class="btn" id="syUsePin">Use PIN</button><span class="spacer"></span><button type="button" class="btn" data-close>Close</button></div></div>`);
      const post = (path, body) => api('lan/sync/' + path, {method:'POST', body: JSON.stringify(body || {})});
      const say = text => { $('#syStatus', sh).textContent = text; };
      const pinButton = $('#syUsePin', sh), approval = $('#syConfirm', sh);
      let timer, closed = false, requestId;
      async function poll() {
        let terminal = false;
        try {
          const r = await post('pin-status', {id:d.id});
          if (closed) return;
          approval.hidden = r.state !== 'confirm';
          if (r.state === 'confirm') {
            requestId = r.id; $('#syMatch', sh).textContent = r.match.slice(0,4) + ' ' + r.match.slice(4); say('');
          } else if (r.state === 'approved') say('Approved. Tap Connect on the phone.');
          else if (r.state === 'connected') { say('Phone connected.'); pinButton.disabled = true; terminal = true; }
          else if (r.state === 'expired' || r.state === 'locked') {
            say('The PIN expired or reached its attempt limit. You can still try the QR code or reopen Pair Phone for a new PIN.');
          } else if (r.state === 'closed') { say('Pairing ended. Close this window and choose Pair Phone to try again.'); terminal = true; }
        } catch (e) { if (!closed) say(e.message); }
        if (!closed && !terminal) timer = setTimeout(poll, 900);
      }
      sh._onClose = () => { closed = true; clearTimeout(timer); post('cancel', {id:d.id}).catch(() => {}).finally(render); };
      pinButton.onclick = async () => {
        pinButton.disabled = true;
        try {
          const r = await post('pin', {id:d.id}); $('#syPinBox', sh).hidden = false;
          $('#syPinCode', sh).textContent = r.code; say('');
        } catch (e) { say(e.message); pinButton.disabled = false; }
      };
      const decide = async approve => {
        approval.hidden = true;
        try { await post('pin-decide', {id: requestId, approve}); say(approve ? 'Approved. Tap Connect on the phone.' : 'Request rejected. The phone can try again.'); }
        catch (e) { say(e.message); }
      };
      $('#syReject', sh).onclick = () => decide(false);
      $('#syApprove', sh).onclick = () => decide(true);
      poll();
    });
    $$('[data-syedit]').forEach(b => b.onclick = async () => {
      const allowed = b.dataset.allowed === 'true';
      if (allowed && !confirm('Allow this phone to edit confirmed entries in your Windows registers?')) return;
      await api('lan/sync/register-edit', {method:'POST', body:JSON.stringify({id:b.dataset.syedit,allowed})});
      render();
    });
    $$('[data-syrevoke]').forEach(b => b.onclick = async () => { if (!confirm('Remove this phone? It will no longer be able to sync. Voucher numbers it was holding are released.')) return; await api('lan/sync/revoke', {method:'POST', body: JSON.stringify({id: b.dataset.syrevoke})}); toast({text:'Phone removed'}); render(); });
    $$('[data-revoke]').forEach(b => b.onclick = async () => { await api('lan/revoke', {method:'POST', body: JSON.stringify({id: b.dataset.revoke})}); toast({text:'Device signed out'}); render(); });
  }
};

/* ---------- Reports & branding ---------- */
SECTION.branding = {
  async html(){
    const b = await api('branding'); SECTION.branding.data = b;
    return `<form id="brForm" autocomplete="off">${group('Statement header',
      `<div class="settings-row col"><div class="form-grid" style="width:100%">
        <div class="field c3 m-full"><label for="brName">Business or your name</label><input class="input" id="brName" maxlength="120" value="${esc(b.name || '')}" placeholder="Shown at the top of PDF statements"></div>
        <div class="field c3 m-full"><label for="brDetails">Address, phone</label><input class="input" id="brDetails" maxlength="200" value="${esc(b.details || '')}" placeholder="Optional"></div>
        <div class="field c3 m-full"><label for="brPrep">Prepared by</label><input class="input" id="brPrep" maxlength="80" value="${esc(b.prepared_by || '')}" placeholder="Name under the signature line"></div>
        <div class="field c3 m-full"><label for="brAppr">Approved by</label><input class="input" id="brAppr" maxlength="80" value="${esc(b.approved_by || '')}" placeholder="Optional"></div>
        <div class="field c6"><label for="brHead">Line under the header <span class="faint">(optional)</span></label><input class="input" id="brHead" maxlength="200" value="${esc(b.header || '')}" placeholder="e.g. Private & confidential — prepared for the owner"></div>
        <div class="field c6"><label for="brFoot">Note at the end of statements</label><input class="input" id="brFoot" maxlength="300" value="${esc(b.footer || '')}" placeholder="e.g. All amounts verified against vouchers."></div>
      </div></div>` +
      srow('Logo', 'PNG or JPG, shown top-left on statements', `<div class="logo-box">${b.has_logo ? `<img src="/api/branding/logo?${Date.now()}" alt="Current logo">` : ''}<label class="btn sm file-btn">${b.has_logo ? 'Replace…' : 'Choose…'}<input type="file" id="brLogo" accept="image/png,image/jpeg"></label>${b.has_logo ? '<button type="button" class="btn sm" id="brNoLogo">Remove</button>' : ''}</div>`) +
      srow('Signature lines', 'Prepared by / Approved by at the end', `<button type="button" class="switch" role="switch" id="brSig" aria-checked="${b.signatures !== false}" aria-label="Signature lines"></button>`))}
      <div class="form-actions"><button type="button" class="btn" data-go="report">Preview a Statement</button><button class="btn primary">Save</button></div></form>
      <div class="group-foot">Branding appears on PDF statements only. Your Excel export keeps its original simple layout.</div>`;
  },
  bind(){
    $('#brSig').onclick = e => e.currentTarget.setAttribute('aria-checked', e.currentTarget.getAttribute('aria-checked') !== 'true');
    $('#brForm').onsubmit = async e => { e.preventDefault();
      try { await api('branding/set', {method:'POST', body: JSON.stringify({name: $('#brName').value, details: $('#brDetails').value, prepared_by: $('#brPrep').value, approved_by: $('#brAppr').value, footer: $('#brFoot').value, header: $('#brHead').value, signatures: $('#brSig').getAttribute('aria-checked') === 'true'})}); toast({text:'Branding saved'}); }
      catch(err){ toast({text: err.message, err: true}); } };
    $('#brLogo').onchange = e => { const f = e.target.files[0]; if (!f) return; if (f.size > 4e6){ toast({text:'Please choose an image under 4 MB', err: true}); return; }
      const rd = new FileReader(); rd.onload = async () => { try { await api('branding/set', {method:'POST', body: JSON.stringify({logo: rd.result})}); toast({text:'Logo saved'}); render(); } catch(err){ toast({text: err.message, err: true}); } }; rd.readAsDataURL(f); };
    $('#brNoLogo')?.addEventListener('click', async () => { await api('branding/set', {method:'POST', body: JSON.stringify({remove_logo: true})}); toast({text:'Logo removed'}); render(); });
  }
};

/* ---------- Data & history ---------- */
SECTION.data = {
  async html(){
    const samples = S.ledgers.filter(l => l.is_sample);
    return group('Bring in data',
        srow('Import from Excel or CSV', 'Your old registers — preview first, duplicates are skipped.', `<button class="btn sm" id="dtImport">${I.upload} Import…</button>`) +
        srow('Restore or transfer', 'From a Diwan-e-Hisaab backup file', `<button class="btn sm" data-go-sec="backup">Open</button>`))
      + group('Recover', srow('Recently deleted', `${plural(K.info.counts?.deleted || 0, 'item')} you can bring back`, `<button class="btn sm" data-go="deleted">View</button>`) +
        srow('Change history', 'Every addition, edit and deletion, with undo', `<button class="btn sm" data-go="history">View</button>`))
      + group('Sample data', samples.length ? srow('Sample registers are loaded', samples.map(s => esc(s.name)).join(', '), `<button class="btn sm danger" id="dtRmSample">Remove</button>`) : srow('Explore with sample data', 'Adds two clearly marked example registers you can remove any time.', `<button class="btn sm" id="dtSample">Add Samples</button>`))
      + (REMOTE() ? '' : group('Bills & receipts', srow('Attached files', '<span id="dtAttStats">…</span>', `<button class="btn sm" id="dtAttCheck">Check Receipts</button>`) + '<div id="dtAttRes"></div>',
          'Receipts are kept in the Attachments folder next to your data and are included in every backup and transfer file. Removed receipts can be restored for 30 days.'))
      + group('Where your data lives', srow('Database', esc(K.info.db), `<button class="btn sm" id="dtShow">Show in Folder</button>`), 'Your books stay on this computer. Nothing is sent to the internet.');
  },
  bind(){
    $('#dtImport').onclick = () => openImport({});
    $$('[data-go-sec]').forEach(b => b.onclick = () => { history.replaceState({}, '', '?view=settings&section=' + b.dataset.goSec); render(); });
    $('#dtSample')?.addEventListener('click', async () => { await api('sample/load', {method:'POST'}); await loadLedgers(); toast({text:'Sample registers added'}); go('dashboard'); });
    $('#dtRmSample')?.addEventListener('click', () => removeSamples());
    $('#dtShow').onclick = () => reveal(K.info.db);
    const sz = n => n < 1048576 ? Math.round(n / 1024) + ' KB' : (n / 1048576).toFixed(1) + ' MB';
    const run = async deep => {
      const r = await api('attachments/check' + (deep ? '?deep=1' : ''));
      const st = $('#dtAttStats'); if (!st) return;
      st.textContent = r.attachments ? `${plural(r.attachments, 'receipt')} · ${sz(r.stored_bytes)} on disk${r.files < r.attachments ? ' (identical files stored once)' : ''}` : 'No receipts attached yet';
      const box = $('#dtAttRes');
      if (!deep) return;
      box.innerHTML = r.problems.length ? srow(`${plural(r.problems.length, 'receipt file')} missing or damaged`, r.problems.slice(0, 4).map(p => esc(p.name) + ' — ' + p.problem).join('<br>') + '<br>Backups stop until this is fixed: restore the files from a backup (Restore › Merge brings them back), or remove these records.', `<button class="btn sm danger" id="dtAttForget">Remove Records…</button>`)
        : srow('All receipt files are present and verified', 'Every file matches its SHA-256 fingerprint.', `<span class="status ok">${I.check}</span>`);
      $('#dtAttForget')?.addEventListener('click', async e => {
        const b = e.currentTarget; if (!b.dataset.sure){ b.dataset.sure = '1'; b.textContent = 'Confirm — entries stay'; return; }
        const x = await api('attachments/forget', {method: 'POST', body: JSON.stringify({ids: r.problems.map(p => p.id)})}); toast({text: `${plural(x.removed, 'record')} removed`}); run(true); });
    };
    if ($('#dtAttCheck')){ run(false).catch(() => {}); $('#dtAttCheck').onclick = async () => { const b = $('#dtAttCheck'); b.disabled = true; try { await run(true); } catch(e){ toast({text: e.message, err: true}); } b.disabled = false; }; }
  }
};

/* ---------- Smart help (AI Phase A: no model, no download, nothing leaves this PC) ---------- */
SECTION.assist = {
  async html(){
    const a = (K.prefs && K.prefs.assist) || {};
    const sw = (key, label) => `<button class="switch" role="switch" data-assist-key="${key}" aria-checked="${a[key] !== false}" aria-label="${label}"></button>`;
    return group('While entering an expense',
        srow('Read receipt photos', 'When you add a receipt photo, its total, date, shop name and bill number are offered. You choose Use these.', sw('receipt', 'Read receipt photos')) +
        srow('Unusual amount warning', 'A note when an amount or rate is far from what you paid for the same item before (an extra or missing zero).', sw('amount', 'Unusual amount warning')) +
        srow('Understand the description', 'For “Cement 50 bags @1250”, quantity, rate and amount are offered with one click.', sw('parse', 'Understand the description')),
      'Works offline on this computer. Receipt reading uses the text recognition built into Windows; no AI model is downloaded and no data leaves this PC.');
  },
  bind(){
    $$('[data-assist-key]').forEach(b => b.onclick = async e => {
      const btn = e.currentTarget, key = btn.dataset.assistKey, next = btn.getAttribute('aria-checked') !== 'true';
      btn.disabled = true;
      try { K.prefs = await api('prefs/set', {method: 'POST', body: JSON.stringify({assist: {[key]: next}})}); K.info.prefs = K.prefs; btn.setAttribute('aria-checked', String(next)); }
      catch(err){ toast({text: err.message, err: true}); }
      btn.disabled = false;
    });
  }
};

/* ---------- AI assistant: model manager (AI Phase B) ---------- */
// One folder chosen once; existing copies are adopted after a fingerprint check; downloads only on click and they
// resume; nothing is deleted unless the owner says so. One status line, replaced in place (never two messages).
const gb = n => (n / 1073741824).toFixed(n >= 10 * 1073741824 ? 0 : 1);
const size = n => n >= 1073741824 ? gb(n) + ' GB' : Math.max(1, Math.round(n / 1048576)) + ' MB';
SECTION.ai = {
  timer: 0,
  async html(){
    const [d, cloud] = await Promise.all([api('ai/status'), api('saathi/cloud').catch(() => null)]);
    SECTION.ai.data = d; SECTION.ai.cloud = cloud;
    const hw = d.hardware, rec = d.recommended, models = d.items.filter(x => x.kind === 'model'), engine = d.items.find(x => x.kind === 'engine');
    const recName = rec === 'basic' ? 'Basic — no download (smart help only)' : (models.find(m => m.id === rec) || {}).name + ' model';
    const busy = d.job.state === 'running';
    const needEngine = engine.state === 'missing' || engine.state === 'partial';   // a model download brings the engine with it
    const stateText = x => busy && d.job.id === x.id ? {download: 'Downloading…', check: 'Checking…', speed: 'Testing speed…'}[d.job.kind] || 'Working…' : ({ready: 'Ready — checked', partial: `Paused at ${size(x.partial)} of ${size(x.size)}`, unchecked: 'A file is here — check it before use', folder_missing: 'Folder not found', no_folder: 'Choose the AI folder first', missing: 'Not downloaded'}[x.state] || x.state);
    const action = x => {
      if (busy && d.job.id === x.id) return `<button class="btn sm" data-ai-stop>Stop</button>`;
      if (x.state === 'ready') return `${x.kind === 'model' && engine.state === 'ready' ? `<button class="btn sm" data-ai-speed="${esc(x.id)}" ${busy ? 'disabled' : ''}>Test speed</button>` : ''}<button class="btn sm plain" data-ai-del="${esc(x.id)}" aria-label="Delete ${esc(x.name)}" ${busy ? 'disabled' : ''}>Delete…</button>`;
      if (x.state === 'unchecked') return `<button class="btn sm" data-ai-dl="${esc(x.id)}" ${busy ? 'disabled' : ''}>Check file</button>`;
      if (x.state === 'partial') return `<button class="btn sm primary" data-ai-dl="${esc(x.id)}" ${busy ? 'disabled' : ''}>Resume</button>`;
      if (x.state === 'missing') return `<button class="btn sm ${x.id === rec || x.kind === 'engine' ? 'primary' : ''}" data-ai-dl="${esc(x.id)}" ${busy ? 'disabled' : ''}>Download ${size(x.size + (x.kind === 'model' && needEngine ? engine.size : 0))}</button>`;
      return '';
    };
    const row = x => srow(`${esc(x.name)}${x.id === rec ? ' <span class="tag xs">Recommended</span>' : ''}`,
      `${x.model ? esc(x.model) + ' · ' : ''}${size(x.size)} · ${esc(x.license)} · <span data-ai-state="${esc(x.id)}">${esc(stateText(x))}</span>${x.min_ram_gb && hw.ram_total / 1073741824 + 0.5 < x.min_ram_gb ? ` · <span class="ai-warn">needs ${x.min_ram_gb} GB memory</span>` : ''}${x.about ? `<br><span class="faint">${esc(x.about)}</span>` : ''}`,
      `<span class="actions">${action(x)}</span>`);
    const sp = d.speed || {};
    return SECTION.ai.cloudHtml(cloud, busy) + SECTION.ai.serverHtml(d, busy) + group('This PC',
        srow('Memory', `${gb(hw.ram_total)} GB (${gb(hw.ram_free)} GB free right now)`) +
        srow('Processor', `${hw.threads} threads`) +
        srow('Recommended for this PC', esc(recName))) +
      group('AI folder',
        srow(d.folder ? esc(d.folder) : 'Not chosen yet',
          d.folder ? (d.folder_exists ? `${gb(d.folder_free)} GB free. Models stay here through updates and reinstalls.` : '<span class="ai-warn">This folder cannot be found (is the drive connected?). Connect it or choose the folder again — nothing is downloaded again by itself.</span>')
                   : `Suggested: ${esc(d.suggested_folder)} (the drive with the most free space). Choose once; it never changes by itself.`,
          `<span class="actions">${d.folder ? '' : `<button class="btn sm primary" data-ai-folder="suggested" ${busy ? 'disabled' : ''}>Use suggested</button>`}<button class="btn sm" data-ai-folder="new" ${busy ? 'disabled' : ''}>Choose folder…</button><button class="btn sm" data-ai-folder="existing" ${busy ? 'disabled' : ''}>Use existing folder…</button>${d.folder && d.folder_exists ? `<button class="btn sm" data-ai-folder="move" ${busy ? 'disabled' : ''}>Move…</button>` : ''}</span>`),
        'Already have the models (for example copied from another PC)? Choose “Use existing folder”: they are checked and used, not downloaded again.') +
      group('Engine and models', row(engine) + models.map(row).join(''),
        'Downloads start only when you click, can be stopped, and continue from where they stopped. Every file is checked against its published fingerprint before use.') +
      `<div class="ai-status" id="aiStatus" role="status" aria-live="polite">${SECTION.ai.statusHtml(d)}</div>` +
      (sp.model ? group('Speed test', srow(`${esc((models.find(m => m.id === sp.model) || {}).name || sp.model)}: ${esc(String(sp.tps))} words/sec`,
        sp.ok ? 'Fast enough on this PC. This model will be used for AI answers.' : `Too slow on this PC. ${sp.suggest === 'basic' ? 'Keep AI answers off; smart help still works.' : 'Try the ' + esc((models.find(m => m.id === sp.suggest) || {}).name || sp.suggest) + ' model.'}`)) : '');
  },
  cloudHtml(cloud, busy){
    if (!cloud) return '';
    const A = SECTION.ai;
    const providers = Object.entries(cloud.providers || {});
    const selProv = A.cloudDraftProv || cloud.provider || 'gemini';
    const defModel = (cloud.default_model || {})[selProv] || '';
    const found = (A.cloudModels && A.cloudModels.length) ? A.cloudModels : [];
    const curModel = cloud.model || defModel;
    const status = cloud.on
      ? `✓ Connected: <strong>${esc((cloud.providers || {})[cloud.provider] || cloud.provider)}</strong> · <strong>${esc(cloud.model || '')}</strong> (auto-ready)`
      : cloud.has_key
        ? `✓ Key saved for <strong>${esc((cloud.providers || {})[cloud.provider] || cloud.provider)}</strong> (protected on this PC). Click <strong>Auto-connect latest model</strong> to activate.`
        : 'Off. Paste a Gemini, Claude, ChatGPT, OpenRouter, or Groq key — the latest model will connect automatically.';
    const noteHtml = (A.cloudErr ? `<p class="hint" style="color:var(--danger);margin:6px 0 0" role="alert">${esc(A.cloudErr)}</p>` : '')
      + (A.cloudMsg && !A.cloudErr ? `<p class="hint" style="color:var(--success);margin:6px 0 0" role="status">${esc(A.cloudMsg)}</p>` : '');
    const modelOpts = found.length
      ? `<select class="input" id="aiCloudModel">${found.map(m => `<option value="${esc(m)}" ${m === (found.includes(curModel) ? curModel : found[0]) ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select>`
      : `<input class="input" id="aiCloudModel" value="${esc(curModel)}" placeholder="${esc(defModel || 'model name')}" autocomplete="off">`;
    return group('Cloud AI (API Key — Gemini, Claude, ChatGPT &amp; more)',
      `<div class="settings-row col"><p class="hint" style="margin:0 0 8px">${status}</p>
        <form id="aiCloudKeyForm" class="form-grid" style="width:100%">
          <label class="field c3">Provider<select class="input" id="aiCloudProv" name="provider">${providers.map(([v, n]) => `<option value="${esc(v)}" ${selProv === v ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select></label>
          <label class="field c3">API key<input class="input" id="aiCloudKey" name="key" type="password" autocomplete="off" placeholder="${cloud.has_key ? 'Saved (paste a new key to replace)' : 'Paste your API key here'}"></label>
          <div class="field c6" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <button type="submit" class="btn sm primary" id="aiCloudSaveBtn" ${busy ? 'disabled' : ''}>Save key</button>
            ${cloud.has_key ? `<button type="button" class="btn sm${cloud.on ? '' : ' primary'}" id="aiCloudAuto" ${busy ? 'disabled' : ''}>Auto-connect latest model</button>` : ''}
            ${cloud.on ? `<button type="button" class="btn sm" id="aiCloudOff" ${busy ? 'disabled' : ''}>Turn off</button>` : ''}
            ${cloud.has_key ? `<button type="button" class="btn sm plain" id="aiCloudForget" ${busy ? 'disabled' : ''}>Delete key</button>` : ''}
          </div>
        </form>
        ${cloud.has_key ? `<details class="ai-manual-models" style="width:100%;margin-top:8px"><summary class="faint" style="cursor:pointer;font-size:12.5px">Choose model manually (optional${found.length ? ` · ${found.length} available` : ''})</summary>
          <div class="pass-row" style="width:100%;margin-top:8px">${modelOpts}<button type="button" class="btn sm" id="aiCloudFind" ${busy ? 'disabled' : ''}>Find models</button><button type="button" class="btn sm primary" id="aiCloudUse" ${busy ? 'disabled' : ''}>Test and use</button></div></details>` : ''}
        ${noteHtml}
      </div>`,
      'Stored securely on this PC with Windows DPAPI (never shared or printed). Sent to the cloud: only the message or bill/parchi photo you choose to send, stage/item names, today’s date, draft lines, and your personal rules below. Never your database or full register.') +
    group('My Rules for AI (Mera Tareeqa)',
      `<div class="settings-row col">
        <div class="field" style="width:100%"><label for="aiOwnerRules">Write how you keep your hisaab (your own words, Roman Urdu or English)</label>
          <textarea class="input" id="aiOwnerRules" rows="4" maxlength="4000" placeholder="Example: Non-accountant simple Excel-style entries. One voucher number per date. Bowser standing Rs 3,500, refill Rs 2,000. Pouring includes labour + machine + diesel + haleem.">${esc(cloud.rules || '')}</textarea>
        </div>
        <div class="actions"><button type="button" class="btn sm primary" id="aiRulesSave">Save rules</button></div>
      </div>`,
      'Saved only on this PC. Books Assistant follows these rules whenever it reads your words or a handwritten bill/parchi photo.');
  },
  // The owner's own AI server (Ollama over Tailscale, 2026-12-04). Its address is checked as private on the PC side.
  serverHtml(d, busy){
    const A = SECTION.ai, srv = d.server || {}, ss = srv.speed || {};
    const found = A.found && A.found.models || [];
    const opts = found.length ? found : (srv.model ? [srv.model] : []);
    const pick = opts.includes(srv.model) ? srv.model : opts[0];
    const url = A.draftUrl != null ? A.draftUrl : (srv.url || '');
    const state = srv.on ? `In use: ${esc(srv.model)} · ${esc(String(ss.tps))} words/sec${ss.first_s >= 1 ? ` · first word after ${esc(String(ss.first_s))} s` : ''}`
      : ss.ok === false ? `<span class="ai-warn">Too slow (${esc(String(ss.tps))} words/sec), so it is not used. Try a smaller model on that computer.</span>`
      : 'Off. Click Test and use to turn it on again.';
    return group('Your own AI server (optional)',
      `<div class="settings-row col"><div class="field" style="width:100%"><label for="aiSrvUrl">Server address</label>
        <div class="pass-row"><input class="input" id="aiSrvUrl" autocomplete="off" spellcheck="false" maxlength="200" placeholder="computer-name:11434 or 100.x.x.x:11434" value="${esc(url)}"><button class="btn" id="aiSrvFind" ${busy ? 'disabled' : ''}>Find models</button></div></div>
        <div class="field" style="width:100%"><label for="aiSrvModel">Model</label>
        <div class="pass-row"><select class="input" id="aiSrvModel" ${opts.length ? '' : 'disabled'}>${opts.length ? opts.map(m => `<option value="${esc(m)}" ${m === pick ? 'selected' : ''}>${esc(m)}</option>`).join('') : '<option value="">Click Find models first</option>'}</select><button class="btn primary" id="aiSrvUse" ${busy || !opts.length ? 'disabled' : ''}>Test and use</button></div></div></div>` +
      (srv.url ? srow(esc(srv.url), state, srv.on ? `<span class="actions"><button class="btn sm" id="aiSrvOff" ${busy ? 'disabled' : ''}>Stop using</button></span>` : '', 'aiSrvState') : ''),
      'Ollama on another computer in your Tailscale network, or on this PC. While it is in use it answers instead of a model on this PC. It is sent your question and the matching parts of Diwan-e-Hisaab’s guide and your notes; for a question about your spending (“is mahine kharcha zyada kyun”), also the figures Ask shows for it. Only addresses on this PC, your own network or Tailscale are accepted.') +
      (srv.url ? SECTION.ai.teachHtml(d) : '');
  },
  // Teaching the AI server (2026-12-04): the owner's notes it reads, and the answers marked right or wrong.
  teachHtml(d){
    const k = d.knowledge || {}, f = d.feedback || {};
    const rated = (f.good || 0) + (f.wrong || 0);
    return group('Teach your AI server',
      srow('Your notes for the AI', `${k.notes ? `${k.notes} note${k.notes === 1 ? '' : 's'}` : 'No notes yet'}. Write what it should know (your mistri’s name, how you name heads…); it reads the notes that match each question, together with Diwan-e-Hisaab’s guide (${k.guide || 0} topics).`,
        '<span class="actions"><button class="btn sm" id="aiNotesOpen">Open notes</button></span>') +
      srow('Answers you rated', rated ? `${f.good || 0} right, ${f.wrong || 0} wrong${f.corrections ? ` (${f.corrections} with the right answer written in)` : ''}. Your right answers are shown to the AI for similar questions.` : 'None yet. Under each AI answer in Ask, choose Right or Wrong and write the right answer.',
        f.exists ? '<span class="actions"><button class="btn sm" id="aiFbShow">Show file</button></span>' : ''),
      'Notes and ratings stay in your Diwan-e-Hisaab data folder on this PC. They can later be used to train the model on the mistakes it makes.');
  },
  statusHtml(d){
    const j = d.job || {}, what = {download: 'Downloading', check: 'Checking files', move: 'Moving models', speed: 'Testing speed', server: 'Testing your AI server'}[j.kind] || 'Working';
    const name = (d.items.find(x => x.id === j.id) || {}).name || '';
    if (j.state === 'running') {
      const pct = j.total ? Math.min(100, Math.floor(j.done * 100 / j.total)) : 0;
      return `<div class="ai-job"><span>${what}${name ? ' ' + esc(name) : ''}${j.total ? ` — ${pct}% (${size(j.done)} of ${size(j.total)})` : '…'}</span><div class="progress"><i style="width:${pct}%"></i></div><button class="btn sm" data-ai-stop>Stop</button></div>`;
    }
    if (j.state === 'error') return `<div class="ai-job err"><span>${esc(j.error || 'Something went wrong.')}</span></div>`;
    if (j.state === 'stopped') return '<div class="ai-job"><span>Stopped. Downloads continue from where they stopped when you click Resume.</span></div>';
    if (d.server && d.server.on) return `<div class="ai-job" data-ai-next="ask"><span>Ready. Your AI server (${esc(d.server.model)}) answers in the Ask box after Enter: how-to questions like “advance kaise likhun”, everyday questions, and “why” questions about your spending.</span></div>`;
    const eng = d.items.find(x => x.kind === 'engine'), ready = d.items.filter(x => x.kind === 'model' && x.state === 'ready'), sp = d.speed || {};
    if (ready.length && eng && eng.state !== 'ready') return `<div class="ai-job" data-ai-next="engine"><span>One more step: download the AI engine (${size(eng.size)}) above. The ${esc(ready[0].name)} model needs it to answer.</span></div>`;
    if (ready.length && !sp.model) return `<div class="ai-job" data-ai-next="speed"><span>Next: click Test speed on the ${esc(ready[0].name)} model. AI answers start after a speed test passes.</span></div>`;
    if (sp.ok && d.active) return '<div class="ai-job" data-ai-next="ask"><span>Ready. Type a question like “advance kaise likhun” in the Ask box and press Enter.</span></div>';
    return '';
  },
  async poll(){
    clearTimeout(SECTION.ai.timer);
    const tick = async () => {
      if (!document.querySelector('#aiStatus')) return;              // left the page
      let d; try { d = await api('ai/status'); } catch(e){ return; }
      SECTION.ai.data = d;
      if (d.job.state === 'running') { $('#aiStatus').innerHTML = SECTION.ai.statusHtml(d); SECTION.ai.timer = setTimeout(tick, 700); }
      else render();                                                   // finished: redraw once with the new states
    };
    SECTION.ai.timer = setTimeout(tick, 400);
  },
  bind(){
    const A = SECTION.ai, d = A.data;
    const post = async (act, body) => { try { await api('ai/' + act, {method: 'POST', body: JSON.stringify(body || {})}); await render(); A.poll(); } catch(e){ toast({text: e.message, err: true}); } };
    const pick = async title => { try { return (await api('pick-folder', {method:'POST', body: JSON.stringify({title})})).path; } catch(e){ return null; } };
    const cProv = $('#aiCloudProv'), cForm = $('#aiCloudKeyForm');
    if (cProv) cProv.onchange = () => { A.cloudDraftProv = cProv.value; A.cloudModels = null; A.cloudErr = ''; A.cloudMsg = ''; const mi = $('#aiCloudModel'); if (mi && mi.tagName === 'INPUT') mi.value = (A.cloud?.default_model || {})[cProv.value] || ''; };
    const runAuto = async () => {
      try {
        const r = await api('saathi/cloud/auto', {method: 'POST', body: '{}'});
        A.cloud = r; A.cloudModels = r.models || []; A.cloudErr = '';
        A.cloudMsg = `✓ Connected automatically to latest model: ${r.model}`;
        toast({text: `Connected to ${r.model}`});
        await render();
      } catch(err){
        A.cloudMsg = '';
        A.cloudErr = 'Could not auto-connect: ' + err.message;
        try { const m = await api('saathi/cloud/models', {method: 'POST', body: '{}'}); A.cloudModels = m.models || []; } catch(e2){}
        toast({text: err.message, err: true});
        await render();
      }
    };
    if (cForm) cForm.onsubmit = async e => {
      e.preventDefault();
      const btn = $('#aiCloudSaveBtn');
      if (btn){ btn.disabled = true; btn.textContent = 'Saving & connecting latest model…'; }
      A.cloudErr = ''; A.cloudMsg = '';
      try {
        A.cloud = await api('saathi/cloud/key', {method: 'POST', body: JSON.stringify({provider: cProv.value, key: $('#aiCloudKey').value})});
        A.cloudDraftProv = A.cloud.provider; A.cloudModels = null;
        await runAuto();
      } catch(err){
        A.cloudErr = err.message;
        if (btn){ btn.disabled = false; btn.textContent = 'Save key'; }
        toast({text: err.message, err: true});
      }
    };
    const cAuto = $('#aiCloudAuto');
    if (cAuto) cAuto.onclick = async () => {
      cAuto.disabled = true; cAuto.textContent = 'Connecting latest model…';
      A.cloudErr = ''; A.cloudMsg = '';
      await runAuto();
    };
    const cFind = $('#aiCloudFind');
    if (cFind) cFind.onclick = async () => {
      cFind.disabled = true; cFind.textContent = 'Finding…';
      A.cloudErr = ''; A.cloudMsg = '';
      try { const r = await api('saathi/cloud/models', {method: 'POST', body: '{}'}); A.cloudModels = r.models || []; A.cloudMsg = `${A.cloudModels.length} available models loaded.`; await render(); }
      catch(err){ A.cloudErr = err.message; toast({text: err.message, err: true}); await render(); }
    };
    const cUse = $('#aiCloudUse');
    if (cUse) cUse.onclick = async () => {
      cUse.disabled = true; cUse.textContent = 'Testing…';
      A.cloudErr = ''; A.cloudMsg = '';
      try {
        A.cloud = await api('saathi/cloud/use', {method: 'POST', body: JSON.stringify({model: $('#aiCloudModel').value.trim()})});
        A.cloudMsg = `✓ Connected to ${A.cloud.model}`;
        toast({text: 'Cloud AI is tested and ready.'}); await render();
      } catch(err){ A.cloudErr = err.message; toast({text: err.message, err: true}); await render(); }
    };
    const cOff = $('#aiCloudOff');
    if (cOff) cOff.onclick = async () => { try { A.cloud = await api('saathi/cloud/off', {method: 'POST', body: '{}'}); A.cloudMsg = 'Cloud AI turned off.'; A.cloudErr = ''; await render(); } catch(err){ toast({text: err.message, err: true}); } };
    const cForget = $('#aiCloudForget');
    if (cForget) cForget.onclick = async () => {
      if (!confirm('Delete the saved Cloud AI API key from this PC?')) return;
      try { A.cloud = await api('saathi/cloud/forget', {method: 'POST', body: '{}'}); A.cloudModels = null; A.cloudDraftProv = null; A.cloudMsg = ''; A.cloudErr = ''; await render(); }
      catch(err){ toast({text: err.message, err: true}); }
    };
    const rSave = $('#aiRulesSave');
    if (rSave) rSave.onclick = async () => {
      try { A.cloud = await api('saathi/cloud/rules', {method: 'POST', body: JSON.stringify({rules: $('#aiOwnerRules').value})}); toast({text: 'Rules saved on this PC.'}); }
      catch(err){ toast({text: err.message, err: true}); }
    };
    $$('[data-ai-folder]').forEach(b => b.onclick = async () => {
      const mode = b.dataset.aiFolder;
      if (mode === 'suggested') return post('folder', {path: d.suggested_folder, mode: 'new'});
      const path = await pick({new: 'Choose the folder for KharchaBook AI models', existing: 'Choose the folder that already has the models', move: 'Choose the new folder for the models'}[mode]);
      if (path) post('folder', {path, mode});
    });
    $$('[data-ai-dl]').forEach(b => b.onclick = () => {
      const x = d.items.find(i => i.id === b.dataset.aiDl);
      const eng = d.items.find(i => i.kind === 'engine'), withEngine = x.kind === 'model' && (eng.state === 'missing' || eng.state === 'partial');
      if (x.state === 'missing' && !confirm(`Download ${x.name} (${size(x.size)})${withEngine ? ` and the AI engine it needs (${size(eng.size)})` : ''} into ${d.folder}? You can stop it and continue later.`)) return;
      post('download', {id: x.id});
    });
    $$('[data-ai-del]').forEach(b => b.onclick = () => { const x = d.items.find(i => i.id === b.dataset.aiDel); if (confirm(`Delete ${x.name} (${size(x.size)}) from ${d.folder}? You would need to download it again to use it.`)) post('delete', {id: x.id}); });
    $$('[data-ai-speed]').forEach(b => b.onclick = () => post('speed', {id: b.dataset.aiSpeed}));
    const urlIn = $('#aiSrvUrl'), find = $('#aiSrvFind');
    urlIn.oninput = () => { A.draftUrl = urlIn.value; };
    urlIn.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); find.click(); } };
    find.onclick = async () => {
      find.disabled = true; find.textContent = 'Finding…';
      try { A.found = await api('ai/server-models', {method: 'POST', body: JSON.stringify({url: urlIn.value})}); A.draftUrl = A.found.url; await render(); }
      catch(e){ toast({text: e.message, err: true}); find.disabled = false; find.textContent = 'Find models'; }
    };
    $('#aiSrvUse').onclick = () => post('server-use', {url: urlIn.value, model: $('#aiSrvModel').value});
    const off = $('#aiSrvOff'); if (off) off.onclick = () => post('server-off');
    const once = act => async () => { try { await api('ai/' + act, {method: 'POST', body: '{}'}); return true; } catch(e){ toast({text: e.message, err: true}); return false; } };
    const notes = $('#aiNotesOpen'); if (notes) notes.onclick = async () => { if (await once('notes-open')()) toast({text: 'Notes opened in Notepad', sub: 'Save the file; the AI reads it from the next question.'}); };
    const fb = $('#aiFbShow'); if (fb) fb.onclick = once('feedback-show');
    $('#aiStatus').addEventListener('click', e => { if (e.target.closest('[data-ai-stop]')) post('cancel'); });
    $$('.settings-group [data-ai-stop]').forEach(b => b.onclick = () => post('cancel'));
    if (d.job.state === 'running') A.poll();
  }
};

/* ---------- About & updates ---------- */
SECTION.about = {
  async html(){
    const u = REMOTE() ? {version: K.info.version} : await api('updates'); SECTION.about.data = u;
    return `<div class="card about"><span class="brand-mark lg" aria-hidden="true"></span><div><h3>Diwan-e-Hisaab</h3><div class="muted">Version ${esc(u.version)} · Private &amp; offline${u.schema ? ' · data format v' + u.schema : ''}</div></div></div>`
      + (REMOTE() ? '' : group('Updates', srow('Software updates', 'Check, download and install verified updates, or go back to the previous version.', `<button class="btn sm" data-go-sec="updates">Open</button>`) +
        (u.pre_update_backups?.length ? srow('Data from before the last update', esc(dt(u.pre_update_backups[0].modified)), `<button class="btn sm" data-restore-path="${esc(u.pre_update_backups[0].path)}">Restore…</button>`) : '')))
      + group('Credits', srow('Typeface', 'Inter — SIL Open Font License') + srow('Components', 'SQLite, openpyxl, ReportLab, Pillow, segno, cryptography'));
  },
  bind(){
    $$('[data-go-sec]').forEach(b => b.onclick = () => { history.replaceState({}, '', '?view=settings&section=' + b.dataset.goSec); render(); });
    $$('[data-restore-path]').forEach(b => b.onclick = () => startRestore({path: b.dataset.restorePath}));
  }
};

/* ---------- Categories ---------- */
SECTION.categories = {
  scope: 'plot',
  async html(){
    const sc = SECTION.categories.scope; const d = await api('categories?scope=' + sc); SECTION.categories.data = d;
    const row = (c, i, n, sub) => `<div class="cat-row ${c.active ? '' : 'off'} ${sub ? 'sub' : ''}" data-cid="${esc(c.id)}">
      ${sub ? '<span class="cat-sub-mark" aria-hidden="true">↳</span>' : `<span class="cat-move"><button class="icon-btn sm" data-up ${i === 0 ? 'disabled' : ''} aria-label="Move “${esc(c.name)}” up" title="Move up">${I.chevD.replace('M6 8l4 4 4-4','M6 12l4-4 4 4')}</button><button class="icon-btn sm" data-down ${i === n - 1 ? 'disabled' : ''} aria-label="Move “${esc(c.name)}” down" title="Move down">${I.chevD}</button></span>`}
      <button class="cat-name" data-rename title="Rename">${esc(c.name)}${c.active ? '' : ' <span class="tag xs">Off</span>'}</button>
      <span class="faint cat-count">${c.count ? plural(c.count, 'entry', 'entries') : 'Not used yet'}</span>
      ${!sub ? `<button class="btn plain sm" data-addsub>${I.plus} Sub</button>` : ''}
      <button class="switch sm" role="switch" data-active aria-checked="${!!c.active}" aria-label="“${esc(c.name)}” available for new entries"></button>
      ${!c.count && !(c.subs || []).length ? `<button class="icon-btn sm" data-del aria-label="Remove “${esc(c.name)}”" title="Remove">${I.trash}</button>` : '<span class="icon-sp"></span>'}
    </div>`;
    return `<div class="seg" id="ctScope" role="group" aria-label="Register type"><button type="button" data-v="plot" aria-pressed="${sc === 'plot'}">Plot / Project registers</button><button type="button" data-v="general" aria-pressed="${sc === 'general'}">General / Home registers</button></div>
    ${group('Categories', `<div class="cat-list">${d.categories.map((c, i) => row(c, i, d.categories.length) + (c.subs || []).map(sb => row(sb, 0, 1, true)).join('')).join('')}</div>
      <form class="settings-row" id="ctAdd"><input class="input" id="ctName" placeholder="New category name" maxlength="80" aria-label="New category name" style="flex:1;min-width:180px" value="${esc((SECTION.categories && SECTION.categories.pendingName) || '')}"><button class="btn sm primary">${I.plus} Add</button></form>`,
      'Turned-off categories disappear from the list when entering expenses, but past entries keep them. Renaming never changes past entries unless you choose to.')}
    ${group('Rules', srow('Fixed categories only', 'New entries must use a category from these lists. Turn off to allow typing a new category while entering (it’s added here automatically).',
      `<button class="switch" role="switch" id="ctFixed" aria-checked="${!!d.fixed}" aria-label="Fixed categories only"></button>`))}`;
  },
  bind(){
    const C = SECTION.categories, d = C.data;
    const find = id => { for (const c of d.categories){ if (c.id === id) return c; for (const sb of c.subs || []) if (sb.id === id) return {...sb, parent: c}; } };
    const reload = () => { S.meta = {}; render(); };
    $('#ctScope').addEventListener('click', e => { const b = e.target.closest('button'); if (b){ C.scope = b.dataset.v; render(); } });
    // Keep a name typed while the list re-renders (e.g. right after switching Plot/General).
    $('#ctName').oninput = e => { C.pendingName = e.target.value; };
    $('#ctAdd').onsubmit = async e => { e.preventDefault(); const n = $('#ctName').value.trim(); if (!n) return $('#ctName').focus();
      try { await api('categories/manage/add', {method:'POST', body: JSON.stringify({scope: C.scope, name: n})}); C.pendingName = ''; toast({text: `“${n}” added`}); reload(); setTimeout(() => $('#ctName')?.focus(), 50); } catch(err){ toast({text: err.message, err: true}); } };
    $('#ctFixed').onclick = async e => { const on = e.currentTarget.getAttribute('aria-checked') !== 'true';
      K.prefs = await api('prefs/set', {method:'POST', body: JSON.stringify({entry: {fixed_categories: on}})}); K.info.prefs = K.prefs; toast({text: on ? 'Only listed categories can be used' : 'New categories can be typed while entering'}); reload(); };
    $$('.cat-row').forEach(rw => { const c = find(rw.dataset.cid);
      $('[data-active]', rw).onclick = async () => { await api('categories/manage/' + c.id, {method:'PUT', body: JSON.stringify({active: !c.active})}); toast({text: c.active ? `“${c.name}” turned off — past entries keep it` : `“${c.name}” turned on`}); reload(); };
      $('[data-del]', rw)?.addEventListener('click', async () => { try { await api('categories/manage/' + c.id, {method:'DELETE'}); toast({text: `“${c.name}” removed`}); reload(); } catch(err){ toast({text: err.message, err: true}); } });
      const mv = async dir => { const ids = d.categories.map(x => x.id); const i = ids.indexOf(c.id); const j = i + dir; if (j < 0 || j >= ids.length) return; [ids[i], ids[j]] = [ids[j], ids[i]];
        await api('categories/manage/reorder', {method:'POST', body: JSON.stringify({scope: C.scope, ids})}); S.meta = {}; await render(); $(`.cat-row[data-cid="${CSS.escape(c.id)}"] [data-${dir < 0 ? 'up' : 'down'}]`)?.focus(); };
      $('[data-up]', rw)?.addEventListener('click', () => mv(-1)); $('[data-down]', rw)?.addEventListener('click', () => mv(1));
      $('[data-addsub]', rw)?.addEventListener('click', () => nameSheet(`New subcategory of ${c.name}`, '', async n => { await api('categories/manage/add', {method:'POST', body: JSON.stringify({scope: C.scope, name: n, parent_id: c.id})}); toast({text: `“${c.name} › ${n}” added`}); reload(); }));
      $('[data-rename]', rw).onclick = () => nameSheet(`Rename “${c.name}”`, c.name, async (n, upd) => {
        const r = await api('categories/manage/' + c.id, {method:'PUT', body: JSON.stringify({name: n, update_entries: upd})});
        toast({text: `Renamed to “${n}”`, sub: r.entries_updated ? `${plural(r.entries_updated, 'entry', 'entries')} updated` : 'Past entries unchanged', action: r.batch && r.entries_updated ? 'Undo' : null,
          onAction: async () => { await api(`batch/${r.batch}/undo`, {method:'POST'}); toast({text: 'Rename undone'}); reload(); }}); reload(); }, c.count);
    });
  }
};
function nameSheet(title, value, onSave, used){
  const sh = openSheet(`<form class="sheet" role="dialog" aria-modal="true" aria-labelledby="nmT"><div class="sheet-head"><h2 id="nmT">${esc(title)}</h2><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><div class="field"><label for="nmIn">Name</label><input class="input" id="nmIn" maxlength="80" value="${esc(value)}"></div>
    ${used ? `<label class="check"><input type="checkbox" id="nmUpd"> Also change the ${plural(used, 'past entry', 'past entries')} to the new name</label><div class="hint">Leave unticked to keep past entries exactly as they are. Either way you can undo.</div>` : ''}</div>
    <div class="sheet-foot"><span class="spacer"></span><button type="button" class="btn" data-close>Cancel</button><button class="btn primary">Save</button></div></form>`);
  const inp = $('#nmIn', sh); inp.focus(); inp.select();
  $('form', sh).onsubmit = async e => { e.preventDefault(); const n = inp.value.trim(); if (!n) return inp.focus();
    try { await onSave(n, !!$('#nmUpd', sh)?.checked); closeSheet(); } catch(err){ toast({text: err.message, err: true}); } };
}

/* ---------- Software updates ---------- */
SECTION.updates = {
  async html(){
    const u = await api('updates'); SECTION.updates.data = u; const st = u.status, cfg = u.config, rel = st.release;
    const srcSet = cfg.source === 'https' ? !!cfg.url : !!cfg.folder;
    const card = !srcSet ? `<span class="status">${I.down}</span><div class="main"><div class="t">Set where updates come from</div><div class="s">Open Advanced below and choose Use Official, a folder or an address.</div></div>`
      : st.state === 'checking' ? `<span class="status"><span class="spinner"></span></span><div class="main"><div class="t">Checking for updates…</div></div>`
      : st.state === 'available' ? `<span class="status ok">${I.down}</span><div class="main"><div class="t">Diwan-e-Hisaab ${esc(rel.version)} is available${rel.channel === 'beta' ? ' <span class="tag warn">Beta</span>' : ''}</div><div class="s">You have ${esc(u.version)}${rel.released ? ' · released ' + esc(fdate(rel.released)) : ''}</div></div><button class="btn primary" id="upDl">${I.down} Download</button>`
      : st.state === 'staging' ? `<span class="status"><span class="spinner"></span></span><div class="main"><div class="t">Downloading and verifying ${esc(rel.version)}…</div><div class="progress"><i style="width:${st.progress}%"></i></div></div>`
      : st.state === 'ready' ? `<span class="status ok">${I.check}</span><div class="main"><div class="t">${esc(rel.version)} is ready to install</div><div class="s">Verified: publisher signature and file fingerprint (SHA-256) match.${cfg.install_mode === 'auto' ? ' Auto install runs when no entry form is open.' : ''}</div></div><button class="btn primary" id="upInstall" ${u.can_install ? '' : 'disabled title="Only in the installed Windows app"'}>Install &amp; Restart…</button>`
      : st.state === 'error' ? `<span class="status warn">${I.alert}</span><div class="main"><div class="t">Couldn’t check for updates</div><div class="s">${esc(st.error)}</div></div><button class="btn" id="upCheck2">Try Again</button>`
      : st.state === 'uptodate' ? `<span class="status ok">${I.check}</span><div class="main"><div class="t">Diwan-e-Hisaab is up to date</div><div class="s">Version ${esc(u.version)} · checked ${esc(ago(st.checked_at))}</div></div>`
      : `<span class="status">${I.down}</span><div class="main"><div class="t">Version ${esc(u.version)}</div><div class="s">Not checked yet.</div></div>`;
    return `<div class="card backup-hero">${card}</div>
    ${rel && (st.state === 'available' || st.state === 'ready' || st.state === 'staging') && rel.notes ? `<div class="group-label">What’s new in ${esc(rel.version)}</div><div class="card notes">${esc(rel.notes).replace(/\n/g, '<br>')}</div>` : ''}
    ${group('Update settings',
      srow('Channel', 'Stable is recommended. Beta gets new versions earlier for testing.', `<div class="seg" id="upCh" role="group" aria-label="Update channel"><button type="button" data-v="stable" aria-pressed="${cfg.channel !== 'beta'}">Stable</button><button type="button" data-v="beta" aria-pressed="${cfg.channel === 'beta'}">Beta</button></div>`) +
      srow('Updates from', cfg.official ? 'Diwan-e-Hisaab official updates (signed)' : (srcSet ? 'Your own update folder or address (see Advanced below)' : 'Not set: open Advanced below'), '') +
      srow('Check automatically', '15 seconds after Diwan-e-Hisaab starts, then every minute while it runs (also in the tray). Works offline — it simply waits.', `<button class="switch" role="switch" id="upAuto" aria-checked="${cfg.auto_check !== false}" aria-label="Check automatically"></button>`) +
      srow('Download automatically', cfg.auto_check === false ? 'Turn on “Check automatically” first.' : (cfg.install_mode === 'auto' ? 'A new version is downloaded and verified in the background, then installed by itself (see below). Your data is backed up first.' : 'A new version is downloaded and verified in the background, so it is ready to install. Installing still waits for you, and your data is backed up first.'), `<button class="switch" role="switch" id="upAutoDl" aria-checked="${cfg.auto_check !== false && cfg.auto_download !== false}" aria-label="Download automatically" ${cfg.auto_check === false ? 'disabled' : ''}></button>`) +
      srow('Check interval', 'How often Diwan-e-Hisaab looks for a new version while it is open.', `<select class="input" id="upInterval" aria-label="Check interval" ${cfg.auto_check === false ? 'disabled' : ''}><option value="60" ${cfg.check_interval !== 3600 && cfg.check_interval !== 86400 ? 'selected' : ''}>Every minute (recommended)</option><option value="3600" ${cfg.check_interval === 3600 ? 'selected' : ''}>Every hour</option><option value="86400" ${cfg.check_interval === 86400 ? 'selected' : ''}>Every day</option></select>`) +
      srow('When an update is ready', 'Auto install (recommended): with the window closed it installs in the tray; with the window open it waits until no entry form is open. Your data is backed up and checked first, either way.', `<div class="seg" id="upMode" role="group" aria-label="When an update is ready"><button type="button" data-v="prompt" aria-pressed="${cfg.install_mode !== 'auto' && cfg.install_mode !== 'off'}">Ask me</button><button type="button" data-v="auto" aria-pressed="${cfg.install_mode === 'auto'}" ${cfg.auto_check === false || cfg.auto_download === false ? 'disabled title="Turn on Check and Download first"' : ''}>Auto install</button><button type="button" data-v="off" aria-pressed="${cfg.install_mode === 'off'}">Off</button></div>`) +
      `<div class="settings-row"><span class="spacer"></span><button class="btn" id="upCheck" ${srcSet ? '' : 'disabled'}>Check for Updates</button></div>`,
      'Only updates signed by the Diwan-e-Hisaab publisher are accepted, and only newer versions. Before installing, your data is backed up and checked; if anything goes wrong, Diwan-e-Hisaab re-opens on the current version.')}
    <details class="up-advanced" id="upAdvanced"><summary>Advanced</summary>${group('',
      srow('Get updates from', cfg.official ? 'Diwan-e-Hisaab official updates (signed)' : cfg.source === 'https' ? esc(cfg.url || 'Not set') : esc(cfg.folder || 'No folder chosen'), `<span class="actions"><button class="btn sm" id="upFolder">${cfg.source === 'https' ? 'Use a Folder…' : (cfg.folder ? 'Change…' : 'Choose Folder…')}</button><button class="btn sm" id="upUrl">Web Address…</button>${cfg.official ? '' : '<button class="btn sm" id="upOfficial">Use Official</button>'}</span>`),
      'Use a folder or another address only to update a PC without internet, for example from a USB drive. Updates from anywhere must still carry the Diwan-e-Hisaab publisher signature.')}</details>
     ${u.previous ? group('Go back', u.rollback_incompatible
       ? srow(`Previous version ${esc(u.previous)}`, 'This version cannot open the new data format. Your pre-upgrade backup is saved in Safety.')
       : srow(`Go back to version ${esc(u.previous)}`, 'If something doesn’t feel right after an update. Your data stays as it is now.', `<button class="btn sm" id="abRollback">Go Back…</button>`)) : ''}`;
  },
  bind(){
    const U = SECTION.updates, u = U.data;
    clearTimeout(U._timer); U._timer = 0;
    const cfg = async patch => { try { await api('updates/config', {method:'PUT', body: JSON.stringify(patch)}); render(); } catch(e){ toast({text: e.message, err: true}); } };
    const check = async e => {
      const btn = e && e.currentTarget;
      if (btn){ btn.disabled = true; btn.classList.add('busy'); }
      try { await api('updates/check?async=1', {method:'POST'}); render(); }
      catch(err){ if (btn){ btn.disabled = false; btn.classList.remove('busy'); } toast({text: err.message, err: true}); }
    };
    $('#upCheck')?.addEventListener('click', check); $('#upCheck2')?.addEventListener('click', check);
    $('#upCh').addEventListener('click', e => { const b = e.target.closest('button'); if (b) cfg({channel: b.dataset.v}); });
    $('#upAuto').onclick = e => cfg({auto_check: e.currentTarget.getAttribute('aria-checked') !== 'true'});
    $('#upAutoDl').onclick = e => cfg({auto_download: e.currentTarget.getAttribute('aria-checked') !== 'true'});
    $('#upInterval')?.addEventListener('change', e => cfg({check_interval: Number(e.currentTarget.value)}));
    $('#upMode')?.addEventListener('click', e => { const b = e.target.closest('button'); if (b && !b.disabled) cfg({install_mode: b.dataset.v}); });
    $('#upFolder').onclick = async () => { let p = null; try { p = (await api('pick-folder', {method:'POST', body: JSON.stringify({title: 'Choose the Diwan-e-Hisaab update folder'})})).path; } catch(e){}
      if (p === null && K.info.platform !== 'nt') p = prompt('Update folder (full path):', u.config.folder || ''); if (p) cfg({source: 'folder', folder: p}); };
    if ($('#upOfficial')) $('#upOfficial').onclick = async () => { await api('updates/config', {method:'PUT', body: JSON.stringify({official: true})}); render(); };
    $('#upUrl').onclick = () => nameSheet('Update web address (HTTPS)', u.config.url || 'https://', async v => { await api('updates/config', {method:'PUT', body: JSON.stringify({source: 'https', url: v})}); render(); });
    const pollUpdates = (delay = 800) => {
      clearTimeout(U._timer);
      U._timer = setTimeout(async () => {
        if (route().view !== 'settings' || $('#secBody')?.dataset.current !== 'updates') return;
        try {
          const x = await api('updates');
          if (x.status.state !== u.status.state){ render(); return; }
          if (x.status.state === 'staging'){
            const bar = $('.progress i'); if (bar) bar.style.width = x.status.progress + '%';
          }
          if (x.status.state === 'checking' || x.status.state === 'staging') pollUpdates(800);
        } catch(e){ pollUpdates(1500); }
      }, delay);
    };
    $('#upDl')?.addEventListener('click', async () => {
      try { await api('updates/download', {method:'POST'}); render(); }
      catch(err){ toast({text: err.message, err: true}); }
    });
    $('#upInstall')?.addEventListener('click', () => {
      const v = u.status.release.version;
      const sh = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="inT"><div class="sheet-head"><h2 id="inT">Install Diwan-e-Hisaab ${esc(v)}?</h2><button class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
        <div class="sheet-body"><ol class="steps"><li>Your data is backed up and checked.</li><li>Diwan-e-Hisaab closes (phones are disconnected for a moment).</li><li>The verified installer runs.</li><li>Diwan-e-Hisaab opens again — on ${esc(v)}, or on ${esc(u.version)} if anything went wrong.</li></ol></div>
        <div class="sheet-foot"><span class="spacer"></span><button class="btn" data-close>Not Now</button><button class="btn primary" id="inGo">Install &amp; Restart</button></div></div>`);
      $('#inGo', sh).onclick = async () => { $('#inGo', sh).disabled = true;
        try { await api('updates/install', {method:'POST'}); document.body.innerHTML = '<div class="empty" style="height:100vh;justify-content:center"><span class="spinner"></span><h3>Installing the update…</h3><p>Diwan-e-Hisaab will open again in a moment.</p></div>'; }
        catch(e){ $('#inGo', sh).disabled = false; toast({text: e.message, err: true}); } };
    });
    $('#abRollback')?.addEventListener('click', () => {
      const v = u.previous;
      const sh = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="rbT"><div class="sheet-head"><h2 id="rbT">Go back to ${esc(v)}?</h2><button class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
        <div class="sheet-body"><p>Diwan-e-Hisaab will close, switch to version ${esc(v)} and open again. Your registers and entries stay exactly as they are now.</p></div>
        <div class="sheet-foot"><span class="spacer"></span><button class="btn" data-close>Cancel</button><button class="btn primary" id="rbGo">Go Back</button></div></div>`);
      $('#rbGo', sh).onclick = async () => { try { await api('rollback', {method:'POST'}); document.body.innerHTML = '<div class="empty" style="height:100vh;justify-content:center"><h3>Switching versions…</h3><p>Diwan-e-Hisaab will open again in a moment.</p></div>'; } catch(e){ toast({text: e.message, err: true}); } };
    });
    if (u.status.state === 'checking' || u.status.state === 'staging') pollUpdates(800);
  }
};

async function removeSamples(){
  const sh = openSheet(`<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="smT"><div class="sheet-head"><h2 id="smT">Remove sample data?</h2><button class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body"><p>The sample registers and their entries will be removed. You can bring them back from Recently Deleted.</p></div>
    <div class="sheet-foot"><span class="spacer"></span><button class="btn" data-close>Cancel</button><button class="btn primary" id="smGo">Remove</button></div></div>`);
  $('#smGo', sh).onclick = async () => { await api('sample/remove', {method:'POST'}); closeSheet(); await loadLedgers(); toast({text:'Sample data removed'}); go('dashboard'); };
}
K.removeSamples = removeSamples;

/* =====================================================================
   Onboarding, sample banner, recovery
   ===================================================================== */
K.onboarding = () => `
  <div class="welcome">
    <span class="brand-mark xl" aria-hidden="true"></span>
    <h1 class="title">Welcome to Diwan-e-Hisaab</h1>
    <p class="subtitle">A calm, private book for your plots, projects and home expenses. Everything stays on this computer.</p>
    <div class="welcome-grid">
      <button class="card welcome-card" data-action="new-register"><span class="avatar plot">${I.book}</span><b>Start a new register</b><span>For a plot, a project or your household.</span></button>
      <button class="card welcome-card" data-action="import-excel"><span class="avatar">${I.table}</span><b>Import from Excel</b><span>Bring in your existing register sheets.</span></button>
      <label class="card welcome-card file-btn"><span class="avatar">${I.shield}</span><b>Restore or transfer</b><span>From a Diwan-e-Hisaab backup or another PC.</span><input type="file" id="wcFile" accept=".kbackup,.sqlite3,.db"></label>
    </div>
    <button class="btn plain" data-action="load-sample">Just looking? Explore with sample data</button>
  </div>`;
K.bindOnboarding = () => { $('#wcFile')?.addEventListener('change', e => { const f = e.target.files[0]; e.target.value = ''; if (f) startRestore({file: f}); }); };
K.sampleBanner = samples => {
  if (!samples || !samples.length) return '';
  const suspected = samples.some(s => s.kind === 2);
  const title = suspected ? 'Sample data may be real records' : 'Sample data — not your records';
  const detail = suspected
    ? `<b>Are these your real records?</b> ${samples.map(s => esc(s.name)).join(' and ')} match the example data that came with an earlier version of Diwan-e-Hisaab.`
    : `<b>You’re exploring sample data.</b> It isn’t part of your records and is marked “Sample” in statements.`;
  const actions = suspected
    ? `<button class="btn sm" data-action="keep-samples">Yes, Keep Them</button><button class="btn sm" data-action="remove-samples">Remove</button>`
    : `<button class="btn sm" data-action="remove-samples">Remove Sample Data</button>`;
  return `<details class="banner qp-sample-compact"><summary>${I.info}<span>${esc(title)}</span><span class="qp-sample-more">Details</span></summary><div class="main">${detail}</div>${actions}</details>`;
};
K.recovery = async () => {
  let b = {backups: []}; try { b = await api('backups'); } catch(e){}
  return `<div class="welcome"><div class="done-ic warn">${I.alert}</div><h1 class="title">Diwan-e-Hisaab couldn’t open your data</h1>
    <p class="subtitle">${esc(K.info.safe_mode || '')}</p><p class="muted">Nothing has been deleted. Restore your most recent backup below — the damaged file is kept aside.</p>
    <div class="card" style="width:min(640px,100%);text-align:left">${b.backups.length ? b.backups.slice(0, 8).map(x => srow(esc(dt(x.modified)), `${x.kind === 'safety' ? 'Safety copy' : 'Backup'}${x.entries != null ? ' · ' + plural(x.entries, 'entry', 'entries') : ''}`, `<button class="btn sm primary" data-restore-path="${esc(x.path)}">Restore</button>`)).join('') : srow('No backups found here', 'Choose a backup file instead.')}
    <div class="settings-row"><label class="btn file-btn">${I.upload} Choose Backup File…<input type="file" id="rcFile" accept=".kbackup,.sqlite3,.db"></label></div></div></div>`;
};
K.bindRecovery = () => { $$('[data-restore-path]').forEach(b => b.onclick = () => startRestore({path: b.dataset.restorePath})); $('#rcFile')?.addEventListener('change', e => { const f = e.target.files[0]; if (f) startRestore({file: f}); }); };

/* =====================================================================
   History & recently deleted
   ===================================================================== */
const ACT = {create: ['Added', I.plus, ''], update: ['Changed', I.pencil, ''], delete: ['Deleted', I.trash, 'danger'], restore: ['Restored', I.check, 'ok'], import: ['Imported', I.upload, '']};
const SRC = {desktop: '', phone: 'Phone', import: 'Import', restore: 'Restore'};
async function viewHistory(r){
  const d = await api('history' + (r.id ? '?ledger=' + encodeURIComponent(r.id) : ''));
  const L = r.id ? findLedger(r.id) : null;
  S.histItems = d.items;
  return `<div class="page-head"><div>${L ? `<button class="crumb" data-ledger="${esc(L.id)}">${I.chevL}${esc(L.name)}</button>` : ''}<h1 class="title">Change History</h1><div class="subtitle">Every addition, edit and deletion${L ? ' in this register' : ''}. Nothing here is ever lost.</div></div>
    <div class="actions"><button class="btn" data-go="deleted">${I.trash} Recently Deleted</button></div></div>
    <section class="card">${d.items.length ? historyList(d.items) : emptyState(I.clock, 'No changes yet', 'Changes appear here as you work.')}</section>`;
}
function historyList(items){
  let day = '', out = '';
  for (const h of items){
    const dd = h.at.slice(0, 10);
    if (dd !== day){ day = dd; out += `<div class="day-label">${dd === today() ? 'Today' : fdate(dd)}</div>`; }
    const [verb, ic, cls] = ACT[h.action] || ['', I.info, ''];
    const can = (h.action === 'delete') || (h.action === 'update') || (h.action === 'import' && h.batch && h.entity === 'excel') || (h.action === 'bulk-delete' && h.batch);
    out += `<div class="row hist"><div class="avatar ${cls}">${ic}</div><div class="main"><div class="t">${esc(h.summary)}</div><div class="s">${verb} ${h.entity === 'ledger' ? 'register' : h.entity === 'expense' ? 'entry' : ''} · ${h.at.slice(11, 16)}${h.source?.startsWith('phone:') ? ' · Phone ' + esc(h.source.slice(6,14)) : SRC[h.source] ? ' · ' + SRC[h.source] : ''}</div></div>
      ${can ? `<button class="btn sm" data-hist="${h.id}" data-kind="${h.action}" ${h.batch ? `data-batch="${esc(h.batch)}"` : ''} data-entity="${h.entity}">${h.action === 'bulk-delete' ? 'Undo Bulk Delete' : h.action === 'delete' ? 'Restore' : h.action === 'update' ? 'Revert' : 'Undo Import'}</button>` : ''}</div>`;
  }
  return `<div class="list">${out}</div>`;
}
viewHistory.after = () => bindHistoryButtons();
function bindHistoryButtons(){
  $$('[data-hist]').forEach(b => b.onclick = async () => {
    try {
      if (b.dataset.kind === 'bulk-delete'){const r=await api(`batch/${b.dataset.batch}/undo`,{method:'POST'});toast({text:`${r.removed} entries restored`});}
      else if (b.dataset.kind === 'import'){ const r = await api(`batch/${b.dataset.batch}/undo`, {method:'POST'}); toast({text: `${plural(r.removed, 'imported entry', 'imported entries')} removed`}); }
      else { const r = await api(`history/${b.dataset.hist}/restore`, {method:'POST'}); toast({text: b.dataset.kind === 'delete' ? 'Restored' : 'Change reverted', action: r.ledger_id ? 'Open' : null, onAction: () => { S.highlight = r.id; go('ledger', r.ledger_id); }}); }
      S.meta = {}; await loadLedgers(); K.refreshStatus(); render();
    } catch(e){ toast({text: e.message, err: true}); }
  });
}
K.views.history = viewHistory;

async function viewDeleted(){
  const d = await api('deleted');
  return `<div class="page-head"><div><h1 class="title">Recently Deleted</h1><div class="subtitle">Deleted entries and registers can be brought back with everything they contained.</div></div>
    <div class="actions"><button class="btn" data-go="history">${I.clock} Change History</button></div></div>
    <section class="card">${d.items.length ? `<div class="list">${d.items.map(x => `
      <div class="row"><div class="avatar ${x.entity === 'ledger' ? 'plot' : ''}">${x.entity === 'ledger' ? I.book : I.trash}</div>
        <div class="main"><div class="t">${esc(x.summary)}</div><div class="s">${x.entity === 'ledger' ? `Register with ${plural(x.count, 'entry', 'entries')}` : `${esc(x.ledger_name)}${x.date ? ' · ' + fdate(x.date) : ''}`} · deleted ${esc(ago(x.at))}${x.ledger_missing ? ' · restore its register first' : ''}</div></div>
        <button class="btn sm" data-hist="${x.id}" data-kind="delete" ${x.ledger_missing ? 'disabled' : ''}>Restore</button></div>`).join('')}</div>` : emptyState(I.trash, 'Nothing deleted', 'When you delete an entry or register, it waits here so you can bring it back.')}</section>`;
}
viewDeleted.after = () => bindHistoryButtons();
K.views.deleted = viewDeleted;

/* =====================================================================
   Multi-line voucher
   ===================================================================== */
async function openVoucher({ledgerId} = {}){
  if (!S.ledgers.length) await loadLedgers();
  if (!S.ledgers.length){ K.openRegister(); return; }
  const r = route();
  let lid = ledgerId || (r.view === 'ledger' ? r.id : null) || defaultLedgerId();
  if (!findLedger(lid)) lid = S.ledgers[0].id;
  const sheet = openSheet(`
  <form class="sheet wide" id="vcForm" novalidate autocomplete="off" role="dialog" aria-modal="true" aria-labelledby="vcTitle">
    <div class="sheet-head"><div><h2 id="vcTitle">New Voucher</h2><div class="muted" style="font-size:13px;margin-top:3px">Several items under one voucher number · in <span class="reg-pick"><span id="vcLedName"></span>${I.chevD}<select id="vcLedger" aria-label="Register">${S.ledgers.map(l => `<option value="${esc(l.id)}" ${l.id === lid ? 'selected' : ''}>${esc(l.name)}</option>`).join('')}</select></span></div></div>
      <button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body">
      <div class="form-grid"><div class="field c2"><label for="vcDate">Date</label><input class="input" type="date" id="vcDate" value="${esc(K.defaultDate())}"></div>
        <div class="field c2"><label for="vcNo">Voucher no.</label><input class="input" id="vcNo" maxlength="60"></div><div class="c2"></div></div>
      <div class="lines" role="table" aria-label="Voucher lines"><div class="line head" role="row"><span>Description</span><span>Category</span><span class="qcol">Qty</span><span class="qcol r">Rate / per</span><span class="r">Amount</span><span></span></div><datalist id="vcBasisOptions"><option value="1"><option value="10"><option value="100"><option value="1000"></datalist><div id="vcLines"></div></div>
      <button type="button" class="btn plain sm" id="vcAdd" style="align-self:flex-start">${I.plus} Add line</button>
      <div class="shared-bill-section" id="vcSharedSection"${REMOTE() ? ' hidden' : ''}>
        <div class="group-label">SHARED BILL / RECEIPT</div>
        <div class="muted" style="font-size:12px;margin:4px 0 8px">One original bill for every item in this voucher. Choose it now or after saving — nothing is posted twice.</div>
        <div id="vcSharedAtt"></div>
      </div>
    </div>
    <div class="sheet-foot"><div><div class="faint" style="font-size:12px">Voucher total</div><div class="vtotal money" id="vcTotal">Rs 0</div></div><span class="spacer"></span>
      <span class="faint hide-m" style="font-size:12px"><span class="kbd">↵</span> next line · <span class="kbd">${MOD}</span><span class="kbd">↵</span> save</span>
      <button type="button" class="btn" data-close>Cancel</button><button class="btn primary" id="vcSave">Save Voucher</button></div>
  </form>`);
  const F = id => $('#' + id, sheet);
  // One stable id per voucher attempt makes a repeated Save/retry attach to the exact
  // same purchase group instead of creating a second set of expense rows.
  const groupId = crypto.randomUUID ? crypto.randomUUID().replace(/-/g,'') : Math.random().toString(16).slice(2).padEnd(32,'0').slice(0,32);
  const sharedAtt = !REMOTE() && K.attachSection ? K.attachSection(F('vcSharedAtt'), {groupId, single: true}) : null;   // shared bills are computer-only
  let plot = true;
  const total = () => { let t = 0; $$('.line[data-l]', sheet).forEach(l => { const a = parseAmount($('.l-amt', l).value); if (a > 0) t += a; }); F('vcTotal').textContent = money(t); };
  const addLine = (focus) => {
    const el = document.createElement('div'); el.className = 'line'; el.dataset.l = '1'; el.setAttribute('role', 'row');
    el.innerHTML = `<span class="ac"><input class="input l-desc" placeholder="Item" aria-label="Description" maxlength="500"><div class="ac-list"></div></span><span class="lc"><input class="input l-cat" placeholder="Category" aria-label="Category"></span><span class="qcol"><input class="input l-qty" value="1" aria-label="Quantity with an optional unit, e.g. 50 bags" title="Quantity — add a unit to include it in material totals, e.g. 50 bags"></span><span class="qcol"><input class="input l-rate r money" inputmode="decimal" placeholder="—" aria-label="Rate"></span><span><input class="input l-amt r money" inputmode="decimal" placeholder="0" aria-label="Amount"></span><button type="button" class="icon-btn sm l-del" aria-label="Remove line">${I.x}</button>`;
    const rateInput=$('.l-rate',el);
    rateInput.insertAdjacentHTML('afterend','<input class="input l-basis" list="vcBasisOptions" inputmode="numeric" placeholder="Per 1" aria-label="Rate basis">');
    F('vcLines').appendChild(el);
    $$('.qcol', el).forEach(q => q.style.display = plot ? '' : 'none');
    el.picker = K.attachCatPicker($('.l-cat', el), () => lid, () => (plot ? $('.l-qty', el) : $('.l-amt', el)).focus());
    attachAC($('.l-desc', el), q => suggestionsFor(lid, q), it => { if (!$('.l-cat', el).value) $('.l-cat', el).value = it.category || ''; if (plot && it.rate && !$('.l-rate', el).value) $('.l-rate', el).placeholder = nf.format(it.rate); (plot ? $('.l-qty', el) : $('.l-amt', el)).focus(); });
    $('.l-desc', el).addEventListener('change', () => { if (!$('.l-cat', el).value && $('.l-desc', el).value) $('.l-cat', el).placeholder = K.suggestCat($('.l-desc', el).value, lid); });
    let amtT = false; const calc = () => { if (amtT || !plot) return; const qt = K.parseQty($('.l-qty', el).value).qty, rt = K.parseRate($('.l-rate', el).value); if (qt > 0 && rt !== null && rt >= 0){ $('.l-amt', el).value = String(KBRateBasis.purchaseGross(qt,rt,$('.l-basis',el).value)); total(); } };
    const recalc=()=>{try{calc();}catch(err){toast({text:err.message,err:true});}};
    $('.l-qty', el).addEventListener('input', recalc); $('.l-rate', el).addEventListener('input', recalc); $('.l-basis',el).addEventListener('input',()=>{amtT=false;try{calc();}catch(err){toast({text:err.message,err:true});}});
    $('.l-amt', el).addEventListener('input', () => { amtT = !!$('.l-amt', el).value; total(); });
    $('.l-amt', el).addEventListener('keydown', e => { if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey){ e.preventDefault(); if (el === F('vcLines').lastElementChild) addLine(true); else $('.l-desc', el.nextElementSibling).focus(); } });
    $('.l-del', el).onclick = () => { if ($$('.line[data-l]', sheet).length > 1){ el.remove(); total(); } else { $$('input', el).forEach(i => i.value = i.classList.contains('l-qty') ? '1' : ''); } };
    if (focus) $('.l-desc', el).focus();
  };
  const setLedger = async () => {
    lid = F('vcLedger').value; const L = findLedger(lid); plot = L.type === 'plot'; F('vcLedName').textContent = L.name;
    $$('.qcol', sheet).forEach(q => q.style.display = plot ? '' : 'none'); $('.lines', sheet).classList.toggle('general', !plot);
    try { const m = await getMeta(lid); if (!F('vcNo').value || F('vcNo').dataset.auto) { F('vcNo').value = m.next_voucher; F('vcNo').dataset.auto = '1'; } } catch(e){}
  };
  F('vcNo').addEventListener('input', () => delete F('vcNo').dataset.auto);
  F('vcLedger').onchange = setLedger; F('vcAdd').onclick = () => addLine(true);
  for (let i = 0; i < 3; i++) addLine(false);
  setLedger();
  $$('.l-desc', sheet)[0].focus();
  let busy = false;
  const approvedAmounts=new Set();
  const save = async () => {
    if (busy) return;                       // Ctrl+Enter twice must not save the voucher twice
    const lines = []; let bad = null;
    $$('.line[data-l]', sheet).forEach(l => { const d = $('.l-desc', l).value.trim(), a = parseAmount($('.l-amt', l).value); if (!d && !$('.l-amt', l).value) return;
      if (!d){ bad = bad || $('.l-desc', l); return; } if (a == null || Number.isNaN(a) || a < 0){ bad = bad || $('.l-amt', l); return; }
      if (l.picker && !l.picker.valid()){ bad = bad || $('.l-cat', l); return; }
      const pc = K.parseCat($('.l-cat', l).value.trim() || K.suggestCat(d, lid)); const rt = plot ? K.parseRate($('.l-rate', l).value) : null;
      const pq=plot?K.parseQty($('.l-qty',l).value):{qty:1,unit:'',bad:false};
      if(pq.bad){bad=bad||$('.l-qty',l);return;}
      if(rt!==null&&(!Number.isFinite(rt)||rt<0)){bad=bad||$('.l-rate',l);return;}
      let basis;try{basis=plot?KBRateBasis.readBasis($('.l-basis',l).value):null;if(basis!==null&&rt===null)throw Error('Enter the quoted rate.'); if(basis!==null && a!==KBRateBasis.purchaseGross(pq.qty||1,rt,basis))throw Error('Amount must match the quoted rate basis.');}catch(err){bad=bad||$('.l-basis',l);return;}
      lines.push({rate_basis:basis,description: d, amount: a, category: pc.category, subcategory: pc.subcategory, qty: plot ? (pq.qty || 1) : 1, unit: plot ? pq.unit : '', rate: rt}); });
    if (bad){ bad.classList.add('invalid'); bad.focus(); toast({text:'Check the highlighted line', err: true}); return; }
    if (!lines.length){ $('.l-desc', sheet).focus(); toast({text:'Add at least one item', err: true}); return; }
    try { if(!lines.every(line=>KBRateBasis.reviewAmount(line.qty,line.rate,line.rate_basis,line.amount,approvedAmounts,money)))return; } catch(err){toast({text:err.message,err:true});return;}
    F('vcSave').disabled = true; busy = true;
    try {
      const r = await K.saveWithDuplicateReview('expenses/batch', 'POST', {ledger_id: lid, date: F('vcDate').value, voucher: F('vcNo').value.trim(), lines, group: {id: groupId}});
      if (!r) return;
      K.setLastDate(F('vcDate').value); invalidate(lid);
      const gid = (r.group && r.group.id) || groupId;
      const hadBill = !!(sharedAtt && sharedAtt.pendingCount);
      const announce = () => {
        closeSheet();
        toast({text: `Voucher ${F('vcNo').value || ''} saved`, sub: `${plural(lines.length, 'item')} · ${money(lines.reduce((a, l) => a + l.amount, 0))}${hadBill ? ' · 1 shared bill' : ''}`, action: 'Undo', duration: 6000, onAction: async () => { await api(`batch/${r.batch}/undo`, {method:'POST'}); invalidate(lid); render(); toast({text:'Voucher removed'}); }});
        if (route().view === 'ledger' && route().id === lid){ S.highlight = r.ids[r.ids.length - 1]; render(); } else go('ledger', lid);
      };
      if (sharedAtt && sharedAtt.pendingCount){
        const up = await sharedAtt.upload(gid);
        if (up.failed){
          if (route().view === 'ledger' && route().id === lid){ S.highlight = r.ids[r.ids.length - 1]; render(); }
          toast({text: 'Voucher saved · shared bill not attached yet', sub: `${up.failed} file could not be uploaded. Your items are safe; retry the bill below.`, err: true, icon: 'alert', duration: 12000,
            action: 'Retry bill', onAction: async () => { try { const again = await sharedAtt.upload(gid); if (!again.failed) announce(); } catch(e){ toast({text: e.message, err: true}); } }});
          return;
        }
      }
      announce();
    } catch(e){ toast({text: e.message, err: true}); }
    finally { F('vcSave').disabled = false; busy = false; }
  };
  sheet.querySelector('form').addEventListener('submit', e => { e.preventDefault(); save(); });
  sheet.querySelector('form').addEventListener('keydown', e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)){ e.preventDefault(); save(); } else if (e.key === 'Enter' && e.target.matches('.l-desc,.l-cat,.l-qty,.l-rate')){ e.preventDefault(); const l = e.target.closest('.line'); if (e.target.matches('.l-qty')){ $('.l-amt', l).focus(); return; } const n = $$('input', l).filter(x => x.offsetParent !== null); const i = n.indexOf(e.target); (n[i + 1] || $('.l-amt', l)).focus(); } });
}
K.openVoucher = openVoucher;

/* =====================================================================
   Excel import
   ===================================================================== */
const FIELD_LABEL = {date:'Date', voucher:'Voucher', description:'Description', category:'Category', qty:'Qty', rate:'Quoted rate', rate_basis:'Rate basis', cr:'Cr (expense)', dr:'Dr (adjustment)', amount:'Amount'};
async function openImport({ledgerId}){
  const sheet = openSheet(`
  <div class="sheet xwide" role="dialog" aria-modal="true" aria-labelledby="imTitle">
    <div class="sheet-head"><div><h2 id="imTitle">Import from Excel</h2><div class="muted" style="font-size:13px;margin-top:3px">Your original register sheets work as they are — including Diwan-e-Hisaab’s own Excel files.</div></div><button class="icon-btn" data-close aria-label="Close">${I.x}</button></div>
    <div class="sheet-body" id="imBody">
      <label class="drop" id="imDrop"><input type="file" id="imFile" accept=".xlsx,.xlsm,.csv">${I.upload}<b>Choose an Excel or CSV file</b><span>or drop it here</span></label>
    </div>
    <div class="sheet-foot" id="imFoot"><span class="spacer"></span><button class="btn" data-close>Cancel</button></div>
  </div>`);
  const pick = async f => {
    $('#imBody', sheet).innerHTML = `<div class="empty"><span class="spinner"></span><p>Reading ${esc(f.name)}…</p></div>`;
    try { const ins = await upload('import/inspect', f); importStep2(sheet, ins, ledgerId); }
    catch(e){ $('#imBody', sheet).innerHTML = `<div class="notice warn">${I.alert}<div>${esc(e.message)}</div></div><label class="drop"><input type="file" id="imFile2" accept=".xlsx,.xlsm,.csv">${I.upload}<b>Choose another file</b></label>`; $('#imFile2', sheet).onchange = ev => ev.target.files[0] && pick(ev.target.files[0]); }
  };
  $('#imFile', sheet).onchange = e => e.target.files[0] && pick(e.target.files[0]);
  const drop = $('#imDrop', sheet);
  ['dragenter','dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
  ['dragleave','drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
  drop.addEventListener('drop', e => { const f = e.dataTransfer.files[0]; if (f) pick(f); });
}
K.openImport = openImport;
function importStep2(sheet, ins, ledgerId, dateOrder = "auto"){
  const det = ins.detected; let mapping = {...det.mapping}, items = [], filter = 'all', opening = null, previewId = null, show = 300, seq = 0, busy = false;
  const chosen = new Set();
  const guessName = det.title || ins.name.replace(/\.(xlsx|xlsm|csv)$/i, '').replace(/^(KharchaBook|Diwan)_/, '').replace(/_\d{4}-\d{2}-\d{2}$/, '').replace(/_/g, ' ');
  const isPlot = 'cr' in mapping || 'voucher' in mapping || 'qty' in mapping;
  let target = ledgerId && findLedger(ledgerId) ? ledgerId : '__new';
  const cols = det.headers.length ? det.headers : (ins.preview_rows[0] || []).map((_, i) => 'Column ' + (i + 1));
  const labels = {new:'New', possible:'Possible Duplicate — Review', duplicate:'Already Exists', error:'Invalid'};
  $('#imBody', sheet).innerHTML = `
    <div class="form-grid">
      <div class="field c3 m-full"><label for="imTarget">Import into</label><select class="input" id="imTarget"><option value="__new">New register…</option>${S.ledgers.map(l => `<option value="${esc(l.id)}" ${l.id === target ? 'selected' : ''}>${esc(l.name)}</option>`).join('')}</select></div>
      <div class="field c3 m-full" id="imNewF"><label for="imName">New register name</label><input class="input" id="imName" value="${esc(guessName)}"></div>
      <div class="field c2" id="imTypeF"><label for="imType">Type</label><select class="input" id="imType"><option value="plot" ${isPlot ? 'selected' : ''}>Plot / Project</option><option value="general" ${isPlot ? '' : 'selected'}>General / Home</option></select></div>
      <div class="field c4" id="imOpenF" hidden><label class="check"><input type="checkbox" id="imOpen"> <span id="imOpenL"></span></label></div>
      <div class="field c4"><label for="imSheet">Worksheet</label><select class="input" id="imSheet">${(ins.sheets || ['CSV']).map(v => `<option ${v === (ins.sheet || ins.sheets?.[0]) ? 'selected' : ''}>${esc(v)}</option>`).join('')}</select></div>
      <div class="field c4"><label for="imDateOrder">Text date format</label><select class="input" id="imDateOrder"><option value="auto">Unambiguous dates only</option><option value="dmy">DD/MM/YYYY (day first)</option><option value="mdy">MM/DD/YYYY (month first)</option></select></div>
      <div class="field c4"><label class="check"><input type="checkbox" id="imCarry"> Copy blank dates from previous row (review each copied date)</label></div>
    </div>
    <p class="muted">Excel date cells keep their stored calendar date. Choose the file’s date order to resolve ambiguous text dates, then check the interpreted dates below. Already-existing rows stay excluded. Possible duplicates and warned rows require your review.</p>
    <details class="mapping"><summary>Columns — change if needed</summary><div class="map-grid">${Object.keys(FIELD_LABEL).map(f => `<div class="field"><label for="imMap_${f}">${FIELD_LABEL[f]}</label><select class="input sm" id="imMap_${f}" data-map="${f}"><option value="">—</option>${cols.map((c, i) => `<option value="${i}" ${mapping[f] === i ? 'selected' : ''}>${esc(c || 'Column ' + (i + 1))}</option>`).join('')}</select></div>`).join('')}</div></details>
    <div class="im-bar"><div class="seg" id="imFilter">${['all','new','possible','duplicate','error'].map(v => `<button type="button" data-v="${v}" aria-pressed="${v === 'all'}">${v === 'all' ? 'All' : labels[v]}</button>`).join('')}</div><span class="faint" id="imCounts"></span></div>
    <div class="im-table"><table class="tbl"><thead><tr><th><input type="checkbox" id="imAll" aria-label="Select safe new rows only"></th><th>Row</th><th>Source date → interpreted</th><th>Voucher</th><th>Description / review evidence</th><th>Category</th><th>Qty</th><th class="r">Amount</th><th>Status</th></tr></thead><tbody id="imRows"></tbody></table></div>
    <button type="button" class="btn sm" id="imMore" hidden>Show more rows</button>
    <label class="check" style="margin-top:12px"><input type="checkbox" id="imReviewed"> I reviewed the selected warnings and possible duplicates against the source and existing entries.</label>`;
  const T = id => $('#' + id, sheet);
  T('imDateOrder').value = dateOrder;
  $('#imFoot', sheet).innerHTML = '<span class="faint" id="imSel"></span><span class="spacer"></span><button class="btn" data-close>Cancel</button><button class="btn primary" id="imGo" disabled>Import</button>';
  const config = () => ({token:ins.token, header_row:det.header_row, mapping, ledger_id:target === '__new' ? '' : target, scope:T('imType').value, sheet:T('imSheet').value, date_order:T('imDateOrder').value, carry_dates:T('imCarry').checked,opening_column:det.balance_column??null});
  const draw = () => {
    const vis = items.filter(i => filter === 'all' || i.status === filter);
    T('imRows').innerHTML = vis.slice(0,show).map(i => `<tr class="${i.status}"><td><input type="checkbox" data-row="${i.row}" ${chosen.has(i.row) ? 'checked' : ''} ${['error','duplicate'].includes(i.status) ? 'disabled' : ''} aria-label="Select import row ${i.row}"></td><td class="faint">${i.row}</td><td>${esc(i.raw_date || '(blank)')}<br><b>${i.date ? fdate(i.date) : 'Unresolved'}</b><div class="faint">${esc(i.date_source)}${i.date_format ? ' · format ' + esc(i.date_format) : ''}</div></td><td>${esc(i.voucher || '')}</td><td>${esc(i.description || '—')}${i.warnings.length ? `<div class="warnline">${esc(i.warnings.join(' · '))}</div>` : ''}${i.candidates?.length ? `<details><summary>Compare ${i.candidates.length} existing candidate(s)</summary>${i.candidates.map(x => `<div>${esc(fdate(x.date))} · ${esc(x.voucher || 'No voucher')} · ${esc(x.description)} · Qty ${esc(x.qty)} · ${money(K.signed(x))}</div>`).join('')}</details>` : ''}</td><td>${esc(i.category)}</td><td>${i.qty == null ? '—' : nf.format(i.qty)}</td><td class="r">${i.amount == null ? '—' : (i.direction === 'adjustment' ? '−' : '') + nf.format(i.amount)}</td><td><span class="pill ${i.status === 'error' ? 'bad' : i.status === 'new' && !i.requires_review ? 'ok' : ''}">${labels[i.status]}${i.status === 'new' && i.requires_review ? ' — review warnings' : ''}</span>${i.errors.length ? `<div class="warnline">${esc(i.errors.join(' · '))}</div>` : ''}</td></tr>`).join('') || '<tr><td colspan="9">No rows in this group.</td></tr>';
    T('imMore').hidden = vis.length <= show;
    const selected = items.filter(i => chosen.has(i.row)), n = selected.length;
    T('imSel').textContent = `${n} selected · ${money(selected.reduce((a,i) => a + (i.direction === 'adjustment' ? -i.amount : i.amount),0))}`;
    T('imGo').disabled = busy || !previewId || (!n && !(opening!=null&&!T('imOpenF').hidden&&T('imOpen').checked)) || (selected.some(i => i.requires_review) && !T('imReviewed').checked);
    T('imGo').textContent = busy ? 'Importing…' : n ? `Import ${n}` : opening!=null&&T('imOpen').checked ? 'Import Opening Balance' : 'Import';
  };
  async function refresh(){
    const my=++seq; previewId=null; chosen.clear();T('imReviewed').checked=false;draw();
    try {
      const r=await api('import/preview',{method:'POST',body:JSON.stringify(config())});
      if (my!==seq) return;
      items=r.items;opening=r.opening;previewId=r.preview_id;
      items.forEach(i => {if (i.status==='new' && !i.requires_review) chosen.add(i.row);});
      T('imCounts').textContent=Object.keys(labels).map(k => `${r.counts[k]} ${labels[k]}`).join(' · ');
      const L=findLedger(target);T('imOpenF').hidden=opening==null || (L && +L.opening===opening);
      T('imOpenL').textContent=opening==null ? '' : `Use ${money(opening)} as the opening balance/cost from the source context row`;
      draw();
    } catch(e){if(my===seq){items=[];chosen.clear();draw();toast({text:e.message,err:true});}}
  }
  const syncTarget=()=>{target=T('imTarget').value;T('imNewF').hidden=T('imTypeF').hidden=target!=='__new';refresh();};
  T('imTarget').onchange=syncTarget;T('imType').onchange=T('imDateOrder').onchange=T('imCarry').onchange=refresh;
  T('imSheet').onchange=async()=>{++seq;previewId=null;chosen.clear();draw();try{const result=await api('import/sheet',{method:'POST',body:JSON.stringify({token:ins.token,sheet:T('imSheet').value})});importStep2(sheet,{...ins,...result},target==='__new'?null:target,T('imDateOrder').value);}catch(e){toast({text:e.message,err:true});}};
  T('imFilter').onclick=e=>{const b=e.target.closest('button');if(!b)return;filter=b.dataset.v;$$('#imFilter button',sheet).forEach(x=>x.setAttribute('aria-pressed',x===b));show=300;draw();};
  $$('[data-map]',sheet).forEach(el=>el.onchange=()=>{if(el.value==='')delete mapping[el.dataset.map];else mapping[el.dataset.map]=+el.value;refresh();});
  T('imRows').onchange=e=>{const el=e.target.closest('[data-row]');if(!el)return;el.checked?chosen.add(+el.dataset.row):chosen.delete(+el.dataset.row);T('imReviewed').checked=false;draw();};
  T('imAll').onchange=e=>{items.filter(i=>i.status==='new'&&!i.requires_review&&(filter==='all'||i.status===filter)).forEach(i=>e.target.checked?chosen.add(i.row):chosen.delete(i.row));draw();};
  T('imReviewed').onchange=T('imOpen').onchange=draw;T('imMore').onclick=()=>{show+=300;draw();};
  T('imGo').onclick=async()=>{
    if(busy)return;busy=true;draw();
    const body={...config(),preview_id:previewId,confirm_opening:!T('imOpenF').hidden&&T('imOpen').checked,rows:[...chosen],reviewed_rows:T('imReviewed').checked?items.filter(i=>chosen.has(i.row)&&i.requires_review).map(i=>i.row):[]};
    if(target==='__new')body.new_ledger={name:T('imName').value.trim()||guessName,type:T('imType').value,opening:opening!=null&&!T('imOpenF').hidden&&T('imOpen').checked?opening:0};
    else body.set_opening=!T('imOpenF').hidden&&T('imOpen').checked;
    try{const r=await api('import/apply',{method:'POST',body:JSON.stringify(body)});closeSheet();await loadLedgers();invalidate(r.ledger_id);toast({text:r.replayed?'This import already completed':!r.added&&body.confirm_opening?'Opening balance imported; no transactions added':`${r.added} entries imported; ${r.skipped_existing} already-existing rows excluded`,action:r.undo_available?'Undo':undefined,duration:8000,onAction:async()=>{await api(`batch/${r.batch}/undo`,{method:'POST'});toast({text:'Import undone'});render();}});go('ledger',r.ledger_id);}catch(e){busy=false;draw();toast({text:e.message,err:true});}
  };
  syncTarget();
}

})();

/* Explicit destructive action, separate from read-only calculation selection. */
window.KB.openBulkDelete = async function(ledgerId, ids){
  const K=window.KB;
  try{
    const result=await K.api('expenses/delete-preview',{method:'POST',body:JSON.stringify({ledger_id:ledgerId,ids})});
    const sh=K.openSheet(`<div class="sheet wide" role="dialog" aria-modal="true" aria-labelledby="bdTitle"><div class="sheet-head"><div><h2 id="bdTitle">Delete ${result.count} selected entries?</h2><p class="muted">${K.esc(result.ledger.name)} · review every entry below</p></div><button type="button" class="icon-btn" data-close aria-label="Close">${K.I.x}</button></div><div class="sheet-body"><p>Net amount removed: <b>${K.money(result.net)}</b>. Original receipt files are retained. A safety backup is saved first. You can undo this entire deletion from History.</p>${result.shared_bill_members ? `<p class="hint warn"><b>${result.shared_bill_members}</b> of these entries are part of a Shared Bill. Deleting them lowers those bills’ totals; the bills themselves and their receipts stay.</p>` : ''}<div class="tbl-wrap"><table class="tbl"><thead><tr><th>Date</th><th>Voucher</th><th>Description</th><th class="r">Amount</th><th>Receipts</th></tr></thead><tbody>${result.items.map(x=>`<tr><td>${K.fdateShort(x.date)}</td><td>${K.esc(x.voucher||'No voucher')}</td><td>${K.esc(x.description)}</td><td class="r">${K.money(K.signed(x))}</td><td>${x.receipt_count}</td></tr>`).join('')}</tbody></table></div><label class="check danger-check" style="margin-top:16px"><input type="checkbox" id="bdConfirm"> Delete exactly these ${result.count} entries from ${K.esc(result.ledger.name)}.</label><p class="hint" id="bdError" role="alert"></p></div><div class="sheet-foot"><span class="spacer"></span><button type="button" class="btn" data-close>Cancel</button><button type="button" class="btn danger" id="bdGo" disabled>Delete ${result.count} Entries</button></div></div>`);
    const confirm=K.$('#bdConfirm',sh),go=K.$('#bdGo',sh);let busy=false;
    confirm.onchange=()=>{go.disabled=busy||!confirm.checked;};
    go.onclick=async()=>{
      if(busy||!confirm.checked)return;busy=true;go.disabled=true;
      try{
        const r=await K.api('expenses/delete-selected',{method:'POST',body:JSON.stringify({token:result.token,count:result.count,confirmation:'delete-selected'})});
        K.closeSheet();K.selClear();K.invalidate(ledgerId);await K.loadLedgers();K.render();
        K.toast({text:`${r.deleted} selected entries deleted`,action:'Undo Bulk Delete',duration:12000,onAction:async()=>{
          try{await K.api(`batch/${r.batch}/undo`,{method:'POST'});K.invalidate(ledgerId);await K.loadLedgers();K.render();K.toast({text:'Entire deletion undone'});}catch(e){K.toast({text:e.message,err:true});}
        }});
      }catch(e){busy=false;go.disabled=!confirm.checked;K.$('#bdError',sh).textContent=e.message;}
    };
    K.$('.sheet-foot [data-close]',sh).focus();
  }catch(e){K.toast({text:e.message,err:true});}
};
