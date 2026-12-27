"""Backups, transfer between PCs, restore (merge / replace) and scheduled backups.

A backup is a `.kbackup` file: a ZIP holding a consistent SQLite snapshot plus a manifest
(counts, per-register totals, SHA-256). The live database file is never copied or synced
directly — every backup is produced with SQLite's online backup API, written to a temporary
name and atomically renamed, so a cloud-sync client (Google Drive, OneDrive) only ever sees
complete files.
"""
import os,io,json,zipfile,hashlib,shutil,sqlite3,tempfile,threading,time,datetime,socket,uuid,re,string
from pathlib import Path
import store,attachments

FORMAT='kharchabook-backup';FORMAT_VERSION=2      # 2 = may contain attachments/ (v2.3)
MAX_UPLOAD=300*1024*1024
# Accounting tables counted in a backup manifest and in restore inspection (same list for both).
ACCOUNTING_COUNT_TABLES=('accounts','parties','journals','opening_balances','receivable_invoices','receivable_receipts','credit_notes','cash_bank_accounts','cash_bank_transfers','bank_statement_lines','bank_recon_matches')

class BackupError(Exception):pass
class PasswordRequired(BackupError):pass

# ---------------------------------------------------------------------------
# optional password protection: AES-256-GCM, key from scrypt (N=2^15, r=8, p=1)
# ---------------------------------------------------------------------------
ENC_AAD=b'kharchabook-backup-v1'
def _key(password,salt,n=1<<15,r=8,p=1):
 return hashlib.scrypt(password.encode('utf-8'),salt=salt,n=n,r=r,p=p,maxmem=128*1024*1024,dklen=32)
CHUNK=4*1024*1024
def encrypt_backup(plain_path,out_path,password,meta=None):
 """Streamed AES-256-GCM in 4 MB chunks (backups with many receipts can be large).
 Chunk i: nonce = prefix(8) + i(4); AAD binds the chunk index and the final-chunk flag, so
 chunks can't be reordered, dropped or truncated without detection."""
 from cryptography.hazmat.primitives.ciphers.aead import AESGCM
 if not password or len(password)<6:raise BackupError('Use a password of at least 6 characters.')
 salt=os.urandom(16);prefix=os.urandom(8);aes=AESGCM(_key(password,salt))
 man={'format':FORMAT,'format_version':3,'encrypted':True,'cipher':'AES-256-GCM','chunked':{'size':CHUNK,'nonce_prefix':prefix.hex()},
      'kdf':{'name':'scrypt','n':1<<15,'r':8,'p':1,'salt':salt.hex()},
      'created_at':store.now(),**{k:v for k,v in (meta or {}).items() if k in('app_version','reason','computer','attachments')}}
 out_path=Path(out_path);part=out_path.with_name(out_path.name+'.part')
 total=Path(plain_path).stat().st_size
 try:
  with zipfile.ZipFile(part,'w',zipfile.ZIP_STORED,allowZip64=True) as z:
   z.writestr('manifest.json',json.dumps(man,indent=1))
   with open(plain_path,'rb') as fi,z.open('payload.bin','w',force_zip64=True) as fo:
    i=0;done=0
    while True:
     b=fi.read(CHUNK);done+=len(b);final=done>=total
     n=prefix+i.to_bytes(4,'big');ct=aes.encrypt(n,b,ENC_AAD+i.to_bytes(4,'big')+(b'F' if final else b'C'))
     fo.write(len(ct).to_bytes(4,'big')+ct);i+=1
     if final:break
   z.writestr('README.txt','Diwan-e-Hisaab backup protected with a password.\r\nOpen it in Diwan-e-Hisaab (Settings > Backup & Transfer) and enter the password.\r\n')
  os.replace(part,out_path)
 finally:
  if part.exists():part.unlink()
 return man
def decrypt_backup(path,password,out_path):
 from cryptography.hazmat.primitives.ciphers.aead import AESGCM
 from cryptography.exceptions import InvalidTag
 try:z=zipfile.ZipFile(path)
 except zipfile.BadZipFile:raise BackupError('This backup file is damaged or incomplete.')
 with z:
  try:
   man=json.loads(z.read('manifest.json'))
   if not isinstance(man,dict):raise ValueError()
  except Exception:raise BackupError('The backup’s description file is unreadable.')
  k=man.get('kdf') or {}
  try:
   aes=AESGCM(_key(password or '',bytes.fromhex(k['salt']),int(k['n']),int(k['r']),int(k['p'])))
  except (KeyError,TypeError,ValueError):
   raise BackupError('This backup file is damaged or incomplete (its password details are unreadable).')
  if not man.get('chunked'):                     # 2.2 format: one block
   blob=z.read('payload.bin')
   if len(blob)<12+16:raise BackupError('This backup file is damaged or incomplete.')
   try:plain=aes.decrypt(blob[:12],blob[12:],ENC_AAD)
   except InvalidTag:raise PasswordRequired('That password isn’t right (or the file was changed).')
   Path(out_path).write_bytes(plain);return out_path
  try:prefix=bytes.fromhex(man['chunked']['nonce_prefix'])
  except (KeyError,TypeError,ValueError):raise BackupError('This backup file is damaged or incomplete.')
  if len(prefix)!=8:raise BackupError('This backup file is damaged or incomplete.')
  i=0;final=False
  try:
   with z.open('payload.bin') as fi,open(out_path,'wb') as fo:
    while True:
     hd=fi.read(4)
     if not hd:break
     if final:raise BackupError('This backup file is damaged (extra data after the end).')
     size=int.from_bytes(hd,'big') if len(hd)==4 else -1
     if not 0<size<=CHUNK+64:raise BackupError('This backup file is damaged or incomplete.')
     ct=fi.read(size);n=prefix+i.to_bytes(4,'big')
     try:b=aes.decrypt(n,ct,ENC_AAD+i.to_bytes(4,'big')+b'F')
     except InvalidTag:
      try:b=aes.decrypt(n,ct,ENC_AAD+i.to_bytes(4,'big')+b'C')
      except InvalidTag:
       if i==0:raise PasswordRequired('That password isn’t right (or the file was changed).')
       raise BackupError('This backup file is damaged (it changed after it was made).')
     else:final=True
     fo.write(b);i+=1
  except (zipfile.BadZipFile,EOFError,OSError) as e:
   if isinstance(e,BackupError):raise
   raise BackupError('This backup file is damaged or incomplete.')
  if not final:raise BackupError('This backup file is incomplete (it may not have finished copying).')
 return out_path

