# Quiet Precision risk-based acceptance

## Project Tools register deletion and recovery

**PASS** on packaged Windows 2.6.8 with a synthetic Plot register and an unrelated General register. Project Tools → Delete Register opened the visible confirmation. Its **Close** and **Cancel** controls dismissed it without any DELETE request or record change. **Delete Register** sent one DELETE. Recently Deleted displayed the register with two entries, and clicking **Restore** returned the original register.

The restored register and entries matched the original snapshots, including original IDs, vouchers V8 and V9, creation timestamps, rate basis, discount, adjustment and Rs 193,900 closing balance. The unrelated register matched its original snapshot. The receipt and independent supporting document kept their original attachment IDs and relationships. Their downloaded bytes matched the original SHA-256 hashes:

- Receipt `58e4265fbf875c19b80c18f431ce010d7a1c161e552a1d42dc31e3783061d2f1`
- Supporting document `7507fe8ae0699dbbab03a1ef7219b3daabfe8e1a004deeccc730b251a2c9bd92`

The local disposable folder `native-register-recovery-7f74ff8d` contains the confirmation screenshot, Recently Deleted screenshot and machine-readable results. The first run stopped before any delete due to an exact accessibility name locator. The passing run selected the visible menu control and checked its rendered label. No application defect was demonstrated. Three confirmation controls gained direct PASS evidence. The updated matrix shows 609 controls, 130 PASS, 2 equivalent, 0 FAIL and 477 NOT TESTED.

## Actual Windows folder picker acceptance

**Gate C PASS.** The existing packaged Windows 2.6.8 candidate ran on the interactive Windows desktop with an isolated data root and loopback port 19045. An isolated Edge window displayed its Backup Settings. Clicking **Change Folder** made the genuine `/api/pick-folder` request. Windows UI Automation identified the native **Browse For Folder** dialog by the packaged test server's child process, then used the folder tree, OK and Cancel. The route and picker responses were genuine.

| Case | Result | Observed result |
|---|---|---|
| Folder A selection | PASS | Native OK returned the path to synthetic Folder A and Backup Settings displayed it. |
| Folder A persistence | PASS | Reload displayed the same destination. |
| Native Cancel | PASS | The dialog returned null and Backup Settings kept Folder A both immediately and after reload. |
| Folder B selection and persistence | PASS | Native OK returned the path to synthetic Folder B. Backup Settings displayed it after reload and the disposable settings file contained the path. |

Executable SHA-256 `bff195c970e1ea7fad38943613199d5c4ce4ed1d30325d5499254cd3dbe4de79`. The screenshots are kept locally under the existing disposable `manual-native-picker` folder.

| Screenshot | SHA-256 |
|---|---|
| `qp-native-picker-Folder-A.png` | `0a2f2029cc220820d212b8ba2c5563c326c8c3feaad379826b506a931cb89eb9` |
| `qp-native-picker-cancel.png` | `e39a031a76f59cba655d99fe27830006f20daecf15dfd5157276c6647d619c4d` |
| `qp-native-picker-Folder-B.png` | `909bfd8f1c657e9b0862cacede9c10ffc741c9c6ed044ad4aede68239387a27` |

The disposable server was stopped, and its listener closed. Native invalid or unwritable selection was not exercised. The earlier in-app invalid-path and encryption evidence still applies. Only the local backup folder control gained a PASS. Current matrix: 609 static controls, 127 PASS, 2 equivalent, 0 FAIL, 480 NOT TESTED.

**Windows-only GO for release-candidate preparation.** The four Windows release-critical gates have direct UI evidence. Native Android acceptance and full static parity verification remain open. PR #2 remains draft and any release requires separate approval. This checkpoint supersedes the folder-picker NO-GO in the historical records below.

## Actual Windows 125% display scaling

**125% PASS.** Windows reported 120 system DPI before testing. Headed Edge on the interactive desktop reported `devicePixelRatio=1.25` with an actual 1528 × 732 CSS-pixel viewport. The browser used its real viewport and current Windows scaling. The packaged Windows 2.6.8 server used a fresh synthetic data root, and the host's display settings stayed unchanged.

