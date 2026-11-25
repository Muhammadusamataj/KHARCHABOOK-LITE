# P02-M14 — Available real timing evidence vs missing performance gates

**Assessment date:** 2026-11-24 PKT · **Status:** P02-M14 technical *partial* evidence, **not** formal nano verification. **Pinned source:** `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`.

## Recalculated from original 20 timestamped synthetic Chromium trials

Independently fetched and recalculated raw `actual.elapsedMs` values from [evidence/windows-expense-journey/repeat-results.json](evidence/windows-expense-journey/repeat-results.json). Five records for each operation; all were marked PASS by the original runner. Percentile formula here is **linear interpolation on sorted values with position `(n-1) × p`**, not a production latency SLA. All timings include test harness and fixture overhead.

| Operation | Individual elapsed milliseconds (5 runs, original order) | Min | p50 | p95 (interpolated) | Max | Correctness scope |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Plot Quick Add (Enter) | 173, 241, 218, 198, 257 | 173 | **218** | **253.8** | 257 | An expense with exact date/amount stored to correct synthetic Plot register, no receipt |
| Plot Save & New | 766, 706, 711, 724, 563 | 563 | **711** | **757.6** | 766 | Stored row, editor remains open with reset description/amount and retained date |
| General Quick Add (Enter) | 278, 202, 205, 329, 227 | 202 | **227** | **318.8** | 329 | Exact synthetic General register entry, no receipt |
| General Save & New | 651, 722, 728, 604, 617 | 604 | **651** | **726.8** | 728 | Stored row, next-entry focus/date retained |

**What these are NOT:** time from dashboard to finding Save, full expense **with receipt**, cold/warm application startup, installed desktop responsiveness, page render, search task, PDF bytes/export/download, phone sync, another product's performance, or timings measured on first-time human participants. With n=5, p95 is especially sensitive to one observation; the raw samples are the primary evidence.

## Completion gap table (strict master P02-M14 acceptance)

| Task | Current proof | What still must be run |
| --- | --- | --- |
| `P02-M14-N01` cold/warm startup and page render | No comparable startup sample in this source bundle | Exact app/build, repeatable disposable fixture, first and warm app loads, rendered/interactive milestones, recorded browser/device setup |
| `P02-M14-N02` save/search/export/sync stages | **Partial save-stage sample above only** | User-level save with attachment, search, correct PDF/XLSX creation+download, Android-to-authoritative-desktop sync, each with verified outcomes |
| `P02-M14-N03` machine/version/fixture/p50/p95 | Source SHA, Chromium browser and synthetic fixture known; derived p50/p95 for four save variants | Actual machine CPU/RAM/OS, network, build IDs, sample count policy, complete 5-task timing windows and logs, published raw distribution |
| `P02-M14-N04` slow paths without invented world ranking | No comparable cross-app task trials | Rank observed task bottlenecks from matched trials; avoid claiming globally fastest or unfair No.1 metrics |

## Results to owner

There is **no legitimate measured QuickBooks/Xero click/time comparison** yet and no novice user has completed the defined [5-task usability benchmark](FIVE_TASK_USABILITY_BENCHMARK.md). Its [45 trial rows](FIVE_TASK_USABILITY_TRIALS.csv) remain NOT_RUN. Do not compare the 218 ms fixture submit latency with a competitor's full task end-to-end time.

**Gate:** P02-M14 stays open until the missing measurements actually execute. This analysis added source-backed percentile calculations, not new app execution. No production code/data, signing, phone/ADB or release actions were performed.
