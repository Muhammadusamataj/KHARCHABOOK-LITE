"""Recovery points and a guard against silently opening an empty replacement database."""
import datetime,json,os,sqlite3,tempfile
from contextlib import closing
from pathlib import Path
import backup,store

def read_location(marker):
 try:return json.loads(marker.read_text(encoding='utf-8'))
 except (OSError,ValueError):return {}

def write_location(db,marker):
 with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
  count=c.execute('SELECT count(*) FROM ledgers').fetchone()[0]
 marker.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=marker.parent,delete=False) as f:
  temp=Path(f.name)
  json.dump({'database':str(db.resolve()),'has_registers':bool(count)},f)
 try:os.replace(temp,marker)
 finally:temp.unlink(missing_ok=True)

def guard_location(db,marker,alternatives=()):
 previous=read_location(marker)
 if db.exists():
  with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
   if not store.is_kharchabook_db(c):
    raise backup.BackupError(f'This file is not a valid Diwan-e-Hisaab database: {db}')
   if c.execute('SELECT 1 FROM ledgers LIMIT 1').fetchone():return
 for other in alternatives:
  if other.resolve()==db.resolve() or not other.is_file():continue
  try:
   with closing(sqlite3.connect(other.resolve().as_uri()+'?mode=ro',uri=True)) as c:
    found=store.is_kharchabook_db(c)
  except sqlite3.Error:continue
  if found:raise backup.BackupError(f'A previous database was found at {other}. Open Backup & Recovery to review it before proceeding.')
 if previous.get('has_registers'):
  raise backup.BackupError(f'The previous data location was {previous.get("database") or db}. The expected database is missing or has no registers. Review your recovery points.')
 if not db.exists() and any((db.parent/'Backups').rglob('*.kbackup')):
  raise backup.BackupError(f'The database is missing at {db}, but recovery backups exist. Review them before creating any new data.')

def accounting_identity(db):
 """Fields that an additive migration must preserve, including receipt/document identity."""
 fields={'ledgers':('id','name','type','opening'),
         'expenses':('id','ledger_id','date','voucher','description','qty','amount','direction'),
         'attachments':('id','expense_id','sha256','ext','deleted_at'),
         'project_documents':('id','ledger_id','attachment_id','expense_id','deleted_at')}
 identity={}
 with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
  for table,cols in fields.items():
   have=store.cols(c,table)
   if have:
    selected=[col for col in cols if col in have]
    identity[table]=selected,c.execute(f'SELECT {",".join(selected)} FROM {table} ORDER BY id').fetchall()
 return identity

def check_identity(db,identity):
 with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
  for table,(cols,expected) in identity.items():
   actual=c.execute(f'SELECT {",".join(cols)} FROM {table} ORDER BY id').fetchall()
   if actual!=expected:raise backup.BackupError(f'Upgrade verification found changes to {table}. The pre-upgrade backup was preserved.')

def preflight(db,folder,version,reason,attachment_root,allow_missing_attachments=False):
 """A complete, read-back verified recovery file before Setup, migration, or restore.
 allow_missing_attachments (2.9.3, updates only): receipt files that are already missing from the books do
 not stop an update, which never touches receipts; the backup holds everything that exists."""
 if not db.is_file():raise backup.BackupError(f'The existing database could not be located: {db}')
 folder.mkdir(parents=True,exist_ok=True)
 path=backup.unique(folder/f'Before {reason} {store.stamp()}.kbackup')
 backup.make_backup(db,path,version,'before '+reason,attachment_root,skip_missing=allow_missing_attachments)
 with tempfile.TemporaryDirectory(prefix='kb-verify-',dir=folder) as scratch:
  _,info=backup.inspect(path,scratch,version,allow_missing=allow_missing_attachments)
  if info.get('attachments_without_files') and not allow_missing_attachments:
   raise backup.BackupError('The recovery point could not be verified: attachment files are missing.')
 return str(path)

def change_path(folder):
 # A new checkpoint replaces only this day's automatic file after ZIP verification.
 # Existing timestamped recovery files and manual/pre-upgrade backups remain intact.
 return folder/f'Change daily {datetime.date.today().isoformat()}.kbackup'

def prune_changes(folder,daily=14,weekly=8):
 files=sorted(folder.glob('Change daily ????-??-??.kbackup'),key=lambda p:(p.stat().st_mtime_ns,p.name),reverse=True)
 keep=set();days=set();weeks=set()
 for path in files:
  day=datetime.date.fromtimestamp(path.stat().st_mtime)
  week=day.isocalendar()[:2]
  if day not in days and len(days)<daily:
   days.add(day);keep.add(path)
  if week not in weeks and len(weeks)<weekly:
   weeks.add(week);keep.add(path)
 for path in files:
  if path not in keep:path.unlink()
