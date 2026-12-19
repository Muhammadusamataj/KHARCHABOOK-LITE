"""Project-level supporting records using the existing immutable attachment store.
A supporting record owns its attachment reference independently of an expense link.
No financial entries are created. Removed documents remain recoverable in History/backups.
"""
import uuid,re,json
import attachments,store

KINDS={'registry':'Registry papers','soil-test':'Soil test report','inspection':'Inspection card','drawing':'Drawing / plan','approval':'Approval','other':'Other project paper'}
OWNER='document:'
RECEIPT_OPTIONAL_PREFIX='receipt_optional:'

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
 a=attachments.create_reference(c,OWNER+did,src,name,source=source,info=info or attachments.validate_document(src,name))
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
  # The stored extension is authoritative: a .jpeg is stored as .jpeg, not as the
  # mime type's preferred .jpg, so a mime-based guess reported a healthy file missing.
  raw_ext=c.execute('SELECT ext FROM attachments WHERE id=?',(d['attachment_id'],)).fetchone()
  path=attachments.file_path(a['sha256'],(raw_ext[0] if raw_ext else '') or attachments.TYPES.get(a['mime'],'.pdf'))
  d['file_state']='available' if path.is_file() and path.stat().st_size==a['size'] else 'missing or damaged'
  result.append(d)
 return result

BUDGET_PREFIX='plot_budget:'
PROJECT_BUDGET_PREFIX='plot_total_budget:'
HEAD_BUDGET_PREFIX='head_budget:'
ACQUISITION='Plot acquisition'
COMMITMENT_PREFIX='plot_commitments:'

def commitments(c,lid):
 ledger=store.get_ledger(c,lid)
 if not ledger or ledger['type']!='plot':raise store.Invalid('Choose a Plot register.')
 saved=store.get_meta(c,COMMITMENT_PREFIX+lid,{})
 expenses={r['id']:dict(r) for r in c.execute(
  'SELECT id,description,voucher,date,amount,direction FROM expenses WHERE ledger_id=?',(lid,))}
 items=[]
 for cid,item in saved.items():
  links=item['payments']
  linked=[(expenses[eid],kind) for eid,kind in links.items() if eid in expenses]
  paid=sum(r['amount']*(1 if r['direction']=='expense' else -1) for r,_ in linked)
  advance=sum(r['amount']*(1 if r['direction']=='expense' else -1) for r,kind in linked if kind=='advance')
  due=item['certified']+item['adjustment']-paid if item['certified'] is not None else None
  items.append({'id':cid,**item,'paid':paid,'advance':advance,'due':due,
                'outstanding':max(0,item['agreed']+item['adjustment']-paid),
                'missing':[eid for eid in links if eid not in expenses]})
 return {'items':items,'expenses':list(expenses.values())}

