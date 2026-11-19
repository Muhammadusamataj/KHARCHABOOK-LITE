-- Reference SQL for the additive Project File migration.
-- Production upgrades use store.migrate(), which first makes a consistent safety snapshot.
CREATE TABLE IF NOT EXISTS project_documents (
 id TEXT PRIMARY KEY,
 ledger_id TEXT NOT NULL,
 attachment_id TEXT NOT NULL UNIQUE,
 title TEXT NOT NULL,
 kind TEXT NOT NULL DEFAULT 'other',
 paper_ref TEXT DEFAULT '',
 expense_id TEXT,
 created_at TEXT NOT NULL,
 updated_at TEXT,
 deleted_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_project_documents_ledger ON project_documents(ledger_id,deleted_at);
PRAGMA user_version=5;
