import json
import re
import sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1])
path = root / 'UI_FEATURE_PARITY_MATRIX.json'
matrix = json.loads(path.read_text(encoding='utf-8'))
rules = json.loads((root/'windows/tests/ui_parity_risk_evidence.json').read_text(encoding='utf-8'))
for c in matrix['controls']:
    desc = ' '.join((c['control'],c['screen'],c['template']))
    c['categories'] = []
    if re.search(r'delete|remove|restore|backup|revoke|register-edit|install|updates/|transfer',desc,re.I):
        c['categories'].append('critical/security-sensitive')
    if re.search(r'\bdisabled\b|\bhidden\b|REMOTE\(|can_|revoked|aria-checked|\?\s*[\x27\x22`]',c['template']):
        c['categories'].append('conditional')
    if c['original'].startswith('android/') and re.search(r'camera|take photo|picker|scan|install|type="file"',desc,re.I):
        c['categories'].append('native Android evidence required')
    for r in rules:
        if r['control']==c['control'] and c['original'].startswith(r['file']+':') and (
                'line' not in r or c['original'].endswith(':'+str(r['line']))):
            c['status']=r['status']
            c['evidence'].append(r['evidence'])
    if c['status']=='COVERED BY EQUIVALENT':
        c['categories'].append('equivalent tested workflow')
    elif c['status']=='NOT TESTED':
        c['categories'].append('unique action or state needs verification')
counts = Counter(c['status'] for c in matrix['controls'])
matrix['counts'] = dict(counts)
path.write_text(json.dumps(matrix,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
md = root/'UI_FEATURE_PARITY_MATRIX.md'
lines = md.read_text(encoding='utf-8').splitlines()
lines[2] = (f"**{len(matrix['controls'])} static template controls** · **{counts['PASS']} PASS** · "
            f"**{counts['COVERED BY EQUIVALENT']} covered by equivalent** · **{counts['FAIL']} FAIL** · "
            f"**{counts['NOT TESTED']} NOT TESTED**.")
lines.insert(4,'See [risk-based workflow evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). Each JSON control has risk classifications. Equivalent routes receive separate evidence and do not increase direct PASS counts.')
controls = iter(matrix['controls'])
for i,line in enumerate(lines):
    if not line.startswith('| ') or '#L' not in line:
        continue
    c=next(controls)
    evidence=' / '.join(c['evidence']).replace('|','&#124;') or '—'
    lines[i]=' | '.join(line.split(' | ')[:4])+f" | {c['status']} | {evidence} |"
md.write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(dict(counts))
