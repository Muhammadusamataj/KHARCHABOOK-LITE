// Interop check: the list signed by tools/release_tool.py (Python) is accepted by the app's verifier (JS)
// using the public key compiled into the app, and the real APK matches it. usage: node test/staged.mjs <update folder>
import { readFileSync } from 'node:fs'; import { join } from 'node:path'; import assert from 'node:assert/strict';
import { verifyManifest, selectRelease, checkApk, MANIFEST, SIGNATURE } from '../src/core/update.js';
import { TRUSTED_UPDATE_KEYS } from '../src/update_key.js';
const dir = process.argv[2], rd = n => new Uint8Array(readFileSync(join(dir, n)));
const m = await verifyManifest(rd(MANIFEST), rd(SIGNATURE), TRUSTED_UPDATE_KEYS);
const newest = m.releases[0], rel = selectRelease(m, { packageName: newest.package, versionCode: newest.version_code - 1 });
assert.equal(rel.version_code, newest.version_code); await checkApk(rel, rd(rel.apk));
assert.equal(selectRelease(m, { packageName: newest.package, versionCode: newest.version_code }), null);
const bad = rd(MANIFEST); bad[20] ^= 1; await assert.rejects(verifyManifest(bad, rd(SIGNATURE), TRUSTED_UPDATE_KEYS));
console.log(`PASS  staged update ${rel.version} (code ${rel.version_code}, sequence ${m.sequence}) verifies with the app's built-in key; APK hash matches; tampered list refused`);
