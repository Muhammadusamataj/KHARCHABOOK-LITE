"""Project-level supporting records using the existing immutable attachment store.
A supporting record owns its attachment reference independently of an expense link.
No financial entries are created. Removed documents remain recoverable in History/backups.
"""
import uuid,re,json
import attachments,store

KINDS={'soil-test':'Soil test report','inspection':'Inspection card','drawing':'Drawing / plan','approval':'Approval','other':'Other project paper'}
OWNER='document:'

def clean(c,lid,data,default_title='',keep_expense=None):
 if not store.get_ledger(c,lid):raise store.Invalid('Project/register not found.')
 title=str(data.get('title') or default_title).strip()
 if not title or len(title)>200:raise store.Invalid('Enter a document title (200 characters maximum).')
 kind=data.get('kind') or 'other'
 if kind not in KINDS:raise store.Invalid('Choose a supported document type.')
 paper=str(data.get('paper_ref') or '').strip()
 if len(paper)>80:raise store.Invalid('Paper-file reference is too long (80 characters maximum).')
 eid=str(data.get('expense_id') or '')
 if eid and eid!=keep_expense:
  expense=store.get_expense(c,eid)
  if not expense or expense['ledger_id']!=lid:raise store.Invalid('Choose a related expense from this project, or leave the link empty.')
 return dict(title=title,kind=kind,paper_ref=paper,expense_id=eid or None)

def get(c,did,include_deleted=False):
 row=c.execute('SELECT * FROM project_documents WHERE id=?'+('' if include_deleted else ' AND deleted_at IS NULL'),(did,)).fetchone()
 return dict(row) if row else None

def add(c,lid,src,name,data,source='desktop',info=None):
 fields=clean(c,lid,data,name);did=uuid.uuid4().hex
 a=attachments.create_reference(c,OWNER+did,src,name,source=source,info=info)
 now=store.now()
 c.execute('INSERT INTO project_documents(id,ledger_id,attachment_id,title,kind,paper_ref,expense_id,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)',
           (did,lid,a['id'],fields['title'],fields['kind'],fields['paper_ref'],fields['expense_id'],now,now))
 d=get(c,did)
 store.hist(c,'create','project_document',did,lid,'Supporting document added: '+d['title'],after=d,source=source)
 return d

def from_receipt(c,lid,aid,data,source='desktop'):
 a=attachments.get(c,aid)
 if not a:raise store.Invalid('This receipt reference is no longer available.')
 x=store.get_expense(c,a['expense_id'])
 if not x or x['ledger_id']!=lid:raise store.Invalid('Choose a receipt attached to an expense in this project.')
 path=attachments.file_path(a['sha256'],a['ext'])
 if not path.is_file() or path.stat().st_size!=a['size'] or attachments.sha256_file(path)!=a['sha256']:raise store.Invalid('This original receipt is missing or damaged; restore it before creating a supporting reference.')
 # New permanent reference, same content-addressed file. Removing the expense or its
 # receipt later cannot remove this document's independent ownership.
 return add(c,lid,path,a['name'],data,source)

def update(c,did,data,source='desktop'):
 before=get(c,did)
 if not before:raise store.Invalid('Supporting document not found.')
 fields=clean(c,before['ledger_id'],{**before,**data},before['title'],before['expense_id'])
 c.execute('UPDATE project_documents SET title=?,kind=?,paper_ref=?,expense_id=?,updated_at=? WHERE id=?',
           (fields['title'],fields['kind'],fields['paper_ref'],fields['expense_id'],store.now(),did))
 after=get(c,did)
 store.hist(c,'update','project_document',did,before['ledger_id'],'Supporting document details updated: '+after['title'],before=before,after=after,source=source)
 return after

def remove(c,did,source='desktop'):
 before=get(c,did)
 if not before:raise store.Invalid('This supporting document was already removed.')
 c.execute('UPDATE project_documents SET deleted_at=?,updated_at=? WHERE id=?',(store.now(),store.now(),did))
 # Attachment stays referenced/immutable for History and backup; no timed file purge.
 store.hist(c,'delete','project_document',did,before['ledger_id'],'Supporting document removed from Project File: '+before['title'],before=before,source=source)
 return True

def restore(c,did,source='desktop'):
 d=get(c,did,True)
 if not d:raise store.Invalid('Supporting document not found.')
 if not store.get_ledger(c,d['ledger_id']):raise store.Invalid('Restore the project/register first.')
 c.execute('UPDATE project_documents SET deleted_at=NULL,updated_at=? WHERE id=?',(store.now(),did))
 store.hist(c,'restore','project_document',did,d['ledger_id'],'Supporting document restored: '+d['title'],after=get(c,did),source=source)
 return {'ledger_id':d['ledger_id'],'id':did}

