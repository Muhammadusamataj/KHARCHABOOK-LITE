# Accounting gap analysis -- source verified 2026-11-19

This analysis precedes each implementation batch as required by `docs/MASTER_GOAL.md`. It separates what the reviewed source already does from what is still missing. It is not a completion percentage and does not change acceptance gates.

> **Current reconciliation (2026-11-24):** released Windows **2.7.11** (seq **38**, schema 12) and Android **1.0.10** (code 110, seq **11**) were published 2026-11-23 and upgraded in place on the production PC and Vivo phone. OpenCode verified the four Issue #79 read-only summaries and one controlled Windows→phone sync entry on-device; the full bidirectional/retry acceptance in `docs/ANDROID_SYNC_ACCEPTANCE.md` is still pending an owner-run pass. PR #74 (fully-unpaid supplier-bill receipt + receipts-export fix) is **tested but open/unreleased** on explicit owner hold; no fake expense/payment/journal and the bill-owned receipt moves to the first real payment. Evidence and drill-down procedure: `PROGRESS.md` and `docs/ACCOUNTANT_HANDOVER_CHECKLIST.md`. Professional accountant review of real books and the 4 genuine-`KB_V1_APP` source-dependent tests remain pending; tax and multi-currency stay owner-deferred. The branch-specific tables below are preserved as dated history.

This branch (`codex/windows-journal-correction`, schema 12 unchanged) adds a read-only journal register and an audit-safe reviewed reversal for arbitrary posted journals to the base analysed below (`codex/windows-project-reporting` at `3f09f5d`, schema 12). The "already implemented" and "still missing" tables were reconciled again immediately before this batch: the project-reporting row is implemented from the prior branch. The journal correction lists posted journals and their exact lines from the journal source, and a correction posts one compensating balanced reversal (debit/credit swapped) that is replay-protected by operation ID, marked for review, and leaves the original journal and its lines untouched in append-only history. Opening balances, invoices/receipts, credit notes, cash/bank transfers, bank reconciliation, trial balance, P&L, balance sheet and project reporting remain implemented from the prior branches.

## Already implemented

