# KharchaBook Lite design system (Quiet Precision) — P03 specification

Status: **approved for the slices shipped in Windows 2.7.12/2.7.13 and Android 1.0.11.** The owner delegated design decisions in writing on 2026-11-25 ("jo tumhe theek lagta hai woh karo, ijazat hai"). Larger route or behaviour changes outside this document still need a new owner decision. The source of truth is the CSS in `windows/static/app.css` and `windows/static/quiet_precision.css`, plus the Android `www/app.css`. This document describes those files; it does not replace them.

## 1. Principles (P03-M01)
- **Simple first.** The owner's daily task is an Excel-like entry: Date, Description, Amount, and when relevant Voucher, Quantity/Rate, Supplier and Receipt. These stay on top and are reachable by keyboard.
- **Predictable.** Existing routes, shortcuts (`N` new expense, `1`/`2`/`3` navigation), Save & New, multi-line voucher ("Several items?") and control names stay where users expect them.
- **Private.** Nothing on screen implies cloud or sharing; phone data is labelled READ ONLY and shows its "Last synced" time.
- **Beautiful through restraint.** One accent hue (teal), quiet neutrals, real typographic hierarchy, light and dark designed together.
- **Two depths.** The owner sees *Daily* (Summary, Stock Count, Payroll). Professional depth (*Reports* and *For your accountant*) is one click away and never forced on the owner.

**Controls that must not disappear:** Add Expense/`N`, Quick Add row, Save, Save & New, Cancel, Several items?, Add Bill or Receipt, register picker in the form, Reports' Download PDF, Excel, Open & Print, Backup, Software Updates, Pair Phone, Recently Deleted.

## 2. Tokens (P03-M02)
Defined on `:root`, redefined for `prefers-color-scheme: dark` (unless `data-theme="light"`) and again for `data-theme="dark"`:
- **Surfaces:** `--bg`, `--surface`, `--surface-2`, `--sidebar`, `--fill`, `--fill-2`, `--fill-3`, `--line`, `--line-2`.
- **Text:** `--text`, `--text-2`, `--text-3`.
- **Accent:** `--accent` `#0b7a75` (dark `#2bb3a7`), plus `--accent-hover`, `--accent-soft`, `--accent-text`, `--on-accent`.
- **Status:** `--danger`, `--danger-soft`, `--success`, `--success-text`.
- **Shape:** radii `--r-sm` 7, `--r` 10, `--r-lg` 14, `--r-xl` 18; shadows `--shadow-1..3`; focus ring `--focus`.
- **Motion:** `--ease`, `--ease-out`.

Approach: **additive only.** New UI uses existing tokens (2.7.12/2.7.13 added no new colour). A change is reverted by deleting the added selectors.
Selectors touched by shipped slices:
- `.qp-expense-more` and `.qp-expense-lede` (expense form),
- `.ac-tabgroups`, `.ac-tabgroup`, `.ac-tabgroup-title` (accounting navigation),
- `.ac-intro > div` and `.ac-tb-toggle` (Trial Balance at 480px),
- `.field-error` / `.field-msg` reuse `.danger` (validation).

## 3. Typography (P03-M03)
- **Face:** Inter variable (bundled, offline), falling back to the platform UI font.
- **Sizes:** body 14px/1.45; labels 12–13px weight 550–650; section titles 21px; page titles via `.title`; eyebrows 10.5–11px uppercase, letter-spacing .06em.
- **Numbers:** `.num` and `.money` use `tabular-nums`, so amounts in tables align. Long PKR amounts wrap inside their cell and never clip; table columns keep `Rs` and figures together.
- **Language and zoom:** text is English with Roman Urdu notes. Layouts reflow at 200% zoom: the Codex `FOCUS_ZOOM_CHECKS.md` ran 28 checks, and layouts are checked at 480px.

## 4. Layout and density (P03-M04)
- **Desktop:** sidebar (`--side-w` 236px) plus a fluid content column. Sheets and dialogs max out at about 760px and become full-width below 760px.
- **Forms:** 6-column `form-grid`. Essentials use `c6` (Description) and `c2` (Amount, Category, Date); they stack on phones (`m-full`).
- **Tables:** comfortable rows; numeric columns right-aligned. The selected total and the filtered total are shown separately (search audit, 17/17).
- **Pinned vs scrolling:** sheet header and footer (Save/Cancel) stay pinned and the body scrolls (`e2e_expense_dialog_scroll`). The page never scrolls sideways; checked at 480px, including the Trial Balance fix in 2.7.12.