def attachment(c,d):
 a=attachments.get(c,d['attachment_id'],include_deleted=True)
 if a:return attachments.public(a)
 # Keep an explicit printable missing-reference warning even after an older tool has
 # removed broken attachment metadata. No fabricated amount/date or silent omission.
 return {'id':d['attachment_id'],'expense_id':OWNER+d['id'],'name':d['title']+' (original filename unavailable)','mime':'application/pdf','size':0,'sha256':'0'*64,'metadata_missing':True}

def list_documents(c,lid):
 result=[]
 for row in c.execute('SELECT * FROM project_documents WHERE ledger_id=? AND deleted_at IS NULL ORDER BY created_at,rowid',(lid,)):
  d=dict(row);a=attachment(c,d);expense=store.get_expense(c,d.get('expense_id')) if d.get('expense_id') else None
  if expense and expense['ledger_id']!=lid:expense=None
  d.update(attachment=a,kind_label=KINDS.get(d['kind'],d['kind']),linked_expense=expense)
  path=attachments.file_path(a['sha256'],attachments.TYPES.get(a['mime'],'.pdf'))
  d['file_state']='available' if path.is_file() and path.stat().st_size==a['size'] else 'missing or damaged'
  result.append(d)
 return result

def voucher_order(row):
 voucher=row.get('voucher') or ''
 natural=tuple((0,int(p)) if p.isdecimal() else (1,p.casefold()) for p in re.split(r'(\d+)',voucher))
 return (not bool(voucher),natural,voucher.casefold(),voucher,row['date'])

def project(c,lid,query='',offset=0,limit=100):
 ledger=store.get_ledger(c,lid)
 if not ledger:raise store.Invalid('Project/register not found.')
 offset=max(0,int(offset));limit=max(1,min(200,int(limit)))
 bills=[]
 for row in c.execute('''SELECT a.*,e.id AS ledger_expense_id,e.date,e.voucher,e.description,e.amount,e.direction
                         FROM expenses e LEFT JOIN attachments a ON a.expense_id=e.id AND a.deleted_at IS NULL
                         WHERE e.ledger_id=? ORDER BY e.date,e.created_at,e.rowid,a.created_at,a.rowid''',(lid,)):
  r=dict(row);ref=attachments.public(r) if r['id'] else {'id':None,'expense_id':r['ledger_expense_id']}
  bills.append({**ref,**{k:r[k] for k in ('date','voucher','description','amount','direction')}})
 bills.sort(key=voucher_order)
 docs=list_documents(c,lid);total_documents=len(docs)
 words=str(query or '').casefold().split()
 project_name=ledger['name']+' '+(ledger.get('address') or '')
 voucher_tokens={w:re.compile(r'(?<!\w)'+re.escape(w)+r'(?!\w)') for w in words if re.fullmatch(r'v\d+',w)}
 def matches(text):
  text=(project_name+' '+text).casefold()
  return all(voucher_tokens[w].search(text) if w in voucher_tokens else w in text for w in words)
 bills=[b for b in bills if matches(' '.join(str(b.get(k) or '') for k in ('voucher','description','name','date')))]
 docs=[d for d in docs if matches(' '.join([d['title'],d['kind_label'],d['paper_ref'],d['attachment']['name'],(d['linked_expense'] or {}).get('description',''),(d['linked_expense'] or {}).get('voucher','')]))]
 without=sum(b['id'] is None for b in bills)
 return {'ledger':ledger,'bills':bills[offset:offset+limit],'documents':docs[offset:offset+limit],
         'counts':{'bills':len(bills)-without,'without_receipts':without,'documents':len(docs)},'total_documents':total_documents,
         'has_more':offset+limit<max(len(bills),len(docs)),'offset':offset,'limit':limit,'kinds':KINDS}

def revert(c,did,before,source='desktop'):
 current=get(c,did)
 if not current or current['ledger_id']!=before['ledger_id']:raise store.Invalid('Supporting document is no longer available in this project.')
 c.execute('UPDATE project_documents SET title=?,kind=?,paper_ref=?,expense_id=?,updated_at=? WHERE id=?',
           (before['title'],before['kind'],before['paper_ref'],before['expense_id'],store.now(),did))
 store.hist(c,'restore','project_document',did,current['ledger_id'],'Supporting document details reverted: '+before['title'],after=get(c,did),source=source)
 return {'ledger_id':current['ledger_id'],'id':did}

