"""Android companion sync: sealed transport, pairing, idempotent writes, register pull,
voucher reservation, verified receipts, restore handling. Disposable data only."""
import sys,os,json,base64,hashlib,unittest,uuid,sqlite3,time
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env,add
from test_v23 import jpeg,pdf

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
  self.assertEqual(self.db("SELECT count(*) FROM history WHERE action='create' AND entity='expense' AND source='phone'")[0][0],20)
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
  self.assertEqual(len({b[0] for b in self.db("SELECT batch FROM history WHERE source='phone'")}),1)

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
 def test_receipt_for_missing_entry_or_wrong_type_is_a_conflict(self):
  self.assertEqual(self.p.upload(uid(),jpeg())[1]['reason'],'expense_missing')
  op=self.p.create(self.plot,'With bill',1200);self.p.push([op])
  self.assertEqual(self.p.upload(op['expense']['id'],b'MZ'+bytes(500),'virus.jpg')[1]['reason'],'rejected')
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
  ops=[self.p.create(self.home,f'Bulk {i}',i+1) for i in range(200)];t=time.time();res=self.p.push(ops)
  self.assertTrue(all(x['status']=='ok' for x in res));print(f'  200 queued entries pushed: {(time.time()-t)*1000:.0f} ms')
  self.assertEqual(self.ledger(self.home)['total'],sum(range(1,201)))

if __name__=='__main__':unittest.main()
