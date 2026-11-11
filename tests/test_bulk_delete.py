"""Explicit, scoped, atomic selected deletion and whole-operation undo."""
import sys,unittest,sqlite3,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env,add
from test_v23 import jpeg

class BulkDelete(unittest.TestCase):
 def setUp(self):
  self.e=Env('bulk-delete');self.lid=self.e.post('/api/ledgers',{'name':'Project','type':'plot','opening':10000})[1]['id']
  self.ids=[add(self.e,self.lid,'Material '+str(i),100+i,voucher='V1' if i<2 else 'V2',direction='adjustment' if i==2 else 'expense') for i in range(4)]
  file=self.e.home/'receipt.jpg';file.write_bytes(jpeg());self.e.upload('/api/expense/'+self.ids[0]+'/attachments',file)
 def tearDown(self):self.e.close()
 def preview(self,ids=None,lid=None):
  st,p,_=self.e.post('/api/expenses/delete-preview',{'ledger_id':lid or self.lid,'ids':ids if ids is not None else self.ids[:3]});self.assertEqual(st,200,p);return p
 def apply(self,p,**kw):return self.e.post('/api/expenses/delete-selected',{'token':p['token'],'count':p['count'],'confirmation':'delete-selected',**kw})
 def records(self):
  with sqlite3.connect(self.e.home/'kharchabook.sqlite3') as c:return c.execute('SELECT * FROM expenses ORDER BY id').fetchall()
 def hashes(self):return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.e.app.ATTACH.rglob('*') if p.is_file()}
 def test_preview_readonly_confirm_delete_undo_and_repeat(self):
  before=self.records();files=self.hashes();p=self.preview();self.assertEqual(p['count'],3);self.assertEqual(p['net'],99);self.assertEqual(self.records(),before)
  self.assertEqual(self.apply(p,confirmation='')[0],400);self.assertEqual(self.records(),before)
  st,r,_=self.apply(p);self.assertEqual(st,200,r);self.assertTrue(Path(r['safety']).is_file());self.assertEqual(len(self.records()),1)
  self.assertEqual(self.apply(p)[1]['batch'],r['batch']);self.assertEqual(self.hashes(),files)
  st,undo,_=self.e.post('/api/batch/'+r['batch']+'/undo');self.assertEqual(st,200,undo);self.assertEqual(undo['removed'],3)
  self.assertEqual(self.records(),before);self.assertEqual(self.hashes(),files)
  self.assertEqual(self.e.post('/api/batch/'+r['batch']+'/undo')[1]['removed'],0)
 def test_invalid_scope_duplicates_empty_and_large_selection(self):
  other=self.e.post('/api/ledgers',{'name':'Other','type':'general'})[1]['id'];foreign=add(self.e,other,'Unrelated',55)
  before=self.records()
  for ids in [[],[self.ids[0],self.ids[0]],[self.ids[0],foreign],['nonexistent'],['row'+str(i) for i in range(1001)]]:
   self.assertEqual(self.e.post('/api/expenses/delete-preview',{'ledger_id':self.lid,'ids':ids})[0],400)
  self.assertEqual(self.records(),before)
 def test_stale_edit_rejects_entire_operation(self):
  p=self.preview();row=self.e.get('/api/ledger/'+self.lid)[1]['items'][0]
  self.e.put('/api/expense/'+row['id'],{**row,'amount':333})
  before=self.records();self.assertEqual(self.apply(p)[0],400);self.assertEqual(self.records(),before)
 def test_undo_with_partial_restore_and_changed_record_does_not_overwrite(self):
  p=self.preview();r=self.apply(p)[1]
  deleted=self.e.get('/api/deleted')[1]['items'];h=next(x for x in deleted if x['entity_id']==self.ids[0]);self.e.post('/api/history/'+str(h['id'])+'/restore')
  row=next(x for x in self.e.get('/api/ledger/'+self.lid)[1]['items'] if x['id']==self.ids[0])
  self.e.put('/api/expense/'+row['id'],{**row,'amount':444})
  before=self.records();self.assertEqual(self.e.post('/api/batch/'+r['batch']+'/undo')[0],400);self.assertEqual(self.records(),before)
 def test_thousand_entries_atomic_scope_and_restoration(self):
  import store
  with self.e.app.connection() as c:
   ids=[store.add_expense(c,{'ledger_id':self.lid,'date':'2026-11-01','description':'Large selection '+str(i),'voucher':str(i//3),'amount':1}) for i in range(1000)]
  before=self.records();p=self.preview(ids);r=self.apply(p)[1]
  self.assertEqual(r['deleted'],1000);self.assertEqual(len(self.records()),4)
  self.assertEqual(self.e.post('/api/batch/'+r['batch']+'/undo')[1]['removed'],1000);self.assertEqual(self.records(),before)

if __name__=='__main__':unittest.main()
