# Windows cash/bank accounts and transfers — disposable UI evidence

These captures come from `windows/tests/e2e_cashbank.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, references and amounts are synthetic. No live data, installed application or signing key was touched.

- `transfer-active.png` — a `Rs 2,500` transfer between two reviewed bank accounts. The source account shows `−Rs 2,500` and the destination `Rs 2,500`; one balanced journal posts a debit to the destination and a credit to the source. No register expense, voucher or balance changed.
- `transfer-reversed.png` — after reversing the transfer, both accounts return to zero. The original journal stays in history and a compensating reversal journal restores the balances.

The automated run also asserted after each posting that the register's expenses were byte-for-byte identical to the pre-change snapshot, exercised archive, narrow-window (480px) reachability with no horizontal overflow, and an opt-in Restore → Merge that adds each account/transfer once and reports existing records instead of duplicating them. `test-evidence.txt` records the full command results, including the schema v10 → v11 migration and rollback drill on disposable data.

This batch is source-level private review only. No package, signing, version bump, release publication, live installation, production-data change or branch merge was performed.
