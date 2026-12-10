// Android adapters: on-device SQLite, native HTTP, app-private files, camera, QR scanner.
import { Capacitor, CapacitorHttp, registerPlugin } from '@capacitor/core';
import { CapacitorSQLite, SQLiteConnection } from '@capacitor-community/sqlite';
import { Camera } from '@capacitor/camera';
import { Filesystem, Directory } from '@capacitor/filesystem';
import { CapacitorBarcodeScanner, CapacitorBarcodeScannerTypeHint, CapacitorBarcodeScannerAndroidScanningLibrary } from '@capacitor/barcode-scanner';
import { App } from '@capacitor/app';
import { b64, sha256Hex, newId } from './core/crypto.js';

export const KbUpdate = registerPlugin('KbUpdate');
const KbOcr = registerPlugin('KbOcr');
/** Receipt photo -> recognised words [{t,x,y,w,h}] (on-device ML Kit; 1.0.15). */
export async function readReceiptText(path) { return KbOcr.read({ path }); }
const KbPairing = registerPlugin('KbPairing');
// Test-only overrides: the USB harness can supply a loopback computer or a one-time QR
// string without changing normal app behavior (these globals are absent in normal use).
export async function discoverPairing() {
  if (Array.isArray(window.__pairComputers)) return window.__pairComputers;
  return (await KbPairing.discover()).computers;
}
export async function discoverLan() { return (await KbPairing.discoverLan()).computers || []; }
export { App, Capacitor, Filesystem, Directory };
const DB = 'kharchabook';
const fix = p => (p || []).map(v => v === undefined ? null : typeof v === 'boolean' ? Number(v) : v);

export async function openDb() {
  const sqlite = new SQLiteConnection(CapacitorSQLite);
  await sqlite.checkConnectionsConsistency().catch(() => {});
  const has = (await sqlite.isConnection(DB, false)).result;
  const db = has ? await sqlite.retrieveConnection(DB, false) : await sqlite.createConnection(DB, false, 'no-encryption', 1, false);
  await db.open();
  return {
    async query(sql, p) { return (await db.query(sql, fix(p))).values || []; },
    async run(sql, p) { await db.run(sql, fix(p), true); },
    async batch(list) {                       // one transaction; rolled back as a whole on any error
      if (!list.length) return;
      const set = list.map(([statement, values]) => values && values.length ? { statement, values: fix(values) }
        : { statement: statement + (/\bWHERE\b/i.test(statement) ? ' AND ?=1' : ' WHERE ?=1'), values: [1] });
      await db.executeSet(set, true);
    },
  };
}

export async function http(url, data, timeout = 30000) {
  const r = await CapacitorHttp.post({ url, data, headers: { 'Content-Type': 'application/json', 'X-KB': '1' }, connectTimeout: Math.min(timeout, 8000), readTimeout: timeout });
  let body = r.data; if (typeof body === 'string') { try { body = JSON.parse(body); } catch (e) { body = {}; } }
  return { status: r.status, data: body };
}

const TYPES = [['image/jpeg', '.jpg', b => b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff], ['image/png', '.png', b => b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47],
  ['application/pdf', '.pdf', b => b[0] === 0x25 && b[1] === 0x50 && b[2] === 0x44 && b[3] === 0x46], ['image/webp', '.webp', b => b[0] === 0x52 && b[1] === 0x49 && b[8] === 0x57 && b[9] === 0x45]];
export const MAX_FILE = 25 * 1024 * 1024;
export const files = {
  async read(path) { const r = await fetch(Capacitor.convertFileSrc(path)); if (!r.ok) throw new Error('read failed'); return new Uint8Array(await r.arrayBuffer()); },
  async remove(path) { await Filesystem.deleteFile({ path }); },
  src: path => Capacitor.convertFileSrc(path),
  /** Keep an exact copy of the chosen bytes inside the app's private storage and record its SHA-256. */
  async keep(bytes, name) {
    if (!bytes.length) throw new Error('This file is empty.');
    if (bytes.length > MAX_FILE) throw new Error('This file is too large. The limit is 25 MB.');
    const type = TYPES.find(t => t[2](bytes)); if (!type) throw new Error('Only JPG, PNG, WebP photos and PDF files can be attached.');
    const sha256 = await sha256Hex(bytes), rel = `receipts/${newId()}${type[1]}`;
    await Filesystem.mkdir({ path: 'receipts', directory: Directory.Data, recursive: true }).catch(() => {});
    const step = 384 * 1024;                                    // multiple of 3: base64 pieces join exactly
    await Filesystem.writeFile({ path: rel, directory: Directory.Data, data: b64(bytes.subarray(0, step)) });
    for (let i = step; i < bytes.length; i += step) await Filesystem.appendFile({ path: rel, directory: Directory.Data, data: b64(bytes.subarray(i, i + step)) });
    const path = (await Filesystem.getUri({ path: rel, directory: Directory.Data })).uri;
    const back = await files.read(path);
    if (back.length !== bytes.length || await sha256Hex(back) !== sha256) { await Filesystem.deleteFile({ path }).catch(() => {}); throw new Error('The file could not be saved correctly. Please try again.'); }
    const base = String(name || 'receipt').replace(/[\\/:*?"<>|\x00-\x1f]/g, '_').replace(/\.[^.]*$/, '').slice(0, 80) || 'receipt';
    return { path, name: base + type[1], mime: type[0], sha256, size: bytes.length };
  },
};
/** 2.9.x: send a file the app made (PDF) through the Android share menu (WhatsApp and others). The file is written
 *  to the app's cache folder "share-out", which is cleared first so old files never pile up. */
export async function shareFile(bytes, name, mime, { text = '', title = '' } = {}) {
  const safe = String(name || 'file').replace(/[\\/:*?"<>|\x00-\x1f]/g, '_').slice(0, 100) || 'file';
  try { await Filesystem.rmdir({ path: 'share-out', directory: Directory.Cache, recursive: true }); } catch {}
  await Filesystem.mkdir({ path: 'share-out', directory: Directory.Cache, recursive: true });
  const path = 'share-out/' + safe;
  await Filesystem.writeFile({ path, directory: Directory.Cache, data: b64(bytes) });
  const { uri } = await Filesystem.getUri({ path, directory: Directory.Cache });
  await KbUpdate.share({ path: uri, mime, text, title });
}

export async function takePhoto() {
  const r = await Camera.takePhoto({ quality: 100, correctOrientation: false, saveToGallery: false, editable: 'no' });
  if (!r.uri) throw new Error('No photo was taken.');
  const bytes = await files.read(r.uri);
  const d = new Date(), p = n => String(n).padStart(2, '0');
  return files.keep(bytes, `Bill ${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`);
}
export async function scanQr(useAlternate = false) {
  if (window.__pairText) { const text = window.__pairText; window.__pairText = ''; return text; }
  return (await CapacitorBarcodeScanner.scanBarcode({
    hint: CapacitorBarcodeScannerTypeHint.QR_CODE,
    scanInstructions: 'Center the entire Diwan-e-Hisaab QR code in the frame.',
    android: { scanningLibrary: useAlternate ? CapacitorBarcodeScannerAndroidScanningLibrary.MLKIT : CapacitorBarcodeScannerAndroidScanningLibrary.ZXING },
  })).ScanResult;
}
export async function appInfo() { try { const i = await App.getInfo(); return { version: i.version, build: Number(i.build) }; } catch (e) { return { version: '0', build: 0 }; } }
