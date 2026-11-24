# Windows expense journey | Repeatability sample

Independent preparatory evidence for P02-M03-N01 through N04. The formal Android native prerequisite P02-M02-N04 remains BLOCKED_ENV.

Source `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`. Chromium 159, Windows, 1280 × 800. Twenty checks exited 0 with ten fresh disposable registers (five Plot, five General). Each fixture ran Quick Add with Enter, real sidebar navigation, then Save & New. Each submit produced one matching synthetic expense. No attachments or sync actions were exercised.

| Lane | Controls and outcome | Submit to verified row, min / median / max |
| --- | --- | --- |
| plot-quick-add-keyboard | 0 dialogs; register, date, description, amount; Enter | 173 / 218 / 257 ms |
| plot-save-and-new | 1 dialog; date, description, amount; Save & New resets description and amount, retains date, restores description focus | 563 / 711 / 766 ms |
| general-quick-add-keyboard | 0 dialogs; register, date, description, amount; Enter | 202 / 227 / 329 ms |
| general-save-and-new | 1 dialog; date, description, amount; Save & New resets description and amount, retains date, restores description focus | 604 / 651 / 728 ms |

Quick Add used Rs 475 and Save & New Rs 640. Both saved the explicit date 17 Nov 2026. The next editor inherited the date across in-app navigation. An early harness assertion tried a full document reload and observed the date reverting to the default. Source keeps the last date in session state (`windows/static/app.js:1021`), so the repeated acceptance sample explicitly checks the actual in-app path. Timings include runner and fixture read overhead, and do not represent production latency.

[Harness](evidence/windows-expense-journey/repeat.cjs) · [20 test records](evidence/windows-expense-journey/repeat-results.json)
