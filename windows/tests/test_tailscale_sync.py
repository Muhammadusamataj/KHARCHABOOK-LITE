"""Tailscale away-from-home sync (Windows 2.8.4, docs/TAILSCALE_SYNC_DESIGN.md section 9).

Disposable data only: every test gets a fresh KHARCHABOOK_HOME from test_backend.Env. Nothing here runs tailscale.exe,
starts a second process or binds a real tailnet address: the tailnet address is faked through app.tailnet_ip on
loopback (127.0.0.2), and a stand-in Wi-Fi listener runs on 127.0.0.3. Addresses in 100.64/10 below are only fed
to pure functions and are never bound.
"""
import base64,http.client,json,os,re,socket,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env
from test_sync import Phone

TAIL='127.0.0.2'        # fake tailnet address (loopback)
WIFI='127.0.0.3'        # stand-in Wi-Fi listener (loopback)
REPO=Path(__file__).resolve().parents[2]
GOLDEN=REPO/'android'/'test'/'fixtures'/'windows_pairing_6field.txt'
CODE_283=re.compile(r'^kbpair1\|[0-9a-f]{8,64}\|[\d.]+:\d+\|[A-Za-z0-9+/]{43}=\|[\w .-]{0,40}$')
TAIL_FIELD=re.compile(r'^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+:\d+$')


def request(ip,port,method,path,data=None,raw=None,headers=None,host=None,xkb=True):
 h={'Content-Type':'application/json',**({'X-KB':'1'} if xkb else {}),**(headers or {})}
 h['Host']=host or f'{ip}:{port}'
 body=raw if raw is not None else (json.dumps(data).encode() if data is not None else (b'' if method not in('GET','HEAD') else None))
 c=http.client.HTTPConnection(ip,port,timeout=10)
 try:
  c.request(method,path,body=body,headers=h)
  r=c.getresponse();b=r.read()
  try:b=json.loads(b)
  except ValueError:pass
  return r.status,b
 finally:c.close()


def refused(ip,port):
 try:
  with socket.create_connection((ip,port),timeout=2):return False
 except OSError:return True


class Via:
 """Lets test_sync.Phone talk to one particular listener (Wi-Fi stand-in or tailnet) instead of loopback."""
 def __init__(self,env,ip):self.e=env;self.app=env.app;self.ip=ip
 def post(self,path,data):
  st,b=request(self.ip,self.e.port,'POST',path,data);return st,b,None


class Base(unittest.TestCase):
 """A fresh computer with Phone Access on. tailnet_ip is faked; local_ip answers 'no network' unless a test says otherwise,
 so start_lan can never bind a real address of this PC."""
 def setUp(self):
  self.e=Env('tailscale');self.app=self.e.app;self.port=self.e.port
  self.assertEqual(Path(self.app.ROOT).resolve(),self.e.home.resolve())
  self.assertTrue(str(self.e.home.resolve()).startswith(str(Path(tempfile.gettempdir()).resolve())),'test data must be in a temp folder')
  self.tail=[(TAIL,'ok')];self.detects=0
  def fake():
   self.detects+=1;return self.tail[0]
  for name,value in (('tailnet_ip',fake),('local_ip',lambda:None),('private_lan_ip',lambda:None)):
   p=mock.patch.object(self.app,name,value);p.start();self.addCleanup(p.stop)
  self.addCleanup(self.e.close)
  self.app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
 def lan(self,**kv):self.app.update_settings(lambda s:s.setdefault('lan',{}).update(**kv))
 def cfg(self):return self.app.load_settings().get('lan') or {}
 def wifi(self):
  """A running Wi-Fi listener configured exactly as start_lan does it, but on loopback (TailnetServer only skips
  the slow reverse-DNS lookup of 127.0.0.3)."""
  app=self.app
  srv=app.TailnetServer((WIFI,self.port),app.Handler);srv.remote=True;srv.lan_ip=WIFI;srv.daemon_threads=True
  app.threading.Thread(target=srv.serve_forever,daemon=True).start()
  app.LAN_SERVER.update(srv=srv,ip=WIFI,port=self.port,error=None)
  return srv
 def ts_on(self):
  self.lan(tailscale=True);self.app.start_tailnet()
  self.assertTrue(self.app.TS_SERVER['srv'],self.app.TS_SERVER)
 def t(self,method,path,data=None,**k):return request(TAIL,self.port,method,path,data,**k)


