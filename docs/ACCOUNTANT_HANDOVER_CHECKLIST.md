# Accountant handover checklist (pending external verification)

**Status: PENDING — no professional accountant has reviewed real books.** This is a
source-verified procedure for that future review, not a claim that the reports are already
professionally approved. It uses the same read-only APIs and fields the automated tests use.
Windows 2.7.10 is the released build; PR #74 (unpaid-bill receipt export fix) is only tested
source and is **not installed**.

## What identity to record

Reports are account-level aggregates calculated from the journal/ledger source. The source
has **no persisted report serial number**, so do not invent one. For every checked figure
record: report type, `from`/`to` or `as_of`, register (`ledger_id`) if scoped, account
`code`/`name`, amount and the exported PDF/XLSX file name + generation date if one was made.
That tuple is the report identity a reviewer can reproduce.

## Read-only surfaces used in the Windows app

| Purpose | Route | Fields that matter |
| --- | --- | --- |
| Trial balance | `GET /api/accounting/trial-balance?from=...&to=...` | `rows[].code/name/debit/credit/balance/lines/needs_review`; `totals.difference`, `balanced`, `postings`, `review_required` |
| Profit & loss | `GET /api/accounting/profit-loss?from=...&to=...` | `totals.revenue/expenses/net`, `revenue[]`, `expenses[]`, `unclassified`, `unclassified_lines`, `review_required`, `posted_lines`, `derived_lines` |
| Balance sheet | `GET /api/accounting/balance-sheet?as_of=...` | `assets[]/liabilities[]/equity[]`, `totals.difference`, `balanced`, `review.unresolved_source/unresolved_classification/opening_balance_offset/needs_review` |
| Account ledger | `GET /api/accounting/ledger?account_id=...&from=...&to=...` | `rows[].date`, `reference` (voucher or `source_kind:source_id`), `description`, `debit`, `credit`, `running`, `source_kind`, `source_id`, `posted`, `needs_review`, `reversal_of` |
| Party ledger | `GET /api/accounting/party-ledger?party_id=...` | `rows[].kind`, `source_id`, `reference`, `date`, `amount`, `running`; unpaid and part payments stay separate |
| Journal register | `GET /api/accounting/journals?from=...&to=...&ledger_id=...` | `journals[].source_kind/source_id/date/description/needs_review/reversal_of/corrected/balanced`, exact `lines[].code/debit/credit/narration`, `review_required`, `unbalanced` |
| Ledger export | `GET /api/accounting/export?account_id=...&format=xlsx\|pdf` | Byte-identical export of the ledger rows above |
| Receipt ZIP | `GET /export.receipts.zip?ledger=...&from=...&to=...` | One copy per distinct attachment SHA; empty selection is reported as an error, never as an empty "all clear" |
| Audit history | `GET /api/accounting/audit-log?from=...&to=...&ledger_id=...` | Append-only `at/action/entity/entity_id/summary/source/batch` |
| Attachment evidence | `/api/expense/<id>/attachments`, `/api/payables/<bill>/attachments`, `/api/attachment/<id>` | Owner, `name`, `sha256`, exact bytes; receipt SHA is not embedded in report rows, so tie it through the source ID/owner |

## Drill-down procedure for every report figure

1. **Reconcile the report itself.** Trial balance `balanced=true` and `totals.difference=0`;
   balance sheet `balanced=true`; P&L `revenue - expenses = net`. If a report is not
   balanced, stop — do not explain the gap as an estimate.
2. **Expand one account row.** For a TB/P&L/BS account code, pull the account ledger for the
   same period. Sum the ledger `debit`/`credit` for that account and confirm it equals the
   report row's debit/credit or amount. `posted` rows come from balanced journals; derived
   reviewed register rows are marked as such and must not be double counted.
3. **Trace the ledger row to its source.** Match `source_kind` + `source_id` in
   `/api/accounting/journals`. Confirm the journal is `balanced`, its `source_date` and
   `description` match the ledger row, and its lines show the expected accounts/debits/
   credits. For a derived expense row, use `reference` (original voucher or entry id) and
   the owner-facing entry; do not expect a journal that was never posted.
4. **Recover the original owner facts.** Check the entry/bill/payment's original date,
   description, amount, voucher, quantity/rate, supplier and ledger id against the ledger
   row. Grouping/ungrouping must not have changed an original ID, quantity, category,
   voucher or history.
5. **Verify the receipt bytes.** From the source ID, list attachments on that entry/bill and
   read the file by id. Compare the stored `sha256` with the bytes and with the receipt ZIP
   entry. One physical receipt shared by several lines must appear once by SHA, not once per
   line. In the released 2.7.10 build, bill-less Shared Bill export counts must not claim a
   receipt that does not exist.
6. **Check missing facts before accepting a number.** `needs_review`,
   `review_required`, P&L `unclassified` and the balance-sheet `review` fields must be read
   as disclosures. Unknown payment source is represented by the unresolved-source posting
   and `needs_review`; there is no literal "missing payment source" field and no invented
   cash/bank line. An unreviewed classification is shown as `unclassified`, not guessed as
   an expense. Opening-balance offsets are disclosed, not silently netted away.
7. **Inspect corrections.** A corrected journal keeps its original lines plus a compensating
   reversal (`reversal_of`, `corrected`), and audit history keeps the append-only change
   record. A payable unlink marks the settlement as unlinked while the moved receipt stays
   with the real payment entry and the settlement history still names the bill.
8. **Keep the evidence.** Save the report identity from above, the account-ledger excerpt,
   journal id/source, voucher/date, attachment SHA/ZIP name, review flags and export file.
   Record results in `PROGRESS.md`.

## Stop rules

- Stop if totals are unbalanced, a report row cannot be expanded into the account ledger,
  a journal is missing for a posted row, or a SHA/byte comparison fails.
- Stop if an unresolved source/classification/opening-balance item was presented as a
  confirmed figure. Missing facts must stay visible for owner/accountant review.
- Stop if an original ID/date/voucher/amount changed without an audit-history correction, or
  if a reversal overwrote the original journal.
- Do not call the handover "professionally reviewed" until a named accountant records the
  result. Windows tests, Sandbox upgrades and owner confirmation of daily use are separate
  evidence classes and do not substitute for this review.

## Automated support already in source (not a substitute)

`windows/tests/test_accountant_handover.py` runs on disposable data and ties one supplier
bill → staged receipt → first real part payment → account/party ledger → trial balance/P&L/
balance sheet → original voucher/date → receipt SHA-256 → review flags. Reversal, unlink,
backup/restore/merge and receipts-ZIP coverage live in
`windows/tests/test_unpaid_bill_receipt.py`. These tests pass on the PR #74 source branch;
they do not prove a real-books accountant review or a released build.
