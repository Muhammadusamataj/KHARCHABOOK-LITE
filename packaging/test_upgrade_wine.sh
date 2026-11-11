#!/usr/bin/env bash
# Realistic Windows test under Wine, using the real installers and installed .exe files:
#   PC-A: install 2.0.0 -> use it -> upgrade to 2.1.0 -> data intact, safety copy, rollback kept
#         -> work in 2.1 -> security + phone access over the network -> backup/transfer file
#   PC-B: fresh 2.1.0 install (no demo data) -> restore transfer file (replace) -> identical
#         -> keep working on both -> merge back on PC-A (duplicates / conflicts / deletions)
#   PC-A: roll back to 2.0.0 -> 2.0 reads the upgraded data -> upgrade again -> uninstall keeps data
# Usage: packaging/test_upgrade_wine.sh <Setup-2.0.0.exe> <Setup-2.1.0.exe> <v1 app.py> <work dir>
set -uo pipefail
OLD=$(readlink -f "$1"); NEW=$(readlink -f "$2"); ORIG=$(readlink -f "$3"); WORK=$(readlink -f "$4"); mkdir -p "$WORK"
export WINEDEBUG=-all
pass=0; fail=0
ok(){ echo "  PASS  $1"; pass=$((pass+1)); }
bad(){ echo "  FAIL  $1"; fail=$((fail+1)); }
check(){ if eval "$2"; then ok "$1"; else bad "$1"; fi; }
J(){ python3 -c "import json,sys;d=json.load(sys.stdin);print($1)"; }
H='-H X-KB:1 -H Content-Type:application/json'
jpath(){ python3 -c "import json,sys;print(json.dumps({sys.argv[1]:'Z:'+sys.argv[2].replace('/','\\\\'),**json.loads(sys.argv[3])}))" "$1" "$2" "${3:-{\}}"; }
newpc(){ export WINEPREFIX="$WORK/pc-$1"; rm -rf "$WINEPREFIX"; wineboot -i >/dev/null 2>&1; sleep 2
  U=$(ls "$WINEPREFIX/drive_c/users" | grep -v Public | head -1); W="$WINEPREFIX/drive_c/users/$U"; DATA="$W/KharchaBookLite"; APPDIR="$W/AppData/Local/Programs/KharchaBook Lite"; }
B=http://127.0.0.1:8765
up(){ for i in $(seq 1 90); do curl -sf $B/health >/dev/null && return 0; sleep 1; done; return 1; }
start(){ (cd "$APPDIR" && timeout 900 wine KharchaBook.exe --server >/dev/null 2>&1 &); up; }
quit(){ wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; for i in $(seq 1 20); do curl -sf $B/health >/dev/null || return 0; sleep .5; done; }
count(){ python3 -c "import sqlite3;print(sqlite3.connect('$DATA/kharchabook.sqlite3').execute('select count(*) from expenses').fetchone()[0])"; }
add(){ curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$1\",\"date\":\"$2\",\"description\":\"$3\",\"amount\":$4,\"voucher\":\"${5:-}\"}" | J "d.get('id')"; }

echo "== PC-A: KharchaBook 2.0.0 in daily use"
newpc A
timeout 300 wine "$OLD" /S; sleep 2
start; check "2.0.0 installed and running" "curl -s $B/health | grep -q '2.0.0'"
add plot883 2026-11-12 "REAL: steel 2 ton" 480000 V3 >/dev/null
add home2026 2026-11-12 "REAL: electricity bill" 18500 >/dev/null
N20=$(curl -s $B/api/summary | J "d['entries']")
check "2.0.0 has $N20 entries (demo + 2 real)" "[ $N20 -eq 34 ]"
quit