class Detector(unittest.TestCase):
 """tailnet_ip(): stdlib address check plus confirmation by tailscale.exe (ISP CGNAT guard)."""
 @classmethod
 def setUpClass(cls):
  cls.e=Env('tailscale-detect');cls.app=cls.e.app
 @classmethod
 def tearDownClass(cls):cls.e.close()
 def detect(self,exe='C:\\fake\\Tailscale\\tailscale.exe',probe='100.64.0.9',run=None):
  app=self.app
  with mock.patch.object(app,'tailscale_exe',lambda:exe),mock.patch.object(app,'tailnet_probe',lambda:probe),\
       mock.patch.object(app.subprocess,'run',run or (lambda *a,**k:self.fail('tailscale.exe must not run'))):
   return app.tailnet_ip()
 def cli(self,out=b'',code=0,exc=None,seen=None):
  def run(args,**k):
   if seen is not None:seen.append((args,k))
   if exc:raise exc
   return subprocess.CompletedProcess(args,code,stdout=out,stderr=b'')
  return run

 def test_range(self):
  for ip in ('100.64.0.1','100.127.255.254','100.100.100.100',' 100.64.0.1 '):self.assertTrue(self.app.in_tailnet(ip),ip)
  for ip in ('100.63.255.255','100.128.0.1','10.0.0.5','192.168.1.2','127.0.0.2','','  ',None,'::1','fd7a:115c:a1e0::1','100.64.0','garbage','100.64.0.1:8765'):
   self.assertFalse(self.app.in_tailnet(ip),ip)

 def test_not_installed(self):
  self.assertEqual(self.detect(exe=None),(None,'not_installed'))

 def test_cli_confirms_the_address(self):
  seen=[]
  self.assertEqual(self.detect(run=self.cli(b'100.64.0.9\r\nfd7a:115c:a1e0::9\r\n',seen=seen)),('100.64.0.9','ok'))
  args,k=seen[0]
  self.assertEqual(args[1:],['ip','-4']);self.assertEqual(k.get('timeout'),5)
  self.assertEqual(k.get('creationflags'),0x08000000 if os.name=='nt' else 0)

 def test_cli_problems_are_not_connected(self):
  for run in (self.cli(exc=subprocess.TimeoutExpired('tailscale',5)),self.cli(exc=OSError('denied')),self.cli(b'garbage\n'),
              self.cli(b''),self.cli(b'100.64.0.9\n',code=1),self.cli(b'Tailscale is stopped.\n',code=1)):
   self.assertEqual(self.detect(run=run),(None,'not_connected'))

 def test_no_tailnet_address_is_not_connected_without_running_the_cli(self):
  for probe in ('192.168.1.5',None,'100.128.0.1'):self.assertEqual(self.detect(probe=probe),(None,'not_connected'))

 def test_cli_disagreeing_is_mismatch(self):
  self.assertEqual(self.detect(run=self.cli(b'100.64.0.10\n')),(None,'mismatch'))

 def test_cgnat_address_without_confirmation_gets_no_listener(self):
  app=self.app
  app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True,tailscale=True))
  try:
   for exe,run,why in ((None,None,'not_installed'),('C:\\fake\\tailscale.exe',self.cli(b'100.101.1.1\n'),'mismatch'),
                       ('C:\\fake\\tailscale.exe',self.cli(b'',code=1),'not_connected')):
    with mock.patch.object(app,'tailscale_exe',lambda:exe),mock.patch.object(app,'tailnet_probe',lambda:'100.70.1.2'),\
         mock.patch.object(app.subprocess,'run',run or (lambda *a,**k:self.fail('no exe'))),\
         mock.patch.object(app,'TailnetServer',side_effect=AssertionError('must not bind')):
     app.start_tailnet()
    self.assertIsNone(app.TS_SERVER['srv']);self.assertEqual(app.TS_SERVER['reason'],why)
  finally:
   app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=False,tailscale=False));app.stop_tailnet()

 def test_finds_tailscale_exe(self):
  with tempfile.TemporaryDirectory() as d:
   with mock.patch.object(self.app.shutil,'which',lambda name:None),mock.patch.dict(os.environ,{'ProgramFiles':d}):
    self.assertIsNone(self.app.tailscale_exe())
    exe=Path(d)/'Tailscale'/'tailscale.exe';exe.parent.mkdir();exe.write_bytes(b'')
    self.assertEqual(Path(self.app.tailscale_exe()),exe)
   with mock.patch.object(self.app.shutil,'which',lambda name:'D:\\bin\\tailscale.exe'):
    self.assertEqual(self.app.tailscale_exe(),'D:\\bin\\tailscale.exe')

 def test_no_environment_override(self):
  src=(Path(self.app.__file__)).read_text(encoding='utf-8')
  block=src[src.index('def tailnet_ip():'):src.index('def private_lan_ip():')]
  self.assertNotIn('environ',block)