## 5. Colour and status (P03-M05)
- Every financial status carries **text plus shape**, never colour alone: chips "Needs review", "Paid", "Partially paid", "Linked entry deleted", "Register entry deleted"; the "✓ Everything adds up" card. Danger and success always come with a word.
- **Contrast:** the Codex workflow checks sampled text at ≥5.27:1 (light) and ≥7.24:1 (dark) (`workflows/ACCESSIBILITY_CHECKS.md`).
- **High contrast / reduced transparency:** the sidebar's translucent background falls back to a solid `--sidebar` colour. Forced-colours mode keeps native borders because controls are real `input`, `select` and `button` elements.

## 6. Navigation (P03-M06)
- **Windows destinations:** Overview (1), Registers (2), Accounts, Needs Attention, Reports (3), Recently Deleted, Settings (,).
- **Accounting:** 15 sections in three groups (2.7.13):
  - **Daily:** Summary, Stock Count, Payroll.
  - **Reports:** P&L, Balance Sheet, Project Report, Trial Balance, Account Ledger, Party Ledger.
  - **For your accountant:** Chart of Accounts, Opening Balances, Party Master, Mapping Review, Journal Corrections, Audit Log.
- Tab names and roles did not change, so links, tests and habits keep working.
- **Back:** browser Back with an unsaved entry asks before leaving (UX-04, 2.7.12). Android Back behaviour is on the owner's phone checklist.

## 7. Overview and dashboard states (P03-M07)
- Figures show their period and source. An empty book shows the sample-data and "add first register" path.
- The Accounts Summary shows a review card when categories or paid-from are unknown; it never guesses.
- Phone insight screens show READ ONLY, "Last synced", and stale/offline states (Codex `android-snapshot-status`, Android 1.0.10/1.0.11).

## 8. Entry form (P03-M08, shipped 2.7.13)
1. On top: Description; Amount (Rs); Category; Date; Type (Expense/Adjustment); Payment (Paid now / Unpaid (udhaar) / Part payment); Add Bill or Receipt.
2. **"Voucher, quantity, rate & discount (optional)"** fold: Voucher with same/next-voucher chips, Qty, Rate, Rate basis, Discount, Include in Plot Cost, Paid from. It opens by default in **Plot** registers, is folded in **General** registers, and remembers the owner's last choice per register type. Any filled value or validation error opens it.
3. Templates, Accounting links and Supplier details stay folded below.

**States:**
- Field errors appear under the field with `aria-invalid` and `aria-describedby` (UX-05).
- Save is disabled while saving, so a double submit is impossible.
- A restored draft shows a "Discard" link.
- Keyboard: `N` opens the form; Enter saves; Esc closes. Save & New and "Several items?" are unchanged.

## 9. Tables and reports (P03-M09)
- Report period: reversed custom dates show a linked error, hide figures and disable PDF/Excel/Print; the server also refuses them (UX-07).
- Changing the register keeps focus on the selector (UX-08).
- A register with no results shows the empty state and keeps brought-forward and closing figures (Codex `report-states`).
- Large books: 20k-entry fixture: `/api/meta` 152 ms, `/api/dashboard` 49 ms, ledger 516 ms (`test_performance_large_book`).

## 10. Bills, payments and parties (P03-M10)
- Bill rows show amount, paid and remaining, and a "Needs review" chip when a linked payment entry changes.
- Original voucher and date are always visible. Drilldown opens the bill; edits go through explicit correction/reversal, never silent overwrites.
- Aging shows the aged total, plus "Needing review" and "All outstanding" totals (2.7.12).

