"""KharchaBook 2.4: period/filter-aware exports with correct running balances, shared search rules,
optional units (no migration), historic data untouched. Financial results are checked against an
independent calculation from raw database rows and an independent evaluation of the Excel formulas."""
import os,sys,io,re,json,sqlite3,hashlib,unittest,subprocess,shutil,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(ROOT))
from test_backend import Env,add
from openpyxl import load_workbook

def evaluate(ws):
 """Independent evaluator for the export's formulas (=X$n+SUM(A$a:Ab)-SUM(B$a:Bb) and simpler)."""
 cache={}
 def val(ref):
  ref=ref.replace('$','')
  if ref in cache:return cache[ref]
  v=ws[ref].value
  r=calc(v[1:]) if isinstance(v,str) and v.startswith('=') else (v or 0)
  cache[ref]=r;return r
 def calc(expr):
  def sm(m):
   c1,r1,c2,r2=m.group(1),int(m.group(2)),m.group(3),int(m.group(4))
   assert c1==c2;return str(sum((ws[f'{c1}{r}'].value or 0) for r in range(r1,r2+1)))
  e=re.sub(r'SUM\(([A-Z])\$?(\d+):([A-Z])\$?(\d+)\)',sm,expr)
  e=re.sub(r'([A-Z])\$?(\d+)',lambda m:str(val(m.group(1)+m.group(2))),e)
  assert re.fullmatch(r'[\d+\-\s.]+',e),e
  return eval(e)
 return val

def sheet(b):return load_workbook(io.BytesIO(b)).active
def rows_of(ws,first):
 return [r for r in ws.iter_rows(min_row=first) if r[0].value is not None]

