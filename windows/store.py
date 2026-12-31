"""KharchaBook data layer: SQLite connection, safe migrations, change history, recovery.

Rules that keep user data safe across versions:
  * Migrations are ADDITIVE ONLY (new tables / nullable columns). Older app versions can
    still open a migrated database, which is what makes rollback safe.
  * Before any migration of an existing database, a consistent snapshot is written to
    the Safety folder.
  * Every change to registers/entries is written to `history` in the same transaction,
    so deletions can be recovered and edits reverted.
"""
import sqlite3,json,uuid,datetime,os,re,hashlib,math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import unicodedata
from pathlib import Path

SCHEMA_VERSION=14
FIRST_APP_FOR_DATA={13:'2.8.0',14:'2.8.2'}   # oldest app version that opens each data format (Go Back refuses older ones); add a line with every new SCHEMA_VERSION
LEGACY_DEFAULT_CATEGORIES=['Other','Material','Labour','Excavation','Registry','Government Fees','Professional Fees','Utilities','Water','Security','Office','Commission','Home','Salary','Education','Transport','Food']
MAX_AMOUNT=10**13
PLOT_CATEGORIES=['Material','Labour','Excavation','Government Fees','Registry','Commission','Professional Fees','Utilities','Security','Transport','Machinery','Water','Office','Miscellaneous']
GENERAL_CATEGORIES=['Salary','Household','Groceries','Education','Hostel','Utilities','Transport','Medical','Maintenance','Personal','Miscellaneous']
DEFAULT_CATEGORIES=PLOT_CATEGORIES   # kept for older callers
SUBCATEGORY_SEED={'Material':['Cement','Steel','Sand','Crush','Bricks'],'Utilities':['Electricity','Gas','Water bill','Internet']}
FALLBACK_CATEGORY='Miscellaneous'
PILL_ITEMS=('sidebar','registers','ask','new','stock','vouchers','assistant','privacy','reports','settings','lock')
DEFAULT_PILL_ITEMS=['sidebar','registers','ask','new','stock','privacy']
DEFAULT_PREFS={'theme':'system','language':'en',   # 2.9.2: 'en' or 'ur' (Roman Urdu), screens and PDFs
 'entry':{'enter':'save','date_default':'last','fixed_categories':False},
 'table':{'density':'comfortable'},
 'pill':{'enabled':True,'items':list(DEFAULT_PILL_ITEMS)},
 'export':{'pdf_summary':True,'pdf_vouchers':False,'pdf_signatures':None,'pdf_receipts':False},
 'report':{'mode':'full'},
 'assist':{'receipt':True,'amount':True,'parse':True}}   # smart entry help switches (Settings > Smart help)

BASE_SQL=[
 "CREATE TABLE IF NOT EXISTS ledgers(id TEXT PRIMARY KEY,name TEXT NOT NULL,type TEXT NOT NULL CHECK(type IN ('plot','general')),address TEXT DEFAULT '',opening INTEGER DEFAULT 0,created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
 "CREATE TABLE IF NOT EXISTS expenses(id TEXT PRIMARY KEY,ledger_id TEXT NOT NULL REFERENCES ledgers(id),date TEXT NOT NULL,voucher TEXT DEFAULT '',description TEXT NOT NULL,category TEXT DEFAULT 'Other',qty REAL DEFAULT 1,unit TEXT DEFAULT '',amount INTEGER NOT NULL CHECK(amount>=0),direction TEXT DEFAULT 'expense' CHECK(direction IN ('expense','adjustment')),created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
 "CREATE INDEX IF NOT EXISTS idx_expenses_ledger_date ON expenses(ledger_id,date,created_at)",
]
V2_SQL=[
 "CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT,at TEXT NOT NULL,action TEXT NOT NULL,entity TEXT NOT NULL,entity_id TEXT,ledger_id TEXT,summary TEXT DEFAULT '',before TEXT,after TEXT,batch TEXT,source TEXT DEFAULT 'desktop')",
 "CREATE INDEX IF NOT EXISTS idx_history_entity ON history(entity_id)",
 "CREATE INDEX IF NOT EXISTS idx_history_ledger ON history(ledger_id,id)",
 "CREATE INDEX IF NOT EXISTS idx_history_batch ON history(batch)",
 "CREATE TABLE IF NOT EXISTS app_meta(key TEXT PRIMARY KEY,value TEXT)",
 "CREATE INDEX IF NOT EXISTS idx_expenses_desc ON expenses(description)",
]

# The demo rows that v1/v2.0 inserted into every new database.
def now():return datetime.datetime.now().isoformat(timespec='seconds')
def stamp():return datetime.datetime.now().strftime('%Y-%m-%d %H%M%S')

class Conn(sqlite3.Connection):
 """Close on context exit, and report committed application writes."""
 after_commit=None
 before_commit=None   # called inside the open transaction just before a commit; raising rolls it back
 _last_changes=0
 def _check_before_commit(self):
  if self.before_commit and self.in_transaction:
   try:self.before_commit(self)
   except BaseException:
    super().rollback();self._last_changes=self.total_changes;raise
 def _committed(self):
  if self.after_commit and self.total_changes>self._last_changes:self.after_commit()
  self._last_changes=self.total_changes
 def commit(self):
  self._check_before_commit()
  changed=self.in_transaction
  result=super().commit()
  if changed:self._committed()
  return result
 def rollback(self):
  result=super().rollback()
  self._last_changes=self.total_changes
  return result
 def __exit__(self,*a):
  try:
   if a[0] is None:self._check_before_commit()
  except BaseException:
   self.close();raise
  changed=self.in_transaction
  try:
   result=super().__exit__(*a)
   if a[0] is None and changed:self._committed()
   return result
  finally:self.close()

def connect(db):
 c=sqlite3.connect(str(db),timeout=20,factory=Conn)
 try:
  c.row_factory=sqlite3.Row
  c.execute('PRAGMA journal_mode=WAL')
  c.execute('PRAGMA foreign_keys=ON')
  c.execute('PRAGMA busy_timeout=20000')
 except Exception:
  c.close();raise
 return c

def snapshot(src_db,dest):
 """Consistent copy of a live database (SQLite online backup API) — never a raw file copy."""
 dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
 tmp=dest.with_name(dest.name+'.part')
 if tmp.exists():tmp.unlink()
 s=sqlite3.connect(str(src_db),timeout=20);d=sqlite3.connect(str(tmp))
 try:
  s.backup(d)
  d.execute('PRAGMA journal_mode=DELETE')
 finally:d.close();s.close()
 os.replace(tmp,dest);return dest

def cols(c,table):return {r[1] for r in c.execute(f'PRAGMA table_info({table})')}

