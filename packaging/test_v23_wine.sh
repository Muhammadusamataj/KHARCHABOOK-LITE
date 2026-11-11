#!/usr/bin/env bash
# KharchaBook 2.3 Windows test under Wine with the real installers / installed exe:
#  PC-A: 2.2.1 in use -> Settings > Software Updates > Check > Download > Install (real UI, signed folder) -> 2.3.0
#        -> attachments in the exe (photo, PNG, WEBP, PDF, refused file, thumbnails), phone upload over Wi-Fi,
#        Back Up Now to local + encrypted Google Drive folder (receipts inside), restart
#  PC-B: fresh 2.3.0 -> restore transfer file (replace) -> receipts verified; encrypted backup unlock + merge
#  PC-A: merge PC-B's transfer twice (no duplicates); remove + recover; go back to 2.2.1 (limitation check);
#        reinstall 2.3.0 -> receipts intact
# Usage: test_v23_wine.sh <Setup-2.2.1.exe> <Setup-2.3.0.exe> <signed update folder> <test files dir> <v1 app.py> <work>
set -uo pipefail
V221=$(readlink -f "$1"); V230=$(readlink -f "$2"); UPD=$(readlink -f "$3"); F=$(readlink -f "$4"); ORIG=$(readlink -f "$5"); WORK=$(readlink -f "$6")
HERE=$(cd "$(dirname "$0")" && pwd); JS="$HERE/test-support"
export WINEDEBUG=-all; pass=0; fail=0
ok(){ echo "  PASS  $1"; pass=$((pass+1)); }; bad(){ echo "  FAIL  $1"; fail=$((fail+1)); }
check(){ if eval "$2"; then ok "$1"; else bad "$1"; fi; }
J(){ python3 -c "import json,sys;d=json.load(sys.stdin);print($1)"; }
H='-H X-KB:1 -H Content-Type:application/json'
win(){ echo "Z:$(echo "$1" | sed 's#/#\\\\#g')"; }
B=http://127.0.0.1:8765
pc(){ export WINEPREFIX="$WORK/pc-$1"; U=$(ls "$WINEPREFIX/drive_c/users" 2>/dev/null | grep -v Public | head -1); W="$WINEPREFIX/drive_c/users/$U"; DATA="$W/KharchaBookLite"; APPDIR="$W/AppData/Local/Programs/KharchaBook Lite"; }
newpc(){ export WINEPREFIX="$WORK/pc-$1"; rm -rf "$WINEPREFIX"; wineboot -i >/dev/null 2>&1; sleep 2; pc "$1"; }
up(){ for i in $(seq 1 120); do curl -sf $B/health >/dev/null && return 0; sleep 1; done; return 1; }
start(){ (cd "$APPDIR" && timeout 1500 wine KharchaBook.exe --server >/dev/null 2>&1 &); up; }
quit(){ wine "$APPDIR/KharchaBook.exe" --quit >/dev/null 2>&1; for i in $(seq 1 30); do curl -sf $B/health >/dev/null || return 0; sleep .5; done; }
ver(){ curl -s $B/health 2>/dev/null | J "d['version']" 2>/dev/null; }
waitver(){ for i in $(seq 1 ${2:-90}); do [ "$(ver)" = "$1" ] && return 0; sleep 2; done; return 1; }
count(){ curl -s $B/api/summary | J "d['entries']"; }
attach(){ curl -s -X POST "$B/api/expense/$1/attachments" -H X-KB:1 -H "X-Filename: $3" -H 'Content-Type: application/octet-stream' --data-binary @"$2"; }
nfiles(){ find "$DATA/Attachments" -type f -regextype posix-extended -regex '.*/[0-9a-f]{2}/[0-9a-f]{64}\.[a-z]+' | wc -l; }
natt(){ curl -s "$B/api/expense/$1/attachments" | J "len(d['items'])"; }
rm -rf "$WORK"; mkdir -p "$WORK"

