# Android 1.0.9 real-phone USB acceptance — PASS

Date: 2026-11-22. Scope: isolated debug test package `com.kharchabook.lite.pairingtest`
(versionCode 109 / versionName 1.0.9), built from this audit branch with
`gradlew assembleDebug -PkbPairingTest`. The installed production package
`com.kharchabook.lite` (published build 109, SHA-256
`f287564afaeb0fc7679a5e76ec0bbc0cab4fa5ac35e66519d80d55b533562067`) was never modified,
paired, or given any new data. Its APK hash was re-read after the run and was unchanged.

## Device

- Vivo V2427, Android 16, SDK 36, serial `10FF3H02QE0004Y`, ADB over `tcp:5038`.
- WebView devtools reachable over USB; the real Capacitor SQLite, Filesystem and HTTP plugins
  ran on the phone. No emulator was started. The camera and QR scanner were not exercised
  (see "Not covered" below).

## Disposable backend

`test/server.py` from the real Windows 2.7.10 source at commit-state `J:/kb-unpaid-receipt/windows`
with a fresh temporary `KHARCHABOOK_HOME`. The phone reached it through
`adb reverse tcp:<port> tcp:<port>`; the QR string named `127.0.0.1:<port>`. Nothing touched
`I:/KharchaBook_Data` or any production pairing.

## Test-only hooks (debug package only)

- `MainActivity.java`: `WebView.setWebContentsDebuggingEnabled` gated by
  `ApplicationInfo.FLAG_DEBUGGABLE`. Release builds are non-debuggable, so this is false there.
- `src/platform.js`: `discoverPairing()` / `scanQr()` accept injected USB-harness values only
  when `window.__pairComputers` / `window.__pairText` are set by the harness.
- `src/main.js`: exposes `window.__kbTest` only when `localStorage.kbtest === '1'`, which the
  harness sets before reloading the debug WebView.
- `tools/device.mjs`: `KB_DEVICE_PKG`, `KB_ADB_PORT`, `KB_ADB_SERIAL` and `KB_TEST_RELOAD`
  let the harness target the isolated package on port 5038.

No hook changes pairing, sync, storage or receipt logic, and none is active in normal launches.

## Result

```
TEST_PACKAGE_CLEAR exit=0 out=Success
VALID_JPEG_BYTES=15196
DISPOSABLE_SERVER port=53122 version=2.7.10
ADB_REVERSE exit=0
PAIR_TEXT_PREFIX=kbpair1|3f61 length=93
PHASE1 {"checks":{"unpairedInitially":true,"pairedViaUI":true,"initialSync":true,"pushSync":true,"voucherAssigned":true},
  "reservedVouchers":["V4","V5","V6","V7","V8"],
  "receiptCaptured":{"name":"kb-device-receipt.jpg","mime":"image/jpeg","size":15196,
    "sha256":"d93f0c7febd430bfffd1937621cbb3dc28eed7d21f6647802f210c8cc2e0227f"},
  "beforeSync":{"computer":106000,"unsynced":3},
  "afterSync":{"computer":107173,"unsynced":0,"marked":[
    {"id":"00b15cf18a05bd56b091905b4ddab38e","voucher":"DV-1","amount":123,"confirmed":true},
    {"id":"bca7049f518225b20de6590eb91df81e","voucher":"","amount":1000,"confirmed":true},
    {"id":"8fa9f528682d2e76275dff20572858e3","voucher":"","amount":50,"confirmed":true}]},
  "receiptOnPhone":[{"sha256":"d93f...0227f","status":"synced","size":15196}],
  "assignedVoucher":"V4","appVersion":"1.0.9","ok":true}
WINDOWS_ROWS marked=3 details=[... "voucher":"DV-1" ..., ... "voucher":"V4", "qty":2, "rate":500 ...]
WINDOWS_RECEIPT_ITEMS=[{"id":"e828b69b585d0e55ed0147dac49b92e4",
  "sha256":"d93f0c7febd430bfffd1937621cbb3dc28eed7d21f6647802f210c8cc2e0227f",
  "size":15196,"name":"kb-device-receipt.jpg"}]
RECEIPT_BYTES_IDENTICAL=true bytes=15196
WINDOWS_BULK_CREATED=600
PHASE2 {"ok":true,"pullMs":582,"rows":606,"bulkRows":600,"counts":{...all zero...},"paired":true}
RESTART stop=0 launch=0
PHASE3 {"ok":true,"paired":true,"marked":3,"rows":606,"counts":{...all zero...}}
PRODUCTION_APK_UNCHANGED=true
ALL_PHONE_ACCEPTANCE_CHECKS_PASSED
```

Checks covered:

1. Pairing through the app's real Settings screen and one-time code path; the code was
   injected by the harness, not read by the device camera.
2. Push of 3 phone entries (single-line with receipt + two-line voucher + provisional line),
   totals `106000 → 107173`, all confirmed on phone, correct IDs/vouchers/qty/rate on Windows.
3. JPEG receipt uploaded byte-for-byte: phone and Windows SHA-256 identical, status `synced`,
   no repeat upload on a later sync.
4. Reserved voucher `V4` assigned once to the provisional line, then synced; Windows shows `V4`
   with no collision with the seeded `V1..V3`.
5. 600 Windows rows pulled over USB in 582 ms; phone rows 606, no pending/failed entries.
6. Force-stop and relaunch: pairing and all 606 rows survived, no duplicates.
7. Production APK hash unchanged after the entire run.

## Not covered (do not claim as verified)

- The **official released APK 109** was not used for this run: it is non-debuggable, so the
  USB harness cannot attach. Only the isolated debug package from this audit branch was used.
  Its sync/store code is the same source, but the released binary itself was not exercised.
- The **device camera QR scanner**, alternate scanner and PIN discovery (`KbPairing.discover`)
  were not exercised; the one-time code and computer list were injected through test hooks.
- Native photo capture (`takePhoto`) was not exercised; the JPEG was generated on Windows and
  stored through the real `files.keep()` plugin path, then uploaded byte-for-byte.
- Production pairing, live registers, real receipts, vouchers and signing keys were untouched.
  This is not owner confirmation of production phone use.

This is native-plugin, real-device evidence for the sync path. It does not replace the
accountant review of real books, and does not change PR #74's OPEN/UNRELEASED hold.
