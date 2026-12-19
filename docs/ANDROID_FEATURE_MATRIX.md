# Windows 2.7.10 vs Android 1.0.9 — source-backed feature matrix

Date: 2026-11-22. Base branch: `opencode/android-1.0.9-audit` @ `e288829`; development
continues on `opencode/android-readonly-insights` for issue #79.
Evidence is source inspection, disposable-data integration tests, an unsigned debug build and
a recorded isolated-package USB sync run (`docs/ANDROID_1_0_9_DEVICE_ACCEPTANCE.md`). Issue #79
read-only views were also compiled into an **unsigned debug APK** (`assembleDebug`, BUILD
SUCCESSFUL, SHA-256 `AF498AF7A7B7B117B88CE34AC83E3476CFE6D4CF4DCEFF0F1B51726A1CF46103`) for
compile verification only — never installed, signed or released. It is **not** a release approval;
the released APK and production pairing remain untouched.

## Legend

> **Historical snapshot (2026-11-22, Windows 2.7.10 / Android 1.0.9).** Current releases are Windows 2.9.5 and Android 1.1.3. Read `android/AGENTS.md`, `windows/sync.py` and `docs/TAILSCALE_SYNC_DESIGN.md` for current behavior; rows below describe 2.7.10/1.0.9 only.

