# Windows report period and export routing | Browser evidence

The pinned Windows renderer passed valid-period figures and export routing. Two review findings reproduced in every tested layout.

| Finding | Severity and impact | Expected and actual | Source |
| --- | --- | --- | --- |
| UX-07 · Reversed custom dates | Medium. A contradictory date range looks like a valid zero-entry statement and leaves Download PDF available. | Expect a clear date-order error, hidden provisional figures and unavailable export until corrected. The app showed Rs 106,300 brought forward, Rs 0 expenses and Rs 106,300 closing, with Download PDF enabled. | [Date and export handlers](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L1790-L1825) |
| UX-08 · Register change drops keyboard focus | Medium. Keyboard users lose their position while switching register statements. | Expect focus on Register after rerender. The custom dates were retained and focus moved to BODY. | [Report rerender](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L188-L204) · [Register change handler](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L1810-L1814) |

## Reproduction

1. Open Reports in the Synthetic Plot register, select Custom and set From to 1 Dec 2026, To to 31 Dec 2026. `#rpFigs` correctly shows Expenses (0) with the nonzero brought-forward and closing total.
2. Set To to 30 Nov 2026. Inspect `#rpFrom`, `#rpTo`, `#rpFigs` and `#rpPdf`. The reversed range leaves figures visible and PDF enabled.
3. Restore To to 31 Dec 2026 and focus `#rpLedger`. Select Synthetic General. Check that period and date values persist, then inspect `document.activeElement`.

## Results

**32 PASS and 16 FAIL across 48 Chromium checks.** Widths were 480, 768, 1280 and 1440 px at 900 px height, each in light and dark. The 22 local static files matched the pinned Git blobs at `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`. The fixture exposed two read-only synthetic registers and intercepted requests. The valid PDF and Excel controls sent the expected register and dates to the simulated save handler. Open & Print targeted the inline PDF URL. The integrated inline iframe made its expected request at 1280/1440 and was inactive at 480/768.

Actual PDF generation, XLSX bytes, downloads on disk, printing, server handling of reversed dates and Edge acceptance were outside this browser test. No real service or financial data was accessed.

| Evidence | Light | Dark |
| --- | --- | --- |
| Zero-entry valid period, 480 × 900 | [Screenshot](evidence/windows-report-runtime/zero-entry-period-480-light.jpg) | [Screenshot](evidence/windows-report-runtime/zero-entry-period-480-dark.jpg) |
| Reversed dates, 1280 × 900 | [Screenshot](evidence/windows-report-runtime/reversed-range-1280-light.jpg) | [Screenshot](evidence/windows-report-runtime/reversed-range-1280-dark.jpg) |

[Expected and actual results](evidence/windows-report-runtime/results.json) · [Run log](evidence/windows-report-runtime/results.log) · [Runner](evidence/windows-report-runtime/check.cjs). Set `QP_PLAYWRIGHT` and pass the pinned `windows/static` directory and output directory. Exit 1 reports the sixteen failed acceptance checks.

## Review

Propose linked date-order validation and a consistent inactive state for export and summary while the custom period is reversed. Restore focus to the named Register field after the report rerenders. Preserve the signed arithmetic, valid zero-entry periods, supported open-ended dates, export parameters and formats. P02-M12-N01 and P03-M09-N03 remain TODO under their formal dependencies. [Provisional statement design](prototypes/quiet-precision-2/report-states/README.md)

The linked report design now demonstrates disabling the three statement actions for reversed dates, preserving valid open-ended ranges and retaining Register focus. These are prototype behaviors with synthetic data.

[Application output follow-up](P02_WINDOWS_REPORT_EXPORT_OUTPUT.md) verifies actual PDF and XLSX bytes and reproduces reversed-period acceptance in both formats.