def save_commitment(c,lid,data,source='desktop'):
 current=commitments(c,lid)
 key=COMMITMENT_PREFIX+lid
 saved=store.get_meta(c,key,{})
 cid=data.get('id')
 if cid and cid not in saved:raise store.Invalid('Contractor agreement not found.')
 cid=cid or uuid.uuid4().hex
 vendor=str(data.get('vendor') or '').strip()
 phase=str(data.get('phase') or '').strip()
 if not vendor or len(vendor)>120 or not phase or len(phase)>120:
  raise store.Invalid('Enter a contractor and phase, up to 120 characters each.')
 agreed,certified,adjustment=(data.get(k) for k in ('agreed','certified','adjustment'))
 for value,minimum in ((agreed,0),(adjustment,-1_000_000_000_000),*(([(certified,0)] if certified is not None else []))):
  if type(value) is not int or not minimum<=value<=1_000_000_000_000:
   raise store.Invalid('Use whole rupee amounts within the supported range.')
 if agreed+adjustment<0 or certified is not None and certified+adjustment<0:
  raise store.Invalid('The adjustment would make the agreed or certified amount negative.')
 payments=data.get('payments')
 if not isinstance(payments,dict) or any(kind not in ('payment','advance') for kind in payments.values()):
  raise store.Invalid('Choose payment or advance for each linked expense.')
 previous=saved.get(cid,{})
 valid={r['id'] for r in current['expenses']}|set(previous.get('payments',{}))
 if not payments.keys()<=valid:raise store.Invalid('Link only entries from this register.')
 if any(payments.keys() & item['payments'].keys() for other,item in saved.items() if other!=cid):
  raise store.Invalid('A payment can be linked to only one agreement.')
 discount=store.clean_discount(data['discount'],agreed) if 'discount' in data else previous.get('discount')
 if discount is not None and discount['net']!=agreed:
  raise store.Invalid('Update the agreement discount before changing its net amount.')
 contact=data.get('contact',previous.get('contact',{}))
 if contact is None:contact={}
 if not isinstance(contact,dict):raise store.Invalid('Enter valid contractor contact details.')
 cleaned={}
 for field,limit in (('person',150),('mobile',60),('whatsapp',60),('address',500)):
  value=str(contact.get(field) or '').strip()
  if len(value)>limit:raise store.Invalid('Contractor '+field+' is too long.')
  if value:cleaned[field]=value
 item={'vendor':vendor,'phase':phase,'agreed':agreed,'certified':certified,'adjustment':adjustment,'payments':payments}
 if cleaned:item['contact']=cleaned
 if discount is not None:item['discount']=discount
 if previous!=item:
  saved[cid]=item
  store.set_meta(c,key,saved)
  store.hist(c,'update' if previous else 'create','plot_commitment',cid,lid,
             'Contractor agreement saved: '+vendor,before=previous or None,after=item,source=source)
 return commitments(c,lid)

def budget(c,lid,from_date=None,to_date=None,heads=True):   # heads=False: read only (Overview alerts, phone snapshot)
 ledger=store.get_ledger(c,lid)
 if not ledger or ledger['type']!='plot':raise store.Invalid('Choose a Plot register.')
 saved=store.get_meta(c,BUDGET_PREFIX+lid,{})
 actual={ACQUISITION:ledger['opening']}
 acquisition=store.acquisition_ids(c)
 for row in c.execute('SELECT id,category,amount,direction FROM expenses WHERE ledger_id=?',(lid,)):
  phase=ACQUISITION if row['id'] in acquisition else row['category']
  actual[phase]=actual.get(phase,0)+row['amount']*(1 if row['direction']=='expense' else -1)
 outstanding={}
 for item in commitments(c,lid)['items']:
  phase=item['phase']
  outstanding[phase]=outstanding.get(phase,0)+item['outstanding']
 items=[]
 for phase in sorted(actual.keys()|saved.keys()|outstanding.keys(),key=lambda p:(p!=ACQUISITION,p.casefold())):
  line=saved.get(phase,{})
  spent=actual.get(phase,0)
  estimate=line.get('remaining')
  items.append({'phase':phase,'budget':line.get('budget'),'actual':spent,
                 'committed':outstanding.get(phase,0),'remaining':estimate,
                'forecast':spent+max(estimate,outstanding.get(phase,0)) if estimate is not None else None})
 total=sum(actual.values())
 target=store.get_meta(c,PROJECT_BUDGET_PREFIX+lid)
 fees=actual.get(ACQUISITION,0)-ledger['opening']
 return {'items':items,'actual':total,'target':target,'remaining':None if target is None else target-total,
         'used_percent':None if not target else total*100/target,
         'purchase_price':ledger['opening'],'acquisition_fees':fees,'plot_cost':ledger['opening']+fees,
         'construction_cost':total-ledger['opening']-fees,'head_budgets':head_budget_report(c,lid,from_date,to_date) if heads else None} 

def head_budgets(c,lid):
 if not store.get_ledger(c,lid):raise store.Invalid('Register not found.')
 saved=store.get_meta(c,HEAD_BUDGET_PREFIX+lid,{})
 if not isinstance(saved,dict):return {}
 out={}
 for aid,amount in saved.items():
  if isinstance(aid,str) and type(amount) is int and 0<=amount<=1_000_000_000_000:
   out[aid]=amount
 return out


