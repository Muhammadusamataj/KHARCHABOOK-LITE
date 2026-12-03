# Migrations

**Nothing in this folder runs.** These four `.sql` files are historical notes for data formats 0-5,
kept because they explain the shape of the early tables. They are not executed by the app, the
installer, the tests or `store.py`.

The real, additive migrations live in `windows/store.py`:

- `BASE_SQL`, `V2_SQL`, `V3_SQL` ... - the table definitions for each step
- `migrate_v3()` ... `migrate_v13()` - the Python steps `store.migrate()` calls in order
- `SCHEMA_VERSION` - the current data format (13)

To add a migration: raise `SCHEMA_VERSION`, add its line to `FIRST_APP_FOR_DATA`, add a step (additive only, never drop or
rewrite a money column), call it from `migrate()`, and add a test in `windows/tests/` that opens an
older database and asserts `PRAGMA user_version` and the money totals.