class Lifecycle(Base):
 def test_nothing_binds_unless_phone_access_and_switch_are_on(self):
  app=self.app
  self.lan(enabled=False,tailscale=True);app.start_tailnet()
  self.assertIsNone(app.TS_SERVER['srv']);self.assertTrue(refused(TAIL,self.port))
  self.lan(enabled=True,tailscale=False);app.start_tailnet()
  self.assertIsNone(app.TS_SERVER['srv']);self.assertTrue(refused(TAIL,self.port))
  self.assertEqual(self.detects,0,'with the switch off nothing is detected (tailscale.exe is never run)')
  self.lan(tailscale=True);self.tail[0]=(None,'not_connected');app.start_tailnet()
  self.assertIsNone(app.TS_SERVER['srv']);self.assertEqual(app.TS_SERVER['reason'],'not_connected')
  self.tail[0]=(TAIL,'ok');app.start_tailnet()
  self.assertTrue(app.TS_SERVER['srv']);self.assertFalse(refused(TAIL,self.port))
  self.assertEqual((app.TS_SERVER['ip'],app.TS_SERVER['port']),(TAIL,self.port))

 def test_switch_needs_phone_access(self):
  self.lan(enabled=False)
  st,r,_=self.e.post('/api/lan/tailscale/enable')
  self.assertEqual(st,400);self.assertEqual(r['error'],'Turn on Phone Access first.')
  self.assertFalse(self.cfg().get('tailscale'));self.assertIsNone(self.app.TS_SERVER['srv'])

 def test_switch_routes_are_computer_only(self):
  self.wifi()
  for path in ('/api/lan/tailscale/enable','/api/lan/tailscale/disable'):
   self.assertFalse(self.app.remote_allowed('POST',path))
   self.assertTrue(path.startswith(self.app.LOCAL_ONLY_PREFIX))
   st,_=request(WIFI,self.port,'POST',path)
   self.assertEqual(st,401,'a phone browser cannot reach the switch')
  self.assertFalse(self.cfg().get('tailscale'))

 def test_enable_and_disable_through_the_switch(self):
  app=self.app;self.wifi()
  st,s,_=self.e.post('/api/lan/tailscale/enable')
  self.assertEqual(st,200,s);self.assertTrue(self.cfg()['tailscale'])
  self.assertEqual({k:s['tailscale'][k] for k in('enabled','running','ip','port','reason','error','ip_changed','pair_tail')},
                   {'enabled':True,'running':True,'ip':TAIL,'port':self.port,'reason':'ok','error':None,'ip_changed':False,'pair_tail':True})
  self.assertEqual(self.t('POST','/api/sync',{'v':1,'d':'00'*16,'n':'','c':''})[0],401,'the tailnet listener answers sync')
  phone=Phone(self.e);self.assertEqual(phone.pair()[0],200)
  st,s,_=self.e.post('/api/lan/tailscale/disable')
  self.assertEqual(st,200);self.assertFalse(self.cfg()['tailscale'])
  self.assertEqual((s['tailscale']['enabled'],s['tailscale']['running'],s['tailscale']['reason']),(False,False,None))
  self.assertTrue(refused(TAIL,self.port),'turning the switch off closes the socket')
  self.assertEqual(request(WIFI,self.port,'GET','/health')[0],200,'the Wi-Fi listener still serves')
  self.assertTrue(app.LAN_SERVER['srv'])
  self.assertEqual(phone.call('hello')[0],200,'phones stay paired and keep syncing')
  self.assertFalse(any(d.get('revoked_at') for d in app.SYNC.devices()))

 def test_phone_access_off_closes_both_listeners(self):
  app=self.app;self.wifi();self.ts_on()
  st,s,_=self.e.post('/api/lan/disable')
  self.assertEqual(st,200);self.assertFalse(s['enabled'])
  self.assertTrue(refused(TAIL,self.port));self.assertTrue(refused(WIFI,self.port))
  self.assertIsNone(app.TS_SERVER['srv']);self.assertIsNone(app.LAN_SERVER['srv'])
  self.assertTrue(self.cfg()['tailscale'],'the switch is remembered for the next time Phone Access is on')

 def test_network_watch_moves_only_the_tailnet_listener_and_keeps_the_pairing_code(self):
  app=self.app;wifi=self.wifi();self.ts_on()
  k=app.SYNC.pair_start();pairing=app.SYNC.pairing
  self.tail[0]=('127.0.0.4','ok');app.network_tick()
  self.assertEqual(app.TS_SERVER['ip'],'127.0.0.4');self.assertFalse(refused('127.0.0.4',self.port));self.assertTrue(refused(TAIL,self.port))
  self.assertIs(app.SYNC.pairing,pairing,'a tailnet-only rebind never cancels the QR code on screen')
  self.assertIs(app.LAN_SERVER['srv'],wifi,'the Wi-Fi listener was not restarted')
  app.TS_SERVER['srv'].shutdown();app.TS_SERVER['srv'].server_close();app.TS_SERVER['srv']=None   # listener died
  app.network_tick()
  self.assertTrue(app.TS_SERVER['srv'],'a dead listener is retried');self.assertIs(app.SYNC.pairing,pairing)
  self.tail[0]=(None,'not_connected');app.network_tick()
  self.assertIsNone(app.TS_SERVER['srv']);self.assertEqual(app.TS_SERVER['reason'],'not_connected');self.assertIs(app.SYNC.pairing,pairing)
  self.assertEqual(k['id'],pairing['id'])
  self.lan(tailscale=False);n=self.detects;app.network_tick();self.assertEqual(self.detects,n,'switch off: the watch does nothing')

 def test_start_lan_early_returns_still_start_tailnet(self):
  app=self.app;self.lan(tailscale=True)
  app.start_lan()   # local_ip: no network
  self.assertIsNone(app.LAN_SERVER['srv']);self.assertIn('connected to a network',app.LAN_SERVER['error'])
  self.assertTrue(app.TS_SERVER['srv'],'Tailscale serves although Wi-Fi did not start')
  with mock.patch.object(app,'local_ip',lambda:'203.0.113.7'):   # documentation address: the bind fails
   app.start_lan()
  self.assertIsNone(app.LAN_SERVER['srv']);self.assertTrue(app.LAN_SERVER['error'].startswith('Phone access couldn'))
  self.assertTrue(app.TS_SERVER['srv'])
  app.stop_lan();self.assertIsNone(app.TS_SERVER['srv']);self.assertTrue(refused(TAIL,self.port))

 def test_bind_error_is_reported_and_retried(self):
  app=self.app;self.lan(tailscale=True);self.tail[0]=('203.0.113.9','ok')
  app.start_tailnet()
  self.assertIsNone(app.TS_SERVER['srv']);self.assertEqual(app.TS_SERVER['reason'],'bind_error');self.assertTrue(app.TS_SERVER['error'])
  st,s,_=self.e.get('/api/lan')
  self.assertEqual((s['tailscale']['running'],s['tailscale']['reason']),(False,'bind_error'))
  self.tail[0]=(TAIL,'ok');app.network_tick();self.assertTrue(app.TS_SERVER['srv'])

 def test_address_change_is_remembered_until_a_new_qr_pairing(self):
  app=self.app;self.wifi();self.ts_on()
  self.assertEqual(self.cfg().get('tailscale_ip'),TAIL);self.assertNotIn('tailscale_ip_changed_at',self.cfg())
  self.tail[0]=('127.0.0.4','ok');app.network_tick()
  self.assertEqual(self.cfg()['tailscale_ip'],'127.0.0.4');self.assertTrue(self.cfg().get('tailscale_ip_changed_at'))
  self.assertTrue(self.e.get('/api/lan')[1]['tailscale']['ip_changed'])
  st,d,_=self.e.post('/api/lan/sync/pair');self.assertEqual(st,200)
  self.assertEqual(d['text'].split('|')[5],f'127.0.0.4:{self.port}')
  phone=Phone(Via(self.e,'127.0.0.4'))
  self.assertEqual(phone.pair(d['text'].split('|')[3])[0],200)
  self.assertNotIn('tailscale_ip_changed_at',self.cfg());self.assertFalse(self.e.get('/api/lan')[1]['tailscale']['ip_changed'])


