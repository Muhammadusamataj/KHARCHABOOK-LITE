"""Android companion sync (v2.6) — this PC stays the authoritative register.

Transport
  * One endpoint on the existing phone-access listener:  POST /api/sync
  * Every request and reply is sealed with AES-256-GCM using a key that only this PC and
    one paired phone hold. Plain HTTP only ever carries ciphertext.
  * Pairing: the PC shows a QR code holding a one-time 256-bit pairing key (10 minutes, one
    use). The phone creates its own device key and sends it sealed under the pairing key.
  * Replay protection: each request carries a per-device counter that must increase.

Data rules
  * The phone may only create entries (and attach receipts to its own entries, or fill in a
    voucher number that is still blank). It can never edit or delete existing entries.
  * Every write carries a permanent operation id; a repeated operation returns the stored
    result instead of writing again (idempotent, inside the same transaction as the write).
  * The phone pulls whole registers whose content hash changed, so imports, edits, bulk
    delete, undo and restores on the PC all reach the phone without change tracking.
  * Voucher numbers: the PC reserves numbers per register for a phone; the desktop's own
    "next voucher" suggestion skips numbers that are reserved. Nothing is ever renumbered.

Additive tables only (created on first use; schema version unchanged): sync_ops,
sync_vouchers. Device keys live in settings.json (per computer, never in backups).
"""
import base64,hashlib,json,os,re,secrets,shutil,threading,time,datetime
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import store,attachments

PROTOCOL=1;MIN_PROTOCOL=1
PAIR_SECONDS=600
CHUNK_MAX=600_000              # bytes of receipt data per request (before base64)
RESERVE_MAX=10                 # unused reserved voucher numbers per register per phone
MAX_OPS=200

class SyncError(Exception):
 def __init__(self,code,http=400,msg=''):
  super().__init__(msg or code);self.code=code;self.http=http

b64e=lambda b:base64.b64encode(b).decode()
def b64d(s):
 try:return base64.b64decode(str(s),validate=True)
 except Exception:raise SyncError('bad_request')
def seal(key,obj,aad):
 n=os.urandom(12);return {'n':b64e(n),'c':b64e(AESGCM(key).encrypt(n,json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode(),aad))}
def unseal(key,env,aad):
 try:return json.loads(AESGCM(key).decrypt(b64d(env.get('n')),b64d(env.get('c')),aad))
 except SyncError:raise
 except Exception:raise SyncError('bad_seal',401)

def ensure(c):
 c.execute("CREATE TABLE IF NOT EXISTS sync_ops(op_id TEXT PRIMARY KEY,device_id TEXT NOT NULL,kind TEXT NOT NULL,entity_id TEXT,result TEXT NOT NULL,at TEXT NOT NULL)")
 c.execute("CREATE TABLE IF NOT EXISTS sync_vouchers(ledger_id TEXT NOT NULL,prefix TEXT NOT NULL,number INTEGER NOT NULL,device_id TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'reserved',at TEXT NOT NULL,PRIMARY KEY(ledger_id,prefix,number))")
def has_tables(c):
 return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sync_vouchers'").fetchone())

# ---------------------------------------------------------------------------
# voucher numbers
# ---------------------------------------------------------------------------
VRE=re.compile(r'^(.*?)(\d+)$')
def split_voucher(v):
 m=VRE.match(str(v or '').strip())
 return (m.group(1),int(m.group(2))) if m else None
def _series(c,lid):
 """The register's current voucher series: prefix of the most recently used numbered voucher
 (default "V") and the highest number used or reserved in that series."""
 prefix=None
 for r in c.execute("SELECT voucher FROM expenses WHERE ledger_id=? AND voucher<>'' ORDER BY created_at DESC,rowid DESC LIMIT 40",(lid,)):
  s=split_voucher(r[0])
  if s:prefix=s[0];break
 if prefix is None:prefix='V'
 top=0
 for r in c.execute("SELECT voucher FROM expenses WHERE ledger_id=? AND voucher<>''",(lid,)):
  s=split_voucher(r[0])
  if s and s[0].casefold()==prefix.casefold():top=max(top,s[1])
 r=c.execute("SELECT max(number) FROM sync_vouchers WHERE ledger_id=? AND lower(prefix)=lower(?)",(lid,prefix)).fetchone()
 return prefix,max(top,r[0] or 0)
