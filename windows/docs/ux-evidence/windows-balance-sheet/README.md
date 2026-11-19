# Windows balance sheet — disposable UI evidence

These captures come from `windows/tests/e2e_balancesheet.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, references and amounts are synthetic. No live data, installed application or signing key was touched.

- `balance-sheet.png` — the Balance Sheet tab in the Accounting workspace. Assets, liabilities and equity are read from the same reviewed account-ledger rows the P&L uses, so each figure reconciles with its account ledger and retained earnings equals cumulative P&L net. The accounting equation holds only because every posted journal and derived reviewed row balances — no plug, cash, capital or balancing figure is inferred from expense-register totals. The register menu exposes the tab directly.

The automated run reviewed the Material category to a real expense account, captured a synthetic Rs 1,200 register expense, posted one Rs 5,000 customer invoice and recorded a reviewed Rs 10,000 opening cash balance, then confirmed the equation balanced (difference `0`), retained earnings `Rs 3,800` tied to P&L net, and the opening-balance offset disclosed as `Rs -10,000`. It asserted that applying the as-of report never changed the register, that the register view was unchanged apart from capturing the expense, that unreviewed amounts are disclosed rather than guessed, and that the 480px narrow-window layout has no horizontal overflow. `test-evidence.txt` records the full command results.

This batch is source-level private review only. No package, signing, version bump, release publication, live installation, production-data change or branch merge was performed. No schema change was needed.
