"""Reject mismatched installer/executable metadata before a build. Does not sign or publish."""
import ast,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

def check(requested=None):
 tree=ast.parse((ROOT/'app.py').read_text(encoding='utf-8'))
 version=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in n.targets))
 if not re.fullmatch(r'\d+\.\d+\.\d+',version):raise ValueError('Application version must be X.Y.Z')
 if requested and requested!=version:raise ValueError(f'Installer version {requested} differs from app.py {version}')
 resource=(ROOT/'packaging/version_info.txt').read_text(encoding='utf-8')
 expected=tuple(map(int,version.split('.')))+(0,)
 for label in ('filevers','prodvers'):
  m=re.search(label+r'=\(([^)]+)\)',resource)
  if not m or tuple(map(int,m[1].split(',')))!=expected:raise ValueError(f'{label} differs from app.py')
 for label in ('FileVersion','ProductVersion'):
  if not re.search(r"StringStruct\('"+label+r"',\s*'"+re.escape(version)+r"'\)",resource):raise ValueError(f'{label} differs from app.py')
 nsis=(ROOT/'packaging/KharchaBook.nsi').read_text(encoding='utf-8')
 if not re.search(r'!define\s+VERSION\s+"'+re.escape(version)+r'"',nsis):raise ValueError('NSIS default differs from app.py')
 changelog=(ROOT/'CHANGELOG.md').read_text(encoding='utf-8')
 top=next((l.strip() for l in changelog.splitlines() if l.strip()),'')
 if not re.match(r'##\s+'+re.escape(version)+r'\b',top):raise ValueError('CHANGELOG.md must open with the current version '+version)
 return version

if __name__=='__main__':
 try:
  requested=next((x for x in sys.argv[1:] if not x.startswith('--')),None)
  version=check(requested)
  print(version if '--print' in sys.argv else 'Build version consistent: '+version)
 except (ValueError,StopIteration) as e:
  print('Build blocked: '+str(e),file=sys.stderr);sys.exit(1)