"""KharchaBook software updates — signed, verified, offline-friendly.

Trust model
  * The publisher signs the update manifest with an Ed25519 private key (kept offline by the
    publisher). Only the PUBLIC keys in TRUSTED_KEYS are built into the app.
  * Nothing from an update source is trusted until the manifest signature verifies. The
    manifest then pins each installer's exact SHA-256 and size.
  * The installer is copied into the app's private Updates folder and re-hashed there; only that
    verified copy is ever executed — never a file straight from a shared folder.
  * No downgrades: only versions newer than the running one are offered, a release must support
    the current data format, and a manifest older than the last one seen (replay) is rejected.

Sources ("providers") share one interface, so moving from a Google Drive folder to HTTPS
hosting needs no UI changes:  FolderProvider(path)  ·  HttpsProvider(base_url)
"""
import os,re,json,base64,hashlib,shutil,tempfile,datetime,urllib.request,urllib.parse,ssl
from pathlib import Path

MANIFEST='kharchabook-updates.json'
SIGNATURE=MANIFEST+'.sig'
FORMAT='kharchabook-update-manifest'
MAX_MANIFEST=1_000_000
MAX_INSTALLER=600*1024*1024
SAFE_NAME=re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.exe$')
CHANNELS=('stable','beta')

# Publisher public keys (base64, raw Ed25519). Add a new key here BEFORE retiring an old one.
TRUSTED_KEYS=['QjWdchHfnKln5Wr1qf4xVYg9ku8WbxjeFdukqQhFVGI=']

class UpdateError(Exception):pass

def vtuple(v):
 m=re.match(r'^\s*(\d+)\.(\d+)\.(\d+)(?:[-.]?(beta|rc|b)\.?(\d+))?\s*$',str(v or ''))
 if not m:raise UpdateError(f'Invalid version “{v}”.')
 pre=({'beta':0,'b':0,'rc':1}[m.group(4)],int(m.group(5) or 0)) if m.group(4) else (2,0)   # beta < rc < final (L7)
 return (int(m.group(1)),int(m.group(2)),int(m.group(3)))+pre

