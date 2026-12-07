# KharchaBook Windows release runbook

This is the exact process used for Windows 2.7.0 and 2.7.1. Follow it step by step. **Stop at the first failed check** and report it; never skip or "fix forward" a failed check.

## Rule zero: do not break what already works

The owner's standing rule: **new work must not break the existing UI/UX or any feature that is already built.**
- Don't redesign or restyle existing screens, rename existing buttons or labels, move existing controls, or remove features. Add new things beside them, in the existing Quiet Precision style.
- Existing behaviour stays the same: fast expense capture, Plot/General registers, vouchers, qty/rate basis, discounts, receipts, documents, search, exports, backup/restore/merge, offline use, phone sync, signed updates.
- Every test that passed before must still pass (step 2). If an existing test fails, fix your change, not the test. Change an old test only when it asserted an exact old count or text that your new feature legitimately extends, and explain that in the PR.
- Live data is never test data: `I:/KharchaBook_Data` (also reached through `C:/Users/abc/KharchaBookLite`) and the installed app in `I:\KharchaBook Lite` must not be touched. Use disposable `KHARCHABOOK_HOME` folders only.

## Paths on this PC

| What | Where |
|---|---|
| Source repo (private) | `Muhammadusamataj/KHARCHABOOK-LITE`, branch `main`. One checkout: `J:\DevEnv\projects\KharchaBook\source` (add short-lived worktrees beside it only while working; remove them after) |
| Public update repo | `Muhammadusamataj/KHARCHABOOK-LITE-UPDATES` (latest release = live update feed) |
| Signing key | `I:\kharchabook-release-signing-key.pem` (Ed25519, not passphrase-protected) |
| Playwright for Edge/Sandbox tests | `J:\DevEnv\projects\KharchaBook\DevTools\playwright` (`node.exe` + `package`) |
| QA folders, one per candidate | `J:\DevEnv\projects\KharchaBook\QA\Windows-<version>-Candidate` (delete after the release is verified) |
| Previous installers | inside the previous candidate's `release\public-ready\` folder, or download them from the public release |

**Signing key rules:** never open, print, copy, move, upload or commit the key file. Only ever pass its path to `packaging/release_tool.py publish`. If the key is missing, stop and ask the owner.

## Disk space and cleanup (owner rule, 2026-11-21)

C: once filled up to 0 bytes from test and build leftovers. Every agent must:
- **Keep temporary work off C:.** Before tests or builds, set `TEMP` and `TMP` to a folder on J:, for example `J:\DevEnv\projects\KharchaBook\tmp\<agent>\temp`. Put PyInstaller `--workpath`/`--distpath`, disposable `KHARCHABOOK_HOME` folders and QA folders on J:.
- **Check space first.** Before a build or a Windows Sandbox run, C: must have at least 3 GB free. Sandbox stores its data on C: under `C:\ProgramData\Microsoft\Windows\Containers`. If there is less, stop and tell the owner. Never delete anything on C: that you did not create yourself.
- **Clean up after yourself** when the work is done or abandoned:
  - delete your disposable test homes, temp folders and download checks,
  - delete `build/` and `dist/` folders you no longer need,
  - delete leftover `_MEI*` folders you created in `%TEMP%`,
  - remove finished git worktrees (`git worktree remove`).
- **Keep** the QA evidence (`J:\DevEnv\projects\KharchaBook\QA\Windows-<version>-Candidate` (delete after the release is verified): Sandbox result, test log, screenshots and the published files) and anything the owner created.
- **Report** in the tracker log what you cleaned and how much C:/J: space is free.

## Steps

### 1. Branch and version
1. Create a branch from `main`: `codex/windows-<version>-candidate`.
2. Bump the version in exactly three places, keeping the files' CRLF line endings. Do this with a byte-level replace, not `sed` (it rewrites whole files):
   - `windows/app.py` (`VERSION='X.Y.Z'`),
   - `windows/packaging/KharchaBook.nsi` (`!define VERSION   "X.Y.Z"`),
   - `windows/packaging/version_info.txt` (`filevers`/`prodvers` `(X,Y,Z,0)` and both `'X.Y.Z'` strings).
3. Check:
   - `python windows/packaging/check_build_version.py X.Y.Z` prints "Build version consistent".
   - `git show --stat HEAD` shows only a few changed lines per file.
- Use a patch bump (2.7.1 → 2.7.2) for fixes and small features, and a minor bump (2.7 → 2.8) for big features or a data-format change.

