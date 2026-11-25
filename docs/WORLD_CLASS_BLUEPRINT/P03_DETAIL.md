# P03 — Quiet Precision 2.0 full design system and reviewable prototypes

**Goal:** Specify every design token, component, state and screen; freeze only after owner approval.

**Entry:** Previous phase's verified hard gates; blocked external owner work does not become PASS.

**Gate:** Each micro task's four nano actions need separate actual evidence. A blocked owner/device task stays blocked. Complete only authorized work; use safe independent work where a blocker permits.

## P03-M01 — Unchanging design principles
**Primary scope:** `Quiet Precision shell, MASTER_GOAL`  
**Permission:** `SAFE`  
**Micro PASS condition:** No gratuitous redesign  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M01-N01:** Write simple-first, predictable, private and beautiful goals. Dependency: `P02-M18-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M01/P03-M01-N01.md`.
- [ ] **P03-M01-N02:** List familiar controls that cannot disappear. Dependency: `P03-M01-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M01/P03-M01-N02.md`.
- [ ] **P03-M01-N03:** Separate owner-simple from accountant-advanced paths. Dependency: `P03-M01-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M01/P03-M01-N03.md`.
- [ ] **P03-M01-N04:** Map each design choice to audit evidence. Dependency: `P03-M01-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M01/P03-M01-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M02 — Token inventory and migration
**Primary scope:** `windows/static/app.css; Android CSS`  
**Permission:** `SAFE`  
**Micro PASS condition:** Minimal token change  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M02-N01:** Extract existing theme/spacing/radius/shadow tokens. Dependency: `P03-M01-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M02/P03-M02-N01.md`.
- [ ] **P03-M02-N02:** Propose semantic new tokens and aliases. Dependency: `P03-M02-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M02/P03-M02-N02.md`.
- [ ] **P03-M02-N03:** Design a reversible additive CSS approach. Dependency: `P03-M02-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M02/P03-M02-N03.md`.
- [ ] **P03-M02-N04:** Mark all selectors affected by proposal. Dependency: `P03-M02-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M02/P03-M02-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M03 — Typography and currency scale
**Primary scope:** `Inter, system fonts, PKR amounts`  
**Permission:** `SAFE`  
**Micro PASS condition:** Readable without truncation  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M03-N01:** Define title/body/label/data scale. Dependency: `P03-M02-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M03/P03-M03-N01.md`.
- [ ] **P03-M03-N02:** Define tabular numerals and long amount behavior. Dependency: `P03-M03-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M03/P03-M03-N02.md`.
- [ ] **P03-M03-N03:** Define language fallback and zoom behavior. Dependency: `P03-M03-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M03/P03-M03-N03.md`.
- [ ] **P03-M03-N04:** Render light/dark sample cards and tables. Dependency: `P03-M03-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M03/P03-M03-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M04 — Spacing, density and grids
**Primary scope:** `desktop sidebar and mobile views`  
**Permission:** `SAFE`  
**Micro PASS condition:** Action visibility guaranteed  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M04-N01:** Specify spacing units and content maximum widths. Dependency: `P03-M03-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M04/P03-M04-N01.md`.
- [ ] **P03-M04-N02:** Define table dense/comfortable and register gutters. Dependency: `P03-M04-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M04/P03-M04-N02.md`.
- [ ] **P03-M04-N03:** Prototype critical breakpoints and zoom. Dependency: `P03-M04-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M04/P03-M04-N03.md`.
- [ ] **P03-M04-N04:** Document what stays pinned vs scrolls. Dependency: `P03-M04-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M04/P03-M04-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M05 — Color meaning and contrast
**Primary scope:** `light/dark palette`  
**Permission:** `SAFE`  
**Micro PASS condition:** Color never only signal  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M05-N01:** Propose neutral/accent/danger/success palette. Dependency: `P03-M04-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M05/P03-M05-N01.md`.
- [ ] **P03-M05-N02:** Add text/icon shape to every financial status. Dependency: `P03-M05-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M05/P03-M05-N02.md`.
- [ ] **P03-M05-N03:** Measure semantic contrast before acceptance. Dependency: `P03-M05-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M05/P03-M05-N03.md`.
- [ ] **P03-M05-N04:** Specify reduced-transparency/high-contrast fallback. Dependency: `P03-M05-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M05/P03-M05-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M06 — Navigation old→new map
**Primary scope:** `Windows sidebar, Android tabs`  
**Permission:** `OWNER_DESIGN`  
**Micro PASS condition:** No missing destinations  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M06-N01:** Enumerate existing destinations and shortcut keys. Dependency: `P03-M05-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M06/P03-M06-N01.md`.
- [ ] **P03-M06-N02:** Sketch new grouping in both platforms. Dependency: `P03-M06-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M06/P03-M06-N02.md`.
- [ ] **P03-M06-N03:** Simulate Back/focus and discoverability tasks. Dependency: `P03-M06-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M06/P03-M06-N03.md`.
- [ ] **P03-M06-N04:** Flag relocation/renaming as owner decision. Dependency: `P03-M06-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M06/P03-M06-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M07 — Owner Home and summary cards
**Primary scope:** `Dashboard, Hisab`  
**Permission:** `SAFE`  
**Micro PASS condition:** Correctly qualified financial figures  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M07-N01:** Specify verified values, date period, source and last sync. Dependency: `P03-M06-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M07/P03-M07-N01.md`.
- [ ] **P03-M07-N02:** Define empty, unknown, stale and review states. Dependency: `P03-M07-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M07/P03-M07-N02.md`.
- [ ] **P03-M07-N03:** Specify amount overflow and focus/reader semantics. Dependency: `P03-M07-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M07/P03-M07-N03.md`.
- [ ] **P03-M07-N04:** Compare with current source-backed UI. Dependency: `P03-M07-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M07/P03-M07-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M08 — Entry forms and safe controls
**Primary scope:** `Date/Description/Amount + optional`  
**Permission:** `SAFE`  
**Micro PASS condition:** Entry remains fast  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M08-N01:** Specify default form and progressive disclosure. Dependency: `P03-M07-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M08/P03-M08-N01.md`.
- [ ] **P03-M08-N02:** Define errors, pending, saved, disabled and focus. Dependency: `P03-M08-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M08/P03-M08-N02.md`.
- [ ] **P03-M08-N03:** Preserve keyboard shortcuts, Save & New and multi-line. Dependency: `P03-M08-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M08/P03-M08-N03.md`.
- [ ] **P03-M08-N04:** Prototype duplicate-submit safety feedback. Dependency: `P03-M08-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M08/P03-M08-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M09 — Tables, sorting and selection
**Primary scope:** `register, accountant reports`  
**Permission:** `SAFE`  
**Micro PASS condition:** No semantic query change  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M09-N01:** Define columns, numeric alignment and long descriptions. Dependency: `P03-M08-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M09/P03-M09-N01.md`.
- [ ] **P03-M09-N02:** Define selected vs filtered totals visual difference. Dependency: `P03-M09-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M09/P03-M09-N02.md`.
- [ ] **P03-M09-N03:** Design no-results, grouping and sort UI. Dependency: `P03-M09-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M09/P03-M09-N03.md`.
- [ ] **P03-M09-N04:** Check 10k rows and mobile alternative. Dependency: `P03-M09-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M09/P03-M09-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M10 — Udhaar and Party clarity
**Primary scope:** `Bills, payments, party ledger`  
**Permission:** `SAFE`  
**Micro PASS condition:** No misleading paid claim  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M10-N01:** Design bill/paid/remaining and needs-review cues. Dependency: `P03-M09-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M10/P03-M10-N01.md`.
- [ ] **P03-M10-N02:** Describe original voucher/date/provenance. Dependency: `P03-M10-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M10/P03-M10-N02.md`.
- [ ] **P03-M10-N03:** Define row drilldown and edit permissions. Dependency: `P03-M10-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M10/P03-M10-N03.md`.
- [ ] **P03-M10-N04:** Test unpaid/partial/archived state examples. Dependency: `P03-M10-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M10/P03-M10-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M11 — Receipt/photo/pdf components
**Primary scope:** `attach and camera workflows`  
**Permission:** `SAFE`  
**Micro PASS condition:** Original files trustworthy  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M11-N01:** Prototype capture/view/remove/corrupt/missing states. Dependency: `P03-M10-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M11/P03-M11-N01.md`.
- [ ] **P03-M11-N02:** Show source voucher/receipt owner and exact file status. Dependency: `P03-M11-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M11/P03-M11-N02.md`.
- [ ] **P03-M11-N03:** Specify keyboard return and mobile gesture. Dependency: `P03-M11-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M11/P03-M11-N03.md`.
- [ ] **P03-M11-N04:** Avoid fake upload success before SHA verified. Dependency: `P03-M11-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M11/P03-M11-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M12 — Offline/cache/sync feedback
**Primary scope:** `Android sync, sealed insight cache`  
**Permission:** `SAFE`  
**Micro PASS condition:** No false current-data claim  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M12-N01:** Specify pending/failed/conflict/offline/verified screens. Dependency: `P03-M11-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M12/P03-M12-N01.md`.
- [ ] **P03-M12-N02:** Keep READ ONLY, Last synced and source visible. Dependency: `P03-M12-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M12/P03-M12-N02.md`.
- [ ] **P03-M12-N03:** Define retry copy and repeated tap behavior. Dependency: `P03-M12-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M12/P03-M12-N03.md`.
- [ ] **P03-M12-N04:** Show old-server compatibility and stale data. Dependency: `P03-M12-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M12/P03-M12-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M13 — Motion and reduced-motion rules
**Primary scope:** `CSS and native micro-interactions`  
**Permission:** `SAFE`  
**Micro PASS condition:** Subtle accessible motion  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M13-N01:** Specify short meaningful transitions only. Dependency: `P03-M12-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M13/P03-M13-N01.md`.
- [ ] **P03-M13-N02:** Disable unnecessary motion under reduced-motion setting. Dependency: `P03-M13-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M13/P03-M13-N02.md`.
- [ ] **P03-M13-N03:** Verify animations don't obscure Save/error/amount. Dependency: `P03-M13-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M13/P03-M13-N03.md`.
- [ ] **P03-M13-N04:** Budget performance on lower-end hardware. Dependency: `P03-M13-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M13/P03-M13-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M14 — Windows complete prototypes
**Primary scope:** `all inventoried desktop states`  
**Permission:** `SAFE`  
**Micro PASS condition:** Desktop handoff complete  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M14-N01:** Build synthetic light/dark before/after comps. Dependency: `P03-M13-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M14/P03-M14-N01.md`.
- [ ] **P03-M14-N02:** Cover all primary screens, modals and errors. Dependency: `P03-M14-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M14/P03-M14-N02.md`.
- [ ] **P03-M14-N03:** Label current vs proposal, width and source. Dependency: `P03-M14-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M14/P03-M14-N03.md`.
- [ ] **P03-M14-N04:** Link proposed component spec per screen. Dependency: `P03-M14-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M14/P03-M14-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M15 — Android complete prototypes
**Primary scope:** `all inventoried mobile states`  
**Permission:** `SAFE`  
**Micro PASS condition:** Mobile handoff complete  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M15-N01:** Build phone sizes and both themes with synthetic data. Dependency: `P03-M14-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M15/P03-M15-N01.md`.
- [ ] **P03-M15-N02:** Cover camera, pairing, four financial views and offline. Dependency: `P03-M15-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M15/P03-M15-N02.md`.
- [ ] **P03-M15-N03:** Mock keyboard/Back/focus states. Dependency: `P03-M15-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M15/P03-M15-N03.md`.
- [ ] **P03-M15-N04:** Label browser prototype vs real device. Dependency: `P03-M15-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M15/P03-M15-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M16 — Component-specific acceptance spec
**Primary scope:** `tokens, controls, dialogs, tables`  
**Permission:** `SAFE`  
**Micro PASS condition:** AI needs no guessed behavior  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M16-N01:** Write props/states/interaction docs for each component. Dependency: `P03-M15-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M16/P03-M16-N01.md`.
- [ ] **P03-M16-N02:** Link source selectors and regression test IDs. Dependency: `P03-M16-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M16/P03-M16-N02.md`.
- [ ] **P03-M16-N03:** Write accessibility and responsive expected results. Dependency: `P03-M16-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M16/P03-M16-N03.md`.
- [ ] **P03-M16-N04:** Document minimal patch and revert strategy. Dependency: `P03-M16-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M16/P03-M16-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M17 — Owner approval/design freeze
**Primary scope:** `DECISIONS_AND_RISKS`  
**Permission:** `OWNER_DESIGN`  
**Micro PASS condition:** Owner-approved design baseline  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M17-N01:** Review user value and screen comparisons. Dependency: `P03-M16-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M17/P03-M17-N01.md`.
- [ ] **P03-M17-N02:** Obtain explicit approval for route/label/behavior changes. Dependency: `P03-M17-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M17/P03-M17-N02.md`.
- [ ] **P03-M17-N03:** Freeze exact prototype revision and allowed scope. Dependency: `P03-M17-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M17/P03-M17-N03.md`.
- [ ] **P03-M17-N04:** Keep rejected variants only in backlog. Dependency: `P03-M17-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M17/P03-M17-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03-M18 — P03 design gate
**Primary scope:** `screen coverage and approval record`  
**Permission:** `SAFE`  
**Micro PASS condition:** Implementation ready  
**Failure rule:** Critical financial, original-file, data or signing error => STOP unsafe work, log exact failure and rollback plan.

- [ ] **P03-M18-N01:** Compare spec against every audit finding. Dependency: `P03-M17-N04`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M18/P03-M18-N01.md`.
- [ ] **P03-M18-N02:** Check no financial source code silently changed. Dependency: `P03-M18-N01`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M18/P03-M18-N02.md`.
- [ ] **P03-M18-N03:** Validate all screens have test/rollback plan. Dependency: `P03-M18-N02`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M18/P03-M18-N03.md`.
- [ ] **P03-M18-N04:** Publish P03 GO/NO-GO and next approved slice. Dependency: `P03-M18-N03`. Required evidence: `docs/WORLD_CLASS_BLUEPRINT/evidence/P03-M18/P03-M18-N04.md`.

**Micro close:** All four nanos VERIFIED with test evidence, actual code SHA and status updates, then Roman Urdu progress report. Otherwise mark block/FAIL honestly.

## P03 phase exit checklist
- [ ] Every mandatory requirement traced to a nano task and evidence file.
- [ ] Existing important code paths and financial/sync invariants pass current tests.
- [ ] Native/owner/accountant dependencies explicitly recorded and never self-approved.
- [ ] Incremental release gate (if candidate) followed, user install confirmation distinct from publishing.
- [ ] GitHub CSV + JSON + PROGRESS updated with actual SHAs and GO/NO-GO.
