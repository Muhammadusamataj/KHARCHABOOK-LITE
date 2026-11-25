# KharchaBook Lite | v0 design brief

Use this standalone brief to explore a professional business UI for a local-first expense register. All example data is fictional. Deliver a reviewable frontend prototype with mock state and a reusable visual token sheet.

## Design direction

Create a restrained accounting workspace with high information density where useful, clear totals, strong keyboard focus, legible tables and compact, predictable navigation. Use a neutral canvas, teal primary action, separate warning/error styles, consistent spacing and light/dark themes. Use tabular numerals for money. Layouts should cover 1280 px desktop, 480 px compact Windows and 392 px mobile. Keep contrast and document overflow testable at narrow widths.

| Screen | Show with synthetic data | Required behavior |
| --- | --- | --- |
| Dashboard | Plot 08 and General, November spend Rs 211,380, review queue and recent expenses | Quick Add stays visible. Review and balance are clearly labeled. |
| Voucher and New Expense | Plot 08, voucher V-1048, date 24 Nov 2026, Cement delivery, amount Rs 38,400 | Date, Description and Amount sit together. Optional quantity/rate, supplier and receipt details are disclosed on demand. Include Save & New, pending, invalid, retry and dirty Back variants. |
| Registers | Plot and General tables with dates, descriptions, categories, amounts and balances; Plot adds voucher and quantity | Preserve entry context during navigation. Clearly distinguish selected amount from filtered total. Compact widths may use cards. |
| Accountant and reports | Trial balance with totals that balance and three entries still awaiting review; source period 24 Nov 2026 | Show arithmetic balance and review status separately. Keep export actions and date scope visible. |
| Receipts | Synthetic V-1048 receipt; phone copy, checking, verified, unavailable and failed states | State the owner and source. Show verification only after the proposed integrity result. Use a focus-returning viewer. |
| Android home and financial views | Read-only Windows snapshot, last successful sync, queued phone entries and offline states | Separate confirmed amounts from pending entries. Show Unavailable when no snapshot exists. Preserve system Back and TalkBack as validation items. |

## Interaction details

- Invalid description, amount and date show persistent field-linked messages and return focus to the first invalid field.
- Dirty Back proposes Keep editing and Discard draft. Preserve values until the choice is made, then restore focus to a meaningful destination.
- Pending save disables both submit actions, shows a status, and retains the draft on a known pre-write failure. A lost reply needs a separate uncertainty state and backend contract.
- Existing keyboard shortcuts, report/export scope and original attachment bytes remain acceptance requirements. Use browser mock handlers and fictional entries in this design exploration.
- Return the browser prototype, responsive/token notes and a list of proposed behavior changes for review. Keep the prototype independent of any application backend or deployment.