echo "== PC-A: KharchaBook 2.2.1 in use"
newpc A; timeout 300 wine "$V221" /S; sleep 2; start
check "2.2.1 installed and running" "[ \"$(ver)\" = 2.2.1 ]"
P=$(curl -s -X POST $B/api/ledgers $H -d '{"name":"Plot No. 883","type":"plot","opening":19100000}' | J "d['id']")
G=$(curl -s -X POST $B/api/ledgers $H -d '{"name":"Home 2026","type":"general"}' | J "d['id']")
X1=$(curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$P\",\"date\":\"2026-11-01\",\"description\":\"Cement 50 bags Ali Traders\",\"amount\":72500,\"voucher\":\"V1\",\"category\":\"Material\",\"subcategory\":\"Cement\",\"qty\":50,\"rate\":1450}" | J "d['id']")
X2=$(curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$P\",\"date\":\"2026-11-02\",\"description\":\"Steel 2 ton\",\"amount\":480000,\"voucher\":\"V2\",\"category\":\"Material\"}" | J "d['id']")
X3=$(curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$G\",\"date\":\"2026-11-03\",\"description\":\"Electricity bill\",\"amount\":18500,\"category\":\"Utilities\"}" | J "d['id']")
curl -s -X POST $B/api/prefs/set $H -d '{"theme":"dark","table":{"density":"compact"}}' >/dev/null
curl -s -X POST $B/api/backup/password $H -d '{"password":"Backup-Pass-2026"}' >/dev/null
mkdir -p "$WORK/MyBackups" "$WORK/My Drive/KharchaBook Backups"
curl -s -X PUT $B/api/backup/config $H -d "{\"destinations\":[{\"id\":\"local\",\"folder\":\"$(win "$WORK/MyBackups")\",\"enabled\":true},{\"id\":\"drive\",\"folder\":\"$(win "$WORK/My Drive/KharchaBook Backups")\",\"enabled\":true,\"encrypt\":true}]}" >/dev/null
UF="$WORK/My Drive/KharchaBook Updates"; mkdir -p "$UF"; cp "$UPD"/* "$UF"/
curl -s -X PUT $B/api/updates/config $H -d "{\"source\":\"folder\",\"folder\":\"$(win "$UF")\",\"channel\":\"stable\"}" >/dev/null
N=$(count); curl -s -o "$WORK/before_p.xlsx" "$B/export.xlsx?ledger=$P"; curl -s -o "$WORK/before_g.xlsx" "$B/export.xlsx?ledger=$G"

echo "== PC-A: update 2.2.1 -> 2.3.0 through Settings > Software Updates (real UI, signed folder)"
node "$JS/upd_ui.js" $B "$WORK" 2>&1 | sed 's/^/    /'
check "KharchaBook re-opened by itself as 2.3.0" "waitver 2.3.0 150"
check "verified backup made before the update" "ls \"$DATA/Backups/Safety/\" | grep -q 'update to 2.3.0'"
check "app reports: updated 2.2.1 -> 2.3.0" "curl -s $B/api/info | python3 -c \"import json,sys;r=json.load(sys.stdin).get('update_result') or {};sys.exit(0 if r.get('ok') and r.get('from')=='2.2.1' and r.get('to')=='2.3.0' else 1)\""
check "all $N entries intact; data format 4; integrity ok" "[ $(count) -eq $N ] && python3 -c \"import sqlite3;c=sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True);assert c.execute('pragma user_version').fetchone()[0]==4 and c.execute('pragma integrity_check').fetchone()[0]=='ok'\""
check "preferences + backup destinations + password kept" "curl -s $B/api/prefs | grep -q '\"dark\"' && curl -s $B/api/backups | python3 -c \"import json,sys;d=json.load(sys.stdin);x={k['id']:k for k in d['destinations']};sys.exit(0 if x['drive']['encrypt'] and x['drive']['enabled'] and d['has_password'] else 1)\""
curl -s -o "$WORK/after_p.xlsx" "$B/export.xlsx?ledger=$P"; curl -s -o "$WORK/after_g.xlsx" "$B/export.xlsx?ledger=$G"
excel_same(){ python3 - "$WORK" <<'PY'
import sys,io,os
from openpyxl import load_workbook
w=sys.argv[1]
def dump(f):
    ws=load_workbook(os.path.join(w,f)).active;o=[ws.title,ws.freeze_panes]+[(k,v.width) for k,v in sorted(ws.column_dimensions.items())]
    for r in ws.iter_rows():
        for c in r:
            if c.value is not None or c.has_style:o.append((c.coordinate,c.value,c.number_format,c.font.name,c.font.sz,c.font.b))
    return o
for a,b in (('before_p.xlsx','after_p.xlsx'),('before_g.xlsx','after_g.xlsx')):assert dump(a)==dump(b),a
PY
}
check "Excel export identical before/after the update" "excel_same"

echo "== PC-A: bills & receipts in the installed exe"
A1=$(attach $X1 "$F/bill_photo.jpg" "bill photo.jpg" | J "d['id']")
A2=$(attach $X1 "$F/receipt2.png" "receipt2.png" | J "d['id']")
A3=$(attach $X2 "$F/invoice.pdf" "Invoice 42.pdf" | J "d['id']")
A4=$(attach $X3 "$F/slip.webp" "slip.webp" | J "d['id']")
check "photo, PNG, PDF and WEBP attached (multiple per entry)" "[ $(natt $X1) -eq 2 ] && [ $(natt $X2) -eq 1 ] && [ $(natt $X3) -eq 1 ]"
check "register shows attachment counts" "curl -s $B/api/ledger/$P | python3 -c \"import json,sys;d={x['id']:x['att'] for x in json.load(sys.stdin)['items']};sys.exit(0 if d['$X1']==2 and d['$X2']==1 else 1)\""
check "original file returned byte-for-byte" "curl -s $B/api/attachment/$A1 | cmp -s - \"$F/bill_photo.jpg\" && curl -s \"$B/api/attachment/$A3?download=1\" | cmp -s - \"$F/invoice.pdf\""
check "thumbnail generated inside the exe (Pillow, WEBP)" "[ \"\$(curl -s -o /dev/null -w '%{http_code} %{content_type}' $B/api/attachment/$A4/thumb)\" = '200 image/jpeg' ]"
check "fake image (renamed .exe) refused" "attach $X1 \"$F/virus.jpg\" virus.jpg | grep -q 'Only JPG'"
check "files stored in the app's Attachments folder under SHA-256 names" "[ \$(nfiles) -eq 4 ]"
curl -s -X POST $B/api/lan/enable $H -d '{"passcode":"kharcha-2026"}' >/dev/null
LURL=$(curl -s $B/api/lan | J "d['url'] or ''")
if [ -n "$LURL" ]; then
  CK=$(curl -s -D - -o /dev/null -X POST $LURL/api/login $H -d '{"passcode":"kharcha-2026","device":"Phone"}' | grep -i set-cookie | sed 's/.*kb_session=\([^;]*\).*/\1/' | tr -d '\r')
  check "phone over Wi-Fi: not signed in -> refused" "[ \$(curl -s -o /dev/null -w '%{http_code}' -X POST $LURL/api/expense/$X2/attachments -H X-KB:1 -H 'X-Filename: cam.jpg' --data-binary @\"$F/bill_photo.jpg\") = 401 ]"
  PH=$(curl -s -b kb_session=$CK -X POST $LURL/api/expense/$X2/attachments -H X-KB:1 -H 'X-Filename: camera photo.jpg' -H 'Content-Type: image/jpeg' --data-binary @"$F/bill_photo.jpg" | J "d['id']")
  check "phone over Wi-Fi: photo uploaded and viewable" "curl -s -b kb_session=$CK $LURL/api/attachment/$PH | cmp -s - \"$F/bill_photo.jpg\""
  check "same photo stored once (deduplicated)" "[ \$(nfiles) -eq 4 ]"
