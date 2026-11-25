# Independent QP3 baseline verification — 2026-11-25

**Reviewer:** OpenCode, acting as independent engineering verifier.
**Branch:** `opencode/qp3-independent-verification-20261125`
**Baseline HEAD:** `5b98d79` (`Merge pull request #98 from Muhammadusamataj/claude/goal-status`)
**Claude worktree:** `J:\kb-windows-combined\qp3` — not modified.
**Live data, installed app, original receipts, signing keys, signing and publishing:** not touched.

## Verdict

- **Baseline engineering gates: PASS, with two evidence-granularity advisories.**
- **QP3 slice review: NO SLICE FOUND.** After fetching origin, `origin/main` was still the 2.7.13/1.0.11 baseline and no QP3 implementation commit or PR was present to review.
- **Any new incremental release: NO_GO.** No candidate exists, and owner, physical-device and accountant gates remain open. Nothing was signed, published, installed or promoted to `VERIFIED`.

## Isolation

All executed tests used disposable homes, downloads and temp folders under `J:\KharchaBook_Dev\tmp\opencode\qp3-verify`. No command used `I:/KharchaBook_Data`, the installed application, real receipts, production settings or signing material.

## Independently executed results

| Gate | Result | Evidence |
|---|---:|---|
| Runbook Python command (18 modules) | **156 tests OK, 4 skipped** | `evidence/python-full.log`, `evidence/python-full.exit` |
| All 32 non-`test_sync` test modules | **226 tests OK, 4 skipped** | `evidence/python-all.log`, `evidence/python-all.exit` |
| Runbook sync subset | **37 tests OK** | `evidence/sync-subset.log`, `evidence/sync-subset.exit` |
| Accounting audit scripts | **23 PASS / 0 FAIL**, follow-up PASS | `evidence/audit-full.log`, `evidence/audit-followup.log` |
| Edge e2e: core + QP3-specific | **9/9 PASS** | `evidence/e2e-*.log`, `evidence/e2e-*.exit` |
| Android host/sync suite, isolated | **ALL 26 PASSED** | `evidence/android-test-isolated.log`, `evidence/android-test-isolated.exit` |
| Android signed-update interop | **PASS** | `evidence/android-staged.log`, `evidence/android-staged.exit` |
| Public Windows feed verification | **PASS** | `evidence/verify-public-release.log`, `evidence/verify-public-release.exit` |
| Secret scan | **PASS** | `evidence/security-scan.txt` |
| Tracker structural validator | **PASS** | `evidence/tracker-validator.log`, `evidence/tracker-validator.exit` |
| Independent tracker/evidence reconciliation | **PASS** | `tracker-evidence-reconciliation.md`, `tracker-evidence-reconciliation.json` |

### Test-count reconciliation

The closeout’s `Python 201 OK` comes from a different candidate command set; `evidence/candidate-python-step2.log` shows `Ran 201 tests`, `OK (skipped=4)`. The runbook command used here produces 156 tests, and the complete non-sync module set produces 226 tests. All three selections pass; the counts are not contradictory.

### Edge e2e detail

The following passed on fresh disposable homes and loopback servers:

- `e2e_easyaccounting.cjs`
- `e2e_windows_daily_integration.cjs`
- `e2e_quiet_precision_remaining.cjs` (isolated rerun)
- `e2e_accounting.cjs`
- `e2e_quiet_precision.cjs`
- `e2e_quiet_precision_critical.cjs`
- `e2e_quiet_precision_critical_follow.cjs`
- `e2e_quiet_precision_project_tools.cjs`
- `e2e_quiet_precision_risk.cjs`

`e2e_quiet_precision_final_gates.cjs` was not independently rerun: the runbook identifies its Gate B as historical/pinned to an obsolete packaged build. The first concurrent run of `e2e_quiet_precision_remaining.cjs` timed out on initial page load under full-suite load; the isolated rerun passed. No product failure was recorded from the load-sensitive run.

### Android detail

`npm ci` passed. The declared `npm test` script fails immediately because `test/run.mjs` requires `<python.exe> <windows source folder>` arguments; this is a harness/script defect, not a product failure. Running the runner explicitly with those arguments passed all 26 tests in isolation. An earlier concurrent run failed at backup restore/resend; the isolated rerun passed the same case and the full suite. The staged signed-update check verified the published 1.0.11 manifest with the app’s built-in key, the APK hash, and rejection of a tampered list.

