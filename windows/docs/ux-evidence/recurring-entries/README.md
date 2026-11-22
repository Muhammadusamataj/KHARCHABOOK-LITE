# Feature 4 - Recurring entries (Edge e2e evidence)

Disposable loopback-only database and server (`QP_DISPOSABLE=1`, fresh `KHARCHABOOK_HOME`/port per run). No live data, no signing key. Synthetic register and recurring templates only.

## What this shows
- **Recurring reminder (no silent posting):** Overview and Accounts Summary show due recurring entries (e.g. monthly rent/salary) and ask in plain words to post for the month. Nothing is posted automatically.
- **Explicit confirm only:** posting/skipping requires an explicit confirm click; posts a real expense entry via existing expense flow in a `recur-*` batch (reversible, recorded in History). Skip records the month without creating an entry.
- **Reversible / undo → re-due:** undoing the posting batch (History/batch undo) removes the posted entry and makes the month due again; it can be posted again.
- **Backup Merge (additive, opt-in):** recurring entries can be merged from a backup with **Add recurring entries from the backup** (`include_recurring`), additive only (no overwrite of local choices; mapped to existing/target registers).

## Screenshots (1280x720 and 480px, light + dark)
- `overview-due-light-1280.png` / `overview-due-dark-1280.png`
- `summary-due-light-1280.png`
- `summary-due-light-480.png` / `summary-due-dark-480.png`
- `after-post-light-1280.png` / `after-post-light-480.png`
- `after-undo-redue-light-1280.png`
- `restore-merge-recurring-light-1280.png`

## Test
- `windows/tests/e2e_recurring_entries.cjs` (Playwright/Edge, `QP_PLAYWRIGHT`). Uses a fresh empty disposable server per run. Seeds a synthetic register and recurring templates, verifies no silent posting, explicit confirm post/skip, History/batch undo reversibility (re-due), and restore merge with `include_recurring`. Captures 1280x720 and 480px in light and dark with no horizontal overflow.
