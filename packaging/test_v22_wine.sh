#!/usr/bin/env bash
# KharchaBook 2.2 Windows test under Wine, using the real installers and installed .exe files.
#   1. install 2.1.0 -> real data + 2.1 backup settings -> silent upgrade to 2.2.0
#      -> data, safety copy, previous version, migrated backup settings, categories, Excel format
#   2. 2.2 features in the installed exe: categories, prefs + LAN survive restart,
#      two backup destinations (one encrypted), isolated failure + retry, encrypted transfer file
#   3. signed update 2.2.0 -> 2.2.1 from an update folder (real release tool + signing key)
#      unsigned / tampered / wrong-key manifests and a modified installer are refused
#   4. failed update (installer exits with an error) -> data intact, 2.2.1 relaunched, failure shown
#   5. rollback 2.2.1 -> 2.2.0 -> uninstall keeps data
# Usage: packaging/test_v22_wine.sh <Setup-2.1.0.exe> <Setup-2.2.0.exe> <Setup-2.2.1.exe> \
#          <failing-Setup-2.2.2.exe> <signing-key.pem> <v1 app.py> <work dir>
set -uo pipefail
V21=$(readlink -f "$1"); V220=$(readlink -f "$2"); V221=$(readlink -f "$3"); BAD=$(readlink -f "$4")
KEY=$(readlink -f "$5"); ORIG=$(readlink -f "$6"); WORK=$(readlink -f "$7"); mkdir -p "$WORK"
HERE=$(cd "$(dirname "$0")" && pwd)
export WINEDEBUG=-all
pass=0; fail=0
ok(){ echo "  PASS  $1"; pass=$((pass+1)); }
bad(){ echo "  FAIL  $1"; fail=$((fail+1)); }
check(){ if eval "$2"; then ok "$1"; else bad "$1"; fi; }
J(){ python3 -c "import json,sys;d=json.load(sys.stdin);print($1)"; }
H='-H X-KB:1 -H Content-Type:application/json'
win(){ echo "Z:$(echo "$1" | sed 's#/#\\\\#g')"; }          # JSON-escaped Windows path
export WINEPREFIX="$WORK/pc"; rm -rf "$WINEPREFIX"; wineboot -i >/dev/null 2>&1; sleep 2
U=$(ls "$WINEPREFIX/drive_c/users" | grep -v Public | head -1); W="$WINEPREFIX/drive_c/users/$U"
DATA="$W/KharchaBookLite"; APPDIR="$W/AppData/Local/Programs/KharchaBook Lite"
B=http://127.0.0.1:8765
up(){ for i in $(seq 1 120); do curl -sf $B/health >/dev/null && return 0; sleep 1; done; return 1; }
start(){ (cd "$APPDIR" && timeout 1500 wine KharchaBook.exe --server >/dev/null 2>&1 &); up; }
quit(){ wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; for i in $(seq 1 30); do curl -sf $B/health >/dev/null || return 0; sleep .5; done; }
ver(){ curl -s $B/health 2>/dev/null | J "d['version']" 2>/dev/null; }
waitver(){ for i in $(seq 1 ${2:-90}); do [ "$(ver)" = "$1" ] && return 0; sleep 2; done; return 1; }
count(){ curl -s $B/api/summary | J "d['entries']"; }
add(){ curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$1\",\"date\":\"$2\",\"description\":\"$3\",\"amount\":$4,\"voucher\":\"${5:-}\",\"category\":\"${6:-}\"}" | J "d.get('id')"; }
ust(){ curl -s $B/api/updates | J "$1"; }            # d = update state; d['status'] = check/download status
upwait(){ for i in $(seq 1 60); do s=$(ust "d['status']['state']"); [ "$s" != checking ] && [ "$s" != staging ] && return 0; sleep 1; done; }