class Gate(Base):
 def setUp(self):
  super().setUp();self.ts_on()

 def test_only_sealed_sync_is_reachable(self):
  for method,path,data in (('GET','/',None),('GET','/login',None),('POST','/api/login',{'passcode':'whatever-123','device':'x'}),
                           ('GET','/health',None),('GET','/static/app.js',None),('GET','/api/sync',None),('HEAD','/',None),
                           ('GET','/api/info',None),('GET','/api/lan',None),('POST','/api/lan/tailscale/disable',{}),('POST','/api/lan/disable',{}),
                           ('POST','/__quit',{}),('POST','/api/expenses',{}),('GET','/favicon.svg',None),('PUT','/api/expense/x',{}),
                           ('DELETE','/api/expense/x',None),('GET','/index.html',None),('GET','/export.xlsx',None)):
   st,_=self.t(method,path,data)
   self.assertEqual(st,404,f'{method} {path}')
  self.assertTrue(self.cfg()['enabled']);self.assertTrue(self.cfg()['tailscale']);self.assertTrue(self.app.TS_SERVER['srv'])

 def test_host_xkb_and_origin_checks(self):
  for host in ('127.0.0.1','localhost','pc.tail1234.ts.net',f'pc.tail1234.ts.net:{self.port}','evil.example'):
   self.assertEqual(self.t('POST','/api/sync',{'v':1},host=host)[0],403,host)
  self.assertEqual(self.t('POST','/api/sync',{'v':1},xkb=False)[0],403)
  self.assertEqual(self.t('POST','/api/sync',{'v':1},headers={'Origin':'http://evil.example'})[0],403)

 def test_good_request_reaches_the_sync_engine(self):
  seen=[]
  def handle(env,ip='?'):seen.append(env);return 200,{'probe':True}
  with mock.patch.object(self.app.SYNC,'handle',handle):
   st,r=self.t('POST','/api/sync',{'v':1,'d':'ab','n':'x','c':'y'})
  self.assertEqual((st,r),(200,{'probe':True}));self.assertEqual(seen,[{'v':1,'d':'ab','n':'x','c':'y'}])


