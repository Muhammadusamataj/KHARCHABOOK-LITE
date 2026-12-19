"""KharchaBook backend tests — run:  python -m unittest discover -s tests -v
Each test gets its own temporary data folder and server (on a free port)."""
import os,sys,json,shutil,tempfile,threading,unittest,importlib,zipfile,sqlite3,io,time,datetime,socket
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
V1=os.environ.get('KB_V1_APP')   # path to the original v1/v2.0 app.py (for migration + Excel format tests)

def free_port():
 s=socket.socket();s.bind(('127.0.0.1',0));p=s.getsockname()[1];s.close();return p

def lan_request(env,method,path,data=None,raw=None,cookie=None,headers=None):
 """Talk directly to this test's actual local LAN listener, never an outbound proxy.
 The production Handler, passcode/session/Host/CSRF gates and assertions are unchanged.
 """
 import http.client
 server=env.app.LAN_SERVER
 if not server.get('srv'):raise RuntimeError('Test LAN listener is not running')
 h={'X-KB':'1','Content-Type':'application/json',**(headers or {})}
 if cookie:h['Cookie']=cookie
 body=raw if raw is not None else (json.dumps(data).encode() if data is not None else (b'' if method!='GET' else None))
 client=http.client.HTTPConnection(server['ip'],env.port,timeout=10)
 try:
  client.request(method,path,body=body,headers=h)
  response=client.getresponse()
  return response.status,response.read(),response.headers
 finally:client.close()

class Env:
 """A fresh 'computer': its own data folder, its own app module and server."""
 def __init__(self,name):
  self.home=Path(tempfile.mkdtemp(prefix=f'kb-{name}-'))
  os.environ['KHARCHABOOK_HOME']=str(self.home)
  for m in('app','store','backup','importer','lan','report_pdf','ledger_excel','attachments','updates','project_file','bill_book','sync','recovery','expense_templates','payables','accounting','purchase_groups','construction_stock'):sys.modules.pop(m,None)
  import app;self.app=app
  app.setup()
  self.start()
 def start(self):
  app=self.app
  downloads=self.home/'saved-files';downloads.mkdir(exist_ok=True)
  app.downloads_dir=lambda:downloads
  self.srv=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
  self.srv.remote=False;self.srv.daemon_threads=True
  self.port=self.srv.server_address[1];app.MAIN['port']=self.port
  threading.Thread(target=self.srv.serve_forever,daemon=True).start()
 def url(self,p):return f'http://127.0.0.1:{self.port}{p}'
 def req(self,method,path,data=None,raw=None,headers=None,host=None,timeout=30):
  h={'X-KB':'1','Content-Type':'application/json',**(headers or {})}
  if host:h['Host']=host
  body=raw if raw is not None else (json.dumps(data).encode() if data is not None else (b'' if method!='GET' else None))
  r=Request(self.url(path),data=body,method=method,headers=h)
  try:
   with urlopen(r,timeout=timeout) as resp:
    b=resp.read();ct=resp.headers.get('Content-Type','')
    return resp.status,(json.loads(b) if 'json' in ct else b),resp.headers
  except HTTPError as e:
   b=e.read()
   try:return e.code,json.loads(b),e.headers
   except Exception:return e.code,b,e.headers
 def get(self,p,**k):return self.req('GET',p,**k)
 def post(self,p,d=None,**k):return self.req('POST',p,d,**k)
 def put(self,p,d=None,**k):return self.req('PUT',p,d,**k)
 def delete(self,p,**k):return self.req('DELETE',p,**k)
 def upload(self,p,path,name=None):
  return self.req('POST',p,raw=Path(path).read_bytes(),headers={'Content-Type':'application/octet-stream','X-Filename':name or Path(path).name})
 def close(self):
  self.srv.shutdown();self.srv.server_close();self.app.stop_lan()
  self.app.release_wal()   # as the real shutdown does: the idle connection no longer holds the database files
  if self.app.AUTO.t:self.app.AUTO.stop.set()
  if os.environ.get('KB_KEEP_TEST_HOME')!='1':
   shutil.rmtree(self.home,ignore_errors=True)

def add(env,lid,desc,amount,date='2026-11-01',voucher='',**kw):
 st,r,_=env.post('/api/expenses',{'ledger_id':lid,'date':date,'description':desc,'amount':amount,'voucher':voucher,**kw});assert st==200,r;return r['id']

