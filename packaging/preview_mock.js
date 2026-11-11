/* In-memory stand-in for the local server, used only by the standalone browser preview. */
window.KB_MOCK = (function(){
  let seq = 1; const uid = () => 'p' + (seq++);
  const L = [
    {id:'plot883', name:'Plot No. 883', type:'plot', address:'Street No. 27, D Block, Top City-1', opening:19100000, created_at:'2026-11-01 09:00:00', is_sample:0},
    {id:'home2026', name:'General / Home Expenses', type:'general', address:'November 2026', opening:0, created_at:'2026-11-01 09:00:01', is_sample:0}];
  const E = []; let t = 0;
  const add = (lid, date, voucher, description, amount, category, qty) => E.push({id: uid(), ledger_id: lid, date, voucher, description, category, qty: qty || 1, unit:'', amount, direction:'expense', created_at: String(t++).padStart(6,'0')});
  [['2026-03-05','','Stamp Duty & Registry Fee + Tax',282000,'Registry'],['2026-03-05','','Transfer fee & registry gift',117000,'Registry'],['2026-03-05','','Stamp vender fee',0,'Registry'],['2026-03-05','','Commission',200000,'Commission'],['2026-03-09','','Soil test',20000,'Professional Fees'],['2026-03-26','','Shoaib Sb Architect',550000,'Professional Fees'],['2026-03-26','','Possession Fee',50000,'Government Fees'],['2026-07-04','','Submission fee',288000,'Government Fees'],['2026-07-04','','RDA fee',43875,'Government Fees'],['2026-07-04','','RDA further fee',23000,'Government Fees'],['2026-07-04','','Electric Meter',130000,'Utilities'],['2026-07-04','','Security',75000,'Security'],['2026-09-27','','Store labour etc',16730,'Labour'],['2026-09-27','','Excavation Baber 1st payment',200000,'Excavation'],['2026-10-16','V1','Sadqa',34540,'Other'],['2026-10-16','V1','Stationery',625,'Office'],['2026-10-16','V1','Layout material',800,'Material'],['2026-10-16','V1','Photocopies',1840,'Office'],['2026-10-16','V1','Electric bill',3000,'Utilities'],['2026-11-02','V2','GERA 3 DUMPER EACH 600 CFT',132000,'Material',1800],['2026-11-02','V2','BILL',280,'Other'],['2026-11-02','V2','WATER BOUZER',3400,'Water'],['2026-11-02','V2','GAIRA 03 DUMPER EACH 500 CFT',114000,'Material',1500]].forEach(r => add('plot883', ...r));
  [['ANISHA SALARY OCT & NOV, 2026',20000,'Salary'],['FEE BAKHTAWAR, MEHRU, FATIMA EACH 15500',46500,'Education'],['UNIFORM BAKHTAWAR ETC',50000,'Education'],['HASSAN HOSTEL FEE',100100,'Education'],['LABOR WEEKLY SERVANT',25000,'Labour'],['SHOPPER ROOF BHANA',15000,'Home'],['GHASS',40000,'Home'],['FAYYAZ KHAN',100000,'Other'],['KOTLA HOME EXPENSE',100000,'Home']].forEach(r => add('home2026', '2026-11-10', '', ...r));
  const DEFS = {plot: ["Material","Labour","Excavation","Government Fees","Registry","Commission","Professional Fees","Utilities","Security","Transport","Machinery","Water","Office","Miscellaneous"],
                general: ["Salary","Household","Groceries","Education","Hostel","Utilities","Transport","Medical","Maintenance","Personal","Miscellaneous"]};
  const SUBS = {Material: ["Cement","Steel","Sand","Crush","Bricks"], Utilities: ["Electricity","Gas","Water bill","Internet"]};
  const C = []; let cs = 0;
  const addCat = (scope, name, parent_id = null, builtin = 1) => { const c = {id: 'c' + (cs++), scope, name, parent_id, sort: cs, active: 1, builtin}; C.push(c); return c; };
  const scopeOf = lid => ((L.find(l => l.id === lid) || {}).type === 'plot') ? 'plot' : 'general';
  ['plot','general'].forEach(sc => DEFS[sc].forEach(n => { const c = addCat(sc, n); (SUBS[n] || []).forEach(sn => addCat(sc, sn, c.id)); }));
  E.forEach(x => { const sc = scopeOf(x.ledger_id); if (!C.find(c => c.scope === sc && !c.parent_id && c.name.toLowerCase() === x.category.toLowerCase())) addCat(sc, x.category, null, 0); });
  const catList = sc => C.filter(c => c.scope === sc && !c.parent_id).sort((a, b) => a.sort - b.sort).map(c => ({...c, count: E.filter(x => scopeOf(x.ledger_id) === sc && x.category === c.name).length,
      subs: C.filter(s => s.parent_id === c.id).sort((a, b) => a.sort - b.sort).map(s => ({...s, count: E.filter(x => x.category === c.name && x.subcategory === s.name).length}))}));
  const sg = x => x.direction === 'expense' ? x.amount : -x.amount;
  const ord = (a, b) => a.date < b.date ? -1 : a.date > b.date ? 1 : (a.created_at < b.created_at ? -1 : 1);
  const items = lid => E.filter(x => x.ledger_id === lid).sort(ord);
  const summ = () => L.map(l => { const it = items(l.id); const ex = it.reduce((a, x) => a + sg(x), 0); return {...l, count: it.length, expenses: ex, total: l.opening + ex, last_date: it.length ? it[it.length-1].date : null}; });
  const clone = o => JSON.parse(JSON.stringify(o));
  const err = m => { throw new Error(m); };
  function validate(b){
    if (!L.find(l => l.id === b.ledger_id)) err('Register not found');
    const amount = parseInt(b.amount, 10), qty = parseFloat(b.qty || 1);
    if (!b.description || !String(b.description).trim() || !(amount >= 0) || !(qty > 0) || !/^\d{4}-\d{2}-\d{2}$/.test(b.date)) err('Invalid expense details');
    return {ledger_id: b.ledger_id, date: b.date, voucher: String(b.voucher || '').trim(), description: String(b.description).trim(), category: String(b.category || 'Miscellaneous').trim() || 'Miscellaneous', subcategory: String(b.subcategory || '').trim(), rate: b.rate ? parseFloat(b.rate) : null, qty, amount, direction: b.direction === 'adjustment' ? 'adjustment' : 'expense'};
  }
  let settings = {lan: false}; const H = []; let hid = 1, branding = {}, prefs = {theme: 'system', entry: {enter: 'save', date_default: 'last', fixed_categories: false}, table: {density: 'comfortable'}, export: {pdf_summary: true, pdf_vouchers: false, pdf_signatures: null}, report: {mode: 'full'}};
  const now = () => new Date().toISOString().slice(0, 19);
  const hist = (action, entity, x, summary, before) => H.unshift({id: hid++, at: now(), action, entity, entity_id: x.id, ledger_id: x.ledger_id || x.id, summary, source: 'desktop', before: before ? JSON.parse(JSON.stringify(before)) : null});
  const sum = x => `${x.description} · Rs ${Number(x.amount).toLocaleString('en-US')}`;
  const ATT = []; let as = 1;
  const receiptSvg = (title, lines) => 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="600" height="860" viewBox="0 0 600 860"><rect width="600" height="860" fill="#fdfdf8"/><rect x="30" y="30" width="540" height="90" fill="none" stroke="#222" stroke-width="2"/><text x="300" y="70" font-family="Arial" font-size="22" font-weight="700" text-anchor="middle">${title}</text><text x="300" y="100" font-family="Arial" font-size="14" text-anchor="middle">Cash Memo · Top City-1, Islamabad</text>${lines.map((l, i) => `<text x="50" y="${170 + i * 34}" font-family="Courier New" font-size="17">${l}</text>`).join('')}<line x1="40" y1="${190 + lines.length * 34}" x2="560" y2="${190 + lines.length * 34}" stroke="#222"/><text x="540" y="${225 + lines.length * 34}" font-family="Arial" font-size="20" font-weight="700" text-anchor="end">Paid ✓</text></svg>`);
  const seedAtt = (eid, name, mime, preview, size) => ATT.push({id: 'a' + (as++), expense_id: eid, name, mime, size, width: 600, height: 860, created_at: '2026-11-02T10:00:00', deleted_at: null, source: 'desktop', preview});
  { const g = E.find(x => x.description.startsWith('GERA 3')); const w = E.find(x => x.description === 'WATER BOUZER');
    if (g){ seedAtt(g.id, 'Dumper bill 600 CFT.jpg', 'image/jpeg', receiptSvg('BABER SAND AND GRAVEL', ['3 Dumper Gera  600 CFT', 'Rate per CFT        73.33', '', 'Total        Rs 132,000']), 184320); seedAtt(g.id, 'Delivery slip.jpg', 'image/jpeg', receiptSvg('DELIVERY SLIP', ['Vehicle  RIK-4471', 'Site     Plot No. 101', 'Received by  Site Incharge']), 96210); }
    if (w) seedAtt(w.id, 'Water bowser.jpg', 'image/jpeg', receiptSvg('CITY WATER BOWSER', ['1 Bowser   3000 Gallons', '', 'Total          Rs 3,400']), 71230); }
  async function api(path, opts = {}){
    await new Promise(r => setTimeout(r, 60));
    const method = opts.method || 'GET'; const body = opts.body ? JSON.parse(opts.body) : {};
    const [p, qs] = path.split('?'); const q = new URLSearchParams(qs || '');
    if (p === 'summary'){ const s = summ(); return clone({ledgers: s, entries: E.length, project_expenses: s.filter(l => l.type==='plot').reduce((a, l) => a + l.expenses, 0), general_expenses: s.filter(l => l.type==='general').reduce((a, l) => a + l.expenses, 0)}); }
    if (p === 'dashboard'){
      const s = summ(); const d = new Date(); const months = [];
      for (let i = 11; i >= 0; i--){ const m = new Date(d.getFullYear(), d.getMonth() - i, 1); months.push(m.toLocaleDateString('en-CA').slice(0,7)); }
      const cur = months[11], prev = months[10];
      const by = k => E.filter(x => x.date.startsWith(k)).reduce((a, x) => a + sg(x), 0);
      const recent = [...E].sort(ord).reverse().slice(0, 8).map(x => ({...x, ledger_name: L.find(l => l.id === x.ledger_id).name, ledger_type: L.find(l => l.id === x.ledger_id).type}));
      return clone({ledgers: s, recent, categories: [], monthly: months.map(k => ({month: k, total: by(k)})),
        totals: {expenses: s.reduce((a, l) => a + l.expenses, 0), entries: E.length, project: s.filter(l => l.type==='plot').reduce((a, l) => a + l.expenses, 0), general: s.filter(l => l.type==='general').reduce((a, l) => a + l.expenses, 0), this_month: by(cur), last_month: by(prev), with_opening: s.reduce((a, l) => a + l.total, 0)}});
    }
    if (p === 'meta'){
      const lid = q.get('ledger'); const pool = [...E].filter(x => !lid || x.ledger_id === lid).sort(ord).reverse();
      const seen = new Map(); pool.forEach(x => { if (!seen.has(x.description)) seen.set(x.description, {description: x.description, n: 1, category: x.category, subcategory: x.subcategory || '', rate: x.rate || null, amount: x.amount}); });
      const counts = {}; E.forEach(x => counts[x.category] = (counts[x.category] || 0) + 1);
      const used = Object.keys(counts).sort((a, b) => counts[b] - counts[a]);
      const mine = items(lid); const last = [...E].filter(x => x.ledger_id === lid).sort((a, b) => a.created_at < b.created_at ? 1 : -1)[0];
      const vouchers = [...new Set([...mine].sort((a, b) => a.created_at < b.created_at ? 1 : -1).map(x => x.voucher).filter(Boolean))];
      let best = null; vouchers.forEach(v => { const m = /^(.*?)(\d+)$/.exec(v); if (m && (!best || +m[2] > best[1])) best = [m[1], +m[2]]; });
      const sc = scopeOf(lid); const act = catList(sc).filter(c => c.active); const rc = []; [...mine].sort((a, b) => a.created_at < b.created_at ? 1 : -1).forEach(x => { if (rc.length < 5 && !rc.find(r => r.category === x.category && r.subcategory === (x.subcategory || ''))) rc.push({category: x.category, subcategory: x.subcategory || ''}); });
      return clone({scope: sc, prefs, keywords: null, tree: act.map(c => ({name: c.name, subs: c.subs.filter(s => s.active).map(s => s.name)})), recent_categories: rc, categories: act.map(c => c.name), suggestions: [...seen.values()], last: last ? {date: last.date, voucher: last.voucher, category: last.category} : null, vouchers, next_voucher: best ? best[0] + (best[1] + 1) : 'V1'});
    }
    if (p === 'info') return {version: '2.3.0 (preview)', remote: false, platform: 'preview', db: 'Browser preview — changes are not saved', prefs, counts: {ledgers: L.length, deleted: H.filter(h => h.action === 'delete' && !E.find(e => e.id === h.entity_id) && !L.find(l => l.id === h.entity_id)).length}, backup: {enabled: true, last_ok: new Date(Date.now() - 2 * 3600e3).toISOString(), last_error: null, running: false, destinations: [{label: 'This computer', kind: 'local', last_ok: new Date(Date.now() - 2 * 3600e3).toISOString(), error: null, cloud: null}, {label: 'Google Drive', kind: 'gdrive', last_ok: new Date(Date.now() - 2 * 3600e3).toISOString(), error: null, cloud: 'unknown'}]}};
    if (p === 'settings' && method === 'PUT'){ if (body.theme) prefs.theme = body.theme; return {ok: true}; }
    if (p === 'backups') return {schedule: {every: 'daily', on_exit: true}, running: false, has_password: false, default_folder: 'C:\\Users\\You\\KharchaBookLite\\Backups', safety_folder: 'C:\\Users\\You\\KharchaBookLite\\Backups\\Safety',
      destinations: [{id: 'local', kind: 'local', label: 'This computer', enabled: true, folder: 'C:\\Users\\You\\KharchaBookLite\\Backups', keep: 30, encrypt: false, available: true, last_ok: new Date(Date.now() - 2 * 3600e3).toISOString(), last_error: null, failures: 0, in_progress: false, cloud: null},
                     {id: 'drive', kind: 'gdrive', label: 'Google Drive', enabled: true, folder: 'G:\\My Drive\\KharchaBook Backups', keep: 30, encrypt: true, available: true, last_ok: new Date(Date.now() - 2 * 3600e3).toISOString(), last_error: null, failures: 0, in_progress: false, cloud: 'unknown', drive_app_running: true}],
      backups: [{path: 'demo', name: 'KharchaBook Auto.kbackup', kind: 'auto', size: 40960, modified: new Date(Date.now() - 2 * 3600e3).toISOString(), entries: E.length, reason: 'automatic'}]};
    if (p === 'local-state' || p === 'window') return {ok: true};
    if (p === 'prefs') return clone(prefs);
    if (p === 'prefs/set'){ const m = (a, b) => { for (const k in b){ if (b[k] && typeof b[k] === 'object' && !Array.isArray(b[k])) { a[k] = a[k] || {}; m(a[k], b[k]); } else a[k] = b[k]; } }; m(prefs, body); return clone(prefs); }
    if (p === 'categories'){ const sc = q.get('scope') || 'plot'; return clone({scope: sc, categories: catList(sc), fixed: prefs.entry.fixed_categories}); }
    if (p === 'categories/manage/add'){ const nm = String(body.name || '').trim(); if (!nm) err('Please enter a name.'); if (C.find(c => c.scope === body.scope && (c.parent_id || null) === (body.parent_id || null) && c.name.toLowerCase() === nm.toLowerCase())) err(`“${nm}” already exists here.`); return clone(addCat(body.scope, nm, body.parent_id || null, 0)); }
    if (p === 'categories/manage/reorder'){ (body.ids || []).forEach((id, i) => { const c = C.find(x => x.id === id); if (c) c.sort = i; }); return {ok: true}; }
    if (p.startsWith('categories/manage/')){ const c = C.find(x => x.id === p.split('/')[2]); if (!c) err('Category not found'); if (method === 'DELETE'){ C.splice(C.indexOf(c), 1); return {deleted: true}; }
      if (body.name){ const old = c.name; c.name = body.name.trim(); if (body.apply_to_entries) E.forEach(x => { if (!c.parent_id && x.category === old) x.category = c.name; }); } if ('active' in body) c.active = body.active ? 1 : 0; return clone(c); }
    if (p === 'updates' || p === 'update') return {version: '2.3.0 (preview)', previous: null, can_rollback: false, pre_update_backups: [], config: {source: 'folder', folder: 'G:\\My Drive\\KharchaBook Updates', url: '', channel: 'stable', auto_check: true}, status: {state: 'uptodate', error: null, release: null, progress: 0, checked_at: new Date(Date.now() - 2 * 3600e3).toISOString()}, can_install: false, schema: 4};
    if (p === 'cloud-folders') return {folders: [{label: 'Google Drive (G:)', root: 'G:\\My Drive', path: 'G:\\My Drive\\KharchaBook Backups'}]};
    if (p === 'lan') return {enabled: false, running: false, sessions: []};
    if (p === 'branding') return {...branding, has_logo: false};
    if (p === 'branding/set'){ Object.assign(branding, body); return {...branding, has_logo: false}; }
    if (p.startsWith('lan/') || p.startsWith('backup/') || p.startsWith('restore/') || p === 'pick-folder' || p === 'rollback' || p.startsWith('updates/')) err('This works in the desktop app. You are viewing a browser preview.');
    if (p.startsWith('history')){
      const m = /^history\/(\d+)\/restore$/.exec(p);
      if (m){ const h = H.find(x => x.id === +m[1]); if (h.action === 'delete' && h.entity === 'expense'){ E.push(h.before); hist('restore', 'expense', h.before, sum(h.before) + ' — restored'); return {ledger_id: h.before.ledger_id, id: h.before.id}; }
        if (h.action === 'delete' && h.entity === 'ledger'){ L.push(h.before.ledger); h.before.expenses.forEach(x => E.push(x)); hist('restore', 'ledger', h.before.ledger, `Register “${h.before.ledger.name}” restored`); return {ledger_id: h.before.ledger.id}; }
        if (h.action === 'delete' && h.entity === 'attachment'){ const a = ATT.find(x => x.id === h.entity_id); a.deleted_at = null; return {ledger_id: h.ledger_id}; }
        if (h.action === 'update'){ const e = E.find(x => x.id === h.entity_id); Object.assign(e, h.before); return {ledger_id: e.ledger_id, id: e.id}; } err('Not possible'); }
      const lid = q.get('ledger'); return {items: H.filter(h => !lid || h.ledger_id === lid)};
    }
    if (p === 'deleted') return {items: H.filter(h => h.action === 'delete' && !E.find(e => e.id === h.entity_id) && !L.find(l => l.id === h.entity_id) && !(h.entity === 'attachment' && !(ATT.find(a => a.id === h.entity_id) || {}).deleted_at)).map(h => ({id: h.id, at: h.at, entity: h.entity, entity_id: h.entity_id, summary: h.summary, ledger_name: (L.find(l => l.id === h.ledger_id) || {}).name || '', date: h.before && h.before.date, count: h.entity === 'ledger' ? h.before.expenses.length : null}))};
    if (p === 'sample/load' || p === 'sample/keep') return {ok: true};
    if (p === 'sample/remove') return {removed: 0};
    if (p === 'expenses/batch'){ const batch = 'b' + uid(); const ids = (body.lines || []).map(l => { const v = validate({...l, ledger_id: body.ledger_id, date: body.date, voucher: body.voucher}); const id = uid(); const x = {id, unit:'', created_at: String(t++).padStart(6,'0'), batch, ...v}; E.push(x); hist('create', 'expense', x, sum(x)); return id; }); return {ids, batch}; }
    if (/^batch\/.+\/undo$/.test(p)){ const b = p.split('/')[1]; let n = 0; for (let i = E.length - 1; i >= 0; i--) if (E[i].batch === b){ E.splice(i, 1); n++; } return {removed: n}; }
    { const m = /^expense\/([^/]+)\/attachments$/.exec(p);
      if (m){ const eid = decodeURIComponent(m[1]);
        if (method === 'POST'){ if (!/\.(jpe?g|png|webp|pdf)$/i.test(body.name || '')) err('Only JPG, PNG, WEBP photos and PDF files can be attached.'); const a = {id: 'a' + (as++), expense_id: eid, name: body.name, mime: body.type || 'image/jpeg', size: body.size, created_at: now(), deleted_at: null, source: 'desktop', preview: body.preview}; ATT.push(a); hist('create', 'attachment', {id: a.id, ledger_id: (E.find(x => x.id === eid) || {}).ledger_id}, `Receipt “${a.name}” attached`); return clone(a); }
        return clone({items: ATT.filter(a => a.expense_id === eid && !a.deleted_at)}); } }
    if (p.startsWith('attachment/')){ const [id, sub] = p.slice(11).split('/'); const a = ATT.find(x => x.id === id); if (!a) err('This attachment no longer exists.');
      if (method === 'DELETE'){ a.deleted_at = now(); hist('delete', 'attachment', {id: a.id, ledger_id: (E.find(x => x.id === a.expense_id) || {}).ledger_id}, `Receipt “${a.name}” removed`, a); return {deleted: true, history_id: H[0].id}; }
      if (sub === 'replace'){ const n = {id: 'a' + (as++), expense_id: a.expense_id, name: body.name, mime: body.type || 'image/jpeg', size: body.size, created_at: now(), deleted_at: null, preview: body.preview}; ATT.push(n); a.deleted_at = now(); return clone(n); }
      err('This works in the desktop app. You are viewing a browser preview.'); }
    if (p === 'attachments/check'){ const live = ATT.filter(a => !a.deleted_at); return {problems: [], attachments: live.length, bytes: live.reduce((t, a) => t + a.size, 0), files: live.length, stored_bytes: live.reduce((t, a) => t + a.size, 0)}; }
    if (p.startsWith('ledger/')){
      const id = decodeURIComponent(p.slice(7)); const l = L.find(x => x.id === id); if (!l) err('Register not found');
      if (method === 'PUT'){ if (!body.name) err('Invalid register data'); Object.assign(l, {name: body.name, address: body.address || '', opening: parseInt(body.opening || 0, 10)}); return {id, success: true}; }
      if (method === 'DELETE'){ const ex = E.filter(x => x.ledger_id === id); hist('delete', 'ledger', l, `Register “${l.name}” deleted with ${ex.length} entries`, {ledger: l, expenses: ex}); for (let i = E.length - 1; i >= 0; i--) if (E[i].ledger_id === id) E.splice(i, 1); L.splice(L.indexOf(l), 1); return {deleted: true}; }
      const it = items(id); const ex = it.reduce((a, x) => a + sg(x), 0);
      return clone({ledger: l, items: it.map(x => ({...x, att: ATT.filter(a => a.expense_id === x.id && !a.deleted_at).length})), expenses: ex, total: l.opening + ex});
    }
    if (p === 'ledgers' && method === 'POST'){ if (!body.name) err('Invalid register data'); const id = uid(); L.push({id, name: body.name, type: body.type, address: body.address || '', opening: parseInt(body.opening || 0, 10), created_at: '2026-12-01 ' + t++}); return {id}; }
    if (p === 'expenses' && method === 'POST'){ const v = validate(body); const id = uid(); const x = {id, unit:'', created_at: String(t++).padStart(6,'0'), ...v}; E.push(x); hist('create', 'expense', x, sum(x)); return {id, success: true}; }
    if (p.startsWith('expense/')){
      const id = decodeURIComponent(p.slice(8)); const i = E.findIndex(x => x.id === id);
      if (method === 'DELETE'){ if (i >= 0){ hist('delete', 'expense', E[i], sum(E[i]), E[i]); E.splice(i, 1); } return {deleted: i >= 0}; }
      if (method === 'PUT'){ if (i < 0) err('Expense not found'); const before = {...E[i]}; Object.assign(E[i], validate(body)); hist('update', 'expense', E[i], sum(E[i]) + ' — changed', before); return {id, success: true}; }
    }
    err('Not found');
  }
  async function upload(){ throw new Error('Importing files works in the desktop app. You are viewing a browser preview.'); }
  return {api, upload};
})();
