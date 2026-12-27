"""Excel / CSV import with automatic column detection, preview and duplicate detection.

Understands the user's original register formats (and KharchaBook's own Excel export):
  Plot:    Date | Voucher no. | Discription | Qty | Dr | Cr | Total Amount   (Cr = expense, Dr = adjustment)
  General: DATE | DISCRIPTION | AMOUNT | TOTAL                              (negative amount = adjustment)
plus common variations (Particulars, Narration, Debit/Credit, Amount (Rs), dd/mm/yyyy dates...).
"""
import csv,io,re,datetime,math
from collections import defaultdict, Counter
from pathlib import Path
import store

SYN={
 'date':['date','dated','dt','transaction date','entry date','day'],
 'voucher':['voucher','voucher no','voucher no.','voucher number','v no','v.no','vno','vch','ref','ref no','reference','receipt','receipt no','bill no','invoice'],
 'description':['description','discription','descripton','details','detail','particulars','particular','narration','item','items','expense','expenses','remarks','purpose','name'],
 'category':['category','head','account','type','expense head','group'],
 'qty':['qty','quantity','qnty','units'],
 'rate':['quoted rate'],
 'rate_basis':['rate basis'],
 'dr':['dr','debit','dr.','debit (rs)','debit amount'],
 'cr':['cr','credit','cr.','credit (rs)','credit amount'],
 'amount':['amount','amt','rs','rupees','price','cost','amount (rs)','amount rs','paid','payment','value','pkr'],
 'total':['total','total amount','balance','running total','running balance','cumulative','net'],
}
FIELDS=['date','voucher','description','category','qty','dr','cr','amount','rate','rate_basis']
# Category suggestions from description keywords, per register type (matches the default lists).
KEYWORDS_PLOT=[('Material',['cement','sand','bajri','crush','steel','sarya','saria','brick','eent','gera','gaira','dumper','tile','marble','paint','pipe','wire','wood','door','glass','material','block','sanitary']),
 ('Labour',['labour','labor','mazdoor','mistri','mason','wage','dihari','helper','thekedar','contractor']),
 ('Excavation',['excavation','digging','khudai']),('Machinery',['machine','excavator','jcb','mixer','crane','roller','generator','shuttering']),
 ('Water',['water','bouzer','bowser','tanker']),('Utilities',['electric','electricity','bijli','gas','sui','wapda','meter','internet','ptcl',' bill']),
 ('Government Fees',['rda','cda','tax','challan','fee','fbr','noc','approval','submission']),('Registry',['registry','stamp','mutation','transfer','intiqal']),
 ('Professional Fees',['architect','engineer','lawyer','consultant','soil test','design','naqsha','survey']),('Commission',['commission','dalali']),
 ('Transport',['transport','fuel','petrol','diesel','rickshaw','taxi','careem','freight','loader','truck','rent a car']),
 ('Security',['security','guard','chowkidar']),('Office',['stationery','photocopy','photocopies','printing','office'])]
KEYWORDS_GENERAL=[('Salary',['salary','salaries','tankhwah','wages','servant','maid','driver','cook']),('Groceries',['grocery','groceries','sabzi','vegetable','fruit','milk','doodh','atta','flour','rice','meat','chicken','bakery','tea']),
 ('Education',['school','college','tuition','uniform','books','university','academy','fee']),('Hostel',['hostel','mess']),
 ('Utilities',['electric','electricity','bijli','gas','sui','wapda','internet','ptcl','water bill',' bill','mobile','phone']),
 ('Transport',['fuel','petrol','diesel','rickshaw','taxi','careem','uber','bus','fare','car']),('Medical',['medical','medicine','doctor','hospital','clinic','pharmacy','lab test']),
 ('Maintenance',['repair','maintenance','plumber','electrician','paint','service']),('Household',['home','ghar','kitchen','furniture','shopper','ghass','household','cleaning']),
 ('Personal',['clothes','shoes','gift','personal','salon','barber'])]
KEYWORDS=KEYWORDS_PLOT

def guess_category(desc,known=None,scope='plot'):
 d=' '+str(desc or '').lower()+' '
 for cat,words in (KEYWORDS_GENERAL if scope=='general' else KEYWORDS_PLOT):
  if any(w in d for w in words):return cat
 return 'Miscellaneous'

def norm_head(v):return re.sub(r'[^a-z0-9. ]','',re.sub(r'\s+',' ',str(v or '').strip().lower())).strip()

class TableRows(list):
 """Source metadata stays alongside values; formulas are never executed by import."""
 pass