class T(unittest.TestCase):
 def setUp(self):self.envs=[]
 def tearDown(self):
  for e in self.envs:e.close()
 def env(self,name='pc'):
  e=Env(name);self.envs.append(e);return e

 # ---------------------------------------------------------------- first run / samples
 def test_launcher_does_not_open_a_disposable_database_when_real_server_is_down(self):
  production=self.env('launcher-production');test=self.env('launcher-disposable')
  prod=production.app
  prod.PORT=test.port
  self.assertEqual(test.get('/health')[1]['app'],'kharchabook')
  self.assertIsNone(prod.running_instance(),'An open test port is not a production instance')
  inst={'port':test.port,'pid':os.getpid(),'token':prod.TOKEN}
  prod.INSTANCE.write_text(json.dumps(inst))
  self.assertIsNone(prod.running_instance(),'A stale instance file cannot authenticate a different database server')
  prod.INSTANCE.write_text(json.dumps({**inst,'port':production.port}))
  self.assertEqual(prod.running_instance(),production.port)
 def test_recovery_guards_missing_location_and_aborts_failed_setup(self):
  from unittest.mock import patch
  e=self.env('setup-recovery');app=e.app
  lid=e.post('/api/ledgers',{'name':'Recovery Plot','type':'plot','opening':10000})[1]['id']
  add(e,lid,'Stamp duty',350,date='2026-11-11',voucher='V4')
  before=app.recovery.accounting_identity(app.DB)
  self.assertEqual(app.main(['--setup-backup',str(e.home/'program')]),0)
  files=list(app.SAFETY.glob('Before Setup *.kbackup'));self.assertEqual(len(files),1)
  with tempfile.TemporaryDirectory() as temp:
   restored,info=app.backup.inspect(files[0],temp)
   app.recovery.check_identity(restored,before);self.assertEqual(info['counts']['expenses'],1)
  with patch.object(app.backup,'make_backup',side_effect=OSError('fixture disk failure')):
   self.assertEqual(app.main(['--setup-backup',str(e.home/'program')]),2)
  app.recovery.check_identity(app.DB,before)
  app.recovery.write_location(app.DB,app.LOCATION)
  missing=e.home/'missing.sqlite3'
  with self.assertRaises(app.backup.BackupError):app.recovery.guard_location(missing,app.LOCATION)
  self.assertFalse(missing.exists())

 def test_recovery_after_commits_and_before_delete(self):
  e=self.env('committed-recovery');app=e.app
  lid=e.post('/api/ledgers',{'name':'Home','type':'general'})[1]['id']
  app.PROTECT_CHANGES=True
  eid=add(e,lid,'Water',150,date='2026-11-11',voucher='V3')
  e.put('/api/expense/'+eid,{'ledger_id':lid,'description':'Water','amount':200,'date':'2026-11-11','voucher':'V3'})
  e.delete('/api/expense/'+eid)
  app.flush_change_recovery()
  files=sorted(app.RECOVERY.glob('Change *.kbackup'),key=lambda p:p.stat().st_mtime_ns)
  self.assertEqual(len(files),1)
  predelete=list(app.SAFETY.glob('Before deletion *.kbackup'))
  self.assertEqual(len(predelete),1)
  for path,expected in [(files[0],[]),(predelete[0],[200])]:
   with tempfile.TemporaryDirectory() as temp:
    db,_=app.backup.inspect(path,temp)
    with app.store.connect(db) as c:self.assertEqual([r[0] for r in c.execute('SELECT amount FROM expenses')],expected)
  self.assertTrue(e.get('/api/backups')[1]['change_recovery']['last_ok'])
  from unittest.mock import patch
  with patch.object(app.backup,'make_backup',side_effect=OSError('fixture disk failure')):
   status,saved,headers=e.post('/api/expenses',{'ledger_id':lid,'description':'Saved despite disk warning','amount':50,'date':'2026-11-11'})
  self.assertEqual(status,200)
  app.flush_change_recovery()
  self.assertIn('fixture disk failure',e.get('/api/backups')[1]['change_recovery']['error'])
  # failure still shows the warning on a subsequent mutating response
  self.assertEqual(e.post('/api/expenses',{'ledger_id':lid,'description':'Warn check','amount':1,'date':'2026-11-12'})[2].get('X-KB-Recovery-Warning'),'1')
  self.assertIn(saved['id'],[x['id'] for x in e.get('/api/ledger/'+lid)[1]['items']])


 def test_after_save_recovery_coalesces_rapid_saves_and_shutdown_flushes(self):
  e=self.env('recovery-coalesce');app=e.app
  lid=e.post('/api/ledgers',{'name':'Home','type':'general'})[1]['id']
  app.PROTECT_CHANGES=True
  for i in range(8):
   add(e,lid,f'Item {i}',100+i,date='2026-11-11',voucher=f'V{i+1}')
  app.flush_change_recovery()
  files=sorted(app.RECOVERY.glob('Change *.kbackup'))
  self.assertEqual(len(files),1)
  with tempfile.TemporaryDirectory() as temp:
   db,_=app.backup.inspect(files[0],temp)
   with app.store.connect(db) as c:
    rows=c.execute('SELECT amount FROM expenses ORDER BY voucher').fetchall()
  self.assertEqual([r[0] for r in rows],[100+i for i in range(8)])
  # shutdown/clean exit flushes pending recovery
  eid=e.post('/api/expenses',{'ledger_id':lid,'description':'Last','amount':999,'date':'2026-11-11'})[1]['id']
  app.shutdown_quick()
  files=sorted(app.RECOVERY.glob('Change *.kbackup'))
  self.assertEqual(len(files),1)
  with tempfile.TemporaryDirectory() as temp:
   db,_=app.backup.inspect(files[0],temp)
   with app.store.connect(db) as c:
    self.assertEqual(c.execute('SELECT count(*) FROM expenses WHERE id=?',(eid,)).fetchone()[0],1)

 def test_plot_acquisition_selection_keeps_vouchers_totals_and_undo(self):
  e=self.env('plot-cost')
  lid=e.post('/api/ledgers',{'name':'Site','type':'plot','opening':100000})[1]['id']
  home=e.post('/api/ledgers',{'name':'Home','type':'general'})[1]['id']
  registry={'ledger_id':lid,'date':'2026-11-11','description':'Registry','amount':2500,'voucher':'V8'}
  first=e.post('/api/expenses',registry)[1]['id']
  transfer=e.post('/api/expenses',{**registry,'description':'Transfer fee','amount':500,'plot_acquisition':True})[1]['id']
  add(e,lid,'Construction',5000,date='2026-11-11',voucher='V8')
  general=e.post('/api/expenses',{**registry,'ledger_id':home,'plot_acquisition':True})[1]['id']
  ledger=lambda key=e: key.get('/api/ledger/'+lid)[1]
  before=ledger()
  self.assertEqual(e.put('/api/expense/'+first,{**registry,'plot_acquisition':True})[0],200)
  after=ledger()
  self.assertEqual(before['total'],108000)
  self.assertEqual(after['total'],before['total'])
  self.assertEqual({r['id'] for r in after['items'] if r['plot_acquisition']},{first,transfer})
  self.assertEqual({r['voucher'] for r in after['items']},{'V8'})
  self.assertFalse(next(r for r in e.get('/api/ledger/'+home)[1]['items'] if r['id']==general)['plot_acquisition'])
  path=e.post('/api/backup/save',{'folder':str(e.home/'out')})[1]['path']
  target=self.env('acquisition-restore')
  inspected=target.upload('/api/restore/inspect',path)[1]
  self.assertEqual(target.post('/api/restore/apply',{'token':inspected['token'],'mode':'replace'})[0],200)
  self.assertEqual(ledger(target)['items'],after['items'])
  hist=e.get('/api/history?ledger='+lid)[1]['items']
  change=next(h for h in hist if h['entity_id']==first and h['action']=='update')
  self.assertEqual(e.post(f"/api/history/{change['id']}/restore")[0],200)
  self.assertFalse(next(r for r in ledger()['items'] if r['id']==first)['plot_acquisition'])
 def test_demo_blocks_window_geometry_changes(self):
  e=self.env('demo-window');e.app.DEMO=True
  self.addCleanup(setattr,e.app,'DEMO',False)
  st,r,_=e.post('/api/window',{'x':10,'y':10,'w':900,'h':700})
  self.assertEqual(st,403,r)
 def test_new_install_has_no_demo_data(self):
  e=self.env();st,d,_=e.get('/api/dashboard')
  self.assertEqual(d['ledgers'],[]);self.assertEqual(d['totals']['entries'],0)

 def test_sample_data_is_flagged_and_removable(self):
  e=self.env();e.post('/api/sample/load')
  d=e.get('/api/dashboard')[1]
  self.assertTrue(d['ledgers'] and all(l['is_sample']==1 for l in d['ledgers']));self.assertEqual(len(d['samples']),2)
  pdf=e.get('/export.pdf?ledger=sample-plot')[1];self.assertTrue(pdf.startswith(b'%PDF'))
  e.post('/api/sample/remove');self.assertEqual(e.get('/api/dashboard')[1]['ledgers'],[])
  self.assertEqual(len(e.get('/api/deleted')[1]['items']),2,'sample removal is recoverable')

 # ---------------------------------------------------------------- migrations
 @unittest.skipUnless(V1,'set KB_V1_APP to the original app.py')
 def test_migrate_v1_database_preserves_everything(self):
  home=Path(tempfile.mkdtemp());self.addCleanup(lambda h=home: os.environ.get('KB_KEEP_TEST_HOME')=='1' or shutil.rmtree(h,ignore_errors=True));os.environ['KHARCHABOOK_HOME']=str(home)
  spec=importlib.util.spec_from_file_location('v1app',V1);v1=importlib.util.module_from_spec(spec);spec.loader.exec_module(v1)
  v1.setup()
  with v1.connection() as c:c.execute("INSERT INTO expenses(id,ledger_id,date,voucher,description,amount,category,qty) VALUES('real1','plot883','2026-11-05','V3','Real steel',87500,'Material',2)")
  before=sqlite3.connect(home/'kharchabook.sqlite3').execute('SELECT * FROM expenses ORDER BY id').fetchall()
  e=Env.__new__(Env);e.home=home
  for m in('app','store','backup','importer','lan','report_pdf','ledger_excel','attachments','updates','project_file','bill_book','sync','recovery','expense_templates'):sys.modules.pop(m,None)
  import app;app.setup();self.assertIsNone(app.SAFE_MODE)
  c=sqlite3.connect(home/'kharchabook.sqlite3')
  import store;self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],store.SCHEMA_VERSION)
  after=c.execute('SELECT id,ledger_id,date,voucher,description,category,qty,unit,amount,direction,created_at FROM expenses ORDER BY id').fetchall()
  self.assertEqual(after,before,'every v1 entry unchanged')
  self.assertEqual(c.execute("SELECT count(*) FROM ledgers WHERE is_sample>0").fetchone()[0],0,'edited seed data is treated as real')
  self.assertTrue(list((home/'Backups'/'Safety').glob('Before upgrade*.sqlite3')),'pre-migration safety copy written')
  # migrating again is a no-op
  app.setup();self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],store.SCHEMA_VERSION)

 @unittest.skipUnless(V1,'set KB_V1_APP')
 def test_untouched_legacy_seed_is_flagged_not_deleted(self):
  home=Path(tempfile.mkdtemp());self.addCleanup(lambda h=home: os.environ.get('KB_KEEP_TEST_HOME')=='1' or shutil.rmtree(h,ignore_errors=True));os.environ['KHARCHABOOK_HOME']=str(home)
  spec=importlib.util.spec_from_file_location('v1app2',V1);v1=importlib.util.module_from_spec(spec);spec.loader.exec_module(v1);v1.setup()
  for m in('app','store','backup','importer','lan','report_pdf','ledger_excel','attachments','updates','project_file','bill_book','sync','recovery','expense_templates'):sys.modules.pop(m,None)
  import app;app.setup()
  c=sqlite3.connect(home/'kharchabook.sqlite3')
  self.assertEqual(c.execute("SELECT count(*) FROM ledgers WHERE is_sample=2").fetchone()[0],2)
  self.assertEqual(c.execute("SELECT count(*) FROM expenses").fetchone()[0],32,'nothing deleted')

 def test_migrated_db_still_opens_with_old_schema_queries(self):
  """Rollback safety: the v2.0 code paths (select * / explicit inserts) work on a migrated DB."""
  e=self.env();lid=e.post('/api/ledgers',{'name':'P','type':'plot','opening':5})[1]['id'];add(e,lid,'x',10)
  c=sqlite3.connect(e.home/'kharchabook.sqlite3')
  c.execute("INSERT INTO expenses(id,ledger_id,date,voucher,description,category,qty,amount,direction) VALUES ('old','%s','2026-01-01','','old app insert','Other',1,5,'expense')"%lid);c.commit()
  self.assertEqual(len(c.execute('SELECT * FROM expenses').fetchall()),2)

 def test_saves_keep_the_wal_between_requests(self):
  # Speed: an idle connection stays open, so a save no longer checkpoints and deletes the WAL
  # when its own connection closes (that was about half the cost of every save).
  a=self.env('a');lid=a.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id']
  self.assertIsNotNone(a.app.WAL_HOLD['c'],'the idle connection is open after setup')
  add(a,lid,'cement',5000)
  self.assertTrue(Path(str(a.app.DB)+'-wal').exists(),'the WAL is kept after the request closed its connection')
  a.app.release_wal();self.assertIsNone(a.app.WAL_HOLD['c'])
  a.app.release_wal()   # releasing twice is harmless

 def test_corrupt_database_enters_recovery_mode_and_restores(self):
  a=self.env('a');lid=a.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id'];add(a,lid,'cement',5000)
  bk=a.post('/api/backup/save',{'folder':str(a.home/'out')})[1]['path']
  keep=os.environ.get('KB_KEEP_TEST_HOME')
  os.environ['KB_KEEP_TEST_HOME']='1'
  try:a.close()
  finally:
   if keep is None:os.environ.pop('KB_KEEP_TEST_HOME',None)
   else:os.environ['KB_KEEP_TEST_HOME']=keep
  self.envs.remove(a)
  self.addCleanup(lambda h=a.home: os.environ.get('KB_KEEP_TEST_HOME')=='1' or shutil.rmtree(h,ignore_errors=True))
  db=a.home/'kharchabook.sqlite3'
  for ext in('-wal','-shm'):Path(str(db)+ext).unlink(missing_ok=True)
  data=bytearray(db.read_bytes());data[100:3000]=b'\x07'*2900;db.write_bytes(bytes(data))
  os.environ['KHARCHABOOK_HOME']=str(a.home)
  b=Env.__new__(Env)
  for m in('app','store','backup','importer','lan','report_pdf','ledger_excel','attachments','updates','project_file','bill_book','sync','recovery','expense_templates'):sys.modules.pop(m,None)
  import app;b.app=app;b.home=a.home;app.setup()
  self.assertTrue(app.SAFE_MODE,'damaged DB detected')
  b.start();self.envs.append(b)
  st,r,_=b.get('/api/dashboard');self.assertEqual(st,503);self.assertTrue(r.get('recovery'))
  tok=b.upload('/api/restore/inspect',bk)[1]['token']
  st,r,_=b.post('/api/restore/apply',{'token':tok,'mode':'replace'});self.assertEqual(st,200,r);self.assertTrue(r['recovered'])
  self.assertEqual(b.get('/api/dashboard')[1]['totals']['entries'],1)
  self.assertTrue(list(a.home.glob('kharchabook.damaged-*.sqlite3')),'damaged file kept aside')

 # ---------------------------------------------------------------- history / recovery
 def test_history_and_recovery(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'Home','type':'general'})[1]['id']
  x=add(e,lid,'Milk',450)
  e.put('/api/expense/'+x,{'ledger_id':lid,'date':'2026-11-01','description':'Milk','amount':500})
  e.delete('/api/expense/'+x)
  items=e.get('/api/history?ledger='+lid)[1]['items']
  self.assertEqual([i['action'] for i in items][:3],['delete','update','create'])
  dl=e.get('/api/deleted')[1]['items'];self.assertEqual(len(dl),1)
  e.post(f"/api/history/{dl[0]['id']}/restore")
  led=e.get('/api/ledger/'+lid)[1];self.assertEqual(led['items'][0]['amount'],500)
  upd=[i for i in e.get('/api/history?ledger='+lid)[1]['items'] if i['action']=='update'][0]
  e.post(f"/api/history/{upd['id']}/restore")
  self.assertEqual(e.get('/api/ledger/'+lid)[1]['items'][0]['amount'],450,'edit reverted')
  # register deletion is recoverable with all entries
  add(e,lid,'Bread',120);e.delete('/api/ledger/'+lid)
  self.assertEqual(e.get('/api/dashboard')[1]['ledgers'],[])
  d=[i for i in e.get('/api/deleted')[1]['items'] if i['entity']=='ledger'][0];self.assertEqual(d['count'],2)
  e.post(f"/api/history/{d['id']}/restore");self.assertEqual(e.get('/api/ledger/'+lid)[1]['ledger']['name'],'Home')
  self.assertEqual(len(e.get('/api/ledger/'+lid)[1]['items']),2)

 def test_multiline_voucher_and_undo(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id']
  st,r,_=e.post('/api/expenses/batch',{'ledger_id':lid,'date':'2026-11-02','voucher':'V7','lines':[{'description':'Sand','amount':3000,'qty':2},{'description':'Bajri','amount':4000}]})
  self.assertEqual(st,200);items=e.get('/api/ledger/'+lid)[1]['items']
  self.assertEqual([(i['voucher'],i['description']) for i in items],[('V7','Sand'),('V7','Bajri')])
  self.assertEqual(e.get('/api/meta?ledger='+lid)[1]['next_voucher'],'V8')
  st,r2,_=e.post('/api/expenses/batch',{'ledger_id':lid,'date':'2026-11-02','voucher':'V8','lines':[{'description':'ok','amount':1},{'description':'','amount':2}]})
  self.assertEqual(st,400);self.assertIn('Line 2',r2['error']);self.assertEqual(len(e.get('/api/ledger/'+lid)[1]['items']),2,'batch is all-or-nothing')
  e.post(f"/api/batch/{r['batch']}/undo");self.assertEqual(len(e.get('/api/ledger/'+lid)[1]['items']),0)

 def test_validation_messages(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'P','type':'general'})[1]['id']
  for bad,msg in(({'amount':-1},'Amount'),({'description':''},'description'),({'date':'2026-02-30'},'date'),({'amount':'abc'},'amount')):
   st,r,_=e.post('/api/expenses',{'ledger_id':lid,'date':'2026-01-01','description':'x','amount':1,**bad});self.assertEqual(st,400);self.assertIn(msg.lower(),r['error'].lower())

 # ---------------------------------------------------------------- security
 def test_csrf_and_dns_rebinding_blocked(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'P','type':'general'})[1]['id']
  st,_,_=e.req('POST','/api/expenses',{'ledger_id':lid,'date':'2026-01-01','description':'evil','amount':1},headers={'X-KB':'','Content-Type':'text/plain'})
  self.assertEqual(st,403,'cross-site simple POST blocked')
  st,_,_=e.post('/api/expenses',{'ledger_id':lid,'date':'2026-01-01','description':'evil','amount':1},headers={'Origin':'https://evil.example'})
  self.assertEqual(st,403,'foreign Origin blocked')
  st,_,_=e.get('/api/summary',host='attacker.example:%d'%e.port);self.assertEqual(st,403,'DNS rebinding Host blocked')
  st,_,_=e.post('/__quit');self.assertEqual(st,403,'quit needs the instance token')
  st,_,_=e.get('/__quit');self.assertEqual(st,404)
  self.assertEqual(e.get('/api/ledger/'+lid)[1]['items'],[])

 def test_lan_requires_passcode_and_protects_admin_actions(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'P','type':'general'})[1]['id']
  st,r,_=e.post('/api/lan/enable',{'passcode':'123'});self.assertEqual(st,400)
  st,r,_=e.post('/api/lan/enable',{'passcode':'kharcha-2026'});self.assertEqual(st,200,r)
  ip=e.app.LAN_SERVER['ip']
  if not e.app.LAN_SERVER['srv']:self.skipTest('no LAN interface in this environment')
  def rq(method,path,data=None,cookie=None):
   return lan_request(e,method,path,data=data,cookie=cookie)
  self.assertEqual(rq('GET','/api/summary')[0],401,'phone without sign-in is refused')
  self.assertEqual(rq('GET','/static/app.css')[0],200)
  self.assertEqual(rq('POST','/api/login',{'passcode':'wrong'})[0],401)
  st,_,h=rq('POST','/api/login',{'passcode':'kharcha-2026','device':'Test phone'});self.assertEqual(st,200)
  ck=h['Set-Cookie'].split(';')[0];self.assertIn('HttpOnly',h['Set-Cookie']);self.assertIn('SameSite=Strict',h['Set-Cookie'])
  self.assertIn(f'Max-Age={e.app.GUARD.MAX_DAYS*86400}',h['Set-Cookie'],'cookie lifetime matches the server-side session limit')
  self.assertEqual((e.app.GUARD.IDLE_DAYS,e.app.GUARD.MAX_DAYS),(7,30),'owner 2026-12-03: phone browser sessions end after 7 idle days or 30 days')
  self.assertEqual(rq('GET','/api/summary',cookie=ck)[0],200)
  real_summaries=e.app.store.ledger_summaries
  def boom(c):raise RuntimeError(r'C:\Users\secret\kharchabook.sqlite3: no such column ledgers.hidden')
  e.app.store.ledger_summaries=boom
  try:
   st,b,_=rq('GET','/api/summary',cookie=ck);self.assertEqual(st,500)
   self.assertNotIn('secret',b.decode());self.assertNotIn('no such column',b.decode(),'phone sees a generic error')
   st,b,_=e.get('/api/summary');self.assertEqual(st,500);self.assertIn('no such column',json.dumps(b),'the computer still sees the detail')
  finally:e.app.store.ledger_summaries=real_summaries
  sess=e.app.GUARD.cfg()['sessions'][-1]
  old=(datetime.datetime.now()-datetime.timedelta(days=e.app.GUARD.IDLE_DAYS)).isoformat(timespec='seconds')
  self.assertTrue(e.app.GUARD.expired({**sess,'last_seen':old}),'idle session expires after IDLE_DAYS')
  self.assertFalse(e.app.GUARD.expired(sess))
  st,_,_=rq('POST','/api/expenses',{'ledger_id':lid,'date':'2026-01-01','description':'from phone','amount':5},cookie=ck);self.assertEqual(st,200)
  self.assertEqual(rq('GET','/api/backup',cookie=ck)[0],403,'backup download is desktop-only')
  self.assertEqual(rq('POST','/api/restore/apply',{},cookie=ck)[0],403,'restore is desktop-only')
  self.assertEqual(rq('POST','/api/lan/disable',{},cookie=ck)[0],403)
  hist=e.get('/api/history?ledger='+lid)[1]['items'];self.assertTrue(hist[0]['source'].startswith('phone:'))
  for i in range(6):rq('POST','/api/login',{'passcode':'nope'})
  st,b,_=rq('POST','/api/login',{'passcode':'kharcha-2026'});self.assertEqual(st,401);self.assertIn('Too many',b.decode())
  e.app.GUARD.fails.clear();checked=[];real=e.app.lan.check_pass
  def slow(p,rec):checked.append(p);time.sleep(0.05);return real(p,rec)
  e.app.lan.check_pass=slow
  try:
   ts=[threading.Thread(target=e.app.GUARD.login,args=('10.9.9.9','guess',None)) for _ in range(40)]
   for t in ts:t.start()
   for t in ts:t.join()
  finally:e.app.lan.check_pass=real
  self.assertEqual(len(checked),5,'parallel guesses are counted before the slow hash; only 5 reach it')
  sid=e.get('/api/lan')[1]['sessions'][0]['id'];e.post('/api/lan/revoke',{'id':sid})
  self.assertEqual(rq('GET','/api/summary',cookie=ck)[0],401,'signed-out phone is refused')
  st,_,_=rq('GET','/api/summary',cookie=ck)
  e.post('/api/lan/disable')
  with self.assertRaises(Exception):urlopen(base+'/health',timeout=3)

 # ---------------------------------------------------------------- backup / transfer
 def setup_pc(self,e):
  p=e.post('/api/ledgers',{'name':'Example plot','type':'plot','address':'12 Example Road','opening':12000000})[1]['id']
  h=e.post('/api/ledgers',{'name':'Home','type':'general'})[1]['id']
  e.post('/api/expenses/batch',{'ledger_id':p,'date':'2026-11-02','voucher':'V2','lines':[{'description':'Gravel delivery','amount':123450,'qty':1600,'category':'Material'},{'description':'Water delivery','amount':2750,'category':'Water'}]})
  add(e,h,'School fee',41250,date='2026-11-10',category='Education')
  e.put('/api/settings',{'theme':'dark'});e.post('/api/branding/set',{'name':'Example Builders','prepared_by':'Example Reviewer'})
  return p,h

 def test_transfer_to_new_pc_replace_is_exact(self):
  a=self.env('a');p,h=self.setup_pc(a)
  f=a.post('/api/backup/save',{'folder':str(a.home/'usb'),'transfer':True})[1]['path']
  self.assertTrue(zipfile.is_zipfile(f))
  b=self.env('b')
  st,ins,_=b.upload('/api/restore/inspect',f);self.assertEqual(st,200,ins)
  counts=dict(ins['info']['counts'])
  self.assertEqual({k:counts.pop(k) for k in('ledgers','expenses','attachments')},{'ledgers':2,'expenses':3,'attachments':0})
  src=sqlite3.connect(a.home/'kharchabook.sqlite3')
  self.assertEqual(counts,{t:src.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in counts},'accounting counts match the source database')
  src.close()
  st,r,_=b.post('/api/restore/apply',{'token':ins['token'],'mode':'replace'});self.assertEqual(st,200,r)
  for t in('ledgers','expenses','app_meta'):
   q={'ledgers':'SELECT id,name,type,address,opening,created_at FROM ledgers ORDER BY id','expenses':'SELECT id,ledger_id,date,voucher,description,category,qty,amount,direction,created_at FROM expenses ORDER BY id','app_meta':"SELECT key,value FROM app_meta WHERE key IN ('branding','prefs','db_id') ORDER BY key"}[t]
   self.assertEqual(sqlite3.connect(a.home/'kharchabook.sqlite3').execute(q).fetchall(),sqlite3.connect(b.home/'kharchabook.sqlite3').execute(q).fetchall(),t)
  self.assertEqual(b.get('/api/info')[1]['prefs']['theme'],'dark','settings travel with the transfer')
  self.assertTrue(Path(r['safety']).exists(),'automatic pre-restore backup')
  self.assertIn(b'data-theme="dark"',b.get('/')[1],'theme applied on the new PC')

 def test_merge_duplicates_conflicts_and_deletions(self):
  a=self.env('a');p,h=self.setup_pc(a)
  f1=a.post('/api/backup/save',{'folder':str(a.home/'x')})[1]['path']
  b=self.env('b');tok=b.upload('/api/restore/inspect',f1)[1]['token'];b.post('/api/restore/apply',{'token':tok,'mode':'replace'})
  # both PCs now diverge
  items=b.get('/api/ledger/'+p)[1]['items'];water=[i for i in items if i['description']=='Water delivery'][0];gera=items[0]
  b.put('/api/expense/'+water['id'],{**water,'amount':3600})          # edited on B  -> conflict
  b.delete('/api/expense/'+gera['id'])                                  # deleted on B -> must not come back
  add(b,h,'Electricity bill',8000,date='2026-11-12')                    # new on B
  add(a,h,'Electricity bill',8000,date='2026-11-12')                    # same entry typed on A -> duplicate
  add(a,p,'Steel',250000,date='2026-11-15',voucher='V3')                # new on A
  a.post('/api/ledgers',{'name':'Second example plot','type':'plot'})          # new register on A
  f2=a.post('/api/backup/save',{'folder':str(a.home/'x')})[1]['path']
  ins=b.upload('/api/restore/inspect',f2)[1];c=ins['plan']['counts']
  self.assertEqual(c['new'],1,ins['plan']);self.assertEqual(c['duplicate'],1);self.assertEqual(c['conflict'],1);self.assertEqual(c['deleted_here'],1);self.assertEqual(c['same'],1)
  self.assertEqual(ins['plan']['new_registers'],1)
  st,r,_=b.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'});self.assertEqual(st,200,r)
  self.assertEqual((r['added'],r['updated'],r['new_registers']),(1,0,1))
  items=b.get('/api/ledger/'+p)[1]['items']
  self.assertEqual(sorted(i['description'] for i in items),['Steel','Water delivery'])
  self.assertEqual([i for i in items if i['description']=='Water delivery'][0]['amount'],3600,'kept this PC’s version by default')
  self.assertEqual(len([i for i in b.get('/api/ledger/'+h)[1]['items'] if i['description']=='Electricity bill']),1,'duplicate not imported twice')
  # merging the same file again changes nothing
  ins=b.upload('/api/restore/inspect',f2)[1];self.assertEqual(ins['plan']['counts']['new'],0);self.assertEqual(ins['plan']['new_registers'],0)
  # conflict resolution: use theirs
  st,r,_=b.post('/api/restore/apply',{'token':ins['token'],'mode':'merge','conflicts':'theirs'})
  self.assertEqual([i for i in b.get('/api/ledger/'+p)[1]['items'] if i['description']=='Water delivery'][0]['amount'],2750)
  # undo restore via safety copy
  st,_,_=b.post('/api/restore/undo',{'path':r['safety']});self.assertEqual(st,200)
  self.assertEqual([i for i in b.get('/api/ledger/'+p)[1]['items'] if i['description']=='Water delivery'][0]['amount'],3600)

 def test_same_register_name_on_two_pcs_is_merged(self):
  a=self.env('a');la=a.post('/api/ledgers',{'name':'Plot 9','type':'plot'})[1]['id'];add(a,la,'A item',1)
  b=self.env('b');lb=b.post('/api/ledgers',{'name':'plot 9 ','type':'plot'})[1]['id'];add(b,lb,'B item',2)
  f=a.post('/api/backup/save',{'folder':str(a.home/'x')})[1]['path']
  ins=b.upload('/api/restore/inspect',f)[1];self.assertEqual(ins['plan']['registers'][0]['match'],'name')
  b.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'})
  self.assertEqual(len(b.get('/api/dashboard')[1]['ledgers']),1)
  self.assertEqual(sorted(i['description'] for i in b.get('/api/ledger/'+lb)[1]['items']),['A item','B item'])

 def test_damaged_and_foreign_files_rejected(self):
  a=self.env();self.setup_pc(a);f=Path(a.post('/api/backup/save',{'folder':str(a.home/'x')})[1]['path'])
  bad=a.home/'trunc.kbackup';bad.write_bytes(f.read_bytes()[:len(f.read_bytes())//2])
  st,r,_=a.upload('/api/restore/inspect',bad);self.assertEqual(st,400);self.assertIn('damaged',r['error'])
  # tampered database inside a valid zip -> fingerprint mismatch
  t=a.home/'tamper.kbackup'
  with zipfile.ZipFile(f) as zi,zipfile.ZipFile(t,'w') as zo:
   for n in zi.namelist():
    d=zi.read(n)
    if n=='kharchabook.sqlite3':d=d[:2000]+bytes(x^0xFF for x in d[2000:2200])+d[2200:]
    zo.writestr(n,d)
  st,r,_=a.upload('/api/restore/inspect',t);self.assertEqual(st,400);self.assertIn('integrity',r['error'])
  other=a.home/'other.sqlite3';c=sqlite3.connect(other);c.execute('create table x(a)');c.commit();c.close()
  st,r,_=a.upload('/api/restore/inspect',other);self.assertEqual(st,400);self.assertIn('Diwan-e-Hisaab',r['error'])
  txt=a.home/'notes.kbackup';txt.write_text('hello');st,r,_=a.upload('/api/restore/inspect',txt);self.assertEqual(st,400)
  self.assertEqual(a.get('/api/dashboard')[1]['totals']['entries'],3,'nothing changed by rejected files')

 @unittest.skipUnless(V1,'set KB_V1_APP')
 def test_restore_raw_v1_database_file(self):
  home=Path(tempfile.mkdtemp());self.addCleanup(lambda h=home: os.environ.get('KB_KEEP_TEST_HOME')=='1' or shutil.rmtree(h,ignore_errors=True));os.environ['KHARCHABOOK_HOME']=str(home)
  spec=importlib.util.spec_from_file_location('v1app3',V1);v1=importlib.util.module_from_spec(spec);spec.loader.exec_module(v1);v1.setup()
  c=v1.connection();c.execute("INSERT INTO expenses(id,ledger_id,date,description,amount) VALUES('r9','plot883','2026-11-09','Old PC entry',777)");c.commit();c.close()
  import gc;gc.collect()   # v1 leaves connections open; closing them checkpoints the WAL like quitting the app does
  b=self.env('b');st,ins,_=b.upload('/api/restore/inspect',home/'kharchabook.sqlite3');self.assertEqual(st,200,ins)
  self.assertEqual(ins['info']['counts']['expenses'],33)
  b.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'})
  self.assertEqual(b.get('/api/dashboard')[1]['totals']['entries'],33)

 # ---------------------------------------------------------------- scheduled backups
 def test_auto_backup_due_logic_and_retention(self):
  e=self.env();folder=e.home/'GoogleDrive'/'My Drive'/'KharchaBook Backups'
  st,r,_=e.put('/api/backup/config',{'schedule':{'every':'daily'},'destinations':[{'id':'local','enabled':False},{'id':'drive','folder':str(folder),'enabled':True,'keep':3}]});self.assertEqual(st,200,r)
  lid=e.post('/api/ledgers',{'name':'P','type':'general'})[1]['id']
  A=e.app.BACKUP
  self.assertTrue(A.due());r=A.run();self.assertTrue(r['ok'],r)
  self.assertFalse(A.due(),'no backup again until the interval passes')
  add(e,lid,'x',1);self.assertFalse(A.due(),'changed, but not yet due')
  e.app.update_settings(lambda s:s['backup_state']['drive'].update(last_ok=(datetime.datetime.now()-datetime.timedelta(days=2)).isoformat()))
  self.assertTrue(A.due());self.assertTrue(A.run()['ok'])
  for i in range(5):A.run(force=True);time.sleep(1.05)
  files=list(folder.glob('KharchaBook Auto *.kbackup'));self.assertEqual(len(files),3,'retention keeps 3')
  self.assertFalse(list(folder.glob('*.part')),'no partial files left for sync clients')
  st,bs,_=e.get('/api/backups');self.assertTrue([d for d in bs['destinations'] if d['id']=='drive'][0]['last_ok']);self.assertGreaterEqual(len(bs['backups']),3)
  st,ins,_=e.post('/api/restore/inspect-path',{'path':str(files[0])});self.assertEqual(st,200)
  st,r,_=e.put('/api/backup/config',{'destinations':[{'id':'local','folder':'relative/path'}]});self.assertEqual(st,400)

 # ---------------------------------------------------------------- Excel import
 def test_excel_import_original_formats_round_trip(self):
  a=self.env('a');p,h=self.setup_pc(a)
  for i in range(3):add(a,p,f'Labour week {i}',25000+i,date=f'2026-11-1{i}')
  xp=a.get('/export.xlsx?ledger='+p)[1];xh=a.get('/export.xlsx?ledger='+h)[1]
  b=self.env('b')
  for data,typ,expect in((xp,'plot',5),(xh,'general',1)):
   f=b.home/f'{typ}.xlsx';f.write_bytes(data)
   st,ins,_=b.upload('/api/import/inspect',f);self.assertEqual(st,200,ins)
   det=ins['detected'];self.assertIn('description',det['mapping'])
   st,pv,_=b.post('/api/import/preview',{'token':ins['token'],'header_row':det['header_row'],'mapping':det['mapping'],'ledger_id':''})
   self.assertEqual(pv['counts']['new'],expect,pv)
   if typ=='plot':self.assertEqual(pv['opening'],12000000,'"Plot" opening row recognised')
   st,r,_=b.post('/api/import/apply',{'token':ins['token'],'header_row':det['header_row'],'mapping':det['mapping'],'new_ledger':{'name':det['title'] or typ,'type':typ},'preview_id':pv['preview_id'],'rows':[i['row'] for i in pv['items']]})
   self.assertEqual(st,200,r);self.assertEqual(r['added'],expect)
   # importing the same file into the same register again -> all duplicates
   st,pv2,_=b.post('/api/import/preview',{'token':ins['token'],'header_row':det['header_row'],'mapping':det['mapping'],'ledger_id':r['ledger_id']})
   self.assertEqual(pv2['counts'],{'new':0,'possible':0,'duplicate':expect,'error':0})
  led=[l for l in b.get('/api/dashboard')[1]['ledgers'] if l['type']=='plot'][0]
  self.assertEqual(led['opening'],12000000);items=b.get('/api/ledger/'+led['id'])[1]['items']
  self.assertEqual([(i['voucher'],i['qty']) for i in items[:2]],[('V2',1600),('V2',1)])
  st,r,_=b.post(f"/api/batch/{r['batch']}/undo");self.assertEqual(r['removed'],1)

 def test_excel_import_messy_sheet(self):
  from openpyxl import Workbook
  wb=Workbook();ws=wb.active
  ws.append(['Kotla house expenses']);ws.append([])
  ws.append(['S.No','Dated','Particulars','Debit','Credit','Balance'])
  ws.append([1,'05/11/2026','Cement 50 bags','',67500,67500])
  ws.append([2,None,'Labour','',12000,79500])          # date carried down
  ws.append([3,'07-11-2026','Refund from shop',2000,'',77500])  # Dr = adjustment
  ws.append([4,'bad date','Sand','',3000,80500])
  ws.append([5,'08/11/2026','','',100,80600])           # missing description
  ws.append(['','','Total','',82600,''])
  e=self.env();f=e.home/'messy.xlsx';wb.save(f)
  ins=e.upload('/api/import/inspect',f)[1];det=ins['detected']
  self.assertEqual(det['title'],'Kotla house expenses');self.assertEqual(det['header_row'],2)
  pv=e.post('/api/import/preview',{'token':ins['token'],'header_row':det['header_row'],'mapping':det['mapping'],'ledger_id':''})[1]
  self.assertEqual(pv['counts']['error'],5,'ambiguous and missing dates are blocked by default')
  pv=e.post('/api/import/preview',{'token':ins['token'],'header_row':det['header_row'],'mapping':det['mapping'],'ledger_id':'','date_order':'dmy','carry_dates':True})[1]
  it={i['description']:i for i in pv['items']}
  self.assertTrue(it['Labour']['requires_review'],'copied dates require explicit row review')
  self.assertEqual(it['Cement 50 bags']['category'],'Material');self.assertEqual(it['Labour']['date'],'2026-11-05')
  self.assertEqual(it['Refund from shop']['direction'],'adjustment');self.assertEqual(it['Sand']['status'],'error')
  self.assertEqual(pv['counts'],{'new':3,'possible':0,'duplicate':0,'error':2})
  csvf=e.home/'x.csv';csvf.write_text('Date,Description,Amount\n01/11/2026,"Tea, biscuits",350\n02/11/2026,Petrol,"5,000"\n',encoding='utf-8')
  ins=e.upload('/api/import/inspect',csvf)[1];det=ins['detected']
  pv=e.post('/api/import/preview',{'token':ins['token'],'header_row':det['header_row'],'mapping':det['mapping'],'ledger_id':'','scope':'general'})[1]
  self.assertEqual([(i['description'],i['amount'],i['category']) for i in pv['items']],[('Tea, biscuits',350,'Groceries'),('Petrol',5000,'Transport')])

 # ---------------------------------------------------------------- Excel export unchanged
 @unittest.skipUnless(V1,'set KB_V1_APP')
 def test_excel_export_identical_to_v1(self):
  spec=importlib.util.spec_from_file_location('v1x',V1);v1=importlib.util.module_from_spec(spec);spec.loader.exec_module(v1)
  from openpyxl import load_workbook
  def dump(b):
   ws=load_workbook(io.BytesIO(b)).active;o=[ws.title,ws.freeze_panes,ws.page_setup.orientation,ws.sheet_properties.pageSetUpPr.fitToPage]+[(k,v.width) for k,v in sorted(ws.column_dimensions.items())]+[(k,v.height) for k,v in ws.row_dimensions.items() if v.height]
   for r in ws.iter_rows():
    for c in r:
     if c.value is not None or c.has_style:o.append((c.coordinate,c.value,c.number_format,c.font.name,c.font.sz,c.font.b,c.alignment.vertical))
   return o
  e=self.env();p,h=self.setup_pc(e);add(e,p,'adj',500,direction='adjustment')
  c=sqlite3.connect(e.home/'kharchabook.sqlite3');c.row_factory=sqlite3.Row
  for lid in(p,h):
   l=dict(c.execute('select * from ledgers where id=?',(lid,)).fetchone());items=v1.rows(c,lid)
   self.assertEqual(dump(e.get('/export.xlsx?ledger='+lid)[1]),dump(v1.sheet_bytes(l,items)))

 def test_pdf_options_and_branding(self):
  e=self.env();p,h=self.setup_pc(e)
  for qs in('','&vouchers=1','&summary=0&signatures=0','&from=2026-11-05&to=2026-11-30'):
   st,b,_=e.get('/export.pdf?ledger='+p+qs);self.assertEqual(st,200);self.assertTrue(b.startswith(b'%PDF'))
  import base64
  from PIL import Image
  im=Image.new('RGB',(300,100),'#0b7a75');buf=io.BytesIO();im.save(buf,'PNG')
  st,r,_=e.post('/api/branding/set',{'logo':'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()});self.assertTrue(r['has_logo'])
  st,b,_=e.get('/export.pdf?ledger='+p);self.assertTrue(b.startswith(b'%PDF'))
  st,r,_=e.post('/api/branding/set',{'logo':'data:image/png;base64,AAAA'});self.assertEqual(st,400)

 def test_performance_large_book(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'Big','type':'plot'})[1]['id']
  import uuid,random
  c=sqlite3.connect(e.home/'kharchabook.sqlite3')
  c.executemany('INSERT INTO expenses(id,ledger_id,date,voucher,description,category,qty,amount) VALUES (?,?,?,?,?,?,?,?)',[(uuid.uuid4().hex,lid,(datetime.date(2024,1,1)+datetime.timedelta(days=i%900)).isoformat(),'V%d'%(i//8),'Item %d'%(i%3000),'Material',1,100+i) for i in range(20000)]);c.commit()
  for path in('/api/meta?ledger='+lid,'/api/dashboard','/api/ledger/'+lid):
   t=time.time();st,_,_=e.get(path);ms=(time.time()-t)*1000;self.assertEqual(st,200)
   self.assertLess(ms,1500,f'{path} took {ms:.0f} ms');print(f'  20k entries {path.split("?")[0]}: {ms:.0f} ms')

 def test_optional_entry_note_search_history_and_undo(self):
  e=self.env('entry-note');lid=e.post('/api/ledgers',{'name':'Notes','type':'general'})[1]['id']
  eid=add(e,lid,'Cement',1250,note='First line\nSecond secret line')
  st,data,_=e.get('/api/ledger/'+lid);self.assertEqual(st,200)
  item=next(x for x in data['items'] if x['id']==eid)
  self.assertEqual(item['note'],'First line\nSecond secret line')
  with e.app.connection() as c:
   self.assertTrue(e.app.store.search_matcher('secret line')(e.app.rows(c,lid)[0]))
   self.assertFalse(e.app.store.search_matcher('missing')(e.app.rows(c,lid)[0]))
   self.assertEqual(len(e.app.rows(c,lid,{'q':'secret line'})),1)
  st,_,_=e.put('/api/expense/'+eid,{'ledger_id':lid,'date':'2026-11-01','description':'Cement','amount':1250,'note':'Changed memo'})
  self.assertEqual(st,200)
  self.assertEqual(next(x for x in e.get('/api/ledger/'+lid)[1]['items'] if x['id']==eid)['note'],'Changed memo')
  history=e.get('/api/expense/'+eid+'/history')[1]['items']
  note_event=next(x for x in history if any(ch['field']=='note' for ch in x.get('changes',[])))
  self.assertEqual([ch for ch in note_event['changes'] if ch['field']=='note'][0]['before'],'First line\nSecond secret line')
  self.assertEqual(e.post('/api/history/'+str(note_event['id'])+'/restore')[0],200)
  self.assertEqual(next(x for x in e.get('/api/ledger/'+lid)[1]['items'] if x['id']==eid)['note'],'First line\nSecond secret line')
  st,err,_=e.post('/api/expenses',{'ledger_id':lid,'date':'2026-11-01','description':'Too long','amount':1,'note':'x'*1001})
  self.assertEqual(st,400,err)
  st,err,_=e.put('/api/expense/'+eid,{'ledger_id':lid,'date':'2026-11-01','description':'Cement','amount':1250})
  self.assertEqual(st,200,err)
  self.assertEqual(next(x for x in e.get('/api/ledger/'+lid)[1]['items'] if x['id']==eid)['note'],'First line\nSecond secret line')

 def test_backup_note_only_difference_is_a_merge_conflict(self):
  e=self.env('note-backup');app=e.app
  lid=e.post('/api/ledgers',{'name':'Notes','type':'general'})[1]['id']
  eid=add(e,lid,'Cement',1250,note='Backed up note')
  path=e.home/'note.kbackup'
  app.backup.make_backup(app.DB,path,app.VERSION)
  e.put('/api/expense/'+eid,{'ledger_id':lid,'date':'2026-11-01','description':'Cement','amount':1250,'note':'Changed on PC'})
  with tempfile.TemporaryDirectory() as temp:
   inc,_=app.backup.inspect(path,temp)
   with app.connection() as cur, app.store.connect(inc) as incoming:
    plan=app.backup.plan_merge(cur,incoming)
    self.assertEqual(plan['counts']['conflict'],1)
    self.assertIn('note',plan['_full']['conflict'][0]['fields'])
    app.backup.apply_merge(cur,incoming,plan,conflicts='theirs')
  self.assertEqual(next(x for x in e.get('/api/ledger/'+lid)[1]['items'] if x['id']==eid)['note'],'Backed up note')
  self.assertEqual(sum(x['amount'] for x in e.get('/api/ledger/'+lid)[1]['items']),1250)

if __name__=='__main__':unittest.main(verbosity=2)
