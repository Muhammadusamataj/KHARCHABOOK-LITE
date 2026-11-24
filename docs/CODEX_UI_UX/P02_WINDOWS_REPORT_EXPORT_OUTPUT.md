# Windows PDF and Excel report output | Synthetic audit

**9 PASS, 2 FAIL.** The pinned Windows 2.7.11 application generated actual PDF and XLSX bytes for populated reports, a zero-entry period and an empty register. Both exporters accepted a reversed period, corroborating UX-07 at the application handler.

| Period | Brought forward | Signed period net | Closing | PDF and Excel result |
| --- | ---: | ---: | ---: | --- |
| November Plot | Rs 62,800 | Rs 43,500 | Rs 106,300 | Both correct. PDF labels Rs 46,000 expense and −Rs 2,500 adjustment. Excel records Rs 2,500 in Dr and subtracts it in the original running-total formula. |
| December Plot, zero entries | Rs 106,300 | Rs 0 | Rs 106,300 | Both preserve the balance. PDF states that the period has no transactions. |
| December General, empty register | Rs 12,000 | Rs 0 | Rs 12,000 | Both preserve the opening amount. Excel retains its four original columns. |
| Reversed Plot, 1 Dec to 30 Nov | Rs 106,300 shown | Rs 0 shown | Rs 106,300 shown | Both returned 200 with conflicting period dates. Expected rejection. |

The existing save handler wrote both valid output files into the fixture download folder. The test parsed workbook columns, cells and formulas, and independently computed signed totals from the exported rows. Both source ledgers matched before and after export. The four primary backend files matched the pinned Git blobs.

- [November PDF render](evidence/windows-report-exports/november-pdf.png) · [December PDF render](evidence/windows-report-exports/zero-entry-period-pdf.png) · [Reversed-period PDF render](evidence/windows-report-exports/reversed-period-pdf.png)
- [Expected and actual](evidence/windows-report-exports/results.json) · [Run log](evidence/windows-report-exports/results.log) · [Python harness](evidence/windows-report-exports/check.py)
- [Pinned export handler](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/app.py#L711-L784) · [Excel exporter](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/ledger_excel.py#L99-L155) · [PDF exporter](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/report_pdf.py#L87-L133)

The loopback socket connection was blocked by Windows WinError 10013. The completed run passed HTTP request bytes in memory through the production handler, using a fresh workspace-local SQLite database and fixture download folder. It exercised actual serializers, output bytes and response semantics. Installed Edge, on-device print and Excel recalculation remain separate checks. The fixture accessed only synthetic data.

Coordinate date-order validation in both the report UI and the shared exporter boundary with OpenCode. Preserve open-ended ranges, valid empty reports, signed totals and file formats. [Browser reproduction](P02_WINDOWS_REPORT_PERIOD_EVIDENCE.md)
