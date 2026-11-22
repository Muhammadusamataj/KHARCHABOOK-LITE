# Windows customer invoices and receipts — disposable UI evidence

These captures come from `windows/tests/e2e_receivables.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, references and amounts are synthetic. No live data, installed application or signing key was touched.

- `receivable-unpaid.png` — a new customer invoice for `Rs 5,000`. The invoice records what the customer owes; it is a receivable, not register spending. An income posting account was reviewed on the document, so no review notice is shown.
- `receivable-partial.png` — after a `Rs 2,000` receipt, the same invoice shows `Partially paid` with `Rs 3,000` outstanding. Revenue is recognised only from the explicit invoice and cash only from the explicit receipt — never inferred from expense totals.
- `receivable-paid.png` — a second `Rs 3,000` receipt brings the invoice to `Paid` with `Rs 0` outstanding. The receipt history is kept in full.

The automated run also asserted after each posting that the register's expenses were byte-for-byte identical to the pre-change snapshot, exercised invoice edit, a reversing refund, a reversible receipt-link correction, narrow-window (480px) reachability with no horizontal overflow, and an opt-in Restore › Merge that adds each invoice once and reports existing records instead of duplicating them. `test-evidence.txt` records the full command results, including the schema v8 → v9 migration and rollback drill on disposable data.

This batch is source-level private review only. No package, signing, version bump, release publication, live installation, production-data change or branch merge was performed.
