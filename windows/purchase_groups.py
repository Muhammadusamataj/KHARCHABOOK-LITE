"""One shared original bill for a set of separately recorded purchase items.

The items stay ordinary expenses (same voucher, ids, dates, amounts, categories and
creation times).  This module stores ONLY the purchase-group metadata in app_meta:
a stable group id and the exact member expense ids.  Voucher numbers are never used
to infer membership because the owner may legitimately reuse them.  There is no
extra expense, posting or financial row for the group total.

The single receipt is one existing attachment whose owner is ``group:<id>``; the
bytes stay in the immutable content-addressed attachment store, so no file is
duplicated for the individual items.
"""
import hashlib,json,re,uuid

import store,attachments

KEY='purchase_groups_v1'
OWNER='group:'
MAX_GROUPS=5000
MAX_MEMBERS=500
GID_RE=re.compile(r'^[0-9a-f]{32}$')


def _gid(value):
 v=str(value or '').strip().lower()
 if not GID_RE.match(v):raise store.Invalid('Invalid purchase group.')
 return v

def _text(value,limit,label,required=False):
 if not isinstance(value,str) or len(value)>limit or (required and not value.strip()):
  raise store.Invalid('Enter a valid '+label+'.')
 return value.strip()

def validate_register_id(value):
 """One register-id rule for desktop and the sealed phone routes."""
 return _text(value or '',80,'register',True)

def _read(c):
 raw=store.get_meta(c,KEY,{})
 return raw if isinstance(raw,dict) else {}

def _write(c,groups):store.set_meta(c,KEY,groups)

