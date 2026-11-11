"""P0 import and ledger validation: no live database; independently known amounts/dates."""
import io,sys,unittest,datetime,sqlite3,json,hashlib,threading
from pathlib import Path
from openpyxl import Workbook
from openpyxl.utils.datetime import MAC_EPOCH, WINDOWS_EPOCH, to_excel
from xml.etree import ElementTree
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env,add
import importer

class Parsing(unittest.TestCase):
 def parse(self,rows,**kw):
  return importer.parse(rows,-1,{'date':0,'voucher':1,'description':2,'qty':3,'dr':4,'cr':5},**kw)[0]
 def test_dates_never_guess_ambiguous_and_explicit_order(self):
  self.assertIsNone(importer.parse_date('11/09/2026')[0])
  self.assertEqual(importer.parse_date('11/09/2026','mdy')[0],'2026-11-09')
  self.assertEqual(importer.parse_date('11/09/2026','dmy')[0],'2026-09-11')
  for raw,expected in [('23/11/2026','2026-11-23'),('11/23/2026','2026-11-23'),('2026-11-09','2026-11-09'),('9 Nov 2026','2026-11-09')]:self.assertEqual(importer.parse_date(raw)[0],expected)
  for raw in ('2026-02-30','31/11/2026','not a date'):self.assertIsNone(importer.parse_date(raw)[0])
  self.assertIsNone(importer.parse_date('23/11/2026','mdy')[0])
 def test_blank_dates_require_opt_in_and_row_review(self):
  rows=[['2026-11-01','V1','Cement',1,None,100],[None,'V1','Labour',1,None,20]]
  self.assertTrue(self.parse(rows)[1]['errors'])
  copied=self.parse(rows,carry_dates=True)[1];self.assertEqual(copied['date'],'2026-11-01');self.assertTrue(copied['requires_review'])
 def test_unresolved_explicit_date_blocks_following_blank_dates(self):
  rows=[['2026-03-01','V1','First',1,None,100],['05/03/2026','V2','Next group',1,None,20],[None,'V2','Same voucher',1,None,30]]
  items=self.parse(rows,carry_dates=True)
  self.assertEqual([row['date'] for row in items],['2026-03-01',None,None])
  self.assertEqual(self.parse(rows,carry_dates=True,date_order='dmy')[2]['date'],'2026-03-05')
  self.assertEqual(importer.guess_columns([['05/03/2026','Cement',100],['03/05/2026','Sand',200]]),{'date':0,'description':1,'amount':2})
 def test_conflicting_debits_invalid_qty_nonfinite_and_rounding(self):
  for row in [['2026-11-01','V1','both',1,100,200],['2026-11-01','V1','negative',1,-100,None],['2026-11-01','V1','qty',0,None,100],['2026-11-01','V1','qty','NaN',None,100],['2026-11-01','V1','amount',1,None,'1,2']]:self.assertTrue(self.parse([row])[0]['errors'],row)
  i=self.parse([['2026-11-01','V1','rounding',1,None,12.75]])[0];self.assertTrue(i['requires_review']);self.assertEqual(i['amount'],13)
 def test_exact_count_and_changed_description_or_voucher_review(self):
  items=self.parse([['2026-11-01','V1','Cement',5,None,100],['2026-11-01','V1','Cement',5,None,100],['2026-11-01','V1','Reworded cement',5,None,100],['2026-11-01','V9','Cement',5,None,100]])
  existing=[{**items[0],'id':'old'}];importer.mark_duplicates(items,existing)
  self.assertEqual([x['status'] for x in items],['duplicate','possible','possible','possible'])
 def test_legitimate_voucher_lines_not_deduplicated(self):
  items=self.parse([['2026-11-01','V1','Cement',5,None,100],['2026-11-01','V1','Labour',1,None,200]])
  importer.mark_duplicates(items,[]);self.assertEqual([x['status'] for x in items],['new','new'])
 def test_same_file_extra_copy_review_and_zero_amount(self):
  items=self.parse([['2026-11-01','','Free stamp',1,None,0]]*3)
  importer.mark_duplicates(items,[]);self.assertEqual([x['status'] for x in items],['new','possible','possible'])
 def test_amount_formats_and_true_date_epochs(self):
  for v,n in [('PKR 72,500',72500),('(1,250)',-1250),('Rs. 1,250/-',1250),('0',0)]:self.assertEqual(importer.parse_amount(v),n)
  self.assertIsNone(importer.parse_amount(float('inf')));self.assertIsNone(importer.parse_amount(True))
  from openpyxl.utils.datetime import to_excel
  d=datetime.datetime(2026,11,9)
  self.assertEqual(importer.parse_date(to_excel(d,MAC_EPOCH),epoch=MAC_EPOCH)[0],'2026-11-09')

