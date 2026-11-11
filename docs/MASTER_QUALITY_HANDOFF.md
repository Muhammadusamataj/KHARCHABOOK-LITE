# Master quality handoff — 2026-11-11

Candidate 2.5.0, SQLite schema 5, backup format 2. Branch `quality/master`. Stable remains 2.4.0. **Implemented/tested source, not release-approved, installed, signed or published.** Use `QUALITY_TRACKER.md` as the single current issue tracker; historical trackers are evidence only.

## Source lineage / integration

Exact local base: `8780e1d829c33b9510b5d5aa28468d51369abfdb`. Archive advertised upstream ID: `a4039d5c10f70c1b83b3f1437eb7bf1ef9506b4b`; original ZIP has 163 byte-identical source files and only README handoff-overlay difference. See SOURCE_LINEAGE.json. Upstream history/newer parallel approved branch absent; content reconciliation is not proof of an unobserved Git ancestor. Reconcile any newly supplied source before merging.

Frozen `feature/print-bills` HEAD `81378a32aefe2cffd39c69e3f038cb9a6e2a5e95`, implementation `be1f780`, docs `c8c50ac`/`81378a3`, unchanged. Master phases:

- `4aa591b`: P0 import/date/ledger/Undo/transfer integrity.
- `8e2ae52`: actual listener LAN auth tests; proxy transport corrected only in harness.
- `f1d7e8d`: scoped explicit Bulk Delete, whole-batch History Undo.
- `cf2e2dd`: original Print Bills integration; overlapping selection actions reconciled.
- `387133e`: Project File/final handover, supporting originals/backups/history.
- Final follow-up commit: see `git log -1`; financial round-trip/numeric input reliability, candidate metadata, regression evidence and this handoff.

Changed files against exact base are listed in MASTER_CHANGED_FILES.txt; obtain exact current commit via `git rev-parse HEAD`. Apply a reviewed diff, not directory overwrite. Never touch live financial data during testing.

## Behavior and data

Imports classify Already Exists / Possible Duplicate — Review / New / Invalid with conservative count-aware matching, date/worksheet choice, explicit carry/review, atomic revalidation and durable replay receipts. Invalid input cannot partially commit. General nonzero opening round trips use balance-only context without altering protected legacy Excel generator or four-column format. Whole-rupee amounts retained; decimal unit rates preserved; invalid quantities rejected rather than silently replaced. Undo Import retained and refuses destructive overwrite of later edits.

Bulk Delete validates exact scoped preview and explicit confirmation, makes safety backup, and restores whole operation with original IDs/vouchers/receipts via persistent History. Calculation selection stays read-only until separate confirmed action.

Project File extends existing receipts/storage with additive project_documents table/index (schema 4→5), no financial rewrite. Independent supporting upload/reuse/link, metadata search and original viewing/downloading. Removed supporting papers retain originals/history/backups indefinitely; no automatic purge. Backup/restore/transfer includes independent refs and remapped expense links; diverging metadata explicitly reported, keeps local. No invented expenses/quantities/suppliers/profit.

Final Handover composes existing overview/category summary, all-month ledger summary, detailed statement, original bill renderer/index and separate selected supporting papers/index. Explicit exclusions/missing warnings; absolute page references; original multipage/image orientations preserved without cropping essential content. Original Export Receipts ZIP retained. Export database/file immutability tested.

## Actual verification

112 backend tests: 107 passed, 5 genuine-fixture skips, zero failures (110.330s). Nine Chromium suite invocations pass, including actual LAN login/upload/view on mobile viewport and original desktop/mobile receipt/selection/refinement tests. 12/12 original Bill Book tests pass. Numeric save paths and General opening round trip independently verified. Current render visual inspection passed, including supporting pages; physical print not run. Large fixtures: 20k ledger API 192ms; 1000refs/1051pages/51indexpages ~32s under concurrent browser load. Logs/environment in packaging/test-results/quality/phase6-* and environment.json. Tested dependency pins: packaging/requirements-tested.txt; runtime/build dependency manifests retained. No claim of universal defect absence.

Both original LAN auth suites now reach the local server and pass unchanged 401/security assertions; production authentication was not weakened. Five genuine legacy fixture tests remain unverified (names in tracker). Source code/syntax/version checks pass, protected sheet_bytes AST/updater/release signer unchanged.

## Remaining gates / authorized release workflow

Genuine legacy fixtures; newly approved upstream/parallel source reconciliation if supplied; real Windows/phone/printer; authorized signing key/environment and genuine current stable installer+signed manifest remain unavailable. No real stable installation/updater restart performed, no EXE or signed ZIP produced, no published stable changed. Linux browser/backend testing does not clear these gates.

Before release: reconcile latest approved source; rerun combined suite/genuine fixtures; build Windows installer using existing scripts and tested dependencies; validate matching app/resource/NSIS version. Verify current stable manifest signature/sequence with the established trusted key, then increment sequence above that genuine value using existing release_tool.py and authorized external private key. Never guess sequence, create a replacement key or include private material. Verify signature/hashes/versions/installer byte identity. Stage separately from published stable. Test BOTH local-folder and URL check flows, then actual stable Settings → Software Updates → Check for Updates → Install → Restart with disposable realistic ledger/receipt/settings/backup fixture; compare all IDs, dates, V#, finances and original hashes. Only after regression, device gates and owner release approval publish exactly the customary EXE, complete Source ZIP and Signed Update Files ZIP. Never overwrite published stable early.

No Android APK, offline mobile sync, Tailscale or unrelated ERP. No extra preview/audit release artifacts.