def is_kharchabook_db(c):
 names={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
 return {'ledgers','expenses'}<=names and {'id','name','type','opening'}<=cols(c,'ledgers') and {'id','ledger_id','date','description','amount'}<=cols(c,'expenses')

def migrate(db,safety_dir=None,app_version=''):
 """Bring any KharchaBook database (v1, v2.0 or current) up to SCHEMA_VERSION. Additive only."""
 c=connect(db);c.isolation_level=None
 try:
  v=c.execute('PRAGMA user_version').fetchone()[0]
  had=bool(c.execute("SELECT 1 FROM sqlite_master WHERE name='ledgers'").fetchone())
  if v>=SCHEMA_VERSION:
   return {'from':v,'to':v,'backup':None,'newer':v>SCHEMA_VERSION}
  backup=None
  if had and safety_dir:
   backup=str(snapshot(db,Path(safety_dir)/f'Before upgrade (data v{v}) {stamp()}.sqlite3'))
  c.execute('BEGIN IMMEDIATE')
  try:
   for s in BASE_SQL:c.execute(s)
   if v<2:
    for s in V2_SQL:c.execute(s)
    if 'is_sample' not in cols(c,'ledgers'):c.execute('ALTER TABLE ledgers ADD COLUMN is_sample INTEGER NOT NULL DEFAULT 0')
    if 'updated_at' not in cols(c,'expenses'):c.execute('ALTER TABLE expenses ADD COLUMN updated_at TEXT')
    if not c.execute("SELECT 1 FROM app_meta WHERE key='db_id'").fetchone():
     c.execute("INSERT INTO app_meta VALUES('db_id',?)",(uuid.uuid4().hex,))
     c.execute("INSERT OR IGNORE INTO app_meta VALUES('created_version',?)",(app_version if not had else 'v1/v2.0',))
    if had and untouched_legacy_seed(c):
     # Demo rows from an older version that the user never changed: don't silently
     # treat them as real books. Flag as "suspected sample" so the user decides.
     c.execute("UPDATE ledgers SET is_sample=2 WHERE id IN ('plot883','home2026')")
   if v<3:migrate_v3(c)
   if v<4:migrate_v4(c)
   if v<5:migrate_v5(c)
   if v<6:migrate_v6(c)
   if v<7:migrate_v7(c)
   if v<8:migrate_v8(c)
   if v<9:migrate_v9(c)
   if v<10:migrate_v10(c)
   if v<11:migrate_v11(c)
   if v<12:migrate_v12(c)
   if v<13:
    import construction_stock
    construction_stock.migrate(c)
   if v<14:
    import construction_stock
    construction_stock.protect_linked_expenses(c)   # stage costs follow edits of their entries
   c.execute(f'PRAGMA user_version={SCHEMA_VERSION}')
   c.execute('COMMIT')
  except Exception:
   c.execute('ROLLBACK');raise
  return {'from':v,'to':SCHEMA_VERSION,'backup':backup,'newer':False}
 finally:c.close()

V3_SQL=[
 "CREATE TABLE IF NOT EXISTS categories(id TEXT PRIMARY KEY,scope TEXT NOT NULL CHECK(scope IN ('plot','general')),name TEXT NOT NULL,parent_id TEXT REFERENCES categories(id),sort INTEGER NOT NULL DEFAULT 0,active INTEGER NOT NULL DEFAULT 1,builtin INTEGER NOT NULL DEFAULT 0,created_at TEXT,updated_at TEXT)",
 "CREATE UNIQUE INDEX IF NOT EXISTS ux_categories_name ON categories(scope,ifnull(parent_id,''),name COLLATE NOCASE)",
 "CREATE INDEX IF NOT EXISTS idx_expenses_category ON expenses(category)",
]
def migrate_v3(c):
 """v3: category lists per register type (+ optional subcategories), optional rate column.
 Existing entries are NOT touched: every category already in use is added to the list of
 the register type that uses it, so nothing is reclassified."""
 for s_ in V3_SQL:c.execute(s_)
 if 'subcategory' not in cols(c,'expenses'):c.execute("ALTER TABLE expenses ADD COLUMN subcategory TEXT DEFAULT ''")
 if 'rate' not in cols(c,'expenses'):c.execute('ALTER TABLE expenses ADD COLUMN rate REAL')
 if c.execute('SELECT count(*) FROM categories').fetchone()[0]:return
 for scope,names in(('plot',PLOT_CATEGORIES),('general',GENERAL_CATEGORIES)):
  for i,n in enumerate(names):
   cid=uuid.uuid4().hex;c.execute('INSERT INTO categories(id,scope,name,sort,active,builtin,created_at) VALUES (?,?,?,?,1,1,?)',(cid,scope,n,i*10,now()))
   for j,sub in enumerate(SUBCATEGORY_SEED.get(n,[]) if scope=='plot' or n=='Utilities' else []):
    c.execute('INSERT INTO categories(id,scope,name,parent_id,sort,active,builtin,created_at) VALUES (?,?,?,?,?,1,1,?)',(uuid.uuid4().hex,scope,sub,cid,j*10,now()))
  used=[r[0] for r in c.execute("SELECT e.category,count(*) n FROM expenses e JOIN ledgers l ON l.id=e.ledger_id WHERE l.type=? AND trim(ifnull(e.category,''))<>'' GROUP BY e.category COLLATE NOCASE ORDER BY n DESC",(scope,))]
  k=len(names)
  for n in used:
   if not c.execute("SELECT 1 FROM categories WHERE scope=? AND parent_id IS NULL AND name=? COLLATE NOCASE",(scope,n)).fetchone():
    c.execute('INSERT INTO categories(id,scope,name,sort,active,builtin,created_at) VALUES (?,?,?,?,1,0,?)',(uuid.uuid4().hex,scope,n,k*10,now()));k+=1

V4_SQL=[
 # Bill/receipt attachments. No foreign key to expenses on purpose: deleting an entry is
 # recoverable (history), and its attachments must survive until the entry comes back.
 "CREATE TABLE IF NOT EXISTS attachments(id TEXT PRIMARY KEY,expense_id TEXT NOT NULL,sha256 TEXT NOT NULL,ext TEXT NOT NULL,name TEXT NOT NULL,mime TEXT NOT NULL,size INTEGER NOT NULL,width INTEGER,height INTEGER,created_at TEXT NOT NULL,deleted_at TEXT,source TEXT DEFAULT 'desktop',batch TEXT)",
 "CREATE INDEX IF NOT EXISTS idx_attachments_expense ON attachments(expense_id,deleted_at)",
 "CREATE INDEX IF NOT EXISTS idx_attachments_sha ON attachments(sha256)",
]
def migrate_v4(c):
 """v4: bill & receipt attachments (metadata only; files live in the Attachments folder)."""
 for s_ in V4_SQL:c.execute(s_)

def migrate_v5(c):
 """Additive Project File metadata only; existing financial rows/files are unchanged."""
 c.execute("CREATE TABLE IF NOT EXISTS project_documents(id TEXT PRIMARY KEY,ledger_id TEXT NOT NULL,attachment_id TEXT NOT NULL UNIQUE,title TEXT NOT NULL,kind TEXT NOT NULL DEFAULT 'other',paper_ref TEXT DEFAULT '',expense_id TEXT,created_at TEXT NOT NULL,updated_at TEXT,deleted_at TEXT)")
 c.execute('CREATE INDEX IF NOT EXISTS idx_project_documents_ledger ON project_documents(ledger_id,deleted_at)')


def migrate_v6(c):
 # Add separate payable storage without updating any ledger or attachment row.
 c.execute("CREATE TABLE IF NOT EXISTS payable_bills(id TEXT PRIMARY KEY, ledger_id TEXT NOT NULL,"
           " party TEXT NOT NULL, reference TEXT NOT NULL, description TEXT NOT NULL, invoice_date TEXT NOT NULL,"
           " due_date TEXT, amount INTEGER NOT NULL CHECK(amount>0), agreement_id TEXT, created_at TEXT NOT NULL,"
           " revision INTEGER NOT NULL DEFAULT 1, archived_at TEXT)")
 c.execute("CREATE INDEX IF NOT EXISTS idx_payable_bills_ledger ON payable_bills(ledger_id,invoice_date)")
 c.execute("CREATE TABLE IF NOT EXISTS payable_settlements(id TEXT PRIMARY KEY, bill_id TEXT NOT NULL REFERENCES payable_bills(id),"
           " expense_id TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount<>0), expense_created_at TEXT,"
           " reverses_id TEXT REFERENCES payable_settlements(id), created_at TEXT NOT NULL,"
           " unlinked_at TEXT, unlink_reason TEXT)")
 c.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_payable_active_expense ON payable_settlements(expense_id) WHERE unlinked_at IS NULL")
 c.execute("CREATE INDEX IF NOT EXISTS idx_payable_settlements_bill ON payable_settlements(bill_id)")
 c.execute("CREATE TABLE IF NOT EXISTS payable_operations(id TEXT PRIMARY KEY, bill_id TEXT NOT NULL REFERENCES payable_bills(id),"
           " digest TEXT NOT NULL, result TEXT NOT NULL)")
 c.execute("CREATE INDEX IF NOT EXISTS idx_payable_operations_bill ON payable_operations(bill_id)")


def migrate_v7(c):
  """Automatic accounts, parties, reviewed mappings and balanced derived journals.

  Additive and idempotent. No historical amount, date, voucher, timestamp or
  attachment is rewritten; historical classification remains proposed until reviewed.
  """
  import accounting
  accounting.install(c)
  accounting.ensure_defaults(c)


def migrate_v8(c):
  """Reviewed opening balances with balanced, reversible journal sources.

  Additive only: existing entries, vouchers, timestamps, balances and receipt
  bytes are untouched. Opening balances are posted only after explicit review.
  """
  import accounting
  accounting.install(c)
  accounting.ensure_defaults(c)


def migrate_v9(c):
  """Customer invoices, receipts, refunds and reversible link corrections.

  Additive only: existing expenses, vouchers, timestamps, balances, payables and
  attachment bytes are untouched. Revenue is posted only from an explicit
  invoice document and cash only from an explicit receipt — never inferred from
  expense-register totals. Corrections reverse prior journals instead of editing.
  """
  import accounting
  accounting.install(c)
  accounting.ensure_defaults(c)
  c.execute("CREATE TABLE IF NOT EXISTS receivable_invoices(id TEXT PRIMARY KEY, ledger_id TEXT NOT NULL,"
            " party TEXT NOT NULL, reference TEXT NOT NULL, description TEXT NOT NULL, invoice_date TEXT NOT NULL,"
            " due_date TEXT, amount INTEGER NOT NULL CHECK(amount>0), income_account_id TEXT,"
            " created_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, archived_at TEXT)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_receivable_invoices_ledger ON receivable_invoices(ledger_id,invoice_date)")
  c.execute("CREATE TABLE IF NOT EXISTS receivable_receipts(id TEXT PRIMARY KEY,"
            " invoice_id TEXT NOT NULL REFERENCES receivable_invoices(id), amount INTEGER NOT NULL CHECK(amount<>0),"
            " receipt_date TEXT NOT NULL, reference TEXT NOT NULL DEFAULT '', payment_account_id TEXT,"
            " reverses_id TEXT REFERENCES receivable_receipts(id), created_at TEXT NOT NULL,"
            " unlinked_at TEXT, unlink_reason TEXT)")
  c.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_receivable_receipt_reverse ON receivable_receipts(reverses_id)"
            " WHERE reverses_id IS NOT NULL AND unlinked_at IS NULL")
  c.execute("CREATE INDEX IF NOT EXISTS idx_receivable_receipts_invoice ON receivable_receipts(invoice_id)")
  c.execute("CREATE TABLE IF NOT EXISTS receivable_operations(id TEXT PRIMARY KEY,"
            " invoice_id TEXT NOT NULL REFERENCES receivable_invoices(id), digest TEXT NOT NULL, result TEXT NOT NULL)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_receivable_operations_invoice ON receivable_operations(invoice_id)")


def migrate_v10(c):
  """Customer credit notes applied to one or more invoices.

  Additive only: a credit note reduces a reviewed receivable against a reviewed
  income account with a balanced journal and no cash movement. No existing
  expense, voucher, timestamp, balance, receivable or attachment byte is
  rewritten. Every credit is counted once by stable ID and replay digest, and
  a correction posts a compensating reversal instead of editing history.
  """
  import accounting
  accounting.install(c)
  accounting.ensure_defaults(c)
  c.execute("CREATE TABLE IF NOT EXISTS credit_notes(id TEXT PRIMARY KEY, ledger_id TEXT NOT NULL,"
            " party TEXT NOT NULL, reference TEXT NOT NULL, description TEXT NOT NULL, credit_date TEXT NOT NULL,"
            " amount INTEGER NOT NULL CHECK(amount>0), income_account_id TEXT, created_at TEXT NOT NULL,"
            " revision INTEGER NOT NULL DEFAULT 1, reversed_at TEXT, archived_at TEXT)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_credit_notes_ledger ON credit_notes(ledger_id,credit_date)")
  c.execute("CREATE TABLE IF NOT EXISTS credit_allocations(id TEXT PRIMARY KEY,"
            " credit_id TEXT NOT NULL REFERENCES credit_notes(id),"
            " invoice_id TEXT NOT NULL REFERENCES receivable_invoices(id), amount INTEGER NOT NULL CHECK(amount>0),"
            " created_at TEXT NOT NULL, reversed_at TEXT)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_credit_allocations_credit ON credit_allocations(credit_id)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_credit_allocations_invoice ON credit_allocations(invoice_id)")
  c.execute("CREATE TABLE IF NOT EXISTS credit_operations(id TEXT PRIMARY KEY,"
            " credit_id TEXT NOT NULL REFERENCES credit_notes(id), digest TEXT NOT NULL, result TEXT NOT NULL)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_credit_operations_credit ON credit_operations(credit_id)")


