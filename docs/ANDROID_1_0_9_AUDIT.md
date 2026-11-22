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
- `android/test/run.mjs`: guard asserting the metadata above, plus a regression that queues 200 entries and verifies exact count, total and unique IDs after sync with Windows 2.7.10.
- This audit document and handoff/progress notes.

## Test evidence (disposable data, no emulator)

```
cd <worktree>/android
node --no-warnings test/run.mjs <python.exe> J:/kb-unpaid-receipt/windows
...
      3,000-entry pull 345 ms; 150-entry push + refresh 717 ms
PASS  realistic size: 3,000-entry register and 150 queued entries
      200-entry push + refresh 502 ms
PASS  200 queued entries fit Windows 2.7.10 MAX_OPS without loss
...
ALL 22 PASSED
```

Baseline before this branch was `ALL 21 PASSED` on the same Windows source. No signed build, publish, merge or release was performed.

## Pending blockers / non-claims

- Real-phone Android 1.0.9 sync with Windows 2.7.10 remains **pending**; see `docs/ANDROID_SYNC_ACCEPTANCE.md`. A PC logic suite does not replace a device run.
- USB plugin tests (native Back, permission-controlled editing, DocumentsUI receipt delivery) remain pending until the owner's phone is connected.
- PR #74 stays open/unreleased under the owner's hold; signing/publishing is out of scope here.
- The four `KB_V1_APP` migration/Excel tests remain SKIPPED: an authentic original v1/v2.0 `app.py` was not found. The available 2.5.0 candidate is not that fixture and produced inconsistent results, so it was not used as fake evidence.
