#!/usr/bin/env python3
"""KharchaBook Lite - private offline expense book for Windows.

A small local web server (stdlib + SQLite) shown in a native-feeling app window.
Database location, original tables and the Excel export format are unchanged from v1.
"""
import os,sys,json,uuid,io,datetime,threading,webbrowser,socket,subprocess,time,mimetypes,shutil,tempfile,secrets,re,base64
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlparse,parse_qs,unquote,quote
from urllib.request import urlopen,Request
import hashlib,sqlite3
import ipaddress,socketserver
import construction_stock
import saathi,saathi_ai
import pages
import privacy,demo
from contextlib import closing
import i18n,site_stock,ai_chat,ai_models,store,backup,importer,lan,updates,attachments,assist,receipt_reader,ask,tidy,entry_insight,money,project_file,sync,recovery,kb_schedule,expense_templates,payables,accounting,receivables,credits,cashbank,bankrecon,trialbalance,profitloss,balancesheet,projectreport,journalcorrection,easyaccounting,recurring,estimates,auditlog,inventory,payroll,purchase_groups,integrity
from ledger_excel import rows,sheet_bytes,filtered_sheet_bytes
import winshell
from winshell import protect,unprotect,reveal,pick_folder,monitors,window_args,open_text

APP_NAME='Diwan-e-Hisaab'
VERSION='2.9.12'
ROOT=Path(os.environ.get('KHARCHABOOK_HOME',Path.home()/'KharchaBookLite'))
ROOT.mkdir(parents=True,exist_ok=True)
DB=ROOT/'kharchabook.sqlite3'
SETTINGS=ROOT/'settings.json'
INSTANCE=ROOT/'.instance.json'
BACKUPS=ROOT/'Backups'
SAFETY=BACKUPS/'Safety'
RECOVERY=BACKUPS/'After Save'
LOCATION=(Path(os.environ.get('LOCALAPPDATA',str(ROOT)))/'KharchaBookLite' if os.name=='nt' and not os.environ.get('KHARCHABOOK_HOME') else ROOT)/'.data-location.json'
PROTECT_CHANGES=False
MUTATION_LOCK=threading.RLock()
CHANGE_STATE={}
_CHANGE_RECOVERY={'pending':False,'dirty':False,'running':False,'thread':None,'cond':threading.Condition(),'seq':0,'done_seq':0,'quiet':0.3}
WORK=ROOT/'.work'
UPDATES_DIR=ROOT/'Updates'
ATTACH=ROOT/'Attachments'          # bill/receipt files (content-addressed, app-managed)
attachments.STORE=ATTACH
UPDATE_RESULT=ROOT/'.update_result'
UPDATE_PENDING=ROOT/'.update_pending.json'
PORT=int(os.environ.get('KHARCHABOOK_PORT','8765'))
ASSET=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
STATIC=ASSET/'static'
i18n.use_dictionary(STATIC/'i18n_ur.json');i18n.install_pdf_hooks()   # Roman Urdu PDFs (2.9.2)
FROZEN=getattr(sys,'frozen',False)
INSTALL_DIR=Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent
DEFAULT_CATEGORIES=store.DEFAULT_CATEGORIES
SAFE_MODE=None          # set to an error message when the database can't be opened
TOKEN=secrets.token_urlsafe(24)
# Demo mode (privacy.py): this copy runs on a disposable sample book in its own folder; the real book is never opened.
DEMO=os.environ.get('KHARCHABOOK_DEMO')=='1' and bool(os.environ.get('KHARCHABOOK_HOME'))
DEMO_RETURN=os.environ.get('KHARCHABOOK_DEMO_RETURN','') if DEMO else ''   # the real copy's address: End demo goes back there
DEMO_DIR=ROOT/'Demo' if os.environ.get('KHARCHABOOK_HOME') else Path(os.environ.get('LOCALAPPDATA') or str(Path.home()))/'KharchaBookLite'/'Demo'
HEADLESS=False

def log(msg):
 try:
  with open(ROOT/'kharchabook.log','a',encoding='utf-8') as f:f.write(f'{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}\n')
 except Exception:pass
winshell.log=log

def alternative_databases(install=INSTALL_DIR):
 if os.environ.get('KHARCHABOOK_HOME'):return ()
 return tuple(Path(x)/'KharchaBookLite'/DB.name for x in (os.environ.get('LOCALAPPDATA'),os.environ.get('APPDATA')) if x)+(install/DB.name,)

def _run_change_recovery():
 st=_CHANGE_RECOVERY
 while True:
  with st['cond']:
   if not st['dirty']:return
   st['dirty']=False;target=st['seq'];st['running']=True
  try:
   path=recovery.change_path(RECOVERY)
   with attachments.LOCK:
    backup.make_backup(DB,path,VERSION,'after committed change',ATTACH,object_root=RECOVERY/'Attachment Objects')
    recovery.write_location(DB,LOCATION)
    recovery.prune_changes(RECOVERY)
   CHANGE_STATE.update(last_ok=store.now(),last_path=str(path),error=None)
  except Exception as e:
   CHANGE_STATE['error']=str(e)[:250]
   log(f'After-save recovery failed: {e}')
  try:update_settings(lambda s:s.update(change_recovery=dict(CHANGE_STATE)))
  except OSError as e:log(f'Could not save recovery status: {e}')
  with st['cond']:
   st['done_seq']=target
   if st['dirty']:
    st['cond'].wait(st['quiet'])
    continue
   st['running']=False;st['pending']=False;st['thread']=None
   st['cond'].notify_all()
   return

def flush_change_recovery(timeout=None):
 st=_CHANGE_RECOVERY
 if not PROTECT_CHANGES or SAFE_MODE:
  with st['cond']:
   st['dirty']=False;st['pending']=False
  return True
 deadline=None if timeout is None else time.time()+timeout
 with st['cond']:
  while st['dirty'] or st['running']:
   if (st['thread'] is None or not st['thread'].is_alive()) and st['dirty']:
    st['thread']=threading.Thread(target=_run_change_recovery,daemon=True,name='after-save')
    st['thread'].start()
   if deadline is not None:
    remain=deadline-time.time()
    if remain<=0:return False
    st['cond'].wait(remain)
   else:st['cond'].wait(0.5)
 return True

def record_change():
 if not PROTECT_CHANGES or SAFE_MODE:return
 st=_CHANGE_RECOVERY
 with st['cond']:
  st['seq']+=1;st['dirty']=True;st['pending']=True
  if st['thread'] is None or not st['thread'].is_alive():
   st['thread']=threading.Thread(target=_run_change_recovery,daemon=True,name='after-save')
   st['thread'].start()
  st['cond'].notify_all()

def connection():
 c=store.connect(DB)
 if PROTECT_CHANGES:c.after_commit=record_change
 if getattr(BOOKS_GUARD,'active',False):
  integrity.watch(c);c.before_commit=books_guard_check
 return c

# --- Speed: one idle connection stays open while the app runs. Each request opens and closes its own
# connection; when the last one closed, SQLite checkpointed and deleted the WAL every time, which was
# about half the cost of every save. This holder never reads or writes after opening and changes no
# durability setting. It is released before the database file is moved or the app stops.
WAL_HOLD={'c':None}
def hold_wal():
 if SAFE_MODE or WAL_HOLD['c'] or not DB.is_file():return
 try:
  c=sqlite3.connect(str(DB),timeout=20,check_same_thread=False)
  c.execute('PRAGMA schema_version').fetchone()   # attaches to the WAL; autocommit, so no lock stays held
  WAL_HOLD['c']=c
 except Exception as e:log(f'wal hold: {e!r}')
def release_wal():
 c,WAL_HOLD['c']=WAL_HOLD['c'],None
 if c:
  try:c.close()
  except Exception:pass

# --- Books self-check (integrity.py): a change that would make any bill, payment, invoice, credit,
# transfer, advance or opening balance disagree with its accounting entries is refused, and nothing
# of it is saved. Old differences already in a book are tolerated; only new or changed ones block.
BOOKS_GUARD=threading.local()
BOOKS_GUARD_OFF=os.environ.get('KHARCHABOOK_BOOKS_GUARD')=='0'   # emergency switch only
BOOKS_GUARD_SKIP=('/api/restore','/api/backup','/api/backups','/api/sample','/api/ai/','/api/update','/api/rollback','/api/settings',
                  '/api/prefs','/api/window','/api/client-error','/api/login','/api/logout','/api/lan','/api/local-state','/api/branding')
# Paths that still answer while this computer's window is locked: the page shell, its files and the lock screen's own calls.
LOCK_OPEN=('/','/index.html','/favicon.svg','/favicon.ico','/icon.png','/manifest.webmanifest','/health','/__quit','/api/client-error')
def lock_screen_path(path):return path in LOCK_OPEN or path.startswith(('/static/','/api/privacy/'))
# While the amounts are hidden (Hide amounts), nothing that would carry the figures out of the window: files, prints, backup downloads.
AMOUNT_FILES=('/export.xlsx','/export.pdf','/export.receipts.zip','/entry/print','/ask/print','/api/export/save','/api/accounting/export',
              '/api/payables/statement','/api/receivables/statement','/api/backup/save','/api/receipts/save','/api/backup/now')
def amount_file_path(method,path):return path in AMOUNT_FILES or (method=='GET' and path=='/api/backup') or path.startswith('/api/attachment/')
# In the demo copy nothing may reach other files on this PC or change the installed program.
DEMO_BLOCKED=('/api/restore','/api/backup','/api/backups','/api/reveal','/api/pick-folder','/api/cloud-folders','/api/update','/api/rollback',
              '/api/lan','/api/window-mode','/api/window','/api/settings','/api/ai/folder','/api/ai/delete','/api/ai/download','/api/ai/notes-open',
              '/api/ai/feedback-show','/api/ai/server','/api/export/save','/api/receipts/save')

def books_guard_check(c):
 # Runs inside the open transaction, just before it commits. Cheap unless money records changed.
 if not integrity.touched(c):return
 after=integrity.check(c)
 if after:
  # Something disagrees: compare with the last committed state (another connection still sees it in WAL mode)
  # so a difference that was already in the book never blocks; only a new or changed one does.
  with closing(store.connect(DB)) as c0:before=integrity.check(c0)
  new=integrity.new_problems(before,after)
  if new:
   log('books check refused a change: '+json.dumps(new,default=str)[:2000])
   raise store.Invalid('Nothing was saved. This change would make the accounts disagree: '+integrity.describe(new)+
                       ". Use that document's own Edit, Archive or Unlink action instead.")
 integrity.clear(c)

# ---------------------------------------------------------------------------
# settings (per-computer) — thread-safe, atomic writes
# ---------------------------------------------------------------------------
_slock=threading.RLock()
def load_settings():
 with _slock:
  try:s=json.loads(SETTINGS.read_text(encoding='utf-8'))
  except Exception:s={}
  if 'lan' in s and isinstance(s['lan'],bool):s['lan']={'enabled':s['lan']}   # v2.0 format
  return s
def update_settings(fn):
 with _slock:
  s=load_settings();fn(s)
  tmp=SETTINGS.with_suffix('.tmp');tmp.write_text(json.dumps(s,indent=1),encoding='utf-8');os.replace(tmp,SETTINGS)
  return s

def backup_password():return unprotect(load_settings().get('backup_password'))

GUARD=lan.Guard(load_settings,update_settings)
PRIVACY=privacy.Privacy(load_settings,update_settings,lambda m:log(m))
SYNC=sync.Engine(load_settings,update_settings,connection,WORK,VERSION,protect,unprotect,log)   # Android companion
BACKUP=backup.BackupManager(DB,load_settings,update_settings,BACKUPS,VERSION,log,backup_password)
AUTO=BACKUP   # name used by older code paths
UPD={'state':'idle','error':None,'release':None,'progress':0,'staged':None,'checked_at':None}
# AI model manager (Phase B): folder chosen once and kept in settings; downloads only when the owner clicks.
AI=ai_models.Manager(lambda:load_settings().get('ai') or {},lambda fn:update_settings(lambda s:fn(s.setdefault('ai',{}))),lambda m:log(m))
AI_FEEDBACK=ai_chat.Feedback(ROOT/'ai-feedback.jsonl')   # the owner's ratings and corrections (2026-12-04), this PC only
AI_KNOWLEDGE=ai_chat.Knowledge(ASSET/'static'/'ai'/'kharchabook-guide.md',ROOT/'AI notes.txt')   # the guide the AI server reads + the owner's notes
# Hisaab Saathi (2026-12-07): talk about a Plot in plain words; cloud AI first, the owner's AI server as backup, built-in rules last
SAATHI_CLOUD=saathi_ai.Cloud(lambda:load_settings().get('ai') or {},lambda fn:update_settings(lambda s:fn(s.setdefault('ai',{}))),protect,unprotect,lambda m:log(m))
SAATHI=saathi.Saathi(lambda:connection(),SAATHI_CLOUD,lambda:AI.server_in_use())
# My Pages (2026-12-10): read-only pages from the books, made from the owner's words (pages.py, pages_ai.py)
PAGES=pages.Service(lambda:connection(),SAATHI_CLOUD,lambda:AI.server_in_use())
CHAT=ai_chat.Chat(AI,feedback=AI_FEEDBACK,knowledge=AI_KNOWLEDGE)   # Phase C: one answer at a time; engine starts on demand, stops when idle and on exit
PHONE_CHAT=ai_chat.Chat(AI,engine=CHAT.engine,feedback=AI_FEEDBACK,where='phone',knowledge=AI_KNOWLEDGE)   # phones' questions (sync route ai_ask); same engine, own answer slot
PHONE_AI_KEYS=('id','route','topic','guide','state','text','removed','model','error','source','ai_available','ai_source','rated')
def phone_ai(act,b):
 """A paired phone's guide question (sync routes ai_ask / ai_answer / ai_stop). Each call returns at once; the
 phone asks again for the growing answer, so its other sealed requests are never held up. 1.0.20 phones send mode 'auto'
 (routine questions; see ai_chat.Chat._routine) and rate answers with ai_rate. For how-to questions only the question and
 the help note go to the AI, exactly as on this computer; nothing in the books changes (a rating is saved
 in ai-feedback.jsonl only)."""
 if act=='ask':
  if b.get('mode')=='auto':   # 1.0.20+: routine questions too, explained from this PC's figures by the owner's AI server
   with connection() as c:a=PHONE_CHAT.ask(c,str(b.get('q') or ''),mode='auto')
   if a.get('route')=='data':a=PHONE_CHAT.ask(None,str(b.get('q') or ''),bool(b.get('force')))
  else:a=PHONE_CHAT.ask(None,str(b.get('q') or ''),bool(b.get('force')))
 elif act=='rate':
  try:return PHONE_CHAT.rate(str(b.get('id') or ''),bool(b.get('good')),str(b.get('better') or ''))
  except ValueError as e:return {'ok':False,'error':str(e)}
 elif act=='answer':a=PHONE_CHAT.get(str(b.get('id') or ''))
 else:PHONE_CHAT.stop(str(b.get('id') or '') or None);return {'ok':True}
 return {k:a.get(k) for k in PHONE_AI_KEYS if k in a}
SYNC.ai=phone_ai
import atexit;atexit.register(CHAT.engine.stop)

# The official signed releases. A real install starts with them, so Check for Updates works without setting anything;
# test and demo copies (KHARCHABOOK_HOME) keep no address, so they never reach the internet on their own.
OFFICIAL_UPDATES='https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES'
def update_cfg():
 start={'source':'folder','url':''} if os.environ.get('KHARCHABOOK_HOME') else {'source':'https','url':OFFICIAL_UPDATES}
 u={**start,'folder':None,'channel':'stable','auto_check':True,'auto_download':True,'check_interval':60,'install_mode':'auto','last_sequence':0,**(load_settings().get('updates') or {})}
 return u

def migrate_update_defaults():
 """2.9.3, once: updates are checked every minute and installed by themselves (owner decision). A copy that
 saved the older choices (ask before installing, check once a day) moves to the new ones once; after
 that the owner's own choice in Software Updates is kept."""
 def fn(s):
  if s.get('update_defaults')==2:return
  u=s.setdefault('updates',{})
  if u.get('install_mode','prompt')=='prompt':u['install_mode']='auto'
  if int(u.get('check_interval') or 86400) in(1800,3600,86400):u['check_interval']=60
  s['update_defaults']=2
 try:update_settings(fn)
 except Exception as e:log(f'update defaults: {e!r}')

def setup():
 """Open/upgrade the database. Never inserts demo data; on failure enter recovery mode."""
 global SAFE_MODE
 for d in(BACKUPS,SAFETY,WORK,ATTACH):d.mkdir(parents=True,exist_ok=True)
 shutil.rmtree(WORK,ignore_errors=True);WORK.mkdir(exist_ok=True)
 try:
  recovery.guard_location(DB,LOCATION,alternative_databases())
  identity=None
  if DB.exists():
   with closing(sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True)) as probe:
    schema=probe.execute('PRAGMA user_version').fetchone()[0]
   if schema>store.SCHEMA_VERSION:raise backup.BackupError(f'This data was saved by a newer Diwan-e-Hisaab (data format {schema}; this version reads up to {store.SCHEMA_VERSION}). Install the newer version to open it. Nothing was changed.')
   if schema<store.SCHEMA_VERSION:
    identity=recovery.accounting_identity(DB)
    safety_backup(f'migration from data v{schema}')
   ok,msg=store.integrity(DB)
   if not ok:raise RuntimeError('The database failed its integrity check: '+msg)
  r=store.migrate(DB,SAFETY,VERSION)
  if r['from']!=r['to']:log(f"migrated data v{r['from']} -> v{r['to']} (safety copy: {r['backup']})")
  if identity is not None:
   recovery.check_identity(DB,identity)
   with store.connect(DB) as checked:
    if attachments.has_table(checked) and attachments.check(checked,ATTACH,deep=True):
     raise backup.BackupError('Receipt verification failed after migration. The pre-upgrade backup was preserved.')
  recovery.write_location(DB,LOCATION)
  backup.prune(SAFETY,'Before upgrade*.sqlite3',10)
  try:
   with connection() as c:r2=attachments.maintenance(c)
   if r2['purged'] or r2['files_removed']:log(f"attachments maintenance: {r2}")
  except Exception as e:log(f'attachments maintenance: {e!r}')
  SAFE_MODE=None
  BACKUP.config()          # migrates 2.1 single-folder settings to destinations (once)
  with connection() as c:
   store.protect_history(c)
   c.execute('PRAGMA wal_checkpoint(PASSIVE)')
  hold_wal()
 except Exception as e:
  SAFE_MODE=str(e);log('SAFE MODE: '+SAFE_MODE)

def local_ip():
 try:
  s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.connect(('10.255.255.255',1));ip=s.getsockname()[0];s.close();return ip
 except Exception:
  try:return socket.gethostbyname(socket.gethostname())
  except Exception:return None

# Tailscale away-from-home sync (2.8.4, docs/TAILSCALE_SYNC_DESIGN.md). Detection runs when the owner turns the switch on,
# at start-up and on the network-watch tick, never per request. There is deliberately no environment override:
# tests replace tailnet_ip (or the helpers below) on the module.
TAILNET=ipaddress.ip_network('100.64.0.0/10')
PRIVATE_LANS=tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
def in_tailnet(ip):
 try:a=ipaddress.ip_address(str(ip or '').strip())
 except ValueError:return False
 return a.version==4 and a in TAILNET
def tailscale_exe():
 found=shutil.which('tailscale')
 if found:return found
 exe=Path(os.environ.get('ProgramFiles') or r'C:\Program Files')/'Tailscale'/'tailscale.exe'
 return str(exe) if exe.is_file() else None
def tailnet_probe():
 """The source address Windows picks to reach Tailscale's service address. connect() on UDP sends no packet."""
 try:
  with closing(socket.socket(socket.AF_INET,socket.SOCK_DGRAM)) as s:
   s.connect(('100.100.100.100',53));return s.getsockname()[0]
 except OSError:return None
def tailscale_cli_ip(exe):
 """First line of `tailscale ip -4` (read-only), or None on any error or timeout."""
 try:r=subprocess.run([exe,'ip','-4'],capture_output=True,timeout=5,creationflags=0x08000000 if os.name=='nt' else 0)
 except (OSError,ValueError,subprocess.SubprocessError):return None
 if r.returncode!=0:return None
 lines=(r.stdout or b'').decode('ascii','replace').strip().splitlines()
 return lines[0].strip() if lines else None
def tailnet_ip():
 """(ip, reason): this PC's Tailscale IPv4 address. tailscale.exe must confirm it, so an internet provider's CGNAT
 100.x address on the Wi-Fi adapter is never taken for it. reason: ok, not_installed, not_connected or mismatch."""
 exe=tailscale_exe()
 if not exe:return None,'not_installed'
 ip=tailnet_probe()
 if not in_tailnet(ip):return None,'not_connected'
 cli=tailscale_cli_ip(exe)
 if not in_tailnet(cli):return None,'not_connected'
 if cli!=ip:return None,'mismatch'
 return ip,'ok'
def private_lan_ip():
 try:infos=socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET)
 except OSError:return None
 for info in infos:
  ip=info[4][0]
  try:
   if any(ipaddress.ip_address(ip) in n for n in PRIVATE_LANS):return ip
  except ValueError:pass
 return None
def lan_address():
 """(ip, exit_node_ip) for the phone-access listener. With a Tailscale exit node the default route belongs to Tailscale,
 so local_ip() answers with the tailnet address: then use this PC's own Wi-Fi/LAN address, so the phone-browser
 listener is never bound to the tailnet. An unconfirmed 100.x address (an ISP's CGNAT) keeps today's behaviour."""
 ip=local_ip()
 if not in_tailnet(ip):return ip,None
 if ip!=LAN_SERVER.get('exit_node'):
  confirmed,_=tailnet_ip()
  if confirmed!=ip:return ip,None
 return private_lan_ip(),ip

def safe_name(name):
 return ''.join(x for x in name if x.isalnum() or x in '-_ ').strip().replace(' ','_') or 'Register'

def downloads_dir():
 # Tests and disposable servers set KHARCHABOOK_DOWNLOADS so saved files never land in the user's real Downloads.
 custom=os.environ.get('KHARCHABOOK_DOWNLOADS')
 if custom:
  Path(custom).mkdir(parents=True,exist_ok=True);return Path(custom)
 for p in(Path.home()/'Downloads',Path.home()/'Documents',Path.home()):
  if p.is_dir():return p
 return ROOT

