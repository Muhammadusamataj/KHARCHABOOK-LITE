import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
token = re.compile(
    r'<(?:button|input|select|option|textarea|a|form|summary|details|dialog)\b[^>]*'
    r'|role=["\'](?:dialog|menu|menuitem|status|alert|tab)["\']'
    r'|\b(?:openSheet|confirmSheet|confirm|prompt|toast|addEventListener)\s*\('
    r'|\b(?:onkeydown|onclick|onchange|onsubmit)\s*='
)
heading = re.compile(r'^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)|^\s*//\s*[-=]{2,}\s*(.*)')
items = []
for folder in ('windows/static', 'android/src', 'android/www'):
    for path in sorted((root/folder).glob('*')):
        if path.suffix not in ('.js', '.html') or path.name in ('rate_basis.js', 'update_key.js', 'platform.js'):
            continue
        rel = path.relative_to(root).as_posix()
        context = path.stem
        for line_no, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            section = heading.match(line)
            if section:
                context = section[1] or section[2] or context
            for match in token.finditer(line):
                items.append(dict(file=rel,line=line_no,column=match.start()+1,section=context,
                                  trigger=match[0],source=line.strip(),
                                  equivalent='same template and handler',verification='source inventory only'))
out = root/'UI_FEATURE_PARITY_MATRIX.json'
out.write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
summary = ['# UI feature parity matrix','',
           'Baseline extracted from the application templates and handlers before styling changes. Entries are source occurrences, including repeated templates and event bindings. Dynamic options, conditions and behavior require runtime verification.','',
           '| Source screen or template | Inventory references | Verification |','|---|---:|---|']
for file, section in dict.fromkeys((x['file'],x['section']) for x in items):
    selected = [x for x in items if x['file']==file and x['section']==section]
    summary.append(f"| [{section.replace('|','/')} ]({file}#L{selected[0]['line']}) | {len(selected)} | Source captured |")
summary.extend(['','[Machine-readable inventory](UI_FEATURE_PARITY_MATRIX.json)'])
(root/'UI_FEATURE_PARITY_MATRIX.md').write_text('\n'.join(summary)+'\n',encoding='utf-8')
print(len(items),'source occurrences')