- **BOTH** — implemented on both sides and exercised by the shared protocol/logic tests.
- **PC ONLY (by design)** — the phone is a read-only copy plus entry/receipt capture; adding it on the phone would break the Windows-authority rule in `android/AGENTS.md`.
- **GAP FIXED** — real incompatibility found and repaired in this branch.
- **IMPLEMENTED (issue #79, read-only)** — phone shows a sealed Windows-derived snapshot with provenance and stale/offline labels; no posting, settle, edit or delete. Tested with disposable data, UNRELEASED; no physical-device run for these views.
- **PENDING** — cannot be evidenced without a physical-phone run, a named accountant, or owner-deferred scope.

## Matrix

| Capability | Windows 2.7.10 | Android 1.0.9 | Status | Source evidence |
|---|---|---|---|---|
| Daily register: date, description, amount | `app.py` expense routes, `store.add_expense` | `src/main.js::saveGroup`, `src/core/store.js::saveGroup` | BOTH | `test/run.mjs` offline/restart + 3,000-entry pull tests |
| Multi-line voucher / shared physical receipt across its rows | `store.add_expense(batch=...)`, `purchase_groups.py` | one `grp` per `saveGroup`, sent as `expense.group` in `sync.js::push` | BOTH (create-time) | `sync.js` push payload `group: r.grp`; Windows `_create` maps `group` to a phone batch |
| Group **existing** entries under one later bill | `purchase_groups.py::by_register`, PR #74 staged bill receipt | no phone UI; phone may not rewrite confirmed PC rows | PC ONLY (by design) | `windows/purchase_groups.py`, `app.py` line 499; `android/AGENTS.md` rules 1–2 |
| Voucher number is a physical document reference, never renumbered | `sync.py::reserve`, `sync.py::_assign`, desktop next-voucher skips reserved | `store.js::assignVoucher`, `sync.js` `assign_voucher` ops | BOTH | `test/run.mjs` reserved-voucher test + new 201-voucher batch test |
| Voucher reservation for phone (max 10/register) | `sync.py::RESERVE_MAX=10` | `src/core/sync.js::RESERVE=5` | BOTH | `hello`/`pull` handshake, `RESERVE` in pull body |
| Qty / rate / unit / rate basis | `sync.py::ROW_FIELDS` includes `rate_basis`; `store.expense_rate_basis` | `src/core/rate_basis.js`, `rate_basis:true` in pull | BOTH | `test/run.mjs` rate/rounding cross-app test; drift-guard test asserts identical `ROW_FIELDS` |
| Receipts: exact bytes, hash, JPG/PNG/WebP/PDF, 25 MB | `attachments.py` | `store.js::addFile`, `src/platform.js` camera/files adapters | BOTH | `test/run.mjs` byte-identical JPG+PDF and damaged-hash tests |
| Receipt chunking | `sync.py::CHUNK_MAX=600_000` | `sync.js::CHUNK=256*1024` | BOTH | drift-guard test asserts both constants |
| Offline storage / Windows authority | authoritative SQLite | separate `rows` (PC copy) and `local` (phone entries) | BOTH | `store.js` schema; `AGENTS.md` rules 1–3 |
| Push idempotency / retry safety | `sync_ops` table, operation ids, one transaction | `op_id` created once, `sent=1` before request | BOTH | `test/run.mjs` interrupted sync / lost reply test |
| Pull of edits, deletes, undo, bulk import | content-hash whole-register pull | `_applyPull` replaces `rows` only | BOTH | `test/run.mjs` desktop edit/delete/undo/import test |
| Restore from backup → review, no auto replay | epoch check | epoch notice + conflict/restore review | BOTH | `test/run.mjs` older-backup restore test |
| Pairing: one-time QR and six-digit PIN/ECDH | `sync.py` pair/PIN endpoints | `sync.js::pair`, `startPin`, `_finishPair` | BOTH | `test/run.mjs` pair + used-code test |
| Revocation, wrong-computer detection | `sync.py` device checks | `SyncStop` codes `revoked`/`unknown_device`/`wrong_computer` | BOTH | `test/run.mjs` revoked/queued/re-pair test |
| Search / filters / summaries | full register search + filtered totals | local register search and read-only totals | BOTH (different scope) | `src/main.js` search control; `store.js::view().totals` |
| Cash / bank accounts, payment source, opening balances | `cashbank.py`, `accounting.py` | not exposed; unknowns stay unresolved | PC ONLY (by design) | `windows/cashbank.py`; no phone-side accounting in `src/core` |
| Unpaid / partial payments, settlement history | `payables.py::settle`, `receivables.py::settle` | not exposed | PC ONLY (by design) | `windows/payables.py` line 318; `android/AGENTS.md` rule 1 |
| Chart of accounts, journals, trial balance, P&L, balance sheet, bank reconciliation, audit history | `accounting.py`, `trialbalance.py`, `profitloss.py`, `balancesheet.py`, `bankrecon.py`, `auditlog.py` | read-only register copy only | PC ONLY (by design) | module list and `def report` symbols in those files |
| Budgets / Mera Hisaab style summary | `project_file.py::budget`, dashboard/report modules | read-only totals, no budget authoring | PC ONLY (by design) | `windows/project_file.py` line 165; `store.js::view().totals` |
| Excel/PDF export, backups, signed Windows updates | `ledger_excel.py`, `report_pdf.py`, `backup.py`, `updates.py` | signed APK/manifest/package/version/certificate checks only | PC ONLY / phone updater only | `src/core/update.js`; `test/update.mjs` |
| Tax, multi-currency | owner-deferred (`T-No`) | owner-deferred (`M-No`) | PENDING — deferred | no implementation touched in either app |
| Signed OTA update installation | signed Windows installer | `KbUpdatePlugin.java` + `src/core/update.js` | BOTH | `test/update.mjs`, `test/staged.mjs` |
| Emulator / native plugin automation | n/a | **not run** | BLOCKED by project rule | `android/AGENTS.md` rule 10 forbids starting the emulator on this PC |
| Real-phone sync acceptance with 2.7.10 | release published | sync path PASS on isolated debug package; released APK/owner production pairing still unverified | PARTIAL PASS | `docs/ANDROID_1_0_9_DEVICE_ACCEPTANCE.md` (`9baa3f7`); checklist `docs/ANDROID_SYNC_ACCEPTANCE.md` |
| Mera Hisaab (expenses, cash/bank, verified balances) | `accounting.py`, `cashbank.py`, dashboard | read-only Windows snapshot: totals, spending heads, Cash/Bank + review flags, period filter | IMPLEMENTED (issue #79, read-only) | `main.js::Hisab`, `core/insights.js`, `insights_snapshot.py::hisab`; UI 20/20, integration 26/26; `AGENTS.md` rules 1-3 |
| Udhaar (supplier bills, paid/unpaid/remaining) | `payables.py::settle` + party ledger | read-only snapshot: bill/paid/remaining + statuses; no settle control | IMPLEMENTED (issue #79, read-only) | `main.js::Udhaar`, `insights_snapshot.py::udhaar`, `windows/payables.py`; unknown bills `Not known`, phone-side posting prohibited |
| Party / Supplier Ledger | `accounting.py` party-ledger + journals | read-only supplier list/detail: original dates, vouchers, running balance, search + type filter | IMPLEMENTED (issue #79, read-only) | `main.js::PartyLedger`, `insights_snapshot.py::parties/party_detail`, `docs/ACCOUNTANT_HANDOVER_CHECKLIST.md` read-only route list |
| Project Summary | project report / budgets from same engine | read-only per-project totals, category breakdown, review flags, period filter | IMPLEMENTED (issue #79, read-only) | `main.js::ProjectSummary`, `insights_snapshot.py::projects`, `windows/projectreport.py`; no phone-side grouping |

## Compatibility defects found in this audit

1. **Build metadata drift (fixed in prior commit `fdfe86a`):** source defaults were `1.0.8`/`108` while the shipped and installed APK is `1.0.9`/`109`. Package, lockfile and Gradle defaults aligned; explicit `-P` values remain mandatory for a real release.
2. **Unbounded voucher-assignment push (fixed in this branch):** `sync.js` sent every pending `assign_voucher` operation in one request. Windows 2.7.10 rejects more than `MAX_OPS=200` with `too_many`, so 201+ provisional vouchers could never be assigned. A failing regression first reproduced `{"ok":false,"code":"error","error":"too_many"}`; pushes are now batched at `PUSH_BATCH=40`.

## Explicit non-goals (do not "fix" without owner approval)

- Phone-side journals, payables, cash/bank selection, Shared Bill regrouping of confirmed rows, tax or multi-currency: these would create a second accounting system or invent facts, violating the PC-authority and evidence rules.
- Installing a debug/test APK over the owner's production app, changing pairing, or syncing against live `I:/KharchaBook_Data` during this audit.
