export const RELAY_RELEASE_ENABLED = false;   // off in 1.0.18 as in 1.0.17 (owner 2026-12-03): no relay settings shown
import { RelayClient } from './relay.js';
// Sync engine. The computer is the authority; the phone only adds entries and receipts.
// http(url, jsonBody, timeoutMs) -> {status, data}  (throws on network failure)
// files.read(path) -> Uint8Array
import { seal, unseal, b64, unb64, randomBytes, newId, sha256Hex } from './crypto.js';
import { nowIso, RETAIN_DAYS } from './store.js';
// "Paid to" (1.0.14) travels as Windows' supplier details; Windows has accepted them on create since 2.6.6.
const paidTo = r => (r.supplier ? { supplier: { name: r.supplier } } : {});

export const PROTOCOL = 1;
const CHUNK = 256 * 1024;
const PUSH_BATCH = 40;                   // Windows MAX_OPS is 200; every push stays well below it
const RESERVE = 5;                       // unused voucher numbers to hold per Plot register the user works in
export class SyncUnavailable extends Error {}
export class SyncStop extends Error { constructor(code, msg) { super(msg || code); this.code = code; } }
const MESSAGES = {
  not_paired: 'Pair this phone with the computer first.',
  unreachable: 'The computer was not found. Make sure the phone and the computer are on the same Wi‑Fi and Diwan-e-Hisaab is open.',
  revoked: 'This phone was removed on the computer. Pair again to continue.',
  unknown_device: 'The computer does not recognise this phone. Pair again to continue.',
  disabled: 'Phone access is turned off on the computer.',
  protocol: 'This app and the computer need the same Diwan-e-Hisaab version. Update both before syncing.',
  note: 'Update Windows to save notes. Nothing was sent or lost.',
  wrong_computer: 'A different Diwan-e-Hisaab computer answered. Sync was stopped.',
  bad_reply: 'The reply from the computer could not be verified.',
};

/** A plain message for a sync error (SyncStop codes, or the error's own text). */
export const syncMessage = e => e instanceof SyncStop ? (MESSAGES[e.code] || e.message) : (e && e.message) || String(e);

/** HMAC-SHA256(pinKey, "kb-pin-v1|pc-confirm|<id>|<commit>") in base64: Windows' proof that it holds the PIN-derived key. */
export async function pinProof(pinKey, id, commit) {
  const k = await crypto.subtle.importKey('raw', pinKey, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64(new Uint8Array(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode('kb-pin-v1|pc-confirm|' + id + '|' + commit))));
}
const MISSING = 'This entry is no longer on the computer (its data may have been restored from a backup).';

export function parsePairing(text) {
  const p = String(text || '').trim().split('|');
  if (p.length < 4 || p[0] !== 'kbpair1' || !/^[0-9a-f]{8,64}$/.test(p[1]) || !/^[\d.]+:\d+$/.test(p[2])) throw new Error('This is not a Diwan-e-Hisaab pairing code.');
  let key; try { key = unb64(p[3]); } catch (e) { key = null; }
  if (!key || key.length !== 32) throw new Error('This is not a Diwan-e-Hisaab pairing code.');
  const tail = p[5] ? manualBase(String(p[5]).includes('://') ? p[5] : 'http://' + p[5]) : '';
  return { server_id: p[1], base: 'http://' + p[2], key, name: p[4] || 'Computer', tail };
}

/** A manual remote address for Tailscale. Never guess one: the owner types the PC's tailnet address. */
export function manualBase(raw) {
  const s = String(raw || '').trim().replace(/\/+$/, '');
  if (!s) return '';
  let u; try { u = new URL(s); } catch (e) { throw new Error('Enter the full address, for example http://100.x.y.z:8765'); }
  if (u.protocol !== 'http:') throw new Error('Use an http:// address. Tailscale already encrypts the tunnel.');
  if (u.username || u.password || u.search || u.hash || (u.pathname && u.pathname !== '/')) throw new Error('Use only the address and port, with no extra path.');
  const host = u.hostname.toLowerCase();
  if (!(host.startsWith('100.') || host.endsWith('.ts.net'))) throw new Error('Enter a Tailscale address (100.x.x.x or a .ts.net name).');
  const port = Number(u.port || 80);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('Enter a valid port.');
  return `http://${host}:${port}`;
}

/** A failed receipt reply that Windows will accept later (audit M2 review): hash_mismatch, disk space, or anything Windows
 *  says it kept for a retry. Windows 2.8.1 sends the disk-space reply without a reason, so its wording is also recognised. */
export const retryable = r => !!r && (r.retry === true || ['hash_mismatch', 'disk_space'].includes(r.reason) || (!r.reason && /\bretained\b/i.test(String(r.error || ''))));