| Capability | Evidence in source |
| --- | --- |
| Automatic Chart of Accounts with stable IDs/codes, rename in place, inactive-use guard and posting/grouping distinction | `windows/accounting.py` (`accounts`, `create_account`, `update_account`, `DEFAULT_ACCOUNTS`), `windows/static/accounting.js` COA section |
| Party master with stable IDs/codes and no automatic same-name merge | `windows/accounting.py` (`parties`, `party_mappings`, `create_party`, `link_party`) |
| Reviewed category and party-name proposals | `windows/accounting.py` (`ensure_account_mappings`, `party_from_text`, `review_mapping`), `windows/static/accounting.js` Mapping Review |
| Account ledger with brought-forward, running balance, filters, period totals and derived rows | `windows/accounting.py` (`ledger`), `GET /api/accounting/ledger` in `windows/app.py` |
| Party ledger with bills, payments, refunds, advances, customer invoices, receipts, credits and their reversals | `windows/accounting.py` (`party_ledger`) |
| Reused Excel/PDF ledger exports | `windows/accounting.py` (`export_ledger`) |
| Balanced, replay-protected journal postings and stable source identity | `windows/accounting.py` (`post_journal`, `accounting_operations`, `journal_digest`) |
| Bill liability and separate settlement payment/refund journals | `windows/payables.py` hooks into `accounting.on_bill`, `on_settlement`, `correct_bill`, `unlink_settlement` |
| Partial payments, reversal, archive and duplicate/race review | `windows/payables.py`, `windows/tests/test_payables.py` |
| Advances from existing booked register entries, with explicit reversal | `windows/accounting.py` (`create_advance`), `windows/static/accounting.js` advance sheet |
| Opt-in accounting Replace/Merge with stable IDs and no repeated duplicate events | `windows/backup.py`, `windows/accounting.py` (`merge_preview`, `merge`), `windows/static/features.js` |
| **Reviewed opening balances with a balanced reversible journal, visible reconciliation counterpart, idempotent Save and duplicate-safe Merge** | `windows/accounting.py` (`opening_balances`, `set_opening_balance`, `_reverse_opening_journal`), schema 8 in `windows/store.py`, `windows/static/accounting.js` Opening Balances section, `windows/tests/test_accounting.py` |
| **Customer invoices and receipts with partial allocation, reversing refunds and reversible link corrections** | `windows/receivables.py`, `windows/accounting.py` (`on_invoice`, `on_receipt`, `reviewed_invoice_account`, `reviewed_receivable_account`), schema 9 in `windows/store.py`, `windows/static/receivables.js`, `windows/tests/test_receivables.py` |
| **Customer credit notes applied to one or more invoices, with a balanced no-cash journal, replay protection, reversing correction and reversible archive** | `windows/credits.py`, `windows/accounting.py` (`on_credit_note`, `on_credit_reversal`, `reviewed_credit_account`), schema 10 in `windows/store.py`, `windows/static/credits.js`, `windows/tests/test_credits.py` |
| **Reviewed cash/bank accounts and transfers between two of them, with one balanced journal per transfer, replay protection, reversing correction and reversible archive; no register expense is touched** | `windows/cashbank.py`, `windows/accounting.py` (`on_cash_bank_transfer`, `on_cash_bank_reversal`, `reviewed_cash_bank_account`), schema 11 in `windows/store.py`, `windows/static/cashbank.js`, `windows/tests/test_cashbank.py` |
| **Bank statement lines as external evidence with explicit, replay-protected clearing against reviewed postings, reversal/archive corrections and a reconciliation report; no journal, register expense or cash movement is inferred** | `windows/bankrecon.py`, schema 12 in `windows/store.py`, `windows/static/bankrecon.js`, `windows/tests/test_bankrecon.py` |
| **Read-only trial balance summing debits and credits by account for a period from the journal source, with balanced totals, per-account ledger reconciliation and no inferred figure** | `windows/trialbalance.py`, `GET /api/accounting/trial-balance` in `windows/app.py`, Trial Balance section in `windows/static/accounting.js`, `windows/tests/test_trialbalance.py` |
| **Read-only P&L over the account-ledger source, with posted income less credits, reviewed expense classifications, net profit/loss, period filters, unclassified disclosure and per-account ledger reconciliation** | `windows/profitloss.py`, `GET /api/accounting/profit-loss` in `windows/app.py`, Profit & Loss section in `windows/static/accounting.js`, `windows/tests/test_profitloss.py` |
| **Read-only balance sheet over the account-ledger source, with assets, liabilities and equity as of a date, retained earnings tied to P&L net, a balance difference, review disclosure and per-account ledger reconciliation** | `windows/balancesheet.py`, `GET /api/accounting/balance-sheet` in `windows/app.py`, Balance Sheet section in `windows/static/accounting.js`, `windows/tests/test_balancesheet.py` |
| **Read-only project report over the account-ledger source, scoped to one register, with income from posted invoice journals, expenses from reviewed classifications and bills, outstanding contractor advances, review disclosure and per-account ledger reconciliation** | `windows/projectreport.py`, `GET /api/accounting/project-report` in `windows/app.py`, Project Report section in `windows/static/accounting.js`, `windows/tests/test_projectreport.py` |
| **Reviewed correction of an arbitrary posted journal: read-only register of exact journal lines plus one compensating balanced reversal (debit/credit swapped), replay-protected by operation ID, marked for review, guarded against a second reversal, original history untouched** | `windows/journalcorrection.py`, `GET /api/accounting/journals` and `POST /api/accounting/journals/reverse` in `windows/app.py`, Journal Corrections section in `windows/static/accounting.js`, `windows/tests/test_journalcorrection.py` |
| Quiet Precision light/dark UI, visible Save/Cancel, scrollable sheets and host-only gate | `windows/static/accounting.js`, `windows/static/quiet_precision.css`, `LOCAL_ONLY_PREFIX` in `windows/app.py` |

## Still missing

No functional roadmap item from the accounting foundation is outstanding on this branch. The generic journal-correction gap recorded before this batch is now implemented: the read-only register lists arbitrary posted journals and their exact lines, and a correction posts one compensating balanced reversal with the debit/credit swap, replay protection, a review flag, a second-reversal guard and untouched original history, with no figure inferred or invented.

## Next batch recommendation

The stated functional foundation (automatic COA, stable parties, account/party ledgers, balanced journals, reviewed opening balances, customer invoices/receipts, credit notes, reviewed cash/bank accounts and transfers, bank reconciliation, trial balance, P&L, balance sheet, project reporting, and audit-safe corrections for the current record types including arbitrary journals) is now present and verified on the journal-correction branch. This batch re-ran this existing-vs-missing reconciliation immediately before implementation and keeps the change in a separate isolated branch and unmerged draft PR.

