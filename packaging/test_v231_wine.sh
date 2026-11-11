#!/usr/bin/env bash
# 2.3.0 (as delivered) -> 2.3.1 through the real UI and the signed update folder; receipts, settings,
# Excel and backups must come through unchanged; 2.3.1 fixes checked in the installed exe.
# Usage: test_v231_wine.sh <Setup-2.3.0.exe> <signed update folder> <test files dir> <work>
set -uo pipefail
V230=$(readlink -f "$1"); UPD=$(readlink -f "$2"); F=$(readlink -f "$3"); WORK=$(readlink -f "$4")
HERE=$(cd "$(dirname "$0")" && pwd); JS="$HERE/test-support"
export WINEDEBUG=-all; pass=0; fail=0
ok(){ echo "  PASS  $1"; pass=$((pass+1)); }; bad(){ echo "  FAIL  $1"; fail=$((fail+1)); }
check(){ if eval "$2"; then ok "$1"; else bad "$1"; fi; }
J(){ python3 -c "import json,sys;d=json.load(sys.stdin);print($1)"; }
H='-H X-KB:1 -H Content-Type:application/json'
win(){ echo "Z:$(echo "$1" | sed 's#/#\\\\#g')"; }
B=http://127.0.0.1:8765
rm -rf "$WORK"; mkdir -p "$WORK"; export WINEPREFIX="$WORK/pc"; wineboot -i >/dev/null 2>&1; sleep 2
U=$(ls "$WINEPREFIX/drive_c/users" | grep -v Public | head -1); W="$WINEPREFIX/drive_c/users/$U"; DATA="$W/KharchaBookLite"; APPDIR="$W/AppData/Local/Programs/KharchaBook Lite"
up(){ for i in $(seq 1 120); do curl -sf $B/health >/dev/null && return 0; sleep 1; done; return 1; }
ver(){ curl -s $B/health 2>/dev/null | J "d['version']" 2>/dev/null; }
count(){ curl -s $B/api/summary | J "d['entries']"; }
attach(){ curl -s -X POST "$B/api/expense/$1/attachments" -H X-KB:1 -H "X-Filename: $3" -H 'Content-Type: application/octet-stream' --data-binary @"$2" | J "d['id']"; }
echo "== KharchaBook 2.3.0 (delivered installer) in use"
timeout 300 wine "$V230" /S; sleep 2; (cd "$APPDIR" && timeout 1500 wine KharchaBook.exe --server >/dev/null 2>&1 &); up
check "2.3.0 running" "[ \"$(ver)\" = 2.3.0 ]"
curl -s -X POST $B/api/sample/load -H X-KB:1 >/dev/null
P=sample-plot; X=$(curl -s $B/api/ledger/$P | J "d['items'][-1]['id']")
A1=$(attach $X "$F/bill_photo.jpg" bill.jpg); A2=$(attach $X "$F/invoice.pdf" inv.pdf)
curl -s -X POST $B/api/prefs/set $H -d '{"theme":"dark"}' >/dev/null
mkdir -p "$WORK/MyBackups"; curl -s -X PUT $B/api/backup/config $H -d "{\"destinations\":[{\"id\":\"local\",\"folder\":\"$(win "$WORK/MyBackups")\",\"enabled\":true,\"keep\":10}]}" >/dev/null
curl -s -X POST $B/api/backup/now $H -d '{"wait":true}' >/dev/null
UF="$WORK/My Drive/KharchaBook Updates"; mkdir -p "$UF"; cp "$UPD"/* "$UF"/
curl -s -X PUT $B/api/updates/config $H -d "{\"source\":\"folder\",\"folder\":\"$(win "$UF")\",\"channel\":\"stable\"}" >/dev/null
N=$(count); curl -s -o "$WORK/b.xlsx" "$B/export.xlsx?ledger=$P"
echo "== Settings > Software Updates > Check > Download > Install (real UI)"
node "$JS/upd_ui.js" $B "$WORK" 2>&1 | sed 's/^/    /'
for i in $(seq 1 90); do [ "$(ver)" = 2.3.1 ] && break; sleep 2; done
check "re-opened by itself as 2.3.1" "[ \"$(ver)\" = 2.3.1 ]"
check "pre-update backup (with receipts) made" "f=\$(ls -t \"$DATA/Backups/Safety/\"*'update to 2.3.1'* | head -1); python3 -c \"import zipfile,json,sys;m=json.loads(zipfile.ZipFile(sys.argv[1]).read('manifest.json'));sys.exit(0 if m['attachments']['count']==2 else 1)\" \"\$f\""
check "update reported as successful" "curl -s $B/api/info | python3 -c \"import json,sys;r=json.load(sys.stdin).get('update_result') or {};sys.exit(0 if r.get('ok') and r.get('from')=='2.3.0' else 1)\""
check "all $N entries intact, data format 4 (no migration needed)" "[ $(count) -eq $N ] && python3 -c \"import sqlite3;c=sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True);assert c.execute('pragma user_version').fetchone()[0]==4\""
check "receipts byte-identical after the update" "curl -s $B/api/attachment/$A1 | cmp -s - \"$F/bill_photo.jpg\" && curl -s $B/api/attachment/$A2 | cmp -s - \"$F/invoice.pdf\""
check "preferences + backup settings kept" "curl -s $B/api/prefs | grep -q dark && curl -s $B/api/backups | python3 -c \"import json,sys;d=[x for x in json.load(sys.stdin)['destinations'] if x['id']=='local'][0];sys.exit(0 if d['keep']==10 and 'MyBackups' in d['folder'] and d['stored']['count']>=1 else 1)\""
curl -s -o "$WORK/a.xlsx" "$B/export.xlsx?ledger=$P"
check "Excel export identical before/after" "python3 -c \"
from openpyxl import load_workbook
d=lambda f:[[(c.value,c.number_format) for c in r] for r in load_workbook(f).active.iter_rows()]
assert d('$WORK/b.xlsx')==d('$WORK/a.xlsx')\""
LB=$(ls -t "$WORK/MyBackups/"*.kbackup | head -1)
check "Verify a backup in the exe (non-destructive)" "curl -s -X POST $B/api/backup/verify $H -d '{\"path\":\"$(win "$LB")\"}' | python3 -c \"import json,sys;r=json.load(sys.stdin);sys.exit(0 if r['ok'] and r['attachments']==2 else 1)\" && [ $(count) -eq $N ]"
echo "== 2.3.1 fixes in the installed exe (UI driven by Playwright)"
node "$JS/dbl.js" $B 2>&1 | sed 's/^/    /' > "$WORK/dbl.out"; cat "$WORK/dbl.out"
check "repeated Enter / Ctrl+Enter saves each entry once (quick entry, sheet, voucher, dashboard)" "[ \$(grep -c -- '-> 1\$' \"$WORK/dbl.out\") -eq 4 ]"
check "possible-duplicate notice from the exe" "curl -s -X POST $B/api/expenses $H -d '{\"ledger_id\":\"$P\",\"date\":\"2026-11-02\",\"description\":\"water bouzer\",\"amount\":3400}' | grep -q similar"
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; sleep 2
check "Check for Updates on 2.3.1: up to date" "[ \"$(curl -s $B/api/updates | J "d['status']['state']")\" = uptodate ]"
wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; sleep 3
echo; echo "RESULT: $pass passed, $fail failed"; [ $fail -eq 0 ]