### 2. Full tests on disposable data
Run these from `windows/tests` with a free `KHARCHABOOK_PORT`, for example 18780.
1. Python suites:
   ```
   python -m unittest test_easyaccounting test_accounting test_payables test_receivables test_credits test_cashbank test_bankrecon test_trialbalance test_profitloss test_balancesheet test_projectreport test_journalcorrection test_backend test_v23 test_register_edits test_template_durability test_kb22_rate_basis test_kb_discounts
   ```
   - Expect OK. `test_backend.T.test_csrf_and_dns_rebinding_blocked` is known to be flaky (about 1 in 10); rerun it alone. `test_performance_large_book` can miss its 1.5 s limit under full-suite load; rerun it alone.
2. Phone sync suites:
   ```
   python -m unittest test_sync.Sync test_sync.SyncReadFiles test_sync.SyncCommittedEdit test_sync.VoucherAuditOwnership
   ```
   - **Never run the `Relay*` classes.** Historically `test_amount_search...` errored on a missing helper `test_v24`; current `main` inlines that xlsx helper in `test_sync.py`, and the no-Relay subset is **37/37 OK**. If the old error reappears, record it as a test-harness issue, not a product failure.
3. Edge tests: start `python app.py --server` with a **new empty** `KHARCHABOOK_HOME` and its own port for each test, then run the test with these environment variables:
   - `QP_DISPOSABLE=1`, `QP_URL=http://127.0.0.1:<port>`, `QP_EXPECT_DB=<home>\kharchabook.sqlite3`,
   - `QP_EVIDENCE_DIR=<folder>`, `QP_PLAYWRIGHT=J:/DevEnv/projects/KharchaBook/DevTools/playwright/package`,
   - `QP_RECEIPT=windows/packaging/sandbox/receipt.png`.
   - The tests are `e2e_easyaccounting.cjs`, `e2e_accounting.cjs` and `e2e_windows_daily_integration.cjs`, plus the e2e file of any area you changed. All must print PASS.

### 3. Build
1. From `windows`, run `python -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging/KharchaBook.spec`.
2. Then run NSIS **from PowerShell** (Git Bash mangles `/V2`): `& "C:\Program Files (x86)\NSIS\makensis.exe" /V2 /DVERSION=X.Y.Z packaging\KharchaBook.nsi`.
3. Check: `dist\KharchaBook-Lite-Setup-X.Y.Z.exe` exists (about 20 MB). Record its SHA-256.

### 4. Data-format check (only if `SCHEMA_VERSION` changed)
- Upgrade a **copy** of a disposable older database with `store.migrate(db, safety_dir, version)`.
- Check:
  - all old rows are unchanged,
  - `PRAGMA integrity_check` is ok,
  - the "Before upgrade (data vN)" safety copy matches the original,
  - a second run makes no new backup.
- Never use live data, even read-only copies, without the owner's approval.

### 5. Windows Sandbox upgrade test (required)
1. From `windows`, run:
   ```
   python packaging/prepare_sandbox.py --old-installer <installer users have now> --old-version <that version> --old-schema <its SCHEMA_VERSION> --out J:/DevEnv/projects/KharchaBook/QA/Windows-X.Y.Z-Candidate
   ```
2. Start the printed `.wsb` with `WindowsSandbox.exe`. A window opens and closes by itself in about 5 minutes.
3. Check: `sandbox-evidence\result.txt` says PASS, and `test.log` has all PASS lines (data, vouchers, receipt hashes, safety backup, rollback binary, Summary/paid-from checks, dialogs).
- The test installs the old version, adds synthetic data, then runs the new installer over it.
- Edge e2e runner: give each disposable server `KHARCHABOOK_DOWNLOADS=<home>\saved-files` (and `QP_HOME=<home>`) so saved files never land in the owner's real Downloads. `e2e_quiet_precision_final_gates` Gate B needs a packaged 2.6.7 build and a staged feed; it is historical and not a release gate (Gates A/C/D pass on current code).
- Never delete the `sandbox-evidence` folder (only empty it): the `.wsb` maps it, and Sandbox silently fails to start if it is missing.
- This PC has no pagefile (memory limit = 15.7 GB RAM). If Sandbox closes without a `result.txt`, check the System log for "low virtual memory": add `<MemoryInMB>3072</MemoryInMB>` after `<Configuration>` in the `.wsb`, close heavy apps, and if Hyper-V then shows 0xC0350012, restart the PC.

### 6. Sign/publish approval (standing approval recorded 2026-11-21)
Report the test results, the installer SHA-256 and the planned sequence number. **Standing owner approval (2026-11-21):** do not ask before publishing. Publish automatically **only when every check passes**: all tests pass, the Sandbox upgrade test is PASS, the live-feed sequence matches (live + 1), and the version is consistent. If **any** check fails, do not sign or publish; stop and report what failed. Right after publishing, erify_public_release.py must PASS; if it fails, report at once.