- Dashboard, Register, Add Expense, Edit Expense and Backup Settings had no horizontal overflow. Add and Edit each showed Save and Cancel fully inside the viewport, and point checks confirmed neither action was obstructed. Both forms closed through Cancel. Register exact amount search returned the synthetic expense with the original rate basis. Ledger items and total matched before and after.
- A separate run at the same display setting opened the native backup picker. OK and Cancel were visible within the dialog boundaries. Invoking native Cancel returned null and kept the selected destination. The legacy WinForms picker reported 96 application DPI while the Windows desktop ran at 120 system DPI.
- Raw evidence and screenshots are kept under the disposable `native-dpi-125-b3b6b897` and `native-dpi-125-8a44b54b` directories. The disposable listeners closed.

**150% remains UNVERIFIED.** The active host setting was 125%. This run made no change to the shared desktop. The earlier 150% browser zoom check remains separate. The 125% work covered the existing workflows at actual scale and did not change any static-control status.

Baseline is PR #2 at 3930526 on Windows 2.6.8 / Android 1.0.8. This checkpoint changes evidence and tests only. The matrix preserves original and redesigned source locations, and tags each template for critical actions, conditional states, native evidence or equivalent coverage. Template totals are separate from workflow totals.

## Newly exercised workflows

| Unique workflow | Result | Evidence |
|---|---|---|
| Table density preference | PASS | Packaged risk script saved Compact and verified reload |
| Enter behavior preference | PASS | Packaged risk script saved Next and verified reload; full shortcut behavior is separate |
| Default expense date preference | PASS | Packaged risk script saved Today and verified reload |
| Report branding | PASS | Packaged risk script saved header and signature toggle and verified reload |
| General category management | PASS | Packaged risk script created, disabled and removed an unused category |
| Update preferences | PASS | Packaged risk script saved Beta and auto-check off and verified reload |
| Update address cancel | PASS | Packaged risk script typed a feed, pressed Escape and checked that update check stayed disabled |
| Phone Access validation and enable/disable | PASS | Packaged risk script rejected a short passcode, enabled and disabled access, and checked that pairing was unavailable while off |
| Financial history and recovery | PASS (API) | test_backend.T.test_history_and_recovery |
| Project transfer and Replace | PASS (API) | test_backend.T.test_transfer_to_new_pc_replace_is_exact |
| Receipt replace, remove and recover | PASS (API) | test_v23.V23.test_remove_recover_replace_and_survive_restart |
| Transfer with receipt bytes | PASS (API) | test_v23.V23.test_backup_contains_receipts_and_transfer_to_new_pc_replace |
| Historical edit authorization and retry | PASS (API) | test_register_edits.HistoricalEdits.test_permission_retry_and_receipt |
| Historical edit revision/epoch and protected identifiers | PASS (API) | test_register_edits.HistoricalEdits.test_revision_epoch_and_protected_fields |

14 newly exercised workflows passed. Browser results came from the packaged candidate, API results from the review source. The Phone Access test originally expected a disabled Pair button, whereas the entire pairing entry point is absent when access is off. The test was corrected and the Phone Access case alone rerun. No application regression was demonstrated.

## Reused evidence and limits

- PR #2 commit 3930526: packaged filter-consistent Excel/PDF; Bill Book, Project File upload/view/link/reuse/remove and final handover; import and bulk delete with confirmation and History undo; verified backup, Merge/Replace, unchanged identifiers, totals and receipt and document hashes; reduced motion and browser zoom emulation. Restore buttons that launch the same path-based dialog are separately recorded as equivalent coverage, with their originating screens still untested.
- PR #2 commit 7815b6b: packaged Budget, Contractor linked advance, Schedule milestones/progress/photos/history, KB-22 calculations and discount workflows. Android 15/15 browser workflows with simulated native plugins.
- Prior Windows 2.6.8 signed Sandbox run, sequence 19: Settings Check → Download → Install/Restart from populated 2.6.7 and up-to-date state passed. This establishes the prior release workflow. The redesigned update installation control still needs a parity exercise. No signing or installation was performed in this checkpoint.

## Pending release gates

- Windows: manual transfer dialog and encrypted unlock/undo states; attachment replacement/removal through the redesigned viewer; device grant/revoke through the redesigned Settings UI; signed feed save, check, download and ready/cancel in redesigned Settings; full keyboard/unsaved form matrix; advanced Settings variants such as backup passwords/destinations, branding logo, category rename/reorder and native pickers. Tested API or prior-release behavior does not substitute for those UI checks.
- Android: native camera, keyboard, picker, installation, hardware Back, QR and on-device authorized historical edits remain unverified. No disposable Android handset was used. Windows actual display scaling remains unverified.

