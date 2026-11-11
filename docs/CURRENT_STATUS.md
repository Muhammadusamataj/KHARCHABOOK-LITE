# Current project status — 2026-11-11

**Candidate source:** 2.5.0, branch `quality/master`, SQLite schema 5, backup format 2. **Not release-approved, installed, signed or published.** Stable remains 2.4.0. The consolidated owner instruction authorizes the six-phase cycle; historical scope freezes apply to `feature/print-bills`, which remains unchanged at `81378a3`.

Phases 1–5 implemented and tested: conservative count-aware Excel matching and atomic replay-safe import; explicit date interpretation and suspicious-row review; LAN authentication tested through the actual listener; scoped confirmed Bulk Delete with whole-operation History Undo; preserved Print Bills integration; Project File supporting documents and composed final project handover. See the single active [quality tracker](QUALITY_TRACKER.md) and [integration handoff](MASTER_QUALITY_HANDOFF.md) for exact evidence and remaining gates.

Financial follow-up preserves decimal unit rates and rejects invalid quantities across entry forms. General-register nonzero opening balances now survive full/to-date Excel round trips via an explicit balance-only context row; original four columns and protected `sheet_bytes` generator remain unchanged. No live financial database or historical dates were corrected.

Schema 4→5 is additive supporting-document metadata, with the existing pre-migration safety snapshot. Financial rows, voucher identities and original files are preserved. Supporting-document removal retains bytes/history/backups; no automatic purge. Existing ZIP receipts, Undo Import and signed updater are retained.

Release blockers: five original-version fixture tests remain unverified; upstream Git history/newer approved parallel source is unavailable (supplied archive content reconciled); real Windows installation, physical phone/printer and actual stable→candidate Settings signed update/restart have not run. Authorized signing environment/key and genuine current stable installer/signed manifest are unavailable. No EXE or signed update is claimed. Exactly the customary three artifacts are required only after these gates pass and release approval.

Android APK, offline mobile sync, Tailscale and unrelated ERP remain deferred.
