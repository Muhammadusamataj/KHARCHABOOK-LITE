# KHARCHABOOK Lite — P02 UI/UX Audit Closeout & Evidence Register

**Prepared:** 2026-11-24 (PKT) · **Reviewer scope:** independent review of GitHub source-linked evidence, test logs, task trackers, four screenshot images and current public UX guidance · **Outcome:** **AUDIT DOCUMENTATION DELIVERED / FORMAL P02 NOT COMPLETE / PRODUCT RELEASE NO-GO**.

> This is a reviewable, evidence-based closeout of what has actually been audited. It is **not** a claim that 72/72 P02 acceptance tasks passed, that native Android behavior was observed, that Edge passed, that an accountant signed off, or that any proposed fix was installed. Do not confuse test-run PASS counts with product behavior PASS or formal nano verification.

## 1. Audit identity, ledger reconciliation and safeguards

- **Pinned application baseline:** Windows v2.7.11 and Android renderer at source commit [`93eaff01960aaf100a8b33d3d899e3c8eacf5a22`](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/commit/93eaff01960aaf100a8b33d3d899e3c8eacf5a22).
- **OpenCode master roadmap:** PR [#90](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/90), P02 **51/72 VERIFIED**, 21 TODO, next `P02-M13-N04` at assessment; P00 56/56 and P01 engineering 72/72. OpenCode's P02 stream is independent *read-only* inspection, **not** Codex UX ownership or acceptance.
- **Codex UX ledger:** PR [#92](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/92), P02 **7/72 VERIFIED**, **1 BLOCKED_ENV** (`P02-M02-N04`) and 64 TODO; P03 0/72 VERIFIED. These two P02 ledgers overlap and **must not be added**.
- Both PRs are draft/unmerged at this assessment. PRs #74 and #93 are also unmerged. Production changes, signed releases, installs, live financial records and device actions are **outside this audit**.
- Source review uses pinned HTML/JS and disposable synthetic data; test assertions are scoped to Chromium/browser adapter or OpenCode's described headless Chrome fixtures, **not** system-wide certification.

## 2. Verified screen and interaction coverage — boundaries

| Area | Evidence reviewed | Proven | Not yet established |
| --- | --- | --- | --- |
| Windows router, sidebar, Accounts and Settings | [Pinned source route map](P02_SOURCE_BASELINE.md), [Windows route verification](P02_M01_N01_WINDOWS_ROUTES.md), [control inventory](P02_M01_N02_WINDOWS_RUNTIME.md) | 9 top-level Windows views, 15 accounting sections and 8 Settings sections mapped; 1,796 source control occurrences and 822 rendered control observations across 35 states reported | A unique-control census for all production states; complete native desktop Edge behavior |
| Windows Plot/General, light/dark, empty/populated/dense/error | [64-case screenshot matrix](P02_M01_N03_WINDOWS_SCREENSHOT_MATRIX.md) | 64/64 scoped Chromium rendering/retry checks in 480,768,1280,1440 px; synthetic error recovery tested | All legacy/real-user layouts, Edge, OS scaling or non-Chromium rendering |
| Windows expense and search | [Repeat entry](P02_M03_WINDOWS_EXPENSE_REPEAT.md), [search/totals](P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md), [invalid fields](P02_UX05_EXPENSE_VALIDATION.md) | 20 disposable repeated-entry checks, 17 search/total checks; filtered and selected sums independent; invalid writes blocked in 22/22 sampled cases | Real-user volumes and latency, Android native equivalent, all voucher/receipt contexts |
| Windows report and exports | [Browser report reproduction](P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md) | 32/48 scoped Chromium checks PASS; two recurring issues reproduced, simulated PDF/Excel action routing inspected | Actual PDF/XLSX file bytes, print/disk output and server validation on reversed period |
| Android renderer | [Route/environment differentiation](P02_M02_N03_ANDROID_ENVIRONMENTS.md), [native checklist](P02_M02_N04_NATIVE_ACCEPTANCE.md) | 8 dispatchers mapped, 78/78 browser-adapter route checks reported | **All 12 native physical-device cases NOT_RUN**: Android system Back, gestures, TalkBack, camera, pairing/QR, WebView insets, receipt platform lifecycle |
| Windows/Android receipt-viewer | [Hash mismatch](P02_UX06_ANDROID_RECEIPT_PREVIEW.md), [close/reopen](P02_UX06_ANDROID_RECEIPT_CLOSE.md) | 6/6 stale-preview selection failures and 12/30 close/reopen assertion failures in synthetic browser adapter | Physical-phone reproduction, file-system/transport fidelity and integrated fix |
| Proposed *nonproduction* UI | [Owner gallery](OWNER_REVIEW.md), [prototype accessibility](prototypes/quiet-precision-2/workflows/ACCESSIBILITY_CHECKS.md), [zoom/focus](prototypes/quiet-precision-2/workflows/FOCUS_ZOOM_CHECKS.md) | 19 concept views/38 light-dark renders; 56 scoped Chromium layout/contrast cases, sampled text contrast >= 5.27:1 light and >=7.24:1 dark; 28 scoped CSS zoom checks | Production accessibility, browser menu zoom, screen reader or native Android confirmation |

### Independent visual observations

Four GitHub-hosted images were opened and inspected, not inferred from filenames:
1. [Pinned Windows reversed range screenshot](evidence/windows-report-runtime/reversed-range-1280-light.jpg): report dates show a reversed range without inline correction at the visible top of the form. The screenshot does not show the lower PDF control; that behavior comes separately from the recorded DOM test.
2. [Pinned Android receipt close/reopen screenshot](evidence/android-receipt-close/reopen-while-first-pending-392-dark.jpg): active viewer shows **A file is already downloading** after a new selection.
3. [Proposed dark mobile report validation](prototypes/quiet-precision-2/report-states/reversed-range-384-dark.jpg): date-order message and disabled statement actions are visible; prototype only.
4. [Proposed receipt queue](prototypes/quiet-precision-2/receipt-selection/queued-after-reopen-392-light.jpg): selected filename and queued state remain visible; prototype only.

## 2A. Fresh independent 38-screen/metadata reconciliation

The master screen inventory originally lists **38** placeholders (24 Windows + 14 Android), all `TODO`, despite subsequent independent evidence. A new [38-screen evidence crosswalk](P02_38_SCREEN_EVIDENCE_CROSSWALK.csv) links **every original SCR001…SCR038 ID** to the current source/browser evidence and remaining gaps; it does **not** edit OpenCode's master tracker or fabricate a PASS.

- **Windows 24 screens:** 19 were already recorded as browser-rendered/captured in the Codex Windows inventory; one more (SCR008, selected/filtered totals) has independent [17-check browser evidence](P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md). **20/24 have at least some browser evidence**; 3 are entry-point-only (SCR005 multi-line voucher, SCR006 edit, SCR011 unpaid supplier bill) and 1 is source-only (SCR010 shared bill). Browser evidence does not imply each screen's complete workflow/edge-state coverage.
- **Android 14 screens:** **11/14** have a partial browser renderer, empty-state, QR fallback or receipt-viewer test; remaining 3 (sync state, offline stale insights and signed updater) are source/prototype-only. **0/14 native-device screen acceptances** have been established; the [12-case physical-device checklist](P02_M02_N04_NATIVE_ACCEPTANCE.md) remains **12 NOT_RUN**.
- **Screenshot integrity:** [64-case manifest](P02_M01_N03_WINDOWS_SCREENSHOT_MATRIX.md) contains **64/64 PASS** across 2 registers × 4 states × 4 widths × 2 themes; source-manifest verification found **60 distinct PNG SHA-256 values**. Four light/dark generic HTTP-503 error frames are byte-identical between Plot and General at widths 480/768 (4 pairs). Therefore `64 cases` is **not** `64 unique-looking screenshots`; duplication is compatible with a shared generic error UI, not proof of a missing capture.
- **New source audit:** [14 file label + Trial Balance copy audit](P02_SOURCE_ACCESSIBILITY_AND_COPY_AUDIT.md) identifies **14 unassociated adjacent label/control source patterns** (12 fixed IDs, 2 dynamic mapping templates) in 157 inspected patterns, and confirms the exact overbroad Trial Balance help copy. See UX-09 and updated UX-03 below. **No screen-reader runtime test was run for these source findings**.

This crosswalk is a bounded **audit coverage artifact**. It proves where evidence exists and where it does not. It does not convert `TODO` or `BLOCKED_ENV` tasks to `VERIFIED` and cannot replace live phone, Edge or 2–3 novice users.

## 3. Defect register, risk rank and acceptance requirements

**Priority definitions:** P1 = meaningful financial-context/user-workflow ambiguity; address before broad redesign/release if the affected feature is in scope. P2 = accessibility/clarity improvement. All ranks are review judgments, **not measured incident frequency**.

| ID | Platform / confidence | Rank | Verified issue / impact | Minimum acceptance, preserving existing behavior | Source |
| --- | --- | --- | --- | --- | --- |
| **UX-04** | Windows / Chromium **reproduced** | **P1** | 8/8 dirty Browser Back cases left an unsaved New Expense overlay over Registers. No automatic write; an explicit Save could still post to original register from stale context. | Owner agrees Keep Editing/Discard behavior; Back performs zero writes; draft safely retained until decision, route/sheet coordinated; focus returns to a meaningful target. Test Back/Forward/Cancel/Escape and attachments. | [Reproduction](P02_UX04_DIRTY_BACK.md), [proposal](prototypes/quiet-precision-2/dirty-back/README.md) |
| **UX-05** | Windows / Chromium **reproduced** | P2 | 12/12 sampled full-expense invalid Description/Amount/Date cases lacked associated correction text; 22/22 invalid submissions correctly blocked. | Visible field-linked actionable errors, `aria-invalid`, focus and screen-reader feedback; preserve zero invalid writes and parsing. | [Reproduction](P02_UX05_EXPENSE_VALIDATION.md), [proposal](prototypes/quiet-precision-2/expense-validation/README.md) |
| **UX-06a** | Android browser adapter **reproduced**, native unknown | **P1** | After verifying a receipt, selecting a different SHA-invalid receipt leaves previous image in error state (6/6 variants); invalid file itself was rejected. This risks confusing which paper original is being shown. | On new selection clear previous preview and URL; show selected filename, owner/voucher, SHA-error; never display a different file with current-file status. | [Reproduction](P02_UX06_ANDROID_RECEIPT_PREVIEW.md), [proposal](prototypes/quiet-precision-2/receipt-selection/README.md) |
| **UX-06b** | Android browser adapter **reproduced**, native unknown | **P1** | During old download, close/reopen then selecting new receipt returns **A file is already downloading**; previous completion can create detached-viewer image/URL (12 assertion failures across six viewport/theme variants). | Scope async lifecycle to sheet/selection; ignore stale completions or queue newest selection clearly; no detached-image leak; verify Close/reopen and rapid switch. | [Reproduction](P02_UX06_ANDROID_RECEIPT_CLOSE.md), [queue proposal](prototypes/quiet-precision-2/receipt-selection/README.md) |
| **UX-07** | Windows / Chromium **reproduced** | **P1** | Reversed custom From/To range still showed figures and enabled PDF action; 8 responsive/theme variants in 48-check report matrix. Financial report context can mislead. | Block reversed range visibly and accessibly, avoid presenting ambiguous figures, disable PDF/Excel/Print for invalid selection; keep valid empty/open-ended reports and signed arithmetic unchanged. Verify server-side validation separately. | [Reproduction](P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md), [proposal](prototypes/quiet-precision-2/report-states/README.md) |
| **UX-08** | Windows / Chromium **reproduced** | P2 | Switching report Register retained dates but moved keyboard focus to BODY; repeated across tested layouts. | Restore focus to the named Register selector following rerender; preserve date and export scope; test keyboard and assistive-tech semantics. | [Reproduction](P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md), [proposal](prototypes/quiet-precision-2/report-states/README.md) |
| **O-01** | Windows / OpenCode synthetic Chrome **confirmed advisory** | **P1** | Cached `getMeta(false)` returned old `V-FX-3` after server advanced to `V-FX-99`, without a visible stale/last-synced indication. No actual duplicate booking or financial mutation was observed. | Expose cache age/source truthfully where relevant; differentiate offline/stale from current verified data; refresh/invalidate safely. No invented voucher or totals. | [OpenCode M13-N01 evidence](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/docs/opencode-world-class-roadmap-20261124/docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M13/P02-M13-N01.md), [N02](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/docs/opencode-world-class-roadmap-20261124/docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M13/P02-M13-N02.md) |
| **UX-01** | Android / source hypothesis, **NOT reproduced natively** | P2 provisional | System Back from Party Ledger detail may jump to Home instead of parent list. | Native Back/toolbar Back trace, dirty-entry guard and parent route all confirmed with disposable phone. | [Source baseline](P02_SOURCE_BASELINE.md), [native NATIVE-06](P02_M02_N04_NATIVE_ACCEPTANCE.md) |
| **UX-02** | Android / source hypothesis, **NOT reproduced natively** | P2 provisional | Shared modal has semantics but initial/contained/returned accessibility focus not explicitly evidenced. | Physical-device TalkBack, modal title/reading order, focus return and nested sheet lifecycle verified. | [Source baseline](P02_SOURCE_BASELINE.md), [native NATIVE-07](P02_M02_N04_NATIVE_ACCEPTANCE.md) |
| **UX-03** | Windows / **source-confirmed copy risk**, both themes reported rendered; user interpretation not tested | **P1** | Exact help copy says \"Balanced\" means all is well; debit/credit arithmetic equality does not establish completeness or correct classifications. | Clear wording to distinguish mathematical balance from independent accounting review; verify visible help and unchanged financial computation. | [Source evidence](P02_SOURCE_ACCESSIBILITY_AND_COPY_AUDIT.md) |

| **UX-09** | Windows Inventory, Payroll and import mapping / **source-confirmed label-association gap**, accessible-name runtime pending | P2 | 14 adjacent label/control template patterns lack immediate explicit `for` or `aria-label(ledby)`, including 12 fixed-ID fields and two dynamic map templates. They may be visually labeled but not programmatically connected to the label. | Run browser accessibility-tree and screen-reader tests; add semantically associated names without modifying field IDs, accounting values or import mappings. | [Source scan](P02_SOURCE_ACCESSIBILITY_AND_COPY_AUDIT.md) |

**No production fixes were applied or validated by this audit.** Prototype PASS is not regression PASS in the installed app.

### 3A. UX-09 newly executed Chromium accessibility check

[Executed isolated markup accessibility run](evidence/isolated-label-runtime/README.md) used real Chromium 144.0.7559.96 via Playwright/CDP on Linux, with 12 pinned static field excerpts and 2 synthetic dynamic mapping expansions. **Baseline 0/14** intended accessible-name/label associations and **0/14** label-click focus; 12 empty computed names and two placeholder-only names. A comparison with explicit label associations passed **14/14** name/association checks and **14/14** label-click focus checks. [28 case results](evidence/isolated-label-runtime/results.csv) · [Replay harness](evidence/isolated-label-runtime/test_labels.py). This reproduces UX-09 in isolated source markup, not the full running application, native Windows or a screen reader. No production fix applied. Formal P02 task counters remain unchanged.

## 4. Existing positives (scoped, not generalized)

- 64/64 Windows screenshot/recovery matrix checks showed expected register states and no document-level overflow in sampled 480/768/1280/1440 layouts. Browser other than Chromium remains untested.
- 20 disposable repeat-entry checks reported matching saved rows. **Fixture-only timing**: Plot Quick Add median **218 ms**, General Quick Add **227 ms**; Plot Save & New median **711 ms**, General **651 ms**, each over five repeats. These are not cold-start timings or production latency. [Evidence](P02_M03_WINDOWS_EXPENSE_REPEAT.md).
- Search accurately differentiated `Rs 1,200` from `Rs 12,000`, OR terms, filtered sum `Rs 1,000` from selected `Rs 1,200`, and a 300-card compact cap without losing search. 17/17 scoped checks. [Evidence](P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md).
- Invalid expense submissions correctly performed zero financial writes in the 22 sampled cases even though explanatory text needs improvement. Original receipt SHA mismatch was rejected in browser adapter despite stale image UX.
- Safe offline retry, status text and recover/merge duplicate guards are documented in [OpenCode M13-N01](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/docs/opencode-world-class-roadmap-20261124/docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M13/P02-M13-N01.md) and [M13-N03](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/docs/opencode-world-class-roadmap-20261124/docs/WORLD_CLASS_BLUEPRINT/evidence/P02-M13/P02-M13-N03.md). These were synthetic browser inspections, not real incident response.

## 4A. Quantitative performance sub-audit — genuinely measured, limited

An independent recomputation of the existing [20 real synthetic Chromium fixture records](P02_PERFORMANCE_EVIDENCE_SNAPSHOT.md) gives the following **5-run** elapsed p50/p95 (milliseconds, linear interpolation): Plot Quick Add **218/253.8**, General Quick Add **227/318.8**, Plot Save & New **711/757.6**, General Save & New **651/726.8**. The raw 20 sample values and formula are included in the linked evidence. This **does not** satisfy full P02-M14: no cold/warm app startup, whole receipt workflow, real PDF/XLSX byte creation, actual phone sync, production machine benchmark or QuickBooks/Xero novice task timings were sampled. See the [45 blank task trials](FIVE_TASK_USABILITY_TRIALS.csv), still all NOT_RUN.

## 5. Comparable product patterns (public documentation, not live competitive testing)

Reference material rechecked 2026-11-24. Do not claim comparative speed or copy protected visuals.

| Reference | Public workflow idea | Appropriate local UX principle |
| --- | --- | --- |
| [QuickBooks Online expense/bill help](https://quickbooks.intuit.com/learn-support/en-global/help-article/cash-drawer/enter-manage-expenses-quickbooks-online/L1XojuBAW_ROW_en) | Paid expenses and unpaid bills have distinct workflows | Keep owner Date/Description/Amount quick entry while exposing paid/unpaid/source status; do not fabricate settlement |
| [Xero reports browser](https://central.xero.com/0/article/Access-and-browse-reports) | Browse/search/favourite reporting surfaces | Make common report navigation discoverable; preserve register/date scope and existing names until approval |
| [FreshBooks Android receipt help](https://support.freshbooks.com/hc/en-us/articles/115001648987-How-do-I-attach-receipts-to-expenses-on-Android) | Attachment available in entry context; scanning/review is a separate flow | Distinguish selected original and its verified state; provide recoverable failure, not a stale previous preview |
| [Apple tab bar guidance](https://developer.apple.com/design/human-interface-guidelines/tab-bars), [accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility) | Predictable navigation and accessibility checks | Stable destinations, Back precedence, clear focus restore and reduced motion |

The [prior benchmark](P02_BENCHMARK.md) lists comparable source links and sample tasks. No signed-in app comparison, stopwatch comparison against these competitors or assistive-technology benchmark took place.

## 6. Coverage gaps that prevent a full audit PASS

| Blocker | Formal task / impact | What can be safely claimed |
| --- | --- | --- |
| **Physical Android** | Codex `P02-M02-N04 = BLOCKED_ENV`, 12 cases [prepared NOT_RUN](P02_M02_N04_NATIVE_ACCEPTANCE.md) | Browser renderer route/layout evidence only; **cannot** claim Android system Back, TalkBack, camera, native receipt or platform gestures pass |
| **Browser Edge** | Windows Edge process launch failed in previous test environment | Chromium results only, Edge `BLOCKED_ENV` |
| **Performance** | Master `P02-M14-N01...N04` TODO | Fixture repeat-entry medians exist; **no measured startup, page-render, export or sync p50/p95** in a reproducible target environment |
| **Formal coverage ledger** | Master remaining `P02-M13-N04`, `M14..M18` (**21 TODO**), Codex **64 TODO + 1 BLOCKED_ENV** | This report closes independent evidence review, not phase task graph. Do not relabel tasks VERIFIED without each task acceptance |
| **Browser-only report export** | Actual PDF/XLSX generated bytes and server-side reversed-range handling untested in Codex's report harness | Test only route parameters/iframe request, not produced files |
| **Prototype/design freeze** | Codex P03 0/72 VERIFIED, owner proposed-flow decision outstanding | Owner can review prototypes; no approved production implementation |
| **Release and real-books signoff** | Real phone→Windows acceptance, accountant review, approved sign/publish/install not concluded | Separate project gates, never implied by UX audit |

### Remaining master P02 task map

- `P02-M13-N04`: spinner/false success case-by-case audit.
- `P02-M14-N01..N04`: cold/warm startup and task latencies with machine/build/fixture/p50/p95; rank slow paths.
- `P02-M15-N01..N04`: dated public UX benchmark and feature-pattern tradeoffs (research evidence above is **preparatory**, not retroactive test PASS).
- `P02-M16-N01..N04`: severity/frequency/finance-risk matrix with linked screenshots and scoped fixes (draft register above).
- `P02-M17-N01..N04`: owner proposed-flow decision table; record accept/reject; freeze unchanged controls until decisions.
- `P02-M18-N01..N04`: full screen/selector/error/assistive-tech coverage, privacy review, final GO/NO-GO with exact exclusions.
- Codex P02 remains largely TODO due to its strict dependency chain after native `P02-M02-N04`. Dependency repair **must not** bypass actual phone tests. Independent unblocked audits may proceed while native remains BLOCKED_ENV.

## 7. Proposed smallest reversible fix order (NOT yet authorized)

1. **Report validity (UX-07):** clear invalid dates, no misleading figures/actions; server + renderer test.
2. **Receipt provenance/lifecycle (UX-06a/b):** selected-file identity, integrity errors and async cleanup; confirm native device.
3. **Dirty Back (UX-04):** owner selects Keep Editing/Discard behavior; zero auto-posts and safe focus.
4. **Freshness labels (O-01):** stale/cached/verified distinction where metadata is relied upon.
5. **Validation/focus (UX-05/08):** inline field errors and report selector focus.
6. **Native Android hypotheses (UX-01/02) and accounting copy (UX-03):** reproduce first, implement only with approved behavior.

Each implementation requires owner design approval, relevant accounting regression gates, exact source+fixture reproducibility, protected originals and separate OpenCode release review.

## 8. Decision and formal conclusion

**AUDIT EVIDENCE ASSESSMENT = COMPLETE (documentation and risk triage only).**

**FORMAL P02 ACCEPTANCE = NO-GO / INCOMPLETE.** The audit cannot responsibly claim 72/72 until real missing evidence and required device checks exist. Priority defects remain open. The existing app is **not** production UX-validated; P03 design may be reviewed, but P04 actual UI modifications must wait for design approval and relevant integration/release gates.

**Next accountable actions:** OpenCode finishes genuine P02-M13-N04 and M14–M18 *read-only* tasks with test outputs; Codex closes all independently testable P02 tasks in its own ledger and maintains native N04 as BLOCKED_ENV until owner-authorized physical testing. Owner reviews exact UX-04 navigation policy and all proposed behavior before P04. Post confirmed evidence/commits to [Issue #91](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/91).

**Privacy:** all linked captures described as synthetic. This audit did not open live financial books, change account totals, operate on a physical phone, modify application source, merge branches, sign or publish a release.
