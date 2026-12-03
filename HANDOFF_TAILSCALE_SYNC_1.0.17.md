# Handoff — Tailscale sync + safe phone parity on 1.0.17 (2026-12-02)

> **Status in Android 1.0.18 / Windows 2.8.2 (owner decision 2026-12-03):** the phone parity features ship; Tailscale stays hidden and inert. Windows does not send a tailnet address in its pairing code (the Windows side, PR #128, was not included), and `RELAY_RELEASE_ENABLED` is false. Turning Tailscale on needs a properly designed Windows side first and the owner's approval.
>
> **Status update (owner approval 2026-12-03, Windows 2.8.4):** that Windows side is now built from `docs/TAILSCALE_SYNC_DESIGN.md` (branch `claude/tailscale-sync`, not yet released): an owner switch "Sync away from home (Tailscale)", off by default, starts a sync-only listener on the confirmed tailnet address, and new pairing codes then carry `p[5]`. Android 1.0.18 needs no change; every phone scans a new QR code once. PR #128 stays closed. `RELAY_RELEASE_ENABLED` stays false. No Android 1.0.19.

Ported from `fix/verify-1.0.9-release` (`13bb616`, `1fcf1ea`) onto `main` (1.0.17, versionCode 117). That branch was closed as PR #127: it sat on a 1.0.8-era tree, 830 commits behind, so merging it would have reverted 1.0.9–1.0.17 work.

## Ported
Sync layer (`13bb616`)
- `android/src/core/sync.js` — `manualBase()` validation, pairing code `p[5]` tailnet address, `_finishPair` tries LAN then tailnet, `connect()` order manual → saved LAN → native `discoverLan()` → LAN /24 scan (never scans the tailnet), `activeBase`, wider cache reset when pairing a different computer (including the old computer's relay queue).
- `android/src/platform.js` — `discoverLan()`.
- `KbPairingPlugin.java` — `discoverLan()` plus the non-PIN `/health` subnet scan; PIN discovery unchanged; discovery moved off the bridge thread.
- `android/src/main.js` — engine wiring (`discover: discoverLan`).

Safe parity UI (`1fcf1ea`), re-applied to the 1.0.17 screens
- Home: Quick Entry card (register, description, amount, date) saving through `store.saveGroup`.
- Ledger: **Export offline** writes XLSX and PDF from the last synced copy into Documents (read-only).
- Entry detail: **Save receipts ZIP** for the entry's local receipts.
- Settings: Appearance (theme, row density) with `applyAppearance()` at start.
- `android/www/app.css`: `[data-theme]` variable overrides and `.density-compact` rules. These were missing in both branches, so the toggles were inert before; without them the buttons would store a preference and change nothing.

## Deliberately not carried over
- Selection totals (`openSelection` / "Select total") — that code never existed on 1.0.17 and was not part of `1fcf1ea`.
- The `android/test/run.mjs` additions from `13bb616`.

## Not run
No Gradle/Java build, no device test, no live tailnet, no APK, no release. No schema, accounting, key or protocol change; the PC stays authoritative. Windows counterpart is PR #128.
