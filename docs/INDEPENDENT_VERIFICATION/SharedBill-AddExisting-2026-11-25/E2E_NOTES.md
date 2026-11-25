# Edge e2e scope and advisories

All runs used disposable `KHARCHABOOK_HOME` roots, fresh Edge profiles, loopback `127.0.0.1`, synthetic receipts and no installed app or live data.

## Applicable suites

Generic runner: all `windows/tests/e2e_*.cjs` except the two documented below. Evidence: `evidence/candidate-e2e-generic.log`, `candidate-e2e-final-remaining.log` and per-test `evidence/e2e-<name>.log` files.

## Advisories / exclusions

### `e2e_project_dialog_scroll.cjs` — cold-start timeout advisory

The unchanged suite sets `page.setDefaultTimeout(5000)`. In this environment the **first** `page.goto` of a fresh Edge browser repeatedly exceeded 5 seconds; all later cases and the final ledger-row/total guard passed. Repeated unchanged runs, a server pre-warm trial and an Edge warm-up trial all showed the same first-load timeout, so it is an environment startup threshold, not an app regression.

A **temporary adapted copy** changed only that line to 30 seconds and passed all 8 cases plus the ledger guard (`evidence/project-dialog-coldstart-adapted.log`, exit 0). The copy was deleted immediately; the committed test file is unchanged.

### `e2e_quiet_precision_final_gates.cjs` — historical/pinned, not applicable

This suite is pinned to a packaged **2.6.7** app expected to offer signed **2.6.8** from a historical GitHub feed, and requires an extra `QP_HOME` variable. The exact candidate is Windows **2.7.14**. The independent QP3 baseline also excluded this suite for the same reason. It was not counted as a candidate regression.

### `e2e_daily_expense_windows.cjs` — dedicated harness

This suite requires `KB_DAILY_DISPOSABLE=1`, `KB_FIXTURE_DATE` and a fixed loopback port 19053, so it cannot run through the generic runner. It is run separately with `run-special-e2e.ps1` (adapted from the P00-M09-N03 harness).
