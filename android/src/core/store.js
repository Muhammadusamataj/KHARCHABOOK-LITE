import { readBasis } from './rate_basis.js';
// Phone-side data layer. `db` is an adapter: query(sql, params) -> rows, run(sql, params), batch([[sql, params], ...]) atomic.
// Two kinds of records are kept strictly apart:
//   rows   = the last copy of each register received from the computer (read-only, replaced on sync)
//   local  = entries created on this phone (never touched by a refresh; removed only by the user or retention)
import { newId } from './crypto.js';

export const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT)`,
  `CREATE TABLE IF NOT EXISTS relay_outbox(id TEXT PRIMARY KEY, wire TEXT NOT NULL, status TEXT NOT NULL, result TEXT)`,
  `CREATE TABLE IF NOT EXISTS ledgers(id TEXT PRIMARY KEY, name TEXT NOT NULL, type TEXT NOT NULL, address TEXT DEFAULT '', opening INTEGER DEFAULT 0, hash TEXT, count INTEGER DEFAULT 0, expenses INTEGER DEFAULT 0, total INTEGER DEFAULT 0, pos INTEGER DEFAULT 0)`,
  `CREATE TABLE IF NOT EXISTS rows(id TEXT PRIMARY KEY, ledger_id TEXT NOT NULL, seq INTEGER NOT NULL, date TEXT NOT NULL, voucher TEXT DEFAULT '', description TEXT NOT NULL, category TEXT DEFAULT '', subcategory TEXT DEFAULT '', qty REAL DEFAULT 1, rate REAL, unit TEXT DEFAULT '', amount INTEGER NOT NULL, direction TEXT DEFAULT 'expense', created_at TEXT, updated_at TEXT, att INTEGER DEFAULT 0, note TEXT NOT NULL DEFAULT '')`,
  `CREATE INDEX IF NOT EXISTS idx_rows_ledger ON rows(ledger_id, seq)`,
  `CREATE TABLE IF NOT EXISTS local(id TEXT PRIMARY KEY, ledger_id TEXT NOT NULL, grp TEXT NOT NULL, date TEXT NOT NULL, voucher TEXT DEFAULT '', provisional INTEGER DEFAULT 0, description TEXT NOT NULL, category TEXT DEFAULT '', subcategory TEXT DEFAULT '', qty REAL DEFAULT 1, rate REAL, unit TEXT DEFAULT '', amount INTEGER NOT NULL CHECK(amount>=0), direction TEXT DEFAULT 'expense', created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', error TEXT DEFAULT '', op_id TEXT NOT NULL, sent INTEGER DEFAULT 0, synced_at TEXT, voucher_op TEXT, voucher_new TEXT, note TEXT NOT NULL DEFAULT '')`,
  `CREATE INDEX IF NOT EXISTS idx_local_ledger ON local(ledger_id, status)`,
  `CREATE TABLE IF NOT EXISTS committed_edits(id TEXT PRIMARY KEY,op_id TEXT NOT NULL UNIQUE,ledger_id TEXT NOT NULL,baseline TEXT NOT NULL,patch TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',error TEXT DEFAULT '')`,
  `CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY, expense_id TEXT NOT NULL, path TEXT NOT NULL, name TEXT NOT NULL, mime TEXT NOT NULL, sha256 TEXT NOT NULL, size INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending', error TEXT DEFAULT '', created_at TEXT NOT NULL, synced_at TEXT)`,
  `CREATE TABLE IF NOT EXISTS vouchers(ledger_id TEXT NOT NULL, voucher TEXT NOT NULL, PRIMARY KEY(ledger_id, voucher))`,
  `CREATE TABLE IF NOT EXISTS cats(scope TEXT NOT NULL, pos INTEGER NOT NULL, name TEXT NOT NULL, subs TEXT NOT NULL, PRIMARY KEY(scope, pos))`,
  `CREATE TABLE IF NOT EXISTS sugg(description TEXT PRIMARY KEY, category TEXT, subcategory TEXT, rate REAL, unit TEXT)`,
];
export const RETAIN_DAYS = 90;                    // keep synced phone entries + receipt files this long (restore recovery)
const ROWS_SCHEMA = 3;                            // raise when a rows column is added: forces one full re-pull
const OPEN = "('pending','failed')";              // not yet confirmed by the computer
const ATTENTION = "('conflict','missing')";

