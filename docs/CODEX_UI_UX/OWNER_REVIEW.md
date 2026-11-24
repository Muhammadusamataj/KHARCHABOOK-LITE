# Quiet Precision 2.0 | Owner review package

**Ready for owner review.** This package records the current proposed UI direction and its tested evidence. The source audit baseline is `93eaff01960aaf100a8b33d3d899e3c8eacf5a22` (Windows 2.7.11). The rendered prototypes use synthetic figures. Approval is pending and the production application is separate from the review HTML.

## Review the designs

[Compact receipt keyboard proposal](prototypes/quiet-precision-2/compact-receipt/README.md) gives each receipt its own named button and returns focus through both viewer layers.

[P02 audit closeout checkpoint](P02_AUDIT_CLOSEOUT.md) links all 72 nano states and the device gate. [Actual report file output](P02_WINDOWS_REPORT_EXPORT_OUTPUT.md) shows UX-07 in PDF and XLSX.

- [Multi-line voucher preview](prototypes/quiet-precision-2/voucher/README.md). Plot and General variants with 16 synthetic Chromium checks and four light/dark captures.
- [Initial desktop and Android Home gallery](prototypes/quiet-precision-2/README.md). Five views and ten light/dark renders.
- [Windows report states](prototypes/quiet-precision-2/report-states/README.md). Compare empty and no-result statements while preserving date period and brought-forward figures. [Pinned report audit](P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md) reproduces reversed-date and register-focus issues. The updated design links date errors to both fields, disables statement actions for reversed ranges and keeps focus on Register after a change.
- [Workflow gallery](prototypes/quiet-precision-2/workflows/README.md). Fourteen views and 28 light/dark renders across the accountant workspace, receipts, reports, registers and Android finance/sync states.
- The galleries link standalone HTML for navigation and theme switching. Financial actions, saves, sync and attachment operations are illustrative in these previews.

## Decisions for the owner

| Decision | Proposal for review | Evidence and acceptance |
| --- | --- | --- |
| Daily entry and registers | Keep Quick Add prominent and Date, Description and Amount easy to reach. Put optional bill details in the full editor. Retain Plot/General register identity and label selected and filtered totals separately. | [Repeat expense journey](P02_M03_WINDOWS_EXPENSE_REPEAT.md) · [Search and totals](P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md). Preserve Save & New, shortcuts, voucher, quantity/rate, receipt actions and source totals. |
| Dirty Browser Back | Choose the intended dirty-editor policy before implementing. Proposal for review is to pause route resolution and offer Keep editing or Discard draft, without posting on Back. | [UX-04 evidence](P02_UX04_DIRTY_BACK.md). Preserve typed values until the user resolves the dialog. On departure, move keyboard focus to a meaningful destination. Test Cancel, Escape, Forward and attachment drafts. |
| Invalid expense feedback | Show concise correction text alongside invalid description, amount and date fields, with the error linked to the input. | [UX-05 evidence](P02_UX05_EXPENSE_VALIDATION.md). Preserve amount parsing and zero invalid writes. Verify keyboard focus and screen-reader announcement in both themes. |
| Accountant and mobile presentation | Show arithmetic balance separately from review status. Keep receipt provenance, settlement amounts, Windows snapshot age, waiting entries and conflict state visible. | [Workflow examples](prototypes/quiet-precision-2/workflows/README.md). Preserve source amounts, report/export meaning, original receipt bytes and Windows sync authority. Android system Back and dialog focus remain device review items. |
| Appearance | Review the proposed light/dark visual hierarchy, optional disclosure groups and compact layouts. Table-density controls remain a provisional option. | [Contrast/reflow](prototypes/quiet-precision-2/workflows/ACCESSIBILITY_CHECKS.md) · [Zoom/focus](prototypes/quiet-precision-2/workflows/FOCUS_ZOOM_CHECKS.md) · [Accessibility tree](prototypes/quiet-precision-2/workflows/SEMANTICS_CHECKS.md). |

Record approval or changes by decision in PR #92. Route behavior, field relocation and optional new controls require a specific decision. An owner review response supplies design direction; the formal P03 gate also requires its upstream evidence.

## Verified audit and release boundaries

| Area | State at review |
| --- | --- |
| P01 financial safety | OpenCode engineering tracker reports **72/72 verified**. Its closure notes keep release `NO_GO`, physical acceptance and independent accountant review separate. [OpenCode closure evidence](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/docs/opencode-world-class-roadmap-20261124/docs/WORLD_CLASS_BLUEPRINT/evidence/P01-M18/P01-M18-N04.md) |
| P02 audit | **7/72 verified**, 64 pending and one `BLOCKED_ENV`. [Codex ledger](TASKS.csv) |
| P03 design | **0/72 formally verified**. Nineteen concept views, 38 light/dark renders and scoped accessibility evidence are available for review. |
| P04 | Pending relevant integrated safety gates, exact design approval and OpenCode integration coordination. |

The Windows inventory includes [24 screen IDs](P02_WINDOWS_INVENTORY.csv) and [64 synthetic register screenshots](P02_M01_N03_WINDOWS_SCREENSHOT_MATRIX.md). The [Android browser-adapter run](P02_M02_N01_ANDROID_ROUTES.md) passed 78 scoped checks. The next formal task is **P02-M02-N04**, which needs an authorized physical Android device for native routes and gestures. The browser results do not establish device behavior. Local Edge remains blocked. UX-01 through UX-03 are provisional; UX-04 and UX-05 are reproduced Chromium findings.

[Continuity and next runnable work](CODEX_AUTOPILOT.md) · [Draft PR #92](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/92) · [Issue #91](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/91)

[Review the new UX-05 interactive correction example](prototypes/quiet-precision-2/expense-validation/README.md). It demonstrates field-linked feedback for Description, Amount and Date and includes 24 browser checks.

[Review the UX-04 Keep editing / Discard draft interaction](prototypes/quiet-precision-2/dirty-back/README.md). The provisional history and focus behavior passed eight browser cases. The final navigation policy remains an owner decision.

[Review the receipt status and viewer proposal](prototypes/quiet-precision-2/receipt-status/README.md). It shows the voucher, owner and source, and separates phone-copy status from a verified Windows original. The [sequential receipt viewer proposal](prototypes/quiet-precision-2/receipt-selection/README.md) clears the previous image at selection and keeps the current filename with the result. [UX-06 browser evidence](P02_UX06_ANDROID_RECEIPT_PREVIEW.md). [Close and reopen during a download](P02_UX06_ANDROID_RECEIPT_CLOSE.md) records the observed recovery issue. The updated receipt viewer proposal queues the next selection and starts it automatically when the previous download finishes.

[Design tool handoff and v0 brief](DESIGN_TOOL_HANDOFF.md) capture the proposed generation and integration workflow for the next design revision.
