"""KharchaBook 2.3 tests: bill & receipt attachments — storage, validation, viewing, recovery,
backups (plain + encrypted), restore/transfer/merge, phone upload, Excel unchanged.
Run: python -m unittest discover -s tests -v"""
import os,sys,io,json,shutil,sqlite3,unittest,zipfile,hashlib,time,datetime
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(ROOT))
from test_backend import Env,add,lan_request

def jpeg(w=1200,h=1600,seed=1,quality=88):
 from PIL import Image,ImageDraw
 im=Image.new('RGB',(w,h),(250,250,245));d=ImageDraw.Draw(im)
 for i in range(40):d.text((40,40+i*36),f'ALI TRADERS  Cement 50 bags  Rs {seed*1000+i:,}',fill=(20,20,20))
 b=io.BytesIO();im.save(b,'JPEG',quality=quality);return b.getvalue()
def png(seed=2):
 from PIL import Image
 im=Image.new('RGBA',(300,200),(seed*40%255,120,90,255));b=io.BytesIO();im.save(b,'PNG');return b.getvalue()
def webp():
 from PIL import Image
 im=Image.new('RGB',(320,240),(10,120,200));b=io.BytesIO();im.save(b,'WEBP');return b.getvalue()
def pdf(text='Invoice 42'):
 from reportlab.pdfgen import canvas
 b=io.BytesIO();c=canvas.Canvas(b,invariant=1);c.drawString(72,720,text);c.showPage();c.save();return b.getvalue()

