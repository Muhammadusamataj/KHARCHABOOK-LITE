# Architecture guards (owner-approved, 2026-12-02)

The owner approved six structural improvements. They are in place so that whole classes of
mistakes found by the deep audits cannot come back. Read this before changing money, phone or
release code.

## 1. Books self-check (`windows/integrity.py`)
Every money document owns its journals: bill, bill payment link, invoice, receipt, credit note,
cash/bank transfer, contractor advance, opening balance. Whatever happened to it, the net effect
of its journals on every account must equal what the document says now (its latest posting while
active; nothing once archived, reversed or unlinked), and that posting must carry the document's
amount. Every journal balances. One register entry is at most one of "bill payment" or
"contractor advance", and neither once deleted.

`app.py` runs `integrity.check()` before each change (POST/PUT/DELETE) and again inside the
change's own transaction just before it commits (`store.Conn.before_commit`). A change that adds a
new difference, or changes an existing one, is rolled back with "Nothing was saved ...". Old
differences already in a book never block unrelated work; `GET /api/accounting/books-check`
lists them. Emergency switch: environment `KHARCHABOOK_BOOKS_GUARD=0` (never in normal use).
New money document? Add it to `integrity.check()` and to `tests/test_books_guard.py`.

## 2. Phone access is deny-by-default (`windows/phone_access.py`)
A signed-in phone browser may use only the routes in `REMOTE_ROUTES`; everything else answers
"This can only be done on the main computer". A new route is computer-only until someone adds it
on purpose. `tests/test_phone_routes.py` reads every real route and fails if the table names one
that does not exist. A phone may undo only its own entry batches; every batch undo first makes a
safety copy.

## 3. One command runs every check (`tools/checks/check_all.py`)
`python tools/checks/check_all.py` (quick) or `--full` (adds every Windows browser test and the
Android integration and screen tests). Disposable data only, each test in its own folder and port.
`RESULT: PASS` is required before any merge, `--full` before any release. The GitHub workflow
`.github/workflows/checks.yml` runs the same command once the GitHub account's billing allows
Actions to start.

## 4. Smaller files
Self-contained parts of `app.py` live in their own files: `phone_access.py` (who may do what
from a phone), `winshell.py` (Windows helpers with no app state), `integrity.py` (books
self-check). Route handlers stay in `app.py` on purpose: moving them into modules that import
`app` would create a second copy of the app's state when it runs as `python app.py`.
New code goes into a named module, not into `app.py`.

## 5. One set of rules for desktop and phone
The phone app no longer has its own copy of the description reader: `android/src/core/assist.js`
imports `windows/static/assist.js` at build time. The phone's rate-basis arithmetic is checked
against the Windows file itself on 1,080 cases (`android/test/shared_rules.mjs`); receipt reading
and description rules keep their existing Python-parity tests (`receipt.mjs`, `assist.mjs`).

## 6. One agent per area (`docs/WORK_LOCKS.md`, `tools/checks/work_lock.py`)
Claim an area before changing it; only the holder of `release` versions, signs and publishes;
never build on another agent's uncommitted files; `main` equals what is released.