def migrate_v11(c):
  """Reviewed cash/bank accounts and transfers between them.

  Additive only: a transfer moves money between two explicitly reviewed
  cash/bank GL accounts through one balanced journal and never touches a
  register expense, voucher, timestamp, balance or attachment byte. Each
  transfer is counted once by stable ID and replay digest, and a correction
  posts a compensating reversal instead of rewriting posted history. No cash
  movement is inferred from expense-register totals.
  """
  import accounting
  accounting.install(c)
  accounting.ensure_defaults(c)
  c.execute("CREATE TABLE IF NOT EXISTS cash_bank_accounts(id TEXT PRIMARY KEY, ledger_id TEXT NOT NULL,"
            " reference TEXT NOT NULL, name TEXT NOT NULL, account_type TEXT NOT NULL CHECK(account_type IN ('cash','bank')),"
            " account_id TEXT NOT NULL, created_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,"
            " archived_at TEXT, UNIQUE(ledger_id,reference))")
  c.execute("CREATE INDEX IF NOT EXISTS idx_cash_bank_accounts_ledger ON cash_bank_accounts(ledger_id)")
  c.execute("CREATE TABLE IF NOT EXISTS cash_bank_transfers(id TEXT PRIMARY KEY, ledger_id TEXT NOT NULL,"
            " from_account_id TEXT NOT NULL REFERENCES cash_bank_accounts(id),"
            " to_account_id TEXT NOT NULL REFERENCES cash_bank_accounts(id),"
            " amount INTEGER NOT NULL CHECK(amount>0), transfer_date TEXT NOT NULL,"
            " reference TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '',"
            " created_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, reversed_at TEXT, archived_at TEXT)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_cash_bank_transfers_ledger ON cash_bank_transfers(ledger_id,transfer_date)")
  c.execute("CREATE TABLE IF NOT EXISTS cash_bank_operations(id TEXT PRIMARY KEY,"
            " transfer_id TEXT NOT NULL REFERENCES cash_bank_transfers(id), digest TEXT NOT NULL, result TEXT NOT NULL)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_cash_bank_operations_transfer ON cash_bank_operations(transfer_id)")

def migrate_v12(c):
  """Bank reconciliation over reviewed cash/bank postings.

  Additive only: a bank statement line is external evidence that never posts
  to the books. Clearing is an explicit, replay-protected match between one
  statement line and one journal line on the reviewed GL account of an active
  cash/bank account; the amount and direction must agree exactly. No existing
  expense, voucher, timestamp, balance, journal, attachment byte or historical
  financial record is rewritten, and no cash movement is inferred from
  expense-register totals.
  """
  import accounting
  accounting.install(c)
  accounting.ensure_defaults(c)
  c.execute("CREATE TABLE IF NOT EXISTS bank_statement_lines(id TEXT PRIMARY KEY, ledger_id TEXT NOT NULL,"
            " cash_account_id TEXT NOT NULL REFERENCES cash_bank_accounts(id), statement_date TEXT NOT NULL,"
            " description TEXT NOT NULL DEFAULT '', reference TEXT NOT NULL DEFAULT '',"
            " amount INTEGER NOT NULL CHECK(amount>0), direction TEXT NOT NULL CHECK(direction IN ('money_in','money_out')),"
            " statement_ref TEXT NOT NULL DEFAULT '', cleared INTEGER NOT NULL DEFAULT 0,"
            " created_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, archived_at TEXT)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_bank_statement_lines_account ON bank_statement_lines(ledger_id,cash_account_id,statement_date)")
  c.execute("CREATE TABLE IF NOT EXISTS bank_recon_matches(id TEXT PRIMARY KEY, ledger_id TEXT NOT NULL,"
            " statement_line_id TEXT NOT NULL REFERENCES bank_statement_lines(id), journal_line_id TEXT NOT NULL,"
            " amount INTEGER NOT NULL CHECK(amount>0), direction TEXT NOT NULL CHECK(direction IN ('money_in','money_out')),"
            " created_at TEXT NOT NULL, reversed_at TEXT)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_bank_recon_matches_line ON bank_recon_matches(statement_line_id)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_bank_recon_matches_journal ON bank_recon_matches(journal_line_id)")
  c.execute("CREATE TABLE IF NOT EXISTS bank_recon_operations(id TEXT PRIMARY KEY, subject_id TEXT NOT NULL,"
            " digest TEXT NOT NULL, result TEXT NOT NULL)")
  c.execute("CREATE INDEX IF NOT EXISTS idx_bank_recon_operations_subject ON bank_recon_operations(subject_id)")

LEGACY_REGISTER_DIGESTS={'plot883': 'a4fa097eb46e6a401b7e16704085e36cac3d9789e533cd3fa3c6238959a41a76', 'home2026': '0c62d987f186fba08c76f37d978477a62940265fe9dfc3089964e849065a673f'}
LEGACY_ROW_DIGESTS={'plot883': '9da377735eb81f6db4f7482b7baf53026bce86885ad9f929e00df274ac91552e', 'home2026': '95e1551fa118c7dfdc9557d75ce91b85d79396ef7163a48c58d2ef1c669d87ee'}

def _legacy_digest(value):
 return hashlib.sha256(repr(value).encode()).hexdigest()

def untouched_legacy_seed(c):
 ids=[r[0] for r in c.execute('SELECT id FROM ledgers')]
 if sorted(ids)!=['home2026','plot883']:return False
 for lid,expected in LEGACY_REGISTER_DIGESTS.items():
  r=c.execute('SELECT name,type,address,opening FROM ledgers WHERE id=?',(lid,)).fetchone()
  if _legacy_digest(tuple(r))!=expected:return False
  got=sorted((x['date'],x['voucher'] or '',x['description'],x['amount'],x['category'],float(x['qty'] or 1)) for x in c.execute('SELECT * FROM expenses WHERE ledger_id=?',(lid,)))
  if _legacy_digest(got)!=LEGACY_ROW_DIGESTS[lid]:return False
 return True

def integrity(db):
 c=connect(db)
 try:
  r=c.execute('PRAGMA quick_check').fetchone()[0]
  fk=c.execute('PRAGMA foreign_key_check').fetchall()
  return r=='ok' and not fk, (r if r!='ok' else ('foreign keys: %d orphan rows'%len(fk) if fk else 'ok'))
 finally:c.close()

# ---------------------------------------------------------------------------
# meta (portable settings that travel with backups)
# ---------------------------------------------------------------------------
def get_meta(c,key,default=None):
 r=c.execute('SELECT value FROM app_meta WHERE key=?',(key,)).fetchone()
 return decode_meta(r[0]) if r else default
def decode_meta(value):
 if value is None:return None
 try:return json.loads(value)
 except (ValueError,TypeError):return value