def sha256(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()

def summarize(c):
 direction="CASE WHEN e.direction='adjustment' THEN -e.amount ELSE e.amount END" if 'direction' in store.cols(c,'expenses') else 'e.amount'
 order='l.created_at,l.id' if 'created_at' in store.cols(c,'ledgers') else 'l.id'
 led=[dict(r) for r in c.execute(f"SELECT l.id,l.name,l.type,l.opening,count(e.id) n,coalesce(sum({direction}),0) total,min(e.date) first_date,max(e.date) last_date FROM ledgers l LEFT JOIN expenses e ON l.id=e.ledger_id GROUP BY l.id ORDER BY {order}")]
 return {'ledgers':len(led),'expenses':sum(x['n'] for x in led),'registers':led}

def make_backup(db,out_path,app_version,reason='manual',att_root=None,object_root=None,skip_missing=False):
 """Write a verified .kbackup file: database snapshot + every receipt file it refers to.
 The snapshot is taken first; attachment files are immutable and never removed while
 referenced, so the copied files always match the snapshot. Each file is SHA-256 checked
 while it is copied; a missing or changed file fails the backup (never a silent success)."""
 out_path=Path(out_path);out_path.parent.mkdir(parents=True,exist_ok=True);att_root=Path(att_root or attachments.STORE or Path(db).parent/'Attachments')
 scratch=Path(db).parent/'.work'
 if not scratch.is_dir():scratch=Path(tempfile.gettempdir())
 db_size=Path(db).stat().st_size
 wal=Path(str(db)+'-wal')
 try:db_size+=wal.stat().st_size
 except FileNotFoundError:pass
 free=shutil.disk_usage(scratch).free
 if free<db_size+50_000_000:
  raise BackupError(f'Not enough free space for a safe database snapshot ({free//1048576} MB free).')
 with attachments.LOCK,tempfile.TemporaryDirectory(dir=scratch) as td:
  snap=store.snapshot(db,Path(td)/'kharchabook.sqlite3')
  c=store.connect(snap)
  try:
   ok,msg=True,c.execute('PRAGMA quick_check').fetchone()[0]
   if msg!='ok':raise BackupError('The database failed its integrity check, backup not written: '+msg)
   if not store.is_kharchabook_db(c):raise BackupError('The selected database is not a Diwan-e-Hisaab database.')
   s=summarize(c);schema=c.execute('PRAGMA user_version').fetchone()[0]
   acct={}
   for table in ACCOUNTING_COUNT_TABLES:
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
     acct[table]=c.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
   dbid=store.get_meta(c,'db_id','') if store.cols(c,'app_meta') else ''
   refs=attachments.referenced(c)
   ndocs=c.execute('SELECT count(*) FROM project_documents WHERE deleted_at IS NULL').fetchone()[0] if store.cols(c,'project_documents') else 0
   nrows=c.execute('SELECT count(*) FROM attachments WHERE deleted_at IS NULL').fetchone()[0] if refs else 0
  finally:c.close()
  missing=[r for r in refs if not attachments.file_path(r['sha256'],r['ext'],att_root).exists()]
  if missing and skip_missing:refs=[r for r in refs if r not in missing]   # 2.9.3 update backups: files already gone are left out
  elif missing:raise BackupError(f'{len(missing)} receipt file(s) are missing from the Attachments folder, so the backup was not written. Open Settings › Data & History › Check Receipts.')
  if object_root is not None:
   for r in refs:
    src=attachments.file_path(r['sha256'],r['ext'],att_root)
    if src.stat().st_size!=r['size'] or sha256(src)!=r['sha256']:
     raise BackupError('An original receipt failed verification; the recovery point was not replaced.')
    attachments.put_file(src,r['ext'],object_root,expect_sha=r['sha256'])
    obj=attachments.file_path(r['sha256'],r['ext'],object_root)
    if obj.stat().st_size!=r['size'] or sha256(obj)!=r['sha256']:
     raise BackupError('A recovery attachment object failed verification; the recovery point was not replaced.')
  need=snap.stat().st_size+sum(int(r['size'] or 0) for r in refs if object_root is None)
  try:
   free=shutil.disk_usage(out_path.parent).free
   if free<need+50_000_000:raise BackupError(f'Not enough free space to write the backup (needs about {need//1048576+50} MB, {free//1048576} MB free).')
  except BackupError:raise
  except Exception:pass
  part=out_path.with_name(out_path.name+'.part');files=[];total=0
  try:
   with zipfile.ZipFile(part,'w',zipfile.ZIP_DEFLATED,allowZip64=True) as z:
    z.write(snap,'kharchabook.sqlite3')
    for r in refs:
     if object_root is not None:
      files.append({k:r[k] for k in ('sha256','ext','size')});total+=r['size']
      continue
     src=attachments.file_path(r['sha256'],r['ext'],att_root);h=hashlib.sha256();n=0
     with open(src,'rb') as fi,z.open(zipfile.ZipInfo('attachments/'+r['sha256']+r['ext'],date_time=time.localtime()[:6]),'w',force_zip64=True) as fo:
      for b in iter(lambda:fi.read(1<<20),b''):h.update(b);fo.write(b);n+=len(b)
     if h.hexdigest()!=r['sha256']:raise BackupError(f'A receipt file has changed or is damaged ({r["sha256"][:12]}…), so the backup was not written. Open Settings › Data & History › Check Receipts.')
     files.append({'sha256':r['sha256'],'ext':r['ext'],'size':n});total+=n
    manifest={'format':FORMAT,'format_version':FORMAT_VERSION,'app_version':app_version,'schema_version':schema,'db_id':dbid,
              'created_at':store.now(),'reason':reason,'computer':socket.gethostname(),'counts':{'ledgers':s['ledgers'],'expenses':s['expenses'],'attachments':nrows,**acct},
              'registers':s['registers'],'sha256':sha256(snap),'size':snap.stat().st_size,
              'attachments':{'count':nrows,'files':len(files),'bytes':total,'list':files}}
    if ndocs:manifest['counts']['documents']=ndocs
    if object_root is not None:manifest.update(format_version=FORMAT_VERSION+1,attachment_storage='recovery-objects-v1')
    z.writestr('manifest.json',json.dumps(manifest,indent=1,ensure_ascii=False))
    z.writestr('README.txt','Diwan-e-Hisaab backup (data + bill/receipt attachments).\r\nTo restore or move to another computer: open Diwan-e-Hisaab > Settings > Backup & Transfer > Restore or Transfer, then choose this file.\r\nDo not edit or unzip this file.\r\n')
   with zipfile.ZipFile(part) as z:   # read-back verification (CRC of every member) before publishing the file
    if z.testzip() is not None:raise BackupError('Backup verification failed.')
   os.replace(part,out_path)
  finally:
   if part.exists():part.unlink()
 return manifest

def staged_attachments(workdir):
 # Leave room for the full receipt hash on Windows, including nested safety backups.
 return Path(workdir)/'a'

def extract_attachments(z,manifest,workdir,object_root=None):
 """Unpack and SHA-256-verify the receipt files into the restore workspace."""
 att=(manifest or {}).get('attachments') or {}
 lst=att.get('list') or []
 root=staged_attachments(workdir)
 if not lst:return root,0
 need=sum(int(x.get('size') or 0) for x in lst)
 try:
  free=shutil.disk_usage(workdir).free
  if free<need+50_000_000:raise BackupError(f'Not enough free disk space to open this backup (its receipts need about {need//1048576+50} MB).')
 except BackupError:raise
 except Exception:pass
 names=set(z.namelist())
 for x in lst:
  sha,ext=str(x.get('sha256','')),str(x.get('ext',''))
  dest=attachments.file_path(sha,ext,root)   # validates sha/ext (no path tricks)
  member='attachments/'+sha+ext
  if object_root is not None:
   src=attachments.file_path(sha,ext,object_root)
   if not src.is_file() or src.stat().st_size!=x['size']:
    raise BackupError('A required recovery attachment object is missing or incomplete.')
   opened=src.open('rb')
  else:
   if member not in names:raise BackupError('This backup is incomplete: some receipt files are missing from it.')
   opened=z.open(member)
  dest.parent.mkdir(parents=True,exist_ok=True);h=hashlib.sha256()
  with opened as fi,open(dest,'wb') as fo:
   for b in iter(lambda:fi.read(1<<20),b''):h.update(b);fo.write(b)
  if h.hexdigest()!=sha:raise BackupError('A receipt file inside this backup is damaged (it doesn’t match its fingerprint).')
 return root,len(lst)

def inspect(path,workdir,app_version='',password=None,object_root=None,allow_missing=False,_depth=0):
 """Validate a backup (.kbackup or a raw .sqlite3 database) and return (db_path, manifest).
 Raises BackupError with a plain-language message."""
 path=Path(path);workdir=Path(workdir);workdir.mkdir(parents=True,exist_ok=True)
 dbp=workdir/'incoming.sqlite3';manifest=None
 with open(path,'rb') as f:head=f.read(16)
 if head.startswith(b'PK'):
  try:z=zipfile.ZipFile(path)
  except zipfile.BadZipFile:raise BackupError('This backup file is damaged or incomplete (it may not have finished copying).')
  with z:
   names=set(z.namelist())
   if 'manifest.json' not in names or ('kharchabook.sqlite3' not in names and 'payload.bin' not in names):raise BackupError('This file isn’t a Diwan-e-Hisaab backup.')
   try:manifest=json.loads(z.read('manifest.json'))
   except Exception:raise BackupError('The backup’s description file is unreadable.')
   if manifest.get('format')!=FORMAT:raise BackupError('This file isn’t a Diwan-e-Hisaab backup.')
   if manifest.get('encrypted'):
    if _depth>=2:raise BackupError('This backup is nested too deeply to open.')
    if 'payload.bin' not in names:raise BackupError('This backup file is damaged or incomplete.')
    if not password:raise PasswordRequired('This backup is protected with a password.')
    z.close();plain=workdir/'decrypted.kbackup';decrypt_backup(path,password,plain)
    try:return inspect(plain,workdir,app_version,object_root=object_root,allow_missing=allow_missing,_depth=_depth+1)
    finally:plain.unlink(missing_ok=True)
   local_objects=manifest.get('attachment_storage')=='recovery-objects-v1' and manifest.get('format_version')==FORMAT_VERSION+1
   if local_objects:
    sibling=path.parent/'Attachment Objects'
    if sibling.is_dir() or object_root is None:object_root=sibling
   if not local_objects and int(manifest.get('format_version',0))>FORMAT_VERSION:raise BackupError('This backup was made by a newer Diwan-e-Hisaab. Please update Diwan-e-Hisaab on this computer first.')
   try:
    with z.open('kharchabook.sqlite3') as src,open(dbp,'wb') as dst:shutil.copyfileobj(src,dst)
   except Exception:raise BackupError('This backup file is damaged or incomplete.')
   try:extract_attachments(z,manifest,workdir,object_root if local_objects else None)
   except BackupError:raise
   except (zipfile.BadZipFile,OSError,EOFError) as e:raise BackupError('This backup file is damaged or incomplete (a receipt file could not be read).')
  if manifest.get('sha256') and sha256(dbp)!=manifest['sha256']:raise BackupError('This backup failed its integrity check (the data does not match its fingerprint). It may have been damaged while copying.')
 elif head==b'SQLite format 3\x00':
  shutil.copyfile(path,dbp)
  for ext in('-wal','-shm'):   # a raw copy taken while the app ran
   if Path(str(path)+ext).exists():shutil.copyfile(str(path)+ext,str(dbp)+ext)
 else:
  raise BackupError('This file isn’t a Diwan-e-Hisaab backup. Choose a .kbackup file (or a kharchabook.sqlite3 database).')
 try:
  c=sqlite3.connect(str(dbp))
  try:
   r=c.execute('PRAGMA integrity_check').fetchone()[0]
   if r!='ok':raise BackupError('The data inside this backup is damaged ('+r[:80]+').')
   c.row_factory=sqlite3.Row
   if not store.is_kharchabook_db(c):
    names={r[0] for r in c.execute("SELECT name FROM sqlite_master")}
    if not names and head==b'SQLite format 3\x00':raise BackupError('This database file looks incomplete — it was probably copied while Diwan-e-Hisaab was open. Use Settings › Backup & Transfer › Save Transfer File on the other computer instead.')
    raise BackupError('This database isn’t from Diwan-e-Hisaab.')
   schema=c.execute('PRAGMA user_version').fetchone()[0]
   if schema>store.SCHEMA_VERSION:raise BackupError(f'This backup was made by a newer Diwan-e-Hisaab (data format {schema}; this version reads up to {store.SCHEMA_VERSION}). Please update this computer first. Nothing was changed.')
  finally:c.close()
 except sqlite3.DatabaseError as e:
  raise BackupError('This file is not a readable database ('+str(e)[:60]+').')
 store.migrate(dbp,None,app_version)       # bring old backups to the current format (in the temp copy only)
 c=store.connect(dbp)
 try:
  import construction_stock
  try:construction_stock.verify(c)
  except store.Invalid as exc:raise BackupError(str(exc)) from exc
  s=summarize(c)
  if manifest and manifest.get('counts') and manifest['counts'].get('expenses')!=s['expenses']:
   raise BackupError('This backup is incomplete: it should contain %s entries but has %s.'%(manifest['counts'].get('expenses'),s['expenses']))
  info=manifest or {'format':'raw-sqlite','created_at':datetime.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec='seconds'),'computer':'','app_version':'older version'}
  acct={}
  for table in ACCOUNTING_COUNT_TABLES:
   if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
    acct[table]=c.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
  info=dict(info);info['counts']={'ledgers':s['ledgers'],'expenses':s['expenses'],**acct};info['registers']=s['registers']
  info['construction_stock']=construction_stock.backup_summary(c)
  info['db_id']=store.get_meta(c,'db_id','') if not manifest else manifest.get('db_id','')
  info['branding']=store.get_meta(c,'branding',None);info['prefs']=store.get_meta(c,'prefs',None)
  info.pop('attachments',None)
  refs=attachments.referenced(c);aroot=staged_attachments(workdir)
  miss=[r for r in refs if not attachments.file_path(r['sha256'],r['ext'],aroot).exists()]
  older=(not manifest) or int(manifest.get('format_version',1))<2
  if miss and not older and not allow_missing:raise BackupError(f'This backup is incomplete: {len(miss)} receipt file(s) it refers to are missing. Make a new transfer file with Settings › Backup & Transfer on the other computer.')
  # A backup made by an older KharchaBook (e.g. 2.2 after going back from 2.3) has attachment
  # records but no files. Allowed: receipts whose files are already on this computer are kept,
  # the rest are reported and dropped from the list when restoring.
  info['attachments_without_files']=len({(r['sha256'],r['ext']) for r in miss}) if miss else 0
  st=attachments.stats(c);info['attachments']={'count':st['attachments'],'files':st['files'],'bytes':st['stored_bytes']}
  info['counts']['attachments']=st['attachments']
  ndocs=c.execute('SELECT count(*) FROM project_documents WHERE deleted_at IS NULL').fetchone()[0]
  if ndocs:info['counts']['documents']=ndocs
 finally:c.close()
 return dbp,info

