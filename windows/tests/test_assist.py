"""Smart entry help (AI Phase A): receipt reading, unusual-amount check, settings switches.
Disposable data only. Nothing here may save, change or post an entry by itself."""
import datetime, os, sys, tempfile, unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env, add   # noqa: E402
import receipt_reader as rr          # noqa: E402
import assist                        # noqa: E402

TODAY = datetime.date(2026, 11, 25)


def make_receipt(path, font='arial', total='66,500'):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (640, 620), 'white'); d = ImageDraw.Draw(img)
    f = ImageFont.truetype(f'C:/Windows/Fonts/{font}.ttf', 24); fb = ImageFont.truetype(f'C:/Windows/Fonts/{font}bd.ttf', 28)
    y = 24
    for text, bold in [('ITTEFAQ STEEL & CEMENT', 1), ('Main Bazar, Lahore', 0), ('Bill No: 4521', 0), ('Date: 20/11/2026', 0),
                       ('Cement 50 bags  @1250   62,500', 0), ('Steel bar 2 ton          3,800', 0), ('Delivery                   700', 0),
                       ('Sub Total               67,000', 0), ('Discount                   500', 0), (f'GRAND TOTAL     Rs  {total}', 1), ('Thank you', 0)]:
        d.text((24, y), text, fill='black', font=fb if bold else f); y += 52
    img.save(path)


