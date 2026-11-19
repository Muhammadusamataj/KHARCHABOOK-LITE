# Windows easy accounting: disposable UI evidence

These screenshots come from `windows/tests/e2e_easyaccounting.cjs`, run in installed Microsoft Edge against a freshly created, loopback-only SQLite database. All names and amounts are synthetic. No live data, installed application or signing key was touched.

- `summary-before-check-light.png`: the new **Summary** tab, which now opens first in Accounts. The health card confirms that the register total adds up, with every entry counted once. It also lists what needs a quick check: 4 categories not yet linked to an account, and entries that don't say whether they were paid by cash or bank. The buttons are "Use suggested accounts" and "Check one by one".
- `summary-after-check-dark.png`: the same page after one-click suggested accounts, in the dark theme. Running costs are Rs 274,950, plot/property bought is Rs 399,000 (kept as property, not a cost), and the two add up to the Rs 673,950 register total. It also shows spend per register, where the money went (each head links to its entries), and plot/property purchases.
- `trial-balance-with-register.png`: Trial Balance with register entries included by default. It is balanced, and each account notes how many lines came from register entries. "Journals only" shows the previous journal-only view.
- `summary-narrow-480.png`: the Summary at 480 px with no sideways page scroll.

## What the automated run checked

1. Summary is the default tab.
2. "Use suggested accounts" asks for confirmation first (nothing changes on the first click), then checks all 4 categories.
3. The API summary reconciles, keeps the plot purchase as an asset, and matches Profit & Loss.
4. Trial Balance with register entries is balanced; "Journals only" leaves register entries out.
5. The dark theme renders.
6. There is no horizontal overflow at 480 px.
7. There are no page errors.
8. Register entries and totals are byte-for-byte unchanged afterwards.

Unit tests: `windows/tests/test_easyaccounting.py` (4 tests).

This batch is source-level private review only. No package, signing, version bump, release, live installation, production-data change or merge was performed. No schema change was needed.