# ---------------------------------------------------------------------------
# merge planning
# ---------------------------------------------------------------------------
FIELDS=('date','voucher','description','category','subcategory','qty','rate','unit','amount','direction','plot_acquisition','rate_basis','note','unpaid')
def norm(s):return re.sub(r'\s+',' ',str(s or '').strip()).casefold()
def fingerprint(x,ledger_id):
 return (ledger_id,x['date'],norm(x['description']),int(x['amount']),x.get('direction') or 'expense',norm(x.get('voucher')),round(float(x.get('qty') or 1),4))
def _v(x,k):
 v=x.get(k)
 if k=='qty':return round(float(v or 1),4)
 if k=='rate':return None if v in(None,'') else round(float(v),4)
 return str(v or '')
def changed_fields(a,b):return [k for k in FIELDS if _v(a,k)!=_v(b,k)]
def same(a,b):return not changed_fields(a,b)

def plan_merge(cur,inc):
 """Compare the incoming database with this one. Nothing is written."""
 cur_led={r['id']:dict(r) for r in cur.execute('SELECT * FROM ledgers')}
 # Match an incoming register by name only when that name is unambiguous here:
 # two registers with the same name and type must never send entries into each other.
 by_name={};ambiguous=set()
 for l in cur_led.values():
  key=(norm(l['name']),l['type'])
  if key in by_name:ambiguous.add(key)
  else:by_name[key]=l['id']
 for key in ambiguous:by_name.pop(key,None)
 deleted_here={r[0] for r in cur.execute("SELECT entity_id FROM history WHERE action='delete'")}
 lmap={};registers=[]
 for l in inc.execute('SELECT * FROM ledgers ORDER BY created_at,id'):
  l=dict(l)
  if l['id'] in cur_led:target,how=l['id'],'same'
  elif (norm(l['name']),l['type']) in by_name:target,how=by_name[(norm(l['name']),l['type'])],'name'
  elif l['id'] in deleted_here:target,how=None,'deleted_here'
  else:target,how=None,'new'
  diff=[]
  if target:
   t=cur_led[target]
   diff=[k for k in('name','address','opening') if str(t.get(k) or '')!=str(l.get(k) or '')]
  lmap[l['id']]=target
  registers.append({'id':l['id'],'name':l['name'],'type':l['type'],'match':how,'target':target,'target_name':cur_led[target]['name'] if target else None,'details_differ':diff,'is_sample':l.get('is_sample',0)})
 # fingerprint multiset of this PC's entries for duplicate detection
 fp={};fp_ids={};expense_map={}
 incoming_ids={r[0] for r in inc.execute('SELECT id FROM expenses')}
 for x in cur.execute('SELECT * FROM expenses'):
  expense_map[x['id']]=x['id']
  # Reserve every shared identity before considering any unmatched row. The
  # incoming order (including imported/edited timestamps) must not swallow a
  # legitimate additional payment by consuming a future shared row's copy.
  if x['id'] in incoming_ids:continue
  k=fingerprint(dict(x),x['ledger_id']);fp[k]=fp.get(k,0)+1;fp_ids.setdefault(k,{})[x['id']]=None
 cur_ids={r[0]:None for r in cur.execute('SELECT id FROM expenses')};acquisition=store.acquisition_ids(inc)
 out={'new':[],'same':[],'conflict':[],'duplicate':[],'deleted_here':[]}
 for x in inc.execute('SELECT * FROM expenses ORDER BY date,created_at,rowid'):
  x=dict(x);x['rate_basis']=store.expense_rate_basis(inc,x['id']);x['plot_acquisition']=x['id'] in acquisition;x['note']=store.get_meta(inc,store.NOTE_PREFIX+x['id']) or '';x['unpaid']=bool(store.get_meta(inc,store.UNPAID_PREFIX+x['id']));target=lmap.get(x['ledger_id']) or x['ledger_id']
  if x['id'] in cur_ids:
   mine=store.get_expense(cur,x['id'])
   if same(mine,x) and mine['ledger_id']==target:out['same'].append(x['id'])
   else:out['conflict'].append({'id':x['id'],'mine':mine,'theirs':x,'fields':changed_fields(mine,x)+(['register'] if mine['ledger_id']!=target else [])})
   continue
  if x['id'] in deleted_here or lmap.get(x['ledger_id']) is None and x['ledger_id'] in deleted_here:
   out['deleted_here'].append(x);continue
  k=fingerprint(x,target)
  if fp.get(k,0)>0:
   fp[k]-=1;target_id=next(iter(fp_ids[k]));fp_ids[k].pop(target_id);expense_map[x['id']]=target_id;out['duplicate'].append(x);continue
  out['new'].append(x);expense_map[x['id']]=x['id']
 import project_file
 doc_plan=project_file.plan_merge(cur,inc,registers,expense_map)
 cats=plan_categories(cur,inc)
 att_new=0
 if attachments.has_table(cur) and attachments.has_table(inc):
  have={r[0] for r in cur.execute('SELECT id FROM attachments')};ok_ids=set(cur_ids)|{x['id'] for x in out['new']}|{cf['id'] for cf in out['conflict']}
  att_new=sum(1 for r in inc.execute('SELECT id,expense_id FROM attachments WHERE deleted_at IS NULL') if r['id'] not in have and (expense_map.get(r['expense_id'],r['expense_id']) in ok_ids or r['id'] in {d['attachment_id'] for d in doc_plan['new']}))
 return {'documents_new':len(doc_plan['new'])-doc_plan['deleted_project_count'],'documents_if_restoring_projects':doc_plan['deleted_project_count'],'document_conflicts':len(doc_plan['conflicts']),'_documents':doc_plan,'_expense_map':expense_map,'attachments_new':att_new,'registers':registers,'counts':{k:len(v) for k,v in out.items()},'categories_new':len(cats),
         'new_registers':sum(1 for r in registers if r['match']=='new'),
         'samples':{k:(v[:40] if k!='same' else []) for k,v in out.items()},'_full':out,'_lmap':lmap}

