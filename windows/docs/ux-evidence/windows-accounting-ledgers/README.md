# Windows accounting ledgers — disposable UI evidence

These captures come from `windows/tests/e2e_accounting.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, vouchers and amounts are synthetic.

- `accounting-coa-light.png` — Chart of Accounts after an account was created, renamed, deactivated and reactivated. The stable code stayed `5001`.
- `accounting-ledger-dark.png` — the same account ledger in dark mode, including the brought-forward amount, voucher `ACC-1`, debit/credit columns, running balance and Excel/PDF actions.
- `accounting-party-ledger.png` — party ledger showing invoice `ACC-BILL-1` and payment `ACC-PAY-1`; the payment row shows its reviewed `Cash & Bank` source and zero outstanding balance.
- `accounting-merge-reviewed.png` — Backup Merge completion with accounting opt-in, showing already-present accounting records and no duplicated financial events.

The automated run also checked 480 px scroll containment, visible Save/Cancel, keyboard dismissal of the Backup Verify dialog, light/dark switching, and that a second Merge left `/api/accounting/state` byte-for-byte unchanged. `test-evidence.txt` records the focused commands and results.
