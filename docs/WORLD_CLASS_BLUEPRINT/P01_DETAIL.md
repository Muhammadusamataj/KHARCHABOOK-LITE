# P01 — Financial safety, PR #74, Android sync and accountant readiness

**Goal:** Resolve finance integrity work and readiness while keeping owner/accountant external actions distinct.

**Entry:** Previous phase's verified hard gates; blocked external owner work does not become PASS.

**Gate:** Each micro task's four nano actions need separate actual evidence. A blocked owner/device task stays blocked. Complete only authorized work; use safe independent work where a blocker permits.

## P01-M01 — PR #74 isolated integration
**Primary scope:** `PR #74, feature/unpaid-bill-receipt`  
**Permission:** `OWNER_IF_AMBIGUOUS`  
**Micro PASS condition:** Only scoped reviewed changes  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M01-N01:** Refresh actual main+PR code and mergeability. Dependency: `P00-M14-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M01/P01-M01-N01.md`.
- [x] **P01-M01-N02:** Reconcile authorized scope and create isolated worktree. Dependency: `P01-M01-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M01/P01-M01-N02.md`.
- [x] **P01-M01-N03:** Fix conflicts without unrelated rewrite. Dependency: `P01-M01-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M01/P01-M01-N03.md`.
- [x] **P01-M01-N04:** Run git diff --check and focused smoke tests. Dependency: `P01-M01-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M01/P01-M01-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M02 — Fully unpaid bill receipt
**Primary scope:** `payables.py, attachments.py, static/attach.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** Correct owner and zero ghost money  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M02-N01:** Create unpaid synthetic supplier bill. Dependency: `P01-M01-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M02/P01-M02-N01.md`.
- [x] **P01-M02-N02:** Store JPG/PDF with bill-owned immutable bytes. Dependency: `P01-M02-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M02/P01-M02-N02.md`.
- [x] **P01-M02-N03:** Restart and open original receipt in viewer. Dependency: `P01-M02-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M02/P01-M02-N03.md`.
- [x] **P01-M02-N04:** Assert no fake expense/payment/journal. Dependency: `P01-M02-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M02/P01-M02-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M03 — First actual payment attachment
**Primary scope:** `payables.py, test_unpaid_bill_receipt.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** Exactly once receipt and settlement  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M03-N01:** Settle first real part-payment in synthetic book. Dependency: `P01-M02-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M03/P01-M03-N01.md`.
- [x] **P01-M03-N02:** Check original receipt transfers to right settlement. Dependency: `P01-M03-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M03/P01-M03-N02.md`.
- [x] **P01-M03-N03:** Replay same op ID without duplicates. Dependency: `P01-M03-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M03/P01-M03-N03.md`.
- [x] **P01-M03-N04:** Verify SHA and full audit trail. Dependency: `P01-M03-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M03/P01-M03-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M04 — Settlement boundary and accounting
**Primary scope:** `payables.py, accounting.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** All balances correct  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M04-N01:** Exercise zero/partial/full/overpayment cases. Dependency: `P01-M03-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M04/P01-M04-N01.md`.
- [x] **P01-M04-N02:** Independently recompute paid/remaining. Dependency: `P01-M04-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M04/P01-M04-N02.md`.
- [x] **P01-M04-N03:** Check debit and credit postings balance. Dependency: `P01-M04-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M04/P01-M04-N03.md`.
- [x] **P01-M04-N04:** Ensure invalid inputs cause zero changes. Dependency: `P01-M04-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M04/P01-M04-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M05 — Reversal, unlink, archived cases
**Primary scope:** `store.py, payables.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** No evidence lost  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M05-N01:** Reverse linked payment with receipt. Dependency: `P01-M04-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M05/P01-M05-N01.md`.
- [x] **P01-M05-N02:** Unlink/relink through authorized correction. Dependency: `P01-M05-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M05/P01-M05-N02.md`.
- [x] **P01-M05-N03:** Archive/unarchive unpaid and paid bills. Dependency: `P01-M05-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M05/P01-M05-N03.md`.
- [x] **P01-M05-N04:** Compare original IDs/dates/hashes/history. Dependency: `P01-M05-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M05/P01-M05-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M06 — Receipts ZIP and date ranges
**Primary scope:** `report exports, accountant ZIP`  
**Permission:** `SAFE`  
**Micro PASS condition:** Complete truthful handover exports  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M06-N01:** Export unpaid/partial/archived synthetic bills. Dependency: `P01-M05-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M06/P01-M06-N01.md`.
- [x] **P01-M06-N02:** Check invoice-date range boundaries. Dependency: `P01-M06-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M06/P01-M06-N02.md`.
- [x] **P01-M06-N03:** Check immutable SHA dedup and missing notices. Dependency: `P01-M06-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M06/P01-M06-N03.md`.
- [x] **P01-M06-N04:** Verify exported files equal stored bytes. Dependency: `P01-M06-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M06/P01-M06-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M07 — PDF/Excel output regression
**Primary scope:** `report_pdf.py, ledger_excel.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** Accurate nonmutating reports  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M07-N01:** Generate statements before and after receipt change. Dependency: `P01-M06-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M07/P01-M07-N01.md`.
- [x] **P01-M07-N02:** Compare amounts/attachment counts and carry forward. Dependency: `P01-M07-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M07/P01-M07-N02.md`.
- [x] **P01-M07-N03:** Check original register Excel column layout byte/structural parity. Dependency: `P01-M07-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M07/P01-M07-N03.md`.
- [x] **P01-M07-N04:** Ensure export does not mutate database. Dependency: `P01-M07-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M07/P01-M07-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M08 — Backup/restore/merge all receipt owners
**Primary scope:** `backup.py, attachments.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** No lost/duplicate receipt  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M08-N01:** Create divergent synthetic bills and receipts. Dependency: `P01-M07-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M08/P01-M08-N01.md`.
- [x] **P01-M08-N02:** Backup/verify/restore and compare owner links. Dependency: `P01-M08-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M08/P01-M08-N02.md`.
- [x] **P01-M08-N03:** Merge twice with exact idempotency. Dependency: `P01-M08-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M08/P01-M08-N03.md`.
- [x] **P01-M08-N04:** Undo and verify hash plus bill/payment history. Dependency: `P01-M08-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M08/P01-M08-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M09 — Accounting cross-report reconciliation
**Primary scope:** `accounting.py, ledger, TB/P&L/BS`  
**Permission:** `SAFE`  
**Micro PASS condition:** Zero invented financial facts  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M09-N01:** Seed deterministic payable/receivable/advance examples. Dependency: `P01-M08-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M09/P01-M09-N01.md`.
- [x] **P01-M09-N02:** Compute expected account balances independently. Dependency: `P01-M09-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M09/P01-M09-N02.md`.
- [x] **P01-M09-N03:** Compare ledger/journal/report period totals. Dependency: `P01-M09-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M09/P01-M09-N03.md`.
- [x] **P01-M09-N04:** Preserve unknown opening/source/classification review flags. Dependency: `P01-M09-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M09/P01-M09-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M10 — PR74 regression gates
**Primary scope:** `windows/tests; Edge E2E`  
**Permission:** `SAFE`  
**Micro PASS condition:** Mandatory gates PASS before merge/release  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M10-N01:** Run focused unpaid-bill and accountant-handover suites. Dependency: `P01-M09-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M10/P01-M10-N01.md`.
- [x] **P01-M10-N02:** Run full Windows unit + no-Relay sync suites. Dependency: `P01-M10-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M10/P01-M10-N02.md`.
- [x] **P01-M10-N03:** Run browser register, payables, backup and export tests. Dependency: `P01-M10-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M10/P01-M10-N03.md`.
- [x] **P01-M10-N04:** Capture counts, logs, skips, failing reproduction. Dependency: `P01-M10-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M10/P01-M10-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M11 — Encrypted sync security and replay
**Primary scope:** `windows/sync.py; android/core/sync.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** No unauthorized or duplicate transactions  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M11-N01:** Test unauthenticated and unpaired rejection. Dependency: `P01-M10-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M11/P01-M11-N01.md`.
- [x] **P01-M11-N02:** Check nonce/counter and sealed route compatibility. Dependency: `P01-M11-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M11/P01-M11-N02.md`.
- [x] **P01-M11-N03:** Replay lost-reply and 200+ batch cases. Dependency: `P01-M11-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M11/P01-M11-N03.md`.
- [x] **P01-M11-N04:** Prove Windows journals do not double-post. Dependency: `P01-M11-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M11/P01-M11-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M12 — Android owner-run phone→PC acceptance
**Primary scope:** `ANDROID_SYNC_ACCEPTANCE.md`  
**Permission:** `OWNER_DEVICE`  
**Micro PASS condition:** Owner-run real-device evidence only  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M12-N01:** Prepare exact test and expected unchanged backup. Dependency: `P01-M11-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M12/P01-M12-N01.md`.
- [x] **P01-M12-N02:** Request owner permission before production-phone entry. Dependency: `P01-M12-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M12/P01-M12-N02.md`.
- [x] **P01-M12-N03:** If approved verify one Windows source row and voucher. Dependency: `P01-M12-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M12/P01-M12-N03.md`.
- [x] **P01-M12-N04:** Record phone/Windows proof or BLOCKED_OWNER. Dependency: `P01-M12-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M12/P01-M12-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M13 — Repeat sync/offline retry
**Primary scope:** `Android sync, Windows test_sync`  
**Permission:** `SAFE`  
**Micro PASS condition:** No duplicate or lost row  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M13-N01:** Repeat same synthetic sync and compare row count. Dependency: `P01-M12-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M13/P01-M13-N01.md`.
- [x] **P01-M13-N02:** Disconnect and retry without new op IDs. Dependency: `P01-M13-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M13/P01-M13-N02.md`.
- [x] **P01-M13-N03:** Verify receipts and voucher SHA/identity. Dependency: `P01-M13-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M13/P01-M13-N03.md`.
- [x] **P01-M13-N04:** Record pending/failed/needs-review accurately. Dependency: `P01-M13-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M13/P01-M13-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M14 — Four read-only financial views parity
**Primary scope:** `insights_snapshot.py, core/insights.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** Exact Windows-derived figures  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M14-N01:** Compare identical date/project snapshot on Windows and phone fixture. Dependency: `P01-M13-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M14/P01-M14-N01.md`.
- [x] **P01-M14-N02:** Verify Hisab/Udhaar/Party/Project figures. Dependency: `P01-M14-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M14/P01-M14-N02.md`.
- [x] **P01-M14-N03:** Check unknown/archived and stale/old-PC cases. Dependency: `P01-M14-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M14/P01-M14-N03.md`.
- [x] **P01-M14-N04:** Assert read-only UI never posts/settles. Dependency: `P01-M14-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M14/P01-M14-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M15 — Legacy migration source authenticity
**Primary scope:** `KB_V1_APP; legacy V1 tests`  
**Permission:** `OWNER_FIXTURE`  
**Micro PASS condition:** Skip count truthful  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M15-N01:** Enumerate four authentic V1-dependent tests. Dependency: `P01-M14-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M15/P01-M15-N01.md`.
- [x] **P01-M15-N02:** Search authorized genuine V1 source and verify identity. Dependency: `P01-M15-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M15/P01-M15-N02.md`.
- [x] **P01-M15-N03:** Leave SKIPPED rather than fabricating with later version. Dependency: `P01-M15-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M15/P01-M15-N03.md`.
- [x] **P01-M15-N04:** If source supplied run isolated migration and hash checks. Dependency: `P01-M15-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M15/P01-M15-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M16 — Accountant independent review pack
**Primary scope:** `ACCOUNTANT_HANDOVER_CHECKLIST.md`  
**Permission:** `EXTERNAL`  
**Micro PASS condition:** Professional review not self-certified  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M16-N01:** Create financial traceability checklist on synthetic books. Dependency: `P01-M15-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M16/P01-M16-N01.md`.
- [x] **P01-M16-N02:** List real-book source/paid-from/opening balances for review. Dependency: `P01-M16-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M16/P01-M16-N02.md`.
- [x] **P01-M16-N03:** Prepare export evidence without committing private data. Dependency: `P01-M16-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M16/P01-M16-N03.md`.
- [x] **P01-M16-N04:** Leave final sign-off to qualified accountant. Dependency: `P01-M16-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M16/P01-M16-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M17 — Release first financial fix increment
**Primary scope:** `RELEASE_RUNBOOK, public updates`  
**Permission:** `RELEASE_GATE`  
**Micro PASS condition:** Actual verified release or NO-GO  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P01-M17-N01:** Verify full PASS and current signed-feed live+1. Dependency: `P01-M16-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M17/P01-M17-N01.md`.
- [x] **P01-M17-N02:** Create required fresh Windows Sandbox upgrade and rollback. Dependency: `P01-M17-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M17/P01-M17-N02.md`.
- [x] **P01-M17-N03:** Check exact applicable publish approval, sign and verify public assets. Dependency: `P01-M17-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M17/P01-M17-N03.md`.
- [x] **P01-M17-N04:** Publish only if all safe conditions met; no auto-install. Dependency: `P01-M17-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M17/P01-M17-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01-M18 — P01 closure and handoff
**Primary scope:** `PHASE_STATUS, task CSV, PROGRESS`  
**Permission:** `SAFE`  
**Micro PASS condition:** Finance risk surfaced without fake 100%  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P01-M18-N01:** Record each real completion/blocker and commit. Dependency: `P01-M17-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M18/P01-M18-N01.md`.
- [ ] **P01-M18-N02:** Review no live-data impact and finance invariants. Dependency: `P01-M18-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M18/P01-M18-N02.md`.
- [ ] **P01-M18-N03:** Separate owner-run phone and accountant external gates. Dependency: `P01-M18-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M18/P01-M18-N03.md`.
- [ ] **P01-M18-N04:** Publish Roman Urdu next safe action. Dependency: `P01-M18-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M18/P01-M18-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P01 phase exit checklist
- [ ] Every mandatory requirement traced to a nano task and evidence file.
- [ ] Existing important code paths and financial/sync invariants pass current tests.
- [ ] Native/owner/accountant dependencies explicitly recorded and never self-approved.
- [ ] Incremental release gate (if candidate) followed, user install confirmation distinct from publishing.
- [ ] GitHub CSV + JSON + PROGRESS updated with actual SHAs and GO/NO-GO.
