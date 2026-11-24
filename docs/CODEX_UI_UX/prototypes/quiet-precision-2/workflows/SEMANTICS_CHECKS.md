# Workflow prototype | Accessibility semantics

Chromium accessibility-role queries and ARIA snapshots verified 14 workflows in light/dark, with 1440 px Windows and 392 px phone viewports.

| Check | Baseline | Updated prototype |
| --- | --- | --- |
| Main landmark, screen heading, workflow selector, theme link | 28/28 | 28/28 |
| Accessible Search and PIN field names | 4/4 | 4/4 |
| Accounts, Trial Balance and Search table names and explicit column scopes | 0/6 | 6/6 |
| Overall cases | 22 PASS, 6 FAIL | **28 PASS** |

The prototype now uses each existing table heading as its accessible name, associates the existing scope footer through `aria-describedby`, and adds `scope="col"` to header cells. The final browser snapshot reports the names “Account balances”, “Trial balance” and “Matching entries”. Displayed labels, amounts and workflow controls were preserved.

This is browser accessibility-tree evidence. Native Android acceptance, interaction using Narrator/TalkBack and formal P03 acceptance remain pending.

[Baseline and final results](semantic-results.json) · [Harness](semantic-check.cjs) · [Prototype](quiet-precision-workflows.html)