def plan_categories(cur,inc):
 """Incoming category-list items this PC doesn't have (matched by id, then by name)."""
 if not (store.has_categories(cur) and store.has_categories(inc)):return []
 ids={r[0] for r in cur.execute('SELECT id FROM categories')}
 names={(r['scope'],r['pname'] or '',r['name'].casefold()) for r in cur.execute("SELECT c.scope,c.name,p.name pname FROM categories c LEFT JOIN categories p ON p.id=c.parent_id")}
 out=[]
 for r in inc.execute("SELECT c.*,p.name pname FROM categories c LEFT JOIN categories p ON p.id=c.parent_id ORDER BY c.parent_id IS NOT NULL,c.sort"):
  r=dict(r)
  if r['id'] in ids or (r['scope'],r['pname'] or '',r['name'].casefold()) in names:continue
  out.append(r)
 return out

def merge_categories(cur,inc,source='restore'):
 n=0
 for r in plan_categories(cur,inc):
  parent=None
  if r['parent_id']:
   pr=cur.execute('SELECT id FROM categories WHERE id=?',(r['parent_id'],)).fetchone() or cur.execute("SELECT id FROM categories WHERE scope=? AND parent_id IS NULL AND name=? COLLATE NOCASE",(r['scope'],r['pname'])).fetchone()
   if not pr:continue
   parent=pr[0]
  if store.find_category(cur,r['scope'],r['name'],parent):continue
  cur.execute('INSERT INTO categories(id,scope,name,parent_id,sort,active,builtin,created_at) VALUES (?,?,?,?,?,?,?,?)',(r['id'],r['scope'],r['name'],parent,r['sort'],r['active'],r['builtin'],r['created_at']));n+=1
 return n

