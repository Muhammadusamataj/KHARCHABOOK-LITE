# Current status - Windows 2.8.1

Windows 2.8.1 (signed sequence 61, data format 13) is public as the Latest stable update. It is a maintenance release over 2.8.0: selected-area saved-receipt crop retry, measured-only stage visibility, issue-correction preview, original-source links, HTTP denial and deep restore fixes, Quick Add draft handoff, Reports preview, Needs Attention focus and Merge conflict classification. Gates: Python 188 run/184 passed/4 skipped, sync 41/41, Edge 6/6, packaged smoke, native Excel recalculation, Sandbox 2.8.0 -> 2.8.1 and anonymous public verification all PASS. Installer SHA-256 `cd4039a6c073ad02f37c8ff06d8f9bf210907f7046ef5ab06a89b1adeda9f3e8`. The live installed folder was not changed by this release work; the owner updates in place when ready. See `../../docs/TRACKER.md` and `../../docs/RELEASE_RUNBOOK.md` for evidence and artifact locations.

# Previous release - Windows 2.8.0

Windows 2.8.0 (signed sequence 60, data format 13) is still the installed baseline. Plot Construction Stock, stage completion and quotation drafts passed the packaged workflow and populated Sandbox upgrade. The 2.8.0 live upgrade preserved existing accounting rows, vouchers and referenced file hashes.

# Historical development status - Windows 2.6.4

KB-01–KB-10 are implemented in the development source; see `docs/KB_FEATURES.md` and the root `HANDOFF.txt` for evidence and release gates. Sequence 13 belongs to an earlier 2.6.3 signed candidate with a draft-discard defect; do not deliver it as final. Windows 2.6.4 corrects the defect and requires a fresh signed sequence and disposable upgrade verification. No live installation or final-folder replacement has been authorized.

Earlier status follows:
## Current development — Windows 2.6.2 / Android 1.0.3

See [development and release gates](NEXT_RELEASE.md). Windows 2.6.1 sequence 11 remains the approved delivery. No live upgrade or publication.

## Windows 2.6.1 delivery

The verified Windows 2.6.1 sequence-11 release is delivered through `J:\KharchaBook_Final\Windows`. The previous verified Windows 2.6.0 sequence-10 release is archived under `J:\KharchaBook_Archive\Windows\2.6.0_2026-11-12_seq10`. See [release storage](RELEASE_STORAGE.md) for future releases. Both are software packages. Keep the separate financial recovery archives untouched.

## Windows 2.6.1 sequence 11 — 2026-11-12

- Plot Purchase Price appears once in Plot Acquisition Cost. General Opening Balance, calculations and stored records are unchanged.
- Windows Sandbox upgraded a populated 2.6.0 installation to 2.6.1 through Settings, and reported up to date after restart. Installed executable and JavaScript hashes matched the build. The database path, records, vouchers, dates, Rs 11,050 closing balance, receipt and supporting document bytes, settings and verified backups survived. Edge checked both summaries.
- The initial test stopped at an overly broad General Opening Balance selector after the upgrade and data checks passed. The same signed build passed the fresh run with the selector scoped to the financial summary.
- Sequence 11 and all installer hashes verified. Focused tests cover this release. The 2.6.0 regression suite remains the baseline. The disposable device server on port 18990 was stopped. Live data, recovery archives and installation were untouched. Owner approval is required for live installation or publication.

## Windows 2.6.0 sequence 10 — disposable release verification, 2026-11-12

