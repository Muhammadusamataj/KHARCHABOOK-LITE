# Quiet Precision risk-based acceptance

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
