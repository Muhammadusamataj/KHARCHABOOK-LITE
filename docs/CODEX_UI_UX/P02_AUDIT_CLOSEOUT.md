# P02 UI/UX audit closeout checkpoint

**Formal P02 disposition is NO-GO.** This index accounts for each nano's acceptance state, available evidence and dependency.

| Verified | Environment blocked | Dependency-gated TODO | Total |
| ---: | ---: | ---: | ---: |
| 7 | 1 | 64 | 72 |

The first blocker is **P02-M02-N04**. Twelve physical Android cases are prepared with zero device runs. All 64 remaining TODO entries trace back to N04 through their documented sequential dependencies. Chromium evidence covers the browser adapter. Installed Edge launch remains BLOCKED_ENV for unrun Edge cases.

- [Windows runtime control audit](P02_M01_N02_WINDOWS_RUNTIME.md) · [64 register screen captures](P02_M01_N03_WINDOWS_SCREENSHOT_MATRIX.md) · [Windows screen/source trace](P02_M01_N04_WINDOWS_INVENTORY_TRACE.md)
- [Android browser routes](P02_M02_N01_ANDROID_ROUTES.md) · [Native acceptance](P02_M02_N04_NATIVE_ACCEPTANCE.md) · [Isolated spinner/status audit](P02_M13_N04_ISOLATED_STATUS_RUNTIME.md)
- [Expense repeat](P02_M03_WINDOWS_EXPENSE_REPEAT.md) · [Search and totals](P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md) · [Public UX benchmark](P02_BENCHMARK.md)
- [UX-04 Browser Back](P02_UX04_DIRTY_BACK.md) · [UX-05 field validation](P02_UX05_EXPENSE_VALIDATION.md) · [UX-06 receipt selection](P02_UX06_ANDROID_RECEIPT_PREVIEW.md)
- [UX-07 date validation and UX-08 Register focus](P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md) · [Actual synthetic PDF/XLSX output](P02_WINDOWS_REPORT_EXPORT_OUTPUT.md)

UX-01, UX-02 and UX-03 remain provisional source leads. The two actual reversed-date export failures stay open. Owner approval, applicable P01 evidence and OpenCode integration boundaries remain gates for P04.

## All nano-task dispositions

[TASKS.csv](TASKS.csv) is the current ledger. The descriptions below include partial evidence and pending acceptance criteria.