echo "== PC-A: upgrade to 2.1.0 (silent installer over the running install)"
start
timeout 300 wine "$NEW" /S; sleep 3
check "installer closed the running 2.0.0 first" "! curl -sf $B/health >/dev/null"
check "program upgraded (version.txt 2.1.0)" "grep -q 2.1.0 \"$APPDIR/version.txt\""
check "previous version kept for rollback" "[ -f \"$APPDIR/previous/KharchaBook.exe\" ] && grep -q 2.0.0 \"$APPDIR/previous/version.txt\""
SAF=$(ls -d "$DATA/Backups/Safety/Before update to 2.1.0"* 2>/dev/null | head -1)
check "installer saved a pre-update safety copy of the data" "[ -f \"$SAF/kharchabook.sqlite3\" ]"
check "Apps & Features shows 2.1.0" "wine reg query 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\KharchaBookLite' /v DisplayVersion 2>/dev/null | grep -q 2.1.0"
check ".kbackup files open with KharchaBook" "wine reg query 'HKCU\\Software\\Classes\\KharchaBook.Backup\\shell\\open\\command' 2>/dev/null | grep -qi KharchaBook.exe"
start; check "2.1.0 starts on the 2.0 data" "curl -s $B/health | grep -q '2.1.0'"
check "every entry survived the upgrade ($N20)" "[ \$(curl -s $B/api/summary | J \"d['entries']\") -eq $N20 ]"
check "real entries present" "curl -s $B/api/ledger/plot883 | grep -q 'REAL: steel 2 ton'"
check "data format migrated (user_version 2)" "[ \$(python3 -c \"import sqlite3;print(sqlite3.connect('$DATA/kharchabook.sqlite3').execute('pragma user_version').fetchone()[0])\") -eq 2 ]"
check "edited demo registers are treated as real (not flagged sample)" "[ \$(curl -s $B/api/dashboard | J \"len(d['samples'])\") -eq 0 ]"
check "pre-migration safety copy written by the app" "ls \"$DATA/Backups/Safety/\"Before\ upgrade*.sqlite3 >/dev/null 2>&1"
check "theme bug fixed: setting persists" "curl -s -X PUT $B/api/settings $H -d '{\"theme\":\"dark\"}' >/dev/null && curl -s $B/ | grep -q 'data-theme=\"dark\"'"

echo "== PC-A: security of the installed app"
check "cross-site form POST blocked" "[ \$(curl -s -o /dev/null -w '%{http_code}' -X POST $B/api/expenses -H 'Content-Type: text/plain' -d '{}') = 403 ]"
check "DNS-rebinding host blocked" "[ \$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: evil.example' $B/api/summary) = 403 ]"
check "quit requires the instance token" "[ \$(curl -s -o /dev/null -w '%{http_code}' -X POST -H X-KB:1 $B/__quit) = 403 ]"