# ---------------------------------------------------------------------------
# read models
# ---------------------------------------------------------------------------
def dashboard(c):
 ledgers=store.ledger_summaries(c)
 today=datetime.date.today();month=today.strftime('%Y-%m')
 prev=(today.replace(day=1)-datetime.timedelta(days=1)).strftime('%Y-%m')
 months=[];y,m=today.year,today.month
 for _ in range(12):
  months.append(f'{y:04d}-{m:02d}');m-=1
  if m==0:y,m=y-1,12
 months.reverse()
 bym={}
 today_total=0
 for row in c.execute(f"""SELECT substr(date,1,7) m, sum({store.NET}) t,
                         sum(CASE WHEN date=? THEN ({store.NET}) ELSE 0 END) today_total
                         FROM expenses WHERE date>=? GROUP BY m""",(today.isoformat(),months[0]+'-01')):
  bym[row['m']]=row['t']
  if row['m']==month:today_total=row['today_total']
 recent=[dict(r) for r in c.execute('SELECT e.*,l.name ledger_name,l.type ledger_type,l.is_sample FROM expenses e JOIN ledgers l ON l.id=e.ledger_id ORDER BY e.date DESC,e.created_at DESC,e.rowid DESC LIMIT 8')]
 # Overview: each register's spending this month and its three biggest heads (read only)
 per={l['id']:{'month':0,'top':[]} for l in ledgers}
 for row in c.execute(f"SELECT ledger_id,sum({store.NET}) t FROM expenses WHERE substr(date,1,7)=? GROUP BY ledger_id",(month,)):
  if row['ledger_id'] in per:per[row['ledger_id']]['month']=row['t'] or 0
 for row in c.execute(f"SELECT ledger_id,category,sum({store.NET}) t FROM expenses GROUP BY ledger_id,category HAVING t>0 ORDER BY ledger_id,t DESC"):
  x=per.get(row['ledger_id'])
  if x is not None and len(x['top'])<3:x['top'].append({'name':row['category'] or 'Uncategorised','total':row['t']})
 for l in ledgers:l['this_month']=per[l['id']]['month'];l['top']=per[l['id']]['top']
 # Overview: what is still owed to suppliers on open bills (the same figure Payables shows)
 owed={}
 for row in c.execute('SELECT * FROM payable_bills WHERE archived_at IS NULL'):
  b=payables.describe(c,row)
  if b['status'] in('unpaid','partial') and (b['outstanding'] or 0)>0:owed[b['party']]=owed.get(b['party'],0)+b['outstanding']
 real=[l for l in ledgers if not l.get('is_sample')]
 import budget_alerts
 try:phones=[{'id':d['id'],'name':d.get('name') or 'Phone','at':(d.get('attention') or {}).get('at'),'total':(d.get('attention') or {}).get('total',0),
              'items':((d.get('attention') or {}).get('items') or [])[:6]} for d in SYNC.public_devices() if not d.get('revoked_at') and (d.get('attention') or {}).get('total')]
 except Exception:phones=[]   # the Overview never fails because of the phone list
 return {'ledgers':ledgers,'recent':recent,'budget_alerts':budget_alerts.alerts(c),'phone_attention':phones,
         'owed':{'total':sum(owed.values()),'parties':len(owed),'top':[{'name':k,'amount':v} for k,v in sorted(owed.items(),key=lambda kv:-kv[1])[:5]]},'monthly':[{'month':k,'total':bym.get(k,0)} for k in months],
         'samples':[{'id':l['id'],'name':l['name'],'kind':l['is_sample']} for l in ledgers if l.get('is_sample')],
         'totals':{'expenses':sum(l['expenses'] for l in ledgers),'entries':sum(l['count'] for l in ledgers),
                   'project':sum(l['expenses'] for l in ledgers if l['type']=='plot'),
                   'general':sum(l['expenses'] for l in ledgers if l['type']=='general'),
                   'today_expenses':today_total,'this_month':bym.get(month,0),'last_month':bym.get(prev,0)}}

def next_voucher(vs):
 best=None
 for v in vs:
  m=re.match(r'^(.*?)(\d+)$',v or '')
  if m and (best is None or int(m.group(2))>best[1]):best=(m.group(1),int(m.group(2)))
 return f'{best[0]}{best[1]+1}' if best else 'V1'

def meta(c,lid=None):
 led=store.get_ledger(c,lid) if lid else None
 scope=(led or {}).get('type','plot')
 cl=store.list_categories(c,scope,include_inactive=False)
 cats=[x['name'] for x in cl]
 tree=[{'name':x['name'],'subs':[sb['name'] for sb in x['subs'] if sb['active']]} for x in cl]
 last=None;vouchers=[]
 if lid:
  r=c.execute('SELECT date,voucher,category FROM expenses WHERE ledger_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1',(lid,)).fetchone()
  last=dict(r) if r else None
  vouchers=[r['voucher'] for r in c.execute("SELECT voucher FROM expenses WHERE ledger_id=? AND voucher<>'' GROUP BY voucher ORDER BY max(created_at) DESC,max(rowid) DESC LIMIT 12",(lid,))]
 every=[r[0] for r in c.execute("SELECT DISTINCT voucher FROM expenses WHERE ledger_id=? AND voucher<>''",(lid,))] if lid else []
 recent=store.recent_categories(c,lid) if lid else []
 return {'scope':scope,'categories':cats,'tree':tree,'recent_categories':recent,'suggestions':store.suggestions(c,None,600),'last':last,'vouchers':vouchers,
         'next_voucher':sync.skip_reserved(c,lid,next_voucher(every or vouchers)),'reserved_vouchers':sync.reserved_summary(c,lid),'keywords':tidy.keyword_lists(scope),'prefs':store.get_prefs(c)}

def prefs(c):
 try:return store.get_prefs(c)
 except Exception:return dict(store.DEFAULT_PREFS)
# 2.9.2: the owner's language for the PDFs this computer makes (screens translate themselves in the browser).
# Read once, then kept in step by /api/prefs/set; each request thread carries it into i18n for ReportLab.
APP_LANG={'v':None}
def printable_lang(page):
 # printable pages (one entry, an Ask answer) follow the language too: the same translator as the window
 if i18n.language()!='ur' or not isinstance(page,str):return page
 page=re.sub(r'<html\b','<html data-lang="ur"',page,count=1)
 return page.replace('</head>','<script src="/static/i18n.js"></script></head>',1) if '</head>' in page else '<script src="/static/i18n.js"></script>'+page
def app_language():
 if APP_LANG['v'] is None:
  try:
   c=connection()
   try:APP_LANG['v']=prefs(c).get('language') or 'en'
   finally:c.close()
  except Exception:return 'en'
 return APP_LANG['v']

# ---------------------------------------------------------------------------
# pending uploads (restore / import), kept in memory for one hour
# ---------------------------------------------------------------------------
PENDING={};_plock=threading.Lock();_import_lock=threading.RLock();_bulk_lock=threading.RLock()
def pend(kind,**kv):
 tok=secrets.token_urlsafe(12)
 with _plock:
  for k,v in list(PENDING.items()):
   if time.time()-v['t']>3600:shutil.rmtree(v.get('dir',''),ignore_errors=True);PENDING.pop(k,None)
  PENDING[tok]={'kind':kind,'t':time.time(),**kv}
 return tok
def pending(tok,kind):
 p=PENDING.get(tok)
 if not p or p['kind']!=kind or time.time()-p['t']>3600:raise store.Invalid('This file is no longer loaded. Please choose it again.')
 return p

def safety_backup(reason,allow_missing_attachments=False):
 flush_change_recovery()
 return recovery.preflight(DB,SAFETY,VERSION,reason,ATTACH,allow_missing_attachments)

def inspect_backup_file(path,name,password=None):
 d=Path(tempfile.mkdtemp(dir=WORK))
 try:dbp,info=backup.inspect(path,d,VERSION,password,object_root=RECOVERY/'Attachment Objects')
 except backup.PasswordRequired as e:
  tok=pend('locked',dir=str(d),path=str(path),name=name)
  return {'needs_password':True,'token':tok,'error':str(e) if password else None,'file':name}
 plan=None
 if not SAFE_MODE:
  cur=connection();inc=store.connect(dbp)
  try:
   plan=backup.plan_merge(cur,inc)
   plan['payables']=payables.merge_preview(cur,inc)
   plan['receivables']=receivables.merge_preview(cur,inc)
   plan['credits']=credits.merge_preview(cur,inc)
   plan['cashbank']=cashbank.merge_preview(cur,inc)
   plan['bankrecon']=bankrecon.merge_preview(cur,inc)
   plan['accounting']=accounting.merge_preview(cur,inc)
   templates=expense_templates.merge_plan(cur,inc)
   plan['expense_templates']={k:v for k,v in templates.items() if k!='add'}|{'new':len(templates['add'])}
   rec=recurring.merge_plan(cur,inc,plan.get('_lmap'))
   plan['recurring']={k:v for k,v in rec.items() if k!='add'}|{'new':len(rec['add'])}
   import purchase_groups
   pg=purchase_groups.merge_plan(cur,inc,plan.get('_lmap'),plan.get('_expense_map'))
   plan['purchase_groups']={k:v for k,v in pg.items() if k!='add'}|{'new':len(pg['add'])}
   import merge_extras
   plan['extras']=merge_extras.plan(cur,inc,plan.get('_lmap'),plan.get('_expense_map'))
  finally:cur.close();inc.close()
 info['file']=name
 tok=pend('restore',dir=str(d),db=str(dbp),info=info)
 if plan:PENDING[tok]['plan']=plan
 cur_summary=None
 if not SAFE_MODE:
  c=connection()
  try:cur_summary=backup.summarize(c)
  finally:c.close()
 return {'token':tok,'info':info,'current':cur_summary,'plan':{k:v for k,v in (plan or {}).items() if not k.startswith('_')} if plan else None,'safe_mode':bool(SAFE_MODE)}

# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
from phone_access import PUBLIC_REMOTE,LOCAL_ONLY_PREFIX,REMOTE_ROUTES,remote_allowed

