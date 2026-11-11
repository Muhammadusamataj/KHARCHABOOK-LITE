# Database migrations

KharchaBook uses one SQLite file, `%USERPROFILE%\KharchaBookLite\kharchabook.sqlite3`. The format version is stored in `PRAGMA user_version`.

| Data format | App versions | Change |
|---|---|---|
| 0 | 1.x, 2.0 | `ledgers` and `expenses` |
| 2 | 2.1 | `history` and `app_meta`; `ledgers.is_sample`, `expenses.updated_at` |
| 3 | 2.2 | `categories`; `expenses.subcategory`, `expenses.rate` |
| 4 | 2.3 | `attachments` (bill/receipt metadata; files live in the `Attachments` folder) |

**The code is the source of truth.** Migrations are applied automatically by `store.migrate()` when the app starts. The `.sql` files here document exactly what it does, and can be used to inspect or test a database by hand. **Don't run them on real data instead of the app.**

How the app migrates:
1. If the database is older than the current format, it takes a snapshot with the SQLite backup API and saves it to `Backups\Safety\Before upgrade (data vN) <time>.sqlite3`.
2. It applies every step in one `BEGIN IMMEDIATE … COMMIT` transaction. On any error it rolls back and the app opens in recovery mode.
3. Steps are additive only: no column or table is dropped or renamed, and no existing value is rewritten. That's why an older app version still works after a rollback (2.0 on format 2, 2.1 on format 3 and 2.2.1 on format 4 were all tested).
4. A database from a newer app is opened as-is: `newer: true`, no downgrade attempted.

The v3 category seed is data, not schema. It inserts the default lists **and every category already used by existing entries** for each register type, so no entry is reclassified. The SQL file shows the shape; the Python adds the exact lists and generated IDs.
