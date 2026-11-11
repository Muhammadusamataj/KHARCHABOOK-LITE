# KharchaBook Lite 2.1 — Audit, changes and test report

Scope: review of v2.0 as delivered, fixes in priority order, and exactly what was tested.
Test environment: Ubuntu 24.04 with Wine 9 (64/32-bit) running the **real Windows installers and
the installed `KharchaBook.exe`**, Chromium (Playwright) for the interface, Python 3.13 for the
backend suite. Not tested on a physical Windows PC; the Edge app window cannot run under Wine
(the window fallback path was tested instead).

## 1. Audit of v2.0 — problems found

| # | Severity | Problem | Evidence | Status |
|---|----------|---------|----------|--------|
| 1 | High (reported) | **Wi-Fi toggle error**: `e.currentTarget` read after `await` is `null` → TypeError; setting saved but UI broke | code review | Fixed (new Phone Access screen) |
| 2 | High (reported) | **Theme reset every launch**: saved as JSON, overwritten as raw text, `JSON.parse('dark')` failed → "System". Also lost when the port changed (localStorage is per-origin) | code review + reproduction | Fixed: saved with the data, injected before first paint |
| 3 | **Critical (security)** | **CSRF**: any website open in the browser could add entries via a `text/plain` POST (no preflight) | reproduced against v2.0 | Fixed: required `X-KB` header + Origin check |
| 4 | **Critical (security)** | **DNS rebinding**: foreign `Host` accepted → a malicious site could read all data | reproduced | Fixed: Host allow-list |
| 5 | High (security) | Any web page could shut the app down (`GET /__quit`) | reproduced | Fixed: POST + per-run token |
| 6 | High (security) | Phone/LAN mode had no authentication; anyone on the Wi-Fi had full access | design | Fixed: passcode, sessions, lockout, desktop-only admin actions |
| 7 | High (data) | New installs **inserted demo transactions into the customer's real books** | code review | Fixed: empty first run; samples only on request, flagged; untouched legacy demo data flagged "Are these your real records?" (never deleted silently) |
| 8 | High (data) | No backup/restore/transfer; deletes were permanent after 5 s | design | Fixed: backups, transfer, merge/replace, history, Recently Deleted |
| 9 | High (data) | No schema versioning; no protection during upgrades | design | Fixed: versioned, additive migrations with pre-migration snapshot |
| 10 | Medium (data) | A database file copied while the app runs can miss data still in the WAL journal | reproduced in tests | Transfers use verified snapshots; incomplete raw copies are detected with a clear message |
| 11 | Medium (perf) | Autocomplete query: **5,041 ms** on a 20k-entry book (correlated subqueries) | measured | Fixed: window functions → **68 ms** |
| 12 | Medium (perf) | Register list: one query per register; very long tables rendered all rows | measured | Single grouped query; tables render the latest 1,000 rows first |
| 13 | Medium | Leaked SQLite connections (`with` committed but never closed) | ResourceWarnings in tests | Fixed: connections close on exit |
| 14 | Medium | Second launch could start a second server if port 8765 was busy | code review | Fixed: instance file with port + token; reuses last port |
| 15 | Medium | Settings re-render on any click inside a section (wiped inline errors/inputs) | found by UI test | Fixed |
| 16 | Low (a11y) | Secondary text contrast 2.8:1; autocomplete fields missing ARIA state; unlabeled select | axe-core audit | Fixed: 0 WCAG 2.1 AA violations (light + dark, 8 screens) |
| 17 | Low | No security headers (CSP, frame, referrer) | review | Added |
| 18 | Low | Exports went through the browser download bar | UX | Saved directly to Downloads with "Show in Folder" |

## 2. What was implemented (priority order)

1. **Bug fixes** — Wi-Fi toggle, theme persistence (both verified by automated UI tests).
2. **Security** — Host/Origin/CSRF gate, quit token, CSP/frame/referrer headers.
3. **Data protection** — versioned additive migrations (v0→v2) with snapshot; integrity check at
   start with **recovery mode**; change history (source: this PC / phone / import / restore);
   Recently Deleted for entries and whole registers; revert edits; undo imports/vouchers.
4. **Backup, transfer, restore** — `.kbackup` (snapshot + manifest + SHA-256); Merge (new /
   already here / possible duplicate / changed on both / deleted here) or Replace (confirmed);
   automatic safety copy + Undo; raw `.sqlite3` from v1/v2.0 accepted; `.kbackup` file association;
   theme + branding travel with the data.
5. **Scheduled backups** — daily/hourly/weekly, only when changed, also on close; any folder;
   Google Drive for Desktop / OneDrive / Dropbox detection; retention; sidebar status.
6. **Phone access** — off by default; PBKDF2 passcode; HttpOnly SameSite=Strict sessions;
   per-device sign-out; lockout; QR code; live on/off without restart; phones can't restore or
   change settings.
7. **Entry speed** — quick-entry row (Q), multi-line vouchers (V) with next-number suggestion,
   history-based autocomplete with categories, keyword category suggestions, voucher filter.
8. **Excel/CSV import** — header/column detection for the original formats and messy sheets,
   dd/mm/yyyy, "Plot" opening row, Dr/Cr, carried-down dates, preview with per-row status,
   count-aware duplicate detection, safety copy, one-click undo.
