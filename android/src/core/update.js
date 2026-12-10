// Signed Android updates. A package is trusted only if ALL of these hold:
//   1. the manifest carries a valid Ed25519 signature from the KharchaBook Android update key
//   2. the manifest's sequence is not older than the newest one this phone has seen (no roll-back)
//   3. the APK bytes match the size and SHA-256 in the manifest
//   4. the release is for this package and is a newer version code
//   5. (checked natively before install) the APK's package name, version code and signing certificate
// Android then shows its own install confirmation and itself refuses an APK signed by a different key.
import * as ed from '@noble/ed25519';
import { unb64, sha256Hex } from './crypto.js';

export const MANIFEST = 'kharchabook-android-updates.json', SIGNATURE = MANIFEST + '.sig', FORMAT = 'kharchabook-android-updates';
const SAFE = /^[\w.\-]+\.apk$/;
export const MAX_APK = 128 * 1024 * 1024;

export function githubReleaseFeed(address) {
  const match = /^https:\/\/github\.com\/([A-Za-z0-9-]+)\/([A-Za-z0-9_.-]+?)(?:\/releases\/latest\/download)?\/?$/.exec(String(address).trim());
  if (!match || ['.', '..'].includes(match[2])) throw new Error('Enter an HTTPS GitHub repository address such as https://github.com/owner/repository.');
  return `https://github.com/${match[1]}/${match[2]}/releases/latest/download`;
}
// The official signed releases. Used when no other address is set, so "Check for updates" works out of the box;
// every list and APK still has to pass the signature, package, version and certificate checks.
export const OFFICIAL_UPDATE_FEED = githubReleaseFeed('https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES');
export const updateFeed = stored => stored || OFFICIAL_UPDATE_FEED;

export async function verifyManifest(manifestBytes, sigBytes, trustedKeysB64) {
  let sig; try { sig = unb64(new TextDecoder().decode(sigBytes).trim()); } catch (e) { throw new Error('The update signature is not readable.'); }
  let ok = false;
  for (const k of trustedKeysB64) { try { if (await ed.verifyAsync(sig, manifestBytes, unb64(k))) { ok = true; break; } } catch (e) {} }
  if (!ok) throw new Error('This update is not signed by Diwan-e-Hisaab. It was not installed.');
  const m = JSON.parse(new TextDecoder().decode(manifestBytes));
  if (m.format !== FORMAT || !Number.isInteger(m.sequence) || !Array.isArray(m.releases)) throw new Error('This update list is not in a known format.');
  return m;
}
/** The newest release this phone may install, or null when it is already up to date. */
export function selectRelease(m, { packageName, versionCode, lastSequence = 0 }) {
  if (m.sequence < lastSequence) throw new Error('This update package is older than one this phone has already seen. It was not used.');
  const ok = m.releases.filter(r => r.package === packageName && SAFE.test(r.apk || '') && Number.isInteger(r.version_code) && r.version_code > versionCode && Number.isInteger(r.size) && r.size > 0 && r.size <= MAX_APK && /^[a-f0-9]{64}$/.test(r.sha256 || '') && (!r.min_version_code || versionCode >= r.min_version_code))
    .sort((a, b) => b.version_code - a.version_code);
  return ok[0] || null;
}
export async function checkApk(release, apkBytes) {
  if (apkBytes.length !== release.size || await sha256Hex(apkBytes) !== release.sha256) throw new Error('The update file is damaged or was changed. It was not installed.');
}
/** Same check for an APK that was streamed to a file natively (size and SHA-256 computed on the phone). */
export function checkApkFile(release, facts) {
  if (!facts || Number(facts.size) !== release.size || String(facts.sha256 || '').toLowerCase() !== release.sha256) throw new Error('The update file is damaged or was changed. It was not installed.');
}
/** Final native facts check right before Android's installer is opened. */
export function checkPackageFacts(release, apk, self) {
  if (apk.packageName !== self.packageName || apk.packageName !== release.package) throw new Error('This update is for a different app.');
  if (Number(apk.versionCode) !== release.version_code || Number(apk.versionCode) <= Number(self.versionCode)) throw new Error('This update is not newer than the installed version.');
  if (apk.certSha256 && self.certSha256 && apk.certSha256 !== self.certSha256) throw new Error('This update was signed with a different key than the installed app. It was not installed.');
  if (apk.certSha256 && release.cert_sha256 && apk.certSha256 !== release.cert_sha256) throw new Error('This update’s signing certificate does not match the signed update list.');
  return { certChecked: !!(apk.certSha256 && self.certSha256) };
}
