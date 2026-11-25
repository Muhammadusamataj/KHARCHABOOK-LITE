# Quiet Precision 2.0 | Initial visual review

**Provisional exploration for owner review.** Five concepts rendered in both themes with synthetic data. Windows frames are 1440 × 900. Android Home is a 392 × 850 browser mockup. The preview HTML is self-contained and has no persistence, sync or accounting integration. P03 acceptance and implementation approval remain open.

## Light

![Windows and Android light concept gallery](images/overview-light.jpg)

## Dark

![Windows and Android dark concept gallery](images/overview-dark.jpg)

| Concept | Light | Dark | What to review |
| --- | --- | --- | --- |
| Windows Dashboard | [Preview](images/dashboard-light.jpg) | [Preview](images/dashboard-dark.jpg) | Quick Add stays visible beside the monthly overview. Review status has its own row. [Current source](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L232) |
| Windows Plot register | [Preview](images/plot-light.jpg) | [Preview](images/plot-dark.jpg) | Excel-style table with date, voucher, description, category, quantity, amount and running balance. Review how filtered totals and register totals are labeled. [Current source](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L429) |
| Windows General register | [Preview](images/general-light.jpg) | [Preview](images/general-dark.jpg) | Same scan and filter patterns with fewer columns. Report and register actions stay in the header. [Current source](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L764) |
| Windows New Expense | [Preview](images/expense-light.jpg) | [Preview](images/expense-dark.jpg) | Date, description and amount stay visible. Voucher, quantity/rate, supplier and payment sit in disclosure groups. Save, Save & New, Cancel, receipt and multi-line voucher remain visible in the concept. Review the proposed grouping and field order. [Current source](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L1066) |
| Android Home | [Preview](images/android-light.jpg) | [Preview](images/android-dark.jpg) | Windows snapshot provenance, last sync and waiting count are visible together. Financial views and registers have separate entry points. [Current source](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/android/src/main.js#L99) |

[Current Windows register captures](../../P02_M01_N03_WINDOWS_SCREENSHOT_MATRIX.md) · [Current Windows Dashboard and expense captures](../../P02_WINDOWS_VISUAL_EVIDENCE.md) · [Download browser prototype](quiet-precision-preview.html)

## Review notes

Use the HTML's theme switch and navigation links to compare Windows concepts. Prototype navigation from General to New Expense and Cancel preserves the register and theme. Save, receipt operations, most tools and Android sync are visual placeholders. Android device behavior and full accessibility remain to be validated.

Chromium rendered all ten frames. The check verified the expected screen, theme, viewport width and absence of JavaScript page errors. The screenshot review checked both themes. These are prototype render results. Existing application code is outside this commit.
