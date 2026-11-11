#!/usr/bin/env bash
# End-to-end installer test under Wine (Linux CI). Mirrors the manual Windows checklist:
# fresh machine with a v1 database -> install -> shortcuts/registry -> data preserved ->
# save entry -> Excel export (original format) -> PDF -> restart -> persisted -> uninstall keeps data.
# Usage: packaging/test_installer_wine.sh <Setup.exe> <original_v1_app.py> <work_dir>
set -uo pipefail
SETUP=$(readlink -f "$1"); ORIG=$(readlink -f "$2"); WORK=$(readlink -f "$3")
export WINEPREFIX="$WORK/wineprefix-test" WINEDEBUG=-all
PORT=8765; B="http://127.0.0.1:$PORT"
pass=0; fail=0
ok(){ echo "  PASS  $1"; pass=$((pass+1)); }
bad(){ echo "  FAIL  $1"; fail=$((fail+1)); }
check(){ if eval "$2"; then ok "$1"; else bad "$1"; fi; }
wait_up(){ for i in $(seq 1 60); do curl -sf "$B/health" >/dev/null && return 0; sleep 1; done; return 1; }

rm -rf "$WINEPREFIX"; wineboot -i >/dev/null 2>&1; sleep 2
U=$(ls "$WINEPREFIX/drive_c/users" | grep -v Public | head -1); W="$WINEPREFIX/drive_c/users/$U"
DATA="$W/KharchaBookLite"; APPDIR="$W/AppData/Local/Programs/KharchaBook Lite"
echo "== 1. Existing v1 database (created by the original app.py)"
(KHARCHABOOK_HOME="$DATA" KHARCHABOOK_PORT=8830 python3 -I "$ORIG" --no-browser >/dev/null 2>&1 &)
for i in $(seq 1 20); do curl -sf http://127.0.0.1:8830/health >/dev/null && break; sleep .5; done
curl -s -X POST http://127.0.0.1:8830/api/expenses -H 'Content-Type: application/json' \
  -d '{"ledger_id":"plot883","date":"2026-11-05","voucher":"V3","description":"LEGACY V1 ENTRY - steel","category":"Material","qty":"2","amount":"87500","direction":"expense"}' >/dev/null
pkill -f -- "$ORIG --no-browser"; sleep 1
V1COUNT=$(python3 -c "import sqlite3;print(sqlite3.connect('$DATA/kharchabook.sqlite3').execute('select count(*) from expenses').fetchone()[0])")
check "v1 database has $V1COUNT entries before install" "[ $V1COUNT -gt 0 ]"

echo "== 2. Silent install"
timeout 300 wine "$SETUP" /S; sleep 2
check "program installed to %LOCALAPPDATA%\\Programs" "[ -f \"$APPDIR/KharchaBook.exe\" ]"
check "uninstaller written" "[ -f \"$APPDIR/Uninstall.exe\" ]"
check "desktop shortcut created" "[ -f \"$W/Desktop/KharchaBook Lite.lnk\" ]"
check "Start Menu entry created" "[ -f \"$W/AppData/Roaming/Microsoft/Windows/Start Menu/Programs/KharchaBook Lite.lnk\" ]"
check "Apps & Features registry entry" "wine reg query 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\KharchaBookLite' /v DisplayName 2>/dev/null | grep -q 'KharchaBook Lite'"
check "no Python on the test machine (python*.exe absent)" "[ -z \"$(find \"$WINEPREFIX/drive_c\" -iname 'python*.exe' | head -1)\" ]"

