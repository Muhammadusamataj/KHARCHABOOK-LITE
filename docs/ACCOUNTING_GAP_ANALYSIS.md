# Accounting gap analysis â€” source verified 2026-11-19

This analysis precedes each implementation batch as required by `docs/MASTER_GOAL.md`. It separates what the reviewed source already does from what is still missing. It is not a completion percentage and does not change acceptance gates.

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
