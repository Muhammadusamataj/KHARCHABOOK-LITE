# Windows profit and loss — disposable UI evidence

These captures come from `windows/tests/e2e_profitloss.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, references and amounts are synthetic. No live data, installed application or signing key was touched.

- `profit-loss.png` — the Profit & Loss tab in the Accounting workspace. Revenue is summed from posted income journals, expenses from reviewed register classifications and posted bills, and the net profit/loss is the difference. Every figure reconciles line for line with its account ledger, and the register menu exposes the tab directly.

The automated run reviewed the Material category to a real expense account, captured a synthetic Rs 1,200 register expense and posted one Rs 5,000 customer invoice, then confirmed revenue `Rs 5,000`, expenses `Rs 1,200` and net profit `Rs 3,800`. It asserted that no cash, capital or balancing figure was inferred from register totals, that the register view was unchanged by applying the report, that an unreviewed classification is disclosed rather than guessed, and that the 480px narrow-window layout has no horizontal overflow. `test-evidence.txt` records the full command results.

This batch is source-level private review only. No package, signing, version bump, release publication, live installation, production-data change or branch merge was performed. No schema change was needed.
