# Codex UI/UX autopilot

## Mission and ownership

Continue Quiet Precision 2.0 Windows and Android work on `codex/quiet-precision-2-ux`, draft PR #92, from PR #90 and Issue #91. Own P02 audit, P03 design and approved P04 UI work. OpenCode owns accounting, backend, sync, financial compatibility review and signed releases. Keep evidence and [TASKS.csv](TASKS.csv) in this directory. Preserve the source baseline, existing verified evidence, original data, receipt bytes and workflows.

## Resume each active session

1. Read this file, TASKS.csv, PRs #90/#92, Issue #91, and platform/project contracts. Check the remote branch head and compare the current source baseline.
2. Find the first runnable Codex nano in dependency order. Gather synthetic evidence and record actual status, source SHA, test results and blockers. Independent read-only exploration can continue when another lane is blocked.
3. Push only Codex-owned files to the dedicated branch, update the ledger with the actual evidence commit, and post Roman Urdu after each completed micro milestone. Proceed directly to the next safe task.
4. Keep P03 exploration provisional until the formal dependencies and owner review are satisfied. P04 begins only after relevant P01 PASS, exact owner approval and integration boundaries agreed with OpenCode. Production release operations follow the existing release authority.

## Checkpoint

- P02-M01-N04 verified. [24 Windows inventory rows](P02_WINDOWS_INVENTORY.csv) and [64 register screenshots](P02_M01_N03_WINDOWS_SCREENSHOT_MATRIX.md). Evidence `d1debddafa1cd05837a0ef6d98b2849d3b555637`.
- P02-M02-N01 through N03 verified. [Android routes](P02_M02_N01_ANDROID_ROUTES.md), [sheets](P02_M02_N02_ANDROID_SHEETS.md), [native versus browser](P02_M02_N03_ANDROID_ENVIRONMENTS.md). Evidence `9bb2350ca413172e7128aa06ad89bd03db15b738`. The 78/78 checks were browser-adapter checks only.
- Latest verified tracker checkpoint commit `524e5660cc82e661526014f9640f33759d6ad9ee`. [Machine-readable task ledger](TASKS.csv) records per-task evidence commits. Find the current head of `codex/quiet-precision-2-ux` in PR #92 on resume.
- First formal incomplete task is P02-M02-N04. Resume native route/gesture acceptance when an authorized disposable Android phone is available. Continue independent synthetic expense journey tests and provisional design meanwhile. [Expense journey groundwork](P02_M03_WINDOWS_EXPENSE_PREPARATION.md) · [20 repeat-run checks](P02_M03_WINDOWS_EXPENSE_REPEAT.md) · [17 search and totals checks](P02_M05_WINDOWS_SEARCH_TOTALS_PREP.md).
- OpenCode reports P01-M10-N02 verified after its attachment commit-order fix, P01-M11 verified and P01 at 52/72. PR #93 remains unmerged per the phase record. Local Edge launch still fails with Crashpad registration pipe error. Native Android Back, TalkBack, camera and real-device sync remain pending. UX-04 remains open and reproducible in [8 dirty-editor Back cases](P02_UX04_DIRTY_BACK.md). [UX-05](P02_UX05_EXPENSE_VALIDATION.md) records full-editor validation feedback gaps after 22 blocked synthetic submissions. P04 has no approved execution scope.
- [Initial designs](prototypes/quiet-precision-2/README.md) and [workflow concepts](prototypes/quiet-precision-2/workflows/README.md) have provisional review renders. [56 keyboard, contrast and reflow checks](prototypes/quiet-precision-2/workflows/ACCESSIBILITY_CHECKS.md) cover the workflow prototype. [28 CSS zoom and keyboard focus checks with a prototype-only input ring update](prototypes/quiet-precision-2/workflows/FOCUS_ZOOM_CHECKS.md) extend that evidence. [28 accessibility-tree checks](prototypes/quiet-precision-2/workflows/SEMANTICS_CHECKS.md) validate the prototype table naming adjustment. Design approval remains open.
