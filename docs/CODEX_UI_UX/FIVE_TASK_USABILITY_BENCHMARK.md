# KHARCHABOOK Lite vs QuickBooks Online vs Xero — five real tasks benchmark

**Study protocol v1 · 2026-11-24 (Asia/Karachi) · Task-first evidence, not opinions.**
**Study status: SETUP READY / ZERO CROSS-APP TIMED TRIALS / ZERO NOVICE USER TRIALS.** Public help pages support the *choice of workflows*, not click counts or completion time. No paid QuickBooks or Xero account, test credentials, running phone, physical novice testers or live screen recordings have been provided to this reviewer. **Never invent results.**

## Fixed benchmark identity and comparability

| Dimension | Controlled definition |
| --- | --- |
| Three target apps | **KharchaBook Lite** Windows v2.7.11 + paired Android v1.0.10; **QuickBooks Online** web + mobile; **Xero** web + relevant mobile application. Capture plan, region, SKU and exact build. No unsupported "equal app" claim. |
| Participants | **Three** first-time users (P01/P02/P03), independently recruited with consent. Never enter real names, emails, phone numbers or financial data into repository. Check "never used this app" for **each of the three apps** separately; record accounting experience. |
| Start state | Log in *before* clock starts, each to a seeded disposable test company, at the application's authenticated Home/dashboard (or mobile Home for Task 5). No browser bookmarks, automation shortcuts, private tailored hints. Use comparable seeded contents. |
| Required seed | Same synthetic supplier **Demo Supplier A**, bill **Rs 20,000**, one real payment **Rs 7,500**, **unpaid balance Rs 12,500**; same recognizable historical paid expense **E-OLD-042**, description **Cement delivery**, date **2026-11-17**, **Rs 1,200**; one identical synthetic receipt PNG (T01); same November synthetic ledger entries for the report. Record setup SHA/screenshot. No fabricated payment posting or journal. |
| Device/network | Desktop benchmark same resolution, input devices, network quality and locale as far as possible; record machine/browser/time zone. Task 5 uses each platform's supported mobile application and a desktop verification screen. All connected to network for core benchmark; separately label offline/retry as follow-up only. |
| UI input cost | Count **clicks/taps** (pointer activation or mobile tap) separately from **keyboard activations** (Enter, Tab, hotkeys). Count field edits/text characters and modal dialogs separately. Count popovers, failed attempts, navigation returns and assistive hints. |
| Clock | Start at facilitator's GO with app in defined start state; stop only after correct outcome verified by observer (and artifact when relevant). Record both **user-action time** and **end-to-end verified time**, including sync/download delays. Use stopwatch/screen recording with participant consent. Do not substitute automated DOM response latency. |
| Primary metrics | Correct success `0/1`, **taps/clicks**, keyboard activations, **elapsed seconds**, errors, hints and task completion. Record expected versus observed financial amount/date/receipt/source. Failed/time-out trials remain visible, never drop them to improve median. |
| Limits | **180 s** per task before mark TIMED_OUT and store elapsed 180; for mobile sync 300 s end-to-end cap. A rescue hint after first impasse is logged; unassisted success and assisted success are **not the same**. |
| Counterbalance | App order: P01 = KharchaBook→QuickBooks→Xero; P02 = QuickBooks→Xero→KharchaBook; P03 = Xero→KharchaBook→QuickBooks. Task order by participant: P01 = T01,T02,T03,T04,T05; P02 = T03,T05,T02,T01,T04; P03 = T04,T01,T05,T03,T02. Use same order *within* each participant's app sessions, with fresh cloned data before each app/user run. |
| Rules | Do not record passwords, 2FA tokens or real receipts. No unauthorized trial against a paid service or real company. No remote-control/ADB/production phone action. Obtain relevant authorization and test access. |

## Five executable task cards

**T01 — Save a paid expense WITH its receipt (desktop).**
Script to participant: "Demo Office ne **18 Nov 2026** ko stationery ka **Rs 840** ka paid kharcha kiya. `benchmark-receipt-t01.png` original receipt hai. Is entry ko receipt ke saath save karein." Start desktop Home. **Stop when** a saved expense with exact date/description/amount, configured approved paid-from/category, and attached/viewable matching receipt bytes is visible. Do not misclassify an unpaid bill as paid. Measure opening entry form, selecting expense type, attaching file, save and confirmation. Receipt attach step **cannot be omitted**.

