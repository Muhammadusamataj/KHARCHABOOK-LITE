# QuickBooks-style gap list (Phase 2 planning)

Source-verified draft for `opencode/windows-easy-accounting` based on current `main` at `f07cb5c` plus this branch's tested-source Merge fix for paid-from choices. This is **not** a build plan and **not** approval to implement. Do not build Phase 2 items until the owner picks from this list.

Design rule for every future item: the owner keeps making simple entries; the app builds accounting automatically and only asks, in plain words, when something is truly needed. A Settings switch can show full accountant screens for a professional.

| Candidate | Status | Evidence in source | Suggested order / notes |
|---|---|---|---|
| Items and inventory, stock in/out, valuation | **Missing** | No inventory/item-master/stock/valuation modules found in `windows/*.py` or UI (searches over inventory/stock/item master/valuation show no feature implementation). Expense capture has qty/rate basis but no stock ledger or costing method. | Later (large). Requires additive schema, careful reconciliation to existing expense history, and owner choice of valuation/costing. |
| Purchase orders and supplier bills from POs | **Missing** | No purchase-order/PO workflow found (`windows/payables.py` records bills/settlements only). No PO-to-bill conversion UI/API. | After inventory/items if owner needs procurement workflow; depends on supplier/item model decisions. |
| Estimates/quotations converted to invoices | **Missing** | No estimate/quotation/quote objects or conversion flow found in `windows/receivables.py`, `windows/app.py`, or UI. `receivables.py` starts at invoice/receipt. | Mid. Additive estimate documents that convert to invoices without inventing revenue before conversion. |
| Recurring entries (monthly rent, salary) | **Missing** | No recurring/scheduled transaction engine for rent/salary entries found. `windows/kb_schedule.py` is construction timeline/milestones/diary, not accounting recurrence; category keywords include salary/education but not posting automation. | Mid/early if owner needs it. Must preview/create real entries only with explicit confirmation (no silent inferred postings). |
| Sales tax / GST / withholding tax | **Missing** | No tax calculation, tax accounts/rates, GST/VAT/withholding fields or reports found in accounting/payables/receivables modules. `CURRENCY` label appears in PDF statement formatting only, not tax logic. | Only if owner needs it (confirm jurisdiction/rules). High correctness risk; additive accounts/rates and explicit review required. |
| Payroll / staff salary register | **Missing** | No payroll/wages register, employee master, payslip, or salary-posting module found. Salary appears only as an expense category keyword/mapping, not a payroll subsystem. | Later and only with owner need; separate from simple salary expense entries. |
| Budgets vs actual per project | **Partial** | Project budgets/assumptions exist: `windows/project_file.py` (`budget`, `save_budget`, `BUDGET_PREFIX`, `PROJECT_BUDGET_PREFIX`, committed/forecast/remaining logic) and UI/hooks in project/budget flows; backup merge copies budget meta. `windows/projectreport.py` reports income/expenses/advances per register but does not present a full budget-vs-actual comparison report. | Early candidate if owner wants visibility: extend existing project budget/report surfaces to show budget vs actual/committed/remaining using existing ledger-sourced actuals. |
| Receivable/payable aging reports and supplier/customer statements | **Partial** | Due dates and invoice/bill records exist (`due_date` in `windows/receivables.py`, `windows/payables.py`); party/account ledgers and exports exist (`windows/accounting.py`, PDF/Excel export). No aging buckets/report endpoints/UI and no dedicated customer/supplier statement report found. | Early. Can be derived read-only from existing outstanding invoices/bills and ledgers without new postings. |
| Bank statement import (CSV) feeding existing reconciliation | **Partial** | Manual bank statement line entry and reconciliation exist: `windows/bankrecon.py` (statement lines as external evidence, explicit matching/clearing, report), `windows/static/bankrecon.js` (manual "Record bank statement"), schema 12 bank statement tables. `windows/importer.py` handles Excel/CSV-like data for expense/register imports, but no CSV bank-statement import feeding `bankrecon` was found. | Early. Add preview/confirm CSV import mapped to statement date/description/reference/amount/direction; keep lines as evidence and never auto-reconcile. |
| User roles and permissions on the desktop, plus an audit log view | **Partial** | Append-only financial history exists (`history` table, `store.hist`, actions record history) and LAN/phone access controls exist. No desktop user/role/permission model and no dedicated audit-log viewer/report UI found. | Later for roles/permissions (changes trust model/single-user assumptions); earlier if limited to a read-only audit-log/history view over existing history. |
| Multi-currency | **Missing** | Amounts are handled as whole rupees across store/accounting modules; PDFs label currency as `PKR` (`windows/report_pdf.py`) but no currency fields, exchange rates, or multi-currency conversion/posting logic found. | Probably not needed now; confirm with owner before any work. |
| Android: read-only accounting summaries | **Missing / out of scope for this repo change** | Windows has summary/check APIs and UI (`windows/easyaccounting.py`, `/api/accounting/summary`, `/api/accounting/checks`), but Android implementation/acceptance is not part of this Windows repo change and Kiro owns Android acceptance/fixes. | Coordinate with Kiro after owner picks scope; expose/reuse read-only summary data without changing accounting rules. |

## Suggested owner-facing order (if selected)

1. **Receivable/payable aging and statements** - read-only reports from existing due/outstanding data; high value, low accounting risk.
2. **Budgets vs actual per project** - build on existing project budget and project-report data.
3. **Bank statement CSV import to reconciliation** - feed existing manual reconciliation with preview/confirm import; no auto-matching/posting.
4. **Recurring entries** - only with explicit preview/confirmation and reversible/history-safe creation.
5. **Estimates/quotations to invoices** - additive sales workflow if needed.
6. **Audit log view** (read-only) before any broader roles/permissions work.
7. **Inventory/PO/payroll/tax/multi-currency** - larger design areas; require owner decisions and separate additive plans.
8. **Android read-only accounting summaries** - coordinate with Kiro.

## Verification notes

- Checked modules/UI: `windows/accounting.py`, `payables.py`, `receivables.py`, `credits.py`, `cashbank.py`, `bankrecon.py`, `trialbalance.py`, `profitloss.py`, `balancesheet.py`, `projectreport.py`, `project_file.py`, `easyaccounting.py`, `importer.py`, `app.py`, and `windows/static/*.js`.
- Searched for: inventory/stock/item master, purchase order/PO, estimate/quotation, recurring/schedule automation, GST/sales tax/withholding/VAT, payroll/salary register, aging/statement, CSV/bank statement import, roles/permissions/audit UI, and multi-currency.
- No Phase 2 features were implemented in this change.
