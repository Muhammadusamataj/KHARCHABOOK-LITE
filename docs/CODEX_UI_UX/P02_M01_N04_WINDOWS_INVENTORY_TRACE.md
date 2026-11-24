# P02-M01-N04 | Windows inventory trace

**IN_PROGRESS.** Started after P02-M01-N03 was verified. This Codex-owned trace links 64 synthetic register cases to the PR #90 inventory screen IDs, renderer selectors, pinned source, test IDs and screenshots. It covers SCR002 and SCR003. The original OpenCode inventory is referenced as the ID source.

- [64-row register trace](P02_WINDOWS_REGISTER_TRACE.csv)
- [N03 screenshot matrix](P02_M01_N03_WINDOWS_SCREENSHOT_MATRIX.md)
- [N02 rendered control census](P02_WINDOWS_RENDERED_CONTROLS.csv)

| Coverage | Selector and source |
| --- | --- |
| SCR002 Plot and SCR003 General | `?view=ledger&id=…`, register shell and totals; table and compact cards. [app.js:429](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L429) · [app.js:464](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L464) · [app.js:479](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L479) · [app.js:764](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L764) |
| Empty | `#tbody .empty` or `#mlist .empty`; zero-count marker. [app.js:764](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L764) |
| Populated and dense | `#tbody tr[data-id]` or `#mlist .m-row`; dense compact view has `[data-action="m-more"]`. [app.js:764](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L764) |
| Error and retry | `#view h3` and `[data-action="retry"]`; synthetic 503 and recovery. [app.js:188](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L188) · [app.js:210](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L210) · [app.js:2401](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L2401) |
| UX-04 | Browser Back over open New Expense from either register. Reproduced Chromium regression tracked separately from the passing register-state matrix. [See runtime evidence](P02_M01_N02_WINDOWS_RUNTIME.md#ux-04--browser-back-leaves-a-stale-expense-editor--p02-m01-n02). |

Trace validation: 64 unique case IDs and 32 rows per register. Full N04 acceptance still needs the other Windows inventory items and their evidence cross-references.