def plan_merge(cur,inc,registers,expense_map=None):
 eligible={r['id'] for r in registers}
 default_eligible={r['id'] for r in registers if r['target'] or r['match']=='new'}
 expense_map=expense_map or {}
 incoming=[dict(r) for r in inc.execute('SELECT * FROM project_documents ORDER BY created_at,rowid')]
 result={'new':[],'conflicts':[],'deleted_project_count':0}
 for d in incoming:
  if d['ledger_id'] not in eligible:continue
  mine=get(cur,d['id'],True)
  if not mine:
   result['new'].append(d)
   if d['ledger_id'] not in default_eligible:result['deleted_project_count']+=1
  elif any(mine.get(k)!=(expense_map.get(d.get(k),d.get(k)) if k=='expense_id' else d.get(k)) for k in ('title','kind','paper_ref','expense_id','attachment_id','deleted_at')):result['conflicts'].append(d['id'])
 return result

def merge(c,plan,lmap,expense_map,batch,source):
 n=0
 for original in plan['new']:
  d=dict(original);target=lmap.get(d['ledger_id'])
  if not target:continue
  d['ledger_id']=target
  if d.get('expense_id'):d['expense_id']=expense_map.get(d['expense_id'],d['expense_id'])
  cols=['id','ledger_id','attachment_id','title','kind','paper_ref','expense_id','created_at','updated_at','deleted_at']
  c.execute('INSERT INTO project_documents ('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+')',[d[k] for k in cols])
  store.hist(c,'create','project_document',d['id'],target,'Supporting document added from backup: '+d['title'],after=d,batch=batch,source=source)
  n+=1
 return n

def monthly_pdf(ledger,items,dfrom=None,dto=None,match='',fontdir='static/fonts'):
 """All recorded transaction months; opening stays in the existing project summary."""
 import io
 from collections import defaultdict
 import report_pdf
 from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
 from reportlab.lib.pagesizes import A4
 from reportlab.lib.styles import ParagraphStyle
 from reportlab.lib.colors import HexColor
 report_pdf._fonts(fontdir);fonts=report_pdf.F
 style=ParagraphStyle('monthly',fontName=fonts['r'],fontSize=9,leading=13)
 p=lambda s:Paragraph(report_pdf.esc(str(s)),style)
 months=defaultdict(lambda:[0,0,0]);matcher=store.search_matcher(match)
 for x in items:
  if (dfrom and x['date']<dfrom) or (dto and x['date']>dto) or not matcher(x):continue
  v=months[x['date'][:7]];v[0 if x['direction']=='expense' else 1]+=x['amount'];v[2]+=1
 data=[[p(t) for t in ['Month','Entries','Expenses (PKR)','Adjustments (PKR)','Net (PKR)']]]
 for month,(spent,adjusted,count) in sorted(months.items()):data.append([p(month),p(count),p(report_pdf.money(spent)),p(report_pdf.money(adjusted)),p(report_pdf.money(spent-adjusted))])
 spent=sum(v[0] for v in months.values());adjusted=sum(v[1] for v in months.values())
 data.append([p('Total'),p(sum(v[2] for v in months.values())),p(report_pdf.money(spent)),p(report_pdf.money(adjusted)),p(report_pdf.money(spent-adjusted))])
 b=io.BytesIO();doc=SimpleDocTemplate(b,pagesize=A4,leftMargin=45,rightMargin=45,topMargin=45,bottomMargin=45)
 title=Paragraph('Monthly expenditure · '+report_pdf.esc(ledger['name']),ParagraphStyle('title',fontName=fonts['s'],fontSize=18,leading=24))
 table=Table(data,colWidths=[85,55,125,125,115],repeatRows=1)
 table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#e8f5f3')),('LINEBELOW',(0,0),(-1,-1),.3,HexColor('#dedee3')),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8)]))
 doc.build([title,Spacer(1,12),p('All recorded transaction months in the selected period. Opening/land cost is shown separately in the project summary and excluded from monthly spending.'),Spacer(1,12),table])
 return b.getvalue()

def printable_entries(documents):
 entries=[];linked={}
 for d in documents:
  # This is PDF composition metadata, never an expense/database row.
  entry={'id':d['id'],'is_supporting':True,'date':d['created_at'][:10],'created_at':d['created_at'],
         'voucher':'','paper_ref':d['paper_ref'],'description':d['title']+' · '+d['kind_label'],'amount':None,'direction':'document'}
  if d.get('linked_expense'):entry['description']+=' · related expense: '+(d['linked_expense'].get('voucher') or 'no voucher')+' / '+d['linked_expense']['description']
  elif d.get('expense_id'):entry['description']+=' · related expense is no longer present; document retained'
  entries.append(entry);linked[d['id']]=[d['attachment']]
 return entries,linked