class Handler(BaseHTTPRequestHandler):
 server_version='KharchaBook'
 def log_message(self,fmt,*args):pass
 # -- helpers
 def send(self,code,data,typ='application/json',filename=None,inline=False,cache=False,headers=None):
  if isinstance(data,(dict,list)):data=json.dumps(data,ensure_ascii=False).encode()
  if isinstance(data,str):data=data.encode()
  self.send_response(code)
  self.send_header('Content-Type',typ+'; charset=utf-8' if typ.startswith('text/') or typ in('application/json','application/javascript') else typ)
  self.send_header('Content-Length',str(len(data)))
  self.send_header('Cache-Control','no-cache' if cache=='revalidate' else 'public, max-age=86400' if cache else 'no-store')
  self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
  self.send_header('X-Frame-Options','SAMEORIGIN')
  if not self.remote and PROTECT_CHANGES and 200<=code<300 and self.command in ('POST','PUT','DELETE') and CHANGE_STATE.get('error'):
   self.send_header('X-KB-Recovery-Warning','1')
  if typ=='text/html':self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-src 'self' blob:; object-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'")
  for k,v in (headers or {}).items():self.send_header(k,v)
  if filename:
   filename=re.sub(r'[\x00-\x1f\x7f]','',str(filename))
   fallback=filename.encode('ascii','replace').decode().replace('"','_').replace('\\','_')
   self.send_header('Content-Disposition',f'{"inline" if inline else "attachment"}; filename="{fallback}"; filename*=UTF-8\'\'{quote(filename,safe="")}')
  self.end_headers()
  if self.command!='HEAD':self.wfile.write(data)
 def error(self,msg,code=400,**extra):self.send(code,{'error':msg,**extra})
 def body(self,limit=2_000_000):
  n=int(self.headers.get('Content-Length','0') or 0)
  if n<0 or n>limit:raise store.Invalid('Request too large.')
  return json.loads(self.rfile.read(n) or b'{}')
 def upload(self,limit=None):
  n=int(self.headers.get('Content-Length','0') or 0)
  if n<=0:raise store.Invalid('No file received.')
  if limit and n>limit:
   left=n                                   # drain the body so the browser gets the message, not a broken connection
   while left>0 and n<=backup.MAX_UPLOAD:
    b=self.rfile.read(min(1<<20,left))
    if not b:break
    left-=len(b)
   raise store.Invalid(f'This file is too large ({n//1048576} MB). The limit is {limit//1048576} MB per file.')
  if n>backup.MAX_UPLOAD:raise store.Invalid('This file is too large (300 MB maximum).')
  name=unquote(self.headers.get('X-Filename','upload'))[:200]
  d=Path(tempfile.mkdtemp(dir=WORK));p=d/('upload'+Path(name).suffix.lower()[:8])
  left=n
  with open(p,'wb') as f:
   while left>0:
    b=self.rfile.read(min(1<<20,left))
    if not b:break
    f.write(b);left-=len(b)
  if left:raise store.Invalid('The upload was interrupted. Please try again.')
  return p,name
 @property
 def remote(self):return getattr(self.server,'remote',False)
 def source(self):
  if not self.remote:return 'desktop'
  session=GUARD.session(self.cookie('kb_session'))
  return 'phone:'+session['id'] if session else 'phone'
 def cookie(self,name):
  for part in (self.headers.get('Cookie') or '').split(';'):
   k,_,v=part.strip().partition('=')
   if k==name:return v
  return None
 def reject_request(self,message,code=403):
  self.close_connection=True
  self.error(message,code)
  # Windows can reset a rejected POST before the client receives the 403 if
  # its body is still arriving. Discard small bodies without parsing them.
  length=self.headers.get('Content-Length','')
  if self.command in ('GET','HEAD') or not re.fullmatch(r'[0-9]{1,5}',length):return False
  remaining=int(length)
  if not 0<remaining<=16384:return False
  deadline=time.monotonic()+0.2
  try:
   while remaining:
    timeout=deadline-time.monotonic()
    if timeout<=0:break
    self.connection.settimeout(timeout)
    chunk=self.rfile.read1(remaining)
    if not chunk:break
    remaining-=len(chunk)
  except OSError:pass
  return False
 # -- security gate: Host (DNS-rebinding), CSRF, phone sign-in, local-only actions
 def gate(self,path):
  try:host=(urlparse('http://'+(self.headers.get('Host') or '').strip()).hostname or '').lower()   # also [::1] without a port
  except ValueError:host=''
  allowed={'localhost','127.0.0.1','::1'}
  if self.remote:allowed|={getattr(self.server,'lan_ip','') or ''}
  if getattr(self.server,'sync_only',False):allowed={getattr(self.server,'lan_ip',None)}   # Tailscale: the literal address only (no MagicDNS, no localhost)
  if host not in allowed:
   return self.reject_request('Blocked request from an unknown address.')
  if self.command not in('GET','HEAD'):
   if self.headers.get('X-KB')!='1':return self.reject_request('Blocked request.')
   origin=self.headers.get('Origin')
   if origin:
    try:origin_host=urlparse(origin).hostname
    except ValueError:return self.reject_request('Blocked cross-site request.')
    if origin_host not in allowed:return self.reject_request('Blocked cross-site request.')
  # The Tailscale listener is sync-only: no phone-browser pages, no passcode login, nothing but the sealed sync endpoint.
  if getattr(self.server,'sync_only',False) and not (self.command=='POST' and path=='/api/sync'):
   return self.reject_request('Not found',404)
  if self.remote:
   if path in PUBLIC_REMOTE or path.startswith('/static/'):return True
   if not GUARD.session(self.cookie('kb_session')):
    if path in('/','/index.html'):self.send(302,'',headers={'Location':'/login'})
    else:self.error('Please sign in on this device.',401,auth=True)
    return False
   if path.startswith(LOCAL_ONLY_PREFIX) or path=='/__quit' or not remote_allowed(self.command,path):
    self.error('This can only be done on the main computer.',403);return False
   if path.startswith('/api/privacy/'):self.error('This can only be done on the main computer.',403);return False
   return True
  if DEMO and (path.startswith(DEMO_BLOCKED) or (path.startswith('/api/attachment/') and path.endswith('/save'))):
   return self.reject_request('Not available in the demo. It uses a sample book only.')
  if not DEMO and PRIVACY.locked() and not lock_screen_path(path):
   self.close_connection=True;self.error('Diwan-e-Hisaab is locked.',423,locked=True);return False
  if not DEMO and PRIVACY.amounts_hidden() and amount_file_path(self.command,path):
   msg='The amounts are hidden. Show them with your PIN first, then save or print.'
   if path.startswith('/api/'):self.error(msg,423,amounts_hidden=True)
   else:self.send(423,'<!doctype html><meta charset="utf-8"><title>Diwan-e-Hisaab</title><body style="font:15px system-ui;padding:40px;color:#333">'+msg+'</body>','text/html')
   return False
  return True
 def safe_mode_block(self,p):
  if SAFE_MODE and p.startswith('/api/') and not p.startswith(('/api/info','/api/backups','/api/restore','/api/client-error','/api/reveal')):
   self.error('Diwan-e-Hisaab couldn’t open your data. Restore a backup to continue.',503,recovery=True);return True
  return False
 def static(self,rel):
  f=(STATIC/rel).resolve()
  if STATIC.resolve() not in f.parents or not f.is_file():return self.error('Not found',404)
  typ={'.js':'application/javascript','.css':'text/css','.html':'text/html','.svg':'image/svg+xml','.woff2':'font/woff2','.png':'image/png','.ico':'image/x-icon'}.get(f.suffix) or mimetypes.guess_type(str(f))[0] or 'application/octet-stream'
  if f.suffix in('.js','.css'):
   # Revalidate instead of no-store: an unchanged file is answered with 304, so the window can reuse
   # its cached, already-compiled code at start-up. Any edit or update changes the tag.
   st=f.stat();tag='"'+hashlib.sha256(f'{VERSION}|{st.st_size}|{st.st_mtime_ns}'.encode()).hexdigest()[:20]+'"'
   if self.headers.get('If-None-Match')==tag:return self.send(304,b'',typ,cache='revalidate',headers={'ETag':tag})
   return self.send(200,f.read_bytes(),typ,cache='revalidate',headers={'ETag':tag})
  return self.send(200,f.read_bytes(),typ,cache=f.suffix in('.woff2','.png','.ico'))
 def index(self):
  html=(STATIC/'index.html').read_text(encoding='utf-8')
  attrs=f' data-remote="{1 if self.remote else 0}" data-version="{VERSION}"'
  if not self.remote and not SAFE_MODE:
   try:
    c=connection()
    try:pf=prefs(c);t=pf.get('theme','system')
    finally:c.close()
    if t in('light','dark','system'):attrs+=f' data-theme-pref="{t}"'+(f' data-theme="{t}"' if t!='system' else '')
    if pf.get('language')=='ur':attrs+=' data-lang="ur"'
   except Exception:pass
  return self.send(200,html.replace('<html lang="en">','<html lang="en"'+attrs+'>',1),'text/html')
 def route(self,method):
  u=urlparse(self.path);p=u.path;q={k:v[0] for k,v in parse_qs(u.query).items()}
  if not self.gate(p):return
  if self.safe_mode_block(p):return
  construction_stock.forget_known()   # each request learns its own plot's old stock mismatches
  if not self.remote and p.startswith('/api/'):UI_SEEN[0]=time.time()
  i18n.set_language('en' if self.remote or SAFE_MODE or p=='/' or p.startswith('/static/') else app_language())   # PDFs: /export.pdf, /api/...
  try:
   fn=getattr(self,f'{method}_routes')
   if method in ('POST','PUT','DELETE'):
    with MUTATION_LOCK:
     BOOKS_GUARD.active=not BOOKS_GUARD_OFF and not SAFE_MODE and not p.startswith(BOOKS_GUARD_SKIP)
     if PROTECT_CHANGES and not SAFE_MODE and method=='DELETE' and p.startswith(('/api/expense/','/api/ledger/','/api/project-file/')):
      flush_change_recovery();safety_backup('deletion')
     try:r=fn(p,q)
     finally:BOOKS_GUARD.active=False
   elif p.startswith(('/api/accounting/','/api/payables','/api/receivables','/api/cashbank','/api/bankrecon','/api/credits')) or (p.startswith('/api/expense/') and p.endswith('/insight')):
    with MUTATION_LOCK:r=fn(p,q)   # these reads can write derived rows; never alongside a save
   else:r=fn(p,q)
   if r is False:self.error('Not found',404)
  except (BrokenPipeError,ConnectionResetError):return   # client navigated away; do not send a second response
  except store.Invalid as e:self.error(str(e))
  except ai_models.AIError as e:self.error(str(e))
  except backup.BackupError as e:self.error(str(e))
  except KeyError as e:self.error(str(e).strip("'"),404)
  except (ValueError,TypeError,json.JSONDecodeError) as e:
   if type(e).__name__=='Invalid':self.error(str(e));return   # a plain reason from a module bound to another copy of store (e.g. after a reload): still show it
   log(f'{method} {p}: {e!r}');self.error('That request wasn’t valid.')
  except Exception as e:
   log(f'{method} {p}: {e!r}');self.error('Something went wrong. Details are in the computer’s log.' if self.remote else 'Something went wrong: '+str(e)[:200],500)
 def do_GET(self):self.route('GET')
 def do_HEAD(self):self.route('GET')
 def do_POST(self):self.route('POST')
 def do_PUT(self):self.route('PUT')
 def do_DELETE(self):self.route('DELETE')

 # ------------------------------------------------------------------ GET
 def GET_routes(self,p,q):
  if p in('/','/index.html'):return self.index()
  if p=='/login':return self.static('login.html')
  if p.startswith('/static/'):return self.static(unquote(p[8:]))
  if p in('/favicon.svg','/icon.png'):return self.static(p[1:])
  if p=='/favicon.ico':return self.static('favicon.ico')
  if p=='/manifest.webmanifest':return self.send(200,{'name':APP_NAME,'short_name':'Diwan-e-Hisaab','start_url':'/','display':'standalone','background_color':'#f5f5f7','theme_color':'#f5f5f7','icons':[{'src':'/icon.png','sizes':'512x512','type':'image/png'}]})
  if p=='/health':
   if q.get('instance')=='1':
    if self.remote or not secrets.compare_digest(self.headers.get('X-KB-Token') or '',TOKEN):
     return self.error('Unknown instance',404)
    return self.send(200,{'app':'kharchabook','pid':os.getpid()})
   if q.get('pairing')=='pin':
    return self.send(200,{'app':'kharchabook-pin-v1'}) if SYNC.pin_discoverable() else self.error('Not found',404)
   return self.send(200,{'ok':True,'app':'kharchabook','version':VERSION})
  if p=='/api/info':return self.send(200,self.info())
  if p=='/api/privacy/status':return self.send(200,{**PRIVACY.status(),'demo_mode':DEMO,'demo_running':bool(demo_instance()) if not DEMO else True})
  if p=='/api/privacy/hello':return self.send(200,{'available':privacy.hello_available()})
  if p=='/api/window-mode':return self.send(200,window_mode())
  if p=='/api/summary':
   with connection() as c:ledgers=store.ledger_summaries(c)
   return self.send(200,{'ledgers':ledgers,'entries':sum(l['count'] for l in ledgers)})
  if p=='/api/dashboard':
   with connection() as c:return self.send(200,dashboard(c))
  if p=='/api/weekly-report':   # Hafte ki report (2.9.x): read only
   import weekly_report
   try:back=int(q.get('back') or 0)
   except ValueError:raise store.Invalid('Choose a week.')
   with connection() as c:return self.send(200,weekly_report.build(c,back=back))
  if p=='/api/meta':
   with connection() as c:return self.send(200,meta(c,q.get('ledger')))
  if p=='/api/ask':   # Ask KharchaBook: a plain question answered from the saved entries (read-only)
   with connection() as c:return self.send(200,ask.answer(c,q.get('q','')))
  if p=='/api/site-stock':   # 2.9.2 simple stock (site_stock.py): came from entries, used on work, left
   with connection() as c:return self.send(200,site_stock.state(c,q.get('ledger','')))
  if p=='/entry/print':   # one entry as a printable voucher with its receipt images
   with connection() as c:brand=(store.get_meta(c,'branding',{}) or {}).get('name') or APP_NAME;page=entry_insight.printable(c,q.get('id',''),brand)
   return self.send(200,printable_lang(page),'text/html')
  if p=='/ask/print':   # printable answer: the window's Print / Save as PDF
   with connection() as c:a=ask.answer(c,q.get('q',''));brand=(store.get_meta(c,'branding',{}) or {}).get('name') or APP_NAME
   return self.send(200,printable_lang(ask.printable(a,brand)),'text/html')
  if p=='/api/ai/status':return self.send(200,{**AI.status(),'feedback':AI_FEEDBACK.counts(),'knowledge':AI_KNOWLEDGE.counts()})
  if p=='/api/ai/answer':return self.send(200,CHAT.get(q.get('id','')))
  if p=='/api/people/names':
   with connection() as c:return self.send(200,{'names':ask.names(c)})
  if p=='/api/funds':   # money received for a register, and what is left (not an accounting posting)
   with connection() as c:return self.send(200,money.funds(c,q.get('ledger','')))
  if p=='/api/project-picture':
   with connection() as c:return self.send(200,money.picture(c,q.get('ledger','')))
  if p=='/api/monthly-candidates':
   with connection() as c:return self.send(200,{'items':money.monthly_candidates(c)})
  if p=='/api/tidy':   # Tidy up: suggested heads for unclear entries + plain data checks (read-only)
   with connection() as c:return self.send(200,tidy.review(c))
  if p=='/api/assist/typical':   # read-only: how an amount compares with this book's history for the same item
   with connection() as c:return self.send(200,assist.typical(c,q.get('description',''),q.get('amount'),q.get('qty'),q.get('rate'),q.get('basis'),q.get('unit'),q.get('exclude')))
  if p.startswith('/api/ledger/'):
   lid=unquote(p[12:])
   with connection() as c:
    l=store.get_ledger(c,lid)
    if not l:return self.error('This register no longer exists.',404)
    items=rows(c,lid);total=sum(x['amount'] if x['direction']=='expense' else -x['amount'] for x in items)
    ac=attachments.counts(c)
    acquisition=store.acquisition_ids(c) if l['type']=='plot' else set()
    shared=purchase_groups.by_register(c,lid)
    pay=payables.entry_status(c,lid)   # Status pills: part payments of a supplier bill
    for x in items:
     x['att']=ac.get(x['id'],0)+(1 if x['id'] in shared else 0)
     if x['id'] in pay:x['pay']=pay[x['id']]
     x['plot_acquisition']=x['id'] in acquisition
     x['unpaid']=bool(store.get_meta(c,store.UNPAID_PREFIX+x['id']))
     x['discount']=store.get_meta(c,store.DISCOUNT_PREFIX+x['id'])
     if x['id'] in shared:x['shared_group']=shared[x['id']]
   return self.send(200,{'ledger':l,'items':items,'expenses':total,'total':l['opening']+total})
  if p=='/api/construction-schedule':
   with connection() as c:
    c.execute('BEGIN'); result=kb_schedule.get(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/construction-photo':
   with connection() as c:
    state=kb_schedule.get(c,q.get('ledger',''))
    did=q.get('id','')
    if not any(did in e.get('documents',[]) for m in state['milestones'] for e in m['progress']):raise store.Invalid('Photo not found in this project.')
    doc=project_file.get(c,did,include_deleted=True)
    if not doc or doc['ledger_id']!=q.get('ledger'):raise store.Invalid('Photo not found in this project.')
    return self.send(200,{'attachment':project_file.attachment(c,doc)})
  if p=='/api/construction-progress-history':
   with connection() as c:
    state=kb_schedule.get(c,q.get('ledger',''))
    pid=q.get('id','')
    if not any(e['id']==pid for m in state['milestones'] for e in m['progress']):raise store.Invalid('Progress entry not found in this project.')
    result=[dict(r) for r in c.execute("SELECT at,action,before,after,source FROM history WHERE entity='construction_progress' AND entity_id=? AND ledger_id=? ORDER BY id DESC LIMIT 100",(pid,q.get('ledger','')))]
    return self.send(200,{'items':result})
  if p=='/api/plot-commitments':
   with connection() as c:
    c.execute('BEGIN')
    result=project_file.commitments(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/plot-budget':
   with connection() as c:
    c.execute('BEGIN')
    lid=q.get('ledger','')
    dfrom=q.get('from') or None
    dto=q.get('to') or None
    if q.get('scope')=='head':
     result=project_file.head_budget_report(c,lid,dfrom,dto)
    else:
     try:
      result=project_file.budget(c,lid,dfrom,dto)
     except store.Invalid:
      result={'head_budgets':project_file.head_budget_report(c,lid,dfrom,dto)}
   return self.send(200,result)
  if p=='/api/needs-attention':
   with connection() as c:
    c.execute('BEGIN')
    result=project_file.needs_attention(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/project-file':
   with connection() as c:
    c.execute('BEGIN');data=project_file.project(c,q.get('ledger'),q.get('q',''),q.get('offset',0))
   return self.send(200,data)
  group_bill=re.fullmatch(r'/api/purchase-group/([^/]+)/bill',p)
  if group_bill:
   with connection() as c:
    a=purchase_groups.bill(c,unquote(group_bill[1]))
    return self.send(200,{'items':[attachments.public(a)] if a else []})
  group_expense=re.fullmatch(r'/api/expense/([^/]+)/purchase-group',p)
  if group_expense:
   with connection() as c:
    gid=purchase_groups.for_expense(c,unquote(group_expense[1]))
    return self.send(200,{'group':purchase_groups.summary(c,gid) if gid else None})
  if p=='/api/purchase-groups':
   with connection() as c:return self.send(200,{'groups':purchase_groups.list_active_for_register(c,q.get('ledger',''))})
  group_read=re.fullmatch(r'/api/purchase-group/([^/]+)',p)
  if group_read:
   preview=q.get('preview_expense')
   with connection() as c:
    gid=unquote(group_read[1])
    if preview:s=purchase_groups.preview_add(c,gid,q.get('ledger',''),[preview])
    else:s=purchase_groups.summary(c,gid,include_deleted=q.get('include_deleted')=='1')
    if not s:raise KeyError('This purchase group no longer exists.')
    return self.send(200,s)
  if p.startswith('/api/expense/') and p.endswith('/attachments'):
   eid=unquote(p[len('/api/expense/'):-len('/attachments')])
   with connection() as c:
    if not store.get_expense(c,eid):raise KeyError('This entry no longer exists.')
    items=attachments.list_for(c,eid)
    gid=purchase_groups.for_expense(c,eid)
    a=purchase_groups.bill(c,gid) if gid else None
    if a and a['id'] not in {x['id'] for x in items}:
     items.append({**attachments.public(a),'shared_group':gid})
    return self.send(200,{'items':items})
  pay_bill_att=re.fullmatch(r'/api/payables/([^/]+)/attachments',p)
  if pay_bill_att:
   bid=unquote(pay_bill_att[1])
   with connection() as c:
    payables.get_bill_any(c,bid)
    return self.send(200,{'items':payables.bill_receipts(c,bid)})
  if p.startswith('/api/attachment/'):return self.serve_attachment(p,q)
  if p=='/api/attachments/check':
   with connection() as c:return self.send(200,{'problems':attachments.check(c,deep=q.get('deep')=='1'),**attachments.stats(c)})
  if p=='/export.receipts.zip':return self.export_receipts(q)
  insight_match=re.fullmatch(r'/api/expense/([^/]+)/insight',p)
  if insight_match:   # complete Entry Preview: register, accounting in plain words, links, same-item facts (read-only)
   with connection() as c:return self.send(200,entry_insight.insight(c,unquote(insight_match[1])))
  history_match=re.fullmatch(r'/api/expense/([^/]+)/history',p)
  if history_match:
   with connection() as c:result=store.expense_history(c,unquote(history_match[1]))
   return self.send(200,result)
  if p=='/api/history':
   with connection() as c:return self.send(200,{'items':store.history_list(c,q.get('ledger'),200,int(q['before']) if q.get('before') else None)})
  if p=='/api/deleted':
   with connection() as c:return self.send(200,{'items':store.deleted_items(c)})
  if p=='/api/backups':return self.send(200,self.backups_state(q.get('list')!='0'))
  if p=='/api/cloud-folders':return self.send(200,{'folders':backup.cloud_folders()})
  if p=='/api/lan':return self.send(200,self.lan_state())
  if p=='/api/branding':
   with connection() as c:b=store.get_meta(c,'branding',{}) or {}
   return self.send(200,{k:v for k,v in b.items() if k!='logo'}|{'has_logo':bool(b.get('logo'))})
  if p=='/api/branding/logo':
   with connection() as c:b=store.get_meta(c,'branding',{}) or {}
   if not b.get('logo'):return self.error('No logo',404)
   return self.send(200,base64.b64decode(b['logo']),'image/png')
  if p=='/api/update' or p=='/api/updates':return self.send(200,self.update_state())
  if p=='/api/categories':
   scope=q.get('scope','plot')
   if scope not in('plot','general'):raise store.Invalid('Unknown register type.')
   with connection() as c:return self.send(200,{'scope':scope,'categories':store.list_categories(c,scope),'fixed':store.get_prefs(c)['entry']['fixed_categories']})
  if p=='/api/payables/aging':
   with connection() as c:result=payables.aging(c,q.get('ledger',''),q.get('as_of') or None)
   return self.send(200,result)
  if p=='/api/payables/statement-parties':
   with connection() as c:result=payables.statement_parties(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/payables/statement':
   c=connection()
   try:data,name,typ=payables.statement_export(c,q.get('ledger',''),q.get('party',''),q.get('format') or 'xlsx',STATIC/'fonts',q.get('from') or None,q.get('to') or None)
   finally:c.close()
   return self.send(200,data,typ,name)
  if p=='/api/payables':
   with connection() as c:result=payables.bills(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/receivables/aging':
   with connection() as c:result=receivables.aging(c,q.get('ledger',''),q.get('as_of') or None)
   return self.send(200,result)
  if p=='/api/receivables/statement-parties':
   with connection() as c:result=receivables.statement_parties(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/receivables/statement':
   c=connection()
   try:data,name,typ=receivables.statement_export(c,q.get('ledger',''),q.get('party',''),q.get('format') or 'xlsx',STATIC/'fonts',q.get('from') or None,q.get('to') or None)
   finally:c.close()
   return self.send(200,data,typ,name)
  if p=='/api/receivables/estimates':
   with connection() as c:result=estimates.state(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/receivables':
   with connection() as c:result=receivables.invoices(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/credits':
   with connection() as c:result=credits.credits(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/cashbank/accounts':
   with connection() as c:result=cashbank.accounts(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/cashbank/transfers':
   with connection() as c:result=cashbank.transfers(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/bankrecon/statements':
   with connection() as c:result=bankrecon.lines(c,q.get('ledger',''),q.get('account_id') or None,q.get('from') or None,q.get('to') or None)
   return self.send(200,result)
  if p=='/api/bankrecon/report':
   with connection() as c:result=bankrecon.report(c,q.get('ledger',''),q.get('account_id',''),q.get('from') or None,q.get('to') or None)
   return self.send(200,result)
  if p=='/api/accounting/trial-balance':
   with connection() as c:result=trialbalance.report(c,q.get('from') or None,q.get('to') or None,q.get('register')=='1')
   return self.send(200,result)
  if p=='/api/accounting/summary':
   with connection() as c:result=easyaccounting.report(c,q.get('from') or None,q.get('to') or None)
   return self.send(200,result)
  if p=='/api/accounting/paid-from':
   with connection() as c:result=accounting.paid_from_state(c)
   return self.send(200,result)
  if p=='/api/accounting/checks':
   with connection() as c:result=easyaccounting.quick_checks(c)
   return self.send(200,result)
  if p=='/api/accounting/profit-loss':
   with connection() as c:result=profitloss.report(c,q.get('from') or None,q.get('to') or None)
   return self.send(200,result)
  if p=='/api/accounting/balance-sheet':
   with connection() as c:result=balancesheet.report(c,q.get('as_of') or None)
   return self.send(200,result)
  if p=='/api/accounting/project-report':
   with connection() as c:result=projectreport.report(c,q.get('ledger') or q.get('ledger_id') or None,q.get('from') or None,q.get('to') or None)
   return self.send(200,result)
  if p=='/api/accounting/books-check':   # read-only: documents whose accounting entries disagree with them
   with closing(store.connect(DB)) as c:found=integrity.check(c)
   return self.send(200,{'ok':not found,'count':len(found),'problems':[{'key':k,**v} for k,v in sorted(found.items())]})
  if p=='/api/accounting/journals':
   with connection() as c:result=journalcorrection.journals(c,q)
   return self.send(200,result)
  if p=='/api/accounting/audit-log':
   with connection() as c:result=auditlog.log(c,q)
   return self.send(200,result)
  if p=='/api/accounting/state':
   with connection() as c:return self.send(200,accounting.state(c))
  if p in('/api/accounting/ledger','/api/accounting/party-ledger','/api/accounting/export'):
   f={k:q[k] for k in ('account_id','party_id','from','to','ledger_id','kind') if q.get(k)}
   if p=='/api/accounting/export':
    c=connection()
    try:data,name,typ=accounting.export_ledger(c,f,q.get('format') or 'xlsx',STATIC/'fonts')
    finally:c.close()
    return self.send(200,data,typ,name)
   with connection() as c:
    result=accounting.party_ledger(c,f) if p.endswith('party-ledger') else accounting.ledger(c,f)
   return self.send(200,result)
  if p=='/api/missing-vouchers':   # entries without a voucher number, with the numbers they would get (2.9.x)
   import missing_vouchers
   with connection() as c:return self.send(200,missing_vouchers.preview(c,q.get('ledger',''),q.get('mode','by_date')))
  if p=='/api/vouchers/resequence':   # preview chronological voucher re-numbering with optional date lock (2.9.10)
   if self.remote:return self.send(403,{'error':'Fix voucher sequence on the computer.'})
   import missing_vouchers
   with connection() as c:return self.send(200,missing_vouchers.resequence_preview(c,q.get('ledger',''),q.get('mode','by_date'),q.get('keep_before',''),q.get('prefix','V'),q.get('start','1')))
  if p=='/api/construction-stock':
   if self.remote:return self.send(403,{'error':'Open construction stock on the computer.'})
   with connection() as c:result=construction_stock.state(c,q.get('ledger',''))
   return self.send(200,result)
  if p in('/api/pages','/api/pages/options','/api/pages/open'):   # My Pages (pages.py)
   if self.remote:return self.send(403,{'error':'Open My Pages on the computer.'})
   try:
    if p.endswith('/options'):return self.send(200,PAGES.options())
    if p.endswith('/open'):return self.send(200,PAGES.open(q.get('id','')))
    return self.send(200,{'pages':PAGES.list()})
   except LookupError as e:return self.send(404,{'error':str(e)})
  if p in('/api/saathi','/api/saathi/gaps','/api/saathi/cloud'):   # Hisaab Saathi (saathi.py)
   if self.remote:return self.send(403,{'error':'Open Books Assistant on the computer.'})
   if p.endswith('/cloud'):return self.send(200,SAATHI_CLOUD.status())
   if p.endswith('/gaps'):return self.send(200,SAATHI.gaps(q.get('ledger',''),q.get('session') or None))
   return self.send(200,SAATHI.state(q.get('ledger',''),q.get('session','')))
  if p=='/api/inventory':
   with connection() as c:result=inventory.state(c,q.get('ledger',''))
   return self.send(200,result)
  if p=='/api/payroll':
   with connection() as c:result=payroll.state(c)
   return self.send(200,result)
  if p=='/api/expense-templates':
   with connection() as c:r=expense_templates.state(expense_templates.read(c))
   return self.send(200,r)
  if p=='/api/recurring':
   with connection() as c:
    st=recurring.state(c);ch=recurring.checks(c)
    r={'items':st['items'],'revision':st['revision'],'due':ch.get('items',[]),'due_count':ch.get('count',0)}
   return self.send(200,r)
  if p=='/api/prefs':
   with connection() as c:return self.send(200,store.get_prefs(c))
  if p=='/api/backup':
   flush_change_recovery();out=WORK/f'dl-{uuid.uuid4().hex}.kbackup';backup.make_backup(DB,out,VERSION,'download')
   data=out.read_bytes();out.unlink()
   return self.send(200,data,'application/octet-stream',backup.backup_name())
  if p in('/export.xlsx','/export.pdf'):
   data,name,typ=self.build_export('xlsx' if p.endswith('xlsx') else 'pdf',q)
   return self.send(200,data,typ,name,inline=q.get('inline')=='1')
  return False

 def build_export(self,kind,q):
  if kind=='pdf' and q.get('book') in ('bills','combined','handover'):
   return self.build_bill_book(q)
  lid=q.get('ledger','')
  with connection() as c:
   l=store.get_ledger(c,lid)
   if not l:raise KeyError('This register no longer exists.')
   dfrom,dto,sq=q.get('from') or '',q.get('to') or '',(q.get('q') or '').strip()
   for _d in (dfrom,dto):
    if _d:
     try:
      if datetime.date.fromisoformat(_d).isoformat()!=_d:raise ValueError
     except ValueError:raise store.Invalid('Enter dates as YYYY-MM-DD.') from None
   if dfrom and dto and dfrom>dto:raise store.Invalid('From date must be on or before To date.')
   direction=q.get('direction') or ''
   if direction not in ('','expense','adjustment'):raise store.Invalid('Choose a valid entry type.')
   added_from,added_to=q.get('created_from'),q.get('created_to')
   added_filter=bool(added_from or added_to)
   if added_filter:
    try:
     utc_start,utc_end=(datetime.datetime.fromisoformat(value.replace('Z','+00:00')) for value in (added_from,added_to))
     local_start,local_end=(datetime.date.fromisoformat(q[key]) for key in ('created_from_local','created_to_local'))
     if not (utc_start.tzinfo and utc_end.tzinfo and utc_start<utc_end and local_start<local_end):raise ValueError
    except (AttributeError,KeyError,TypeError,ValueError):raise store.Invalid('Choose a valid entry creation date range.')
   def matches_created(x):
    raw=x.get('created_at')
    if not isinstance(raw,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?',raw):return False
    try:value=datetime.datetime.fromisoformat(raw.replace('Z','+00:00'))
    except ValueError:return False
    if value.tzinfo is None and raw[10]=='T':return local_start<=value.date()<local_end
    return utc_start<=(value if value.tzinfo else value.replace(tzinfo=datetime.timezone.utc))<utc_end
   if kind=='xlsx':
    name='Diwan_'+''.join(x for x in l['name'] if x.isalnum() or x in '-_').replace(' ','_')+'_'+datetime.date.today().isoformat()
    X='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    if not (dfrom or dto or sq or added_filter or direction):
     full=rows(c,lid)
     if l['type']=='general' and int(l.get('opening') or 0):
      # Keep the original four columns, but include the recorded opening as a
      # balance-only context row. It must never enter the AMOUNT/spending sum.
      day=full[0]['date'] if full else datetime.date.today().isoformat()
      return filtered_sheet_bytes(l,full,carry=l['opening'],carry_date=day,carry_label='Opening balance'),name+'.xlsx',X
     return sheet_bytes(l,full),name+'.xlsx',X
    allr=rows(c,lid);dmy=lambda d:'/'.join(reversed(d.split('-')))
    period=[x for x in allr if (not dfrom or x['date']>=dfrom) and (not dto or x['date']<=dto)]
    span=(f"{dmy(dfrom) if dfrom else 'start'} – {dmy(dto) if dto else 'latest'}") if (dfrom or dto) else ''
    if sq or added_filter or direction:
     m=store.search_matcher(sq);items=[x for x in period if m(x) and (not direction or x['direction']==direction) and (not added_filter or matches_created(x))]
     label=' · '.join(([f'search “{sq}”'] if sq else [])+(['entry creation date'] if added_filter else [])+([direction] if direction else []))
     note=f'Filtered: {label}'+(f' · {span}' if span else '')+f' · {len(items)} of {len(allr)} entries · Total = running total of the matching entries only'
     return filtered_sheet_bytes(l,items,note=note),name+'_filtered.xlsx',X
    if not dfrom:                                       # from the beginning: a normal register up to a date
     if l['type']=='general' and int(l.get('opening') or 0):
      day=period[0]['date'] if period else dto
      return filtered_sheet_bytes(l,period,carry=l['opening'],carry_date=day,carry_label='Opening balance'),name+'_to_'+dto+'.xlsx',X
     return sheet_bytes(l,period),name+'_to_'+dto+'.xlsx',X
    sg=lambda x:x['amount'] if x['direction']=='expense' else -x['amount']
    prior=[x for x in allr if x['date']<dfrom]
    carry=int(l.get('opening') or 0)+sum(sg(x) for x in prior)
    note=f'Period {span} · starts from the balance brought forward on {dmy(dfrom)}'
    if l['type']!='plot' and not prior and not carry:
     return filtered_sheet_bytes(l,period,note=note),name+'_'+dfrom+'.xlsx',X
    return filtered_sheet_bytes(l,period,carry=carry,carry_date=dfrom,note=note),name+'_'+dfrom+'.xlsx',X
   items=rows(c,lid);brand=store.get_meta(c,'branding',{}) or {}
   for x in items:x['discount']=store.get_meta(c,store.DISCOUNT_PREFIX+x['id'])
   if added_filter:items=[x for x in items if matches_created(x)]
   if direction:items=[x for x in items if x['direction']==direction]
   if q.get('receipts')=='1':
    ac=attachments.counts(c);shared_all=purchase_groups.by_register(c,lid)
    for x in items:x['att']=ac.get(x['id'],0)+(1 if x['id'] in shared_all and shared_all[x['id']].get('bill_id') else 0)
  import report_pdf
  opts={'summary':q.get('summary','1')!='0','vouchers':q.get('vouchers')=='1','signatures':brand.get('signatures',True) if q.get('signatures') is None else q.get('signatures')=='1',
        'mode':'summary' if q.get('mode')=='summary' else 'full','notes':str(q.get('notes') or '')[:600],'receipts':q.get('receipts')=='1','match':(q.get('q') or '').strip()[:100],'created_filter':added_filter,'direction_filter':direction}
  pdf=report_pdf.build(l,items,q.get('from') or None,q.get('to') or None,str(STATIC/'fonts'),brand=brand,options=opts)
  return pdf,('Diwan_Summary_' if opts['mode']=='summary' else 'Diwan_Statement_')+safe_name(l['name'])+'_'+datetime.date.today().isoformat()+('_filtered' if opts['match'] or added_filter or direction else '')+'.pdf','application/pdf'

 def build_bill_book(self,q):
  """Receipt-only export; no database or attachment mutations."""
  import bill_book
  if self.remote:raise store.Invalid('Print Bills is available on the host computer. Use Reports there.')
  lid=q.get('ledger','');ids=set(filter(None,(q.get('ids') or '').split(',')))
  dfrom,dto=q.get('from') or '',q.get('to') or ''
  for value in (dfrom,dto):
   if value:
    try:datetime.date.fromisoformat(value)
    except ValueError:raise store.Invalid('Choose valid dates for the bill book.')
  if dfrom and dto and dfrom>dto:raise store.Invalid('From date must be on or before To date.')
  if ids and q.get('book') in ('combined','handover'):
   raise store.Invalid('Use Print Bills for selected entries. Project Report + Bills supports the full register or a date range.')
  with connection() as c:
   # Snapshot all selection metadata together, then release SQLite before PDF work.
   c.execute('BEGIN')
   l=store.get_ledger(c,lid)
   if not l:raise KeyError('This register no longer exists.')
   allitems=rows(c,lid)
   for x in allitems:x['discount']=store.get_meta(c,store.DISCOUNT_PREFIX+x['id'])
   timeline=kb_schedule.get(c,lid) if l['type']=='plot' and q.get('book')=='handover' else {'milestones':[]}
   if ids-set(x['id'] for x in allitems):raise store.Invalid('Some selected entries no longer belong to this register. Refresh and select again.')
   matcher=store.search_matcher((q.get('q') or '').strip()[:100])
   items=[x for x in allitems if (not ids or x['id'] in ids) and (not dfrom or x['date']>=dfrom) and (not dto or x['date']<=dto) and matcher(x)]
   linked={x['id']:attachments.list_for(c,x['id']) for x in items}
   # Every item points at the same original; the Bill Book prints its pages once.
   shared=purchase_groups.by_register(c,lid)
   for x in items:
    s=shared.get(x['id'])
    if not s:continue
    a=attachments.get(c,s['bill_id']) if s.get('bill_id') else None
    if a and not a.get('deleted_at') and a['id'] not in {b['id'] for b in linked[x['id']]}:
     linked[x['id']]=linked[x['id']]+[attachments.public(a)]
   brand=store.get_meta(c,'branding',{}) or {}
   documents=project_file.list_documents(c,lid) if q.get('book')=='handover' else []
   all_document_count=len(documents)
   allowed_documents={d['id'] for d in documents}
   if q.get('document_ids') is not None:
    selected=set(filter(None,str(q['document_ids']).split(','))) if q['document_ids']!='none' else set()
    if selected-allowed_documents:raise store.Invalid('Some selected supporting documents no longer belong to this project. Refresh Project File.')
    documents=[d for d in documents if d['id'] in selected]
   if q.get('exclude_document_ids'):
    excluded=set(filter(None,q['exclude_document_ids'].split(',')))
    if excluded-allowed_documents:raise store.Invalid('Supporting document selection changed. Refresh Project File.')
    documents=[d for d in documents if d['id'] not in excluded]
   if q.get('receipts')=='1':
    ac=attachments.counts(c)
    for x in allitems:x['att']=ac.get(x['id'],0)
  prefix=[]
  if q.get('book') in ('combined','handover'):
   import report_pdf
   opts={'summary':True if q.get('book')=='handover' else q.get('summary','1')!='0','vouchers':q.get('vouchers')=='1',
         'signatures':brand.get('signatures',True),'notes':str(q.get('notes') or '')[:600],
         'match':(q.get('q') or '').strip()[:100],'receipts':q.get('receipts')=='1'}
   # Both reports use the complete ledger and its existing period/balance logic.
   for mode in ('summary','full'):
    # The handover overview is the sign-off page. Repeating signatures in the
    # statement can add a page with only duplicate signature lines.
    sign=opts['signatures'] and (mode=='summary' or q.get('book')!='handover')
    prefix.append(report_pdf.build(l,allitems,dfrom or None,dto or None,str(STATIC/'fonts'),brand=brand,
                                   options={**opts,'mode':mode,'signatures':sign}))
    if mode=='summary' and q.get('book')=='handover':
     prefix.append(project_file.monthly_pdf(l,allitems,dfrom,dto,opts['match'],str(STATIC/'fonts')))
     if timeline['milestones']:prefix.append(kb_schedule.timeline_pdf(l,timeline,str(STATIC/'fonts')))
  scope=(f"Period: {dfrom or 'start'} to {dto or 'latest'}" if dfrom or dto else 'Full register')
  if ids:scope+=f' · explicitly selected entries: {len(ids)}'
  if q.get('q'):scope+=' · search: '+str(q['q'])
  scope+=f' · {len(items)} ledger entries'
  with attachments.LOCK:
   try:
    if q.get('book')=='handover':
     refs=[a for aa in linked.values() for a in aa]+[d['attachment'] for d in documents]
     if len(refs)>bill_book.MAX_REFERENCES or sum(a['size'] for a in refs)>bill_book.MAX_SOURCE_BYTES:raise bill_book.BookLimitError('Final handover exceeds 1000 references or 256 MB of source files. Choose a smaller financial period or supporting-document selection.')
    data=bill_book.build(l,items,linked,prefix=prefix,scope=scope,fontdir=str(STATIC/'fonts'))
    if q.get('book')=='handover':
     document_entries,document_links=project_file.printable_entries(documents)
     data=bill_book.build(l,document_entries,document_links,prefix=[data],scope=f'Supporting documents: {len(documents)} selected · {all_document_count-len(documents)} deliberately excluded. Financial scope: {scope}',fontdir=str(STATIC/'fonts'),section='supporting')
   except bill_book.BookLimitError as e:raise store.Invalid(str(e))
  name=('Diwan_Project_Handover_' if q.get('book')=='handover' else 'Diwan_Project_Report_Bills_' if prefix else 'Diwan_Bills_')+safe_name(l['name'])+'_'+datetime.date.today().isoformat()+'.pdf'
  return data,name,'application/pdf'

 ATT_HDR={'Cross-Origin-Resource-Policy':'same-origin'}
 def serve_attachment(self,p,q):
  rest=unquote(p[len('/api/attachment/'):]);aid,_,sub=rest.partition('/')
  with connection() as c:a=attachments.get(c,aid,include_deleted=True)
  if not a:raise KeyError('This attachment no longer exists.')
  if sub=='thumb':
   t=attachments.thumbnail(a)
   if not t:return self.error('No preview',404)
   return self.send(200,t.read_bytes(),'image/jpeg',cache=True,headers=self.ATT_HDR)
  if sub:return False
  f=attachments.file_path(a['sha256'],a['ext'])
  if not f.exists():return self.error('This receipt file is missing from the Attachments folder.',404)
  hdr=dict(self.ATT_HDR)
  if a['mime'].startswith('image/'):hdr['Content-Security-Policy']="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"
  return self.send(200,f.read_bytes(),a['mime'],filename=a['name'],inline=q.get('download')!='1' and not a['mime'].startswith('application/vnd.openxmlformats-'),headers=hdr)
 def export_receipts(self,q):
  data,name=self.build_receipts(q);return self.send(200,data,'application/zip',name)
 def build_receipts(self,q):
  """ZIP of the receipts of one register (optionally a date range or chosen entries)."""
  import zipfile
  lid=q.get('ledger','');ids=set(filter(None,(q.get('ids') or '').split(',')))
  with connection() as c:
   l=store.get_ledger(c,lid)
   if not l:raise KeyError('This register no longer exists.')
   items=[x for x in rows(c,lid,{k:q[k] for k in('from','to') if q.get(k)}) if not ids or x['id'] in ids]
   att=[(x,a) for x in items for a in attachments.list_for(c,x['id'])]
   # One shared bill exported once per purchase group, never once per item.
   shared=purchase_groups.by_register(c,lid);seen={a['sha256'] for _,a in att};done=set()
   for x in items:
    s=shared.get(x['id'])
    if not s or s['id'] in done:continue
    done.add(s['id']);a=attachments.get(c,s['bill_id']) if s.get('bill_id') else None
    if a and not a.get('deleted_at') and a['sha256'] not in seen:
     att.append((x,a));seen.add(a['sha256'])
   # A fully unpaid supplier bill owns its receipt via `bill:<id>` until the first
   # real payment moves it onto an entry. That receipt is still evidence, so the
   # register export must include it (dedup by sha against the entries above).
    # Archive is a soft flag, not deletion: archived bills keep their receipt too.
   if not ids:
    where='ledger_id=?';params=[lid]
    if q.get('from'):where+=' AND invoice_date>=?';params.append(q['from'])
    if q.get('to'):where+=' AND invoice_date<=?';params.append(q['to'])
    for b in c.execute('SELECT id,invoice_date,reference,description,party FROM payable_bills WHERE '+where+
                       ' ORDER BY invoice_date,rowid',params):
     stub={'date':b['invoice_date'],'voucher':b['reference'] or '',
           'description':b['description'] or b['party'] or ''}
     for a in payables.bill_receipts(c,b['id']):
      if a['sha256'] in seen:continue
      seen.add(a['sha256']);att.append((stub,a))
  if not att:raise store.Invalid('There are no receipts attached in this selection.')
  out=WORK/f'receipts-{uuid.uuid4().hex}.zip';used=set()
  with zipfile.ZipFile(out,'w',zipfile.ZIP_STORED,allowZip64=True) as z:
   for x,a in att:
    f=attachments.file_path(a['sha256'],attachments.TYPES[a['mime']])
    if not f.exists():continue
    base=safe_name(f"{x['date']} {x['voucher'] or ''} {x['description'][:40]} - {Path(a['name']).stem}".replace('  ',' '))[:110]
    nm=base+attachments.TYPES[a['mime']];i=2
    while nm in used:nm=f'{base} ({i}){attachments.TYPES[a["mime"]]}';i+=1
    used.add(nm);z.write(f,nm)
  data=out.read_bytes();out.unlink(missing_ok=True)
  name='Diwan_Receipts_'+safe_name(l['name'])+'_'+datetime.date.today().isoformat()+'.zip'
  return data,name
 def receive_attachment(self):
  path,name=self.upload(attachments.MAX_BYTES)
  try:return path,name,attachments.validate(path,name)
  except Exception:
   shutil.rmtree(path.parent,ignore_errors=True);raise
 def info(self):
  s=load_settings();lanc=s.get('lan') or {}
  d={'version':VERSION,'remote':self.remote,'safe_mode':SAFE_MODE,'demo':DEMO,'demo_return':DEMO_RETURN if DEMO and not self.remote else '','db':str(DB) if not self.remote else '','folder':str(ROOT) if not self.remote else '',
     'lan_enabled':bool(lanc.get('enabled')),'platform':os.name}
  if not SAFE_MODE:
   try:
    c=connection()
    try:
     d['prefs']=prefs(c);d['counts']={'ledgers':c.execute('SELECT count(*) FROM ledgers').fetchone()[0],'deleted':len(store.deleted_items(c,99))}
    finally:c.close()
   except Exception as e:log(f'info: {e!r}')
  if not self.remote:
   st=BACKUP.status();en=[x for x in st['destinations'] if x['enabled']]
   oks=[x['last_ok'] for x in en if x['last_ok']]
   d['backup']={'enabled':bool(en) and (st['schedule']['every']!='off' or st['schedule']['on_exit']),'last_ok':max(oks) if oks else None,
                'last_error':next((f"{x['label']}: {x['last_error']}" for x in en if x['last_error']),None),'running':st['running'],
                'destinations':[{'label':x['label'],'kind':x['kind'],'last_ok':x['last_ok'],'error':x['last_error'],'cloud':x['cloud']} for x in en]}
   d['local']={'last_ledger':(s.get('ui') or {}).get('last_ledger')}
   d['change_recovery']=CHANGE_STATE or s.get('change_recovery',{})
   d['update']={'state':UPD['state'],'version':(UPD.get('release') or {}).get('version'),'install_mode':update_cfg().get('install_mode','prompt')} if UPD['state'] in('available','ready') else None
   r=read_update_result()
   if r:d['update_result']=r
  return d

 def backups_state(self,include_list=True):
  st=BACKUP.status()
  listing=backup.list_backups([(k,f) for k,f in BACKUP.folders()]+[('auto',str(BACKUPS)),('safety',str(SAFETY)),('recovery',str(RECOVERY))])[:80] if include_list else None
  return {**st,'change_recovery':CHANGE_STATE or load_settings().get('change_recovery',{}),'default_folder':str(BACKUPS),'safety_folder':str(SAFETY),'has_password':bool(load_settings().get('backup_password')),
          **({'backups':listing} if include_list else {})}

 def lan_state(self):
  l=load_settings().get('lan') or {};srv=LAN_SERVER.get('srv')
  url=f'http://{LAN_SERVER["ip"]}:{LAN_SERVER["port"]}' if srv else None
  qr=None
  if url:
   try:
    import segno;qr=segno.make(url,error='m').svg_inline(scale=4,border=2,dark='#1d1d1f',light='#ffffff')
   except Exception:qr=None
  ip=local_ip()
  devices=SYNC.public_devices();seen={d.get('id'):d.get('ip') for d in SYNC.devices()}
  for d in devices:   # the address of each phone's last sync is already saved by sync.py
   last=seen.get(d['id']);d['last_route']=('tailscale' if in_tailnet(last) else 'wifi') if last else None
  ts=bool(TS_SERVER.get('srv'))
  tailscale={'enabled':bool(l.get('tailscale')),'running':ts,'ip':TS_SERVER['ip'] if ts else None,'port':TS_SERVER['port'] if ts else None,
             'reason':TS_SERVER.get('reason'),'error':TS_SERVER.get('error'),'ip_changed':bool(l.get('tailscale_ip_changed_at')),'pair_tail':ts}
  return {'enabled':bool(l.get('enabled')),'running':bool(srv),'url':url,'qr':qr,'has_passcode':bool((l.get('pass') or {}).get('hash')),
          'sessions':GUARD.public_sessions(),'sync_devices':devices,'error':LAN_SERVER.get('error'),'network_ip':ip,'ip_changed':bool(srv and ip and ip!=LAN_SERVER['ip'] and ip!=LAN_SERVER.get('exit_node')),
          'tailscale':tailscale,'session_days':{'idle':GUARD.IDLE_DAYS,'max':GUARD.MAX_DAYS}}

 _SAFETY_BACKUPS_CACHE={'key':None,'at':0.0,'items':[]}
 @staticmethod
 def _cached_safety_update_backups():
  """Cache Safety folder scan so /api/updates polling never stalls on slow drives."""
  now=time.monotonic()
  try:mtime=SAFETY.stat().st_mtime_ns if SAFETY.is_dir() else 0
  except OSError:mtime=0
  key=(str(SAFETY),mtime)
  cache=Handler._SAFETY_BACKUPS_CACHE
  if cache['key']==key and now-cache['at']<30.0:
   return list(cache['items'])
  ups=[b for b in backup.list_backups([('safety',str(SAFETY))]) if 'update' in b['name'].lower() or 'upgrade' in b['name'].lower()][:5]
  cache.update(key=key,at=now,items=ups)
  return list(ups)

 def update_state(self):
  prev=INSTALL_DIR/'previous'
  pv=None
  if (prev/'KharchaBook.exe').exists():
   try:pv=(prev/'version.txt').read_text().strip() or 'previous version'
   except Exception:pv='previous version'
  ups=self._cached_safety_update_backups()
  cfg=update_cfg()
  needs=store.FIRST_APP_FOR_DATA[store.SCHEMA_VERSION]   # derived from the data format, not a fixed version
  incompatible=bool(pv and (not re.fullmatch(r'\d+\.\d+\.\d+',pv) or updates.vtuple(pv)[:3]<updates.vtuple(needs)[:3]))
  return {'version':VERSION,'previous':pv if pv and pv!=VERSION else None,
           'can_rollback':bool(FROZEN and os.name=='nt' and pv and pv!=VERSION and not incompatible),
           'rollback_incompatible':incompatible,'rollback_needs':needs,
          'install_dir':str(INSTALL_DIR),'pre_update_backups':ups,'config':{**{k:cfg[k] for k in('source','folder','url','channel','auto_check','auto_download','check_interval','install_mode')},'official':official_updates(cfg)},
          'status':{k:UPD[k] for k in('state','error','release','progress','checked_at')},'can_install':bool(FROZEN and os.name=='nt'),
          'schema':store.SCHEMA_VERSION}

 # ------------------------------------------------------------------ POST
 def privacy_post(self,p):
  """PIN lock and demo mode (privacy.py). Desktop only: the gate refuses these paths from phones."""
  if DEMO:
   if p=='/api/demo/end':
    self.send(200,{'ok':True});log('demo closed');threading.Timer(0.3,lambda:(close_window(),os._exit(0))).start();return
   return self.error('Not available in the demo.',403)
  if p=='/api/demo/end':return self.error('Not found',404)
  b=self.body()
  try:
   if p=='/api/privacy/pin':
    code=PRIVACY.set_pin(b.get('pin'),current=b.get('current'),reset_token=b.get('reset'))
    return self.send(200,{'ok':True,'recovery':code,**PRIVACY.status()})
   if p=='/api/privacy/remove':
    PRIVACY.remove_pin(b.get('pin'));return self.send(200,{'ok':True,**PRIVACY.status()})
   if p=='/api/privacy/lock':
    PRIVACY.lock();return self.send(200,{'ok':True,**PRIVACY.status()})
   if p=='/api/privacy/unlock':
    if not PRIVACY.unlock(b.get('pin')):return self.error('That PIN is not right.',400,wait=PRIVACY.wait_seconds())
    stop_demo_later();return self.send(200,{'ok':True,**PRIVACY.status()})
   if p=='/api/privacy/recover':
    tok=PRIVACY.recover_with_code(b.get('code'));stop_demo_later()
    return self.send(200,{'ok':True,'reset':tok,**PRIVACY.status()})
   if p=='/api/privacy/hello':
    tok=PRIVACY.recover_with_hello();stop_demo_later()
    return self.send(200,{'ok':True,'reset':tok,**PRIVACY.status()})
   if p=='/api/privacy/demo':
    url=start_demo();return self.send(200,{'ok':True,'url':url,**PRIVACY.status()})
   if p=='/api/privacy/hide':
    PRIVACY.hide_amounts();return self.send(200,{'ok':True,**PRIVACY.status()})
   if p=='/api/privacy/show':
    if not PRIVACY.show_amounts(b.get('pin')):return self.error('That PIN is not right.',400,wait=PRIVACY.wait_seconds())
    return self.send(200,{'ok':True,**PRIVACY.status()})
   if p=='/api/privacy/hide-on-open':
    PRIVACY.set_hide_on_open(bool(b.get('on')));return self.send(200,{'ok':True,**PRIVACY.status()})
  except privacy.Invalid as e:return self.error(str(e),400,wait=PRIVACY.wait_seconds())
  return self.error('Not found',404)
 def POST_routes(self,p,q):
  if p=='/__quit':
   if self.remote or self.headers.get('X-KB-Token')!=TOKEN:return self.error('Forbidden',403)
   self.send(200,{'ok':True});log('quit requested');threading.Timer(0.3,lambda:(close_window(),os._exit(0))).start();return
  if p.startswith('/api/privacy/') or p=='/api/demo/end':return self.privacy_post(p)
  if p=='/api/sync':            # Android companion: every body is sealed with a per-device key (see sync.py)
   lan_cfg=load_settings().get('lan') or {}
   if not lan_cfg.get('enabled'):return self.error('disabled',403)
   tail=getattr(self.server,'sync_only',False)
   # Not 'disabled': the phone treats disabled as a stop, but any other error lets it fall back to its Wi-Fi address.
   if tail and not lan_cfg.get('tailscale'):return self.reject_request('tailscale_off',503)
   d=self.body(3_000_000)
   if tail and isinstance(d,dict) and 'pin' in d:return self.error('pin_lan_only',403)   # PIN pairing stays on the same Wi-Fi
   code,out=SYNC.handle(d,self.client_address[0])
   if code==200 and isinstance(d,dict) and d.get('pair') and 'pin' not in d:qr_paired()
   return self.send(code,out)
  if p=='/api/login':
   d=self.body();tok,err=GUARD.login(self.client_address[0],d.get('passcode'),d.get('device'))
   if err:return self.error(err,401)
   return self.send(200,{'ok':True},headers={'Set-Cookie':f'kb_session={tok}; HttpOnly; SameSite=Strict; Path=/; Max-Age={GUARD.MAX_DAYS*86400}'})
  if p=='/api/logout':
   s=GUARD.session(self.cookie('kb_session'))
   if s:GUARD.revoke(s['id'])
   return self.send(200,{'ok':True},headers={'Set-Cookie':'kb_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'})
  if p=='/api/client-error':
   d=self.body(20000);log('client: '+str(d.get('message',''))[:500]);return self.send(200,{'ok':True})
  if p=='/api/ledgers':
   with connection() as c:lid=store.add_ledger(c,self.body(),self.source())
   return self.send(201,{'id':lid})
  if p=='/api/expenses':
   d=self.body()
   with connection() as c:
    construction=d.get('construction')
    if construction is not None:
     if self.remote or not isinstance(construction,dict) or construction.get('kind') not in ('order','direct','labour','transport','service'):
      raise store.Invalid('Invalid construction expense.')
     c.execute('BEGIN IMMEDIATE')
     replay=construction_stock.expense_replay(c,str(construction.get('operation','')))
     if replay:
      if replay['request']!={k:v for k,v in d.items() if k!='reviewed_duplicates'}:
       raise store.Invalid('This construction expense was already saved with different details.')
      return self.send(200,{'id':replay['id'],'success':True})
    review=self.review_manual_expenses(c,d,[d])
    if review:
     out=review
    else:
     party_id=None if self.remote else (d.get('party_id') or None)
     account_id=None if self.remote else (d.get('account_id') or None)
     if party_id and not accounting.get_party(c,party_id):raise store.Invalid('Choose a valid party.')
     paid_from=(d.get('paid_from') or None) if not self.remote else None
     if paid_from:accounting._paid_account(c,paid_from)
     if account_id:
      account=accounting.get_account(c,account_id)
      if not account or account['grouping'] or not account['active']:raise store.Invalid('Choose an active posting account.')
     eid=store.add_expense(c,d,self.source())
     if construction is not None:
      construction_stock.record(c,d['ledger_id'],{**construction,'expense_id':eid,'date':d['date']},self.source())
      construction_stock.save_expense_replay(c,construction['operation'],eid,
                                            {k:v for k,v in d.items() if k!='reviewed_duplicates'})
     if paid_from:accounting.set_paid_from(c,[eid],paid_from,self.source())
     if party_id and (d.get('supplier') or {}).get('name'):
      linked,state=accounting.party_from_text(c,d['supplier']['name'],create_proposal=False)
      if state=='reviewed' and linked and linked!=party_id:raise store.Invalid('This name is already linked to another party. Change the link in Accounts › Party Master first.')
      accounting.link_party(c,{'source_value':d['supplier']['name'],'party_id':party_id},self.source())
     if account_id:
      register=store.get_ledger(c,d.get('ledger_id'))
      accounting.review_mapping(c,{'source_kind':'category','scope':register['type'] if register else 'general',
        'source_value':json.dumps([d.get('category') or '',d.get('subcategory') or '',bool(d.get('plot_acquisition'))],ensure_ascii=False),
        'account_id':account_id},self.source())
     elif not self.remote and d.get('suggested_account_id'):
      accounting.accept_expense_head(c,store.get_expense(c,eid),d['suggested_account_id'],self.source())
     sim=store.similar_expense(c,eid)
     out={'id':eid,'success':True,**({'similar':sim} if sim else {})}
   return self.send(200,out)
  if p=='/api/project-file/upload':
   path,name=self.upload(attachments.MAX_BYTES)
   try:
    with connection() as c:
     c.execute('BEGIN IMMEDIATE');doc=project_file.add(c,q.get('ledger'),path,name,q,self.source())
   finally:shutil.rmtree(path.parent,ignore_errors=True)
   return self.send(201,doc)
  if p=='/api/project-file/from-receipt':
   d=self.body()
   with connection() as c:
    c.execute('BEGIN IMMEDIATE');doc=project_file.from_receipt(c,d.get('ledger_id'),d.get('attachment_id'),d,self.source())
   return self.send(201,doc)
  if p=='/api/expenses/delete-preview':
   d=self.body()
   with connection() as c:
    c.execute('BEGIN');preview=store.delete_selection(c,d.get('ledger_id'),d.get('ids'))
   tok=pend('bulk-delete',preview=preview)
   return self.send(200,{'token':tok,**preview})
  if p=='/api/expenses/delete-selected':return self.delete_selected(self.body())
  if p=='/api/expenses/batch':
   d=self.body();lines=d.get('lines') or []
   if not lines:raise store.Invalid('Add at least one line.')
   if len(lines)>500:raise store.Invalid('Too many lines (500 max).')
   group_id=(d.get('group') or {}).get('id') if isinstance(d.get('group'),dict) else None
   request_sig=purchase_groups.request_signature(d) if group_id else None
   out=None
   if group_id:
    with connection() as c:
     old=purchase_groups.get(c,group_id)
     if old and old.get('status')=='active' and old.get('expense_ids'):
      if old.get('request_sig')!=request_sig:
       raise store.Invalid('This voucher was already saved with different details. Refresh and start a new voucher.')
      out={'ids':list(old['expense_ids']),'batch':old.get('batch'),'group':old,'replayed':True}
    if out is not None:return self.send(200,out)
   batch='voucher-'+uuid.uuid4().hex[:10];ids=[]
   payloads=[{**ln,'ledger_id':d.get('ledger_id'),'date':d.get('date'),'voucher':d.get('voucher','')} for ln in lines]
   with connection() as c:
    review=self.review_manual_expenses(c,d,payloads,batch=True)
    if review:
     out=review
    else:
     for i,ln in enumerate(payloads,1):
      try:ids.append(store.add_expense(c,ln,self.source(),batch=batch))
      except store.Invalid as e:raise store.Invalid(f'Line {i}: {e}')
     group=None
     if group_id:
      group=purchase_groups.create(c,{'id':group_id,'ledger_id':d.get('ledger_id'),'date':d.get('date'),
                                      'voucher':d.get('voucher',''),'expense_ids':ids,'batch':batch,'request_sig':request_sig},self.source())['group']
     out={'ids':ids,'batch':batch,'group':group}
   return self.send(200,out)
  m=re.fullmatch(r'/api/history/(\d+)/restore',p)
  if m:
   with connection() as c:r=store.restore_history(c,int(m.group(1)),self.source())
   return self.send(200,r)
  m=re.fullmatch(r'/api/batch/([\w-]+)/undo',p)
  if m:
   if self.remote:   # a phone may undo only its own entry batches, never an import, merge or register change
    with connection() as c:rows=c.execute("SELECT DISTINCT entity,ifnull(source,'') FROM history WHERE batch=?",(m.group(1),)).fetchall()
    if not rows or any(e not in ('expense','batch') or s!=self.source() for e,s in rows):raise store.Invalid('Undo this on the main computer.')
   if PROTECT_CHANGES and not SAFE_MODE:safety_backup('batch-undo')   # an undo can remove many entries at once
   with connection() as c:
    c.execute('BEGIN IMMEDIATE');n=store.undo_batch(c,m.group(1),self.source())
    purchase_groups.undo_batch(c,m.group(1),self.source())
   return self.send(200,{'removed':n})
  if p=='/api/sample/load':
   with connection() as c:store.load_sample(c)
   return self.send(200,{'ok':True})
  if p=='/api/sample/remove':
   with connection() as c:n=store.remove_samples(c)
   return self.send(200,{'removed':n})
  if p=='/api/sample/keep':
   with connection() as c:store.keep_samples(c)
   return self.send(200,{'ok':True})
  # --- backup & restore
  if p=='/api/backup/now':
   d=self.body()
   if d.get('wait'):
    flush_change_recovery();r=BACKUP.run('manual',force=True,only=d.get('only'))
    if not r:return self.error('No backup destination is turned on. Turn one on below.')
    if r.get('busy'):return self.error(r['error'])
    return self.send(200 if r.get('ok') else 400,{**r,'status':BACKUP.status()} if r.get('ok') else {'error':r.get('error') or 'Backup failed.','results':r.get('results'),'status':BACKUP.status()})
   if not any(x['enabled'] for x in BACKUP.config()['destinations']):return self.error('No backup destination is turned on. Turn one on below.')
   flush_change_recovery();started=BACKUP.run_async('manual',True,d.get('only'))
   return self.send(200,{'started':started,'running':True})
  if p=='/api/backup/password':
   d=self.body();pw=d.get('password')
   if pw:
    if len(pw)<6:raise store.Invalid('Use a password of at least 6 characters.')
    update_settings(lambda s:s.update(backup_password=protect(pw)))
   else:
    cfg=BACKUP.config()
    for x in cfg['destinations']:x['encrypt']=False
    update_settings(lambda s:(s.pop('backup_password',None),s.update(backup=cfg)))
   return self.send(200,self.backups_state())
  if p=='/api/backup/save':
   flush_change_recovery()
   d=self.body();folder=d.get('folder') or str(downloads_dir())
   ok,folder=backup.check_folder(folder)
   if not ok:raise store.Invalid(folder)
   out=backup.unique(Path(folder)/backup.backup_name('Diwan-e-Hisaab Transfer ' if d.get('transfer') else 'Diwan-e-Hisaab Backup '))
   reason='transfer' if d.get('transfer') else 'manual'
   if d.get('password'):
    tmp=WORK/f'plain-{uuid.uuid4().hex}.kbackup'
    try:
     m=backup.make_backup(DB,tmp,VERSION,reason);backup.encrypt_backup(tmp,out,d['password'],{'app_version':VERSION,'reason':reason,'computer':socket.gethostname()})
    finally:tmp.unlink(missing_ok=True)
   else:m=backup.make_backup(DB,out,VERSION,reason)
   return self.send(200,{'path':str(out),'name':out.name,'counts':m['counts'],'encrypted':bool(d.get('password'))})
  if p=='/api/backup/verify':
   # Non-destructive test restore: unpack, decrypt (saved password), check every fingerprint and the
   # database in a private temporary folder, then throw it away. The live data is never touched.
   d=self.body();path=Path(d.get('path',''))
   if not path.is_file():raise store.Invalid('That backup file can’t be found.')
   td=Path(tempfile.mkdtemp(dir=WORK))
   try:
    try:_,info=backup.inspect(path,td,VERSION,d.get('password') or backup_password(),object_root=RECOVERY/'Attachment Objects')
    except backup.PasswordRequired as e:return self.send(200,{'ok':False,'needs_password':True,'error':str(e)})
    except backup.BackupError as e:return self.send(200,{'ok':False,'error':str(e)})
    return self.send(200,{'ok':True,'counts':info.get('counts'),'attachments':(info.get('attachments') or {}).get('count',0),'created_at':info.get('created_at'),'app_version':info.get('app_version'),'encrypted':bool(backup.read_manifest(path) and (backup.read_manifest(path) or {}).get('encrypted'))})
   finally:shutil.rmtree(td,ignore_errors=True)
  if p=='/api/restore/inspect':
   path,name=self.upload()
   try:return self.send(200,inspect_backup_file(path,name))
   except Exception:shutil.rmtree(path.parent,ignore_errors=True);raise
  if p=='/api/restore/inspect-path':
   d=self.body();path=Path(d.get('path',''))
   if not path.is_file():raise store.Invalid('That backup file can’t be found.')
   return self.send(200,inspect_backup_file(path,path.name))
  if p=='/api/restore/unlock':
   d=self.body();pd=pending(d.get('token'),'locked')
   return self.send(200,inspect_backup_file(Path(pd['path']),pd['name'],d.get('password') or ''))
  if p=='/api/restore/apply':return self.restore_apply(self.body())
  if p=='/api/restore/undo':
   d=self.body();path=Path(d.get('path',''))
   if not path.is_file() or SAFETY.resolve() not in path.resolve().parents:raise store.Invalid('That safety copy can’t be found.')
   dd=Path(tempfile.mkdtemp(dir=WORK));dbp,_=backup.inspect(path,dd,VERSION)
   inc=store.connect(dbp)
   try:backup.import_attachment_files(inc,backup.staged_attachments(dd),ATTACH,lenient=True)
   finally:inc.close()
   flush_change_recovery();backup.replace_database(DB,dbp);SYNC.bump_epoch('restore-undo')
   with connection() as c:
    store.protect_history(c)
    backup.drop_rows_without_files(c,ATTACH)
    store.hist(c,'restore','backup',None,None,'Undo: data put back as it was before the restore',source='desktop')
   return self.send(200,{'ok':True})
  # --- Excel import
  if p=='/api/import/inspect':
   path,name=self.upload()
   try:
    tbl,sheets=importer.read_table(path,name)
    if not tbl:raise store.Invalid('This file is empty.')
   except Exception:shutil.rmtree(path.parent,ignore_errors=True);raise
   det=importer.detect(tbl)
   tok=pend('import',dir=str(path.parent),path=str(path),rows=tbl,name=name,sheets=sheets)
   return self.send(200,{'token':tok,'detected':det,'sheets':sheets,'rows':len(tbl),'name':name,'sheet':getattr(tbl,'sheet','CSV'),'preview_rows':[[str(v) if v is not None else '' for v in r[:12]] for r in tbl[max(0,det['header_row']):max(0,det['header_row'])+6]]})
  if p=='/api/import/sheet':
   d=self.body();pd=pending(d.get('token'),'import')
   tbl,sheets=importer.read_table(pd['path'],pd['name'],d.get('sheet'))
   pd.update(rows=tbl,sheets=sheets);pd.pop('preview',None)
   det=importer.detect(tbl)
   return self.send(200,{'detected':det,'sheet':getattr(tbl,'sheet','CSV'),'rows':len(tbl),'preview_rows':[[str(v) if v is not None else '' for v in r[:12]] for r in tbl[:6]]})
  if p=='/api/import/preview':
   d=self.body();pd=pending(d.get('token'),'import')
   items,opening=self.parse_import(pd,d)
   preview_id=secrets.token_urlsafe(18)
   pd['preview']={'id':preview_id,'config':self.import_config(d),'opening':opening,'items':{i['row']:i for i in items}}
   return self.send(200,{'items':items,'opening':opening,'preview_id':preview_id,'counts':{s:sum(1 for i in items if i['status']==s) for s in('new','possible','duplicate','error')}})
  if p=='/api/import/apply':return self.import_apply(self.body())
  # --- settings helpers (desktop only)
  if p=='/api/purchase-group/from-existing':
   d=self.body()
   with connection() as c:r=purchase_groups.group_existing(c,d,self.source())
   return self.send(200,r)
  add_group=re.fullmatch(r'/api/purchase-group/([^/]+)/add-existing',p)
  if add_group:
   d=self.body()
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')   # same lock as the phone route: no lost update when both add at once
    r=purchase_groups.add_existing_member(c,unquote(add_group[1]),d,self.source())
   return self.send(200,r)
  reuse_group=re.fullmatch(r'/api/purchase-group/([^/]+)/reuse-bill',p)
  if reuse_group:
   d=self.body()
   with connection() as c:
    a=purchase_groups.reuse_bill(c,unquote(reuse_group[1]),d.get('attachment_id'),self.source())
   return self.send(200,a)
  ungroup_group=re.fullmatch(r'/api/purchase-group/([^/]+)/ungroup',p)
  if ungroup_group:
   with connection() as c:r=purchase_groups.ungroup(c,unquote(ungroup_group[1]),self.source())
   return self.send(200,r)
  group_bill=re.fullmatch(r'/api/purchase-group/([^/]+)/bill',p)
  if group_bill:
   gid=unquote(group_bill[1]);aid=self.headers.get('X-Attachment-Id') or None
   path,name,info=self.receive_attachment()
   try:
    with connection() as c:
     purchase_groups.active(c,gid)
     current=purchase_groups.bill(c,gid)
     if current and attachments.sha256_file(path)==current['sha256']:
      code,payload=200,{**attachments.public(current),'group_id':gid,'replayed':True}
     else:
      a=purchase_groups.add_bill(c,gid,path,name,self.source(),info=info,aid=aid)
      code,payload=201,{**a,'group_id':gid}
   finally:shutil.rmtree(path.parent,ignore_errors=True)
   return self.send(code,payload)
  bill_att=re.fullmatch(r'/api/payables/([^/]+)/attachment',p)
  if bill_att:
   bid=unquote(bill_att[1])
   path,name,info=self.receive_attachment()
   try:
    with connection() as c:
     bill=payables.get_bill_any(c,bid)
     sha=attachments.sha256_file(path)
     saved=payables.bill_receipts(c,bid)
     same=next((x for x in saved if x['sha256']==sha),None)
     if same:
      code,payload=200,{**same,'replayed':True}
     else:
      code,payload=201,payables.add_bill_receipt(c,bill['ledger_id'],bid,path,name,self.source(),info=info)
   finally:shutil.rmtree(path.parent,ignore_errors=True)
   return self.send(code,payload)
  if p.startswith('/api/expense/') and p.endswith('/attachments'):
   eid=unquote(p[len('/api/expense/'):-len('/attachments')])
   path,name,info=self.receive_attachment()
   try:
    with connection() as c:a=attachments.add(c,eid,path,name,self.source(),info=info)
   finally:shutil.rmtree(path.parent,ignore_errors=True)
   return self.send(201,a)
  if p.startswith('/api/attachment/') and p.endswith('/replace'):
   aid=unquote(p[len('/api/attachment/'):-len('/replace')])
   path,name,info=self.receive_attachment()
   try:
    with connection() as c:
     old_=attachments.get(c,aid)
     if not old_:raise KeyError('This attachment was already removed.')
     group=str(old_['expense_id']).startswith(purchase_groups.OWNER)
     bill=str(old_['expense_id']).startswith(payables.OWNER)
     if group:
      a=purchase_groups.add_bill(c,old_['expense_id'][len(purchase_groups.OWNER):],path,name,self.source(),info=info,replace=True)
     elif bill:
      bid=old_['expense_id'][len(payables.OWNER):]
      b='replace-'+uuid.uuid4().hex[:8]
      a=payables.add_bill_receipt(c,payables.get_bill_any(c,bid)['ledger_id'],bid,path,name,self.source(),info=info,batch=b)
      payables.remove_bill_receipt(c,aid,self.source(),batch=b)
     else:
      b='replace-'+uuid.uuid4().hex[:8]
      a=attachments.add(c,old_['expense_id'],path,name,self.source(),batch=b,info=info);attachments.remove(c,aid,self.source(),batch=b)
   finally:shutil.rmtree(path.parent,ignore_errors=True)
   return self.send(201,{**a,'group_id':old_['expense_id'][len(purchase_groups.OWNER):] if group else None,
                            'bill_id':old_['expense_id'][len(payables.OWNER):] if bill else None})
  if p.startswith('/api/attachment/') and p.endswith('/save'):
   if self.remote:return self.error('Use Download on this device.',403)
   aid=unquote(p[len('/api/attachment/'):-len('/save')])
   with connection() as c:a=attachments.get(c,aid,include_deleted=True)
   if not a:raise KeyError('This attachment no longer exists.')
   f=attachments.file_path(a['sha256'],a['ext'])
   if not f.exists():raise store.Invalid('This receipt file is missing from the Attachments folder.')
   out=backup.unique(downloads_dir()/attachments.clean_name(a['name'],a['ext']));shutil.copyfile(f,out)
   return self.send(200,{'path':str(out),'name':out.name,'folder':str(out.parent)})
  if p=='/api/attachments/forget':
   d=self.body()
   with connection() as c:n=attachments.forget_broken(c,set(d.get('ids') or []),self.source())
   return self.send(200,{'removed':n})
  if p in('/api/funds','/api/project-estimate','/api/monthly-reminder'):
   d=self.body()
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if p=='/api/funds':r=money.save_fund(c,q.get('ledger',''),d.get('op'),d.get('item'),self.source())
    elif p=='/api/project-estimate':r=money.set_estimate(c,q.get('ledger',''),d.get('amount'),self.source())
    else:r=money.add_reminder(c,d.get('candidate'),self.source())
   return self.send(200,r)
  if p in('/api/tidy/heads','/api/tidy/dismiss'):
   d=self.body()
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    r=tidy.apply_heads(c,d.get('changes'),self.source()) if p=='/api/tidy/heads' else (tidy.dismiss_many(c,d.get('keys')) if isinstance(d.get('keys'),list) else tidy.dismiss(c,d.get('key')))
   return self.send(200,r)
  if p=='/api/receipts/read':   # smart entry help: suggestions from a receipt photo; nothing is saved
   path,name=self.upload(attachments.MAX_BYTES)
   try:
    try:return self.send(200,receipt_reader.read(path,WORK))
    except receipt_reader.ReceiptError as e:return self.error(str(e))
   finally:shutil.rmtree(path.parent,ignore_errors=True)
  if p=='/api/receipts/save':
   if self.remote:return self.error('Use Download on this device.',403)
   d=self.body();q2={k:str(v) for k,v in d.items() if v not in(None,'')}
   data,name=self.build_receipts(q2)
   out=backup.unique(downloads_dir()/name);out.write_bytes(data)
   return self.send(200,{'path':str(out),'name':out.name,'folder':str(out.parent)})
  if p=='/api/export/save':
   d=self.body();kind=d.get('kind')
   if kind not in('xlsx','pdf'):raise store.Invalid('Unknown export.')
   data,name,_=self.build_export(kind,{k:str(v) for k,v in d.items() if v not in(None,'')})
   out=backup.unique(downloads_dir()/name);out.write_bytes(data)
   return self.send(200,{'path':str(out),'name':out.name,'folder':str(out.parent)})
  if p=='/api/reveal':
   d=self.body();path=Path(d.get('path',''))
   if not path.exists():raise store.Invalid('That file can’t be found any more.')
   reveal(path);return self.send(200,{'ok':True})
  if p=='/api/pick-folder':
   return self.send(200,{'path':pick_folder(self.body().get('title') or 'Choose a folder')})
  if p=='/api/lan/enable':
   d=self.body();cfg=load_settings().get('lan') or {}
   if d.get('passcode') or not (cfg.get('pass') or {}).get('hash'):
    err=GUARD.set_passcode(d.get('passcode'))
    if err:raise store.Invalid(err)
   update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
   start_lan();return self.send(200,self.lan_state())
  if p=='/api/lan/disable':
   update_settings(lambda s:s.setdefault('lan',{}).update(enabled=False));stop_lan();GUARD.revoke(None)
   return self.send(200,self.lan_state())
  if p=='/api/lan/tailscale/enable':
   if not (load_settings().get('lan') or {}).get('enabled'):raise store.Invalid('Turn on Phone Access first.')
   update_settings(lambda s:s.setdefault('lan',{}).update(tailscale=True))
   start_tailnet();return self.send(200,self.lan_state())
  if p=='/api/lan/tailscale/disable':   # phones stay paired and keep syncing on Wi-Fi
   update_settings(lambda s:s.setdefault('lan',{}).update(tailscale=False))
   stop_tailnet();return self.send(200,self.lan_state())
  if p=='/api/lan/passcode':
   err=GUARD.set_passcode(self.body().get('passcode'))
   if err:raise store.Invalid(err)
   return self.send(200,self.lan_state())
  if p=='/api/lan/sync/pair':
   if not LAN_SERVER.get('srv'):raise store.Invalid('Turn on phone access first.')
   k=SYNC.pair_start();tail=tail_address();text=pair_code(k,LAN_SERVER['ip'],LAN_SERVER['port'],tail)
   PAIR_TAIL.update(id=k['id'],ip=TS_SERVER.get('ip') if tail else None)
   qr=None
   try:
    import segno
    image=io.BytesIO()
    segno.make_qr(text,error='m').save(image,kind='png',scale=8,border=4,dark='#000000',light='#ffffff')
    qr='data:image/png;base64,'+base64.b64encode(image.getvalue()).decode('ascii')
   except Exception:pass
   return self.send(200,{'id':k['id'],'qr':qr,'text':text,'expires_in':k['expires_in'],'tailscale':bool(tail)})
  if p=='/api/lan/sync/pin':
   if not LAN_SERVER.get('srv'):raise store.Invalid('Turn on phone access first.')
   if not LAN_SERVER.get('discovery') and LAN_SERVER['port'] not in (8765,8766,8767):raise store.Invalid('PIN discovery could not start. Try scanning the QR code.')
   try:return self.send(200,SYNC.pin_start(self.body().get('id')))
   except sync.SyncError as e:return self.error(str(e),e.http)
  if p=='/api/lan/sync/pin-status':return self.send(200,SYNC.pin_status(self.body().get('id')))
  if p=='/api/lan/sync/pin-decide':
   d=self.body()
   try:SYNC.pin_decide(d.get('id'),d.get('approve') is True)
   except sync.SyncError as e:return self.error(str(e),e.http)
   return self.send(200,{'ok':True})
  if p=='/api/lan/sync/cancel':SYNC.pair_cancel(self.body().get('id'));return self.send(200,{'ok':True})
  if p=='/api/lan/sync/register-edit':
   if self.remote:return self.send(403,{'error':'Change phone permissions on Windows.'})
   d=self.body()
   if type(d.get('allowed')) is not bool:raise store.Invalid('Choose Allow or Disable.')
   SYNC.set_register_edit_permission(str(d.get('id') or ''),d['allowed'])
   return self.send(200,self.lan_state())
  if p=='/api/lan/sync/revoke':
   SYNC.revoke(str(self.body().get('id') or ''));return self.send(200,self.lan_state())
  if p=='/api/lan/revoke':
   GUARD.revoke(self.body().get('id') or None);return self.send(200,self.lan_state())
  if p=='/api/branding/set':return self.branding_set(self.body(3_000_000))
  if p=='/api/rollback':return self.rollback()
  # --- categories (management is desktop-only; entry from phones uses the same rules)
  if p=='/api/categories/manage/add':
   d=self.body()
   with connection() as c:r=store.add_category(c,d.get('scope'),d.get('name'),d.get('parent_id'))
   return self.send(200,r)
  if p=='/api/categories/manage/reorder':
   d=self.body()
   with connection() as c:store.reorder_categories(c,d.get('scope'),d.get('ids') or [])
   return self.send(200,{'ok':True})
  if p=='/api/payables/convert-paid':   # 2.9.2: a saved Paid entry becomes Unpaid (udhaar) or Part payment (payables.convert_paid)
   data=self.body(40_000)
   with connection() as c:
    c.execute('BEGIN IMMEDIATE');result=payables.convert_paid(c,q.get('ledger',''),data,self.source())
   return self.send(200,result)
  if p=='/api/expense/toggle-unpaid':   # simple paid/unpaid marker: entry stays in register, only the chip changes
   data=self.body(1000)
   with connection() as c:
    c.execute('BEGIN IMMEDIATE');result=store.toggle_unpaid(c,str(data.get('expense_id') or ''),self.source())
   return self.send(200,result)
  if p in ('/api/payables','/api/payables/settle','/api/payables/edit','/api/payables/archive','/api/payables/unlink'):
   data=self.body(40_000)
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if p=='/api/payables':
     result=payables.create(c,q.get('ledger',''),data,self.source())
     details=data.get('construction')
     if details is not None:
      if self.remote or not isinstance(details,dict) or details.get('kind') not in ('order','direct','labour','transport','service'):
       raise store.Invalid('Invalid construction purchase.')
      construction_stock.record(c,q.get('ledger',''),{**details,'bill_id':result['bill_id'],'date':data['invoice_date']},self.source())
    elif p=='/api/payables/settle':
     def review(details):
      return self.review_manual_expenses(c,{**data,'review_duplicates':True},[details])
     result=payables.settle(c,q.get('ledger',''),data,review,self.source())
    else:
     result=payables.correct(c,q.get('ledger',''),p.rsplit('/',1)[1],data,self.source())
   return self.send(200,result)
  if p in ('/api/credits','/api/credits/reverse','/api/credits/archive'):
   data=self.body(40_000)
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if p=='/api/credits':
     result=credits.create(c,q.get('ledger',''),data,self.source())
    else:
     result=credits.correct(c,q.get('ledger',''),p.rsplit('/',1)[1],data,self.source())
   return self.send(200,result)
  if p in ('/api/cashbank/accounts','/api/cashbank/transfers','/api/cashbank/transfers/reverse','/api/cashbank/transfers/archive'):
   data=self.body(40_000)
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if p=='/api/cashbank/accounts':
     result=cashbank.create_account(c,q.get('ledger',''),data,self.source())
    elif p=='/api/cashbank/transfers':
     result=cashbank.create(c,q.get('ledger',''),data,self.source())
    else:
     result=cashbank.correct(c,q.get('ledger',''),p.rsplit('/',1)[1],data,self.source())
   return self.send(200,result)
  if p.startswith('/api/bankrecon/import/'):
   # Bank statement CSV/Excel import (evidence only): preview + mapping + confirm, duplicate-safe, no auto-posting.
   if p=='/api/bankrecon/import/inspect':
    pathf,name=self.upload()
    tbl,sheets=importer.read_table(pathf,name)
    if not tbl:raise store.Invalid('This file is empty.')
    det=bankrecon.detect_statement_mapping(tbl)
    tok=pend('bankrecon_import',dir=str(pathf.parent),path=str(pathf),rows=tbl,name=name,sheets=sheets)
    return self.send(200,{'token':tok,'detected':det,'sheets':sheets,'rows':len(tbl),'name':name,
     'sheet':getattr(tbl,'sheet','CSV'),
     'preview_rows':[[str(v) if v is not None else '' for v in r[:12]] for r in tbl[max(0,det['header_row']):max(0,det['header_row'])+6]]})
   if p=='/api/bankrecon/import/sheet':
    d=self.body();pd=pending(d.get('token'),'bankrecon_import')
    tbl,sheets=importer.read_table(pd['path'],pd['name'],d.get('sheet'))
    pd.update(rows=tbl,sheets=sheets);pd.pop('preview',None)
    det=bankrecon.detect_statement_mapping(tbl)
    return self.send(200,{'detected':det,'sheet':getattr(tbl,'sheet','CSV'),'rows':len(tbl),
     'preview_rows':[[str(v) if v is not None else '' for v in r[:12]] for r in tbl[:6]]})
   if p=='/api/bankrecon/import/preview':
    d=self.body();pd=pending(d.get('token'),'bankrecon_import')
    hdr=int(d.get('header_row',-1));mapping={k:int(v) for k,v in (d.get('mapping') or {}).items() if v not in(None,'',-1)}
    date_order=d.get('date_order') or 'auto'
    with connection() as c:
     result=bankrecon.statement_import_preview(c,q.get('ledger',''),d.get('account_id') or '',pd['rows'],hdr,mapping,date_order)
    preview_id=secrets.token_urlsafe(18)
    pd['preview']={'id':preview_id,'ledger_id':q.get('ledger',''),'account_id':d.get('account_id') or '',
     'header_row':hdr,'mapping':mapping,'date_order':date_order,'items':{i['row']:i for i in result['items']}}
    return self.send(200,{**result,'preview_id':preview_id})
   if p=='/api/bankrecon/import/apply':
    d=self.body(40_000);pd=pending(d.get('token'),'bankrecon_import')
    preview=pd.get('preview') or {}
    if not d.get('preview_id') or d['preview_id']!=preview.get('id'):
     raise store.Invalid('Preview changed or expired. Refresh the preview and review the rows again.')
    if preview.get('ledger_id')!=q.get('ledger','') or preview.get('account_id')!=(d.get('account_id') or ''):
     raise store.Invalid('Preview changed or expired. Refresh the preview and review the rows again.')
    want=[int(x) for x in d.get('rows') or []]
    reviewed=set(int(x) for x in d.get('reviewed_rows') or [])
    if not want: raise store.Invalid('Select statement lines to import.')
    with connection() as c:
     c.execute('BEGIN IMMEDIATE')
     items = bankrecon.parse_statement_rows(pd['rows'],preview['header_row'],preview['mapping'],preview.get('date_order') or 'auto')
     existing = bankrecon.existing_statement_lines(c,q.get('ledger',''),preview.get('account_id') or '')
     bankrecon.mark_statement_duplicates(items, existing)
     result=bankrecon.statement_import_apply(c,q.get('ledger',''),d,items,set(want),reviewed,self.source())
    return self.send(200,result)
   raise store.Invalid('Unknown request.')
  if p.startswith('/api/bankrecon/'):
   data=self.body(40_000)
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if p=='/api/bankrecon/statements':
     result=bankrecon.create(c,q.get('ledger',''),data,self.source())
    elif p=='/api/bankrecon/match':
     result=bankrecon.match(c,q.get('ledger',''),data,self.source())
    else:
     result=bankrecon.correct(c,q.get('ledger',''),p.rsplit('/',1)[1],data,self.source())
   return self.send(200,result)
  if p in ('/api/receivables','/api/receivables/settle','/api/receivables/edit','/api/receivables/archive','/api/receivables/unlink'):
   data=self.body(40_000)
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if p=='/api/receivables':
     result=receivables.create(c,q.get('ledger',''),data,self.source())
    elif p=='/api/receivables/settle':
     result=receivables.settle(c,q.get('ledger',''),data,self.source())
    else:
     result=receivables.correct(c,q.get('ledger',''),p.rsplit('/',1)[1],data,self.source())
   return self.send(200,result)
  if p in ('/api/receivables/estimates','/api/receivables/estimates/edit','/api/receivables/estimates/archive','/api/receivables/estimates/convert'):
   data=self.body(40_000)
   if not isinstance(data,dict):raise store.Invalid('Enter valid estimate details.')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if p=='/api/receivables/estimates':
     result=estimates.create(c,q.get('ledger',''),data,self.source())
    elif p=='/api/receivables/estimates/edit':
     result=estimates.update(c,q.get('ledger',''),data,self.source())
    elif p=='/api/receivables/estimates/archive':
     result=estimates.archive(c,q.get('ledger',''),data,self.source())
    else:
     result=estimates.convert(c,q.get('ledger',''),data,self.source())
   return self.send(200,result)
  if p.startswith('/api/accounting/'):
   data=self.body(40_000)
   if not isinstance(data,dict):raise store.Invalid('Enter valid accounting details.')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if p=='/api/accounting/accounts':
     result,_=accounting.replay_operation(c,data,'create account',lambda:accounting.create_account(c,data,self.source()))
    elif p=='/api/accounting/paid-from':
     result=accounting.set_paid_from(c,data.get('expense_ids'),data.get('account_id') or None,self.source())
    elif p=='/api/accounting/paid-from/default':
     result=accounting.set_register_paid_from(c,data.get('ledger_id'),data.get('account_id') or None,self.source())
    elif p=='/api/accounting/paid-from/new':
     result,_=accounting.replay_operation(c,data,'create money account',lambda:accounting.create_money_account(c,data,self.source()))
    elif p=='/api/accounting/accounts/update':
     result=accounting.update_account(c,data.get('id'),data,self.source())
    elif p=='/api/accounting/parties':
     result,_=accounting.replay_operation(c,data,'create party',lambda:accounting.create_party(c,data,self.source()))
    elif p=='/api/accounting/parties/update':
     result=accounting.update_party(c,data.get('id'),data,self.source())
    elif p=='/api/accounting/parties/link':
     result,_=accounting.replay_operation(c,data,'review party name',lambda:accounting.link_party(c,data,self.source()))
    elif p=='/api/accounting/mappings/review':
     result,_=accounting.replay_operation(c,data,'review account mapping',lambda:accounting.review_mapping(c,data,self.source()))
    elif p=='/api/accounting/advances':
     result,_=accounting.replay_operation(c,data,'record advance',lambda:accounting.create_advance(c,data,self.source()))
    elif p=='/api/accounting/opening-balances':
     result,_=accounting.replay_operation(c,data,'review opening balance',lambda:accounting.set_opening_balance(c,data,self.source()))
    elif p=='/api/accounting/backfill':
     result={'posted':accounting.ensure_missing_journals(c),'state':accounting.state(c)}
    elif p=='/api/accounting/journals/reverse':
     result,_=accounting.replay_operation(c,data,'reverse journal',lambda:journalcorrection.reverse(c,data,self.source()))
    else:
     raise store.Invalid('Unknown accounting action.')
   return self.send(200,result)
  if p=='/api/missing-vouchers/assign':
   import missing_vouchers
   data=self.body()
   if not isinstance(data,dict):raise store.Invalid('Choose the entries again.')
   with connection() as c:result=missing_vouchers.assign(c,q.get('ledger',''),data.get('mode'),data.get('plan'),self.source())
   return self.send(200,result)   # after the commit, like every other save
  if p=='/api/vouchers/resequence':
   if self.remote:return self.send(403,{'error':'Fix voucher sequence on the computer.'})
   import missing_vouchers
   data=self.body(256_000)
   if not isinstance(data,dict):raise store.Invalid('Choose the entries again.')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    result=missing_vouchers.resequence_apply(c,q.get('ledger',''),data.get('plan'),self.source())
   return self.send(200,result)
  if p in ('/api/construction-stock','/api/construction-stock/preview','/api/construction-stock/quote','/api/construction-stock/receipts'):
   if self.remote:return self.send(403,{'error':'Open construction stock on the computer.'})
   data=self.body()
   if not isinstance(data,dict):raise store.Invalid('Invalid construction entry.')
   if p.endswith('/receipts'):
    eid=data.get('expense_id')
    if not isinstance(eid,str) or len(eid)>40:raise store.Invalid('Choose a saved Plot expense.')
    known=data.get('already_read',[])
    if not isinstance(known,list) or len(known)>6 or any(not isinstance(sha,str) or not re.fullmatch('[0-9a-f]{64}',sha) for sha in known):
     raise store.Invalid('Invalid saved receipt selection.')
    selection=None
    if 'area' in data:
     sha,area=data.get('receipt_sha'),data['area']
     if (not isinstance(sha,str) or not re.fullmatch('[0-9a-f]{64}',sha) or not isinstance(area,list) or len(area)!=4
         or any(type(point) not in (int,float) or not 0<=point<=1 for point in area)
         or area[2]-area[0]<.015 or area[3]-area[1]<.015):
      raise store.Invalid('Select a larger rectangular area of the receipt photo.')
     selection=(sha,area)
    with connection() as c:
     c.execute('BEGIN')
     files,rows=construction_stock.saved_receipts(c,q.get('ledger',''),eid)
    return self.send(200,{'reviews':construction_stock.read_saved_receipts(files,rows,WORK,known,selection=selection)})
   with connection() as c:
    if p.endswith('/preview'):
     c.execute('BEGIN')
     result=construction_stock.preview(c,q.get('ledger',''),data)
    elif p.endswith('/quote'):
     c.execute('BEGIN')
     result=construction_stock.quote(c,q.get('ledger',''),data)
    else:
     c.execute('BEGIN IMMEDIATE')
     result=construction_stock.record(c,q.get('ledger',''),data,self.source())
   return self.send(200,result)
  if p.startswith('/api/pages/'):   # My Pages (pages.py): reading the books never changes them; save keeps the page only
   if self.remote:return self.send(403,{'error':'Open My Pages on the computer.'})
   d=self.body(64_000)
   if not isinstance(d,dict):raise store.Invalid('Invalid request.')
   act=p[len('/api/pages/'):]
   try:
    with saathi.W.speaking(d.get('lang') if d.get('lang') in('ur','en') else None):
     if act=='preview':return self.send(200,PAGES.preview(d.get('text'),d.get('ledger') or None,d.get('lang')))
     if act=='compute':return self.send(200,PAGES.compute(d.get('spec'),d.get('id') or None))
     if act=='save':return self.send(200,PAGES.save(d.get('spec'),d.get('id') or None))
     if act=='remove':return self.send(200,PAGES.remove(d.get('id')))
     if act=='move':return self.send(200,PAGES.move(d.get('id'),d.get('step')))
   except LookupError as e:return self.send(404,{'error':str(e)})
   except ValueError as e:raise store.Invalid(str(e))
   return False
  if p=='/api/saathi/bill-photo':   # printed or handwritten bill/parchi photo (Cloud Vision AI when on, else local OCR)
   if self.remote:return self.send(403,{'error':'Open Books Assistant on the computer.'})
   path,name=self.upload(attachments.MAX_BYTES)
   try:
    import mimetypes
    raw=path.read_bytes()
    mime=(mimetypes.guess_type(name or '')[0] or '').lower()
    if not mime.startswith('image/'):
     ext=path.suffix.lower()
     mime={'.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp','.bmp':'image/bmp'}.get(ext,'image/jpeg')
    fallback=None
    if not SAATHI_CLOUD.ready():
     try:fallback=receipt_reader.read(path,WORK)
     except receipt_reader.ReceiptError as e:fallback={'ok':False,'reason':'error','message':str(e)}
    out=SAATHI.bill_photo(q.get('ledger',''),q.get('session',''),raw,mime,fallback_read=fallback)
    return self.send(200,out)
   finally:shutil.rmtree(path.parent,ignore_errors=True)
  if p=='/api/saathi/attach':   # the bill photo, onto the entry the Assistant just saved from it (saathi.py)
   if self.remote:return self.send(403,{'error':'Open Books Assistant on the computer.'})
   path,name,info=self.receive_attachment()
   try:return self.send(201,SAATHI.attach(q.get('ledger',''),q.get('session',''),q.get('entry',''),path,name,info,self.source()))
   finally:shutil.rmtree(path.parent,ignore_errors=True)
  if p.startswith('/api/saathi/'):   # Hisaab Saathi (saathi.py, saathi_ai.py)
   if self.remote:return self.send(403,{'error':'Open Books Assistant on the computer.'})
   d=self.body(64_000)
   if not isinstance(d,dict):raise store.Invalid('Invalid request.')
   act=p[len('/api/saathi/'):]
   if act.startswith('cloud/'):
    try:
     with saathi.W.speaking(d.get('lang')):   # messages in the language the Assistant is speaking
      if act=='cloud/key':return self.send(200,SAATHI_CLOUD.set_key(d.get('provider'),d.get('key')))
      if act=='cloud/models':return self.send(200,{'models':SAATHI_CLOUD.models()})
      if act=='cloud/use':return self.send(200,SAATHI_CLOUD.use(d.get('model')))
      if act=='cloud/auto':return self.send(200,SAATHI_CLOUD.auto_use())
      if act=='cloud/off':return self.send(200,SAATHI_CLOUD.off())
      if act=='cloud/forget':return self.send(200,SAATHI_CLOUD.forget())
      if act=='cloud/rules':return self.send(200,SAATHI_CLOUD.set_rules(d.get('rules')))
    except saathi_ai.AIError as e:raise store.Invalid(str(e))
    return False
   lid,sid=q.get('ledger',''),d.get('session','')
   if act=='say':return self.send(200,SAATHI.say(lid,sid,d.get('text')))
   if act=='answer':return self.send(200,SAATHI.answer(lid,sid,d.get('row'),d.get('field'),d.get('value'),d.get('label') or ''))
   if act=='add':return self.send(200,SAATHI.add(lid,sid,d.get('rows')))
   if act=='remove':return self.send(200,SAATHI.remove(lid,sid,d.get('row')))
   if act=='save':return self.send(200,SAATHI.save(lid,sid,d.get('token'),self.source()))
   if act=='clear':return self.send(200,SAATHI.clear(lid,sid))
   if act=='undo':return self.send(200,SAATHI.undo(lid,sid,d.get('confirm'),self.source()))
   if act=='bill':return self.send(200,SAATHI.bill(lid,sid,d.get('read')))
   return False
  if p=='/api/inventory/save':
   data=self.body(512_000)
   if not isinstance(data,dict):raise store.Invalid('Invalid stock data.')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    result=inventory.save(c,q.get('ledger',''),data,self.source())
   return self.send(200,result)
  if p=='/api/payroll/save':
   data=self.body(512_000)
   if not isinstance(data,dict):raise store.Invalid('Invalid payroll data.')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    result=payroll.save(c,data,self.source())
   return self.send(200,result)
  if p=='/api/expense-templates':
   data=self.body(384_000)
   if not isinstance(data,dict):raise store.Invalid('Invalid expense templates request.')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    current=expense_templates.state(expense_templates.read(c))
    if data.get('revision')!=current['revision']:
     return self.error('Expense templates changed. Reload and try again.',409)
    items=expense_templates.clean(data.get('items'))
    if items!=current['items']:store.set_meta(c,expense_templates.KEY,items)
   return self.send(200,expense_templates.state(items))
  if p=='/api/recurring':
   data=self.body(384_000)
   if not isinstance(data,dict):raise store.Invalid('Invalid recurring request.')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    current=recurring.state(c)
    if data.get('revision')!=current['revision']:
     return self.error('Recurring entries changed. Reload and try again.',409)
    result=recurring.save(c,data.get('items'),self.source())
    ch=recurring.checks(c)
    out={'items':result['items'],'revision':result['revision'],'due':ch.get('items',[]),'due_count':ch.get('count',0)}
   return self.send(200,out)
  if p=='/api/recurring/post':
   data=self.body()
   rid=str(data.get('id') or '')
   period=data.get('period')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    result=recurring.post(c,rid,period,self.source())
    st=recurring.state(c);ch=recurring.checks(c)
    out={'items':st['items'],'revision':st['revision'],'due':ch.get('items',[]),'due_count':ch.get('count',0),'posted':result}
   return self.send(200,out)
  if p=='/api/recurring/skip':
   data=self.body()
   rid=str(data.get('id') or '')
   period=data.get('period')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    result=recurring.skip(c,rid,period,self.source())
    st=recurring.state(c);ch=recurring.checks(c)
    out={'items':st['items'],'revision':st['revision'],'due':ch.get('items',[]),'due_count':ch.get('count',0),'skipped':result}
   return self.send(200,out)
  # --- preferences that travel with the data
  if p.startswith('/api/site-stock/'):   # 2.9.2 simple stock: used on a piece of work, site counts, unclear entries (site_stock.py)
   act=p[len('/api/site-stock/'):];d=self.body()
   fn={'use':site_stock.save_use,'count':site_stock.save_count,'confirm':site_stock.confirm_entry,'counted':site_stock.set_counted}.get(act)
   with connection() as c:
    if act=='use/delete':r=site_stock.delete_use(c,q.get('ledger',''),str(d.get('id') or ''),self.source())
    elif fn:r=fn(c,q.get('ledger',''),d,self.source())
    else:raise store.Invalid('Unknown request.')
   return self.send(200,r)
  if p=='/api/prefs/set':
   with connection() as c:r=store.set_prefs(c,self.body())
   APP_LANG['v']=r.get('language') or 'en'
   return self.send(200,r)   # respond only after the commit
  # --- this computer's state
  if p=='/api/local-state':
   d=self.body()
   if 'last_ledger' in d:update_settings(lambda s:s.setdefault('ui',{}).update(last_ledger=str(d['last_ledger'])[:64]))
   return self.send(200,{'ok':True})
  if p=='/api/window':
   d=self.body()
   try:w={'x':int(d['x']),'y':int(d['y']),'w':max(640,int(d['w'])),'h':max(480,int(d['h'])),'maximized':bool(d.get('maximized'))}
   except Exception:raise store.Invalid('Invalid window size.')
   update_settings(lambda s:s.update(window=w));return self.send(200,{'ok':True})
  # --- software updates
  if p=='/api/updates/check':
   qs=parse_qs(urlparse(self.path).query)
   if qs.get('async')==['1']:
    if UPD['state']!='checking':
     UPD.update(state='checking',error=None)
     threading.Thread(target=check_updates,kwargs={'manual':True},daemon=True).start()
    return self.send(200,self.update_state())
   check_updates(manual=True);return self.send(200,self.update_state())
  if p.startswith('/api/ai/'):
   d=self.body();act=p[len('/api/ai/'):]
   if act=='ask':
    mode=d.get('mode') if d.get('mode') in('chat','explain') else None
    with connection() as c:return self.send(200,CHAT.ask(c,d.get('q'),bool(d.get('force')),d.get('model') is not False,mode))
   if act=='stop':CHAT.stop(d.get('id'));return self.send(200,{'ok':True})
   if act=='rate':
    try:return self.send(200,CHAT.rate(d.get('id'),bool(d.get('good')),d.get('better') or ''))
    except ValueError as e:raise store.Invalid(str(e))
   if act=='notes-open':open_text(AI_KNOWLEDGE.ensure_notes());return self.send(200,{'ok':True})
   if act=='feedback-show':
    if not AI_FEEDBACK.path.exists():raise store.Invalid('No ratings have been saved yet.')
    reveal(AI_FEEDBACK.path);return self.send(200,{'ok':True})
   if act=='server-models':return self.send(200,AI.server_models(d.get('url')))   # the owner's own AI server (ai_server.py)
   if act in('folder','delete'):CHAT.engine.stop()   # never keep a model open while its folder or file changes
   if act=='folder':AI.choose_folder(d.get('path'),d.get('mode') or 'new')
   elif act=='download':AI.download(str(d.get('id') or ''))
   elif act=='cancel':AI.cancel()
   elif act=='delete':AI.delete(str(d.get('id') or ''))
   elif act=='speed':AI.speed_test(str(d.get('id') or ''))
   elif act=='server-use':AI.server_use(d.get('url'),d.get('model'))
   elif act=='server-off':AI.server_off()
   else:return False
   return self.send(200,AI.status())
  if p=='/api/updates/download':
   if UPD['state'] not in('available','error') or not UPD.get('release'):raise store.Invalid('Check for updates first.')
   threading.Thread(target=download_update,daemon=True).start();return self.send(200,self.update_state())
  if p=='/api/updates/install':return self.install_update(self.body())
  if p=='/api/updates/ack':clear_update_result();return self.send(200,{'ok':True})
  return False

 def restore_apply(self,d):
  pd=pending(d.get('token'),'restore');mode=d.get('mode')
  if mode not in('merge','replace'):raise store.Invalid('Choose Merge or Replace.')
  if SAFE_MODE:
   if mode!='replace':raise store.Invalid('Your current data can’t be opened, so only Replace is possible.')
   broken=ROOT/f'kharchabook.damaged-{store.stamp()}.sqlite3'
   release_wal()
   for ext in('','-wal','-shm'):
    if Path(str(DB)+ext).exists():os.replace(str(DB)+ext,str(broken)+ext)
   inc=store.connect(pd['db'])
   try:backup.import_attachment_files(inc,backup.staged_attachments(pd['dir']),ATTACH,lenient=True)
   finally:inc.close()
   shutil.copyfile(pd['db'],DB)
   SYNC.bump_epoch('restore')   # phones must hold their sent entries for review, as after any Replace
   with store.connect(DB) as c:
    if attachments.has_table(c):backup.drop_rows_without_files(c,ATTACH)
   setup()
   if not SAFE_MODE:BACKUP.start()
   return self.send(200,{'ok':True,'mode':'replace','safety':str(broken),'recovered':not SAFE_MODE})
  inc=store.connect(pd['db'])
  try:repaired=backup.repair_damaged_files(inc,backup.staged_attachments(pd['dir']),ATTACH,SAFETY/f'Damaged receipts {store.stamp()}')
  finally:inc.close()
  if repaired:log(f'restore: {repaired} damaged receipt file(s) replaced by the verified copy from the backup')
  safety=safety_backup('restore' if mode=='replace' else 'merge')
  if mode=='replace':
   lenient=bool(pd['info'].get('attachments_without_files'))
   inc=store.connect(pd['db'])
   try:backup.import_attachment_files(inc,backup.staged_attachments(pd['dir']),ATTACH,lenient=lenient)   # files first, then the data that refers to them
   finally:inc.close()
   flush_change_recovery();backup.replace_database(DB,pd['db']);SYNC.bump_epoch('restore')
   with connection() as c:store.protect_history(c)
   if lenient:
    with connection() as c:backup.drop_rows_without_files(c,ATTACH)
   with connection() as c:
    store.hist(c,'restore','backup',None,None,f"Replaced all data with backup “{pd['info'].get('file','')}”",source='desktop')
    s=backup.summarize(c)
   res={'ok':True,'mode':'replace','safety':safety,'receipts_repaired':repaired,'counts':{'ledgers':s['ledgers'],'expenses':s['expenses']}}
  else:
   cur=connection();inc=store.connect(pd['db'])
   try:
    with cur:
     cur.execute('BEGIN IMMEDIATE')
     plan=backup.plan_merge(cur,inc)   # re-plan under the write lock
     r=backup.apply_merge(cur,inc,plan,conflicts=d.get('conflicts','keep'),include_duplicates=bool(d.get('include_duplicates')),include_deleted=bool(d.get('include_deleted')),conflicts_default='theirs' if d.get('conflicts_default')=='theirs' else 'keep',inc_att_root=backup.staged_attachments(pd['dir']),live_att_root=ATTACH,include_payables=d.get('include_payables') is True,include_accounting=d.get('include_accounting') is True,include_receivables=d.get('include_receivables') is True,include_credits=d.get('include_credits') is True,include_cashbank=d.get('include_cashbank') is True,include_bankrecon=d.get('include_bankrecon') is True,include_recurring=d.get('include_recurring') is True,include_purchase_groups=d.get('include_purchase_groups') is True,include_extras=d.get('include_extras') is True)
     if d.get('include_expense_templates') is True:
      templates=expense_templates.merge_plan(cur,inc)
      if templates['add']:
       store.set_meta(cur,expense_templates.KEY,expense_templates.read(cur)+templates['add'])
      r.update(templates_added=len(templates['add']),templates_conflicts=len(templates['conflicts']),
               templates_at_limit=templates['at_limit'],templates_unreadable=templates['unreadable'])
     if d.get('apply_settings'):
      for k in('branding','prefs'):
       v=store.get_meta(inc,k,None)
       if v is not None:store.set_meta(cur,k,v)
   finally:cur.close();inc.close()
   res={'ok':True,'mode':'merge','safety':safety,'receipts_repaired':repaired,**r}
  ok,msg=store.integrity(DB)
  if not ok:   # should never happen; put the data back
   flush_change_recovery();dd=Path(tempfile.mkdtemp(dir=WORK));dbp,_=backup.inspect(safety,dd,VERSION);backup.replace_database(DB,dbp);SYNC.bump_epoch('restore-undo')   # its receipt files are already here (nothing is deleted)
   raise store.Invalid('The restored data failed verification, so your previous data was put back. ('+msg+')')
  PENDING.pop(d.get('token'),None)
  return self.send(200,res)

 def delete_selected(self,d):
  if d.get('confirmation')!='delete-selected':raise store.Invalid('Explicitly confirm the selected-entry deletion.')
  key='bulk_delete_receipt:'+hashlib.sha256(str(d.get('token')).encode()).hexdigest()
  with _bulk_lock:
   with connection() as c:previous=store.get_meta(c,key)
   if previous:return self.send(200,{**previous,'replayed':True})
   preview=pending(d.get('token'),'bulk-delete')['preview']
   if isinstance(d.get('count'),bool) or d.get('count')!=preview['count']:raise store.Invalid('Confirm the exact number of selected entries.')
   safety=safety_backup('bulk delete')
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    result=store.apply_delete_selection(c,preview,self.source())
    result['safety']=safety;store.set_meta(c,key,result)
  return self.send(200,result)

 def import_config(self,d):
  return json.dumps({'header_row':int(d.get('header_row',-1)),'mapping':d.get('mapping') or {},'ledger_id':d.get('ledger_id') or '', 'scope':d.get('scope') or 'plot','sheet':d.get('sheet') or '', 'date_order':d.get('date_order') or 'auto','carry_dates':d.get('carry_dates') is True,'opening_column':d.get('opening_column')},sort_keys=True)

 def parse_import(self,pd,d,c=None):
  if c is None:
   with connection() as conn:
    conn.execute('BEGIN')
    return self.parse_import(pd,d,conn)
  if len(pd.get('sheets',[]))>1 and d.get('sheet')!=getattr(pd['rows'],'sheet',None):raise store.Invalid('Choose and confirm the worksheet before previewing.')
  hdr=int(d.get('header_row',-1));mapping={k:int(v) for k,v in (d.get('mapping') or {}).items() if v not in(None,'',-1)}
  led=store.get_ledger(c,d.get('ledger_id') or '')
  if d.get('ledger_id') and not led:raise store.Invalid('The selected register no longer exists.')
  scope=led['type'] if led else (d.get('scope') if d.get('scope') in('plot','general') else 'plot')
  known={s['description'].casefold():s['category'] for s in store.suggestions(c,led['id'] if led else None,5000)}
  existing=[dict(r) for r in c.execute('SELECT * FROM expenses WHERE ledger_id=? ORDER BY date,created_at,rowid',(d.get('ledger_id') or '',))]
  items,opening=importer.parse(pd['rows'],hdr,mapping,known,scope,d.get('date_order') or 'auto',d.get('carry_dates') is True,d.get('opening_column'))
  importer.mark_duplicates(items,existing)
  return items,opening

 def import_apply(self,d):
  pd=pending(d.get('token'),'import')
  receipt_key='import_receipt:'+hashlib.sha256(str(d.get('token')).encode()).hexdigest()
  digest=hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()
  with _import_lock:
   with connection() as c:previous=store.get_meta(c,receipt_key)
   if previous:
    if previous['digest']!=digest:raise store.Invalid('This upload was already imported. Choose the file again for a different selection.')
    return self.send(200,{**previous['result'],'replayed':True})
   preview=pd.get('preview') or {}
   if not d.get('preview_id') or d['preview_id']!=preview.get('id') or self.import_config(d)!=preview.get('config'):
    raise store.Invalid('Preview changed or expired. Refresh the preview and review the rows again.')
   want=set(int(x) for x in d.get('rows') or [])
   opening_only=not want and preview.get('opening') is not None and d.get('confirm_opening') is True and (bool(d.get('new_ledger')) or d.get('set_opening') is True)
   if (not want and not opening_only) or want-set(preview['items']):raise store.Invalid('Select valid rows, or explicitly confirm the source opening balance in the current preview.')
   reviewed=set(int(x) for x in d.get('reviewed_rows') or [])
   safety=safety_backup('import');batch='import-'+uuid.uuid4().hex[:10]
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    items,opening=self.parse_import(pd,d,c)
    if d.get('set_opening') and opening is None:raise store.Invalid('The current preview has no valid opening balance to apply.')
    if opening_only and opening!=preview.get('opening'):raise store.Invalid('Source opening changed; preview and confirm it again.')
    if opening_only and d.get('new_ledger') and d['new_ledger'].get('opening') not in (None,'',opening):raise store.Invalid('Confirm the exact source opening balance before importing an opening-only register.')
    chosen=[i for i in items if i['row'] in want]
    if len(chosen)!=len(want) or any(i['status']=='error' for i in chosen):raise store.Invalid('Selected rows contain invalid data. Correct the source and preview again.')
    skipped=sum(i['status']=='duplicate' for i in chosen)
    chosen=[i for i in chosen if i['status']!='duplicate']
    for it in chosen:
     old=preview['items'][it['row']]
     if it['status']!=old['status'] or it['candidates']!=old['candidates'] or it['warnings']!=old['warnings']:
      raise store.Invalid('The register changed since preview. Refresh the preview and review the rows again.')
     if it['requires_review'] and it['row'] not in reviewed:
      raise store.Invalid('Review each suspicious row in the current preview before importing.')
    lid=d.get('ledger_id')
    if d.get('new_ledger'):
     if lid:raise store.Invalid('Choose either a new register or an existing register, not both.')
     nl=d['new_ledger'];lid=store.add_ledger(c,{**nl,'opening':nl.get('opening') if nl.get('opening') not in(None,'') else (opening or 0)},'import',batch=batch)
    elif not store.get_ledger(c,lid):raise store.Invalid('Choose a register to import into.')
    elif d.get('set_opening') and opening is not None:
     l=store.get_ledger(c,lid);store.update_ledger(c,lid,{**l,'opening':opening},'import',batch=batch)
    for it in chosen:store.add_expense(c,{**it,'ledger_id':lid},'import',batch=batch)
    if chosen or d.get('new_ledger') or d.get('set_opening'):
     store.hist(c,'import','excel',batch,lid,f"Imported {len(chosen)} entries from {pd['name']}; {skipped} already-existing rows skipped",batch=batch,source='import')
    result={'ok':True,'ledger_id':lid,'added':len(chosen),'skipped_existing':skipped,'batch':batch,'safety':safety,'undo_available':bool(chosen or d.get('new_ledger') or d.get('set_opening'))}
    store.set_meta(c,receipt_key,{'digest':digest,'result':result})
   # Acknowledge only after the database commit, so a retry never repeats the import.
   return self.send(200,result)

 def branding_set(self,d):
  with connection() as c:
   b=store.get_meta(c,'branding',{}) or {}
   for k in('name','details','prepared_by','approved_by','footer','header'):
    if k in d:b[k]=str(d[k] or '').strip()[:300]
   if 'signatures' in d:b['signatures']=bool(d['signatures'])
   if d.get('remove_logo'):b.pop('logo',None)
   if d.get('logo'):
    m=re.match(r'data:image/(png|jpeg|jpg|webp);base64,(.+)',d['logo'],re.S)
    if not m:raise store.Invalid('Please choose a PNG or JPG image.')
    from PIL import Image
    try:
     im=Image.open(io.BytesIO(base64.b64decode(m.group(2))));im.load()
    except Exception:raise store.Invalid('This image could not be read.')
    im=im.convert('RGBA');im.thumbnail((900,300))
    out=io.BytesIO();im.save(out,'PNG',optimize=True);b['logo']=base64.b64encode(out.getvalue()).decode()
   store.set_meta(c,'branding',b)
  return self.send(200,{k:v for k,v in b.items() if k!='logo'}|{'has_logo':bool(b.get('logo'))})

 def install_update(self,d=None):
  d=d or {}
  if d.get('auto') and update_cfg().get('install_mode')!='auto':raise store.Invalid('Automatic install is turned off.')
  if UPD['state']!='ready' or not UPD.get('staged'):raise store.Invalid('The update isn’t ready yet.')
  rel=UPD['release'];staged=Path(UPD['staged'])
  if not staged.exists() or updates.sha256_file(staged)!=rel['sha256']:   # verify again right before running it
   UPD.update(state='error',error='The downloaded installer changed, so it was discarded.');staged.unlink(missing_ok=True)
   raise store.Invalid(UPD['error'])
  if not (FROZEN and os.name=='nt'):raise store.Invalid('Updates can only be installed in the installed Windows app.')
  try:script,env=updates.write_update_script(staged,INSTALL_DIR,UPDATE_RESULT,rel['version'])
  except updates.UpdateError as e:raise store.Invalid(str(e))
  self.send(200,start_install(script=script,env=env))

 def rollback(self):
  flush_change_recovery()
  st=self.update_state()
  if st['rollback_incompatible']:
   raise store.Invalid(f"Going back to version {st['previous'] or 'the previous version'} is not possible: it cannot open data format {store.SCHEMA_VERSION}, which needs Diwan-e-Hisaab {st['rollback_needs']} or newer. Your data stays as it is; the verified pre-upgrade backup is kept in Safety.")
  if not st['can_rollback']:raise store.Invalid('There is no previous version to go back to.')
  try:script,env=write_rollback_script(INSTALL_DIR,st['previous'])
  except updates.UpdateError as e:raise store.Invalid(str(e))
  safety=safety_backup('rollback to previous version')   # verified copy of the data before the program changes
  log(f'rollback to {st["previous"]} requested; safety copy {safety}')
  self.send(200,{'ok':True,'previous':st['previous']})
  stop_lan()
  subprocess.Popen(updates.helper_command(script),env=env,creationflags=0x08000000|0x00000008,close_fds=True)
  threading.Timer(0.5,lambda:(shutdown_quick(),os._exit(0))).start()

 def review_manual_expenses(self,c,data,payloads,exclude='',batch=False):
  # The older API saves as before. The current entry forms request a before-save review.
  if data.get('review_duplicates') is not True:return None
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  matches=[]
  for line,payload in enumerate(payloads,1):
   try:expense=store.clean_expense(payload)
   except store.Invalid as e:
    if not batch:raise
    raise store.Invalid(f'Line {line}: {e}')
   matches.extend({'line':line,**row} for row in store.possible_expense_duplicates(c,expense,exclude))
  if not matches:return None
  review_id=hashlib.sha256(json.dumps(matches,sort_keys=True).encode()).hexdigest()
  if data.get('reviewed_duplicates')==review_id:return None
  return {'duplicates':matches[:20],'duplicate_count':len(matches),'duplicate_review':review_id}

 # ------------------------------------------------------------------ PUT / DELETE
 def PUT_routes(self,p,q):
  if p=='/api/construction-schedule':
   data=self.body()
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if data.get('kind')=='milestone':result=kb_schedule.save_milestone(c,q.get('ledger',''),data,self.source())
    elif data.get('kind')=='progress':result=kb_schedule.save_progress(c,q.get('ledger',''),data.get('milestone_id',''),data,self.source())
    else:raise store.Invalid('Choose a milestone or progress entry.')
   return self.send(200,result)
  if p=='/api/plot-commitments':
   data=self.body()
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    result=project_file.save_commitment(c,q.get('ledger',''),data,'phone' if self.remote else 'desktop')
   return self.send(200,result)
  if p=='/api/receipt-policy':
   data=self.body()
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    if isinstance(data.get('ids'),list):result=project_file.set_receipt_optional_many(c,q.get('ledger',''),data.get('ids'),data.get('not_required'),self.source())
    else:result=project_file.set_receipt_optional(c,q.get('ledger',''),str(data.get('id') or ''),data.get('not_required'),self.source())
   return self.send(200,result)
  if p=='/api/plot-budget':
   data=self.body()
   with connection() as c:
    c.execute('BEGIN IMMEDIATE')
    result=project_file.save_budget(c,q.get('ledger',''),data,'phone' if self.remote else 'desktop')
   return self.send(200,result)
  if p=='/api/window-mode':
   mode=window_mode()
   if not mode['supported']:raise store.Invalid('Windows tray mode is only available in the Windows desktop application.')
   d=self.body()
   if 'startup' in d:
    if not mode['can_startup']:raise store.Invalid('Start with Windows is only available for the installed default profile.')
    import windows_tray
    windows_tray.set_startup(sys.executable,d['startup'] is True)
   if 'close_to_tray' in d:update_settings(lambda s:s.update(close_to_tray=d['close_to_tray'] is True))
   return self.send(200,window_mode())
  if p.startswith('/api/project-file/document/'):
   d=self.body()
   with connection() as c:
    c.execute('BEGIN IMMEDIATE');doc=project_file.update(c,unquote(p.rsplit('/',1)[1]),d,self.source())
   return self.send(200,doc)
  if p.startswith('/api/expense/'):
   eid=unquote(p[13:]);d=self.body()
   with connection() as c:
    review=self.review_manual_expenses(c,d,[d],exclude=eid)
    if review:
     out=review
    else:
     paid_given='paid_from' in d and not self.remote
     if paid_given and d.get('paid_from'):accounting._paid_account(c,d['paid_from'])
     store.update_expense(c,eid,d,self.source())
     construction=d.get('construction')
     if construction is not None:
      if self.remote or not isinstance(construction,dict) or construction.get('kind') not in ('order','direct','labour','transport','service'):
       raise store.Invalid('Invalid construction expense.')
      construction_stock.record(c,d['ledger_id'],{**construction,'expense_id':eid,'date':d['date']},self.source())
     if paid_given:accounting.set_paid_from(c,[eid],d.get('paid_from') or None,self.source())
     out={'success':True}
   return self.send(200,out)
  if p.startswith('/api/ledger/'):
   lid=unquote(p[12:])
   with connection() as c:store.update_ledger(c,lid,self.body(),self.source())
   return self.send(200,{'id':lid,'success':True})
  if p.startswith('/api/categories/manage/'):
   cid=unquote(p[len('/api/categories/manage/'):])
   with connection() as c:r=store.update_category(c,cid,self.body())
   return self.send(200,r)
  if p=='/api/backup/config':
   return self.send(200,{'config':BACKUP.set_config(self.body()),**self.backups_state()})
  if p=='/api/updates/config':
   d=self.body();cfg=update_cfg()
   if 'channel' in d:
    if d['channel'] not in updates.CHANNELS:raise store.Invalid('Unknown channel.')
    cfg['channel']=d['channel']
   if 'auto_check' in d:cfg['auto_check']=bool(d['auto_check'])
   if 'auto_download' in d:cfg['auto_download']=bool(d['auto_download'])
   if 'check_interval' in d:
    try:iv=int(d['check_interval'])
    except Exception:raise store.Invalid('Unknown check interval.')
    if iv not in(60,3600,86400):raise store.Invalid('Unknown check interval.')
    cfg['check_interval']=iv
   if 'install_mode' in d:
    mode=d['install_mode']
    if mode not in('prompt','auto','off'):raise store.Invalid('Unknown install mode.')
    cfg['install_mode']=mode
   if d.get('official'):d={**d,'source':'https','url':OFFICIAL_UPDATES}
   if 'source' in d:
    if d['source'] not in('folder','https'):raise store.Invalid('Unknown update source.')
    cfg['source']=d['source']
   if 'folder' in d:cfg['folder']=str(d['folder'] or '').strip() or None
   if 'url' in d:
    u=str(d['url'] or '').strip()
    if u and not u.lower().startswith('https://'):raise store.Invalid('Update address must start with https://')
    cfg['url']=u
   update_settings(lambda s:s.update(updates=cfg));UPD.update(state='idle',error=None,release=None)
   return self.send(200,self.update_state())
  if p=='/api/settings':
   d=self.body()
   if 'theme' in d:
    if d['theme'] not in('system','light','dark'):raise store.Invalid('Unknown theme.')
    with connection() as c:store.set_prefs(c,{'theme':d['theme']})
   if 'auto_backup' in d:
    a=d['auto_backup'];upd={}
    if 'enabled' in a:upd['enabled']=bool(a['enabled'])
    if 'every' in a:
     if a['every'] not in backup.INTERVALS:raise store.Invalid('Unknown schedule.')
     upd['every']=a['every']
    if 'keep' in a:upd['keep']=max(3,min(365,int(a['keep'])))
    if 'folder' in a:
     if a['folder']:
      ok,f=backup.check_folder(a['folder'])
      if not ok:raise store.Invalid(f)
      upd['folder']=f
     else:upd['folder']=None
    BACKUP.set_config({'schedule':{k:v for k,v in upd.items() if k=='every'},'destinations':[{'id':'local',**{k:v for k,v in upd.items() if k in('folder','keep','enabled')}}]})
   return self.send(200,{'ok':True})
  return False

 def DELETE_routes(self,p,q):
  if p.startswith('/api/project-file/document/'):
   with connection() as c:
    c.execute('BEGIN IMMEDIATE');project_file.remove(c,unquote(p.rsplit('/',1)[1]),self.source())
   return self.send(200,{'ok':True})
  if p.startswith('/api/expense/'):
   with connection() as c:ok=store.delete_expense(c,unquote(p[13:]),self.source())
   return self.send(200,{'deleted':ok})
  if p.startswith('/api/ledger/'):
   with connection() as c:ok=store.delete_ledger(c,unquote(p[12:]),self.source())
   return self.send(200,{'deleted':ok})
  if p.startswith('/api/attachment/'):
   aid=unquote(p[len('/api/attachment/'):])
   with connection() as c:
    a=attachments.get(c,aid,include_deleted=True)
    if a and str(a.get('expense_id') or '').startswith(purchase_groups.OWNER):
     purchase_groups.remove_bill(c,aid,self.source())
    elif a and str(a.get('expense_id') or '').startswith(payables.OWNER):
     payables.remove_bill_receipt(c,aid,self.source())
    else:attachments.remove(c,aid,self.source())
    hid=c.execute("SELECT max(id) FROM history WHERE entity='attachment' AND entity_id=? AND action='delete'",(aid,)).fetchone()[0]
   return self.send(200,{'deleted':True,'history_id':hid})
  if p.startswith('/api/categories/manage/'):
   with connection() as c:store.delete_category(c,unquote(p[len('/api/categories/manage/'):]))
   return self.send(200,{'deleted':True})
  return False

# ---------------------------------------------------------------------------
# OS helpers
# ---------------------------------------------------------------------------
# H4: the rollback helper. It waits until the KharchaBook process that asked for the rollback is gone (its PID and
# program name come in KB_PID and KB_IMAGE and are checked with tasklist; a running .exe and its _internal folder
# can still be renamed on Windows, so a successful move is no proof that the app closed), then swaps the previous
# version in one checked step at a time. If a step fails (a file still open, antivirus), the steps already done are undone in reverse
# order and the current version is started again: the install folder is never left half old and half new, and
# the previous copy is kept for another attempt. Paths come from the environment (see updates.helper_env), so a
# non-ASCII install folder works (M10). Folders are only removed with /s after a fully successful swap.
ROLLBACK_SCRIPT=r'''@echo off
setlocal
set "INST=%KB_INST%"
if exist "%INST%\_rb" rmdir "%INST%\_rb" >nul 2>&1
if exist "%INST%\_rb" goto restart
mkdir "%INST%\_rb"
set n=0
:wait
set /a n+=1
if %n% gtr %KB_WAIT% goto giveup
ping -n 2 127.0.0.1 >nul
tasklist /NH /FO CSV /FI "PID eq %KB_PID%" /FI "IMAGENAME eq %KB_IMAGE%" 2>nul | findstr /c:"\"%KB_PID%\"" >nul && goto wait
move "%INST%\KharchaBook.exe" "%INST%\_rb\KharchaBook.exe" >nul 2>&1
if exist "%INST%\KharchaBook.exe" goto wait
move "%INST%\_internal" "%INST%\_rb\_internal" >nul 2>&1
if exist "%INST%\_internal" goto undo1
move "%INST%\previous\_internal" "%INST%\_internal" >nul 2>&1
if not exist "%INST%\_internal" goto undo2
move "%INST%\previous\KharchaBook.exe" "%INST%\KharchaBook.exe" >nul 2>&1
if not exist "%INST%\KharchaBook.exe" goto undo3
if exist "%INST%\previous\version.txt" copy /y "%INST%\previous\version.txt" "%INST%\version.txt" >nul 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\KharchaBookLite" /v DisplayVersion /d "%KB_PREV_VERSION%" /f >nul 2>&1
start "" "%INST%\KharchaBook.exe"
rmdir /s /q "%INST%\previous"
rmdir /s /q "%INST%\_rb"
goto done
:undo3
if not exist "%INST%\previous\_internal" move "%INST%\_internal" "%INST%\previous\_internal" >nul 2>&1
:undo2
if not exist "%INST%\_internal" move "%INST%\_rb\_internal" "%INST%\_internal" >nul 2>&1
:undo1
if not exist "%INST%\KharchaBook.exe" move "%INST%\_rb\KharchaBook.exe" "%INST%\KharchaBook.exe" >nul 2>&1
rmdir "%INST%\_rb" >nul 2>&1
if exist "%INST%\_rb" goto done
goto restart
:giveup
rem Diwan-e-Hisaab did not exit (or its exe stayed in use) for a minute: nothing was changed; open the current version again
rmdir "%INST%\_rb" >nul 2>&1
:restart
start "" "%INST%\KharchaBook.exe"
:done
endlocal
'''
def write_rollback_script(inst,prev_version,pid=None,image=None,wait=60):
 """Returns (script, env) for the rollback helper; start it with updates.helper_command(script).
 pid/image name the process that must exit first (default: this one); wait is the number of ~1 s checks."""
 pid=int(os.getpid() if pid is None else pid);wait=int(wait)
 image=str(image or Path(sys.executable).name)
 if pid<=0 or wait<=0 or not re.fullmatch(r'[A-Za-z0-9 ._-]+',image):raise updates.UpdateError('The rollback helper could not be prepared.')
 script=Path(tempfile.gettempdir())/f'kharchabook-rollback-{uuid.uuid4().hex[:6]}.cmd'
 script.write_text(ROLLBACK_SCRIPT,encoding='ascii',newline='\r\n')
 return script,updates.helper_env(KB_INST=inst,KB_PREV_VERSION=prev_version,KB_PID=pid,KB_IMAGE=image,KB_WAIT=wait)

# ---------------------------------------------------------------------------
# servers + desktop shell
# ---------------------------------------------------------------------------
LAN_SERVER={'srv':None,'ip':None,'port':None,'error':None}
MAIN={'port':PORT}
PIN_DISCOVERY_PORT=8766
PIN_DISCOVERY_QUERY=b'KharchaBook PIN discovery v1'
def listen_for_pairing(discovery,port):
 while True:
  try:
   data,address=discovery.recvfrom(128)
   if data==PIN_DISCOVERY_QUERY and SYNC.pin_discoverable():
    discovery.sendto(f'KBPIN1:{port}'.encode(),address)
  except socket.timeout:continue
  except OSError:return
def start_lan():
 stop_lan()
 try:_bind_lan()
 finally:start_tailnet()   # on every exit path: Tailscale can still serve when the Wi-Fi listener could not start
def _bind_lan():
 ip,exit_ip=lan_address();LAN_SERVER['exit_node']=exit_ip
 if exit_ip and not ip:
  LAN_SERVER['error']='Phone access found only the Tailscale network; connect to Wi-Fi.';return
 if not ip or ip.startswith('127.'):
  LAN_SERVER['error']='This computer isn’t connected to a network.';return
 try:
  srv=ThreadingHTTPServer((ip,MAIN['port']),Handler);srv.remote=True;srv.lan_ip=ip;srv.daemon_threads=True
  threading.Thread(target=srv.serve_forever,daemon=True,name='lan').start()
  LAN_SERVER.update(srv=srv,ip=ip,port=MAIN['port'],error=None);log(f'phone access on {ip}:{MAIN["port"]}')
  discovery=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
  try:
   discovery.bind(('',PIN_DISCOVERY_PORT))
   discovery.settimeout(1)
   LAN_SERVER['discovery']=discovery
   threading.Thread(target=listen_for_pairing,args=(discovery,MAIN['port']),daemon=True,name='pair-discovery').start()
  except OSError:
   discovery.close();log('PIN discovery port unavailable')
 except OSError as e:
  LAN_SERVER['error']='Phone access couldn’t start ('+(e.strerror or str(e))+').';log('lan: '+repr(e))
def stop_lan():
 stop_tailnet()
 discovery=LAN_SERVER.pop('discovery',None)
 if discovery:discovery.close()
 SYNC.pair_cancel()
 srv=LAN_SERVER.get('srv')
 if srv:
  try:srv.shutdown();srv.server_close()
  except Exception:pass
 LAN_SERVER.update(srv=None)

# Away-from-home sync over the owner's tailnet: a third listener in this process (same SYNC, GUARD and locks),
# bound only to the confirmed Tailscale address on the phone-access port, and serving only POST /api/sync.
TS_SERVER={'srv':None,'ip':None,'port':None,'error':None,'reason':None}
PAIR_TAIL={'id':None,'ip':None}   # the pairing code on screen, and the tailnet address it carries
_TS_LOCK=threading.RLock()
class TailnetServer(ThreadingHTTPServer):
 """ThreadingHTTPServer without HTTPServer's reverse-DNS lookup of its own address, which can take seconds while the
 owner waits on the switch. Nothing reads server_name."""
 def server_bind(self):
  socketserver.TCPServer.server_bind(self);self.server_name,self.server_port=self.server_address[:2]
def start_tailnet(found=None):
 """found: a (ip, reason) result from tailnet_ip() the caller already has. Never binds 0.0.0.0, never moves to another
 port (the port is in the pairing code), and never cancels a pairing code that is on screen."""
 with _TS_LOCK:
  before=(TS_SERVER.get('reason'),TS_SERVER.get('error'))
  stop_tailnet()
  l=load_settings().get('lan') or {}
  if not (l.get('enabled') and l.get('tailscale')):return
  try:ip,reason=found or tailnet_ip()
  except Exception as e:ip,reason=None,'not_connected';log(f'tailnet detect: {e!r}')
  TS_SERVER['reason']=reason
  if not ip:return
  if LAN_SERVER.get('exit_node') or ip==LAN_SERVER.get('ip'):TS_SERVER['reason']='exit_node';return
  port=MAIN['port']
  try:srv=TailnetServer((ip,port),Handler)
  except OSError as e:
   TS_SERVER.update(reason='bind_error',error=e.strerror or str(e))
   if before!=(TS_SERVER['reason'],TS_SERVER['error']):log('tailnet: '+repr(e))
   return
  srv.remote=True;srv.lan_ip=ip;srv.sync_only=True;srv.daemon_threads=True
  threading.Thread(target=srv.serve_forever,daemon=True,name='tailnet').start()
  TS_SERVER.update(srv=srv,ip=ip,port=port);log(f'away-from-home sync (Tailscale) listening on port {port}')
  if l.get('tailscale_ip')!=ip:
   def remember(s):
    cfg=s.setdefault('lan',{})
    if cfg.get('tailscale_ip') and cfg['tailscale_ip']!=ip:cfg['tailscale_ip_changed_at']=store.now()
    cfg['tailscale_ip']=ip
   update_settings(remember)
def stop_tailnet():
 with _TS_LOCK:
  srv=TS_SERVER.get('srv')
  TS_SERVER.update(srv=None,ip=None,port=None,error=None,reason=None)
  if srv:
   try:srv.shutdown();srv.server_close()
   except Exception:pass
def tail_address():
 """Pairing-code field p[5]: only while the tailnet listener is really running. Never empty, guessed or a DNS name."""
 return f"{TS_SERVER['ip']}:{TS_SERVER['port']}" if TS_SERVER.get('srv') and TS_SERVER.get('ip') else None
def pair_code(k,lan_ip,port,tail=None):
 """kbpair1|server_id|LAN ip:port|key|computer name[|tailnet ip:port]; without tail it is byte-for-byte the 2.8.3 code."""
 fields=['kbpair1',k['server_id'],f'{lan_ip}:{port}',k['key'],re.sub(r'[^\w .-]','',socket.gethostname())[:40]]
 return '|'.join(fields+([tail] if tail else []))
def qr_paired():
 """A QR pairing finished: if its code carried the current tailnet address, the 'address changed' notice is done."""
 if not (PAIR_TAIL.get('ip') and SYNC.last_pair==PAIR_TAIL.get('id')):return
 cfg=load_settings().get('lan') or {}
 if cfg.get('tailscale_ip_changed_at') and cfg.get('tailscale_ip')==PAIR_TAIL['ip']:
  update_settings(lambda s:s.setdefault('lan',{}).pop('tailscale_ip_changed_at',None))

def read_instance():
 try:return json.loads(INSTANCE.read_text())
 except Exception:return None

def running_instance():
 inst=read_instance()
 if not isinstance(inst,dict):return None
 port=inst.get('port');token=inst.get('token')
 if not isinstance(port,int) or not 0<port<65536 or not isinstance(token,str) or not token:return None
 try:
  req=Request(f'http://127.0.0.1:{port}/health?instance=1',headers={'X-KB-Token':token})
  with urlopen(req,timeout=1.2) as response:
   found=json.loads(response.read())
   if found.get('app')=='kharchabook' and found.get('pid')==inst.get('pid'):return port
 except (OSError,ValueError):pass
 return None

def post_local(port,path,data=None,token=None):
 req=Request(f'http://127.0.0.1:{port}{path}',data=json.dumps(data or {}).encode(),method='POST',headers={'Content-Type':'application/json','X-KB':'1',**({'X-KB-Token':token} if token else {})})
 with urlopen(req,timeout=5) as r:return json.loads(r.read())

def find_app_browser():
 """Microsoft Edge ships with Windows 10/11; Chrome is used if present instead."""
 if os.name!='nt':return None
 env=os.environ.get
 for rel in(r'Microsoft\Edge\Application\msedge.exe',r'Google\Chrome\Application\chrome.exe'):
  for b in(env('PROGRAMFILES(X86)'),env('PROGRAMFILES'),env('LOCALAPPDATA')):
   if b and Path(b,rel).is_file():return str(Path(b,rel))
 return shutil.which('msedge') or shutil.which('chrome')

# ---- window placement (computer-specific): maximized by default, remembered, never off-screen
def window_mode():
 supported=os.name=='nt' and FROZEN
 can_startup=False
 startup=False
 if supported and not os.environ.get('KHARCHABOOK_HOME'):
  import windows_tray
  can_startup=windows_tray.is_installed_executable(sys.executable,os.environ.get('LOCALAPPDATA'))
  if can_startup:startup=windows_tray.starts_with_windows(sys.executable)
 return {'supported':supported,'can_startup':can_startup,'startup':startup,'close_to_tray':supported and load_settings().get('close_to_tray') is True}

def desktop_loop(url,server_thread,start_in_tray=False):
 import windows_tray

 if not start_in_tray:
  started=time.time();proc=open_window(url)
  if proc is None:server_thread.join();return
  proc.wait()
  if time.time()-started<4 and not window_mode()['close_to_tray']:
   webbrowser.open(url);server_thread.join();return
 while not STOP.is_set() and not SAFE_MODE and (start_in_tray or window_mode()['close_to_tray']):
  start_in_tray=False
  try:
   reopen=windows_tray.wait_for_user(STATIC/'icon.png',lambda: ('Phone access listening on this PC'+(' + Tailscale' if TS_SERVER['srv'] else '')) if LAN_SERVER['srv'] else ('Phone access: Tailscale only' if TS_SERVER['srv'] else 'Phone access off'))
  except Exception as e:
   log(f'tray unavailable: {e!r}');return
  if not reopen:return
  proc=open_window(url)
  if proc is None:server_thread.join();return
  proc.wait()

def open_window(url):
 b=find_app_browser()
 if not b:webbrowser.open(url);return None
 identity=hashlib.sha256(os.path.normcase(str(ROOT.resolve())).encode()).hexdigest()[:16]
 profile=Path(os.environ.get('LOCALAPPDATA',str(ROOT)))/'KharchaBookLite'/'Window'/identity
 profile.mkdir(parents=True,exist_ok=True)
 args=[b,f'--app={url}',f'--user-data-dir={profile}',*window_args(load_settings().get('window'),monitors()),
       '--no-first-run','--no-default-browser-check','--disable-sync','--disable-background-mode','--disable-session-crashed-bubble',
       '--disable-features=Translate,msEdgeSidebarV2,msHubApps,msImplicitSignin,EdgeShoppingAssistantEnabled,msEdgeCollections,AutofillServerCommunication',
       '--edge-skip-compat-layer-relaunch']
 MAIN['window']=subprocess.Popen(args,creationflags=0x08000000 if os.name=='nt' else 0)
 return MAIN['window']

# ---- software updates
def read_update_result():
 """After an update the helper script leaves the installer's exit code behind."""
 try:pend_=json.loads(UPDATE_PENDING.read_text())
 except Exception:return None
 rc=None
 try:rc=UPDATE_RESULT.read_text().strip()
 except Exception:pass
 if rc is None and (time.time()-UPDATE_PENDING.stat().st_mtime)<120:return None
 ok=VERSION==pend_.get('to')
 return {'ok':ok,'from':pend_.get('from'),'to':pend_.get('to'),'code':rc,'safety':pend_.get('safety')}
def official_updates(cfg):
 if cfg.get('source')!='https' or not cfg.get('url'):return False
 try:return updates.https_feed(cfg['url'])==updates.https_feed(OFFICIAL_UPDATES)
 except updates.UpdateError:return False
def clear_update_result():
 for f in(UPDATE_PENDING,UPDATE_RESULT):f.unlink(missing_ok=True)

def check_updates(manual=False):
 cfg=update_cfg()
 if not (cfg.get('folder') if cfg['source']=='folder' else cfg.get('url')):
  UPD.update(state='idle',error='No update source is set.' if manual else None);return
 UPD.update(state='checking',error=None)
 try:
  prov=updates.make_provider(cfg)
  data,sig=prov.manifest()
  man=updates.verify_manifest(data,sig)
  UPD['last_sig']=sig
  rel=updates.select_release(man,cfg['channel'],VERSION,store.SCHEMA_VERSION,cfg.get('last_sequence',0))
  update_settings(lambda s:s.setdefault('updates',{}).update(last_sequence=max(int(cfg.get('last_sequence') or 0),man['sequence']),last_check=store.now()))
  UPD.update(state='available' if rel else 'uptodate',release=rel,checked_at=store.now(),progress=0,staged=None,download_tries=0)
 except updates.UpdateError as e:
  UPD.update(state='error',error=str(e),checked_at=store.now());log('update check: '+str(e))
 except Exception as e:
  UPD.update(state='error',error='Update check failed: '+str(e)[:120],checked_at=store.now());log(f'update check: {e!r}')

DOWNLOAD_TRIES=3   # H8: hourly retries of one release between two checks; the next daily check tries again
def release_key(rel):return f"{(rel or {}).get('version')}|{(rel or {}).get('sha256')}"
def download_update():
 rel=UPD.get('release')
 if not rel:return
 tries=(int(UPD.get('download_tries') or 0) if UPD.get('failed_release')==release_key(rel) else 0)+1
 UPD.update(state='staging',progress=0,error=None,download_failed=False)
 try:
  prov=updates.make_provider(update_cfg())
  def prog(done,total):UPD['progress']=int(done*100/(total or rel['size'] or 1))
  path=updates.stage(prov,rel,UPDATES_DIR,prog)
  UPD.update(state='ready',staged=str(path),progress=100,failed_release=None,download_tries=0)
 except updates.UpdateError as e:UPD.update(state='error',error=str(e),download_failed=True,failed_release=release_key(rel),download_tries=tries,failed_at=time.time())
 except Exception as e:UPD.update(state='error',error='Download failed: '+str(e)[:120],download_failed=True,failed_release=release_key(rel),download_tries=tries,failed_at=time.time());log(f'update download: {e!r}')

INSTALL_LOCK=threading.Lock()
def start_install(script=None,env=None,background=False):
 """Back up, then hand over to the update helper and close. background: started by the updater with no
 window open; the new version opens again in the tray, as it was."""
 if not INSTALL_LOCK.acquire(blocking=False):return {'ok':False}
 rel=UPD['release']
 if background:
  staged=Path(UPD['staged'] or '')
  if not staged.exists() or updates.sha256_file(staged)!=rel['sha256']:
   UPD.update(state='error',error='The downloaded installer changed, so it was discarded.');staged.unlink(missing_ok=True);INSTALL_LOCK.release();return {'ok':False}
  try:script,env=updates.write_update_script(staged,INSTALL_DIR,UPDATE_RESULT,rel['version'],tray=True)
  except updates.UpdateError as e:
   UPD.update(state='error',error=str(e));INSTALL_LOCK.release();return {'ok':False}
 try:safety=safety_backup(f"update to {rel['version']}",allow_missing_attachments=True)      # verified pre-update backup
 except Exception as e:
  log(f"update {rel['version']} not installed: the backup before it failed ({str(e)[:200]})");INSTALL_LOCK.release()
  if background:
   UPD.update(state='error',error='The backup before the update failed: '+str(e)[:160]);return {'ok':False}
  raise store.Invalid('The backup before the update failed, so nothing was installed: '+str(e)[:200])
 UPDATE_PENDING.write_text(json.dumps({'from':VERSION,'to':rel['version'],'at':store.now(),'safety':safety}))
 UPDATE_RESULT.unlink(missing_ok=True)
 log(f"installing update {rel['version']}{' in the background' if background else ''} (safety copy {safety})")
 def go():
  stop_lan()
  subprocess.Popen(updates.helper_command(script),env=env,creationflags=0x08000000|0x00000008,close_fds=True)
  shutdown_quick();os._exit(0)
 threading.Timer(0.6,go).start()
 return {'ok':True,'version':rel['version']}

UI_SEEN=[0.0]   # when this PC's own window last asked for anything (the tray app may run with no window open)
FULL_CHECK=6*3600

def auto_update_step(now=None,first=False):
 """One pass of the background updater (2.9.3: every minute, and 15 s after the app starts).
 Every minute only the small signature file (under 100 bytes) is read; the update list is fetched again
 when it changed, at start, and at least every 6 hours. A found update is downloaded and verified; with
 'install automatically' it is installed here when no window of this PC is open (the app lives in the
 tray), otherwise the open window installs it once no entry form is open. Data is backed up first."""
 cfg=update_cfg();now=now or datetime.datetime.now()
 if not cfg.get('auto_check',True):return
 try:
  last=datetime.datetime.fromisoformat(cfg.get('last_check')) if cfg.get('last_check') else None
 except Exception:last=None
 if UPD['state'] in('idle','uptodate','error'):
  interval=int(cfg.get('check_interval') or 60)
  age=(now-last).total_seconds() if last else None
  if first or age is None or age>(FULL_CHECK if interval<=60 else interval):
   check_updates()
  elif interval<=60:
   try:sig=updates.make_provider(cfg).signature()
   except Exception:sig=None
   if sig and sig!=UPD.get('last_sig'):check_updates()
 rel=UPD.get('release')
 retry=UPD['state']=='error' and UPD.get('download_failed') and now.timestamp()-float(UPD.get('failed_at') or 0)>600 and (UPD.get('failed_release')!=release_key(rel) or int(UPD.get('download_tries') or 0)<DOWNLOAD_TRIES)
 if cfg.get('auto_download',True) and rel and (UPD['state']=='available' or retry):
  download_update()
 if cfg.get('install_mode')=='auto' and UPD['state']=='ready' and FROZEN and os.name=='nt' and time.time()-UI_SEEN[0]>180:
  start_install(background=True)

def update_loop(stop):
 stop.wait(15)
 first=True
 while not stop.is_set():
  try:auto_update_step(first=first)
  except Exception as e:log(f'auto update: {e!r}')
  first=False
  stop.wait(60)

def relay_loop(stop):
 from relay_transport import RelayTransport
 from relay_worker import ResultOutbox,deliver_one
 transport=RelayTransport(os.environ['KHARCHABOOK_RELAY_URL'],os.environ['KHARCHABOOK_RELAY_DEVICE'],os.environ['KHARCHABOOK_RELAY_TOKEN'])
 outbox=ResultOutbox(ROOT/'relay-results.sqlite3')
 while not stop.is_set():
  try:
   if SAFE_MODE:return
   worked=deliver_one(SYNC,transport,os.environ['KHARCHABOOK_RELAY_DEVICE'],outbox,mutation_lock=MUTATION_LOCK)
   if not worked:stop.wait(10)
  except Exception as err:
   log('Relay delivery paused: '+type(err).__name__)
   stop.wait(20)

def network_watch(stop):
 """If phone access is on and the PC's Wi-Fi address changes, move the listener to the new address."""
 while not stop.wait(60):network_tick()
def network_tick():
 try:
  if LAN_SERVER.get('srv'):
   ip,exit_ip=lan_address()
   if ip and ip!=LAN_SERVER['ip'] and not ip.startswith('127.'):log(f'network address changed {LAN_SERVER["ip"]} -> {ip}');start_lan();return
   LAN_SERVER['exit_node']=exit_ip   # a Tailscale exit node was turned on or off; the Wi-Fi address is the same
  elif (load_settings().get('lan') or {}).get('enabled') and LAN_SERVER.get('error'):
   start_lan();return       # e.g. Wi-Fi came back after the app started (start_lan also restarts Tailscale)
 except Exception as e:log(f'network watch: {e!r}')
 # Tailscale on its own branch: only the tailnet listener is moved or retried, so a pairing code on screen stays valid.
 try:
  l=load_settings().get('lan') or {}
  if l.get('enabled') and l.get('tailscale'):
   found=tailnet_ip()
   if LAN_SERVER.get('exit_node') or not TS_SERVER.get('srv') or found[0]!=TS_SERVER.get('ip'):start_tailnet(found)
 except Exception as e:log(f'network watch (Tailscale): {e!r}')

STOP=threading.Event()

def make_server():
 last=None;ports=[load_settings().get('last_port') or PORT]+list(range(PORT,PORT+15))
 for port in dict.fromkeys(ports):
  try:
   srv=ThreadingHTTPServer(('127.0.0.1',port),Handler);srv.remote=False;srv.daemon_threads=True;return srv
  except OSError as e:last=e
 raise last

# ---- demo mode: a second copy of the app on a disposable sample book (privacy.py, demo.py)
DEMO_STATE={'proc':None,'lock':threading.Lock()}
def demo_instance():
 """The running demo copy's port and token, if it answers."""
 try:inst=json.loads((DEMO_DIR/'.instance.json').read_text())
 except (OSError,ValueError):return None
 port=inst.get('port') if isinstance(inst,dict) else None
 if not isinstance(port,int) or not isinstance(inst.get('token'),str):return None
 try:
  with urlopen(Request(f'http://127.0.0.1:{port}/health?instance=1',headers={'X-KB-Token':inst['token']}),timeout=1.2) as r:
   if json.loads(r.read()).get('pid')==inst.get('pid'):return inst
 except (OSError,ValueError):pass
 return None

def stop_demo():
 """Close the demo copy and its window, then delete its sample book."""
 with DEMO_STATE['lock']:
  inst=demo_instance()
  if inst:
   try:post_local(inst['port'],'/api/demo/end')
   except (OSError,ValueError):pass
  proc=DEMO_STATE['proc'];DEMO_STATE['proc']=None
  deadline=time.time()+10
  while time.time()<deadline and ((proc and proc.poll() is None) or (inst and demo_instance())):time.sleep(0.2)
  if proc and proc.poll() is None:
   try:proc.kill()
   except OSError:pass
  wipe_demo_dir()

def stop_demo_later():threading.Thread(target=stop_demo,daemon=True,name='demo-stop').start()

def wipe_demo_dir():
 # Never the real book: the demo folder must be its own folder, away from this copy's data.
 d=DEMO_DIR.resolve()
 if d==ROOT.resolve() or d in DB.resolve().parents:return False
 for _ in range(15):
  shutil.rmtree(d,ignore_errors=True)
  if not d.exists():return True
  time.sleep(0.4)
 log(f'demo folder could not be removed yet: {d}');return False

def start_demo():
 """Start the demo copy without a window of its own and return its address: the app's own window moves there.
 (2.8.8 gave the demo its own window, but Windows opened it behind the locked real window, so the owner only saw
 the lock screen. One window that changes page can't be hidden behind anything.)"""
 if DEMO:raise privacy.Invalid('This is already the demo.')
 if not PRIVACY.pin_set():raise privacy.Invalid('Set a PIN first, so only you can leave the demo.')
 PRIVACY.lock(demo=True)
 stop_demo()
 env={**os.environ,'KHARCHABOOK_HOME':str(DEMO_DIR),'KHARCHABOOK_DEMO':'1','KHARCHABOOK_PORT':str(MAIN['port']+40),
      'KHARCHABOOK_DEMO_RETURN':f"http://127.0.0.1:{MAIN['port']}/"}
 for k in('KHARCHABOOK_RELAY_URL','KHARCHABOOK_RELAY_DEVICE','KHARCHABOOK_RELAY_TOKEN'):env.pop(k,None)
 cmd=([sys.executable] if FROZEN else [sys.executable,str(Path(__file__).resolve())])+['--server']
 DEMO_DIR.mkdir(parents=True,exist_ok=True)
 proc=DEMO_STATE['proc']=subprocess.Popen(cmd,env=env,cwd=str(INSTALL_DIR),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                          creationflags=0x08000000 if os.name=='nt' else 0)
 log('demo started')
 deadline=time.time()+45
 while time.time()<deadline and proc.poll() is None:
  inst=demo_instance()
  if inst:return f"http://127.0.0.1:{inst['port']}/"
  time.sleep(0.25)
 log(f'demo did not start (exit code {proc.poll()})')
 raise privacy.Invalid('The demo could not be started. Enter your PIN to return to your books.')

def close_window():
 w=MAIN.get('window')
 if w is not None and w.poll() is None:
  try:w.terminate()
  except OSError:pass

def main(argv):
 global PROTECT_CHANGES,HEADLESS
 if '--setup-backup' in argv:
  install=Path(argv[argv.index('--setup-backup')+1])
  try:
   if DB.resolve().is_relative_to(install.resolve()):raise backup.BackupError('The accounting database must be outside the program installation folder.')
   recovery.guard_location(DB,LOCATION,alternative_databases(install))
   if DB.is_file():safety_backup(f'Setup {VERSION}')
  except Exception as e:
   log(f'Setup backup failed: {e}')
   return 2
  return 0
 if '--quit' in argv:   # used by the installer/uninstaller to close a running copy
  inst=read_instance()
  if inst and inst.get('port') and inst.get('token'):
   try:post_local(inst['port'],'/__quit',token=inst['token'])
   except (OSError,ValueError):pass
  return
 headless='--server' in argv or '--no-browser' in argv
 HEADLESS=headless
 start_in_tray='--tray' in argv and window_mode()['can_startup']
 open_file=next((a for a in argv if a.lower().endswith(('.kbackup','.sqlite3')) and Path(a).is_file()),None)
 if not headless:
  port=running_instance()
  if port:
   if start_in_tray:return
   url=f'http://127.0.0.1:{port}/'
   if open_file:url+=f'?view=settings&section=backup&open={quote(str(Path(open_file).resolve()))}';open_window(url);return
   open_window(url)
   return
 setup()
 if DEMO and not SAFE_MODE:
  with connection() as c:demo.seed(c)
 PROTECT_CHANGES=not DEMO   # the sample book is thrown away; no after-save copies
 srv=make_server();port=srv.server_address[1];MAIN['port']=port
 update_settings(lambda s:s.update(last_port=port))
 instance_temp=INSTANCE.with_name(f'.instance-{os.getpid()}.tmp')
 instance_temp.write_text(json.dumps({'pid':os.getpid(),'port':port,'token':TOKEN,'version':VERSION}))
 os.replace(instance_temp,INSTANCE)
 if not DEMO and ((load_settings().get('lan') or {}).get('enabled') or '--lan' in argv):start_lan()
 url=f'http://127.0.0.1:{port}/'
 print(f'\n  {APP_NAME.upper()} {VERSION}\n  Desktop:  {url}')
 if LAN_SERVER['srv']:print(f"  Phones:   http://{LAN_SERVER['ip']}:{port}  (passcode required)")
 print('  Data:     '+str(DB)+('\n  RECOVERY MODE: '+SAFE_MODE if SAFE_MODE else '')+'\n')
 log(f'start v{VERSION} port={port} frozen={FROZEN} safe_mode={bool(SAFE_MODE)}')
 if not SAFE_MODE and not DEMO:BACKUP.start()
 if not DEMO:
  migrate_update_defaults()
  threading.Thread(target=update_loop,args=(STOP,),daemon=True,name='updates').start()
  threading.Thread(target=network_watch,args=(STOP,),daemon=True,name='netwatch').start()
 # Relay development is suspended for this release.
 if open_file:url+=f'?view=settings&section=backup&open={quote(str(Path(open_file).resolve()))}'
 if headless:
  try:srv.serve_forever()
  except KeyboardInterrupt:print('\nStopped')
  finally:shutdown(srv)
  return
 t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
 try:desktop_loop(url,t,start_in_tray and not SAFE_MODE)
 except KeyboardInterrupt:pass
 finally:shutdown(srv)

def shutdown(srv):
 """Close cleanly: flush recovery, finish the on-exit backup, stop listeners, checkpoint the database journal."""
 STOP.set()
 if not DEMO:
  try:stop_demo()   # the demo copy closes with the real app (the PIN lock stays on)
  except Exception as e:log(f'demo stop on close: {e!r}')
 try:flush_change_recovery()
 except Exception as e:log(f'recovery flush on close: {e!r}')
 try:
  if not SAFE_MODE and not DEMO:BACKUP.on_exit()
 except Exception as e:log(f'backup on close: {e!r}')
 stop_lan()
 try:srv.shutdown();srv.server_close()
 except Exception:pass
 shutdown_quick()
 log('stop')

def shutdown_quick():
 try:flush_change_recovery(30)
 except Exception:pass
 release_wal()
 try:
  if not SAFE_MODE:
   c=store.connect(DB);c.execute('PRAGMA wal_checkpoint(TRUNCATE)');c.close()
 except Exception as e:log(f'checkpoint: {e!r}')
 try:
  if (read_instance() or {}).get('pid')==os.getpid():INSTANCE.unlink()
 except Exception:pass

if __name__=='__main__':
 try:raise SystemExit(main(sys.argv[1:]))
 except Exception as e:
  log(f'fatal: {e!r}');raise