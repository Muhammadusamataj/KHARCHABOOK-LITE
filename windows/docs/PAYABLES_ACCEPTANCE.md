# Windows payables and partial payments acceptance

## Existing behavior to reuse

Supplier History groups named supplier expenses within the selected register. It reads posted expenses and opens their original vouchers and receipts. It does not track bills, due dates or amounts owed.

Contractor Agreements already use existing expenses as payments or advances. In a disposable Plot, an Rs 2,000 advance plus an Rs 3,000 payment less an Rs 500 return yielded Rs 4,500 paid, Rs 2,000 in advances, Rs 3,500 due against an Rs 8,000 certification and Rs 5,500 outstanding against an Rs 10,000 agreement. Linking the same payment to another agreement and linking a different register's expense were both rejected. Saving the agreement left ledger rows and totals unchanged. Evidence is J:/kb-windows-combined/payables-existing.log. The production entry points are project_file.commitments and project_file.save_commitment at GET/PUT /api/plot-commitments.

## New workflow

Record a supplier invoice or contractor bill in its register with a party, original bill reference, description, invoice date, optional due date and net payable amount in whole rupees. Store it independently from expenses. It can be created without a voucher number and without posting an expense. An optional contractor agreement reference provides context and must belong to the same register. Do not infer new payables from historic agreements, expenses or supplier-name matches.

One bill can have multiple payments. For a payment already recorded, explicitly pick the existing same-register expense. Linking preserves the expense ID, voucher, amount, timestamps and receipt. For a payment being recorded now, use the existing expense validation and duplicate review. An explicitly confirmed new payment posts its expense and settlement in the same transaction. If a possible duplicate is the same real payment, offer the existing expense. The bill itself never posts as an expense, and changing its outstanding status never posts on its own.

A posted expense may fund only one payable in the first implementation. A payment already linked to the same bill is shown once. If the expense also belongs to the related contractor agreement, the two views reference the same entry; the ledger contains one expense. Keep invoice liabilities separate from contractor agreement estimates and from booked spend so project totals never add both. Do not silently change existing agreement links.

## Financial invariants

- Effective paid amount is the sum of confirmed payment links minus confirmed reversals. An outstanding balance equals bill net amount minus effective paid. UNPAID means zero applied, PARTIAL means positive applied below net, and PAID means an exact settlement. Reject excessive payments or excessive reversals.
- Represent reversals as linked, explicit adjustment entries when money moved. An audit-only correction of an incorrect association never rewrites an original expense. The expense and its historical voucher remain visible in the ledger.
- Settle inside one database transaction. Identify a request with a stable operation ID and verify its content. A retry gets the prior result and creates zero extra expenses, links or audit records. A reused ID with a different payload fails. Concurrent actions must recheck outstanding amount and payment identity while holding the write transaction.
- Append payable changes to durable history with before/after values and IDs. A posted payment link retains the expected register, direction, amount and stable entry ID. If a payment is removed, reassigned or financially changed through another path, show the payable as needing review and prevent another settlement until it is reconciled. Reopening a previously deleted valid row restores its association by ID, subject to the same checks.
- Bill edits cannot silently create an overpayment or rewrite a settlement. Archive a bill with explicit confirmation. Preserve historical payment links and ledger rows. A bill with applied payments requires review before it can be treated as cancelled.
- Exports, ledger totals, budgets, receipt hashes, mobile edit permissions and sync remain based on the existing ledger. Keep unpaid balances out of expense and cash-spent totals.
- Prefer additive SQLite tables with explicit uniqueness for invoice, settlement and operation IDs. Do not populate them from live books. Before any schema change, require a verified pre-migration backup including attachments. Run the migration atomically. Add a generic compatibility check or safe recovery procedure for returning to the previous executable.

## Backup and restore

Replace restores the bill, settlement history and associated expense/receipt state from the same verified snapshot. Verify that every active link resolves or is marked for review. For Merge, preview the incoming bills and payment links. Use the restore plan's verified register and entry mappings and check payment direction, amount and ownership again inside the transaction. Preserve local bill changes and live payment links on conflict and show what was skipped. A second Merge of the same backup cannot introduce another bill, payment or expense. A missing or ambiguous link must never become a recorded payment by inference.

## Tests to write before enabling

| Scenario | Expected result |
| --- | --- |
| Create an Rs 10,000 bill with a due date | UNPAID, Rs 10,000 outstanding, original ledger unchanged |
| Link an existing Rs 2,000 expense | PARTIAL, Rs 8,000 outstanding, same ledger identities and total |
| Explicitly post another Rs 3,000 | One new expense and one settlement, Rs 5,000 outstanding |
| Reuse the request ID or race two final payments | Retry returns one original result; overpayment is rejected atomically |
| Apply the final Rs 5,000, then an Rs 500 return | PAID then PARTIAL, Rs 500 outstanding, net spending reflects the posted adjustment once |
| Try to link an expense from another bill/register | No writes, clear rejection |
| Edit or delete a linked expense and then restore it | The changed payment is flagged, no silent re-post, original association can be verified by ID |
| Correct a wrong association or archive a paid bill | Explicit auditable action, original financial records retained |
| Restore encrypted Replace and Merge with conflicting links | Exact verified Replace; Merge retains local conflicts, reports skips, and repeated Merge is idempotent |
| Open a populated previous version and verify migration and recovery | Original IDs, vouchers, creation timestamps, totals and receipt SHA-256 match; legacy expenses remain historical |
| Use an unpaid balance in supplier and contractor views | Clear distinction between billed, paid, outstanding and posted register spend |

The draft implements desktop-only create/list/settle APIs. Focused tests cover unpaid bill creation, linked and new payments, racing payments, duplicate review, request-ID reuse, full settlement, reversal, cross-register and duplicate-link rejection, missing linked entries, verified pre-migration backup failure, and encrypted Replace. The draft now has a Windows register menu, bill editing, audit-only payment correction, archive and opt-in Merge. A linked reversal must be corrected before its original payment. A correction that would leave a negative or overpaid balance is rejected. After accounting entry changes, the bill shows Needs review and the user can correct its link. There is no published release containing the workflow.

Before releasing schema 6, confirm the package creates and verifies a complete pre-migration backup. The previous executable is schema 5 and cannot open upgraded books. If rollback is needed, preserve a verified copy of the current schema 6 books first. Rehearse opening the pre-upgrade state in a disposable installation. Do not replace newer live books with the earlier snapshot without owner's review.
