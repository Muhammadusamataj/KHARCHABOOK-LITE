"""Project File browser acceptance, including a signed-in mobile browser on the LAN listener."""
import sys,io,os
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env,add
from test_v23 import pdf
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

def main():
 e=Env('project-browser')
 try:
  lid=e.post('/api/ledgers',{'name':'Project File Browser','type':'plot','opening':10000})[1]['id']
  eid=add(e,lid,'Soil test fee',1250,date='2026-11-01',voucher='V1')
  add(e,lid,'Owner-supplied drawing visit',0,date='2026-11-01',voucher='V10')
  file=e.home/'soil-original.pdf';file.write_bytes(pdf());receipt=e.upload('/api/expense/'+eid+'/attachments',file)[1]
  original=e.get('/api/ledger/'+lid)[1]
  e.post('/api/lan/enable',{'passcode':'project-browser-pass'})
  ip=e.app.LAN_SERVER['ip'];assert e.app.LAN_SERVER['srv']
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox',f'--proxy-bypass-list=localhost;127.0.0.1;{ip}'])
   page=b.new_page(viewport={'width':1400,'height':1000});errors=[];page.on('pageerror',lambda ex:errors.append(str(ex)))
   page.goto(e.url('/?view=ledger&id='+lid));page.wait_for_selector('#tbody')
   page.click('[data-action="ledger-menu"]');page.click('.menu [data-m="project-file"]');page.wait_for_selector('#pfSearch')
   page.locator('#pfBillCount').click()
   assert 'No receipt attached' in page.locator('#pfBillRows').inner_text()
   page.fill('#pfSearch','Project File Browser V1')
   page.wait_for_function("() => document.querySelectorAll('#pfBillRows tr').length===1 && document.querySelector('#pfBillRows').textContent.includes('soil-original.pdf')")
   assert 'V10' not in page.locator('#pfBillRows').inner_text()
   page.fill('#pfSearch','')
   page.wait_for_function("() => document.querySelector('#pfBillRows').textContent.includes('No receipt attached')")
   page.locator('#pfForm summary').click();page.fill('#pfDocTitle','Soil report standalone');page.select_option('#pfKind','soil-test');page.fill('#pfPaper','SOIL-1');page.set_input_files('#pfUpload',str(file))
   with page.expect_response(lambda r:'/api/project-file/upload' in r.url) as uploaded:page.click('#pfSave')
   assert uploaded.value.status==201
   page.wait_for_selector('#pfDocRows [data-pf-view]')
   doc=e.get('/api/project-file?ledger='+lid)[1]['documents'][0]
   page.wait_for_selector('[data-pf-view="'+doc['id']+'"]')
   assert e.get('/api/ledger/'+lid)[1]==original,'supporting upload is not an expense'
   page.click('[data-pf-view="'+doc['id']+'"]');page.wait_for_selector('.viewer')
   assert page.locator('.viewer [data-replace]').count()==0
   assert page.locator('.viewer [data-rm]').count()==0
   page.keyboard.press('Escape');page.wait_for_selector('.viewer',state='detached')
   page.click('[data-pf-edit="'+doc['id']+'"]');page.select_option('#pfLink',eid)
   with page.expect_response(lambda r:'/api/project-file/document/' in r.url and r.request.method=='PUT') as saved:page.click('#pfSave')
   assert saved.value.status==200
   page.wait_for_function("() => document.querySelector('#pfDocRows')?.textContent.includes('V1')")
   page.locator('#pfForm summary').click() if not page.locator('#pfSource').is_visible() else None
   page.select_option('#pfSource','receipt');page.select_option('#pfReceipt',receipt['id']);page.fill('#pfDocTitle','Approval reuse');page.select_option('#pfKind','approval')
   with page.expect_response(lambda r:'/api/project-file/from-receipt' in r.url) as reused:page.click('#pfSave')
   second=reused.value.json();assert reused.value.status==201,second
   page.wait_for_selector('[data-pf-view="'+second['id']+'"]')
   assert len(list(e.app.ATTACH.glob('??/*')))==1,'same file reused, no duplicate bytes'
   page.fill('#pfSearch','SOIL-1');page.wait_for_function("() => document.querySelectorAll('#pfDocRows [data-pf-view]').length===1")
   page.uncheck('#pfAllDocs');page.check('[data-pf-select="'+doc['id']+'"]')
   with page.expect_popup() as popup:page.click('#pfHandover')
   popup.value.wait_for_load_state();u=urlparse(popup.value.url)
   assert 'book=handover' in u.query and doc['id'] in u.query
   st,body,_=e.get(u.path+'?'+u.query);assert st==200
   text='\n'.join(p.extract_text() for p in PdfReader(io.BytesIO(body)).pages)
   assert '1 deliberately excluded' in text and 'SOIL-1' in text and '11,250' in text
   (e.home/'final-handover.pdf').write_bytes(body);popup.value.close()
   page.screenshot(path=str(e.home/'project-file-desktop.png'),full_page=True)
   page.fill('#pfSearch','');page.wait_for_selector('[data-pf-remove="'+second['id']+'"]')
   page.click('[data-pf-remove="'+second['id']+'"]');assert e.get('/api/project-file?ledger='+lid)[1]['counts']['documents']==2
   page.click('[data-pf-remove="'+second['id']+'"]');page.wait_for_selector('[data-pf-remove="'+second['id']+'"]',state='detached')
   assert len(list(e.app.ATTACH.glob('??/*')))==1
   # Actual authenticated mobile browser against the LAN server, with original security gates.
   ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,proxy=({'server':os.environ['HTTP_PROXY'],'bypass':'localhost,127.0.0.1,'+ip} if os.environ.get('HTTP_PROXY') else None))
   phone=ctx.new_page();phone.on('pageerror',lambda ex:errors.append(str(ex)))
   remote=f'http://{ip}:{e.port}'
   response=phone.goto(remote+'/login');assert response.status==200
   phone.fill('input[type="password"]','project-browser-pass');phone.click('#b')
   phone.wait_for_url(lambda u:'/login' not in u)
   phone.goto(remote+'/?view=ledger&id='+lid);phone.wait_for_selector('[data-action="ledger-menu"]')
   phone.click('[data-action="ledger-menu"]');phone.click('.menu [data-m="project-file"]');phone.wait_for_selector('#pfSearch')
   assert phone.locator('#pfHandover').count()==0,'host PDF generation restriction preserved'
   phone.locator('#pfForm summary').click();phone.fill('#pfDocTitle','Mobile inspection');phone.select_option('#pfKind','inspection');phone.set_input_files('#pfUpload',str(file))
   assert phone.locator('#pfCamera').get_attribute('capture')=='environment'
   with phone.expect_response(lambda r:'/api/project-file/upload' in r.url) as mobile_upload:phone.click('#pfSave')
   assert mobile_upload.value.status==201
   phone.wait_for_function("() => document.querySelector('#pfDocRows')?.textContent.includes('Mobile inspection')")
   mobile_doc=next(x for x in e.get('/api/project-file?ledger='+lid)[1]['documents'] if x['title']=='Mobile inspection')
   phone.wait_for_selector('[data-pf-view="'+mobile_doc['id']+'"]')
   phone.screenshot(path=str(e.home/'project-file-mobile.png'),full_page=True)
   phone.click('[data-pf-view="'+mobile_doc['id']+'"]');phone.wait_for_selector('.viewer')
   assert phone.locator('.viewer a').filter(has_text='Open PDF').count()==1
   phone.locator('.viewer [data-x]').click();phone.wait_for_selector('.viewer',state='detached')
   phone.evaluate('([lid,eid]) => KB.openBulkDelete(lid,[eid])',[lid,eid]);phone.wait_for_selector('#bdConfirm')
   assert phone.locator('#layer .tbl-wrap').is_visible(),'mobile confirmation must show the exact entries, not hide the table'
   assert 'Soil test fee' in phone.locator('#layer .tbl-wrap').inner_text()
   phone.check('#bdConfirm')
   with phone.expect_response(lambda r:'/api/expenses/delete-selected' in r.url):phone.click('#bdGo')
   phone.get_by_role('button',name='Undo Bulk Delete',exact=True).click()
   phone.wait_for_function("() => document.querySelector('#toasts')?.textContent.includes('Entire deletion undone')")
   restored=e.get('/api/ledger/'+lid)[1]
   assert restored['total']==original['total']
   fields=('date','voucher','description','amount','direction','att')
   assert {x['id']:tuple(x[k] for k in fields) for x in restored['items']}=={
       x['id']:tuple(x[k] for k in fields) for x in original['items']}
   assert [b['voucher'] for b in e.get('/api/project-file?ledger='+lid)[1]['bills']]==['V1','V10']
   assert not errors,errors
   b.close()
  print('PASS Project File upload/reuse/metadata/link/search/original viewer/selection/final handover/removal retention; actual LAN login + mobile upload/view; exact finances unchanged; zero JS errors')
  print('Evidence:',e.home)
 finally:e.close()

if __name__=='__main__':main()
