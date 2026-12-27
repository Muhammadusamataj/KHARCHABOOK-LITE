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
import base64,hashlib,hmac,json,os,re,secrets,shutil,socket,threading,time,datetime
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
import store,attachments,insights_snapshot,purchase_groups

PROTOCOL=1;MIN_PROTOCOL=1
PAIR_SECONDS=600
PIN_SECONDS=120
PIN_ATTEMPTS=5
CHUNK_MAX=600_000              # bytes of receipt data per request (before base64)
RESERVE_MAX=10                 # unused reserved voucher numbers per register per phone
MAX_OPS=200
MAX_INSIGHTS_BYTES=2_500_000      # keep sealed snapshots below the phone-access body limit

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
ROW_FIELDS=('id','date','voucher','description','category','subcategory','qty','rate','unit','amount','direction','created_at','updated_at','rate_basis','note')
def ledger_rows(c,lid,attachment_counts=None):
 if attachment_counts is None:
  attachment_counts=attachments.counts(c) if attachments.has_table(c) else {}
 out=[]
 rows=c.execute("""SELECT e.*, note.value AS saved_note, basis.value AS saved_basis, supplier.value AS saved_supplier,
                  unpaid_meta.value AS saved_unpaid,
                  (SELECT coalesce(max(h.id),0) FROM history h WHERE h.entity_id=e.id AND h.entity='expense') AS revision
                  FROM expenses e
                  LEFT JOIN app_meta note ON note.key=?||e.id
                  LEFT JOIN app_meta basis ON basis.key=?||e.id
                  LEFT JOIN app_meta supplier ON supplier.key=?||e.id
                  LEFT JOIN app_meta unpaid_meta ON unpaid_meta.key=?||e.id
                  WHERE e.ledger_id=? ORDER BY e.date,e.created_at,e.rowid""",
                (store.NOTE_PREFIX,store.RATE_BASIS_PREFIX,store.SUPPLIER_PREFIX,store.UNPAID_PREFIX,lid))
 for row in rows:
  r=dict(row)
  x={k:r.get(k) for k in ROW_FIELDS}
  x.update(subcategory=x['subcategory'] or '',unit=x['unit'] or '',
           note=store.decode_meta(r['saved_note']) or '',att=attachment_counts.get(r['id'],0),revision=r['revision'],
           rate_basis=store.decode_meta(r['saved_basis']),
           paid_to=(store.decode_meta(r['saved_supplier']) or {}).get('name') or '',
           unpaid=bool(store.decode_meta(r['saved_unpaid'])))
  out.append(x)
 return out