echo "== 1. KharchaBook 2.1.0 in daily use"
timeout 300 wine "$V21" /S; sleep 2
start; check "2.1.0 installed and running" "[ \"$(ver)\" = 2.1.0 ]"
P=$(curl -s -X POST $B/api/ledgers $H -d '{"name":"Plot No. 883","type":"plot","opening":19100000,"address":"Top City-1"}' | J "d['id']")
G=$(curl -s -X POST $B/api/ledgers $H -d '{"name":"Home 2026","type":"general"}' | J "d['id']")
add $P 2026-10-01 "Cement 50 bags" 67500 V1 Material >/dev/null
add $P 2026-10-02 "Labour week 1" 25000 V2 Labour >/dev/null
add $P 2026-10-03 "Site chowkidar" 15000 V3 "Guard Salary" >/dev/null      # custom 2.1 category
add $G 2026-10-04 "Electricity bill" 18500 "" Utilities >/dev/null
add $G 2026-10-05 "Grocery" 9000 "" Food >/dev/null
rm -rf "$WORK/MyBackups" "$WORK/GoogleDrive" "$WORK/GoogleDrive.offline"; mkdir -p "$WORK/MyBackups"
curl -s -X PUT $B/api/settings $H -d "{\"auto_backup\":{\"enabled\":true,\"every\":\"daily\",\"keep\":20,\"folder\":\"$(win "$WORK/MyBackups")\"}}" >/dev/null
N21=$(count); check "2.1.0 has 5 real entries, no demo data" "[ $N21 -eq 5 ]"
cp "$DATA/kharchabook.sqlite3" "$WORK/v21-snapshot.sqlite3" 2>/dev/null
SUM21=$(curl -s "$B/api/ledger/$P" | J "d['total']")

