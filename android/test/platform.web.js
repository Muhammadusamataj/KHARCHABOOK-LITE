// Browser stand-in for src/platform.js, used ONLY by test/preview.mjs to exercise the real screens on a desktop.
// Real SQL (sql.js), real sync engine and real server; camera, QR and installer are simulated.
import initSqlJs from 'sql.js';
import { sha256Hex, newId } from '../src/core/crypto.js';
export const Directory = { Data: 'DATA', Cache: 'CACHE', Documents: 'DOCUMENTS' }, MAX_FILE = 25 * 1024 * 1024;
const blobs = new Map();
export const Filesystem = { async mkdir() {}, async rmdir() {}, async writeFile({ path, directory }) { window.__kbTestSaved = [...(window.__kbTestSaved || []), { path, directory }]; }, async appendFile() {}, async getUri({ path }) { return { uri: 'mem:' + path }; }, async deleteFile() {},
  async checkPermissions() { return { publicStorage: window.__kbTestStorage || 'granted' }; }, async requestPermissions() { return { publicStorage: window.__kbTestStorage || 'granted' }; } };
export const App = { addListener() {}, minimizeApp() {}, async getInfo() { return { version: '1.0.0', build: '100' }; } };
export const KbUpdate = { async selfInfo() { return { packageName: 'com.kharchabook.lite', versionCode: 100, certSha256: null }; }, async apkInfo() { throw new Error('preview'); }, async canInstall() { return { allowed: false }; }, async openInstallPermission() {}, async install() {},
  async getHttpsAsset({ url }) { const f = (window.__kbTestFeedFiles || {})[String(url).split('/').pop()]; if (!f) throw new Error('offline'); return { data: f }; } };
export async function openDb() {
  const SQL = await initSqlJs({ locateFile: () => '/sql-wasm.wasm' }), d = new SQL.Database(), fix = p => (p || []).map(v => v === undefined ? null : typeof v === 'boolean' ? Number(v) : v);
  const all = (sql, p) => { const st = d.prepare(sql); st.bind(fix(p)); const out = []; while (st.step()) out.push(st.getAsObject()); st.free(); return out; };
  return { async query(sql, p) { return all(sql, p); }, async run(sql, p) { d.run(sql, fix(p)); }, async batch(list) { d.run('BEGIN'); try { for (const [s, p] of list) d.run(s, fix(p)); d.run('COMMIT'); } catch (e) { d.run('ROLLBACK'); throw e; } } };
}
export async function http(url, data, timeout = 30000) { const r = await fetch('/proxy?u=' + encodeURIComponent(url), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data), signal: AbortSignal.timeout(timeout) }); if (r.status === 599) throw new Error('unreachable'); return { status: r.status, data: await r.json() }; }
export const files = {
  async read(path) { return blobs.get(path).bytes; }, async remove(path) { blobs.delete(path); }, src: path => blobs.get(path)?.url || '',
  async keep(bytes, name) { const jpg = bytes[0] === 0xff && bytes[1] === 0xd8, pdf = bytes[0] === 0x25 && bytes[1] === 0x50; if (!jpg && !pdf && bytes[0] !== 0x89) throw new Error('Only JPG, PNG, WebP photos and PDF files can be attached.');
    const mime = pdf ? 'application/pdf' : jpg ? 'image/jpeg' : 'image/png', path = 'mem:' + newId(); blobs.set(path, { bytes, url: URL.createObjectURL(new Blob([bytes], { type: mime })) });
    return { path, name: (name || 'receipt').replace(/\.[^.]*$/, '') + (pdf ? '.pdf' : jpg ? '.jpg' : '.png'), mime, sha256: await sha256Hex(bytes), size: bytes.length }; },
};
export async function shareFile(bytes, name, mime, { text = '', title = '' } = {}) { (window.__kbShared = window.__kbShared || []).push({ name, mime, text, title, size: bytes.length, head: String.fromCharCode(...bytes.slice(0, 8)) }); }
export async function takePhoto() { await window.__kbTestPhotoGate; const c = document.createElement('canvas'); c.width = 640; c.height = 480; const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 640, 480); g.fillStyle = '#111'; g.font = '28px sans-serif'; g.fillText('SAMPLE BILL ' + Date.now(), 40, 120);
  const b = await new Promise(r => c.toBlob(r, 'image/jpeg', 0.9)); return files.keep(new Uint8Array(await b.arrayBuffer()), 'Bill sample'); }
// Receipt reading stand-in: words from the page (screen test); throws like the phone does when a photo cannot be read.
export async function readReceiptText(path) { window.__kbTestOcrCalls = (window.__kbTestOcrCalls || 0) + 1; await window.__kbTestOcrGate; if (!window.__kbTestOcrWords) throw new Error('This photo could not be read.'); return { words: window.__kbTestOcrWords, ms: 5 }; }
export async function scanQr() { return window.__pairText || ''; }
export async function discoverPairing() { return window.__pairComputers || []; }
export async function discoverLan() { return window.__lanComputers || []; }
export async function appInfo() { return { version: '1.0.0', build: 100 }; }
