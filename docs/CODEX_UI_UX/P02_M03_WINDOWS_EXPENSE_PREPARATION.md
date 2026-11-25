# P02-M03-N01 | Preparatory Windows expense journey evidence

**Preparatory evidence.** The formal predecessor P02-M02-N04 remains BLOCKED_ENV. This independent disposable check covers standard expense entry and does not close P02-M03-N01.

Baseline `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`. The loopback fixture ran under a fresh J: temp database with two synthetic registers. For each register, entered Date, Description and Amount through Quick Add using Enter, then used Save & New from the full editor. No receipt upload, attachment write or sync route ran.

| Test | Expected | Actual |
| --- | --- | --- |
| plot-quick-add-keyboard | 1 row · 2026-11-24 · Rs 475 | PASS · 1 exact row · 375 ms |
| plot-save-and-new | 1 row · 2026-11-24 · Rs 640 | PASS · 1 exact row · 905 ms |
| general-quick-add-keyboard | 1 row · 2026-11-24 · Rs 475 | PASS · 1 exact row · 337 ms |
| general-save-and-new | 1 row · 2026-11-24 · Rs 640 | PASS · 1 exact row · 784 ms |

Save & New reset the Description field and returned focus. The browser observed exactly two expense POSTs per register. All four assertions exited 0. The local server logged window-placement disconnect noise during navigation. Measurements are one sample each and do not constitute a performance baseline.

[Harness](evidence/windows-expense-journey/check.cjs) · [Per-case log](evidence/windows-expense-journey/results.json)
