# Android 1.0.9 source/build audit against Windows 2.7.10

Date: 2026-11-22. Branch: `opencode/android-1.0.9-audit` (isolated worktree from `15a190d`).
This is source/build/logic evidence only. It is **not** real-phone confirmation.

## Actual source and build system

- Repository: `J:/KharchaBook_Dev/android` (private), current source commit `15a190d` = `codex/android-quiet-precision-integration`.
- Capacitor 8 project root: `android/`; web assets are bundled by `npm run bundle` (esbuild) and copied with `npm run sync` (`cap sync android`).
- Core logic is plain JavaScript in `android/src/core/` (`store.js`, `sync.js`, `crypto.js`, `rate_basis.js`, `relay.js`, `update.js`); the Windows integration harness runs this same code on Windows with `node:sqlite`.
- Android build: JDK 21 / SDK 36, `android/gradlew.bat assembleRelease`. Release signing uses `KB_ANDROID_KEYSTORE_PROPS` pointing to a keystore **outside** the source tree; no key was created, opened or used.
- `AGENTS.md` forbids starting the emulator on this PC. No emulator was started. No real phone, USB plugin test, live data, installed app or release feed was touched.

## Capabilities confirmed from source

- Offline-first phone register with separate `rows` (PC copy) and `local` (phone entries); totals exclude conflict/not-on-computer rows.
- Pairing (QR one-time key and six-digit PIN/ECDH), sealed protocol-1 requests, replay counter, device revocation and wrong-computer detection.
- Push of creates, edits and reserved voucher assignment; idempotent op ids; `sent=1` before a request; receipts hashed on capture and byte-identical upload.
- Pull of changed registers, reserved vouchers, categories, suggestions and rate-basis capability; PC restore puts missing entries into review instead of replaying automatically.
- Update checker with signature/hash/package/version/certificate checks and Android's own install confirmation.
- Windows-authority rule intact: the phone cannot edit or delete confirmed PC rows without explicit Windows permission.

## Compatibility with Windows 2.7.10

- `PROTOCOL = 1` on both sides; `MIN_PROTOCOL = 1` on Windows. `rate_basis` is negotiated in `hello` and both apps passed the rate/rounding confirmation test.
- Windows 2.7.10 `MAX_OPS = 200`. Android pushes entries in batches of 40 and edits in at most 40, so normal sync stays below that limit.
- The 2.7.10 bulk-sync fix (`8e30b8b`, one transaction plus one recovery checkpoint) is exercised by the new Android-side 200-entry test; no lost or duplicated entries were observed.
- Gap found: source metadata still defaulted to `1.0.8`/`108` although the shipped APK is `1.0.9`/build `109`. Release builds passed explicit `-P` values, but a default build would have been mislabelled. Fixed in this branch; explicit release `-P` flags remain mandatory.
- Known non-gaps (by design): phone sync does not expose accountant journals, payables, Shared Bill grouping, tax or multi-currency. Those stay in the Windows accounting engine; no phone-side accounting was added.

## Changes in this branch

- `android/package.json`, `android/package-lock.json`: version `1.0.8` -> `1.0.9`.
- `android/android/app/build.gradle`: default `versionCode` `108` -> `109`, `versionName` `1.0.8` -> `1.0.9`; comment clarifies that new releases must still pass explicit `-P` values.
- `android/test/run.mjs`: guard asserting the metadata above, a 200-entry push regression, a Windows/Android protocol-and-row-field drift guard, and a 201-provisional-voucher batch regression.
- `android/src/core/sync.js`: bounded `PUSH_BATCH=40` for entry pushes, registered edits and `assign_voucher` pushes; unknown op ids are rejected instead of silently applied.
- This audit document, `docs/ANDROID_FEATURE_MATRIX.md`, and handoff/progress notes.

## Test evidence (disposable data, no emulator)

```
cd <worktree>/android
node --no-warnings test/run.mjs <python.exe> J:/kb-unpaid-receipt/windows
...
      3,000-entry pull 266 ms; 150-entry push + refresh 444 ms
PASS  realistic size: 3,000-entry register and 150 queued entries
      200-entry push + refresh 387 ms
PASS  200 queued entries fit Windows 2.7.10 MAX_OPS without loss
PASS  Windows 2.7.10 wire protocol and row fields have not drifted from the phone
      201-voucher assignment + refresh 376 ms
PASS  201 provisional voucher numbers reach Windows in bounded batches, none lost
...
ALL 24 PASSED
```

