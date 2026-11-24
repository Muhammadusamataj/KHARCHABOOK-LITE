# Windows register statements | Period validation and keyboard focus

Provisional Quiet Precision 2.0 report builder. Open the [interactive HTML](index.html) and choose Plot 08. December has no entries and keeps the prior balance. General has no entries and keeps its opening amount. Choose **Custom dates** to try a reversed range or leave one date blank to use an open-ended range.

| Synthetic state | Viewport | Light | Dark |
| --- | --- | --- | --- |
| Populated November Plot statement | 1280 × 900 | [Screenshot](populated-1280-light.jpg) | [Screenshot](populated-1280-dark.jpg) |
| December Plot statement with zero entries | 480 × 900 | [Screenshot](no-results-480-light.jpg) | [Screenshot](no-results-480-dark.jpg) |
| Empty General register with an opening amount | 480 × 900 | [Screenshot](empty-register-480-light.jpg) | [Screenshot](empty-register-480-dark.jpg) |
| Reversed dates and disabled statement actions | 384 × 900 | [Screenshot](reversed-range-384-light.jpg) | [Screenshot](reversed-range-384-dark.jpg) |
| Reversed dates and disabled statement actions | 1280 × 900 | [Screenshot](reversed-range-1280-light.jpg) | [Screenshot](reversed-range-1280-dark.jpg) |
| Open-ended From date and enabled statement actions | 384 × 900 | [Screenshot](open-ended-from-384-light.jpg) | [Screenshot](open-ended-from-384-dark.jpg) |

## Design

- **Reversed range.** Link the date-order message to From and To. Hide provisional figures and disable Download PDF, Excel and Open & Print until the dates are corrected.
- **Valid period.** Keep signed brought-forward, expenses and closing figures visible, including valid zero-entry periods. From-only, To-only and both blank retain the source's open-ended semantics. December is a preset for this fixture.
- **Keyboard.** Keep focus on Register when the source changes and preserve the period. **Show all dates** resets the period for a zero-entry filter and focuses Period.
- **Compact controls.** Stack Register and Period at 460 px and below so the selected values are visibly legible.

The actions show a local preview message with the file action, register and period. Financial figures and export responses are synthetic. [Pinned report source](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L1729-L1825) · [UX-07 and UX-08 current renderer evidence](../../../P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md)

## Evidence

**126/126 Chromium checks passed.** Nine scenarios ran across light and dark at 320, 384, 480, 640, 768, 1280 and 1440 px. Verified date-linked error feedback, disabled and restored actions, keyboard focus, signed totals, inclusive and open-ended bounds, no document overflow, and fit of selected option text. The 320/384/640 px cases are reflow checks for narrow effective CSS widths. Browser zoom and assistive-technology speech remain separate acceptance work. [Per-case results](results.json) · [Playwright harness](check.cjs)

Formal P03 statuses remain TODO. Owner approval and production integration gates still apply. Existing report modes, PDF/Excel file formats and signed arithmetic remain product acceptance requirements.