echo "== 1b. silent upgrade to 2.2.0 while 2.1.0 is running"
timeout 300 wine "$V220" /S; sleep 3
check "installer closed the running 2.1.0 first" "! curl -sf $B/health >/dev/null"
check "program upgraded (version.txt 2.2.0)" "grep -q 2.2.0 \"$APPDIR/version.txt\""
check "2.1.0 kept for rollback" "[ -f \"$APPDIR/previous/KharchaBook.exe\" ] && grep -q 2.1.0 \"$APPDIR/previous/version.txt\""
SAF=$(ls -d "$DATA/Backups/Safety/Before update to 2.2.0"* 2>/dev/null | head -1)
check "installer saved a pre-update safety copy" "[ -f \"$SAF/kharchabook.sqlite3\" ]"
start; check "2.2.0 starts on the 2.1 data" "[ \"$(ver)\" = 2.2.0 ]"
check "every entry survived ($N21)" "[ $(count) -eq $N21 ]"
check "plot total unchanged" "[ \"$(curl -s "$B/api/ledger/$P" | J "d['total']")\" = \"$SUM21\" ]"
check "database upgraded to schema 3, integrity ok" "python3 -c \"import sqlite3;c=sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True);assert c.execute('pragma user_version').fetchone()[0]==3;assert c.execute('pragma integrity_check').fetchone()[0]=='ok'\""
check "custom 2.1 category kept (not reclassified)" "curl -s \"$B/api/ledger/$P\" | grep -q 'Guard Salary' && curl -s '$B/api/categories?scope=plot' | grep -q 'Guard Salary'"
check "old 'Food' entry keeps its category" "curl -s \"$B/api/ledger/$G\" | python3 -c \"import json,sys;d=json.load(sys.stdin);sys.exit(0 if [i for i in d['items'] if i['category']=='Food'] else 1)\""
check "plot default categories seeded" "curl -s '$B/api/categories?scope=plot' | python3 -c \"import json,sys;n={c['name'] for c in json.load(sys.stdin)['categories']};sys.exit(0 if {'Material','Labour','Excavation','Government Fees'}<=n else 1)\""
check "2.1 backup folder migrated to a destination" "curl -s $B/api/backups | python3 -c \"import json,sys;d=json.load(sys.stdin);f=[x for x in d['destinations'] if x['enabled'] and 'MyBackups' in (x['folder'] or '')];sys.exit(0 if f and d['schedule']['every']=='daily' else 1)\""
curl -s -o "$WORK/p.xlsx" "$B/export.xlsx?ledger=$P"; curl -s -o "$WORK/g.xlsx" "$B/export.xlsx?ledger=$G"
python3 -I - "$ORIG" "$DATA/kharchabook.sqlite3" "$P" "$G" "$WORK/p.xlsx" "$WORK/g.xlsx" <<'PY' && ok "Excel export identical to the original v1 layout" || bad "Excel export differs from original"
import sys,io,sqlite3,importlib.util,os
os.environ['KHARCHABOOK_HOME']=os.path.dirname(sys.argv[2])+'_cmp'
spec=importlib.util.spec_from_file_location('orig',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from openpyxl import load_workbook
def dump(b):
    ws=load_workbook(io.BytesIO(b)).active;o=[ws.title,ws.freeze_panes,ws.page_setup.orientation]+[(k,v.width) for k,v in sorted(ws.column_dimensions.items())]
    for r in ws.iter_rows():
        for c in r:
            if c.value is not None or c.has_style:o.append((c.coordinate,c.value,c.number_format,c.font.name,c.font.sz,c.font.b))
    return o
c=sqlite3.connect('file:'+sys.argv[2]+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
for lid,f in ((sys.argv[3],sys.argv[5]),(sys.argv[4],sys.argv[6])):
    l=dict(c.execute('select * from ledgers where id=?',(lid,)).fetchone())
    items=[dict(r) for r in c.execute('select * from expenses where ledger_id=? order by date,created_at,rowid',(lid,))]
    if dump(m.sheet_bytes(l,items))!=dump(open(f,'rb').read()): print('DIFF',lid);sys.exit(1)
PY
check "headers exactly as v1 (plot + general)" "python3 -c \"
from openpyxl import load_workbook
p=[c.value for c in load_workbook('$WORK/p.xlsx').active[2]][:7];g=[c.value for c in load_workbook('$WORK/g.xlsx').active[1]][:4]
import sys;print(p,g);sys.exit(0 if p==['Date','Voucher no.','Discription','Qty','Dr','Cr','Total Amount'] and g==['DATE','DISCRIPTION','AMOUNT','TOTAL'] else 1)\" >/dev/null"

echo "== 2. v2.2 features in the installed exe"
CID=$(curl -s -X POST $B/api/categories/manage/add $H -d '{"scope":"plot","name":"Scaffolding"}' | J "d['id']")
check "custom category added" "[ -n \"$CID\" ]"
check "duplicate category refused (case-insensitive)" "curl -s -X POST $B/api/categories/manage/add $H -d '{\"scope\":\"plot\",\"name\":\"scaffolding\"}' | grep -q already"
SUB=$(curl -s '$B/api/categories?scope=plot' >/dev/null; curl -s "$B/api/categories?scope=plot" | J "[c['id'] for c in d['categories'] if c['name']=='Material' and not c.get('parent_id')][0]")
E=$(curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$P\",\"date\":\"2026-10-06\",\"description\":\"Steel 2 ton\",\"amount\":480000,\"qty\":2,\"rate\":240000,\"category\":\"Material\",\"subcategory\":\"Steel\"}" | J "d.get('id')")
check "entry saved with sub-category and rate" "curl -s \"$B/api/ledger/$P\" | python3 -c \"import json,sys;x=[i for i in json.load(sys.stdin)['items'] if i['id']=='$E'][0];sys.exit(0 if x['subcategory']=='Steel' and x['rate']==240000 else 1)\""
curl -s -X POST $B/api/prefs/set $H -d '{"entry":{"enter":"next","date_default":"today"},"table":{"density":"compact"}}' >/dev/null
curl -s -X POST $B/api/lan/enable $H -d '{"passcode":"kharcha-2026"}' >/dev/null
mkdir -p "$WORK/GoogleDrive/KharchaBook"
curl -s -X POST $B/api/backup/password $H -d '{"password":"Backup-Pass-2026"}' >/dev/null
BC=$(curl -s -X PUT $B/api/backup/config $H -d "{\"destinations\":[{\"id\":\"drive\",\"enabled\":true,\"folder\":\"$(win "$WORK/GoogleDrive/KharchaBook")\",\"encrypt\":true}]}")
if [ "$(echo "$BC" | J "[x for x in d['destinations'] if x['id']=='drive'][0]['encrypt']" 2>/dev/null)" = True ]; then ok "Google Drive destination added (encrypted)"; else bad "Google Drive destination added: $(echo "$BC" | head -c 300)"; fi
check "backup password stored protected (DPAPI), not in plain text" "! grep -q 'Backup-Pass-2026' \"$DATA/settings.json\" && grep -q backup_password \"$DATA/settings.json\""
R=$(curl -s -X POST $B/api/backup/now $H -d '{"wait":true}')
sleep 1
LF=$(ls -t "$WORK/MyBackups/"*.kbackup 2>/dev/null | head -1); DF=$(ls -t "$WORK/GoogleDrive/KharchaBook/"*.kbackup 2>/dev/null | head -1)
check "Back Up Now wrote to both destinations" "[ -f \"$LF\" ] && [ -f \"$DF\" ]"
check "local copy is a plain verified backup" "python3 -c \"import zipfile,json,sys;m=json.loads(zipfile.ZipFile('$LF').read('manifest.json'));sys.exit(0 if not m.get('encrypted') and m.get('sha256') else 1)\""
check "Drive copy is encrypted (no readable database inside)" "python3 -c \"import zipfile,json,sys;z=zipfile.ZipFile('$DF');m=json.loads(z.read('manifest.json'));sys.exit(0 if m.get('encrypted') and 'payload.bin' in z.namelist() and 'kharchabook.sqlite3' not in z.namelist() else 1)\""
check "Drive state is honest (never 'confirmed uploaded')" "curl -s $B/api/backups | python3 -c \"import json,sys;d=[x for x in json.load(sys.stdin)['destinations'] if x['id']=='drive'][0];sys.exit(0 if d['cloud'] in ('pending','unknown') else 1)\""
TOK=$(curl -s -X POST $B/api/restore/inspect-path $H -d "{\"path\":\"$(win "$DF")\"}" | J "d.get('token') or ''")
check "encrypted backup asks for the password" "curl -s -X POST $B/api/restore/inspect-path $H -d '{\"path\":\"$(win "$DF")\"}' | grep -qi 'locked\|password'"
check "wrong password refused" "curl -s -X POST $B/api/restore/unlock $H -d '{\"token\":\"$TOK\",\"password\":\"wrong\"}' | grep -qi 'error'"
check "right password opens it (preview: nothing new, no duplicates)" "curl -s -X POST $B/api/restore/unlock $H -d '{\"token\":\"$TOK\",\"password\":\"Backup-Pass-2026\"}' | python3 -c \"import json,sys;c=json.load(sys.stdin)['plan']['counts'];sys.exit(0 if c['new']==0 else 1)\""
mv "$WORK/GoogleDrive" "$WORK/GoogleDrive.offline"
add $G 2026-10-07 "Gas bill" 3200 >/dev/null
curl -s -X POST $B/api/backup/now $H -d '{"wait":true}' >/dev/null; sleep 1
check "Drive unavailable: local backup still succeeds, Drive marked for retry" "curl -s $B/api/backups | python3 -c \"import json,sys;d={x['id']:x for x in json.load(sys.stdin)['destinations']};sys.exit(0 if d['local']['last_error'] in (None,'') and d['drive']['failures']>=1 and d['drive']['last_error'] else 1)\""
mv "$WORK/GoogleDrive.offline" "$WORK/GoogleDrive"
curl -s -X POST $B/api/backup/now $H -d '{"wait":true}' >/dev/null; sleep 1
check "Drive back: retried and caught up" "curl -s $B/api/backups | python3 -c \"import json,sys;d=[x for x in json.load(sys.stdin)['destinations'] if x['id']=='drive'][0];sys.exit(0 if not d['last_error'] and d['failures']==0 else 1)\""
NB=$(count)
quit; start
check "restart: entries ($NB) kept" "[ $(count) -eq $NB ]"
check "restart: entry preferences kept" "curl -s $B/api/prefs | python3 -c \"import json,sys;p=json.load(sys.stdin);sys.exit(0 if p['entry']['enter']=='next' and p['table']['density']=='compact' else 1)\""
check "restart: phone access still on" "curl -s $B/api/lan | J \"d['enabled']\" | grep -q True"
check "restart: backup destinations kept" "curl -s $B/api/backups | python3 -c \"import json,sys;d={x['id']:x for x in json.load(sys.stdin)['destinations']};sys.exit(0 if d['drive']['enabled'] and d['drive']['encrypt'] else 1)\""
check "restart: custom category kept" "curl -s '$B/api/categories?scope=plot' | grep -q Scaffolding"
curl -s -X POST $B/api/lan/disable -H X-KB:1 >/dev/null
curl -s -o "$WORK/summary.pdf" "$B/export.pdf?ledger=$P&mode=summary"
check "one-page summary PDF from the exe" "head -c5 \"$WORK/summary.pdf\" | grep -q %PDF && [ \$(python3 -c \"import re;print(len(re.findall(rb'/Type\s*/Page[^s]',open('$WORK/summary.pdf','rb').read())))\") -eq 1 ]"

echo "== 3. signed updates from an update folder"
UF="$WORK/UpdateFolder"; rm -rf "$UF"; mkdir -p "$UF"
echo "Faster entry and safer updates." > "$WORK/notes.txt"
python3 "$HERE/release_tool.py" publish --key "$KEY" --installer "$V221" --version 2.2.1 --channel stable --notes "$WORK/notes.txt" --dest "$UF" >/dev/null
check "release tool published + verified" "python3 '$HERE/release_tool.py' verify --dest '$UF' >/dev/null"
curl -s -X PUT $B/api/updates/config $H -d "{\"source\":\"folder\",\"folder\":\"$(win "$UF")\",\"channel\":\"stable\"}" >/dev/null
# tamper tests first (each restores the good manifest afterwards)
cp "$UF/kharchabook-updates.json" "$WORK/m.good"; cp "$UF/kharchabook-updates.json.sig" "$WORK/s.good"
sed -i 's/Faster entry/Hacked entry/' "$UF/kharchabook-updates.json"
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; upwait
check "tampered manifest refused" "[ \"$(ust "d['status']['state']")\" = error ]"
cp "$WORK/m.good" "$UF/kharchabook-updates.json"; rm "$UF/kharchabook-updates.json.sig"
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; upwait
check "unsigned manifest refused" "[ \"$(ust "d['status']['state']")\" = error ]"
python3 - "$UF" <<'PY'
import sys,base64,json
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
d=sys.argv[1];data=open(f'{d}/kharchabook-updates.json','rb').read()
open(f'{d}/kharchabook-updates.json.sig','wb').write(base64.b64encode(Ed25519PrivateKey.generate().sign(data)))
PY
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; upwait
check "manifest signed by a different key refused" "[ \"$(ust "d['status']['state']")\" = error ]"
cp "$WORK/s.good" "$UF/kharchabook-updates.json.sig"
INST=$(ls "$UF"/*.exe | head -1); cp "$INST" "$WORK/inst.good"; printf 'X' >> "$INST"
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; upwait
check "genuine manifest: 2.2.1 offered with release notes" "[ \"$(ust "(d['status'].get('release') or {}).get('version')")\" = 2.2.1 ] && curl -s $B/api/updates | grep -q 'Faster entry'"
curl -s -X POST $B/api/updates/download -H X-KB:1 >/dev/null; upwait
check "modified installer refused at download (size/SHA-256)" "[ \"$(ust "d['status']['state']")\" = error ] && [ -z \"\$(ls '$DATA/Updates/'*.exe 2>/dev/null)\" ]"
cp "$WORK/inst.good" "$INST"
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; upwait
curl -s -X POST $B/api/updates/download -H X-KB:1 >/dev/null; upwait
check "genuine installer staged and verified" "[ \"$(ust "d['status']['state']")\" = ready ]"
NB=$(count)
curl -s -X POST $B/api/updates/install -H X-KB:1 >/dev/null
check "updated to 2.2.1 and relaunched automatically" "waitver 2.2.1 150"
check "every entry kept through the update ($NB)" "[ $(count) -eq $NB ]"
check "verified pre-update backup made" "ls \"$DATA/Backups/Safety/\" | grep -qi 'update to 2.2.1'"
check "app reports the update succeeded" "curl -s $B/api/info | python3 -c \"import json,sys;r=json.load(sys.stdin).get('update_result') or {};sys.exit(0 if r.get('ok') and r.get('to')=='2.2.1' else 1)\""
curl -s -X POST $B/api/updates/ack -H X-KB:1 >/dev/null
check "2.2.0 kept for rollback" "grep -q 2.2.0 \"$APPDIR/previous/version.txt\""
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; upwait
check "no downgrade/re-offer: 2.2.1 is up to date" "[ \"$(ust "d['status']['state']")\" = uptodate ]"
cp "$WORK/m.good" "$WORK/m.old"; cp "$WORK/s.good" "$WORK/s.old"

echo "== 4. failed update"
python3 "$HERE/release_tool.py" publish --key "$KEY" --installer "$BAD" --version 2.2.2 --channel stable --notes "$WORK/notes.txt" --dest "$UF" >/dev/null
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; upwait
curl -s -X POST $B/api/updates/download -H X-KB:1 >/dev/null; upwait
NB=$(count)
curl -s -X POST $B/api/updates/install -H X-KB:1 >/dev/null; sleep 8
check "after a failed installer the current version (2.2.1) re-opens" "waitver 2.2.1 120"
check "data intact after failed update ($NB)" "[ $(count) -eq $NB ] && python3 -c \"import sqlite3;assert sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True).execute('pragma integrity_check').fetchone()[0]=='ok'\""
check "failure is reported to the user" "curl -s $B/api/info | python3 -c \"import json,sys;r=json.load(sys.stdin).get('update_result') or {};sys.exit(0 if r and not r.get('ok') else 1)\""
curl -s -X POST $B/api/updates/ack -H X-KB:1 >/dev/null
cp "$WORK/m.old" "$UF/kharchabook-updates.json"; cp "$WORK/s.old" "$UF/kharchabook-updates.json.sig"
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; upwait
check "replayed older manifest refused" "[ \"$(ust "d['status']['state']")\" = error ] && curl -s $B/api/updates | grep -qi 'older'"

echo "== 5. rollback + uninstall"
curl -s -X POST $B/api/rollback -H X-KB:1 >/dev/null
check "rolled back: 2.2.0 running again" "waitver 2.2.0 90"
check "2.2.0 reads the data after rollback ($NB)" "[ $(count) -eq $NB ]"
check "2.2.0 can still save" "[ -n \"$(add $G 2026-10-09 'Saved after rollback' 100)\" ]"
quit
timeout 300 wine "$APPDIR/Uninstall.exe" /S; sleep 4
check "uninstall removed the program" "[ ! -f \"$APPDIR/KharchaBook.exe\" ]"
check "uninstall kept the data" "[ -f \"$DATA/kharchabook.sqlite3\" ]"

echo; echo "RESULT: $pass passed, $fail failed"
[ $fail -eq 0 ]
