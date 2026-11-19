# Accounting gap analysis — source verified 2026-11-19

This analysis precedes the next implementation batch as required by `docs/MASTER_GOAL.md`. It separates what the reviewed source already does from what is still missing. It is not a completion percentage and does not change acceptance gates.

Source checked: `codex/windows-accounting-ledgers` at `93aabbf`, schema 7, plus its base `codex/windows-payables` at `aaf3683`.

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
| Quiet Precision light/dark UI, visible Save/Cancel, scrollable sheets and host-only gate | `windows/static/accounting.js`, `windows/static/quiet_precision.css`, `LOCAL_ONLY_PREFIX` in `windows/app.py` |

## Still missing

| Roadmap item | Exact gap |
| --- | --- |
| Reviewed opening balances | There is no opening-balance table, API or sheet. The `opening` shown by `ledger()` is derived from earlier journal lines only. No person can record a reviewed opening balance as of a chosen date. |
| Customer invoices and receipts | `PARTY_KINDS` contains `customer` and the COA contains `receivables`, but there is no invoice/receipt document, posting hook, UI, partial allocation or audit trail. |
| Credits / credit notes | No credit-note record or journal source exists. `on_settlement()` handles payment and refund only. |
| Cash/bank accounts and transfers | Default `cash` and `unresolved_source` accounts exist, but there is no transfer record or journal that moves money between cash/bank accounts. No reconciliation flag is stored. |
| Bank reconciliation | No statement import, match, cleared/uncleared state or reconciliation report exists. |
| Trial balance | No endpoint or screen sums debit and credit by account for a period. |
| Profit and loss | No P&L report exists. Expense rows are derived and income accounts have no posting source yet. |
| Balance sheet | No balance-sheet report exists. The account types alone are not a statement. |
| Project reporting | Party ledger rows carry register and posting-account context, but there is no project-scoped income/expense/advance summary or statement. |
| Generic journal correction | Corrections exist for bills and unlinked settlements only. There is no reviewed correction screen for arbitrary posted journals. |

## Next batch recommendation

Implement **reviewed account opening balances** first. It completes the missing item in the stated functional foundation and does not require inventing income, cash or capital.

Minimum acceptance for that batch:

1. Additive schema change with a verified pre-migration backup and a rollback drill on disposable data.
2. Store an account opening balance with effective date, debit/credit side, amount, note, reviewer timestamp and stable revision.
3. Post a balanced journal with a dedicated, visible reconciliation counterpart; never infer a balancing entry from register totals.
4. Require explicit review before the opening balance affects a ledger; keep the previous revision in history and reverse it rather than overwriting it.
5. Make Save idempotent with an operation ID and make repeated backup Restore/Merge add no duplicate opening-balance journals.
6. Show it in the Quiet Precision Accounts workspace with visible Save/Cancel and light/dark support.
7. Prove that account ledger opening/brought-forward and period totals reconcile with the journal source, and that no historical expense value or receipt byte changes.
8. Keep this batch in a separate isolated branch and draft PR. No package, signing, publication, merge or live installation.

Do not start customer invoicing, credits, transfers or statements before this batch is verified and reviewed.
