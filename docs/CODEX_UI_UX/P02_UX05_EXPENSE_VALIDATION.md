# UX-05 | Full expense editor validation lacks correction text

**12/12 sampled full-editor description, amount and date errors showed a field highlight with no correction text.** All 22 invalid submissions in the audit were blocked. Focus moved to the invalid field, no expense or payable write was sent, and both synthetic register snapshots stayed identical.

Baseline Windows 2.7.11, source `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`, Chromium at 1280 × 800, light and dark. Isolated Plot and General registers. Used blank Description, negative amount and blank date in New Expense; invalid quantity was sampled for Plot. Quick Add was tested with empty Description and negative amount.

| Input and path | Cases | Observed feedback |
| --- | ---: | --- |
| Quick Add blank description or negative amount | 8 | Visible correction text toast and field focus |
| New Expense blank description, negative amount, blank date | 12 | Focus and invalid field highlight; no error toast or linked description |
| New Expense invalid Plot quantity | 2 | Text toast and field focus |

The tested invalid fields had an `invalid` class but no `aria-invalid` attribute or linked correction text. This is DOM evidence. Narrator and TalkBack were outside the run.

**Reproduce:** Open a synthetic Plot or General register, choose Add Expense, enter a description and a negative amount, then Save. The amount field is focused and the row is not saved, but the error has no associated correction text. Compare Overview Quick Add with the same negative amount.

**Impact and proposed acceptance:** Medium. A user may have difficulty diagnosing what to correct. An approved UI change should give fields a concise persistent error, expose invalid state and associate the error with the field, while preserving input values, focus and write prevention. Verify it in both themes with keyboard and screen reader. Preserve existing amount parsing and accounting semantics.

[Per-case results](evidence/windows-invalid-expense/results.json) · [Standalone Chromium harness](evidence/windows-invalid-expense/check.cjs) · [Comparison image](evidence/windows-invalid-expense/expense-validation-comparison.jpg)

![Quick Add versus full-editor feedback for a negative amount](evidence/windows-invalid-expense/expense-validation-comparison.jpg)

Relevant source: `windows/static/app.js:378–386` (Quick Add) and `1458–1468` (editor validation). Independent preparatory evidence for P02-M03-N03, P02-M12-N02 and the defect backlog. Formal dependencies remain open.