def reserved_for(c,lid,device_id):
 return [f"{r['prefix']}{r['number']}" for r in c.execute("SELECT prefix,number FROM sync_vouchers WHERE ledger_id=? AND device_id=? AND state='reserved' ORDER BY number",(lid,device_id))]
def reserve(c,lid,device_id,want):
 """Top this phone's unused reserved numbers for one Plot register up to `want`."""
 led=store.get_ledger(c,lid)
 if not led or led['type']!='plot':return []
 want=max(0,min(int(want or 0),RESERVE_MAX))
 have=reserved_for(c,lid,device_id)
 if len(have)<want:
  prefix,top=_series(c,lid)
  for i in range(want-len(have)):
   top+=1;c.execute("INSERT INTO sync_vouchers(ledger_id,prefix,number,device_id,state,at) VALUES (?,?,?,?,'reserved',?)",(lid,prefix,top,device_id,store.now()))
  have=reserved_for(c,lid,device_id)
 return have
def mark_used(c,lid,device_id,voucher):
 s=split_voucher(voucher)
 if s:c.execute("UPDATE sync_vouchers SET state='used' WHERE ledger_id=? AND lower(prefix)=lower(?) AND number=? AND device_id=? AND state='reserved'",(lid,s[0],s[1],device_id))
def release_device(c,device_id):
 if has_tables(c):c.execute("UPDATE sync_vouchers SET state='released' WHERE device_id=? AND state='reserved'",(device_id,))
def skip_reserved(c,lid,candidate):
 """Desktop "next voucher" suggestion: never suggest a number a phone is holding."""
 if not lid or not has_tables(c):return candidate
 s=split_voucher(candidate)
 if not s:return candidate
 prefix,n=s
 held={r[0] for r in c.execute("SELECT number FROM sync_vouchers WHERE ledger_id=? AND lower(prefix)=lower(?) AND state='reserved'",(lid,prefix))}
 while n in held:n+=1
 return f'{prefix}{n}'
def reserved_summary(c,lid):
 if not lid or not has_tables(c):return []
 return [{'voucher':f"{r['prefix']}{r['number']}",'device_id':r['device_id']} for r in c.execute("SELECT prefix,number,device_id FROM sync_vouchers WHERE ledger_id=? AND state='reserved' ORDER BY number",(lid,))]

# ---------------------------------------------------------------------------
# register snapshots
# ---------------------------------------------------------------------------
ROW_FIELDS=('id','date','voucher','description','category','subcategory','qty','rate','unit','amount','direction','created_at','updated_at')
def ledger_rows(c,lid):
 ac=attachments.counts(c) if attachments.has_table(c) else {}
 out=[]
 for r in c.execute('SELECT * FROM expenses WHERE ledger_id=? ORDER BY date,created_at,rowid',(lid,)):
  r=dict(r);x={k:r.get(k) for k in ROW_FIELDS};x['subcategory']=x['subcategory'] or '';x['unit']=x['unit'] or '';x['att']=ac.get(r['id'],0);out.append(x)
 return out
def ledger_hash(led,rows):
 h=hashlib.sha256()
 h.update(json.dumps([led['id'],led['name'],led['type'],led.get('address') or '',led['opening']],ensure_ascii=False).encode())
 for i,x in enumerate(rows):h.update(json.dumps([i]+[x.get(k) for k in ROW_FIELDS]+[x['att']],ensure_ascii=False).encode())
 return h.hexdigest()
def category_tree(c,scope):
 return [{'name':x['name'],'subs':[s['name'] for s in x['subs'] if s['active']]} for x in store.list_categories(c,scope,include_inactive=False)]

