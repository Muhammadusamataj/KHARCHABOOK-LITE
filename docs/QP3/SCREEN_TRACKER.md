# QP3 defect and screen tracker

Status per audit defect (`AUDIT_2.7.13.md`) and slice-2 items. Evidence lives in `J:\KharchaBook_Dev\QA\QP3-*`.

| ID | Area | Status | Release |
|---|---|---|---|
| A1 | Page headers (Settings title repeated) | Fixed: one title; overlines removed (B1) | 2.7.14, 2.7.15 |
| A2 | Accounts text layers | Fixed: one intro line per section | 2.7.14 |
| A3 | Register KPI tiles / header actions | Fixed: one summary row; quiet secondary actions | 2.7.14 |
| A4 | Overview decorative ring | Fixed: removed | 2.7.14 |
| A5 | Payables/Receivables empty aging | Fixed: hidden when there are no bills/invoices | 2.7.14 |
| A6 | Bank reconciliation dead end | Fixed: guidance sheet + "Set up cash/bank account" | 2.7.14 |
| A7 | Voucher rate column | Fixed: Rate / per on one line | 2.7.14 |
| A8 | Empty report tables | Fixed: readable empty state | 2.7.14 |
| A9 | Negative-number style | Kept "Rs -" (convention used by exports and tests) | — |
| A10 | Native date input format | OS-locale dependent; not changed | — |
| A11 | Dialog sizes | Checked: two sizes (560/640 px); large sheets keep their width | 2.7.15 (no change needed) |
| A12 | Project File nested cards | Fixed: intro and document checks unboxed (B4) | 2.7.15 |
| A13 | Report preview black box | Fixed: neutral loading surface | 2.7.14 |
| A14 | Small targets | Fixed: 44 px at ≤760 px; category switches keep a 44 px row | 2.7.14 |
| A15 | 480 px Accounts tabs clipped | Fixed: tabs wrap | 2.7.14 |
| A16 | 480 px register tool buttons | Fixed: 2-column grid | 2.7.14 |
| A17 | 480 px expense footer | Fixed: one row | 2.7.14 |
| A18 | Sample banner on every screen | Open (P3) | — |
| A19 | Needs Attention counts | Fixed: "N to review" / "All clear" per register (B5) | 2.7.15 |
| B2 | Accounts KPI summary | Fixed: one card with hairline dividers | 2.7.15 |
| B3 | Filter date widths | Fixed | 2.7.15 |

Android QP3 (1.0.12) and the benchmark are tracked in `README.md`.