class SyncRoute(Base):
 def setUp(self):
  super().setUp();self.ts_on()

 def test_switch_off_while_socket_is_up_answers_tailscale_off(self):
  self.lan(tailscale=False)
  st,r=self.t('POST','/api/sync',{'v':1,'d':'00'*16,'n':'AAAA','c':'AAAA'})
  self.assertEqual((st,r.get('error')),(503,'tailscale_off'),'not disabled: the phone must fall back to Wi-Fi')

 def test_phone_access_off_answers_disabled(self):
  self.lan(enabled=False)
  st,r=self.t('POST','/api/sync',{'v':1})
  self.assertEqual((st,r.get('error')),(403,'disabled'))

 def test_pin_pairing_is_refused_on_the_tailnet(self):
  app=self.app;k=app.SYNC.pair_start();code=app.SYNC.pin_start(k['id'])['code']
  before=json.dumps({**app.SYNC.pairing['pin'],'expires':0},default=str)
  for op in ('offer','reveal','confirm','finish'):
   st,r=self.t('POST','/api/sync',{'v':1,'pin':op,'commit':base64.b64encode(os.urandom(32)).decode(),'id':'x'})
   self.assertEqual((st,r.get('error')),(403,'pin_lan_only'),op)
  self.assertEqual(json.dumps({**app.SYNC.pairing['pin'],'expires':0},default=str),before,'PIN state untouched')
  self.assertEqual(app.SYNC.pairing['pin']['attempts'],0);self.assertEqual(app.SYNC.pairing['pin']['code'],code)
  st,r,_=self.e.post('/api/sync',{'v':1,'pin':'offer','commit':base64.b64encode(os.urandom(32)).decode()})
  self.assertEqual(st,200,'the same offer still works on the computer and Wi-Fi listeners');self.assertEqual(app.SYNC.pairing['pin']['attempts'],1)