export const nowIso = () => { const d = new Date(), p = n => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`; };
export const today = () => nowIso().slice(0, 10);
export const signed = x => x.direction === 'adjustment' ? -x.amount : x.amount;

export class Store {
  constructor(db) { this.db = db; }
  async init() {
    for (const s of SCHEMA) await this.db.run(s, []);
    for(const table of ['rows','local']){
      const fields=await this.db.query('PRAGMA table_info('+table+')',[]);
      if(!fields.some(field=>field.name==='rate_basis'))await this.db.run('ALTER TABLE '+table+' ADD COLUMN rate_basis INTEGER',[]);
      if(!fields.some(field=>field.name==='note'))await this.db.run("ALTER TABLE "+table+" ADD COLUMN note TEXT NOT NULL DEFAULT ''",[]);
      if(!fields.some(field=>field.name==='unpaid'))await this.db.run('ALTER TABLE '+table+' ADD COLUMN unpaid INTEGER DEFAULT 0',[]);   // simple paid/unpaid marker
    }
    const localFields=await this.db.query('PRAGMA table_info(local)',[]);
    if(!localFields.some(field=>field.name==='supplier'))await this.db.run("ALTER TABLE local ADD COLUMN supplier TEXT NOT NULL DEFAULT ''",[]);   // 1.0.14 "Paid to"
    const columns=await this.db.query('PRAGMA table_info(rows)',[]);
    const added=!columns.some(column=>column.name==='revision') || !columns.some(column=>column.name==='supplier');
    if (!columns.some(column=>column.name==='revision')) await this.db.run('ALTER TABLE rows ADD COLUMN revision INTEGER',[]);
    if (!columns.some(column=>column.name==='supplier')) await this.db.run("ALTER TABLE rows ADD COLUMN supplier TEXT NOT NULL DEFAULT ''",[]);   // 1.0.16: Paid to typed on Windows
    // A rows column added by an upgrade is empty for registers pulled before it. Forget the register
    // hashes once so the next sync pulls every register again (1.0.18: Paid to of older pulls, audit M3).
    if (added || Number(await this.meta('rows_schema', 0)) < ROWS_SCHEMA) {
      await this.db.run("UPDATE ledgers SET hash=''", []);
      await this.setMeta('rows_schema', ROWS_SCHEMA);
    }
  }
  /** Runs fn alone: sync's "pick entries + mark sent" and the user's edit/delete of an unsent entry never interleave (audit H9/H10). */
  exclusive(fn) {
    const run = (this._queue || Promise.resolve()).then(() => fn());
    this._queue = run.catch(() => {});
    return run;
  }
  async meta(k, d = null) { const r = await this.db.query('SELECT value FROM meta WHERE key=?', [k]); return r.length ? JSON.parse(r[0].value) : d; }
  async setMeta(k, v) { await this.db.run('INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', [k, JSON.stringify(v)]); }
  async metaAll() { const o = {}; for (const r of await this.db.query('SELECT key,value FROM meta', [])) o[r.key] = JSON.parse(r.value); return o; }

  // ---- registers
  async ledgers() {
    const out = await this.db.query('SELECT * FROM ledgers ORDER BY pos', []);
    const pend = await this.db.query(`SELECT ledger_id, count(*) n, coalesce(sum(CASE WHEN direction='adjustment' THEN -amount ELSE amount END),0) net FROM local l WHERE (status IN ${OPEN} OR status='synced') AND NOT EXISTS(SELECT 1 FROM rows r WHERE r.id=l.id) GROUP BY ledger_id`, []);
    const att = await this.db.query(`SELECT ledger_id, count(*) n FROM local WHERE status IN ${ATTENTION} GROUP BY ledger_id`, []);
    const pm = Object.fromEntries(pend.map(p => [p.ledger_id, p])), am = Object.fromEntries(att.map(p => [p.ledger_id, p.n]));
    return out.map(l => ({ ...l, pending_count: pm[l.id]?.n || 0, pending_net: pm[l.id]?.net || 0, attention: am[l.id] || 0, combined: l.total + (pm[l.id]?.net || 0) }));
  }
  async ledger(id) { return (await this.ledgers()).find(l => l.id === id) || null; }
  async recentEntries() {
    return this.db.query(`
      WITH entries AS (
        SELECT r.id, r.ledger_id, r.description, r.date, r.voucher, r.amount, r.direction,
               r.created_at, 'synced' AS status, 1 AS confirmed, 0 AS sent
        FROM rows r
        UNION ALL
        SELECT l.id, l.ledger_id, l.description, l.date, l.voucher, l.amount, l.direction,
               l.created_at, l.status, 0, l.sent
        FROM local l
        WHERE l.status NOT IN ('discarded','deleted_pc')
          AND NOT EXISTS(SELECT 1 FROM rows r WHERE r.id=l.id)
      ), dated AS (
        SELECT e.*, ledgers.name AS register_name,
               CASE WHEN substr(e.created_at,11,1)='T' AND length(e.created_at)=19
                    THEN julianday(e.created_at,'utc')
                    ELSE julianday(e.created_at) END AS creation_time
        FROM entries e JOIN ledgers ON ledgers.id=e.ledger_id
        WHERE e.created_at GLOB '????-??-??[ T]??:??:??*'
      )
      SELECT * FROM dated WHERE creation_time IS NOT NULL
      ORDER BY creation_time DESC, id LIMIT 5
    `, []);
  }
  /** One list for the register screen: computer rows plus phone entries the computer copy does not contain yet. Never double counts. */
  async view(lid, q = '') {
    const pc = await this.db.query('SELECT * FROM rows WHERE ledger_id=? ORDER BY seq', [lid]);
    const mine = await this.db.query(`SELECT * FROM local l WHERE ledger_id=? AND status<>'discarded' AND status<>'deleted_pc' AND NOT EXISTS(SELECT 1 FROM rows r WHERE r.id=l.id) ORDER BY date, created_at, rowid`, [lid]);
    const own = new Map((await this.db.query(`SELECT id, provisional, voucher_new FROM local WHERE ledger_id=?`, [lid])).map(r => [r.id, r]));
    const files = Object.fromEntries((await this.db.query(`SELECT expense_id, count(*) n, sum(status<>'synced') open FROM files GROUP BY expense_id`, [])).map(f => [f.expense_id, f]));
    const items = [
      // a phone entry that still has no voucher number on the computer keeps its "number pending" mark
      ...pc.map(r => ({ ...r, origin: own.has(r.id) ? 'phone' : 'pc', status: 'synced', confirmed: true, files_open: files[r.id]?.open || 0, provisional: !r.voucher && own.get(r.id)?.provisional ? 1 : 0, voucher_new: own.get(r.id)?.voucher_new || null })),
      ...mine.map(r => ({ ...r, origin: 'phone', confirmed: false, att: files[r.id]?.n || 0, files_open: files[r.id]?.open || 0 })),
    ];
    const m = matcher(q), shown = items.filter(m);
    const led = await this.ledger(lid);
    const unsynced = mine.filter(r => r.status === 'pending' || r.status === 'failed' || r.status === 'synced');
    return {
      ledger: led, items: shown, filtered: !!q.trim(),
      totals: { computer: led ? led.total : 0, unsynced_net: unsynced.reduce((t, r) => t + signed(r), 0), unsynced_count: unsynced.length,
        attention: mine.filter(r => r.status === 'conflict' || r.status === 'missing').length, shown_net: shown.reduce((t, r) => t + signed(r), 0) },
    };
  }

  // ---- phone entries
  /** Save one voucher (one or more lines). Returns the new ids. */
  async saveGroup({ ledger_id, date, voucher = '', provisional = false, lines, files = [], paid_to = '' }) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || isNaN(Date.parse(date))) throw new Error('Please enter a valid date.');
    if (!lines.length) throw new Error('Add at least one line.');
    const grp = newId(), at = nowIso(), stmts = [], ids = [];
    voucher = String(voucher || '').trim().slice(0, 60);
    const supplier = cleanPaidTo(paid_to);
    lines.forEach((ln, i) => {
      const x = cleanLine(ln, i + 1), id = newId(); ids.push(id);
      stmts.push([`INSERT INTO local(id,ledger_id,grp,date,voucher,provisional,description,category,subcategory,qty,rate,unit,amount,direction,created_at,rate_basis,note,supplier,status,op_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'pending',?)`,
        [id, ledger_id, grp, date, voucher, voucher ? 0 : (provisional ? 1 : 0), x.description, x.category, x.subcategory, x.qty, x.rate, x.unit, x.amount, x.direction, at, x.rate_basis, x.note, supplier, newId()]]);
    });
    stmts.push(...this.fileStatements(ids[0], files));
    await this.db.batch(stmts);
    return { ids, grp };
  }
  async local(id) { return (await this.db.query('SELECT * FROM local WHERE id=?', [id]))[0] || null; }
  /** Editing and deleting are only allowed while the computer cannot have the entry. */
  canChange(r) { return !!r && (r.status === 'pending' || r.status === 'failed') && !r.sent; }
  updateLocal(id, patch, files = []) { return this.exclusive(() => this._updateLocal(id, patch, files)); }
  async _updateLocal(id, patch, files) {
    const r = await this.local(id); if (!this.canChange(r)) throw new Error('This entry is already with the computer and can only be changed there.');
    const x = cleanLine({ ...r, ...patch }, 1), date = patch.date || r.date, voucher = String(patch.voucher ?? r.voucher).trim().slice(0, 60);
    const supplier = cleanPaidTo(patch.paid_to ?? r.supplier);
    await this.db.batch([[`UPDATE local SET date=?,voucher=?,provisional=?,description=?,category=?,subcategory=?,qty=?,rate=?,unit=?,amount=?,direction=?,rate_basis=?,note=?,supplier=?,status='pending',error='' WHERE id=?`,
      [date, voucher, voucher ? 0 : r.provisional, x.description, x.category, x.subcategory, x.qty, x.rate, x.unit, x.amount, x.direction, x.rate_basis, x.note, supplier, id]], ...this.fileStatements(id, files)]);
  }
  async committedEdit(id) {
    return (await this.db.query('SELECT * FROM committed_edits WHERE id=?',[id]))[0] || null;
  }
  async canEditCommitted(baseline, own) {
    return Number.isSafeInteger(baseline.revision) &&
      (own?.status === 'synced' || await this.meta('register_edits', false) === true);
  }
  async queueCommittedEdit(baseline, patch, files = []) {
    const own=await this.local(baseline.id);
    const [cached]=await this.db.query('SELECT ledger_id,revision FROM rows WHERE id=?',[baseline.id]);
    if (!cached || cached.ledger_id!==baseline.ledger_id || cached.revision!==baseline.revision ||
        !await this.canEditCommitted(baseline,own)) throw new Error('Sync with Windows or check this phone’s register editing permission.');
    const epoch=await this.meta('epoch');
    if (baseline.editEpoch!==undefined && baseline.editEpoch!==epoch) throw new Error('Windows restored a backup. Reopen the current entry before editing.');
    const clean=cleanLine({...baseline,...patch},1);
    const date=patch.date;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isFinite(Date.parse(date))) throw new Error('Enter a valid expense date.');
    const fields=['date','voucher','description','category','subcategory','qty','rate','unit','amount','direction','created_at','updated_at','note'];
    const expected=Object.fromEntries(fields.map(k=>[k,baseline[k]??null]));
    if (!Number.isSafeInteger(baseline.revision)) throw new Error('Sync with Windows before editing this entry.');
    expected.revision=baseline.revision;
    expected.epoch=epoch;
    expected.registerEdit=own?.status!=='synced';
    await this.db.batch([['INSERT INTO committed_edits(id,op_id,ledger_id,baseline,patch) VALUES(?,?,?,?,?)',
      [baseline.id,newId(),baseline.ledger_id,JSON.stringify(expected),JSON.stringify({...clean,...(clean.rate_basis==null && baseline.rate_basis==null ? {rate_basis:undefined} : {}),date})]], ...this.fileStatements(baseline.id, files)]);
  }
  async discardCommittedEdit(id) {
    await this.db.run("DELETE FROM committed_edits WHERE id=? AND status IN ('conflict','failed')",[id]);
  }
  deleteLocal(id) {
    return this.exclusive(async () => {
      const r = await this.local(id); if (!this.canChange(r)) throw new Error('This entry is already with the computer and can only be deleted there.');
      const files = await this.db.query('SELECT path FROM files WHERE expense_id=?', [id]);
      await this.db.batch([['DELETE FROM files WHERE expense_id=?', [id]], ['DELETE FROM local WHERE id=?', [id]]]);
      return files.map(f => f.path);
    });
  }
  /** "Remove from phone" for a conflict/missing entry. Its receipts can never be sent: they are dropped too. Returns their file paths (audit M2). */
  async discard(id) {
    const r = await this.local(id); if (!r || !['conflict', 'missing'].includes(r.status)) return [];
    const files = await this.db.query("SELECT path FROM files WHERE expense_id=? AND status<>'synced'", [id]);
    await this.db.batch([[`UPDATE local SET status='discarded' WHERE id=? AND status IN ${ATTENTION}`, [id]], ["DELETE FROM files WHERE expense_id=? AND status<>'synced'", [id]]]);
    return files.map(f => f.path);
  }
  /** 1.0.25: everything the sync bar counts as failed or needing review, each with its reason, for the Needs attention screen. */
  /** 2.9.x: this phone's entries still without a voucher number, with the numbers they would get from the numbers the
   *  computer reserved for this phone: one number for each date in a register (the owner's habit), oldest first. */
  async missingVouchers() {
    const ledgers = await this.db.query('SELECT id,name,type FROM ledgers', []);
    const names = Object.fromEntries(ledgers.map(l => [l.id, l.name]));
    const plotIds = new Set(ledgers.filter(l => l.type === 'plot').map(l => l.id));
    const rows = (await this.db.query(`SELECT id,ledger_id,date,description,amount FROM local WHERE trim(coalesce(voucher,''))='' AND voucher_new IS NULL
      AND status NOT IN ('discarded','deleted_pc','conflict','missing') ORDER BY ledger_id,date,created_at`, []))
      .filter(r => plotIds.has(r.ledger_id));
    const out = [], short = [];
    for (const lid of [...new Set(rows.map(r => r.ledger_id))]) {
      const free = await this.freeVouchers(lid), byDate = new Map();
      for (const r of rows.filter(x => x.ledger_id === lid)) {
        if (!byDate.has(r.date)) byDate.set(r.date, free.shift() || null);
        out.push({ ...r, register: names[lid] || '', voucher: byDate.get(r.date) });
      }
      if (out.some(r => r.ledger_id === lid && !r.voucher)) short.push(names[lid] || '');
    }
    return { items: out, short };
  }
  /** Give the numbers missingVouchers() showed; entries that got no number (not enough reserved) are left as they are. */
  async assignMissingVouchers(plan) {
    let n = 0;
    for (const [id, voucher] of plan) { if (voucher) { await this.assignVoucher(id, voucher); n++; } }
    return n;
  }
  async attention() {
    const names = Object.fromEntries((await this.db.query('SELECT id,name FROM ledgers', [])).map(l => [l.id, l.name]));
    const entries = (await this.db.query(`SELECT id,ledger_id,date,description,amount,direction,status,error FROM local WHERE status='failed' OR status IN ${ATTENTION} ORDER BY created_at DESC`, []))
      .map(r => ({ ...r, register: names[r.ledger_id] || '' }));
    const edits = (await this.db.query("SELECT id,ledger_id,baseline,status,error FROM committed_edits WHERE status IN ('conflict','failed')", [])).map(e => {
      let b = {}; try { b = JSON.parse(e.baseline); } catch {}
      return { id: e.id, ledger_id: e.ledger_id, register: names[e.ledger_id] || '', description: b.description || '', date: b.date || '', amount: b.amount, status: e.status, error: e.error };
    });
    const files = (await this.db.query(`SELECT f.id,f.expense_id,f.name,f.status,f.error,coalesce(l.description,r.description,'') description,coalesce(l.ledger_id,r.ledger_id,'') ledger_id
      FROM files f LEFT JOIN local l ON l.id=f.expense_id LEFT JOIN rows r ON r.id=f.expense_id WHERE f.status IN ('failed','conflict') ORDER BY f.created_at DESC`, []))
      .map(f => ({ ...f, register: names[f.ledger_id] || '' }));
    return { entries, edits, files };
  }
  /** "Send again" for one receipt the computer did not take. It goes back into the queue for the next sync. */
  async retryFile(id) { await this.db.run("UPDATE files SET status='pending', error='' WHERE id=? AND status IN ('failed','conflict')", [id]); }
  async resend(id) { await this.db.run(`UPDATE local SET status='pending', sent=0, error='', op_id=? WHERE id=? AND status='missing'`, [newId(), id]); await this.db.run(`UPDATE files SET status='pending', error='' WHERE expense_id=?`, [id]); }
  /** Give a number to an entry saved without one. Before sync it is a plain edit; after sync it becomes a one-time operation. */
  assignVoucher(id, voucher) { return this.exclusive(() => this._assignVoucher(id, voucher)); }
  async _assignVoucher(id, voucher) {
    voucher = String(voucher || '').trim().slice(0, 60); if (!voucher) throw new Error('Enter a voucher number.');
    const r = await this.local(id); if (!r) throw new Error('Entry not found.');
    if (r.voucher) throw new Error('This entry already has a voucher number.');
    if (this.canChange(r)) await this.db.run('UPDATE local SET voucher=?, provisional=0 WHERE id=?', [voucher, id]);
    else await this.db.run('UPDATE local SET voucher_new=?, voucher_op=? WHERE id=?', [voucher, newId(), id]);
  }
  fileStatements(expense_id, files) {
    return files.map(f => {
      const id = newId();
      return ['INSERT INTO files(id,expense_id,path,name,mime,sha256,size,created_at) VALUES (?,?,?,?,?,?,?,?)',
        [id,expense_id,f.path,f.name,f.mime,f.sha256,f.size,nowIso()]];
    });
  }
  async addFiles(expense_id, files) {
    const known = await this.db.query('SELECT id FROM rows WHERE id=? UNION SELECT id FROM local WHERE id=? AND status NOT IN (\'discarded\',\'deleted_pc\')', [expense_id,expense_id]);
    if (!known.length) throw new Error('This entry is no longer available on this phone.');
    const stmts=this.fileStatements(expense_id,files);
    if (stmts.length) await this.db.batch(stmts);
    return stmts.map(s=>s[1][0]);
  }
  async addFile(expense_id, f) { return (await this.addFiles(expense_id,[f]))[0]; }
  async filesFor(expense_id) { return this.db.query('SELECT * FROM files WHERE expense_id=? ORDER BY created_at', [expense_id]); }
  async removeFile(id) { const f = (await this.db.query('SELECT * FROM files WHERE id=?', [id]))[0]; if (!f) return null; if (f.status === 'synced') throw new Error('This receipt is already on the computer.'); await this.db.run('DELETE FROM files WHERE id=?', [id]); return f.path; }

  // ---- voucher numbers reserved for this phone
  async freeVouchers(lid) {
    const held = (await this.db.query('SELECT voucher FROM vouchers WHERE ledger_id=?', [lid])).map(r => r.voucher);
    const used = new Set((await this.db.query(`SELECT voucher FROM local WHERE ledger_id=? AND voucher<>'' UNION SELECT voucher_new FROM local WHERE ledger_id=? AND voucher_new IS NOT NULL`, [lid, lid])).map(r => r.voucher.toLowerCase()));
    const num = v => Number((/(\d+)$/.exec(v) || [0, 0])[1]);
    return held.filter(v => !used.has(v.toLowerCase())).sort((a, b) => num(a) - num(b));
  }
  async categories(scope) { return (await this.db.query('SELECT name, subs FROM cats WHERE scope=? ORDER BY pos', [scope])).map(c => ({ name: c.name, subs: JSON.parse(c.subs) })); }
  async suggestions() { return this.db.query('SELECT * FROM sugg', []); }
  /** Names typed in "Paid to" on this phone, most recent first (for the field's suggestions). */
  async paidToNames() { return (await this.db.query(`SELECT supplier, max(created_at) at FROM local WHERE supplier<>'' AND status<>'discarded' GROUP BY supplier ORDER BY at DESC LIMIT 200`, [])).map(r => r.supplier); }
  // Smart entry help: past expenses whose description contains `word`, newest first. The computer's rows plus this
  // phone's entries not yet on it (same rule as totals: no conflicts, nothing discarded). Read-only.
  async assistHistory(word, exclude = '', limit = 600) {
    const letters = String(word || '').toLowerCase().replace(/[^a-z؀-ۿ]/g, '');   // itemKey words are letters only
    if (!letters) return [];
    const like = '%' + letters + '%';
    return this.db.query(`SELECT x.* FROM (
        SELECT r.id,r.date,r.description,r.amount,r.qty,r.rate,r.rate_basis,r.unit,r.created_at,g.name ledger FROM rows r LEFT JOIN ledgers g ON g.id=r.ledger_id
          WHERE r.direction='expense' AND lower(r.description) LIKE ? AND r.id<>?
        UNION ALL
        SELECT l.id,l.date,l.description,l.amount,l.qty,l.rate,l.rate_basis,l.unit,l.created_at,g.name ledger FROM local l LEFT JOIN ledgers g ON g.id=l.ledger_id
          WHERE l.direction='expense' AND lower(l.description) LIKE ? AND l.id<>?
            AND (l.status IN ${OPEN} OR l.status='synced') AND NOT EXISTS(SELECT 1 FROM rows r WHERE r.id=l.id)
      ) x ORDER BY x.date DESC, x.created_at DESC LIMIT ?`, [like, exclude || '', like, exclude || '', limit]);
  }
  async counts() {
    const one = async sql => (await this.db.query(sql, []))[0].n;
    return { pending: await one(`SELECT count(*) n FROM local WHERE status='pending'`), failed: await one(`SELECT count(*) n FROM local WHERE status='failed'`),
      attention: await one(`SELECT count(*) n FROM local WHERE status IN ${ATTENTION}`) + await one("SELECT count(*) n FROM committed_edits WHERE status IN ('conflict','failed')"), edits_waiting: await one("SELECT count(*) n FROM committed_edits WHERE status IN ('pending','accepted')"), files: await one(`SELECT count(*) n FROM files f WHERE status='pending' AND NOT EXISTS(SELECT 1 FROM local l WHERE l.id=f.expense_id AND l.status IN ('conflict','discarded','deleted_pc'))`),
      files_failed: await one(`SELECT count(*) n FROM files WHERE status IN ('failed','conflict')`), provisional: await one(`SELECT count(*) n FROM local l WHERE provisional=1 AND voucher='' AND voucher_new IS NULL AND status NOT IN ('discarded','deleted_pc') AND NOT EXISTS(SELECT 1 FROM rows r WHERE r.id=l.id AND r.voucher<>'')`) };
  }
}

/** Default category for a new line: a neutral one when the computer's list has it, else the first, else "Other". */
export function defaultCategory(cats) {
  return (cats || []).find(c => /^(other|others|misc|miscellaneous|general)$/i.test(c.name))?.name || (cats || [])[0]?.name || 'Other';
}

/** "Paid to": who received the money. Optional; Windows keeps it as the entry's supplier name (max 150). */
export function cleanPaidTo(value) {
  const name = String(value ?? '').replace(/\s+/g, ' ').trim();
  if (name.length > 150) throw new Error('“Paid to” is too long (150 characters at most).');
  return name;
}

export function cleanLine(ln, n) {
  const where = n > 1 ? `Line ${n}: ` : '';
  const description = String(ln.description || '').replace(/\s+/g, ' ').trim();
  if (!description) throw new Error(where + 'Please enter a description.');
  if (description.length > 500) throw new Error(where + 'Description is too long.');
  const amount = Math.round(Number(ln.amount));
  if (ln.amount === '' || ln.amount == null || !Number.isFinite(amount) || amount < 0 || amount > 1e13) throw new Error(where + 'Please enter a valid amount.');
  const qty = ln.qty === '' || ln.qty == null ? 1 : Number(ln.qty);
  if (!Number.isFinite(qty) || qty <= 0) throw new Error(where + 'Quantity must be more than zero.');
  const rate = ln.rate === '' || ln.rate == null ? null : Number(ln.rate);
  if (rate !== null && (!Number.isFinite(rate) || rate < 0)) throw new Error(where + 'Rate must be a number.');
  const unit = String(ln.unit || '').replace(/\s+/g, ' ').trim();
  if (unit.length > 20 || (unit && !/^[^\d\W][\w .\-/²³]*$/u.test(unit))) throw new Error(where + 'Unit should be a word such as bag, ton, cft or trolley.');
  const direction = ln.direction === 'adjustment' ? 'adjustment' : 'expense';
  const rate_basis=readBasis(ln.rate_basis);
  if(rate_basis!==null && rate===null)throw new Error(where+'Enter the quoted rate.');
  const note=String(ln.note || '').replace(/\r\n/g,'\n').replace(/\r/g,'\n').split('\n').map(line=>line.trim()).join('\n').replace(/^\n+|\n+$/g,'');
  if(note.length>1000)throw new Error(where+'Note is too long (1000 characters max).');
  return { description, amount, qty, rate, unit, direction, rate_basis, note, category: String(ln.category || '').replace(/\s+/g, ' ').trim().slice(0, 80) || 'Other', subcategory: String(ln.subcategory || '').replace(/\s+/g, ' ').trim().slice(0, 80) };
}

// Keep amount and voucher matching in step with Windows register search and exports.
const AMOUNT_QUERY = String.raw`(?:rs\.?\s*)?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?`;
const AMOUNT_ALTERNATIVE = new RegExp(String.raw`\s*(${AMOUNT_QUERY}(?=\s*(?:[,|]|$))|[^,|]+)`, 'g');
const EXACT_AMOUNT = new RegExp('^' + AMOUNT_QUERY + '$');

function amountKey(raw) {
  const [mantissa, exponent = '0'] = String(raw).split('e');
  const [whole, fraction = ''] = mantissa.split('.');
  const digits = (whole + fraction).replace(/^0+/, '');
  const significant = digits.replace(/0+$/, '');
  return significant ? significant + ':' + (+exponent - fraction.length + digits.length - significant.length) : '0';
}

export function matcher(q) {
  q = String(q || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const alts = Array.from(q.matchAll(AMOUNT_ALTERNATIVE), match => match[1].trim()).filter(Boolean);
  if (!alts.length) return () => true;
  const tests = alts.map(a => {
    if (EXACT_AMOUNT.test(a)) {
      const key = amountKey(a.replace(/^rs\.?\s*/, '').replace(/,/g, ''));
      return x => x.amount != null && amountKey(x.amount) === key;
    }
    if (a.startsWith('voucher:')) {
      const voucher = a.slice(8).trim();
      return x => String(x.voucher || '').trim().toLowerCase() === voucher;
    }
    const words = a.split(' '); return (x, t) => words.every(w => t.includes(w));
  });
  return x => {
    const date = x.date || '';
    const text = [x.description, x.note, x.voucher, x.category, x.subcategory, x.supplier, date, date.split('-').reverse().join('/')]
      .join(' ').toLowerCase();
    return tests.some(test => test(x, text));
  };
}
