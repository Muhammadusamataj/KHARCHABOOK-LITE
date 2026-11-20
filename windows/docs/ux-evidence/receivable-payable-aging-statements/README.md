# Feature 2 - Receivable/payable aging and statements (Edge e2e evidence)

Disposable loopback-only database and server (QP_DISPOSABLE=1, fresh KHARCHABOOK_HOME/port). No live data, no signing key. Synthetic parties, bills, invoices, receipts, and payments only.

## What this shows
- **Outstanding by age** on Payables and Receivables lists: 0-30 / 31-60 / 61-90 / 90+ days derived from each document's existing due date (read-only). Future-due treated as current (0-30). **No due date** and **Needs review** are shown separately and never guessed into age buckets. Paid/archived items excluded from aging totals.
- **Supplier/Customer statement** (Excel/PDF) available for reviewed/linked parties, reusing existing ledger/export sources (no invented figures). Unlinked names are disclosed (statement not offered until linked to one party record).

## Screenshots
- payables-aging-light-1280.png (1280x720, light)
- eceivables-aging-light-1280.png (1280x720, light)
- eceivables-aging-dark-1280.png (1280x720, dark)
- payables-aging-light-480.png (480px, light)
- eceivables-aging-dark-480.png (480px, dark)

## Test
- windows/tests/e2e_receivable_payable_aging_statements.cjs (Playwright/Edge, QP_PLAYWRIGHT package). Seeds aging cases via API, verifies aging totals/exclusions, opens Payables/Receivables list dialogs, checks aging and statement UI and no horizontal overflow at 480px, captures screenshots in light and dark.
