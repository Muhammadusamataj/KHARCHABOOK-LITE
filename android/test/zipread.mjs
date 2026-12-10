// Update from a file (1.0.17): only the needed entries are read from the ZIP, never the whole ZIP.
// usage: node test/zipread.mjs [real signed update ZIP]
import assert from 'node:assert/strict';
import { openAsBlob } from 'node:fs';
import { zipSync, strToU8 } from 'fflate';
import { readZipEntries, zipName } from '../src/core/zipread.js';
import { verifyManifest, selectRelease, checkApk, MANIFEST, SIGNATURE } from '../src/core/update.js';
import { TRUSTED_UPDATE_KEYS } from '../src/update_key.js';

let passed = 0;
const ok = name => { passed++; console.log('PASS ', name); };

// 1. a ZIP with stored and compressed entries in a folder; only the asked-for ones are read
const big = new Uint8Array(3 * 1024 * 1024).map((_, i) => (i * 7) & 255);
const zip = zipSync({ 'Updates/kharchabook-android-updates.json': [strToU8('{"a":1}'), { level: 6 }],
  'Updates/kharchabook-android-updates.json.sig': [strToU8('sig'), { level: 0 }],
  'Updates/KharchaBook-Lite-Android-1.0.1.apk': [big, { level: 0 }], 'Updates/KharchaBook-Lite-Android-1.0.2.apk': [big.slice().reverse(), { level: 6 }] });
let reads = 0;
const blob = new Blob([zip]), counted = { size: blob.size, slice: (a, b) => { reads += (b ?? blob.size) - a; return blob.slice(a, b); } };
const head = await readZipEntries(counted, n => zipName(MANIFEST)(n) || zipName(SIGNATURE)(n));
assert.deepEqual(Object.keys(head).sort(), ['Updates/kharchabook-android-updates.json', 'Updates/kharchabook-android-updates.json.sig']);
assert.equal(new TextDecoder().decode(head['Updates/kharchabook-android-updates.json']), '{"a":1}');
assert.ok(reads < 100 * 1024, `only the table of contents and two small files were read (${reads} bytes of ${blob.size})`);
const apk = await readZipEntries(counted, zipName('KharchaBook-Lite-Android-1.0.2.apk'));
assert.deepEqual(apk['Updates/KharchaBook-Lite-Android-1.0.2.apk'], big.slice().reverse());
ok('only the requested files are read and unpacked; the rest of the ZIP is never loaded');

await assert.rejects(readZipEntries(new Blob([strToU8('not a zip at all')]), () => true), /not a Diwan-e-Hisaab Android update package/);
const cut = new Blob([zip.slice(0, zip.length - 30)]);
await assert.rejects(readZipEntries(cut, () => true), /not a Diwan-e-Hisaab Android update package/);
ok('a damaged or wrong file is refused plainly');

// 2. the real public update ZIP (all 17 APKs): verify the signed list, read only the newest APK, check its hash
const real = process.argv[2];
if (real) {
  const file = await openAsBlob(real);
  const before = process.memoryUsage().rss;
  const h = await readZipEntries(file, n => zipName(MANIFEST)(n) || zipName(SIGNATURE)(n));
  const pick = (z, n) => z[Object.keys(z).find(zipName(n))];
  const m = await verifyManifest(pick(h, MANIFEST), pick(h, SIGNATURE), TRUSTED_UPDATE_KEYS);
  const newest = m.releases[0], rel = selectRelease(m, { packageName: newest.package, versionCode: newest.version_code - 1 });
  const bytes = pick(await readZipEntries(file, zipName(rel.apk)), rel.apk);
  await checkApk(rel, bytes);
  const grew = (process.memoryUsage().rss - before) / 1048576;
  assert.ok(grew < 4 * rel.size / 1048576 + 64, `memory grew ${grew.toFixed(0)} MB for a ${(file.size / 1048576).toFixed(0)} MB ZIP`);
  ok(`real ${(file.size / 1048576).toFixed(0)} MB update ZIP: signed list verified, ${rel.version} APK hash matches, memory grew ${grew.toFixed(0)} MB`);
}
console.log(`ALL ${passed} PASSED`);