def sha256_file(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()

# ---------------------------------------------------------------------------
# providers
# ---------------------------------------------------------------------------
class FolderProvider:
 kind='folder'
 def __init__(self,folder):
  self.folder=Path(folder) if folder else None
 def describe(self):return str(self.folder or '')
 def signature(self):
  sg=self.folder/SIGNATURE if self.folder else None
  return sg.read_bytes()[:10_000] if sg and sg.is_file() else None
 def manifest(self):
  if not self.folder or not self.folder.is_dir():raise UpdateError('The update folder can’t be reached. If it’s on Google Drive, make sure Google Drive for Desktop is running.')
  m=self.folder/MANIFEST;sg=self.folder/SIGNATURE
  if not m.is_file():raise UpdateError('No update information was found in the update folder.')
  if not sg.is_file():raise UpdateError('The update information isn’t signed, so it was ignored.')
  if m.stat().st_size>MAX_MANIFEST:raise UpdateError('The update information is too large.')
  return m.read_bytes(),sg.read_bytes()
 def fetch(self,name,dest,progress=None):
  src=self.folder/name
  if not src.is_file():raise UpdateError('The installer named in the update information is missing.')
  total=src.stat().st_size;done=0
  with open(src,'rb') as fi,open(dest,'wb') as fo:
   for b in iter(lambda:fi.read(1<<20),b''):
    fo.write(b);done+=len(b)
    if done>MAX_INSTALLER:raise UpdateError('The installer is too large.')
    if progress:progress(done,total)

class HttpsRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  if urllib.parse.urlsplit(newurl).scheme.lower()!='https':raise UpdateError('An update redirect tried to leave HTTPS.')
  return super().redirect_request(req,fp,code,msg,headers,newurl)

def https_feed(url):
 url=(url or '').strip().rstrip('/')
 u=urllib.parse.urlsplit(url)
 if u.scheme.lower()!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:
  raise UpdateError('Enter an HTTPS update address without sign-in details.')
 if u.netloc.lower()=='github.com' and re.fullmatch(r'/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',u.path):
  return url+'/releases/latest/download'
 return url

class HttpsProvider:
 kind='https'
 def __init__(self,url):
  self.url=https_feed(url)
  self.opener=urllib.request.build_opener(HttpsRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
 def describe(self):return self.url
 def _get(self,path,limit):
  try:
   with self.opener.open(self.url+'/'+path,timeout=20) as r:
    data=r.read(limit+1)
  except Exception as e:raise UpdateError('Can’t reach the update server ('+str(e)[:80]+').')
  if len(data)>limit:raise UpdateError('Update information is too large.')
  return data
 def manifest(self):return self._get(MANIFEST,MAX_MANIFEST),self._get(SIGNATURE,10_000)
 def signature(self):return self._get(SIGNATURE,10_000)
 def fetch(self,name,dest,progress=None):
  try:
   with self.opener.open(self.url+'/'+name,timeout=60) as r,open(dest,'wb') as fo:
    total=int(r.headers.get('Content-Length') or 0);done=0
    for b in iter(lambda:r.read(1<<20),b''):
     fo.write(b);done+=len(b)
     if done>MAX_INSTALLER:raise UpdateError('The installer is too large.')
     if progress:progress(done,total)
  except UpdateError:raise
  except Exception as e:raise UpdateError('Download failed ('+str(e)[:80]+').')

def make_provider(cfg):
 if cfg.get('source')=='https':return HttpsProvider(cfg.get('url'))
 return FolderProvider(cfg.get('folder'))

# ---------------------------------------------------------------------------
# verification
# ---------------------------------------------------------------------------
def verify_manifest(data,sig,keys=None):
 from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
 from cryptography.exceptions import InvalidSignature
 try:sigb=base64.b64decode(sig.strip(),validate=True)
 except Exception:raise UpdateError('The update signature is unreadable.')
 ok=False
 for k in(keys or TRUSTED_KEYS):
  try:Ed25519PublicKey.from_public_bytes(base64.b64decode(k)).verify(sigb,data);ok=True;break
  except (InvalidSignature,ValueError):continue
 if not ok:raise UpdateError('The update information is not signed by the Diwan-e-Hisaab publisher, so it was refused.')
 try:man=json.loads(data.decode('utf-8'))
 except Exception:raise UpdateError('The update information is unreadable.')
 if man.get('format')!=FORMAT or not isinstance(man.get('releases'),list) or not isinstance(man.get('sequence'),int):
  raise UpdateError('The update information has an unknown format.')
 for r in man['releases']:
  if not isinstance(r,dict) or r.get('channel') not in CHANNELS or not SAFE_NAME.match(str(r.get('installer',''))) \
     or not re.fullmatch(r'[0-9a-f]{64}',str(r.get('sha256',''))) or not isinstance(r.get('size'),int) or r['size']<=0 or r['size']>MAX_INSTALLER:
   raise UpdateError('The update information contains an invalid release entry.')
  vtuple(r.get('version'))
 return man

def select_release(man,channel,current,schema_version,last_sequence=0):
 if man['sequence']<int(last_sequence or 0):
  raise UpdateError('The update information is older than what this computer has already seen, so it was ignored.')
 allowed=('stable',) if channel!='beta' else ('stable','beta')
 cur=vtuple(current);best=None
 for r in man['releases']:
  if r['channel'] not in allowed:continue
  v=vtuple(r['version'])
  if v<=cur:continue                                   # never offer the same or an older version
  if r.get('min_version') and cur<vtuple(r['min_version']):continue
  if int(r.get('schema',schema_version))<int(schema_version):continue   # would not understand our data
  if best is None or v>vtuple(best['version']):best=r
 return best

def stage(provider,release,folder,progress=None):
 """Copy the installer into our private folder and verify size + SHA-256 there."""
 folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
 for old in folder.glob('*.exe'):
  try:old.unlink()
  except Exception:pass
 dest=folder/release['installer'];part=folder/(release['installer']+'.part')
 try:
  provider.fetch(release['installer'],part,progress)
  if part.stat().st_size!=release['size']:raise UpdateError('The downloaded installer has the wrong size, so it was discarded.')
  if sha256_file(part)!=release['sha256']:raise UpdateError('The installer failed its integrity check (SHA-256), so it was discarded.')
  os.replace(part,dest)
 finally:
  if part.exists():
   try:part.unlink()
   except Exception:pass
 return dest

def write_update_script(installer,inst_dir,result_file,version,tray=False):
 """A tiny helper that runs after KharchaBook exits: runs the verified installer silently,
 records the result and re-opens KharchaBook (the new version, or the old one if it failed).
 Returns (script, env). cmd.exe reads a batch file in the console code page, so a path with a
 non-ASCII letter (a user named Müller, an Urdu name) written into the file is misread and the
 installer never runs (M10). The file holds plain ASCII only; the paths travel in the environment
 (Unicode on Windows). Start it with helper_command(script) and env=env."""
 script=Path(tempfile.gettempdir())/f'kharchabook-update-{version}.cmd'
 script.write_text('''@echo off
setlocal
ping -n 3 127.0.0.1 >nul
"%KB_INSTALLER%" /S
set RC=%ERRORLEVEL%
>"%KB_RESULT%" echo %RC%
start "" "%KB_INST%\\KharchaBook.exe" %KB_ARGS%
endlocal
''',encoding='ascii',newline='\r\n')
 return script,helper_env(KB_INSTALLER=installer,KB_RESULT=result_file,KB_INST=inst_dir,**({'KB_ARGS':'--tray'} if tray else {}))

def helper_env(**values):
 """The environment for a helper script: this process's environment plus the given values (paths
 or plain text), so the script itself never contains a non-ASCII path. cmd expands %NAME% once,
 so a value is never read as commands; only a quote or a line break could end the quoted text."""
 env=dict(os.environ)
 for k,v in values.items():
  v=str(v)
  if not v or any(ch in v for ch in '"\r\n'):raise UpdateError('The update helper cannot use this folder name.')
  env[k]=v
 return env

def helper_command(script):
 return ['cmd','/d','/c',str(script)]