def apply_merge(cur,inc,plan,conflicts='keep',include_duplicates=False,include_deleted=False,source='restore',conflicts_default='keep',inc_att_root=None,live_att_root=None,include_payables=False,include_accounting=False,include_receivables=False,include_credits=False,include_cashbank=False,include_bankrecon=False,include_recurring=False,include_purchase_groups=False,include_extras=False):
 """conflicts: 'keep' | 'theirs' | {entry_id: 'keep'|'theirs'} (per entry, default keep)."""
 batch='merge-'+uuid.uuid4().hex[:10];full=plan['_full'];lmap=dict(plan['_lmap']);added=0;updated=0;new_regs=0
 cats=merge_categories(cur,inc,source)
 for r in plan['registers']:
  if r['target'] is None and (r['match']=='new' or include_deleted):
   l=dict(inc.execute('SELECT * FROM ledgers WHERE id=?',(r['id'],)).fetchone())
   store.add_ledger(cur,l,source,lid=l['id'],is_sample=l.get('is_sample',0) or 0,batch=batch,created_at=l.get('created_at'));lmap[r['id']]=l['id'];new_regs+=1
 def put(x):
  nonlocal added
  target=lmap.get(x['ledger_id'])
  if not target:return
  store.add_expense(cur,{**x,'ledger_id':target,'discount':store.get_meta(inc,store.DISCOUNT_PREFIX+x['id']),'note':x.get('note') or ''},source,batch=batch,eid=x['id'],created_at=x.get('created_at'),updated_at=x.get('updated_at'));added+=1
 for x in full['new']:put(x)
 if include_duplicates:
  for x in full['duplicate']:put(x)
 if include_deleted:
  for x in full['deleted_here']:put(x)
 kept=0;taken=set()   # taken: entries whose backup version was brought in (their stage lines come along)
 for cf in full['conflict']:
  choice=conflicts.get(cf['id'],conflicts_default) if isinstance(conflicts,dict) else conflicts
  if choice=='theirs':
   t=cf['theirs'];target=lmap.get(t['ledger_id']) or cf['mine']['ledger_id']
   store.update_expense(cur,t['id'],{**t,'ledger_id':target,'discount':store.get_meta(inc,store.DISCOUNT_PREFIX+t['id'])},source,batch=batch);updated+=1;taken.add(t['id'])
  else:kept+=1
 import project_file
 expense_map=dict(plan.get('_expense_map',{}))
 if include_duplicates:
  for x in full['duplicate']:expense_map[x['id']]=x['id']
 for row in inc.execute('SELECT id FROM expenses'):
  incoming=row['id'];target=expense_map.get(incoming,incoming)
  if not store.get_expense(cur,target):continue
  key=store.SUPPLIER_PREFIX+target
  if store.get_meta(cur,key) is not None:continue
  details=store.get_meta(inc,store.SUPPLIER_PREFIX+incoming)
  if details is not None:store.set_meta(cur,key,details)
 for row in inc.execute('SELECT id FROM expenses'):
  incoming=row['id'];target=expense_map.get(incoming,incoming)
  if not store.get_expense(cur,target):continue
  key=project_file.RECEIPT_OPTIONAL_PREFIX+target
  if store.get_meta(cur,key) is not None:continue
  policy=store.get_meta(inc,project_file.RECEIPT_OPTIONAL_PREFIX+incoming)
  if policy is not None:store.set_meta(cur,key,policy)
 for incoming,target in lmap.items():
  if not target:continue
  key=project_file.BUDGET_PREFIX+target
  if store.get_meta(cur,key) is not None:continue
  settings=store.get_meta(inc,project_file.BUDGET_PREFIX+incoming)
  if settings is not None:
   store.set_meta(cur,key,settings)
   store.hist(cur,'import','plot_budget',target,target,'Budget assumptions brought in from backup',after=settings,batch=batch,source=source)
 for incoming,target in lmap.items():
  if not target:continue
  key=project_file.PROJECT_BUDGET_PREFIX+target
  if store.get_meta(cur,key) is not None:continue
  amount=store.get_meta(inc,project_file.PROJECT_BUDGET_PREFIX+incoming)
  if amount is not None:
   store.set_meta(cur,key,amount)
   store.hist(cur,'import','plot_budget',target,target,'Overall project budget brought in from backup',after={'target':amount},batch=batch,source=source)
 # Head budgets per account head (additive: keep local values, bring in missing heads)
 for incoming,target in lmap.items():
  if not target:continue
  key=project_file.HEAD_BUDGET_PREFIX+target
  local=store.get_meta(cur,key)
  incoming_heads=store.get_meta(inc,project_file.HEAD_BUDGET_PREFIX+incoming)
  if not isinstance(incoming_heads,dict):continue
  if not isinstance(local,dict):local={}
  heads_added={}
  for aid,amount in incoming_heads.items():
   if not isinstance(aid,str):continue
   if type(amount) is not int or not 0<=amount<=1_000_000_000_000:continue
   if aid in local:continue
   local[aid]=amount;heads_added[aid]=amount
  if heads_added:
   store.set_meta(cur,key,local)
   store.hist(cur,'import','head_budget',target,target,'Head budgets brought in from backup',after=heads_added,batch=batch,source=source)
 for incoming,target in lmap.items():
  if not target:continue
  key=project_file.COMMITMENT_PREFIX+target
  saved=store.get_meta(cur,key,{})
  added_agreements={}
  occupied={eid for item in saved.values() for eid in item['payments']}
  for cid,item in store.get_meta(inc,project_file.COMMITMENT_PREFIX+incoming,{}).items():
   if cid in saved:continue
   payments={}
   for eid,kind in item['payments'].items():
    mapped=expense_map.get(eid,eid)
    row=store.get_expense(cur,mapped)
    if not row or row['ledger_id']!=target or mapped in occupied or mapped in payments:break
    payments[mapped]=kind
   else:
    added_agreements[cid]={**item,'payments':payments}
    occupied.update(payments)
  if added_agreements:
   store.set_meta(cur,key,{**saved,**added_agreements})
   store.hist(cur,'import','plot_commitment',target,target,'Contractor agreements brought in from backup',
              after=added_agreements,batch=batch,source=source)
 payable_result={}
 bill_owners={}
 if include_payables:
  import payables
  payable_result=payables.merge(cur,inc,lmap,expense_map,batch,source)
  # Bills keep their stable id across merge, so `bill:<id>` receipt owners stay valid.
  bill_owners={payables.OWNER+r['id']:r['ledger_id'] for r in cur.execute('SELECT id,ledger_id FROM payable_bills')}
 import construction_stock
 construction_added=construction_stock.merge(cur,inc,lmap,batch,source,taken=taken)
 import site_stock
 site_stock.merge(cur,inc,lmap,expense_map,batch,source)   # 2.9.2 simple stock records
 receivables_result={}
 accounting_result={}
 if include_accounting:
  import accounting
  accounting_result=accounting.merge(cur,inc,batch,source,ledger_map=lmap,expense_map=expense_map)
 if include_receivables:
  import receivables
  receivables_result=receivables.merge(cur,inc,lmap,batch,source)
 credits_result={}
 if include_credits:
  import credits
  credits_result=credits.merge(cur,inc,lmap,batch,source)
 cashbank_result={}
 if include_cashbank:
  import cashbank
  cashbank_result=cashbank.merge(cur,inc,lmap,batch,source)
 bankrecon_result={}
 if include_bankrecon:
  import bankrecon
  bankrecon_result=bankrecon.merge(cur,inc,lmap,batch,source)
 docs=project_file.merge(cur,plan.get('_documents',{'new':[]}),lmap,expense_map,batch,source)
 # Merge group metadata before receipt rows so a shared bill keeps its stable
 # attachment id and is recognised as a group-owned receipt.
 group_result={};group_owners={}
 if include_purchase_groups:
  import purchase_groups
  group_plan=purchase_groups.merge_plan(cur,inc,lmap,expense_map)
  group_result=purchase_groups.merge(cur,inc,group_plan,source)
  group_owners={purchase_groups.OWNER+g['id']:g['ledger_id'] for g in group_plan['add'] if g.get('attachment_id')}
 att=merge_attachments(cur,inc,inc_att_root,live_att_root or attachments.STORE,batch,source,expense_map,group_owners,bill_owners) if inc_att_root else 0
 # Copy "Paid from" choices (expense/register). Map merged targets; keep local choices when set.
 import accounting as _acct
 for incoming_lid,target_lid in lmap.items():
  if not target_lid: continue
  dkey=_acct.PAID_DEFAULT_PREFIX+target_lid
  if store.get_meta(cur,dkey) is None:
   val=store.get_meta(inc,_acct.PAID_DEFAULT_PREFIX+incoming_lid)
   if val is not None: store.set_meta(cur,dkey,val)
 for row in inc.execute('SELECT id FROM expenses'):
  incoming_eid=row['id']; target_eid=expense_map.get(incoming_eid,incoming_eid)
  if not store.get_expense(cur,target_eid): continue
  ekey=_acct.PAID_FROM_PREFIX+target_eid
  if store.get_meta(cur,ekey) is None:
   val=store.get_meta(inc,_acct.PAID_FROM_PREFIX+incoming_eid)
   if val is not None: store.set_meta(cur,ekey,val)
 # Merge only previously unseen milestones/diary entries; never overwrite local corrections.
 import kb_schedule
 for incoming,target in lmap.items():
  if not target:continue
  incoming_schedule=store.get_meta(inc,kb_schedule.PREFIX+incoming)
  if not incoming_schedule:continue
  local=store.get_meta(cur,kb_schedule.PREFIX+target,{'milestones':[]})
  added_schedule=[]
  by_id={m['id']:m for m in local['milestones']}
  for milestone in incoming_schedule['milestones']:
   existing=by_id.get(milestone['id'])
   new_entries=[e for e in milestone['progress'] if not existing or all(x['id']!=e['id'] for x in existing['progress'])]
   for entry in new_entries:
    for did in entry.get('documents',[]):
     doc=project_file.get(cur,did)
     if not doc or doc['ledger_id']!=target:raise BackupError('A site photo cannot be safely matched to this project; merge stopped without changes.')
   if existing:
    if new_entries:existing['progress'].extend(new_entries);added_schedule.extend(new_entries)
   else:
    local['milestones'].append(milestone);by_id[milestone['id']]=milestone;added_schedule.append(milestone)
  if added_schedule:
   store.set_meta(cur,kb_schedule.PREFIX+target,local)
   store.hist(cur,'import','construction_schedule',target,target,'Construction timeline brought in from backup',after=added_schedule,batch=batch,source=source)
 recurring_result={}
 if include_recurring:
  import recurring
  rec=recurring.merge_plan(cur,inc,lmap)
  add=[]
  for item in rec.get('add',[]):
   lid=item.get('ledger_id')
   if lid and store.get_ledger(cur,lid): add.append(item)
  if add:
   store.set_meta(cur,recurring.KEY,recurring.read(cur)+add)
  recurring_result={'recurring_added':len(add),'recurring_conflicts':len(rec.get('conflicts',[])),
                   'recurring_at_limit':rec.get('at_limit',0),'recurring_unreadable':rec.get('unreadable',False)}
 extras_result={}
 if include_extras:   # stock, payroll, money received, project estimates, customer estimates (2026-11-26 audit)
  import merge_extras
  extras_result={'extras':merge_extras.plan(cur,inc,lmap,expense_map,apply=True,batch=batch,source=source)}
 c=plan['counts']
 store.hist(cur,'import','backup',batch,None,f'Merged backup: {new_regs} registers and {added} entries added, {updated} updated'+(f', {att} receipts' if att else ''),batch=batch,source=source)
 return {**payable_result,**accounting_result,**receivables_result,**credits_result,**cashbank_result,**bankrecon_result,**recurring_result,**group_result,**extras_result,'batch':batch,'added':added,'updated':updated,'new_registers':new_regs,'categories_added':cats,
          'construction_added':construction_added,'skipped_same':c['same'],'skipped_duplicates':0 if include_duplicates else c['duplicate'],
         'skipped_deleted':0 if include_deleted else c['deleted_here'],'conflicts_kept':kept,'attachments_added':att,'documents_added':docs,'document_conflicts_kept':plan.get('document_conflicts',0)}