class EndToEnd(Base):
 def test_qr_pairing_and_sync_over_the_tailnet_share_one_engine(self):
  app=self.app;self.wifi();self.ts_on()
  st,d,_=self.e.post('/api/lan/sync/pair');self.assertEqual(st,200,d)
  p=d['text'].split('|')
  self.assertEqual(len(p),6);self.assertTrue(d['tailscale'])
  self.assertEqual((p[0],p[2],p[5]),('kbpair1',f'{WIFI}:{self.port}',f'{TAIL}:{self.port}'))
  phone=Phone(Via(self.e,TAIL))
  st,r=phone.pair(p[3]);self.assertEqual(st,200,r);self.assertEqual(r['server_id'],p[1])
  st,h=phone.call('hello');self.assertEqual(st,200,h);self.assertEqual(h['server_id'],p[1])
  st,pulled=phone.call('pull',{'ledgers':{}});self.assertEqual(st,200,pulled);self.assertIn('changed',pulled)
  # one SYNC object: a counter used on the Wi-Fi listener is a replay on the tailnet listener
  env=phone.seal('hello',{})
  self.assertEqual(request(WIFI,self.port,'POST','/api/sync',env)[0],200)
  self.assertEqual(request(TAIL,self.port,'POST','/api/sync',env)[0],409)
  # the device's last route comes from the address saved on each sync
  dev=next(x for x in self.e.get('/api/lan')[1]['sync_devices'] if x['id']==phone.id)
  self.assertEqual(dev['last_route'],'wifi')
  def move(s):
   for x in s['sync']['devices']:
    if x['id']==phone.id:x['ip']='100.64.0.10'
  app.update_settings(move)
  dev=next(x for x in self.e.get('/api/lan')[1]['sync_devices'] if x['id']==phone.id)
  self.assertEqual(dev['last_route'],'tailscale')
  app.SYNC.revoke(phone.id)
  st,r=phone.call('hello');self.assertEqual((st,r.get('error')),(403,'revoked'))

 def test_pair_code_format(self):
  app=self.app;self.wifi()
  st,d,_=self.e.post('/api/lan/sync/pair');self.assertEqual(st,200)
  self.assertEqual(len(d['text'].split('|')),5);self.assertFalse(d['tailscale'])
  self.assertRegex(d['text'],CODE_283)
  k={'server_id':d['text'].split('|')[1],'key':d['text'].split('|')[3]}
  old='|'.join(['kbpair1',k['server_id'],f"{app.LAN_SERVER['ip']}:{app.LAN_SERVER['port']}",k['key'],re.sub(r'[^\w .-]','',socket.gethostname())[:40]])
  self.assertEqual(d['text'],old,'switch off: byte-for-byte the 2.8.3 code')
  self.assertIsNone(app.tail_address())
  saved=dict(app.TS_SERVER)
  try:   # a real-range address for the format check only; nothing is bound
   app.TS_SERVER.update(srv=object(),ip='100.64.0.10',port=8765)
   self.assertRegex(app.tail_address(),TAIL_FIELD)
   app.TS_SERVER.update(ip='100.127.255.254');self.assertRegex(app.tail_address(),TAIL_FIELD)
   app.TS_SERVER.update(srv=None);self.assertIsNone(app.tail_address(),'never a value while the listener is down')
  finally:app.TS_SERVER.clear();app.TS_SERVER.update(saved)

 def test_golden_code_for_android(self):
  key=base64.b64encode(bytes(range(32))).decode()
  with mock.patch.object(self.app.socket,'gethostname',lambda:'Home-PC'):
   code=self.app.pair_code({'server_id':'0123456789abcdef','key':key},'192.168.1.20',8765,'100.64.0.10:8765')
   five=self.app.pair_code({'server_id':'0123456789abcdef','key':key},'192.168.1.20',8765)
  self.assertEqual(code,GOLDEN.read_text(encoding='utf-8').strip(),'android/test/tailscale_pairing.mjs parses this exact code')
  self.assertRegex(code.split('|')[5],TAIL_FIELD)
  self.assertEqual(code,five+'|100.64.0.10:8765');self.assertRegex(five,CODE_283)


