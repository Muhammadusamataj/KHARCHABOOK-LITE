import json, platform, hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
# Exact static markup excerpts from pinned source 93eaff01960aaf100a8b33d3d899e3c8eacf5a22.
# Dynamic options substituted with synthetic values only. Not the full application renderer.
fields = [
('invLedger','Register','<label>Register</label><select class="input" id="invLedger"><option>Demo register</option></select>','accounting.js:658'),
('invNewName','New item name','<label>New item name</label><input class="input" id="invNewName" placeholder="e.g. Cement">','accounting.js:659'),
('invNewUnit','Unit','<label>Unit</label><input class="input" id="invNewUnit" placeholder="bags">','accounting.js:660'),
('payName','Employee name','<label>Employee name</label><input class="input" id="payName">','accounting.js:1325'),
('payRole','Role','<label>Role</label><input class="input" id="payRole">','accounting.js:1326'),
('paySalary','Monthly salary','<label>Monthly salary</label><input class="input" id="paySalary" type="number" min="0" step="0.01">','accounting.js:1327'),
('payEmp','Employee','<label>Employee</label><select class="input" id="payEmp"><option>Demo employee</option></select>','accounting.js:1331'),
('payKind','Type','<label>Type</label><select class="input" id="payKind"><option value="salary">Salary due</option><option value="payment">Payment</option><option value="advance">Advance/Loan</option></select>','accounting.js:1332'),
('payMonth','Month','<label>Month</label><input class="input" id="payMonth" type="month" value="2026-11">','accounting.js:1333'),
('payDate','Date','<label>Date</label><input class="input" id="payDate" type="date" value="2026-11-24">','accounting.js:1334'),
('payAmt','Amount','<label>Amount</label><input class="input" id="payAmt" type="number" min="0" step="0.01">','accounting.js:1335'),
('payNote','Note','<label>Note</label><input class="input" id="payNote">','accounting.js:1336'),
('bank-map','Date','<label>Date</label><select class="input sm" data-map="date"><option value="">-</option><option value="0">Date</option><option value="1">Description</option></select>','bankrecon.js:186 (dynamic template, synthetic expansion)'),
('excel-map','Amount','<label>Amount</label><select class="input sm" data-map="amount"><option value="">—</option><option value="0">Amount</option><option value="1">Date</option></select>','features.js:883 (dynamic template, synthetic expansion)'),
]
def build(fixed=False):
    out=[]
    for key,label,html,src in fields:
        if fixed:
            html=html.replace('<label>',f'<label for="{key}">',1)
            if key in ('bank-map','excel-map'):
                html=html.replace('<select ',f'<select id="{key}" ',1)
        out.append(f'<div data-test="{key}">{html}</div>')
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Synthetic label association audit</title></head><body><main><button id="sentinel">Start</button>'+''.join(out)+'</main></body></html>'
results=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1280,'height':900})
    cdp=page.context.new_cdp_session(page)
    cdp.send('Accessibility.enable')
    for variant in ['pinned_excerpt','associated_label_control']:
        page.set_content(build(variant=='associated_label_control'))
        for key,label,html,source in fields:
            wrapper=f'[data-test="{key}"]'
            selector=wrapper+' :is(input,select)'
            control=page.locator(selector)
            dom=control.evaluate('(e)=>({id:e.id, labels:[...e.labels].map(x=>x.textContent.trim()),tag:e.tagName,type:e.type})')
            doc=cdp.send('DOM.getDocument')['root']['nodeId']
            node=cdp.send('DOM.querySelector',{'nodeId':doc,'selector':selector})['nodeId']
            ax=cdp.send('Accessibility.getPartialAXTree',{'nodeId':node,'fetchRelatives':False})['nodes'][0]
            name=ax.get('name',{}).get('value','')
            page.locator('#sentinel').focus()
            page.locator(wrapper+' label').click()
            click_focus=control.evaluate('(e)=>document.activeElement===e')
            results.append({'variant':variant,'field':key,'source':source,'expected_label':label,'computed_name':name,'role':ax.get('role',{}).get('value'),'associated_labels':dom['labels'],'label_click_focus':click_focus,'name_match':name==label,'pass_name_and_association':name==label and label in dom['labels']})
    out={'baseline':'93eaff01960aaf100a8b33d3d899e3c8eacf5a22','scope':'isolated literal markup with synthetic option/date substitutions; no app JS/CSS or data service; not full renderer or native AT','browser':browser.version,'host':platform.platform(),'results':results}
    browser.close()
for variant in ['pinned_excerpt','associated_label_control']:
    rs=[x for x in results if x['variant']==variant]
    out[variant]={'cases':len(rs),'exact_name_and_association_pass':sum(x['pass_name_and_association'] for x in rs),'label_click_focus_pass':sum(x['label_click_focus'] for x in rs)}
path=Path('results.json');path.write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
print('RESULT_SHA256='+hashlib.sha256(path.read_bytes()).hexdigest())