The generic journal correction stays a compensating reversal over the journal source: exact debit/credit swap of the original lines, one balanced replay-protected posting marked for review, a guard against a second reversal, and untouched original history; no revenue, cash, capital or balancing figure is invented or inferred. The journals table already carried source kind, source ID, op ID, needs_review and reversal_of, so no schema change was needed; a verified pre-migration backup and recovery drill would still be required for any future schema change. No further batch should be started without owner direction. Keep work in a separate isolated branch and draft PR. No package, signing, publication, merge or live installation.

## Easy accounting batch (2026-11-20, branch `claude/windows-easy-accounting`)

Reconciled before implementation. Implemented in this batch:
- **Summary tab** (opens first): a health card shows whether the register total adds up (each entry counted once: reviewed heads + property purchases + unchecked + bill payments) and lists what needs a quick check. The tab also shows spend per register, spending heads with links to their entries, plot/property purchases, money owed to and by others, and money received. Source: `windows/easyaccounting.py`, `GET /api/accounting/summary`.
- **One-click "Use suggested accounts"** for categories not yet reviewed. It asks for confirmation and uses the existing review API, so each change is recorded in History and can be changed later.
- **Trial Balance with register entries**: on by default in the UI (`?register=1` on the API), still balanced, posts nothing. "Journals only" shows the earlier view.
- **Plain names**: 9100 shows as "Paid from: not set yet" and 9200 as "Category not checked yet". Stored names and codes are unchanged.

Still missing (handed to OpenCode, see `OPENCODE_GOAL.md`):
- **"Paid from" (cash/bank) on expenses**, with a register default and a reversible bulk set. Today every register entry stays on 9100.
- **Help text** for each accounting term and tab.
- **New-category alerts outside Accounts.** New categories already appear in the Summary health card with the one-click action.
- **Phase 2**: the QuickBooks gap list.

### Easy accounting, part 2 (same branch)

Implemented:
- **Paid from (cash / bank):**
  - It is an owner choice per register (default) or per entry. Stored in `app_meta` as `register_paid_from:<ledger>` and `expense_paid_from:<entry>`, with each change recorded in History.
  - The derived ledger row then credits that money account instead of 9100. The stored entry never changes, and phone entries follow the register default automatically.
  - Two default money accounts were added: 1110 Cash in Hand and 1120 Bank Account. "Add a bank or cash account" in the entry form creates more under Assets.
- **Health checks:**
  - Entries with no cash/bank choice.
  - Any money account with a negative balance, with a button that opens the existing opening-balance sheet.
- **Overview reminder** (`GET /api/accounting/checks`, cheap counts only).
- **One-line help** under every Accounts tab.

Implemented in this batch (tested source, unreleased):
- Backup **Merge** now copies `expense_paid_from:*` and `register_paid_from:*` choices from `app_meta`, mapping merged registers/entries to their targets (including name-matched registers and duplicate-matched entries). Local paid-from choices are preserved when already set (additive, no overwrite, no inference), so Merge preserves paid-from like Replace. Entries with no choice still stay on 9100 and remain disclosed in health checks.

## Feature 2 - Receivable/payable aging and statements (reconciled before implementation, implemented and tested 2026-11-20, branch codex/windows-aging-statements, unreleased)

Source-verified on main line (Windows 2.7.2, data format 12). Reconciled before coding (exists vs missing). Implemented additively with schema/data format unchanged (12), no invented figures, read-only/derived outputs, and no silent posting.

### Already implemented (preserved)
| Capability | Evidence in source |
| --- | --- |
| Customer invoices/receipts/refunds with due dates, outstanding and review/settlement state (reversible, recorded in History) | `windows/receivables.py` (`describe`, `invoices`, `create`/`settle`/`correct`/`archive`), `windows/app.py` receivables routes, `windows/static/receivables.js`. Income/cash only from explicit invoice/receipt (never inferred). |
| Supplier/contractor bills, settlements/advances/refunds with due dates and outstanding (reversible, recorded in History) | `windows/payables.py` (`describe`, `bills`, `create`/`settle`/`correct`/`archive`), `windows/app.py` payables routes, `windows/static/payables.js`. |
| Party/account ledgers and PDF/Excel exports from the ledger source | windows/accounting.py (party_ledger, ledger, export_ledger, _export_items), existing export builders (ledger_excel, 
eport_pdf). |

