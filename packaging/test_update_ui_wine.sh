#!/usr/bin/env bash
# 2.2.0 (as delivered) -> 2.2.1 through the real UI and the real signed update folder.
# Usage: packaging/test_update_ui_wine.sh <Setup-2.2.0.exe> <signed update folder> <v1 app.py> <work dir>
set -uo pipefail
V220=$1; UPDSRC=$2; ORIG=$3; WORK=$4; JS=${5:-$(cd "$(dirname "$0")" && pwd)/test-support}
export WINEDEBUG=-all; pass=0; fail=0
ok(){ echo "  PASS  $1"; pass=$((pass+1)); }; bad(){ echo "  FAIL  $1"; fail=$((fail+1)); }
check(){ if eval "$2"; then ok "$1"; else bad "$1"; fi; }
J(){ python3 -c "import json,sys;d=json.load(sys.stdin);print($1)"; }
H='-H X-KB:1 -H Content-Type:application/json'
win(){ echo "Z:$(echo "$1" | sed 's#/#\\\\#g')"; }
export WINEPREFIX="$WORK/pc"; rm -rf "$WORK"; mkdir -p "$WORK"; wineboot -i >/dev/null 2>&1; sleep 2
U=$(ls "$WINEPREFIX/drive_c/users" | grep -v Public | head -1); W="$WINEPREFIX/drive_c/users/$U"
DATA="$W/KharchaBookLite"; APPDIR="$W/AppData/Local/Programs/KharchaBook Lite"; B=http://127.0.0.1:8765
up(){ for i in $(seq 1 120); do curl -sf $B/health >/dev/null && return 0; sleep 1; done; return 1; }
ver(){ curl -s $B/health 2>/dev/null | J "d['version']" 2>/dev/null; }
count(){ curl -s $B/api/summary | J "d['entries']"; }
echo "== KharchaBook 2.2.0 (the delivered installer) in use"
timeout 300 wine "$V220" /S; sleep 2
(cd "$APPDIR" && timeout 1500 wine KharchaBook.exe --server >/dev/null 2>&1 &); up
check "2.2.0 installed and running" "[ \"$(ver)\" = 2.2.0 ]"
P=$(curl -s -X POST $B/api/ledgers $H -d '{"name":"sample","type":"plot","opening":0}' | J "d['id']"); echo "$P" > "$WORK/ledger"
G=$(curl -s -X POST $B/api/ledgers $H -d '{"name":"Kotla / Home Expenses","type":"general"}' | J "d['id']")
LONG='dpfjsdpfdsjpsdngd[ogmsdb[ldfmbpfdmgbdfsombfd[homfs[bodfnm[oadfbfbd[obvxl;fmvds;knvd;kvnd;lkvnzx;klvzxcvnzxklcvnzxkcvlnzxcvklnzxcvlkznxcvlkzxncvlkzxcnvlkzxcvnzxlkcvnzxlkcvnxzlckvnzxlkcvnxzlkcvnxzlkcvnzxlkvcnzxlkcvnxzlkcvn'
for a in "$LONG|34200|Miscellaneous" "Cement 50 bags delivered to site by Ali Traders including loading unloading and transport charges for the second floor slab casting work|442300|Material" "fdsfsdfsdfsdsddssd|33253500|Miscellaneous"; do
  IFS='|' read -r d am c <<< "$a"; curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$P\",\"date\":\"2026-11-10\",\"description\":\"$d\",\"amount\":$am,\"category\":\"$c\"}" >/dev/null; done
curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$G\",\"date\":\"2026-11-10\",\"description\":\"Electricity bill\",\"amount\":18500,\"category\":\"Utilities\",\"subcategory\":\"Electricity\"}" >/dev/null
curl -s -X POST $B/api/categories/manage/add $H -d '{"scope":"plot","name":"Scaffolding"}' >/dev/null
curl -s -X POST $B/api/prefs/set $H -d '{"theme":"dark","entry":{"enter":"next"},"table":{"density":"compact"}}' >/dev/null
mkdir -p "$WORK/MyBackups"; curl -s -X PUT $B/api/backup/config $H -d "{\"destinations\":[{\"id\":\"local\",\"folder\":\"$(win "$WORK/MyBackups")\",\"enabled\":true,\"keep\":15}],\"schedule\":{\"every\":\"weekly\"}}" >/dev/null
curl -s -X POST $B/api/lan/enable $H -d '{"passcode":"kharcha-2026"}' >/dev/null
UF="$WORK/My Drive/KharchaBook Updates"; mkdir -p "$UF"; cp "$UPDSRC"/* "$UF"/
curl -s -X PUT $B/api/updates/config $H -d "{\"source\":\"folder\",\"folder\":\"$(win "$UF")\",\"channel\":\"stable\"}" >/dev/null
N=$(count); TOT=$(curl -s "$B/api/ledger/$P" | J "d['total']")
curl -s -o "$WORK/before_p.xlsx" "$B/export.xlsx?ledger=$P"; curl -s -o "$WORK/before_g.xlsx" "$B/export.xlsx?ledger=$G"
cp "$DATA/settings.json" "$WORK/settings-before.json"
python3 -c "import sqlite3;c=sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True);print(c.execute('select count(*) from expenses').fetchone()[0])" > "$WORK/rows-before"
echo "== Settings › Software Updates › Check for Updates › Download › Install & Restart (real UI)"
node "$JS/upd_ui.js" $B "$WORK" 2>&1 | sed 's/^/    /'
for i in $(seq 1 90); do [ "$(ver)" = 2.2.1 ] && break; sleep 2; done
check "KharchaBook re-opened by itself as 2.2.1" "[ \"$(ver)\" = 2.2.1 ]"
check "program files are 2.2.1 (version.txt)" "grep -q 2.2.1 \"$APPDIR/version.txt\""
check "2.2.0 kept for Go back" "grep -q 2.2.0 \"$APPDIR/previous/version.txt\""
check "verified backup made before the update" "ls \"$DATA/Backups/Safety/\" | grep -q 'update to 2.2.1'"
check "app reports: updated to 2.2.1" "curl -s $B/api/info | python3 -c \"import json,sys;r=json.load(sys.stdin).get('update_result') or {};sys.exit(0 if r.get('ok') and r.get('from')=='2.2.0' and r.get('to')=='2.2.1' else 1)\""
check "all entries intact ($N)" "[ $(count) -eq $N ]"
check "register total unchanged ($TOT)" "[ \"$(curl -s "$B/api/ledger/$P" | J "d['total']")\" = \"$TOT\" ]"
check "long description stored unchanged" "curl -s \"$B/api/ledger/$P\" | grep -q 'lkvcnzxlkcvnxzlkcvn'"
check "database integrity ok, data format 3" "python3 -c \"import sqlite3;c=sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True);assert c.execute('pragma integrity_check').fetchone()[0]=='ok' and c.execute('pragma user_version').fetchone()[0]==3\""
check "preferences kept (dark, Enter=next, compact)" "curl -s $B/api/prefs | python3 -c \"import json,sys;p=json.load(sys.stdin);sys.exit(0 if p['theme']=='dark' and p['entry']['enter']=='next' and p['table']['density']=='compact' else 1)\""
check "custom category + sub-category kept" "curl -s '$B/api/categories?scope=plot' | grep -q Scaffolding && curl -s \"$B/api/ledger/$G\" | grep -q '\"subcategory\": \"Electricity\"'"
check "backup settings kept (folder, keep 15, weekly)" "curl -s $B/api/backups | python3 -c \"import json,sys;d=json.load(sys.stdin);l=[x for x in d['destinations'] if x['id']=='local'][0];sys.exit(0 if 'MyBackups' in l['folder'] and l['keep']==15 and d['schedule']['every']=='weekly' else 1)\""
check "phone access still on" "curl -s $B/api/lan | J \"d['enabled']\" | grep -q True"
check "update source + channel kept" "curl -s $B/api/updates | python3 -c \"import json,sys;c=json.load(sys.stdin)['config'];sys.exit(0 if 'KharchaBook Updates' in (c['folder'] or '') and c['channel']=='stable' else 1)\""
curl -s -o "$WORK/after_p.xlsx" "$B/export.xlsx?ledger=$P"; curl -s -o "$WORK/after_g.xlsx" "$B/export.xlsx?ledger=$G"
python3 - "$WORK" "$ORIG" "$DATA/kharchabook.sqlite3" "$P" "$G" <<'PY' && ok "Excel export identical before/after the update and to the original v1 layout" || bad "Excel export changed"
import sys,io,os,sqlite3,importlib.util
from openpyxl import load_workbook
w=sys.argv[1]
def dump(b):
    ws=load_workbook(io.BytesIO(b)).active;o=[ws.title,ws.freeze_panes,ws.page_setup.orientation]+[(k,v.width) for k,v in sorted(ws.column_dimensions.items())]
    for r in ws.iter_rows():
        for c in r:
            if c.value is not None or c.has_style:o.append((c.coordinate,c.value,c.number_format,c.font.name,c.font.sz,c.font.b,c.alignment.wrap_text))
    return o
rd=lambda f:open(os.path.join(w,f),'rb').read()
assert dump(rd('before_p.xlsx'))==dump(rd('after_p.xlsx')) and dump(rd('before_g.xlsx'))==dump(rd('after_g.xlsx'))
os.environ['KHARCHABOOK_HOME']=w+'/cmp'
spec=importlib.util.spec_from_file_location('orig',sys.argv[2]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
c=sqlite3.connect('file:'+sys.argv[3]+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
for lid,f in ((sys.argv[4],'after_p.xlsx'),(sys.argv[5],'after_g.xlsx')):
    l=dict(c.execute('select * from ledgers where id=?',(lid,)).fetchone())
    items=[dict(r) for r in c.execute('select * from expenses where ledger_id=? order by date,created_at,rowid',(lid,))]
    a=[x[:6] for x in dump(m.sheet_bytes(l,items)) if isinstance(x,tuple) and len(x)>2];b=[x[:6] for x in dump(rd(f)) if isinstance(x,tuple) and len(x)>2]
    assert a==b,lid
PY
python3 - "$WORK/settings-before.json" "$DATA/settings.json" <<'PY' && ok "computer settings file carried over (window, backup, phone, updates)" || bad "settings changed"
import json,sys
a=json.load(open(sys.argv[1]));b=json.load(open(sys.argv[2]))
for k in ('lan','backup','updates'):
    x=dict(a.get(k) or {});y=dict(b.get(k) or {})
    for t in ('last_check','last_sequence'): x.pop(t,None);y.pop(t,None)
    assert x==y,(k,x,y)
PY
node "$JS/after_ui.js" $B "$WORK" "$P" 2>&1 | sed 's/^/    /'
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; sleep 2
check "Check for Updates on 2.2.1: up to date (no re-install loop)" "[ \"$(curl -s $B/api/updates | J "d['status']['state']")\" = uptodate ]"
wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; sleep 3
echo; echo "RESULT: $pass passed, $fail failed"; [ $fail -eq 0 ]
