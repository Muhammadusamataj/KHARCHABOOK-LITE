"""Actual browser entry paths must not silently alter invalid quantities/decimal rates."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from test_backend import Env
from playwright.sync_api import sync_playwright

def main():
 e=Env('numeric-ui')
 try:
  lid=e.post('/api/ledgers',{'name':'Numeric integrity','type':'plot','opening':0})[1]['id']
  rows=lambda:e.get('/api/ledger/'+lid)[1]['items']
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
   p=b.new_page();errors=[];p.on('pageerror',lambda ex:errors.append(str(ex)))
   p.goto(e.url('/?view=ledger&id='+lid));p.wait_for_selector('#quick')
   assert p.evaluate("""() => ['0','-1','1,2','9'.repeat(400)].every(s=>KB.parseQty(s).bad)
    && KB.parseQty('1,500 cft').qty===1500 && KB.parseQty('.5 bags').qty===.5
    && KB.parseAmount('1,200+800')===2000 && Number.isNaN(KB.parseAmount('1,2'))
    && KB.parseAmount('-0.4')<0 && Number.isNaN(KB.parseAmount('1/0')) && KB.parseRate('1.5')===1.5""")
   for qty,rate,amt in [('0','1.5','100'),('-1','1.5','100'),('1,2','1.5','100'),('10','-0.4','100'),('10','1.5','-0.4'),('10','1.5','1,2')]:
    p.fill('#qkDesc','Must not save');p.fill('#qkQty',qty);p.fill('#qkRate',rate);p.fill('#qkAmt',amt)
    p.locator('#quick').evaluate('(el)=>el.requestSubmit()');p.wait_for_timeout(100)
    assert not rows(),(qty,rate,amt,rows())
   p.reload();p.wait_for_selector('#quick');p.fill('#qkDesc','Decimal quick');p.fill('#qkQty','10 bags');p.fill('#qkRate','1.5')
   assert p.input_value('#qkAmt')=='15'
   with p.expect_response(lambda r:r.url.endswith('/api/expenses') and r.request.method=='POST'):p.locator('#quick').evaluate('(el)=>el.requestSubmit()')
   assert rows()[0]['rate']==1.5 and rows()[0]['amount']==15 and rows()[0]['qty']==10
   p.reload();p.wait_for_selector('#quick');p.fill('#qkDesc','Zero rate');p.fill('#qkQty','10');p.fill('#qkRate','0')
   assert p.input_value('#qkAmt')=='0'
   with p.expect_response(lambda r:r.url.endswith('/api/expenses') and r.request.method=='POST'):p.locator('#quick').evaluate('(el)=>el.requestSubmit()')
   assert next(x for x in rows() if x['description']=='Zero rate')['rate']==0
   p.evaluate('(id)=>KB.openExpense({ledgerId:id})',lid);p.wait_for_selector('#exForm')
   p.fill('#exDesc','Decimal sheet');p.fill('#exQty','10 bags');p.fill('#exRate','1.25')
   assert p.input_value('#exAmt')=='13'
   with p.expect_response(lambda r:r.url.endswith('/api/expenses') and r.request.method=='POST'):p.click('#exSave')
   assert next(x for x in rows() if x['description']=='Decimal sheet')['rate']==1.25
   p.wait_for_selector('#exForm',state='detached');p.evaluate('(id)=>KB.openVoucher({ledgerId:id})',lid);p.wait_for_selector('#vcForm')
   lines=p.locator('.line[data-l]')
   if lines.count()<2:p.click('#vcAdd')
   for i,(desc,qty,rate) in enumerate([('Voucher decimal','10','1.5'),('Voucher invalid','0','2')]):
    l=lines.nth(i);l.locator('.l-desc').fill(desc);l.locator('.l-qty').fill(qty);l.locator('.l-rate').fill(rate)
   lines.nth(1).locator('.l-amt').fill('100');p.click('#vcSave');p.wait_for_timeout(150)
   assert len(rows())==3,'invalid second line must block whole voucher'
   lines.nth(1).locator('.l-qty').fill('2')
   with p.expect_response(lambda r:'/api/expenses/batch' in r.url):p.click('#vcSave')
   result=rows();assert len(result)==5
   x=next(x for x in result if x['description']=='Voucher decimal');assert x['rate']==1.5 and x['amount']==15
   assert not errors,errors;b.close()
  print('PASS numeric parsers; Quick Entry negative/zero/malformed validation; exact decimal and zero rates; expense sheet whole-rupee amount; voucher whole-batch validation; zero JS errors')
 finally:e.close()
if __name__=='__main__':main()
