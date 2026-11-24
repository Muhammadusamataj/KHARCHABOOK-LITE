# P02 — Exhaustive screen, task, accessibility and market UX audit

**Goal:** Measure all existing interactions and defects before choosing any redesign.

**Entry:** Previous phase's verified hard gates; blocked external owner work does not become PASS.

**Gate:** Each micro task's four nano actions need separate actual evidence. A blocked owner/device task stays blocked. Complete only authorized work; use safe independent work where a blocker permits.

## P02-M01 — Windows complete route matrix
**Primary scope:** `static/app.js, accounting.js, feature modules`  
**Permission:** `SAFE`  
**Micro PASS condition:** No route overlooked  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P02-M01-N01:** Enumerate Dashboard, Plot/General, account routes. Dependency: `P01-M18-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M01/P02-M01-N01.md`.
- [x] **P02-M01-N02:** List every menu, field, shortcut and back path. Dependency: `P02-M01-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M01/P02-M01-N02.md`.
- [x] **P02-M01-N03:** Capture empty/populated/dense/error states. Dependency: `P02-M01-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M01/P02-M01-N03.md`.
- [x] **P02-M01-N04:** Map selectors/source/test IDs into inventory. Dependency: `P02-M01-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M01/P02-M01-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M02 — Android full navigation matrix
**Primary scope:** `android/src/main.js, platform.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** All mobile states covered  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P02-M02-N01:** Enumerate Home, ledger, add, details, settings, finance views. Dependency: `P02-M01-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M02/P02-M02-N01.md`.
- [x] **P02-M02-N02:** Map pairing, camera, update and conflict sheets. Dependency: `P02-M02-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M02/P02-M02-N02.md`.
- [x] **P02-M02-N03:** Classify native vs browser-only states. Dependency: `P02-M02-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M02/P02-M02-N03.md`.
- [x] **P02-M02-N04:** Capture current route/gesture map. Dependency: `P02-M02-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M02/P02-M02-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M03 — Ordinary expense entry journey
**Primary scope:** `Windows/Android entry controls`  
**Permission:** `SAFE`  
**Micro PASS condition:** Measured entry flow  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P02-M03-N01:** Trace click/keyboard path from start to saved row. Dependency: `P02-M02-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M03/P02-M03-N01.md`.
- [x] **P02-M03-N02:** Count inputs/dialogs and unnecessary steps. Dependency: `P02-M03-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M03/P02-M03-N02.md`.
- [x] **P02-M03-N03:** Check date, description, amount and Save & New. Dependency: `P02-M03-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M03/P02-M03-N03.md`.
- [x] **P02-M03-N04:** Record repeatable time/sample with synthetic fixture. Dependency: `P02-M03-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M03/P02-M03-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M04 — Multi-line and voucher journey
**Primary scope:** `voucher, Qty/Rate, paper receipt`  
**Permission:** `SAFE`  
**Micro PASS condition:** Correct paper-digital link  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P02-M04-N01:** Create multi-line shared-voucher fixture. Dependency: `P02-M03-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M04/P02-M04-N01.md`.
- [x] **P02-M04-N02:** Find original by exact V# and open attachment. Dependency: `P02-M04-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M04/P02-M04-N02.md`.
- [x] **P02-M04-N03:** Check quantity/unit/rate basis and discounts. Dependency: `P02-M04-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M04/P02-M04-N03.md`.
- [x] **P02-M04-N04:** Record friction and baseline behavior. Dependency: `P02-M04-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M04/P02-M04-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M05 — Search/filter/selection UX
**Primary scope:** `static/app.js, analysis.js`  
**Permission:** `SAFE`  
**Micro PASS condition:** No misleading financial totals  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P02-M05-N01:** Audit exact amount, dates and OR search terms. Dependency: `P02-M04-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M05/P02-M05-N01.md`.
- [x] **P02-M05-N02:** Test filtered total vs selected-cell total. Dependency: `P02-M05-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M05/P02-M05-N02.md`.
- [x] **P02-M05-N03:** Test large result list beyond visible rows. Dependency: `P02-M05-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M05/P02-M05-N03.md`.
- [x] **P02-M05-N04:** Record keyboard and contrast issues. Dependency: `P02-M05-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M05/P02-M05-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M06 — Financial terminology audit
**Primary scope:** `Hisab/Udhaar/Summary/Accounting`  
**Permission:** `SAFE`  
**Micro PASS condition:** No fabricated meaning  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P02-M06-N01:** Check non-accountant meanings and unclear labels. Dependency: `P02-M05-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M06/P02-M06-N01.md`.
- [x] **P02-M06-N02:** Verify zero vs unknown, unpaid vs partial meanings. Dependency: `P02-M06-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M06/P02-M06-N02.md`.
- [x] **P02-M06-N03:** Check review and stale provenance clarity. Dependency: `P02-M06-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M06/P02-M06-N03.md`.
- [x] **P02-M06-N04:** Document plain-language alternatives only. Dependency: `P02-M06-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M06/P02-M06-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M07 — Theme and screenshot baseline
**Primary scope:** `all primary screens, light/dark`  
**Permission:** `SAFE`  
**Micro PASS condition:** Reproducible visual reference  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P02-M07-N01:** Capture all states using synthetic data. Dependency: `P02-M06-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M07/P02-M07-N01.md`.
- [x] **P02-M07-N02:** Tag exact viewport, theme, version and commit SHA. Dependency: `P02-M07-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M07/P02-M07-N02.md`.
- [x] **P02-M07-N03:** Check extreme amount and long text snapshots. Dependency: `P02-M07-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M07/P02-M07-N03.md`.
- [x] **P02-M07-N04:** Redact personal financial information. Dependency: `P02-M07-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M07/P02-M07-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M08 — Navigation depth and discoverability
**Primary scope:** `Windows sidebar, mobile tabs`  
**Permission:** `SAFE`  
**Micro PASS condition:** All existing options locatable  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [x] **P02-M08-N01:** Count steps to common entry/find/report actions. Dependency: `P02-M07-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M08/P02-M08-N01.md`.
- [x] **P02-M08-N02:** Trace safe Back/home paths and breadcrumbs. Dependency: `P02-M08-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M08/P02-M08-N02.md`.
- [ ] **P02-M08-N03:** Find duplicates/hidden functions. Dependency: `P02-M08-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M08/P02-M08-N03.md`.
- [ ] **P02-M08-N04:** Log any relocation as owner design approval item. Dependency: `P02-M08-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M08/P02-M08-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M09 — Typography and number legibility
**Primary scope:** `current CSS and Inter`  
**Permission:** `SAFE`  
**Micro PASS condition:** No clipped critical number  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M09-N01:** Inventory text sizes, weights and hierarchy. Dependency: `P02-M08-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M09/P02-M09-N01.md`.
- [ ] **P02-M09-N02:** Test long titles, PKR million values and tabular digits. Dependency: `P02-M09-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M09/P02-M09-N02.md`.
- [ ] **P02-M09-N03:** Test zoom, font scaling, mixed-language terms. Dependency: `P02-M09-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M09/P02-M09-N03.md`.
- [ ] **P02-M09-N04:** Record clipping with selectors. Dependency: `P02-M09-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M09/P02-M09-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M10 — Contrast and alert semantics
**Primary scope:** `light/dark CSS tokens`  
**Permission:** `SAFE`  
**Micro PASS condition:** Measured accessibility audit  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M10-N01:** Measure WCAG contrast for actionable text. Dependency: `P02-M09-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M10/P02-M10-N01.md`.
- [ ] **P02-M10-N02:** Check colors not sole source of status. Dependency: `P02-M10-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M10/P02-M10-N02.md`.
- [ ] **P02-M10-N03:** Test keyboard focus visibility and disabled states. Dependency: `P02-M10-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M10/P02-M10-N03.md`.
- [ ] **P02-M10-N04:** Record token-level remediation choices. Dependency: `P02-M10-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M10/P02-M10-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M11 — Responsive breakpoint matrix
**Primary scope:** `360,392,412,480,768,1280,1440`  
**Permission:** `SAFE`  
**Micro PASS condition:** No hidden primary control  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M11-N01:** Test each viewport with real app browser fixture. Dependency: `P02-M10-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M11/P02-M11-N01.md`.
- [ ] **P02-M11-N02:** Find horizontal overflows and sticky nav clashes. Dependency: `P02-M11-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M11/P02-M11-N02.md`.
- [ ] **P02-M11-N03:** Verify Save/Cancel and sync indicators reachable. Dependency: `P02-M11-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M11/P02-M11-N03.md`.
- [ ] **P02-M11-N04:** Capture reproducible viewport screenshots. Dependency: `P02-M11-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M11/P02-M11-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M12 — Keyboard/touch/accessibility
**Primary scope:** `forms, dialog and register`  
**Permission:** `SAFE`  
**Micro PASS condition:** Usable without precision mouse  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M12-N01:** Test Tab, Shift+Tab, Enter, Escape, shortcuts. Dependency: `P02-M11-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M12/P02-M12-N01.md`.
- [ ] **P02-M12-N02:** Check screen reader labels and modal focus return. Dependency: `P02-M12-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M12/P02-M12-N02.md`.
- [ ] **P02-M12-N03:** Check mobile touch targets and double-tap risk. Dependency: `P02-M12-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M12/P02-M12-N03.md`.
- [ ] **P02-M12-N04:** Log exact failures with risk ranking. Dependency: `P02-M12-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M12/P02-M12-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M13 — Offline, retry and error UX
**Primary scope:** `sync, update, backup, attachment`  
**Permission:** `SAFE`  
**Micro PASS condition:** Trustworthy status feedback  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M13-N01:** Simulate server offline and stale cache. Dependency: `P02-M12-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M13/P02-M13-N01.md`.
- [ ] **P02-M13-N02:** Check failed/pending/conflict/last synced words. Dependency: `P02-M13-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M13/P02-M13-N02.md`.
- [ ] **P02-M13-N03:** Test safe recovery instructions, no accidental duplicate. Dependency: `P02-M13-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M13/P02-M13-N03.md`.
- [ ] **P02-M13-N04:** Record misleading spinner and false success. Dependency: `P02-M13-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M13/P02-M13-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M14 — Speed/memory baseline
**Primary scope:** `deterministic 5k+ fixture`  
**Permission:** `SAFE`  
**Micro PASS condition:** Repeatable performance report  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M14-N01:** Measure cold/warm startup and page render. Dependency: `P02-M13-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M14/P02-M14-N01.md`.
- [ ] **P02-M14-N02:** Measure save, search, export and sync stages. Dependency: `P02-M14-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M14/P02-M14-N02.md`.
- [ ] **P02-M14-N03:** Record machine, version, fixture, p50/p95. Dependency: `P02-M14-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M14/P02-M14-N03.md`.
- [ ] **P02-M14-N04:** Identify slow paths without inventing No.1 metric. Dependency: `P02-M14-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M14/P02-M14-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M15 — Accounting UX competitor patterns
**Primary scope:** `QuickBooks Online, Xero, FreshBooks, Zoho`  
**Permission:** `SAFE`  
**Micro PASS condition:** Lawful comparative analysis  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M15-N01:** Research publicly viewable current UX approaches. Dependency: `P02-M14-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M15/P02-M15-N01.md`.
- [ ] **P02-M15-N02:** Compare user simplicity, hierarchy, reports, accessibility. Dependency: `P02-M15-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M15/P02-M15-N02.md`.
- [ ] **P02-M15-N03:** Identify tradeoffs and patterns not copied visuals. Dependency: `P02-M15-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M15/P02-M15-N03.md`.
- [ ] **P02-M15-N04:** Cite source/date and applicability. Dependency: `P02-M15-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M15/P02-M15-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M16 — Prioritized UX defect backlog
**Primary scope:** `audit findings, issue tracker`  
**Permission:** `SAFE`  
**Micro PASS condition:** Evidence-ranked backlog  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M16-N01:** Assign impact, frequency, financial risk and effort. Dependency: `P02-M15-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M16/P02-M16-N01.md`.
- [ ] **P02-M16-N02:** Map defect to source/screenshots and owner task. Dependency: `P02-M16-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M16/P02-M16-N02.md`.
- [ ] **P02-M16-N03:** Separate cosmetic safe patch from behavioral change. Dependency: `P02-M16-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M16/P02-M16-N03.md`.
- [ ] **P02-M16-N04:** Recommend smallest high-value slices. Dependency: `P02-M16-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M16/P02-M16-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M17 — Owner-facing design decisions
**Primary scope:** `owner approval log`  
**Permission:** `OWNER_DESIGN`  
**Micro PASS condition:** Explicit approved scope  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M17-N01:** Present proposed flow changes in Roman Urdu. Dependency: `P02-M16-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M17/P02-M17-N01.md`.
- [ ] **P02-M17-N02:** Record exact owner accept/reject requests. Dependency: `P02-M17-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M17/P02-M17-N02.md`.
- [ ] **P02-M17-N03:** Keep unchanged control names/routes until approved. Dependency: `P02-M17-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M17/P02-M17-N03.md`.
- [ ] **P02-M17-N04:** Block P03 design freeze on unresolved changes. Dependency: `P02-M17-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M17/P02-M17-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02-M18 — P02 completeness gate
**Primary scope:** `SCREEN_INVENTORY, visual evidence`  
**Permission:** `SAFE`  
**Micro PASS condition:** No silent screen omission  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P02-M18-N01:** Ensure all screens and states linked to source. Dependency: `P02-M17-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M18/P02-M18-N01.md`.
- [ ] **P02-M18-N02:** Ensure accessibility, error and performance findings linked. Dependency: `P02-M18-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M18/P02-M18-N02.md`.
- [ ] **P02-M18-N03:** Check media sanitization and no lost paths. Dependency: `P02-M18-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M18/P02-M18-N03.md`.
- [ ] **P02-M18-N04:** Publish audit GO/NO-GO and next task. Dependency: `P02-M18-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M18/P02-M18-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P02 phase exit checklist
- [ ] Every mandatory requirement traced to a nano task and evidence file.
- [ ] Existing important code paths and financial/sync invariants pass current tests.
- [ ] Native/owner/accountant dependencies explicitly recorded and never self-approved.
- [ ] Incremental release gate (if candidate) followed, user install confirmation distinct from publishing.
- [ ] GitHub CSV + JSON + PROGRESS updated with actual SHAs and GO/NO-GO.
