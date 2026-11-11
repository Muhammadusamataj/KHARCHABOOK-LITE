"""Deterministic ledger model: independent signed totals after mixed financial operations."""
import sys,unittest,random,io,sqlite3,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env,add
from test_v24 import evaluate,rows_of,sheet

class FinancialAudit(unittest.TestCase):
 def setUp(self):self.e=Env('financial-audit')
 def tearDown(self):self.e.close()
 def test_seeded_crud_vouchers_periods_search_and_readonly_exports(self):
  rng=random.Random(883);model={}
  lid=self.e.post('/api/ledgers',{'name':'Construction audit','type':'plot','opening':19100000})[1]['id']
  for i in range(90):
   date=f'2026-{9+i//30:02}-{1+i%30:02}';direction='adjustment' if i%9==0 else 'expense';amount=rng.randint(0,250000)
   eid=add(self.e,lid,f'{"Cement" if i%3==0 else "Labour"} payment {i}',amount,date=date,voucher=f'V{i//3}',direction=direction,qty=5 if i%3==0 else 1)
   model[eid]={'date':date,'amount':amount,'direction':direction}
  # Mutate known entries and record independent model, including same-date edits.
  for i,(eid,x) in enumerate(list(model.items())):
   if i%17==0:
    self.assertEqual(self.e.delete('/api/expense/'+eid)[0],200);del model[eid]
   elif i%11==0:
    row=next(x for x in self.e.get('/api/ledger/'+lid)[1]['items'] if x['id']==eid)
    changed={**row,'amount':x['amount']+77,'date':'2026-11-11'}
    self.assertEqual(self.e.put('/api/expense/'+eid,changed)[0],200)
    model[eid]={k:changed[k] for k in ('date','amount','direction')}
  sg=lambda x:x['amount'] if x['direction']=='expense' else -x['amount']
  data=self.e.get('/api/ledger/'+lid)[1];balance=19100000
  for row in data['items']:
   balance+=sg(model[row['id']])
   if 'balance' in row:self.assertEqual(row['balance'],balance)
  self.assertEqual(balance,19100000+sum(map(sg,model.values())))
  before=self.dump()
  for dfrom,dto in [('2026-09-01','2026-09-30'),('2026-10-01','2026-11-15'),('2026-12-01','2026-12-31')]:
   expected=19100000+sum(sg(x) for x in model.values() if x['date']<=dto)
   st,b,_=self.e.get(f'/export.xlsx?ledger={lid}&from={dfrom}&to={dto}');self.assertEqual(st,200)
   ws=sheet(b);rows=rows_of(ws,3);self.assertEqual(evaluate(ws)(f'G{rows[-1][0].row}'),expected)
   self.assertEqual(self.e.get(f'/export.pdf?ledger={lid}&from={dfrom}&to={dto}')[0],200)
  self.assertEqual(self.dump(),before,'all export/analysis reads preserve every database table')
 def dump(self):
  with sqlite3.connect(self.e.home/'kharchabook.sqlite3') as c:return '\n'.join(c.iterdump())
 def test_full_and_to_only_general_exports_include_recorded_opening(self):
  lid=self.e.post('/api/ledgers',{'name':'Home opening audit','type':'general','opening':5000})[1]['id']
  add(self.e,lid,'Groceries',100,date='2026-11-01');add(self.e,lid,'Refund',25,date='2026-11-02',direction='adjustment')
  for suffix in ('','&to=2026-11-30'):
   st,b,_=self.e.get('/export.xlsx?ledger='+lid+suffix);self.assertEqual(st,200)
   ws=sheet(b);rows=rows_of(ws,2)
   self.assertEqual(evaluate(ws)('D'+str(rows[-1][0].row)),5075,'closing must include the recorded opening without counting it as spending')
   self.assertEqual([c.value for c in ws[1]],['DATE','DISCRIPTION','AMOUNT','TOTAL'])
   self.assertEqual(sum((r[2].value or 0) for r in rows),75,'amount column contains transactions only')

 def test_undo_refuses_later_edits_and_history_restore_preserves_original(self):
  lid=self.e.post('/api/ledgers',{'name':'Home','type':'general'})[1]['id']
  st,result,_=self.e.post('/api/expenses/batch',{'ledger_id':lid,'date':'2026-11-01','voucher':'V1','lines':[{'description':'Labour','amount':100},{'description':'Water','amount':50}]});self.assertEqual(st,200,result)
  row=self.e.get('/api/ledger/'+lid)[1]['items'][0]
  self.e.put('/api/expense/'+row['id'],{**row,'amount':110})
  before=self.dump();self.assertEqual(self.e.post('/api/batch/'+result['batch']+'/undo')[0],400);self.assertEqual(self.dump(),before)

 def test_transfer_shared_identity_does_not_swallow_legitimate_repeat(self):
  a=self.e
  lid=a.post('/api/ledgers',{'name':'Repeated payments','type':'plot'})[1]['id']
  add(a,lid,'Labour week',5000,date='2026-11-01',voucher='V1')
  path=a.post('/api/backup/save',{'folder':str(a.home/'out')})[1]['path']
  b=Env('audit-other-pc')
  try:
   token=b.upload('/api/restore/inspect',path)[1]['token'];self.assertEqual(b.post('/api/restore/apply',{'token':token,'mode':'replace'})[0],200)
   extra=add(b,lid,'Labour week',5000,date='2026-11-01',voucher='V1')
   # A legitimately earlier source timestamp must not let this row consume the
   # fingerprint reserved for the shared identity that appears later in file order.
   with b.app.connection() as c:c.execute('UPDATE expenses SET created_at=? WHERE id=?',('2000-01-01T00:00:00',extra))
   transfer=b.post('/api/backup/save',{'folder':str(b.home/'out')})[1]['path']
   st,ins,_=a.upload('/api/restore/inspect',transfer);self.assertEqual(st,200,ins)
   self.assertEqual(ins['plan']['counts']['new'],1,'shared identity consumes its one matching fingerprint; second row is genuinely additional')
   st,result,_=a.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'});self.assertEqual(st,200,result)
   rows=a.get('/api/ledger/'+lid)[1]['items'];self.assertEqual(len(rows),2);self.assertEqual(sum(x['amount'] for x in rows),10000)
  finally:b.close()

if __name__=='__main__':unittest.main()