class ExitNode(Base):
 def test_exit_node_uses_the_wifi_address(self):
  app=self.app
  with mock.patch.object(app,'local_ip',lambda:'100.64.0.10'):
   self.tail[0]=('100.64.0.10','ok')
   with mock.patch.object(app,'private_lan_ip',lambda:'192.168.50.7'):
    self.assertEqual(app.lan_address(),('192.168.50.7','100.64.0.10'))
   self.tail[0]=(None,'not_installed')   # an ISP CGNAT address, not Tailscale: unchanged behaviour
   self.assertEqual(app.lan_address(),('100.64.0.10',None))
   self.tail[0]=('100.101.0.1','ok')
   self.assertEqual(app.lan_address(),('100.64.0.10',None))

 def test_only_tailscale_network_reports_wifi_error_and_pauses_tailnet(self):
  app=self.app;self.lan(tailscale=True)
  with mock.patch.object(app,'local_ip',lambda:'100.64.0.10'),mock.patch.object(app,'ThreadingHTTPServer',side_effect=AssertionError('must not bind')),       mock.patch.object(app,'TailnetServer',side_effect=AssertionError('must not bind')):
   self.tail[0]=('100.64.0.10','ok');app.start_lan()
  self.assertIsNone(app.LAN_SERVER['srv'])
  self.assertEqual(app.LAN_SERVER['error'],'Phone access found only the Tailscale network; connect to Wi-Fi.')
  self.assertIsNone(app.TS_SERVER['srv']);self.assertEqual(app.TS_SERVER['reason'],'exit_node')
  self.assertEqual(self.e.get('/api/lan')[1]['tailscale']['reason'],'exit_node')

 def test_fallback_bind_and_collision_never_bind_the_tailnet(self):
  app=self.app;self.lan(tailscale=True)
  with mock.patch.object(app,'local_ip',lambda:'100.64.0.10'),mock.patch.object(app,'private_lan_ip',lambda:'203.0.113.7'),       mock.patch.object(app,'TailnetServer',side_effect=AssertionError('must not bind the tailnet')):
   self.tail[0]=('100.64.0.10','ok');app.start_lan()
  self.assertIsNone(app.LAN_SERVER['srv']);self.assertTrue(app.LAN_SERVER['error'].startswith('Phone access couldn'),'the Wi-Fi fallback was tried')
  self.assertIsNone(app.TS_SERVER['srv']);self.assertEqual(app.TS_SERVER['reason'],'exit_node')
  app.LAN_SERVER.update(exit_node=None,ip=TAIL)   # same address as the Wi-Fi listener: never a second bind
  self.tail[0]=(TAIL,'ok');app.start_tailnet()
  self.assertIsNone(app.TS_SERVER['srv']);self.assertEqual(app.TS_SERVER['reason'],'exit_node')

 def test_exit_node_on_and_off_through_network_watch(self):
  app=self.app;wifi=self.wifi();self.ts_on();pairing=app.SYNC.pair_start()['id']
  with mock.patch.object(app,'local_ip',lambda:'100.64.0.10'),mock.patch.object(app,'private_lan_ip',lambda:WIFI):
   self.tail[0]=('100.64.0.10','ok');app.network_tick()
   self.assertIs(app.LAN_SERVER['srv'],wifi);self.assertEqual(app.LAN_SERVER['exit_node'],'100.64.0.10')
   self.assertIsNone(app.TS_SERVER['srv']);self.assertEqual(app.TS_SERVER['reason'],'exit_node')
   self.assertFalse(self.e.get('/api/lan')[1]['ip_changed'],'the exit node is not shown as a Wi-Fi address change')
  with mock.patch.object(app,'local_ip',lambda:WIFI):
   self.tail[0]=(TAIL,'ok');app.network_tick()
  self.assertIs(app.LAN_SERVER['srv'],wifi);self.assertIsNone(app.LAN_SERVER['exit_node'])
  self.assertTrue(app.TS_SERVER['srv']);self.assertEqual(app.SYNC.pairing['id'],pairing)