def head_budget_spent(c,lid,from_date=None,to_date=None):
 import accounting
 ledger=store.get_ledger(c,lid)
 if not ledger:raise store.Invalid('Register not found.')
 filters={'ledger_id':lid}
 if from_date:filters['from']=from_date
 if to_date:filters['to']=to_date
 data=accounting.ledger(c,filters)
 accts={row['id']:dict(row) for row in c.execute('SELECT * FROM accounts')}
 return _head_budget_spent_from_rows(data['rows'], accts), data.get('review_required',0)


def _head_budget_spent_from_rows(rows, accts, unclassified_id=None):
 unclassified_id=unclassified_id or next((a['id'] for a in accts.values() if a.get('system_key')=='unresolved_classification'), None)
 spent={}
 for row in rows:
  account=accts.get(row['account_id'])
  if not account or account.get('grouping'):continue
  if account['account_type']!='expense':continue
  if unclassified_id and row['account_id']==unclassified_id:continue
  amount=row['debit']-row['credit']
  if not amount:continue
  item=spent.setdefault(account['id'],{'account_id':account['id'],'code':account.get('code',''),'name':account.get('name',''),'spent':0,'entries':0})
  item['spent']+=amount
  item['entries']+=1
 return spent


def head_budget_report(c,lid,from_date=None,to_date=None, *, _ledger=None, _rows=None, _accts=None, _review_required=None):
 import accounting
 ledger=_ledger or store.get_ledger(c,lid)
 if not ledger:raise store.Invalid('Register not found.')
 budgets=head_budgets(c,lid)
 accts=_accts or {row['id']:dict(row) for row in c.execute('SELECT * FROM accounts')}
 if _rows is None:
  spent_map,review_required=head_budget_spent(c,lid,from_date,to_date)
 else:
  spent_map=_head_budget_spent_from_rows(_rows, accts)
  review_required=_review_required if _review_required is not None else 0
 items=[]
 for aid,budget in budgets.items():
  account=accts.get(aid)
  if not account or account.get('grouping'):continue
  spent_info=spent_map.get(aid,{})
  spent=int(spent_info.get('spent',0))
  left=budget-spent
  pct=None if not budget else round(spent*100/budget,1)
  items.append({'account_id':aid,'code':account.get('code',''),'name':account.get('name',''),
                'budget':budget,'spent':spent,'left':left,'percent':pct,'entries':int(spent_info.get('entries',0)),
                'over':spent>budget,'near':bool(budget and spent<=budget and spent*100>=budget*90)})
 items.sort(key=lambda r:(str(r['code']),r['name']))
 total_budget=sum(r['budget'] for r in items)
 total_spent=sum(r['spent'] for r in items)
 return {'ledger_id':lid,'ledger_name':ledger['name'],'ledger_type':ledger.get('type'),
         'from':from_date,'to':to_date,'items':items,
         'totals':{'budget':total_budget,'spent':total_spent,'left':total_budget-total_spent},
         'set_count':len(items),'review_required':review_required}


def save_head_budgets(c,lid,changes,source='desktop'):
 import accounting
 if not store.get_ledger(c,lid):raise store.Invalid('Register not found.')
 if not isinstance(changes,dict):raise store.Invalid('Enter a valid head budget.')
 key=HEAD_BUDGET_PREFIX+lid
 saved=head_budgets(c,lid)
 before=dict(saved)
 updated=False
 for aid,value in changes.items():
  if not isinstance(aid,str) or not aid:raise store.Invalid('Choose an account head.')
  account=accounting.get_account(c,aid)
  if not account or account.get('grouping'):raise store.Invalid('Choose a posting account head.')
  if value in (None,''):
   if aid in saved:
    del saved[aid];updated=True
   continue
  if type(value) is not int or not 0<=value<=1_000_000_000_000:
   raise store.Invalid('Enter a whole rupee budget from zero to one trillion.')
  if saved.get(aid)!=value:
   saved[aid]=value;updated=True
 if updated:
  store.set_meta(c,key,saved)
  store.hist(c,'update','head_budget',lid,lid,'Head budgets updated',before=before,after=saved,source=source)
 return head_budget_report(c,lid)


