"""Disposable KharchaBook Lite server for Android sync tests. Uses a fresh temporary data
folder; never touches the real one. Commands on stdin: pair | pin | pin-approve <session> | quit"""
import sys,os,json,tempfile,threading
from pathlib import Path
win=Path(sys.argv[1]).resolve()
home=Path(tempfile.mkdtemp(prefix='kb-android-test-'))
os.environ['KHARCHABOOK_HOME']=str(home)
sys.path.insert(0,str(win))
import app
app.setup()
downloads=home/'saved-files';downloads.mkdir(exist_ok=True);app.downloads_dir=lambda:downloads
srv=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);srv.remote=False;srv.daemon_threads=True
app.MAIN['port']=srv.server_address[1]
app.LAN_SERVER.update(srv=srv,ip='127.0.0.1',port=srv.server_address[1],discovery=True)
threading.Thread(target=srv.serve_forever,daemon=True).start()
app.update_settings(lambda s:s.setdefault('lan',{}).update(enabled=True))
print(json.dumps({'port':srv.server_address[1],'home':str(home),'version':app.VERSION}),flush=True)
for line in sys.stdin:
 cmd=line.strip()
 if cmd=='pair':
  k=app.SYNC.pair_start();print(json.dumps({'text':'|'.join(['kbpair1',k['server_id'],f"{sys.argv[2] if len(sys.argv)>2 else '10.0.0.5'}:{srv.server_address[1]}",k['key'],'Test PC'])}),flush=True)
 elif cmd=='pin':
  k=app.SYNC.pair_start();print(json.dumps({'session':k['id'],'code':app.SYNC.pin_start(k['id'])['code']}),flush=True)
 elif cmd.startswith('pin-approve '):
  st=app.SYNC.pin_status(cmd.split(' ',1)[1])
  if st.get('state')=='confirm':app.SYNC.pin_decide(st['id'],True)
  print(json.dumps(st),flush=True)
 elif cmd.startswith('creation-times '):
  updates=json.loads(cmd.removeprefix('creation-times '))
  with app.store.connect(app.DB) as connection:
   connection.executemany('UPDATE expenses SET created_at=? WHERE id=?',updates)
  print(json.dumps({'ok':True}),flush=True)
 elif cmd=='quit':break
srv.shutdown()