### Implemented in Feature 2 (tested, unreleased)
| Capability | Evidence in source / tests |
| --- | --- |
| Read-only/derived receivable aging (who owes) by existing invoice due date: 0-30, 31-60, 61-90, 90+ days (future-due treated as 0-30). **No due date** and **Needs review** shown separately and never guessed into buckets. Paid/archived excluded from aging totals. | windows/receivables.py (_aging_bucket, ging), GET /api/receivables/aging?ledger=&as_of= in windows/app.py. Unit: windows/tests/test_receivables.py::test_aging_buckets_and_statement_export. |
| Read-only/derived payable aging (what is owed) by existing bill due date with same bucket rules and separate no-due-date/needs-review disclosure. | windows/payables.py (_aging_bucket, ging), GET /api/payables/aging?ledger=&as_of= in windows/app.py. Unit: windows/tests/test_payables.py::test_aging_buckets_and_statement_export. |
| Supplier/customer statement PDF/Excel reusing existing ledger exports, scoped to one register and one reviewed/linked party (no invented figures). Unlinked names disclosed (statement not offered until linked to one party record). | windows/receivables.py/windows/payables.py (statement_parties, statement_export) calling ccounting.party_ledger(..., ledger_id=...) and ccounting.export_ledger; routes GET /api/(receivables|payables)/statement-parties and GET /api/(receivables|payables)/statement in windows/app.py. ccounting.party_ledger extended additively to accept optional ledger_id scoping; export separators in _export_items/export_ledger note fixed to ASCII-safe  - . |
| Simple list-view aging summary and statement actions (Excel/PDF) in existing Payables/Receivables dialogs, in Quiet Precision style. Existing flows/labels/controls unchanged. | windows/static/receivables.js, windows/static/payables.js (uses existing K.download), styles in windows/static/quiet_precision.css. |

Tests and evidence (disposable data only, no live data/signing key, never test_sync Relay):
- Unit (focused): windows/tests/test_payables.py 10/10 OK and windows/tests/test_receivables.py 9/9 OK (incl. test_aging_buckets_and_statement_export each; receivable test uses reviewed income + linked party so aged cases are not needs_review, and asserts needs_review disclosed separately/not aged, paid/archived excluded, statement export for linked party and rejection for unknown/unlinked). Disposable KHARCHABOOK_HOME/ports.
- Runbook step-2 Python suites (test_easyaccounting test_accounting test_payables test_receivables test_credits test_cashbank test_bankrecon test_trialbalance test_profitloss test_balancesheet test_projectreport test_journalcorrection test_backend test_v23 test_register_edits test_template_durability test_kb22_rate_basis test_kb_discounts, windows/tests, disposable): **150 tests, OK (skipped=4)**.
- Sync subset, no Relay (test_sync.Sync test_sync.SyncReadFiles test_sync.SyncCommittedEdit test_sync.VoucherAuditOwnership): **37 tests, 1 known runbook-documented error** (test_amount_search... -> ModuleNotFoundError: No module named 'test_v24').
- Edge e2e (each fresh empty disposable server, QP_DISPOSABLE=1): windows/tests/e2e_receivable_payable_aging_statements.cjs **PASS** (aging totals/exclusions, needs-review/no-due separate, statement UI, no horizontal overflow at 480px). Regression e2e_payables.cjs, e2e_easyaccounting.cjs, e2e_accounting.cjs, e2e_windows_daily_integration.cjs **PASS** on fresh disposable servers (and e2e_receivables.cjs **PASS** on clean rerun). Screenshots: windows/docs/ux-evidence/receivable-payable-aging-statements/ (1280x720 + 480px, light + dark).

Schema/data format unchanged (12). No auto-posting, no invented figures. Not packaged, signed, published, merged, or installed. Live data untouched.
## Feature 1 - Budget vs actual (reconciled before implementation, implemented and tested 2026-11-20, branch codex/windows-budget-vs-actual, unreleased)

Source-verified on main line f1c9d13 (Windows 2.7.2, data format 12). Reconciled before coding (exists vs missing). Implemented additively with schema/data format unchanged (12), no invented figures, and reversible actions recorded in History.

### Already implemented (budget-related, preserved)