class Extraction(unittest.TestCase):
    """Pure text rules: nothing guessed when unsure; no wrong total is better than a wrong total."""
    def test_grand_total_beats_subtotal_and_ocr_zero_for_o(self):
        rows = ['ITTEFAQ STEEL & CEMENT', 'Main Bazar, Lahore', 'Bill No: 4521', 'Date: 20/11/2026', 'Cement 50 bags @1250 62, 500',
                'Sub Total 67,000', 'Discount 500', 'GRAND T0TAL Rs 66,500', 'Thank you']
        s = rr.extract(rows, TODAY)
        self.assertEqual(s, {'amount': 66500, 'amount_sure': True, 'date': '2026-11-20', 'shop': 'ITTEFAQ STEEL & CEMENT', 'bill_no': '4521'})

    def test_cut_off_or_implausible_total_is_not_offered(self):
        rows = ['ITTEFAQ STEEL', 'Cement 50 bags @1250 62, see', 'Steel 3,800', 'GRAND TOTAL Rs 66,']
        self.assertIsNone(rr.extract(rows, TODAY)['amount'])

    def test_phone_numbers_and_dates_are_never_amounts(self):
        rows = ['Ali Traders', 'Ph: 0300-1234567', 'Date 05-11-2026', 'Total 4,250']
        s = rr.extract(rows, TODAY)
        self.assertEqual((s['amount'], s['date'], s['shop']), (4250, '2026-11-05', 'Ali Traders'))

    def test_label_on_one_line_total_on_next(self):
        self.assertEqual(rr.extract(['Shop', 'Net Amount', '12,300'], TODAY)['amount'], 12300)

    def test_date_formats_day_first_and_month_names(self):
        for text, iso in [('20/11/2026', '2026-11-20'), ('2026-11-20', '2026-11-20'), ('20 Nov 2026', '2026-11-20'), ('Nov 20, 2026', '2026-11-20'), ('3.11.26', '2026-11-03')]:
            self.assertEqual(rr.extract(['x', 'Date: ' + text], TODAY)['date'], iso, text)

    def test_future_or_impossible_dates_are_ignored(self):
        self.assertIsNone(rr.extract(['x', 'Date: 31/02/2026'], TODAY)['date'])
        self.assertIsNone(rr.extract(['x', 'Date: 20/12/2027'], TODAY)['date'])

    def test_weak_total_used_only_when_no_strong_label(self):
        s = rr.extract(['Shop', 'Total qty 12', 'Total 1,800'], TODAY)
        self.assertEqual((s['amount'], s['amount_sure']), (1800, False))

    def test_a_misread_total_does_not_erase_a_good_one(self):
        s = rr.extract(['GRAND TOTAL 66,500', 'Total Payable 100'], TODAY)
        self.assertEqual((s['amount'], s['amount_sure']), (66500, True),
                         'the implausible trailing total is skipped, not preferred')

    def test_bill_number_is_not_the_largest_amount(self):
        rows = ['MADINA HARDWARE', 'Bill No: 7781', 'Date: 25/11/2026', 'Paint 2 Itr 1,760', 'Brush 250', 'Sub Total 2,010', 'NET TOTAL Rs 2,010', 'Thank you']
        self.assertEqual(rr.extract(rows, TODAY)['amount'], 2010)

    def test_no_total_no_guess(self):
        self.assertEqual(rr.extract(['Ali Traders', 'Cement 2 bags'], TODAY)['amount'], None)

    def test_bank_transfer_amount_tagged_pkr(self):
        # Synthetic bank app screenshot: no "Total" label, the amount is the figure tagged PKR / Rs.
        rows = ['Transaction successful', 'Ref#100000000001', 'PKR 483,000', 'From SYNTHETIC SENDER', '* 1234', 'To SYNTHETIC TRADERS', 'Transaction type Inter Bank']
        s = rr.extract(rows, TODAY)
        self.assertEqual((s['amount'], s['amount_sure']), (483000, False))
        self.assertEqual(rr.extract(['Transaction Successful', 'Rs. 1,000,000.00', 'Via Raast'], TODAY)['amount'], 1000000)
        self.assertEqual(rr.extract(['Amount Sent', 'PKR', '1,000,000.00', 'Paid By SYNTHETIC'], TODAY)['amount'], 1000000)

    def test_currency_tag_never_guesses(self):
        self.assertIsNone(rr.extract(['Water tanker', 'Rs: 2,750/- Rs: 1,750/-'], TODAY)['amount'], 'a price list is not one amount')
        self.assertIsNone(rr.extract(['Water tanker', 'Rs: 2,7So/- Rs: RS:', 'Signature.'], TODAY)['amount'], 'a cut figure is not Rs 2')
        self.assertIsNone(rr.extract(['Steel bill', 'Rs.', '8'], TODAY)['amount'], 'a stray digit under Rs is not an amount')
        self.assertIsNone(rr.extract(['PKR', 'From SYNTHETIC 9516'], TODAY)['amount'], 'an account tail under PKR is not an amount')
        self.assertEqual(rr.extract(['Shop', 'Rs 50 item', 'GRAND TOTAL 2,000'], TODAY)['amount'], 2000, 'a total label still wins')

    def test_rows_from_words_rebuilds_lines_left_to_right(self):
        words = [{'t': '66,500', 'x': 400, 'y': 100, 'w': 80, 'h': 20}, {'t': 'TOTAL', 'x': 10, 'y': 102, 'w': 60, 'h': 20},
                 {'t': 'GRAND', 'x': 0, 'y': 98, 'w': 8, 'h': 20}, {'t': 'Thanks', 'x': 10, 'y': 160, 'w': 60, 'h': 20}]
        self.assertEqual(rr.rows_from_words(words), ['GRAND TOTAL 66,500', 'Thanks'])