Keep PR #2 draft. No live data or installations, keys, or approved releases were changed.

## Release-critical follow-up
Five additional redesigned packaged Windows workflows passed: (1) manual encrypted transfer, password validation, cancelled unlock, correct unlock, Merge and Undo; (2) report logo upload, reload persistence and removal; (3) category rename cancellation/save and reorder; (4) receipt viewer invalid replacement rejection, successful replacement, cancelled removal and confirmed removal; (5) slash, Q, V, N and Escape with an unsaved draft restored on reopen and no posted transaction. Scripts: e2e_quiet_precision_critical.cjs and e2e_quiet_precision_critical_follow.cjs. IDs, vouchers, amounts, creation timestamps and totals were unchanged where checked. Prior attachment hash and API recovery results remain the evidence for byte integrity and recovery; viewer removal recovery was not exercised through the UI.
Windows NO-GO remains: redesigned device grant/revoke and denied UI after revocation, signed feed save/check/download/ready cancellation, backup destination and password settings, and receipt recovery through Recently Deleted still need direct UI evidence. Native Windows scaling and native Android checks remain separate unverified gates. No application code, live data or published releases changed.


## Final Windows release-gate acceptance — 2026-11-15

Tested the packaged PR #2 Windows UI against isolated databases and files on J:. The app used disposable `KHARCHABOOK_HOME` roots. The Windows phone client was an encrypted protocol simulation paired through the visible Pair Phone flow; it was not a physical phone. The only source difference in the signed-feed test package was a temporary version label of 2.6.7 so the already-issued signed 2.6.8 update could be offered. No key, signature verifier, release payload, or production installation was changed. The actual packaged 2.6.8 build was separately used for the up-to-date response.

| Gate | Result | Direct evidence and limits |
|---|---|---|
| A — Phone Access and permissions | **PASS** | Redesigned Settings rejected a short passcode, enabled Phone Access, opened Pair Phone, granted register-edit permission to one encrypted disposable paired client, and showed the permission state. The authorized client edited a synthetic historical Windows-origin KB-22 row (7,000 × Rs 23,000/1,000 = Rs 161,000; revised to 6,000 × Rs 23,000/1,000 = Rs 138,000). Settings revoked permission; the client then received an authorization rejection and the posted rows/totals stayed unchanged. Entry ID, voucher `QA-V1`, and creation timestamp stayed unchanged. This validates app protocol/UI behavior with a simulated client, not physical-phone pairing or camera scanning. |
| B — Signed Software Updates | **PASS** | In the packaged 2.6.7-label disposable app, saved the real HTTPS release repository feed, checked for Windows 2.6.8, downloaded the authentic published signed installer, and matched its size/SHA-256 to signed release metadata. The ready state opened the install confirmation; **Not Now** cancelled it, the install endpoint was never called, and no installer was run. An inaccessible feed surfaced an error. The unmodified packaged 2.6.8 app returned “up to date.” No signing or installation occurred. |
| C — Backup destination and password | **UNVERIFIED** | The redesigned Settings saved and reloaded a disposable backup destination; cancel kept the previous value; invalid input was rejected. Password mismatch was rejected, a synthetic password persisted, encrypted backup generation succeeded, a wrong restore password was refused, Cancel made no restore request, and the correct password opened the restore UI and completed disposable Merge. However, the native Windows folder-picker UI was simulated at its API boundary for selection/cancel/error cases. The actual OS folder dialog and its visible select/cancel interaction were not directly tested, so this release gate is not fully closed. |
| D — Receipt recovery through UI | **PASS** | Added a synthetic 181-byte receipt, recorded its SHA-256, removed it from the redesigned viewer, restored it through Recently Deleted, then previewed and downloaded it. Restored attachment ID and original expense association were preserved; SHA-256 remained `52ad83ecb9fff7c9585ac05b65da90cdc78318510e5328500afa47946e2da63b`. Synthetic ledger/register/entry IDs, voucher, timestamp, and totals were unchanged. The downloaded bytes matched. |

