# Candidate evidence notes — Windows 2.7.13 / Android 1.0.11

This review did not create, sign, publish or install a release. It verified the already-published baseline from source and public feeds, and inspected the existing local candidate evidence where a gate cannot be reproduced from source alone.

## Windows Sandbox upgrade

- Evidence: `J:\KharchaBook_Dev\QA\Windows-2.7.13-Candidate\upgrade\sandbox-evidence\result.txt`
- Result: `PASS`
- The same folder contains the sandbox `test.log`, UI screenshots and the staged 2.7.12 → 2.7.13 inputs.
- This gate was not rerun by this independent review because it requires a Windows Sandbox session and the published candidate already carries the result.

## Edge e2e candidate evidence

- `e2e-final`: 36 test logs; 31 clean, 5 had first-run assertion/timeout noise.
- `e2e-final2`: clean reruns for `e2e_shared_bill`, `e2e_quiet_precision_project_tools`, `e2e_quiet_precision_remaining`, `e2e_credits`, `e2e_bankrecon`, `e2e_cashbank` and `e2e_payables`.
- This independent review additionally ran the runbook core tests and QP3-specific tests from the verification branch on disposable homes; results are in `evidence/`.

## Performance candidate evidence

- Evidence: `J:\KharchaBook_Dev\QA\Windows-2.7.13-Candidate\perf_results.txt`
- Fixture: 5,000 entries, 4 registers, disposable.
- Reported p50: cold start 2578.9 ms; dashboard 25.3 ms; meta 114.3 ms; register 73.5 ms; trial balance 5.7 ms; P&L 205.8 ms; Excel export 54.6 ms.
- Not independently rerun in this baseline pass; treat as candidate evidence, not a fresh measurement by this reviewer.

## Python 201 claim

- Evidence: `J:\KharchaBook_Dev\QA\Windows-2.7.13-Candidate\python-logs\step2.log` shows `Ran 201 tests`, `OK (skipped=4)`.
- This reviewer ran the runbook command set (156 OK / 4 skipped) and then all 32 non-`test_sync` modules (226 OK / 4 skipped). The counts differ because they are different module selections, not a contradiction in outcomes.
