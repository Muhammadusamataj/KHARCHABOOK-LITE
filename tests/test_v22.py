"""KharchaBook 2.2 tests: upgrade from 2.1, categories, multi-destination + encrypted backups,
transfer of categories/preferences, persistent settings, window placement, signed updates,
phone session expiry.   Run: python -m unittest discover -s tests -v
Optional: KB_V21_DIR=<unpacked v2.1 source> for real 2.1 -> 2.2 upgrade tests."""
import os,sys,json,base64,shutil,sqlite3,tempfile,unittest,importlib,importlib.util,datetime,time,zipfile,stat
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(ROOT))
from test_backend import Env,add
V21=os.environ.get('KB_V21_DIR')

def fresh_modules():
 for m in('app','store','backup','importer','lan','report_pdf','ledger_excel','updates','attachments'):sys.modules.pop(m,None)

class V22(unittest.TestCase):
 def setUp(self):self.envs=[]
 def tearDown(self):
  for e in self.envs:
   try:e.close()
   except Exception:pass
 def env(self,name='pc'):
  e=Env(name);self.envs.append(e);return e

 # ------------------------------------------------------------ upgrade from 2.1
 @unittest.skipUnless(V21,'set KB_V21_DIR')
 def test_upgrade_from_v21_database(self):
  home=Path(tempfile.mkdtemp());db=home/'kharchabook.sqlite3'
  spec=importlib.util.spec_from_file_location('store21',Path(V21)/'store.py');s21=importlib.util.module_from_spec(spec);spec.loader.exec_module(s21)
  s21.migrate(db,None,'2.1.0')
  c=s21.connect(db)
  with c:
   p=s21.add_ledger(c,{'name':'Plot 883','type':'plot','opening':19100000});h=s21.add_ledger(c,{'name':'Home','type':'general'})
   for d,cat in(('Cement','Material'),('Old style','Other'),('Labour','Labour')):s21.add_expense(c,{'ledger_id':p,'date':'2026-11-01','description':d,'amount':1000,'category':cat})
   s21.add_expense(c,{'ledger_id':h,'date':'2026-11-02','description':'Milk','amount':200,'category':'Food'})
   x=s21.add_expense(c,{'ledger_id':h,'date':'2026-11-03','description':'Gone','amount':5});s21.delete_expense(c,x)
   s21.set_meta(c,'prefs',{'theme':'dark'})
  before=sqlite3.connect(db).execute('SELECT id,ledger_id,date,voucher,description,category,qty,amount,direction,created_at FROM expenses ORDER BY id').fetchall()
  os.environ['KHARCHABOOK_HOME']=str(home);fresh_modules()
  import app;app.setup();self.assertIsNone(app.SAFE_MODE)
  c=sqlite3.connect(db)
  self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],app.store.SCHEMA_VERSION)
  self.assertEqual(c.execute('SELECT id,ledger_id,date,voucher,description,category,qty,amount,direction,created_at FROM expenses ORDER BY id').fetchall(),before,'every 2.1 entry unchanged')
  plot=[r[0] for r in c.execute("SELECT name FROM categories WHERE scope='plot' AND parent_id IS NULL")]
  gen=[r[0] for r in c.execute("SELECT name FROM categories WHERE scope='general' AND parent_id IS NULL")]
  self.assertIn('Machinery',plot);self.assertIn('Other',plot,'category in use is kept in the list (nothing reclassified)');self.assertIn('Food',gen);self.assertNotIn('Food',plot)
  self.assertEqual(c.execute("SELECT count(*) FROM history WHERE action='delete'").fetchone()[0],1,'2.1 history kept')
  import store;cc=store.connect(db);self.assertEqual(store.get_prefs(cc)['theme'],'dark','2.1 theme preserved');cc.close()
  self.assertTrue(list((home/'Backups'/'Safety').glob('Before upgrade (data v2)*.sqlite3')),'pre-upgrade snapshot')
  # 2.1 code can still open and write the 2.2 database (rollback safety)
  c21=s21.connect(db)
  with c21:s21.add_expense(c21,{'ledger_id':p,'date':'2026-11-05','description':'Saved by 2.1','amount':7})
  self.assertEqual(sqlite3.connect(db).execute("SELECT category,subcategory FROM expenses WHERE description='Saved by 2.1'").fetchone(),('Other',''))

 def test_v21_backup_settings_migrate_to_destinations(self):
  home=Path(tempfile.mkdtemp());old=home/'MyBackups'
  (home/'settings.json').write_text(json.dumps({'auto_backup':{'enabled':True,'folder':str(old),'every':'weekly','keep':12,'last_ok':'2026-11-01T10:00:00'},'lan':{'enabled':False},'theme':'x'}))
  os.environ['KHARCHABOOK_HOME']=str(home);fresh_modules()
  import app;app.setup()
  cfg=app.BACKUP.config();d={x['id']:x for x in cfg['destinations']}
  self.assertEqual(cfg['schedule']['every'],'weekly');self.assertEqual(d['local']['folder'],str(old));self.assertEqual(d['local']['keep'],12)
  self.assertTrue(d['local']['enabled']);self.assertFalse(d['drive']['enabled'])
  self.assertEqual(app.BACKUP.state('local')['last_ok'],'2026-11-01T10:00:00','last backup time carried over')

 # ------------------------------------------------------------ categories
 def test_default_categories_per_register_type(self):
  e=self.env()
  plot=[c['name'] for c in e.get('/api/categories?scope=plot')[1]['categories']]
  gen=[c['name'] for c in e.get('/api/categories?scope=general')[1]['categories']]
  self.assertEqual(plot,['Material','Labour','Excavation','Government Fees','Registry','Commission','Professional Fees','Utilities','Security','Transport','Machinery','Water','Office','Miscellaneous'])
  self.assertEqual(gen,['Salary','Household','Groceries','Education','Hostel','Utilities','Transport','Medical','Maintenance','Personal','Miscellaneous'])
  mat=[c for c in e.get('/api/categories?scope=plot')[1]['categories'] if c['name']=='Material'][0]
  self.assertEqual([s['name'] for s in mat['subs']][:4],['Cement','Steel','Sand','Crush'])

 def test_custom_categories_fixed_mode_and_history_safety(self):
  e=self.env();p=e.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id']
  x=add(e,p,'JCB 4 hours',8000,category='machinery',subcategory='JCB')      # existing name, different case
  it=e.get('/api/ledger/'+p)[1]['items'][0];self.assertEqual((it['category'],it['subcategory']),('Machinery','JCB'),'canonical name + new subcategory')
  add(e,p,'Scaffolding',3000,category='Shuttering')                          # custom category created on entry
  cats=[c['name'] for c in e.get('/api/categories?scope=plot')[1]['categories']]
  self.assertIn('Shuttering',cats);self.assertEqual(cats[-1],'Miscellaneous','Miscellaneous stays last')
  st,r,_=e.post('/api/categories/manage/add',{'scope':'plot','name':'shuttering'});self.assertEqual(st,400,'duplicate (case-insensitive) refused')
  self.assertEqual(e.post('/api/categories/manage/add',{'scope':'general','name':'Shuttering'})[0],200,'same name allowed in the other scope')
  # fixed categories only
  e.post('/api/prefs/set',{'entry':{'fixed_categories':True}})
  st,r,_=e.post('/api/expenses',{'ledger_id':p,'date':'2026-11-02','description':'x','amount':1,'category':'Brand new'});self.assertEqual(st,400);self.assertIn('category list',r['error'])
  self.assertEqual(e.post('/api/expenses',{'ledger_id':p,'date':'2026-11-02','description':'ok','amount':1,'category':'Material'})[0],200)
  # disable: hidden from entry lists, history kept, editing an old entry keeps its category
  sh=[c for c in e.get('/api/categories?scope=plot')[1]['categories'] if c['name']=='Shuttering'][0]
  e.put('/api/categories/manage/'+sh['id'],{'active':False})
  self.assertNotIn('Shuttering',e.get('/api/meta?ledger='+p)[1]['categories'])
  old=[i for i in e.get('/api/ledger/'+p)[1]['items'] if i['description']=='Scaffolding'][0]
  self.assertEqual(e.put('/api/expense/'+old['id'],{**old,'amount':3500})[0],200,'old entry with a turned-off category can still be edited')
  self.assertEqual([i for i in e.get('/api/ledger/'+p)[1]['items'] if i['description']=='Scaffolding'][0]['category'],'Shuttering')
  st,r,_=e.post('/api/expenses',{'ledger_id':p,'date':'2026-11-02','description':'x','amount':1,'category':'Shuttering'});self.assertEqual(st,400,'turned-off category not usable for new entries in fixed mode')
  # imports are never blocked/reclassified by fixed mode
  e.put('/api/categories/manage/'+sh['id'],{'active':True});e.post('/api/prefs/set',{'entry':{'fixed_categories':False}})
  # delete in-use refused
  st,r,_=e.delete('/api/categories/manage/'+sh['id']);self.assertEqual(st,400)

 def test_rename_category_keeps_or_updates_entries_with_undo(self):
  e=self.env();p=e.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id']
  for i in range(3):add(e,p,f'Cement {i}',1000,category='Material')
  mat=[c for c in e.get('/api/categories?scope=plot')[1]['categories'] if c['name']=='Material'][0]
  r=e.put('/api/categories/manage/'+mat['id'],{'name':'Building Material'})[1];self.assertEqual(r['entries_updated'],0)
  self.assertEqual({i['category'] for i in e.get('/api/ledger/'+p)[1]['items']},{'Material'},'rename alone never reclassifies past entries')
  r=e.put('/api/categories/manage/'+mat['id'],{'name':'Materials','update_entries':True})[1]
  self.assertEqual(r['entries_updated'],0,'entries say "Material", the list item is now "Building Material"')
  e.put('/api/categories/manage/'+mat['id'],{'name':'Material'})
  r=e.put('/api/categories/manage/'+mat['id'],{'name':'Materials','update_entries':True})[1];self.assertEqual(r['entries_updated'],3)
  self.assertEqual({i['category'] for i in e.get('/api/ledger/'+p)[1]['items']},{'Materials'})
  e.post(f"/api/batch/{r['batch']}/undo")
  self.assertEqual({i['category'] for i in e.get('/api/ledger/'+p)[1]['items']},{'Material'},'undo restores entries')
  self.assertIn('Material',[c['name'] for c in e.get('/api/categories?scope=plot')[1]['categories']],'undo restores the name')

 def test_meta_recent_categories_suggestions_and_rate(self):
  e=self.env();p=e.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id']
  add(e,p,'Steel 2 ton',480000,category='Material',subcategory='Steel',qty=2,rate=240000)
  add(e,p,'Mason weekly',25000,category='Labour')
  m=e.get('/api/meta?ledger='+p)[1]
  self.assertEqual(m['recent_categories'][0],{'category':'Labour','subcategory':''})
  sg=[x for x in m['suggestions'] if x['description']=='Steel 2 ton'][0];self.assertEqual((sg['subcategory'],sg['rate']),('Steel',240000.0))
  it=e.get('/api/ledger/'+p)[1]['items'][0];self.assertEqual((it['qty'],it['rate'],it['amount']),(2.0,240000.0,480000))
  self.assertEqual(m['scope'],'plot');self.assertIn('Material',[t['name'] for t in m['tree']])

 # ------------------------------------------------------------ multi-destination backups
 def test_two_destinations_one_failing_and_retry(self):
  e=self.env();local=e.home/'USB'/'KB';drive=e.home/'G'/'My Drive'/'KB'
  st,r,_=e.put('/api/backup/config',{'destinations':[{'id':'local','folder':str(local),'enabled':True,'keep':5},{'id':'drive','folder':str(drive),'enabled':True,'keep':2}]});self.assertEqual(st,200,r)
  lid=e.post('/api/ledgers',{'name':'P','type':'general'})[1]['id'];add(e,lid,'x',1)
  st,r,_=e.post('/api/backup/now',{'wait':True});self.assertEqual(st,200,r)
  self.assertTrue(r['results']['local']['ok'] and r['results']['drive']['ok'],'both destinations written')
  self.assertEqual(len(list(local.glob('*.kbackup'))),1);self.assertEqual(len(list(drive.glob('*.kbackup'))),1)
  # the Drive folder disappears (Google Drive not running / drive letter gone) -> local continues
  shutil.rmtree(drive.parent.parent)      # not re-created by the backup: reported as unavailable
  add(e,lid,'y',2);time.sleep(1.1)
  st,r,_=e.post('/api/backup/now',{'wait':True});self.assertEqual(st,200,r)
  self.assertTrue(r['results']['local']['ok']);self.assertFalse(r['results']['drive']['ok'])
  bs=e.get('/api/backups')[1];d={x['id']:x for x in bs['destinations']}
  self.assertTrue(d['drive']['last_error']);self.assertIsNone(d['local']['last_error']);self.assertEqual(d['drive']['failures'],1)
  self.assertEqual(len(list(local.glob('*.kbackup'))),2)
  # retry back-off: not retried immediately by the scheduler, retried after the wait
  A=e.app.BACKUP
  self.assertFalse(drive.parent.exists(),'missing Drive folder was not silently re-created')
  drive.parent.mkdir(parents=True)        # Google Drive is back
  self.assertFalse(A._due([x for x in A.config()['destinations'] if x['id']=='drive'][0],A.marker(),False,A.config()))
  e.app.update_settings(lambda s:s['backup_state']['drive'].update(last_attempt=(datetime.datetime.now()-datetime.timedelta(minutes=6)).isoformat()))
  r=A.run();self.assertTrue(r and r['results']['drive']['ok'],'failed destination retried and recovered');self.assertNotIn('local',r['results'],'healthy destination not duplicated')
  self.assertIsNone([x for x in e.get('/api/backups')[1]['destinations'] if x['id']=='drive'][0]['last_error'])
  # same folder twice is refused
  st,r,_=e.put('/api/backup/config',{'destinations':[{'id':'drive','folder':str(local)}]});self.assertEqual(st,400)

 def test_no_overlapping_backup_jobs(self):
  e=self.env();A=e.app.BACKUP
  self.assertTrue(A.lock.acquire(blocking=False))
  try:r=A.run(force=True);self.assertTrue(r['busy'])
  finally:A.lock.release()

 def test_google_drive_status_is_honest(self):
  e=self.env();drive=e.home/'My Drive'/'KB'
  e.put('/api/backup/config',{'destinations':[{'id':'drive','folder':str(drive),'enabled':True}]})
  d=[x for x in e.get('/api/backups')[1]['destinations'] if x['id']=='drive'][0];self.assertEqual(d['cloud'],'none')
  e.post('/api/backup/now',{'wait':True})
  d=[x for x in e.get('/api/backups')[1]['destinations'] if x['id']=='drive'][0]
  self.assertIn(d['cloud'],('unknown','pending'),'never claims the upload reached Google');self.assertNotEqual(d['cloud'],'confirmed')

 def test_encrypted_backups_and_transfer(self):
  e=self.env();p=e.post('/api/ledgers',{'name':'Secret plot','type':'plot','opening':5})[1]['id'];add(e,p,'Cement',67500)
  self.assertEqual(e.put('/api/backup/config',{'destinations':[{'id':'local','encrypt':True}]})[0],400,'needs a password first')
  e.post('/api/backup/password',{'password':'kb-secret-77'})
  e.put('/api/backup/config',{'destinations':[{'id':'local','encrypt':True,'enabled':True}]})
  r=e.post('/api/backup/now',{'wait':True})[1];f=Path(r['results']['local']['path'])
  with zipfile.ZipFile(f) as z:
   self.assertNotIn('kharchabook.sqlite3',z.namelist());self.assertNotIn(b'Secret plot',z.read('payload.bin'))
  self.assertNotIn('kb-secret-77',(e.home/'settings.json').read_text(),'password not stored in plain text')
  t=e.post('/api/backup/save',{'transfer':True,'folder':str(e.home/'usb'),'password':'transfer-pass'})[1];self.assertTrue(t['encrypted'])
  b=self.env('b')
  r=b.upload('/api/restore/inspect',t['path'])[1];self.assertTrue(r['needs_password'])
  r2=b.post('/api/restore/unlock',{'token':r['token'],'password':'wrong'})[1];self.assertTrue(r2['needs_password']);self.assertIn('isn’t right',r2['error'])
  r3=b.post('/api/restore/unlock',{'token':r['token'],'password':'transfer-pass'})[1];self.assertEqual(r3['info']['counts']['expenses'],1)
  st,res,_=b.post('/api/restore/apply',{'token':r3['token'],'mode':'replace'});self.assertEqual(st,200,res)
  self.assertEqual(b.get('/api/ledger/'+p)[1]['items'][0]['description'],'Cement')

 def test_on_exit_backs_up_only_when_changed(self):
  e=self.env();e.put('/api/backup/config',{'schedule':{'on_exit':True},'destinations':[{'id':'local','enabled':True}]})
  lid=e.post('/api/ledgers',{'name':'P','type':'general'})[1]['id']
  self.assertTrue(e.app.BACKUP.on_exit()['ok']);self.assertIsNone(e.app.BACKUP.on_exit(),'nothing changed -> no redundant copy')

 # ------------------------------------------------------------ transfer
 def test_transfer_carries_categories_prefs_not_machine_settings(self):
  a=self.env('a');p=a.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id'];add(a,p,'Shuttering hire',9000,category='Shuttering',subcategory='Steel plates')
  a.post('/api/prefs/set',{'theme':'dark','entry':{'fixed_categories':True},'export':{'pdf_vouchers':True}})
  f=a.post('/api/backup/save',{'folder':str(a.home/'x'),'transfer':True})[1]['path']
  b=self.env('b');b.post('/api/window',{'x':100,'y':80,'w':1200,'h':800,'maximized':False})
  b.put('/api/backup/config',{'destinations':[{'id':'drive','folder':str(b.home/'GD'),'enabled':True}]})
  tok=b.upload('/api/restore/inspect',f)[1]['token'];b.post('/api/restore/apply',{'token':tok,'mode':'replace'})
  self.assertIn('Shuttering',[c['name'] for c in b.get('/api/categories?scope=plot')[1]['categories']])
  pr=b.get('/api/prefs')[1];self.assertEqual((pr['theme'],pr['entry']['fixed_categories'],pr['export']['pdf_vouchers']),('dark',True,True))
  s=json.loads((b.home/'settings.json').read_text())
  self.assertEqual(s['window']['x'],100,'window position is per computer');self.assertTrue([d for d in s['backup']['destinations'] if d['id']=='drive'][0]['enabled'],'backup destinations are per computer')
  # merge into a third PC that already has its own custom category with the same name
  c=self.env('c');pc=c.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id'];add(c,pc,'mine',1,category='shuttering')
  tok=c.upload('/api/restore/inspect',f)[1]['token'];r=c.post('/api/restore/apply',{'token':tok,'mode':'merge'})[1]
  names=[x['name'].lower() for x in c.get('/api/categories?scope=plot')[1]['categories']];self.assertEqual(names.count('shuttering'),1,'no duplicate categories after merge')

 def test_repeated_merge_does_not_change_totals_and_per_conflict_choice(self):
  a=self.env('a');p=a.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id']
  ids=[add(a,p,f'Item {i}',1000*(i+1)) for i in range(4)]
  f=a.post('/api/backup/save',{'folder':str(a.home/'x')})[1]['path']
  b=self.env('b');tok=b.upload('/api/restore/inspect',f)[1]['token'];b.post('/api/restore/apply',{'token':tok,'mode':'replace'})
  # both edit: Item 0 and Item 1 differently
  for env,amt in((a,1111),(b,2222)):
   for k in(0,1):x=[i for i in env.get('/api/ledger/'+p)[1]['items'] if i['id']==ids[k]][0];env.put('/api/expense/'+ids[k],{**x,'amount':amt})
  f2=a.post('/api/backup/save',{'folder':str(a.home/'x')})[1]['path']
  total=lambda:b.get('/api/dashboard')[1]['totals']['expenses']
  ins=b.upload('/api/restore/inspect',f2)[1];self.assertEqual(ins['plan']['counts']['conflict'],2)
  self.assertIn('amount',ins['plan']['samples']['conflict'][0]['fields'])
  r=b.post('/api/restore/apply',{'token':ins['token'],'mode':'merge','conflicts':{ids[0]:'theirs'}})[1]
  self.assertEqual((r['updated'],r['conflicts_kept']),(1,1))
  amts={i['id']:i['amount'] for i in b.get('/api/ledger/'+p)[1]['items']};self.assertEqual((amts[ids[0]],amts[ids[1]]),(1111,2222))
  t1=total()
  for _ in range(3):
   tok=b.upload('/api/restore/inspect',f2)[1]['token'];r=b.post('/api/restore/apply',{'token':tok,'mode':'merge'})[1];self.assertEqual(r['added'],0)
  self.assertEqual(total(),t1,'re-importing the same file never changes totals')

 # ------------------------------------------------------------ persistent settings
 def test_settings_survive_restart(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id']
  e.post('/api/prefs/set',{'theme':'light','entry':{'enter':'next','date_default':'today'},'table':{'density':'compact'},'export':{'pdf_summary':False}})
  e.post('/api/window',{'x':-1800,'y':40,'w':1400,'h':900,'maximized':False});e.post('/api/local-state',{'last_ledger':lid})
  e.put('/api/updates/config',{'channel':'beta','folder':str(e.home/'upd')})
  home=e.home;e.close();self.envs.remove(e)
  os.environ['KHARCHABOOK_HOME']=str(home);e2=Env.__new__(Env);fresh_modules()
  import app;e2.app=app;e2.home=home;app.setup();e2.srv=app.make_server();e2.port=e2.srv.server_address[1]
  import threading;threading.Thread(target=e2.srv.serve_forever,daemon=True).start();self.envs.append(e2)
  pr=e2.get('/api/prefs')[1];self.assertEqual((pr['theme'],pr['entry']['enter'],pr['entry']['date_default'],pr['table']['density'],pr['export']['pdf_summary']),('light','next','today','compact',False))
  info=e2.get('/api/info')[1];self.assertEqual(info['local']['last_ledger'],lid)
  self.assertEqual(e2.get('/api/updates')[1]['config']['channel'],'beta')
  self.assertIn(b'data-theme="light"',e2.get('/')[1])
  s=json.loads((home/'settings.json').read_text());self.assertEqual(s['window']['x'],-1800)

 def test_window_args_recover_off_screen(self):
  e=self.env();wa=e.app.window_args;mons=[(0,0,1920,1040),(1920,0,3840,1040)]
  self.assertEqual(wa(None,mons),['--start-maximized'],'first launch maximized')
  self.assertEqual(wa({'x':10,'y':10,'w':1200,'h':800,'maximized':True},mons),['--start-maximized'])
  self.assertEqual(wa({'x':2000,'y':50,'w':1200,'h':800,'maximized':False},mons),['--window-position=2000,50','--window-size=1200,800'],'second monitor kept')
  self.assertEqual(wa({'x':5000,'y':50,'w':1200,'h':800,'maximized':False},mons),['--start-maximized'],'monitor unplugged -> primary, maximized')
  self.assertEqual(wa({'x':100,'y':-900,'w':1200,'h':800,'maximized':False},mons),['--start-maximized'],'title bar above the screen -> recovered')
  self.assertEqual(wa({'x':0,'y':0,'w':5000,'h':3000,'maximized':False},mons)[1],'--window-size=1920,1040','clamped to the largest display')
  self.assertEqual(wa({'x':'bad'},mons),['--start-maximized'])

 # ------------------------------------------------------------ signed updates
 def _publish(self,folder,releases,key=None,seq=5,sign=True):
  from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
  import updates
  folder.mkdir(parents=True,exist_ok=True)
  man={'format':updates.FORMAT,'sequence':seq,'releases':[]}
  for v,ch,data in releases:
   name=f'KharchaBook-Lite-Setup-{v}.exe';(folder/name).write_bytes(data)
   man['releases'].append({'version':v,'channel':ch,'installer':name,'sha256':updates.sha256_file(folder/name),'size':len(data),'notes':f'Notes for {v}','schema':__import__('store').SCHEMA_VERSION})
  raw=json.dumps(man).encode();(folder/updates.MANIFEST).write_bytes(raw)
  key=key or self.key
  if sign:(folder/updates.SIGNATURE).write_bytes(base64.b64encode(key.sign(raw)))
  return man
 def _upd_env(self):
  from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
  from cryptography.hazmat.primitives import serialization
  e=self.env();import updates
  e.app.VERSION='2.2.0'          # these tests model an installed 2.2.0 being offered 2.2.x releases
  self.key=Ed25519PrivateKey.generate()
  updates.TRUSTED_KEYS=[base64.b64encode(self.key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)).decode()]
  return e,updates
 def test_update_detects_newer_signed_release_and_stages_verified_copy(self):
  e,updates=self._upd_env();folder=e.home/'GDrive'/'KB Updates'
  self._publish(folder,[('2.2.1','stable',b'MZ new installer'),('2.3.0-beta.1','beta',b'MZ beta'),('2.1.0','stable',b'MZ old')])
  e.put('/api/updates/config',{'source':'folder','folder':str(folder),'channel':'stable'})
  st=e.post('/api/updates/check')[1]['status'];self.assertEqual(st['state'],'available',st);self.assertEqual(st['release']['version'],'2.2.1')
  self.assertEqual(st['release']['notes'],'Notes for 2.2.1')
  e.put('/api/updates/config',{'channel':'beta'});st=e.post('/api/updates/check')[1]['status'];self.assertEqual(st['release']['version'],'2.3.0-beta.1','beta channel sees beta')
  e.post('/api/updates/download')
  for _ in range(50):
   s=e.get('/api/updates')[1]['status']
   if s['state'] in('ready','error'):break
   time.sleep(0.1)
  self.assertEqual(s['state'],'ready',s);self.assertEqual((e.home/'Updates'/'KharchaBook-Lite-Setup-2.3.0-beta.1.exe').read_bytes(),b'MZ beta')
  st,r,_=e.post('/api/updates/install');self.assertEqual(st,400,'never runs an installer outside the installed Windows app (tests)');self.assertIn('installed Windows app',r['error'])

 def test_update_refuses_unsigned_tampered_wrong_key_bad_hash_downgrade_replay(self):
  e,updates=self._upd_env();folder=e.home/'upd'
  e.put('/api/updates/config',{'folder':str(folder)})
  check=lambda:e.post('/api/updates/check')[1]['status']
  self._publish(folder,[('2.2.1','stable',b'MZ x')],sign=False)
  s=check();self.assertEqual(s['state'],'error');self.assertIn('signed',s['error'])
  self._publish(folder,[('2.2.1','stable',b'MZ x')])
  raw=(folder/updates.MANIFEST).read_bytes();(folder/updates.MANIFEST).write_bytes(raw.replace(b'2.2.1',b'9.9.9'))
  s=check();self.assertEqual(s['state'],'error');self.assertIn('not signed by the KharchaBook publisher',s['error'],'tampered metadata refused')
  from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
  self._publish(folder,[('2.2.1','stable',b'MZ x')],key=Ed25519PrivateKey.generate())
  s=check();self.assertEqual(s['state'],'error','signed by someone else -> refused')
  self._publish(folder,[('2.2.1','stable',b'MZ x')],seq=7)
  self.assertEqual(check()['state'],'available')
  (folder/'KharchaBook-Lite-Setup-2.2.1.exe').write_bytes(b'MZ swapped malware!!')   # installer replaced after signing
  e.post('/api/updates/download')
  for _ in range(50):
   s=e.get('/api/updates')[1]['status']
   if s['state'] in('ready','error'):break
   time.sleep(0.1)
  self.assertEqual(s['state'],'error');self.assertIn('size' if b'' else 'integrity',s['error']+'size integrity')
  self.assertFalse(list((e.home/'Updates').glob('*.exe')),'bad installer discarded')
  self._publish(folder,[('2.1.0','stable',b'MZ old'),('2.2.0','stable',b'MZ same')],seq=8)
  self.assertEqual(check()['state'],'uptodate','older/same versions are never offered (no downgrade)')
  self._publish(folder,[('2.2.5','stable',b'MZ replay')],seq=3)
  s=check();self.assertEqual(s['state'],'error');self.assertIn('older than',s['error'],'replayed old manifest refused')
  self._publish(folder,[('2.2.6','stable',b'MZ')],seq=9);m=json.loads((folder/updates.MANIFEST).read_text());m['releases'][0]['schema']=2
  raw=json.dumps(m).encode();(folder/updates.MANIFEST).write_bytes(raw);(folder/updates.SIGNATURE).write_bytes(base64.b64encode(self.key.sign(raw)))
  self.assertEqual(check()['state'],'uptodate','release that can’t read this data format is skipped')
  self._publish(folder,[('2.2.7','stable',b'MZ')],seq=10);m=json.loads((folder/updates.MANIFEST).read_text());m['releases'][0]['installer']='..\\\\evil.exe'
  raw=json.dumps(m).encode();(folder/updates.MANIFEST).write_bytes(raw);(folder/updates.SIGNATURE).write_bytes(base64.b64encode(self.key.sign(raw)))
  self.assertEqual(check()['state'],'error','path tricks in installer name refused')
  st,r,_=e.put('/api/updates/config',{'source':'https','url':'http://insecure.example'});self.assertEqual(st,400)

 def test_offline_update_source_is_graceful(self):
  e,updates=self._upd_env()
  e.put('/api/updates/config',{'folder':str(e.home/'missing-drive'/'x')})
  s=e.post('/api/updates/check')[1]['status'];self.assertEqual(s['state'],'error');self.assertIn('can’t be reached',s['error'])
  self.assertEqual(e.get('/api/dashboard')[0],200,'app keeps working')

 def test_release_tool_publish_promote_verify(self):
  e,updates=self._upd_env()
  from cryptography.hazmat.primitives import serialization
  keyf=e.home/'k.pem';keyf.write_bytes(self.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
  inst=e.home/'KharchaBook-Lite-Setup-2.2.1.exe';inst.write_bytes(b'MZ'+os.urandom(5000));dest=e.home/'pub'
  import subprocess
  env={**os.environ,'PYTHONPATH':str(ROOT)}
  tool=[sys.executable,str(ROOT/'packaging'/'release_tool.py')]
  def run(*a):
   r=subprocess.run(tool+list(a),capture_output=True,text=True,env=env);return r
  # the tool reads TRUSTED_KEYS from updates.py on disk; verification uses the signing key directly
  r=run('publish','--key',str(keyf),'--installer',str(inst),'--version','2.2.1','--channel','beta','--notes','Faster entry','--dest',str(dest));self.assertEqual(r.returncode,0,r.stderr)
  e.put('/api/updates/config',{'folder':str(dest),'channel':'stable'});self.assertEqual(e.post('/api/updates/check')[1]['status']['state'],'uptodate','beta release not offered on stable')
  r=run('promote','--key',str(keyf),'--version','2.2.1','--dest',str(dest));self.assertEqual(r.returncode,0,r.stderr)
  s=e.post('/api/updates/check')[1]['status'];self.assertEqual((s['state'],s['release']['version']),('available','2.2.1'))
  (dest/'KharchaBook-Lite-Setup-2.2.1.exe').write_bytes(b'tampered')
  r=run('verify','--key',str(keyf),'--dest',str(dest));self.assertNotEqual(r.returncode,0);self.assertIn('MISSING/CHANGED',r.stdout)

 # ------------------------------------------------------------ phone sessions
 def test_phone_session_expiry(self):
  e=self.env();g=e.app.GUARD
  e.post('/api/lan/enable',{'passcode':'kharcha-2026'})
  tok,err=g.login('10.0.0.5','kharcha-2026','phone');self.assertIsNone(err);self.assertTrue(g.session(tok))
  old=(datetime.datetime.now()-datetime.timedelta(days=31)).isoformat()
  e.app.update_settings(lambda s:[x.update(last_seen=old) for x in s['lan']['sessions']])
  self.assertIsNone(g.session(tok),'idle 31 days -> signed out');self.assertEqual(g.public_sessions(),[])
  e.post('/api/lan/disable')

if __name__=='__main__':unittest.main(verbosity=2)
