## Master Goal checkpoint — Windows templates in verified ledger backups

Published baseline: Windows 2.6.14 (sequence 26) and Android 1.0.9 (build 109, sequence 10). The owner confirmed scrolling in Supporting Documents, Project File, Construction Schedule and Contractor Agreements on installed Windows 2.6.14. Published versions and updater assets are independent of the draft work below.

| Workstream | Current evidence | Remaining acceptance |
| --- | --- | --- |
| Windows Expense Templates | PR #11 remains a standalone, verified browser-storage draft. This dependent branch uses existing SQLite metadata for templates. No database schema migration. Three disposable backend integration tests and ten Microsoft Edge cases passed. | Unsigned packaged compatibility and encrypted restore passed. Signed Settings upgrade and installer rollback require release acceptance. |
| Windows Saved Filters | Draft PR #13. Seven Edge cases passed, including Save, Load, Rename, Delete, Cancel, restart and filter reset. Vouchers, entries, totals and receipt SHA-256 stayed the same. | Owner review; its saved filters remain browser-profile data. |
| Windows Supplier History | Draft PR #14. Four Edge cases passed, including exact supplier identity, register isolation and ledger/receipt preservation. | Owner review. |
| 200-operation sync | Separate issue #12 and draft PR #15. All 16 focused backend checks passed; the disposable 200-operation encrypted case with replay and recovery completed in 1.138 seconds. | Packaged and physical-device acceptance still pending. Issue #12 stays open. |
| Android acceptance | The published 1.0.9 baseline is distinct from PR #9. Existing native QR and offline-capture proof stays valid. | Finish isolated native receipt/PDF verification including original bytes, conflict/restore review and signed in-place data-preservation evidence. |
| Windows platform acceptance | Published signed Settings upgrade and owner-confirmed dialog scroll fixes are recorded below. | Actual Windows 150% scaling and timed entry acceptance remain open. |
| Unpaid bills | Deferred behind core acceptance. | Agree on a separate payable ledger and partial payment/reversal/recovery invariants before enabling. |

In the dependent Templates draft, open **Expense Templates** and use **Import browser templates** from the original profile and app address. Review the confirmation and verify the imported list before changing profiles or removing browser data. The original browser data stays available. Templates exclude voucher, expense date, register and attachment identity and only fill the draft. New templates follow the books through verified backups. Replace restores the backup template list. Merge can add templates only after opt-in and keeps the computer's same-name values. The 20-template cap skips any excess without deleting an existing template. Supplier contact details and notes can be present, so use encrypted backups when transferring them.

The three backend tests exercised encrypted Verify/Merge/Replace, same-name/capacity handling and stale or invalid write rejection. Edge exercised keyboard Save, overwrite and cancellation, Plot/General quantity/discount math, ordinary expense posting, invalid browser storage, reviewed import, Clear All, opt-in Restore UI, fresh-profile restart and light/dark layouts. Accounting identities, vouchers, totals and the original receipt SHA-256 stayed the same across template operations. The one explicit test expense produced the expected Rs 900 net adjustment. [Desktop light](docs/ux-evidence/windows-template-durability/templates-light.png) · [Narrow dark](docs/ux-evidence/windows-template-durability/templates-dark.png). Run logs: J:/kb-template-durability-qa/run-2 and J:/kb-template-durability-qa/backend-reload/results.log.

The packaged Windows check used exact reviewed source `98ad657b7f8879cf9d2f637dbc030186c10b5d29` frozen with PyInstaller. The archived published Windows 2.6.14 executable and the unsigned candidate took turns opening the same disposable populated books on J:. All four phases passed. The test started on the published package, imported a browser template with confirmation on the candidate, created an encrypted backup on the published package after reopening it, then verified fresh-profile startup and encrypted Replace on the candidate. Two registers, three existing entries, original timestamps and vouchers, Rs 10,360/Rs 3,000 closing balances, both attachment hashes and original backup bytes were preserved. The prefilled fixture showed Rs 1,000 gross, Rs 100 discount and Rs 900 net without posting. [Packaged screenshot](docs/ux-evidence/windows-template-durability/packaged-template.png).

