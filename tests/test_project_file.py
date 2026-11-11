"""Project File: non-financial records, original-file retention, transfer and handover."""
import sys,unittest,io,json,sqlite3,hashlib,datetime
from pathlib import Path
from urllib.parse import urlencode
from pypdf import PdfReader
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env,add,lan_request
from test_v23 import jpeg,pdf

class ProjectFile(unittest.TestCase):
 def setUp(self):
  self.e=Env('project-file');self.others=[]
  self.lid=self.e.post('/api/ledgers',{'name':'Construction Project','type':'plot','opening':10000})[1]['id']
  self.eid=add(self.e,self.lid,'Soil test fee',1250,date='2026-11-01',voucher='V1')
  self.file=self.e.home/'soil-report.pdf';self.file.write_bytes(pdf())
 def tearDown(self):
  for e in self.others:e.close()
  self.e.close()
 def upload(self,**fields):
  args={'ledger':self.lid,'title':'Soil test report','kind':'soil-test',**fields}
  st,d,_=self.e.upload('/api/project-file/upload?'+urlencode(args),self.file);self.assertEqual(st,201,d);return d
 def project(self,e=None,lid=None):
  st,data,_=(e or self.e).get('/api/project-file?ledger='+(lid or self.lid));self.assertEqual(st,200,data);return data
 def snapshot(self):
  with sqlite3.connect(self.e.home/'kharchabook.sqlite3') as c:dump='\n'.join(c.iterdump())
  files={str(p.relative_to(self.e.app.ATTACH)):hashlib.sha256(p.read_bytes()).hexdigest() for p in self.e.app.ATTACH.rglob('*') if p.is_file()}
  return dump,files
 def test_supporting_upload_never_creates_expense_or_changes_financials(self):
  before=self.e.get('/api/ledger/'+self.lid)[1];d=self.upload(paper_ref='Site file A-1')
  after=self.e.get('/api/ledger/'+self.lid)[1]
  self.assertEqual(before,after);self.assertEqual(self.project()['counts']['documents'],1)
  doc=self.project()['documents'][0];self.assertIsNone(doc['expense_id']);self.assertEqual(doc['paper_ref'],'Site file A-1')
  a=doc['attachment'];self.assertEqual(self.e.get('/api/attachment/'+a['id'])[1],self.file.read_bytes())
  self.assertEqual(self.e.get('/api/project-file?'+urlencode({'ledger':self.lid,'q':'soil A-1'}))[1]['counts']['documents'],1)
 def test_optional_link_reuses_file_and_survives_expense_or_receipt_deletion(self):
  self.e.upload('/api/expense/'+self.eid+'/attachments',self.file)
  aid=self.e.get('/api/expense/'+self.eid+'/attachments')[1]['items'][0]['id']
  st,d,_=self.e.post('/api/project-file/from-receipt',{'ledger_id':self.lid,'attachment_id':aid,'title':'Independent retained soil report','kind':'soil-test','expense_id':self.eid});self.assertEqual(st,201,d)
  self.assertEqual(len(list(self.e.app.ATTACH.glob('??/*'))),1,'content-addressed bytes stored only once')
  self.assertEqual(self.e.delete('/api/attachment/'+aid)[0],200)
  self.e.delete('/api/expense/'+self.eid)
  doc=self.project()['documents'][0];self.assertIsNone(doc['linked_expense']);self.assertEqual(doc['expense_id'],self.eid)
  self.assertEqual(self.e.get('/api/attachment/'+doc['attachment']['id'])[1],self.file.read_bytes())
  self.assertEqual(self.e.delete('/api/attachment/'+doc['attachment']['id'])[0],400,'generic receipt removal cannot remove supporting ownership')
 def test_scope_guards_and_document_history(self):
  other=self.e.post('/api/ledgers',{'name':'Other','type':'plot'})[1]['id'];foreign=add(self.e,other,'Foreign fee',77)
  st,_,_=self.e.upload('/api/project-file/upload?'+urlencode({'ledger':self.lid,'expense_id':foreign}),self.file);self.assertEqual(st,400)
  d=self.upload(expense_id=self.eid)
  self.assertEqual(self.e.put('/api/project-file/document/'+d['id'],{'expense_id':foreign})[0],400)
  self.assertEqual(self.e.put('/api/project-file/document/'+d['id'],{'title':'Updated title','paper_ref':'P-7'})[0],200)
  history=self.e.get('/api/history?ledger='+self.lid)[1]['items'];h=next(x for x in history if x['entity']=='project_document' and x['action']=='update')
  self.assertEqual(self.e.post('/api/history/'+str(h['id'])+'/restore')[0],200)
  self.assertEqual(self.project()['documents'][0]['title'],'Soil test report')
  self.assertEqual(self.e.delete('/api/project-file/document/'+d['id'])[0],200);self.assertEqual(self.project()['counts']['documents'],0)
  h=next(x for x in self.e.get('/api/deleted')[1]['items'] if x['entity']=='project_document')
  self.assertEqual(self.e.post('/api/history/'+str(h['id'])+'/restore')[0],200);self.assertEqual(self.project()['counts']['documents'],1)
 def test_plain_encrypted_replace_and_repeated_merge_preserve_documents(self):
  d=self.upload(expense_id=self.eid)
  for encrypted in (False,True):
   st,saved,_=self.e.post('/api/backup/save',{'folder':str(self.e.home/'out'),**({'password':'project-secret'} if encrypted else {})});self.assertEqual(st,200,saved)
   path=saved['path']
   b=Env('project-transfer');self.others.append(b)
   st,ins,_=b.upload('/api/restore/inspect',path);self.assertEqual(st,200,ins)
   self.assertEqual(bool(ins.get('needs_password')),encrypted,'encrypted backups must actually require a password')
   if ins.get('needs_password'):ins=b.post('/api/restore/unlock',{'token':ins['token'],'password':'project-secret'})[1]
   st,r,_=b.post('/api/restore/apply',{'token':ins['token'],'mode':'replace'});self.assertEqual(st,200,r)
   restored=self.project(b)['documents'][0];self.assertEqual(restored['id'],d['id'])
   self.assertEqual(b.get('/api/attachment/'+restored['attachment']['id'])[1],self.file.read_bytes())
  # A separate new project record merges without creating an extra financial row.
  d2=self.upload(title='Approval',kind='approval')
  path=self.e.post('/api/backup/save',{'folder':str(self.e.home/'out')})[1]['path']
  for i in range(2):
   ins=b.upload('/api/restore/inspect',path)[1]
   r=b.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'})
   self.assertEqual(r[0],200,r);self.assertEqual(self.project(b)['counts']['documents'],2)
  self.assertEqual(len(b.get('/api/ledger/'+self.lid)[1]['items']),1)
 def test_merge_duplicate_expense_retains_its_receipt_and_document_link(self):
  b=Env('project-duplicate-pc');self.others.append(b)
  other=b.post('/api/ledgers',{'name':'Construction Project','type':'plot','opening':10000})[1]['id']
  other_eid=add(b,other,'Soil test fee',1250,date='2026-11-01',voucher='V1')
  b.upload('/api/expense/'+other_eid+'/attachments',self.file)
  st,doc,_=b.upload('/api/project-file/upload?'+urlencode({'ledger':other,'title':'Soil transfer report','expense_id':other_eid,'kind':'soil-test'}),self.file);self.assertEqual(st,201,doc)
  path=b.post('/api/backup/save',{'folder':str(b.home/'out')})[1]['path']
  for _ in range(2):
   ins=self.e.upload('/api/restore/inspect',path)[1]
   self.assertEqual(ins['plan']['document_conflicts'],0,'mapped links should not create false metadata conflicts')
   st,r,_=self.e.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'});self.assertEqual(st,200,r)
   data=self.e.get('/api/ledger/'+self.lid)[1];self.assertEqual(len(data['items']),1);self.assertEqual(data['items'][0]['id'],self.eid);self.assertEqual(data['total'],11250)
   self.assertEqual(data['items'][0]['att'],1,'receipt of the duplicate source transaction is retained on the matched existing entry')
   transferred=self.project()['documents'][0];self.assertEqual(transferred['expense_id'],self.eid);self.assertEqual(transferred['id'],doc['id'])
  self.e.put('/api/project-file/document/'+doc['id'],{'title':'Local verified title'})
  ins=self.e.upload('/api/restore/inspect',path)[1];self.assertEqual(ins['plan']['document_conflicts'],1)
  self.e.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'})
  self.assertEqual(self.project()['documents'][0]['title'],'Local verified title','merge never silently overwrites differing document metadata')

 def test_handover_has_all_months_correct_index_no_financial_changes(self):
  for month in range(1,13):add(self.e,self.lid,'Monthly labour '+str(month),100,date=f'2025-{month:02}-15',voucher='L'+str(month))
  self.e.upload('/api/expense/'+self.eid+'/attachments',self.file)
  d=self.upload(paper_ref='SOIL-1');before=self.snapshot()
  st,b,h=self.e.get('/export.pdf?ledger='+self.lid+'&book=handover');self.assertEqual(st,200,b if st!=200 else '')
  reader=PdfReader(io.BytesIO(b));text='\n'.join(p.extract_text() for p in reader.pages)
  self.assertTrue(reader.metadata.title.endswith('Final project handover'))
  self.assertEqual(text.count('PREPARED BY'),1)
  self.assertIn('12,450',text);self.assertIn('Monthly expenditure',text)
  for month in range(1,13):self.assertIn(f'2025-{month:02}',text)
  self.assertIn('Supporting documents index',text);self.assertIn('Financial amount',text);self.assertIn('SOIL-1',text)
  indexes=[i for i,p in enumerate(reader.pages) if 'Supporting documents index' in p.extract_text()]
  first=indexes[0];self.assertIn(str(first+2),reader.pages[first].extract_text());self.assertIn('PDF page '+str(first+2),reader.pages[first+1].extract_text())
  self.assertIn('see supporting documents index',reader.pages[first+1].extract_text())
  self.assertEqual(self.snapshot(),before,'export changes zero database records or original files')
  (self.e.home/'handover.pdf').write_bytes(b)
 def test_project_file_voucher_search_and_unattached_entries(self):
  first=add(self.e,self.lid,'Concrete without receipt',2250,voucher='V2')
  other=add(self.e,self.lid,'Roofing with receipt',7750,voucher='V20')
  self.e.upload('/api/expense/'+other+'/attachments',self.file)
  self.upload(expense_id=other,title='Approval for V20',kind='approval')
  foreign=self.e.post('/api/ledgers',{'name':'Foreign site','type':'plot'})[1]['id']
  add(self.e,foreign,'Foreign concrete',900,voucher='V2')
  before=self.snapshot()
  st,result,_=self.e.get('/api/project-file?'+urlencode({'ledger':self.lid,'q':'Construction Project V2'}))
  self.assertEqual(st,200,result)
  self.assertEqual(result['counts'],{'bills':0,'without_receipts':1,'documents':0})
  self.assertEqual([(r['expense_id'],r['voucher'],r['id']) for r in result['bills']],[(first,'V2',None)])
  self.assertEqual(self.snapshot(),before)
 def test_missing_document_is_indexed_and_selection_is_explicit(self):
  d=self.upload();a=self.project()['documents'][0]['attachment']
  import attachments
  attachments.file_path(a['sha256'],'.pdf').unlink()
  st,b,_=self.e.get('/export.pdf?ledger='+self.lid+'&book=handover');self.assertEqual(st,200)
  text='\n'.join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages)
  self.assertIn('Missing document file',text);self.assertIn('DOCUMENT WARNING',text)
  st,b,_=self.e.get('/export.pdf?ledger='+self.lid+'&book=handover&document_ids=none');self.assertEqual(st,200)
  text='\n'.join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages);self.assertIn('1 deliberately excluded',text)
  self.assertEqual(self.e.get('/export.pdf?ledger='+self.lid+'&book=handover&document_ids=foreign')[0],400)
 def test_additive_schema4_migration_preserves_financial_rows_and_originals(self):
  import store
  target=self.e.home/'v4-copy.sqlite3';store.snapshot(self.e.app.DB,target)
  with sqlite3.connect(target) as c:
   c.execute('DROP TABLE project_documents');c.execute('PRAGMA user_version=4');before=c.execute('SELECT * FROM expenses ORDER BY id').fetchall()
  result=store.migrate(target,self.e.home/'migration-safety','test')
  self.assertEqual((result['from'],result['to']),(4,5));self.assertTrue(Path(result['backup']).is_file())
  with sqlite3.connect(target) as c:self.assertEqual(c.execute('SELECT * FROM expenses ORDER BY id').fetchall(),before)
 def test_unicode_download_preserves_bytes_and_desktop_save_cannot_escape_folder(self):
  from urllib.parse import quote
  st,a,_=self.e.upload('/api/expense/'+self.eid+'/attachments',self.file,name=quote('soil-تقرير.pdf'));self.assertEqual(st,201,a)
  st,raw,headers=self.e.get('/api/attachment/'+a['id']);self.assertEqual(st,200)
  self.assertEqual(raw,self.file.read_bytes());self.assertIn("filename*=UTF-8''",headers['Content-Disposition'])
  downloads=self.e.home/'downloads';downloads.mkdir();self.e.app.downloads_dir=lambda:downloads
  # Simulate a hostile filename in incoming metadata; saving must still stay local
  # to the chosen Downloads folder. Original attachment bytes are not rewritten.
  with self.e.app.connection() as c:c.execute('UPDATE attachments SET name=? WHERE id=?',('../escape.pdf',a['id']))
  st,saved,_=self.e.post('/api/attachment/'+a['id']+'/save');self.assertEqual(st,200,saved)
  self.assertEqual(Path(saved['path']).resolve().parent,downloads.resolve())
  self.assertEqual(Path(saved['path']).read_bytes(),self.file.read_bytes())

 def test_lan_unauthenticated_blocked_and_authenticated_document_upload(self):
  self.e.post('/api/lan/enable',{'passcode':'quality-project-pass'})
  if not self.e.app.LAN_SERVER['srv']:self.skipTest('no LAN listener')
  self.assertEqual(lan_request(self.e,'GET','/api/project-file?ledger='+self.lid)[0],401)
  st,_,headers=lan_request(self.e,'POST','/api/login',{'passcode':'quality-project-pass'});self.assertEqual(st,200)
  cookie=headers['Set-Cookie'].split(';')[0]
  st,body,_=lan_request(self.e,'POST','/api/project-file/upload?ledger='+self.lid,raw=self.file.read_bytes(),cookie=cookie,headers={'X-Filename':'soil.pdf','Content-Type':'application/pdf'});self.assertEqual(st,201,body)
  self.assertEqual(self.project()['counts']['documents'],1)

if __name__=='__main__':unittest.main()