def import_attachment_files(inc,inc_root,live_root,only=None,lenient=False):
 """Copy the incoming receipt files this PC doesn't have yet (verified, deduplicated)."""
 n=0
 for r in attachments.referenced(inc):
  if only is not None and r['sha256'] not in only:continue
  src=attachments.file_path(r['sha256'],r['ext'],inc_root)
  dest=attachments.file_path(r['sha256'],r['ext'],live_root)
  if not src.exists():
   if lenient:continue                # older-format backup: the file may already be here
   raise BackupError('A receipt file from the backup is missing; nothing was changed.')
  # Same size is not enough: a damaged file with the right length must be replaced,
  # otherwise Restore reports success while the old broken bytes stay on disk.
  if dest.exists() and dest.stat().st_size==src.stat().st_size and attachments.sha256_file(dest)==r['sha256']:continue
  attachments.put_file(src,r['ext'],live_root,expect_sha=r['sha256']);n+=1
 return n

def repair_damaged_files(inc,inc_root,live_root,keep_dir):
 """A local receipt file whose bytes no longer match its fingerprint (same size or not)
 is replaced by the verified copy inside the backup being restored. Runs before the
 safety backup, which would otherwise refuse the damaged file and block the very restore
 that repairs it. The damaged bytes are kept in keep_dir; nothing is deleted."""
 n=0
 for r in attachments.referenced(inc):
  src=attachments.file_path(r['sha256'],r['ext'],inc_root)
  dest=attachments.file_path(r['sha256'],r['ext'],live_root)
  if not src.is_file() or not dest.is_file():continue
  if attachments.sha256_file(dest)==r['sha256']:continue
  if attachments.sha256_file(src)!=r['sha256']:continue
  Path(keep_dir).mkdir(parents=True,exist_ok=True)
  shutil.copy2(dest,unique(Path(keep_dir)/dest.name))
  attachments.put_file(src,r['ext'],live_root,expect_sha=r['sha256']);n+=1
 return n

def merge_attachments(cur,inc,inc_root,live_root,batch,source='restore',expense_map=None,group_owners=None,bill_owners=None):
 """Add incoming attachment records (matched by permanent id: a second merge adds nothing)
 for entries that exist here after the merge. Files are copied first, then rows inserted.
 group_owners maps `group:<id>` -> ledger id for opt-in purchase-group merges.
 bill_owners maps `bill:<id>` -> ledger id for merged unpaid-bill receipts."""
 if not (attachments.has_table(cur) and attachments.has_table(inc)):return 0
 have={r[0] for r in cur.execute('SELECT id FROM attachments')}
 avail=lambda r:attachments.file_path(r['sha256'],r['ext'],inc_root).exists() or attachments.file_path(r['sha256'],r['ext'],live_root).exists()
 todo=[];expense_map=expense_map or {};group_owners=group_owners or {};bill_owners=bill_owners or {}
 for raw in inc.execute('SELECT * FROM attachments ORDER BY created_at,rowid'):
  r=dict(raw);r['expense_id']=expense_map.get(r['expense_id'],r['expense_id'])
  doc_owner=r['expense_id'].startswith('document:') and cur.execute('SELECT 1 FROM project_documents WHERE id=? AND attachment_id=?',(r['expense_id'][9:],r['id'])).fetchone()
  group_ledger=group_owners.get(r['expense_id'])
  bill_ledger=bill_owners.get(r['expense_id'])
  if r['id'] not in have and (store.get_expense(cur,r['expense_id']) or doc_owner or group_ledger or bill_ledger) and avail(r):todo.append(r)
 if not todo:return 0
 import_attachment_files(inc,inc_root,live_root,{r['sha256'] for r in todo},lenient=True)
 for r in todo:
  cur.execute('INSERT INTO attachments(id,expense_id,sha256,ext,name,mime,size,width,height,created_at,deleted_at,source,batch) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (r['id'],r['expense_id'],r['sha256'],r['ext'],r['name'],r['mime'],r['size'],r['width'],r['height'],r['created_at'],r['deleted_at'],r.get('source') or 'restore',batch))
  if not r['deleted_at'] and not r['expense_id'].startswith('document:'):
   x=store.get_expense(cur,r['expense_id'])
   lid=x['ledger_id'] if x else group_owners.get(r['expense_id']) or bill_owners.get(r['expense_id'])
   if lid:store.hist(cur,'create','attachment',r['id'],lid,f"Receipt “{r['name']}” added from backup",after={'id':r['id'],'expense_id':r['expense_id'],'name':r['name']},batch=batch,source=source)
 return sum(1 for r in todo if not r['deleted_at'])

def drop_rows_without_files(c,live_root,source='restore'):
 """After restoring an older-format backup: forget attachment records whose file isn't here."""
 n=0
 for r in [dict(x) for x in c.execute('SELECT * FROM attachments')]:
  if not attachments.file_path(r['sha256'],r['ext'],live_root).exists():
   c.execute('DELETE FROM attachments WHERE id=?',(r['id'],));n+=1
 if n:store.hist(c,'delete','attachment-record',None,None,f'{n} receipt record(s) without files removed (the backup was made by an older Diwan-e-Hisaab)',source=source)
 return n

def replace_database(live_db,incoming_db):
 """Atomically replace the live database content with the incoming one (online backup API)."""
 src=sqlite3.connect(str(incoming_db),timeout=20);dst=sqlite3.connect(str(live_db),timeout=30)
 try:src.backup(dst)
 finally:src.close();dst.close()

# ---------------------------------------------------------------------------
# folders / listing / retention
# ---------------------------------------------------------------------------
AUTO_PREFIX='KharchaBook Auto '
def backup_name(prefix='Diwan-e-Hisaab Backup '):return f'{prefix}{datetime.datetime.now():%Y-%m-%d %H%M}.kbackup'

def unique(path):
 path=Path(path)
 if not path.exists():return path
 for i in range(2,1000):
  p=path.with_name(f'{path.stem} ({i}){path.suffix}')
  if not p.exists():return p
 return path

def read_manifest(p):
 try:
  with zipfile.ZipFile(p) as z:return json.loads(z.read('manifest.json'))
 except Exception:return None

# A backup file never changes after it is written, so its manifest is read once per (size, mtime).
# Folders on Google Drive stream each file on first read: re-reading 30 of them on every visit
# made the Backup & Recovery tab slow.
_MANIFESTS={}
def _manifest_cached(p,st):
 key=(str(p),st.st_size,st.st_mtime_ns)
 if key not in _MANIFESTS:
  if len(_MANIFESTS)>2000:_MANIFESTS.clear()
  _MANIFESTS[key]=read_manifest(p)
 return _MANIFESTS[key]

def list_backups(folders):
 seen=set();out=[]
 for kind,folder in folders:
  if not folder:continue
  f=Path(folder)
  if not f.is_dir():continue
  for p in list(f.glob('*.kbackup'))+list(f.glob('*.sqlite3'))+list(f.glob('*/*.sqlite3')):
   try:rp=str(p.resolve())
   except Exception:continue
   if rp in seen or p.name.endswith('.part'):continue
   seen.add(rp);st=p.stat()
   m=_manifest_cached(p,st) if p.suffix=='.kbackup' else None
   out.append({'path':str(p),'name':p.name if p.suffix=='.kbackup' else p.parent.name+' / '+p.name,'kind':kind,'size':st.st_size,
               'modified':datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec='seconds'),
               'entries':(m or {}).get('counts',{}).get('expenses'),'registers':(m or {}).get('counts',{}).get('ledgers'),'reason':(m or {}).get('reason'),'computer':(m or {}).get('computer')})
 out.sort(key=lambda x:x['modified'],reverse=True)
 return out