| Capability | Evidence in source |
| --- | --- |
| Per-phase/category budget assumptions and total project target per Plot register (no schema change, stored in app_meta) | windows/project_file.py (BUDGET_PREFIX='plot_budget:', PROJECT_BUDGET_PREFIX='plot_total_budget:', budget(), save_budget(scope='project' or phase/budget/remaining), commitments(), COMMITMENT_PREFIX); GET/PUT /api/plot-budget in windows/app.py; openPlotBudget() in windows/static/app.js (Project Budget sheet, plot registers). Existing phase/total flow unchanged. |
| Actual/committed/forecast per phase and overall project cost breakdown in Project Budget sheet (acquisition separate, computed from expenses/commitments) | windows/project_file.py budget() builds actuals by category/acquisition from expenses and commitments; openPlotBudget() renders target, actual total, remaining, used %, purchase/acquisition/construction breakdown and advanced phase table (Budget/Actual/Outstanding commitments/Estimated remaining/Forecast). |
| Backup Merge/Replace preserves existing phase/total budget assumptions and targets | windows/backup.py apply_merge() copies mapped BUDGET_PREFIX and PROJECT_BUDGET_PREFIX additively (local preserved, history recorded); replace copies DB. |
| Actual reporting sources for expenses by account head/register (journal/ledger rows) | windows/accounting.py ledger() derives rows from journals and unlinked register expenses (resolved/reviewed account, paid-from/source handling); windows/projectreport.py report() scopes ledger rows to one register and buckets income/expenses/advances by account; windows/easyaccounting.py report() computes spending heads/assets/unchecked from ledger rows; P&L/Project Report UIs in windows/static/accounting.js. |

### Implemented in Feature 1 (tested, unreleased)

| Capability | Evidence in source / tests |
| --- | --- |
| Budget per accounting head (posting account, e.g. Material/Labour/Utilities) per register, additive to existing phase/total budgets | windows/project_file.py HEAD_BUDGET_PREFIX='head_budget:' + ledger_id (app_meta, whole-rupee int per account), head_budgets/head_budget_report/head_budget_spent/save_head_budgets, period-aware budget()/save_budget() with scope=head or head_budgets for any register; GET scope=head & PUT /api/plot-budget in windows/app.py; openHeadBudgets() (additive register-menu "Head budgets") in windows/static/app.js. Separate from plot_budget:*/plot_total_budget:*/plot_commitments:*; existing Project Budget sheet/flow preserved. |
| Actual spent per accounting head per register from the same ledger rows as P&L/Project Report | windows/project_file.py head_budget_spent() and windows/easyaccounting.py head_budget_rows() use accounting.ledger() (journal/derived expense rows). Expense posting rows only (excluding grouping/unresolved/unclassified); plot acquisition asset (1200 / plot_acquisition system key) excluded from expense actuals; unreviewed/unclassified excluded, never guessed. Optional period filter (from/to). |
| Simple Budget \| Spent \| Left \| % table with plain colours in Accounts Summary and Project Report | windows/easyaccounting.py report() returns head_budgets + period-aware checks; windows/projectreport.py report() includes head_budgets; Summary and Project Report render Budget|Spent|Left|% (plain good/warn/bad tones) in windows/static/accounting.js; styles in windows/static/quiet_precision.css. Existing sections/labels/flows preserved. |
| Overview/Summary checks in plain words ("â€¦ is 90% used", "â€¦ is over budget by Rs X") | windows/easyaccounting.py quick_checks()/report() emit budget_near/budget_over with plain messages; GET /api/accounting/checks includes budget counts/messages; Summary shows checks with "Open project report"; Overview reminder accountingNote in windows/static/app.js surfaces budget messages in plain words. |
| Optional period filter for budget-vs-actual view | GET /api/accounting/summary, GET /api/accounting/checks, GET /api/plot-budget (scope=head), and GET /api/accounting/project-report accept from/to; UI filter bars on Summary and Project Report apply period to head-budget actuals while preserving existing report behaviour. |
| Backup Merge preserves head budgets (additive, idempotent) with History | windows/backup.py apply_merge() copies mapped HEAD_BUDGET_PREFIX values per target ledger (local preserved, no overwrite/inference), records History entity='head_budget' action='import' only when changed; Replace unchanged (DB copy). |

