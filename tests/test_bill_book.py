"""Receipt book acceptance on disposable databases and original attachments."""
import hashlib
import importlib
import io
import json
import sqlite3
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
sys.path.insert(0, str(Path(__file__).parent))
from test_backend import Env, add


class BillBook(unittest.TestCase):
    def setUp(self):
        self.e = Env('bill-book')
        import bill_book
        self.book = importlib.reload(bill_book)
        self.lid = self.e.post('/api/ledgers', {'name':'Site A', 'type':'plot', 'opening':10000})[1]['id']

    def tearDown(self):
        self.e.close()

    def entry(self, desc='Bricks', voucher='V2', **kw):
        return add(self.e, self.lid, desc, 1250, voucher=voucher, **kw)

    def image(self, name='bill.jpg', fmt='JPEG', size=(600,900), exif=None):
        p = self.e.home/name
        im = Image.new('RGB',size,'#d4ebe6')
        im.save(p,fmt,**({'exif':exif} if exif else {}))
        return p

    def pdf(self, name='original.pdf', pages=3):
        p=self.e.home/name
        c=canvas.Canvas(str(p), pagesize=(900,600))
        for i in range(pages):
            c.drawString(10,10,f'BOTTOM LEFT {i+1}')
            c.drawString(650,580,f'ORIGINAL PAGE {i+1}')
            c.showPage()
        c.save()
        return p

    def attach(self, eid, path):
        status, data, _ = self.e.upload('/api/expense/'+eid+'/attachments', path)
        self.assertEqual(status,201,data)
        return data

    def export(self, extra='', combined=False, timeout=30):
        st,b,h = self.e.get(f'/export.pdf?ledger={self.lid}&book={"combined" if combined else "bills"}'+extra, timeout=timeout)
        self.assertEqual(st,200,b if st!=200 else '')
        self.assertIn('application/pdf',h['Content-Type'])
        return PdfReader(io.BytesIO(b)), b

    def snapshot(self):
        with sqlite3.connect(self.e.home/'kharchabook.sqlite3') as c:
            db='\n'.join(c.iterdump())
        files={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in self.e.app.ATTACH.rglob('*') if p.is_file()}
        return db, files

    def text(self, reader):
        return '\n'.join(p.extract_text() for p in reader.pages)

    def test_one_jpg_and_original_zip_unchanged(self):
        x=self.entry(); self.attach(x,self.image())
        before=self.snapshot()
        r,_=self.export()
        self.assertEqual(len(r.pages),2)
        self.assertIn('1 included references',self.text(r))
        self.assertIn('PDF page 2',r.pages[1].extract_text())
        self.assertIn('bill.jpg',r.pages[0].extract_text())
        self.assertTrue(r.pages[1].images)
        st,b,_=self.e.get('/export.receipts.zip?ledger='+self.lid)
        import zipfile
        self.assertEqual(st,200)
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            self.assertEqual(z.read(z.namelist()[0]),(self.e.home/'bill.jpg').read_bytes())
        self.assertEqual(self.snapshot(),before,'all tables and original file bytes unchanged')

    def test_multiple_shared_vouchers_duplicates_and_no_voucher(self):
        a=self.entry('First','V10'); b=self.entry('Second','V2'); c=self.entry('Third','V2'); d=self.entry('Blank','')
        jpg=self.image()
        for x in (a,b,c,d):self.attach(x,jpg)
        self.attach(b,self.image('second.png','PNG'))
        r,_=self.export()
        self.assertEqual(len(r.pages),6)
        self.assertIn('5 included references',self.text(r))
        self.assertIn('3 repeated content references (all retained)',self.text(r))
        labels=[p.extract_text() for p in r.pages[1:]]
        self.assertIn('Voucher V2',labels[0]); self.assertIn('Voucher V2',labels[1]); self.assertIn('Voucher V2',labels[2])
        self.assertIn('Voucher V10',labels[3]); self.assertIn('not assigned',labels[4])
        self.assertEqual(sum(len(p.images)>0 for p in r.pages),5)

    def test_mixed_webp_png_multipage_pdf_rotation_and_page_index(self):
        x=self.entry()
        self.attach(x,self.image('a.webp','WEBP'))
        self.attach(x,self.image('b.png','PNG'))
        source=self.pdf()
        rr=PdfReader(source); rr.pages[0].rotate(90)
        wr=PdfWriter()
        for p in rr.pages:wr.add_page(p)
        wr.write(source)
        self.attach(x,source)
        before=self.snapshot();r,b=self.export()
        self.assertEqual(len(r.pages),6)
        index=r.pages[0].extract_text()
        self.assertIn('4–6',index)
        for i in range(3):
            page=r.pages[3+i]
            text=page.extract_text()
            self.assertIn(f'ORIGINAL PAGE {i+1}',text)
            self.assertIn(f'BOTTOM LEFT {i+1}',text)
            self.assertIn(f'PDF page {4+i}',text)
        for p in r.pages:
            self.assertAlmostEqual(float(p.mediabox.width), A4[0],places=2)
            self.assertAlmostEqual(float(p.mediabox.height), A4[1],places=2)
        self.assertEqual(self.snapshot(),before)
        # Independent renderer checks that transformed source corner text remains in the A4 body.
        import fitz
        doc=fitz.open(stream=b,filetype='pdf')
        for page in list(doc)[3:]:
            for token in ('BOTTOM LEFT','ORIGINAL PAGE'):
                boxes=page.search_for(token);self.assertTrue(boxes)
                for box in boxes:
                    self.assertGreaterEqual(box.x0,31);self.assertLessEqual(box.x1,A4[0]-31)
                    self.assertGreaterEqual(box.y0,35);self.assertLessEqual(box.y1,A4[1]-35)
        (self.e.home/'mixed-preview.pdf').write_bytes(b)

    def test_missing_corrupt_encrypted_and_unattached_are_explicit(self):
        import attachments
        x=self.entry();p=self.image();self.attach(x,p)
        aa=self.e.get('/api/expense/'+x+'/attachments')[1]['items'][0]
        attachments.file_path(aa['sha256'],'.jpg').unlink()
        y=self.entry('Bad PDF','V3');bad=self.e.home/'bad.pdf';bad.write_bytes(b'%PDF-1.4\nnot real\n%%EOF')
        self.attach(y,bad)
        z=self.entry('Locked','V4');w=PdfWriter();w.add_blank_page(width=100,height=100);w.encrypt('password');locked=self.e.home/'locked.pdf';w.write(locked);self.attach(z,locked)
        self.entry('No receipt','V5')
        before=self.snapshot();r,_=self.export();text=self.text(r)
        self.assertEqual(len(r.pages),4)
        self.assertIn('0 included references',text);self.assertIn('3 missing/unreadable references',text)
        self.assertIn('1 entries without receipts',text)
        self.assertIn('Missing receipt file',text);self.assertIn('Unreadable receipt',text);self.assertIn('Encrypted PDF',text)
        self.assertEqual(sum('RECEIPT WARNING' in p.extract_text() for p in r.pages),3)
        self.assertEqual(self.snapshot(),before)

    def test_integrity_corruption_and_no_receipts(self):
        r,_=self.export();self.assertEqual(len(r.pages),1);self.assertIn('No receipts',self.text(r))
        self.entry();r,_=self.export();self.assertIn('1 entries without receipts',self.text(r))
        x=self.entry('Bad image','V8');self.attach(x,self.image())
        import attachments
        a=self.e.get('/api/expense/'+x+'/attachments')[1]['items'][0]
        path=attachments.file_path(a['sha256'],'.jpg');path.write_bytes(b'broken')
        r,_=self.export();self.assertIn('integrity check failed',self.text(r))

    def test_dates_registers_selection_and_combined_ledger_totals(self):
        x=self.entry('Old','V1',date='2026-09-01');y=self.entry('Current','V2',date='2026-11-01')
        add(self.e,self.lid,'Refund',200,date='2026-11-02',voucher='V3',direction='adjustment')
        for eid in (x,y):self.attach(eid,self.image())
        other=self.e.post('/api/ledgers',{'name':'Home','type':'general'})[1]['id']
        foreign=add(self.e,other,'Foreign',999);self.attach(foreign,self.image('foreign.png','PNG'))
        before=self.snapshot()
        r,_=self.export('&from=2026-11-01&to=2026-11-30',True)
        text=self.text(r)
        self.assertIn('12,300',text) # 10000 + 1250 before + 1250 current - 200 refund
        self.assertIn('Brought forward',text);self.assertNotIn('foreign.png',text)
        self.assertIn('1 included references',text)
        # Prefix is the existing summary and financial statement. Index uses absolute book pages.
        index_page=next(i for i,p in enumerate(r.pages) if 'Bill index ·' in p.extract_text())
        self.assertGreaterEqual(index_page,2)
        self.assertIn('PDF page '+str(len(r.pages)),r.pages[-1].extract_text())
        r,_=self.export('&ids='+x);self.assertIn('Old',self.text(r));self.assertNotIn('Current',self.text(r))
        self.assertEqual(self.e.get(f'/export.pdf?ledger={self.lid}&book=bills&ids={foreign}')[0],400)
        self.assertEqual(self.e.get(f'/export.pdf?ledger={self.lid}&book=bills&from=2026-12-01&to=2026-01-01')[0],400)
        self.assertEqual(self.e.get(f'/export.pdf?ledger={self.lid}&book=combined&ids={x}')[0],400)
        self.assertEqual(self.snapshot(),before)

    def test_large_index_fifty_references_and_exact_page_ranges(self):
        for i in range(50):
            x=self.entry('Long description '+('material and work details '*12),f'V{i+1}')
            self.attach(x,self.pdf(f'receipt-{i:03}.pdf',2))
        before=self.snapshot();r,_=self.export()
        appendix=[i for i,p in enumerate(r.pages) if 'ORIGINAL PAGE' in p.extract_text()]
        first=appendix[0]
        self.assertGreater(first,1,'index spans multiple pages')
        self.assertEqual(len(appendix),100)
        index='\n'.join(p.extract_text() for p in r.pages[:first])
        for i in range(50):
            start=first+i*2+1
            self.assertIn(f'{start}–{start+1}',index)
            self.assertIn(f'receipt-{i:03}.pdf',index)
            self.assertIn(f'Voucher V{i+1} ',r.pages[start-1].extract_text())
            self.assertIn('ORIGINAL PAGE 2',r.pages[start].extract_text())
        self.assertEqual(self.snapshot(),before)

    def test_voucher_spelling_groups_remain_distinct_and_general_register(self):
        for v in ('V2','V02','v2','V2','V02'):
            x=self.entry('Same numeric value '+v,v)
            self.attach(x,self.image())
        r,_=self.export()
        labels=[p.extract_text().split(' · ')[0] for p in r.pages[1:]]
        for label in set(labels):
            indexes=[i for i,v in enumerate(labels) if v==label]
            self.assertEqual(indexes,list(range(min(indexes),max(indexes)+1)))
        other=self.e.post('/api/ledgers',{'name':'Home','type':'general'})[1]['id']
        x=add(self.e,other,'Home receipt',77,voucher='A7')
        self.attach(x,self.image('home.png','PNG'))
        st,b,_=self.e.get('/export.pdf?ledger='+other+'&book=bills')
        self.assertEqual(st,200)
        text=self.text(PdfReader(io.BytesIO(b)))
        self.assertIn('Home receipt',text);self.assertNotIn('Same numeric value',text)

    def test_long_thermal_image_continues_without_losing_pixels(self):
        x=self.entry('Long thermal bill','T1')
        im=Image.new('RGB',(600,3600))
        for y in range(im.height):
            im.paste((y%256,y//256,12),(0,y,im.width,y+1))
        path=self.e.home/'thermal.png';im.save(path);self.attach(x,path)
        before=self.snapshot();r,_=self.export()
        self.assertGreater(len(r.pages),3)
        previous_end=-1
        for page in r.pages[1:]:
            strip=list(page.images)[0].image
            first=strip.getpixel((0,0));last=strip.getpixel((0,strip.height-1))
            start=first[0]+256*first[1];end=last[0]+256*last[1]
            self.assertLessEqual(start,previous_end+1,'no lost image rows between continuations')
            previous_end=end
        self.assertEqual(previous_end,3599)
        self.assertIn(f'2–{len(r.pages)}',r.pages[0].extract_text())
        self.assertEqual(self.snapshot(),before)

    def test_exif_rotation_and_limits(self):
        x=self.entry();exif=Image.Exif();exif[274]=6
        self.attach(x,self.image(exif=exif,size=(900,600)))
        r,_=self.export();self.assertGreater(list(r.pages[1].images)[0].image.height,list(r.pages[1].images)[0].image.width)
        with patch.object(self.book,'MAX_REFERENCES',0):
            status,data,_=self.e.get(f'/export.pdf?ledger={self.lid}&book=bills')
            self.assertEqual(status,400);self.assertIn('Choose a smaller',data['error'])

    def test_thousand_references_long_index_and_no_mutations(self):
        x=self.entry();self.attach(x,self.pdf('thousand.pdf',1))
        # Valid 25-attachment transactions, all intentionally referencing the same file.
        with self.e.app.connection() as c:
            template=dict(c.execute('SELECT * FROM attachments LIMIT 1').fetchone())
            c.execute('DELETE FROM attachments')
            import store
            for i in range(40):
                eid=store.add_expense(c,{'ledger_id':self.lid,'date':'2026-11-01','description':'Stress receipt group '+str(i),'voucher':f'V{i+1}','amount':10})
                for j in range(25):
                    row={**template,'id':f'bulk-{i}-{j}','expense_id':eid}
                    cols=list(row)
                    c.execute('INSERT INTO attachments ('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+')',[row[k] for k in cols])
        before=self.snapshot();started=time.monotonic()
        r,b=self.export(timeout=90)
        nindex=next(i for i,p in enumerate(r.pages) if 'ORIGINAL PAGE' in p.extract_text())
        self.assertEqual(len(r.pages)-nindex,1000)
        index='\n'.join(p.extract_text() for p in r.pages[:nindex])
        self.assertIn('1000 included references',index)
        self.assertIn('999 repeated content references (all retained)',index)
        for i,p in enumerate(r.pages[nindex:]):
            self.assertIn(f'PDF page {nindex+i+1}',p.extract_text())
        for n in range(nindex+1,len(r.pages)+1):
            self.assertIn(str(n),index)
        self.assertEqual(self.snapshot(),before)
        print(f'  1000 references: {len(r.pages)} PDF pages / {nindex} index pages / {len(b)} bytes / {time.monotonic()-started:.2f}s')

    def test_annotated_pdf_is_explicit_not_silently_lost(self):
        from pypdf.annotations import FreeText
        x=self.entry();w=PdfWriter(clone_from=self.pdf('notes.pdf',1))
        w.add_annotation(0,FreeText(text='Essential invoice note',rect=(100,100,300,200)))
        path=self.e.home/'annotated.pdf';w.write(path);self.attach(x,path)
        r,_=self.export();self.assertIn('PDF has annotations',self.text(r))
        self.assertIn('1 missing/unreadable references',self.text(r))


if __name__=='__main__':unittest.main()