class V23(unittest.TestCase):
 def setUp(self):self.envs=[]
 def tearDown(self):
  for e in self.envs:
   try:e.close()
   except Exception:pass
 def env(self,name='pc'):
  e=Env(name);self.envs.append(e);return e
 def up(self,e,eid,data,name):
  return e.req('POST',f'/api/expense/{eid}/attachments',raw=data,headers={'Content-Type':'application/octet-stream','X-Filename':name})
 def save(self,e,dest,password=None):
  st,r,_=e.post('/api/backup/save',{'folder':str(e.home/'out'),**({'password':password} if password else {})})
  if st==200:shutil.move(r['path'],dest)
  return st,r,None
 def setup_book(self,e):
  lid=e.post('/api/ledgers',{'name':'Plot 883','type':'plot','opening':1000})[1]['id']
  a=add(e,lid,'Cement 50 bags',67500,voucher='V1',category='Material');b=add(e,lid,'Labour week 1',25000,category='Labour')
  return lid,a,b

 def test_attach_photo_multiple_pdf_view_download_and_counts(self):
  e=self.env();lid,a,b=self.setup_book(e)
  st,r1,_=self.up(e,a,jpeg(),'bill photo.jpg');self.assertEqual(st,201,r1)
  self.assertEqual((r1['mime'],r1['name'],r1['width'],r1['height']),('image/jpeg','bill photo.jpg',1200,1600))
  st,r2,_=self.up(e,a,png(),'receipt.PNG');self.assertEqual(st,201,r2)
  st,r3,_=self.up(e,a,webp(),'r.webp');self.assertEqual(st,201,r3)
  st,r4,_=self.up(e,b,pdf(),'Invoice 42.pdf');self.assertEqual(st,201,r4);self.assertEqual(r4['mime'],'application/pdf')
  items=e.get(f'/api/expense/{a}/attachments')[1]['items'];self.assertEqual([x['name'] for x in items],['bill photo.jpg','receipt.png','r.webp'])
  led=e.get('/api/ledger/'+lid)[1]['items'];self.assertEqual({x['id']:x['att'] for x in led},{a:3,b:1})
  st,data,h=e.get('/api/attachment/'+r1['id']);self.assertEqual(st,200);self.assertEqual(data,jpeg());self.assertEqual(h['Content-Type'],'image/jpeg')
  self.assertIn('inline',h['Content-Disposition']);self.assertEqual(h['Cross-Origin-Resource-Policy'],'same-origin');self.assertIn('sandbox',h['Content-Security-Policy'])
  st,data,h=e.get('/api/attachment/'+r4['id']+'?download=1');self.assertEqual(data,pdf());self.assertIn('attachment;',h['Content-Disposition']);self.assertEqual(h['Content-Type'],'application/pdf')
  st,th,h=e.get('/api/attachment/'+r1['id']+'/thumb');self.assertEqual(st,200);self.assertEqual(h['Content-Type'],'image/jpeg');self.assertLess(len(th),len(jpeg()))
  self.assertEqual(e.get('/api/attachment/'+r4['id']+'/thumb')[0],404,'no thumbnail for PDFs (icon in the UI)')
  # files are content-addressed in the app's own folder; the same bill twice is stored once
  st,r5,_=self.up(e,b,jpeg(),'same bill again.jpg');self.assertEqual(st,201)
  self.assertEqual(r5['sha256'],r1['sha256']);self.assertNotEqual(r5['id'],r1['id'])
  files=[p for p in (e.home/'Attachments').glob('??/*') if not p.name.endswith('.part')];self.assertEqual(len(files),4)
  self.assertTrue(all(p.name.split('.')[0]==hashlib.sha256(p.read_bytes()).hexdigest() for p in files))
  # receipts ZIP for a register
  st,z,h=e.get('/export.receipts.zip?ledger='+lid);self.assertEqual(st,200)
  self.assertEqual(len(zipfile.ZipFile(io.BytesIO(z)).namelist()),5)

 def test_validation_rejects_unsafe_and_broken_files(self):
  e=self.env();lid,a,b=self.setup_book(e)
  bad=[(b'MZ\x90\x00'+b'\x00'*200,'bill.jpg'),(b'<html><script>alert(1)</script></html>','bill.png'),(b'%PDF-1.4\n1 0 obj<</S/JavaScript/JS(app.alert(1))>>endobj\n%%EOF','x.pdf'),
       (b'%PDF-1.4 no end','cut.pdf'),(jpeg()[:5000],'truncated.jpg'),(b'','empty.jpg'),(png(),'x.exe'),(b'\x00\x00\x00\x18ftypheic'+b'\x00'*100,'IMG_1.HEIC')]
  for data,name in bad:
   st,r,_=self.up(e,a,data,name);self.assertEqual(st,400,(name,r));self.assertTrue(r['error'])
  st,r,_=e.req('POST',f'/api/expense/{a}/attachments',raw=b'0'*(25*1024*1024+1),headers={'X-Filename':'big.jpg','Content-Type':'application/octet-stream'})
  self.assertEqual(st,400);self.assertIn('too large',r['error'])
  self.assertEqual(self.up(e,'nope',jpeg(),'a.jpg')[0],404)
  self.assertEqual(e.get('/api/attachment/../../kharchabook.sqlite3')[0],404)
  self.assertEqual(e.get(f'/api/expense/{a}/attachments')[1]['items'],[],'nothing stored for refused files')
  self.assertEqual([p for p in (e.home/'Attachments').glob('??/*')],[])

 def test_remove_recover_replace_and_survive_restart(self):
  e=self.env();lid,a,b=self.setup_book(e)
  r1=self.up(e,a,jpeg(),'bill.jpg')[1];r2=self.up(e,a,pdf(),'inv.pdf')[1]
  self.assertEqual(e.delete('/api/attachment/'+r1['id'])[0],200)
  self.assertEqual(len(e.get(f'/api/expense/{a}/attachments')[1]['items']),1)
  dl=[x for x in e.get('/api/deleted')[1]['items'] if x['entity']=='attachment'];self.assertEqual(len(dl),1);self.assertIn('bill.jpg',dl[0]['summary'])
  self.assertEqual(e.get('/api/attachment/'+r1['id'])[0],200,'a removed receipt can still be viewed until purged')
  st,r,_=e.post(f"/api/history/{dl[0]['id']}/restore");self.assertEqual(st,200,r)
  self.assertEqual(len(e.get(f'/api/expense/{a}/attachments')[1]['items']),2)
  # replace = new file in, old one to Recently Deleted (one step)
  st,r3,_=e.req('POST',f"/api/attachment/{r2['id']}/replace",raw=pdf('Invoice 42 corrected'),headers={'X-Filename':'inv v2.pdf','Content-Type':'application/octet-stream'});self.assertEqual(st,201,r3)
  names=[x['name'] for x in e.get(f'/api/expense/{a}/attachments')[1]['items']];self.assertEqual(names,['bill.jpg','inv v2.pdf'])
  # deleting the entry keeps its attachments; restoring the entry brings them back
  e.delete('/api/expense/'+a);self.assertNotIn(a,{x['id'] for x in e.get('/api/ledger/'+lid)[1]['items']})
  h=[x for x in e.get('/api/deleted')[1]['items'] if x['entity']=='expense'][0];e.post(f"/api/history/{h['id']}/restore")
  self.assertEqual({x['id']:x['att'] for x in e.get('/api/ledger/'+lid)[1]['items']}[a],2)
  # restart (new process on the same data folder)
  keep=os.environ.get('KB_KEEP_TEST_HOME')
  os.environ['KB_KEEP_TEST_HOME']='1'
  try:e.close()
  finally:
   if keep is None:os.environ.pop('KB_KEEP_TEST_HOME',None)
   else:os.environ['KB_KEEP_TEST_HOME']=keep
  home=e.home;self.envs.remove(e)
  self.addCleanup(lambda h=home: os.environ.get('KB_KEEP_TEST_HOME')=='1' or shutil.rmtree(h,ignore_errors=True))
  os.environ['KHARCHABOOK_HOME']=str(home);e2=Env.__new__(Env);e2.home=home
  for m in('app','store','backup','importer','lan','report_pdf','ledger_excel','attachments','updates','project_file','bill_book'):sys.modules.pop(m,None)
  import app;e2.app=app;app.setup();e2.start();self.envs.append(e2)
  items=e2.get(f'/api/expense/{a}/attachments')[1]['items'];self.assertEqual(len(items),2)
  self.assertEqual(e2.get('/api/attachment/'+items[0]['id'])[1],jpeg())

 def test_recent_removal_survives_maintenance_and_stays_restorable(self):
  e=self.env();lid,a,b=self.setup_book(e)
  r1=self.up(e,a,jpeg(seed=6),'recent.jpg')[1];e.delete('/api/attachment/'+r1['id'])
  f=next((e.home/'Attachments').glob('??/*'))
  with e.app.connection() as c:r=e.app.attachments.maintenance(c)
  self.assertEqual(r['purged'],0,'the 30-day restore promise is not cut short')
  self.assertTrue(f.exists())
  deleted=e.get('/api/deleted')[1]['items']
  self.assertTrue(any(x.get('entity_id')==r1['id'] for x in deleted),'it is still listed for restore')
  self.assertEqual(e.post(f"/api/history/{next(x['id'] for x in deleted if x['entity_id']==r1['id'])}/restore")[0],200)

 def test_purge_after_30_days_and_unreferenced_files_cleaned(self):
  e=self.env();lid,a,b=self.setup_book(e)
  r1=self.up(e,a,jpeg(seed=5),'old.jpg')[1];e.delete('/api/attachment/'+r1['id'])
  f=next((e.home/'Attachments').glob('??/*'))
  with e.app.connection() as c:
   c.execute('UPDATE attachments SET deleted_at=? WHERE id=?',((datetime.datetime.now()-datetime.timedelta(days=31)).isoformat(timespec='seconds'),r1['id']))
  os.utime(f,(time.time()-3*86400,)*2)
  with e.app.connection() as c:r=e.app.attachments.maintenance(c)
  self.assertEqual(r,{'purged':1,'files_removed':1});self.assertFalse(f.exists())

 def test_backup_contains_receipts_and_transfer_to_new_pc_replace(self):
  a=self.env('A');lid,x,y=self.setup_book(a)
  r1=self.up(a,x,jpeg(),'bill.jpg')[1];self.up(a,x,jpeg(seed=2),'bill2.jpg');r3=self.up(a,y,pdf(),'inv.pdf')[1]
  a.delete('/api/attachment/'+r3['id'])          # a recoverable removal travels too
  st,r,_=self.save(a,a.home/'t.kbackup');self.assertEqual(st,200,r)
  z=zipfile.ZipFile(a.home/'t.kbackup');m=json.loads(z.read('manifest.json'))
  self.assertEqual(m['format_version'],2);self.assertEqual(m['attachments']['count'],2);self.assertEqual(m['attachments']['files'],3)
  self.assertEqual(len([n for n in z.namelist() if n.startswith('attachments/')]),3)
  b=self.env('B')
  ins=b.upload('/api/restore/inspect',a.home/'t.kbackup')[1];self.assertEqual(ins['info']['attachments']['count'],2,ins)
  st,res,_=b.post('/api/restore/apply',{'token':ins['token'],'mode':'replace'});self.assertEqual(st,200,res)
  items=b.get(f'/api/expense/{x}/attachments')[1]['items'];self.assertEqual(len(items),2)
  self.assertEqual(b.get('/api/attachment/'+r1['id'])[1],jpeg())
  self.assertEqual(b.get('/api/attachments/check?deep=1')[1]['problems'],[])
  dl=[d for d in b.get('/api/deleted')[1]['items'] if d['entity']=='attachment'];self.assertEqual(len(dl),1,'removed receipt still recoverable on the new PC')
  self.assertEqual(b.post(f"/api/history/{dl[0]['id']}/restore")[0],200)

 def test_merge_twice_no_duplicate_attachments_and_undo(self):
  a=self.env('A');lid,x,y=self.setup_book(a);self.up(a,x,jpeg(),'bill.jpg')
  self.save(a,a.home/'t1.kbackup')
  b=self.env('B')
  ins=b.upload('/api/restore/inspect',a.home/'t1.kbackup')[1];b.post('/api/restore/apply',{'token':ins['token'],'mode':'replace'})
  # PC-B adds a receipt to an existing entry and a new entry with a PDF
  self.up(b,y,png(),'labour slip.png');z=add(b,lid,'Steel',480000);self.up(b,z,pdf(),'steel.pdf')
  self.save(b,b.home/'t2.kbackup')
  for i in range(2):
   ins=a.upload('/api/restore/inspect',b.home/'t2.kbackup')[1]
   self.assertEqual(ins['plan']['attachments_new'],2 if i==0 else 0,ins['plan'])
   st,res,_=a.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'});self.assertEqual(st,200,res)
   self.assertEqual(res['attachments_added'],2 if i==0 else 0,res)
  with a.app.connection() as c:
   self.assertEqual(c.execute('SELECT count(*) FROM attachments').fetchone()[0],3)
  self.assertEqual(len([p for p in (a.home/'Attachments').glob('??/*')]),3,'files deduplicated')
  self.assertEqual(a.get(f'/api/expense/{y}/attachments')[1]['items'][0]['name'],'labour slip.png')
  # undo of the first merge removes what it added (receipts go to Recently Deleted)
  ins=a.upload('/api/restore/inspect',b.home/'t2.kbackup')[1]
  with a.app.connection() as c:batch=c.execute("SELECT batch FROM attachments WHERE batch LIKE 'merge-%' LIMIT 1").fetchone()[0]
  st,r,_=a.post(f'/api/batch/{batch}/undo');self.assertEqual(st,200,r)
  self.assertEqual(a.get(f'/api/expense/{y}/attachments')[1]['items'],[])

 def test_encrypted_backup_with_receipts_chunked(self):
  a=self.env('A');lid,x,y=self.setup_book(a)
  big=os.urandom(9*1024*1024);bigjpeg=jpeg()
  self.up(a,x,bigjpeg,'bill.jpg');self.up(a,y,pdf('x'*10),'inv.pdf')
  st,r,_=self.save(a,a.home/'enc.kbackup','Backup-Pass-2026');self.assertEqual(st,200,r)
  z=zipfile.ZipFile(a.home/'enc.kbackup');m=json.loads(z.read('manifest.json'));self.assertTrue(m['encrypted'] and m['chunked'])
  self.assertNotIn(b'ALI TRADERS',z.read('payload.bin'));self.assertFalse([n for n in z.namelist() if n.startswith('attachments/')])
  b=self.env('B');ins=b.upload('/api/restore/inspect',a.home/'enc.kbackup')[1];self.assertTrue(ins['needs_password'])
  self.assertTrue(b.post('/api/restore/unlock',{'token':ins['token'],'password':'wrong'})[1]['needs_password'])
  ins2=b.post('/api/restore/unlock',{'token':ins['token'],'password':'Backup-Pass-2026'})[1];self.assertEqual(ins2['info']['attachments']['count'],2)
  b.post('/api/restore/apply',{'token':ins2['token'],'mode':'replace'})
  self.assertEqual(b.get('/api/attachment/'+b.get(f'/api/expense/{x}/attachments')[1]['items'][0]['id'])[1],bigjpeg)
  # multi-chunk round trip + tamper / truncation detection on the stream format
  import backup as bk
  src=a.home/'plain.bin';src.write_bytes(big);out=a.home/'e.kbackup';bk.encrypt_backup(src,out,'pw-123456')
  back=a.home/'back.bin';bk.decrypt_backup(out,'pw-123456',back);self.assertEqual(back.read_bytes(),big)
  zz=zipfile.ZipFile(out);man=zz.read('manifest.json');pl=zz.read('payload.bin')
  def rewrite(payload,name):
   p=a.home/name
   with zipfile.ZipFile(p,'w') as w:w.writestr('manifest.json',man);w.writestr('payload.bin',payload)
   return p
  first=4+int.from_bytes(pl[:4],'big')
  with self.assertRaises(bk.BackupError):bk.decrypt_backup(rewrite(pl[:first],'trunc.kbackup'),'pw-123456',back)
  with self.assertRaises(bk.BackupError):bk.decrypt_backup(rewrite(pl[:first+10]+bytes([pl[first+10]^1])+pl[first+11:],'flip.kbackup'),'pw-123456',back)
  # a malformed encrypted manifest is a plain BackupError, never a crash (KeyError/ValueError)
  def rewrite_manifest(change,name):
   p=a.home/name;m=json.loads(man);change(m)
   with zipfile.ZipFile(p,'w') as w:w.writestr('manifest.json',json.dumps(m));w.writestr('payload.bin',pl)
   return p
  bad=rewrite_manifest(lambda m:m['kdf'].pop('salt'),'nosalt.kbackup')
  with self.assertRaises(bk.BackupError) as caught:bk.decrypt_backup(bad,'pw-123456',back)
  self.assertNotIsInstance(caught.exception,bk.PasswordRequired,'damage is not a wrong password')
  bad=rewrite_manifest(lambda m:m['chunked'].update(nonce_prefix='00'),'badnonce.kbackup')
  with self.assertRaises(bk.BackupError):bk.decrypt_backup(bad,'pw-123456',back)

 def test_old_22_backups_still_restore(self):
  a=self.env('A');lid,x,y=self.setup_book(a)
  # a 2.2-format plain backup: format_version 1, schema 3, no attachments
  self.save(a,a.home/'n.kbackup')
  zin=zipfile.ZipFile(a.home/'n.kbackup');m=json.loads(zin.read('manifest.json'));db=a.home/'v3.sqlite3';db.write_bytes(zin.read('kharchabook.sqlite3'))
  c=sqlite3.connect(db);c.execute('DROP TABLE attachments');c.execute('PRAGMA user_version=3');c.commit();c.close()
  import backup as bk
  m.update(format_version=1,schema_version=3,sha256=bk.sha256(db),size=db.stat().st_size);m.pop('attachments');m['counts'].pop('attachments')
  with zipfile.ZipFile(a.home/'v22.kbackup','w') as w:w.writestr('manifest.json',json.dumps(m));w.write(db,'kharchabook.sqlite3')
  # and a 2.2-style encrypted one (single block, format_version 2)
  from cryptography.hazmat.primitives.ciphers.aead import AESGCM
  salt=os.urandom(16);nonce=os.urandom(12);ct=AESGCM(bk._key('old-pass-1',salt)).encrypt(nonce,(a.home/'v22.kbackup').read_bytes(),bk.ENC_AAD)
  with zipfile.ZipFile(a.home/'v22e.kbackup','w') as w:
   w.writestr('manifest.json',json.dumps({'format':'kharchabook-backup','format_version':2,'encrypted':True,'kdf':{'name':'scrypt','n':1<<15,'r':8,'p':1,'salt':salt.hex()}}));w.writestr('payload.bin',nonce+ct)
  b=self.env('B')
  ins=b.upload('/api/restore/inspect',a.home/'v22.kbackup')[1];self.assertEqual(ins['info']['attachments']['count'],0,ins)
  st,res,_=b.post('/api/restore/apply',{'token':ins['token'],'mode':'replace'});self.assertEqual(st,200,res);self.assertEqual(res['counts']['expenses'],2)
  ins=b.upload('/api/restore/inspect',a.home/'v22e.kbackup')[1];ins=b.post('/api/restore/unlock',{'token':ins['token'],'password':'old-pass-1'})[1]
  self.assertEqual(b.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'})[0],200)

 def test_missing_or_corrupt_files_never_give_false_success(self):
  e=self.env();lid,a,b=self.setup_book(e);r1=self.up(e,a,jpeg(),'bill.jpg')[1];self.up(e,b,png(),'p.png')
  f=next(p for p in (e.home/'Attachments').glob('??/*') if p.name.startswith(r1['sha256']))
  # damaged file: the backup is refused, not reported as success
  orig=f.read_bytes();f.write_bytes(orig[:-10]+b'X'*10)
  st,r,_=self.save(e,e.home/'x.kbackup');self.assertEqual(st,400);self.assertIn('damaged',r['error']);self.assertFalse((e.home/'x.kbackup').exists())
  st,r,_=e.post('/api/backup/now',{'wait':True});self.assertFalse(r.get('ok') and all(v['ok'] for v in r['results'].values()),r)
  self.assertEqual(e.get('/api/attachments/check?deep=1')[1]['problems'][0]['problem'],'damaged')
  # missing file
  f.unlink()
  st,r,_=self.save(e,e.home/'x.kbackup');self.assertEqual(st,400);self.assertIn('missing',r['error'])
  pr=e.get('/api/attachments/check')[1]['problems'];self.assertEqual([p['problem'] for p in pr],['missing'])
  self.assertEqual(e.get('/api/attachment/'+r1['id'])[0],404)
  # user removes the broken record explicitly -> backups work again
  self.assertEqual(e.post('/api/attachments/forget',{'ids':[r1['id']]})[1]['removed'],1)
  st,r,_=self.save(e,e.home/'x.kbackup');self.assertEqual(st,200,r)
  # a backup whose receipt file was damaged after it was made is refused on restore
  src=zipfile.ZipFile(e.home/'x.kbackup');bad=e.home/'bad.kbackup'
  with zipfile.ZipFile(bad,'w') as w:
   for n in src.namelist():
    d=src.read(n)
    if n.startswith('attachments/'):d=d[:-5]+b'XXXXX'
    w.writestr(n,d)
  st,r,_=e.upload('/api/restore/inspect',bad);self.assertEqual(st,400);self.assertIn('damaged',r['error'])
  # interrupted copy (truncated file) and a backup with a receipt missing
  cut=e.home/'cut.kbackup';cut.write_bytes((e.home/'x.kbackup').read_bytes()[:-3000])
  self.assertEqual(e.upload('/api/restore/inspect',cut)[0],400)
  miss=e.home/'miss.kbackup'
  with zipfile.ZipFile(miss,'w') as w:
   for n in src.namelist():
    if not n.startswith('attachments/'):w.writestr(n,src.read(n))
  st,r,_=e.upload('/api/restore/inspect',miss);self.assertEqual(st,400);self.assertIn('incomplete',r['error'])

 def test_excel_export_unchanged_with_attachments(self):
  e=self.env();lid,a,b=self.setup_book(e)
  x1=e.get('/export.xlsx?ledger='+lid)[1]
  self.up(e,a,jpeg(),'bill.jpg');self.up(e,b,pdf(),'inv.pdf')
  x2=e.get('/export.xlsx?ledger='+lid)[1]
  from openpyxl import load_workbook
  dump=lambda b:[[(c.value,c.number_format) for c in r] for r in load_workbook(io.BytesIO(b)).active.iter_rows()]
  self.assertEqual(dump(x1),dump(x2))
  self.assertEqual([c[0] for c in dump(x2)[1][:7]],['Date','Voucher no.','Discription','Qty','Dr','Cr','Total Amount'])

 def test_phone_can_upload_and_view_but_not_admin(self):
  e=self.env();lid,a,b=self.setup_book(e)
  e.post('/api/lan/enable',{'passcode':'kharcha-2026'})
  if not e.app.LAN_SERVER['srv']:self.skipTest('no LAN interface in this environment')
  def rq(method,path,data=None,raw=None,cookie=None,headers=None):
   return lan_request(e,method,path,data=data,raw=raw,cookie=cookie,headers=headers)
  # The listener rejects unauthenticated uploads before reading the body. Wait
  # for that response rather than racing a closed socket against a JPEG send.
  self.assertEqual(rq('POST',f'/api/expense/{a}/attachments',raw=b'',headers={
   'X-Filename':'cam.jpg','Content-Type':'image/jpeg','Content-Length':str(len(jpeg())),
   'Expect':'100-continue'})[0],401,'not signed in')
  st,_,h=rq('POST','/api/login',{'passcode':'kharcha-2026','device':'Phone'});ck=h['Set-Cookie'].split(';')[0]
  st,body,_=rq('POST',f'/api/expense/{a}/attachments',raw=jpeg(),cookie=ck,headers={'X-Filename':'cam.jpg','Content-Type':'image/jpeg'});self.assertEqual(st,201,body)
  aid=json.loads(body)['id']
  self.assertEqual(rq('GET','/api/attachment/'+aid)[0],401,'attachment access needs a signed-in device')
  self.assertEqual(rq('GET','/api/attachment/'+aid,cookie=ck)[1],jpeg())
  self.assertEqual(rq('GET','/api/attachments/check',cookie=ck)[0],403)
  self.assertEqual(rq('POST','/api/attachment/'+aid+'/save',{},cookie=ck)[0],403)
  self.assertTrue(e.get(f'/api/expense/{a}/attachments')[1]['items'][0]['source'].startswith('phone:'))

 def test_migration_v3_to_v4_keeps_everything(self):
  e=self.env();lid,a,b=self.setup_book(e)
  keep=os.environ.get('KB_KEEP_TEST_HOME')
  os.environ['KB_KEEP_TEST_HOME']='1'
  try:e.close()
  finally:
   if keep is None:os.environ.pop('KB_KEEP_TEST_HOME',None)
   else:os.environ['KB_KEEP_TEST_HOME']=keep
  self.envs.remove(e)
  self.addCleanup(lambda h=e.home: os.environ.get('KB_KEEP_TEST_HOME')=='1' or shutil.rmtree(h,ignore_errors=True))
  db=e.home/'kharchabook.sqlite3'
  c=sqlite3.connect(db);c.execute('DROP TABLE attachments');c.execute('PRAGMA user_version=3');c.commit()
  before=c.execute('SELECT * FROM expenses ORDER BY id').fetchall();c.close()
  os.environ['KHARCHABOOK_HOME']=str(e.home)
  for m in('app','store','backup','importer','lan','report_pdf','ledger_excel','attachments','updates'):sys.modules.pop(m,None)
  import app;app.setup();self.assertIsNone(app.SAFE_MODE)
  c=sqlite3.connect(db);self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],app.store.SCHEMA_VERSION)
  self.assertEqual(c.execute('SELECT * FROM expenses ORDER BY id').fetchall(),before)
  self.assertTrue(list((e.home/'Backups'/'Safety').glob('Before upgrade (data v3)*')))

 def test_backup_made_by_22_after_rollback(self):
  """2.2 (after going back) writes backups with attachment *records* but no files."""
  a=self.env('A');lid,x,y=self.setup_book(a);self.up(a,x,jpeg(),'bill.jpg');self.up(a,y,pdf(),'inv.pdf')
  self.save(a,a.home/'n.kbackup')
  zin=zipfile.ZipFile(a.home/'n.kbackup');m=json.loads(zin.read('manifest.json'))
  m['format_version']=1;m.pop('attachments');m['app_version']='2.2.1'
  old=a.home/'made-by-221.kbackup'
  with zipfile.ZipFile(old,'w') as w:
   w.writestr('manifest.json',json.dumps(m));w.writestr('kharchabook.sqlite3',zin.read('kharchabook.sqlite3'))
  # same PC: files are still here -> receipts kept
  ins=a.upload('/api/restore/inspect',old)[1];self.assertEqual(ins['info']['attachments_without_files'],2,ins)
  st,r,_=a.post('/api/restore/apply',{'token':ins['token'],'mode':'replace'});self.assertEqual(st,200,r)
  self.assertEqual(len(a.get(f'/api/expense/{x}/attachments')[1]['items']),1)
  self.assertEqual(a.get('/api/attachments/check?deep=1')[1]['problems'],[])
  st,r,_=self.save(a,a.home/'again.kbackup');self.assertEqual(st,200,'backups keep working')
  # another PC: no files -> entries restored, receipt records dropped (reported), backups still work
  b=self.env('B');ins=b.upload('/api/restore/inspect',old)[1]
  st,r,_=b.post('/api/restore/apply',{'token':ins['token'],'mode':'replace'});self.assertEqual(st,200,r)
  self.assertEqual(r['counts']['expenses'],2);self.assertEqual(b.get(f'/api/expense/{x}/attachments')[1]['items'],[])
  self.assertEqual(self.save(b,b.home/'b.kbackup')[0],200)
  # merge on another PC adds entries but no record without a file
  c=self.env('C');ins=c.upload('/api/restore/inspect',old)[1];st,r,_=c.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'})
  self.assertEqual((st,r['attachments_added']),(200,0));self.assertEqual(c.get('/api/attachments/check')[1]['problems'],[])

if __name__=='__main__':unittest.main()
