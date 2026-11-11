"""KharchaBook 2.3.1 refinements: possible-duplicate notice, non-destructive backup verification."""
import os,sys,json,shutil,unittest,zipfile,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(ROOT))
from test_backend import Env,add
from test_v23 import jpeg

class V231(unittest.TestCase):
 def setUp(self):self.envs=[]
 def tearDown(self):
  for e in self.envs:
   try:e.close()
   except Exception:pass
 def env(self,name='pc'):
  e=Env(name);self.envs.append(e);return e

 def test_possible_duplicate_is_reported_never_blocked(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id']
  b={'ledger_id':lid,'date':'2026-11-01','description':'Cement 50 bags','amount':72500,'voucher':'V1'}
  st,r1,_=e.post('/api/expenses',b);self.assertEqual(st,200);self.assertNotIn('similar',r1)
  st,r2,_=e.post('/api/expenses',{**b,'description':'  cement   50 BAGS '});self.assertEqual(st,200,'saved anyway')
  self.assertEqual(r2['similar']['id'],r1['id'])
  # different date / amount / description / register -> no notice (avoid warning fatigue)
  for ch in({'date':'2026-11-02'},{'amount':72501},{'description':'Sand'},):
   self.assertNotIn('similar',e.post('/api/expenses',{**b,**ch})[1],ch)
  l2=e.post('/api/ledgers',{'name':'Q','type':'plot'})[1]['id']
  self.assertNotIn('similar',e.post('/api/expenses',{**b,'ledger_id':l2})[1])
  self.assertEqual(len([x for x in e.get('/api/ledger/'+lid)[1]['items'] if x['amount']==72500]),4,'every entry kept')

 def test_verify_backup_is_non_destructive(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id'];x=add(e,lid,'Cement',100)
  e.req('POST',f'/api/expense/{x}/attachments',raw=jpeg(),headers={'X-Filename':'b.jpg','Content-Type':'application/octet-stream'})
  db=e.home/'kharchabook.sqlite3';before=hashlib.sha256(db.read_bytes()).hexdigest()
  p=Path(e.post('/api/backup/save',{'folder':str(e.home/'o')})[1]['path'])
  e.post('/api/backup/password',{'password':'Backup-Pass-2026'})
  pe=Path(e.post('/api/backup/save',{'folder':str(e.home/'o'),'password':'Backup-Pass-2026'})[1]['path'])
  st,r,_=e.post('/api/backup/verify',{'path':str(p)});self.assertEqual(st,200);self.assertTrue(r['ok'],r)
  self.assertEqual((r['counts']['expenses'],r['attachments']),(1,1))
  st,r,_=e.post('/api/backup/verify',{'path':str(pe)});self.assertTrue(r['ok'] and r['encrypted'],'encrypted backup verified with the saved password')
  bad=e.home/'bad.kbackup';bad.write_bytes(p.read_bytes()[:-4000])
  st,r,_=e.post('/api/backup/verify',{'path':str(bad)});self.assertEqual(st,200);self.assertFalse(r['ok']);self.assertTrue(r['error'])
  self.assertEqual(e.get('/api/ledger/'+lid)[1]['items'][0]['description'],'Cement')
  self.assertEqual([p_ for p_ in (e.home/'.work').iterdir()],[],'temporary folders removed')
  self.assertEqual(e.post('/api/backup/verify',{'path':str(e.home/'nope.kbackup')})[0],400)

 def test_backup_folder_usage_is_reported(self):
  e=self.env();lid=e.post('/api/ledgers',{'name':'P','type':'plot'})[1]['id'];add(e,lid,'x',1)
  e.post('/api/backup/now',{'wait':True})
  d={x['id']:x for x in e.get('/api/backups')[1]['destinations']}
  self.assertEqual(d['local']['stored']['count'],1);self.assertGreater(d['local']['stored']['bytes'],1000)

if __name__=='__main__':unittest.main()