Both packages identify as 2.6.14 for this local compatibility check. The candidate executable SHA-256 is `0291d5e3ed658c4a681d734168d8f0fa91375f05d45eca30b9e759fd5535ec03`. No signing sequence or release version was assigned. This used direct package transitions and does not establish signed Settings upgrade or installer rollback. Runner and logs: J:/kb-template-package-qa/verify-package.cjs and verify-package.log. No Vivo was attached at the Android native checkpoint; native receipt/PDF verification remains open.

Private review: [Templates #11](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/11) · [Saved Filters #13](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/13) · [Supplier History #14](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/14) · [Sync fix #15](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/15) · [Sync issue #12](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/12).

## Windows Expense Templates — verified feature branch, unreleased

Recovered the exact Kilo working patch (+92 lines in `windows/static/app.js`) and four untracked source/test files from `feature/expense-templates`. The original checkout was left in place. Its tracked patch and untracked files are backed up in `J:/kb-templates-recovery`. Kilo's opening-value snapshot and broken Clear All click were corrected in the Windows 2.6.14-based feature branch.

Templates in the full Expense form prefill common expense values and, for Plot only, quantity/rate-basis/acquisition fields. They never submit the form, store an entry or copy a voucher, date, register identity or attachment. Use the existing Save action to post. They retain the standard duplicate, rounding and rate/discount checks. The limit is 20, with explicit overwrite and Clear All confirmation.

Microsoft Edge passed nine focused cases plus browser/app restart. The same profile and origin retained storage through a disposable 2.6.13 to 2.6.14 feature-source transition. Daily expense regression (six checks) and Entry Preview/General form scrolling also passed. Save/load, overwrite/cancel, restore, and theme/layout evidence is under `J:/kb-templates-qa/run-3`. [Desktop light](docs/ux-evidence/windows-expense-templates/templates-light.png) · [Narrow dark](docs/ux-evidence/windows-expense-templates/templates-dark.png).

Templates are browser-local to the Windows profile and localhost origin. The ledger backup verifies and restores financial data but does not carry templates to a clean browser or another PC. Same-profile Merge retained templates. Changing localhost port/profile or clearing browser data can hide/remove them. No signed upgrade containing the feature exists yet. Run `windows/tests/e2e_expense_templates.cjs` with existing Playwright/Edge and a fresh loopback test server using the standard `QP_DISPOSABLE`, `QP_URL`, `QP_EXPECT_DB`, `QP_PLAYWRIGHT`, and `QP_EVIDENCE_DIR` test environment.

**Production acceptance recommendation.** Store templates in the existing backed-up SQLite metadata as non-financial preferences. Import the old browser values only after explicit review and successful durable write, and keep a recovery copy until verified. Confirm Replace restores the saved templates and Merge reports same-name differences without silently overwriting. If portable templates are needed, offer reviewed, versioned export/import through an encrypted backup, since supplier contacts and notes can be sensitive. Verify upgrade, rollback, restore and a fresh desktop profile before release. PR #11 currently uses browser storage only.

Initial backend discovery: 85 total, 79 passed, 4 skipped because the optional historical app fixture was absent, 2 errors. The amount-search test referenced an untracked legacy helper; it passed when rerun with the exact two archived helper functions on the disposable test path. The 200-operation bulk phone push timed out on the released 2.6.14 source and on the feature branch. Tracked separately in [issue #12](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/12). Template changes contain no Python/backend or sync changes. See `J:/kb-templates-qa/backend*.log`. Android native receipt/PDF completion stays separate.

## Windows 2.6.14 — signed and published

Frozen source `b9e555af66e78533127c4c9d0f54540da735a0bd`, Windows sequence 26. [GitHub Latest](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/windows-v2.6.14) publishes Setup SHA-256 `3c7662e40863677a41bb15be94439dd328b4d279643ab6baa8001a47f6a3402f` plus exact unchanged Android 1.0.9 / build 109 / sequence 10 assets.

The disposable Settings upgrade 2.6.13 -> 2.6.14 passed with the real signed folder feed, Install and restart. It preserved the original database path, IDs, vouchers, creation timestamps, amounts, Rs 11,050 balance, receipt/document bytes, settings and manual backup. The pre-update backup verified. The restarted app reported up to date. The separately installed candidate passed all eight scroll interactions.

The anonymous Latest endpoint returned all seven public assets with exact matching SHA-256. The Windows HTTPS provider discovered sequence 26, the trusted verifier and signed metadata selected 2.6.14 for 2.6.13, and Android's unchanged signed feed offers build 109 to build 108. Both current versions select no update. Disposable install and hosted verification are separate tests. The initial network reset and Android timeouts were recovered with validated HTTPS downloads and resume.

Evidence and hashes: `J:/kb2614-candidate/anonymous-hosted-proof.json`, `J:/kb2614-candidate/signed-test/candidate.stdout`, and `J:/kb2614-candidate/five-file-review-hashes.json`. Five verified files are privately staged in `J:/kb2614-candidate/verified-five-file-stage`. The permanent delivery folder still requires a separate replacement decision. No owner Windows installation was changed. Owner confirmation of 2.6.14, actual 150% Windows scaling and remaining Android acceptance are open.

## Windows 2.6.14 — unsigned candidate verified

Candidate Setup `J:/kb2614-candidate/KharchaBook-Lite-Setup-2.6.14-unsigned.exe`, SHA-256 `3c7662e40863677a41bb15be94439dd328b4d279643ab6baa8001a47f6a3402f`. The installer was built from `eb47d0210773aae263ef1f54f20c246ac3584261` with 2.6.14 app, NSIS and EXE metadata. This checkpoint records those exact version files.

In network-disabled Windows Sandbox, the actual unsigned Setup upgraded a disposable, populated 2.6.13 installation. It retained the database path, ledger and entry IDs, timestamps, voucher V8, both entries, Rs 11,050 closing balance, linked receipt and independent supporting document SHA-256 values. It produced a verified two-entry pre-upgrade backup and retained the old rollback executable. All eight wheel/keyboard/reachability cases passed against the newly installed app. Logs and screenshots are in `J:/kb2614-candidate/sandbox-evidence`. This was a Setup upgrade. The signed Settings upgrade remains pending.

In the separate fast-entry benchmark, three General Quick Entry runs took 2.596–3.785 seconds. Three Plot Add Expense runs with a supplied local receipt took 4.728–5.208 seconds. All six rows appeared once, and the Plot receipt bytes matched on download. `J:/kb2613-timing/timing.json` records the 110 ms input pacing and synthetic balances. The automated benchmark excludes human decision and OS file-search time. Owner timing and actual 150% Windows scaling remain open.

Published 2.6.13 / sequence 25 and Android 1.0.9 / sequence 10 remain in place. The 2.6.14 candidate is unsigned. Signing sequence is unassigned pending the authorized final issuance check. No host Windows app or financial data was modified.

## Windows project dialogs — scroll fix verified in disposable preview

Owner reported clipping in Supporting Documents, Project File, Construction Schedule and Contractor Agreements. In the unmodified 2.6.13 package, all eight dialog/viewport cases missed their lower actions. The outer dialogs clipped overflow without bounded scrolling content. Project File's grid also compressed sections that clip their own overflow when the body shrank.

The preview reuses the 2.6.13 executable with four changed frontend assets. All eight focused cases passed at 1280x720 light and 1024x600 dark: mouse wheel, keyboard Home/Page Down, visible header/footer Close and the lower form control. Ledger items, voucher and total matched before/after. Entry Preview and General Expense, plus project budget, linked contractor advance, milestone/progress photo and independent document SHA-256 checks passed in the same preview.

Evidence is in `J:/kb2613-scroll-check` (before.log, fixed.log, expense-regression.log, tools-regression.log, before-images and fixed-images). This is source and disposable preview verification. Published 2.6.13 remains the baseline, and a separately versioned signed update and owner confirmation are pending. Actual 150% Windows scaling is a separate check.

## Stable shared feed — Android 1.0.9 and Windows 2.6.13

The owner reported the Vivo post-update checks were okay after manually installing the exact 1.0.9 build 109 APK. The already issued Android sequence 10 was promoted to the [shared GitHub Latest release](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/android-v1.0.9) alongside the exact Windows 2.6.13 sequence-25 assets. Older versioned releases and manual downloads remain available.

Anonymous checks through the existing repository address used both applications' update verifiers. Android 1.0.8 selected 1.0.9 and downloaded the matching signed APK. Android 1.0.9 reported up to date. Windows 2.6.12 selected 2.6.13 and downloaded the matching Setup. Windows 2.6.13 reported up to date. Neither payload nor signed manifest changed during promotion. Evidence is on J: under Android-Live-109-Verif/public-testing.

## Windows 2.6.13 stable — signed delivery

[Windows 2.6.13](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/windows-v2.6.13) is public Latest, signed sequence 25. Frozen build commit `feae9fdfb48537c0c40ea857af6094213d66a1fa`. Setup SHA-256 `96dd719e1e837b9d5bf207e30540bf62b09fbdebec56deb816bbf4a775f3f858`.

The final package passed daily entry, Save & New, Undo, receipt-byte integrity, voucher handling, dialog scrolling, all eight Settings tabs, Back Up Now, Verify, Merge and Replace. On the prior identical report implementation, the Excel and PDF fixtures both reconciled Rs 450,012,498 brought forward plus Rs 144,900 net to Rs 450,157,398. The signed Settings upgrade ran from 2.6.12 to 2.6.13 in Windows Sandbox. It preserved the original test database, vouchers, timestamps, totals, document and receipt bytes, settings and verified backups.

The exact Latest feed was anonymously verified for Windows Setup and unchanged Android 1.0.8, build 108, sequence 9. A packaged Windows 2.6.10 client on the Windows host also verified the public HTTPS discovery and download of 2.6.12. The network-enabled Sandbox encountered a certificate-trust failure, so the actual 2.6.13 installation test used the signed folder and the public HTTPS checks ran separately.

Release artifacts, issuance and evidence are under `J:/KharchaBook_Dev/release-2.6.13`. Keep the signed offline ZIP private because it carries historical releases. 2.6.12 remains available for recovery. The next Android package is a separate gate.

## Windows-first acceptance — 2026-11-16

The exact public Windows 2.6.12 sequence-24 Setup payload passed the duplicate, receipt-viewer, filtered Excel/PDF and Project Tools workflows. Project Tools covered Needs Attention, budgets, contractor advances, construction progress photos and independent supporting documents. The signed 2.6.11 → 2.6.12 Settings upgrade and both hosted feed hashes were already verified.

The packaged daily-entry run reproduced a notification blocking the Cancel click after Save & New. Notification text is now pointer-transparent. The Undo button still handles clicks. The focused retest passed Save & New, receipt byte verification, voucher isolation, deletion Undo and Quick Entry. Backup Verify, Merge and Replace passed on short disposable J: paths, preserving rows, totals, vouchers, timestamps and both attachment hashes. All eight Settings sections and reduced browser viewport checks passed.

Limitations: the first disposable backup run exceeded the Windows legacy path limit in its deeply nested fixture, which caused missing attachment objects and verification errors. The short-path fixture keeps required files under that limit. The network-enabled Sandbox rejected the host network's TLS certificate chain, so the signed Settings upgrade and public HTTPS evidence are recorded separately. Trust checks were retained.

# KharchaBook development progress

## Windows 2.6.12 candidate — dialog scrolling

The owner reproduced clipping in Entry Preview and the General Expense form in published 2.6.10. In the exact 2.6.10 package, both dialog bodies returned zero mouse-wheel scroll at 1280×720 and 1024×600. The dialog layout now keeps the heading and actions visible and scrolls the body. Entry Preview can also scroll by keyboard. General Expense retains its gross amount, discount, category, date, voucher, supplier and receipt controls.

The focused regression passed at both sizes in a disposable copy of the packaged app with the corrected assets. Save, Cancel and Close remained reachable. The ledger was unchanged through preview and form cancellation. [Before and after](docs/ux-evidence/windows-dialog-scroll). Full 2.6.12 Setup and signed Settings upgrade verification are separate from this result.

## Windows unsigned 2.6.10 candidate — 2026-11-16

Built the unsigned Setup from reviewed commit `8e5bce4`, with a staging-only version change in app, executable resource and NSIS metadata. J: holds the build and test output under `Windows-Quiet-Precision-Integration/next-unsigned-8e5bce4`. Setup SHA-256 `a8078cf6e6f381c7970ba6930a854d6d235a3ee6bfada1e5d4c1ce95cafc72f7`.

**Disposable Windows Sandbox: PASS.** Installed 2.6.10 Setup over a populated 2.6.9 installation. Verified the same SQLite path, two original transactions, register identities, vouchers, timestamps, Rs 11,050 closing balance in the Plot register, correct General register balance, original receipt and document SHA-256, preferences and backup settings. The prior manual backup was unchanged and verified. The setup-specific pre-upgrade backup verified with both transactions. The initial harness mistakenly expected the direct Setup backup in the signed updater's backup list. The corrected check verified the actual setup backup on disk using the app's backup verifier. No application changes were needed for that correction.

The focused privacy inspection unpacked the exact unsigned installer and byte-compared 113 installed payload files against its frozen build. It inventoried 230 NSIS files and inspected 17 embedded first-party Python modules for known private fixtures, database payloads and signing material. The scan passed. The local 2.6.9 sequence-20 baseline signature and Setup SHA-256 verified, and the updater orders 2.6.10 above 2.6.9.

The signed Settings upgrade fixture is prepared at `next-unsigned-8e5bce4/settings-signed-prepared` on J:. Both scripts passed syntax checks. The offline Windows Sandbox recipe reuses the populated synthetic 2.6.9 baseline and checks real Settings detection, download, install, restart, data integrity, verified backups and up-to-date behavior. It has not been run against a signed 2.6.10 payload.

Replaced a historical transfer/export test fixture and project-context example with synthetic names, amounts and branding. The test changes are outside the Setup payload and do not require rebuilding the reviewed installer. Of six affected disposable tests, five passed and the V1 exact-export comparison skipped because KB_V1_APP was not configured. Existing Git history was preserved.

Settings signed upgrade, full issuance verification and publication remain open. No new sequence was issued. The production installation and approved release files were outside the test.

## Windows Quiet Precision integration — 2026-11-15

The Windows review branch applies the UI from drafts #6 and #7 to the published 2.6.9 source, preserving today's net spending, register balances, supplier lookup, voucher response protection, Save & New and shared Undo. The existing Dashboard, Register, Add/Edit, Entry Preview, Reports, Settings, Budget, Contractors, Schedule and Project File are styled together. Needs Attention now opens the correct entry and focuses Add Receipt from its own screen. The receipt controls in Add/Edit are keyboard buttons near amount and category.

The source app passed the focused Windows daily-entry workflows and 18 viewport/financial assertions. Filtered Excel and PDF used identical dates and kept the ledger unchanged. All eight Settings sections, Back Up Now, Verify, Merge and Replace passed with original ledger and entry IDs, vouchers, timestamps, totals, and both attachment hashes. Project-tool checks exercised contractor advance linking, budget values, a month-only milestone and a progress photo, and independent document upload without an expense or byte changes.

[Matched 1280 × 800 light/dark evidence for 11 screens](docs/ux-evidence/windows-quiet-precision-integration/README.md) records the real local Windows application served from source. The candidate checks Settings text contrast in both system themes. A broader native DPI and signed upgrade check for the new candidate remains open.

The unsigned packaged Windows EXE also passed the six focused daily workflows and a restart on a new isolated database. It retained the database path, original IDs, amounts, vouchers, creation timestamps and exact receipt SHA-256. The packaged web assets matched the reviewed files. Executable SHA-256 is `7ff5856c8d696344d6f556f3c7a834246d3dc90251ef7e9ee2d77ac0b6d5a490`. An initial packaged test timed out while waiting for the file chooser. The same binary passed after sending Enter through the focused button locator. No production update was issued.

Receipt viewer follow-up passed on the source app and the refreshed unsigned portable package. Enter opened the replacement picker, invalid files were refused, and the bytes sent by the picker matched the stored replacement byte for byte. Keep canceled removal, an injected server refusal left the receipt visible and attached, and a successful removal preserved the ledger rows and totals. [Viewer before and after](docs/ux-evidence/windows-quiet-precision-integration/README.md).

The refreshed package passed the before-save duplicate review. The warning showed voucher V41 and Rs 25,000, Cancel retained the typed draft and existing ledger, and Save anyway posted exactly one deliberate repeat under V41 while retaining the original entry. The disposable closing total was Rs 55,000.

## Windows expense entry supplier picker

Source work on `codex/windows-expense-supplier-picker`. Add/Edit Expense now loads supplier choices from the selected register when the optional section opens. It groups identical supplier details, keeps distinct contacts and locations available, and leaves typed fields alone when changing registers. The form can still accept manual supplier details if the history is unavailable.

Save & New now clears supplier fields and resets Adjustment to Expense for the next entry. Newly saved supplier details remain available through the picker for deliberate reuse. The Next field Enter preference advances through supplier inputs and then focuses Save instead of returning to Description.

Voucher metadata and Quick Entry save responses are scoped to the register and form that requested them. Switching registers removes the previous automatic voucher and hides its suggestion buttons while the current register loads. A voucher typed or explicitly selected by the user stays available for review.

Single-entry deletion now uses the existing Undo window whether it starts in the register or the Edit Expense form. A failed delete request restores the row if it is still in its visible register. The existing Recently Deleted history still handles recovery once the deletion is committed.

The Windows Dashboard shows net expenses dated today using the same signed amounts as the monthly figures. Register balances appear next to net spending where they differ. This is read-only and adds no database migration.

Windows 2.6.9 passed five focused disposable browser workflows against both source and the exact packaged candidate. The checks covered today's total and balance, register-specific suppliers and Save & New, delayed voucher suggestions, Undo and failed-delete recovery, and Quick Entry completion after switching registers.

Windows 2.6.9 sequence 20 was signed and [published as Latest stable](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/windows-v2.6.9) on 2026-11-15. The populated 2.6.8 → 2.6.9 Settings upgrade passed in Windows Sandbox, including restart, original database path, two unchanged expense rows, Rs 11,050 closing balance, receipt and Supporting Document SHA-256, verified backups and the up-to-date response. Frozen build source is `dc055a40f93f6348203d0e6d63bb8bef43438d51`.

The public feed passed anonymous Windows discovery, manifest/signature verification, full installer SHA-256 verification and the current-version check. Android 1.0.8 build 108 sequence 9 stayed on the shared feed with matching signed metadata and APK bytes. Live installations and the approved local final folder remain unchanged.

## Windows native backup folder picker acceptance

Gate C passed in the packaged Windows 2.6.8 app using its actual native dialog and a disposable database. Folder A saved and persisted, Cancel left Folder A unchanged, and Folder B saved and persisted. The parity matrix now records 127 direct passes, 2 equivalent controls, 0 failures and 480 not individually verified. All four Windows release-critical gates pass. Windows-only GO for release-candidate preparation. [Picker evidence and screenshot hashes](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-folder-picker-acceptance).

Actual 125% Windows display scaling passed for Dashboard, Register, Add/Edit Expense, Backup Settings and the native folder picker. Save and Cancel were visible and unobstructed, and the synthetic ledger stayed identical. Actual 150% and native Android verification remain open. [125% evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-125-display-scaling).

The packaged Project Tools delete confirmation and Recently Deleted register restore passed on synthetic data. Close and Cancel made no delete request. Confirm and Restore preserved both entries, the balance, original IDs, vouchers, timestamps and both attachment hashes. Latest parity counts are 130 PASS, 2 equivalent, 0 FAIL and 477 not individually verified. [Register recovery evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#project-tools-register-deletion-and-recovery).

## Quiet Precision Android register refinement — 2026-11-15

Grouped the always-visible **Sort by** and **Entry creation date** controls into a compact register toolbar. Labels and selectors align in two clear rows, reducing vertical clutter while keeping every choice immediately visible. Search, sorting and date-filter handlers are unchanged. Rebuilt the local Android web bundle from source; no APK was built.

Verification: `npm ci` from the locked Android dependencies, `npm run bundle`, JavaScript syntax checks, and the focused browser screen suite **16/16 passed**. At 360, 392 and 412 px widths, both controls stayed visible with no horizontal overflow. On synthetic entries, Recently Added First + Last 7 Days showed all three rows; clearing the filter restored the same rows and Rs 352,500 filtered ledger total. Browser plugin substitutes were used; native Android display and interactions remain unverified.

Synthetic before/after screen captures: [before](docs/ux-evidence/quiet-precision/android-register-before.png) · [after](docs/ux-evidence/quiet-precision/android-register-after.png). No accounting, database, sync, voucher, receipt, or update logic changed. Windows Gate C and actual Windows DPI remain deferred and unverified. PR #2 remains draft.

## Windows-origin expense editing — Windows 2.6.7 / Android 1.0.8 (108)

Implemented and tested against disposable data. In Windows Settings → Phone Access, choose **Allow register edits** for the specific paired phone and sync the phone once. Android can then queue edits for confirmed register entries offline. Windows still checks permissions, the backup epoch and the ledger revision before posting. The confirmed total stays in place while an edit is pending. Older servers leave the edit queued. Windows-origin edits use direct sync.

Focused checks cover permissions, old-server behavior, offline restart, Windows conflict, backup-epoch mismatch, retries, phone-origin edits, original vouchers and timestamps, receipt hashes and KB-22 amounts.



## Published baseline
Windows 2.6.6 sequence 17 stable and Android 1.0.7 sequence 8 testing prerelease are on the public binary release repository. Physical Android upgrade verification remains outstanding. See the previous KB22 development note for earlier test commands and the KB01–KB21 audit for historical evidence.


## Released Windows 2.6.7 and Android 1.0.8
Windows stable sequence 18 and Android testing prerelease build 108 sequence 9 are published in KHARCHABOOK-LITE-UPDATES. The populated Windows 2.6.4 signed Settings upgrade passed. Packaged Windows single-device authorization and disposable Android client offline, conflict, and direct-sync tests passed. Android release certificate continuity and signed ZIP verification passed. No disposable Android device was attached, so signed APK in-place preservation and on-device Edit UI remain pending.
Anonymous Windows signed feed discovery and installer digest verified. Android APK and ZIP public downloads verified. Windows full offline ZIP remains local because its historical setup binaries contain private examples. No live installs.

Windows startup fix (development): Start with Windows now recognizes Setup-registered custom install paths. Four focused checks passed. Packaged upgrade and Windows sign-in verification pending.

Windows 2.6.8 (signed sequence 19): custom install startup verified in Windows Sandbox. Signed 2.6.7 upgrade preserved the disposable database and attachment hashes. Enabled Start with Windows from General and verified tray launch with --tray. Android remains 1.0.8.

Hosted Android checks: the existing Android 1.0.8 saved repository URL uses /releases/latest/download. Keep the exact Android signed manifest, signature and advertised APK on every new latest Windows release of the shared public updates repository. Verified the public downloads and Android trusted signature, code selection and APK SHA-256. Device install was not performed.

## Quiet Precision development acceptance
The UX branch includes current development history. The attached prototype and PR design specification guided platform CSS changes. Figma was rate-limited. The source inventory captured 1,208 template and handler references before changes. The count is not a functional pass count.
Unsigned packaged Windows Edge checks passed 18 targeted assertions at 1280×720, 1366×768 and 1440×900 across light and dark themes. Overview, exact amount search, register, entry preview, edit form, reachable Save, Cancel and General settings were exercised. Original ledger rows and totals matched. Packaged project suite passed supplier, filters, overall budget, contractor, receipt review, document list and milestone workflows.
Android shares the revised surfaces and Inter font, with source-level browser checks using simulated Android plugins. Full control-by-control acceptance, Windows scaling, native Android keyboard and device workflows remain open. Never ship this as fully verified. No production install or signing.
[Parity matrix](UI_FEATURE_PARITY_MATRIX.md) · [before and after evidence](windows/docs/quiet-precision-evidence)

Acceptance evidence: packaged Windows project and schedule suites both passed, including supplier, contractor advances, budget, receipt review, document listing, milestone, photo and correction history flows. The Android browser suite passed 15/15 at 360×760 with simulated native plugins. Stale status assertions were aligned with current text and the denied-edit case now targets a Windows-origin entry.

## Quiet Precision remaining parity acceptance
Baseline: Windows source 2.6.8 (issued stable sequence 19), Android 1.0.8. No application code changes in this acceptance checkpoint.
The static matrix consolidates repeated markup into template controls and retains the old source occurrences for traceability. Runtime-generated choices and all permission/validation branches are still incomplete. See the matrix for explicit evidence rather than inferring a pass from unchanged markup.
Packaged Windows: all eight Settings tabs navigated; Back Up Now and Verify passed; Merge and confirmation-gated Replace preserved disposable register/entry IDs, vouchers, timestamps, total and receipt/supporting-document SHA-256. The separate filtered export test exercised Excel and PDF save, then opened both files independently and verified the in-period Rs 144,900 entry and exclusion of out-of-period entries.
Packaged Windows Edge layout checks at 125% and 150% emulation passed on a 19-entry fixture with long text, large amounts, focus and reduced motion. The narrow register uses its existing compact entry action. Actual Windows display scaling remains unverified.
Source-backed Edge checks passed Bill Book PDF, Project File file upload/reuse/linking/removal and handover, authenticated LAN upload/view, import and bulk delete with History undo, and numeric validation. Prior packaged project and schedule passes reused. No application regression demonstrated. A zoom test locator initially targeted the hidden desktop table below the existing responsive breakpoint; corrected the check to target the visible entry action.
Android browser evidence remains 15/15 from prior acceptance. No disposable Android phone was available. Native keyboard, picker, camera, QR, installation, back navigation and on-device edit confirmation remain unverified. Advanced Settings actions, manual transfer UI, all export variants, shortcut coverage and all remaining matrix items are pending. PR stays draft.

- Quiet Precision draft: 14 additional risk-based workflows passed. [Evidence and remaining gates](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md).

## Release-critical follow-up
Five additional redesigned packaged Windows workflows passed: (1) manual encrypted transfer, password validation, cancelled unlock, correct unlock, Merge and Undo; (2) report logo upload, reload persistence and removal; (3) category rename cancellation/save and reorder; (4) receipt viewer invalid replacement rejection, successful replacement, cancelled removal and confirmed removal; (5) slash, Q, V, N and Escape with an unsaved draft restored on reopen and no posted transaction. Scripts: e2e_quiet_precision_critical.cjs and e2e_quiet_precision_critical_follow.cjs. IDs, vouchers, amounts, creation timestamps and totals were unchanged where checked. Prior attachment hash and API recovery results remain the evidence for byte integrity and recovery; viewer removal recovery was not exercised through the UI.
Windows NO-GO remains: redesigned device grant/revoke and denied UI after revocation, signed feed save/check/download/ready cancellation, backup destination and password settings, and receipt recovery through Recently Deleted still need direct UI evidence. Native Windows scaling and native Android checks remain separate unverified gates. No application code, live data or published releases changed.


## Quiet Precision final Windows gates — 2026-11-15

Packaged PR #2 disposable acceptance: Phone Access grant/revoke and denied edit **PASS** using an encrypted simulated paired client; signed update feed save/check/download/ready/cancel, invalid feed, and current-version response **PASS**; receipt removal and Recently Deleted restoration with attachment SHA-256 and ledger identity checks **PASS**. Backup destination persistence/validation and encrypted backup/password/restore checks passed inside the app, but actual native Windows folder picker selection/cancel remains **UNVERIFIED**, so Gate C is not closed. Windows-only recommendation remains **NO-GO pending that native dialog check**.

Matrix updated: 609 unique static controls, 126 PASS, 2 covered by equivalent, 0 confirmed FAIL, 481 NOT TESTED. Do not interpret the 17 added control rows or these four workflow results as full parity. Android native/device checks and actual Windows DPI checks remain unverified. Evidence and limitations: [Quiet Precision risk acceptance](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). No application behavior changed; PR remains draft.

## Native Windows acceptance follow-up — 2026-11-15

Gate C remains UNVERIFIED. Desktop access failed at initialization with OS error 3 before the native folder dialog could be exercised. Actual 125% and 150% scaling were also unverified. Windows-only NO-GO remains pending the picker check. See [risk acceptance evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). Matrix counts are unchanged.

## Desktop access diagnosis — 2026-11-15

Targeted recovery confirmed the desktop runtime still fails before plain JavaScript execution after a kernel reset. The exact missing internal path remains unknown. Active Windows console session and installed Node were verified. The packaged disposable Windows 2.6.8 app independently started and passed its health check, then its isolated process was closed. Native picker and actual 125%/150% DPI remain UNVERIFIED. No application defect was demonstrated. Windows-only NO-GO and all matrix counts remain unchanged. Detailed environment and package evidence is in windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md.