Tests and evidence (disposable data, no live data/signing key, never test_sync Relay):
- Unit: windows/tests/test_easyaccounting.py (16/16, incl. head-budget actuals excluding acquisition/unreviewed, period filter, over/near checks, any-register set/clear, additive/idempotent backup Merge + History) and windows/tests/test_projectreport.py (11/11, incl. head budgets with period-filtered actuals). Focused: 27 OK.
- Runbook step-2 Python suites: `test_easyaccounting test_accounting test_payables test_receivables test_credits test_cashbank test_bankrecon test_trialbalance test_profitloss test_balancesheet test_projectreport test_journalcorrection test_backend test_v23 test_register_edits test_template_durability test_kb22_rate_basis test_kb_discounts` â€” **148 tests, OK (skipped=4)** (disposable KHARCHABOOK_HOME/ports, windows/tests, PYTHONPATH=windows/tests;.).
- Sync subset (no Relay): `test_sync.Sync test_sync.SyncReadFiles test_sync.SyncCommittedEdit test_sync.VoucherAuditOwnership` â€” **37 tests, 1 known runbook-documented error** (`test_amount_search...` -> ModuleNotFoundError: test_v24).
- Edge e2e (each fresh empty disposable server, QP_DISPOSABLE=1): windows/tests/e2e_budget_vs_actual.cjs **PASS**; regression e2e_easyaccounting.cjs **PASS**, e2e_windows_daily_integration.cjs **PASS**, e2e_accounting.cjs **PASS** (clean rerun). Screenshots: windows/docs/ux-evidence/budget-vs-actual/ (1280x720 + 480px, light + dark) with README.

Schema/data format unchanged (12). Not packaged, signed, published, merged, or installed. Live data untouched.

## Feature 3 - Bank statement CSV/Excel import into existing bank reconciliation (done tested, unreleased, 2026-11-20, branch codex/windows-bank-statement-import)

Source-verified before coding on branch including released/main-line reconciliation and Features 1-2 (schema/data format 12 unchanged): `windows/bankrecon.py` stores bank statement lines as external evidence and never posts journals/changes register expenses (`create`, `lines`, `report`, `match`, `correct`); routes in `windows/app.py` (`GET /api/bankrecon/statements`, `GET /api/bankrecon/report`, `POST /api/bankrecon/statements|match|/reverse|/archive`). UI `windows/static/bankrecon.js` previously recorded statement lines by manual entry only. No statement-file import, column mapping for statements, or duplicate detection for imported statement lines existed. Existing expense `windows/importer.py` handles Excel/CSV parsing, header/column detection, preview, and duplicate marking for expenses (reused patterns only). `docs/QUICKBOOKS_GAP_LIST.md` listed bank CSV import feeding existing reconciliation as Partial.

### What is added (additive, schema 12 unchanged, evidence-only)
- **Statement file import (CSV/Excel)** into existing bank reconciliation with preview, column mapping (date, description, reference, money in/out or signed/single amount), date-format choice, and explicit confirm before saving (`/api/bankrecon/import/inspect|sheet|preview|apply`, `windows/bankrecon.py` statement helpers, `windows/static/bankrecon.js` "Import statement file"). Imported rows create external `bank_statement_lines` only; **nothing is posted to books and nothing is matched automatically**.
- **Duplicate-safe / review required:** detects possible duplicates against existing statement lines for the selected cash/bank account (same date+amount+direction+description/reference and close same-core matches) and repeated rows in the file; warnings/possible duplicates require explicit review confirmation before import. Invalid/unmapped rows cannot be imported. No silent auto-deduplication, no auto-posting, no inferred matches.
- **Replay/idempotency:** import apply is replay-protected via `op_id` (existing bank-recon operation pattern). Existing manual statement entry, matching, reverse/archive, reports, backup/merge, and all prior UI/flows preserved.

### Evidence (disposable data/ports only, no live data/signing key, never test_sync Relay)
- **Unit:** `windows/tests/test_bankrecon.py` extended (statement CSV inspect/preview/mapping/apply evidence-only, no journal/expense change, replay safe, duplicate/possible-duplicate/repeated-in-file flags, warning review required, invalid/review-gated rows rejected, reviewed import of flagged rows). Focused `windows.tests.test_bankrecon` **8 tests, OK** (disposable `KHARCHABOOK_HOME`).
- **Runbook step-2 Python suites** (`test_easyaccounting test_accounting test_payables test_receivables test_credits test_cashbank test_bankrecon test_trialbalance test_profitloss test_balancesheet test_projectreport test_journalcorrection test_backend test_v23 test_register_edits test_template_durability test_kb22_rate_basis test_kb_discounts`, `windows/tests`, disposable `KHARCHABOOK_HOME`/port): **152 tests, OK (skipped=4)**.
- **Sync subset, no Relay** (`test_sync.Sync test_sync.SyncReadFiles test_sync.SyncCommittedEdit test_sync.VoucherAuditOwnership`): **37 tests, 1 known runbook-documented error** `test_amount_search_includes_phone_and_manual_rows_with_date_and_register_scope` -> `ModuleNotFoundError: No module named 'test_v24'`.
- **Static:** `py_compile windows/bankrecon.py windows/app.py` and `node --check windows/static/bankrecon.js windows/tests/e2e_bank_statement_import.cjs` OK.
- **Edge e2e (each fresh empty disposable server, `QP_DISPOSABLE=1`, Edge/Playwright):** `windows/tests/e2e_bank_statement_import.cjs` **PASS** (preview/mapping, duplicate flags and review, evidence-only import with no register expense/journal change and uncleared lines). Regression: `e2e_bankrecon.cjs`, `e2e_easyaccounting.cjs`, `e2e_accounting.cjs`, `e2e_windows_daily_integration.cjs` **PASS** (fresh disposable servers). Evidence: `windows/docs/ux-evidence/bank-statement-import/` (1280x720 + 480px, light + dark).

