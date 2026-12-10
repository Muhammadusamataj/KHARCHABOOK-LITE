// Unit tests for the Android signed-update checks (src/core/update.js), with throwaway keys.
import assert from 'node:assert/strict';
import { generateKeyPairSync, sign, createHash } from 'node:crypto';
import { verifyManifest, selectRelease, checkApk, checkApkFile, checkPackageFacts, githubReleaseFeed, updateFeed, OFFICIAL_UPDATE_FEED, FORMAT } from '../src/core/update.js';

const kp = () => { const { publicKey, privateKey } = generateKeyPairSync('ed25519'); return { privateKey, pub: publicKey.export({ format: 'der', type: 'spki' }).subarray(-32).toString('base64') }; };
const good = kp(), evil = kp();
const apk = Buffer.from('PK\x03\x04 pretend apk bytes ' + 'x'.repeat(5000));
const rel = (code, extra = {}) => ({ package: 'com.kharchabook.lite', version: `1.0.${code - 100}`, version_code: code, apk: `KharchaBook-Lite-Android-1.0.${code - 100}.apk`, size: apk.length, sha256: createHash('sha256').update(apk).digest('hex'), cert_sha256: 'aa'.repeat(32), ...extra });
const make = (m, key = good) => { const data = Buffer.from(JSON.stringify(m)); return [new Uint8Array(data), new Uint8Array(Buffer.from(sign(null, data, key.privateKey).toString('base64')))]; };
const self = { packageName: 'com.kharchabook.lite', versionCode: 100, certSha256: 'aa'.repeat(32) };
const list = { format: FORMAT, sequence: 3, releases: [rel(102), rel(101)] };
let n = 0; const t = async (name, fn) => { await fn(); n++; console.log('PASS  ' + name); };

await t('GitHub feed resolves to a stable repository asset path and refuses other addresses', () => {
  const base = 'https://github.com/example/kharchabook-releases';
  assert.equal(githubReleaseFeed(base), base + '/releases/latest/download');
  assert.equal(githubReleaseFeed(base + '/releases/latest/download/'), base + '/releases/latest/download');
  for (const url of ['http://github.com/example/repo','https://github.com.evil.test/example/repo','https://github.com/example/../','https://github.com/example/repo?token=secret']) assert.throws(() => githubReleaseFeed(url), /GitHub repository address/);
});
await t('the official signed releases are used when no other address is set', () => {
  assert.equal(OFFICIAL_UPDATE_FEED, 'https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/latest/download');
  assert.equal(updateFeed(''), OFFICIAL_UPDATE_FEED); assert.equal(updateFeed(undefined), OFFICIAL_UPDATE_FEED);
  assert.equal(updateFeed('https://github.com/example/other/releases/latest/download'), 'https://github.com/example/other/releases/latest/download');
});
await t('a correctly signed list is accepted and the newest release is chosen', async () => {
  const m = await verifyManifest(...make(list), [good.pub]); assert.equal(selectRelease(m, { packageName: self.packageName, versionCode: 100 }).version_code, 102);
  assert.equal(selectRelease(m, { packageName: self.packageName, versionCode: 102 }), null, 'already up to date');
});
await t('a list signed by another key, or changed after signing, is refused', async () => {
  await assert.rejects(verifyManifest(...make(list, evil), [good.pub]), /not signed by Diwan-e-Hisaab/);
  const [data, sig] = make(list); const changed = new Uint8Array(Buffer.from(Buffer.from(data).toString().replace('"sequence":3', '"sequence":9')));
  await assert.rejects(verifyManifest(changed, sig, [good.pub]), /not signed by Diwan-e-Hisaab/);
  await assert.rejects(verifyManifest(data, new Uint8Array(Buffer.from('not base64 !!')), [good.pub]), /signature/);
});
await t('an older list than one already seen is refused (no roll-back)', async () => {
  const m = await verifyManifest(...make(list), [good.pub]); assert.throws(() => selectRelease(m, { packageName: self.packageName, versionCode: 100, lastSequence: 4 }), /older than one/);
});
await t('releases for another package, unsafe file names or a too-old installed version are ignored', async () => {
  const m = await verifyManifest(...make({ ...list, releases: [rel(105, { package: 'com.evil.app' }), rel(104, { apk: '../../evil.apk' }), rel(103, { min_version_code: 101 }), rel(101)] }), [good.pub]);
  assert.equal(selectRelease(m, { packageName: self.packageName, versionCode: 100 }).version_code, 101);
});
await t('a damaged or swapped APK is refused', async () => {
  await checkApk(rel(101), new Uint8Array(apk));
  const bad = Buffer.from(apk); bad[100] ^= 1; await assert.rejects(checkApk(rel(101), new Uint8Array(bad)), /damaged or was changed/);
  await assert.rejects(checkApk(rel(101), new Uint8Array(apk.subarray(0, 100))), /damaged or was changed/);
});
await t('a natively streamed APK file is accepted only when its size and SHA-256 match the signed list', () => {
  const r = rel(101), sha = createHash('sha256').update(apk).digest('hex');
  checkApkFile(r, { size: apk.length, sha256: sha });
  checkApkFile(r, { size: String(apk.length), sha256: sha.toUpperCase() });
  for (const facts of [null, {}, { size: apk.length - 1, sha256: sha }, { size: apk.length, sha256: 'ab'.repeat(32) }, { size: apk.length }])
    assert.throws(() => checkApkFile(r, facts), /damaged or was changed/);
});
await t('the GitHub update download never passes the APK through the JavaScript bridge as text', async () => {
  const { readFileSync } = await import('node:fs');
  const main = readFileSync(new URL('../src/main.js', import.meta.url), 'utf8');
  assert.match(main, /KbUpdate\.downloadHttpsFile\(\{url: feed \+ '\/' \+ rel\.apk/);
  assert.doesNotMatch(main, /get\(rel\.apk, rel\.size\)/, 'APK must not be fetched as Base64 text');
  assert.match(main, /checkApkFile\(rel, await KbUpdate\.fileFacts\(\{ path: uri \}\)\)/);
  const java = readFileSync(new URL('../android/app/src/main/java/com/kharchabook/lite/KbUpdatePlugin.java', import.meta.url), 'utf8');
  const method = java.slice(java.indexOf('public void downloadHttpsFile'), java.indexOf('public void fileFacts'));
  assert.ok(method.length > 100 && !/Base64|ByteArrayOutputStream/.test(method), 'native download streams to a file');
});
await t('package, version and signing certificate are checked before Android is asked to install', async () => {
  const r = rel(101), ok = { packageName: 'com.kharchabook.lite', versionCode: 101, certSha256: 'aa'.repeat(32) };
  assert.deepEqual(checkPackageFacts(r, ok, self), { certChecked: true });
  assert.throws(() => checkPackageFacts(r, { ...ok, packageName: 'com.evil.app' }, self), /different app/);
  assert.throws(() => checkPackageFacts(r, { ...ok, versionCode: 100 }, self), /not newer/);
  assert.throws(() => checkPackageFacts(r, { ...ok, certSha256: 'bb'.repeat(32) }, self), /different key/);
  assert.deepEqual(checkPackageFacts(r, { ...ok, certSha256: null }, self), { certChecked: false });
});
console.log(`\nALL ${n} PASSED`);