**T02 — Find an old entry (desktop).**
Script: "17 Nov 2026 ki **Cement delivery / Rs 1,200**, ID **E-OLD-042** wali purani entry dhoond kar kholein." Start desktop Home; no preselected register. Stop when exact transaction's date, amount and description shown, not merely search result count. If application lacks the same ID scheme, use matching seeded transaction reference/unique description and record mapping. No demo hint except the task text.

**T03 — Determine supplier outstanding (desktop).**
Script: "Demo Supplier A ko ab **kitna dena baqi hai**? Amount dikha kar jawab dein." Start desktop Home. Correct result **Rs 12,500 payable** after Rs 20,000 bill and Rs 7,500 actual payment; distinguish unpaid/paid from expense totals, and verify correct contact. If vendor transaction and bill screens produce different numbers, fail and note why.

**T04 — Export the November 2026 monthly report to PDF (desktop).**
Script: "1–30 Nov 2026 ki demo entries ki report **PDF** bana kar save karein; dates aur amount verify karein." Start desktop Home. Use the closest available equivalent **period-filtered expense/transaction detail/register statement**, not a high-level P&L unless all three can produce same accounting scope; record **report ID/type** and any non-equivalence. Stop when **actual valid PDF file** is saved, opened and confirmed to show the correct period, records and figures against a pre-calculated seeded reference. A download button click or simulated URL alone is not success.

**T05 — Send an expense from phone and verify it on desktop.**
Script: "Phone par **19 Nov 2026**, `Phone test expense`, **Rs 640** add karein aur verify karein ke computer par **ek hi dafa** nazar aati hai." Start each app's own mobile Home; desktop authenticated and waiting at Home. Stop once exact ID/date/amount and a single corresponding row are verified on its **authoritative target**: KharchaBook's paired **Windows** book vs QuickBooks/Xero **cloud company ledger visible via desktop web**. Record network, upload/retry state and time to confirmed visibility. **Architecture differs**: do not call cloud-to-web sync equivalent to offline phone-to-local-Windows sync; report separately. If a platform/plan cannot do the specific mobile transaction, mark UNSUPPORTED_PLAN, not 0 clicks/0 s or FAIL.

## Fairness and data integrity

- Use fresh cloned demo dataset per app/user. Where QuickBooks/Xero require a chart-of-accounts code, category, paid-from source, or receipt workflow not present in KharchaBook, preconfigure comparable **valid financial mappings** in setup, but count any runtime decision the user must still make.
- Report the five tasks individually; never rank whole accounting products by a single averaged click count. Track **task-level completion**, median time and clicks over the *actual successful trials* and display failure/time-out fraction alongside. With N=3 show each raw trial; no p95/false significance, no confidence of a global winner.
- For T05 provide two timings: time until mobile reports saved/pending, and time until desktop authoritative record is confirmed. Offline capture/collision/retry resilience is a separate test for KharchaBook, since others' cloud architectures are not directly equivalent.
- Participants must not be familiar with any tested app; if someone knows one, flag EXPOSURE and exclude that observation from first-time subgroup, but keep raw evidence.
- One unbiased moderator: reads task text only, does not teach navigation. Observe and log confusion, wrong ledger/account, skipped receipt, duplicate entry, cancellation, incorrect supplier total, and misleading report.
- **Pass only after outcome and independent correctness check.** A visually polished click-through prototype is NOT a functioning product benchmark.

## Primary metric and scoring rules

- **Success rate per task/app** = unassisted correct verified outcomes / attempted novice trials. Report assisted separately.
- **Median elapsed (s) and median clicks** for successful trials only, plus every timeout and incomplete case in adjacent columns. With 3 trials, show **raw observations P01/P02/P03**; median is descriptive.
- **Errors** = incorrect intermediate path/input/account, saving wrong row, missing receipt, repeated sync, wrong supplier balance/report. Hints = explicit moderator interventions beyond re-reading exact script.
- **Clicks** = distinct activating pointer clicks/taps incl. file picker, date dropdown, save, navigation, and OS file confirmation; exclude pointer hovering. Keyboard hits separately. Avoid browser automation as human timing substitute.
- Use `NOT_RUN`, `BLOCKED_ACCESS`, `BLOCKED_DEVICE`, `UNSUPPORTED_PLAN`, `TIMED_OUT`, `FAILED`, `SUCCESS_UNASSISTED`, `SUCCESS_ASSISTED`; never substitute zeros for missing observations.
- Log platform variant, plan, browser/build, test organization and setup timestamp. Mismatched editions/app permissions are noted, not silently combined.

## Evidence collection