## 11. Receipts and attachments (P03-M11)
- Each receipt shows its name, owner (entry/bill) and SHA status. Missing or corrupt files are named, never shown as success.
- On the phone, a new selection clears the old preview and download state is per sheet (UX-06a/b, Android 1.0.11).
- Unpaid bills keep their receipt until the first real payment (PR #74).

## 12. Android sync and insights (P03-M12)
- States: pending, sending, saved locally, waiting for Windows confirmation, synced, conflict, removed device. "Synced" only after Windows acknowledges.
- Insight screens are READ ONLY, with source and Last synced; with an old Windows they keep the last verified figures and never guess (android test suite 26/26).

## 13. Motion (P03-M13)
- Short transitions only: sheet open/close about 170 ms; hover and press. `prefers-reduced-motion` turns them off.
- No animation covers Save, errors or amounts. There are no looping animations, so lower-end PCs are not taxed.

## 14–15. Screen comps (P03-M14/M15)
- **Desktop:** Codex Quiet Precision 2.0 gallery: 19 concept views and 38 light/dark renders (`docs/CODEX_UI_UX/prototypes/quiet-precision-2`).
- **Current 2.7.13 captures (light/dark, 1280/480):** `J:\KharchaBook_Dev\QA\Design-Review-2026-11-25\new`.
- **Mobile:** Codex Android gallery (392px). Real-device checks are listed separately as owner checks, never claimed from browser previews.

## 16. Components (P03-M16)

| Component | Markup / selector | States | Keyboard and accessibility | Responsive |
|---|---|---|---|---|
| Sheet (dialog) | `.scrim > .sheet` with `role="dialog"`, `aria-modal`, `aria-labelledby` | open, closing, dirty (asks on browser Back) | Focus trapped (Tab wraps), Esc closes, focus returns to opener | Centred, max-height `100vh-48px`; at ≤760px slides up from the bottom, max-height 92vh, pinned footer |
| Optional fold | `details.qp-expense-more` / `.qp-expense-templates` / `#exSupplierDetails` | open, closed, auto-opened by value or error | Native `summary` toggle (Enter/Space) | Full width (`c6`) |
| Segmented choice | `.seg` with buttons and `aria-pressed` | pressed, not pressed | Buttons in a labelled `role="group"` | `.seg.full` stretches; text wraps |
| Field + error | `.field > label[for] + .input`; `.field-msg.danger[role=alert]` | normal, invalid (`.invalid`, `aria-invalid`, `aria-describedby`), disabled | Label click focuses the field; the error is announced | `m-full` stacks below 760px |
| Chip / status | `.chip`, `.pill` (good/warn) | Paid, Partially paid, Needs review, Linked entry deleted | Text always present (never colour only) | Wraps inline |
| Tabs (accounting) | `.ac-tabgroups > .ac-tabgroup > [role=tablist] > button[role=tab][aria-selected]` | selected, hover, focus-visible | Named tablists (`aria-labelledby` group title) | Groups stack at ≤720px; each list scrolls sideways |
| Table | `.tbl` / `table` with numeric `.num` cells | empty, no results, selected rows | Header cells; tabular numerals | Wrapped in `overflow-x:auto` containers |
| Toast | `toast({text, err})` | info, error | Polite live region | Bottom centre |
Controls are plain `button`, `input`, `select`, `details` and `dialog`-role sheets with visible focus (`--focus`). Each shipped slice has a regression test:

| Slice | Test |
|---|---|
| Report states | `e2e_trialbalance` and report checks |
| Validation | `test_accounting_audit_fixes`, e2e |
| Expense form | `e2e_expense_dialog_scroll`, `e2e_expense_templates`, `e2e_daily_expense_windows` |
| Grouped tabs | `e2e_accounting` (`getByRole('tab')`) |

Revert strategy: each slice is one commit with additive CSS; `git revert` that commit.

## 17–18. Decisions and GO/NO-GO (P03-M17/M18)
- **Approved and shipped:** UX-03/04/05/07/08/09, O-01, the expense-form disclosure, grouped accounting tabs and the Android receipt viewer.
- **Rejected or backlog:** the full Quiet Precision 2.0 re-skin of every screen. It stays a reference until real-user feedback asks for it.
- **Financial source code:** no financial calculation changed in any UI slice. The accounting fixes were separate, independently audited commits.
- **GO** for the shipped slices. The next slice is chosen from owner feedback after using 2.7.13 and from the phone checklist results.