def prune(folder,pattern,keep):
 files=sorted(Path(folder).glob(pattern),key=lambda p:p.stat().st_mtime,reverse=True)
 for p in files[keep:]:
  try:
   if p.is_dir():shutil.rmtree(p)
   else:p.unlink()
  except Exception:pass

def cloud_folders():
 """Suggest Google Drive for Desktop / OneDrive / Dropbox folders that exist on this PC."""
 out=[];home=Path.home()
 def add(label,p,sub='KharchaBook Backups'):
  p=Path(p)
  if p.is_dir() and not any(o['root']==str(p) for o in out):out.append({'label':label,'root':str(p),'path':str(p/sub)})
 if os.name=='nt':
  for L in string.ascii_uppercase[3:]:
   for name in('My Drive','Meine Ablage'):
    p=Path(f'{L}:\\{name}')
    try:
     if p.is_dir():add(f'Google Drive ({L}:)',p)
    except OSError:pass
 for p in(home/'Google Drive'/'My Drive',home/'Google Drive',home/'My Drive'):
  if p.is_dir():add('Google Drive',p);break
 for env in('OneDrive','OneDriveConsumer','OneDriveCommercial'):
  if os.environ.get(env):add('OneDrive',os.environ[env])
 if (home/'OneDrive').is_dir():add('OneDrive',home/'OneDrive')
 if (home/'Dropbox').is_dir():add('Dropbox',home/'Dropbox')
 return out

def check_folder(folder,create_parents=True):
 """Create the folder if needed and confirm we can write there.
 With create_parents=False (scheduled copies) a missing parent - an unplugged USB drive, a
 Google Drive folder that isn't mounted - is reported as unavailable instead of being re-created."""
 try:
  f=Path(folder).expanduser()
  if not f.is_absolute():return False,'Please choose a full folder path.'
  if not create_parents and not f.parent.exists():return False,'This folder isn’t available right now (drive not connected?).'
  f.mkdir(parents=create_parents,exist_ok=True)
  t=f/('.kb-write-test-'+uuid.uuid4().hex[:6]);t.write_bytes(b'ok');t.unlink()
  return True,str(f)
 except Exception as e:
  return False,'Diwan-e-Hisaab can’t save to this folder ('+(e.strerror or str(e))[:80]+').'

# ---------------------------------------------------------------------------
# scheduler
# ---------------------------------------------------------------------------
INTERVALS={'hourly':3600,'daily':86400,'weekly':7*86400}
RETRY_AFTER=[300,900,3600,3*3600]      # seconds before retrying a failed destination
COPY_TIMEOUT=120                        # a slow destination never blocks the others

_DRIVE={'at':0.0,'value':None}
def drive_app_running():
 """True/False on Windows (Google Drive for Desktop process), None when it can't be known.
 Remembered for 60 s: the status is asked every second while a backup runs."""
 if os.name!='nt':return None
 import time
 if time.monotonic()-_DRIVE['at']<60:return _DRIVE['value']
 _DRIVE['value']=_drive_app_running();_DRIVE['at']=time.monotonic();return _DRIVE['value']

def _drive_app_running():
 try:
  import subprocess
  out=subprocess.run(['tasklist','/FI','IMAGENAME eq GoogleDriveFS.exe','/NH'],capture_output=True,text=True,timeout=10,creationflags=0x08000000).stdout
  return 'GoogleDriveFS.exe' in out
 except Exception:return None

def copy_verified(src,folder,name,keep,pattern,expect_sha):
 """Copy one finished backup into a destination folder: space check, temp file, fsync,
 read-back SHA-256 verification, atomic rename, then retention."""
 ok,folder=check_folder(folder,create_parents=False)
 if not ok:raise BackupError(folder)
 size=Path(src).stat().st_size
 try:
  free=shutil.disk_usage(folder).free
  if free<size*2+1_000_000:raise BackupError(f'Not enough free space ({free//1048576} MB free).')
 except BackupError:raise
 except Exception:pass
 dest=unique(Path(folder)/name);part=dest.with_name(dest.name+'.part')
 try:
  with open(src,'rb') as fi,open(part,'wb') as fo:
   shutil.copyfileobj(fi,fo,1<<20);fo.flush();os.fsync(fo.fileno())
  if sha256(part)!=expect_sha:raise BackupError('The copy didn’t match the original (the drive may be faulty).')
  os.replace(part,dest)
 except OSError as e:
  raise BackupError((e.strerror or str(e))[:120])
 finally:
  try:
   if part.exists():part.unlink()
  except Exception:pass
 prune(folder,pattern,max(3,int(keep)))
 return dest

