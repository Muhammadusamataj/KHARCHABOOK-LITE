# Independent verification — Add to Shared Bill

**Date:** 2026-11-25  
**Reviewer:** OpenCode, independent verifier  
**Branch:** `opencode/shared-bill-add-existing-20261125`  
**Base candidate:** `origin/main` `15c906e` (Windows 2.7.14, QP3 slice 1)  
**Owner approval:** recorded in Issue #91 conversation (“approved”).  
**Live data / installed app / original receipts / signing / publishing:** untouched.
**Later same-branch work:** Android parity was added after desktop finish in commit `94a2516`; see `ANDROID_REPORT.md`.

## Verdict

**Desktop feature implementation: VERIFIED on the exact candidate.**  
**Release verdict: NO_GO until a release is explicitly requested and the separate owner/device/accountant gates are closed.**

This change is not itself a version bump, installer, signed update or public release.

**Base-candidate status:** `origin/main` has since advanced to `9a96bf7` (QP3 slice 2, Windows 2.7.15, sequence 42). That commit touches only `windows/static/app.js` and `windows/static/quiet_precision.css`, so there is no file overlap with this branch. All results below are for the **exact verified candidate `15c906e`**; if this branch is merged/rebased onto 2.7.15, the full gate table must be rerun on that new exact candidate before any release is accepted.

## Approved scope

The owner approved the flow: select the forgotten saved entry → **Add to Shared Bill** → choose the existing bill → see 4 items and the updated total → confirm. The original receipt must stay linked, existing entries/vouchers/amounts must be preserved, the register must not be double counted, and retries must not create duplicate links.

See `FEATURE_SPEC.md` in this folder for the exact implementation scope and hard invariants.

## Production change

| File | Change |
| --- | --- |
| `windows/purchase_groups.py` | metadata-only add/preview/list helpers; `summary()` gains read-only preview ids |
| `windows/app.py` | 3 small API routes |
| `windows/static/analysis.js` | one selection-bar button for a single ungrouped entry |
| `windows/static/attach.js` | bill picker, exact preview sheet, confirm handler, viewer refresh |

Diff: 4 files, 159 insertions, 4 deletions.  
`git diff --check` with `core.whitespace=cr-at-eol`: clean.  
`python -m py_compile` for both Python files: PASS.  
`node --check` for both changed JS files: PASS.  
No schema, version, packaging, Android, signing or release-feed file changed.

## P04 gates before code

| Gate | Evidence | Result |
| --- | --- | --- |
| N01 owner-approved presentation | `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M06/P04-M06-N01.md` | GATE_READY / owner approved |
| N02 voucher + attachment preservation | `.../P04-M06-N02.md` | GATE_READY |
| N03 amount/rate/paid-from unchanged | `.../P04-M06-N03.md` | GATE_READY |
| N04 payment + Shared Bill regressions | `.../P04-M06-N04.md` | GATE_PASS (67 Python OK, 7 Edge e2e OK) |

## Focused tests on the implemented feature

| Gate | Result | Durable evidence |
| --- | --- | --- |
| Focused Python (`test_shared_bill_add_existing` + shared-bill suites) | 17/17 PASS | `evidence/feature-python-focused-rerun.log`, `.exit` |
| New Edge e2e (`e2e_shared_bill_add_existing.cjs`) | PASS | `evidence/feature-e2e-add-existing-rerun.log`, `.exit` |

The e2e covers picker, exact 4-item preview, original receipt, own receipt on the new entry, 1280/480 light/dark, register total, reload persistence and API retry replay.

## Tracker

Structural validator: `PASS: 448 nano tasks; 112 micro milestones; 6 phases; mission 3454/3500 chars`.  
Independent reconciliation: `448` rows, `414 VERIFIED`, `34 BLOCKED_OWNER`, `0 TODO`, PASS.  
The tracker was not edited by this feature branch.

## Full exact-candidate gates