def read_table(path,filename,sheet=None):
 ext=Path(filename).suffix.lower()
 if ext in('.xlsx','.xlsm'):
  from openpyxl import load_workbook
  try:wb=load_workbook(path,read_only=True,data_only=True)
  except Exception:raise store.Invalid('This Excel file could not be opened. If it is an old .xls file, open it in Excel and “Save As” .xlsx.')
  raw=None
  try:
   if sheet is not None and sheet not in wb.sheetnames:raise store.Invalid('Choose an existing worksheet.')
   ws=wb[sheet] if sheet is not None else wb.worksheets[0]
   max_r=ws.max_row or 0;max_c=ws.max_column or 0
   if max_r*max_c>2_000_000 or max_r>100_000 or max_c>256:
    raise store.Invalid('This worksheet is too large. Export a smaller used range (100,000 rows / 2 million cells maximum).')
   rows=TableRows()
   rows.date_formats={}
   total_cells=0
   for i,row in enumerate(ws.iter_rows()):
    total_cells+=len(row)
    if i>=100_000 or total_cells>2_000_000 or len(row)>256:
     raise store.Invalid('This worksheet is too large. Export a smaller used range (100,000 rows / 2 million cells maximum).')
    rows.append([cell.value for cell in row])
    for j,cell in enumerate(row):
     if cell.data_type=='d' and isinstance(cell.value,datetime.date):
      rows.date_formats[i,j]=cell.number_format
   rows.epoch=wb.epoch;rows.sheet=ws.title;rows.sheets=list(wb.sheetnames)
   raw=load_workbook(path,read_only=True,data_only=False)
   rows.formulas={(i,j) for i,row in enumerate(raw[ws.title].iter_rows()) for j,cell in enumerate(row) if cell.data_type=='f'}
   return rows,rows.sheets
  finally:
   wb.close()
   if raw:raw.close()
 if ext=='.xls':raise store.Invalid('Old .xls files aren’t supported. Open the file in Excel and choose File › Save As › Excel Workbook (.xlsx).')
 if ext in('.csv','.txt'):
  raw=Path(path).read_bytes()
  for enc in('utf-8-sig','cp1252','latin-1'):
   try:text=raw.decode(enc);break
   except UnicodeDecodeError:continue
  try:dialect=csv.Sniffer().sniff(text[:4096],delimiters=',;\t')
  except Exception:dialect=csv.excel
  out=[];cells=0
  for r in csv.reader(io.StringIO(text),dialect):
   out.append(r);cells+=len(r)
   if len(out)>100_000 or cells>2_000_000:raise store.Invalid('This file is too large (100,000 rows or 2 million cells at most).')
  return out,['CSV']
 raise store.Invalid('Please choose an Excel (.xlsx) or CSV file.')

def detect(rows):
 """Find the header row and map columns to fields."""
 best=(0,None,{})
 for i,row in enumerate(rows[:25]):
  m={}
  for j,v in enumerate(row):
   h=norm_head(v)
   if not h:continue
   for f,names in SYN.items():
    if h in names or (f in('description','amount','date') and any(h.startswith(n+' ') for n in names)):
     if f not in m:m[f]=j
     break
  score=len([f for f in m if f!='total'])+(2 if 'description' in m else 0)+(1 if ('amount' in m or 'cr' in m or 'dr' in m) else 0)
  if score>best[0] and len(m)>=2:best=(score,i,m)
 _,hdr,m=best
 title=''
 for row in rows[:(hdr if hdr is not None else 3)]:
  vals=[str(v).strip() for v in row if v not in(None,'')]
  if len(vals)==1 and len(vals[0])>3:title=vals[0];break
 balance_column=m.pop('total',None)
 if hdr is None:  # no header: guess date / text / number columns from the first rows
  hdr=-1;m=guess_columns(rows)
 return {'header_row':hdr,'mapping':m,'balance_column':balance_column,'title':title,'headers':[str(v) if v is not None else '' for v in (rows[hdr] if hdr>=0 else [])]}

def guess_columns(rows):
 m={};sample=[r for r in rows[:30] if any(v not in(None,'') for v in r)]
 if not sample:return m
 n=max(len(r) for r in sample)
 for j in range(n):
  vals=[r[j] for r in sample if j<len(r) and r[j] not in(None,'')]
  if not vals:continue
  if 'date' not in m and sum(1 for v in vals if parse_date(v,epoch=getattr(rows,'epoch',None))[0] or ambiguous_text_date(v))>=len(vals)*.6:m['date']=j
  elif 'description' not in m and sum(1 for v in vals if isinstance(v,str) and parse_amount(v) is None)>=len(vals)*.6:m['description']=j
  elif 'amount' not in m and sum(1 for v in vals if parse_amount(v) is not None)>=len(vals)*.6:m['amount']=j
 return m