class Typical(unittest.TestCase):
    def test_item_key_and_unit_price(self):
        self.assertEqual(assist.item_key('Cement 50 bags @1250'), 'cement')
        self.assertEqual(assist.item_key('Steel bar 2 ton'), 'steel bar')
        self.assertEqual(assist.unit_price(62500, 50, 1250, None), 1250)
        self.assertEqual(assist.unit_price(13000, 1, 1300, 100), 13)
        self.assertEqual(assist.unit_price(6000, 4, None, None), 1500)
        self.assertIsNone(assist.unit_price(6000, 1, None, None))
        # The quoted rate and its basis win over amount/qty when they are known.
        self.assertEqual(assist._per_unit(10000, 1000, 'pcs', 1250, 100), 12.5)

    def test_unusual_rate_flagged_across_registers_and_normal_rate_quiet(self):
        e = Env('assist-typical'); self.addCleanup(e.close)
        plot = e.post('/api/ledgers', {'name': 'Synthetic plot', 'type': 'plot', 'opening': 0})[1]['id']
        other = e.post('/api/ledgers', {'name': 'Synthetic plot 2', 'type': 'plot', 'opening': 0})[1]['id']
        for i, (lid, rate) in enumerate([(plot, 1250), (plot, 1240), (other, 1260), (other, 1255)]):
            add(e, lid, f'Cement {10 + i} bags', rate * (10 + i), date=f'2026-11-0{i + 1}', qty=10 + i, unit='bags', rate=rate)
        before = e.get('/api/ledger/' + plot)[1]
        st, high, _ = e.get('/api/assist/typical?description=Cement%2010%20bags&amount=125000&qty=10&rate=12500')
        self.assertEqual(st, 200)
        self.assertEqual((high['flag'], high['basis'], high['samples']), ('high', 'unit', 4))
        self.assertAlmostEqual(high['typical'], 1252.5)
        st, low, _ = e.get('/api/assist/typical?description=cement&amount=1250&qty=10&rate=125')
        self.assertEqual(low['flag'], 'low')
        st, ok, _ = e.get('/api/assist/typical?description=Cement%205%20bags&amount=6400&qty=5&rate=1280')
        self.assertIsNone(ok['flag'])
        st, few, _ = e.get('/api/assist/typical?description=Bricks&amount=99999')
        self.assertIsNone(few['flag'], 'fewer than 3 past entries: no opinion')
        self.assertEqual(e.get('/api/ledger/' + plot)[1], before, 'the check is read-only')

    def test_whole_entry_amount_compared_when_no_quantity(self):
        e = Env('assist-entry'); self.addCleanup(e.close)
        home = e.post('/api/ledgers', {'name': 'Synthetic home', 'type': 'general', 'opening': 0})[1]['id']
        for i, amt in enumerate([3000, 3200, 2900]):
            add(e, home, 'Electricity bill', amt, date=f'2026-0{i + 6}-10')
        r = e.get('/api/assist/typical?description=Electricity%20bill&amount=30000')[1]
        self.assertEqual((r['flag'], r['basis']), ('high', 'entry'))
        ex = add(e, home, 'Electricity bill', 31000, date='2026-10-10')
        r = e.get(f'/api/assist/typical?description=Electricity%20bill&amount=31000&exclude={ex}')[1]
        self.assertEqual(r['samples'], 3, 'the entry being edited is not part of its own history')


class Settings(unittest.TestCase):
    def test_switches_default_on_and_accept_only_true_false(self):
        e = Env('assist-prefs'); self.addCleanup(e.close)
        p = e.get('/api/info')[1]['prefs']
        self.assertEqual(p['assist'], {'receipt': True, 'amount': True, 'parse': True})
        st, r, _ = e.post('/api/prefs/set', {'assist': {'receipt': False}})
        self.assertEqual((st, r['assist']['receipt'], r['assist']['amount']), (200, False, True))
        self.assertEqual(e.post('/api/prefs/set', {'assist': {'amount': 'yes'}})[0], 400)
        self.assertEqual(e.post('/api/prefs/set', {'assist': {'unknown': True}})[1]['assist'], {'receipt': False, 'amount': True, 'parse': True})


@unittest.skipUnless(os.name == 'nt', 'Windows OCR')
def _words(*lines):
    return {'ok': True, 'words': [{'t': w, 'x': 10 + 70 * j, 'y': 40 * i, 'w': 60, 'h': 20}
                                  for i, line in enumerate(lines) for j, w in enumerate(line.split())]}