### 7. Sign
1. Download the current live feed from the latest public release into `release\current-latest`: `kharchabook-updates.json`, `.sig`, both Android json/sig files, the Android APK and its update ZIP.
2. Check that its sequence matches the last recorded release; check this file's release log below.
3. Copy the manifest and its `.sig` into `release\signed-seq<N>` and sign:
   ```
   python packaging/release_tool.py publish --key "I:/kharchabook-release-signing-key.pem" --installer dist/KharchaBook-Lite-Setup-X.Y.Z.exe --version X.Y.Z --channel stable --notes <notes.txt> --dest <signed-seq folder>
   ```
4. Check: it prints "Manifest sequence N written".
- **A sequence number can never be reused.** If signing happens but publishing is abandoned, record that sequence as used and don't reuse it.

### 8. Publish
1. Put exactly these 7 files in `release\public-ready`:
   - `kharchabook-updates.json` and its `.sig` (the new ones),
   - `KharchaBook-Lite-Setup-X.Y.Z.exe`,
   - `kharchabook-android-updates.json` and its `.sig`, the Android APK and its signed update ZIP, **byte-for-byte from the previous release**. Android discovery needs them in every latest release.
2. Run `gh release create windows-vX.Y.Z --repo Muhammadusamataj/KHARCHABOOK-LITE-UPDATES --target main --latest --title "KharchaBook Lite Windows X.Y.Z" --notes-file - <7 files>`.
   - The upload takes several minutes, and the release stays a draft until every file is up.
   - Write the notes in plain language, with the sequence and Setup SHA-256, as in `windows-v2.7.1`.

### 9. Verify the public release
1. Run:
   ```
   python packaging/verify_public_release.py --expect-version X.Y.Z --expect-sequence N --from-version <previous> --from-schema <previous schema> --out <QA>\release\anonymous-download
   ```
2. Check: it prints PASS.

### 10. Finish
1. Open a PR from the candidate branch into `main` and merge it after the release is verified.
2. Add the release to the log below and a short entry at the top of `PROGRESS.md`.
3. Tell the owner to update the installed app from Settings → Software Updates → Check for Updates.
4. Clean up per "Disk space and cleanup" above: delete temporary test and build files, remove finished worktrees, keep the QA evidence. Record free disk space in the tracker.

## Release log

