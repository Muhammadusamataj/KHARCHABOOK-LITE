# Accounting gap analysis — source verified 2026-11-19

This analysis precedes each implementation batch as required by `docs/MASTER_GOAL.md`. It separates what the reviewed source already does from what is still missing. It is not a completion percentage and does not change acceptance gates.

This branch (`codex/windows-project-reporting`, schema 12 unchanged) adds a read-only project report to the base analysed below (`codex/windows-balance-sheet` at `2a26814`, schema 12). The "already implemented" and "still missing" tables were reconciled again immediately before this batch: the balance sheet row is implemented from the prior branch. The project report scopes the same reviewed account-ledger rows the P&L and balance sheet use to one register (project), reporting income, expenses and outstanding contractor advances with per-account reconciliation and review disclosure. Opening balances, invoices/receipts, credit notes, cash/bank transfers, bank reconciliation, trial balance, P&L and balance sheet remain implemented from the prior branches.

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
| Quiet Precision light/dark UI, visible Save/Cancel, scrollable sheets and host-only gate | `windows/static/accounting.js`, `windows/static/quiet_precision.css`, `LOCAL_ONLY_PREFIX` in `windows/app.py` |

## Still missing

| Roadmap item | Exact gap |
| --- | --- |
| Project reporting | No project-scoped statement exists. It must scope the reviewed account-ledger rows the P&L and balance sheet use to one register: income from posted invoice journals, expenses from reviewed register classifications and posted bill journals, and outstanding contractor advances from the reviewed advances account. Every figure must reconcile with that project's account-ledger rows; unreviewed classifications must be disclosed, not guessed, and no revenue, cash, capital or balancing figure may be inferred from expense-register totals. |
| Generic journal correction | Corrections exist for bills, unlinked settlements and opening balances. There is no reviewed correction screen for arbitrary posted journals. |

## Next batch recommendation

The stated functional foundation (automatic COA, stable parties, account/party ledgers, balanced journals, reviewed opening balances, customer invoices/receipts, credit notes, reviewed cash/bank accounts and transfers, bank reconciliation, trial balance, P&L, balance sheet, and audit-safe corrections for the current record types) is now present and verified on the balance-sheet branch. This project-reporting batch re-ran this existing-vs-missing reconciliation immediately before implementation and keeps the change in a separate isolated branch and unmerged draft PR.

A project report must scope reviewed account-ledger rows to one register only; income, expenses and advances must come from that project's posted journals and reviewed classifications, with unreviewed items disclosed and no revenue, cash, capital or balancing figure inferred from expense-register totals. Keep the batch in a separate isolated branch and draft PR, with a verified pre-migration backup and recovery drill for any schema change. No package, signing, publication, merge or live installation.