Schema/data format unchanged (12). Not packaged, signed, published, merged, or installed. Live data untouched.

## Feature 5 - Estimates/quotations to invoices (reconciled before implementation, implemented and tested 2026-11-21, branch codex/windows-estimates-to-invoices, unreleased)

Source-verified on origin/main@83e9c97 (Windows 2.7.4 live, schema/data format 12). Reconciled before coding (receivables started at customer invoices/receipts; no estimate/quote entity or conversion flow). Implemented additively with schema/data format unchanged (12), no invented figures, and reversible/non-posting draft behavior before explicit conversion.

### Already implemented (preserved)
| Capability | Evidence in source |
| --- | --- |
| Customer invoices, receipts/refunds, aging, statements, reviewed accounting posting on explicit invoice/receipt | windows/receivables.py, windows/accounting.py, windows/app.py, windows/static/receivables.js, existing tests/flows preserved. |

### Implemented in Feature 5 (tested, unreleased)
| Capability | Evidence in source / tests |
| --- | --- |
| Non-posting estimate/quote drafts per register stored additively in pp_meta (
eceivable_estimates, no schema change): create/edit/archive, no revenue/receivable/journal/cash until converted | windows/estimates.py, GET/POST /api/receivables/estimates and /edit,/archive in windows/app.py, Estimates UI in windows/static/receivables.js, windows/tests/test_estimates.py. |
| Explicit convert to real customer invoice via existing 
eceivables.create/ccounting.on_invoice flow (deterministic idempotent op sha256('estimate-convert:'+estimate_id)[:32]); converted estimate linked/immutable and shows linked invoice; archived cannot convert | windows/estimates.py convert, POST /api/receivables/estimates/convert in windows/app.py, UI convert/open-invoice in windows/static/receivables.js, windows/tests/test_estimates.py. |

Tests and evidence (disposable data/ports only, never live data/signing key, never 	est_sync Relay): windows.tests.test_estimates **3/3 PASS**; regressions windows.tests.test_receivables **9/9 PASS**, windows.tests.test_easyaccounting **16/16 PASS**. Sync subset no Relay (Sync SyncReadFiles SyncCommittedEdit VoucherAuditOwnership): **37 tests, 1 known runbook-documented ModuleNotFoundError: No module named 'test_v24'** (same as prior runs). py_compile (estimates.py,pp.py,
eceivables.py,	est_estimates.py) and 
ode --check (
eceivables.js,e2e_estimates_to_invoices.cjs) OK. windows/tests/e2e_estimates_to_invoices.cjs added for fresh disposable changed-area flow. Selective backup Merge does not yet include estimates (additive); replace restore preserves DB/app_meta. Schema/data format unchanged (12). Not packaged, signed, published, merged, or installed. Live data untouched.


## Feature 4 - Recurring entries (reconciled before implementation, implemented and tested 2026-11-21, branch `codex/windows-recurring-entries`, unreleased)

Source-verified on `origin/main@5d7c0a9` (Windows 2.7.4 live, data format/schema 12). Reconciled before coding (exists vs missing). Implemented additively with schema/data format unchanged (12), no invented figures, and reversible actions recorded in History.

### Already implemented (preserved)
| Capability | Evidence in source |
| --- | --- |
| Manual expense capture/posting, paid-from defaults/choices, registers, History/batch undo, backup Merge semantics, Summary/Overview checks | `windows/app.py`, `windows/store.py`, `windows/easyaccounting.py`, `windows/backup.py`, existing UI/flows preserved. No scheduled/recurring posting engine existed. |

