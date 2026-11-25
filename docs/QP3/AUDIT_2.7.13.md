# KharchaBook Lite 2.7.13: UI/UX audit (Quiet Precision 3.0 baseline)

**Date:** 2026-11-25.
**Build:** main `5b98d79` (Windows 2.7.13), disposable sample book.
**Captures:** 42 screens × (1280 light, 1280 dark, 480 light) = 126 screenshots in this folder; `checks.json` holds the automated results.

## Automated checks
| Check | Result |
|---|---|
| Horizontal page overflow | **0 screens** |
| JavaScript page errors | **0** |
| Interactive controls without an accessible name | **0** |
| Touch targets under 24×24 px (480 px width) | "All registers" back link (every register/sheet), the Categories reorder/delete icon buttons (8), the hidden register picker in the expense/voucher sheets |

The foundation is sound: no broken layouts, no errors, labelled controls. The problems are **visual consistency, density and hierarchy**.

## Defect register (P1 = hurts daily work or trust, P2 = clearly unpolished, P3 = refinement)
| ID | Screen(s) | Problem | Pri |
|---|---|---|---|
| A1 | All pages | Four different header patterns: plain title (Overview/Registers/Attention/Deleted), "Title." plus uppercase overline (Reports/Accounts/Settings), and the Settings title repeated inside the panel ("Settings." then "SETTINGS / GENERAL · General") | P2 |
| A2 | Accounts (15 sections) | Five text layers before the data: page title + subtitle, tabs, help line, eyebrow, h2, paragraph. Data starts halfway down the screen. Long jargon paragraphs ("read from the same reviewed account-ledger source…") | P1 |
| A3 | Register | 6 bordered header actions; **7 KPI tiles in two rows**, some repeating each other (Total project cost vs Total plot acquisition + Construction); a filter row of 7 controls | P1 |
| A4 | Overview | Decorative ring artwork in the total card (both themes); the hero number is larger than it needs to be | P2 |
| A5 | Payables, Receivables | Six empty aging boxes showing "—" even when there are no bills or invoices; the empty state should lead with the first action | P2 |
| A6 | Bank reconciliation | Dead end: opens only an error toast ("Add a reviewed cash/bank account…") with no button to fix it | P1 |
| A7 | Voucher sheet | Rate column broken: the "—" rate and "Per 1" basis inputs stack inside one grid cell, out of line with the row | P1 |
| A8 | P&L, Project report, Journal corrections | Empty tables show only a tiny centred info icon | P2 |
| A9 | Balance sheet / TB | Negative amounts shown as "Rs -1,700" while other places use "−"; there is no single negative-number convention | P2 |
| A10 | Every date input | Native inputs show "mm/dd/yyyy" (US) while the app displays dates as "25 Nov 2026" | P3 |
| A11 | Dialogs | Sizes are inconsistent: Credits is small, Payables is wide, Project File/Schedule are oversized. The primary button is sometimes ringed and sometimes plain | P2 |
| A12 | Project File | Cards nested inside cards inside a sheet; heavy | P2 |
| A13 | Reports | The preview shows a large black box while the PDF loads | P2 |
| A14 | Categories | Small reorder/delete icon buttons (<24 px) | P2 |
| A15 | 480 px Accounts | Tab groups clip ("Trial Balanc", "Maj…") with no scroll affordance | P2 |
| A16 | 480 px Register | Tool buttons wrap into three uneven lines | P2 |
| A17 | 480 px expense sheet | Footer wraps: Save drops onto its own line under Cancel / Save & New | P2 |
| A18 | All pages | The sample-data banner repeats on every screen at full height | P3 |
| A19 | Needs Attention | Sparse cards with no counts of what needs review | P3 |

## What is already good (keep)
- Expense form, essentials first (2.7.13), and the Accounts grouping.
- Clear labels and tabular numerals.
- Calm teal accent and a consistent dark theme.
- The mobile tab bar with a central "+".
- Sample-data safety messaging.

## QP3 plan (implemented in small releases)
1. **Global system:**
   - one page-header component (title + one-line purpose + actions; no repeated titles),
   - one KPI tile, filter bar, empty state, dialog sizes (S/M/L) and footer layout,
   - negative-number style,
   - 44 px touch targets on small screens,
   - removal of the decorative ring.
2. **Register:** a single summary strip (3 key figures + "more"); header actions grouped (Add Expense primary, Export menu, Project menu); a compact filter bar with "More filters".
3. **Accounts:** a short title and the section help on one line; report sections get a compact header; KPI tiles and filters unified; real empty states.
4. **Sheets:**
   - Payables/Receivables empty state,
   - Bank reconciliation guidance,
   - voucher rate column fixed,
   - Project File flattened,
   - reports loading state.
5. **Android:** the same tokens and patterns, then a device check by the owner.