export class SyncEngine {
  constructor({ store, http, files, appVersion = '1.0.0', deviceName = 'Android phone', discover = null, onChange = () => {} }) {
    Object.assign(this, { store, http, files, appVersion, deviceName, discover, onChange }); this.busy = null; this.progress = ''; this.activeBase = null;
  }
  async state() {
    const m = await this.store.metaAll();
    return { paired: !!m.device_key, pc_name: m.pc_name || '', base: m.base || '', manual_base: m.manual_base || '', last_sync: m.last_sync || null, last_error: m.last_error || '', epoch_notice: m.epoch_notice || '', syncing: !!this.busy, progress: this.progress };
  }
  // ---- pairing
  // confirmLoss(count) -> Promise<boolean>: asked before pairing with a DIFFERENT computer would drop proposed edits (1.0.18)
  async pair(text, confirmLoss = null) {
    const p = parsePairing(text);
    await this._confirmLoss(p.server_id, confirmLoss);
    return this._finishPair(p);
  }
  async startPin(base, pin) {
    if (!/^\d{6}$/.test(pin)) throw new Error('Enter the six digits shown on the computer.');
    const curve = { name: 'ECDH', namedCurve: 'P-256' };
    const keys = await crypto.subtle.generateKey(curve, false, ['deriveBits']);
    const phone = new Uint8Array(await crypto.subtle.exportKey('raw', keys.publicKey));
    const commit = b64(new Uint8Array(await crypto.subtle.digest('SHA-256', phone)));
    const request = async data => {
      let r;
      try { r = await this.http(base + '/api/sync', { v: 1, ...data }, 5000); }
      catch (e) { throw new Error('The computer could not be reached. Check Wi-Fi and try again.'); }
      if (r.status !== 200) throw new Error(r.status === 429 ? 'Too many attempts. Open Pair Phone again on the computer.'
        : r.status === 409 ? 'Another request is waiting on the computer. Check Pair Phone.'
        : 'The PIN session has closed. Open Pair Phone again on the computer.');
      return r.data;
    };
    const offer = await request({ pin: 'offer', commit });
    if (!/^[a-f0-9]{32}$/.test(offer.id) || !/^[a-f0-9]{8,64}$/.test(offer.server_id)) throw new Error(MESSAGES.bad_reply);
    // 1.0.18 (audit H1): the computer must prove it knows the PIN before this phone sends anything sealed with it.
    // A computer that cannot do that (older Windows, or an impostor on the Wi-Fi) is never sent the phone's key.
    if (offer.confirm !== 1) throw new Error('Update Diwan-e-Hisaab on the computer to pair with a PIN, or scan the QR code instead.');
    const pc = unb64(offer.public);
    const publicKey = await crypto.subtle.importKey('raw', pc, curve, false, []);
    const shared = await crypto.subtle.deriveBits({ name: 'ECDH', public: publicKey }, keys.privateKey, 256);
    const encoder = new TextEncoder();
    const prefix = encoder.encode('kb-pin-v1|' + offer.id + offer.server_id);
    const context = new Uint8Array(prefix.length + phone.length + pc.length);
    context.set(prefix); context.set(phone, prefix.length); context.set(pc, prefix.length + phone.length);
    const ikm = await crypto.subtle.importKey('raw', shared, 'HKDF', false, ['deriveBits']);
    const material = await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt: encoder.encode(pin), info: context }, ikm, 288);
    await request({ pin: 'reveal', id: offer.id, public: b64(phone) });
    const key = new Uint8Array(material, 0, 32);
    let sealed = null;
    return {
      server_id: offer.server_id,   // lets the screen ask about editsLostOnRepair() before Connect
      match: String(new DataView(material).getUint32(32) % 100000000).padStart(8, '0'),
      finish: async () => {
        // The sealed request is made once and only its SHA-256 is sent first: a hash of random ciphertext cannot be
        // used to test PIN guesses. The computer answers with an HMAC that only a holder of the PIN-derived key can make.
        sealed = sealed || await this._pairRequest(key);
        const digest = await this._pinCommit(sealed.env);
        const confirm = await request({ pin: 'confirm', id: offer.id, commit: digest });
        if (confirm.waiting) return null;
        const expected = await pinProof(key, offer.id, digest);
        if (typeof confirm.proof !== 'string' || confirm.proof !== expected) throw new Error('The computer could not prove it shows this PIN. Pairing was stopped; nothing was sent.');
        return this._finishPair({ server_id: offer.server_id, base, key, name: 'Computer', id: offer.id }, sealed);
      },
    };
  }
  async _pairRequest(pairKey) {
    const device_id = newId(), key = randomBytes(32);
    return { device_id, key, env: await seal(pairKey, { device_id, name: this.deviceName, key: b64(key), protocol: PROTOCOL, app_version: this.appVersion }, 'kbsync1|pair') };
  }
  async _pinCommit(env) { return b64(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(env.n + '|' + env.c)))); }
  /** Proposed edits that pairing with `server_id` would discard: they belong to the old computer. 0 for the same computer or a first pairing. */
  async editsLostOnRepair(server_id) {
    const old = await this.store.meta('server_id');
    if (!old || old === server_id) return 0;
    return (await this.store.db.query('SELECT count(*) n FROM committed_edits', []))[0].n;
  }
  async _confirmLoss(server_id, confirmLoss) {
    if (!confirmLoss) return;
    const n = await this.editsLostOnRepair(server_id);
    if (n && !await confirmLoss(n)) throw new SyncStop('pair_cancelled', 'Pairing was cancelled. Nothing was changed on this phone.');
  }
  async _finishPair(p, sealed = null) {
    const { device_id, key, env } = sealed || await this._pairRequest(p.key);
    const body = { v: 1, ...(p.id ? { pin: 'finish', id: p.id } : { pair: 1 }), ...env };
    let r = null;
    for (const base of [p.base, p.tail].filter(Boolean)) {
      try { r = await this.http(base + '/api/sync', body, 8000); break; } catch (e) { /* try the other address */ }
    }
    if (!r) throw new Error('The computer was not reached. Make sure both are on the same Wi‑Fi and try again.');
    if (r.status !== 200) throw new Error(r.data?.error === 'device_limit'
      ? 'The computer already has 20 paired phones. Remove an old one in Phone Access on Windows, then pair again.'
      : r.status === 403 ? 'This pairing code has expired or was already used. Show a new one on the computer.' : 'Pairing was refused by the computer.');
    if (p.id && r.data?.waiting) return null;
    let reply; try { reply = await unseal(p.key, r.data, 'kbsync1|pairres|' + env.n); } catch (e) { throw new Error(MESSAGES.bad_reply); }
    if (reply.server_id !== p.server_id) throw new Error(MESSAGES.wrong_computer);
    if (p.id && reply.pc_name) p.name = reply.pc_name;
    const old = await this.store.meta('server_id');
    // manual_base is always rewritten: an address from an earlier pairing must never outlive it (Tailscale stays hidden in 1.0.18)
    const meta = { device_id, device_key: b64(key), server_id: p.server_id, base: p.base, manual_base: p.tail || '', pc_name: p.name, epoch: reply.epoch, last_error: '', ctr: Date.now() };
    const discarded = await this.editsLostOnRepair(p.server_id);
    for (const [k, v] of Object.entries(meta)) await this.store.setMeta(k, v);
    this.activeBase = null;
    if (old && old !== p.server_id) {
      // a different computer: drop its cached copy and snapshots; phone entries stay
      await this.store.db.batch([
        ['DELETE FROM rows', []],
        ['DELETE FROM ledgers', []],
        ['DELETE FROM vouchers', []],
        ['DELETE FROM committed_edits', []],
        ['DELETE FROM relay_outbox', []],   // queued relay messages belong to the old computer
        ['DELETE FROM cats', []],
        ['DELETE FROM sugg', []],
      ]);
    }
    this.onChange(); return { name: p.name, discarded };
  }
  async unpair() { for (const k of ['device_key', 'device_id', 'manual_base']) await this.store.db.run('DELETE FROM meta WHERE key=?', [k]); this.activeBase = null; this.onChange(); }

  // ---- sealed request
  async _reserveCounters(m, count = 1) {
    const first = Math.max((this._ctr || 0) + 1, Number(m.ctr || 0) + 1, Date.now());
    this._ctr = first + count - 1;
    // Persist the high-water mark before sending any request, including a subnet probe.
    await this.store.setMeta('ctr', this._ctr);
    return first;
  }
  call(route, body = {}, { base = null, timeout = 30000, m = null, result = false } = {}) {
    return this._serial(async () => {
      m = m || await this.store.metaAll();
      if (!m.device_key) throw new SyncStop('not_paired');
      const ctr = await this._reserveCounters(m);
      // connect() picks the reachable address (Tailscale or LAN) once; every request then uses it.
      return this._send(route, body, { base: base || this.activeBase || m.base, timeout, m, ctr, result });
    });
  }
  /** Store lock for picking + marking entries (a minimal store without one runs fn directly). */
  _exclusive(fn) { return this.store.exclusive ? this.store.exclusive(fn) : fn(); }
  /** Sealed requests go one at a time: Windows refuses a counter lower than the last one it saw as a replay (audit L9). */
  _serial(fn) {
    const run = (this._calls || Promise.resolve()).then(() => fn());
    this._calls = run.catch(() => {});
    return run;
  }
  // ---- Shared Bill: metadata only. The phone holds no group data; Windows
  // validates eligibility, previews the exact total and performs the write.
  // An op id is created once per Confirm so a retry returns the stored result.
  async sharedBillList(ledgerId) { return this.call('sb_list', { ledger_id: ledgerId }); }
  async sharedBillForEntry(expenseId) { return this.call('sb_entry', { expense_id: expenseId }); }
  async sharedBillPreview(groupId, ledgerId, expenseIds) {
    return this.call('sb_preview', { group_id: groupId, ledger_id: ledgerId, expense_ids: expenseIds });
  }
  async sharedBillAdd(groupId, ledgerId, expenseIds, opId = newId()) {
    return this.call('sb_add', { op_id: opId, group_id: groupId, ledger_id: ledgerId, expense_ids: expenseIds });
  }
  // ---- Accounting guide (Windows 2.8.4+): the computer answers how-to questions with its own guide and the AI it
  // uses (its model or the owner's AI server). ai_ask returns at once; the answer is fetched with ai_answer while it
  // grows, so other sealed requests are never held up. Read-only: nothing is written on either side.
  // mode 'auto' (Windows 2.8.5+, 1.0.20): routine questions too; the computer's AI server explains its own figures for a
  // spending question, or gives a general answer. Older Windows ignore it and answer as before.
  async aiAsk(q, force = false) {
    const body = { q, force, mode: 'auto' };
    try { return await this.call('ai_ask', body, { timeout: 15000 }); }
    catch (e) { if (!(e instanceof SyncUnavailable)) throw e; await this.connect(); return this.call('ai_ask', body, { timeout: 15000 }); }
  }
  aiAnswer(id) { return this.call('ai_answer', { id }, { timeout: 15000 }); }
  aiStop(id) { return this.call('ai_stop', { id }, { timeout: 8000 }); }
  // The owner's verdict on an answer (2.8.5+): saved on the computer only, to teach its AI server.
  aiRate(id, good, better = '') { return this.call('ai_rate', { id, good: !!good, better: String(better || '').slice(0, 1000) }, { timeout: 15000 }); }
  // result: the reply is a per-item result ({status, error}); a refused receipt is a result, not a failed sync (audit M2).
  async _send(route, body, {base, timeout, m, ctr, result = false}) {
    const key = unb64(m.device_key);
    const env = await seal(key, { ctr, protocol: PROTOCOL, route, body }, 'kbsync1|req|' + m.device_id);
    let r;
    try {
      r = await this.http((base || m.base) + '/api/sync', { v: 1, d: m.device_id, ...env }, timeout);
    } catch (cause) {
      throw new SyncUnavailable('The computer could not be reached.', { cause });
    }
    if (r.status !== 200) {
      const code = r.data && r.data.error;
      if (code === 'revoked' || code === 'unknown_device' || code === 'disabled') throw new SyncStop(code);
      throw new Error('The computer answered with an error (' + (code || r.status) + ').');
    }
    let out; try { out = await unseal(key, r.data, 'kbsync1|res|' + m.device_id + '|' + env.n); } catch (e) { throw new SyncStop('bad_reply'); }
    if (out.error === 'protocol') throw new SyncStop('protocol');
    if (out.error && !(result && typeof out.status === 'string')) throw new Error(out.message || out.error);
    return out;
  }
  /** One pairing stores both addresses. Try Tailscale, then LAN, then the LAN subnet. Only the real computer can answer a sealed hello. */
  async connect() {
    const m = await this.store.metaAll();
    if (!m.device_key) throw new SyncStop('not_paired');
    const check = async (base, timeout, ctr) => {
      const h = ctr === undefined ? await this.call('hello', {}, {base, timeout, m})
        : await this._send('hello', {}, {base, timeout, m, ctr});
      if (h.server_id !== m.server_id) throw new SyncStop('wrong_computer');
      return h;
    };
    const candidates = [m.manual_base, m.base].filter((b, i, a) => b && a.indexOf(b) === i);
    for (const base of candidates) {
      try { const h = await check(base, 5000); this.activeBase = base; return h; }
      catch (e) { if (e instanceof SyncStop) throw e; }
    }
    // The phone may have moved to a different Wi-Fi subnet. Ask the native adapter
    // to find the paired computer locally before falling back to the old subnet scan.
    // Another KharchaBook computer on the same Wi-Fi answers unknown_device / wrong_computer (or an unreadable reply):
    // skip it and keep looking, in discovery and in the subnet scan. Its answer is reported only when the paired computer is not found.
    const OTHER = ['bad_reply', 'unknown_device', 'wrong_computer'];
    let other = null;
    if (this.discover) {
      try {
        for (const base of await this.discover()) {
          if (candidates.includes(base)) continue;
          try { const h = await check(base, 2500); await this.store.setMeta('base', base); this.activeBase = base; return h; }
          catch (e) {
            if (!(e instanceof SyncStop)) continue;
            if (OTHER.includes(e.code)) { other = other || e; continue; }
            throw e;
          }
        }
      } catch (e) { if (e instanceof SyncStop) throw e; /* discovery unavailable: use the older path */ }
    }
    const mm = /^http:\/\/(\d+\.\d+\.\d+)\.(\d+):(\d+)$/.exec(m.base || '');
    if (!mm || mm[1].startsWith('100.')) throw other || new SyncStop('unreachable');
    this.progress = 'Looking for the computer…'; this.onChange();
    const hosts = []; for (let i = 1; i < 255; i++) if (String(i) !== mm[2]) hosts.push(`http://${mm[1]}.${i}:${mm[3]}`);
    let found = null, stop = null;
    await this._serial(async () => {   // no other sealed request may overtake the probe counters
      let probeCounter = await this._reserveCounters(m, hosts.length);
      const worker = async () => { while (hosts.length && !found && !stop) { const base = hosts.shift(); try { const h = await check(base, 1500, probeCounter++); found = { base, h }; } catch (e) { if (e instanceof SyncStop && e.code !== 'bad_reply') { if (OTHER.includes(e.code)) other = other || e; else stop = e; } } } };
      await Promise.all(Array.from({ length: 24 }, worker));
    });
    if (stop) throw stop;
    if (!found) throw other || new SyncStop('unreachable');
    await this.store.setMeta('base', found.base); this.activeBase = found.base; return found.h;
  }

  // ---- one full sync (serialised)
  sync() { if (!this.busy) this.busy = this._sync().finally(() => { this.busy = null; this.progress = ''; this.onChange(); }); return this.busy; }
  async relayClient() {
    if (!RELAY_RELEASE_ENABLED) return null;
    const m=await this.store.metaAll(), config=m.relay_config;
    if (!config?.url || !config.token || !config.windows || !m.device_key) return null;
    const url=new URL(config.url);
    if (url.protocol!=='https:' || url.username || url.password || url.search || url.hash) throw new Error('Relay address must use HTTPS.');
    return new RelayClient(this.store,async (path,body)=>{
      const r=await fetch(config.url.replace(/\/$/,'')+path,{method:'POST',redirect:'error',
        signal:AbortSignal.timeout(15000),headers:{'Content-Type':'application/json','X-Relay-Device':m.device_id,Authorization:'Bearer '+config.token},
        body:JSON.stringify(body)});
      if (!r.ok) throw Object.assign(new Error('Relay unavailable (HTTP '+r.status+').'),{status:r.status});
      return r.json();
    },m.device_id,config.windows,unb64(m.device_key));
  }
  async relayResults(client) {
    const db=this.store.db;
    for (let i=0;i<40;i++) {
      if (!await client.claimResult(async result=>{
        const [voucher] = await db.query('SELECT id,voucher_new FROM local WHERE voucher_op=?',[result.op_id]);
        if (voucher) {
          await db.run(result.status === 'ok'
            ? "UPDATE local SET voucher=?,provisional=0,voucher_op=NULL,voucher_new=NULL,error='' WHERE id=? AND voucher_op=?"
            : "UPDATE local SET error=?,voucher_op=NULL,voucher_new=NULL WHERE id=? AND voucher_op=?",
            [result.status === 'ok' ? voucher.voucher_new : result.error || 'Voucher was not accepted',voucher.id,result.op_id]);
          return;
        }
        if (result.receipt) {
          if (result.status==='partial' && Array.isArray(result.missing) && result.missing.some(index => index < result.index)) {
            await db.run("UPDATE files SET status='failed',error=? WHERE id=? AND status='pending'",
              ['Receipt transfer needs review because an earlier chunk is missing.',result.receipt]);
            return;
          }
          if (result.status!=='partial') await db.run("UPDATE files SET status=?,error=?,synced_at=? WHERE id=? AND status='pending'",
            [result.status==='ok'?'synced':result.status==='conflict'?'conflict':'failed',result.error||'',result.status==='ok'?nowIso():null,result.receipt]);
          return;
        }
        await db.batch([
          ["UPDATE local SET status=?,error=?,synced_at=? WHERE op_id=? AND status='pending'",
            [result.status==='ok'?'synced':result.status==='conflict'?'conflict':'failed',result.error||'',result.status==='ok'?nowIso():null,result.op_id]],
          ["UPDATE committed_edits SET status=?,error=? WHERE op_id=? AND status='pending'",
            [result.status==='ok'?'accepted':result.status==='conflict'?'conflict':'failed',result.error||'',result.op_id]]
        ]);
      })) break;
    }
  }
  async requestFile(kind, body, useRelay=false) {
    if (!useRelay) {
      try { return await this.call(kind,body); }
      catch (err) { if (!(err instanceof SyncUnavailable)) throw err; }
    }
    const client=await this.relayClient();
    if (!client) throw new Error('Windows could not be reached.');
    const db=this.store.db;
    const request=JSON.stringify({kind,body});
    const metaKey='relay_read:'+await sha256Hex(new TextEncoder().encode(request));
    const op_id=await this.store.meta(metaKey) || newId();
    await this.store.setMeta(metaKey,op_id);
    await client.enqueue({op_id,kind,body});
    for (let attempt=0;attempt<8;attempt++) {
      await this.relayResults(client);
      const [row]=await db.query('SELECT result,wire FROM relay_outbox WHERE id=?',[op_id]);
      if (row?.result && !row.wire) {
        const result=JSON.parse(row.result);
        await this.store.setMeta(metaKey,null);
        await db.run("UPDATE relay_outbox SET wire='',result=NULL WHERE id=?", [op_id]);
        if (result.status!=='ok') throw new Error(result.error==='not_found'?'This file is unavailable.':result.error);
        return {...result.data,relayed:true};
      }
      await new Promise(resolve=>setTimeout(resolve,1500));
    }
    throw new Error('Requested from Windows. Try again when the computer is online.');
  }
  async relayFallback() {
    const client=await this.relayClient();
    if (!client) return null;
    const db=this.store.db;
    await this.relayResults(client);
    const rows=await this._exclusive(async()=>{
      const picked=await db.query("SELECT l.* FROM local l LEFT JOIN relay_outbox o ON o.id=l.op_id WHERE l.status='pending' AND (o.status IS NULL OR o.status='pending') ORDER BY l.created_at,l.rowid LIMIT 40",[]);
      if (picked.length) await db.batch(picked.map(r=>['UPDATE local SET sent=1 WHERE id=?',[r.id]]));
      return picked;
    });
    for (const r of rows) {
      const {id,ledger_id,date,voucher,description,category,subcategory,qty,rate,unit,amount,direction,created_at,note,rate_basis}=r;
      await client.enqueue({op_id:r.op_id,kind:'create',expense:{id,ledger_id,date,voucher,description,category,subcategory,qty,rate,rate_basis,unit,amount,direction,created_at,note:note||'',group:r.grp,...paidTo(r)}});
    }
    const edits=await db.query("SELECT e.* FROM committed_edits e LEFT JOIN relay_outbox o ON o.id=e.op_id WHERE e.status='pending' AND (o.status IS NULL OR o.status='pending') ORDER BY e.rowid LIMIT 40",[]);
    for (const e of edits) {
      const baseline=JSON.parse(e.baseline);
      if (baseline.registerEdit) continue;
      await client.enqueue({op_id:e.op_id,kind:'edit',id:e.id,revision:baseline.revision,epoch:baseline.epoch,baseline,patch:JSON.parse(e.patch)});
    }
    const vouchers=await db.query("SELECT l.id,l.voucher_op,l.voucher_new FROM local l LEFT JOIN relay_outbox o ON o.id=l.voucher_op WHERE l.voucher_op IS NOT NULL AND l.status='synced' AND (o.status IS NULL OR o.status='pending') ORDER BY l.rowid LIMIT 40",[]);
    for (const row of vouchers)
      await client.enqueue({op_id:row.voucher_op,kind:'assign_voucher',id:row.id,voucher:row.voucher_new});
    const receipts=await db.query("SELECT f.* FROM files f LEFT JOIN local l ON l.id=f.expense_id WHERE f.status='pending' AND (l.status='synced' OR (l.id IS NULL AND EXISTS(SELECT 1 FROM rows r WHERE r.id=f.expense_id))) LIMIT 4",[]);
    for (const file of receipts) {
      let bytes;
      try { bytes=await this.files.read(file.path); } catch { bytes=null; }
      if (!bytes || bytes.length!==file.size || await sha256Hex(bytes)!==file.sha256) {
        await db.run("UPDATE files SET status='failed',error=? WHERE id=?",['Receipt no longer matches its original fingerprint.',file.id]);
        continue;
      }
      const chunk=384*1024, total=Math.ceil(bytes.length/chunk);
      for (let index=0;index<total;index++) {
        const op_id=(await sha256Hex(new TextEncoder().encode('relay-receipt|'+file.id+'|'+index))).slice(0,32);
        const [existing]=await db.query('SELECT status FROM relay_outbox WHERE id=?',[op_id]);
        if (existing && existing.status==='committed') continue;
        if (existing && existing.status!=='pending') break;
        await client.enqueue({op_id,kind:'receipt_chunk',blob:{att_id:file.id,expense_id:file.expense_id,
          sha256:file.sha256,size:file.size,name:file.name,index,total,data:b64(bytes.subarray(index*chunk,(index+1)*chunk))}});
        break;
      }
    }
    const waiting=(await db.query("SELECT count(*) n FROM relay_outbox WHERE status='delivered'",[]))[0].n;
    return {ok:false,code:'relay',error:waiting?'Delivered to relay. Waiting for Windows confirmation.':'Relay checked. Direct sync is unavailable.'};
  }
  async _sync() {
    const s = this.store, db = s.db, step = t => { this.progress = t; this.onChange(); };
    let connected=false;
    try {
      step('Connecting…');
      const hello = await this.connect();
      connected=true;
      await s.setMeta('register_edits', hello.register_edits === true);
      await s.setMeta('note_support', hello.note === true);
      await s.setMeta('pc_phone_attention', hello.phone_attention === true);
      // 1.0.25: Windows 2.8.16 accepts phone receipts on entries made on the computer. Receipts an older Windows refused
      // for that reason only ("recorded on this phone") go back into the queue once; every other refusal stays as it is.
      if (hello.receipts_any_entry === true) await s.db.run(`UPDATE files SET status='pending', error='' WHERE status='conflict' AND error LIKE '%recorded on this phone%'`, []);
      const epoch = await s.meta('epoch');
      if (epoch != null && hello.epoch !== epoch) {
        await s.setMeta('epoch_notice', 'The computer’s data was restored from a backup. Entries from this phone that are missing there are listed for review.');
        // An attachment to a Windows-origin row must not be replayed against a restored ledger.
        await db.run(`UPDATE files SET status='conflict',error='Windows data was restored; review this receipt before sending.' WHERE status='pending' AND NOT EXISTS(SELECT 1 FROM local l WHERE l.id=files.expense_id)`, []);
        // An entry sent before the restore but never confirmed may be missing there: it is held for review, never replayed (audit H11).
        // If the restored computer still has it, the pull below marks it synced again.
        await this._exclusive(() => db.run(`UPDATE local SET status='missing', error=? WHERE status='pending' AND sent=1`, [MISSING]));
      }
      await s.setMeta('epoch', hello.epoch);

      // 1. entries (oldest first, in small batches). "sent" is recorded before the request so an unanswered entry is never edited.
      // Picking and marking run under the store lock, so an edit or delete is either in what is sent or refused (audit H9/H10).
      for (;;) {
        const batch = await this._exclusive(async () => {
          const picked = await db.query(`SELECT * FROM local WHERE status='pending' ORDER BY created_at, rowid LIMIT ${PUSH_BATCH}`, []);
          if (!picked.length) return picked;
          if(!hello.rate_basis && picked.some(r=>r.rate_basis!=null))throw new SyncStop('rate_basis','Update Windows to sync entries with a rate basis. Entries remain on this phone.');
          if(!hello.note && picked.some(r=>(r.note||'')!==''))throw new SyncStop('note','Update Windows to save notes. Entries remain on this phone.');
          await db.batch(picked.map(r => ['UPDATE local SET sent=1 WHERE id=?', [r.id]]));
          return picked;
        });
        if (!batch.length) break;
        step(`Sending entries…`);
        const res = await this.call('push', { ops: batch.map(r => ({ op_id: r.op_id, kind: 'create', expense: { id: r.id, ledger_id: r.ledger_id, date: r.date, voucher: r.voucher, description: r.description, category: r.category, subcategory: r.subcategory, qty: r.qty, rate: r.rate, rate_basis: r.rate_basis, unit: r.unit, amount: r.amount, direction: r.direction, group: r.grp, created_at: r.created_at, note: r.note || '', ...paidTo(r) } })) });
        await db.batch(res.results.map(x => x.status === 'ok' ? [`UPDATE local SET status='synced', error='', synced_at=? WHERE op_id=?`, [nowIso(), x.op_id]]
          : x.status === 'conflict' ? [`UPDATE local SET status='conflict', error=? WHERE op_id=?`, [x.error || 'Conflict', x.op_id]]
          : [`UPDATE local SET status='failed', sent=0, error=? WHERE op_id=?`, [x.error || 'Not accepted', x.op_id]]));
        if (res.results.length !== batch.length) throw new Error('The computer returned an incomplete answer.');
      }
      const pendingEdits=await db.query("SELECT * FROM committed_edits WHERE status='pending' ORDER BY rowid",[]);
      const edits=[];
      for (const edit of pendingEdits) {
        const baseline=JSON.parse(edit.baseline);
        if (baseline.registerEdit && baseline.epoch!==hello.epoch) {
          await db.run("UPDATE committed_edits SET status='conflict',error=? WHERE op_id=?",
            ['Windows restored a backup. Review the latest entry before editing again.',edit.op_id]);
        } else if (baseline.registerEdit && hello.register_edits!==true) {
          await db.run("UPDATE committed_edits SET error=? WHERE op_id=? AND error<>?",
            ['Edit saved on phone. Update Windows and allow register edits for this phone.',edit.op_id,
             'Edit saved on phone. Update Windows and allow register edits for this phone.']);
        } else if (edits.length<PUSH_BATCH) edits.push(edit);
      }
      if(!hello.rate_basis && edits.some(e=>Object.hasOwn(JSON.parse(e.patch),'rate_basis')))throw new SyncStop('rate_basis','Update Windows to sync edits with a rate basis. Edits remain on this phone.');
      if(!hello.note && edits.some(e=>!!JSON.parse(e.patch).note))throw new SyncStop('note','Update Windows to save notes. Edits remain on this phone.');
      if (edits.length) {
        const noteCapable=hello.note===true;
        const ops=edits.map(row=>{
          const baseline=JSON.parse(row.baseline);
          const patch=JSON.parse(row.patch);
          if(!noteCapable && !patch.note)delete patch.note;   // old Windows rejects unknown edit fields
          return {op_id:row.op_id,kind:baseline.registerEdit?'edit_register':'edit',id:row.id,revision:baseline.revision,
            epoch:baseline.epoch,baseline,patch};
        });
        const reply=await this.call('push',{ops});
        if (reply.results.length!==edits.length || edits.some(r=>!reply.results.some(x=>x.op_id===r.op_id))) throw new Error('Incomplete edit confirmation.');
        await db.batch(reply.results.map(r=>r.status==='ok'
          ? ["UPDATE committed_edits SET status='accepted' WHERE op_id=?",[r.op_id]]
          : ['UPDATE committed_edits SET status=?,error=? WHERE op_id=?',[r.status==='conflict'?'conflict':'failed',r.error||'Edit not accepted',r.op_id]]));
      }
      // 2. voucher numbers given later to entries that were saved without one.
      // Each request is batched: Windows rejects a push with more than MAX_OPS operations.
      const assign = await db.query(`SELECT * FROM local WHERE voucher_op IS NOT NULL AND status='synced'`, []);
      for (let i = 0; i < assign.length; i += PUSH_BATCH) {
        const group = assign.slice(i, i + PUSH_BATCH);
        const res = await this.call('push', { ops: group.map(r => ({ op_id: r.voucher_op, kind: 'assign_voucher', id: r.id, voucher: r.voucher_new })) });
        if (res.results.length !== group.length) throw new Error('The computer returned an incomplete answer.');
        await db.batch(res.results.map(x => { const r = group.find(a => a.voucher_op === x.op_id);
          if (!r) throw new Error('The computer returned an unknown operation id.');
          return x.status === 'ok' ? ['UPDATE local SET voucher=?, provisional=0, voucher_op=NULL, voucher_new=NULL WHERE id=?', [r.voucher_new, r.id]]
            : ['UPDATE local SET voucher_op=NULL, voucher_new=NULL, error=? WHERE id=?', [x.error || 'Voucher number was not accepted', r.id]]; }));
      }
      // 3. receipts of entries the computer has confirmed
      const files = await db.query(`SELECT f.* FROM files f LEFT JOIN local l ON l.id=f.expense_id WHERE f.status='pending' AND (l.status='synced' OR (l.id IS NULL AND EXISTS(SELECT 1 FROM rows r WHERE r.id=f.expense_id))) ORDER BY f.created_at`, []);
      let held = '';                  // a temporary Windows problem (e.g. disk full): receipts stay pending and are sent on a later sync
      for (let i = 0; i < files.length && !held; i++) { step(`Sending receipt ${i + 1} of ${files.length}…`); held = await this._upload(files[i]) || ''; }

      // 4. registers
      step('Updating registers…');
      const known = Object.fromEntries((await db.query('SELECT id, hash FROM ledgers', [])).map(l => [l.id, l.hash]));
      const active = await s.meta('active_ledgers', []), reserve = {};
      for (const id of active) reserve[id] = RESERVE;
      let pull = await this.call('pull', { ledgers: known, reserve, rate_basis:true }, { timeout: 120000 });
      await this._applyPull(pull);
      await db.run("DELETE FROM committed_edits WHERE status='accepted' AND EXISTS (SELECT 1 FROM rows WHERE rows.id=committed_edits.id)",[]);
      await this._reconcile();

      // 5. were any of this phone's confirmed entries removed or lost on the computer?
      const lost = await db.query(`SELECT l.id FROM local l WHERE l.status='synced' AND NOT EXISTS(SELECT 1 FROM rows r WHERE r.id=l.id)`, []);
      if (lost.length) {
        pull = await this.call('pull', { rate_basis:true, ledgers: Object.fromEntries(pull.ledgers.map(l => [l.id, l.hash])), check: lost.map(r => r.id) });
        const st = [];
        for (const [id, what] of Object.entries(pull.gone || {})) {
          if (what === 'deleted') st.push([`UPDATE local SET status='deleted_pc', error='Deleted on the computer' WHERE id=?`, [id]]);
          else if (what === 'unknown') st.push([`UPDATE local SET status='missing', error=? WHERE id=?`, [MISSING, id]]);
        }
        if (st.length) await db.batch(st);
      }
      // Receipts that can no longer reach an entry on the computer stop counting as "waiting" (audit M2).
      await db.batch([
        [`UPDATE files SET status='failed', error='The entry was deleted on the computer, so this receipt was not sent.' WHERE status='pending' AND EXISTS(SELECT 1 FROM local l WHERE l.id=files.expense_id AND l.status='deleted_pc')`, []],
        [`UPDATE files SET status='failed', error='The entry is no longer on the computer, so this receipt was not sent.' WHERE status='pending' AND NOT EXISTS(SELECT 1 FROM local l WHERE l.id=files.expense_id) AND NOT EXISTS(SELECT 1 FROM rows r WHERE r.id=files.expense_id)`, []],
      ]);
      // A direct sync can finish a relay operation before the relay response arrives.
      // Drain outstanding acknowledgements without making LAN sync depend on the relay.
      try {
        const [{n}]=await db.query("SELECT count(*) n FROM relay_outbox WHERE wire<>''",[]);
        if (n) {
          const relay=await this.relayClient();
          if (relay) await this.relayResults(relay);
        }
      } catch { /* Preserve the outbox for a later retry. */ }
      await this._retention();
      await s.setMeta('last_sync', nowIso()); await s.setMeta('last_error', held);
      return held ? { ok: true, warning: held } : { ok: true };
    } catch (e) {
      if (!connected && !(e instanceof SyncStop)) {
        try {
          const relay=await this.relayFallback();
          if (relay) { await s.setMeta('last_error',relay.error); return relay; }
        } catch (err) { await s.setMeta('last_error',err.message); return {ok:false,code:'relay_error',error:err.message}; }
      }
      const msg = e instanceof SyncStop ? (MESSAGES[e.code] || e.message) : (e && e.message) || String(e);
      await s.setMeta('last_error', msg);
      return { ok: false, code: e instanceof SyncStop ? e.code : 'error', error: msg };
    }
  }
  /** The computer copy is the authority: phone entries it already contains are synced, and a voucher number
   *  typed on Windows replaces the phone's "number pending" mark (audit H11, H12, L8). */
  async _reconcile() {
    const db = this.store.db;
    const at = nowIso(), same = 'r.amount=local.amount AND r.date=local.date AND r.description=local.description AND r.direction=local.direction';
    await db.batch([
      // e.g. re-paired with the same computer: Windows answers "belongs to another device" for an entry it already has
      [`UPDATE local SET status='synced', sent=1, error='', synced_at=coalesce(synced_at,?) WHERE ((status='failed' AND EXISTS(SELECT 1 FROM rows r WHERE r.id=local.id AND ${same})) OR status='missing') AND EXISTS(SELECT 1 FROM rows r WHERE r.id=local.id)`, [at]],
      [`UPDATE local SET status='conflict', sent=1, error='This entry is already on the computer with different details. Change it on the computer.' WHERE status='failed' AND EXISTS(SELECT 1 FROM rows r WHERE r.id=local.id)`, []],
    ]);
    await db.run(`UPDATE local SET voucher=(SELECT r.voucher FROM rows r WHERE r.id=local.id), provisional=0 WHERE voucher='' AND voucher_new IS NULL AND EXISTS(SELECT 1 FROM rows r WHERE r.id=local.id AND r.voucher<>'')`, []);
  }
  async _applyPull(p) {
    const st = [], ids = p.ledgers.map(l => l.id);
    p.ledgers.forEach((l, i) => st.push(['INSERT INTO ledgers(id,name,type,address,opening,hash,count,expenses,total,pos) VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,type=excluded.type,address=excluded.address,opening=excluded.opening,hash=excluded.hash,count=excluded.count,expenses=excluded.expenses,total=excluded.total,pos=excluded.pos', [l.id, l.name, l.type, l.address || '', l.opening, l.hash, l.count, l.expenses, l.total, i]]));
    for (const old of await this.store.db.query('SELECT id FROM ledgers', [])) if (!ids.includes(old.id)) { st.push(['DELETE FROM rows WHERE ledger_id=?', [old.id]]); st.push(['DELETE FROM ledgers WHERE id=?', [old.id]]); st.push(['DELETE FROM vouchers WHERE ledger_id=?', [old.id]]); }
    for (const [lid, rows] of Object.entries(p.changed || {})) {
      st.push(['DELETE FROM rows WHERE ledger_id=?', [lid]]);
      rows.forEach((r, i) => st.push(['INSERT OR REPLACE INTO rows(id,ledger_id,seq,date,voucher,description,category,subcategory,qty,rate,unit,amount,direction,created_at,updated_at,att,revision,rate_basis,note,supplier,unpaid) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', [r.id, lid, i, r.date, r.voucher || '', r.description, r.category || '', r.subcategory || '', r.qty, r.rate, r.unit || '', r.amount, r.direction, r.created_at, r.updated_at, r.att || 0, r.revision ?? null, r.rate_basis ?? null, r.note || '', String(r.paid_to || '').slice(0, 150), r.unpaid ? 1 : 0]]));
    }
    st.push(['DELETE FROM vouchers', []]);
    for (const [lid, list] of Object.entries(p.vouchers || {})) for (const v of list) st.push(['INSERT OR IGNORE INTO vouchers(ledger_id,voucher) VALUES (?,?)', [lid, v]]);
    st.push(['DELETE FROM cats', []]);
    for (const scope of ['plot', 'general']) (p.categories?.[scope] || []).forEach((c, i) => st.push(['INSERT INTO cats(scope,pos,name,subs) VALUES (?,?,?,?)', [scope, i, c.name, JSON.stringify(c.subs || [])]]));
    st.push(['DELETE FROM sugg', []]);
    for (const g of p.suggestions || []) st.push(['INSERT OR REPLACE INTO sugg(description,category,subcategory,rate,unit) VALUES (?,?,?,?,?)', [g.description, g.category, g.subcategory, g.rate, g.unit]]);
    await this.store.db.batch(st);                                  // one transaction: a register is never half replaced
    await this.store.setMeta('fixed_categories', !!p.fixed_categories);
  }
  async _upload(f) {
    const db = this.store.db; let bytes;
    try { bytes = await this.files.read(f.path); } catch (e) { await db.run(`UPDATE files SET status='failed', error='The receipt file could not be read on this phone.' WHERE id=?`, [f.id]); return; }
    if (bytes.length !== f.size || await sha256Hex(bytes) !== f.sha256) { await db.run(`UPDATE files SET status='failed', error='The receipt file on this phone has changed and was not sent.' WHERE id=?`, [f.id]); return; }
    const total = Math.max(1, Math.ceil(bytes.length / CHUNK)); let last = null;
    for (let i = 0; i < total && !(last && (last.status === 'conflict' || last.status === 'failed')); i++) last = await this.call('blob', { att_id: f.id, expense_id: f.expense_id, sha256: f.sha256, size: f.size, name: f.name, index: i, total, data: b64(bytes.subarray(i * CHUNK, (i + 1) * CHUNK)) }, { timeout: 60000, result: true });
    if (last.status === 'partial') for (const i of last.missing) last = await this.call('blob', { att_id: f.id, expense_id: f.expense_id, sha256: f.sha256, size: f.size, name: f.name, index: i, total, data: b64(bytes.subarray(i * CHUNK, (i + 1) * CHUNK)) }, { timeout: 60000, result: true });
    if (last.status === 'ok' && last.sha256 === f.sha256) await db.run(`UPDATE files SET status='synced', error='', synced_at=? WHERE id=?`, [nowIso(), f.id]);
    else if (last.status === 'conflict') await db.run(`UPDATE files SET status='conflict', error=? WHERE id=?`, [last.error || 'Not accepted by the computer', f.id]);
    else if (retryable(last)) {   // hash_mismatch or a temporary Windows problem: stays pending and is sent again on the next sync
      if (last.reason === 'hash_mismatch') return '';
      await db.run(`UPDATE files SET error=? WHERE id=? AND status='pending'`, [last.error || '', f.id]); return last.error || 'The computer could not take the receipt now. It will be sent again.';
    } else await db.run(`UPDATE files SET status='failed', error=? WHERE id=?`, [last.error || 'Not accepted by the computer', f.id]);
    return '';
  }
  /** Old confirmed phone entries (and their receipt copies) are removed only when the computer copy contains them. */
  async _retention() {
    const cut = new Date(Date.now() - RETAIN_DAYS * 86400000).toISOString().slice(0, 19), db = this.store.db;
    const old = await db.query(`SELECT l.id FROM local l WHERE l.status='synced' AND l.synced_at<? AND EXISTS(SELECT 1 FROM rows r WHERE r.id=l.id) AND NOT EXISTS(SELECT 1 FROM files f WHERE f.expense_id=l.id AND f.status<>'synced')`, [cut]);
    for (const r of old) {
      for (const f of await db.query('SELECT path FROM files WHERE expense_id=?', [r.id])) await this.files.remove?.(f.path).catch(() => {});
      await db.batch([['DELETE FROM files WHERE expense_id=?', [r.id]], ['DELETE FROM local WHERE id=?', [r.id]]]);
    }
    const gone = await db.query(`SELECT id FROM local WHERE status IN ('discarded','deleted_pc') AND created_at<?`, [cut]);
    for (const r of gone) {
      for (const f of await db.query('SELECT path FROM files WHERE expense_id=?', [r.id])) await this.files.remove?.(f.path).catch(() => {});
      await db.batch([['DELETE FROM files WHERE expense_id=?', [r.id]], ['DELETE FROM local WHERE id=?', [r.id]]]);
    }
  }
}
