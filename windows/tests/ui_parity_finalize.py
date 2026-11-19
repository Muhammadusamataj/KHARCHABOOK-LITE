"""Consolidate the captured templates without promoting source matches to test passes."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1])
matrix = root / 'UI_FEATURE_PARITY_MATRIX.json'
old = json.loads(matrix.read_text(encoding='utf-8'))
references = old if isinstance(old, list) else old['source_references']
attribute = re.compile(r"""\b(id|name|data-[\w-]+|href|for|aria-label|type|role|value)=(["'])(.*?)\2""")
controls = {}
state_refs = [entry for entry in references if not entry['trigger'].startswith('<')]
for entry in references:
    tag = re.match(r'<([a-z]+)\b', entry['trigger'])
    if not tag:
        continue
    attrs = {k: value for k, _, value in attribute.findall(entry['trigger'])}
    label = re.sub(r'\s+', ' ', entry['source'].partition(entry['trigger'])[2]).split('</', 1)[0]
    label = label.split('>', 1)[-1].strip()
    selector = ('#' + attrs['id']) if 'id' in attrs else ' '.join(
        f'{key}={value}' for key,value in attrs.items()
        if key not in ('type','role','aria-label'))
    if not selector:
        selector = attrs.get('aria-label') or label or entry['trigger']
    # Options are owned by their field, and repeated row instances share a template.
    key = (entry['file'],entry['section'],tag[1],selector)
    control = controls.setdefault(key, {
        'screen':entry['section'],'element':tag[1],'control':selector,
        'original':f"{entry['file']}:{entry['line']}",
        'redesigned':f"{entry['file']}:{entry['line']}",
        'template':entry['source'],'handler_api':[],
        'visibility': 'Conditional template or handler; see cited source' if '${' in entry['source'] or 'disabled' in entry['source'] else 'When the containing view is active; see cited source',
        'status':'NOT TESTED','evidence':[],'regression':None,'references':[]})
    control['references'].append(f"{entry['file']}:{entry['line']}:{entry['column']}")
    if attrs.get('id') and '${' not in attrs['id']:
        id_ = attrs['id']
        control['handler_api'] = [
            f"{ref['file']}:{ref['line']} {ref['source']}" for ref in state_refs
            if re.search(fr'(?<![\w-]){re.escape(id_)}(?![\w-])',ref['source'])][:8]

evidence = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))
for control in controls.values():
    for test in evidence:
        if control['control'] in test['controls'] and control['original'].startswith(test['platform']+'/'):
            control['status'] = test.get('status','PASS')
            control['evidence'].append(test['evidence'])
            if 'regression' in test:
                control['regression'] = test['regression']
counts = Counter(c['status'] for c in controls.values())
matrix.write_text(json.dumps({'counts':dict(counts),'controls':list(controls.values()),
                              'handler_and_state_references':state_refs,
                              'source_references':references},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
lines = ['# UI feature parity matrix','',
         f"**{len(controls)} distinct static template controls** · **{counts['PASS']} PASS** · **{counts['FAIL']} FAIL** · **{counts['NOT TESTED']} NOT TESTED**.",'',
         'Repeated rows share a template. Dynamic choices, shortcuts, conditional branches and status messages remain linked in the JSON reference inventory. An unchanged template alone earns no functional pass. Native Android and Windows display scaling have separate acceptance gates.','',
         '| Screen | Control | Original and redesigned source | Status | Actual evidence |',
         '|---|---|---|---|---|']
def cell(value):
    return value.replace('|','&#124;').replace('<','&lt;').replace('>','&gt;')
for c in controls.values():
    path,line = c['original'].rsplit(':',1)
    rendered = cell(c['control'].replace('`',''))
    lines.append(f"| {cell(c['screen'])} | {rendered} | [{path}:{line}]({path}#L{line}) | {c['status']} | {cell('; '.join(c['evidence'])) or '—'} |")
lines.extend(['','[Machine-readable controls, source handlers and states](UI_FEATURE_PARITY_MATRIX.json)'])
(root/'UI_FEATURE_PARITY_MATRIX.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(len(controls),dict(counts))