- Private Windows candidate, schema 5 and backup format 2. Ed25519 manifest sequence 10 verifies with the existing trusted key. Installer SHA-256: `3e2ae024dd7bdc367e93004423f715917e0d03c6307daad2647779b83a1cdf63`. Sequence 9 remains historical.
- Actual Windows Sandbox Settings update from 2.5.2 to 2.6.0 passed with the normal default data path and a neighboring PIN test instance. The installer SHA-256, installed application and JavaScript hashes matched. The two seeded transactions, adjustment, voucher V8, dates, receipt and supporting-document IDs and bytes, settings, manual backup and Rs 11,050 closing balance survived.
- The signed workflow refused to install when the required backup path was unavailable, preserving the old app and rows. The successful pre-update backup verified. A committed expense after restart produced a verified backup with all three rows. Direct Setup also passed blocked preflight, populated upgrade and same-version reinstall. Plot Acquisition Cost showed Rs 102,500 separately from Rs 5,000 construction, while the register total remained Rs 107,500.
- The packaged updater rejected a modified manifest, an invalid signature, a modified same-size installer and the trusted but obsolete sequence 9. Packaged HTTPS check and staging passed. The folder recheck showed up to date after restart.
- Full Windows suite after Bill Book fix: 158 tests, 153 passed, zero failures, five skipped because the original v1 and v2.1 fixtures are unavailable. Both protected recovery archives verified independently by SHA-256 and scratch extraction: 47 original entries with one receipt, 46 re-entered entries with eight receipts. Live databases and installation were untouched.
- The owner reported that PIN worked on the vivo. Physical QR visibility and scanning remain unconfirmed at the owner's request. The previously signed Android 1.0.2 (sequence 3) is an earlier candidate. No new Android release was signed, installed or published for the pairing changes. Reboot, receipt and pending-queue preservation were not independently verified for the latest Android pairing source.
- The owner must approve any live upgrade. Confirm the intended dataset and path first, keeping the 46-entry and 47-entry archives separate. The signed updater offers 2.6.0 only to an older installed version. Same-version reinstall was verified with Setup in Windows Sandbox.

# Current project status — 2026-11-11

**Installed release reported by the owner:** 2.5.1. **Maintenance candidate:** 2.5.2, schema 5. The Project File and Handover changes are documented in the latest quality-tracker entry. The live installation remains outside this maintenance test.

The 2.5.1 local package used manifest sequence 7. The published stable update was left at 2.4.0, sequence 6. The 2.5.2 source is on `quality/master` and retains SQLite schema 5 and backup format 2. The original candidate ZIP is the recovery copy. The historical freeze on `feature/print-bills` remains in effect.

Phases 1–5 implemented and tested: conservative count-aware Excel matching and atomic replay-safe import; explicit date interpretation and suspicious-row review; LAN authentication tested through the actual listener; scoped confirmed Bulk Delete with whole-operation History Undo; preserved Print Bills integration; Project File supporting documents and composed final project handover. See the single active [quality tracker](QUALITY_TRACKER.md) and [integration handoff](MASTER_QUALITY_HANDOFF.md) for exact evidence and remaining gates.

Financial follow-up preserves decimal unit rates and rejects invalid quantities across entry forms. General-register nonzero opening balances now survive full/to-date Excel round trips via an explicit balance-only context row; original four columns and protected `sheet_bytes` generator remain unchanged. No live financial database or historical dates were corrected.

Schema 4→5 is additive supporting-document metadata, with the existing pre-migration safety snapshot. Financial rows, voucher identities and original files are preserved. Supporting-document removal retains bytes/history/backups; no automatic purge. Existing ZIP receipts, Undo Import and signed updater are retained.

Windows verification built an unsigned installer locally and installed and restarted it in Windows Sandbox. The cached 2.4.0 installer was also installed and restarted there. Separate tests migrated both a copy of the existing schema-4 database and data generated by the packaged 2.4.0 executable. See the quality tracker for exact checks. The local build is for verification.

The real Settings update and restart passed in Windows Sandbox from 2.5.0 and 2.4.0. The 2.4.0 upgrade also migrated schema 4 to 5. The verified safety backup, transaction identities, vouchers, receipts, settings and closing balance survived. Existing supporting papers were also preserved in the 2.5.0 upgrade. Five original-version fixture tests and physical phone/camera and printer checks remain unverified. The owner must approve live installation or publication.

Android APK, offline mobile sync, Tailscale and unrelated ERP remain deferred.

The Excel date maintenance correction is included in 2.5.1. Preview flags a same-amount, same-direction entry on the reversed day/month for review while keeping the date stored in a genuine Excel cell. An unresolved explicit date stops carry into subsequent blank rows. No historical records were corrected.

The follow-up duplicate audit also corrected changed-amount matching, stale preview revalidation and the sign shown for existing adjustments in preview comparisons.

## Android companion branch — 2026-11-12

A separate development clone holds **2.6.0 (Android companion sync)** on branch `feature/android-sync`, built on the verified 2.5.2 working tree. It adds `sync.py` and a pairing section in Settings › Phone Access. Schema 5 and backup format 2 are unchanged. The matching Android app source is a separate project (`KharchaBook_Dev\android`). 2.6.0 is a locally staged, signed sequence 9 candidate. The real Settings upgrade from 2.5.2 passed in Windows Sandbox and the signed Android 1.0.2 companion was verified against disposable data on the physical vivo. See the 2.6.0 section of `QUALITY_TRACKER.md`. The 2.5.2 release remains on hold in the original checkout.
