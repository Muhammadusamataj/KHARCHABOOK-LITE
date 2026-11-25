# P05 — Independent QA, repeated signed releases, owner and accountant signoff

**Goal:** Repeat full QA for every increment; track real deployments, unknowns, external approvals and honest goal completion.

**Entry:** Previous phase's verified hard gates; blocked external owner work does not become PASS.

**Gate:** Each micro task's four nano actions need separate actual evidence. A blocked owner/device task stays blocked. Complete only authorized work; use safe independent work where a blocker permits.

## P05-M01 — Requirement-to-test traceability
**Primary scope:** `ledger, tests, specs`  
**Permission:** `SAFE`  
**Micro PASS condition:** No untested critical requirement  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M01-N01:** Trace each requirement to unique nano IDs. Dependency: `P04-M25-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M01/P05-M01-N01.md`.
- [ ] **P05-M01-N02:** Link exact executable tests and code modules. Dependency: `P05-M01-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M01/P05-M01-N02.md`.
- [ ] **P05-M01-N03:** Find orphan requirements and failed critical cases. Dependency: `P05-M01-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M01/P05-M01-N03.md`.
- [ ] **P05-M01-N04:** Block release until essential acceptance covered. Dependency: `P05-M01-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M01/P05-M01-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M02 — Independent finance arithmetic
**Primary scope:** `accounting, reports, synthetic DB`  
**Permission:** `SAFE`  
**Micro PASS condition:** No unexplained difference  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M02-N01:** Construct reproducible multi-register financial fixture. Dependency: `P05-M01-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M02/P05-M02-N01.md`.
- [ ] **P05-M02-N02:** Calculate balances and journals independently. Dependency: `P05-M02-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M02/P05-M02-N02.md`.
- [ ] **P05-M02-N03:** Compare TB/P&L/BS/project/aging and period carry. Dependency: `P05-M02-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M02/P05-M02-N03.md`.
- [ ] **P05-M02-N04:** Check unknown paid-from/opening remain unresolved. Dependency: `P05-M02-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M02/P05-M02-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M03 — Sync replay and interrupted network
**Primary scope:** `Windows/Android sync`  
**Permission:** `SAFE`  
**Micro PASS condition:** Exactly-once sync behavior  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M03-N01:** Simulate duplicate replay and lost response. Dependency: `P05-M02-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M03/P05-M03-N01.md`.
- [ ] **P05-M03-N02:** Test offline→online recovery and stale epoch. Dependency: `P05-M03-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M03/P05-M03-N02.md`.
- [ ] **P05-M03-N03:** Verify original IDs/amounts/vouchers/receipt hashes. Dependency: `P05-M03-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M03/P05-M03-N03.md`.
- [ ] **P05-M03-N04:** Check pending/failed/conflict states accurately. Dependency: `P05-M03-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M03/P05-M03-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M04 — File corruption/restore resilience
**Primary scope:** `attachments.py, backup.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** Original evidence protected  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M04-N01:** Test wrong hash, missing file and permitted size. Dependency: `P05-M03-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M04/P05-M04-N01.md`.
- [ ] **P05-M04-N02:** Verify restore and merge retain byte identity. Dependency: `P05-M04-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M04/P05-M04-N02.md`.
- [ ] **P05-M04-N03:** Test duplicate receipt upload and cancel. Dependency: `P05-M04-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M04/P05-M04-N03.md`.
- [ ] **P05-M04-N04:** Log warnings without private content. Dependency: `P05-M04-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M04/P05-M04-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M05 — Authentication and signing review
**Primary scope:** `LAN, sealed snapshots, updater`  
**Permission:** `SAFE`  
**Micro PASS condition:** No unauthorized sensitive access  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M05-N01:** Verify unpaired/unauthorized requests denied. Dependency: `P05-M04-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M05/P05-M05-N01.md`.
- [ ] **P05-M05-N02:** Check nonce/replay and signed update certificate. Dependency: `P05-M05-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M05/P05-M05-N02.md`.
- [ ] **P05-M05-N03:** Scan GitHub/logs for secret material. Dependency: `P05-M05-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M05/P05-M05-N03.md`.
- [ ] **P05-M05-N04:** Verify no new exposed public endpoint. Dependency: `P05-M05-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M05/P05-M05-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M06 — Accessibility and assistive UX
**Primary scope:** `both platform visual components`  
**Permission:** `SAFE`  
**Micro PASS condition:** Critical workflows accessible  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M06-N01:** Run automated semantics/contrast checks. Dependency: `P05-M05-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M06/P05-M06-N01.md`.
- [ ] **P05-M06-N02:** Run keyboard and focus manual tests. Dependency: `P05-M06-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M06/P05-M06-N02.md`.
- [ ] **P05-M06-N03:** Check text zoom and reduced motion. Dependency: `P05-M06-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M06/P05-M06-N03.md`.
- [ ] **P05-M06-N04:** Record unavailable real assistive device as PENDING. Dependency: `P05-M06-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M06/P05-M06-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M07 — Theme and viewport matrix
**Primary scope:** `screen inventory`  
**Permission:** `SAFE`  
**Micro PASS condition:** No unusable layout  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M07-N01:** Test every primary screen in both themes. Dependency: `P05-M06-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M07/P05-M07-N01.md`.
- [ ] **P05-M07-N02:** Test all approved widths, long labels, error/empty/loading. Dependency: `P05-M07-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M07/P05-M07-N02.md`.
- [ ] **P05-M07-N03:** Verify buttons/amounts not clipped. Dependency: `P05-M07-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M07/P05-M07-N03.md`.
- [ ] **P05-M07-N04:** Capture source-tagged sanitized evidence. Dependency: `P05-M07-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M07/P05-M07-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M08 — Performance benchmark repeat
**Primary scope:** `5k/10k synthetic entries`  
**Permission:** `SAFE`  
**Micro PASS condition:** No unapproved slowdown  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M08-N01:** Measure startup, save, search, reports and sync stages. Dependency: `P05-M07-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M08/P05-M08-N01.md`.
- [ ] **P05-M08-N02:** Record fixture/CPU/memory/environment. Dependency: `P05-M08-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M08/P05-M08-N02.md`.
- [ ] **P05-M08-N03:** Compute p50/p95 from repeated trials. Dependency: `P05-M08-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M08/P05-M08-N03.md`.
- [ ] **P05-M08-N04:** Investigate material regression relative to P02. Dependency: `P05-M08-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M08/P05-M08-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M09 — Stress and property-based cases
**Primary scope:** `synthetic large ledgers`  
**Permission:** `SAFE`  
**Micro PASS condition:** No corruption or memory exhaustion  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M09-N01:** Repeat save/search/import/export loops. Dependency: `P05-M08-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M09/P05-M09-N01.md`.
- [ ] **P05-M09-N02:** Stress report/render and receipt lists. Dependency: `P05-M09-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M09/P05-M09-N02.md`.
- [ ] **P05-M09-N03:** Repeat backup/restore and interrupted sync loops. Dependency: `P05-M09-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M09/P05-M09-N03.md`.
- [ ] **P05-M09-N04:** Save fixed seeds and reproducible failures. Dependency: `P05-M09-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M09/P05-M09-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M10 — Windows incremental release gate
**Primary scope:** `RELEASE_RUNBOOK; previous published installer`  
**Permission:** `RELEASE_GATE`  
**Micro PASS condition:** New signed Windows patch or NO-GO  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M10-N01:** Check exact version and public sequence before bump. Dependency: `P05-M09-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M10/P05-M10-N01.md`.
- [ ] **P05-M10-N02:** Run complete unit, sync, Edge, Sandbox, backup/rollback. Dependency: `P05-M10-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M10/P05-M10-N02.md`.
- [ ] **P05-M10-N03:** Sign/publish only with valid standing permission. Dependency: `P05-M10-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M10/P05-M10-N03.md`.
- [ ] **P05-M10-N04:** Run verify_public_release and log SHA. Dependency: `P05-M10-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M10/P05-M10-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M11 — Android incremental release gate
**Primary scope:** `Android release guide and app updater`  
**Permission:** `RELEASE_GATE`  
**Micro PASS condition:** New signed Android patch or NO-GO  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M11-N01:** Verify versionCode/sequence and original keystore identity. Dependency: `P05-M10-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M11/P05-M11-N01.md`.
- [ ] **P05-M11-N02:** Run Android integration/update/UI and signed ZIP checks. Dependency: `P05-M11-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M11/P05-M11-N02.md`.
- [ ] **P05-M11-N03:** Test approved in-place update retaining app data. Dependency: `P05-M11-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M11/P05-M11-N03.md`.
- [ ] **P05-M11-N04:** Publish only after signed manifest/asset verification. Dependency: `P05-M11-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M11/P05-M11-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M12 — Shared latest feed verification
**Primary scope:** `KHARCHABOOK-LITE-UPDATES`  
**Permission:** `SAFE`  
**Micro PASS condition:** No broken cross-platform latest  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M12-N01:** Check correct Windows and Android manifests in latest. Dependency: `P05-M11-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M12/P05-M12-N01.md`.
- [ ] **P05-M12-N02:** Verify both signed files, hashes and version selection. Dependency: `P05-M12-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M12/P05-M12-N02.md`.
- [ ] **P05-M12-N03:** Preserve unchanged platform assets byte-identical. Dependency: `P05-M12-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M12/P05-M12-N03.md`.
- [ ] **P05-M12-N04:** Test old/current updater's offers and up-to-date state. Dependency: `P05-M12-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M12/P05-M12-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M13 — In-app update and user testing
**Primary scope:** `Windows app updates; Android Check GitHub/Choose file`  
**Permission:** `OWNER_PRODUCTION`  
**Micro PASS condition:** Actual owner observation recorded  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M13-N01:** Provide exact release notes and official tag. Dependency: `P05-M12-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M13/P05-M13-N01.md`.
- [ ] **P05-M13-N02:** User checks app updater/chooses official signed update. Dependency: `P05-M13-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M13/P05-M13-N02.md`.
- [ ] **P05-M13-N03:** User confirms OS installer and tests normal daily workflow. Dependency: `P05-M13-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M13/P05-M13-N03.md`.
- [ ] **P05-M13-N04:** Collect feedback without unattended production mutation. Dependency: `P05-M13-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M13/P05-M13-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M14 — Live backup and safe rollback
**Primary scope:** `owner-approved installed app`  
**Permission:** `OWNER_PRODUCTION`  
**Micro PASS condition:** Safe user install  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M14-N01:** Check install permission and preupgrade backup integrity. Dependency: `P05-M13-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M14/P05-M14-N01.md`.
- [ ] **P05-M14-N02:** Record before/after metadata on approved upgrade. Dependency: `P05-M14-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M14/P05-M14-N02.md`.
- [ ] **P05-M14-N03:** Retain known-good installer and documented rollback. Dependency: `P05-M14-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M14/P05-M14-N03.md`.
- [ ] **P05-M14-N04:** Stop if mismatch, never silently repair financial data. Dependency: `P05-M14-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M14/P05-M14-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M15 — Independent accountant review
**Primary scope:** `ACCOUNTANT_HANDOVER_CHECKLIST`  
**Permission:** `EXTERNAL`  
**Micro PASS condition:** Real independent signoff  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M15-N01:** Prepare authorized private books review, not GitHub upload. Dependency: `P05-M14-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M15/P05-M15-N01.md`.
- [ ] **P05-M15-N02:** Have qualified accountant check opening/party/journal/reports. Dependency: `P05-M15-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M15/P05-M15-N02.md`.
- [ ] **P05-M15-N03:** Record actual discrepancies and decisions. Dependency: `P05-M15-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M15/P05-M15-N03.md`.
- [ ] **P05-M15-N04:** Mark ACCOUNTANT_SIGNED only with professional evidence. Dependency: `P05-M15-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M15/P05-M15-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M16 — Owner usability acceptance
**Primary scope:** `simple entry, voucher find, receipts, reports`  
**Permission:** `OWNER_FEEDBACK`  
**Micro PASS condition:** User-tested release  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M16-N01:** Ask owner to complete normal task on updated build. Dependency: `P05-M15-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M16/P05-M16-N01.md`.
- [ ] **P05-M16-N02:** Record success, errors and usability feedback. Dependency: `P05-M16-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M16/P05-M16-N02.md`.
- [ ] **P05-M16-N03:** Verify old shortcuts/flows not lost. Dependency: `P05-M16-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M16/P05-M16-N03.md`.
- [ ] **P05-M16-N04:** Mark OWNER_CONFIRMED only for exact tested scope. Dependency: `P05-M16-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M16/P05-M16-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M17 — Patch failure and revert procedure
**Primary scope:** `backup archive, signed update channel`  
**Permission:** `SAFE`  
**Micro PASS condition:** Safe rollback ready  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M17-N01:** Define stop conditions for money, privacy and corruption. Dependency: `P05-M16-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M17/P05-M17-N01.md`.
- [ ] **P05-M17-N02:** Reproduce rollback on disposable previous installer. Dependency: `P05-M17-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M17/P05-M17-N02.md`.
- [ ] **P05-M17-N03:** Contain release/regression with exact logs and hashes. Dependency: `P05-M17-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M17/P05-M17-N03.md`.
- [ ] **P05-M17-N04:** Do not fix-forward financial source silently. Dependency: `P05-M17-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M17/P05-M17-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M18 — Continuous GitHub evidence and resume
**Primary scope:** `CSV, JSON, PROGRESS, PR comments`  
**Permission:** `SAFE`  
**Micro PASS condition:** No loss of context  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M18-N01:** Choose next unblocked nano at agent start. Dependency: `P05-M17-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M18/P05-M18-N01.md`.
- [ ] **P05-M18-N02:** Commit and push real outcome after each nano. Dependency: `P05-M18-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M18/P05-M18-N02.md`.
- [ ] **P05-M18-N03:** Publish Roman Urdu micro summary with SHA/tests. Dependency: `P05-M18-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M18/P05-M18-N03.md`.
- [ ] **P05-M18-N04:** Use proper active runner; do not claim 24h execution from goal file. Dependency: `P05-M18-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M18/P05-M18-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05-M19 — Phase/goal completion audit
**Primary scope:** `MASTER_GOAL and gap list`  
**Permission:** `SAFE`  
**Micro PASS condition:** Honest progress and signoff  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P05-M19-N01:** Separate current scope from deferred tax/currency/PO/roles. Dependency: `P05-M18-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M19/P05-M19-N01.md`.
- [ ] **P05-M19-N02:** Count truly verified vs blocked tasks by ID. Dependency: `P05-M19-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M19/P05-M19-N02.md`.
- [ ] **P05-M19-N03:** Record device, owner, accountant status distinctly. Dependency: `P05-M19-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M19/P05-M19-N03.md`.
- [ ] **P05-M19-N04:** Publish next prioritized goal and no fake No.1 claim. Dependency: `P05-M19-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P05-M19/P05-M19-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P05 phase exit checklist
- [ ] Every mandatory requirement traced to a nano task and evidence file.
- [ ] Existing important code paths and financial/sync invariants pass current tests.
- [ ] Native/owner/accountant dependencies explicitly recorded and never self-approved.
- [ ] Incremental release gate (if candidate) followed, user install confirmation distinct from publishing.
- [ ] GitHub CSV + JSON + PROGRESS updated with actual SHAs and GO/NO-GO.