### Release verification detail

`verify_public_release.py --expect-version 2.7.13 --expect-sequence 40 --from-version 2.7.12 --from-schema 12` passed: signature valid, sequence 40, 2.7.12 is offered 2.7.13, installer SHA-256 is `1615eb6508d6a8091990c8c28cc91dd3434ad6ee302e44c4e4bd136b4a2f6f3a`, and Android files are present.

## Tracker reconciliation

- 448 rows: **414 VERIFIED**, **34 BLOCKED_OWNER**, **0 TODO**.
- All 414 `implementation_sha` values are well-formed 40-hex SHAs and exist in the repository.
- All 414 evidence URLs resolve to existing files/anchors at the referenced GitHub refs.
- No VERIFIED row lacked an ID or PASS/VERIFIED marker; no BLOCKED_OWNER row lacked a blocker or improperly carried a blob URL.
- The `docs/MASTER_GOAL.md` claim of 414/34/0 matches the CSV.
- 188 unique evidence files and 182 unique implementation SHAs were checked.

### Advisories

1. **Shared-anchor evidence granularity:** 234 VERIFIED rows point to 8 shared closeout sections (`#p02-m14` … `#p02-m18`, `#p03`, `#p04`, `#p05`) instead of per-nano evidence files. The anchors, task IDs and PASS/VERIFIED markers exist, so these rows are not untested, but the evidence is less granular than the tracker’s `evidence_target` field implies.
2. **`BLOCKED_ENV` terminology:** closeout prose mentions `BLOCKED_ENV`, but the formal tracker has only VERIFIED and BLOCKED_OWNER statuses. Environment/device limits are recorded inside evidence documents and as BLOCKED_OWNER rows; no row was silently promoted to VERIFIED for those limits.
3. **Candidate e2e logs:** `e2e-final` contains 5 first-run assertion/timeout failures; `e2e-final2` contains clean reruns for the affected cases. This was treated as flakiness with clean evidence, not as a product PASS on the failing run itself.
4. **Performance and Sandbox:** existing candidate evidence was inspected but not rerun by this reviewer. See `CANDIDATE_EVIDENCE_NOTES.md`.

## Blockers reported separately

Full IDs are in `BLOCKED_OWNER_CATEGORIES.md`. None were promoted.

### Physical-device-only (9)

Android system Back, gesture, hardware/camera, receipt-preview and in-place-update cases require the owner’s physical phone and `PHONE_CHECKLIST.txt`. Browser/emulator evidence is explicitly not accepted as device proof.

### Accountant-only (4)

`P05-M15-N01` … `P05-M15-N04` require a qualified accountant to review the real private books with `docs/ACCOUNTANT_HANDOVER_CHECKLIST.md`. No real books or accountant evidence were uploaded or claimed.

### Owner-only (21 tracker rows, plus administrative actions)

- 8 installation/in-app-update confirmation rows.
- 12 daily-use/feedback rows on the exact released builds.
- 1 real-user before/after timing session (`P04-M05-N04`).
- Administrative owner actions outside the tracker: close superseded PRs #2–#18, and fix GitHub billing/spending limits if Actions CI is wanted.

## Artifacts in this folder

- `BASELINE_REPORT.md` — this report.
- `reconcile_tracker_evidence.py` — read-only reconciliation script.
- `run-e2e.ps1` — disposable-home Edge runner used for the independent e2e checks.
- `tracker-evidence-reconciliation.json` / `.md` — generated reconciliation result.
- `BLOCKED_OWNER_CATEGORIES.md` — blocker split.
- `CANDIDATE_EVIDENCE_NOTES.md` — candidate Sandbox/performance/201-test notes.
- `evidence/` — captured logs and exit codes.

## Next verification action

When Claude publishes a QP3 slice, diff the exact candidate against this baseline, rerun every applicable gate on that candidate’s exact commit, and only then consider an incremental release. Until then, release status remains **NO_GO** for new work while the already-published 2.7.13/1.0.11 baseline is independently supported by the evidence above.