else bad "LAN address not available"; fi
curl -s -X POST $B/api/lan/disable -H X-KB:1 >/dev/null
R=$(curl -s -X POST $B/api/backup/now $H -d '{"wait":true}')
LF=$(ls -t "$WORK/MyBackups/"*.kbackup | head -1); DF=$(ls -t "$WORK/My Drive/KharchaBook Backups/"*.kbackup | head -1)
check "Back Up Now: local backup contains all 4 receipt files" "python3 -c \"import zipfile,json,sys;z=zipfile.ZipFile('$LF');m=json.loads(z.read('manifest.json'));sys.exit(0 if m['attachments']['files']==4 and m['attachments']['count']==5 and len([n for n in z.namelist() if n.startswith('attachments/')])==4 else 1)\""
check "Back Up Now: Google Drive copy encrypted (receipts inside, unreadable)" "python3 -c \"import zipfile,json,sys;z=zipfile.ZipFile('$DF');m=json.loads(z.read('manifest.json'));sys.exit(0 if m['encrypted'] and m.get('chunked') and z.namelist().count('payload.bin')==1 and not [n for n in z.namelist() if n.startswith('attachments/')] else 1)\""
TF=$(curl -s -X POST $B/api/backup/save $H -d "{\"folder\":\"$(win "$WORK/transfer")\",\"transfer\":true}" | J "d['path']" | sed 's#^Z:##; s#\\#/#g')
quit; start
check "restart: receipts still attached and viewable" "[ $(natt $X1) -eq 2 ] && curl -s $B/api/attachment/$A2 | cmp -s - \"$F/receipt2.png\""

