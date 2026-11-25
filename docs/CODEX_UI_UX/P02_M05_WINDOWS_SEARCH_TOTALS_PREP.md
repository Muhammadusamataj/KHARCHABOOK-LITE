# Windows register search and totals | P02-M05 preparation

**17/17 Chromium checks passed** in a fresh loopback fixture on Windows 2.7.11 at source `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`. Cases cover Plot and General. Desktop was 1280 × 800 light. The compact Plot case was 480 × 800 dark. Formal P02-M05 acceptance remains sequenced behind P02-M04.

| Check | Expected and observed |
| --- | --- |
| Exact formatted amount | `Rs 1,200` matched Cement delivery (Rs 1,200), with Rs 12,000 Steel delivery excluded, in both registers. |
| Date and OR | `17/11/2026` returned Cement delivery. `cement, paper` returned three exact descriptions in both registers. Inclusive date range 18–19 November reduced the OR result to two. |
| Selected versus filtered | Filter `cement` matched one Rs 1,200 expense and one Rs 200 adjustment. Single-cell selection showed Rs 1,200 and moved focus to its register row. The separate filtered footer stayed at Rs 1,000 in both registers. |
| Keyboard | Ctrl+A selected both matches and displayed the signed sum Rs 1,000. Escape cleared the selection while preserving the same filter total. |
| Compact Plot cap | The 310-row fixture initially rendered 300 cards. `Dense sample 001` was absent from those cards. Search returned it as the sole result. |
| Read-only controls | API snapshots of all 310 Plot rows and all four General rows matched before and after the browser actions. |

[Case log](evidence/windows-search-totals/results.json) · [Standalone harness](evidence/windows-search-totals/check.cjs) · [Screenshots](evidence/windows-search-totals/windows-search-totals.jpg)

![Synthetic Plot and General selection and compact search](evidence/windows-search-totals/windows-search-totals.jpg)

Selectors and implementation anchors include `#q`, `#from`, `#to`, `#tfoot`, `#mlist` and `#selbar`. Search parsing and footer scope are in `windows/static/app.js:704,749,790`. Selection and keyboard behavior are in `windows/static/analysis.js:65,132,160`. Visual contrast, clipboard, native interaction and the desktop 1,500-row threshold require separate evidence.
