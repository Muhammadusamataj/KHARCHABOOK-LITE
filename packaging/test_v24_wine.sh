#!/usr/bin/env bash
# 2.3.1 (as delivered) -> 2.4.0 through the real UI and the signed local-folder update source.
# Data, receipts, settings, backups and the full Excel export must come through unchanged;
# 2.4 features (units, filtered/period exports, read-only calculations) checked in the installed exe.
# Usage: test_v24_wine.sh <Setup-2.3.1.exe> <signed update folder> <test files dir> <work>
set -uo pipefail
OLD=$(readlink -f "$1"); UPD=$(readlink -f "$2"); F=$(readlink -f "$3"); WORK=$(readlink -f "$4")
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
hash(){ python3 -c "import sqlite3,hashlib;c=sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True);print(hashlib.sha256(repr(c.execute('select id,ledger_id,date,voucher,description,category,subcategory,qty,rate,unit,amount,direction from expenses order by id').fetchall()).encode()).hexdigest())"; }
echo "== KharchaBook 2.3.1 (delivered installer) in use"
timeout 300 wine "$OLD" /S; sleep 2; (cd "$APPDIR" && timeout 1500 wine KharchaBook.exe --server >/dev/null 2>&1 &); up
check "2.3.1 running" "[ \"$(ver)\" = 2.3.1 ]"
curl -s -X POST $B/api/sample/load -H X-KB:1 >/dev/null
P=sample-plot; X=$(curl -s $B/api/ledger/$P | J "[x for x in d['items'] if x['description'].startswith('GERA 3')][0]['id']")
A1=$(attach $X "$F/bill_photo.jpg" bill.jpg); A2=$(attach $X "$F/invoice.pdf" inv.pdf)
curl -s -X POST $B/api/prefs/set $H -d '{"theme":"dark"}' >/dev/null
mkdir -p "$WORK/MyBackups"; curl -s -X PUT $B/api/backup/config $H -d "{\"destinations\":[{\"id\":\"local\",\"folder\":\"$(win "$WORK/MyBackups")\",\"enabled\":true,\"keep\":10}]}" >/dev/null
curl -s -X POST $B/api/backup/now $H -d '{"wait":true}' >/dev/null
UF="$WORK/My Drive/KharchaBook Updates"; mkdir -p "$UF"; cp "$UPD"/* "$UF"/
curl -s -X PUT $B/api/updates/config $H -d "{\"source\":\"folder\",\"folder\":\"$(win "$UF")\",\"channel\":\"stable\"}" >/dev/null
N=$(count); HB=$(hash); curl -s -o "$WORK/b.xlsx" "$B/export.xlsx?ledger=$P"; curl -s -o "$WORK/bh.xlsx" "$B/export.xlsx?ledger=sample-home"
echo "== Settings > Software Updates > Check > Download > Install (real UI)"
node "$JS/upd_ui.js" $B "$WORK" 2>&1 | sed 's/^/    /'
for i in $(seq 1 90); do [ "$(ver)" = 2.4.0 ] && break; sleep 2; done
check "re-opened by itself as 2.4.0" "[ \"$(ver)\" = 2.4.0 ]"
check "pre-update backup (with receipts) made" "f=\$(ls -t \"$DATA/Backups/Safety/\"*'update to 2.4.0'* | head -1); python3 -c \"import zipfile,json,sys;m=json.loads(zipfile.ZipFile(sys.argv[1]).read('manifest.json'));sys.exit(0 if m['attachments']['count']==2 else 1)\" \"\$f\""
check "update reported as successful" "curl -s $B/api/info | python3 -c \"import json,sys;r=json.load(sys.stdin).get('update_result') or {};sys.exit(0 if r.get('ok') and r.get('from')=='2.3.1' else 1)\""
check "all $N entries intact and unchanged (row hash), data format 4 (no migration)" "[ $(count) -eq $N ] && [ \"$(hash)\" = \"$HB\" ] && python3 -c \"import sqlite3;c=sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True);assert c.execute('pragma user_version').fetchone()[0]==4\""
check "receipts byte-identical after the update" "curl -s $B/api/attachment/$A1 | cmp -s - \"$F/bill_photo.jpg\" && curl -s $B/api/attachment/$A2 | cmp -s - \"$F/invoice.pdf\""
check "preferences + backup settings kept" "curl -s $B/api/prefs | grep -q dark && curl -s $B/api/backups | python3 -c \"import json,sys;d=[x for x in json.load(sys.stdin)['destinations'] if x['id']=='local'][0];sys.exit(0 if d['keep']==10 and 'MyBackups' in d['folder'] else 1)\""
curl -s -o "$WORK/a.xlsx" "$B/export.xlsx?ledger=$P"; curl -s -o "$WORK/ah.xlsx" "$B/export.xlsx?ledger=sample-home"
CMP='from openpyxl import load_workbook
d=lambda f:[[(c.value,c.number_format,c.font.b,c.alignment.horizontal) for c in r] for r in load_workbook(f).active.iter_rows()]'
check "full Excel export identical before/after (plot + general register: values, formulas, formats)" "python3 -c \"$CMP
assert d('$WORK/b.xlsx')==d('$WORK/a.xlsx') and d('$WORK/bh.xlsx')==d('$WORK/ah.xlsx')\""
echo "== 2.4 in the installed exe"
curl -s -o "$WORK/p.xlsx" "$B/export.xlsx?ledger=$P&from=2026-10-01&to=2026-11-30"
check "period export: one Brought forward balance row, closing = independent running total" "python3 \"$HERE/test-support/check_period.py\" \"$WORK/p.xlsx\" $B $P 2026-10-01 2026-11-30"
curl -s -o "$WORK/f.xlsx" "$B/export.xlsx?ledger=$P&q=gera%2C%20gaira"
check "filtered (search) export lists only matching entries" "python3 -c \"
from openpyxl import load_workbook
ws=load_workbook('$WORK/f.xlsx').active; t=' '.join(str(c.value) for r in ws.iter_rows() for c in r if c.value)
assert 'GERA 3' in t and 'GAIRA 03' in t and 'WATER BOUZER' not in t and 'Commission' not in t\""
U=$(curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$P\",\"date\":\"2026-11-06\",\"description\":\"Cement Bestway\",\"qty\":50,\"rate\":1450,\"unit\":\"bags\",\"amount\":72500}" | J "d.get('id') or d['item']['id']")
check "optional unit saved by the exe (\"50 bags\"), no schema change" "curl -s $B/api/ledger/$P | python3 -c \"import json,sys;x=[i for i in json.load(sys.stdin)['items'] if i['id']=='$U'][0];sys.exit(0 if x['unit']=='bags' and x['qty']==50 else 1)\" && python3 -c \"import sqlite3;c=sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True);assert c.execute('pragma user_version').fetchone()[0]==4\""
HB2=$(hash); curl -s -o /dev/null "$B/export.xlsx?ledger=$P&q=gera"; curl -s -o /dev/null "$B/export.pdf?ledger=$P&q=gera"; curl -s -o /dev/null "$B/export.xlsx?ledger=$P&from=2026-10-01"
check "exports and calculations are read-only (row hash unchanged)" "[ \"$(hash)\" = \"$HB2\" ]"
node "$JS/v24_exe.js" $B 2>&1 | sed 's/^/    /' > "$WORK/v24.out"; cat "$WORK/v24.out"
check "selection bar + Gera search + summary in the installed exe UI" "! grep -q FAIL \"$WORK/v24.out\" && [ \$(grep -c PASS \"$WORK/v24.out\") -ge 4 ]"
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; sleep 2
check "Check for Updates on 2.4.0: up to date" "[ \"$(curl -s $B/api/updates | J "d['status']['state']")\" = uptodate ]"
wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; sleep 3
echo; echo "RESULT: $pass passed, $fail failed"; [ $fail -eq 0 ]
