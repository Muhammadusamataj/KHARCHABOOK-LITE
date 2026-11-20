# Feature 3 - Bank statement CSV/Excel import (Edge e2e evidence)

Disposable loopback-only database and server (`QP_DISPOSABLE=1`, fresh `KHARCHABOOK_HOME`/port). No live data, no signing key. Synthetic account and statement rows only.

## What this shows
- **Import statement file** (CSV/Excel) into existing Bank Reconciliation with preview, column mapping, and explicit confirm.
- **Duplicate-safe:** possible duplicates (existing or repeated in file) and warnings are flagged and require review; invalid rows cannot be imported. User confirms before saving.
- **Evidence only:** imported lines become external bank statement evidence (uncleared). Nothing is posted to the books and nothing is matched automatically; register expenses/journals unchanged.

## Screenshots (1280x720 and 480px, light + dark)
- `import-preview-light-1280.png`
- `import-preview-dark-1280.png`
- `import-preview-light-480.png`
- `import-preview-dark-480.png`
- `after-import-light-1280.png`
- `after-import-dark-1280.png`
- `after-import-light-480.png`
- `after-import-dark-480.png`

## Test
- `windows/tests/e2e_bank_statement_import.cjs` (Playwright/Edge, `QP_PLAYWRIGHT` package). Seeds a reviewed bank account and one existing statement line, uploads a synthetic CSV with a possible duplicate, new rows, a warning-flagged row, a repeated row, and an invalid row, verifies preview/mapping/duplicate flags and review, confirms import, and asserts no register expense/journal change and uncleared evidence-only lines, at 1280 and 480 in light and dark.
- Evidence captured on a fresh disposable server; see commit/PR notes for run details.