def _signature(group):
 raw=json.dumps({'id':group['id'],'ledger_id':group['ledger_id'],'date':group['date'],
                 'voucher':group['voucher'],'expense_ids':group['expense_ids']},
                ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
 return hashlib.sha256(raw).hexdigest()[:16]

def request_signature(payload):
 """Fingerprint the exact voucher request so a retry cannot reuse a changed draft."""
 raw=json.dumps({'ledger_id':payload.get('ledger_id'),'date':payload.get('date'),
                 'voucher':payload.get('voucher',''),'lines':payload.get('lines') or []},
                ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
 return hashlib.sha256(raw).hexdigest()[:16]

def get(c,gid):
 return _read(c).get(_gid(gid))

def active(c,gid):
 g=get(c,gid)
 if not g or g.get('status')!='active':raise store.Invalid('This purchase is no longer available.')
 return g

def create(c,payload,source='desktop'):
 """Create the group in the SAME transaction as its expense rows. Idempotent by group id."""
 if not isinstance(payload,dict):raise store.Invalid('Invalid purchase group.')
 gid=_gid(payload.get('id'));lid=validate_register_id(payload.get('ledger_id'))
 date=_text(payload.get('date') or '',10,'date',True);voucher=_text(payload.get('voucher') or '',60,'voucher')
 ids=payload.get('expense_ids') or []
 if not isinstance(ids,list) or not 0<len(ids)<=MAX_MEMBERS or any(not isinstance(x,str) for x in ids):
  raise store.Invalid('Choose the items for this purchase.')
 if len(set(ids))!=len(ids):raise store.Invalid('An item can appear only once in a purchase.')
 if not store.get_ledger(c,lid):raise store.Invalid('This register no longer exists.')
 for eid in ids:
  row=c.execute('SELECT ledger_id FROM expenses WHERE id=?',(eid,)).fetchone()
  if not row or row['ledger_id']!=lid:raise store.Invalid('A purchase item is no longer in this register.')
 groups=_read(c)
 if gid in groups:
  old=groups[gid]
  if old.get('signature')==_signature({'id':gid,'ledger_id':lid,'date':date,'voucher':voucher,'expense_ids':ids}) and old.get('status')=='active':
   return {'group':old,'replayed':True}
  raise store.Invalid('This purchase group ID was used for another voucher. Refresh and try again.')
 if len(groups)>=MAX_GROUPS:raise store.Invalid('Too many purchase groups in this register book.')
 group={'id':gid,'ledger_id':lid,'date':date,'voucher':voucher,'expense_ids':list(ids),
        'batch':_text(payload.get('batch') or '',80,'batch'),'attachment_id':None,
        'request_sig':_text(payload.get('request_sig') or '',16,'request'),
        'created_at':store.now(),'updated_at':store.now(),'source':source,'status':'active'}
 group['signature']=_signature(group)
 groups[gid]=group;_write(c,groups)
 store.hist(c,'create','purchase_group',gid,lid,
            'Purchase group '+voucher+' saved ('+str(len(ids))+' items)',after=group,source=source)
 return {'group':group,'replayed':False}

def attach_bill(c,gid,aid,source='desktop',replace=False):
 """Link exactly one existing group-owned attachment. Replaying the same id is harmless."""
 g=active(c,gid);aid=_gid(aid)
 a=attachments.get(c,aid,include_deleted=True)
 if not a or a.get('deleted_at') or a.get('expense_id')!=OWNER+gid:
  raise store.Invalid('This shared bill is no longer available.')
 if g.get('attachment_id')==aid:return {'group':g,'replayed':True}
 if g.get('attachment_id') and not replace:
  raise store.Invalid('This purchase already has a shared bill. Replace it from the viewer.')
 groups=_read(c);g={**g,'attachment_id':aid,'updated_at':store.now()}
 groups[gid]=g;_write(c,groups)
 store.hist(c,'update','purchase_group',gid,g['ledger_id'],
            'Shared bill linked to purchase '+g['voucher'],after={'attachment_id':aid},source=source)
 return {'group':g,'replayed':False}

def bill(c,gid,include_deleted=False):
 g=get(c,gid)
 if not g or not g.get('attachment_id'):return None
 a=attachments.get(c,g['attachment_id'],include_deleted=include_deleted)
 return a if (a and (include_deleted or not a.get('deleted_at'))) else None

def remove_bill(c,aid,source='desktop',batch=None):
 """Soft-delete one group-owned bill, keeping its id for History and restore."""
 a=attachments.get(c,aid,include_deleted=True)
 if not a or not str(a.get('expense_id') or '').startswith(OWNER):
  raise store.Invalid('This receipt is not a shared bill.')
 gid=a['expense_id'][len(OWNER):];g=get(c,gid)
 if not a.get('deleted_at'):
  c.execute('UPDATE attachments SET deleted_at=? WHERE id=?',(store.now(),aid))
  store.hist(c,'delete','attachment',aid,(g or {}).get('ledger_id'),
             'Shared bill “'+a['name']+'” removed',before=attachments.public(a),batch=batch,source=source)
 return attachments.public(attachments.get(c,aid,include_deleted=True))

def add_bill(c,gid,src,name,source='desktop',info=None,aid=None,replace=False):
 """Validate + store the original once, then link it to the group. Caller commits."""
 g=active(c,gid);current=bill(c,gid)
 if current and not replace:
  raise store.Invalid('This purchase already has a shared bill. Replace it from the viewer.')
 if replace and not current:raise store.Invalid('There is no shared bill to replace.')
 aid=_gid(aid or uuid.uuid4().hex)
 # A retry after a lost response reuses the id safely; a genuinely different file
 # after a failure must get a new id so a stale row can never block the save.
 if attachments.get(c,aid,include_deleted=True):aid=uuid.uuid4().hex
 a=attachments.create_reference(c,OWNER+gid,src,name,source,batch=None,info=info,aid=aid)
 batch='shared-bill-'+uuid.uuid4().hex[:8]
 store.hist(c,'create','attachment',a['id'],g['ledger_id'],
            'Shared bill “'+a['name']+'” attached to purchase '+g['voucher'],
            after={'id':a['id'],'expense_id':OWNER+gid,'name':a['name']},batch=batch,source=source)
 attach_bill(c,gid,aid,source,replace=True)
 if current:remove_bill(c,current['id'],source,batch=batch)
 return attachments.get(c,aid)

def restore_bill(c,aid,source='desktop'):
 a=attachments.get(c,aid,include_deleted=True)
 if not a or not str(a.get('expense_id') or '').startswith(OWNER):
  raise store.Invalid('This receipt is not a shared bill.')
 g=get(c,a['expense_id'][len(OWNER):])
 if not g or g.get('status')!='active':raise store.Invalid('Restore the purchase first.')
 if not a.get('deleted_at'):raise store.Invalid('This shared bill is already attached.')
 c.execute('UPDATE attachments SET deleted_at=NULL WHERE id=?',(aid,))
 store.hist(c,'restore','attachment',aid,g['ledger_id'],
            'Shared bill “'+a['name']+'” restored',after=attachments.public(attachments.get(c,aid)),source=source)
 return {'ledger_id':g['ledger_id'],'id':g['id']}

def summary(c,gid,include_deleted=False,extra_expense_ids=None):
 g=get(c,gid)
 if not g:return None
 member_ids=list(g['expense_ids'])
 extra=extra_expense_ids if isinstance(extra_expense_ids,list) else ([extra_expense_ids] if isinstance(extra_expense_ids,str) else [])
 for eid in extra:
  if isinstance(eid,str) and eid not in member_ids:member_ids.append(eid)
 members=[];total=0.0
 for eid in member_ids:
  # Expenses are removed from the ledger by a real delete (there is no deleted_at
  # column). Exact original membership stays in metadata for History and undo.
  row=c.execute('SELECT id,date,voucher,description,category,subcategory,qty,unit,rate,amount,direction,created_at FROM expenses WHERE id=?',(eid,)).fetchone()
  if not row:continue
  x=dict(row)
  total+=(-x['amount'] if x.get('direction')=='adjustment' else x['amount'])
  members.append({**x,'deleted':False})
 a=bill(c,gid,include_deleted=True)
 shown=attachments.public(a) if a and (include_deleted or not a.get('deleted_at')) else None
 return {**g,'items':members,'item_count':len(members),'total':round(total+1e-12,2),'bill':shown}

def for_expense(c,eid):
 for gid,g in _read(c).items():
  if g.get('status')=='active' and eid in g.get('expense_ids',[]):return gid
 return None

def by_register(c,lid):
 """Expense-id -> shared-bill reference, for read-only register/attention views.

 A group made with "No receipt yet" is still a real shared bill: its member items
 must keep the clip and reach the viewer so a bill can be linked later. bill_id is
 None until a receipt exists; callers that dereference it must check it first.
 """
 out={}
 for gid,g in _read(c).items():
  if g.get('status')!='active' or g.get('ledger_id')!=lid:continue
  a=bill(c,gid)
  for eid in g.get('expense_ids',[]):out[eid]={'id':gid,'bill_id':a['id'] if a else None}
 return out

def validate_member_add(c,gid,lid,ids):
  """Validate an add to a saved group; return (group, ids still to append). No write."""
  g=active(c,gid)
  lid=validate_register_id(lid)
  if g.get('ledger_id')!=lid:raise store.Invalid('Choose entries from this register only.')
  if not isinstance(ids,list) or not 0<len(ids)<=MAX_MEMBERS or any(not isinstance(x,str) for x in ids):
   raise store.Invalid('Choose one saved entry to add.')
  if len(set(ids))!=len(ids):raise store.Invalid('An item can appear only once in a purchase.')
  if not store.get_ledger(c,lid):raise store.Invalid('This register no longer exists.')
  existing=list(g.get('expense_ids') or [])
  new=[x for x in ids if x not in existing]
  marks=','.join('?' for _ in ids)
  rows={r['id']:r for r in c.execute('SELECT id,ledger_id FROM expenses WHERE id IN ('+marks+')',tuple(ids))}
  for eid in ids:
   row=rows.get(eid)
   if not row or row['ledger_id']!=lid:raise store.Invalid('Choose saved entries from this register only.')
   owner=for_expense(c,eid)
   if owner and owner!=gid:raise store.Invalid('This entry is already in another shared bill.')
  if len(existing)+len(new)>MAX_MEMBERS:raise store.Invalid('This purchase already has the maximum number of items.')
  return g,new

def preview_add(c,gid,lid,ids):
  """Read-only exact preview of the group with the requested entries added."""
  g,new=validate_member_add(c,gid,lid,ids)
  return {**summary(c,gid,extra_expense_ids=new),'new_expense_ids':new,'replayed':not new}

def add_existing_member(c,gid,payload,source='desktop'):
  """Append saved entry ids to an existing group. No expense, posting or file write."""
  if not isinstance(payload,dict):raise store.Invalid('Invalid purchase group.')
  g,new=validate_member_add(c,gid,payload.get('ledger_id'),payload.get('expense_ids'))
  if not new:return {'group':summary(c,gid),'replayed':True,'added':[]}
  old_ids=list(g['expense_ids'])
  batch='add-existing-'+uuid.uuid4().hex[:10]
  updated={**g,'expense_ids':old_ids+new,'updated_at':store.now()}
  updated['signature']=_signature(updated)
  groups=_read(c);groups[gid]=updated;_write(c,groups)
  label='entry)' if len(new)==1 else 'entries)'
  store.hist(c,'update','purchase_group',gid,g['ledger_id'],
             'Shared bill item added ('+str(len(new))+' saved '+label,
             before={'expense_ids':old_ids},after={'expense_ids':updated['expense_ids']},batch=batch,source=source)
  return {'group':summary(c,gid),'replayed':False,'added':new}

def list_active_for_register(c,lid):
  """Compact active-group list for the Add to Shared Bill picker."""
  lid=validate_register_id(lid)
  out=[]
  for gid,g in _read(c).items():
   if g.get('status')!='active' or g.get('ledger_id')!=lid:continue
   s=summary(c,gid)
   if not s:continue
   out.append({'id':gid,'voucher':g.get('voucher',''),'date':g.get('date',''),
               'item_count':s['item_count'],'total':s['total'],'bill':s['bill']})
  return sorted(out,key=lambda x:(x.get('date') or '',x.get('voucher') or '',x['id']))

def undo_batch(c,batch,source='desktop'):
 """Whole voucher undone: keep the group and its file in history, but mark it inactive."""
 groups=_read(c);n=0
 for gid,g in groups.items():
  if g.get('batch')!=batch or g.get('status')!='active':continue
  groups[gid]={**g,'status':'undone','updated_at':store.now()};n+=1
  a=bill(c,gid)
  if a:remove_bill(c,a['id'],source,batch=batch)
  store.hist(c,'undo','purchase_group',gid,g['ledger_id'],
             'Purchase group '+g.get('voucher','')+' undone',after={'status':'undone'},source=source)
 if n:_write(c,groups)
 return n

def group_existing(c,payload,source='desktop'):
  """Group previously saved entries under one bill; no expense or posting is created."""
  if not isinstance(payload,dict):raise store.Invalid('Invalid purchase group.')
  gid=_gid(payload.get('id'));lid=validate_register_id(payload.get('ledger_id'))
  ids=payload.get('expense_ids') or []
  if not isinstance(ids,list) or not 1<len(ids)<=MAX_MEMBERS or any(not isinstance(x,str) for x in ids):
   raise store.Invalid('Choose at least two saved items for one bill.')
  if len(set(ids))!=len(ids):raise store.Invalid('An item can appear only once in a purchase.')
  if not store.get_ledger(c,lid):raise store.Invalid('This register no longer exists.')
  marks=','.join('?' for _ in ids)
  rows={r['id']:r for r in c.execute('SELECT id,ledger_id,date FROM expenses WHERE id IN ('+marks+')',tuple(ids))}
  for eid in ids:
   if eid not in rows or rows[eid]['ledger_id']!=lid:
    raise store.Invalid('Choose saved entries from this register only.')
  # The purchase date is derived from the entries themselves - never invented.
  date=min(rows[eid]['date'] for eid in ids)
  voucher=_text(payload.get('voucher') or '',60,'bill name')
  old=get(c,gid)
  if old and old.get('status')=='active' and old.get('expense_ids')==ids and \
     old.get('signature')==_signature({'id':gid,'ledger_id':lid,'date':date,'voucher':voucher,'expense_ids':ids}):
   return {'group':old,'replayed':True}
  for eid in ids:
   if for_expense(c,eid):raise store.Invalid('One of these entries is already in a shared bill.')
  batch='group-existing-'+uuid.uuid4().hex[:10]
  return create(c,{'id':gid,'ledger_id':lid,'date':date,'voucher':voucher,'expense_ids':ids,
                   'batch':batch,'request_sig':_text(payload.get('request_sig') or '',16,'request')},source)

def reuse_bill(c,gid,aid,source='desktop'):
  """Link one existing item receipt as the group's single bill. Bytes are stored once."""
  g=active(c,gid);aid=_gid(aid)
  a=attachments.get(c,aid)
  if not a or a.get('deleted_at') or a.get('expense_id') not in g['expense_ids']:
   raise store.Invalid('Choose a receipt attached to one of these items.')
  current=bill(c,gid)
  if current:raise store.Invalid('This purchase already has a shared bill. Replace it from the viewer.')
  src=attachments.file_path(a['sha256'],a['ext'])
  if not src.exists():raise store.Invalid('That receipt file is missing from the Attachments folder.')
  info={k:a.get(k) for k in ('ext','mime','size','width','height')}
  new=attachments.create_reference(c,OWNER+gid,src,a['name'],source,info=info)
  batch='reuse-bill-'+uuid.uuid4().hex[:8]
  store.hist(c,'create','attachment',new['id'],g['ledger_id'],'Shared bill reused from item '+a['expense_id'],
             after={**new,'group_id':gid},batch=batch,source=source)
  link=attach_bill(c,gid,new['id'],source)
  return {**new,'group_id':gid,'replayed':False,'group':link['group']}

def ungroup(c,gid,source='desktop'):
  """Undo the grouping only. Entries, their amounts and the original receipt survive."""
  g=active(c,gid);groups=_read(c)
  kept=None
  a=bill(c,gid)
  if a:
   ids=list(g['expense_ids']);marks=','.join('?' for _ in ids)
   # If an item still owns the original bytes, the group-only reference would be a
   # duplicate row. Keep the original and retire the reference instead.
   original=c.execute('SELECT expense_id FROM attachments WHERE expense_id IN ('+marks+
                      ') AND sha256=? AND deleted_at IS NULL AND id<>? LIMIT 1',
                      (*ids,a.get('sha256'),a['id'])).fetchone()
   if original:
    kept=original[0]
    c.execute('UPDATE attachments SET deleted_at=? WHERE id=?',(store.now(),a['id']))
    store.hist(c,'delete','attachment',a['id'],g['ledger_id'],
               'Shared-bill reference retired; original kept on item '+str(kept),
               before={'expense_id':OWNER+gid},after={'deleted_at':store.now()},source=source)
   else:
    for eid in ids:
     if store.get_expense(c,eid):
      c.execute('UPDATE attachments SET expense_id=? WHERE id=?',(eid,a['id']))
      kept=eid;break
    if kept is None:
     # No item is left to hold the original bill. Retire the group-owned
     # reference (kept in History/Recently Deleted) instead of leaving an
     # active attachment pointing at an ungrouped purchase forever.
     c.execute('UPDATE attachments SET deleted_at=? WHERE id=?',(store.now(),a['id']))
     store.hist(c,'delete','attachment',a['id'],g['ledger_id'],
                'Shared bill reference retired; no items remain',before={'expense_id':OWNER+gid},source=source)
    else:
     store.hist(c,'update','attachment',a['id'],g['ledger_id'],
                'Shared bill kept on item '+str(kept),before={'expense_id':OWNER+gid},
                after={'expense_id':kept},source=source)
  groups[gid]={**g,'status':'ungrouped','ungrouped_at':store.now(),'updated_at':store.now(),
               'attachment_id':None if a and kept is None else (None if kept else g.get('attachment_id'))}
  _write(c,groups)
  store.hist(c,'update','purchase_group',gid,g['ledger_id'],'Purchase ungrouped; items kept as they were',
             before={'status':'active'},after={'status':'ungrouped','expense_ids':g['expense_ids']},source=source)
  return {'group_id':gid,'expense_ids':list(g['expense_ids']),'receipt_kept_on':kept}

def merge_plan(cur,inc,lmap,expense_map=None):
 """Metadata-only merge plan; local groups always win. Stable group ids are preserved."""
 incoming=_read(inc);local=_read(cur);expense_map=expense_map or {};add=[];conflicts=[];already_here=0
 for gid in sorted(incoming):
  g=incoming[gid]
  if not isinstance(g,dict):conflicts.append(gid);continue
  lid=lmap.get(g.get('ledger_id'))
  if not lid or not store.get_ledger(cur,lid):conflicts.append(gid);continue
  ids=[expense_map.get(x,x) for x in (g.get('expense_ids') or [])]
  if not ids or any(not store.get_expense(cur,x) for x in ids):conflicts.append(gid);continue
  aid=g.get('attachment_id')
  incoming_bill=attachments.get(inc,aid,include_deleted=True) if aid else None
  a=attachments.get(cur,aid,include_deleted=True) if aid else None
  new={**g,'id':gid,'ledger_id':lid,'expense_ids':ids,'attachment_id':aid}
  new['signature']=_signature(new)
  if gid in local:
   # Merge records its own attachment batch; it is not a change to the original receipt.
   same_receipt=not aid or (
    a and incoming_bill and a['expense_id']==incoming_bill['expense_id']==OWNER+gid
    and {k:v for k,v in a.items() if k!='batch'}=={k:v for k,v in incoming_bill.items() if k!='batch'})
   if local[gid]==new and same_receipt:already_here+=1
   else:conflicts.append(gid)
   continue
  # The record may still be waiting to be copied from the backup into this PC;
  # keep the stable id when the incoming file is valid and no local row clashes.
  if aid and (not incoming_bill or incoming_bill.get('expense_id')!=OWNER+gid):aid=None
  if aid and a and a.get('expense_id')!=OWNER+gid:aid=None
  # Keep the group's own identity/metadata exactly as it was in the backup;
  # the import itself is recorded separately in History.
  new['attachment_id']=aid
  add.append(new)
 return {'add':add,'conflicts':conflicts,'already_here':already_here}

def merge(cur,inc,result,source='restore'):
 counts={'purchase_groups_added':len(result['add']),'purchase_group_conflicts':len(result['conflicts']),
         'purchase_groups_already_here':result['already_here']}
 if not result['add']:return counts
 groups=_read(cur)
 for g in result['add']:groups[g['id']]=g
 _write(cur,groups)
 for g in result['add']:
  store.hist(cur,'import','purchase_group',g['id'],g['ledger_id'],
             'Purchase group '+g.get('voucher','')+' brought in from backup',after=g,batch=result.get('batch'),source=source)
 return counts