echo "== 3. First launch (installed exe, headless test mode)"
(cd "$APPDIR" && timeout 600 wine KharchaBook.exe --server >/dev/null 2>&1 &)
check "app starts and answers" "wait_up"
check "existing v1 entry visible" "curl -s $B/api/ledger/plot883 | grep -q 'LEGACY V1 ENTRY'"
N0=$(curl -s $B/api/summary | python3 -c "import json,sys;print(json.load(sys.stdin)['entries'])")
check "all $V1COUNT v1 entries preserved" "[ $N0 -eq $V1COUNT ]"
check "UI served" "curl -s $B/ | grep -q 'app.js'"
echo "== 4. Data saving"
ID=$(curl -s -X POST $B/api/expenses -H 'X-KB: 1' -H 'Content-Type: application/json' -d '{"ledger_id":"plot883","date":"2026-11-10","voucher":"V3","description":"INSTALL TEST - cement 50 bags","category":"Material","qty":50,"amount":67500,"direction":"expense"}' | python3 -c "import json,sys;print(json.load(sys.stdin)['id'])")
check "new expense saved (id $ID)" "[ -n \"$ID\" ]"
check "edit saved" "curl -s -X PUT $B/api/expense/$ID -H 'X-KB: 1' -H 'Content-Type: application/json' -d '{\"ledger_id\":\"plot883\",\"date\":\"2026-11-10\",\"voucher\":\"V3\",\"description\":\"INSTALL TEST - cement 50 bags\",\"category\":\"Material\",\"qty\":50,\"amount\":68000,\"direction\":\"expense\"}' | grep -q success"
echo "== 5. Exports"
curl -s -o "$WORK/test_plot.xlsx" "$B/export.xlsx?ledger=plot883"; curl -s -o "$WORK/test_home.xlsx" "$B/export.xlsx?ledger=home2026"
curl -s -o "$WORK/test_plot.pdf" "$B/export.pdf?ledger=plot883"
check "PDF statement generated" "head -c 5 \"$WORK/test_plot.pdf\" | grep -q '%PDF'"
python3 -I - "$ORIG" "$DATA/kharchabook.sqlite3" "$WORK/test_plot.xlsx" "$WORK/test_home.xlsx" <<'PY' && ok "Excel files identical to original v1 format" || bad "Excel format differs from original"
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
c=sqlite3.connect(sys.argv[2]);c.row_factory=sqlite3.Row
for lid,f in (('plot883',sys.argv[3]),('home2026',sys.argv[4])):
    l=dict(c.execute('select * from ledgers where id=?',(lid,)).fetchone())
    items=[dict(r) for r in c.execute('select * from expenses where ledger_id=? order by date,created_at,rowid',(lid,))]
    a=dump(m.sheet_bytes(l,items));b=dump(open(f,'rb').read())
    if a!=b: print('DIFF',lid);sys.exit(1)
PY
echo "== 6. Restart"
wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; sleep 2
check "app closed by --quit" "! curl -sf $B/health >/dev/null"
(cd "$APPDIR" && timeout 600 wine KharchaBook.exe --server >/dev/null 2>&1 &)
check "app restarts" "wait_up"
check "saved + edited entry persisted after restart" "curl -s $B/api/ledger/plot883 | python3 -c \"import json,sys;d=json.load(sys.stdin);x=[i for i in d['items'] if i['id']=='$ID'];sys.exit(0 if x and x[0]['amount']==68000 else 1)\""
wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; sleep 2
echo "== 7. Desktop launch mode (window falls back to default browser under Wine)"
(cd "$APPDIR" && timeout 120 wine KharchaBook.exe >/dev/null 2>&1 &)
check "desktop-mode launch serves the app" "wait_up"
wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; sleep 2
echo "== 8. Upgrade-in-place (re-run installer over existing install)"
timeout 300 wine "$SETUP" /S; sleep 2
check "reinstall keeps data" "python3 -c \"import sqlite3;import sys;sys.exit(0 if sqlite3.connect('$DATA/kharchabook.sqlite3').execute('select count(*) from expenses where id=?',('$ID',)).fetchone()[0]==1 else 1)\""
echo "== 9. Uninstall (silent)"
timeout 300 wine "$APPDIR/Uninstall.exe" /S; sleep 4
check "program files removed" "[ ! -f \"$APPDIR/KharchaBook.exe\" ]"
check "desktop shortcut removed" "[ ! -f \"$W/Desktop/KharchaBook Lite.lnk\" ]"
check "Start Menu entry removed" "[ ! -f \"$W/AppData/Roaming/Microsoft/Windows/Start Menu/Programs/KharchaBook Lite.lnk\" ]"
check "registry entry removed" "! wine reg query 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\KharchaBookLite' >/dev/null 2>&1"
check "expense database kept after uninstall" "[ -f \"$DATA/kharchabook.sqlite3\" ]"
NOW=$(python3 -c "import sqlite3;print(sqlite3.connect('$DATA/kharchabook.sqlite3').execute('select count(*) from expenses').fetchone()[0])")
check "entries intact after uninstall ($NOW = $V1COUNT v1 + 1 new)" "[ $NOW -eq $((V1COUNT+1)) ]"
echo; echo "RESULT: $pass passed, $fail failed"; [ $fail -eq 0 ]
