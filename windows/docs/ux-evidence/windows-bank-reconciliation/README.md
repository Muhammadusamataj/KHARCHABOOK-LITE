# Windows bank reconciliation — disposable UI evidence

These captures come from `windows/tests/e2e_bankrecon.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, references and amounts are synthetic. No live data, installed application or signing key was touched.

- `statement-uncleared.png` — a `Rs 2,500` money-out statement line recorded against reviewed Bank A. It is external evidence only: the line is `Uncleared`, the book side shows the reviewed transfer posting, and the register is unchanged.
- `statement-cleared.png` — the same line cleared against the exact reviewed posting. The statement and book net money-out movements agree (unexplained difference `0`), and the register is still unchanged.

The automated run also asserted after each event that the register's expenses were byte-for-byte identical to the pre-change snapshot, exercised reversing a clearing and a confirmed archive, checked narrow-window (480px) reachability with no horizontal overflow, and performed an opt-in Restore → Merge that adds each statement line/match once and reports existing records instead of duplicating them. `test-evidence.txt` records the full command results, including the schema v11 → v12 migration and rollback drill on disposable data.

This batch is source-level private review only. No package, signing, version bump, release publication, live installation, production-data change or branch merge was performed.
