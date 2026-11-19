-- KharchaBook data format 2 (v2.1) -> 3 (v2.2). Applied by store.migrate_v3(); documentation only.
CREATE TABLE IF NOT EXISTS categories(
  id TEXT PRIMARY KEY,
  scope TEXT NOT NULL CHECK(scope IN ('plot','general')),   -- register type the list belongs to
  name TEXT NOT NULL,
  parent_id TEXT REFERENCES categories(id),                 -- NULL = category, else sub-category
  sort INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,                        -- 0 = hidden from pickers, history untouched
  builtin INTEGER NOT NULL DEFAULT 0,
  created_at TEXT, updated_at TEXT);
-- no duplicates within a register type + parent, ignoring case
CREATE UNIQUE INDEX IF NOT EXISTS ux_categories_name ON categories(scope, ifnull(parent_id,''), name COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_expenses_category ON expenses(category);
ALTER TABLE expenses ADD COLUMN subcategory TEXT DEFAULT '';
ALTER TABLE expenses ADD COLUMN rate REAL;                  -- optional; amount stays the authoritative value

-- Seed (done in Python, only if the table is empty), for scope in ('plot','general'):
--   1. default list (store.PLOT_CATEGORIES / GENERAL_CATEGORIES), builtin=1, plus sub-categories
--      Material > Cement, Steel, Sand, Crush, Bricks and Utilities > Electricity, Gas, Water bill, Internet
--   2. every category already used by entries of that register type, builtin=0, e.g.:
--      INSERT INTO categories(id,scope,name,sort,active,builtin,created_at)
--        SELECT lower(hex(randomblob(16))), 'plot', e.category, 999, 1, 0, datetime('now')
--        FROM expenses e JOIN ledgers l ON l.id=e.ledger_id
--        WHERE l.type='plot' AND trim(ifnull(e.category,''))<>''
--          AND NOT EXISTS (SELECT 1 FROM categories c WHERE c.scope='plot' AND c.parent_id IS NULL
--                          AND c.name=e.category COLLATE NOCASE)
--        GROUP BY e.category COLLATE NOCASE;
--   Existing expenses rows are never updated.
PRAGMA user_version = 3;