No application regression was demonstrated. The harness had a stale-render timing assertion after revocation and an incorrect assumption that an automatically created backup exposed an inline Restore button; both were corrected in the test harness, then the focused checks passed through the visible Choose File restore workflow. The app itself was not changed. Harness: `windows/tests/e2e_quiet_precision_final_gates.cjs` (syntax checked). Test roots and artifacts remain disposable under `J:\KharchaBook_Archive\Disposable_Test_Work\Quiet-Precision-Acceptance`; no production database was used. A synthetic receipt download first landed in the standard Downloads folder; its path/hash were verified and that exact test file was removed. The rerun redirected the child test process profile and kept downloads inside its disposable root.

### Integrity, parity, and recommendation

- The permission test changed only its synthetic ledger from Rs 161,000 to Rs 138,000 via an authorized edit; the subsequent rejected edit caused no change. Gate D receipt removal/restore left its synthetic ledger totals and identity fields unchanged. Encrypted backup restoration and update cancellation ran only in disposable roots. No production data, source application code, signing keys, live installation, or approved release artifact changed.
- Static matrix: **609 distinct controls; 126 PASS; 2 covered by equivalent; 0 FAIL; 481 NOT TESTED**. The 17 new direct PASS rows correspond only to controls exercised by these four gates. The unverified folder-picker row remains NOT TESTED. Workflow evidence does not convert the other controls into passes.
- Windows display scaling was not tested on actual Windows DPI settings; prior Edge zoom/layout evidence is not a native scaling result. This remains unverified but separate from these four gates.
- Android native camera, keyboard, picker, installation prompt, hardware Back, QR scan, and on-device edit remain unverified; no Android device was used in this acceptance.
- **Windows-only recommendation: NO-GO for final acceptance until the actual native folder picker is exercised for selection and cancellation.** Other three Windows gates passed in the packaged application. PR #2 remains draft.

## Native Windows follow-up — 2026-11-15

Reviewed PR #2 comment 6883024519 at baseline 6c812ba. The existing disposable packaged Windows executable was present. Both desktop automation entry points failed before returning any window with “failed to write kernel assets: The system cannot find the path specified. (os error 3)”. No picker selection, cancel, second destination, screenshot, or actual Windows 125% or 150% scaling evidence was obtained. The existing packaged Settings and encrypted restore evidence remains applicable, including the simulated picker boundary.

Windows-only recommendation remains **NO-GO for release candidate preparation** pending real picker selection, persistence, cancellation, and selection of a second disposable destination. Actual Windows DPI and Android native verification remain separate. No static control status changed.

## Targeted desktop access diagnosis — 2026-11-15

Baseline ec96d16597a6054b3d02978ac685538792767d39. Desktop access remains BLOCKED. A successful JavaScript kernel reset was followed by a plain metadata-only JavaScript call, which failed before executing with “failed to write kernel assets: The system cannot find the path specified. (os error 3)”. This failure precedes import of the Windows automation package and interaction with KharchaBook. The known working directory and shell TEMP paths exist. Node is installed at C:/Program Files/nodejs/node.exe. Elevated read-only session inspection confirmed the console session is Active, session 1, with Explorer running. These checks do not establish the automation service's own writable asset path. The exact missing internal path/root cause remains UNKNOWN. No speculative runtime or application changes were made.

The existing disposable package launched independently. It reported frozen Windows 2.6.8 with health ok=true on port 19044 and wrote its database only under J:/KharchaBook_Archive/Disposable_Test_Work/Quiet-Precision-Acceptance/native-launch-5fce31728b2a42078a0cc839ccd58189. Package SHA-256 is bff195c970e1ea7fad38943613199d5c4ce4ed1d30325d5499254cd3dbe4de79. OS reported Windows NT 10.0.26100.0. The process exposed no main window handle to this read-only inspection. Consequently, startup health does not establish visible UI or native picker operation. The isolated app received its normal --quit request, the process exited, and port 19044 was no longer listening. launch-evidence.json and the synthetic app log remain in that disposable root.

C1 selection/persistence, C2 cancellation, C3 destination switching, and C4 native error handling remain UNVERIFIED. No native screenshots were obtained. Actual 125% and 150% Windows DPI remain UNVERIFIED. Previously passed encryption, restore, permission, updater, and receipt evidence was reused. No confirmed application defect was demonstrated. Parity counts remain 609 total, 126 PASS, 2 equivalent, 0 FAIL and 481 NOT TESTED. Windows-only NO-GO remains pending mandatory C1–C3 native evidence. An operational desktop automation runtime or a directly observed manual disposable GUI run is required to close the gate.
