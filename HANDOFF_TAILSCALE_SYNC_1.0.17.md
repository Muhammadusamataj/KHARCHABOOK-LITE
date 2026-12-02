# Handoff — Tailscale sync ported onto 1.0.17 (2026-12-02)

Ported from `fix/verify-1.0.9-release` (`13bb616`, `1fcf1ea`) onto `main` (1.0.17, versionCode 117). That branch was closed as PR #127: it was based on a 1.0.8-era tree, 830 commits behind `main`, so merging it would have reverted 1.0.9–1.0.17 work.

## Ported in this branch
- `android/src/core/sync.js` — `manualBase()` validation, pairing code `p[5]` tailnet address, `_finishPair` tries LAN then tailnet, `connect()` order manual → saved LAN → native `discoverLan()` → LAN /24 scan (never scans the tailnet), `activeBase`, wider cache reset when pairing a different computer.
- `android/src/platform.js` — `discoverLan()`.
- `android/android/app/src/main/java/com/kharchabook/lite/KbPairingPlugin.java` — `discoverLan()` plus the non-PIN `/health` subnet scan; PIN discovery unchanged; discovery moved off the bridge thread.
- `android/test/tailscale_pairing.mjs` — pairing-code and address validation test.
- `android/src/main.js` — engine wiring only (`discover: discoverLan`).

## Not ported (needs a UI pass against the 1.0.17 screens)
- Settings Tailscale address field, Quick Entry, selection totals, Save & New, Duplicate, offline XLSX/PDF, receipt ZIP, theme/density (the `1fcf1ea` main.js hunks — that file was 593 lines there and is 1025 on 1.0.17).
- The `android/test/run.mjs` additions from `13bb616`.

## Not run here
No Gradle/Java build, no device test, no live tailnet, no APK, no release. Windows side is PR #128 (`windows/tailscale_phone.py`, launcher, test, guide, handoff pointer). PC stays authoritative; no schema, accounting, key or protocol change.