| Version | Sequence | Setup SHA-256 | Notes |
|---|---|---|---|
| 2.6.14 | 26 | `3c7662e4…3a402f` | |
| 2.7.0 | 27 | `c9534b37…9355f4f` | accounting foundation, data format 5 → 12 |
| 2.7.1 | 28 | `f3cd3ca2…962bc6d` | easy accounting, paid-from |
| 2.7.2 | 29 | `49aa1277f2e0615e1fccf82abc14b754af6da539170d784d0bb75e7a87d6e485` | Backup Merge copies paid-from choices; QuickBooks gap list (planning) |
| 2.7.3 | 30 | `6288d7ff538bdfbbf13f5c5392143cf7d3b4af7903f89554c2ad1eff63a8e4a6` | Budget vs actual (F1), receivable/payable aging and statements (F2), bank statement CSV/Excel import (F3); NEW Sandbox 2.7.2->2.7.3 PASS; verify_public_release PASS (Android 1.0.9 byte-for-byte) |
| 2.7.4 | 31 | `9cd2aef3047ed52cb381390e052c8300069b0dae51d9792783dc551f1df5b4c3` | Speed: coalesced after-save recovery backups (Task A) and removed accounting/report N+1 with identical outputs (Task B); save/Accounts screens under targets on 5k. NEW Sandbox 2.7.3->2.7.4 PASS; verify_public_release PASS (Android 1.0.9 byte-for-byte). PR #42 merged. |
| 2.7.5 | 32 | `4a77a08989b8c7d97b535b31f3b26130e1a1462cbc8795745754d7665a753688` | F4 recurring entries (explicit-confirm post/skip, batch undo), F5 estimates->invoices (non-posting until explicit convert), F6 read-only audit-log view. No schema bump (data format 12). Required gates + NEW Sandbox PASS; verify_public_release PASS (Android 1.0.9 byte-for-byte). PRs #43/#44/#45 merged. Row added 2026-11-22 from the signed seq-35 feed manifest and TRACKER release-note log (original log row was missing). |
| 2.7.6 | 33 | `d487dee7141cf8834e8e4ad5aeaf2b762f0f70d778a29ee53e189f545cf7a230` | Simple Stock Count (Inventory): per-register in/used/adjust/left, optional linked expense same register; app_meta `inventory_stock_v1`, no schema bump, no avg/FIFO, no accounting posting. Step-2 153 OK/4 skipped; sync subset 37 OK; changed+3 core Edge e2e PASS; NEW Sandbox 2.7.5->2.7.6 PASS (schema 12); verify_public_release PASS (Android 1.0.9 byte-for-byte). PR #49 merged. |
| 2.7.7 | 34 | `f1fecb50892bd910280062aa703725842130a7f6dda4737220c6964408efcf88` | Simple Payroll: monthly salary + payment + advance/loan deduction per employee; app_meta `payroll_v1`, no schema bump, no attendance/overtime/tax, no accounting posting. Step-2 159 OK/4 skipped; sync subset 37 OK; changed+3 core Edge e2e PASS (daily integration clean rerun, known flaky first timeout); NEW Sandbox 2.7.6->2.7.7 PASS (schema 12); verify_public_release PASS (Android 1.0.9 byte-for-byte). PR #52 merged. |
| 2.7.8 | 35 | `c3eff397bd4968af66b6de52a7b99ae6c124a1cc6b8167d149f8fc8d50f584c0` | Shared Bill (multi-line + retro grouping of saved entries), simple unpaid/part payment from the ordinary expense form, per-entry paid-from review, adjustment hard-gate, stale accounting baseline fixture fix. No schema change (data format 12). Combined verified tree `828f966e`: 227 tests OK/4 skipped, 8/8 key Edge e2e PASS, sync 41/41, backup/restore/merge 4/4. Candidate 2.7.8: 227 tests OK/4 skipped; NEW Sandbox 2.7.7->2.7.8 PASS (schema 12, data/vouchers/receipt hashes/backup/rollback/summary/dialogs); verify_public_release PASS (Android 1.0.9 byte-for-byte). PRs #64/#59/#61/#60/#62/#63 + topology repair #65 merged. |
| 2.7.9 | 36 | `14c4be3ac33ccd201cc42f9eec4e2b19939b8b7bd08d3c0ef414452233db41cd` | Fix: a bill-less ("No receipt yet") Shared Bill again shows the clip and opens the viewer on every member entry, and a new receipt can be uploaded straight from the viewer. No schema change (data format 12). Branch `fix/shared-bill-noreceipt-clip`: focused Python 5/5, new + 2 existing Shared Bill Edge e2e PASS (light/dark), 3 required core Edge e2e PASS, full Python suite 166 OK/4 skipped, sync 37 OK; PyInstaller + NSIS PASS; NEW Sandbox 2.7.8->2.7.9 PASS (schema 12, data/vouchers/receipt hashes/backup/rollback/summary/dialogs); verify_public_release PASS (Android 1.0.9 byte-for-byte). PRs #70/#71 merged. |
| 2.7.10 | 37 | `79b74be3aee6b0d0aee172c76788ab23578a576a97da731d39cbcf683918cf02` | Accuracy fix: PDF/Excel statement export no longer claims "1 receipt" for a bill-less Shared Bill group; the register clip still shows so the missing bill stays visible, and the count returns once a bill is attached. `project_file.py` guards a bill-less shared reference explicitly. No schema change (data format 12). Branch `fix/billless-export-receipt-count`: regression reproduced before fix (PDF text contained "Saved item 0 · 1 receipt"), then focused `test_shared_bill_retro` 6/6 OK; full Python suite 167 OK/4 skipped; sync 37 OK; 6 Edge e2e PASS (bill-less + 2 shared-bill + 3 required core); PyInstaller + NSIS PASS; NEW Sandbox 2.7.9->2.7.10 PASS; verify_public_release PASS (Android 1.0.9 byte-for-byte). |
| 2.7.11 | 38 | `35af4fb86152689f4b0ddae2af36312f92fc2bc33befa4dba7eba2baa7f57850` | Issue #79 encrypted read-only insights snapshot route for Android plus the four read-only financial screens (Mera Hisaab, Udhaar, Party Ledger, Project Summary) on Windows; no schema change (data format 12), no invented balances or postings. PRs #80/#84 merged. Full Python 156 OK/4 skipped, sync 37 OK, focused 4/4; NEW Sandbox 2.7.10->2.7.11 PASS (data/IDs/vouchers/timestamps/Rs 11,050/receipt+document SHA/backup/rollback/dialogs); PyInstaller + NSIS PASS; `verify_public_release.py` PASS. Production in-place install PASS after verified backup `J:\KharchaBook_Backups\pre-2.7.11-20261123-105635`; DB/attachments/settings fingerprint unchanged. Android 1.0.10 (code 110, seq 11) published alongside; the Vivo upgraded in place through the app's signed GitHub-release flow (no ADB install). Evidence: `QA/Windows-2.7.11-Candidate/RELEASE_EXECUTION_2026-11-23.md`, issue #83 comments `7106654261`/`7107688391`. |
| 2.7.12 | 39 | `01914afeaf38870e172fa6eda31edf9c41a7bbd718d972d694ebce41e7486f27` | Accounting audit fixes (stock/payroll data loss, advance double count, Cash/Bank balance, opening balance equity, aging totals, P&L refunds), payroll to register, Codex P02 Windows UX fixes, PR #74 unpaid-bill receipt + PR #93 commit-before-response. Released by Claude; Sandbox 2.7.11->2.7.12 PASS. |
| 2.7.13 | 40 | `1615eb6508d6a8091990c8c28cc91dd3434ad6ee302e44c4e4bd136b4a2f6f3a` | UX: expense form essentials-first with optional fold, Paid from beside Payment, grouped accounting tabs; fixes for template selection reset, category name loss, stuck Back Up Now; isolated test downloads; DESIGN_SYSTEM.md. Released by Claude; Sandbox 2.7.12->2.7.13 PASS; Android 1.0.11 carried. |
| 2.7.14 | 41 | `f4caa5df8e17346c42211981bcf1268ee08e478cede6556f550d468a4b96f963` | Quiet Precision 3.0 slice 1 (audit A1-A8, A13-A17): one plot summary row, quiet register tools, single accounting intro, voucher rate/per, bank-recon guidance, empty states, narrow layouts. Released by Claude; Sandbox 2.7.13->2.7.14 PASS. |
| 2.7.15 | 42 | `5d1d1129fa906335a715324bd0908203be3db2e3f67b4eee49e2784718a92f49` | Quiet Precision 3.0 slice 2: unified page headers, single KPI pattern, filter widths, flatter Project File, Needs Attention counts. Released by Claude; Sandbox 2.7.14->2.7.15 PASS. |
| 2.7.16 | 43 | `17b6a642126dcdc2dc95bf8ae469b401f57947f08619a7389a80d019056386a8` | Speed (openpyxl loaded on first Excel export, JS/CSS ETag revalidation, parallel boot fetches, 0.14 s view transition, F5 refreshes in place), optional per-entry Note (app_meta, no schema bump; PR #102 by OpenCode, reviewed), Add to Shared Bill for a saved entry (OpenCode, reviewed + 3 fixes: write lock, no-change replay, phone error path). Android 1.0.13 (code 113, Android seq 14) in the same release. Gates on 27ea4bd: Python 220 OK/4 skipped, sync 39 OK, 37/37 Edge e2e (1 known flaky passed on rerun), Android run 29/29 + screens 21/21 (1 offline-timing flake, 2 clean reruns); Sandbox 2.7.15->2.7.16 PASS (check now also asserts the new note field is empty for old entries); verify_public_release PASS first try. |
| 2.7.17 | 44 | `21a22531f8d8e49e563d4412e6dce0f92a94920ec00113d19afd2cf0d2ec876d` | Smart entry help (AI Phase A, owner-approved freeze exception): receipt photo reading with Windows OCR (suggestions only), unusual amount/rate note from the book's own history, description understanding (qty x rate), Settings > Smart help switches; one message per field. No schema change. Gates on 961db1a: Python 235 OK/4 skipped (template_durability WinError 10053 flake passed alone), sync 39 OK, Edge e2e 38/38 (saved_filters + 3 quiet_precision timing flakes passed on a quiet rerun), JS 2/2, test_assist 15/15; packaged exe OCR + amount check smoke PASS; Sandbox 2.7.16->2.7.17 PASS; verify_public_release PASS first try (Android 1.0.13 byte-for-byte). |
| 2.7.18 | 45 | `d702f48a81165f3dd917c13607028995217b9f8b760c6a47524050695de95cd5` | Entry Preview contract restored: descriptive dialog name kept and four Edge checks aligned (role prefix/selector, formatted rate, async register search, 30 s load timeout). No schema change; saved books and accounting unchanged. Gates on 80351e1: Python 252 OK/4 skipped, sync 39 OK, Edge e2e 38/40 full with 2 isolated flakes PASS, JS 2/2; accounting audit 23 PASS/0 FAIL; Sandbox 2.7.17->2.7.18 PASS; verify_public_release PASS; Android 1.0.13 carried byte-for-byte. PR #105 merged after release. |
| 2.7.19 | 46 | `cabdd500817563654d258a529034208f5cdc452f7c9aa00708120bf90b5c8932` | People + money (Paid to, people answer, Project picture with estimate, money received and left, monthly reminders via Recurring), Tidy/Needs Attention bulk actions (dismiss several, receipt not required for several with Undo, weak head guesses unticked), Overview Needs Attention placement, report note flushed before export (OpenCode PR #107 fix), compact sample banner, one on-screen negative convention, larger category switches. OpenCode work reviewed, finished and combined by Claude. Gates on a60337f: Python 259 OK/4 skipped, sync 39 OK, Edge e2e 44/44 (saved_filters + shared_bill_noreceipt timing flakes passed on a quiet rerun), JS 2/2; packaged exe smoke; Sandbox 2.7.18 (public installer) -> 2.7.19 PASS; verify_public_release PASS first try (Android 1.0.13 byte-for-byte). |
| 2.7.20 | 47 | `c56b2fd500c32d09d877eafcc376eccd0e07c4542154cbe12c87df03bb0b2a5e` | Automatic background download of a found update (Settings > Software Updates > Download automatically, default on, follows Check automatically; same signature + SHA-256 checks; failed download retried hourly; startup toast when ready). Installing still needs the owner. Gates on 7e32c29: Python 263 OK/4 skipped, sync 39 OK, Edge e2e 45/45 (journalcorrection, quiet_precision_remaining, saved_filters failed under full-run load and passed on quiet reruns; journalcorrection twice), JS 2/2; packaged exe smoke; Sandbox 2.7.19 (public installer) -> 2.7.20 PASS; verify_public_release PASS (Android 1.0.14 byte-for-byte). |
| 2.7.21 | 48 | `411a331b3d356ad7b7c818a1f753d3c1a7be0fcf38af8f7c6f65b72d9a7f8baf` | AI Phase B model manager (Settings > AI assistant: PC check + recommendation, folder chosen once, adopt existing copies after SHA-256, verified Move, Range resume, missing folder reported, only Delete removes, kharchabook-models.json; pinned llama.cpp b12329 + Qwen2.5 1.5B / Phi-3.5 mini / Qwen2.5 7B), AI Phase C accounting guide in Ask (route first: data stays exact; built-in guide without a model; streamed stoppable model answer limited to app facts), Project Tools grouped (6 groups, two columns), timing-flaky Edge tests stabilised. Gates on 6e01231: Python 285 OK/4 skipped, sync 39 OK, Edge e2e 48/48 first run (no reruns), JS 2/2; packaged exe smoke (AI routes, nothing created on disk); Sandbox 2.7.20 (public installer) -> 2.7.21 PASS; verify_public_release PASS (Android 1.0.14 byte-for-byte). Real-model engine run on hardware not yet done (needs owner OK for a 1.1 GB download). |
| 2.7.22 | 49 | `be00ce08b26b3587599187a0243f582657a4253880097b422ad4749034b5d520` | Receipt reader: a BILL row (bill/invoice number) is excluded from the largest-amount fallback, so the real total is offered (found by the Android 1.0.15 real-phone check; same lines are now a test on both platforms). No schema change. Gates on 6a70b1b: Python 286 OK/4 skipped, sync 39 OK, Edge e2e 48/48 first run (no reruns), JS 2/2; packaged exe smoke; Sandbox 2.7.21 (public installer) -> 2.7.22 PASS; verify_public_release PASS first try (Android 1.0.15 byte-for-byte). |
| 2.7.23 | 50 | `a6080ec04b9877d0496afeb9340793c36182ec0abc5d93aed0531c12ffd77397` | AI checked on real hardware (owner's Phi-3.5 + llama.cpp b12329 in a QA copy): model explains the built-in help note in simple English only, no book figures, user-typed amounts kept, other script / repetition stops it and shows the guide, 3-sentence cap; model download brings the engine; engine bound to a Windows job object so it closes with the app (it survived os._exit before). Tidy up farm/garden words (other agent, reviewed). No schema change. Gates on 9da8c5b: Python 291 OK/4 skipped, sync 39 OK, Edge e2e 48/48 first run, JS 2/2; packaged exe real-AI run (14.2 tok/s, no engine left); Sandbox 2.7.22 (public installer) -> 2.7.23 PASS; verify_public_release PASS (Android 1.0.15 byte-for-byte). A first build was discarded: another agent edited the worktree during PyInstaller, so the bundle did not match the gated commit. |
| 2.7.24 | 51 | `eed61501bd307d0c4bdbfbbb8aa7ba6ea31ecf9d775ebb79eb56c362b603dba5` | Audit fixes (QA/Full-Audit-2026-11-26): Backup Merge carries stock, payroll, money received, project estimates, customer estimates (merge_extras: add-only by id, register/entry mapping, feature checks, project estimate only where none, restore-screen option with counts, History line); Farm head in Tidy up; plain needs-review bill message; 12 guide topics; Paid to in the phone feed (fingerprint unchanged without it). No schema change. Gates on a57e033: Python 296 (test_csrf_and_dns_rebinding_blocked flaked once, rerun alone 3/3 OK per this runbook), sync 40 OK, Edge e2e 49/49 first run, JS 2/2; packaged smoke; Sandbox 2.7.23 (public installer) -> 2.7.24 PASS; verify_public_release PASS (Android 1.0.15 carried, then Android 1.0.16 published with these Windows files byte-for-byte). |
| 2.7.25 | 52 | `50828a75d4a20f19f70b853c8cc0ce29927ec9f433b152c8abb7a39468dfb838` | 2026-11-27 code-review fixes, each verified first: Ask routes amount questions to data unless they clearly ask how-to (HIGH regression since 2.7.21); update-ready notice while open (10-minute check, once per version); toast groups (update notice never evicts Undo); numeric voucher chip uses voucher:; blank payroll/stock toasts; first cash/bank account as transfer target; Party Ledger All types; confirm before removing the backup password; AI settings subtitle; Ask stops AI on close; restore warns on unreadable funds/project estimate; bare 'minerals' not Farm; dark .tag.warn 4.9:1; sheets use dvh. No schema change. Gates on 352af73: Python 298 (csrf flake, alone 3/3 OK), sync 40 OK, Edge 49/50 (e2e_easyaccounting load timeout, alone 3/3 PASS), JS 2/2, test_ui_static; packaged smoke (amount question routed to data); Sandbox 2.7.24 (public installer) -> 2.7.25 PASS; verify_public_release PASS (Android 1.0.16 byte-for-byte). |
| 2.7.26 | 53 | `aa0d60310553eaa433ee85ea0d98d7920f4d72bc74ef8ff18599fae2d374995e` | Data safety: the Payroll/Stock screens parsed HTML-escaped JSON (never succeeded) and saved over existing records; real JSON, no save from an unreadable page, the server requires the current revision when records exist. External-audit fixes verified first: latest bill/invoice posting on a second edit, archive reverses unpaid bills/invoices, budget near at 90%, mapping preview count, project report refunds, reversals use posted lines, no silent party relink, part-payment retry, one refund per receipt, Stock buttons ('api is not defined'), strict toast check, HTTP/AI/backup/sync/bankrecon/relay hardening. No schema change. Gates on fc4493f: Python 312 OK/4 skipped, sync 40 OK, Edge e2e 50/50 first run, JS 2/2; packaged smoke (overwrite refused); Sandbox 2.7.25 (public installer) -> 2.7.26 PASS; verify_public_release PASS (Android 1.0.17 byte-for-byte). |
| 2.7.27 | 55 | `0c315e7d92eeef997ff46975b4409df17ca567f36e0a3d984627a1773721f76d` | Nine proven accounting fixes from QA/Deep-Audit-2026-11-28: a reviewed journal reversal followed by an archive no longer reverses the same bill/invoice twice; one payment is no longer counted as both contractor advance and bill settlement; deleting a linked bill payment reverses its posting and leaves the bill for review; advances counted once in the easy summary; archived bills/invoices no longer stay owed in party ledgers; paying a bill after a supplier becomes a contractor no longer splits the payable control; a register with open bills/invoices/bank records can no longer be deleted; bank-paid register entries appear as book lines in bank reconciliation; payroll paid/balance follows the linked register entry. No schema change, no new feature. Gates: Python 168 OK/4 skipped, sync 40/40, Edge e2e 10/10 (changed areas + 3 core), PyInstaller + NSIS PASS, Sandbox 2.7.26 -> 2.7.27 PASS, verify_public_release PASS (Android 1.0.17 byte-for-byte). Incident: sequence 54 was signed, then a background download task copied the old sequence-53 manifest over the staging files before upload; the first public verification failed. Per this runbook a signed sequence is never reused, so 54 was recorded as burned, sequence 55 was re-signed and the two manifest assets replaced with `gh release upload --clobber`, after which verification PASS. PR #119 merged. |
| 2.7.28 | 56 | `d950322e9822eec8cae30a03e71e39a0db726fb38ce21da980caaafbe5e3925d` | Owner-configurable update controls in Settings > Software Updates: check interval (30 min / hourly / daily, daily default) and install mode (Ask me default / opt-in Auto install / Off). Auto install runs only while no form is open, after signature + SHA-256 verification, with a verified pre-update backup and rollback. No schema change (data format 12). Gates on 432fa97: Python 159 OK/4 skipped, sync 40/40, Edge e2e 4/4 (changed area + 3 core), PyInstaller + NSIS PASS, Sandbox 2.7.27 -> 2.7.28 PASS, verify_public_release PASS (Android 1.0.17 byte-for-byte). PR #120 merged. |
| 2.7.29 | 57 | `82c605fe73398d6401bed5b9ee62983515638282130c39c317199cd8d515c3fc` | Restore checks receipt integrity before reusing existing files; Merge Undo restores expense details including discount, supplier, rate basis and plot-cost classification. Public signature, update offer from 2.7.28 and installer SHA verified. Data format 12. |
| 2.7.30 | 58 | `d3118b0406e33e8bc05bf83b1932a4ca87482b376ea205e6a7b56bb1196c1d34` | Reviewed accounting suggestions in the daily entry flow. Python 178 run, 4 skipped; sync 40/40; Edge 6/6; build and Sandbox 2.7.29 → 2.7.30 PASS; public verification PASS. Android 1.0.17 assets preserved byte-for-byte. PR #121 merged. |
| 2.7.31 | 59 | `47e97590f0272eb5cc0b9229c11dd9460d3e4b18c7f34c3073eb9a35af02bf67` | No Voucher filter and Select all shown. Python and sync: 196 passed, 4 skipped; Edge 4/4; Sandbox 2.7.30 → 2.7.31 and public verification PASS. Android 1.0.17 assets preserved byte-for-byte. PR #122 merged. |
| 2.8.0 | 60 | `76cdc2a0fe7c9ca441392b7c0f31a88b65bbb6b670c2dd7304827a101c1c9629` | Plot construction purchasing, stock, stage completion and non-posting quote drafts. Data format 12 → 13. Backend 176 passed/4 skipped, sync 41/41, Edge core and construction PASS, populated Sandbox plus packaged 376-bag flow PASS. Public and in-place install verified; 78 entries and 22 referenced file hashes preserved. Android assets unchanged. |
| 2.8.1 | 61 | `cd4039a6c073ad02f37c8ff06d8f9bf210907f7046ef5ab06a89b1adeda9f3e8` | Maintenance fixes over 2.8.0: selected-area saved-receipt crop retry with whole-document warnings preserved, measured-only stage visibility and labelled whole-stage rates, issue-correction preview, original-source links, HTTP denial fix, deep restore path, Quick Add draft handoff, Reports preview, Needs Attention focus, and Merge conflict classification. No schema change (data format 13). Python 188 run/184 passed/4 skipped; sync 41/41; Edge 6/6; packaged smoke PASS; native Excel recalculation PASS; Sandbox 2.8.0 -> 2.8.1 PASS; anonymous public verification PASS. Android 1.0.17 assets carried byte-for-byte. |
| 2.8.2 | 62 | `62088ad3637d1cebaace7ebdb200a81f34bb657b78d15f9f0c5697d5b086fd2c` | Combined with Android 1.0.18 (code 118, Android seq 19, APK `9ee69777…39ab72`). Deep-audit fixes, editable stage-linked entries (data format 13 -> 14), PR #126, PR #129 phone parity with review fixes, safe PR #130 hunks; Tailscale/relay off. Full checks 127 passed/0 failed/1 skipped (zipread run separately 3/3 on the signed ZIP); data-format check PASS; Sandbox 2.8.1 -> 2.8.2 PASS; verify_public_release PASS. Released by Claude (sole releaser, owner 2026-12-03). |
| 2.8.3 | 63 | `a7213a2281de545beaca88a3fc179bb3801da46feaf140069987ffcc5b9d6b53` | Phone browser sessions 7 idle days / 30 days (owner 2026-12-03). No schema change (data format 14). Full checks 126 passed (live-feed update gate: GitHub slow under load, 4/4 alone); Sandbox 2.8.2 -> 2.8.3 PASS; verify_public_release PASS; Android 1.0.18 carried byte-for-byte. |
| 2.8.4 | 64 | `f9d92c0694a2461969fb92c3878ca1dc1374b09e340e6c1bf9c0b51735b10fc9` | Combined with Android 1.0.19 (code 119, Android seq 20, APK `bcfbc87c…72e74c`, ZIP `9a9bb833…826c33`). Tailscale away-from-home sync (switch, sync-only tailnet listener, p[5] in the pairing code), the owner's own AI server (Ollama over Tailscale, private addresses only), Android Ask the guide over sealed ai_ask/ai_answer/ai_stop. No schema change (data format 14). Full checks 130 passed/0 failed/1 skipped (zipread run on the signed ZIP 3/3, staged 1/1); Sandbox 2.8.3 -> 2.8.4 PASS; verify_public_release PASS; public Android feed check PASS (seq 20, 1.0.18 offered 1.0.19, APK hash, 1.0.19 up to date). Real phone check left to the owner (owner 2026-12-04). PRs #134 and this release PR. |
| 2.8.5 | 65 | `697c5be4c9b2a8e3009a495768f1d00cf81b0ac19fd3a2ba35240af7c7164221` | Combined with Android 1.0.20 (code 120, Android seq 21, APK `f6b2ec86…48cb69ff`, ZIP `2c8620cc…468fd3e`). The owner's AI server answers routine questions (chat), explains spending from Ask's exact figures (explain, figures guarded), reads the built-in KharchaBook guide and the owner's AI notes, and saves Right/Wrong + corrections in ai-feedback.jsonl (used as examples); phone gets the same over sealed ai_ask (mode auto) and ai_rate. No schema change (data format 14). Checks 131 passed/0 failed (full suite killed twice for low PC memory, so run in groups: Python 62 + JS 2 in the full run, Edge e2e 55/55, Android quick 10 + run + screens; screens timed out once on #iStale under load and passed on rerun); zipread 3/3 on the signed ZIP, staged 1/1; Sandbox 2.8.4 -> 2.8.5 PASS; verify_public_release PASS; public Android feed PASS (seq 21, 1.0.19 offered 1.0.20). |
