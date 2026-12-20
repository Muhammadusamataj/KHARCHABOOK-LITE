#!/usr/bin/env python3
"""KharchaBook Lite Android — signed update list tool.

  publish  --key <private.pem> --apk <release.apk> --dest <folder> --notes "..." [--min-version-code N]
           Copies the APK into the folder, adds it to the update list, raises the sequence and signs the list.
  verify   --dest <folder> --pubkey <base64>     Checks the signature and every listed APK's size and SHA-256.

The private key is read from the path you give and is never copied anywhere. Package name, version and
signing certificate are read from the APK itself with the Android SDK tools (aapt2, apksigner)."""
import argparse,base64,hashlib,json,os,re,shutil,subprocess,sys,datetime
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

MANIFEST='kharchabook-android-updates.json';SIGNATURE=MANIFEST+'.sig';FORMAT='kharchabook-android-updates'

def sha256(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def build_tools():
 sdk=Path(os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT') or Path(os.environ.get('LOCALAPPDATA',''))/'Android'/'Sdk')
 dirs=sorted((sdk/'build-tools').iterdir(),key=lambda p:[int(x) for x in re.findall(r'\d+',p.name)])
 if not dirs:sys.exit('Android SDK build-tools not found')
 return dirs[-1]
def apk_facts(apk):
 bt=build_tools();win=os.name=='nt'
 out=subprocess.check_output([str(bt/('aapt2.exe' if win else 'aapt2')),'dump','badging',str(apk)],text=True,encoding='utf-8',errors='replace')
 m=re.search(r"package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'",out)
 if not m:sys.exit('Could not read the APK package details')
 cmd=[str(bt/('apksigner.bat' if win else 'apksigner')),'verify','--print-certs',str(apk)]
 certs=subprocess.check_output(cmd,text=True,encoding='utf-8',errors='replace',shell=win)
 c=re.search(r'certificate SHA-256 digest: ([0-9a-f]{64})',certs)   # "Signer #1 ..." or "V2 Signer: ..." depending on the build-tools version
 if not c:sys.exit('The APK is not signed with a release certificate')
 return {'package':m.group(1),'version_code':int(m.group(2)),'version':m.group(3),'cert_sha256':c.group(1)}
def check_signature(dest,pubkeys):
 """The signed list itself; old APK files may live in past releases, not in this folder."""
 dest=Path(dest);data=(dest/MANIFEST).read_bytes();sig=base64.b64decode((dest/SIGNATURE).read_text().strip())
 for k in pubkeys:
  try:Ed25519PublicKey.from_public_bytes(base64.b64decode(k)).verify(sig,data);break
  except Exception:continue
 else:sys.exit('SIGNATURE INVALID')
 m=json.loads(data)
 assert m['format']==FORMAT and isinstance(m['sequence'],int)
 return m
def verify(dest,pubkeys):
 m=check_signature(dest,pubkeys)
 for r in m['releases']:
  f=dest/r['apk']
  if not f.is_file() or f.stat().st_size!=r['size'] or sha256(f)!=r['sha256']:sys.exit(f"APK does not match the signed list: {r['apk']}")
 return m
def main():
 ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest='cmd',required=True)
 p=sub.add_parser('publish');p.add_argument('--key',required=True);p.add_argument('--apk',required=True);p.add_argument('--dest',required=True);p.add_argument('--notes',default='');p.add_argument('--min-version-code',type=int,default=0)
 v=sub.add_parser('verify');v.add_argument('--dest',required=True);v.add_argument('--pubkey',required=True,action='append')
 a=ap.parse_args()
 if a.cmd=='verify':
  m=verify(a.dest,a.pubkey);print(f"OK  sequence {m['sequence']}  releases: "+', '.join(f"{r['version']} ({r['version_code']})" for r in m['releases']));return
 key=serialization.load_pem_private_key(Path(a.key).read_bytes(),password=None)
 pub=base64.b64encode(key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)).decode()
 dest=Path(a.dest);dest.mkdir(parents=True,exist_ok=True)
 old={'format':FORMAT,'product':'KharchaBook Lite for Android','sequence':0,'releases':[]}
 if (dest/MANIFEST).is_file():old=check_signature(dest,[pub])              # never extend a list this key did not sign
 facts=apk_facts(a.apk)
 if any(r['version_code']>=facts['version_code'] for r in old['releases']):sys.exit('This version code is not newer than the releases already listed')
 if any(r['cert_sha256']!=facts['cert_sha256'] or r['package']!=facts['package'] for r in old['releases']):sys.exit('This APK has a different package or signing certificate than the listed releases')
 name=f"KharchaBook-Lite-Android-{facts['version']}.apk"
 if Path(a.apk).resolve()!=(dest/name).resolve():shutil.copyfile(a.apk,dest/name)
 rel={**facts,'apk':name,'size':(dest/name).stat().st_size,'sha256':sha256(dest/name),'notes':a.notes,'released_at':datetime.date.today().isoformat()}
 if a.min_version_code:rel['min_version_code']=a.min_version_code
 m={**old,'sequence':old['sequence']+1,'issued_at':datetime.datetime.now().isoformat(timespec='seconds'),'releases':[rel]+old['releases']}
 data=json.dumps(m,indent=1,ensure_ascii=False).encode()
 (dest/MANIFEST).write_bytes(data);(dest/SIGNATURE).write_text(base64.b64encode(key.sign(data)).decode()+'\n')
 check_signature(dest,[pub]);print(f"Published {facts['version']} (code {facts['version_code']}) at sequence {m['sequence']}  sha256 {rel['sha256']}")
if __name__=='__main__':main()
