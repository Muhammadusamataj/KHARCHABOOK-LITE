# Windows register statements | Empty and no-result states

Provisional Quiet Precision 2.0 report builder preview. Open the [interactive HTML](index.html). Select December on Plot 08 to see a period without entries. Switch to General while retaining December to see an empty register with an opening amount.

| Synthetic state | Viewport | Light | Dark |
| --- | --- | --- | --- |
| November Plot statement with rows and an adjustment | 1280 × 900 | [Screenshot](populated-1280-light.jpg) | [Screenshot](populated-1280-dark.jpg) |
| December Plot statement, with earlier activity | 480 × 900 | [Screenshot](no-results-480-light.jpg) | [Screenshot](no-results-480-dark.jpg) |
| Empty General register with an opening amount | 480 × 900 | [Screenshot](empty-register-480-light.jpg) | [Screenshot](empty-register-480-dark.jpg) |

## Design and source mapping

Keep the selected register and dates next to the statement figures. A period with zero matching entries can have a nonzero brought-forward and closing total. Keep the amount, count and statement date range visible in both no-result states. Offer **Show all dates** for a filtered period and return focus to Period. Invalid custom dates get their own message and temporarily hide the figures. December is a synthetic preset for demonstrating the state.

The pinned product uses `#rpLedger`, `#rpPeriod`, `#rpFrom`, `#rpTo` and `#rpFigs`. It adds signed earlier rows to opening to show brought forward, then adds signed in-period rows for closing. The proposal mirrors that rule with fixed mock data. Preserve report modes, PDFs, Excel exports and original formats when integrating. These controls and file output are outside this prototype's scope. [Pinned report source and formulas](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L1750-L1817)

## Verification

**40/40 Chromium checks passed** across 480, 768, 1280 and 1440 px, light and dark. Cases covered the signed adjustment, two kinds of empty results, nonzero opening figures, retained period across register changes, keyboard reset and focus return, invalid dates, inclusive custom dates, status messages, and document overflow. No external requests occurred.

| Synthetic example | Brought forward or opening | In-period expenses | Closing |
| --- | ---: | ---: | ---: |
| Plot, November | Rs 62,800 | Rs 43,500 | Rs 106,300 |
| Plot, December | Rs 106,300 | Rs 0 | Rs 106,300 |
| General, December | Rs 12,000 | Rs 0 | Rs 12,000 |

[Per-case results](results.json) · [Playwright harness](check.cjs). This design is preparatory evidence. P03-M09-N03 remains TODO, and approved changes will require the existing production gates.

[Current Windows renderer evidence](../../../P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md) confirms the valid-period figures and records UX-07 validation and UX-08 keyboard focus findings. The PDF/Excel request wiring passed using intercepted routes.
