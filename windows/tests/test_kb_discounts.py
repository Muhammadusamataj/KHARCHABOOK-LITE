import unittest
from test_backend import Env

class DiscountTests(unittest.TestCase):
 def test_posted_net_edit_and_validation(self):
  e=Env('kb-discounts'); self.addCleanup(e.close)
  status,ledger,_=e.post('/api/ledgers',{'name':'Disposable','type':'plot'})
  self.assertEqual(status,201); lid=ledger['id']
  row={'ledger_id':lid,'date':'2026-11-13','description':'Discounted material','voucher':'V4','amount':90,
       'discount':{'mode':'percent','gross':100,'value':'10'}}
  status,created,_=e.post('/api/expenses',row); self.assertEqual(status,200,created)
  eid=created['id']; ledger=e.get('/api/ledger/'+lid)[1]
  self.assertEqual(ledger['total'],90); self.assertEqual(ledger['items'][0]['discount']['discount'],10)
  status,result,_=e.put('/api/expense/'+eid,{**row,'description':'Edited'})
  self.assertEqual(status,200,result)
  self.assertEqual(e.get('/api/ledger/'+lid)[1]['items'][0]['voucher'],'V4')
  self.assertEqual(e.put('/api/expense/'+eid,{**row,'amount':91})[0],400)
  self.assertEqual(e.post('/api/expenses',{**row,'discount':{'mode':'percent','gross':100,'value':'101'}})[0],400)
  self.assertEqual(e.post('/api/expenses',{**row,'discount':{'mode':'fixed','gross':100,'value':'101'}})[0],400)
  status,result,_=e.put('/api/expense/'+eid,{**row,'amount':80,'discount':{'mode':'fixed','gross':100,'value':'20'}})
  self.assertEqual(status,200,result)
  self.assertEqual(e.get('/api/ledger/'+lid)[1]['total'],80)

 def test_agreement_discount_is_not_a_payment(self):
  e=Env('kb-agreement-discount'); self.addCleanup(e.close)
  _,ledger,_=e.post('/api/ledgers',{'name':'Disposable','type':'plot'})
  lid=ledger['id']; route='/api/plot-commitments?ledger='+lid
  data={'vendor':'Builder','phase':'Material','agreed':90,'certified':None,'adjustment':0,'payments':{},
        'discount':{'gross':100,'mode':'percent','value':'10'}}
  status,result,_=e.put(route,data); self.assertEqual(status,200,result)
  self.assertEqual(result['items'][0]['agreed'],90)
  self.assertEqual(result['items'][0]['discount']['discount'],10)
  self.assertEqual(e.get('/api/ledger/'+lid)[1]['total'],0)
  self.assertEqual(e.put(route,{**data,'agreed':100})[0],400)

 def test_discount_pdf_and_merge(self):
  import io
  from pypdf import PdfReader
  e=Env('kb-discount-restore'); self.addCleanup(e.close)
  _,ledger,_=e.post('/api/ledgers',{'name':'Discount test','type':'plot'})
  lid=ledger['id']
  row={'ledger_id':lid,'date':'2026-11-13','description':'Discounted steel','voucher':'V9','amount':900,
       'discount':{'mode':'fixed','gross':1000,'value':'100'}}
  status,result,_=e.post('/api/expenses',row);self.assertEqual(status,200,result)
  status,pdf,_=e.get('/export.pdf?ledger='+lid);self.assertEqual(status,200)
  text=' '.join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
  self.assertIn('Gross',text);self.assertIn('Discount',text)
  status,saved,_=e.post('/api/backup/save',{'folder':str(e.home/'out')});self.assertEqual(status,200,saved)
  target=Env('kb-discount-merge');self.addCleanup(target.close)
  status,preview,_=target.upload('/api/restore/inspect',saved['path']);self.assertEqual(status,200,preview)
  status,result,_=target.post('/api/restore/apply',{'token':preview['token'],'mode':'merge'});self.assertEqual(status,200,result)
  item=target.get('/api/ledger/'+lid)[1]['items'][0]
  self.assertEqual(item['discount']['gross'],1000);self.assertEqual(item['amount'],900);self.assertEqual(item['voucher'],'V9')
