# Windows project report — disposable UI evidence

These captures come from `windows/tests/e2e_projectreport.cjs` against a freshly created, loopback-only SQLite database in installed Microsoft Edge. All names, references and amounts are synthetic. No live data, installed application or signing key was touched.

- `project-report.png` — the Project Report tab in the Accounting workspace. A single register (project) is scoped from the same reviewed account-ledger rows the P&L and balance sheet use: income from posted invoice journals, expenses from reviewed register classifications and posted bill journals, and outstanding contractor advances from the reviewed advances account. Every figure reconciles with that project's account ledger; no cash, capital or balancing figure is inferred from register totals. The register menu opens the report for the current project directly.

The automated run reviewed the Material category to a real expense account, captured a synthetic Rs 1,200 register expense, and posted one Rs 5,000 customer invoice on the project and one Rs 3,000 invoice on a second project. It confirmed income `Rs 5,000`, expenses `Rs 1,200`, net `Rs 3,800`, and that the second project reported its own `Rs 3,000` income independently. It asserted that switching the register selector never changed a register, that an unreviewed classification is disclosed rather than guessed, and that the 480px narrow-window layout has no horizontal overflow. `test-evidence.txt` records the full command results.

This batch is source-level private review only. No package, signing, version bump, release publication, live installation, production-data change or branch merge was performed. No schema change was needed.