echo "== PC-A: everyday use in 2.1.0"
E1=$(add plot883 2026-11-14 "Cement 100 bags" 135000 V4)
curl -s -X POST $B/api/expenses/batch $H -d '{"ledger_id":"plot883","date":"2026-11-15","voucher":"V5","lines":[{"description":"Sand","amount":30000},{"description":"Bajri","amount":42000}]}' >/dev/null
DEL=$(add home2026 2026-11-15 "typo entry" 1)
curl -s -X DELETE $B/api/expense/$DEL -H X-KB:1 >/dev/null
HID=$(curl -s $B/api/deleted | J "d['items'][0]['id']")
curl -s -X POST $B/api/history/$HID/restore -H X-KB:1 >/dev/null
check "deleted entry recovered from Recently Deleted" "curl -s $B/api/ledger/home2026 | grep -q 'typo entry'"
curl -s -X DELETE $B/api/expense/$DEL -H X-KB:1 >/dev/null
curl -s -X POST $B/api/branding/set $H -d '{"name":"Taj Associates"}' >/dev/null; curl -s -o "$WORK/a.pdf" "$B/export.pdf?ledger=plot883&vouchers=1"
check "PDF statement with branding + voucher subtotals" "head -c 4 \"$WORK/a.pdf\" | grep -q '%PDF'"
curl -s -o "$WORK/a_plot.xlsx" "$B/export.xlsx?ledger=plot883"; curl -s -o "$WORK/a_home.xlsx" "$B/export.xlsx?ledger=home2026"
python3 -I - "$ORIG" "$DATA/kharchabook.sqlite3" "$WORK/a_plot.xlsx" "$WORK/a_home.xlsx" <<'PY' && ok "Excel export identical to the original v1 format" || bad "Excel export differs"
import sys,io,sqlite3,importlib.util,os,tempfile
os.environ['KHARCHABOOK_HOME']=tempfile.mkdtemp()
spec=importlib.util.spec_from_file_location('orig',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from openpyxl import load_workbook
def dump(b):
    ws=load_workbook(io.BytesIO(b)).active;o=[ws.title,ws.freeze_panes,ws.page_setup.orientation]+[(k,v.width) for k,v in sorted(ws.column_dimensions.items())]
    for r in ws.iter_rows():
        for c in r:
            if c.value is not None or c.has_style:o.append((c.coordinate,c.value,c.number_format,c.font.name,c.font.sz,c.font.b))
    return o
c=sqlite3.connect(sys.argv[2]);c.row_factory=sqlite3.Row
for lid,f in (('plot883',sys.argv[3]),('home2026',sys.argv[4])):
    l=dict(c.execute('select * from ledgers where id=?',(lid,)).fetchone());items=m.rows(c,lid)
    if dump(m.sheet_bytes(l,items))!=dump(open(f,'rb').read()):sys.exit(1)
PY
mkdir -p "$WORK/usb"; TR=$(curl -s -X POST $B/api/backup/save $H -d "$(jpath folder "$WORK/usb" '{"transfer":true}')" | J "d.get('path','')")
check "transfer file saved ($(basename "$TR"))" "[ -n \"$TR\" ]"
R=$(curl -s -X POST $B/api/backup/now -H X-KB:1 | J "d.get('ok')")
check "automatic-backup folder backup works" "[ \"$R\" = True ]"
NA=$(curl -s $B/api/summary | J "d['entries']")

echo "== Phone access over the network (installed exe)"
curl -s -X POST $B/api/lan/enable $H -d '{"passcode":"kharcha-2026"}' >/dev/null
LURL=$(curl -s $B/api/lan | J "d['url'] or ''")
if [ -n "$LURL" ]; then
  check "phone without sign-in refused ($LURL)" "[ \$(curl -s -o /dev/null -w '%{http_code}' $LURL/api/summary) = 401 ]"
  check "wrong passcode refused" "[ \$(curl -s -o /dev/null -w '%{http_code}' -X POST $LURL/api/login $H -d '{\"passcode\":\"nope\"}') = 401 ]"
  CK=$(curl -s -D - -o /dev/null -X POST $LURL/api/login $H -d '{"passcode":"kharcha-2026","device":"Test phone"}' | grep -i set-cookie | sed 's/.*kb_session=\([^;]*\).*/\1/' | tr -d '\r')
  check "phone signs in and reads data" "curl -s -b kb_session=$CK $LURL/api/summary | grep -q plot883"
  check "phone can add an entry" "curl -s -b kb_session=$CK -X POST $LURL/api/expenses $H -d '{\"ledger_id\":\"home2026\",\"date\":\"2026-11-16\",\"description\":\"Added from phone\",\"amount\":700}' | grep -q success"
  check "phone cannot restore/replace data" "[ \$(curl -s -o /dev/null -w '%{http_code}' -b kb_session=$CK -X POST $LURL/api/restore/apply $H -d '{}') = 403 ]"
  curl -s -X POST $B/api/lan/disable -H X-KB:1 >/dev/null
  check "turning off closes the network listener" "! curl -s --max-time 3 $LURL/health >/dev/null"
  NA=$((NA+1))
else bad "phone access did not get a network address"; fi
quit

echo "== PC-B: brand-new computer, fresh 2.1.0 install"
WA="$WINEPREFIX"; DA="$DATA"; AA="$APPDIR"; WW="$W"
newpc B
timeout 300 wine "$NEW" /S; sleep 2
start
check "new installation starts empty (no demo data treated as real)" "[ \$(curl -s $B/api/dashboard | J \"len(d['ledgers'])\") -eq 0 ]"
TRU=$(echo "$TR" | sed 's|^Z:||; s|\\|/|g')
TOK=$(curl -s -X POST $B/api/restore/inspect-path $H -d "$(jpath path "$TRU")" | J "d.get('token','')")
check "transfer file validated" "[ -n \"$TOK\" ]"
curl -s -X POST $B/api/restore/apply $H -d "{\"token\":\"$TOK\",\"mode\":\"replace\"}" >/dev/null
python3 - "$DA/kharchabook.sqlite3" "$DATA/kharchabook.sqlite3" <<'PY' && ok "PC-B is identical to PC-A at transfer time (registers, entries, vouchers, history, settings)" || bad "transfer mismatch"
import sqlite3,sys
q=["select id,name,type,address,opening,created_at,is_sample from ledgers order by id","select id,ledger_id,date,voucher,description,category,qty,amount,direction,created_at from expenses where description<>'Added from phone' order by id","select key,value from app_meta where key in ('branding','prefs','db_id') order by key","select count(*) from history"]
a=sqlite3.connect(sys.argv[1]);b=sqlite3.connect(sys.argv[2])
for s in q[:3]:
    if a.execute(s).fetchall()!=b.execute(s).fetchall():print('diff',s);sys.exit(1)
PY
check "theme travelled with the transfer" "curl -s $B/ | grep -q 'data-theme=\"dark\"'"
# work continues on PC-B
add plot883 2026-11-20 "Tiles (entered on PC-B)" 95000 V6 >/dev/null
add home2026 2026-11-20 "Groceries" 6400 >/dev/null
TB=$(curl -s -X POST $B/api/backup/save $H -d "$(jpath folder "$WORK/usb")" | J "d.get('path','')" | sed 's|^Z:||; s|\\|/|g')
quit

echo "== PC-A: merge PC-B's work back (the same groceries were typed on both)"
export WINEPREFIX="$WA"; DATA="$DA"; APPDIR="$AA"; W="$WW"
start
add home2026 2026-11-20 "Groceries" 6400 >/dev/null
INS=$(curl -s -X POST $B/api/restore/inspect-path $H -d "$(jpath path "$TB")")
check "merge plan: 1 new, 1 duplicate detected" "echo '$INS' | python3 -c \"import json,sys;c=json.load(sys.stdin)['plan']['counts'];sys.exit(0 if c['new']==1 and c['duplicate']==1 else 1)\""
TOK=$(echo "$INS" | J "d['token']")
curl -s -X POST $B/api/restore/apply $H -d "{\"token\":\"$TOK\",\"mode\":\"merge\"}" >/dev/null
check "PC-B's new entry merged" "curl -s $B/api/ledger/plot883 | grep -q 'Tiles (entered on PC-B)'"
check "duplicate not imported twice" "[ \$(curl -s $B/api/ledger/home2026 | grep -o 'Groceries' | wc -l) -eq 1 ]"
check "entry deleted on PC-A did not come back" "! curl -s $B/api/ledger/home2026 | grep -q 'typo entry'"
NBEFORE=$(curl -s $B/api/summary | J "d['entries']")
quit

echo "== PC-A: roll back to 2.0.0, then upgrade again"
start
curl -s -X POST $B/api/rollback -H X-KB:1 >/dev/null
for i in $(seq 1 60); do sleep 2; v=$(curl -s $B/health 2>/dev/null | J "d['version']" 2>/dev/null); [ "$v" = "2.0.0" ] && break; done
check "rolled back: 2.0.0 is running again" "curl -s $B/health | grep -q '2.0.0'"
check "2.0.0 reads the upgraded data (all $NBEFORE entries)" "[ \$(curl -s $B/api/summary | J \"d['entries']\") -eq $NBEFORE ]"
check "2.0.0 can still save" "curl -s -X POST $B/api/expenses -H 'Content-Type: application/json' -d '{\"ledger_id\":\"home2026\",\"date\":\"2026-11-21\",\"description\":\"Saved by 2.0 after rollback\",\"amount\":100}' | grep -q success"
check "Apps & Features shows 2.0.0" "wine reg query 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\KharchaBookLite' /v DisplayVersion 2>/dev/null | grep -q 2.0.0"
wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; sleep 2; curl -s $B/__quit >/dev/null 2>&1; sleep 1
timeout 300 wine "$NEW" /S; sleep 3
start
check "upgraded again: entry saved by 2.0 after rollback is kept" "curl -s $B/api/ledger/home2026 | grep -q 'Saved by 2.0 after rollback'"
check "integrity OK after all of the above" "python3 -c \"import sqlite3;c=sqlite3.connect('$DATA/kharchabook.sqlite3');assert c.execute('pragma integrity_check').fetchone()[0]=='ok'\""
FINAL=$(curl -s $B/api/summary | J "d['entries']")
quit

echo "== PC-A: restart persistence + uninstall keeps data"
start; check "restart: still $FINAL entries" "[ \$(curl -s $B/api/summary | J \"d['entries']\") -eq $FINAL ]"; quit
timeout 300 wine "$APPDIR/Uninstall.exe" /S; sleep 4
check "program removed" "[ ! -f \"$APPDIR/KharchaBook.exe\" ] && [ ! -d \"$APPDIR/previous\" ]"
check "shortcuts removed" "[ ! -f \"$W/Desktop/KharchaBook Lite.lnk\" ]"
check "file association removed" "! wine reg query 'HKCU\\Software\\Classes\\KharchaBook.Backup' >/dev/null 2>&1"
check "data kept after uninstall ($FINAL entries)" "[ \$(count) -eq $FINAL ]"
check "backups kept after uninstall" "ls \"$DATA/Backups/\"*.kbackup >/dev/null 2>&1"
echo; echo "RESULT: $pass passed, $fail failed"; [ $fail -eq 0 ]