class V24(unittest.TestCase):
 def setUp(self):self.envs=[]
 def tearDown(self):
  for e in self.envs:
   try:e.close()
   except Exception:pass
 def env(self,name='pc'):
  e=Env(name);self.envs.append(e);return e
 def raw(self,e,lid):
  c=sqlite3.connect(e.home/'kharchabook.sqlite3');c.row_factory=sqlite3.Row
  try:
   L=dict(c.execute('select * from ledgers where id=?',(lid,)).fetchone())
   X=[dict(r) for r in c.execute('select * from expenses where ledger_id=? order by date,created_at,rowid',(lid,))]
  finally:c.close()
  return L,X
 def book(self,e,typ='plot',opening=1_000_000):
  lid=e.post('/api/ledgers',{'name':'Plot 9' if typ=='plot' else 'Home','type':typ,'opening':opening})[1]['id']
  data=[('2026-05-02','V1','Bricks 5000',75000,'expense'),('2026-05-20','V1','Gera dumper 1',44000,'expense'),('2026-06-03','V2','Refund from supplier',5000,'adjustment'),
        ('2026-06-15','V3','Gaira dumper 2',46000,'expense'),('2026-07-01','V4','Cement 50 bags',72500,'expense'),('2026-07-09','V4','Labour week',25000,'expense'),
        ('2026-07-31','V5','Chunnai masonry',30000,'expense'),('2026-08-02','V6','Gera dumper 3',45500,'expense')]
  for d,v,desc,a,dr in data:add(e,lid,desc,a,date=d,voucher=v,direction=dr)
  return lid

 def check_period(self,e,lid,dfrom,dto,typ):
  L,X=self.raw(e,lid);sg=lambda x:x['amount'] if x['direction']=='expense' else -x['amount']
  prior=[x for x in X if x['date']<dfrom];per=[x for x in X if dfrom<=x['date']<=dto]
  carry=L['opening']+sum(map(sg,prior));closing=carry+sum(map(sg,per))
  st,b,h=e.get(f'/export.xlsx?ledger={lid}&from={dfrom}&to={dto}');self.assertEqual(st,200)
  ws=sheet(b);v=evaluate(ws);first=3 if typ=='plot' else 2
  rr=rows_of(ws,first)
  if carry or prior:
   bf=rr[0];self.assertEqual(bf[2 if typ=='plot' else 1].value,'Brought forward')
   self.assertEqual(bf[len(rr[0])-1].value if False else v(f"{'G' if typ=='plot' else 'D'}{first}"),carry)
   money_cols=[4,5] if typ=='plot' else [2]
   self.assertTrue(all(bf[c].value is None for c in money_cols),'brought-forward row has no Dr/Cr/Amount: it is not a transaction')
   if typ=='plot':self.assertIsNone(bf[3].value,'no quantity on the brought-forward row')
   rr=rr[1:]
  self.assertEqual(len(rr),len(per))
  last=first+len(rows_of(ws,first))-1
  self.assertEqual(v(f"{'G' if typ=='plot' else 'D'}{last}"),closing,'last Total = independent closing balance')
  if typ=='plot':
   self.assertEqual(sum(r[5].value or 0 for r in rr),sum(x['amount'] for x in per if x['direction']=='expense'))
   self.assertEqual(sum(r[4].value or 0 for r in rr),sum(x['amount'] for x in per if x['direction']=='adjustment'))
   self.assertEqual([r[1].value for r in rr],[x['voucher'] or None for x in per],'vouchers exactly as stored')
  else:
   self.assertEqual(sum(r[2].value or 0 for r in rr),sum(map(sg,per)))
  return closing

 def test_period_excel_plot_and_general_reconcile_independently(self):
  e=self.env()
  p=self.book(e,'plot',1_000_000)
  self.assertEqual(self.check_period(e,p,'2026-07-01','2026-07-31','plot'),1_000_000+75000+44000-5000+46000+72500+25000+30000)
  self.check_period(e,p,'2026-06-01','2026-06-30','plot')        # period containing an adjustment
  g=self.book(e,'general',0);self.check_period(e,g,'2026-07-01','2026-07-31','general')
  g2=self.book(e,'general',20000);self.check_period(e,g2,'2026-06-01','2026-07-31','general')   # general with an opening amount
  # general period with nothing before it and no opening: no brought-forward row at all
  st,b,_=e.get(f'/export.xlsx?ledger={g}&from=2026-05-01&to=2026-05-31');ws=sheet(b)
  self.assertNotEqual(ws['B2'].value,'Brought forward');self.assertEqual(ws['B2'].value,'Bricks 5000')

 def test_period_pdf_matches_excel_closing(self):
  if not shutil.which('pdftotext'):self.skipTest('pdftotext not available')
  e=self.env();p=self.book(e)
  st,b,_=e.get(f'/export.pdf?ledger={p}&from=2026-07-01&to=2026-07-31');f=e.home/'p.pdf';f.write_bytes(b)
  t=subprocess.run(['pdftotext',str(f),'-'],capture_output=True,text=True).stdout
  self.assertIn('1,287,500',t.replace(' ',','),'PDF closing equals the independent figure')
  self.assertIn('Brought forward',t)

 def test_search_export_excel_and_pdf(self):
  e=self.env();p=self.book(e)
  L,X=self.raw(e,p);m=lambda x:any(w in x['description'].lower() for w in('gera','gaira'))
  want=[x for x in X if m(x)]
  st,b,h=e.get(f'/export.xlsx?ledger={p}&q=gera,%20gaira');ws=sheet(b);v=evaluate(ws)
  rr=rows_of(ws,3);self.assertEqual([r[2].value for r in rr],[x['description'] for x in want],'every match, no brought-forward row')
  self.assertEqual(v(f'G{2+len(rr)}'),sum(x['amount'] for x in want),'Total = running total of matches only')
  self.assertIn('search “gera, gaira”',ws['I2'].value);self.assertIn('filtered',h['Content-Disposition'])
  # search + period
  st,b,_=e.get(f'/export.xlsx?ledger={p}&q=gera&from=2026-06-01&to=2026-12-31');rr=rows_of(sheet(b),3)
  self.assertEqual([r[2].value for r in rr],['Gera dumper 3'])
  if shutil.which('pdftotext'):
   st,b,_=e.get(f'/export.pdf?ledger={p}&q=dumper');f=e.home/'s.pdf';f.write_bytes(b)
   t=subprocess.run(['pdftotext',str(f),'-'],capture_output=True,text=True).stdout
   self.assertIn('135,500',t);self.assertIn('matching',t);self.assertNotIn('Bricks 5000',t)

 def test_full_export_unchanged_and_to_only_export(self):
  e=self.env();p=self.book(e)
  import ledger_excel
  with e.app.connection() as c:
   L=dict(c.execute('select * from ledgers where id=?',(p,)).fetchone());items=ledger_excel.rows(c,p)
  dump=lambda b:[[(c.value,c.number_format) for c in r] for r in sheet(b).iter_rows()]
  self.assertEqual(dump(e.get(f'/export.xlsx?ledger={p}')[1]),dump(ledger_excel.sheet_bytes(L,items)),'full export = the original generator, untouched')
  ws=sheet(e.get(f'/export.xlsx?ledger={p}&to=2026-06-30')[1]);v=evaluate(ws)
  self.assertEqual(ws['C3'].value,'Plot');self.assertEqual(v('G6'),1_000_000+75000+44000-5000)

 def test_search_rules(self):
  import store
  m=store.search_matcher
  x=lambda **k:{'description':'','voucher':'','category':'','subcategory':'','amount':0,**k}
  self.assertTrue(m('gera, gaira')(x(description='GAIRA 03 dumper')))
  self.assertFalse(m('gera, gaira')(x(description='Sand')))
  self.assertTrue(m('gera material')(x(description='Gera',category='Material')))
  self.assertFalse(m('gera material')(x(description='Gera',category='Labour')))
  self.assertTrue(m('cement')(x(description='50 bags',subcategory='Cement')),'sub-category searched')
  self.assertTrue(m('72,500')(x(amount=72500)));self.assertTrue(m('Rs 72500')(x(amount=72500)));self.assertFalse(m('72,500')(x(amount=7250)))
  self.assertTrue(m('v12')(x(voucher='V12')))

 def test_units_optional_no_migration_and_round_trip(self):
  e=self.env();p=self.book(e)
  db=e.home/'kharchabook.sqlite3'
  self.assertEqual(sqlite3.connect(db).execute('pragma user_version').fetchone()[0],5,'units cause no additional migration beyond the additive Project File baseline')
  st,r,_=e.post('/api/expenses',{'ledger_id':p,'date':'2026-09-01','description':'Cement DG','amount':29600,'qty':20,'unit':'bags','rate':1480});self.assertEqual(st,200,r)
  x=[i for i in e.get('/api/ledger/'+p)[1]['items'] if i['id']==r['id']][0];self.assertEqual((x['qty'],x['unit']),(20,'bags'))
  e.put('/api/expense/'+r['id'],{**{k:x[k] for k in('ledger_id','date','description','amount','qty','category')},'voucher':''})   # an older client without 'unit'
  self.assertEqual([i for i in e.get('/api/ledger/'+p)[1]['items'] if i['id']==r['id']][0]['unit'],'bags','unit kept when not sent')
  for bad in('50','x'*21,'#$'):self.assertEqual(e.post('/api/expenses',{'ledger_id':p,'date':'2026-09-01','description':'y','amount':1,'unit':bad})[0],400,bad)
  # Excel layout unchanged: Qty stays a number, no unit column
  ws=sheet(e.get(f'/export.xlsx?ledger={p}')[1]);row=[r for r in ws.iter_rows(min_row=3) if r[2].value=='Cement DG'][0]
  self.assertEqual(row[3].value,20);self.assertEqual(ws.max_column,7)
  # backup / transfer carries the unit; merge sees a unit change as a change
  f=Path(e.post('/api/backup/save',{'folder':str(e.home/'o')})[1]['path'])
  b=self.env('b');ins=b.upload('/api/restore/inspect',f)[1];b.post('/api/restore/apply',{'token':ins['token'],'mode':'replace'})
  self.assertEqual([i for i in b.get('/api/ledger/'+p)[1]['items'] if i['id']==r['id']][0]['unit'],'bags')
  import backup;self.assertIn('unit',backup.changed_fields({**x,'unit':'bag'},{**x,'unit':'ton'}))
  # undo of an edit restores the unit too
  st,_,_=e.put('/api/expense/'+r['id'],{**x,'unit':'ton','voucher':''})
  h=[i for i in e.get('/api/history?ledger='+p)[1]['items'] if i['action']=='update'][0];e.post(f"/api/history/{h['id']}/restore")
  self.assertEqual([i for i in e.get('/api/ledger/'+p)[1]['items'] if i['id']==r['id']][0]['unit'],'bags')

 def test_reading_and_exporting_never_change_history(self):
  e=self.env();p=self.book(e)
  db=e.home/'kharchabook.sqlite3'
  snap=lambda:hashlib.sha256(json.dumps(sqlite3.connect(db).execute('select id,date,voucher,description,category,subcategory,qty,rate,unit,amount,direction,created_at from expenses order by id').fetchall()).encode()).hexdigest()
  before=snap()
  for u in(f'/api/ledger/{p}',f'/export.xlsx?ledger={p}',f'/export.xlsx?ledger={p}&from=2026-06-01&to=2026-07-31',f'/export.xlsx?ledger={p}&q=gera',f'/export.pdf?ledger={p}&q=gera',f'/export.pdf?ledger={p}&from=2026-07-01',f'/api/meta?ledger={p}'):
   self.assertEqual(e.get(u)[0],200,u)
  self.assertEqual(snap(),before,'quantities (incl. Qty 1), vouchers, amounts untouched')

if __name__=='__main__':unittest.main()
