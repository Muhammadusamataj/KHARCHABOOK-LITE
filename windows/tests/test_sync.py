"""Android companion sync: sealed transport, pairing, idempotent writes, register pull,
voucher reservation, verified receipts, restore handling. Disposable data only."""
import sys,os,io,json,base64,hashlib,unittest,uuid,sqlite3,time,socket,threading
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env,add,lan_request
from test_v23 import jpeg,pdf
from PIL import Image

b64=lambda b:base64.b64encode(b).decode()
uid=lambda:uuid.uuid4().hex

class Phone:
 """A minimal simulated Android app speaking the real wire protocol over HTTP."""
 def __init__(self,env,name='Test phone'):
  self.e=env;self.id=uid();self.key=os.urandom(32);self.ctr=0;self.name=name;self.last_env=None
 def pair(self,pair_key=None):
  k=base64.b64decode(pair_key or self.e.app.SYNC.pair_start()['key']);n=os.urandom(12)
  body=json.dumps({'device_id':self.id,'name':self.name,'key':b64(self.key),'protocol':1,'app_version':'1.0.0'}).encode()
  env={'v':1,'pair':1,'n':b64(n),'c':b64(AESGCM(k).encrypt(n,body,b'kbsync1|pair'))}
  st,r,_=self.e.post('/api/sync',env)
  if st==200:r=json.loads(AESGCM(k).decrypt(base64.b64decode(r['n']),base64.b64decode(r['c']),b'kbsync1|pairres|'+env['n'].encode()))
  return st,r
 def seal(self,route,body,protocol=1):
  self.ctr+=1;n=os.urandom(12)
  pt=json.dumps({'ctr':self.ctr,'protocol':protocol,'route':route,'body':body}).encode()
  return {'v':1,'d':self.id,'n':b64(n),'c':b64(AESGCM(self.key).encrypt(n,pt,b'kbsync1|req|'+self.id.encode()))}
 def send(self,env):
  self.last_env=env;st,r,_=self.e.post('/api/sync',env)
  if st==200 and 'c' in r:r=json.loads(AESGCM(self.key).decrypt(base64.b64decode(r['n']),base64.b64decode(r['c']),b'kbsync1|res|'+self.id.encode()+b'|'+env['n'].encode()))
  return st,r
 def call(self,route,body=None,**k):return self.send(self.seal(route,body or {},**k))
 def create(self,lid,desc,amount,**kw):
  return {'op_id':uid(),'kind':'create','expense':{'id':uid(),'ledger_id':lid,'date':'2026-11-05','description':desc,'amount':amount,**kw}}
 def push(self,ops):
  st,r=self.call('push',{'ops':ops});assert st==200 and 'results' in r,(st,r);return r['results']
 def upload(self,eid,data,name='bill.jpg',chunk=1000,aid=None,order=None,corrupt=None):
  aid=aid or uid();sha=hashlib.sha256(data).hexdigest();parts=[data[i:i+chunk] for i in range(0,len(data),chunk)];last=None
  for i in (order or range(len(parts))):
   d=parts[i] if corrupt!=i else bytes(len(parts[i]))
   st,last=self.call('blob',{'att_id':aid,'expense_id':eid,'sha256':sha,'size':len(data),'name':name,'index':i,'total':len(parts),'data':b64(d)});assert st==200,last
  return aid,last

