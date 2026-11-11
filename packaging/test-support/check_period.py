"""Check a period Excel export from the installed exe against an independent calculation.
Usage: check_period.py <export.xlsx> <server> <ledger id> <from> <to>"""
import sys,json,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests'))
from test_v24 import evaluate,rows_of
from openpyxl import load_workbook
f,B,lid,dfrom,dto=sys.argv[1:6]
d=json.load(urllib.request.urlopen(f'{B}/api/ledger/{lid}'));L,X=d['ledger'],d['items']
sg=lambda x:x['amount'] if x['direction']=='expense' else -x['amount']
prior=[x for x in X if x['date']<dfrom];per=[x for x in X if dfrom<=x['date']<=dto]
carry=L['opening']+sum(map(sg,prior));closing=carry+sum(map(sg,per))
plot=L['type']=='plot';ws=load_workbook(f).active;v=evaluate(ws);first=3 if plot else 2;tc='G' if plot else 'D'
rr=rows_of(ws,first);bf=rr[0]
assert bf[2 if plot else 1].value=='Brought forward',bf
assert v(f'{tc}{first}')==carry,(v(f'{tc}{first}'),carry)
assert all(bf[c].value is None for c in ([3,4,5] if plot else [2])),'BF row must carry no Qty/Dr/Cr/Amount'
assert len(rr)-1==len(per),(len(rr),len(per))
last=first+len(rr)-1;got=v(f'{tc}{last}')
assert got==closing,(got,closing)
print(f'brought forward {carry:,} · {len(per)} period entries · closing {got:,} = independent {closing:,}')