| Gate | Result | Durable evidence |
| --- | --- | --- |
| All Python modules except `test_sync` | **232 tests, OK (skipped=4), exit 0** | `evidence/candidate-python-all.log`, `.exit` |
| `test_sync` | **41 tests, OK, exit 0** | `evidence/candidate-python-sync.log`, `.exit` |
| Accounting audit (`audit_full.py`) | **23 pass / 0 fail, exit 0** | `evidence/candidate-audit-full.log`, `.exit` |
| Accounting follow-up (`audit_followup.py`) | **PASS, exit 0** | `evidence/candidate-audit-followup.log`, `.exit` |
| Tracker validator | **448 nano tasks, 112 milestones, exit 0** | `evidence/tracker-validator.log`, `.exit` |
| Tracker reconciliation | **448 rows / 414 VERIFIED / 34 BLOCKED_OWNER / 0 TODO, PASS** | `evidence/tracker-reconcile.log`, `.exit`, `tracker-evidence-reconciliation.json` |
| Generic Edge suites on disposable homes | **38 applicable suites PASS** | `candidate-e2e-generic.log`, `candidate-e2e-final-remaining.log`, `candidate-e2e-last3.log`, per-test logs in `evidence/` |
| Special Edge suites (dedicated harness) | **2/2 PASS**, guards PASS | `candidate-e2e-special.log`, `special-keys.log`, `special-saveandnew.log` |
| `e2e_project_dialog_scroll.cjs` cold-start | **8/8 cases PASS via temporary 30s-timeout copy; original test unchanged** | `project-dialog-coldstart-adapted.log`, `E2E_NOTES.md` |
| `e2e_trialbalance.cjs` 480px resize timing | **Isolated rerun PASS** | `trialbalance-isolated.log`, `.exit` |
| Historical `e2e_quiet_precision_final_gates.cjs` | **Excluded** — pinned to 2.6.7→2.6.8 signed feed, not applicable to 2.7.14; same exclusion as baseline | `E2E_NOTES.md` |

All runs used `J:\KharchaBook_Dev\tmp\opencode\sharedbill-add` for homes, downloads, temp and logs. No installed app, live `I:/KharchaBook_Data`, real receipt, signing key, signing or publishing was used. The first full-Python attempt hit a transient `ConnectionAbortedError` in `test_template_durability`; a clean rerun of the same exact candidate passed 232/232 with exit 0. Two Edge runs hit cold-start/resize timing assertions (`project_dialog_scroll` first `page.goto` at 5s and `trialbalance` 480px resize); both were resolved without weakening committed tests, and the details are in `E2E_NOTES.md`. No transient failure is counted as a product failure. See `E2E_NOTES.md` for the one historical suite exclusion and the dedicated-harness suite.

## Blocker separation

- **Owner-only:** physical install/use feedback, accountant review of real books, and administrative GitHub actions remain outside this feature’s scope.
- **Physical-device-only:** phone system Back/gesture/camera/receipt/in-place-update cases remain on `PHONE_CHECKLIST.txt`; this desktop UI change was not tested on a phone.
- **Accountant-only:** real private books were not touched or reviewed.

## Evidence location

Durable evidence in this folder: `FEATURE_SPEC.md`, `E2E_NOTES.md`, `run-e2e.ps1`, `run-special-e2e.ps1`, P04 gate documents and `evidence/` logs/reports.  
Disposable test homes/logs: `J:\KharchaBook_Dev\tmp\opencode\sharedbill-add`.

> **Raw evidence location (2026-11-25):** the raw logs, exit codes, screenshots and the two PowerShell runner scripts were moved out of the source repository to keep it clean. They are preserved unchanged on the owner's PC at `J:\KharchaBook_Dev\QA\SharedBill-AddExisting-2026-11-25-evidence`. Release-gate evidence for the shipped build is in `J:\KharchaBook_Dev\QA\Windows-2.7.16-Candidate`.
