import test_sync
import unittest
import hashlib

class HistoricalEdits(unittest.TestCase):
 def setUp(self):
  self.lab=test_sync.Sync()
  self.lab.setUp()
  self.addCleanup(self.lab.tearDown)
  self.p=self.lab.p
  self.e=self.lab.e
  self.lid=self.lab.plot
  self.e.post('/api/expenses',dict(ledger_id=self.lid,date='2026-10-05',voucher='V8',description='Historical purchase',qty=7000,rate=23000,rate_basis=1000,amount=161000))
  self.row=self.p.call('pull',{'rate_basis':True})[1]['changed'][self.lid][0]
 def permission(self,value):
  self.assertEqual(self.e.post('/api/lan/sync/register-edit',{'id':self.p.id,'allowed':value})[0],200)
 def edit(self,row=None,**data):
  row=row or self.row
  return dict(op_id=test_sync.uid(),kind='edit_register',id=row['id'],revision=row['revision'],
              epoch=self.lab.app.SYNC.epoch(),baseline=row,patch={'qty':6000,'amount':138000,'rate_basis':1000},**data)
 def test_permission_retry_and_receipt(self):
  self.assertFalse(self.p.call('hello')[1]['register_edits'])
  op=self.edit()
  self.assertEqual(self.p.push([op])[0]['status'],'failed')
  self.permission(True)
  self.assertTrue(self.p.call('hello')[1]['register_edits'])
  image=test_sync.jpeg()
  self.assertEqual(self.p.push([op])[0]['status'],'ok')
  # H3: receipts need a same-device sync_ops owner; upload after the accepted edit.
  aid,reply=self.p.upload(self.row['id'],image)
  self.assertEqual(reply['status'],'ok',reply)
  self.assertTrue(self.p.push([op])[0]['replayed'])
  rows=self.lab.ledger(self.lid)['items']
  self.assertEqual(len(rows),1)
  row=rows[0]
  self.assertEqual([row[k] for k in ('id','voucher','created_at')],[self.row[k] for k in ('id','voucher','created_at')])
  self.assertEqual((row['amount'],row['rate_basis']),(138000,1000))
  self.assertEqual(hashlib.sha256(self.e.get('/api/attachment/'+aid)[1]).digest(),hashlib.sha256(image).digest())
  self.assertEqual(self.lab.db("SELECT source FROM history WHERE action='update' AND entity_id=?",(row['id'],)),[('phone:'+self.p.id[:8],)])
  self.permission(False)
  self.assertEqual(self.p.push([{**op,'op_id':test_sync.uid()}])[0]['status'],'failed')
 def test_revision_epoch_and_protected_fields(self):
  self.permission(True)
  op=self.edit()
  self.assertEqual(self.p.push([{**op,'patch':{'voucher':'V9'}}])[0]['status'],'failed')
  self.assertEqual(self.p.push([{**op,'kind':'delete'}])[0]['status'],'failed')
  current=self.lab.ledger(self.lid)['items'][0]
  self.assertEqual(self.e.put('/api/expense/'+current['id'],{**current,'description':'Edited on PC'})[0],200)
  self.assertEqual(self.p.push([op])[0]['reason'],'changed_on_pc')
  updated=self.p.call('pull',{'rate_basis':True})[1]['changed'][self.lid][0]
  op=self.edit(updated)
  self.lab.app.SYNC.bump_epoch('test replace')
  self.assertEqual(self.p.push([op])[0]['reason'],'restored_on_pc')
  self.assertEqual(self.lab.ledger(self.lid)['items'][0]['amount'],161000)