### Implemented in Feature 4 (tested, unreleased)
| Capability | Evidence in source / tests |
| --- | --- |
| Recurring templates (monthly, day-of-month) stored additively in `app_meta` (no schema change) with due-period detection surfaced on Summary/Overview; **no silent auto-post** | `windows/recurring.py` (state/schedule/due), `windows/easyaccounting.py` (`summary`/checks include due recurring), `GET/POST /api/recurring` in `windows/app.py`, UI in `windows/static/accounting.js`/`windows/static/app.js`. |
| Explicit confirm Post creates a real expense via existing posting path for that period, records `recurring_post` in History, stores `recur-*` batch mark on period (idempotent per period); explicit Skip records `recurring_skip` for the period | `windows/recurring.py` (`post`, `skip`), `POST /api/recurring/post|skip` in `windows/app.py`, UI confirm flows. Unit: `windows/tests/test_recurring.py` (idempotent post/skip, no silent post). |
| Reversible: batch undo removes posted entry and restores period as due; History records actions | `windows/recurring.py` post/undo integration with History/batch (`recur-*`), `test_recurring.py` state/save/due/post/idempotent/reversible/history. |
| Backup Merge copies recurring templates additively/opt-in (`include_recurring`), no overwrite/inference, safe on unreadable/limits/deleted-register cases | `windows/backup.py` merge handling, `test_recurring.py` restore-merge additive/idempotent/unreadable/limit/deleted-register cases. |

Tests and evidence (disposable data/ports only, never live data/signing key, never `test_sync` Relay): unit `windows.tests.test_recurring` **5/5 OK** and `test_easyaccounting` **16/16 OK**. Runbook step-2 Python suites: **151 tests, OK (skipped=4)**; `test_template_durability` transient `WinError 10053` in one full-suite context but **3/3 OK** isolated and specific case OK on rerun. Sync subset no Relay: **37 tests, 1 known runbook-documented `ModuleNotFoundError: No module named 'test_v24'`**. Edge e2e (fresh disposable servers, `QP_DISPOSABLE=1`): `e2e_recurring_entries.cjs` **PASS**, regressions `e2e_easyaccounting.cjs`, `e2e_accounting.cjs`, `e2e_windows_daily_integration.cjs` **PASS**. Evidence: `windows/docs/ux-evidence/recurring-entries/` (1280/480, light/dark). Static: `py_compile`/`node --check` OK. Schema/data format unchanged (12). Not packaged, signed, published, merged, or installed. PR pending.

## Feature 6 - Audit log view (read-only over existing history) - tested source, unreleased (branch `codex/windows-audit-log-view`)

Source-verified on `origin/main@16ad07a` (Windows 2.7.4 live, schema/data format 12; F4/F5 merged to main but unreleased). Reconciled before coding: append-only financial history already recorded in `history`; no desktop multi-user/role/permission model and no dedicated audit-log viewer existed.

### Implemented in Feature 6 (tested, unreleased)
| Capability | Evidence in source / tests |
| --- | --- |
| Read-only Audit Log view in Accounts over existing recorded `history` (filters: register/date range/action/record, text search; paging via "Show earlier"). No edit/post/delete/mutation; corrections remain on normal screens. | `windows/auditlog.py` (`log()` over `store.history_list`), `GET /api/accounting/audit-log` in `windows/app.py`, UI section `audit-log` in `windows/static/accounting.js`. |

Tests and evidence (disposable data/ports only, never live data/signing key): `py_compile` (`app.py`,`auditlog.py`,`tests/test_auditlog.py`) OK; `node --check` (`static/accounting.js`,`tests/e2e_audit_log_view.cjs`) OK. `windows.tests.test_auditlog` **3/3 OK** (read-only no-mutation, filters/search, invalid-input rejection). Changed-area Edge e2e `windows/tests/e2e_audit_log_view.cjs` **PASS** on fresh disposable server (`QP_DISPOSABLE=1`) — "PASS Edge Audit log view: read-only over existing history, filters, no mutation" (evidence screenshots `audit-log-view.png`, `audit-log-filter.png`). Schema/data format unchanged (12). Not packaged, signed, published, or merged. No live data touched. Full runbook release gates (full step-2 Python suites, required regression e2e, NEW Sandbox upgrade vs live 2.7.4 seq 31 for release including F4/F5/F6, live-feed seq live+1, publish, `verify_public_release.py` PASS) remain pending/blocked in this environment (no signing key path or Windows Sandbox/build-sign access; disk-space constraints caused environment-only backup-snapshot failures in some backup-related regression suites when attempted).