def ledger_hash(led,rows):
 h=hashlib.sha256()
 h.update(json.dumps([led['id'],led['name'],led['type'],led.get('address') or '',led['opening']],ensure_ascii=False).encode())
 for i,x in enumerate(rows):h.update(json.dumps([i]+[x.get(k) for k in ROW_FIELDS]+[x['att'],x.get('revision',0)]+([x['paid_to']] if x.get('paid_to') else [])+([True] if x.get('unpaid') else []),ensure_ascii=False).encode())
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
  self.log=log or (lambda m:None);self.lock=threading.RLock();self.pairing=None;self.last_pair=None;self.fails={}
  self.ai=None   # set by the app: (act, body) -> guide answer for ai_ask/ai_answer/ai_stop (2026-12-04); None = not offered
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
  return [{k:d.get(k) for k in('id','name','created','last_seen','revoked_at','app_version','edit_register_entries','attention')} for d in self.devices()]
 def _patch(self,did,**kv):
  def f(s):
   for d in (s.get('sync') or {}).get('devices') or []:
    if d['id']==did:d.update(kv)
  self.update(f)
 def set_register_edit_permission(self,did,allowed):
  with self.lock:
   dev=self.device(did)
   if not dev or dev.get('revoked_at') or not dev.get('key'):raise store.Invalid('Select an active paired phone.')
   self._patch(did,edit_register_entries=allowed)
 def revoke(self,did):
  with self.lock:
   if not self.device(did):return False
   self._patch(did,revoked_at=store.now(),key='',edit_register_entries=False)
   with self.connect() as c:release_device(c,did)
   return True
 # ---- pairing (PC side)
 def pair_start(self):
  with self.lock:
   self.pairing={'id':secrets.token_hex(16),'key':os.urandom(32),'expires':time.time()+PAIR_SECONDS,'fails':0,'pin':None}
   return {'id':self.pairing['id'],'key':b64e(self.pairing['key']),'server_id':self.server_id(),'expires_in':PAIR_SECONDS}
 def pair_cancel(self,session_id=None):
  with self.lock:
   if session_id is None or (self.pairing and self.pairing['id']==session_id):self.pairing=None
 def pin_start(self,session_id):
  with self.lock:
   p=self.pairing
   if not p or p['id']!=session_id or time.time()>=p['expires']:raise SyncError('pairing_closed',403)
   if p['pin']:raise SyncError('pin_already_open',409)
   seconds=min(PIN_SECONDS,max(0,p['expires']-time.time()))
   p['pin']={'code':f'{secrets.randbelow(1_000_000):06d}','expires':time.monotonic()+seconds,'attempts':0,'request':None}
   return {'code':p['pin']['code'],'expires_in':int(seconds)}
 def _active_pin(self):
  pin=self.pairing and self.pairing['pin']
  return pin if pin and time.monotonic()<pin['expires'] else None
 def pin_discoverable(self):
  with self.lock:
   pin=self._active_pin()
   return bool(pin and pin['attempts']<PIN_ATTEMPTS and not pin['request'])
 def pin_status(self,session_id):
  with self.lock:
   if session_id and self.last_pair==session_id:return {'state':'connected'}
   if not self.pairing or self.pairing['id']!=session_id:return {'state':'closed'}
   if time.time()>=self.pairing['expires']:return {'state':'expired'}
   if not self.pairing['pin']:return {'state':'qr'}
   pin=self._active_pin()
   if not pin:return {'state':'expired'}
   r=pin['request']
   if r and r.get('approved'):return {'state':'approved'}
   if r and r.get('match'):return {'state':'confirm','id':r['id'],'match':r['match']}
   if r and r['until']<=time.monotonic():pin['request']=None
   return {'state':'waiting' if pin['attempts']<PIN_ATTEMPTS else 'locked'}
 def pin_decide(self,request_id,approve):
  with self.lock:
   pin=self._active_pin()
   r=pin and pin['request']
   if not r or r['id']!=request_id or not r.get('match') or r.get('approved'):raise SyncError('pin_closed',403)
   if approve:r['approved']=True
   else:pin['request']=None
 def _pin(self,env):
  with self.lock:
   pin=self._active_pin()
   if not pin:raise SyncError('pin_closed',403)
   op=env['pin']
   r=pin['request']
   if op=='offer':
    if r and not r.get('match') and r['until']<=time.monotonic():r=pin['request']=None
    if r:raise SyncError('pin_busy',409)
    if pin['attempts']>=PIN_ATTEMPTS:raise SyncError('slow_down',429)
    pin['attempts']+=1
    commit=b64d(env.get('commit'))
    if len(commit)!=32:raise SyncError('bad_request')
    private=ec.generate_private_key(ec.SECP256R1())
    pub=private.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
    ident=secrets.token_hex(16)
    pin['request']={'id':ident,'commit':commit,'private':private,'public':pub,'until':time.monotonic()+12}
    # confirm=1: this computer proves it holds the PIN-derived key before the phone sends its key (Android 1.0.18, audit H1)
    return {'id':ident,'public':b64e(pub),'server_id':self.server_id(),'confirm':1}
   if not r or env.get('id')!=r['id']:raise SyncError('pin_closed',403)
   if op=='reveal' and not r.get('match') and r['until']>time.monotonic():
    phone=b64d(env.get('public'))
    if not hmac.compare_digest(hashlib.sha256(phone).digest(),r['commit']):raise SyncError('pin_closed',403)
    try:
     public=ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),phone)
     shared=r['private'].exchange(ec.ECDH(),public)
    except ValueError:raise SyncError('bad_request')
    context=b'kb-pin-v1|'+r['id'].encode()+self.server_id().encode()+phone+r['public']
    material=HKDF(algorithm=hashes.SHA256(),length=36,salt=pin['code'].encode(),info=context).derive(shared)
    r['key']=material[:32];r['match']=f'{int.from_bytes(material[32:],"big") % 100_000_000:08d}'
    return {'waiting':True}
   if op=='confirm' and r.get('match'):
    # The phone commits to SHA-256 of its sealed finish request first; the commitment is fixed for this request.
    commit=b64d(env.get('commit'))
    if len(commit)!=32:raise SyncError('bad_request')
    if r.get('finish_commit') is None:r['finish_commit']=commit
    elif not hmac.compare_digest(r['finish_commit'],commit):pin['request']=None;pin['attempts']=PIN_ATTEMPTS;raise SyncError('pin_closed',403)
    if not r.get('approved'):return {'waiting':True}
    proof=hmac.new(r['key'],b'kb-pin-v1|pc-confirm|'+r['id'].encode()+b'|'+b64e(commit).encode(),hashlib.sha256).digest()
    return {'proof':b64e(proof)}
   if op=='finish' and r.get('match'):
    if not r.get('approved'):return {'waiting':True}
    if r.get('finish_commit') is not None:
     sent=hashlib.sha256((str(env.get('n'))+'|'+str(env.get('c'))).encode()).digest()
     if not hmac.compare_digest(sent,r['finish_commit']):pin['request']=None;pin['attempts']=PIN_ATTEMPTS;raise SyncError('pin_closed',403)
    return self._pair(env,key=r['key'])
   raise SyncError('pin_closed',403)
 def _pair(self,env,key=None):
  with self.lock:
   p=self.pairing
   if not p or time.time()>p['expires']:self.pairing=None;raise SyncError('pairing_closed',403)
   pairing_key=key if key is not None else p['key']
   try:d=unseal(pairing_key,env,b'kbsync1|pair')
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
    y=s.setdefault('sync',{});devices=[x for x in y.get('devices') or [] if x['id']!=did]
    if len(devices)>=20:raise SyncError('device_limit',429,'Remove an old phone in Phone Access first.')
    y['devices']=devices+[rec]
   self.update(f)
   reply=seal(pairing_key,{'server_id':self.server_id(),'epoch':self.epoch(),'protocol':PROTOCOL,'app_version':self.version,'device_name':name,'pc_name':socket.gethostname()[:60]},b'kbsync1|pairres|'+str(env.get('n')).encode())
   self.last_pair=p['id'];self.pairing=None;self.log(f'sync: paired {name} ({did[:8]})')
   return reply
 # ---- request entry point: returns (http_status, json_object)
 def _as_int(self,v,default=0):
  if v is None or v=='':return default
  if isinstance(v,bool):raise SyncError('bad_request')
  try:return int(v)
  except (TypeError,ValueError):raise SyncError('bad_request')
 def handle(self,env,ip='?'):
  try:
   if not isinstance(env,dict) or self._as_int(env.get('v'))!=1:raise SyncError('bad_request')
   wait=self._locked(ip)
   if wait:raise SyncError('slow_down',429)
   if env.get('pin'):return 200,self._pin(env)
   if env.get('pair'):return 200,self._pair(env)
   did=str(env.get('d') or '');dev=self.device(did)
   if not dev:self._fail(ip);raise SyncError('unknown_device',401)
   if dev.get('revoked_at') or not dev.get('key'):raise SyncError('revoked',403)
   key=b64d(self.unprotect(dev['key']))
   try:req=unseal(key,env,b'kbsync1|req|'+did.encode())
   except SyncError:self._fail(ip);raise
   with self.lock:
    self.fails.pop(ip,None)
    ctr=req.get('ctr')
    if type(ctr) is not int:raise SyncError('bad_request')
    last=int((self.device(did) or {}).get('counter') or 0)
    if ctr<=last:raise SyncError('replay',409)
    self._patch(did,counter=ctr,last_seen=store.now(),ip=ip)
   proto=self._as_int(req.get('protocol'))
   if proto<MIN_PROTOCOL or proto>PROTOCOL:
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
   now=time.time()
   if len(self.fails)>1000:
    expired=[k for k,(_,u) in self.fails.items() if u and u<now]
    for k in expired:self.fails.pop(k,None)
    if len(self.fails)>1000:
     for k in list(self.fails.keys())[:len(self.fails)-1000]:self.fails.pop(k,None)
   n,_=self.fails.get(ip,(0,0));n+=1
   self.fails[ip]=(n,now+min(600,15*2**(n-10)) if n>=10 else 0)
 # ---- routes
 def _route(self,dev,route,b):
  if route=='hello':return {**self._hello(),'register_edits':bool(dev.get('edit_register_entries'))}
  if route=='pull':return self._pull(dev,b)
  if route=='push':return self._push(dev,b)
  if route=='blob':return self._blob(dev,b)
  if route=='files_list':return self._files_list(b)
  if route=='file_chunk':return self._file_chunk(b)
  if route=='apk_manifest':return self._apk_manifest()
  if route=='apk_chunk':return self._apk_chunk(b)
  if route=='insights_snapshot':return self._insights_snapshot(b)
  if route=='pages_list':return self._pages_list()
  if route=='phone_attention':return self._phone_attention(dev,b)
  if route=='sb_list':return self._shared_bill_list(b)
  if route=='sb_entry':return self._shared_bill_entry(b)
  if route=='sb_preview':return self._shared_bill_preview(b)
  if route=='sb_add':return self._shared_bill_add(dev,b)
  if route in('ai_ask','ai_answer','ai_stop','ai_rate') and self.ai:return self._ai(route[3:],b)
  raise SyncError('unknown_route')
 def _ai(self,act,b):
  # Additive, authenticated, read-only (2026-12-04): a phone's how-to question gets the same guide answer as the
  # computer's Ask box, from the AI the computer uses (its own model or the owner's AI server). Nothing is written.
  # ai_ask returns at once; the phone polls ai_answer. Old phones never call these; older Windows: unknown_route.
  if act=='ask':
   q=str(b.get('q') or '').strip()
   if not q:raise SyncError('invalid',400,'Type a question.')
   b={'q':q[:500],'force':bool(b.get('force')),'mode':'auto' if b.get('mode')=='auto' else None}
  elif act=='rate':   # 1.0.20+: the owner's verdict on an answer, saved in this PC's data folder (not in the books)
   b={'id':str(b.get('id') or '')[:64],'good':bool(b.get('good')),'better':str(b.get('better') or '')[:1000]}
  return self.ai(act,b)
 def _insights_snapshot(self,b):
  # Additive, authenticated, read-only. Old phones never call it; old Windows returns unknown_route.
  view=str(b.get('view') or '')
  with self.connect() as c:
   out=insights_snapshot.build(c,view,b,self.version,self.server_id(),self.epoch(),PROTOCOL)
  raw=json.dumps(out,ensure_ascii=False,separators=(',',':')).encode()
  if len(raw)>MAX_INSIGHTS_BYTES:raise SyncError('snapshot_too_large',413,'The phone snapshot is too large; narrow the report on Windows first.')
  return out
 def _phone_attention(self,dev,b):
  # 2.9.x, additive: the phone tells this computer what is stuck on it (receipts and entries the computer did not take,
  # proposed edits refused, entries without a voucher number), so the owner sees it here too. Kept with the phone's
  # pairing in the settings, never in the books; each report replaces the last one. Old phones never send it.
  items=[]
  for x in (b.get('items') or [])[:60]:
   if not isinstance(x,dict):continue
   kind=str(x.get('kind') or '')
   if kind not in('receipt','entry','edit','voucher'):continue
   amount=x.get('amount')
   items.append({'kind':kind,'description':str(x.get('description') or '')[:120],'date':str(x.get('date') or '')[:10],
                 'register':str(x.get('register') or '')[:80],'reason':str(x.get('reason') or '')[:240],
                 'amount':amount if isinstance(amount,int) and not isinstance(amount,bool) else None})
  total=b.get('total');total=total if isinstance(total,int) and not isinstance(total,bool) and total>=0 else len(items)
  with self.lock:self._patch(dev['id'],attention={'at':store.now(),'items':items,'total':max(total,len(items))})
  return {'status':'ok'}
 def _pages_list(self):
  # My Pages (2.8.15): additive, authenticated, read-only. Old phones never call it; old Windows returns unknown_route.
  import pages
  with self.connect() as c:out=pages.for_phone(c)
  raw=json.dumps(out,ensure_ascii=False,separators=(',',':')).encode()
  if len(raw)>MAX_INSIGHTS_BYTES:raise SyncError('snapshot_too_large',413,'Too many saved pages for the phone; remove a few on Windows first.')
  return out
 def _sb_ledger(self,b):
  # Use the same register-id rule as desktop; imported books may carry non-uuid ids.
  try:return purchase_groups.validate_register_id(b.get('ledger_id'))
  except store.Invalid as e:raise SyncError('invalid',400,str(e))
 def _sb_ids(self,b):
  ids=b.get('expense_ids')
  if not isinstance(ids,list) or len(ids)!=1 or not isinstance(ids[0],str) or not ids[0].strip() or len(ids[0])>80:
   raise SyncError('bad_request',400,'Choose one saved entry to add.')
  return ids
 # Additive, sealed phone routes for the owner-approved "add forgotten entry" flow.
 # The phone owns no group metadata: Windows validates, previews and writes everything.
 def _shared_bill_list(self,b):
  lid=self._sb_ledger(b)
  with self.connect() as c:
   if not store.get_ledger(c,lid):raise SyncError('not_found',404)
   return {'groups':purchase_groups.list_active_for_register(c,lid)}
 def _shared_bill_entry(self,b):
  eid=str(b.get('expense_id') or '').strip()
  if not eid or len(eid)>80:raise SyncError('bad_request',400)
  with self.connect() as c:
   row=store.get_expense(c,eid)
   if not row:raise SyncError('not_found',404)
   gid=purchase_groups.for_expense(c,eid)
   return {'ledger_id':row['ledger_id'],'group':purchase_groups.summary(c,gid) if gid else None}
 def _shared_bill_preview(self,b):
  lid=self._sb_ledger(b);ids=self._sb_ids(b);gid=str(b.get('group_id') or '')
  with self.connect() as c:
   try:return {'preview':purchase_groups.preview_add(c,gid,lid,ids)}
   except store.Invalid as e:raise SyncError('invalid',400,str(e))
 def _shared_bill_add(self,dev,b):
  oid=str(b.get('op_id') or '')
  if not re.fullmatch(r'[0-9a-f]{32}',oid):raise SyncError('bad_request',400,'Bad operation id.')
  lid=self._sb_ledger(b);ids=self._sb_ids(b);gid=str(b.get('group_id') or '')
  with self.lock:
   c=self.connect()
   try:
    ensure(c);c.execute('BEGIN IMMEDIATE')
    done=c.execute('SELECT result,device_id,kind FROM sync_ops WHERE op_id=?',(oid,)).fetchone()
    if done:
     c.rollback()
     if done['device_id']!=dev['id']:raise SyncError('wrong_device',403,'Operation belongs to another device.')
     if done['kind']!='shared_bill_add':raise SyncError('bad_request',400,'That operation id belongs to a different operation.')
     r=json.loads(done['result'])
     asked=r.get('request') or {'group_id':r.get('group',{}).get('id'),'ledger_id':r.get('group',{}).get('ledger_id'),'expense_ids':r.get('added')}
     if asked!={'group_id':gid,'ledger_id':lid,'expense_ids':ids}:
      raise SyncError('bad_request',400,'That operation id belongs to a different bill or entry.')
     r['replayed']=True;return r
    try:r=purchase_groups.add_existing_member(c,gid,{'ledger_id':lid,'expense_ids':ids},'phone')
    except store.Invalid as e:c.rollback();raise SyncError('invalid',400,str(e))
    r['request']={'group_id':gid,'ledger_id':lid,'expense_ids':ids}
    c.execute('INSERT INTO sync_ops(op_id,device_id,kind,entity_id,result,at) VALUES (?,?,?,?,?,?)',
      (oid,dev['id'],'shared_bill_add',r['group']['id'],json.dumps(r),store.now()))
    c.commit();return r
   except Exception:
    try:c.rollback()
    except Exception:pass
    raise
   finally:c.close()
 def _files_list(self,b):
  lid=str(b.get('ledger_id') or '')
  eid=str(b.get('expense_id') or '')
  with self.connect() as c:
   if not store.get_ledger(c,lid):raise SyncError('not_found',404)
   if eid:
    expense=store.get_expense(c,eid)
    if not expense or expense['ledger_id']!=lid:raise SyncError('not_found',404)
    rows=attachments.list_for(c,eid)
   else:
    rows=[dict(r) for r in c.execute("""SELECT a.*,d.title,d.kind FROM project_documents d JOIN attachments a ON a.id=d.attachment_id
      WHERE d.ledger_id=? AND d.deleted_at IS NULL AND a.deleted_at IS NULL ORDER BY d.created_at DESC,d.id LIMIT 200""",(lid,))]
   return {'items':[{k:r[k] for k in ('id','name','mime','size','sha256','title','kind') if k in r} for r in rows]}
 def _file_chunk(self,b,chunk_size=CHUNK_MAX):
  lid=str(b.get('ledger_id') or '')
  aid=str(b.get('id') or '')
  index=b.get('index')
  if type(index) is not int or index<0:raise SyncError('bad_request')
  with self.connect() as c:
   a=c.execute("""SELECT a.* FROM attachments a WHERE a.id=? AND a.deleted_at IS NULL AND (
    EXISTS(SELECT 1 FROM expenses e WHERE e.id=a.expense_id AND e.ledger_id=?) OR
    EXISTS(SELECT 1 FROM project_documents d WHERE d.attachment_id=a.id AND d.ledger_id=? AND d.deleted_at IS NULL))""",(aid,lid,lid)).fetchone()
   if not a:raise SyncError('not_found',404)
   path=attachments.file_path(a['sha256'],a['ext'])
   size=a['size']
   if size<=0 or size>attachments.MAX_BYTES or index*chunk_size>=size:raise SyncError('bad_request')
   try:
    with path.open('rb') as f:
     f.seek(index*chunk_size)
     data=f.read(min(chunk_size,size-index*chunk_size))
   except OSError:raise SyncError('not_found',404)
   if len(data)!=min(chunk_size,size-index*chunk_size):raise SyncError('not_found',404)
   return {'index':index,'total':-(-size//chunk_size),'size':size,'data':b64e(data)}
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
  return {'server_id':self.server_id(),'db_id':db_id,'epoch':self.epoch(),'protocol':PROTOCOL,'min_protocol':MIN_PROTOCOL,'rate_basis':True,'note':True,'receipts_any_entry':True,'phone_attention':True,'app_version':self.version,'time':store.now()}
 def _pull(self,dev,b):
  known=b.get('ledgers') or {};want=b.get('reserve') or {};ask=[str(x) for x in (b.get('check') or [])][:2000]
  out=self._hello();out.update(ledgers=[],changed={},vouchers={},gone={})
  with self.connect() as c:
   ensure(c);c.execute('BEGIN IMMEDIATE')
   attachment_counts=attachments.counts(c) if attachments.has_table(c) else {}
   for led in [dict(r) for r in c.execute('SELECT * FROM ledgers ORDER BY created_at,id')]:
    rows=ledger_rows(c,led['id'],attachment_counts)
    if b.get('rate_basis') is not True:
     rows=[{**x,'rate':None} if x['rate_basis'] is not None else x for x in rows]
    h=ledger_hash(led,rows)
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
    elif c.execute("SELECT 1 FROM history h WHERE h.entity='ledger' AND h.action='delete' AND instr(h.before,?)>0",('"'+eid+'"',)).fetchone() and re.fullmatch(r'[0-9a-f]{32}',eid):out['gone'][eid]='deleted'
    else:out['gone'][eid]='unknown'
   out['categories']={'plot':category_tree(c,'plot'),'general':category_tree(c,'general')}
   out['fixed_categories']=bool(store.get_prefs(c)['entry'].get('fixed_categories'))
   out['suggestions']=[{k:s.get(k) for k in('description','category','subcategory','rate','unit')} for s in store.suggestions(c,None,300)]
  return out
 def _source(self,dev):return 'phone:'+dev['id'][:8]
 def _push(self,dev,b):
  ops=b.get('ops') or []
  if not isinstance(ops,list):raise SyncError('bad_request')
  if len(ops)>MAX_OPS:raise SyncError('too_many')
  with self.lock:
   current=self.device(dev['id'])
   if not current or current.get('revoked_at') or current.get('key')!=dev.get('key'):
    raise SyncError('revoked',403)
   return {'results':self._apply_batch(current,ops,direct=True) if ops else []}

 def _apply(self,dev,op,direct=False):
  return self._apply_batch(dev,[op],direct)[0]

 def _apply_batch(self,dev,ops,direct):
  # The rows and operation confirmations commit together. Recovery runs once
  # after the batch commits, before the caller sends the confirmed results.
  c=self.connect()
  try:
   ensure(c);c.execute('BEGIN IMMEDIATE')
   results=[self._apply_operation(c,dev,op,direct) for op in ops]
   if any(r['status'] in ('ok','conflict') and not r.get('replayed') for r in results):
    c.commit()
   else:c.rollback()
   return results
  except Exception:
   c.rollback();raise
  finally:c.close()

 def _apply_operation(self,c,dev,op,direct):
  if not isinstance(op,dict):return {'op_id':'','status':'failed','error':'Bad operation.'}
  oid=str(op.get('op_id') or '');kind=str(op.get('kind') or '')
  if not re.fullmatch(r'[0-9a-f]{32}',oid):return {'op_id':oid,'status':'failed','error':'Bad operation id.'}
  done=c.execute('SELECT result,device_id FROM sync_ops WHERE op_id=?',(oid,)).fetchone()
  if done:
   if done['device_id']!=dev['id']:return {'op_id':oid,'status':'failed','error':'Operation belongs to another device.'}
   r=json.loads(done[0]);r['replayed']=True;return r
  c.execute('SAVEPOINT sync_operation')
  try:
   if kind=='create':res=self._create(c,dev,op.get('expense') or {})
   elif kind=='edit' or (direct and kind=='edit_register'):res=self._edit(c,dev,op)
   elif kind=='assign_voucher':res=self._assign(c,dev,op)
   else:res={'status':'failed','error':'Unknown operation.'}
  except store.Invalid as e:res={'status':'failed','error':str(e)}
  res['op_id']=oid
  if res['status'] in ('ok','conflict'):
   # A conflict is final for this operation ID. Validation failures may be retried.
   c.execute('INSERT INTO sync_ops(op_id,device_id,kind,entity_id,result,at) VALUES (?,?,?,?,?,?)',
    (oid,dev['id'],kind,res.get('id'),json.dumps(res),store.now()))
  else:c.execute('ROLLBACK TO sync_operation')
  c.execute('RELEASE sync_operation')
  return res

 def _create(self,c,dev,x):
  eid=str(x.get('id') or '')
  if not re.fullmatch(r'[0-9a-f]{32}',eid):raise store.Invalid('Bad entry id.')
  clean=store.clean_expense(x)
  led=store.get_ledger(c,clean['ledger_id'])
  if not led:return {'status':'conflict','id':eid,'error':'This register no longer exists on the computer.','reason':'register_missing'}
  cur=store.get_expense(c,eid)
  if cur:
   def near(a,b):return (a is None and b is None) or (a is not None and b is not None and abs(float(a)-float(b))<1e-9)
   # Every field the phone sent is compared: a retry with changed category, unit,
   # rate or note is a conflict, never a silent "already saved".
   same=(cur['ledger_id']==clean['ledger_id']
         and all(str(cur.get(k) or '')==str(clean.get(k) or '') for k in ('date','voucher','description','amount','direction','unit','note'))
         and str(cur.get('category') or '').strip().casefold()==str(clean.get('category') or '').strip().casefold()
         and str(cur.get('subcategory') or '').strip().casefold()==str(clean.get('subcategory') or '').strip().casefold()
         and abs(float(cur.get('qty') or 1)-clean['qty'])<1e-9
         and near(cur.get('rate'),clean.get('rate'))
         and cur.get('rate_basis')==store.clean_rate_basis(x.get('rate_basis')))
   if same:return {'status':'ok','id':eid,'already':True}
   return {'status':'conflict','id':eid,'error':'An entry with this identity already exists on the computer with different details.','reason':'exists_different'}
  if c.execute("SELECT 1 FROM history WHERE entity='expense' AND entity_id=? AND action='delete'",(eid,)).fetchone():
   return {'status':'conflict','id':eid,'error':'This entry was deleted on the computer.','reason':'deleted_on_pc'}
  batch=str(x.get('group') or '')
  batch=('phone-'+batch[:24]) if re.fullmatch(r'[0-9a-f]{8,32}',batch) else None
  created=str(x.get('created_at') or '')
  try:
   if len(created)<19:raise ValueError
   created=datetime.datetime.fromisoformat(created).isoformat()
  except Exception:created=None
  store.add_expense(c,{**x,'ledger_id':clean['ledger_id']},self._source(dev),batch=batch,eid=eid,created_at=created)
  if clean['voucher']:mark_used(c,clean['ledger_id'],dev['id'],clean['voucher'])
  return {'status':'ok','id':eid}
 def _edit(self,c,dev,op):
  eid=str(op.get('id') or '')
  owner=c.execute("SELECT 1 FROM sync_ops WHERE entity_id=? AND device_id=? AND kind='create' AND json_extract(result,'$.status')='ok' AND coalesce(json_extract(result,'$.already'),0)=0",(eid,dev['id'])).fetchone()
  if not owner and not (op.get('kind')=='edit_register' and dev.get('edit_register_entries') is True):
   raise store.Invalid('Allow register editing for this phone in Windows Phone Access first.')
  current=store.get_expense(c,eid)
  fields=('date','voucher','description','category','subcategory','qty','rate','unit','amount','direction','created_at','updated_at','note')
  if op.get('epoch')!=self.epoch():
   return {'status':'conflict','id':eid,'reason':'restored_on_pc','error':'Windows restored a backup. Review the latest entry before trying again.'}
  baseline=op.get('baseline')
  revision=c.execute("SELECT coalesce(max(id),0) FROM history WHERE entity='expense' AND entity_id=?",(eid,)).fetchone()[0]
  if type(op.get('revision')) is not int or op['revision']!=revision:
   return {'status':'conflict','id':eid,'reason':'changed_on_pc','error':'This entry changed on Windows. Review the latest entry before trying again.'}
  if not current or not isinstance(baseline,dict):
   return {'status':'conflict','id':eid,'reason':'changed_on_pc','error':'This entry changed on Windows. Review the latest entry before trying again.'}
  # Phones that predate notes omit the key entirely; treat that as "leave the note alone".
  checks=fields if 'note' in baseline else tuple(k for k in fields if k!='note')
  if any(k not in baseline or baseline[k]!=current.get(k) for k in checks):
   return {'status':'conflict','id':eid,'reason':'changed_on_pc','error':'This entry changed on Windows. Review the latest entry before trying again.'}
  patch=op.get('patch')
  if not isinstance(patch,dict) or not patch or not patch.keys()<=(set(fields)|{'rate_basis'})-{'voucher','created_at','updated_at'}:
   raise store.Invalid('An edit cannot change the voucher, register or creation time.')
  if current.get('rate_basis') is not None and 'rate_basis' not in patch:
   raise store.Invalid('Update the phone app before editing an entry with a rate basis.')
  candidate={**current,**patch}
  if op.get('kind')=='edit_register' and any(candidate[k]!=current.get(k) for k in ('qty','rate','rate_basis','amount')):
   basis=store.clean_rate_basis(candidate['rate_basis'])
   if basis is not None:
    from fractions import Fraction
    normalized=store.clean_expense(candidate)
    if normalized['rate'] is None:raise store.Invalid('Enter the quoted rate.')
    gross=Fraction(str(normalized['qty']))*Fraction(str(normalized['rate']))/basis
    expected=int(gross+Fraction(1,2))
    actual=(current.get('discount') or {}).get('gross',normalized['amount'])
    if actual!=expected:raise store.Invalid('Amount must match quantity × quoted rate ÷ rate basis.')
  store.update_expense(c,eid,candidate,self._source(dev))
  return {'status':'ok','id':eid}

 def _assign(self,c,dev,op):
  """Fill in a voucher number on an entry that was saved without one (provisional)."""
  eid=str(op.get('id') or '');v=str(op.get('voucher') or '').strip()[:60]
  cur=store.get_expense(c,eid)
  if not cur:return {'status':'conflict','id':eid,'error':'This entry no longer exists on the computer.','reason':'missing'}
  if not c.execute("SELECT 1 FROM sync_ops WHERE device_id=? AND entity_id=? AND kind='create' AND json_extract(result,'$.status')='ok' AND coalesce(json_extract(result,'$.already'),0)=0",(dev['id'],eid)).fetchone():
   raise store.Invalid('Only the phone that recorded this entry can assign its voucher.')
  if not v:raise store.Invalid('Enter a voucher number.')
  if (cur.get('voucher') or '')==v:return {'status':'ok','id':eid,'already':True}
  if cur.get('voucher'):return {'status':'conflict','id':eid,'error':f"The computer already has voucher {cur['voucher']} on this entry.",'reason':'voucher_set'}
  store.update_expense(c,eid,{**cur,'voucher':v},self._source(dev))
  mark_used(c,cur['ledger_id'],dev['id'],v)
  return {'status':'ok','id':eid}
 # ---- receipts: chunked, verified, idempotent by attachment id
 def _blob(self,dev,b,spool=None):
  with self.lock:
   return self._receive_blob(dev,b,spool)

 def _receive_blob(self,dev,b,spool):
  aid=str(b.get('att_id') or '');sha=str(b.get('sha256') or '');eid=str(b.get('expense_id') or '')
  if not re.fullmatch(r'[0-9a-f]{32}',aid) or not attachments.SHA_RE.match(sha):raise SyncError('bad_request')
  size=self._as_int(b.get('size'));idx=self._as_int(b.get('index'));total=self._as_int(b.get('total'))
  if size<=0 or size>attachments.MAX_BYTES:return {'status':'failed','att_id':aid,'error':f'This file is too large. The limit is {attachments.MAX_BYTES//1048576} MB.'}
  if total<1 or total>200 or idx<0 or idx>=total:raise SyncError('bad_request')
  with self.connect() as c:
   ensure(c)   # receipt ownership is read from sync_ops, absent on a never-synced database
   a=c.execute('SELECT * FROM attachments WHERE id=?',(aid,)).fetchone()
   if a:
    if a['sha256']==sha and a['expense_id']==eid:
     original=attachments.file_path(sha,a['ext'])
     if not a['deleted_at'] and original.is_file() and original.stat().st_size==size and attachments.sha256_file(original)==sha:
      self._clear_blob_staging(dev,aid)
      return {'status':'ok','att_id':aid,'sha256':sha,'already':True}
     return {'status':'conflict','att_id':aid,'error':'The existing receipt was removed or its original file is damaged.'}
    return {'status':'conflict','att_id':aid,'error':'A different receipt already uses this identity.'}
   if not store.get_expense(c,eid):return {'status':'conflict','att_id':aid,'error':'The entry for this receipt is not on the computer.','reason':'expense_missing'}
   # 2.8.16 (owner, 2026-12-10): a paired phone may add a receipt to any entry on the computer, also one made on the
   # computer. It only adds a file: the entry itself is not changed, nothing is replaced or removed, and the
   # attachment records which phone sent it (self._source). Before 2.8.16 only the phone's own entries were allowed.
  root=spool or self.work.parent/'Direct Receipt Staging'
  d=root/dev['id']/aid
  metadata={'sha256':sha,'expense_id':eid,'size':size,'total':total}
  manifest=d/'transfer.json'
  try:prior=json.loads(manifest.read_bytes()) if manifest.is_file() else metadata
  except (ValueError,OSError):prior=None
  if prior!=metadata:
   return {'status':'conflict','att_id':aid,'error':'Receipt transfer details changed during upload.'}
  data=b64d(b.get('data'))
  if len(data)>CHUNK_MAX:raise SyncError('bad_request')
  part=d/f'{idx:04d}';tmp=d/f'{idx:04d}.tmp'
  existing=part.stat().st_size if part.is_file() else 0
  used=sum(p.stat().st_size for p in d.glob('[0-9][0-9][0-9][0-9]'))
  if used-existing+len(data)>size:raise SyncError('bad_request')
  if shutil.disk_usage(self.work.parent).free<2*size+50_000_000:
   return {'status':'failed','att_id':aid,'error':'Not enough Windows disk space. Pending receipt data was retained.','reason':'disk_space','retry':True}
  d.mkdir(parents=True,exist_ok=True)
  if not manifest.exists():
   pending=manifest.with_suffix('.tmp')
   pending.write_text(json.dumps(metadata),encoding='utf-8')
   os.replace(pending,manifest)
  with tmp.open('wb') as f:
   f.write(data);f.flush();os.fsync(f.fileno())
  os.replace(tmp,part)
  have=[(d/f'{i:04d}').is_file() for i in range(total)]
  if not all(have):return {'status':'partial','att_id':aid,'missing':[i for i,h in enumerate(have) if not h]}
  whole=d/('upload'+Path(str(b.get('name') or 'receipt.jpg')).suffix.lower()[:8])
  with open(whole,'wb') as f:
   for i in range(total):f.write((d/f'{i:04d}').read_bytes())
  try:
   if whole.stat().st_size!=size or attachments.sha256_file(whole)!=sha:
    shutil.rmtree(d,ignore_errors=True)
    return {'status':'failed','att_id':aid,'error':'The receipt did not arrive intact. It will be sent again.','reason':'hash_mismatch','retry':True}
   try:info=attachments.validate(whole,str(b.get('name') or ''))
   except Exception as e:return {'status':'conflict','att_id':aid,'error':str(e),'reason':'rejected'}
   with self.connect() as c:
    c.execute('BEGIN IMMEDIATE')
    if c.execute('SELECT 1 FROM attachments WHERE id=?',(aid,)).fetchone():return {'status':'ok','att_id':aid,'sha256':sha,'already':True}
    try:a=attachments.add(c,eid,whole,str(b.get('name') or 'receipt'),self._source(dev),info=info,aid=aid)
    except store.Invalid as e:
     # A per-file refusal (for example the entry already has 30 attachments) is
     # this receipt's result, not a reason to abort the whole sync.
     self._clear_blob_staging(dev,aid)
     return {'status':'conflict','att_id':aid,'error':str(e),'reason':'rejected'}
   stored=attachments.sha256_file(attachments.file_path(a['sha256'],info['ext']))
   if stored!=sha:raise SyncError('bad_request')
   self._clear_blob_staging(dev,aid)
   return {'status':'ok','att_id':aid,'sha256':stored,'size':a['size']}
  finally:whole.unlink(missing_ok=True)

 def _clear_blob_staging(self,dev,aid):
  # Only an active, hash-verified committed receipt allows both staging copies to be removed.
  for name in ('Direct Receipt Staging','Relay Receipt Staging'):
   shutil.rmtree(self.work.parent/name/dev['id']/aid,ignore_errors=True)