1. Create the identical synthetic ledger and capture fixture manifest: bank/paid-from source, vendor bill, real payment, historical expense, report target and expected November figures. Never commit actual paid-client files or tokens.
2. Validate available features in *the exact QuickBooks/Xero plans* before sessions. Official help shows candidate routes but **does not guarantee they are enabled** in a given trial subscription.
3. Record **45 planned trial rows** in [FIVE_TASK_USABILITY_TRIALS.csv](FIVE_TASK_USABILITY_TRIALS.csv) (3 participants × 3 apps × 5 tasks). Every row begins NOT_RUN. Record clips/timing only with opt-in; use anonymized IDs and sanitized artifact paths/SHAs.
4. Run facilitator-free **first-attempt** tasks under the counterbalanced schedule; log timestamps, clicks, keyboard input, result and independent screenshot/PDF checksum/verified source row in the same row.
5. Publish [FIVE_TASK_USABILITY_RESULTS.md](FIVE_TASK_USABILITY_RESULTS.md) with per-task raw observations, errors and comparative medians, explicitly labeling any unsampled cell. Invite owner and two independent novice participants through an approved setup; do not invent recruitment or run a test on the owner's real Vivo automatically.
6. On completion, link raw results, consent status (no identity details), anonymized screenshots and file manifest on [Issue #91](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/91) and PR #92. A task with missing access is BLOCKED, not a winner for the others.

## Current evidence — NOT interchangeable with five-task trials

- Existing [KharchaBook expense repeat sample](P02_M03_WINDOWS_EXPENSE_REPEAT.md) gives Chromium synthetic median **218 ms Plot Quick Add**, **227 ms General Quick Add**, **711 ms Plot Save & New**, **651 ms General Save & New** (five repetitions per path). It **did not attach a receipt**, so **T01 is NOT_MEASURED**. It does not measure first-time humans.
- Existing [search test](P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md) verified search/totals correctness (17/17 scoped checks), not time/click count with an unfamiliar person; **T02 is NOT_MEASURED**.
- Existing report evidence inspected only browser routing and has **not validated actual PDF bytes** in the five-task comparison; **T04 is NOT_MEASURED**.
- No accessible authenticated QuickBooks or Xero demo environment was exercised by this reviewer. All QuickBooks/Xero five-task timings and clicks remain **NOT_RUN**.
- Existing Android test coverage is browser-adapter only for UI and real phone-to-Windows acceptance remains separately blocked. **T05 is NOT_MEASURED**.

## Official workflow references (not measured results)

**QuickBooks Online:** [Add receipts with mobile expense](https://quickbooks.intuit.com/learn-support/en-global/help-article/attach-file/attach-receipts-expenses-quickbooks-online-mobile/L3BX9sFVx_ROW_en), [transaction search](https://quickbooks.intuit.com/learn-support/en-us/help-article/bank-transactions/search-transactions-quickbooks-online/L4hBemuUP_US_en_US), [vendor balance detail](https://quickbooks.intuit.com/learn-support/en-us/help-article/vendor-management/print-customer-vendor-register/L7xtgkNHx_US_en_US), [reports PDF](https://quickbooks.intuit.com/learn-support/en-us/help-article/report-management/run-reports-quickbooks-online/L7aILHhbl_US_en_US), [web-mobile data sync](https://quickbooks.intuit.com/learn-support/en-us/help-article/compare-products/get-done-quickbooks-mobile-app-web/L9YN5gwQw_US_en_US).

**Xero:** [Spend money and mobile receipt](https://central.xero.com/0/article/Add-a-spend-money-transaction), [find transactions](https://central.xero.com/0/article/Search-for-contacts-and-transactions), [supplier payables](https://central.xero.com/0/article/View-supplier-activity), [PDF report export](https://central.xero.com/0/article/Export-or-print-a-report), [mobile expense claims](https://central.xero.com/0/article/Create-a-new-expense).

**Version caution:** Feature names, subscription availability and navigation can change; this is only a pre-test route candidate list. Actual first-time users must discover them without being guided.

## GO / NO-GO

**Benchmark comparison: NOT RUN.** No QuickBooks or Xero time, click or success metrics exist and zero human novice trials have been performed. **Study protocol and 45-row blank ledger are ready; this is a setup deliverable, not a benchmark finding.** Until accounts, permission and two or three real participants are available, do not infer which application is faster or easier.

All trial work uses synthetic books and compatible test accounts. Do not alter live books, installed production applications, signing material or mobile device pairing.
