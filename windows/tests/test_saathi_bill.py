"""Books Assistant drafts purchases from a bill photo (2026-12-09), on disposable data."""
import datetime
import os
import shutil
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import saathi_bill as B  # noqa: E402
from test_backend import Env  # noqa: E402

TODAY = datetime.date(2026, 12, 9)
READ = {'ok': True, 'rows': ['AL-MADINA TRADERS', 'Bill No: 77', 'Date: 05/12/2026', 'Cement 50 bags @1450 72,500',
                             'Steel 2 ton 235,000 470,000', 'GRAND TOTAL Rs 542,500'],
        'suggestions': {'amount': 542500, 'amount_sure': True, 'date': '2026-12-05', 'shop': 'AL-MADINA TRADERS', 'bill_no': '77'}}


def make_bill(path):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (640, 420), 'white')
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 24)
    fb = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 28)
    y = 24
    for text, bold in [('AL-MADINA TRADERS', 1), ('Bill No: 77', 0), ('Date: 05/12/2026', 0),
                       ('Cement 50 bags  @1450   72,500', 0), ('Steel 2 ton  235,000  470,000', 0),
                       ('GRAND TOTAL     Rs  542,500', 1)]:
        d.text((24, y), text, fill='black', font=fb if bold else f)
        y += 56
    img.save(path)


class Lines(unittest.TestCase):
    def test_item_rows_become_purchases(self):
        got = B.lines(READ['rows'])
        self.assertEqual([(x['item'], x['quantity'], x['unit'], x['rate'], x['amount']) for x in got],
                         [('Cement', Decimal(50), 'bag', Decimal(1450), 72500), ('Steel', Decimal(2), 'ton', Decimal(235000), 470000)])

    def test_figures_that_disagree_leave_the_amount_to_ask(self):
        got = B.lines(['Cement 50 bags 1450 99,999'])
        self.assertEqual((got[0]['rate'], got[0]['amount']), (None, None))

    def test_no_items_one_line_with_the_total(self):
        out, reply = B.intents({'ok': True, 'rows': ['Some shop', 'Total 12,000'],
                                'suggestions': {'amount': 12000, 'date': None, 'shop': 'Some shop', 'bill_no': None}}, TODAY)
        self.assertEqual([(i['item'], i['amount'], i['date']) for i in out], [(None, 12000, '2026-12-09')])
        self.assertIn('aaj ki lagayi', reply)

    def test_unreadable(self):
        out, reply = B.intents({'ok': True, 'rows': ['~~ ~~'], 'suggestions': {}}, TODAY)
        self.assertEqual(out, [])
        self.assertIn('Haath se likha', reply)

    def test_total_mismatch_is_said(self):
        read = {**READ, 'suggestions': {**READ['suggestions'], 'amount': 600000}}
        self.assertIn('lines ka jor Rs 542,500', B.intents(read, TODAY)[1])


class Flow(unittest.TestCase):
    def setUp(self):
        self.pc = Env('saathi-bill')
        self.addCleanup(self.pc.close)
        self.pc.app.SAATHI.today = lambda: TODAY
        self.lid = self.pc.post('/api/ledgers', {'name': 'Plot', 'type': 'plot'})[1]['id']
        self.sid = uuid4().hex
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

    def call(self, act, status=200, **body):
        code, result, _ = self.pc.post(f'/api/saathi/{act}?ledger={self.lid}', {'session': self.sid, **body})
        self.assertEqual(code, status, result)
        return result

    def bill_and_save(self, read):
        view = self.call('bill', read=read)
        self.assertEqual([r['status'] for r in view['rows']], ['ok', 'ok'], view['rows'])
        self.assertIn('Bill parha: AL-MADINA TRADERS, bill 77 (5 Dec 2026)', view['messages'][-1]['text'])
        saved = self.call('save', token=view['token'])
        self.assertEqual(len(saved['bill_entries']), 2)
        entries = self.pc.get('/api/ledger/' + self.lid)[1]['items']
        self.assertEqual(sorted((e['date'], e['voucher'], e['amount']) for e in entries),
                         [('2026-12-05', '77', 72500), ('2026-12-05', '77', 470000)])
        return saved

    def test_bill_saved_photo_attached_and_undo_still_works(self):
        saved = self.bill_and_save(READ)
        photo = self.tmp / 'bill.png'
        make_bill(photo)
        q = f'ledger={self.lid}&session={self.sid}'
        st, r, _ = self.pc.upload(f'/api/saathi/attach?{q}&entry=nope', photo)
        self.assertEqual(st, 400, r)                       # only an entry made from this bill
        st, r, _ = self.pc.upload(f"/api/saathi/attach?{q}&entry={saved['bill_entries'][0]}", photo)
        self.assertEqual(st, 201, r)
        view = self.call('say', text='abhi wala save wapas karo')
        self.assertTrue(view['undo'], view['messages'][-1])
        self.call('undo', confirm=view['undo'])
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1]['items'], [])
        self.assertEqual(self.pc.get('/api/construction-stock?ledger=' + self.lid)[1]['orders'], [])

    @unittest.skipUnless(os.name == 'nt', 'Windows OCR')
    def test_real_photo_through_windows_ocr(self):
        photo = self.tmp / 'bill.png'
        make_bill(photo)
        st, read, _ = self.pc.upload('/api/receipts/read', photo)
        self.assertEqual(st, 200, read)
        if not read['ok']:
            self.skipTest('Windows OCR unavailable: ' + str(read.get('reason')))
        self.bill_and_save({k: read[k] for k in ('ok', 'rows', 'suggestions')})


if __name__ == '__main__':
    unittest.main()
