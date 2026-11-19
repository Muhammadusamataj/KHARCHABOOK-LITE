-- KharchaBook data format 0 (v1 / v2.0) -> 2 (v2.1). Applied by store.migrate(); documentation only.
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, action TEXT NOT NULL,
  entity TEXT NOT NULL, entity_id TEXT, ledger_id TEXT, summary TEXT DEFAULT '', before TEXT, after TEXT, batch TEXT,
  source TEXT DEFAULT 'desktop');
CREATE INDEX IF NOT EXISTS idx_history_entity ON history(entity_id);
CREATE INDEX IF NOT EXISTS idx_history_ledger ON history(ledger_id, id);
CREATE INDEX IF NOT EXISTS idx_history_batch  ON history(batch);
CREATE TABLE IF NOT EXISTS app_meta(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS idx_expenses_desc ON expenses(description);
ALTER TABLE ledgers  ADD COLUMN is_sample INTEGER NOT NULL DEFAULT 0;   -- 1 = sample, 2 = suspected old demo data
ALTER TABLE expenses ADD COLUMN updated_at TEXT;
-- app_meta: db_id (random), created_version
PRAGMA user_version = 2;
