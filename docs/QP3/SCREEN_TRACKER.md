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

## Android 1.0.12 (QP3 Android + update fix)
| ID | Area | Status |
|---|---|---|
| M1 | Update download crashed (OutOfMemoryError in Base64 of the 44 MB APK, confirmed in the phone crash log) | Fixed: native streaming to file + streaming SHA-256; JS checks size/SHA against the signed list |
| M2 | Decorative uppercase overlines on every screen | Fixed: removed; number labels in sentence case |
| M3 | Status chips stretched full width in rows | Fixed: chips size to text |
| M4 | Snapshot notice text ran together ("snapshotLast synced") | Fixed: title on its own line |
| M5 | Party Ledger search unstyled, browser focus ring | Fixed: shared search style + accent focus |
| M6 | Register summary card-in-card; sort/filter took 2 rows | Fixed: flat card; two compact columns |
| M7 | Entry form amount/type band bled out of the card; "Adjustment" clipped | Fixed: in-card row; stacked on phones ≤420 px |

Evidence: `J:\KharchaBook_Dev\QA\QP3-Android-Baseline-1.0.11`, `QP3-Android-After-1.0.12`, `Android-1.0.12-Candidate`. The benchmark is tracked in `README.md`.
