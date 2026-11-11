"""Local browser acceptance for the master quality cycle (generated disposable records)."""
import sys,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env,add
from openpyxl import Workbook
from playwright.sync_api import sync_playwright

def main():
 e=Env('quality-browser')
 try:
  lid=e.post('/api/ledgers',{'name':'Construction test','type':'plot','opening':10000})[1]['id']
  add(e,lid,'Cement',1250,date='2026-11-09',voucher='V7',qty=5)
  add(e,lid,'Refund',1250,date='2026-11-09',voucher='V11',direction='adjustment')
  wb=Workbook();wb.active.title='Notes';wb.active.append(['Workbook notes only'])
  ws=wb.create_sheet('November');ws.append(['Date','Voucher','Description','Qty','Dr','Cr'])
  for r in [('11/09/2026','V7','Cement revised',5,None,1250),(datetime.datetime(2026,11,11),'V8','Labour verified',1,None,2000),(None,'V9','Blank date',1,None,99),('2026-11-12','V10','Conflicting',1,10,20)]:ws.append(r)
  ws.append([datetime.date(2026,11,9),'V7','Cement',5,None,1200])
  ws.append([datetime.date(2026,11,9),'V11','Refund',1,1200,None])
  file=e.home/'import.xlsx';wb.save(file)
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
   page=browser.new_page(viewport={'width':1400,'height':1000});errors=[];page.on('pageerror',lambda ex:errors.append(str(ex)))
   page.goto(e.url('/?view=ledger&id='+lid));page.wait_for_selector('#tbody')
   page.evaluate('(id) => KB.openImport({ledgerId:id})',lid);page.set_input_files('#imFile',str(file))
   page.wait_for_selector('#imSheet');page.select_option('#imSheet','November')
   page.wait_for_function("() => document.querySelector('#imRows')?.textContent.includes('Cement revised')")
   row=page.locator('#imRows [data-row="2"]');assert row.is_disabled(),'ambiguous source dates must be invalid by default'
   assert 'Unresolved' in page.locator('#imRows tr').first.inner_text()
   assert 'Excel date cell · format' in page.locator('#imRows tr').nth(1).inner_text()
   page.select_option('#imDateOrder','mdy')
   page.wait_for_function("() => document.querySelector('#imRows tr')?.textContent.includes('Possible Duplicate')")
   assert not page.locator('#imRows [data-row="2"]').is_checked()
   assert page.locator('#imRows [data-row="3"]').is_checked()
   assert page.locator('#imRows [data-row="4"]').is_disabled()
   assert page.locator('#imRows [data-row="5"]').is_disabled()
   changed_amount=page.locator('#imRows tr').nth(4)
   assert 'different amount' in changed_amount.inner_text()
   assert 'Possible Duplicate' in changed_amount.inner_text()
   assert not changed_amount.locator('[data-row="6"]').is_checked()
   adjustment=page.locator('#imRows tr').nth(5)
   adjustment.locator('summary').click()
   assert 'Rs -1,250' in adjustment.inner_text()
   assert not adjustment.locator('[data-row="7"]').is_checked()
   assert '09/11/2026' in page.locator('#imRows tr').first.inner_text() or '9 Nov 2026' in page.locator('#imRows tr').first.inner_text()
   page.check('#imRows [data-row="2"]');assert page.locator('#imGo').is_disabled()
   page.check('#imReviewed');assert page.locator('#imGo').is_enabled()
   page.screenshot(path=str(e.home/'import-desktop.png'),full_page=True)
   page.set_viewport_size({'width':390,'height':844})
   assert page.locator('#imDateOrder').is_visible()
   page.screenshot(path=str(e.home/'import-mobile.png'),full_page=True)
   with page.expect_response(lambda r:'/api/import/apply' in r.url) as response:page.click('#imGo')
   result=response.value.json();assert response.value.status==200,result;assert result['added']==2,result
   rows=e.get('/api/ledger/'+lid)[1]['items'];assert len(rows)==4
   assert next(x for x in rows if x['description']=='Cement revised')['date']=='2026-11-09'
   page.set_viewport_size({'width':1400,'height':1000})
   page.reload();page.wait_for_selector('#tbody td[data-sel="amt"]')
   page.locator('#tbody td[data-sel="amt"]').first.click()
   page.click('#selbar [data-act="delete"]');page.wait_for_selector('#bdConfirm')
   assert page.locator('#bdGo').is_disabled()
   assert len(e.get('/api/ledger/'+lid)[1]['items'])==4
   page.locator('.sheet-foot [data-close]').click()
   assert len(e.get('/api/ledger/'+lid)[1]['items'])==4,'cancel never deletes'
   page.click('#selbar [data-act="delete"]');page.wait_for_selector('#bdConfirm');page.check('#bdConfirm')
   with page.expect_response(lambda r:'/api/expenses/delete-selected' in r.url) as deleted:page.click('#bdGo')
   deletion=deleted.value.json();assert deletion['deleted']==1
   assert len(e.get('/api/ledger/'+lid)[1]['items'])==3
   # Persistent History action, rather than relying only on a short-lived toast.
   page.goto(e.url('/?view=history&id='+lid));page.wait_for_selector('[data-kind="bulk-delete"]')
   page.locator('[data-kind="bulk-delete"]').first.click()
   page.wait_for_function("() => document.querySelector('#view')?.textContent.includes('bulk deletion undone')")
   assert len(e.get('/api/ledger/'+lid)[1]['items'])==4
   assert not errors,errors
   browser.close()
  print('PASS worksheet selection, raw/interpreted dates, default invalid ambiguity/blank/DrCr, conservative defaults, explicit duplicate review, desktop/mobile import and exact committed records; bulk preview/cancel/confirmation/delete/persistent History undo; zero JS errors')
  print('Screenshots:',e.home)
 finally:e.close()

if __name__=='__main__':main()
