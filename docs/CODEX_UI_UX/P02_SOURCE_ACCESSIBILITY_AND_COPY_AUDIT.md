# P02 — Independent source label-association and Trial Balance copy audit

**Date:** 2026-11-24 PKT · **Baseline:** `93eaff01960aaf100a8b33d3d899e3c8eacf5a22` · **Evidence kind:** source-level inspection, not a screen-reader or installed desktop accessibility test. **Source file modifications:** none.

## Method and result

Independent GitHub source scan covered the **14 files** named in [the 1,796-occurrence control index](P02_WINDOWS_CONTROL_INDEX.csv): `accounting.js`, `analysis.js`, `app.js`, `attach.js`, `bankrecon.js`, `cashbank.js`, `construction_schedule.js`, `credits.js`, `features.js`, `index.html`, `login.html`, `payables.js`, `project_file.js` and `receivables.js`, all under `windows/static/`.

A targeted regex matched **157 literal adjacent label → input/select/textarea patterns**. **14 source patterns** have a visibly adjacent standalone `<label>` but no explicit `for=…` on that label and no literal `aria-label` / `aria-labelledby` on the immediately following control. **12 are explicit-ID patterns** (three Inventory and nine Payroll); **two are dynamic data-map templates** for Bank Statement and Excel import, which can render multiple per-column selects. These counts are *patterns*, **not verified totals of rendered unlabeled controls**. Controls outside this regex are not covered by this scan.

The HTML `label` element only automatically labels a control when it wraps the control, or when its `for` matches the control `id`. A free-standing sibling label without `for` is not a programmatic association. A placeholder is not a reliable substitute for a visible, associated label. The exact accessibility-tree names and potential later JS association remain subject to runtime confirmation.

### Source-confirmed affected patterns

| Area | Source line(s) | Literal labels / IDs | What is visible in pinned HTML template | Confidence |
| --- | --- | --- | --- | --- |
| Inventory | [accounting.js L658–L660](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/accounting.js#L658-L660) | Register `invLedger`, New item name `invNewName`, Unit `invNewUnit` | `<label>…</label><select/input id=…>` without `for`; 3 patterns | Source-confirmed |
| Payroll — employee | [accounting.js L1325–L1327](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/accounting.js#L1325-L1327) | Employee name `payName`, Role `payRole`, Monthly salary `paySalary` | 3 adjacent sibling labels with no explicit association | Source-confirmed |
| Payroll — entry | [accounting.js L1331–L1336](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/accounting.js#L1331-L1336) | Employee `payEmp`, Type `payKind`, Month `payMonth`, Date `payDate`, Amount `payAmt`, Note `payNote` | 6 adjacent sibling labels with no explicit association | Source-confirmed |
| Bank statement column mapping | [bankrecon.js L186](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/bankrecon.js#L186) | Dynamic `STMT_LABEL[f]`, `select[data-map]` | One repeated dynamic HTML pattern; number of rendered selects depends on statement columns | Source-confirmed template |
| Excel import column mapping | [features.js L883](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/features.js#L883) | Dynamic `FIELD_LABEL[f]`, `select[data-map]` | One repeated dynamic HTML pattern; number of rendered selects depends on import fields | Source-confirmed template |

**UX-09 — missing explicit form-label association in Inventory/Payroll/import mapping:** proposed **P2 accessibility risk**, awaiting an actual Chromium accessibility-tree check and a screen-reader readout. These forms handle financial quantities and payroll entries, so any implemented correction must be presentation-only and preserve the stored field values, financial posting rules, navigation, keyboard input and legacy control IDs. Prefer semantic `for`/unique `id` associations or wrapped labels; for dynamic templates use unique stable IDs, `aria-labelledby`, or a verified accessible name. No production fix here.

**Important counterexample:** the scan also found dozens of properly associated `<label for="...">` patterns (the targeted 157 total includes 143 with literal explicit association or aria). This is not a claim that all app forms lack labels.

## UX-03 — Trial Balance wording overstatement confirmed in pinned source

`windows/static/accounting.js:37` defines the Trial Balance help copy as:

> A check that both sides of every entry add up. "Balanced" means all is well.

Source: [accounting.js L37](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/accounting.js#L37)

This is an **overbroad financial interpretation**. A Trial Balance's debit/credit equality checks arithmetic equality; it **does not** certify completeness, correct account categorization, missing items or real-books professional review. The [Windows visual baseline](P02_WINDOWS_VISUAL_EVIDENCE.md) reports this copy rendered in both themes; real user misunderstanding has **not** been measured.

Proposed minimal wording (for owner/design review, **not** applied):

> A Trial Balance compares debit and credit totals. Equal totals show arithmetic balance; they do not confirm that every transaction is complete or correctly classified. Review flagged items and supporting records.

Classify **UX-03 as SOURCE_CONFIRMED_COPY_RISK (P1 for financial clarity)**, not as a user-study-confirmed comprehension failure. In existing P02 audit records it was previously source-provisional; this is stronger evidence of the exact text but not a runtime user interpretation test.

## Proof and limitations

- Source signature: exact named pinned commit `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`. All 14 named files fetched from that ref; 157 adjacent label/field patterns scanned; 14 patterns identified without immediate `for` or `aria-label(ledby)`.
- The rendered-control census [P02_WINDOWS_RENDERED_CONTROLS.csv](P02_WINDOWS_RENDERED_CONTROLS.csv) has **822 observations**, not 822 unique permanent controls. Its `label_hint` field is not an accessibility-tree accessible-name measurement; blank hints in the census alone **do not prove missing accessible names**.
- This audit did **not** run Narrator, NVDA, TalkBack, Edge, a browser accessibility tree for these specific controls, or real user-comprehension trials.
- Do not claim UX-09 WCAG compliance failure conclusively without appropriate computed-name test. It is a reproducible **markup risk** in the pinned version.
- Both issues are pending review/implementation; no app source edited, no signed update or install, no financial data touched.

## Recommended follow-up checks

1. Chromium/Edge accessibility-tree inspection of every affected control: expected accessible name equals visible label; tab/Shift+Tab order and focus outline; keyboard operability. Test dynamic bank/Excel mappings with at least 2 synthetic headers.
2. On any correction preserve the same selector IDs and backend field mappings; no changes to payroll amount/dates, bank statement import meaning or inventory units.
3. Screen-reader confirmation on authorized hardware; maintain explicit `BLOCKED_ENV` if no eligible environment.
4. Owner approves clearer Trial Balance help copy before P04. Record before/after screenshot and no-regression acceptance.
