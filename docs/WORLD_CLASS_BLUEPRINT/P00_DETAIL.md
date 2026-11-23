# P00 — Verified baseline, inventory, decisions and execution safety

**Goal:** Source-of-truth verify; safe reproducible initial state and autonomous resume.

**Entry:** Verify source before any code changes.

**Gate:** Each micro task's four nano actions need separate actual evidence. A blocked owner/device task stays blocked. Complete only authorized work; use safe independent work where a blocker permits.

## P00-M01 — Main/PR/release inventory
**Primary scope:** `GitHub main, PRs, signed updates`  
**Permission:** `SAFE`  
**Micro PASS condition:** Source snapshot with evidence  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M01-N01:** Fetch exact main HEAD and branch topology. Dependency: `none`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M01/P00-M01-N01.md`.
- [x] **P00-M01-N02:** Verify signed public Windows/Android tags and latest sequence. Dependency: `P00-M01-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M01/P00-M01-N02.md`.
- [x] **P00-M01-N03:** Compare installed-version evidence separately from source. Dependency: `P00-M01-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M01/P00-M01-N03.md`.
- [x] **P00-M01-N04:** Record immutable URLs, SHAs, dates and disagreements. Dependency: `P00-M01-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M01/P00-M01-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M02 — PR #74 approval reconciliation
**Primary scope:** `PR #74, TRACKER, latest owner decision`  
**Permission:** `SAFE`  
**Micro PASS condition:** No inferred permission  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M02-N01:** Inspect full dated approval/hold-lift timeline. Dependency: `P00-M01-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M02/P00-M02-N01.md`.
- [x] **P00-M02-N02:** Compare older HOLD and latest PR state. Dependency: `P00-M02-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M02/P00-M02-N02.md`.
- [x] **P00-M02-N03:** Separate merge/sign/publish/install authorities. Dependency: `P00-M02-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M02/P00-M02-N03.md`.
- [x] **P00-M02-N04:** Log explicit authorization or BLOCKED_OWNER. Dependency: `P00-M02-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M02/P00-M02-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M03 — Repository contracts and conflicts
**Primary scope:** `windows/AGENTS.md, android/AGENTS.md, MASTER_GOAL`  
**Permission:** `SAFE`  
**Micro PASS condition:** Authoritative contract documented  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M03-N01:** Read full current rules and master goal. Dependency: `P00-M02-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M03/P00-M03-N01.md`.
- [x] **P00-M03-N02:** Rank instructions by verified recency and explicitness. Dependency: `P00-M03-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M03/P00-M03-N02.md`.
- [x] **P00-M03-N03:** Log contradictions against historical docs. Dependency: `P00-M03-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M03/P00-M03-N03.md`.
- [x] **P00-M03-N04:** Publish no-regression/stop conditions. Dependency: `P00-M03-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M03/P00-M03-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M04 — Windows data flow inventory
**Primary scope:** `windows/app.py, store.py, accounting.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** All high-risk writes and reads mapped  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M04-N01:** Trace create/edit/correction/undo APIs. Dependency: `P00-M03-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M04/P00-M04-N01.md`.
- [x] **P00-M04-N02:** Trace journal, payables/receivables and account reports. Dependency: `P00-M04-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M04/P00-M04-N02.md`.
- [x] **P00-M04-N03:** Trace receipt and project attachment references. Dependency: `P00-M04-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M04/P00-M04-N03.md`.
- [x] **P00-M04-N04:** Map exact unit/end-to-end test ownership. Dependency: `P00-M04-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M04/P00-M04-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M05 — Android sync architecture inventory
**Primary scope:** `android/src/core, android/src/main.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** Source-accurate mobile architecture  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M05-N01:** Trace separate local/rows stores. Dependency: `P00-M04-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M05/P00-M05-N01.md`.
- [x] **P00-M05-N02:** Trace op IDs, sealed sync, voucher allocation, epoch. Dependency: `P00-M05-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M05/P00-M05-N02.md`.
- [x] **P00-M05-N03:** Map camera, file and signed updater adapters. Dependency: `P00-M05-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M05/P00-M05-N03.md`.
- [x] **P00-M05-N04:** Map four read-only insight routes and tests. Dependency: `P00-M05-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M05/P00-M05-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M06 — Current docs reconciliation
**Primary scope:** `TRACKER, PROGRESS, HANDOFF, GAP_LIST`  
**Permission:** `SAFE`  
**Micro PASS condition:** No stale live claims  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M06-N01:** Identify dated status lines stale versus latest releases. Dependency: `P00-M05-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M06/P00-M06-N01.md`.
- [x] **P00-M06-N02:** Record released/device/owner/accountant evidence separately. Dependency: `P00-M06-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M06/P00-M06-N02.md`.
- [x] **P00-M06-N03:** Prepare additive correction without deleting history. Dependency: `P00-M06-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M06/P00-M06-N03.md`.
- [x] **P00-M06-N04:** Link conflicts to decision register. Dependency: `P00-M06-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M06/P00-M06-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M07 — Safe path and privacy preflight
**Primary scope:** `live I: and junction, J: synthetic roots`  
**Permission:** `SAFE`  
**Micro PASS condition:** Zero live/test path overlap  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M07-N01:** Document exact excluded production paths and aliases. Dependency: `P00-M06-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M07/P00-M07-N01.md`.
- [x] **P00-M07-N02:** Create path-isolation guard for disposable tests. Dependency: `P00-M07-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M07/P00-M07-N02.md`.
- [x] **P00-M07-N03:** Inspect artifacts/screenshots/logs for sensitive facts. Dependency: `P00-M07-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M07/P00-M07-N03.md`.
- [x] **P00-M07-N04:** Document hard-stop if guard or sanitization fails. Dependency: `P00-M07-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M07/P00-M07-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M08 — Windows unit and sync baseline
**Primary scope:** `windows/tests, RELEASE_RUNBOOK`  
**Permission:** `SAFE`  
**Micro PASS condition:** Reproducible baseline log  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M08-N01:** Run full Python suites on disposable new database. Dependency: `P00-M07-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M08/P00-M08-N01.md`.
- [x] **P00-M08-N02:** Run no-Relay phone sync regression tests. Dependency: `P00-M08-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M08/P00-M08-N02.md`.
- [x] **P00-M08-N03:** Save commands/exits/counts and genuine V1 skip reasons. Dependency: `P00-M08-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M08/P00-M08-N03.md`.
- [x] **P00-M08-N04:** Log existing failures before making changes. Dependency: `P00-M08-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M08/P00-M08-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M09 — Windows UI baseline
**Primary scope:** `windows/tests/e2e_*.cjs, Edge`  
**Permission:** `SAFE`  
**Micro PASS condition:** Baseline browser evidence  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M09-N01:** Run key daily-entry/register/accounting browser flows. Dependency: `P00-M08-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M09/P00-M09-N01.md`.
- [x] **P00-M09-N02:** Capture synthetic before screenshots and viewport. Dependency: `P00-M09-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M09/P00-M09-N02.md`.
- [x] **P00-M09-N03:** Exercise keyboard and quick-save flows. Dependency: `P00-M09-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M09/P00-M09-N03.md`.
- [x] **P00-M09-N04:** Log errors, failures and timed task path. Dependency: `P00-M09-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M09/P00-M09-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M10 — Android baseline and build
**Primary scope:** `android/test/run.mjs, screens.mjs`  
**Permission:** `SAFE`  
**Micro PASS condition:** Truthful platform test matrix  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P00-M10-N01:** Check JDK/SDK/Node and existing tooling. Dependency: `P00-M09-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M10/P00-M10-N01.md`.
- [x] **P00-M10-N02:** Run integration/update tests against correct Windows fixture. Dependency: `P00-M10-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M10/P00-M10-N02.md`.
- [x] **P00-M10-N03:** Run browser UI and 4 insights tests. Dependency: `P00-M10-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M10/P00-M10-N03.md`.
- [x] **P00-M10-N04:** Separate compile/simulator from authorized physical device proof. Dependency: `P00-M10-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M10/P00-M10-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M11 — Backup and recovery baseline
**Primary scope:** `backup.py, attachments.py, store.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** Restored fixture exact  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P00-M11-N01:** Create seeded synthetic DB with stable original IDs. Dependency: `P00-M10-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M11/P00-M11-N01.md`.
- [ ] **P00-M11-N02:** Create backup and independently verify integrity. Dependency: `P00-M11-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M11/P00-M11-N02.md`.
- [ ] **P00-M11-N03:** Restore/merge, compare records and SHA-256 values. Dependency: `P00-M11-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M11/P00-M11-N03.md`.
- [ ] **P00-M11-N04:** Document safe rollback procedure and expected outcomes. Dependency: `P00-M11-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M11/P00-M11-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M12 — Storage/toolchain capacity
**Primary scope:** `C: free space, J: temp, Sandbox, NSIS`  
**Permission:** `SAFE`  
**Micro PASS condition:** No disk exhaustion or uncontrolled cleanup  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P00-M12-N01:** Check C: free space >=3 GB before build. Dependency: `P00-M11-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M12/P00-M12-N01.md`.
- [ ] **P00-M12-N02:** Put TEMP/TMP/disposable homes/build output on J:. Dependency: `P00-M12-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M12/P00-M12-N02.md`.
- [ ] **P00-M12-N03:** Record actual tool versions and test ports. Dependency: `P00-M12-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M12/P00-M12-N03.md`.
- [ ] **P00-M12-N04:** Clean only owned disposable artifacts. Dependency: `P00-M12-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M12/P00-M12-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M13 — Feature-state inventory
**Primary scope:** `MASTER_GOAL, QUICKBOOKS_GAP_LIST`  
**Permission:** `SAFE`  
**Micro PASS condition:** No redundant development  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P00-M13-N01:** List implemented and released functionality. Dependency: `P00-M12-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M13/P00-M13-N01.md`.
- [ ] **P00-M13-N02:** List partially done and pending external acceptance. Dependency: `P00-M13-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M13/P00-M13-N02.md`.
- [ ] **P00-M13-N03:** Separate optional PO/valuation/roles from core. Dependency: `P00-M13-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M13/P00-M13-N03.md`.
- [ ] **P00-M13-N04:** Preserve tax/multi-currency owner deferrals. Dependency: `P00-M13-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M13/P00-M13-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00-M14 — Task ledger operational readiness
**Primary scope:** `CSV, JSON, progress, GitHub`  
**Permission:** `SAFE`  
**Micro PASS condition:** Start/resume independently reproducible  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P00-M14-N01:** Validate nano IDs and dependency graph. Dependency: `P00-M13-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M14/P00-M14-N01.md`.
- [ ] **P00-M14-N02:** Select next unblocked task and ownership. Dependency: `P00-M14-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M14/P00-M14-N02.md`.
- [ ] **P00-M14-N03:** Document evidence folder naming and PR format. Dependency: `P00-M14-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M14/P00-M14-N03.md`.
- [ ] **P00-M14-N04:** Publish initial Roman Urdu checkpoint. Dependency: `P00-M14-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P00-M14/P00-M14-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P00 phase exit checklist
- [ ] Every mandatory requirement traced to a nano task and evidence file.
- [ ] Existing important code paths and financial/sync invariants pass current tests.
- [ ] Native/owner/accountant dependencies explicitly recorded and never self-approved.
- [ ] Incremental release gate (if candidate) followed, user install confirmation distinct from publishing.
- [ ] GitHub CSV + JSON + PROGRESS updated with actual SHAs and GO/NO-GO.
