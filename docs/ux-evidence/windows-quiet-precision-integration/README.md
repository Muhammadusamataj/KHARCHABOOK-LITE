# Windows Quiet Precision before and after

The **before** screenshots are from the published Windows 2.6.9 source branch at `77676d0`. The **after** screenshots are from `codex/windows-quiet-precision-integration`, which applies the Windows drafts to that baseline. Both apps ran locally on Windows using isolated synthetic Plot and General ledgers. Edge used a 1280 × 800 viewport and the browser's system light and dark settings. These are running application captures through the local browser surface. Native display scaling is tracked separately.

| Screen | Light | Dark |
| --- | --- | --- |
| Dashboard | [Before](before-dashboard-light.png) / [After](after-dashboard-light.png) | [Before](before-dashboard-dark.png) / [After](after-dashboard-dark.png) |
| Register | [Before](before-register-light.png) / [After](after-register-light.png) | [Before](before-register-dark.png) / [After](after-register-dark.png) |
| Add Expense | [Before](before-add-expense-light.png) / [After](after-add-expense-light.png) | [Before](before-add-expense-dark.png) / [After](after-add-expense-dark.png) |
| Entry Preview | [Before](before-entry-preview-light.png) / [After](after-entry-preview-light.png) | [Before](before-entry-preview-dark.png) / [After](after-entry-preview-dark.png) |
| Reports | [Before](before-reports-light.png) / [After](after-reports-light.png) | [Before](before-reports-dark.png) / [After](after-reports-dark.png) |
| Settings | [Before](before-settings-light.png) / [After](after-settings-light.png) | [Before](before-settings-dark.png) / [After](after-settings-dark.png) |
| Needs Attention | [Before](before-needs-attention-light.png) / [After](after-needs-attention-light.png) | [Before](before-needs-attention-dark.png) / [After](after-needs-attention-dark.png) |
| Budget | [Before](before-budget-light.png) / [After](after-budget-light.png) | [Before](before-budget-dark.png) / [After](after-budget-dark.png) |
| Contractor Agreements | [Before](before-contractors-light.png) / [After](after-contractors-light.png) | [Before](before-contractors-dark.png) / [After](after-contractors-dark.png) |
| Construction Schedule | [Before](before-schedule-light.png) / [After](after-schedule-light.png) | [Before](before-schedule-dark.png) / [After](after-schedule-dark.png) |
| Project File and receipts | [Before](before-project-file-light.png) / [After](after-project-file-light.png) | [Before](before-project-file-dark.png) / [After](after-project-file-dark.png) |

The receipt viewer has its own always-dark surface. The matching 1280 × 720 captures use the same synthetic 64 × 64 PNG and register fixture. [Viewer before](before-receipt-viewer.png) · [Viewer after](after-receipt-viewer.png).

To reproduce, launch a separate disposable source server and set `QP_DISPOSABLE=1`, `QP_URL` to its loopback address, `QP_PHASE` to `before` or `after`, `QP_IMAGES` to an empty evidence directory, and `QP_PLAYWRIGHT` to the existing Playwright package directory. Run `node windows/tests/qp_visual_capture.cjs`. Use a fresh disposable database for each phase.
