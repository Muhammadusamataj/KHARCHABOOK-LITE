# KB-22 — Material Rate Basis & Amount Safety

Development targets are Windows 2.6.6 and Android 1.0.7 (versionCode 107).

- **Amount** — gross is quantity × quoted rate ÷ basis, rounded half up to whole rupees. Blank basis means per item. Choose 1, 10, 100, 1,000 or a custom positive whole number. 7,000 bricks at Rs 23,000 per 1,000 gives Rs 161,000. Per item gives Rs 161,000,000. Windows applies existing fixed or percentage discounts to gross.
- **Forms** — Windows Add/Edit and multi-line vouchers share the calculation and show the basis in Entry Preview. Android uses its existing shared entry form for new, photo-first, local edit, eligible synced edit and multi-line workflows. Expense details show the quoted rate and basis. Both ask for confirmation at Rs 10,000,000 or higher, on gross or saved amount, and remember confirmation for unchanged values in the current form.
- **Preservation** — Windows stores optional basis metadata separately from posted amounts. Android adds nullable columns to existing tables. Existing records retain their stored amounts. Backup Replace and Merge retain basis. Excel appends quoted-rate and basis columns when needed and restores the posted amount on import. Excel does not recreate the discount breakdown.
- **Compatibility** — Upgrade Windows first for KB-22 sync. The new Android client keeps basis-bearing work pending on an older desktop. Windows sends legacy phone clients the original amount with the quoted rate suppressed on basis-bearing rows and blocks legacy edits to those rows. Use both updated apps to view and edit basis-bearing entries across devices.

## Focused disposable verification

- Windows Edge browser passed Add/Edit, warning dismissal, fixed and percentage discounts, Entry Preview and multi-line voucher totals and shared voucher.
- Windows Python passed two KB-22 checks (legacy/current sync, replay, historical amount, Excel, backup Replace/Merge) and three existing discount checks. Existing JS discount arithmetic test passed.
- Android targeted Node tests passed both cross-platform arithmetic/confirmation and Android offline SQLite restart, old-PC capability simulation, HTTP sync, committed edit and retry. Android JS bundled successfully to a disposable output on J:.
- Windows version metadata check passed. Search of 38 local manifest/archive paths found Windows issuance through sequence 16 and Android through 7. No 2.6.6 or 1.0.7 issuance was found. Recheck sequences 17 and 8 at signing time.
- Physical vivo UI, camera, real Wi-Fi and packaged upgrade are release checks. No production installers or APKs built, signed or installed. Approved releases and live data were untouched.

Run the targeted Windows checks from the tests directory with `python -m unittest -v test_kb22_rate_basis.RateBasis test_kb_discounts.DiscountTests`. Run the Android checks with `node --no-warnings test/run.mjs <python.exe> <windows-source> --kb22`.
