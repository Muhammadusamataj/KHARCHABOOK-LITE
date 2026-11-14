-- KharchaBook data format 3 (v2.2) -> 4 (v2.3). Applied by store.migrate_v4(); documentation only.
-- Bill & receipt attachments: metadata here, files in <data>\Attachments\<aa>\<sha256><ext>.
-- No FOREIGN KEY to expenses on purpose: deleting an entry is recoverable, and its attachments must
-- survive until the entry is restored.
CREATE TABLE IF NOT EXISTS attachments(
  id TEXT PRIMARY KEY,              -- permanent random id (travels with backups; merge matches on it)
  expense_id TEXT NOT NULL,
  sha256 TEXT NOT NULL,             -- content hash = stored file name
  ext TEXT NOT NULL,                -- .jpg .png .webp .pdf (from the real content type)
  name TEXT NOT NULL,               -- display name (sanitised)
  mime TEXT NOT NULL,
  size INTEGER NOT NULL,
  width INTEGER, height INTEGER,
  created_at TEXT NOT NULL,
  deleted_at TEXT,                  -- soft delete (Recently Deleted); purged after 30 days
  source TEXT DEFAULT 'desktop',    -- desktop | phone | restore
  batch TEXT);                      -- merge batch (for Undo)
CREATE INDEX IF NOT EXISTS idx_attachments_expense ON attachments(expense_id, deleted_at);
CREATE INDEX IF NOT EXISTS idx_attachments_sha ON attachments(sha256);
PRAGMA user_version = 4;