DATE_FORMATS=['%d-%b-%Y','%d-%b-%y','%d %b %Y','%d %B %Y','%b %d, %Y','%B %d, %Y','%d %b, %Y']
NUMERIC_DATE=re.compile(r'(\d{1,2})[./-](\d{1,2})[./-](\d{4})')
AMBIGUOUS_DATE='Ambiguous date: choose DD/MM or MM/DD for this file'

def date_text(v):
 return re.sub(r'\s+00:00(:00)?$','',str(v).strip())

def ambiguous_parts(a,b):
 return 1<=a<=12 and 1<=b<=12 and a!=b

def ambiguous_text_date(v):
 match=NUMERIC_DATE.fullmatch(date_text(v)) if isinstance(v,str) else None
 return bool(match and int(match[3]) and ambiguous_parts(int(match[1]),int(match[2])))

def parse_date(v,date_order='auto',epoch=None):
 if v is None or v=='':return None,None
 if isinstance(v,bool):return None,'Invalid date'
 if isinstance(v,datetime.datetime):return v.date().isoformat(),None
 if isinstance(v,datetime.date):return v.isoformat(),None
 if isinstance(v,(int,float)):
  if not math.isfinite(v) or not 20000<v<80000:return None,'Invalid Excel serial date'
  from openpyxl.utils.datetime import from_excel, WINDOWS_EPOCH
  try:return from_excel(v,epoch or WINDOWS_EPOCH).date().isoformat(),None
  except (ValueError,OverflowError,AttributeError):return None,'Invalid Excel serial date'
 s=date_text(v)
 try:
  if re.fullmatch(r'\d{4}[-/]\d{1,2}[-/]\d{1,2}',s):
   y,m,d=map(int,re.split('[-/]',s));return datetime.date(y,m,d).isoformat(),None
  numeric=NUMERIC_DATE.fullmatch(s)
  if numeric:
   a,b,y=map(int,numeric.groups())
   if date_order not in ('auto','dmy','mdy'):return None,'Choose DD/MM or MM/DD'
   if date_order=='auto':
    if y and ambiguous_parts(a,b):return None,AMBIGUOUS_DATE
    date_order='dmy' if a>12 or a==b else 'mdy'
   d,m=(a,b) if date_order=='dmy' else (b,a)
   return datetime.date(y,m,d).isoformat(),None
  for fmt in DATE_FORMATS:
   try:
    d=datetime.datetime.strptime(s,fmt).date()
    return d.isoformat(),('Two-digit year: verify the interpreted year' if '%y' in fmt else None)
   except ValueError:continue
 except (ValueError,OverflowError):return None,'Date is invalid for the chosen format'
 return None,'Date missing or not recognised'

def parse_amount(v):
 if v is None or v=='' or isinstance(v,bool):return None
 if isinstance(v,(int,float)):
  return float(v) if math.isfinite(v) else None
 s=re.sub(r'/-$','',str(v).strip()).strip();neg=s.startswith('(') and s.endswith(')')
 if neg:s=s[1:-1].strip()                     # (1,200) and (Rs 1,200) are negative amounts
 s=re.sub(r'(?i)^\s*(?:rs\.?|pkr)\s*','',s).strip()
 s=re.sub(r'/-$','',s).strip()
 if neg and s.startswith('-'):return None     # (-100) is not guessed
 # Commas must be genuine thousands separators; never turn 1,2 into 12.
 if not re.fullmatch(r'-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?',s):return None
 try:n=float(s.replace(',',''))
 except (ValueError,OverflowError):return None
 return (-n if neg else n) if math.isfinite(n) else None

