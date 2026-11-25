# P04 — Minimal reversible Windows and Android UX implementation

**Goal:** Deliver owner-approved polish as small verified increments rather than one risky redesign.

**Entry:** Previous phase's verified hard gates; blocked external owner work does not become PASS.

**Gate:** Each micro task's four nano actions need separate actual evidence. A blocked owner/device task stays blocked. Complete only authorized work; use safe independent work where a blocker permits.

## P04-M01 — Scoped branch and baseline
**Primary scope:** `main; approved design revision`  
**Permission:** `SAFE`  
**Micro PASS condition:** No large uncontrolled rewrite  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M01-N01:** Fetch fresh main and design approval SHA. Dependency: `P03-M18-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M01/P04-M01-N01.md`.
- [ ] **P04-M01-N02:** List exact source files/selectors to touch. Dependency: `P04-M01-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M01/P04-M01-N02.md`.
- [ ] **P04-M01-N03:** Run relevant baseline tests. Dependency: `P04-M01-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M01/P04-M01-N03.md`.
- [ ] **P04-M01-N04:** Create isolated, small reviewable PR. Dependency: `P04-M01-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M01/P04-M01-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M02 — Desktop theme/tokens
**Primary scope:** `static/app.css, index.html`  
**Permission:** `SAFE`  
**Micro PASS condition:** No unexpected changes  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M02-N01:** Apply additive approved tokens. Dependency: `P04-M01-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M02/P04-M02-N01.md`.
- [ ] **P04-M02-N02:** Preserve existing colors/labels where unspecified. Dependency: `P04-M02-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M02/P04-M02-N02.md`.
- [ ] **P04-M02-N03:** Check light/dark/focus and zoom. Dependency: `P04-M02-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M02/P04-M02-N03.md`.
- [ ] **P04-M02-N04:** Compare screenshots with frozen design. Dependency: `P04-M02-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M02/P04-M02-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M03 — Desktop sidebar and navigation
**Primary scope:** `static/app.js`  
**Permission:** `OWNER_DESIGN`  
**Micro PASS condition:** Every destination reachable  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M03-N01:** Implement approved hierarchy if explicitly authorized. Dependency: `P04-M02-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M03/P04-M03-N01.md`.
- [ ] **P04-M03-N02:** Retain every existing route/shortcut. Dependency: `P04-M03-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M03/P04-M03-N02.md`.
- [ ] **P04-M03-N03:** Test keyboard and narrow screen. Dependency: `P04-M03-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M03/P04-M03-N03.md`.
- [ ] **P04-M03-N04:** Capture old/new click-path comparisons. Dependency: `P04-M03-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M03/P04-M03-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M04 — Desktop home dashboard
**Primary scope:** `static/app.js; accounting.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** No monetary difference  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M04-N01:** Improve verified summary layout only. Dependency: `P04-M03-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M04/P04-M04-N01.md`.
- [ ] **P04-M04-N02:** Show period and review flags correctly. Dependency: `P04-M04-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M04/P04-M04-N02.md`.
- [ ] **P04-M04-N03:** Test empty, large number and slow response states. Dependency: `P04-M04-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M04/P04-M04-N03.md`.
- [ ] **P04-M04-N04:** Compare exact balances before/after. Dependency: `P04-M04-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M04/P04-M04-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M05 — Desktop daily expense form
**Primary scope:** `static/app.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** Everyday speed preserved  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M05-N01:** Keep Date/Description/Amount at top. Dependency: `P04-M04-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M05/P04-M05-N01.md`.
- [ ] **P04-M05-N02:** Preserve optional voucher, project, qty/rate and receipt. Dependency: `P04-M05-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M05/P04-M05-N02.md`.
- [ ] **P04-M05-N03:** Test Save & New, keyboard, double-submit. Dependency: `P04-M05-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M05/P04-M05-N03.md`.
- [ ] **P04-M05-N04:** Record before/after task time. Dependency: `P04-M05-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M05/P04-M05-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M06 — Desktop multi-line and paid/unpaid
**Primary scope:** `static/app.js; payables.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** Zero change in journal source  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M06-N01:** Improve approved grouped-item presentation. Dependency: `P04-M05-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M06/P04-M06-N01.md`.
- [ ] **P04-M06-N02:** Preserve physical voucher and same attachment grouping. Dependency: `P04-M06-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M06/P04-M06-N02.md`.
- [ ] **P04-M06-N03:** Maintain source amount/rate/paid-from logic. Dependency: `P04-M06-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M06/P04-M06-N03.md`.
- [ ] **P04-M06-N04:** Run payment and Shared Bill regressions. Dependency: `P04-M06-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M06/P04-M06-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M07 — Desktop search/filter/selection
**Primary scope:** `static/app.js; analysis.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** No query behavior regression  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M07-N01:** Polish exact amount/voucher hints. Dependency: `P04-M06-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M07/P04-M07-N01.md`.
- [ ] **P04-M07-N02:** Preserve explicit OR search and sorting. Dependency: `P04-M07-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M07/P04-M07-N02.md`.
- [ ] **P04-M07-N03:** Keep selection total separate from filter total. Dependency: `P04-M07-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M07/P04-M07-N03.md`.
- [ ] **P04-M07-N04:** Run large list/keyboard tests. Dependency: `P04-M07-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M07/P04-M07-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M08 — Desktop receipt viewer
**Primary scope:** `static/attach.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** No lost attachment  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M08-N01:** Improve empty/missing receipt/error states. Dependency: `P04-M07-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M08/P04-M08-N01.md`.
- [ ] **P04-M08-N02:** Preserve upload and original SHA link. Dependency: `P04-M08-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M08/P04-M08-N02.md`.
- [ ] **P04-M08-N03:** Check archive/undo and no-receipt icons. Dependency: `P04-M08-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M08/P04-M08-N03.md`.
- [ ] **P04-M08-N04:** Test all receipt and export flows. Dependency: `P04-M08-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M08/P04-M08-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M09 — Desktop accountant workspace
**Primary scope:** `static/accounting.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** Professional features intact  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M09-N01:** Surface professional depth without forcing owner accounting terms. Dependency: `P04-M08-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M09/P04-M09-N01.md`.
- [ ] **P04-M09-N02:** Preserve journals, TB, P&L, BS, party and audit log. Dependency: `P04-M09-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M09/P04-M09-N02.md`.
- [ ] **P04-M09-N03:** Show unresolved needs-review clearly. Dependency: `P04-M09-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M09/P04-M09-N03.md`.
- [ ] **P04-M09-N04:** Test report/filter numerics. Dependency: `P04-M09-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M09/P04-M09-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M10 — Desktop PDF/Excel affordances
**Primary scope:** `report_pdf.py; ledger_excel.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** Exact compatibility  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M10-N01:** Polish approved preview/label only. Dependency: `P04-M09-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M10/P04-M10-N01.md`.
- [ ] **P04-M10-N02:** Preserve original Excel columns and export meaning. Dependency: `P04-M10-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M10/P04-M10-N02.md`.
- [ ] **P04-M10-N03:** Test date range, carry forward, sums and count. Dependency: `P04-M10-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M10/P04-M10-N03.md`.
- [ ] **P04-M10-N04:** Verify exporting never writes transaction. Dependency: `P04-M10-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M10/P04-M10-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M11 — Desktop settings/backup/update
**Primary scope:** `static/features.js; updates.py`  
**Permission:** `SAFE`  
**Micro PASS condition:** Update safety intact  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M11-N01:** Improve status and warnings in approved scope. Dependency: `P04-M10-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M11/P04-M11-N01.md`.
- [ ] **P04-M11-N02:** Keep signed feed and update confirmation. Dependency: `P04-M11-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M11/P04-M11-N02.md`.
- [ ] **P04-M11-N03:** Test backup/restore and cancel controls. Dependency: `P04-M11-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M11/P04-M11-N03.md`.
- [ ] **P04-M11-N04:** Check no changed default/secret handling. Dependency: `P04-M11-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M11/P04-M11-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M12 — Desktop accessibility sweep
**Primary scope:** `all touched Windows UI`  
**Permission:** `SAFE`  
**Micro PASS condition:** No new critical a11y bug  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M12-N01:** Run keyboard-only critical tasks. Dependency: `P04-M11-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M12/P04-M12-N01.md`.
- [ ] **P04-M12-N02:** Verify focus, semantic roles and announcements. Dependency: `P04-M12-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M12/P04-M12-N02.md`.
- [ ] **P04-M12-N03:** Test reduced motion, font zoom and contrast. Dependency: `P04-M12-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M12/P04-M12-N03.md`.
- [ ] **P04-M12-N04:** Record measurable result and fix regressions. Dependency: `P04-M12-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M12/P04-M12-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M13 — Android home and navigation
**Primary scope:** `android/src/main.js; app.css`  
**Permission:** `OWNER_DESIGN`  
**Micro PASS condition:** No lost mobile flow  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M13-N01:** Apply approved compact mobile hierarchy. Dependency: `P04-M12-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M13/P04-M13-N01.md`.
- [ ] **P04-M13-N02:** Keep pairing/sync visible and trustworthy. Dependency: `P04-M13-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M13/P04-M13-N02.md`.
- [ ] **P04-M13-N03:** Test Android Back and route switching. Dependency: `P04-M13-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M13/P04-M13-N03.md`.
- [ ] **P04-M13-N04:** Check local/rows authority unchanged. Dependency: `P04-M13-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M13/P04-M13-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M14 — Android register list
**Primary scope:** `android/src/main.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** No misleading total  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M14-N01:** Polish rows, sorting and query UI. Dependency: `P04-M13-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M14/P04-M14-N01.md`.
- [ ] **P04-M14-N02:** Keep voucher/amount/date search precise. Dependency: `P04-M14-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M14/P04-M14-N02.md`.
- [ ] **P04-M14-N03:** Test 360/392/412 and long text. Dependency: `P04-M14-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M14/P04-M14-N03.md`.
- [ ] **P04-M14-N04:** Compare source totals against Windows synthetic fixture. Dependency: `P04-M14-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M14/P04-M14-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M15 — Android entry form and offline
**Primary scope:** `main.js; core/store.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** One entry per intentional save  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M15-N01:** Keep simple local-first entry flow. Dependency: `P04-M14-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M15/P04-M15-N01.md`.
- [ ] **P04-M15-N02:** Guard Save from accidental double tap. Dependency: `P04-M15-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M15/P04-M15-N02.md`.
- [ ] **P04-M15-N03:** Keep immutable op_id and original voucher. Dependency: `P04-M15-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M15/P04-M15-N03.md`.
- [ ] **P04-M15-N04:** Test restart/pending/failed states. Dependency: `P04-M15-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M15/P04-M15-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M16 — Android camera and receipts
**Primary scope:** `platform.js; main.js`  
**Permission:** `OWNER_DEVICE`  
**Micro PASS condition:** No false Synced or corrupt receipt  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M16-N01:** Apply approved photo/PDF preview UX. Dependency: `P04-M15-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M16/P04-M16-N01.md`.
- [ ] **P04-M16-N02:** Preserve original binary hash verification. Dependency: `P04-M16-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M16/P04-M16-N02.md`.
- [ ] **P04-M16-N03:** Test cancel, permissions and retry. Dependency: `P04-M16-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M16/P04-M16-N03.md`.
- [ ] **P04-M16-N04:** Require real phone consent for hardware tests. Dependency: `P04-M16-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M16/P04-M16-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M17 — Android sync status and retry
**Primary scope:** `main.js; core/sync.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** No false confirmation  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M17-N01:** Distinguish pending/stale/conflict/failed messages. Dependency: `P04-M16-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M17/P04-M17-N01.md`.
- [ ] **P04-M17-N02:** Never change op ID on retry. Dependency: `P04-M17-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M17/P04-M17-N02.md`.
- [ ] **P04-M17-N03:** Test offline and compatibility on fixture. Dependency: `P04-M17-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M17/P04-M17-N03.md`.
- [ ] **P04-M17-N04:** Wait for valid Windows acknowledgement before Synced. Dependency: `P04-M17-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M17/P04-M17-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M18 — Android four financial summaries
**Primary scope:** `main.js; core/insights.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** Exact Windows-derived data  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M18-N01:** Polish Hisab/Udhaar/Party/Project layout. Dependency: `P04-M17-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M18/P04-M18-N01.md`.
- [ ] **P04-M18-N02:** Keep READ ONLY and source/last synced visible. Dependency: `P04-M18-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M18/P04-M18-N02.md`.
- [ ] **P04-M18-N03:** Test period filter and offline cache. Dependency: `P04-M18-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M18/P04-M18-N03.md`.
- [ ] **P04-M18-N04:** Assert no edit/post/settle introduced. Dependency: `P04-M18-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M18/P04-M18-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M19 — Android updates and pairing UI
**Primary scope:** `main.js; core/update.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** Existing updater reliable  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M19-N01:** Maintain signed APK/cert/package checks. Dependency: `P04-M18-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M19/P04-M19-N01.md`.
- [ ] **P04-M19-N02:** Keep existing user-controlled update flow. Dependency: `P04-M19-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M19/P04-M19-N02.md`.
- [ ] **P04-M19-N03:** Test malformed feed and offline failure. Dependency: `P04-M19-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M19/P04-M19-N03.md`.
- [ ] **P04-M19-N04:** Never reset data/keystore without permission. Dependency: `P04-M19-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M19/P04-M19-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M20 — Cross-platform coherence
**Primary scope:** `Windows and Android tokens`  
**Permission:** `SAFE`  
**Micro PASS condition:** One coherent product  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M20-N01:** Compare status semantics, typography and spacing. Dependency: `P04-M19-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M20/P04-M20-N01.md`.
- [ ] **P04-M20-N02:** Respect platform-native controls and navigation. Dependency: `P04-M20-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M20/P04-M20-N02.md`.
- [ ] **P04-M20-N03:** Capture paired light/dark snapshots. Dependency: `P04-M20-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M20/P04-M20-N03.md`.
- [ ] **P04-M20-N04:** Review conformance to approved prototype. Dependency: `P04-M20-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M20/P04-M20-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M21 — Automated UI regression assertions
**Primary scope:** `windows/tests; android/test`  
**Permission:** `SAFE`  
**Micro PASS condition:** No hidden regressions  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M21-N01:** Add tests for new approved controls. Dependency: `P04-M20-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M21/P04-M21-N01.md`.
- [ ] **P04-M21-N02:** Run all existing baseline suites. Dependency: `P04-M21-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M21/P04-M21-N02.md`.
- [ ] **P04-M21-N03:** Capture sanitized screenshot and source SHA. Dependency: `P04-M21-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M21/P04-M21-N03.md`.
- [ ] **P04-M21-N04:** Reject test weakening for cosmetic PASS. Dependency: `P04-M21-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M21/P04-M21-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M22 — Actual device/owner check
**Primary scope:** `Windows packaged; authorized Vivo`  
**Permission:** `OWNER_DEVICE`  
**Micro PASS condition:** Truthful physical evidence  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M22-N01:** Check desktop scaling/keyboard on authorized machine. Dependency: `P04-M21-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M22/P04-M22-N01.md`.
- [ ] **P04-M22-N02:** Check mobile Back/keyboard/camera with approval. Dependency: `P04-M22-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M22/P04-M22-N02.md`.
- [ ] **P04-M22-N03:** Record exact builds and changed screens. Dependency: `P04-M22-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M22/P04-M22-N03.md`.
- [ ] **P04-M22-N04:** Mark unavailable native checks BLOCKED_OWNER. Dependency: `P04-M22-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M22/P04-M22-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M23 — UI release slice gate
**Primary scope:** `RELEASE_RUNBOOK; public updater`  
**Permission:** `RELEASE_GATE`  
**Micro PASS condition:** Incremental release verified, no blind install  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M23-N01:** Choose smallest approved independently useful UI slice. Dependency: `P04-M22-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M23/P04-M23-N01.md`.
- [ ] **P04-M23-N02:** Run Windows Sandbox or Android signed release gates as relevant. Dependency: `P04-M23-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M23/P04-M23-N02.md`.
- [ ] **P04-M23-N03:** Publish only authorized PASS candidate via existing feed. Dependency: `P04-M23-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M23/P04-M23-N03.md`.
- [ ] **P04-M23-N04:** User installs by in-app mechanism and reports feedback. Dependency: `P04-M23-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M23/P04-M23-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M24 — Post-install owner bug triage
**Primary scope:** `owner UI feedback; issue tracker`  
**Permission:** `OWNER_FEEDBACK`  
**Micro PASS condition:** User feedback closes observable issues  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M24-N01:** Collect owner steps, screenshots and errors. Dependency: `P04-M23-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M24/P04-M24-N01.md`.
- [ ] **P04-M24-N02:** Reproduce on synthetic fixture first. Dependency: `P04-M24-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M24/P04-M24-N02.md`.
- [ ] **P04-M24-N03:** Fix minimum diff with tests. Dependency: `P04-M24-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M24/P04-M24-N03.md`.
- [ ] **P04-M24-N04:** Release new tiny approved patch only after all gates. Dependency: `P04-M24-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M24/P04-M24-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04-M25 — P04 phase acceptance
**Primary scope:** `PHASE_STATUS; PRs; tracker`  
**Permission:** `SAFE`  
**Micro PASS condition:** No unsafe rollout  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P04-M25-N01:** Compare all approved design paths against current behavior. Dependency: `P04-M24-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M25/P04-M25-N01.md`.
- [ ] **P04-M25-N02:** Check complete test matrix and source balances. Dependency: `P04-M25-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M25/P04-M25-N02.md`.
- [ ] **P04-M25-N03:** List installed/owner-confirmed separately from release. Dependency: `P04-M25-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M25/P04-M25-N03.md`.
- [ ] **P04-M25-N04:** Publish GO/NO-GO and next task. Dependency: `P04-M25-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P04-M25/P04-M25-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P04 phase exit checklist
- [ ] Every mandatory requirement traced to a nano task and evidence file.
- [ ] Existing important code paths and financial/sync invariants pass current tests.
- [ ] Native/owner/accountant dependencies explicitly recorded and never self-approved.
- [ ] Incremental release gate (if candidate) followed, user install confirmation distinct from publishing.
- [ ] GitHub CSV + JSON + PROGRESS updated with actual SHAs and GO/NO-GO.