echo "== PC-B: fresh 2.3.0, restore the transfer file"
quit; newpc B; timeout 300 wine "$V230" /S; sleep 2; start
check "fresh 2.3.0 starts empty" "[ \"$(ver)\" = 2.3.0 ] && [ $(count) -eq 0 ]"
INS=$(curl -s -X POST $B/api/restore/inspect-path $H -d "{\"path\":\"$(win "$TF")\"}")
check "transfer preview: 5 receipts, verified" "echo '$INS' | python3 -c \"import json,sys;sys.exit(0 if json.load(sys.stdin)['info']['attachments']['count']==5 else 1)\""
TOK=$(echo "$INS" | J "d['token']")
curl -s -X POST $B/api/restore/apply $H -d "{\"token\":\"$TOK\",\"mode\":\"replace\"}" >/dev/null
check "PC-B: entries and receipts restored with their expenses" "[ $(count) -eq $N ] && [ $(natt $X1) -eq 2 ] && [ $(natt $X2) -eq 2 ]"
check "PC-B: every receipt file present and SHA-256 verified" "curl -s '$B/api/attachments/check?deep=1' | python3 -c \"import json,sys;sys.exit(0 if json.load(sys.stdin)['problems']==[] else 1)\""
check "PC-B: original bytes identical" "curl -s $B/api/attachment/$A3 | cmp -s - \"$F/invoice.pdf\""
EI=$(curl -s -X POST $B/api/restore/inspect-path $H -d "{\"path\":\"$(win "$DF")\"}"); ET=$(echo "$EI" | J "d['token']")
check "encrypted Drive backup asks for the password" "echo '$EI' | grep -q needs_password"
EU=$(curl -s -X POST $B/api/restore/unlock $H -d "{\"token\":\"$ET\",\"password\":\"Backup-Pass-2026\"}")
check "encrypted Drive backup opens with the password; merge adds nothing new" "[ \"\$(echo '$EU' | J \"d['plan']['attachments_new']\")\" = 0 ]"
X4=$(curl -s -X POST $B/api/expenses $H -d "{\"ledger_id\":\"$P\",\"date\":\"2026-11-05\",\"description\":\"Sand 2 trolley (PC-B)\",\"amount\":24000}" | J "d['id']")
attach $X4 "$F/invoice.pdf" "sand.pdf" >/dev/null; attach $X3 "$F/receipt2.png" "bill copy.png" >/dev/null
TB=$(curl -s -X POST $B/api/backup/save $H -d "{\"folder\":\"$(win "$WORK/transferB")\",\"transfer\":true}" | J "d['path']" | sed 's#^Z:##; s#\\#/#g')
quit

echo "== PC-A: merge PC-B's transfer twice"
pc A; start
for i in 1 2; do
  T=$(curl -s -X POST $B/api/restore/inspect-path $H -d "{\"path\":\"$(win "$TB")\"}" | J "d['token']")
  M=$(curl -s -X POST $B/api/restore/apply $H -d "{\"token\":\"$T\",\"mode\":\"merge\"}")
  [ $i = 1 ] && check "merge 1: new entry + 2 receipts added" "echo '$M' | python3 -c \"import json,sys;d=json.load(sys.stdin);sys.exit(0 if d['added']==1 and d['attachments_added']==2 else 1)\""
  [ $i = 2 ] && check "merge 2: nothing duplicated" "echo '$M' | python3 -c \"import json,sys;d=json.load(sys.stdin);sys.exit(0 if d['added']==0 and d['attachments_added']==0 else 1)\""
done
check "PC-A: receipt records and files not duplicated" "python3 -c \"import sqlite3;c=sqlite3.connect('file:$DATA/kharchabook.sqlite3?mode=ro',uri=True);assert c.execute('select count(*) from attachments').fetchone()[0]==7\" && [ \$(nfiles) -eq 4 ]"
HD=$(curl -s -X DELETE $B/api/attachment/$A2 -H X-KB:1 | J "d['history_id']")
check "remove: receipt goes to Recently Deleted" "[ $(natt $X1) -eq 1 ] && curl -s $B/api/deleted | grep -q receipt2.png"
curl -s -X POST $B/api/history/$HD/restore -H X-KB:1 >/dev/null
check "recover: receipt back" "[ $(natt $X1) -eq 2 ]"
curl -s -X POST $B/api/updates/check -H X-KB:1 >/dev/null; sleep 2
check "Check for Updates on 2.3.0: up to date" "[ \"$(curl -s $B/api/updates | J "d['status']['state']")\" = uptodate ]"

echo "== PC-A: go back to 2.2.1, then 2.3.0 again"
NA=$(count)
curl -s -X POST $B/api/rollback -H X-KB:1 >/dev/null
check "rolled back: 2.2.1 running" "waitver 2.2.1 90"
check "2.2.1 opens the 2.3 data: all $NA entries" "[ $(count) -eq $NA ]"
check "2.2.1 can still save" "curl -s -X POST $B/api/expenses $H -d '{\"ledger_id\":\"$G\",\"date\":\"2026-11-09\",\"description\":\"Saved in 2.2.1\",\"amount\":100}' | grep -q success"
check "receipt files untouched while on 2.2.1" "[ \$(nfiles) -eq 4 ]"
quit; timeout 300 wine "$V230" /S; sleep 3; start
check "back on 2.3.0: receipts intact, entry from 2.2.1 kept" "[ \"$(ver)\" = 2.3.0 ] && [ $(natt $X1) -eq 2 ] && curl -s $B/api/ledger/$G | grep -q 'Saved in 2.2.1' && curl -s '$B/api/attachments/check?deep=1' | grep -q '\"problems\": \[\]'"
quit
echo; echo "RESULT: $pass passed, $fail failed"; [ $fail -eq 0 ]