SKIP_DESC={'total','grand total','sub total','subtotal','balance','balance b/f','balance c/f','b/f','c/f','opening balance','closing balance','brought forward'}
def parse(rows,header_row,mapping,known=None,scope='plot',date_order='auto',carry_dates=False,balance_column=None):
 if not isinstance(header_row,int) or header_row < -1 or header_row>=len(rows):raise store.Invalid('Choose a valid header row.')
 if any(k not in FIELDS or not isinstance(v,int) or v<0 or v>255 for k,v in mapping.items()):raise store.Invalid('Invalid column mapping.')
 if len(set(mapping.values()))!=len(mapping):raise store.Invalid('Each column can have only one meaning.')
 if not {'date','description'}<=set(mapping) or not set(mapping)&{'amount','dr','cr'}:raise store.Invalid('Map Date, Description and an Amount or Dr/Cr column.')
 if balance_column is not None and (not isinstance(balance_column,int) or balance_column<0 or balance_column>255 or balance_column in mapping.values()):raise store.Invalid('Invalid opening balance context column.')
 if date_order not in ('auto','dmy','mdy'):raise store.Invalid('Choose a supported date format.')
 items=[];opening=None;last_date=None
 formulas=getattr(rows,'formulas',set())
 for i in range(header_row+1,len(rows)):
  r=rows[i]
  g=lambda f:(r[mapping[f]] if f in mapping and mapping[f]<len(r) else None)
  if all(v in(None,'') for v in r):continue
  desc=re.sub(r'\s+',' ',str(g('description') or '').strip())
  cr=parse_amount(g('cr'));dr=parse_amount(g('dr'));amt=parse_amount(g('amount'))
  errors=[];warnings=[]
  context_label=desc.casefold() in ('opening balance','brought forward','balance b/f','b/f')
  if context_label and not items and opening is None and all(g(f) in (None,'') for f in ('amount','dr','cr')):
   context=parse_amount(r[balance_column]) if balance_column is not None and balance_column<len(r) else None
   if scope=='general' and context is not None and 0<=context<=store.MAX_AMOUNT and context==round(context) and (i,balance_column) not in formulas:
    opening=int(context);continue
   if scope=='plot':errors.append('A period balance is not a plot purchase cost. Use the full original register to import its plot opening.')
   errors.append('Opening/brought-forward row needs a valid whole-rupee balance context; correct the source or context mapping')
  elif desc.lower() in SKIP_DESC:
   # Undated summary/footer rows are context, never transaction spending. A dated
   # payment with a summary-like description stays visible for explicit review.
   if g('date') in (None,''):continue
   warnings.append('Summary-like description: verify whether this is a real payment')
  if not desc and all(g(f) in(None,'') for f in ('date','voucher','amount','cr','dr')):continue
  raw_date=g('date')
  date_formula=(i,mapping['date']) in formulas
  d,w=parse_date(raw_date,date_order,getattr(rows,'epoch',None))
  if d and w:warnings.append(w)
  if not d and raw_date in(None,'') and not date_formula and last_date and carry_dates:
   d=last_date;warnings.append('Date copied from the previous dated row: verify this entry')
  if not d:errors.append(w or 'Date missing: enter it in the source, or explicitly enable and review copied dates')
  # An explicit but unresolved date starts a new group. Do not inherit an earlier group's date.
  if raw_date not in(None,'') or date_formula:last_date=d
  for field in ('amount','cr','dr','qty'):
   if g(field) not in(None,'') and parse_amount(g(field)) is None:errors.append(field.upper()+' is not a valid finite number')
  for field,col in mapping.items():
   if (i,col) in formulas:
    if g(field) is None:errors.append('Formula in '+field+' has no cached result; recalculate and save it in Excel')
    else:warnings.append('Cached formula value in '+field+': verify against Excel')
  direction='expense'
  if cr is not None or dr is not None:
   if cr and dr:errors.append('Both Dr and Cr have amounts; correct this row before import')
   if (cr is not None and cr<0) or (dr is not None and dr<0):errors.append('Dr/Cr values must not be negative')
   if cr:value=cr
   elif dr:value=dr;direction='adjustment'
   else:value=0
   if amt is not None and amt!=(value if direction=='expense' else -value):errors.append('Amount conflicts with the Dr/Cr value')
  else:
   value=amt
   if value is not None and value<0:value=-value;direction='adjustment'
  if value is None:errors.append('Amount missing or not a number')
  elif value>store.MAX_AMOUNT:errors.append('Amount is out of range')
  elif value!=round(value):warnings.append('Amount rounded to whole rupees: verify the preview')
  if not desc:errors.append('Description missing')
  if len(desc)>500:errors.append('Description exceeds 500 characters; no text was truncated')
  voucher=str(g('voucher') if g('voucher') is not None else '').strip()
  if len(voucher)>60:errors.append('Voucher exceeds 60 characters; no reference was truncated')
  rawqty=g('qty');qty=parse_amount(rawqty) if rawqty not in(None,'') else 1
  if qty is None or not 0<qty<=1e12:errors.append('Quantity must be a finite positive number')
  if not items and opening is None and scope=='plot' and desc.lower()=='plot' and direction=='expense' and value and not voucher and not errors and not warnings:
   opening=store.whole_rupees(value);continue
  if not items and scope=='plot' and desc.lower()=='plot' and not voucher:errors.append('Correct this plot opening row before importing; it must not become a transaction.')
  cat=str(g('category') or '').strip()[:80] or (known or {}).get(desc.casefold()) or guess_category(desc,scope=scope)
  rate=basis=None
  raw_basis=g('rate_basis')
  if raw_basis not in (None,''):
   try:
    if (i,mapping['rate_basis']) in formulas or (i,mapping.get('rate')) in formulas:raise ValueError()
    if isinstance(raw_basis,bool) or not re.fullmatch(r'\d+',str(raw_basis).strip()):raise ValueError()
    basis=store.clean_rate_basis(int(raw_basis))
    rate=parse_amount(g('rate'))
    if rate is None or rate<0:raise ValueError()
   except (ValueError,store.Invalid):
    errors.append('Rate basis needs a positive whole quantity and a valid quoted rate.')
  date_format=getattr(rows,'date_formats',{}).get((i,mapping['date']))
  date_source='Excel date cell' if isinstance(raw_date,datetime.date) else 'Excel serial' if isinstance(raw_date,(int,float)) and not isinstance(raw_date,bool) else 'Text date' if isinstance(raw_date,str) else 'Source value'
  swapped_date=None
  if d and (date_source in ('Excel date cell','Excel serial') or ambiguous_text_date(raw_date)):
   year,month,day=d.split('-')
   if ambiguous_parts(int(month),int(day)):swapped_date=f'{year}-{day}-{month}'
  items.append({'row':i+1,'date':d,'raw_date':str(raw_date) if raw_date is not None else '','date_source':date_source,'date_format':date_format,'swapped_date':swapped_date,
                'voucher':voucher,'description':desc,'category':cat,'qty':qty,'rate':rate,'rate_basis':basis,'amount':store.whole_rupees(value) if value is not None and math.isfinite(value) else None,'direction':direction,
                'errors':errors,'warnings':warnings,'requires_review':bool(warnings)})
 return items,opening