class BackupManager:
 """Scheduled + manual backups to one or more destinations (e.g. a local/USB folder AND a
 Google Drive for Desktop folder). One verified snapshot is made per run and copied to each
 enabled destination independently; one failing or slow destination never stops the others."""
 def __init__(self,db,settings_get,settings_update,default_folder,app_version,log,password_get=None):
  self.db=db;self.get=settings_get;self.update=settings_update;self.default=Path(default_folder);self.ver=app_version;self.log=log
  self.password_get=password_get or (lambda:None)
  self.lock=threading.Lock();self.stop=threading.Event();self.t=None;self.running=False;self.job=None
 # ---- configuration (computer-specific, settings.json)
 def config(self):
  s=self.get();b=s.get('backup')
  if not b:b=self._migrate_v21(s)
  dests=[]
  for d in b.get('destinations') or []:
   dests.append({'id':d.get('id') or uuid.uuid4().hex[:6],'kind':d.get('kind','local'),'label':d.get('label') or ('Google Drive' if d.get('kind')=='gdrive' else 'This computer'),
                 'enabled':bool(d.get('enabled')),'folder':d.get('folder') or (str(self.default) if d.get('kind')=='local' else None),'keep':int(d.get('keep') or 30),'encrypt':bool(d.get('encrypt'))})
  sch={'every':'daily','on_exit':True,**(b.get('schedule') or {})}
  return {'schedule':sch,'destinations':dests}
 def _migrate_v21(self,s):
  """2.1 had one folder (`auto_backup`). Keep it, and put cloud folders in the Drive slot."""
  a=s.get('auto_backup') or {};old=a.get('folder')
  incloud=bool(old) and any(str(old).lower().startswith(c['root'].lower()) for c in cloud_folders())
  b={'schedule':{'every':a.get('every','daily') if a.get('enabled',True) else 'off','on_exit':a.get('enabled',True)},
     'destinations':[{'id':'local','kind':'local','label':'This computer','enabled':True,'folder':str(self.default) if (incloud or not old) else old,'keep':a.get('keep',30)},
                     {'id':'drive','kind':'gdrive','label':'Google Drive','enabled':incloud,'folder':old if incloud else None,'keep':a.get('keep',30)}]}
  st={}
  if a.get('last_ok') or a.get('last_error'):
   st['drive' if incloud else 'local']={'last_ok':a.get('last_ok'),'last_path':a.get('last_path'),'last_error':a.get('last_error'),'last_attempt':a.get('last_attempt'),'marker':a.get('last_marker')}
  def f(x):
   x['backup']=b;x.setdefault('backup_state',{}).update(st)
  self.update(f);return b
 def set_config(self,patch):
  cur=self.config()
  if 'schedule' in patch:
   sc=patch['schedule']
   if 'every' in sc and sc['every'] not in(*INTERVALS,'off'):raise store.Invalid('Unknown schedule.')
   cur['schedule'].update({k:v for k,v in sc.items() if k in('every','on_exit')})
  for dp in patch.get('destinations') or []:
   d=next((x for x in cur['destinations'] if x['id']==dp.get('id')),None)
   if not d:
    if dp.get('id'):raise store.Invalid('Unknown backup destination.')
    d={'id':uuid.uuid4().hex[:6],'kind':dp.get('kind','local'),'label':'Folder','enabled':False,'folder':None,'keep':30,'encrypt':False};cur['destinations'].append(d)
   if 'folder' in dp:
    if dp['folder']:
     ok,f=check_folder(dp['folder'])
     if not ok:raise store.Invalid(f)
     if Path(f).resolve()==Path(self.db).resolve().parent:pass
     d['folder']=f
    else:d['folder']=str(self.default) if d['kind']=='local' else None
   if 'enabled' in dp:
    if dp['enabled'] and not d.get('folder'):raise store.Invalid('Choose a folder first.')
    d['enabled']=bool(dp['enabled'])
   if 'keep' in dp:d['keep']=max(3,min(365,int(dp['keep'])))
   if 'encrypt' in dp:
    if dp['encrypt'] and not self.password_get():raise store.Invalid('Set a backup password first.')
    d['encrypt']=bool(dp['encrypt'])
   if 'label' in dp and dp['label']:d['label']=str(dp['label'])[:40]
  folders=[str(Path(d['folder']).resolve()).lower() for d in cur['destinations'] if d['enabled'] and d['folder']]
  if len(folders)!=len(set(folders)):raise store.Invalid('Two destinations point to the same folder. Choose different folders.')
  self.update(lambda s:s.update(backup=cur));return cur
 def state(self,did):return (self.get().get('backup_state') or {}).get(did) or {}
 def _save_state(self,did,**kv):
  def f(s):
   st=s.setdefault('backup_state',{});d=dict(st.get(did) or {});d.update(kv);st[did]=d
  self.update(f)
 def marker(self):
  c=store.connect(self.db)
  try:return store.change_marker(c)
  finally:c.close()
 # ---- status for the UI
 def status(self):
  cfg=self.config();out=[];drive_running=None
  for d in cfg['destinations']:
   st=self.state(d['id']);avail=None;cloud=None
   if d['folder']:
    p=Path(d['folder'])
    anchor=Path(p.anchor) if p.anchor else None
    avail=bool(anchor and anchor.exists()) and (p.exists() or p.parent.exists())
   if d['kind']=='gdrive' and d['enabled']:
    if drive_running is None:drive_running=drive_app_running()
    if not st.get('last_ok'):cloud='none'
    elif drive_running is False:cloud='pending'    # Drive app not running: nothing is uploading
    else:cloud='unknown'                          # saved in the Drive folder; upload can't be confirmed
   stored=None
   if avail and d['folder']:
    try:
     fs=[f for f in Path(d['folder']).glob(AUTO_PREFIX+'*.kbackup')]
     stored={'count':len(fs),'bytes':sum(f.stat().st_size for f in fs)}
    except OSError:pass
   out.append({**d,'stored':stored,'available':avail,'last_ok':st.get('last_ok'),'last_path':st.get('last_path'),'last_error':st.get('last_error'),
               'last_attempt':st.get('last_attempt'),'failures':st.get('failures',0),'in_progress':bool(st.get('in_progress')),
               'cloud':cloud,'drive_app_running':drive_running if d['kind']=='gdrive' else None})
  return {'schedule':cfg['schedule'],'destinations':out,'running':self.running}
 # ---- deciding what is due
 def _due(self,d,marker,force,cfg):
  if not d['enabled'] or not d['folder']:return False
  st=self.state(d['id'])
  if force:return True
  if cfg['schedule']['every']=='off':return False      # switched off: no automatic retries either
  if st.get('last_error') and st.get('marker')!=marker:   # failed before: retry with back-off
   n=min(int(st.get('failures',1)),len(RETRY_AFTER))-1
   try:last=datetime.datetime.fromisoformat(st.get('last_attempt'))
   except Exception:return True
   return (datetime.datetime.now()-last).total_seconds()>=RETRY_AFTER[max(0,n)]
  if st.get('marker')==marker:return False                # nothing changed since this destination's last backup
  every=cfg['schedule']['every']
  if every=='off':return False
  if not st.get('last_ok'):return True
  try:last=datetime.datetime.fromisoformat(st['last_ok'])
  except Exception:return True
  return (datetime.datetime.now()-last).total_seconds()>=INTERVALS[every]
 def due(self):
  cfg=self.config();m=self.marker()
  return any(self._due(d,m,False,cfg) for d in cfg['destinations'])
 # ---- the job
 def run(self,reason='automatic',force=False,only=None,wait=COPY_TIMEOUT):
  if not self.lock.acquire(blocking=False):return {'ok':False,'busy':True,'error':'A backup is already running.'}
  self.running=True
  try:
   cfg=self.config();marker=self.marker()
   todo=[d for d in cfg['destinations'] if (only is None or d['id'] in only) and self._due(d,marker,force,cfg)]
   if not todo:return None
   stage=Path(tempfile.mkdtemp(prefix='kb-stage-'))
   try:
    name=backup_name(AUTO_PREFIX)
    plain=stage/name
    try:make_backup(self.db,plain,self.ver,reason)
    except Exception as e:
     msg='Backup failed: '+str(e)[:160]
     for d in todo:self._fail(d,msg)
     return {'ok':False,'error':msg,'results':{}}
    sums={'plain':sha256(plain)};files={'plain':plain}
    if any(d['encrypt'] for d in todo):
     pw=self.password_get()
     if pw:
      enc=stage/('enc-'+name);encrypt_backup(plain,enc,pw,{'app_version':self.ver,'reason':reason,'computer':socket.gethostname()})
      files['enc']=enc;sums['enc']=sha256(enc)
    results={};threads=[]
    def work(d):
     key='enc' if d['encrypt'] and 'enc' in files else 'plain'
     self._save_state(d['id'],in_progress=True,last_attempt=store.now())
     try:
      if d['encrypt'] and 'enc' not in files:raise BackupError('Backup password is missing — set it again in Settings.')
      dest=copy_verified(files[key],d['folder'],name,d['keep'],AUTO_PREFIX+'*.kbackup',sums[key])
      self._save_state(d['id'],in_progress=False,last_ok=store.now(),last_path=str(dest),last_error=None,failures=0,marker=marker)
      results[d['id']]={'ok':True,'path':str(dest)}
     except Exception as e:
      msg=str(e)[:200] if isinstance(e,BackupError) else ('Couldn’t write to this folder: '+str(e)[:160])
      self._fail(d,msg);results[d['id']]={'ok':False,'error':msg}
    for d in todo:
     t=threading.Thread(target=work,args=(d,),daemon=True,name='backup-'+d['id']);t.start();threads.append((d,t))
    deadline=time.time()+wait
    for d,t in threads:
     t.join(max(0.1,deadline-time.time()))
     if t.is_alive():results.setdefault(d['id'],{'ok':None,'pending':True})
    if any(t.is_alive() for _,t in threads):   # slow drive: let it finish in the background
     def cleanup():
      for _,t in threads:t.join()
      shutil.rmtree(stage,ignore_errors=True)
     threading.Thread(target=cleanup,daemon=True).start();stage=None
    oks=[r for r in results.values() if r.get('ok')]
    return {'ok':bool(oks),'results':results,'error':None if oks else next((r.get('error') for r in results.values() if r.get('error')),None)}
   finally:
    if stage:shutil.rmtree(stage,ignore_errors=True)
  finally:
   self.running=False;self.lock.release()
 def _fail(self,d,msg):
  st=self.state(d['id'])
  self._save_state(d['id'],in_progress=False,last_error=msg,last_attempt=store.now(),failures=int(st.get('failures',0))+1)
  self.log(f"backup to {d['label']} failed: {msg}")
 def run_async(self,reason='manual',force=True,only=None):
  if self.running:return False
  self.job=threading.Thread(target=lambda:self.run(reason,force,only),daemon=True);self.job.start();return True
 def on_exit(self):
  cfg=self.config()
  if not cfg['schedule'].get('on_exit'):return None
  m=self.marker()
  only=[d['id'] for d in cfg['destinations'] if d['enabled'] and self.state(d['id']).get('marker')!=m]
  return self.run('when closing',force=True,only=only,wait=45) if only else None
 def loop(self):
  self.stop.wait(20)
  while not self.stop.is_set():
   try:self.run()
   except Exception as e:self.log('backup loop: %r'%e)
   self.stop.wait(60)
 def start(self):
  if self.t is None:
   self.t=threading.Thread(target=self.loop,daemon=True,name='backups');self.t.start()
 def folders(self):
  return [(d['kind'],d['folder']) for d in self.config()['destinations'] if d['folder']]
