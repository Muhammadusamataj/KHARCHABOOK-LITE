#!/usr/bin/env python3
"""KharchaBook release tool — sign and publish updates.

  python release_tool.py keygen   --out my-signing-key.pem [--passphrase]
  python release_tool.py publish  --key KEY.pem --installer dist/KharchaBook-Lite-Setup-2.2.1.exe
                                  --version 2.2.1 --channel beta --notes notes.txt --dest "G:\\My Drive\\KharchaBook Updates"
  python release_tool.py promote  --key KEY.pem --version 2.2.1 --dest FOLDER        (beta -> stable)
  python release_tool.py withdraw --key KEY.pem --version 2.2.1 --dest FOLDER
  python release_tool.py verify   --dest FOLDER

The private key never leaves the publisher's computer. Apps only contain the public key.
Every change bumps the manifest "sequence"; apps refuse a manifest older than one they have seen.
"""
import argparse,base64,datetime,getpass,hashlib,json,os,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import updates,store
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

def load_key(path):
 data=Path(path).read_bytes();pw=None
 if b'ENCRYPTED' in data:pw=(os.environ.get('KB_SIGNING_PASSPHRASE') or getpass.getpass('Signing key passphrase: ')).encode()
 return serialization.load_pem_private_key(data,password=pw)

def pub_b64(key):
 return base64.b64encode(key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)).decode()

def read_manifest(dest,key):
 m=Path(dest)/updates.MANIFEST;s=Path(dest)/updates.SIGNATURE
 if not m.exists():return {'format':updates.FORMAT,'product':'KharchaBook Lite','sequence':0,'releases':[]}
 return updates.verify_manifest(m.read_bytes(),s.read_bytes(),[pub_b64(key)])   # refuse to extend a tampered manifest

def write_manifest(dest,man,key):
 man['sequence']=int(man.get('sequence',0))+1
 man['issued_at']=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
 man['releases'].sort(key=lambda r:updates.vtuple(r['version']),reverse=True)
 data=json.dumps(man,indent=1,ensure_ascii=False).encode('utf-8')
 sig=base64.b64encode(key.sign(data))
 d=Path(dest)
 (d/(updates.MANIFEST+'.tmp')).write_bytes(data);(d/(updates.SIGNATURE+'.tmp')).write_bytes(sig)
 os.replace(d/(updates.SIGNATURE+'.tmp'),d/updates.SIGNATURE);os.replace(d/(updates.MANIFEST+'.tmp'),d/updates.MANIFEST)
 updates.verify_manifest(data,sig,[pub_b64(key)])
 print(f'Manifest sequence {man["sequence"]} written to {d}')

def cmd_keygen(a):
 k=Ed25519PrivateKey.generate()
 enc=serialization.BestAvailableEncryption(getpass.getpass('New passphrase: ').encode()) if a.passphrase else serialization.NoEncryption()
 Path(a.out).write_bytes(k.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,enc))
 print('Private key written to',a.out,'— keep it secret and backed up offline.')
 print('Public key (add to TRUSTED_KEYS in updates.py, then rebuild):',pub_b64(k))

def cmd_publish(a):
 key=load_key(a.key)
 if pub_b64(key) not in updates.TRUSTED_KEYS:print('WARNING: this key is not in updates.TRUSTED_KEYS — apps will refuse this update.')
 src=Path(a.installer);name=src.name
 if not updates.SAFE_NAME.match(name):sys.exit('Installer file name must be simple, e.g. KharchaBook-Lite-Setup-2.2.1.exe')
 updates.vtuple(a.version)
 dest=Path(a.dest);dest.mkdir(parents=True,exist_ok=True)
 man=read_manifest(dest,key)
 sha=updates.sha256_file(src)
 tmp=dest/(name+'.part');shutil.copyfile(src,tmp)
 if updates.sha256_file(tmp)!=sha:sys.exit('Copy verification failed.')
 os.replace(tmp,dest/name)
 notes=Path(a.notes).read_text(encoding='utf-8') if a.notes and Path(a.notes).exists() else (a.notes or '')
 rel={'version':a.version,'channel':a.channel,'installer':name,'sha256':sha,'size':src.stat().st_size,
      'released':datetime.date.today().isoformat(),'notes':notes.strip(),'schema':int(a.schema),**({'min_version':a.min_version} if a.min_version else {})}
 man['releases']=[r for r in man['releases'] if r['version']!=a.version]+[rel]
 write_manifest(dest,man,key);print(f'Published {a.version} to {a.channel}.')

def cmd_promote(a):
 key=load_key(a.key);man=read_manifest(a.dest,key);hit=False
 for r in man['releases']:
  if r['version']==a.version:r['channel']='stable';hit=True
 if not hit:sys.exit('Version not found in the manifest.')
 write_manifest(a.dest,man,key);print(f'{a.version} is now on Stable.')

def cmd_withdraw(a):
 key=load_key(a.key);man=read_manifest(a.dest,key);n=len(man['releases'])
 man['releases']=[r for r in man['releases'] if r['version']!=a.version]
 if len(man['releases'])==n:sys.exit('Version not found.')
 write_manifest(a.dest,man,key);print(f'{a.version} withdrawn (installer file left in place).')

def cmd_verify(a):
 d=Path(a.dest);keys=[pub_b64(load_key(a.key))] if a.key else None
 man=updates.verify_manifest((d/updates.MANIFEST).read_bytes(),(d/updates.SIGNATURE).read_bytes(),keys)
 print('Signature OK · sequence',man['sequence'])
 bad=0
 for r in man['releases']:
  f=d/r['installer'];ok=f.exists() and f.stat().st_size==r['size'] and updates.sha256_file(f)==r['sha256']
  bad+=not ok;print(f"  {r['version']:<12} {r['channel']:<7} {r['installer']}  {'OK' if ok else 'MISSING/CHANGED'}")
 sys.exit(1 if bad else 0)

p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter);sp=p.add_subparsers(dest='cmd',required=True)
k=sp.add_parser('keygen');k.add_argument('--out',required=True);k.add_argument('--passphrase',action='store_true');k.set_defaults(f=cmd_keygen)
u=sp.add_parser('publish');u.add_argument('--key',required=True);u.add_argument('--installer',required=True);u.add_argument('--version',required=True)
u.add_argument('--channel',choices=updates.CHANNELS,default='beta');u.add_argument('--notes',default='');u.add_argument('--dest',required=True)
u.add_argument('--min-version',default=None);u.add_argument('--schema',default=str(store.SCHEMA_VERSION),help='data format version the release understands');u.set_defaults(f=cmd_publish)
pr=sp.add_parser('promote');pr.add_argument('--key',required=True);pr.add_argument('--version',required=True);pr.add_argument('--dest',required=True);pr.set_defaults(f=cmd_promote)
w=sp.add_parser('withdraw');w.add_argument('--key',required=True);w.add_argument('--version',required=True);w.add_argument('--dest',required=True);w.set_defaults(f=cmd_withdraw)
v=sp.add_parser('verify');v.add_argument('--dest',required=True);v.add_argument('--key',default=None);v.set_defaults(f=cmd_verify)
if __name__=='__main__':
 a=p.parse_args();a.f(a)