def mark_duplicates(items,existing):
 """Count-aware exact matches, then conservative candidates. Never deduplicate by voucher.
 Excess copies in the workbook are review candidates, never automatically safe new rows.
 """
 norm=lambda s:re.sub(r'\s+',' ',str(s or '').strip()).casefold()
 def key(x):return (x['date'],norm(x['description']),int(x['amount']),x.get('direction') or 'expense',str(x.get('voucher') or '').strip(),float(x.get('qty') or 1))
 def reference(x):return (x['date'],norm(x['voucher'] if x.get('voucher') else ''),norm(x['description']),x.get('direction') or 'expense')
 bag=Counter(key(x) for x in existing);bydate=defaultdict(list);byvoucher=defaultdict(list);bydesc=defaultdict(list);byreference=defaultdict(list)
 for x in existing:
  a=(int(x['amount']),x.get('direction') or 'expense')
  bydate[(x['date'],*a)].append(x)
  if x.get('voucher'):byvoucher[(norm(x['voucher']),*a)].append(x)
  bydesc[(norm(x['description']),*a)].append(x)
  byreference[reference(x)].append(x)
 incoming=set()
 for it in items:
  it['warnings']=list(it['warnings']);it['candidates']=[]
  if it['errors']:it['status']='error';continue
  k=key(it)
  if bag[k]>0:
   bag[k]-=1;it['status']='duplicate';continue
  a=(it['amount'],it['direction'])
  candidates=(byvoucher.get((norm(it.get('voucher')),*a),[])[:20] if it.get('voucher') else [])+bydesc.get((norm(it['description']),*a),[])[:20]
  # Same-day/amount rows with a changed voucher or quantity also deserve review.
  candidates+=bydate.get((it['date'],*a),[])[:20]
  swapped=bydate.get((it.get('swapped_date'),*a),[])
  different_amount=[x for x in byreference.get(reference(it),()) if x['amount']!=it['amount']][:20]
  prior=(k in incoming)
  if candidates or swapped or different_amount or prior:
   it['status']='possible';it['requires_review']=True
   if swapped:it['warnings'].append('Same amount on the reversed day/month in this register: verify the date against the original document')
   if different_amount:it['warnings'].append('Same date, voucher and description with a different amount: compare the original document')
   if not swapped and not different_amount:
    it['warnings'].append('Possible existing payment: compare voucher, date, description and quantity' if candidates else 'Repeated row in this workbook: explicitly review before importing another copy')
   unique={x['id']:x for x in swapped[:20]+different_amount+candidates}
   it['candidates']=[{f:x.get(f) for f in ('id','date','voucher','description','amount','qty','direction','updated_at')} for x in list(unique.values())[:20]]
  else:it['status']='new'
  incoming.add(k)
 return items
