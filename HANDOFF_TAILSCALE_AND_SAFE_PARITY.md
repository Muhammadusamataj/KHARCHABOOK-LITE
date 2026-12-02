# Handoff — Tailscale remote sync + safe phone parity (2026-12-02)

Next AI: start here, then follow `AGENTS.md` in both `android/` and `windows/` sources. Verify actual code before changing anything. This is a **source handoff**, not a release authorization.

## Owner-approved scope
- Override of earlier "Tailscale excluded": owner approved Tailscale remote sync.
- One pairing must work on local Wi-Fi and Tailscale, with automatic address discovery.
- Safe phone parity implemented; PC-only and money/accounting features **not** implemented without a new rule-change approval.

## GitHub state (already pushed)
- Android branch `fix/verify-1.0.9-release`
  - `13bb616` Tailscale sync, single pairing, LAN auto-discovery, tests
  - `1fcf1ea` safe parity complete: Quick Entry, offline XLSX/PDF, receipt ZIP, theme/density, selection totals, Save & New, Duplicate
- Windows branch `fix/android-attention-badge`
  - `a923717` opt-in Tailscale listener, launcher, test, guide
- Same remote: `https://github.com/Muhammadusamataj/KHARCHABOOK-LITE.git`
- No PR created. No release/signing done. No keys touched.

## Exact changes
Android (repo root `J:\KharchaBook_Dev\android`):
- `android/src/core/sync.js` — `RELAY_RELEASE_ENABLED=true`; `manualBase()`; dual LAN+Tailscale pairing; optional `p[5]`; `_finishPair` tries both; `connect()` order manual → saved LAN → native `discoverLan()` → LAN /24 scan; never scans tailnet; `activeBase`.
- `android/src/main.js` — Tailscale address UI; Quick Entry; selection totals; Save & New; Duplicate; offline XLSX/PDF; receipt ZIP; theme/density; fixed `p.value '';` and `previewDownloading → previewGeneration`.
- `android/src/platform.js` — `discoverLan()`.
- `android/android/app/src/main/java/com/kharchabook/lite/KbPairingPlugin.java` — `discoverLan()` + non-PIN `/health` subnet scan; PIN discovery unchanged.
- `android/test/run.mjs`, `android/test/tailscale_pairing.mjs`.

Windows (`J:\KharchaBook_Dev\windows`):
- `tailscale_phone.py`, `START_TAILSCALE_PHONE.bat`, `tests/test_tailscale_listener.py`, `docs/TAILSCALE_REMOTE_SYNC.md`. `app.py` unchanged.

## Preserve pre-existing WIP (not committed)
Android: `KbUpdatePlugin.java`, `tools/release_tool.py`, staged `windows/` deletions, other WIP in `main.js`/`sync.js` was carried along in the committed files. Windows: modified `attachments.py`, `packaging/*`, `static/*`, untracked `android/`, `windows/`, docs/tests. Do not reset/checkout.

## Tests actually run (disposable data)
- `node --no-warnings test/run.mjs <python312.exe> <2.8.0 windows source>` — **25/25 PASS**. (2.6.0 source fails `rate_basis.js`.)
- `node test/tailscale_pairing.mjs`; relay tests ×3; `python tests/test_tailscale_listener.py` ×2 — PASS.
- `node --check`, `py_compile` — PASS.
- NOT run: Gradle/Java build, physical phone, live tailnet, home/office Wi-Fi, 2.8.2, APK/exe/signed update, PR.

## Financial/data safety
No DB/schema/backup/accounting/voucher/receipt/key/protocol change. PC remains authoritative. Selection and exports are read-only. Phone only creates entries/receipts and permitted edits. Relay optional and inert without configured HTTPS relay + worker.

## Setup
PC: Tailscale on, Phone Access enabled, run `START_TAILSCALE_PHONE.bat`. One-time `python tailscale_phone.py --pair` writes `tailscale-pair.svg`; scan that QR from the phone. It carries both LAN and Tailscale addresses. Then home Wi-Fi / office Wi-Fi / Tailscale all work with one pairing. If Tailscale IP changes, run `--pair` once more or update the address in Settings.

## Remaining work (owner/authorized env)
1. Decide rule change for Money line and PC-only list (Excel import, backup/restore, bulk delete, register create/edit/delete, categories manage, Print Bills, PC branding, PC-authoritative project edits).
2. Locate 2.8.2 source; apply commits above; preserve WIP.
3. `npm ci`, `npm run sync` (bundle rebuild, esbuild was missing locally), `gradlew assembleRelease` with existing keystore; rebuild Windows installer.
4. Create signed release artifacts only with owner approval: `.exe`, source `.zip`, signed update `.zip`.
5. Physical Vivo verification: single QR, home/office subnets, Tailscale on/off, Wi-Fi IP change, receipt SHA-256, no duplicates, native camera/keyboard/QR/back, signed in-place update, new screens. No emulator.
6. Create PRs; update 2.8.2 `CHANGELOG.md`, `CURRENT_STATUS.md`, `TRACKER.md`, release notes/parity matrix.
7. Decide whether to deploy external HTTPS relay + Windows relay worker; flag is true but inert.

## Latest source ZIP (local)
`J:\KharchaBook_Dev\Deliverables\2026-12-02\KharchaBook_Latest_Source_2026-12-02.zip` (9,893,077 bytes); verified no keys.