Baseline before this branch was `ALL 21 PASSED` on the same Windows source. The new voucher regression first failed with
`{"ok":false,"code":"error","error":"too_many"}` before the push batching fix. Full logs: `kb_voucher_gap_before.txt`
and `kb_voucher_fix_after.txt` in the temp evidence folder. No signed build, publish, merge or release was performed.

## Additional automated suites (disposable data, no device)

```
node --no-warnings test/update.mjs              -> ALL 7 PASSED (signed manifest, rollback, APK/certificate checks)
node --no-warnings test/relay_receipt_order.mjs -> PASS  Android queues receipt chunks in confirmed order
node --no-warnings test/relay_retry.mjs         -> PASS  sealed request and file result survive lost responses
node --no-warnings test/relay_selection.mjs     -> PASS  direct reads preferred; refusals preserved on fallback

node --no-warnings test/screens.mjs <python.exe> J:/kb-unpaid-receipt/windows <playwright-core dir>
                                                -> ALL 19 PASSED
KB_ANDROID_PHOTO_ONLY=1 node --no-warnings test/screens.mjs ...
                                                -> ALL 3 PASSED
```

The screen suite drove the shipped app source in headless Edge against the real Windows server code with disposable
data; native plugins are substituted by `test/platform.web.js`. It covered pairing/PIN, grouped registers, search,
multi-line entry, reserved vouchers, offline edit/voucher/delete, read-only confirmed rows and byte-exact photo-first
receipt sync. These are browser-engine checks, **not** native-plugin or real-phone evidence. Full log:
`kb_android_screens.txt` and `kb_android_extra_suites.txt` in the temp evidence folder.

## Build status (unsigned debug only)

```
npm ci                       -> added 125 packages, 0 vulnerabilities
npm run sync                 -> bundle (1.3 MB www/app.js) + cap sync android, 5 Capacitor plugins found
node --check                 -> src/main.js, src/core/sync.js, src/core/store.js, test/run.mjs, www/app.js: all OK
gradlew assembleDebug        -> BUILD SUCCESSFUL in 7m 48s (250 tasks), JDK 21.0.13.1 temp toolchain, SDK 36
aapt dump badging            -> package=com.kharchabook.lite versionCode=109 versionName=1.0.9, minSdk 26, targetSdk 36
app-debug.apk                -> 48,368,587 bytes, SHA-256 004170d5c4431314130a7696b1d51b3235d910b5de6d496a3abac657dc2726ea
```

This is an **unsigned debug build for compile verification only**. It was never installed, published or signed; no keystore or signing key content was read. A release build still requires the owner's authorized signing environment and explicit `-PkbVersionCode/-PkbVersionName`.

## Physical device — read-only identity evidence (not sync acceptance)

The owner connected a Vivo V2427 over USB debugging. ADB is authorized on server port **5038** (port 5037 has a stale, unauthorized server). Read-only queries confirmed:

```
model=V2427  brand=vivo  Android 16  SDK 36
package=com.kharchabook.lite  versionCode=109  versionName=1.0.9
installed base.apk SHA-256=f287564afaeb0fc7679a5e76ec0bbc0cab4fa5ac35e66519d80d55b533562067
= published 1.0.9 build 109 hash recorded in Android PROGRESS.md
only com.kharchabook.lite installed; flags=0x0 (not debuggable); no app process running
```

No pairing, sync, data entry, receipt, setting, install or uninstall was performed. The phone was not left in an app screen.

## Pending blockers / non-claims

- Real-phone Android 1.0.9 sync with Windows 2.7.10 remains **pending**; see `docs/ANDROID_SYNC_ACCEPTANCE.md`. A PC logic suite or a read-only APK hash check does not replace a device run.
- Emulator automation was **not run**: `android/AGENTS.md` rule 10 forbids starting the emulator on this PC; `adb devices` shows no emulator, only the physical Vivo on port 5038.
- USB plugin harness `tools/device.mjs` cannot be used on the production app: it needs a debuggable WebView and no isolated test package is installed. Installing a test APK or changing pairing needs an explicit owner-supervised disposable run.
- PR #74 stays open/unreleased under the owner's hold; signing/publishing is out of scope here.
- The four `KB_V1_APP` migration/Excel tests remain SKIPPED: an authentic original v1/v2.0 `app.py` was not found. The available 2.5.0 candidate is not that fixture and produced inconsistent results, so it was not used as fake evidence.