def save_budget(c,lid,data,source='desktop'):
 # Head budgets are additive and work for any register.
 if data.get('scope')=='head' or 'head_budgets' in data:
  changes=data.get('head_budgets') if isinstance(data.get('head_budgets'),dict) else {data.get('account_id'):data.get('budget')}
  result=save_head_budgets(c,lid,changes,source)
  if store.get_ledger(c,lid).get('type')=='plot':
   out=budget(c,lid)
   out['head_budgets']=result
   return out
  return {'head_budgets':result}
 budget(c,lid)
 if data.get('scope')=='project':
  target=data.get('target')
  if target is not None and (type(target) is not int or not 0<=target<=1_000_000_000_000):raise store.Invalid('Enter a whole-rupee project budget from zero to one trillion.')
  key=PROJECT_BUDGET_PREFIX+lid;previous=store.get_meta(c,key)
  if previous!=target:
   store.set_meta(c,key,target)
   store.hist(c,'update','plot_budget',lid,lid,'Overall project budget updated',before={'target':previous},after={'target':target},source=source)
  return budget(c,lid)
 phase=str(data.get('phase') or '').strip()
 if not phase or len(phase)>120:raise store.Invalid('Enter a phase or expense category.')
 values={}
 for key in ('budget','remaining'):
  value=data.get(key)
  if value is not None and (type(value) is not int or not 0<=value<=1_000_000_000_000):
   raise store.Invalid('Enter whole rupee amounts from zero to one trillion.')
  if value is not None:values[key]=value
 key=BUDGET_PREFIX+lid
 saved=store.get_meta(c,key,{})
 previous=saved.get(phase,{})
 if previous!=values:
  if values:saved[phase]=values
  else:saved.pop(phase,None)
  store.set_meta(c,key,saved)
  store.hist(c,'update','plot_budget',lid,lid,'Budget assumptions updated: '+phase,
             before={'phase':phase,**previous},after={'phase':phase,**values},source=source)
 return budget(c,lid)

def set_receipt_optional(c,lid,eid,optional,source='desktop'):
 ledger=store.get_ledger(c,lid);expense=store.get_expense(c,eid)
 if not ledger or not expense or expense['ledger_id']!=lid:raise store.Invalid('Choose an entry from this register.')
 if type(optional) is not bool:raise store.Invalid('Choose whether a receipt is required.')
 key=RECEIPT_OPTIONAL_PREFIX+eid;before=bool(store.get_meta(c,key,False))
 if before!=optional:
  store.set_meta(c,key,optional)
  store.hist(c,'update','receipt_policy',eid,lid,'Receipt requirement changed',before={'not_required':before},after={'not_required':optional},source=source)
 return needs_attention(c,lid)

def set_receipt_optional_many(c,lid,ids,optional,source='desktop'):
 """Mark several entries of one register as 'receipt not required' (or required again) in one batch."""
 if not isinstance(ids,list) or not ids or len(ids)>500 or any(not isinstance(x,str) for x in ids):raise store.Invalid('Choose up to 500 entries.')
 if type(optional) is not bool:raise store.Invalid('Choose whether a receipt is required.')
 ledger=store.get_ledger(c,lid)
 if not ledger:raise store.Invalid('Choose an entry from this register.')
 batch='receipt-policy-'+__import__('uuid').uuid4().hex[:10];changed=0
 for eid in dict.fromkeys(ids):
  expense=store.get_expense(c,eid)
  if not expense or expense['ledger_id']!=lid:raise store.Invalid('Choose entries from this register only.')
  key=RECEIPT_OPTIONAL_PREFIX+eid;before=bool(store.get_meta(c,key,False))
  if before!=optional:
   store.set_meta(c,key,optional);changed+=1
   store.hist(c,'update','receipt_policy',eid,lid,'Receipt requirement changed',before={'not_required':before},after={'not_required':optional},batch=batch,source=source)
 return {**needs_attention(c,lid),'changed':changed}

