# UX-04 | Browser Back with an unsaved expense

**Reproduced in 8/8 dirty-editor cases.** Registers renders behind the open expense editor. The editor retains the unsaved date, description and amount, and focus stays inside it. Browser Back alone sends no expense write.

Baseline `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`, Windows 2.7.11, Chromium. Disposable Plot and General, 480 and 1280 × 800, light and dark. Each case entered a synthetic description, Rs 765, and 17 Nov 2026 before invoking browser Back from the register. The run awaited the Registers heading before measuring the overlay.

| Check | Result |
| --- | --- |
| Browser Back | **8 FAIL.** Destination was Registers, with the original editor and draft still visible. Focus remained in `#exDesc`; both register row snapshots remained unchanged and zero expense POSTs occurred. |
| Cancel or Escape from stale overlay | **6 PASS for dismissal and row integrity.** Overlay closed, no write occurred, and focus moved to the document body in all six. The original opener was on the departed register route. |
| Explicit Save from stale overlay | **2 OBSERVED**, 1280 dark. The user-triggered save posted exactly one synthetic row into the original register. The other register stayed unchanged, and the route remained Registers. |

**Owner impact.** Registers and a still-actionable editor coexist after Back. A user can save into the original ledger from this stale context. This audit observed neither automatic save nor a cross-register write.

[Per-case JSON](evidence/windows-dirty-back/results.json) · [Harness](evidence/windows-dirty-back/check.cjs) · [Original UX-04](P02_M01_N02_WINDOWS_RUNTIME.md#ux-04--browser-back-leaves-a-stale-expense-editor--p02-m01-n02)

![Dirty Plot and General dialogs over the Registers destination](evidence/windows-dirty-back/dirty-back-plot-general.jpg)

## Proposed acceptance for an approved fix

Agree on the dirty Back behavior with the owner. A route change should resolve the active editor and preserve its register context. A dirty form should retain user-entered values until the chosen discard/keep policy resolves them. Back alone must cause zero expense requests. Once navigation resolves, restore focus to the opener when it is still mounted, or a meaningful destination target after route change. Retest clean and dirty windows, explicit Save, Cancel, Escape, Forward, narrow layouts and attachment drafts in the approved test scope.

Relevant source: `windows/static/app.js:155–162` (route history), `188–202` (render), `2151–2172` (sheet / focus) and `1506–1530` (submit). This adds regression evidence for P02-M08-N02 and the modal focus slice of P02-M12-N02. Their formal dependencies and remaining coverage stay open. The harness exited 0 after recording the expected product failures; the initial harness selector ambiguity was corrected before this run.
