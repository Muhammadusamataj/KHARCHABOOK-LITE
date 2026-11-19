# Windows trial balance — disposable UI evidence

These captures come from `windows/tests/e2e_trialbalance.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, references and amounts are synthetic. No live data, installed application or signing key was touched.

- `trial-balance.png` — the Trial Balance tab in the Accounting workspace. Debits and credits by account are summed from reviewed journal lines for the selected period, the totals row is balanced, and the register menu exposes the tab directly.

The automated run seeded one reviewed Rs 2,500 cash/bank transfer and one Rs 1,000 supplier bill (each posts one balanced journal), then confirmed the report totals `Rs 3,500` debit and `Rs 3,500` credit with a `Rs 0` difference. It then added a raw Rs 900 register expense and asserted that the trial balance total stayed `Rs 3,500` — register totals are never inferred as journal lines — while the register view itself was unchanged by applying the report. Date filters were applied and the 480px narrow-window layout was checked for horizontal overflow. `test-evidence.txt` records the full command results.

This batch is source-level private review only. No package, signing, version bump, release publication, live installation, production-data change or branch merge was performed. No schema change was needed.
