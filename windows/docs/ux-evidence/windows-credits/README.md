# Windows customer credit notes — disposable UI evidence

These captures come from `windows/tests/e2e_credits.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, references and amounts are synthetic. No live data, installed application or signing key was touched.

- `credit-active.png` — a `Rs 3,000` credit note applied to an explicit `Rs 5,000` customer invoice. The invoice outstanding falls to `Rs 2,000` with no receipt and no register expense. The credit debits a reviewed income account and credits Accounts Receivable; no cash/bank account is involved.
- `credit-reversed.png` — after reversing the credit, the invoice returns to `Rs 5,000` outstanding. The original journal stays in history and a compensating reversal journal restores the receivable.

The automated run also asserted after each posting that the register's expenses were byte-for-byte identical to the pre-change snapshot, exercised archive, narrow-window (480px) reachability with no horizontal overflow, and an opt-in Restore → Merge that adds each credit once and reports existing records instead of duplicating them. `test-evidence.txt` records the full command results, including the schema v9 → v10 migration and rollback drill on disposable data.

This batch is source-level private review only. No package, signing, version bump, release publication, live installation, production-data change or branch merge was performed.