class BankSlipRetry(unittest.TestCase):
    """Windows OCR misses the very large amount on bank screenshots: it is read again at smaller sizes."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(lambda: __import__('shutil').rmtree(self.tmp, ignore_errors=True))
        self.img = self.tmp / 'slip.png'
        from PIL import Image
        Image.new('RGB', (900, 1600), 'white').save(self.img)

    def test_missed_amount_is_read_again_smaller(self):
        first = _words('Transaction successful', 'Ref#100000000001', 'PKR', 'From SYNTHETIC SENDER')
        with patch('receipt_reader.ocr_words', side_effect=[first, _words('Transaction successful', 'PKR'), _words('PKR 1,525,000')]) as ocr:
            r = rr.read(self.img, self.tmp, today=TODAY)
        self.assertEqual((r['suggestions']['amount'], r['suggestions']['amount_sure']), (1525000, False))
        self.assertEqual([c.kwargs.get('short_side') for c in ocr.call_args_list], [None, 480, 320])
        self.assertIn('PKR', r['rows'], 'the rows shown are the first reading')

    def test_no_retry_when_found_or_nothing_to_look_for(self):
        with patch('receipt_reader.ocr_words', return_value=_words('Shop', 'GRAND TOTAL 2,000')) as ocr:
            self.assertEqual(rr.read(self.img, self.tmp, today=TODAY)['suggestions']['amount'], 2000)
        self.assertEqual(ocr.call_count, 1)
        with patch('receipt_reader.ocr_words', return_value=_words('Pipes', 'Since 1975')) as ocr:
            self.assertIsNone(rr.read(self.img, self.tmp, today=TODAY)['suggestions']['amount'])
        self.assertEqual(ocr.call_count, 1, 'no money words: no extra readings')
        with patch('receipt_reader.ocr_words', return_value=_words('Total', 'xx')) as ocr:
            self.assertIsNone(rr.read(self.img, self.tmp, today=TODAY)['suggestions']['amount'])
        self.assertEqual(ocr.call_count, 1 + len(rr.RETRY_SHORT_SIDES), 'tries each smaller size once, then gives up')

    def test_shrunk_copy_has_the_asked_short_side(self):
        out = rr._prepare(self.img, self.tmp, None, 320)
        from PIL import Image
        with Image.open(out) as im:
            self.assertEqual(min(im.size), 320)
        out.unlink()

    @unittest.skipUnless(os.name == 'nt', 'Windows only')
    def test_control_characters_in_ocr_text_do_not_fail_the_read(self):
        import subprocess
        out = '{"ok":true,"lang":"en-US","words":[{"t":"PKR\u0001","x":1,"y":1,"w":5,"h":5},{"t":"15,000","x":9,"y":1,"w":5,"h":5}]}'
        done = subprocess.CompletedProcess([], 0, stdout=out, stderr='')
        with patch('receipt_reader.subprocess.run', return_value=done):
            r = rr.ocr_words(self.img, self.tmp)
        self.assertTrue(r['ok'], r)
        self.assertEqual(len(r['words']), 2)


class ReceiptOCR(unittest.TestCase):
    def test_route_reads_photo_suggests_only_and_rejects_pdf(self):
        e = Env('assist-ocr'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Synthetic ocr', 'type': 'general', 'opening': 0})[1]['id']
        tmp = Path(tempfile.mkdtemp()); self.addCleanup(lambda: __import__('shutil').rmtree(tmp, ignore_errors=True))
        img = tmp / 'receipt.png'; make_receipt(img)
        before = e.get('/api/ledger/' + lid)[1]
        st, r, _ = e.upload('/api/receipts/read', img)
        self.assertEqual(st, 200, r)
        if not r['ok']:
            self.skipTest('Windows OCR unavailable: ' + str(r.get('reason')))
        s = r['suggestions']
        self.assertEqual((s['amount'], s['bill_no'], s['shop']), (66500, '4521', 'ITTEFAQ STEEL & CEMENT'))
        self.assertRegex(s['date'] or '', r'^2026-11-20$')
        self.assertEqual(e.get('/api/ledger/' + lid)[1], before, 'reading a receipt saves nothing')
        self.assertEqual(list((e.home / '.work').glob('**/ocr-*.png')), [], 'temporary OCR image removed')
        pdf = tmp / 'bill.pdf'; pdf.write_bytes(b'%PDF-1.4 synthetic')
        st, r, _ = e.upload('/api/receipts/read', pdf)
        self.assertEqual(st, 400)
        self.assertIn('Only photos', r['error'])

    def test_courier_receipt_and_unreadable_total(self):
        tmp = Path(tempfile.mkdtemp()); self.addCleanup(lambda: __import__('shutil').rmtree(tmp, ignore_errors=True))
        img = tmp / 'cour.png'; make_receipt(img, font='cour')
        r = rr.read(img, tmp, today=TODAY)
        if not r['ok']:
            self.skipTest('Windows OCR unavailable')
        self.assertEqual(r['suggestions']['amount'], 66500)


if __name__ == '__main__':
    unittest.main()