class Safety(Base):
 def test_work_sentinel_survives_every_cycle_and_nothing_else_starts(self):
  app=self.app;sentinel=app.WORK/'sentinel-do-not-delete.txt';sentinel.write_text('keep me',encoding='utf-8')
  with mock.patch.object(app,'setup',side_effect=AssertionError('setup() must never run again')),\
       mock.patch.object(app.subprocess,'Popen',side_effect=AssertionError('no second process')),\
       mock.patch.object(app.subprocess,'run',side_effect=AssertionError('no process')):
   self.wifi()
   for i in range(2):
    self.assertEqual(self.e.post('/api/lan/tailscale/enable')[0],200)
    self.tail[0]=(f'127.0.0.{4+i}','ok');app.network_tick()
    st,d,_=self.e.post('/api/lan/sync/pair');self.assertEqual(st,200)
    phone=Phone(Via(self.e,app.TS_SERVER['ip']));self.assertEqual(phone.pair(d['text'].split('|')[3])[0],200)
    self.assertEqual(phone.call('hello')[0],200)
    self.assertEqual(self.e.post('/api/lan/tailscale/disable')[0],200)
    self.tail[0]=(TAIL,'ok')
   self.assertEqual(self.e.post('/api/lan/disable')[0],200)
  self.assertEqual(sentinel.read_text(encoding='utf-8'),'keep me')


if __name__=='__main__':
 unittest.main()
