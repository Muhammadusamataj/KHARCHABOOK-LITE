# Accounting gap analysis — source verified 2026-11-19

This analysis precedes each implementation batch as required by `docs/MASTER_GOAL.md`. It separates what the reviewed source already does from what is still missing. It is not a completion percentage and does not change acceptance gates.

This branch (`codex/windows-opening-balances`, schema 8) adds reviewed opening balances to the base analysed below (`codex/windows-accounting-ledgers` at `81f2c47`, schema 7). The "already implemented" and "still missing" tables were reconciled again before this batch; the opening-balance row moved from missing to implemented after verification.

## Already implemented

| Capability | Evidence in source |
| --- | --- |
| Automatic Chart of Accounts with stable IDs/codes, rename in place, inactive-use guard and posting/grouping distinction | `windows/accounting.py` (`accounts`, `create_account`, `update_account`, `DEFAULT_ACCOUNTS`), `windows/static/accounting.js` COA section |
| Party master with stable IDs/codes and no automatic same-name merge | `windows/accounting.py` (`parties`, `party_mappings`, `create_party`, `link_party`) |
| Reviewed category and party-name proposals | `windows/accounting.py` (`ensure_account_mappings`, `party_from_text`, `review_mapping`), `windows/static/accounting.js` Mapping Review |
| Account ledger with brought-forward, running balance, filters, period totals and derived rows | `windows/accounting.py` (`ledger`), `GET /api/accounting/ledger` in `windows/app.py` |
| Party ledger with bills, payments, refunds, advances and reversals | `windows/accounting.py` (`party_ledger`) |
| Reused Excel/PDF ledger exports | `windows/accounting.py` (`export_ledger`) |
| Balanced, replay-protected journal postings and stable source identity | `windows/accounting.py` (`post_journal`, `accounting_operations`, `journal_digest`) |
| Bill liability and separate settlement payment/refund journals | `windows/payables.py` hooks into `accounting.on_bill`, `on_settlement`, `correct_bill`, `unlink_settlement` |
| Partial payments, reversal, archive and duplicate/race review | `windows/payables.py`, `windows/tests/test_payables.py` |
| Advances from existing booked register entries, with explicit reversal | `windows/accounting.py` (`create_advance`), `windows/static/accounting.js` advance sheet |
| Opt-in accounting Replace/Merge with stable IDs and no repeated duplicate events | `windows/backup.py`, `windows/accounting.py` (`merge_preview`, `merge`), `windows/static/features.js` |
| **Reviewed opening balances with a balanced reversible journal, visible reconciliation counterpart, idempotent Save and duplicate-safe Merge** | `windows/accounting.py` (`opening_balances`, `set_opening_balance`, `_reverse_opening_journal`), schema 8 in `windows/store.py`, `windows/static/accounting.js` Opening Balances section, `windows/tests/test_accounting.py` |
| Quiet Precision light/dark UI, visible Save/Cancel, scrollable sheets and host-only gate | `windows/static/accounting.js`, `windows/static/quiet_precision.css`, `LOCAL_ONLY_PREFIX` in `windows/app.py` |

## Still missing

| Roadmap item | Exact gap |
| --- | --- |
| Customer invoices and receipts | `PARTY_KINDS` contains `customer` and the COA contains `receivables`, but there is no invoice/receipt document, posting hook, UI, partial allocation or audit trail. |
| Credits / credit notes | No credit-note record or journal source exists. `on_settlement()` handles payment and refund only. |
| Cash/bank accounts and transfers | Default `cash` and `unresolved_source` accounts exist, but there is no transfer record or journal that moves money between cash/bank accounts. No reconciliation flag is stored. |
| Bank reconciliation | No statement import, match, cleared/uncleared state or reconciliation report exists. |
| Trial balance | No endpoint or screen sums debit and credit by account for a period. |
| Profit and loss | No P&L report exists. Expense rows are derived and income accounts have no posting source yet. |
| Balance sheet | No balance-sheet report exists. The account types alone are not a statement. |
| Project reporting | Party ledger rows carry register and posting-account context, but there is no project-scoped income/expense/advance summary or statement. |
| Generic journal correction | Corrections exist for bills, unlinked settlements and opening balances. There is no reviewed correction screen for arbitrary posted journals. |

## Next batch recommendation

The stated functional foundation (automatic COA, stable parties, account/party ledgers, balanced journals, reviewed opening balances and audit-safe corrections for the current record types) is now present and verified on this branch. The next roadmap item is **customer invoices and receipts**. Do not start it until this opening-balance batch is reviewed, and re-run this existing-vs-missing reconciliation immediately before that change.

Customer invoices introduce income and receivables, so the next batch must define, from source and from owner review: how an invoice posts a receivable and income, how a receipt reduces the receivable, how partial allocations and credits behave, and how every invoice/receipt is counted once. No revenue or cash entry may be inferred from expense-register totals. Keep the batch in a separate isolated branch and draft PR, with a verified pre-migration backup and recovery drill for any schema change. No package, signing, publication, merge or live installation.