9. **First run** — onboarding (new register / import Excel / restore or transfer / sample data).
10. **Updates & rollback** — installer closes the app, verifies a data safety copy (aborts if it
    can't), keeps the previous version; Settings › About offers "Go back to 2.0.0"; data stays
    usable by the older version because migrations are additive.
11. **PDF** — business name, logo, prepared/approved by, footer note, signatures on/off, category
    summary on/off, voucher subtotals, SAMPLE watermark; Share PDF.
12. **Polish** — empty/error/recovery states, accessibility fixes, narrow-window layout.

**Unchanged by design:** Excel export (code moved verbatim; tests compare with v1), database
location, original tables, offline operation, no accounts or cloud services.

## 3. What was tested (all results from the final 2.1.0 build)

### Backend suite — `tests/test_backend.py` — 22/22 pass
New install has no demo data · sample data flagged, watermarked, removable and recoverable ·
v1 database migrated with every row byte-identical + safety copy · untouched legacy demo data
flagged not deleted · old-schema queries still work (rollback safety) · corrupted database →
recovery mode → restore → damaged file kept · history, restore deleted entry, revert edit,
delete/restore whole register · multi-line voucher atomic (bad line 2 → nothing saved) + undo ·
validation messages · CSRF / foreign Origin / DNS-rebinding / quit token · phone access over the
real network interface (refused without sign-in, wrong passcode, cookie flags, phone writes tagged
"phone", desktop-only endpoints 403, lockout after repeated failures, sign-out revokes, turning off
closes the listener) · transfer to a fresh PC with Replace = identical tables + settings · Merge
with new/duplicate/conflict/deleted-here/same, re-merge is a no-op, "use theirs", undo via safety
copy · same register name on two PCs merges · truncated, tampered, foreign and non-database files
rejected without changes · raw v1 database restore · scheduled backup due-logic, retention,
no partial files, restore from listed backup, invalid folder rejected · Excel import of both
original formats + round-trip of KharchaBook's own export (opening row, duplicates on re-import,
undo) · messy sheet (title, carried-down date, Dr adjustment, bad date, missing description,
totals row) + CSV with quoted commas · **Excel export identical to v1** · PDF options + logo ·
20k-entry performance (meta 68 ms, dashboard 51 ms, register 212 ms).

### Windows installer & upgrade — `packaging/test_upgrade_wine.sh` — 49/49 pass
Install **2.0.0**, use it (34 entries) → silent **upgrade to 2.1.0** while 2.0 is running →
installer closed it, kept previous version, wrote pre-update safety copy, registry 2.1.0,
`.kbackup` association → all 34 entries intact, data migrated, edited demo data treated as real,
pre-migration copy → theme persists → CSRF/rebinding/quit protections on the installed exe →
recover deleted entry → branded PDF with voucher subtotals → Excel identical to v1 → transfer file
→ backup to folder → **phone access over the network** (refused, wrong passcode, sign-in, add from
phone, restore forbidden, listener closed) → **fresh PC-B** starts empty → Replace from transfer
file = identical registers/entries/vouchers/settings, theme travelled → work on PC-B → **Merge back
on PC-A**: 1 new + 1 duplicate detected, duplicate not doubled, entry deleted on PC-A stays deleted
→ **rollback to 2.0.0** via the app: 2.0 runs, reads all upgraded data, can still save, registry
2.0.0 → **upgrade again**: entry saved by 2.0 after rollback kept, integrity OK → restart
persistence → uninstall removes program/shortcuts/association, **keeps data and backups**.

### Fresh install with an existing v1 database — `packaging/test_installer_wine.sh` — 26/26 pass

### Interface end-to-end (Playwright) — 29/29 pass, run against the installed exe and source
Theme survives reload and a fresh browser profile, applied before first paint · phone access
on/off with inline passcode validation · onboarding → register → keyboard-only quick entry
(`50*1350`, category guessed, voucher carried, autocomplete) · multi-line voucher (next number,
live total, Ctrl+Enter) · Excel import preview (3 new / 1 already in register) · delete register →
Recently Deleted → restored with all entries · Back Up Now + sidebar status · restore preview shows
"deleted here" · Replace blocked until confirmed, Undo · Excel saved to Downloads with "Show in
Folder" · history · no horizontal scroll on a 390 px phone. No console errors (one expected 400
from the deliberate weak-passcode check).

### Accessibility — axe-core 4.10, WCAG 2.1 A/AA: 0 violations on 8 screens × light/dark.

### Browser preview — standalone HTML runs from `file://` with no errors.

## 4. Known limitations
- Not code-signed (SmartScreen warning on first run) — needs a code-signing certificate.
- Tested under Wine, not on a physical Windows 10/11 PC; the Edge app-mode window itself is not
  exercised by the automated tests.
- Phone access uses plain HTTP on the local network (avoids certificate warnings on phones);
  safe on a private WPA2/WPA3 Wi-Fi, not on public Wi-Fi.
- No online auto-updater by design (offline, no accounts): updates are applied by running the new
  installer, which handles backup and keeps the previous version for rollback.
- Merge resolves edit conflicts with one global choice (keep this PC's / use the backup's), with a
  list of the affected entries — not per-entry.