def needs_attention(c,lid):
 """Read-only review of active records in one register."""
 ledger=store.get_ledger(c,lid)
 if not ledger:raise KeyError('Project/register not found.')
 expenses=[dict(row) for row in c.execute(
  "SELECT id,date,voucher,description,amount,direction FROM expenses WHERE ledger_id=? ORDER BY date DESC,rowid DESC",(lid,))]
 import purchase_groups
 shared=purchase_groups.by_register(c,lid)
 receipts={}
 for row in c.execute("""SELECT a.* FROM attachments a JOIN expenses e ON e.id=a.expense_id
                         WHERE e.ledger_id=? AND a.deleted_at IS NULL""",(lid,)):
  receipts.setdefault(row['expense_id'],[]).append(row)
 expense_keys={}
 receipt_hashes={}
 for row in expenses:
  key=(row['date'],row['amount'],row['direction'],store.normalized_expense_text(row['description']))
  expense_keys.setdefault(key,[]).append(row)
  for a in receipts.get(row['id'],[]):
   receipt_hashes.setdefault(a['sha256'],set()).add(row['id'])
 duplicates={r['id'] for group in expense_keys.values() if len(group)>1 for r in group}
 reused={eid for group in receipt_hashes.values() if len(group)>1 for eid in group}
 items=[];optional=[]
 for row in expenses:
  bills=receipts.get(row['id'],[])
  s=shared.get(row['id'])
  group_bill=attachments.get(c,s['bill_id']) if s and s.get('bill_id') else None
  shown=bills+([group_bill] if group_bill and not group_bill.get('deleted_at') else [])
  not_required=bool(store.get_meta(c,RECEIPT_OPTIONAL_PREFIX+row['id'],False))
  if not_required:optional.append({**row,'flags':['Receipt not required']})
  flags=[]
  if not shown and row['direction']=='expense' and not not_required:flags.append('No receipt attached')
  if any(not attachment_available(a) for a in shown):flags.append('Receipt file missing or damaged')
  if row['id'] in duplicates:flags.append('Possible duplicate expense')
  if row['id'] in reused:flags.append('Same receipt file linked to another entry')
  if ledger['type']=='plot' and not (row['voucher'] or '').strip():flags.append('No voucher assigned')
  if flags:items.append({**row,'flags':flags})
 documents=[]
 for d in list_documents(c,lid):
  flags=[]
  if d['file_state']!='available':flags.append('Original document missing or damaged')
  if d['expense_id'] and not d['linked_expense']:flags.append('Linked expense unavailable')
  if flags:documents.append({'id':d['id'],'title':d['title'],'flags':flags})
 conflicts=[]
 if store.cols(c,'sync_ops'):
  for row in c.execute(
   '''SELECT o.op_id,o.at,o.entity_id,o.result,e.description,e.voucher
      FROM sync_ops o JOIN expenses e ON e.id=o.entity_id
      WHERE e.ledger_id=? AND CASE WHEN json_valid(o.result) THEN json_extract(o.result,'$.status') END='conflict'
      ORDER BY o.at DESC,o.op_id DESC LIMIT 100''',(lid,)):
   info=json.loads(row['result'])
   conflicts.append({'id':row['entity_id'],'description':row['description'],'voucher':row['voucher'],
                     'flags':['Android sync conflict'],'detail':info.get('error','')})
 return {'items':items,'documents':documents,'conflicts':conflicts,**({'optional':optional} if optional else {})}

def attachment_available(a):
 path=attachments.file_path(a['sha256'],a['ext'])
 try:return path.is_file() and path.stat().st_size==a['size']
 except OSError:return False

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
