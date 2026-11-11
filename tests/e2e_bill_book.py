"""Run: python tests/e2e_bill_book.py. Disposable desktop server; Chromium via Playwright."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env, add
from PIL import Image
from playwright.sync_api import sync_playwright


def main():
    e=Env('bill-ui')
    try:
        downloads=e.home/'Downloads';downloads.mkdir()
        e.app.downloads_dir=lambda:downloads
        lid=e.post('/api/ledgers',{'name':'Bill Book Preview','type':'plot','opening':10000})[1]['id']
        ids=[add(e,lid,'Receipt fixture '+str(i),1250,date='2026-11-01',voucher='V'+str(i+1)) for i in range(3)]
        image=e.home/'invoice.jpg';Image.new('RGB',(600,900),'#ddf4ef').save(image)
        e.upload('/api/expense/'+ids[0]+'/attachments',image)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1360,'height':980})
            errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
            page.goto(e.url('/?view=report&id='+lid));page.wait_for_selector('#rpOutput')
            assert page.locator('#rpOutput').input_value()==''
            page.select_option('#rpOutput','bills')
            assert page.locator('#rpReportType').is_hidden()
            assert page.locator('#rpIncludeOptions').is_hidden()
            assert page.locator('#rpBillHelp').is_visible()
            page.wait_for_function("() => document.querySelector('#rpFrame').src.includes('book=bills')")
            assert page.locator('#rpPdf').inner_text()=='Download Bills PDF'
            page.select_option('#rpPeriod','custom');page.fill('#rpFrom','2026-11-01');page.fill('#rpTo','2026-11-30')
            page.wait_for_function("() => document.querySelector('#rpFrame').src.includes('to=2026-11-30')")
            with page.expect_response(lambda r:'/api/export/save' in r.url) as saved:
                page.click('#rpPdf')
            result=saved.value.json();assert Path(result['path']).read_bytes().startswith(b'%PDF-')
            with page.expect_popup() as popup:
                page.click('#rpOpen')
            assert 'book=bills' in popup.value.url
            popup.value.close()
            page.select_option('#rpOutput','combined')
            page.wait_for_function("() => document.querySelector('#rpFrame').src.includes('book=combined')")
            assert page.locator('#rpIncludeOptions').is_visible()
            assert page.locator('#rpReportType').is_hidden()
            page.wait_for_timeout(2000)
            page.screenshot(path=str(e.home/'desktop-bill-report.png'),full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            assert page.locator('#rpPdf').is_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            page.screenshot(path=str(e.home/'mobile-bill-report.png'),full_page=True)
            page.set_viewport_size({'width':1360,'height':980})
            page.goto(e.url('/?view=ledger&id='+lid));page.wait_for_selector('#tbody td[data-sel="amt"]')
            page.locator('#tbody td[data-sel="amt"]').first.click()
            with page.expect_popup() as popup:
                page.click('#selbar [data-act="bills"]')
            assert 'book=bills' in popup.value.url and 'ids=' in popup.value.url
            popup.value.close()
            page.keyboard.press('Escape')
            page.click('[data-action="ledger-menu"]')
            assert page.locator('.menu [data-m="rcpt"]').is_visible()
            page.click('.menu [data-m="bills"]');page.wait_for_selector('#rpOutput')
            assert page.locator('#rpOutput').input_value()=='bills'
            assert not errors,errors
            browser.close()
        print('PASS bill output, preview URL, date range, download/save, open/print, combined output, desktop/mobile layout, selected entries, register menu and ZIP coexistence; no page errors')
        print('Screenshots:',e.home)
    finally:
        e.close()

if __name__=='__main__':main()
