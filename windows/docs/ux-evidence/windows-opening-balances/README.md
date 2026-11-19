# Windows opening balances — disposable UI evidence

These captures come from `windows/tests/e2e_accounting.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, vouchers and amounts are synthetic. No live data, installed application or signing key was touched.

- `accounting-opening-balances.png` — the Opening Balances section after a `Rs 50,000` cash balance was reviewed (revision #1), then corrected to `Rs 70,000` (revision #2). Each review posts one balanced journal against the visible `Opening Balance Offset (reviewed)` counterpart; the earlier review is reversed, not overwritten.
- `accounting-coa-light.png` — Chart of Accounts in light mode, with the posting accounts that can receive a reviewed opening balance.
- `accounting-ledger-dark.png` — an account ledger in dark mode. With a period starting after the effective date, the reviewed amount appears as brought-forward and reconciles with its journal source.

The automated run also exercised Save/Cancel visibility, keyboard dismissal and narrow-window reachability. `test-evidence.txt` records the focused commands, the migration/rollback drill and the results.