class Sync(unittest.TestCase):
 def setUp(self):
  sys.modules.pop('sync',None)
  self.e=Env('sync');self.app=self.e.app
  self.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
  self.plot=self.e.post('/api/ledgers',{'name':'Plot 883','type':'plot','opening':100000})[1]['id']
  self.home=self.e.post('/api/ledgers',{'name':'Home','type':'general','opening':0})[1]['id']
  self.p=Phone(self.e);st,r=self.p.pair();self.assertEqual(st,200,r);self.server=r
 def tearDown(self):self.e.close()
 def db(self,sql,args=()):
  with sqlite3.connect(self.e.home/'kharchabook.sqlite3') as c:return c.execute(sql,args).fetchall()
 def ledger(self,lid):return self.e.get('/api/ledger/'+lid)[1]

 def test_created_time_survives_sync_edit_and_invalid_values_stay_unknown(self):
  created='2026-11-12T09:30:00+05:00'
  first=self.p.create(self.plot,'Android timestamp',25000,created_at=created)
  unknown=self.p.create(self.plot,'Android unknown timestamp',2500,created_at='2026-11-12')
  self.assertEqual([r['status'] for r in self.p.push([first,unknown])],['ok','ok'])
  known_id=first['expense']['id'];unknown_id=unknown['expense']['id']
  self.assertEqual(self.db('SELECT created_at FROM expenses WHERE id=?',(known_id,)),[(created,)])
  self.assertEqual(self.db('SELECT created_at FROM expenses WHERE id=?',(unknown_id,)),[(None,)])
  updated={**first['expense'],'description':'Edited after Android sync'}
  self.assertEqual(self.e.req('PUT','/api/expense/'+known_id,updated)[0],200)
  row=next(r for r in self.ledger(self.plot)['items'] if r['id']==known_id)
  self.assertEqual((row['created_at'],row['date']),(created,'2026-11-05'))
  self.assertIsNotNone(row['updated_at'])

 def test_entry_note_travels_with_sync_and_can_be_edited(self):
  self.assertIn('note',self.app.sync.ROW_FIELDS)
  self.assertIs(self.p.call('hello')[1]['note'],True)
  op=self.p.create(self.home,'Phone note',500,note='Phone private memo')
  self.assertEqual(self.p.push([op])[0]['status'],'ok')
  desktop=add(self.e,self.plot,'Windows note',900,note='Windows private memo')
  status,pulled=self.p.call('pull',{'ledgers':{}})
  self.assertEqual(status,200,pulled)
  self.assertEqual(pulled['changed'][self.home][0]['note'],'Phone private memo')
  self.assertEqual(pulled['changed'][self.plot][0]['note'],'Windows private memo')
  with self.e.app.connection() as c:
   baseline=self.app.sync.ledger_rows(c,self.home)[0]
  edit={'op_id':uid(),'kind':'edit','id':op['expense']['id'],'revision':baseline['revision'],
        'epoch':self.app.SYNC.epoch(),'baseline':baseline,'patch':{'note':'Edited on phone'}}
  self.assertEqual(self.p.push([edit])[0]['status'],'ok')
  row=next(x for x in self.ledger(self.home)['items'] if x['id']==op['expense']['id'])
  self.assertEqual(row['note'],'Edited on phone')
  self.assertEqual(next(x for x in self.ledger(self.plot)['items'] if x['id']==desktop)['note'],'Windows private memo')

 def test_paid_to_from_windows_reaches_the_phone_read_only(self):
  # 2026-11-26 audit: Paid to typed on the PC never showed on the phone.
  with_name=add(self.e,self.plot,'Cement 10 bags',12500,supplier={'name':'Ali Traders'})
  without=add(self.e,self.plot,'Sand trolley',8000)
  status,pulled=self.p.call('pull',{'ledgers':{}})
  self.assertEqual(status,200,pulled)
  rows={x['id']:x for x in pulled['changed'][self.plot]}
  self.assertEqual((rows[with_name]['paid_to'],rows[without]['paid_to']),('Ali Traders',''))
  with self.e.app.connection() as c:
   led=dict(c.execute('SELECT * FROM ledgers WHERE id=?',(self.plot,)).fetchone());r=self.app.sync.ledger_rows(c,self.plot)
  plain=[{k:v for k,v in x.items() if k!='paid_to'} for x in r if not x['paid_to']]
  self.assertEqual(self.app.sync.ledger_hash(led,[x for x in r if not x['paid_to']]),self.app.sync.ledger_hash(led,plain),
                   'rows without Paid to keep the same fingerprint, so phones do not refresh everything')
  baseline=next(x for x in r if x['id']==with_name)
  self.assertEqual(self.e.post('/api/lan/sync/register-edit',{'id':self.p.id,'allowed':True})[0],200)
  edit={'op_id':uid(),'kind':'edit_register','id':with_name,'revision':baseline['revision'],'epoch':self.app.SYNC.epoch(),'baseline':baseline,'patch':{'note':'checked'}}
  res=self.p.push([edit])[0]
  self.assertEqual(res['status'],'ok',res)
  row=next(x for x in self.ledger(self.plot)['items'] if x['id']==with_name)
  self.assertEqual((row['note'],row['supplier']['name']),('checked','Ali Traders'),'a phone edit keeps the Paid to typed on the PC')

 def test_old_phone_edit_without_note_field_keeps_existing_note(self):
  op=self.p.create(self.home,'Old phone',300,note='Keep this note')
  self.assertEqual(self.p.push([op])[0]['status'],'ok')
  with self.e.app.connection() as c:
   baseline=self.app.sync.ledger_rows(c,self.home)[0]
  legacy={k:v for k,v in baseline.items() if k!='note'}
  edit={'op_id':uid(),'kind':'edit','id':op['expense']['id'],'revision':legacy['revision'],
        'epoch':self.app.SYNC.epoch(),'baseline':legacy,'patch':{'description':'Edited by old phone'}}
  self.assertEqual(self.p.push([edit])[0]['status'],'ok')
  row=next(x for x in self.ledger(self.home)['items'] if x['id']==op['expense']['id'])
  self.assertEqual((row['description'],row['note']),('Edited by old phone','Keep this note'))

 # ---- transport and access
 def test_pairing_key_is_single_use_and_wrong_key_is_refused(self):
  k=self.app.SYNC.pair_start()['key']
  self.assertEqual(Phone(self.e).pair(b64(os.urandom(32)))[0],401)
  self.assertEqual(Phone(self.e).pair(k)[0],200)
  self.assertEqual(Phone(self.e).pair(k)[0],403,'the same QR key cannot pair a second phone')
 def test_pairing_expires_and_closes_after_repeated_failures(self):
  k=self.app.SYNC.pair_start()['key'];self.app.SYNC.pairing['expires']=time.time()-1
  self.assertEqual(Phone(self.e).pair(k)[0],403)
  k=self.app.SYNC.pair_start()['key']
  for _ in range(5):self.assertEqual(Phone(self.e).pair(b64(os.urandom(32)))[0],401)
  self.assertEqual(Phone(self.e).pair(k)[0],403)
 def test_a_twenty_first_phone_is_refused_instead_of_silently_dropping_the_oldest(self):
  first=self.p.id
  while len(self.app.SYNC.devices())<20:self.assertEqual(Phone(self.e).pair()[0],200)
  st,reply=Phone(self.e).pair()
  self.assertEqual((st,reply.get('error')),(429,'device_limit'))
  self.assertEqual(len(self.app.SYNC.devices()),20)
  self.assertIn(first,{d['id'] for d in self.app.SYNC.devices()},'the oldest pairing is kept, not dropped')
 def test_pin_discovery_is_scoped_to_an_open_session_and_offers_are_limited(self):
  s=self.app.SYNC
  session=s.pair_start()['id']
  with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as receiver, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as client:
   receiver.bind(('127.0.0.1',0));receiver.settimeout(.1);client.settimeout(.2)
   target=receiver.getsockname()
   worker=threading.Thread(target=self.app.listen_for_pairing,args=(receiver,self.e.port),daemon=True)
   worker.start()
   def discover():
    client.sendto(self.app.PIN_DISCOVERY_QUERY,target)
    return client.recvfrom(64)[0]
   with self.assertRaises(socket.timeout):discover()
   self.assertRegex(s.pin_start(session)['code'],r'^\d{6}$')
   self.assertEqual(discover(),f'KBPIN1:{self.e.port}'.encode())
   for _ in range(self.app.sync.PIN_ATTEMPTS):
    st,offer,_=self.e.post('/api/sync',{'v':1,'pin':'offer','commit':b64(os.urandom(32))})
    self.assertEqual(st,200)
    self.assertNotIn('code',offer);self.assertNotIn('match',offer)
    self.assertEqual(self.e.post('/api/sync',{'v':1,'pin':'reveal','id':offer['id'],'public':b64(os.urandom(65))})[0],403)
    s.pairing['pin']['request']['until']=0
   self.assertEqual(self.e.post('/api/sync',{'v':1,'pin':'offer','commit':b64(os.urandom(32))})[0],429)
   self.assertEqual(s.pin_status(session)['state'],'locked')
   with self.assertRaises(socket.timeout):discover()
  worker.join(1)
 def _pin_phone(self):
  """Phone side of PIN pairing up to the shared key: offer, reveal. Returns (session, offer, PIN-derived key)."""
  from cryptography.hazmat.primitives.asymmetric import ec
  from cryptography.hazmat.primitives import hashes,serialization
  from cryptography.hazmat.primitives.kdf.hkdf import HKDF
  s=self.app.SYNC;session=s.pair_start()['id'];code=s.pin_start(session)['code']
  private=ec.generate_private_key(ec.SECP256R1())
  phone=private.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
  st,offer,_=self.e.post('/api/sync',{'v':1,'pin':'offer','commit':b64(hashlib.sha256(phone).digest())});self.assertEqual(st,200,offer)
  pc=base64.b64decode(offer['public'])
  shared=private.exchange(ec.ECDH(),ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),pc))
  material=HKDF(algorithm=hashes.SHA256(),length=36,salt=code.encode(),info=b'kb-pin-v1|'+offer['id'].encode()+offer['server_id'].encode()+phone+pc).derive(shared)
  self.assertEqual(self.e.post('/api/sync',{'v':1,'pin':'reveal','id':offer['id'],'public':b64(phone)})[1],{'waiting':True})
  return session,offer,material[:32]
 def _pin_finish_env(self,key,device=None):
  n=os.urandom(12);body=json.dumps({'device_id':device or uid(),'name':'PIN phone','key':b64(os.urandom(32)),'protocol':1,'app_version':'1.0.18'}).encode()
  return {'n':b64(n),'c':b64(AESGCM(key).encrypt(n,body,b'kbsync1|pair'))}
 def test_pin_pairing_proves_the_pin_before_the_phone_sends_its_key(self):
  # Audit H1: the phone commits to SHA-256 of its sealed request; Windows answers with an HMAC only a PIN holder can make.
  import hmac
  s=self.app.SYNC;session,offer,key=self._pin_phone()
  self.assertEqual(offer.get('confirm'),1)
  env=self._pin_finish_env(key);commit=b64(hashlib.sha256((env['n']+'|'+env['c']).encode()).digest())
  self.assertEqual(self.e.post('/api/sync',{'v':1,'pin':'confirm','id':offer['id'],'commit':commit})[1],{'waiting':True})
  status=s.pin_status(session);self.assertEqual(status['state'],'confirm');s.pin_decide(status['id'],True)
  st,r,_=self.e.post('/api/sync',{'v':1,'pin':'confirm','id':offer['id'],'commit':commit});self.assertEqual(st,200,r)
  self.assertEqual(r['proof'],b64(hmac.new(key,b'kb-pin-v1|pc-confirm|'+offer['id'].encode()+b'|'+commit.encode(),hashlib.sha256).digest()))
  st,r,_=self.e.post('/api/sync',{'v':1,'pin':'finish','id':offer['id'],**env});self.assertEqual(st,200,r)
  self.assertEqual(json.loads(AESGCM(key).decrypt(base64.b64decode(r['n']),base64.b64decode(r['c']),b'kbsync1|pairres|'+env['n'].encode()))['server_id'],s.server_id())
 def test_pin_commitment_cannot_be_swapped_and_old_phones_still_pair(self):
  s=self.app.SYNC;session,offer,key=self._pin_phone()
  first=self._pin_finish_env(key);commit=b64(hashlib.sha256((first['n']+'|'+first['c']).encode()).digest())
  self.assertEqual(self.e.post('/api/sync',{'v':1,'pin':'confirm','id':offer['id'],'commit':commit})[1],{'waiting':True})
  status=s.pin_status(session);s.pin_decide(status['id'],True)
  other=self._pin_finish_env(key)       # a request made after seeing the proof does not match the commitment
  self.assertEqual(self.e.post('/api/sync',{'v':1,'pin':'finish','id':offer['id'],**other})[0],403)
  self.assertEqual(s.pin_status(session)['state'],'locked')
  self.assertEqual(self.e.post('/api/sync',{'v':1,'pin':'offer','commit':b64(os.urandom(32))})[0],429)
  # An Android 1.0.17 phone finishes without the confirm step and still pairs after approval on Windows.
  session,offer,key=self._pin_phone()
  env=self._pin_finish_env(key,device='ab'*16)
  self.assertEqual(self.e.post('/api/sync',{'v':1,'pin':'finish','id':offer['id'],**env})[1],{'waiting':True})
  status=s.pin_status(session);s.pin_decide(status['id'],True)
  st,r,_=self.e.post('/api/sync',{'v':1,'pin':'finish','id':offer['id'],**env});self.assertEqual(st,200,r)
  self.assertTrue(s.device('ab'*16))
 def test_pin_expires_and_desktop_actions_are_local_only(self):
  remote=self.app.ThreadingHTTPServer(('127.0.0.2',self.e.port),self.app.Handler)
  remote.remote=True;remote.lan_ip='127.0.0.2';remote.daemon_threads=True
  threading.Thread(target=remote.serve_forever,daemon=True).start()
  self.app.LAN_SERVER.update(srv=remote,ip=remote.lan_ip,port=self.e.port)
  st,session,_=self.e.post('/api/lan/sync/pair')
  self.assertEqual(st,200,session)
  prefix,encoded=session['qr'].split(',',1)
  self.assertEqual(prefix,'data:image/png;base64')
  with Image.open(io.BytesIO(base64.b64decode(encoded))) as qr:
   gray=qr.convert('L')
   self.assertEqual(qr.width,qr.height)
   self.assertEqual(set(gray.tobytes()),{0,255})
   self.assertEqual(gray.point(lambda p:255-p).getbbox(),(32,32,qr.width-32,qr.height-32))
   self.assertEqual(gray.crop((32,32,32+56,40)).getextrema(),(0,0))
  self.assertEqual(lan_request(self.e,'GET','/health?pairing=pin')[0],404)
  self.assertIsNone(self.app.GUARD.set_passcode('842931'))
  status,_,headers=lan_request(self.e,'POST','/api/login',{'passcode':'842931','device':'LAN browser'})
  self.assertEqual(status,200)
  cookie=headers['Set-Cookie'].split(';')[0]
  for path in ('pair','pin','pin-status','pin-decide','cancel'):
   url='/api/lan/sync/'+path
   self.assertEqual(lan_request(self.e,'POST',url)[0],401)
   self.assertEqual(lan_request(self.e,'POST',url,cookie=cookie)[0],403)
  with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as discovery:
   self.app.LAN_SERVER['discovery']=discovery
   self.assertEqual(self.e.post('/api/lan/sync/pin',{'id':uid()})[0],403)
   self.assertRegex(self.e.post('/api/lan/sync/pin',{'id':session['id']})[1]['code'],r'^\d{6}$')
  status,body,_=lan_request(self.e,'GET','/health?pairing=pin')
  self.assertEqual((status,json.loads(body)),(200,{'app':'kharchabook-pin-v1'}))
  self.app.SYNC.pairing['pin']['expires']=0
  self.assertEqual(lan_request(self.e,'GET','/health?pairing=pin')[0],404)
  self.assertEqual(self.e.post('/api/sync',{'v':1,'pin':'offer','commit':b64(os.urandom(32))})[0],403)
  self.assertEqual(self.app.SYNC.pin_status(session['id'])['state'],'expired')
  self.assertEqual(Phone(self.e).pair(self.app.sync.b64e(self.app.SYNC.pairing['key']))[0],200)
 def test_device_keys_are_not_stored_in_plain_text_or_in_the_database(self):
  raw=(self.e.home/'settings.json').read_text()
  self.assertNotIn(b64(self.p.key),raw)
  if os.name=='nt':self.assertIn('dpapi:',raw)
  dump=b'\n'.join(l.encode() for l in sqlite3.connect(self.e.home/'kharchabook.sqlite3').iterdump())
  self.assertNotIn(b64(self.p.key).encode(),dump)
 def test_unknown_tampered_replayed_and_revoked_requests_are_refused(self):
  self.assertEqual(Phone(self.e).call('hello')[0],401,'unpaired device')
  env=self.p.seal('hello',{});bad=dict(env);raw=bytearray(base64.b64decode(env['c']));raw[5]^=1;bad['c']=b64(bytes(raw))
  self.assertEqual(self.e.post('/api/sync',bad)[0],401,'tampered ciphertext')
  self.assertEqual(self.p.send(env)[0],200)
  self.assertEqual(self.e.post('/api/sync',env)[0],409,'the exact same sealed request cannot be replayed')
  op=self.p.create(self.plot,'Before revoke',100);self.assertEqual(self.p.push([op])[0]['status'],'ok')
  self.assertEqual(self.e.post('/api/lan/sync/revoke',{'id':self.p.id})[0],200)
  self.assertEqual(self.p.call('push',{'ops':[self.p.create(self.plot,'After revoke',5)]})[0],403)
  self.assertEqual(len(self.ledger(self.plot)['items']),1)
 def test_traffic_is_ciphertext_and_plain_requests_do_nothing(self):
  env=self.p.seal('push',{'ops':[self.p.create(self.plot,'SECRET-MARKER cement',98765)]})
  self.assertNotIn('SECRET-MARKER',json.dumps(env));self.assertNotIn('98765',json.dumps(env))
  st,r,_=self.e.post('/api/sync',env);self.assertEqual(st,200);self.assertEqual(set(r),{'n','c'})
  self.assertNotIn('SECRET',json.dumps(r))
  self.assertIn(self.e.post('/api/sync',{'v':1,'d':self.p.id,'route':'push','body':{'ops':[self.p.create(self.plot,'Plain',1)]}})[0],(400,401))
  self.assertEqual(len(self.ledger(self.plot)['items']),1,'only the sealed entry exists')
 def test_sync_is_refused_when_phone_access_is_off(self):
  self.app.update_settings(lambda s:s['lan'].update(enabled=False))
  self.assertEqual(self.p.call('hello')[0],403)
 def test_phone_cannot_edit_delete_or_reach_admin_routes(self):
  eid=add(self.e,self.plot,'Desktop entry',500,voucher='V1')
  for kind in('update','delete','restore','settings'):
   r=self.p.push([{'op_id':uid(),'kind':kind,'id':eid,'expense':{'id':eid,'ledger_id':self.plot,'date':'2026-11-01','description':'Changed','amount':1}}])[0]
   self.assertEqual(r['status'],'failed')
  self.assertEqual(self.p.call('backup')[1]['error'],'unknown_route')
  row=self.ledger(self.plot)['items'][0];self.assertEqual((row['description'],row['amount']),('Desktop entry',500))
 def test_newer_protocol_is_refused_without_writing(self):
  st,r=self.p.call('push',{'ops':[self.p.create(self.plot,'Future',1)]},protocol=99)
  self.assertEqual(r['error'],'protocol');self.assertEqual(len(self.ledger(self.plot)['items']),0)

 # ---- idempotent writes
 def test_twenty_offline_entries_sync_exactly_once_with_matching_totals(self):
  ops=[self.p.create(self.plot if i%2 else self.home,f'Offline item {i}',1000+i*37,direction='adjustment' if i%7==0 else 'expense') for i in range(20)]
  first=self.p.push(ops);self.assertTrue(all(r['status']=='ok' for r in first))
  for _ in range(3):
   again=self.p.push(ops);self.assertTrue(all(r['status']=='ok' and r.get('replayed') for r in again))
  rows=self.ledger(self.plot)['items']+self.ledger(self.home)['items'];self.assertEqual(len(rows),20)
  self.assertEqual({r['id'] for r in rows},{o['expense']['id'] for o in ops})
  signed=lambda x:x['amount'] if x.get('direction','expense')=='expense' else -x['amount']
  want_plot=100000+sum(signed(o['expense']) for o in ops if o['expense']['ledger_id']==self.plot)
  want_home=sum(signed(o['expense']) for o in ops if o['expense']['ledger_id']==self.home)
  self.assertEqual(self.ledger(self.plot)['total'],want_plot);self.assertEqual(self.ledger(self.home)['total'],want_home)
  self.assertEqual(self.db("SELECT count(*) FROM history WHERE action='create' AND entity='expense' AND source LIKE 'phone:%'")[0][0],20)
 def test_amount_search_includes_phone_and_manual_rows_with_date_and_register_scope(self):
  from urllib.parse import quote
  synced=self.p.create(self.plot,'Phone expense',25000,voucher='V24')
  self.assertEqual(self.p.push([synced])[0]['status'],'ok')
  add(self.e,self.plot,'Manual expense',25000,date='2026-11-06',voucher='25000')
  add(self.e,self.plot,'Notes mention 25000',2500,date='2026-11-05')
  add(self.e,self.home,'Different register',25000,date='2026-11-05')
  import io,openpyxl
  def sheet(workbook):
   if isinstance(workbook,(bytes,bytearray)): workbook=openpyxl.load_workbook(io.BytesIO(workbook))
   for n in ('Expenses','Ledger','Register'):
    if n in workbook.sheetnames: return workbook[n]
   return workbook.active
  def rows_of(ws,start):
   rows=[]
   for r in range(start,ws.max_row+1):
    row=[ws.cell(r,c) for c in range(1,ws.max_column+1)]
    if all((c.value is None or str(c.value).strip()=='') for c in row): continue
    rows.append(row)
   return rows
  def search(query,filters=''):
   status,body,_=self.e.get(f'/export.xlsx?ledger={self.plot}&q={quote(query)}{filters}')
   self.assertEqual(status,200)
   return {r[2].value for r in rows_of(sheet(body),3)}
  self.assertEqual(search('25,000.00'),{'Phone expense','Manual expense'})
  self.assertEqual(search('25000','&to=2026-11-05'),{'Phone expense'})
  self.assertEqual(search('voucher:25000'),{'Manual expense'})
  self.assertIn('Phone expense',search('05/11/2026'))
  self.assertFalse(search('25000.01'))
 def test_phone_commit_has_recovery_snapshot_without_duplicate_on_replay(self):
  self.app.PROTECT_CHANGES=True
  op=self.p.create(self.plot,'Phone fixture',25000,voucher='V33')
  self.assertEqual(self.p.push([op])[0]['status'],'ok')
  self.assertTrue(self.p.push([op])[0]['replayed'])
  self.app.flush_change_recovery()
  files=list(self.app.RECOVERY.glob('Change *.kbackup'));self.assertEqual(len(files),1)
  manifest=self.app.backup.read_manifest(files[0])
  self.assertEqual(manifest['counts']['expenses'],1)
 def test_lost_reply_then_retry_and_split_batches_never_duplicate(self):
  ops=[self.p.create(self.plot,f'Item {i}',100+i) for i in range(6)]
  self.e.post('/api/sync',self.p.seal('push',{'ops':ops[:4]}))          # reply "lost": the phone never reads it
  res=self.p.push(ops)                                                    # whole queue is sent again
  self.assertEqual([bool(r.get('replayed')) for r in res],[True]*4+[False]*2)
  self.assertEqual(len(self.ledger(self.plot)['items']),6)
 def test_same_entry_with_a_new_operation_id_is_still_one_row(self):
  op=self.p.create(self.plot,'Reinstalled phone resend',750);self.p.push([op])
  r=self.p.push([{**op,'op_id':uid()}])[0];self.assertEqual((r['status'],r.get('already')),('ok',True))
  self.assertEqual(len(self.ledger(self.plot)['items']),1)
 def test_retried_create_with_changed_details_is_a_conflict_not_already(self):
  op=self.p.create(self.plot,'Changed on retry',750,category='Material',unit='bag')
  self.p.push([op])
  r=self.p.push([{**op,'op_id':uid(),'expense':{**op['expense'],'category':'Labour','unit':'ton','note':'changed'}}])[0]
  self.assertEqual((r['status'],r.get('reason')),('conflict','exists_different'))
  self.assertEqual(self.ledger(self.plot)['items'][0]['category'],'Material','the computer copy is not overwritten')
 def test_conflicting_identity_or_deleted_entry_is_reported_not_overwritten(self):
  op=self.p.create(self.plot,'Original',900);self.p.push([op])
  other={'op_id':uid(),'kind':'create','expense':{**op['expense'],'amount':901}}
  r=self.p.push([other])[0];self.assertEqual((r['status'],r['reason']),('conflict','exists_different'))
  self.assertEqual(self.ledger(self.plot)['items'][0]['amount'],900)
  self.assertEqual(self.e.delete('/api/expense/'+op['expense']['id'])[0],200)
  r=self.p.push([{**op,'op_id':uid()}])[0];self.assertEqual((r['status'],r['reason']),('conflict','deleted_on_pc'))
  self.assertEqual(len(self.ledger(self.plot)['items']),0)
 def test_invalid_entries_fail_alone_and_can_be_fixed_and_resent(self):
  good=self.p.create(self.plot,'Good',10);bad=self.p.create(self.plot,'',10);gone=self.p.create(uid(),'No register',10)
  res=self.p.push([good,bad,gone]);self.assertEqual([r['status'] for r in res],['ok','failed','conflict'])
  bad['expense']['description']='Fixed';self.assertEqual(self.p.push([bad])[0]['status'],'ok')
  self.assertEqual(len(self.ledger(self.plot)['items']),2)
 def test_multi_line_voucher_shares_one_number_and_one_history_batch(self):
  g=uid();ops=[self.p.create(self.plot,d,a,voucher='V7',group=g,qty=q,rate=rt,unit=u,category='Material',subcategory=s) for d,a,q,rt,u,s in(('Cement',62500,50,1250,'bag','Cement'),('Sand',18000,2,9000,'trolley','Sand'),('Cartage',1500,1,None,'',''))]
  self.assertTrue(all(r['status']=='ok' for r in self.p.push(ops)))
  rows=self.ledger(self.plot)['items'];self.assertEqual([r['voucher'] for r in rows],['V7']*3)
  self.assertEqual({(r['qty'],r['rate'],r['unit']) for r in rows},{(50.0,1250.0,'bag'),(2.0,9000.0,'trolley'),(1.0,None,'')})
  self.assertEqual(len({b[0] for b in self.db("SELECT batch FROM history WHERE source LIKE 'phone:%'")}),1)

 # ---- register pull
 def test_pull_sends_only_changed_registers_and_tracks_every_kind_of_pc_change(self):
  a=add(self.e,self.plot,'Bricks',40000,voucher='V1');b=add(self.e,self.plot,'Steel',90000,voucher='V2')
  st,r=self.p.call('pull',{});self.assertEqual(set(r['changed']),{self.plot,self.home})
  known={l['id']:l['hash'] for l in r['ledgers']}
  self.assertEqual([x['id'] for x in r['changed'][self.plot]],[a,b])
  self.assertEqual(next(l for l in r['ledgers'] if l['id']==self.plot)['total'],230000)
  self.assertEqual(self.p.call('pull',{'ledgers':known})[1]['changed'],{})
  def changed():
   nonlocal known
   r=self.p.call('pull',{'ledgers':known})[1];c=set(r['changed']);known={l['id']:l['hash'] for l in r['ledgers']};return c,r
  self.e.put('/api/expense/'+a,{'ledger_id':self.plot,'date':'2026-11-01','description':'Bricks','amount':41000,'voucher':'V1'})
  self.assertEqual(changed()[0],{self.plot},'edit')
  self.e.delete('/api/expense/'+b);c,r=changed();self.assertEqual(c,{self.plot},'delete');self.assertEqual(len(r['changed'][self.plot]),1)
  hid=self.db("SELECT max(id) FROM history WHERE action='delete'")[0][0];self.e.post(f'/api/history/{hid}/restore')
  c,r=changed();self.assertEqual(c,{self.plot},'undo');self.assertEqual(len(r['changed'][self.plot]),2)
  self.e.upload(f'/api/expense/{a}/attachments',self._file(jpeg(),'r.jpg'));self.assertEqual(changed()[0],{self.plot},'receipt count')
  self.e.put('/api/ledger/'+self.home,{'name':'Home 2026','opening':500});self.assertEqual(changed()[0],{self.home},'register details')
  new=self.e.post('/api/ledgers',{'name':'Plot 884','type':'plot','opening':0})[1]['id'];self.assertEqual(changed()[0],{new})
  self.e.delete('/api/ledger/'+new);c,r=changed();self.assertNotIn(new,{l['id'] for l in r['ledgers']})
 def _file(self,data,name):
  p=self.e.home/name;p.write_bytes(data);return p
 def test_pull_reports_what_happened_to_entries_the_phone_asks_about(self):
  op=self.p.create(self.plot,'Mine',10);self.p.push([op]);eid=op['expense']['id'];never=uid()
  self.assertEqual(self.p.call('pull',{'check':[eid,never]})[1]['gone'],{eid:'present',never:'unknown'})
  self.e.delete('/api/expense/'+eid)
  self.assertEqual(self.p.call('pull',{'check':[eid]})[1]['gone'],{eid:'deleted'})
 def test_pull_includes_categories_and_does_not_change_any_record(self):
  add(self.e,self.plot,'Bricks',40000)
  before='\n'.join(sqlite3.connect(self.e.home/'kharchabook.sqlite3').iterdump())
  r=self.p.call('pull',{})[1]
  self.assertTrue(r['categories']['plot'] and r['categories']['general'])
  after='\n'.join(l for l in sqlite3.connect(self.e.home/'kharchabook.sqlite3').iterdump() if 'sync_' not in l)
  self.assertEqual(before,after,'reading registers writes nothing to financial tables')

 # ---- voucher numbers
 def test_reserved_numbers_never_collide_with_desktop_or_another_phone(self):
  for i in(1,2,3):add(self.e,self.plot,f'Bill {i}',100,voucher=f'V{i}')
  r=self.p.call('pull',{'reserve':{self.plot:5,self.home:5}})[1]
  self.assertEqual(r['vouchers'],{self.plot:['V4','V5','V6','V7','V8']},'general registers have no vouchers')
  self.assertEqual(self.e.get('/api/meta?ledger='+self.plot)[1]['next_voucher'],'V9')
  p2=Phone(self.e,'Second');p2.pair()
  self.assertEqual(p2.call('pull',{'reserve':{self.plot:3}})[1]['vouchers'][self.plot],['V9','V10','V11'])
  add(self.e,self.plot,'Desktop bill',100,voucher='V12')
  self.assertEqual(self.p.call('pull',{'reserve':{self.plot:5}})[1]['vouchers'][self.plot],['V4','V5','V6','V7','V8'],'top-up is stable')
  self.p.push([self.p.create(self.plot,'Phone bill',100,voucher='V4'),self.p.create(self.plot,'Phone bill line 2',50,voucher='V4')])
  self.assertEqual(self.p.call('pull',{'reserve':{self.plot:5}})[1]['vouchers'][self.plot],['V5','V6','V7','V8','V13'])
  self.assertEqual(self.e.get('/api/meta?ledger='+self.plot)[1]['next_voucher'],'V14')
  vs=[x['voucher'] for x in self.ledger(self.plot)['items']];self.assertEqual(sorted(vs),sorted(['V1','V2','V3','V12','V4','V4']),'nothing renumbered')
 def test_existing_prefix_is_kept_and_revoking_releases_held_numbers(self):
  add(self.e,self.plot,'Old style',100,voucher='P-0041')
  self.assertEqual(self.p.call('pull',{'reserve':{self.plot:2}})[1]['vouchers'][self.plot],['P-42','P-43'])
  self.assertEqual(self.e.get('/api/meta?ledger='+self.plot)[1]['next_voucher'],'P-44')
  self.e.post('/api/lan/sync/revoke',{'id':self.p.id})
  self.assertEqual(self.e.get('/api/meta?ledger='+self.plot)[1]['next_voucher'],'P-42','desktop suggestion is exactly as before pairing (existing behaviour drops zero padding)')
 def test_blank_voucher_can_be_assigned_once_and_never_replaced(self):
  op=self.p.create(self.plot,'No number yet',300);self.p.push([op]);eid=op['expense']['id']
  r=self.p.push([{'op_id':uid(),'kind':'assign_voucher','id':eid,'voucher':'V21'}])[0];self.assertEqual(r['status'],'ok')
  self.assertEqual(self.ledger(self.plot)['items'][0]['voucher'],'V21')
  r=self.p.push([{'op_id':uid(),'kind':'assign_voucher','id':eid,'voucher':'V99'}])[0];self.assertEqual((r['status'],r['reason']),('conflict','voucher_set'))
  self.assertEqual(self.ledger(self.plot)['items'][0]['voucher'],'V21')

 # ---- receipts
 def test_receipt_arrives_byte_identical_even_out_of_order_and_repeated(self):
  op=self.p.create(self.plot,'With bill',1200,voucher='V1');self.p.push([op]);eid=op['expense']['id']
  for data,name in((jpeg(),'cam.jpg'),(pdf(),'invoice.pdf')):
   n=-(-len(data)//1000);order=list(reversed(range(n)))+[0]
   aid,last=self.p.upload(eid,data,name,order=order[:-1]);self.assertEqual(last['status'],'ok',last)
   self.assertEqual(last['sha256'],hashlib.sha256(data).hexdigest())
   self.assertEqual(self.e.get('/api/attachment/'+aid)[1],data)
   again=self.p.upload(eid,data,name,aid=aid)[1];self.assertEqual((again['status'],again.get('already')),('ok',True))
  self.assertEqual(len(self.e.get(f'/api/expense/{eid}/attachments')[1]['items']),2)
  self.assertEqual(self.db("SELECT count(*) FROM attachments")[0][0],2)
 def test_damaged_receipt_is_rejected_then_accepted_when_resent(self):
  op=self.p.create(self.plot,'With bill',1200);self.p.push([op]);eid=op['expense']['id'];data=jpeg()*1 if len(jpeg())>2000 else jpeg()
  aid,last=self.p.upload(eid,data,chunk=max(200,len(data)//3),corrupt=1);self.assertEqual((last['status'],last.get('reason')),('failed','hash_mismatch'))
  self.assertEqual(self.db("SELECT count(*) FROM attachments")[0][0],0)
  aid,last=self.p.upload(eid,data,chunk=max(200,len(data)//3),aid=aid);self.assertEqual(last['status'],'ok')
  self.assertEqual(self.e.get('/api/attachment/'+aid)[1],data)
 def test_disk_full_receipt_reply_is_marked_retryable_and_upload_succeeds_later(self):
  # Audit M2 review: the phone keeps a receipt pending only when Windows marks the failure as temporary.
  from unittest import mock
  import collections
  op=self.p.create(self.plot,'With bill',1200);self.p.push([op]);eid=op['expense']['id'];data=jpeg()
  full=collections.namedtuple('usage','total used free')(10**9,10**9,0)
  with mock.patch.object(sys.modules['sync'].shutil,'disk_usage',return_value=full):
   aid,last=self.p.upload(eid,data)
  self.assertEqual((last['status'],last.get('reason'),last.get('retry')),('failed','disk_space',True),last)
  aid,last=self.p.upload(eid,data,aid=aid);self.assertEqual(last['status'],'ok',last)
  self.assertEqual(self.e.get('/api/attachment/'+aid)[1],data)
  op2=self.p.create(self.plot,'Second bill',1300);self.p.push([op2])
  bad=self.p.upload(op2['expense']['id'],data,chunk=max(200,len(data)//3),corrupt=1)[1]
  self.assertEqual((bad.get('reason'),bad.get('retry')),('hash_mismatch',True))
 def test_receipt_for_missing_entry_or_wrong_type_is_a_conflict(self):
  self.assertEqual(self.p.upload(uid(),jpeg())[1]['reason'],'expense_missing')
  op=self.p.create(self.plot,'With bill',1200);self.p.push([op])
  self.assertEqual(self.p.upload(op['expense']['id'],b'MZ'+bytes(500),'virus.jpg')[1]['reason'],'rejected')
  self.assertEqual(self.db("SELECT count(*) FROM attachments")[0][0],0)
 def test_receipt_attaches_to_a_computer_entry_without_changing_it(self):
  # 2.8.16 (owner): a paired phone may add a receipt to an entry made on the computer. Only a file is added.
  st,hello=self.p.call('hello');self.assertEqual(st,200);self.assertIs(hello.get('receipts_any_entry'),True,'the phone learns it may retry')
  pc=self.e.post('/api/expenses',{'ledger_id':self.plot,'date':'2026-11-05','description':'PC cement','amount':700})[1]['id']
  before=self.e.get('/api/expense/'+pc)[1]
  data=jpeg();aid,last=self.p.upload(pc,data);self.assertEqual(last['status'],'ok',last)
  self.assertEqual(self.e.get('/api/attachment/'+aid)[1],data)
  self.assertEqual(self.e.get('/api/expense/'+pc)[1],before,'the entry itself is not changed')
  src=self.db("SELECT source FROM attachments WHERE id=?",(aid,))[0][0];self.assertTrue(src.startswith('phone:'),src)
  self.assertEqual(self.p.upload(pc,data,aid=aid)[1].get('already'),True,'sending again does not add a second copy')
  other=Phone(self.e,'Other phone');self.assertEqual(other.pair()[0],200)
  op=other.create(self.plot,'Other phone sand',300);self.assertEqual(other.push([op])[0]['status'],'ok')
  self.assertEqual(self.p.upload(op['expense']['id'],jpeg())[1]['status'],'ok','an entry from another phone also takes a receipt')
  self.assertEqual(self.db("SELECT count(*) FROM attachments")[0][0],2)
 def test_receipt_over_the_entry_limit_is_one_file_conflict_not_a_sync_abort(self):
  op=self.p.create(self.plot,'Full of bills',900);eid=op['expense']['id'];self.assertEqual(self.p.push([op])[0]['status'],'ok')
  with sqlite3.connect(self.e.home/'kharchabook.sqlite3') as c:
   for i in range(30):
    c.execute("INSERT INTO attachments(id,expense_id,sha256,ext,name,mime,size,created_at) VALUES(?,?,?,?,?,?,?,?)",
              (uid(),eid,'0'*64,'.jpg',f'old{i}.jpg','image/jpeg',1,'2026-01-01T00:00:00'))
  aid,last=self.p.upload(eid,jpeg())
  self.assertEqual(last['status'],'conflict',last)
  self.assertIn('30',last['error'])
  nxt=self.p.create(self.plot,'After the refused receipt',150)
  self.assertEqual(self.p.push([nxt])[0]['status'],'ok','the sync session keeps working')
 def test_unpaired_device_still_cannot_send_receipts(self):
  pc=self.e.post('/api/expenses',{'ledger_id':self.plot,'date':'2026-11-05','description':'PC sand','amount':500})[1]['id']
  stranger=Phone(self.e,'Not paired');data=jpeg()
  st,r=stranger.call('blob',{'att_id':uid(),'expense_id':pc,'sha256':hashlib.sha256(data).hexdigest(),'size':len(data),'name':'bill.jpg','index':0,'total':1,'data':b64(data)})
  self.assertNotEqual(st,200,r)
  self.assertEqual(self.db("SELECT count(*) FROM attachments")[0][0],0)

 # ---- restore
 def test_restore_to_older_backup_is_detected_and_resend_does_not_duplicate(self):
  kept=self.p.create(self.plot,'Synced before backup',111);self.p.push([kept])
  st,bk,_=self.e.post('/api/backup/save',{});self.assertEqual(st,200,bk)
  lost=self.p.create(self.plot,'Synced after backup',222);self.p.push([lost])
  epoch=self.p.call('hello')[1]['epoch']
  st,ins,_=self.e.post('/api/restore/inspect-path',{'path':bk['path']});self.assertEqual(st,200,ins)
  st,r,_=self.e.post('/api/restore/apply',{'token':ins['token'],'mode':'replace'});self.assertEqual(st,200,r)
  r=self.p.call('pull',{'check':[kept['expense']['id'],lost['expense']['id']]})[1]
  self.assertEqual(r['epoch'],epoch+1,'phone is told the PC data was replaced')
  self.assertEqual(r['gone'],{kept['expense']['id']:'present',lost['expense']['id']:'unknown'})
  self.assertEqual([x['description'] for x in r['changed'][self.plot]],['Synced before backup'])
  res=self.p.push([kept,lost])                      # reconciliation chosen on the phone: resend with the same identities
  self.assertEqual([x['status'] for x in res],['ok','ok'])
  rows=self.ledger(self.plot)['items'];self.assertEqual(sorted(x['amount'] for x in rows),[111,222])
 def test_merge_restore_of_a_backup_keeps_phone_entries_once(self):
  op=self.p.create(self.plot,'Phone entry',333);self.p.push([op])
  st,bk,_=self.e.post('/api/backup/save',{});st,ins,_=self.e.post('/api/restore/inspect-path',{'path':bk['path']})
  st,r,_=self.e.post('/api/restore/apply',{'token':ins['token'],'mode':'merge'});self.assertEqual(st,200,r)
  self.assertEqual(len(self.ledger(self.plot)['items']),1)

 # ---- Android app updates are only relayed; the phone does the verifying
 def test_android_update_files_are_relayed_byte_identical_and_names_are_confined(self):
  self.assertEqual(self.p.call('apk_manifest')[1],{'available':False})
  d=self.e.home/'AndroidUpdates';d.mkdir();apk=os.urandom(900_000)
  (d/'kharchabook-android-updates.json').write_bytes(b'{"signed":"list"}');(d/'kharchabook-android-updates.json.sig').write_bytes(b'c2ln\n');(d/'KharchaBook-Lite-Android-1.0.1.apk').write_bytes(apk)
  m=self.p.call('apk_manifest')[1];self.assertTrue(m['available']);self.assertEqual(base64.b64decode(m['manifest']),b'{"signed":"list"}')
  first=self.p.call('apk_chunk',{'apk':'KharchaBook-Lite-Android-1.0.1.apk','index':0})[1];got=base64.b64decode(first['data'])
  for i in range(1,first['total']):got+=base64.b64decode(self.p.call('apk_chunk',{'apk':'KharchaBook-Lite-Android-1.0.1.apk','index':i})[1]['data'])
  self.assertEqual(got,apk);self.assertEqual(first['size'],len(apk))
  for bad in('../settings.json','..\\kharchabook.sqlite3','kharchabook-android-updates.json','C:/Windows/x.apk'):
   self.assertIn(self.p.call('apk_chunk',{'apk':bad,'index':0})[1].get('error'),('bad_request',),bad)
  self.assertEqual(self.p.call('apk_chunk',{'apk':'missing.apk','index':0})[1]['error'],'not_found')
 # ---- size
 def test_realistic_register_pull_and_bulk_push(self):
  c=sqlite3.connect(self.e.home/'kharchabook.sqlite3')
  c.executemany("INSERT INTO expenses(id,ledger_id,date,voucher,description,category,amount,direction,created_at) VALUES (?,?,?,?,?,?,?,?,?)",[(uid(),self.plot,f'2026-{1+i%12:02d}-{1+i%28:02d}',f'V{i}',f'Item {i}','Material',100+i,'expense','2026-01-01T00:00:00') for i in range(5000)]);c.commit();c.close()
  t=time.time();r=self.p.call('pull',{})[1];took=time.time()-t
  self.assertEqual(len(r['changed'][self.plot]),5000);self.assertEqual(next(l for l in r['ledgers'] if l['id']==self.plot)['total'],100000+sum(100+i for i in range(5000)))
  self.assertLess(took,20);print(f'  5000-entry register pull: {took*1000:.0f} ms')
  from unittest.mock import patch
  self.app.PROTECT_CHANGES=True
  ops=[self.p.create(self.home,f'Bulk {i}',i+1,voucher=f'V{i+1}') for i in range(200)]
  t=time.time()
  with patch.object(self.app,'record_change',wraps=self.app.record_change) as recovered:
   res=self.p.push(ops)
   self.assertGreaterEqual(recovered.call_count,1)
   replay=self.p.push(ops)
   replay_calls=recovered.call_count
  self.app.flush_change_recovery()
  backups=list(self.app.RECOVERY.glob('Change *.kbackup'))
  self.assertEqual(len(backups),1,'rapid synced saves coalesce to one recovery backup')
  self.assertEqual([x['status'] for x in res],['ok']*200)
  self.assertEqual([x['replayed'] for x in replay],[True]*200)
  # replay is read-only and must not schedule another recovery backup
  self.assertEqual(recovered.call_count,replay_calls)
  print(f'  200 entries and exact replay with recovery: {(time.time()-t)*1000:.0f} ms')
  ledger=self.ledger(self.home)
  self.assertEqual(ledger['total'],sum(range(1,201)))
  self.assertEqual({r['id']:r['voucher'] for r in ledger['items']},
                   {op['expense']['id']:op['expense']['voucher'] for op in ops})
  self.assertEqual(self.db("SELECT count(*) FROM sync_ops WHERE kind='create'"),[(200,)])
  backups=list(self.app.RECOVERY.glob('Change *.kbackup'))
  self.assertEqual(len(backups),1)
  status,verified,_=self.e.post('/api/backup/verify',{'path':str(backups[0])})
  self.assertEqual(status,200);self.assertEqual(verified['ok'],True)
  self.assertEqual(verified['counts']['expenses'],5200)

 def test_batch_validation_failure_after_write_rolls_back_only_its_operation(self):
  from unittest.mock import patch
  ops=[self.p.create(self.home,f'Test {i}',amount) for i,amount in enumerate((100,200,300))]
  original=self.app.SYNC._create
  def fail_after_write(c,dev,expense):
   result=original(c,dev,expense)
   if expense['id']==ops[1]['expense']['id']:raise self.app.store.Invalid('Synthetic validation failure')
   return result
  with patch.object(self.app.SYNC,'_create',side_effect=fail_after_write):
   results=self.p.push(ops)
  self.assertEqual([r['status'] for r in results],['ok','failed','ok'])
  self.assertEqual(self.ledger(self.home)['total'],400)
  rejected=ops[1]['expense']['id']
  self.assertEqual(self.db('SELECT count(*) FROM history WHERE entity_id=?',(rejected,)),[(0,)])
  results=self.p.push(ops)
  self.assertEqual([bool(r.get('replayed')) for r in results],[True,False,True])
  self.assertEqual(len(self.ledger(self.home)['items']),3)
  self.assertEqual(self.ledger(self.home)['total'],600)

 def test_batch_unexpected_write_failure_rolls_back_rows_and_operation_ids(self):
  from unittest.mock import patch
  ops=[self.p.create(self.home,f'Test {i}',amount) for i,amount in enumerate((100,200))]
  original=self.app.SYNC._create
  def fail_after_write(c,dev,expense):
   result=original(c,dev,expense)
   if expense['id']==ops[1]['expense']['id']:raise RuntimeError('Synthetic database write failure')
   return result
  with patch.object(self.app.SYNC,'_create',side_effect=fail_after_write):
   status,_=self.p.call('push',{'ops':ops})
  self.assertEqual(status,500)
  self.assertEqual(self.ledger(self.home)['items'],[])
  self.assertEqual(self.db('SELECT count(*) FROM sync_ops'),[(0,)])
  self.assertEqual([row['status'] for row in self.p.push(ops)],['ok','ok'])
  self.assertEqual(self.ledger(self.home)['total'],300)

if __name__=='__main__':unittest.main()

class SyncReadFiles(unittest.TestCase):
 def test_scoped_receipts_documents_and_revocation(self):
  e=Env('sync-read-files')
  self.addCleanup(e.close)
  e.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
  plot=e.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id']
  other=e.post('/api/ledgers',{'name':'Other','type':'plot'})[1]['id']
  eid=add(e,plot,'Expense',20)
  image=e.home/'receipt.jpg'
  image.write_bytes(jpeg())
  st,receipt,_=e.upload('/api/expense/'+eid+'/attachments',image)
  self.assertEqual(st,201,receipt)
  paper=e.home/'report.pdf'
  paper.write_bytes(pdf())
  st,doc,_=e.upload('/api/project-file/upload?ledger='+plot+'&title=Report',paper)
  self.assertIn(st,(200,201),doc)
  phone=Phone(e)
  self.assertEqual(phone.pair()[0],200)
  for data,original in [({'ledger_id':plot,'expense_id':eid},image),({'ledger_id':plot},paper)]:
   st,result=phone.call('files_list',data)
   self.assertEqual(st,200,result)
   self.assertEqual(len(result['items']),1)
   item=result['items'][0]
   st,part=phone.call('file_chunk',{'ledger_id':plot,'id':item['id'],'index':0})
   self.assertEqual(st,200,part)
   self.assertEqual(base64.b64decode(part['data']),original.read_bytes())
   self.assertEqual(phone.call('file_chunk',{'ledger_id':other,'id':item['id'],'index':0})[1]['error'],'not_found')
  self.assertEqual(phone.call('files_list',{'ledger_id':other,'expense_id':eid})[1]['error'],'not_found')
  e.app.SYNC.revoke(phone.id)
  self.assertEqual(phone.call('files_list',{'ledger_id':plot})[0],403)

class SyncCommittedEdit(unittest.TestCase):
 def test_phone_edit_changes_purchase_and_detaches_stock(self):
  e=Env('sync-construction-edit')
  self.addCleanup(e.close)
  e.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
  lid=e.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id']
  phone=Phone(e)
  self.assertEqual(phone.pair()[0],200)
  added=phone.create(lid,'Cement 10 bags',13800,voucher='V18',date='2026-11-12')
  eid=added['expense']['id']
  self.assertEqual(phone.push([added])[0]['status'],'ok')
  status, stock, _=e.post('/api/construction-stock?ledger='+lid, {
   'operation':uid(),'kind':'order','date':'2026-11-12','expense_id':eid,
   'item':'Cement','unit':'bag','quantity':10,'received':10})
  self.assertEqual(status,200,stock)
  with e.app.connection() as c:
   baseline=e.app.sync.ledger_rows(c,lid)[0]
  edit={'op_id':uid(),'kind':'edit','id':eid,'revision':baseline['revision'],'epoch':e.app.SYNC.epoch(),
        'baseline':baseline,'patch':{'amount':13000}}
  result=phone.push([edit])[0]
  self.assertEqual(result['status'],'ok',result)
  self.assertEqual(e.get('/api/ledger/'+lid)[1]['items'][0]['amount'],13000)
  after=e.get('/api/construction-stock?ledger='+lid)[1]
  self.assertEqual(after['stock'], [], 'the unused booking was removed instead of blocking the phone edit')
  with e.app.connection() as c:
   self.assertTrue(c.execute("SELECT 1 FROM history WHERE action='construction.unlink_purchase'").fetchone())

 def test_original_device_edit_conflict_retry_and_voucher_safety(self):
  e=Env('sync-committed-edit')
  self.addCleanup(e.close)
  e.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
  lid=e.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id']
  phone=Phone(e)
  other=Phone(e)
  self.assertEqual(phone.pair()[0],200)
  self.assertEqual(other.pair()[0],200)
  op=phone.create(lid,'Original',100,voucher='V8',created_at='2026-11-12T09:30:00')
  eid=op['expense']['id']
  self.assertEqual(phone.push([op])[0]['status'],'ok')
  def current():return e.get('/api/ledger/'+lid)[1]['items'][0]
  status,pulled=phone.call('pull',{'ledger_id':lid})
  self.assertEqual(status,200,pulled)
  with e.app.connection() as c:
   baseline=e.app.sync.ledger_rows(c,lid)[0]
  edit={'op_id':uid(),'kind':'edit','id':eid,'revision':baseline['revision'],'epoch':e.app.SYNC.epoch(),'baseline':baseline,'patch':{'amount':150}}
  self.assertEqual(other.push([edit])[0]['status'],'failed')
  self.assertEqual(phone.push([{**edit,'patch':{'voucher':'V9'}}])[0]['status'],'failed')
  self.assertEqual(phone.push([{**edit,'op_id':uid(),'epoch':0}])[0]['reason'],'restored_on_pc')
  self.assertEqual(phone.push([edit])[0]['status'],'ok')
  self.assertTrue(phone.push([edit])[0]['replayed'])
  self.assertEqual(other.push([edit])[0]['status'],'failed')
  updated=current()
  self.assertEqual((updated['id'],updated['voucher'],updated['created_at'],updated['amount']),
                   (eid,'V8',baseline['created_at'],150))
  self.assertEqual(phone.push([{**edit,'op_id':uid(),'patch':{'amount':999}}])[0]['status'],'conflict')
  self.assertEqual(current()['amount'],150)
  with e.app.connection() as c:
   history=c.execute("SELECT source,before,after FROM history WHERE entity_id=? AND action='update'",(eid,)).fetchall()
   self.assertEqual(len(history),1)
   self.assertEqual(history[0]['source'],'phone:'+phone.id[:8])
   self.assertEqual((json.loads(history[0]['before'])['amount'],json.loads(history[0]['after'])['amount']),(100,150))
   with self.assertRaisesRegex(sqlite3.IntegrityError,'append-only'):
    c.execute("DELETE FROM history WHERE entity_id=?",(eid,))


class RelayLedgerCommit(unittest.TestCase):
 def test_relay_receipt_follows_one_authoritative_commit(self):
  e=Env('relay-ledger-commit')
  import importlib,relay_worker
  relay_worker=importlib.reload(relay_worker)
  self.addCleanup(e.close)
  e.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
  lid=e.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id']
  p=Phone(e);self.assertEqual(p.pair()[0],200)
  op=p.create(lid,'Queued expense',230,voucher='V4')
  oid=op['op_id']
  context=(p.id+'|'+oid).encode()
  wire=json.dumps(e.app.sync.seal(p.key,op,b'kbrelay1|operation|'+context)).encode()
  for replay in (False,True):
   result=relay_worker.consume_operation(e.app.SYNC,p.id,oid,wire)
   result=e.app.sync.unseal(p.key,json.loads(result),b'kbrelay1|result|'+context)
   self.assertEqual(result['status'],'ok')
   self.assertEqual(result.get('replayed',False),replay)
  self.assertEqual(len(e.get('/api/ledger/'+lid)[1]['items']),1)
  outbox=e.home/'results.sqlite3'
  self.assertEqual(relay_worker.ResultOutbox(outbox).get_or_create(oid,lambda: b'sealed result'),b'sealed result')
  def unexpected():self.fail('Existing result was resealed after restart')
  self.assertEqual(relay_worker.ResultOutbox(outbox).get_or_create(oid,unexpected),b'sealed result')
  e.app.SYNC.revoke(p.id)
  with self.assertRaises(e.app.sync.SyncError):
   relay_worker.consume_operation(e.app.SYNC,p.id,oid,wire)

 def test_result_publish_retry_keeps_same_bytes_and_acks_after_commit(self):
  import importlib
  e=Env('relay-retry')
  self.addCleanup(e.close)
  import relay_worker
  relay_worker=importlib.reload(relay_worker)
  e.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
  lid=e.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id']
  phone=Phone(e);self.assertEqual(phone.pair()[0],200)
  op=phone.create(lid,'Relay retry',230,voucher='V4')
  oid=op['op_id'];context=(phone.id+'|'+oid).encode()
  wire=json.dumps(e.app.sync.seal(phone.key,op,b'kbrelay1|operation|'+context)).encode()
  envelope={'sender':phone.id,'operation':oid,'ciphertext':b64(wire),'digest':hashlib.sha256(wire).hexdigest(),'lease':'fixture'}
  published=[];acked=[]
  class Transport:
   def claim(self):return envelope
   def enqueue(self,recipient,operation,payload):
    published.append((recipient,operation,payload))
    if len(published)==1:raise OSError('lost acknowledgement')
   def ack(self,*args):acked.append(args)
  path=e.home/'relay-results.sqlite3'
  with self.assertRaises(OSError):
   relay_worker.deliver_one(e.app.SYNC,Transport(),'windows',relay_worker.ResultOutbox(path))
  self.assertFalse(acked)
  self.assertEqual(len(e.get('/api/ledger/'+lid)[1]['items']),1)
  self.assertTrue(relay_worker.deliver_one(e.app.SYNC,Transport(),'windows',relay_worker.ResultOutbox(path)))
  self.assertEqual(published[0],published[1])
  self.assertEqual(acked,[(phone.id,oid,'fixture')])
  self.assertEqual(len(e.get('/api/ledger/'+lid)[1]['items']),1)

 def test_relay_receipt_chunks_survive_work_directory_reset(self):
  import importlib,shutil
  e=Env('relay-receipt')
  self.addCleanup(e.close)
  import relay_worker
  relay_worker=importlib.reload(relay_worker)
  e.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
  lid=e.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id']
  phone,other=Phone(e),Phone(e)
  self.assertEqual(phone.pair()[0],200)
  self.assertEqual(other.pair()[0],200)
  op=phone.create(lid,'Relay receipt',230,voucher='V4')
  self.assertEqual(phone.push([op])[0]['status'],'ok')
  eid=op['expense']['id'];original=jpeg();aid=uid()
  def send(device,index,content):
   oid=uid();ctx=(device.id+'|'+oid).encode()
   blob={'att_id':aid,'expense_id':eid,'sha256':hashlib.sha256(original).hexdigest(),
         'size':len(original),'name':'receipt.jpg','index':index,'total':2,'data':b64(content)}
   sealed=e.app.sync.seal(device.key,{'op_id':oid,'kind':'receipt_chunk','blob':blob},b'kbrelay1|operation|'+ctx)
   result=relay_worker.consume_operation(e.app.SYNC,device.id,oid,json.dumps(sealed).encode())
   return e.app.sync.unseal(device.key,json.loads(result),b'kbrelay1|result|'+ctx)
  self.assertEqual(send(other,0,original[:100])['status'],'partial','2.8.16: another paired phone may also add a receipt; its chunks are staged apart')
  self.assertEqual(send(phone,0,original[:100])['status'],'partial')
  shutil.rmtree(e.app.WORK)
  e.app.WORK.mkdir()
  self.assertEqual(send(phone,1,original[100:])['status'],'ok')
  self.assertEqual(send(phone,1,original[100:])['status'],'ok')
  self.assertEqual(e.get('/api/attachment/'+aid)[1],original)
  self.assertEqual(len(e.get('/api/expense/'+eid+'/attachments')[1]['items']),1)

class VoucherAuditOwnership(unittest.TestCase):
 def test_voucher_assignment_requires_original_phone_and_keeps_audit_values(self):
  e=Env('voucher-owner')
  self.addCleanup(e.close)
  e.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
  lid=e.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id']
  phone,other=Phone(e),Phone(e)
  self.assertEqual(phone.pair()[0],200)
  self.assertEqual(other.pair()[0],200)
  expense=phone.create(lid,'Assigned once',100)
  eid=expense['expense']['id']
  self.assertEqual(phone.push([expense])[0]['status'],'ok')
  op={'op_id':uid(),'kind':'assign_voucher','id':eid,'voucher':'V21'}
  self.assertEqual(other.push([op])[0]['status'],'failed')
  self.assertEqual(phone.push([op])[0]['status'],'ok')
  self.assertTrue(phone.push([op])[0]['replayed'])
  with e.app.connection() as c:
   event,=c.execute("SELECT source,before,after FROM history WHERE entity_id=? AND action='update'",(eid,)).fetchall()
  self.assertEqual(event['source'],'phone:'+phone.id[:8])
  before,after=(json.loads(event[key]) for key in ('before','after'))
  self.assertEqual((before['voucher'],after['voucher'],after['amount']),('', 'V21', 100))
  self.assertEqual(before['created_at'],after['created_at'])

class RelayAttachmentOverlap(unittest.TestCase):
 def test_direct_commit_reconciles_relay_chunks_and_rejects_damaged_retry(self):
  import importlib
  e=Env('relay-overlap')
  self.addCleanup(e.close)
  import relay_worker
  relay_worker=importlib.reload(relay_worker)
  e.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
  lid=e.post('/api/ledgers',{'name':'Plot','type':'plot'})[1]['id']
  phone=Phone(e);self.assertEqual(phone.pair()[0],200)
  expense=phone.create(lid,'Receipt overlap',100)
  self.assertEqual(phone.push([expense])[0]['status'],'ok')
  eid=expense['expense']['id'];aid=uid();data=jpeg()
  sha=hashlib.sha256(data).hexdigest()
  def relay(index,part):
   oid=uid();context=(phone.id+'|'+oid).encode()
   blob=dict(att_id=aid,expense_id=eid,sha256=sha,size=len(data),name='receipt.jpg',index=index,total=2,data=b64(part))
   wire=e.app.sync.seal(phone.key,dict(kind='receipt_chunk',op_id=oid,blob=blob),b'kbrelay1|operation|'+context)
   result=relay_worker.consume_operation(e.app.SYNC,phone.id,oid,json.dumps(wire).encode())
   return e.app.sync.unseal(phone.key,json.loads(result),b'kbrelay1|result|'+context)
  self.assertEqual(relay(0,data[:100])['status'],'partial')
  self.assertEqual(phone.upload(eid,data,chunk=len(data),aid=aid)[1]['status'],'ok')
  self.assertTrue(relay(1,data[100:])['already'])
  self.assertFalse((e.home/'Relay Receipt Staging'/phone.id/aid).exists())
  self.assertEqual(e.get('/api/attachment/'+aid)[1],data)
  with e.app.connection() as c:
   row=e.app.attachments.get(c,aid)
   self.assertEqual(c.execute('SELECT count(*) FROM attachments WHERE id=?',(aid,)).fetchone()[0],1)
  original=e.app.attachments.file_path(sha,row['ext'])
  original.write_bytes(b'x'*len(data))
  self.assertEqual(relay(1,data[100:])['status'],'conflict')
