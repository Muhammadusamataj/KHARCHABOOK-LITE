# Five-task usability benchmark — ACTUAL results log

**Status: NOT RUN.** This table intentionally has zero invented click counts, times, task completions or novice feedback. Its 45 trial slots exist in [FIVE_TASK_USABILITY_TRIALS.csv](FIVE_TASK_USABILITY_TRIALS.csv). See [measurement protocol](FIVE_TASK_USABILITY_BENCHMARK.md) for identical synthetic tasks, counterbalanced design, stop/clock rules, outcome verification and official documentation.

## Comparisons by task (three untrained users per app)

| Task | Application | Actual novice success | Median clicks/taps | Median elapsed sec (verified) | Error/hint tally | Benchmark state |
| --- | --- | --- | --- | --- | --- | --- |
| T01 — Paid expense + original receipt | KharchaBook Lite | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T01 — Paid expense + original receipt | QuickBooks Online | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T01 — Paid expense + original receipt | Xero | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T02 — Find historical E-OLD-042 transaction | KharchaBook Lite | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T02 — Find historical E-OLD-042 transaction | QuickBooks Online | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T02 — Find historical E-OLD-042 transaction | Xero | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T03 — Supplier Demo Supplier A balance Rs 12,500 | KharchaBook Lite | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T03 — Supplier Demo Supplier A balance Rs 12,500 | QuickBooks Online | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T03 — Supplier Demo Supplier A balance Rs 12,500 | Xero | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T04 — Nov 2026 correct statement PDF file | KharchaBook Lite | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T04 — Nov 2026 correct statement PDF file | QuickBooks Online | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T04 — Nov 2026 correct statement PDF file | Xero | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T05 — Phone entry -> one verified authoritative desktop row | KharchaBook Lite | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T05 — Phone entry -> one verified authoritative desktop row | QuickBooks Online | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |
| T05 — Phone entry -> one verified authoritative desktop row | Xero | NOT_RUN / 3 | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | NOT_RUN |

## Scope, environment and availability gates

| Gate | State | What is required before measurement |
| --- | --- | --- |
| QuickBooks Online signed-in test company | ACCESS_UNVERIFIED | Approved demo company, exact plan/region, seeded synthetic bill/payment/expense/receipt and access to its mobile app |
| Xero signed-in test organisation | ACCESS_UNVERIFIED | Approved demo organisation, exact plan/region, seeded synthetic bill/payment/expense/receipt and supported mobile app |
| KharchaBook disposable Windows + Android | NOT_RUN_THIS_BENCHMARK | Isolated Windows data and separately authorized disposable mobile profile; never reset/re-pair production phone |
| Three first-time participants | NOT_RECRUITED | Obtain their opt-in and check prior product exposure; no names/PII posted to GitHub |
| Same month/report financial outcome | SETUP_REQUIRED | Confirm comparator report fields and PDF arithmetic on same synthetic data; log non-equivalent report scope |
| Task 5 authority mismatch | EXPLICITLY_DIFFERENT | Record KharchaBook mobile→local Windows and QuickBooks/Xero mobile→cloud→desktop separately, not as identical offline mechanisms |

## Only older scoped KharchaBook evidence; excluded from results above

- [Repeat-entry test](P02_M03_WINDOWS_EXPENSE_REPEAT.md): five repeats each per path in disposable Chromium; Plot Quick Add 218 ms median and General Quick Add 227 ms median, but **no receipt** was attached. Not T01 and not a novice task.
- [Search/totals](P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md): 17/17 correctness checks, with **no real-user clicks/time**. Not T02.
- [Windows report browser audit](P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md): simulated export route only; **no actual PDF downloaded** in the study. Not T04.
- Native Android Task 5 acceptance remains a separate physical-device gate. No phone-to-desktop T05 benchmark trial was run.

## Fill method after each trial

Record one row in the CSV with participant/app/task, tested build, source fixture, actual clock timestamps, clicks/taps, keyboard activations, verified elapsed, errors, moderator hints, status and approved anonymized evidence link. Compute task-app medians from SUCCESS_UNASSISTED outcomes, but show all failed, assisted, blocked and timed-out raw rows. If only 2 users participate, report N=2 (not N=3). Never call any app 'fastest' unless the recorded, matched outcome metrics support it, and never generalize beyond these samples.

## Approval boundary

This is a **measurement framework and transparent incomplete scorecard**. Neither QuickBooks nor Xero account was operated, no volunteers were contacted, and no timed cross-app study or mobile acceptance was run. No UI code, financial records or releases were changed.