# ---------------------------------------------------------------------------
# engine
# ---------------------------------------------------------------------------
class Engine:
 """get/update: settings accessors (same shape as lan.Guard). connect(): a database connection.
 protect/unprotect: at-rest protection for device keys (Windows DPAPI in the app)."""
 def __init__(self,get,update,connect,work,version,protect=None,unprotect=None,log=None):
  self.get=get;self.update=update;self.connect=connect;self.work=Path(work);self.version=version
  self.protect=protect or (lambda t:'plain:'+t);self.unprotect=unprotect or (lambda b:b.split(':',1)[1])
  self.log=log or (lambda m:None);self.lock=threading.RLock();self.pairing=None;self.fails={}
 # ---- settings
 def cfg(self):return self.get().get('sync') or {}
 def server_id(self):
  sid=self.cfg().get('server_id')
  if not sid:
   sid=secrets.token_hex(8)
   def f(s):s.setdefault('sync',{}).setdefault('server_id',sid)
   self.update(f);sid=self.cfg()['server_id']
  return sid
 def epoch(self):return int(self.cfg().get('epoch') or 1)
 def bump_epoch(self,reason=''):
  """Called after a Replace restore: phones are told the PC database was replaced."""
  def f(s):
   y=s.setdefault('sync',{});y['epoch']=int(y.get('epoch') or 1)+1;y['epoch_at']=store.now();y['epoch_reason']=reason[:80]
  self.update(f)
 def devices(self):return list(self.cfg().get('devices') or [])
 def device(self,did):
  for d in self.devices():
   if d['id']==did:return d
  return None
 def public_devices(self):
  return [{k:d.get(k) for k in('id','name','created','last_seen','revoked_at','app_version')} for d in self.devices()]
 def _patch(self,did,**kv):
  def f(s):
   for d in (s.get('sync') or {}).get('devices') or []:
    if d['id']==did:d.update(kv)
  self.update(f)
 def revoke(self,did):
  if not self.device(did):return False
  self._patch(did,revoked_at=store.now(),key='')
  with self.connect() as c:release_device(c,did)
  return True
 # ---- pairing (PC side)
 def pair_start(self):
  with self.lock:
   self.pairing={'key':os.urandom(32),'expires':time.time()+PAIR_SECONDS,'fails':0}
   return {'key':b64e(self.pairing['key']),'server_id':self.server_id(),'expires_in':PAIR_SECONDS}
 def pair_cancel(self):
  with self.lock:self.pairing=None
 def _pair(self,env):
  with self.lock:
   p=self.pairing
   if not p or time.time()>p['expires']:self.pairing=None;raise SyncError('pairing_closed',403)
   try:d=unseal(p['key'],env,b'kbsync1|pair')
   except SyncError:
    p['fails']+=1
    if p['fails']>=5:self.pairing=None
    raise SyncError('pairing_failed',401)
   did=str(d.get('device_id') or '');key=b64d(d.get('key'))
   if not re.fullmatch(r'[0-9a-f]{16,64}',did) or len(key)!=32:raise SyncError('bad_request')
   if int(d.get('protocol') or 0)<MIN_PROTOCOL:raise SyncError('protocol',426)
   name=re.sub(r'\s+',' ',str(d.get('name') or 'Android phone')).strip()[:60] or 'Android phone'
   rec={'id':did,'name':name,'key':self.protect(b64e(key)),'created':store.now(),'last_seen':store.now(),'revoked_at':None,'counter':0,'app_version':str(d.get('app_version') or '')[:20]}
   def f(s):
    y=s.setdefault('sync',{});y['devices']=[x for x in y.get('devices') or [] if x['id']!=did][-19:]+[rec]
   self.update(f)
   reply=seal(p['key'],{'server_id':self.server_id(),'epoch':self.epoch(),'protocol':PROTOCOL,'app_version':self.version,'device_name':name},b'kbsync1|pairres|'+str(env.get('n')).encode())
   self.pairing=None;self.log(f'sync: paired {name} ({did[:8]})')
   return reply
 # ---- request entry point: returns (http_status, json_object)
 def handle(self,env,ip='?'):
  try:
   if not isinstance(env,dict) or int(env.get('v') or 0)!=1:raise SyncError('bad_request')
   wait=self._locked(ip)
   if wait:raise SyncError('slow_down',429)
   if env.get('pair'):return 200,self._pair(env)
   did=str(env.get('d') or '');dev=self.device(did)
   if not dev:self._fail(ip);raise SyncError('unknown_device',401)
   if dev.get('revoked_at') or not dev.get('key'):raise SyncError('revoked',403)
   key=b64d(self.unprotect(dev['key']))
   try:req=unseal(key,env,b'kbsync1|req|'+did.encode())
   except SyncError:self._fail(ip);raise
   with self.lock:
    ctr=int(req.get('ctr') or 0);last=int((self.device(did) or {}).get('counter') or 0)
    if ctr<=last:raise SyncError('replay',409)
    self._patch(did,counter=ctr,last_seen=store.now(),ip=ip)
   if int(req.get('protocol') or 0)<MIN_PROTOCOL or int(req.get('protocol') or 0)>PROTOCOL:
    body={'error':'protocol','protocol':PROTOCOL,'min_protocol':MIN_PROTOCOL}
   else:
    try:body=self._route(dev,str(req.get('route') or ''),req.get('body') or {})
    except SyncError as e:body={'error':e.code,'message':str(e)}
    except store.Invalid as e:body={'error':'invalid','message':str(e)}
   return 200,seal(key,body,b'kbsync1|res|'+did.encode()+b'|'+str(env.get('n')).encode())
  except SyncError as e:
   return e.http,{'error':e.code}
 def _locked(self,ip):
  with self.lock:
   n,until=self.fails.get(ip,(0,0));return max(0,until-time.time())
 def _fail(self,ip):
  with self.lock:
   n,_=self.fails.get(ip,(0,0));n+=1
   self.fails[ip]=(n,time.time()+min(600,15*2**(n-10)) if n>=10 else 0)
 # ---- routes
 def _route(self,dev,route,b):
  if route=='hello':return self._hello()
  if route=='pull':return self._pull(dev,b)
  if route=='push':return self._push(dev,b)
  if route=='blob':return self._blob(dev,b)
  if route=='apk_manifest':return self._apk_manifest()
  if route=='apk_chunk':return self._apk_chunk(b)
  raise SyncError('unknown_route')
 # ---- Android app updates: this PC only relays the signed files from <data>/AndroidUpdates.
 # The phone verifies the Ed25519 signature, APK hash and signing certificate itself.
 APK_MANIFEST='kharchabook-android-updates.json';APK_CHUNK=384*1024
 def _apk_dir(self):return Path(getattr(self,'updates_dir',None) or self.work.parent/'AndroidUpdates')
 def _apk_manifest(self):
  d=self._apk_dir();m=d/self.APK_MANIFEST;s=d/(self.APK_MANIFEST+'.sig')
  if not (m.is_file() and s.is_file()) or m.stat().st_size>200_000:return {'available':False}
  return {'available':True,'manifest':b64e(m.read_bytes()),'sig':b64e(s.read_bytes())}
 def _apk_chunk(self,b):
  name=str(b.get('apk') or '');idx=int(b.get('index') or 0)
  if not re.fullmatch(r'[\w.\-]+\.apk',name) or idx<0:raise SyncError('bad_request')
  f=self._apk_dir()/name
  if not f.is_file():return {'error':'not_found','message':'The update file is not on the computer.'}
  size=f.stat().st_size;total=max(1,-(-size//self.APK_CHUNK))
  if idx>=total:raise SyncError('bad_request')
  with open(f,'rb') as fh:
   fh.seek(idx*self.APK_CHUNK);data=fh.read(self.APK_CHUNK)
  return {'index':idx,'total':total,'size':size,'data':b64e(data)}
 def _hello(self):
  with self.connect() as c:db_id=(c.execute("SELECT value FROM app_meta WHERE key='db_id'").fetchone() or [''])[0]
  return {'server_id':self.server_id(),'db_id':db_id,'epoch':self.epoch(),'protocol':PROTOCOL,'min_protocol':MIN_PROTOCOL,'app_version':self.version,'time':store.now()}
 def _pull(self,dev,b):
  known=b.get('ledgers') or {};want=b.get('reserve') or {};ask=[str(x) for x in (b.get('check') or [])][:2000]
  out=self._hello();out.update(ledgers=[],changed={},vouchers={},gone={})
  with self.connect() as c:
   ensure(c);c.execute('BEGIN IMMEDIATE')
   for led in [dict(r) for r in c.execute('SELECT * FROM ledgers ORDER BY created_at,id')]:
    rows=ledger_rows(c,led['id']);h=ledger_hash(led,rows)
    net=sum(x['amount'] if x['direction']=='expense' else -x['amount'] for x in rows)
    out['ledgers'].append({'id':led['id'],'name':led['name'],'type':led['type'],'address':led.get('address') or '','opening':led['opening'],'hash':h,'count':len(rows),'expenses':net,'total':led['opening']+net})
    if known.get(led['id'])!=h:out['changed'][led['id']]=rows
    if led['type']=='plot':
     if led['id'] in want:reserve(c,led['id'],dev['id'],want[led['id']])
     held=reserved_for(c,led['id'],dev['id'])
     if held:out['vouchers'][led['id']]=held
   for eid in ask:
    if c.execute('SELECT 1 FROM expenses WHERE id=?',(eid,)).fetchone():out['gone'][eid]='present'
    elif c.execute("SELECT 1 FROM history WHERE entity='expense' AND entity_id=? AND action='delete'",(eid,)).fetchone():out['gone'][eid]='deleted'
    elif c.execute("SELECT 1 FROM history h WHERE h.entity='ledger' AND h.action='delete' AND instr(h.before,?)>0",(eid,)).fetchone():out['gone'][eid]='deleted'
    else:out['gone'][eid]='unknown'
   out['categories']={'plot':category_tree(c,'plot'),'general':category_tree(c,'general')}
   out['fixed_categories']=bool(store.get_prefs(c)['entry'].get('fixed_categories'))
   out['suggestions']=[{k:s.get(k) for k in('description','category','subcategory','rate','unit')} for s in store.suggestions(c,None,300)]
  return out
 def _source(self,dev):return 'phone'
 def _push(self,dev,b):
  ops=b.get('ops') or []
  if len(ops)>MAX_OPS:raise SyncError('too_many')
  return {'results':[self._apply(dev,op) for op in ops]}
 def _apply(self,dev,op):
  oid=str(op.get('op_id') or '');kind=str(op.get('kind') or '')
  if not re.fullmatch(r'[0-9a-f]{32}',oid):return {'op_id':oid,'status':'failed','error':'Bad operation id.'}
  c=self.connect()
  try:
   ensure(c);c.execute('BEGIN IMMEDIATE')
   done=c.execute('SELECT result FROM sync_ops WHERE op_id=?',(oid,)).fetchone()
   if done:
    c.rollback();r=json.loads(done[0]);r['replayed']=True;return r
   try:
    if kind=='create':res=self._create(c,dev,op.get('expense') or {})
    elif kind=='assign_voucher':res=self._assign(c,dev,op)
    else:res={'status':'failed','error':'Unknown operation.'}
   except store.Invalid as e:res={'status':'failed','error':str(e)}
   res['op_id']=oid
   if res['status'] in('ok','conflict'):      # a conflict is a final answer too; "failed" may be retried after a fix
    c.execute('INSERT INTO sync_ops(op_id,device_id,kind,entity_id,result,at) VALUES (?,?,?,?,?,?)',(oid,dev['id'],kind,res.get('id'),json.dumps(res),store.now()))
    c.commit()
   else:c.rollback()
   return res
  except Exception:
   c.rollback();raise
  finally:c.close()
 def _create(self,c,dev,x):
  eid=str(x.get('id') or '')
  if not re.fullmatch(r'[0-9a-f]{32}',eid):raise store.Invalid('Bad entry id.')
  clean=store.clean_expense(x)
  led=store.get_ledger(c,clean['ledger_id'])
  if not led:return {'status':'conflict','id':eid,'error':'This register no longer exists on the computer.','reason':'register_missing'}
  cur=store.get_expense(c,eid)
  if cur:
   same=cur['ledger_id']==clean['ledger_id'] and all(str(cur.get(k) or '')==str(clean.get(k) or '') for k in('date','voucher','description','amount','direction')) and abs(float(cur.get('qty') or 1)-clean['qty'])<1e-9
   if same:return {'status':'ok','id':eid,'already':True}
   return {'status':'conflict','id':eid,'error':'An entry with this identity already exists on the computer with different details.','reason':'exists_different'}
  if c.execute("SELECT 1 FROM history WHERE entity='expense' AND entity_id=? AND action='delete'",(eid,)).fetchone():
   return {'status':'conflict','id':eid,'error':'This entry was deleted on the computer.','reason':'deleted_on_pc'}
  batch=str(x.get('group') or '')
  batch=('phone-'+batch[:24]) if re.fullmatch(r'[0-9a-f]{8,32}',batch) else None
  created=str(x.get('created_at') or '')
  try:datetime.datetime.fromisoformat(created);created=created[:19]
  except Exception:created=None
  store.add_expense(c,{**x,'ledger_id':clean['ledger_id']},self._source(dev),batch=batch,eid=eid,created_at=created)
  if clean['voucher']:mark_used(c,clean['ledger_id'],dev['id'],clean['voucher'])
  return {'status':'ok','id':eid}
 def _assign(self,c,dev,op):
  """Fill in a voucher number on an entry that was saved without one (provisional)."""
  eid=str(op.get('id') or '');v=str(op.get('voucher') or '').strip()[:60]
  cur=store.get_expense(c,eid)
  if not cur:return {'status':'conflict','id':eid,'error':'This entry no longer exists on the computer.','reason':'missing'}
  if not v:raise store.Invalid('Enter a voucher number.')
  if (cur.get('voucher') or '')==v:return {'status':'ok','id':eid,'already':True}
  if cur.get('voucher'):return {'status':'conflict','id':eid,'error':f"The computer already has voucher {cur['voucher']} on this entry.",'reason':'voucher_set'}
  store.update_expense(c,eid,{**cur,'voucher':v},self._source(dev))
  mark_used(c,cur['ledger_id'],dev['id'],v)
  return {'status':'ok','id':eid}
 # ---- receipts: chunked, verified, idempotent by attachment id
 def _blob(self,dev,b):
  aid=str(b.get('att_id') or '');sha=str(b.get('sha256') or '');eid=str(b.get('expense_id') or '')
  if not re.fullmatch(r'[0-9a-f]{32}',aid) or not attachments.SHA_RE.match(sha):raise SyncError('bad_request')
  size=int(b.get('size') or 0);idx=int(b.get('index') or 0);total=int(b.get('total') or 0)
  if size<=0 or size>attachments.MAX_BYTES:return {'status':'failed','att_id':aid,'error':f'This file is too large. The limit is {attachments.MAX_BYTES//1048576} MB.'}
  if total<1 or total>200 or idx<0 or idx>=total:raise SyncError('bad_request')
  with self.connect() as c:
   a=c.execute('SELECT * FROM attachments WHERE id=?',(aid,)).fetchone()
   if a:
    if a['sha256']==sha and a['expense_id']==eid:return {'status':'ok','att_id':aid,'sha256':sha,'already':True}
    return {'status':'conflict','att_id':aid,'error':'A different receipt already uses this identity.'}
   if not store.get_expense(c,eid):return {'status':'conflict','att_id':aid,'error':'The entry for this receipt is not on the computer.','reason':'expense_missing'}
  d=self.work/'sync'/dev['id']/aid;d.mkdir(parents=True,exist_ok=True)
  data=b64d(b.get('data'))
  if len(data)>CHUNK_MAX:raise SyncError('bad_request')
  part=d/f'{idx:04d}';tmp=d/f'{idx:04d}.tmp';tmp.write_bytes(data);os.replace(tmp,part)
  have=[(d/f'{i:04d}').is_file() for i in range(total)]
  if not all(have):return {'status':'partial','att_id':aid,'missing':[i for i,h in enumerate(have) if not h]}
  whole=d/('upload'+Path(str(b.get('name') or 'receipt.jpg')).suffix.lower()[:8])
  with open(whole,'wb') as f:
   for i in range(total):f.write((d/f'{i:04d}').read_bytes())
  try:
   if whole.stat().st_size!=size or attachments.sha256_file(whole)!=sha:
    return {'status':'failed','att_id':aid,'error':'The receipt did not arrive intact. It will be sent again.','reason':'hash_mismatch'}
   try:info=attachments.validate(whole,str(b.get('name') or ''))
   except Exception as e:return {'status':'conflict','att_id':aid,'error':str(e),'reason':'rejected'}
   with self.connect() as c:
    c.execute('BEGIN IMMEDIATE')
    if c.execute('SELECT 1 FROM attachments WHERE id=?',(aid,)).fetchone():return {'status':'ok','att_id':aid,'sha256':sha,'already':True}
    a=attachments.add(c,eid,whole,str(b.get('name') or 'receipt'),self._source(dev),info=info,aid=aid)
   stored=attachments.sha256_file(attachments.file_path(a['sha256'],info['ext']))
   return {'status':'ok','att_id':aid,'sha256':stored,'size':a['size']}
  finally:shutil.rmtree(d,ignore_errors=True)