def set_meta(c,key,value):
 c.execute('INSERT INTO app_meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,json.dumps(value)))

# ---------------------------------------------------------------------------
# history
# ---------------------------------------------------------------------------
def fmt_amount(n):return 'Rs '+f'{int(n or 0):,}'
def exp_summary(x):return f"{x.get('description','')} · {'−' if x.get('direction')=='adjustment' else ''}{fmt_amount(x.get('amount'))}"
def hist(c,action,entity,eid,ledger_id,summary,before=None,after=None,batch=None,source='desktop'):
 c.execute('INSERT INTO history(at,action,entity,entity_id,ledger_id,summary,before,after,batch,source) VALUES (?,?,?,?,?,?,?,?,?,?)',
  (now(),action,entity,eid,ledger_id,summary,json.dumps(before,ensure_ascii=False) if before is not None else None,json.dumps(after,ensure_ascii=False) if after is not None else None,batch,source))

def protect_history(c):
 for action in ('UPDATE','DELETE'):
  c.execute(f"CREATE TRIGGER IF NOT EXISTS history_no_{action.lower()} BEFORE {action} ON history BEGIN SELECT RAISE(ABORT,'Financial history is append-only'); END")

def change_marker(c):
 h=c.execute('SELECT coalesce(max(id),0) FROM history').fetchone()[0]
 n=c.execute('SELECT count(*),coalesce(sum(amount),0) FROM expenses').fetchone()
 return f'{h}:{n[0]}:{n[1]}'

# ---------------------------------------------------------------------------
# validation + CRUD
# ---------------------------------------------------------------------------
class Invalid(ValueError):pass

NOTE_PREFIX='expense_note:'
UNPAID_PREFIX='expense_unpaid:'   # present = the owner marked this entry "Unpaid" (a marker; amounts never change)
NOTE_MAX=1000

def clean_note(value):
  """Optional free-text note. Line breaks are kept; markup and length are not."""
  raw=str(value or '').replace('\r\n','\n').replace('\r','\n')
  lines=[line.strip() for line in raw.split('\n')]
  while lines and not lines[0]:lines.pop(0)
  while lines and not lines[-1]:lines.pop()
  text='\n'.join(lines)
  if len(text)>NOTE_MAX:raise Invalid('Note is too long (1000 characters max).')
  return text

def save_note(c,eid,value):
  if value:set_meta(c,NOTE_PREFIX+eid,value)
  else:c.execute('DELETE FROM app_meta WHERE key=?',(NOTE_PREFIX+eid,))

def whole_rupees(value):
 """Round a typed or imported amount to whole rupees half up (2.5 -> 3), the same rule as discounts."""
 return int(Decimal(str(value).strip()).to_integral_value(rounding=ROUND_HALF_UP))

def clean_expense(data):
 try:
  day=str(data.get('date','')).strip();parsed=datetime.date.fromisoformat(day)
  if parsed.isoformat()!=day:raise ValueError('Use YYYY-MM-DD')
 except Exception:raise Invalid('Please enter a valid date.')
 desc=re.sub(r'\s+',' ',str(data.get('description','')).strip())
 if not desc:raise Invalid('Please enter a description.')
 if len(desc)>500:raise Invalid('Description is too long (500 characters max).')
 try:
  raw=str(data.get('amount')).strip()
  if isinstance(data.get('amount'),bool) or not raw:raise ValueError
  amount=whole_rupees(raw)
 except (ValueError,TypeError,InvalidOperation,ArithmeticError):raise Invalid('Please enter a valid amount.')
 if isinstance(data.get('amount'),bool) or amount<0 or amount>MAX_AMOUNT:raise Invalid('Amount must be between 0 and 10,000,000,000,000.')
 try:qty=float(1 if data.get('qty') in (None,'') else data['qty'])
 except Exception:raise Invalid('Quantity must be a number.')
 if isinstance(data.get('qty'),bool) or not math.isfinite(qty) or qty<=0 or qty>1e12:raise Invalid('Quantity must be more than zero.')
 direction=str(data.get('direction','expense'))
 if direction not in('expense','adjustment'):raise Invalid('Unknown entry type.')
 note=clean_note(data.get('note'))
 return {'ledger_id':str(data.get('ledger_id','')),'date':day,'voucher':str(data.get('voucher','') or '').strip()[:60],
         'description':desc,'category':(re.sub(r'\s+',' ',str(data.get('category','') or '').strip()) or FALLBACK_CATEGORY)[:80],
         'subcategory':re.sub(r'\s+',' ',str(data.get('subcategory','') or '').strip())[:80],'rate':_rate(data.get('rate')),
         'qty':qty,'unit':clean_unit(data.get('unit')),'amount':amount,'direction':direction,'note':note}

def clean_unit(u):
 """Optional unit of measurement, exactly as typed (trimmed). Never inferred."""
 u=re.sub(r'\s+',' ',str(u or '')).strip()
 if len(u)>20:raise Invalid('Unit is too long (20 characters max).')
 if u and not re.match(r'^[^\d\W][\w .\-/²³]*$',u):raise Invalid('Unit should be a word such as bag, ton, cft or trolley.')
 return u

def _rate(v):
 if v in(None,''):return None
 try:r=float(v)
 except Exception:raise Invalid('Rate must be a number.')
 if isinstance(v,bool) or not math.isfinite(r) or r<0 or r>MAX_AMOUNT:raise Invalid('Rate is out of range.')
 return r

PLOT_COST_PREFIX='plot_acquisition:'

def acquisition_ids(c):
 return {r[0][len(PLOT_COST_PREFIX):] for r in c.execute("SELECT key FROM app_meta WHERE key GLOB 'plot_acquisition:*' AND value='true'")}

def classify_plot_cost(c,eid,selected):
 if selected:set_meta(c,PLOT_COST_PREFIX+eid,True)
 else:c.execute('DELETE FROM app_meta WHERE key=?',(PLOT_COST_PREFIX+eid,))

DISCOUNT_PREFIX='expense_discount:'

def clean_discount(data, amount):
 """Validate the quoted gross and discount against the one posted net amount."""
 if data is None:return None
 if not isinstance(data,dict) or data.get('mode') not in ('fixed','percent'):
  raise Invalid('Choose a fixed or percentage discount.')
 gross=data.get('gross')
 if type(gross) is not int or not 0<=gross<=MAX_AMOUNT:
  raise Invalid('Enter a valid gross amount in whole rupees.')
 try:
  raw=str(data.get('value',''))
  if len(raw)>18 or not re.fullmatch(r'\d+(?:\.\d{1,2})?',raw):raise ValueError()
  value=Decimal(raw)
  if data['mode']=='fixed' and value!=value.to_integral_value():raise ValueError()
  if value<0 or (data['mode']=='percent' and value>100):raise ValueError()
  discount=(Decimal(gross)*value/100 if data['mode']=='percent' else value).quantize(Decimal('1'),rounding=ROUND_HALF_UP)
  discount=int(discount)
 except (InvalidOperation,ValueError,OverflowError):raise Invalid('Enter a valid discount; percentage must be between 0 and 100.')
 if discount>gross:raise Invalid('Discount cannot exceed the gross amount.')
 if gross-discount!=amount:raise Invalid('Net payable does not match the posted amount.')
 return {'mode':data['mode'],'gross':gross,'value':format(value,'f'),'discount':discount,'net':gross-discount}

def save_discount(c,eid,value):
 if value is None:c.execute('DELETE FROM app_meta WHERE key=?',(DISCOUNT_PREFIX+eid,))
 else:set_meta(c,DISCOUNT_PREFIX+eid,value)

RATE_BASIS_PREFIX='expense_rate_basis:'

def clean_rate_basis(value):
 if value is None or value=='':return None
 if type(value) is not int or not 1<=value<=10**12:raise Invalid('Rate basis must be a positive whole quantity.')
 return value

def expense_rate_basis(c,eid):
 return get_meta(c,RATE_BASIS_PREFIX+eid)

SUPPLIER_PREFIX='expense_supplier:'
SUPPLIER_FIELDS={'name':150,'contact':150,'mobile':60,'whatsapp':60,'market':200,'address':500,'notes':2000}

def clean_supplier(value):
 if value is None:return None
 if not isinstance(value,dict):raise Invalid('Enter valid supplier details.')
 result={}
 for field,limit in SUPPLIER_FIELDS.items():
  text=str(value.get(field) or '').strip()
  if len(text)>limit:raise Invalid('Supplier '+field+' is too long.')
  if text:result[field]=text
 return result or None

def get_expense(c,eid):
 r=c.execute('SELECT * FROM expenses WHERE id=?',(eid,)).fetchone()
 if not r:return None
 return {**dict(r),'plot_acquisition':bool(get_meta(c,PLOT_COST_PREFIX+eid,False)),'discount':get_meta(c,DISCOUNT_PREFIX+eid),'supplier':get_meta(c,SUPPLIER_PREFIX+eid),'rate_basis':expense_rate_basis(c,eid),'note':get_meta(c,NOTE_PREFIX+eid) or '','unpaid':bool(get_meta(c,UNPAID_PREFIX+eid,False))}
def get_ledger(c,lid):
 r=c.execute('SELECT * FROM ledgers WHERE id=?',(lid,)).fetchone();return dict(r) if r else None

def toggle_unpaid(c,eid,source='desktop'):
 """Flip the simple paid/unpaid marker on a register entry.
 Paid (default/absent) ↔ Unpaid. The entry and its amount stay in the register either way,
 so the register total never changes. An adjustment is not a payment and has no marker.
 Returns {'expense_id': eid, 'unpaid': <new bool>}."""
 expense=get_expense(c,eid)
 if not expense:raise Invalid('Entry not found.')
 if expense['direction']=='adjustment':raise Invalid('An adjustment is not a payment, so it has no paid/unpaid marker.')
 if c.execute("SELECT 1 FROM sqlite_master WHERE name='payable_settlements'").fetchone() \
    and c.execute('SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL',(eid,)).fetchone():
  raise Invalid('This entry pays a supplier bill. Change it in Payables.')
 new_unpaid=not expense.get('unpaid',False)
 if new_unpaid:set_meta(c,UNPAID_PREFIX+eid,True)
 else:c.execute('DELETE FROM app_meta WHERE key=?',(UNPAID_PREFIX+eid,))
 label='Marked unpaid' if new_unpaid else 'Marked paid'
 hist(c,'update','expense',eid,expense['ledger_id'],
      exp_summary(expense)+' — '+label,
      before=expense,after=get_expense(c,eid),source=source)   # full rows: Undo in Change history restores the marker
 return {'expense_id':eid,'unpaid':new_unpaid}

_DEFAULT_CREATED_AT = object()

def add_expense(c,data,source='desktop',batch=None,eid=None,created_at=_DEFAULT_CREATED_AT,record=True,updated_at=None):
 x=clean_expense(data)
 discount=clean_discount(data.get('discount'),x['amount'])
 supplier=clean_supplier(data.get('supplier'))
 basis=clean_rate_basis(data.get('rate_basis'))
 if basis is not None and x['rate'] is None:raise Invalid('Enter the quoted rate.')
 led=get_ledger(c,x['ledger_id'])
 if not led:raise Invalid('Register not found.')
 x['category'],x['subcategory']=resolve_category(c,led['type'],x['category'],x['subcategory'],source)
 eid=eid or uuid.uuid4().hex
 c.execute('INSERT INTO expenses(id,ledger_id,date,voucher,description,category,subcategory,qty,rate,unit,amount,direction'+(',created_at' if created_at is not _DEFAULT_CREATED_AT else '')+') VALUES (?,?,?,?,?,?,?,?,?,?,?,?'+(',?' if created_at is not _DEFAULT_CREATED_AT else '')+')',
  (eid,x['ledger_id'],x['date'],x['voucher'],x['description'],x['category'],x['subcategory'],x['qty'],x['rate'],x['unit'],x['amount'],x['direction'])+((created_at,) if created_at is not _DEFAULT_CREATED_AT else ()))
 if updated_at:c.execute('UPDATE expenses SET updated_at=? WHERE id=?',(updated_at,eid))   # merge keeps the copied entry's last-change time
 if led['type']=='plot' and data.get('plot_acquisition') is True:classify_plot_cost(c,eid,True)
 if discount is not None:save_discount(c,eid,discount)
 if supplier is not None:set_meta(c,SUPPLIER_PREFIX+eid,supplier)
 if basis is not None:set_meta(c,RATE_BASIS_PREFIX+eid,basis)
 save_note(c,eid,x['note'])
 if data.get('unpaid') is True and x['direction']!='adjustment':set_meta(c,UNPAID_PREFIX+eid,True)
 if record:hist(c,'create','expense',eid,x['ledger_id'],exp_summary(x),after=get_expense(c,eid),batch=batch,source=source)
 return eid

AMOUNT_QUERY=r'(?:rs\.?\s*)?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?'
SEARCH_ALTERNATIVE=re.compile(r'\s*('+AMOUNT_QUERY+r'(?=\s*(?:[,|]|$))|[^,|]+)')

def search_matcher(q):
 """Register search shared by filters and exports. Numeric alternatives match amounts exactly."""
 q=re.sub(r'\s+',' ',str(q or '')).strip().casefold()
 alts=[m.group(1).strip() for m in SEARCH_ALTERNATIVE.finditer(q) if m.group(1).strip()]
 if not alts:return lambda x:True
 def one(a):
  if re.fullmatch(AMOUNT_QUERY,a):
   amount=Decimal(re.sub(r'^rs\.?\s*','',a).replace(',',''))
   return lambda x,t:x.get('amount') is not None and Decimal(str(x['amount']))==amount
  if a.startswith('voucher:'):
   voucher=a.removeprefix('voucher:').strip()
   return lambda x,t:str(x.get('voucher') or '').strip().casefold()==voucher
  words=a.split()
  return lambda x,t:all(w in t for w in words)
 tests=[one(a) for a in alts]
 def matches(x):
  day=str(x.get('date') or '')
  text=' '.join(str(x.get(k) or '') for k in ('description','voucher','category','subcategory','note'))
  text+=' '+' '.join(str(v) for v in (x.get('supplier') or {}).values())
  searchable=(text+' '+day+' '+('/'.join(reversed(day.split('-'))) if day else '')).casefold()
  return any(test(x,searchable) for test in tests)
 return matches

def normalized_expense_text(text):
 return ' '.join(unicodedata.normalize('NFKC',str(text or '')).casefold().split())

def possible_expense_duplicates(c,x,exclude=''):
 """Compare saved rows within the same register and accounting direction."""
 norm=normalized_expense_text
 description=norm(x['description'])
 voucher=norm(x.get('voucher'))
 rows=c.execute('SELECT id,date,description,voucher,amount,direction,qty,unit,rate FROM expenses WHERE ledger_id=? AND date=? AND amount=? AND direction=? AND id<>? ORDER BY created_at DESC,id',
  (x['ledger_id'],x['date'],x['amount'],x['direction'],exclude))
 matches=[dict(row) for row in rows if norm(row['description'])==description]
 return sorted(matches,key=lambda row:(norm(row['voucher'])!=voucher, norm(row['unit'])!=norm(x.get('unit')),row['qty']!=x.get('qty'),row['rate']!=x.get('rate')))

def similar_expense(c,eid):
 x=get_expense(c,eid)
 return next(iter(possible_expense_duplicates(c,x,eid)),None) if x else None

def _expense_link_reason(c,eid):
 """A financial document already posted a journal from this entry. Changing or
 removing the register entry underneath it would leave that journal stale."""
 if c.execute("SELECT 1 FROM sqlite_master WHERE name='payable_settlements'").fetchone() \
    and c.execute('SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL',(eid,)).fetchone():
  return 'bill payment'
 if c.execute("SELECT 1 FROM sqlite_master WHERE name='advances'").fetchone() \
    and c.execute('SELECT 1 FROM advances WHERE expense_id=? AND reverses_id IS NULL',(eid,)).fetchone():
  return 'contractor advance'
 try:
  payroll=get_meta(c,'payroll_v1',{})
  if isinstance(payroll,str):payroll=json.loads(payroll or '{}')
  if any(e.get('expense_id')==eid for e in (payroll or {}).get('entries',[])):return 'payroll payment'
 except (ValueError,TypeError,AttributeError):pass
 return None

def update_expense(c,eid,data,source='desktop',batch=None):
 if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
 before=get_expense(c,eid)
 if not before:raise KeyError('Entry not found. It may have been deleted on another device.')
 if 'subcategory' not in data:data={**data,'subcategory':before.get('subcategory') or ''}
 if 'rate' not in data:data={**data,'rate':before.get('rate')}
 if 'unit' not in data:data={**data,'unit':before.get('unit') or ''}   # older clients / phones keep the unit
 if 'note' not in data:data={**data,'note':before.get('note') or ''}   # older clients / phones keep the note
 x=clean_expense(data)
 reason=_expense_link_reason(c,eid)
 if reason=='bill payment' and any(x[k]!=before[k] for k in ('date','ledger_id','amount','direction')):
  # The entry is the owner's: unlink the payment (with its compensating journal) and let the edit go on.
  import payables
  s=c.execute('SELECT * FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL ORDER BY rowid LIMIT 1',(eid,)).fetchone()
  b=c.execute('SELECT ledger_id FROM payable_bills WHERE id=?',(s['bill_id'],)).fetchone()
  payables.correct(c,b['ledger_id'],'unlink',{'op_id':uuid.uuid4().hex,'bill_id':s['bill_id'],'settlement_id':s['id'],
                                              'reason':'Register entry changed'},source)
  reason=_expense_link_reason(c,eid)
 if reason=='contractor advance' and any(x[k]!=before[k] for k in ('date','ledger_id','amount','direction')):
  import accounting
  aid=c.execute('SELECT id FROM advances WHERE expense_id=? AND reverses_id IS NULL ORDER BY rowid LIMIT 1',(eid,)).fetchone()[0]
  accounting.detach_advance(c,aid,source)
  reason=_expense_link_reason(c,eid)
 if reason in ('bill payment','contractor advance') and any(x[k]!=before[k] for k in ('date','ledger_id','amount','direction')):
  raise Invalid('This entry is a '+reason+'. Change or delete it from that screen so its posting stays in step.')
 discount=clean_discount(data['discount'],x['amount']) if 'discount' in data else before.get('discount')
 supplier=clean_supplier(data['supplier']) if 'supplier' in data else before.get('supplier')
 basis=clean_rate_basis(data['rate_basis']) if 'rate_basis' in data else before.get('rate_basis')
 if basis is not None and x['rate'] is None:raise Invalid('Enter the quoted rate.')
 if before.get('rate_basis') is not None and 'rate_basis' not in data and any(x[k]!=before[k] for k in ('qty','rate','amount')):raise Invalid('Edit the rate basis and amount in the full expense form.')
 if discount is not None and discount['net']!=x['amount']:
  raise Invalid('Edit the discount in the full expense form before changing its net amount.')
 led=get_ledger(c,x['ledger_id'])
 if not led:raise Invalid('Register not found.')
 keep=(before['category'],before.get('subcategory') or '')
 import construction_stock
 stage_linked=construction_stock.protects_expense(c,before['ledger_id'],eid)
 if stage_linked and construction_stock.booked_expense(c,before['ledger_id'],eid) and (
     discount!=before.get('discount') or basis!=before.get('rate_basis')
     or any(x[k]!=before[k] for k in ('date','qty','unit','rate','amount'))):
  construction_stock.detach_entry(c,before['ledger_id'],eid,source,'Register entry changed');stage_linked=False
 if stage_linked and (x['ledger_id']!=before['ledger_id'] or x['direction']!=before['direction']
     or bool(data.get('plot_acquisition',before['plot_acquisition']))!=before['plot_acquisition']):
  construction_stock.detach_entry(c,before['ledger_id'],eid,source,'Register entry changed');stage_linked=False
 x['category'],x['subcategory']=resolve_category(c,led['type'],x['category'],x['subcategory'],source,keep=keep)
 c.execute('UPDATE expenses SET ledger_id=?,date=?,voucher=?,description=?,category=?,subcategory=?,qty=?,rate=?,unit=?,amount=?,direction=?,updated_at=? WHERE id=?',(x['ledger_id'],x['date'],x['voucher'],x['description'],x['category'],x['subcategory'],x['qty'],x['rate'],x['unit'],x['amount'],x['direction'],now(),eid))
 selected=led['type']=='plot' and (data.get('plot_acquisition',before['plot_acquisition']) is True)
 if selected!=before['plot_acquisition']:classify_plot_cost(c,eid,selected)
 if discount!=before.get('discount'):save_discount(c,eid,discount)
 if supplier!=before.get('supplier'):set_meta(c,SUPPLIER_PREFIX+eid,supplier)
 if basis!=before.get('rate_basis'):set_meta(c,RATE_BASIS_PREFIX+eid,basis)
 save_note(c,eid,x['note'])
 if 'unpaid' in data:
  new_unpaid=bool(data['unpaid']) and x['direction']!='adjustment'
  if new_unpaid:set_meta(c,UNPAID_PREFIX+eid,True)
  else:c.execute('DELETE FROM app_meta WHERE key=?',(UNPAID_PREFIX+eid,))
 after=get_expense(c,eid)
 if stage_linked:construction_stock.follow_expense_edit(c,before['ledger_id'],eid,before,after,source=source)
 norm_=lambda x,k:x.get(k) if k in('qty','rate','amount') else (bool(x.get(k)) if k=='unpaid' else (x.get(k) or ''))
 changed=[k for k in('date','voucher','description','category','subcategory','qty','rate','unit','amount','direction','ledger_id','plot_acquisition','discount','supplier','rate_basis','note','unpaid') if norm_(before,k)!=norm_(after,k)]
 if changed:hist(c,'update','expense',eid,x['ledger_id'],exp_summary(after)+' — changed '+', '.join(changed),before=before,after=after,batch=batch,source=source)
 return eid

def delete_expense(c,eid,source='desktop',batch=None):
 if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
 before=get_expense(c,eid)
 if not before:return False
 import construction_stock
 if construction_stock.protects_expense(c,before['ledger_id'],eid):
  construction_stock.detach_entry(c,before['ledger_id'],eid,source,'Register entry deleted')
 reason=_expense_link_reason(c,eid)
 if reason=='bill payment':
  # Keep the books in step: compensate the original settlement journal and
  # unlink it, so the bill returns to needs_review instead of silently vanishing
  # from every outstanding total while its GL posting stays behind.
  import accounting
  rows=[dict(r) for r in c.execute('SELECT * FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL',(eid,))]
  for s in rows:
   # Keep the link so the bill is visibly needs_review; only its GL posting is
   # compensated, because the evidence entry no longer exists.
   accounting.unlink_settlement(c,{**s,'ledger_id':before['ledger_id']},source=source)
 elif reason=='contractor advance':
  import accounting
  aid=c.execute('SELECT id FROM advances WHERE expense_id=? AND reverses_id IS NULL ORDER BY rowid LIMIT 1',(eid,)).fetchone()[0]
  accounting.detach_advance(c,aid,source)
 c.execute('DELETE FROM expenses WHERE id=?',(eid,))
 hist(c,'delete','expense',eid,before['ledger_id'],exp_summary(before),before=before,batch=batch,source=source)
 return True

def clean_ledger(data,new=True):
 name=re.sub(r'\s+',' ',str(data.get('name','')).strip())
 if not name:raise Invalid('Please enter a register name.')
 if len(name)>150:raise Invalid('Register name is too long.')
 typ=data.get('type','general')
 if new and typ not in('plot','general'):raise Invalid('Unknown register type.')
 try:opening=whole_rupees(float(data.get('opening') or 0))
 except Exception:raise Invalid('Opening amount must be a number.')
 if isinstance(data.get('opening'),bool) or opening<0 or opening>MAX_AMOUNT:raise Invalid('Opening amount is out of range.')
 return {'name':name,'type':typ,'address':str(data.get('address','') or '').strip()[:500],'opening':opening}

def add_ledger(c,data,source='desktop',lid=None,is_sample=0,batch=None,created_at=None):
 x=clean_ledger(data);lid=lid or uuid.uuid4().hex
 if created_at:c.execute('INSERT INTO ledgers(id,name,type,address,opening,is_sample,created_at) VALUES (?,?,?,?,?,?,?)',(lid,x['name'],x['type'],x['address'],x['opening'],is_sample,created_at))
 else:c.execute('INSERT INTO ledgers(id,name,type,address,opening,is_sample) VALUES (?,?,?,?,?,?)',(lid,x['name'],x['type'],x['address'],x['opening'],is_sample))
 hist(c,'create','ledger',lid,lid,f"Register “{x['name']}” created",after=get_ledger(c,lid),batch=batch,source=source)
 return lid

def update_ledger(c,lid,data,source='desktop',batch=None):
 before=get_ledger(c,lid)
 if not before:raise KeyError('Register not found.')
 x=clean_ledger({**data,'type':before['type']},new=False)
 c.execute('UPDATE ledgers SET name=?,address=?,opening=? WHERE id=?',(x['name'],x['address'],x['opening'],lid))
 after=get_ledger(c,lid)
 if any(before[k]!=after[k] for k in('name','address','opening')):
  hist(c,'update','ledger',lid,lid,f"Register “{after['name']}” details changed",before=before,after=after,source=source,batch=batch)
 return lid

FINANCIAL_REGISTER_TABLES=('payable_bills','receivable_invoices','advances','credit_notes',
 'cash_bank_accounts','cash_bank_transfers','bank_statement_lines')

def delete_ledger(c,lid,source='desktop',batch=None):
 if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
 led=get_ledger(c,lid)
 if not led:return False
 import construction_stock
 if construction_stock.has_records(c,lid):
  raise Invalid('This register has construction stock or stage records and cannot be deleted.')
 for table in FINANCIAL_REGISTER_TABLES:
  if c.execute("SELECT 1 FROM sqlite_master WHERE name=?",(table,)).fetchone() \
     and c.execute('SELECT 1 FROM '+table+' WHERE ledger_id=? LIMIT 1',(lid,)).fetchone():
   raise Invalid('This register still has bills, invoices, advances or bank records. '
                 'Finish or reverse them before deleting the register.')
 import purchase_groups
 groups=get_meta(c,purchase_groups.KEY,{}) or {}
 if any(isinstance(g,dict) and g.get('status')=='active' and g.get('ledger_id')==lid for g in groups.values()):
  raise Invalid('This register still has Shared Bills. Ungroup them before deleting the register.')
 items=[get_expense(c,r['id']) for r in c.execute('SELECT id FROM expenses WHERE ledger_id=? ORDER BY date,created_at,rowid',(lid,))]
 c.execute('DELETE FROM expenses WHERE ledger_id=?',(lid,))
 c.execute('DELETE FROM ledgers WHERE id=?',(lid,))
 hist(c,'delete','ledger',lid,lid,f"Register “{led['name']}” deleted with {len(items)} entries",before={'ledger':led,'expenses':items},batch=batch,source=source)
 return True

def _insert_raw_expense(c,x):
 c.execute('INSERT INTO expenses(id,ledger_id,date,voucher,description,category,subcategory,qty,rate,unit,amount,direction,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
  (x['id'],x['ledger_id'],x['date'],x.get('voucher') or '',x['description'],x.get('category') or FALLBACK_CATEGORY,x.get('subcategory') or '',x.get('qty') or 1,x.get('rate'),x.get('unit') or '',x['amount'],x.get('direction') or 'expense',x.get('created_at'),x.get('updated_at')))
 # Metadata lives in app_meta and survives the row's deletion. A full snapshot
 # (get_expense) restores every field; an older raw-row snapshot has no metadata
 # keys, so whatever is still saved for the entry is kept instead of erased.
 if 'note' in x:save_note(c,x['id'],x.get('note') or '')
 if 'supplier' in x:
  if x['supplier'] is None:c.execute('DELETE FROM app_meta WHERE key=?',(SUPPLIER_PREFIX+x['id'],))
  else:set_meta(c,SUPPLIER_PREFIX+x['id'],x['supplier'])
 if 'discount' in x:save_discount(c,x['id'],x['discount'])
 if 'rate_basis' in x:
  if x['rate_basis'] is None:c.execute('DELETE FROM app_meta WHERE key=?',(RATE_BASIS_PREFIX+x['id'],))
  else:set_meta(c,RATE_BASIS_PREFIX+x['id'],x['rate_basis'])
 if 'plot_acquisition' in x:classify_plot_cost(c,x['id'],bool(x['plot_acquisition']))
 if 'unpaid' in x:
  if x['unpaid']:set_meta(c,UNPAID_PREFIX+x['id'],True)
  else:c.execute('DELETE FROM app_meta WHERE key=?',(UNPAID_PREFIX+x['id'],))

def _relink_payment(c,eid,source):
 """Deleting a bill-payment entry compensated its posting but kept the link; bringing it back re-posts it."""
 if c.execute("SELECT 1 FROM sqlite_master WHERE name='payable_settlements'").fetchone()     and c.execute('SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL',(eid,)).fetchone():
  import accounting
  accounting.relink_settlements(c,eid,source)

def restore_history(c,hid,source='desktop'):
 """Undo one history record: bring back a deleted entry/register, or revert an edit."""
 h=c.execute('SELECT * FROM history WHERE id=?',(hid,)).fetchone()
 if not h:raise KeyError('History record not found.')
 h=dict(h);before=json.loads(h['before']) if h['before'] else None
 if h['action']=='delete' and h['entity']=='expense':
  if get_expense(c,h['entity_id']):raise Invalid('This entry is already back in its register.')
  if not get_ledger(c,before['ledger_id']):raise Invalid('Restore its register first.')
  _insert_raw_expense(c,before)
  _relink_payment(c,before['id'],source)
  hist(c,'restore','expense',before['id'],before['ledger_id'],exp_summary(before)+' — restored',after=before,source=source)
  return {'ledger_id':before['ledger_id'],'id':before['id']}
 if h['action']=='delete' and h['entity']=='ledger':
  led=before['ledger']
  if get_ledger(c,led['id']):raise Invalid('This register already exists.')
  c.execute('INSERT INTO ledgers(id,name,type,address,opening,created_at,is_sample) VALUES (?,?,?,?,?,?,?)',(led['id'],led['name'],led['type'],led.get('address',''),led.get('opening',0),led.get('created_at'),led.get('is_sample',0) or 0))
  n=0
  for x in before['expenses']:
   if not get_expense(c,x['id']):_insert_raw_expense(c,x);n+=1
  hist(c,'restore','ledger',led['id'],led['id'],f"Register “{led['name']}” restored with {n} entries",after=led,source=source)
  return {'ledger_id':led['id']}
 if h['action']=='update' and h['entity']=='expense':
  cur=get_expense(c,h['entity_id'])
  if not cur:raise Invalid('This entry no longer exists.')
  update_expense(c,cur['id'],before,source=source)
  return {'ledger_id':before['ledger_id'],'id':cur['id']}
 if h['action']=='update' and h['entity']=='ledger':
  update_ledger(c,h['entity_id'],before,source=source);return {'ledger_id':h['entity_id']}
 if h['action']=='create' and h['entity']=='expense':
  delete_expense(c,h['entity_id'],source=source);return {'ledger_id':h['ledger_id']}
 if h['entity']=='project_document' and h['action'] in ('delete','update'):
  import project_file
  return project_file.restore(c,h['entity_id'],source) if h['action']=='delete' else project_file.revert(c,h['entity_id'],before,source)
 if h['action']=='delete' and h['entity']=='attachment':
  import attachments,purchase_groups
  a=attachments.get(c,h['entity_id'],include_deleted=True)
  if a and str(a.get('expense_id') or '').startswith(purchase_groups.OWNER):
   return purchase_groups.restore_bill(c,h['entity_id'],source)
  if a and str(a.get('expense_id') or '').startswith('bill:'):
   import payables
   return payables.restore_bill_receipt(c,h['entity_id'],source)  # bill-owned receipt undo
  return attachments.restore(c,h['entity_id'],source)
 raise Invalid('This change can’t be undone automatically.')

def undo_batch(c,batch,source='desktop'):
 """Atomic, idempotent batch undo. Never overwrite edits made after the operation."""
 if get_meta(c,'undone_batch:'+batch):return 0
 changes=[dict(h) for h in c.execute('SELECT * FROM history WHERE batch=? ORDER BY id DESC',(batch,))]
 if not changes:raise Invalid('This operation no longer exists.')
 if any(h['entity']=='construction' for h in changes):
  raise Invalid('This merge included linked construction records. Use the verified before-merge backup to replace the whole timeline if needed.')
 created_ids={h['entity_id'] for h in changes if h['entity']=='expense' and h['action']=='create'}
 for h in changes:
  if h['entity']=='payable_convert' and h['action']=='create':
   after=json.loads(h['after'])
   active=[dict(r) for r in c.execute('SELECT id,expense_id FROM payable_settlements WHERE bill_id=? AND unlinked_at IS NULL',(after['bill_id'],))]
   allowed={after['expense_id']} if after.get('mode')=='partial' else set()
   if any(r['expense_id'] not in allowed for r in active):
    raise Invalid('This supplier bill has already been paid or changed in Payables. Reverse it in Payables first.')
  if h['entity']=='expense' and h['action']=='delete':
   before=json.loads(h['before']);current=get_expense(c,h['entity_id'])
   if not get_ledger(c,before['ledger_id']):raise Invalid('Restore the register before undoing its deleted entries.')
   if current and any(current.get(k)!=v for k,v in before.items()):raise Invalid('A deleted entry was restored and changed. Review its history before undoing the whole deletion.')
  if h['entity'] in ('expense','ledger','project_document') and h['action'] in ('create','update'):
   later=c.execute("SELECT 1 FROM history WHERE entity=? AND entity_id=? AND id>? AND ifnull(batch,'')<>? LIMIT 1",(h['entity'],h['entity_id'],h['id'],batch)).fetchone()
   if later:raise Invalid('An entry or register changed after this operation. Review its history before undoing the whole batch.')
  if h['entity']=='ledger' and h['action']=='create':
   remaining={r[0] for r in c.execute('SELECT id FROM expenses WHERE ledger_id=?',(h['entity_id'],))}-created_ids
   if remaining:raise Invalid('This imported register now contains unrelated entries. Review its history before undoing.')
   if c.execute("SELECT 1 FROM sqlite_master WHERE name='project_documents'").fetchone() and c.execute('SELECT 1 FROM project_documents WHERE ledger_id=? AND deleted_at IS NULL LIMIT 1',(h['entity_id'],)).fetchone():raise Invalid('This imported register now contains supporting documents. Review its history before undoing.')
 n=0
 # Restore the category name before reverting entries that use it. Otherwise an
 # entry restored to the old name can recreate that category and collide with
 # the still-renamed category row (ux_categories_name).
 ordered=[h for h in changes if h['entity']=='category' and h['action']=='update'] + \
         [h for h in changes if h['entity']=='payable_convert' and h['action']=='create'] + \
         [h for h in changes if not ((h['entity']=='category' and h['action']=='update') or (h['entity']=='payable_convert' and h['action']=='create'))]
 for h in ordered:
  if h['entity']=='payable_convert' and h['action']=='create':
   import payables
   after=json.loads(h['after']);bill_id=after['bill_id'];lid=h['ledger_id']
   if after.get('mode')=='partial':
    for s in c.execute('SELECT id FROM payable_settlements WHERE bill_id=? AND expense_id=? AND unlinked_at IS NULL',(bill_id,after['expense_id'])).fetchall():
     payables.correct(c,lid,'unlink',{'op_id':uuid.uuid4().hex,'bill_id':bill_id,'settlement_id':s[0],'reason':'Convert undone'},source)
   brow=c.execute('SELECT archived_at FROM payable_bills WHERE id=?',(bill_id,)).fetchone()
   if brow and not brow[0]:
    payables.correct(c,lid,'archive',{'op_id':uuid.uuid4().hex,'bill_id':bill_id,'confirmed':True,'reason':'Convert undone'},source)
    n+=1
  elif h['entity']=='expense' and h['action']=='delete':
   before=json.loads(h['before'])
   if not get_expense(c,h['entity_id']):
    _insert_raw_expense(c,before)
    _relink_payment(c,before['id'],source)
    hist(c,'restore','expense',before['id'],before['ledger_id'],exp_summary(before)+' — bulk deletion undone',after=before,source=source);n+=1
  elif h['entity']=='expense' and h['action']=='create':
   if delete_expense(c,h['entity_id'],source=source):n+=1
  elif h['entity']=='expense' and h['action']=='update' and get_expense(c,h['entity_id']):
   b=json.loads(h['before'])
   # Use the same full-entry restore as a single-item undo: discount, supplier,
   # rate basis and plot-cost classification must return with the amount.
   update_expense(c,h['entity_id'],b,source=source)
   hist(c,'restore','expense',b['id'],b['ledger_id'],exp_summary(b)+' — change undone',after=get_expense(c,b['id']),source=source);n+=1
  elif h['entity']=='ledger' and h['action']=='update':
   b=json.loads(h['before']);update_ledger(c,b['id'],b,source=source)
  elif h['entity']=='ledger' and h['action']=='create':
   if get_ledger(c,h['entity_id']):delete_ledger(c,h['entity_id'],source=source)
  elif h['entity']=='project_document' and h['action']=='create':
   import project_file
   doc=project_file.get(c,h['entity_id'])
   if doc:project_file.remove(c,h['entity_id'],source)
  elif h['entity']=='attachment' and h['action']=='update':
   b=json.loads(h['before']) if h.get('before') else {}
   if 'expense_id' in b:
    c.execute('UPDATE attachments SET expense_id=? WHERE id=?',(b['expense_id'],h['entity_id']));n+=1
  elif h['entity']=='attachment' and h['action']=='create':
   r=c.execute('SELECT deleted_at FROM attachments WHERE id=?',(h['entity_id'],)).fetchone()
   if r and not r[0]:c.execute('UPDATE attachments SET deleted_at=? WHERE id=?',(now(),h['entity_id']));n+=1
  elif h['entity']=='category' and h['action']=='update':
   b=json.loads(h['before'])
   if c.execute('SELECT 1 FROM categories WHERE id=?',(b['id'],)).fetchone():c.execute('UPDATE categories SET name=?,updated_at=? WHERE id=?',(b['name'],now(),b['id']))
 set_meta(c,'undone_batch:'+batch,True)
 return n


def deleted_items(c,limit=300):
 out=[]
 for h in c.execute("SELECT id,at,entity,entity_id,ledger_id,summary,source,before FROM history WHERE action='delete' ORDER BY id DESC LIMIT 2000"):
  if h['entity'] not in('expense','ledger','attachment','project_document'):continue
  if h['entity']=='expense' and get_expense(c,h['entity_id']):continue
  if h['entity']=='ledger' and get_ledger(c,h['entity_id']):continue
  if h['entity']=='attachment':
   a=c.execute('SELECT deleted_at FROM attachments WHERE id=?',(h['entity_id'],)).fetchone()
   if not a or not a[0]:continue
  if h['entity']=='project_document':
   doc=c.execute('SELECT deleted_at FROM project_documents WHERE id=?',(h['entity_id'],)).fetchone()
   if not doc or not doc[0]:continue
  if any(o['entity_id']==h['entity_id'] for o in out):continue
  b=json.loads(h['before']) if h['before'] else {}
  led=get_ledger(c,b.get('ledger_id')) if h['entity']=='expense' else get_ledger(c,h['ledger_id']) if h['entity'] in ('attachment','project_document') and h['ledger_id'] else None
  out.append({'id':h['id'],'at':h['at'],'entity':h['entity'],'entity_id':h['entity_id'],'summary':h['summary'],'source':h['source'],
              'ledger_name':(led or {}).get('name') or (b.get('ledger') or {}).get('name',''),'ledger_missing':h['entity']=='expense' and not led,
              'date':b.get('date'),'amount':b.get('amount'),'count':len(b.get('expenses',[])) if h['entity']=='ledger' else None})
  if len(out)>=limit:break
 return out

EXPENSE_HISTORY_FIELDS = ('ledger_id','date','voucher','description','category','subcategory','qty','unit','rate','amount','direction','plot_acquisition','discount','supplier','rate_basis','note','unpaid','created_at','updated_at')

def expense_history(c,eid):
 if not get_expense(c,eid):raise KeyError('This entry no longer exists.')
 events=[]
 for raw in c.execute("""SELECT id,at,action,entity,summary,source,before,after FROM history
  WHERE (entity='expense' AND entity_id=?) OR
  (entity IN ('attachment','attachment-record') AND (
    CASE WHEN json_valid(before) THEN json_extract(before,'$.expense_id') END=? OR
    CASE WHEN json_valid(after) THEN json_extract(after,'$.expense_id') END=?))
  ORDER BY id DESC LIMIT 101""",(eid,eid,eid)):
  event=dict(raw)
  before=json.loads(event.pop('before') or 'null') or {}
  after=json.loads(event.pop('after') or 'null') or {}
  if event['entity']=='expense' and isinstance(before,dict) and isinstance(after,dict):
   event['changes']=[{'field':k,'before':before.get(k),'after':after.get(k)}
                     for k in EXPENSE_HISTORY_FIELDS if before.get(k)!=after.get(k)]
  events.append(event)
 return {'items':events[:100],'more':len(events)>100}

def history_list(c,ledger_id=None,limit=200,before_id=None):
 q='SELECT id,at,action,entity,entity_id,ledger_id,summary,source,batch FROM history WHERE 1=1';p=[]
 if ledger_id:q+=' AND ledger_id=?';p.append(ledger_id)
 if before_id:q+=' AND id<?';p.append(before_id)
 q+=' ORDER BY id DESC LIMIT ?';p.append(limit)
 return [dict(r) for r in c.execute(q,p)]

# ---------------------------------------------------------------------------
# sample data (only ever on request, always flagged)
# ---------------------------------------------------------------------------
def load_sample(c,source='desktop'):
 if get_ledger(c,'sample-plot'):return
 add_ledger(c,{'name':'Sample · Plot No. 101','type':'plot','address':'Example project — not real data','opening':150000},source,lid='sample-plot',is_sample=1)
 add_ledger(c,{'name':'Sample · Home Expenses','type':'general','address':'Example household — not real data','opening':0},source,lid='sample-home',is_sample=1)
 for lid,desc,amount in (('sample-plot','Example gravel',1200),('sample-home','Example groceries',500)):
  add_expense(c,{'ledger_id':lid,'date':datetime.date.today().isoformat(),'description':desc,'amount':amount},source,record=False)


def remove_samples(c,source='desktop'):
 n=0
 for r in c.execute('SELECT id FROM ledgers WHERE is_sample>0').fetchall():
  delete_ledger(c,r[0],source);n+=1
 return n

def keep_samples(c):
 c.execute('UPDATE ledgers SET is_sample=0 WHERE is_sample=2')

# ---------------------------------------------------------------------------
# reads
# ---------------------------------------------------------------------------
NET="CASE WHEN direction='expense' THEN amount ELSE -amount END"
def ledger_summaries(c):
 st={r['ledger_id']:r for r in c.execute(f"SELECT ledger_id,count(*) n,coalesce(sum({NET}),0) total,max(date) last FROM expenses GROUP BY ledger_id")}
 out=[]
 for r in c.execute('SELECT * FROM ledgers ORDER BY created_at,id'):
  l=dict(r);s=st.get(l['id'])
  l['count']=s['n'] if s else 0;l['expenses']=s['total'] if s else 0;l['total']=l['opening']+l['expenses'];l['last_date']=s['last'] if s else None
  out.append(l)
 return out

def suggestions(c,lid=None,limit=500):
 """Distinct descriptions with their latest category / subcategory / rate / amount — one pass."""
 where='WHERE ledger_id=?' if lid else '';p=(lid,) if lid else ()
 return [dict(r) for r in c.execute(f'''SELECT description,n,category,subcategory,CASE WHEN (SELECT value FROM app_meta WHERE key='expense_rate_basis:'||id) IS NOT NULL AND (SELECT value FROM app_meta WHERE key='expense_rate_basis:'||id)!='null' THEN NULL ELSE rate END rate,unit,amount,voucher,lastd FROM (
   SELECT id,description,category,ifnull(subcategory,'') subcategory,rate,ifnull(unit,'') unit,amount,voucher,count(*) OVER (PARTITION BY description) n,
          row_number() OVER (PARTITION BY description ORDER BY date DESC,created_at DESC,rowid DESC) rn,
          max(date) OVER (PARTITION BY description) lastd
   FROM expenses {where}) WHERE rn=1 ORDER BY lastd DESC,n DESC LIMIT {int(limit)}''',p)]


# ---------------------------------------------------------------------------
# preferences that travel with the data (theme, entry behaviour, report defaults)
# ---------------------------------------------------------------------------
def _clean_pill_items(items):
 out,seen=[],set()
 for x in items or []:
  if isinstance(x,str) and x in PILL_ITEMS and x not in seen:
   out.append(x);seen.add(x)
 return out
def get_prefs(c):
 p=get_meta(c,'prefs',{}) or {}
 out={}
 for k,v in DEFAULT_PREFS.items():
  if isinstance(v,dict):
   merged={**v,**(p.get(k) or {})}
   if k=='pill':
    merged['enabled']=bool(merged.get('enabled',True))
    raw=merged.get('items')
    merged['items']=_clean_pill_items(raw) if isinstance(raw,list) else list(DEFAULT_PILL_ITEMS)
   out[k]=merged
  else:
   out[k]=p.get(k,v)
 return out
def set_prefs(c,patch):
 p=get_meta(c,'prefs',{}) or {}
 for k,v in patch.items():
  if k not in DEFAULT_PREFS:continue
  if isinstance(DEFAULT_PREFS[k],dict):
   if not isinstance(v,dict):raise Invalid('Invalid preference.')
   cleaned={kk:vv for kk,vv in v.items() if kk in DEFAULT_PREFS[k]}
   if k=='pill':
    if 'enabled' in cleaned and not isinstance(cleaned['enabled'],bool):raise Invalid('Quick bar switch must be on or off.')
    if 'items' in cleaned:
     if not isinstance(cleaned['items'],list):raise Invalid('Invalid quick bar items.')
     cleaned['items']=_clean_pill_items(cleaned['items'])
   p[k]={**(p.get(k) or {}),**cleaned}
  else:p[k]=v
 if p.get('theme') not in(None,'system','light','dark'):raise Invalid('Unknown theme.')
 if p.get('language') not in(None,'en','ur'):raise Invalid('Unknown language.')
 if any(not isinstance(v,bool) for v in (p.get('assist') or {}).values()):raise Invalid('Smart help switches must be on or off.')
 set_meta(c,'prefs',p);return get_prefs(c)

# ---------------------------------------------------------------------------
# categories
# ---------------------------------------------------------------------------
def has_categories(c):
 return bool(c.execute("SELECT 1 FROM sqlite_master WHERE name='categories'").fetchone())

def find_category(c,scope,name,parent_id=None):
 r=c.execute("SELECT * FROM categories WHERE scope=? AND ifnull(parent_id,'')=? AND name=? COLLATE NOCASE",(scope,parent_id or '',name)).fetchone()
 return dict(r) if r else None

def resolve_category(c,scope,cat,sub,source,keep=None):
 """Return the canonical (category, subcategory) names. Unknown names are added to the list
 (custom categories), except in Fixed Categories mode where entry from this PC or a phone
 must use the list. Imports/restores always keep the original names (never reclassified)."""
 if not has_categories(c):return cat,sub
 if keep and cat.casefold()==keep[0].casefold() and sub.casefold()==(keep[1] or '').casefold():return keep[0],keep[1] or ''
 fixed=get_prefs(c)['entry'].get('fixed_categories') and (source in('desktop','phone') or source.startswith('phone:'))
 row=find_category(c,scope,cat)
 if not row:
  if fixed:raise Invalid(f'“{cat}” isn’t in your category list. Choose a category from the list, or add it in Settings › Categories.')
  row=_insert_category(c,scope,cat,None)
 elif fixed and not row['active']:raise Invalid(f'The category “{row["name"]}” is turned off. Choose another one.')
 if sub:
  srow=find_category(c,scope,sub,row['id'])
  if not srow:
   if fixed:raise Invalid(f'“{sub}” isn’t a subcategory of {row["name"]}.')
   srow=_insert_category(c,scope,sub,row['id'])
  sub=srow['name']
 return row['name'],sub

def _insert_category(c,scope,name,parent_id):
 nxt=c.execute("SELECT coalesce(max(sort),0)+10 FROM categories WHERE scope=? AND ifnull(parent_id,'')=?",(scope,parent_id or '')).fetchone()[0]
 misc=None if parent_id else c.execute("SELECT id,sort FROM categories WHERE scope=? AND parent_id IS NULL AND name='Miscellaneous'",(scope,)).fetchone()
 sort=nxt
 if misc:   # new categories go just before "Miscellaneous", which stays last
  sort=misc['sort'];c.execute('UPDATE categories SET sort=? WHERE id=?',(nxt,misc['id']))
 cid=uuid.uuid4().hex
 c.execute('INSERT INTO categories(id,scope,name,parent_id,sort,active,builtin,created_at) VALUES (?,?,?,?,?,1,0,?)',(cid,scope,name,parent_id,sort,now()))
 return dict(c.execute('SELECT * FROM categories WHERE id=?',(cid,)).fetchone())

def clean_cat_name(n):
 n=re.sub(r'\s+',' ',str(n or '').strip())
 if not n:raise Invalid('Please enter a category name.')
 if len(n)>80:raise Invalid('Category name is too long.')
 if '›' in n:raise Invalid('Category names can’t contain “›”.')
 return n

def list_categories(c,scope,include_inactive=True):
 rows=[dict(r) for r in c.execute("SELECT * FROM categories WHERE scope=? ORDER BY sort,name COLLATE NOCASE",(scope,))]
 usage={(r[0] or '').casefold():(r[1],r[2]) for r in c.execute("SELECT e.category,count(*),max(e.date) FROM expenses e JOIN ledgers l ON l.id=e.ledger_id WHERE l.type=? GROUP BY e.category COLLATE NOCASE",(scope,))}
 subuse={((r[0] or '').casefold(),(r[1] or '').casefold()):r[2] for r in c.execute("SELECT e.category,e.subcategory,count(*) FROM expenses e JOIN ledgers l ON l.id=e.ledger_id WHERE l.type=? AND ifnull(e.subcategory,'')<>'' GROUP BY e.category COLLATE NOCASE,e.subcategory COLLATE NOCASE",(scope,))}
 top=[r for r in rows if not r['parent_id']]
 for t in top:
  u=usage.get(t['name'].casefold(),(0,None));t['count'],t['last_used']=u
  t['subs']=[{**s_,'count':subuse.get((t['name'].casefold(),s_['name'].casefold()),0)} for s_ in rows if s_['parent_id']==t['id'] and (include_inactive or s_['active'])]
 if not include_inactive:top=[t for t in top if t['active']]
 return top

def recent_categories(c,ledger_id,limit=5):
 out=[]
 for r in c.execute("SELECT category,subcategory FROM expenses WHERE ledger_id=? ORDER BY created_at DESC,rowid DESC LIMIT 60",(ledger_id,)):
  k=(r[0],r[1] or '')
  if k not in out:out.append(k)
  if len(out)>=limit:break
 return [{'category':a,'subcategory':b} for a,b in out]

def add_category(c,scope,name,parent_id=None,source='desktop'):
 if scope not in('plot','general'):raise Invalid('Unknown register type.')
 name=clean_cat_name(name)
 if parent_id and not c.execute('SELECT 1 FROM categories WHERE id=? AND scope=? AND parent_id IS NULL',(parent_id,scope)).fetchone():raise Invalid('Parent category not found.')
 if find_category(c,scope,name,parent_id):raise Invalid(f'“{name}” already exists here.')
 row=_insert_category(c,scope,name,parent_id)
 hist(c,'create','category',row['id'],None,f"Category “{name}” added",after=row,source=source)
 return row

def update_category(c,cid,data,source='desktop'):
 """Rename / turn off / turn on. Renaming never changes existing entries unless the user
 explicitly asks (update_entries=True); that change is one undoable batch."""
 row=c.execute('SELECT * FROM categories WHERE id=?',(cid,)).fetchone()
 if not row:raise KeyError('Category not found.')
 row=dict(row);batch=None;moved=0
 if 'active' in data:
  c.execute('UPDATE categories SET active=?,updated_at=? WHERE id=?',(1 if data['active'] else 0,now(),cid))
  hist(c,'update','category',cid,None,f"Category “{row['name']}” turned {'on' if data['active'] else 'off'}",before=row,source=source)
 if data.get('name') is not None:
  new=clean_cat_name(data['name'])
  if new!=row['name']:
   other=find_category(c,row['scope'],new,row['parent_id'])
   if other and other['id']!=cid:raise Invalid(f'“{new}” already exists here.')
   batch='rename-'+uuid.uuid4().hex[:10]
   c.execute('UPDATE categories SET name=?,updated_at=? WHERE id=?',(new,now(),cid))
   hist(c,'update','category',cid,None,f"Category “{row['name']}” renamed to “{new}”",before=row,after={**row,'name':new},batch=batch,source=source)
   if data.get('update_entries'):
    if row['parent_id']:
     parent=c.execute('SELECT name FROM categories WHERE id=?',(row['parent_id'],)).fetchone()[0]
     q="SELECT e.* FROM expenses e JOIN ledgers l ON l.id=e.ledger_id WHERE l.type=? AND e.category=? COLLATE NOCASE AND e.subcategory=? COLLATE NOCASE";args=(row['scope'],parent,row['name']);field='subcategory'
    else:
     q="SELECT e.* FROM expenses e JOIN ledgers l ON l.id=e.ledger_id WHERE l.type=? AND e.category=? COLLATE NOCASE";args=(row['scope'],row['name']);field='category'
    for e in [dict(r) for r in c.execute(q,args)]:
     c.execute(f'UPDATE expenses SET {field}=?,updated_at=? WHERE id=?',(new,now(),e['id']))
     hist(c,'update','expense',e['id'],e['ledger_id'],exp_summary(e)+f' — {field} renamed to {new}',before=e,after={**e,field:new},batch=batch,source=source);moved+=1
 return {'id':cid,'batch':batch,'entries_updated':moved}

def reorder_categories(c,scope,ids):
 for i,cid in enumerate(ids):c.execute('UPDATE categories SET sort=?,updated_at=? WHERE id=? AND scope=?',(i*10,now(),cid,scope))

def delete_category(c,cid,source='desktop'):
 row=c.execute('SELECT * FROM categories WHERE id=?',(cid,)).fetchone()
 if not row:raise KeyError('Category not found.')
 row=dict(row)
 if row['parent_id']:
  parent=c.execute('SELECT name FROM categories WHERE id=?',(row['parent_id'],)).fetchone()[0]
  used=c.execute("SELECT count(*) FROM expenses e JOIN ledgers l ON l.id=e.ledger_id WHERE l.type=? AND e.category=? COLLATE NOCASE AND e.subcategory=? COLLATE NOCASE",(row['scope'],parent,row['name'])).fetchone()[0]
 else:
  used=c.execute("SELECT count(*) FROM expenses e JOIN ledgers l ON l.id=e.ledger_id WHERE l.type=? AND e.category=? COLLATE NOCASE",(row['scope'],row['name'])).fetchone()[0]
  used+=c.execute('SELECT count(*) FROM categories WHERE parent_id=?',(cid,)).fetchone()[0]
 if used:raise Invalid('This category is in use, so it can’t be removed. Turn it off instead — past entries keep it.')
 c.execute('DELETE FROM categories WHERE id=?',(cid,))
 hist(c,'delete','category',cid,None,f"Category “{row['name']}” removed",before=row,source=source)
 return True

# Explicit selected-entry deletion: calculation selection itself remains read-only.
BULK_DELETE_LIMIT=1000

def delete_selection(c,lid,ids):
 if not isinstance(ids,list) or not ids or len(ids)>BULK_DELETE_LIMIT or any(not isinstance(x,str) for x in ids) or len(set(ids))!=len(ids):
  raise Invalid('Select 1–1000 distinct entries from one register.')
 ledger=get_ledger(c,lid)
 if not ledger:raise Invalid('Register not found.')
 wanted=set(ids)
 items=[dict(x) for x in c.execute('SELECT * FROM expenses WHERE ledger_id=? ORDER BY date,created_at,rowid',(lid,)) if x['id'] in wanted]
 if len(items)!=len(wanted):raise Invalid('Some entries no longer belong to this register. Refresh the selection.')
 import attachments
 counts=attachments.counts(c)
 for x in items:x['receipt_count']=counts.get(x['id'],0)
 # A member of a Shared Bill can be deleted, but that silently lowers the bill's total.
 # The confirmation sheet shows it, and the single-entry delete asks first.
 groups=get_meta(c,'purchase_groups_v1',{}) or {}
 member={eid:gid for gid,g in groups.items() if isinstance(g,dict) and g.get('status')=='active'
         for eid in (g.get('expense_ids') or []) if eid in wanted}
 for x in items:x['shared_bill']=member.get(x['id'])
 digest=hashlib.sha256(json.dumps({'ledger':ledger,'items':items},sort_keys=True).encode()).hexdigest()
 return {'ledger':ledger,'items':items,'digest':digest,'count':len(items),'net':sum(x['amount'] if x['direction']=='expense' else -x['amount'] for x in items),
         'shared_bill_members':len(member)}

def apply_delete_selection(c,preview,source='desktop'):
 current=delete_selection(c,preview['ledger']['id'],[x['id'] for x in preview['items']])
 if current['digest']!=preview['digest']:raise Invalid('Selected entries, receipts or register changed. Refresh and confirm the deletion again.')
 batch='bulk-delete-'+uuid.uuid4().hex
 for x in current['items']:delete_expense(c,x['id'],source=source,batch=batch)
 hist(c,'bulk-delete','batch',batch,current['ledger']['id'],f"Deleted {current['count']} selected entries; net {fmt_amount(current['net'])}. Original receipts retained.",batch=batch,source=source)
 return {'batch':batch,'deleted':current['count'],'ledger_id':current['ledger']['id']}
