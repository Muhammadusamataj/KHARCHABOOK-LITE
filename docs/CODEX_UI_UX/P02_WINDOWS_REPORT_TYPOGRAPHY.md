# Windows reports | Long labels and large PKR values

**44 PASS, 12 FAIL** across 56 checks. A long mixed English and Urdu register name is clipped in the closed Register selector, including when the report builder is beside the preview on wide screens. The synthetic amounts fit and retained their tabular digits.

## UX-09 · Register source label truncates

Medium severity. Two long register names with the same prefix may be hard to distinguish before export. Use a full wrapping source name near the statement and export controls, while keeping the native selector and its keyboard workflow. Preserve exact register identity, period and export parameters.

1. Open Reports from the pinned Windows renderer using the synthetic register named **Synthetic Plot 08 · Foundation and retaining wall extension — تعمیراتی منصوبہ**.
2. Inspect the closed Register control at the widths below. Its full option value remains in the DOM. At 480 and 1280 px, the rendered control clips the end of the selected value.
3. Compare the three report figures. They show Rs 987,654,321 opening, Rs 24,691,356 expenses and Rs 1,012,345,677 closing. All fit the viewport at every width.

| CSS width | Estimated selected-label area | Measured option text width | Fit in light and dark |
| ---: | ---: | ---: | --- |
| 320 | 211 px | 509 px | FAIL |
| 384 | 275 px | 509 px | FAIL |
| 480 | 371 px | 509 px | FAIL |
| 640 | 531 px | 509 px | PASS |
| 768 | 273 px | 509 px | FAIL |
| 1280 | 306 px | 509 px | FAIL |
| 1440 | 306 px | 509 px | FAIL |

The fit measure uses the selector's computed font and client width minus horizontal padding. Reports title was 29–39 px, the builder heading 20 px, and the selected value 14 px. The figures were 13 px and inherited tabular numerals. An inline DOM probe measured 83 px for ten 1s and ten 8s in both themes. Document horizontal width matched the viewport throughout.

| Component screenshot | Light | Dark |
| --- | --- | --- |
| 480 × 900 viewport | [Image](evidence/windows-report-typography/report-long-label-480-light.jpg) | [Image](evidence/windows-report-typography/report-long-label-480-dark.jpg) |
| 1280 × 900 viewport | [Image](evidence/windows-report-typography/report-long-label-1280-light.jpg) | [Image](evidence/windows-report-typography/report-long-label-1280-dark.jpg) |

Chromium 159.0.8154.6 ran pinned Windows source with intercepted, disposable fixture data and zero external requests. 320/384/640 px exercise narrow effective layout widths. Installed Edge, actual OS magnification and wider screen inventory remain pending. The test narrowed P02-M09-N01 through N04 to this report surface; formal statuses remain TODO. [Pinned report selector and figures](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L1762-L1807) · [Results](evidence/windows-report-typography/results.json) · [Log](evidence/windows-report-typography/results.log) · [Harness](evidence/windows-report-runtime/check.cjs)