class ImportAPI(unittest.TestCase):
 def setUp(self):
  self.e=Env('import-integrity');self.lid=self.e.post('/api/ledgers',{'name':'Construction','type':'plot','opening':1000})[1]['id']
 def tearDown(self):self.e.close()
 def inspect(self,rows=None,workbook=None,**options):
  if workbook is None:
   workbook=Workbook();ws=workbook.active;ws.append(['Date','Voucher no.','Discription','Qty','Dr','Cr'])
   for row in rows or []:ws.append(row)
  path=self.e.home/'input.xlsx';workbook.save(path)
  st,ins,_=self.e.upload('/api/import/inspect',path);self.assertEqual(st,200,ins)
  d={'token':ins['token'],'header_row':ins['detected']['header_row'],'mapping':ins['detected']['mapping'],'ledger_id':self.lid,**options}
  st,pv,_=self.e.post('/api/import/preview',d);self.assertEqual(st,200,pv)
  return d,pv
 def apply(self,d,pv,rows=None,**kw):
  return self.e.post('/api/import/apply',{**d,'preview_id':pv['preview_id'],'rows':rows if rows is not None else [i['row'] for i in pv['items']],**kw})
 def snapshot(self):
  with sqlite3.connect(self.e.home/'kharchabook.sqlite3') as c:return '\n'.join(c.iterdump())
 def test_changed_description_manual_review_and_readonly_preview(self):
  add(self.e,self.lid,'Cement',100,date='2026-11-01',voucher='V1',qty=5)
  before=self.snapshot();d,pv=self.inspect([['2026-11-01','V1','Cement revised',5,None,100]])
  self.assertEqual(pv['items'][0]['status'],'possible');self.assertEqual(self.snapshot(),before)
  self.assertEqual(self.apply(d,pv)[0],400)
  self.assertEqual(self.apply(d,pv,reviewed_rows=[2])[0],200)
  self.assertEqual(len(self.e.get('/api/ledger/'+self.lid)[1]['items']),2)
 def test_repeat_same_request_exactly_once_and_reimport_zero(self):
  d,pv=self.inspect([['2026-11-01','V1','Bricks',5,None,1250]])
  first=self.apply(d,pv);second=self.apply(d,pv)
  self.assertEqual(first[0],200,first);self.assertEqual(second[1]['batch'],first[1]['batch']);self.assertTrue(second[1]['replayed'])
  d2,pv2=self.inspect([['2026-11-01','V1','Bricks',5,None,1250]])
  self.assertEqual(pv2['items'][0]['status'],'duplicate');self.assertEqual(self.apply(d2,pv2)[1]['added'],0)
  self.assertEqual(len(self.e.get('/api/ledger/'+self.lid)[1]['items']),1)
 def test_excel_calendar_date_and_mixed_text_date_orders(self):
  for scope,epoch in [('plot',WINDOWS_EPOCH),('general',MAC_EPOCH)]:
   with self.subTest(scope=scope):
    lid=self.e.post('/api/ledgers',{'name':scope+' dates','type':scope})[1]['id']
    add(self.e,lid,'Cement',100,date='2026-03-05',voucher='V1')
    add(self.e,lid,'Labour',200,date='2026-03-05',voucher='V2')
    before=self.snapshot()
    wb=Workbook();wb.epoch=epoch;ws=wb.active;ws.append(['Date','Voucher','Description','Amount'])
    march=datetime.datetime(2026,3,5)
    ws.append([march,'V1','Cement',100]);ws['A2'].number_format='mm/dd/yyyy'
    ws.append([march,'V1','Cement',100]);ws['A3'].number_format='dd/mm/yyyy'
    ws.append(['03/05/2026','V2','Labour',200]);ws.append(['05/03/2026','V2','Labour',200])
    ws.append(['2026-03-20','V3','ISO entry',300]);ws.append(['21/03/2026','V4','Day-first only',400])
    ws.append(['03/22/2026','V5','Month-first only',500])
    d,pv=self.inspect(workbook=wb,ledger_id=lid,scope=scope)
    with ZipFile(self.e.home/'input.xlsx') as archive:
     xml=ElementTree.fromstring(archive.read('xl/worksheets/sheet1.xml'))
     cells={cell.get('r'):cell for cell in xml.findall('.//{*}c')}
     for ref in ('A2','A3'):
      self.assertEqual(cells[ref].get('t'),'n')
      self.assertEqual(float(cells[ref].find('{*}v').text),to_excel(march,epoch))
     self.assertNotEqual(cells['A2'].get('s'),cells['A3'].get('s'))
     self.assertEqual(cells['A4'].get('t'),'inlineStr')
     self.assertEqual(cells['A4'].find('.//{*}t').text,'03/05/2026')
    self.assertEqual([r['date_format'] for r in pv['items'][:2]],['mm/dd/yyyy','dd/mm/yyyy'])
    self.assertEqual([r['raw_date'] for r in pv['items'][:2]],['2026-03-05 00:00:00']*2)
    self.assertEqual([(r['date'],r['status']) for r in pv['items']],[
     ('2026-03-05','duplicate'),('2026-03-05','possible'),(None,'error'),(None,'error'),
     ('2026-03-20','new'),('2026-03-21','new'),('2026-03-22','new')])
    self.assertEqual(self.apply(d,pv,rows=[4],reviewed_rows=[4])[0],400)
    for order,exact,alternate,incompatible in [('mdy',4,5,7),('dmy',5,4,8)]:
     config={**d,'date_order':order}
     st,resolved,_=self.e.post('/api/import/preview',config);self.assertEqual(st,200,resolved)
     rows={r['row']:r for r in resolved['items']}
     self.assertEqual((rows[exact]['date'],rows[exact]['status']),('2026-03-05','duplicate'))
     self.assertEqual((rows[alternate]['date'],rows[alternate]['status']),('2026-05-03','possible'))
     self.assertEqual(rows[incompatible]['status'],'error')
     self.assertEqual(self.apply(config,resolved,rows=[alternate])[0],400)
    self.assertEqual(self.snapshot(),before)
 def test_stored_may_date_checks_march_even_when_references_differ(self):
  original=add(self.e,self.lid,'Cement from supplier',1250,date='2026-03-05',voucher='V5',qty=4)
  before=self.snapshot()
  d,pv=self.inspect([[datetime.date(2026,5,3),'V8','Building material',1,None,1250]])
  item=pv['items'][0]
  self.assertEqual((item['date'],item['status'],item['requires_review']),('2026-05-03','possible',True))
  self.assertEqual([r['id'] for r in item['candidates']],[original])
  self.assertEqual(self.apply(d,pv)[0],400)
  self.assertEqual(self.snapshot(),before)
  st,result,_=self.apply(d,pv,reviewed_rows=[2]);self.assertEqual(st,200,result)
  st,result,_=self.e.post('/api/batch/'+result['batch']+'/undo');self.assertEqual(st,200,result)
  rows=self.e.get('/api/ledger/'+self.lid)[1]['items']
  self.assertEqual([(r['id'],r['date'],r['voucher'],r['description'],r['amount']) for r in rows],
                   [(original,'2026-03-05','V5','Cement from supplier',1250)])
 def test_march_may_export_reimport_preserves_both_register_layouts(self):
  for scope in ('plot','general'):
   lid=self.e.post('/api/ledgers',{'name':scope+' export','type':scope,'opening':1000})[1]['id']
   voucher='V5' if scope=='plot' else ''
   add(self.e,lid,'Cement',1250,date='2026-03-05',voucher=voucher)
   add(self.e,lid,'Refund',250,date='2026-05-03',direction='adjustment',voucher=voucher)
   before=self.snapshot()
   st,raw,_=self.e.get('/export.xlsx?ledger='+lid);self.assertEqual(st,200)
   path=self.e.home/'roundtrip.xlsx';path.write_bytes(raw)
   st,ins,_=self.e.upload('/api/import/inspect',path);self.assertEqual(st,200,ins)
   det=ins['detected']
   d={'token':ins['token'],'header_row':det['header_row'],'mapping':det['mapping'],
      'opening_column':det['balance_column'],'ledger_id':lid,'scope':scope,'date_order':'mdy'}
   st,pv,_=self.e.post('/api/import/preview',d);self.assertEqual(st,200,pv)
   self.assertEqual([(r['date'],r['voucher'],r['amount'],r['direction'],r['status']) for r in pv['items']],
                    [('2026-03-05',voucher,1250,'expense','duplicate'),('2026-05-03',voucher,250,'adjustment','duplicate')])
   self.assertEqual(pv['opening'],1000)
   self.assertEqual(self.snapshot(),before)
 def test_commit_revalidates_concurrent_payment(self):
  d,pv=self.inspect([['2026-11-01','V1','Bricks revised',5,None,1250]])
  add(self.e,self.lid,'Bricks',1250,date='2026-11-01',voucher='V1',qty=5)
  self.assertEqual(self.apply(d,pv)[0],400)
  self.assertEqual(len(self.e.get('/api/ledger/'+self.lid)[1]['items']),1)
 def test_stale_already_exists_row_cannot_be_imported_after_removal(self):
  eid=add(self.e,self.lid,'Bricks',1250,date='2026-11-01',voucher='V1')
  d,pv=self.inspect([['2026-11-01','V1','Bricks',1,None,1250]])
  self.assertEqual(pv['items'][0]['status'],'duplicate')
  self.assertEqual(self.e.delete('/api/expense/'+eid)[0],200)
  before=self.snapshot()
  self.assertEqual(self.apply(d,pv)[0],400)
  self.assertEqual(self.snapshot(),before)
  st,fresh,_=self.e.post('/api/import/preview',d);self.assertEqual(st,200,fresh)
  self.assertEqual(fresh['items'][0]['status'],'new')
  self.assertEqual(self.apply(d,fresh)[1]['added'],1)
 def test_changed_amount_on_same_date_and_description_requires_review(self):
  eid=add(self.e,self.lid,'Cement',1250,date='2026-11-01',voucher='V1')
  d,pv=self.inspect([['2026-11-01','V1','Cement',1,None,1200],
                     ['2026-11-01','V1','Labour',1,None,1200],
                     ['2026-11-01','V1','Cement',1,1200,None]])
  self.assertEqual([row['status'] for row in pv['items']],['possible','new','new'])
  self.assertEqual([row['id'] for row in pv['items'][0]['candidates']],[eid])
  self.assertEqual(self.apply(d,pv,rows=[2])[0],400)
  self.assertEqual(self.e.delete('/api/expense/'+eid)[0],200)
  before=self.snapshot()
  self.assertEqual(self.apply(d,pv,rows=[2],reviewed_rows=[2])[0],400)
  self.assertEqual(self.snapshot(),before)
 def test_atomic_invalid_selection_and_undo_opening_idempotent(self):
  d,pv=self.inspect([['2026-11-01','','Plot',1,None,5000],['2026-11-01','V1','Bricks',5,None,1250],['bad','V2','Invalid',1,None,100]])
  before=self.snapshot();self.assertEqual(self.apply(d,pv)[0],400);self.assertEqual(self.snapshot(),before)
  st,r,_=self.apply(d,pv,rows=[3],set_opening=True);self.assertEqual(st,200,r)
  self.assertEqual(self.e.get('/api/ledger/'+self.lid)[1]['ledger']['opening'],5000)
  st,undo,_=self.e.post('/api/batch/'+r['batch']+'/undo');self.assertEqual(st,200,undo)
  data=self.e.get('/api/ledger/'+self.lid)[1];self.assertEqual(data['ledger']['opening'],1000);self.assertEqual(len(data['items']),0)
  self.assertEqual(self.e.post('/api/batch/'+r['batch']+'/undo')[1]['removed'],0)
 def test_invalid_formula_and_multisheet_selection(self):
  wb=Workbook();ws=wb.active;ws.title='Notes';ws.append(['not financial data'])
  ws=wb.create_sheet('November');ws.append(['Date','Description','Amount']);ws.append([datetime.datetime(2026,11,9),'Correct true date',1250]);ws.append([datetime.datetime(2026,11,10),'No formula cache','=100+20'])
  path=self.e.home/'sheets.xlsx';wb.save(path);st,ins,_=self.e.upload('/api/import/inspect',path);self.assertEqual(st,200,ins)
  st,selected,_=self.e.post('/api/import/sheet',{'token':ins['token'],'sheet':'November'});self.assertEqual(st,200,selected)
  d={'token':ins['token'],'header_row':selected['detected']['header_row'],'mapping':selected['detected']['mapping'],'ledger_id':self.lid,'sheet':'November'}
  st,pv,_=self.e.post('/api/import/preview',d);self.assertEqual(st,200,pv)
  self.assertEqual(pv['items'][0]['date'],'2026-11-09');self.assertEqual(pv['items'][1]['status'],'error')
 def test_general_opening_round_trip_including_opening_only_and_undo(self):
  for has_expense in (False,True):
   lid=self.e.post('/api/ledgers',{'name':'General opening '+str(has_expense),'type':'general','opening':5000})[1]['id']
   if has_expense:add(self.e,lid,'Food',100,date='2026-11-01')
   st,raw,_=self.e.get('/export.xlsx?ledger='+lid);self.assertEqual(st,200)
   file=self.e.home/'general-opening.xlsx';file.write_bytes(raw)
   ins=self.e.upload('/api/import/inspect',file)[1];det=ins['detected']
   d={'token':ins['token'],'header_row':det['header_row'],'mapping':det['mapping'],'opening_column':det['balance_column'],'ledger_id':'','scope':'general'}
   pv=self.e.post('/api/import/preview',d)[1];self.assertEqual(pv['opening'],5000)
   body={**d,'preview_id':pv['preview_id'],'rows':[r['row'] for r in pv['items']],'confirm_opening':True,'new_ledger':{'name':'Round trip '+str(has_expense),'type':'general','opening':5000}}
   st,result,_=self.e.post('/api/import/apply',body);self.assertEqual(st,200,result)
   data=self.e.get('/api/ledger/'+result['ledger_id'])[1];self.assertEqual(data['total'],5100 if has_expense else 5000)
   self.assertEqual(len(data['items']),1 if has_expense else 0,'opening must never become a fake expense')
   self.assertTrue(result['undo_available']);self.assertEqual(self.e.post('/api/batch/'+result['batch']+'/undo')[0],200)
   self.assertEqual(self.e.get('/api/ledger/'+result['ledger_id'])[0],404)

 def test_concurrent_retries_commit_only_one_copy(self):
  from concurrent.futures import ThreadPoolExecutor
  d,pv=self.inspect([['2026-11-01','V1','Concurrent request',1,None,500]])
  with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(lambda _:self.apply(d,pv),range(3)))
  self.assertTrue(all(r[0]==200 for r in results),results)
  self.assertEqual(len({r[1]['batch'] for r in results}),1)
  self.assertEqual(len(self.e.get('/api/ledger/'+self.lid)[1]['items']),1)
 def test_interrupted_transaction_rolls_back_and_retry_is_safe(self):
  from unittest.mock import patch
  d,pv=self.inspect([['2026-11-01','V1','First row',1,None,500],['2026-11-01','V2','Second row',1,None,600]])
  original=self.e.app.store.add_expense;calls=[]
  def interrupted(*args,**kwargs):
   calls.append(1)
   if len(calls)==2:raise self.e.app.store.Invalid('Simulated interruption before commit')
   return original(*args,**kwargs)
  before=self.snapshot()
  with patch.object(self.e.app.store,'add_expense',side_effect=interrupted):self.assertEqual(self.apply(d,pv)[0],400)
  self.assertEqual(self.snapshot(),before,'no partial transaction, history or request receipt committed')
  self.assertEqual(self.apply(d,pv)[1]['added'],2)

 def test_ledger_boundaries_never_silently_normalize_zero_or_nan(self):
  for field,value in [('qty',0),('qty','NaN'),('rate','NaN'),('qty',True),('amount',True),('date','20261101')]:
   st,r,_=self.e.post('/api/expenses',{'ledger_id':self.lid,'date':'2026-11-01','description':'Boundary','amount':100,field:value});self.assertEqual(st,400,(field,value,r))

if __name__=='__main__':unittest.main()