| Nano task | Immediate dependency | State | Acceptance | Evidence or remaining scope |
| --- | --- | --- | --- | --- |
| P02-M01-N01 | P01-M18-N04 | VERIFIED | Enumerate Dashboard, Plot/General, account routes. | P02_M01_N01_WINDOWS_ROUTES.md; pinned source check exit 0: 9 dispatched views, 15 Accounts sections, 8 Settings sections and special paths. |
| P02-M01-N02 | P02-M01-N01 | VERIFIED | List every menu, field, shortcut and back path. | P02_M01_N02_WINDOWS_RUNTIME.md: 1,796 source occurrences; 822 rendered controls across 35 states; 58 PASS and 2 reproduced UX-04 browser Back failures; 22 synthetic screenshots. Edge BLOCKED_ENV. |
| P02-M01-N03 | P02-M01-N02 | VERIFIED | Capture empty/populated/dense/error states. | P02_M01_N03_WINDOWS_SCREENSHOT_MATRIX.md: 64/64 Chromium PASS; 64 screenshot links; 16/16 injected-503 retries recovered; UX-04 retained; Edge BLOCKED_ENV. |
| P02-M01-N04 | P02-M01-N03 | VERIFIED | Map selectors/source/test IDs into inventory. | P02_WINDOWS_INVENTORY.csv maps 24 Windows IDs; P02_WINDOWS_REGISTER_TRACE.csv links 64 register cases. Renderer, entry-point and source-only evidence labeled separately. |
| P02-M02-N01 | P02-M01-N04 | VERIFIED | Enumerate Home, ledger, add, details, settings, finance views. | P02_M02_N01_ANDROID_ROUTES.md; 8 dispatcher routes and detail/party subpaths; 78/78 scoped Chromium checks. |
| P02-M02-N02 | P02-M02-N01 | VERIFIED | Map pairing, camera, update and conflict sheets. | P02_M02_N02_ANDROID_SHEETS.md; pairing, camera, update and conflict paths mapped; QR fallback reproduced at all six browser configurations. |
| P02-M02-N03 | P02-M02-N02 | VERIFIED | Classify native vs browser-only states. | P02_M02_N03_ANDROID_ENVIRONMENTS.md; native versus browser adapter behavior classified and source marker check passed. |
| P02-M02-N04 | P02-M02-N03 | BLOCKED_ENV | Capture current route/gesture map. | P02_M02_N04_NATIVE_ACCEPTANCE.md has 12 ready NOT_RUN device cases; 12/12 source markers checked. Authorized disposable physical phone is required. |
| P02-M03-N01 | P02-M02-N04 | TODO | Trace click/keyboard path from start to saved row. | P02_M03_WINDOWS_EXPENSE_REPEAT.md: 20 scoped repeat checks with observed path, dialogs, date retention, focus and timings. |
| P02-M03-N02 | P02-M03-N01 | TODO | Count inputs/dialogs and unnecessary steps. | P02_M03_WINDOWS_EXPENSE_REPEAT.md: 20 scoped repeat checks with observed path, dialogs, date retention, focus and timings. |
| P02-M03-N03 | P02-M03-N02 | TODO | Check date, description, amount and Save & New. | P02_M03_WINDOWS_EXPENSE_REPEAT.md: 20 scoped repeat checks with observed path, dialogs, date retention, focus and timings. UX-05: 22 invalid submissions blocked; 12 full-editor feedback gaps in P02_UX05_EXPENSE_VALIDATION.md. |
| P02-M03-N04 | P02-M03-N03 | TODO | Record repeatable time/sample with synthetic fixture. | P02_M03_WINDOWS_EXPENSE_REPEAT.md: 20 scoped repeat checks with observed path, dialogs, date retention, focus and timings. |
| P02-M04-N01 | P02-M03-N04 | TODO | Create multi-line shared-voucher fixture. | Requires synthetic voucher/receipt fixture and local runtime. |
| P02-M04-N02 | P02-M04-N01 | TODO | Find original by exact V# and open attachment. | Requires synthetic voucher/receipt fixture and local runtime. |
| P02-M04-N03 | P02-M04-N02 | TODO | Check quantity/unit/rate basis and discounts. | Requires synthetic voucher/receipt fixture and local runtime. |
| P02-M04-N04 | P02-M04-N03 | TODO | Record friction and baseline behavior. | Requires synthetic voucher/receipt fixture and local runtime. |
| P02-M05-N01 | P02-M04-N04 | TODO | Audit exact amount, dates and OR search terms. | P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md; 17 Chromium checks with scoped search, totals, compact cap, keyboard and row integrity evidence. |
| P02-M05-N02 | P02-M05-N01 | TODO | Test filtered total vs selected-cell total. | P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md; 17 Chromium checks with scoped search, totals, compact cap, keyboard and row integrity evidence. |
| P02-M05-N03 | P02-M05-N02 | TODO | Test large result list beyond visible rows. | P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md; 17 Chromium checks with scoped search, totals, compact cap, keyboard and row integrity evidence. |
| P02-M05-N04 | P02-M05-N03 | TODO | Record keyboard and contrast issues. | P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md; 17 Chromium checks with scoped search, totals, compact cap, keyboard and row integrity evidence. |
| P02-M06-N01 | P02-M05-N04 | TODO | Check non-accountant meanings and unclear labels. | Partial evidence in P02_WINDOWS_VISUAL_EVIDENCE.md; dependency and remaining scope outstanding. |
| P02-M06-N02 | P02-M06-N01 | TODO | Verify zero vs unknown, unpaid vs partial meanings. | Source lead UX-03 in P02_SOURCE_BASELINE.md; full financial copy and runtime matrix pending. |
| P02-M06-N03 | P02-M06-N02 | TODO | Check review and stale provenance clarity. | Source lead UX-03 in P02_SOURCE_BASELINE.md; full financial copy and runtime matrix pending. |
| P02-M06-N04 | P02-M06-N03 | TODO | Document plain-language alternatives only. | Source lead UX-03 in P02_SOURCE_BASELINE.md; full financial copy and runtime matrix pending. |
| P02-M07-N01 | P02-M06-N04 | TODO | Capture all states using synthetic data. | Partial evidence in P02_WINDOWS_VISUAL_EVIDENCE.md; dependency and remaining scope outstanding. |
| P02-M07-N02 | P02-M07-N01 | TODO | Tag exact viewport, theme, version and commit SHA. | Requires synthetic light/dark fixtures and screenshot provenance. The Windows register screenshot matrix includes viewport, theme, source, actual result and link. |
| P02-M07-N03 | P02-M07-N02 | TODO | Check extreme amount and long text snapshots. | Requires synthetic light/dark fixtures and screenshot provenance. |
| P02-M07-N04 | P02-M07-N03 | TODO | Redact personal financial information. | Requires synthetic light/dark fixtures and screenshot provenance. |
| P02-M08-N01 | P02-M07-N04 | TODO | Count steps to common entry/find/report actions. | Source lead UX-01 in P02_SOURCE_BASELINE.md; runtime action and Back checks pending. Report action routing is captured in P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md. |
| P02-M08-N02 | P02-M08-N01 | TODO | Trace safe Back/home paths and breadcrumbs. | P02_UX04_DIRTY_BACK.md: 8 browser Back failures with retained drafts; 6 dismissals left focus on body; 2 user-triggered saves written only to originating register. |
| P02-M08-N03 | P02-M08-N02 | TODO | Find duplicates/hidden functions. | Source lead UX-01 in P02_SOURCE_BASELINE.md; runtime action and Back checks pending. |
| P02-M08-N04 | P02-M08-N03 | TODO | Log any relocation as owner design approval item. | Source lead UX-01 in P02_SOURCE_BASELINE.md; runtime action and Back checks pending. |
| P02-M09-N01 | P02-M08-N04 | TODO | Inventory text sizes, weights and hierarchy. | Requires rendered font, magnification and long-value measurements. |
| P02-M09-N02 | P02-M09-N01 | TODO | Test long titles, PKR million values and tabular digits. | Requires rendered font, magnification and long-value measurements. |
| P02-M09-N03 | P02-M09-N02 | TODO | Test zoom, font scaling, mixed-language terms. | Requires rendered font, magnification and long-value measurements. |
| P02-M09-N04 | P02-M09-N03 | TODO | Record clipping with selectors. | Requires rendered font, magnification and long-value measurements. |
| P02-M10-N01 | P02-M09-N04 | TODO | Measure WCAG contrast for actionable text. | Partial evidence in P02_WINDOWS_VISUAL_EVIDENCE.md; dependency and remaining scope outstanding. |
| P02-M10-N02 | P02-M10-N01 | TODO | Check colors not sole source of status. | Requires rendered contrast, focus and status measurements. |
| P02-M10-N03 | P02-M10-N02 | TODO | Test keyboard focus visibility and disabled states. | Partial evidence in P02_WINDOWS_VISUAL_EVIDENCE.md; dependency and remaining scope outstanding. |
| P02-M10-N04 | P02-M10-N03 | TODO | Record token-level remediation choices. | Requires rendered contrast, focus and status measurements. |
| P02-M11-N01 | P02-M10-N04 | TODO | Test each viewport with real app browser fixture. | Partial evidence in P02_WINDOWS_VISUAL_EVIDENCE.md; dependency and remaining scope outstanding. |
| P02-M11-N02 | P02-M11-N01 | TODO | Find horizontal overflows and sticky nav clashes. | Requires browser runtime at the specified widths. |
| P02-M11-N03 | P02-M11-N02 | TODO | Verify Save/Cancel and sync indicators reachable. | Requires browser runtime at the specified widths. |
| P02-M11-N04 | P02-M11-N03 | TODO | Capture reproducible viewport screenshots. | Requires browser runtime at the specified widths. |
| P02-M12-N01 | P02-M11-N04 | TODO | Test Tab, Shift+Tab, Enter, Escape, shortcuts. | Source lead UX-02 in P02_SOURCE_BASELINE.md; browser, TalkBack and hardware evidence pending. UX-08 report selector focus lost in eight Chromium configurations; see P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md. |
| P02-M12-N02 | P02-M12-N01 | TODO | Check screen reader labels and modal focus return. | P02_UX04_DIRTY_BACK.md: 8 browser Back failures with retained drafts; 6 dismissals left focus on body; 2 user-triggered saves written only to originating register. UX-05: 22 invalid submissions blocked; 12 full-editor feedback gaps in P02_UX05_EXPENSE_VALIDATION.md. |
| P02-M12-N03 | P02-M12-N02 | TODO | Check mobile touch targets and double-tap risk. | Source lead UX-02 in P02_SOURCE_BASELINE.md; browser, TalkBack and hardware evidence pending. |
| P02-M12-N04 | P02-M12-N03 | TODO | Log exact failures with risk ranking. | Source lead UX-02 in P02_SOURCE_BASELINE.md; browser, TalkBack and hardware evidence pending. |
| P02-M13-N01 | P02-M12-N04 | TODO | Simulate server offline and stale cache. | Requires isolated host and phone sync/cache fixture. |
| P02-M13-N02 | P02-M13-N01 | TODO | Check failed/pending/conflict/last synced words. | Requires isolated host and phone sync/cache fixture. |
| P02-M13-N03 | P02-M13-N02 | TODO | Test safe recovery instructions, no accidental duplicate. | Requires isolated host and phone sync/cache fixture. |
| P02-M13-N04 | P02-M13-N03 | TODO | Record misleading spinner and false success. | Requires isolated host and phone sync/cache fixture. See P02_M13_N04_ISOLATED_STATUS_RUNTIME.md for 16 isolated spinner/status cases. |
| P02-M14-N01 | P02-M13-N04 | TODO | Measure cold/warm startup and page render. | Requires repeatable runtime and environment measurements. |
| P02-M14-N02 | P02-M14-N01 | TODO | Measure save, search, export and sync stages. | Requires repeatable runtime and environment measurements. |
| P02-M14-N03 | P02-M14-N02 | TODO | Record machine, version, fixture, p50/p95. | Requires repeatable runtime and environment measurements. |
| P02-M14-N04 | P02-M14-N03 | TODO | Identify slow paths without inventing No.1 metric. | Requires repeatable runtime and environment measurements. |
| P02-M15-N01 | P02-M14-N04 | TODO | Research publicly viewable current UX approaches. | Public benchmark research and comparison pending. Public first-party benchmark is P02_BENCHMARK.md. |
| P02-M15-N02 | P02-M15-N01 | TODO | Compare user simplicity, hierarchy, reports, accessibility. | Public benchmark research and comparison pending. The benchmark comparison covers documented patterns. Timing and assistive technology remain unmeasured. |
| P02-M15-N03 | P02-M15-N02 | TODO | Identify tradeoffs and patterns not copied visuals. | Public benchmark research and comparison pending. P02_BENCHMARK.md records tradeoffs and proposed tests. |
| P02-M15-N04 | P02-M15-N03 | TODO | Cite source/date and applicability. | Public benchmark research and comparison pending. P02_BENCHMARK.md records first-party sources and review date. |
| P02-M16-N01 | P02-M15-N04 | TODO | Assign impact, frequency, financial risk and effort. | Requires reproduced findings and evidence links. |
| P02-M16-N02 | P02-M16-N01 | TODO | Map defect to source/screenshots and owner task. | Requires reproduced findings and evidence links. |
| P02-M16-N03 | P02-M16-N02 | TODO | Separate cosmetic safe patch from behavioral change. | Requires reproduced findings and evidence links. |
| P02-M16-N04 | P02-M16-N03 | TODO | Recommend smallest high-value slices. | Requires reproduced findings and evidence links. |
| P02-M17-N01 | P02-M16-N04 | TODO | Present proposed flow changes in Roman Urdu. | Requires remaining audit evidence and owner decisions. |
| P02-M17-N02 | P02-M17-N01 | TODO | Record exact owner accept/reject requests. | Requires remaining audit evidence and owner decisions. |
| P02-M17-N03 | P02-M17-N02 | TODO | Keep unchanged control names/routes until approved. | Requires remaining audit evidence and owner decisions. |
| P02-M17-N04 | P02-M17-N03 | TODO | Block P03 design freeze on unresolved changes. | Requires remaining audit evidence and owner decisions. |
| P02-M18-N01 | P02-M17-N04 | TODO | Ensure all screens and states linked to source. | Requires 72 task evidence records and verified dependencies. |
| P02-M18-N02 | P02-M18-N01 | TODO | Ensure accessibility, error and performance findings linked. | Requires 72 task evidence records and verified dependencies. |
| P02-M18-N03 | P02-M18-N02 | TODO | Check media sanitization and no lost paths. | Requires 72 task evidence records and verified dependencies. |
| P02-M18-N04 | P02-M18-N03 | TODO | Publish audit GO/NO-GO and next task. | Requires 72 task evidence records and verified dependencies. |
