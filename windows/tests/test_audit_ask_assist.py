"""Deep-audit 2026-11-28 regressions for Ask, Entry Preview, smart entry help, receipt reading and the AI amount
guard (C15, C16, C17, M4, M5, M6, M7, M8, M9). Disposable data only."""
import datetime, sys, tempfile, unittest, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env, add   # noqa: E402
import ai_chat, ask, receipt_reader as rr   # noqa: E402

TODAY = datetime.date(2026, 11, 28)
LEDGERS = [{'id': 'p12', 'name': 'Plot 12', 'type': 'plot'}, {'id': 'p883', 'name': 'Plot 883', 'type': 'plot'},
           {'id': 'b', 'name': 'Plot 7 Bahria', 'type': 'plot'}]


class AskUnderstands(unittest.TestCase):
    def u(self, q):
        return ask.understand(q, LEDGERS, TODAY)

    def test_c15_mai_means_in_not_may(self):
        u = self.u('cement mai kitna laga')
        self.assertIsNone(u['period'], '"mai" is Roman Urdu for "in"')
        self.assertEqual(u['item_words'], ['cement'])
        self.assertEqual(self.u('cement may')['period']['label'], 'May 2026', 'the English month still works')

    def test_c16_day_numbers_do_not_pick_a_register(self):
        for q in ('steel 1 nov se 12 nov', 'steel 12 nov', 'steel 1/11 se 12/11'):
            self.assertIsNone(self.u(q)['ledger'], q)
        self.assertEqual(self.u('plot 883 1/11 se 12/11')['ledger']['name'], 'Plot 883')
        u = self.u('plot 12 november cement')
        self.assertEqual((u['ledger']['name'], u['item_words'], u['period']['label']), ('Plot 12', ['cement'], 'November 2026'),
                         'a number right after "plot" is still the register')
        self.assertEqual(self.u('plot 12 1 nov se 12 nov')['ledger']['name'], 'Plot 12')

    def test_c16_ordinals_quantities_and_single_dates(self):
        """Review of C16: "12th", "12 bags" and one full date ("12/11", "12-11-2026", "2026-11-12") never pick "Plot 12"."""
        for q, period in (('steel 12th nov', ('2026-11-01', '2026-11-30')), ('steel 1st se 12th nov', ('2026-11-01', '2026-11-12')),
                          ('cement 12 bags nov', ('2026-11-01', '2026-11-30')), ('steel 12/11', ('2026-11-12', '2026-11-12')),
                          ('steel 12-11-2026', ('2026-11-12', '2026-11-12')), ('steel 2026-11-12', ('2026-11-12', '2026-11-12')),
                          ('steel 12.11.26', ('2026-11-12', '2026-11-12'))):
            u = self.u(q)
            self.assertIsNone(u['ledger'], q)
            self.assertEqual((u['period']['from'], u['period']['to']), period, q)
        self.assertEqual(self.u('steel 12th nov')['item_words'], ['steel'], '"th" is not an item word')
        self.assertIsNone(self.u('cement 883 bags')['ledger'], 'a quantity is not a register number')
        self.assertIsNone(self.u('paint 2.5 ltr')['period'], 'a decimal is not a date')
        for q in ('plot 12 12th nov', 'plot 12 cement 12/11'):
            self.assertEqual(self.u(q)['ledger']['name'], 'Plot 12', q)

    def test_m4_roman_urdu_month_spellings(self):
        for word, month in (('nawambar', 11), ('aktubar', 10), ('disambar', 12), ('agast', 8), ('sitambar', 9), ('julai', 7)):
            u = self.u('steel ' + word)
            self.assertEqual((u['item_words'], int(u['period']['from'][5:7])), (['steel'], month), word)
        r = self.u('steel 1 nawambar se 12 nawambar')['period']
        self.assertEqual((r['from'], r['to']), ('2026-11-01', '2026-11-12'))


class AskAnswers(unittest.TestCase):
    """The audit's own book, answered through the real HTTP API and summed independently."""
    @classmethod
    def setUpClass(cls):
        cls.e = e = Env('audit-ask')
        L = {n: e.post('/api/ledgers', {'name': n, 'type': t, 'opening': 0})[1]['id'] for n, t in (('Plot 12', 'plot'), ('Home', 'general'), ('Plot 883', 'plot'))}
        rows = [('Plot 12', '2026-11-05', 'Steel 2 ton', 500000, 'Ali Traders'), ('Plot 883', '2026-11-10', 'Steel bars 12mm', 100000, 'Sohail Steel'),
                ('Plot 883', '2026-11-15', 'Sariya 1 ton', 250000, 'Ali Traders'), ('Home', '2026-05-10', 'Cement 10 bags', 12500, None),
                ('Plot 883', '2026-11-20', 'Cement 50 bori @1250', 62500, None), ('Plot 883', '2026-11-27', 'Bricks two thousand', 30000, None),
                ('Plot 883', '2026-11-01', 'Sand 1 trolley', 15000, None), ('Plot 883', '2026-11-03', 'Quality tiles', 40000, 'Bilal Tiles'),
                ('Plot 883', '2026-11-04', 'Marble', 9000, 'Khalid Marble')]
        for led, day, desc, amt, sup in rows:
            add(e, L[led], desc, amt, date=day, category='Material', **({'supplier': {'name': sup}} if sup else {}))
        st, r, _ = e.post('/api/payables?ledger=' + L['Plot 883'], {'party': 'Khalid Cement Store', 'description': 'cement on credit',
                                                                   'invoice_date': '2026-11-20', 'amount': 90000, 'op_id': 'a' * 32})
        assert st == 200, r

    @classmethod
    def tearDownClass(cls):
        cls.e.close()

    def ask(self, q):
        st, r, _ = self.e.get('/api/ask?q=' + urllib.parse.quote(q))
        self.assertEqual(st, 200, r)
        return r

    def test_c15_mai_total(self):
        self.assertEqual(self.ask('cement mai kitna laga')['amount'], 75000)
        self.assertEqual(self.ask('steel mai kitna kharcha hua')['amount'], 850000)

    def test_c16_date_range_counts_every_register(self):
        r = self.ask('steel 1 nov se 12 nov')
        self.assertEqual((r['understood']['ledger'], r['amount']), (None, 600000))

    def test_c16_ordinal_day_counts_every_register(self):
        for q in ('steel 12th nov', 'steel 1st se 30th nov'):
            r = self.ask(q)
            self.assertEqual((r['understood']['ledger'], r['amount']), (None, 850000), q)
        r = self.ask('steel 2026-11-05')
        self.assertEqual((r['understood']['ledger'], r['amount']), (None, 500000))

    def test_c17_whole_words_only(self):
        self.assertEqual(self.ask('sand')['amount'], 15000, '"thousand" is not sand')
        r = self.ask('ali ko kitna diya')
        self.assertEqual(r['amount'], 750000, '"ali" is not inside "Bilal" or "Khalid"')
        o = self.ask('ali ka udhaar kitna hai')
        self.assertEqual((o['kind'], o['amount'], o['owed']), ('owed', 0, []), 'Khalid owes, not Ali')
        self.assertEqual(self.ask('khalid ka udhaar')['amount'], 90000)

    def test_m4_nawambar_total(self):
        self.assertEqual(self.ask('steel nawambar')['amount'], 850000)


class EntryPreviewMatchesAsk(unittest.TestCase):
    def test_m5_same_item_line_is_the_see_all_answer(self):
        e = Env('audit-preview'); self.addCleanup(e.close)
        home = e.post('/api/ledgers', {'name': 'Home', 'type': 'general', 'opening': 0})[1]['id']
        for day in ('2026-09-02', '2026-10-02', '2026-11-02'):
            add(e, home, 'Cement 10 bags', 12500, date=day)
        e1 = add(e, home, 'Cement May delivery', 20000, date='2026-05-05')
        add(e, home, 'OPC 20 bags', 25000, date='2026-11-05', note='cement for roof slab')
        sm = e.get(f'/api/expense/{e1}/insight')[1]['smart']
        self.assertEqual(sm['item']['question'], 'cement', '"may" in the description is not sent to Ask as a month')
        a = e.get('/api/ask?q=' + urllib.parse.quote(sm['item']['question']))[1]
        self.assertIsNone(a['understood']['period'])
        self.assertEqual((sm['item']['count'], sm['item']['amount']), (a['count'], a['amount']))


class UnusualAmount(unittest.TestCase):
    def test_m6_ton_and_kg_are_not_compared(self):
        e = Env('audit-units'); self.addCleanup(e.close)
        plot = e.post('/api/ledgers', {'name': 'Plot 9', 'type': 'plot', 'opening': 0})[1]['id']
        for day in ('2026-09-01', '2026-10-01', '2026-11-01'):
            add(e, plot, 'Steel 2 ton', 500000, date=day, qty=2, unit='ton', rate=250000)
        for q in ('description=Steel%20100%20kg&amount=25000&qty=100&rate=250', 'description=Steel&amount=25000&qty=100&unit=kg&rate=250'):
            r = e.get('/api/assist/typical?' + q)[1]
            self.assertIsNone(r['flag'], q)
        r = e.get('/api/assist/typical?description=Steel%202%20ton&amount=5000000&qty=2&rate=2500000')[1]
        self.assertEqual((r['flag'], r['basis']), ('high', 'unit'), 'same unit: an extra zero is still caught')

    def test_m6_entry_preview_uses_the_entry_unit(self):
        """Review of M6: Entry Preview compares a kg entry only with kg entries, like the form does."""
        e = Env('audit-preview-units'); self.addCleanup(e.close)
        plot = e.post('/api/ledgers', {'name': 'Plot 9', 'type': 'plot', 'opening': 0})[1]['id']
        for day in ('2026-09-01', '2026-10-01', '2026-11-01'):
            add(e, plot, 'Steel', 500000, date=day, qty=2, unit='ton', rate=250000)
        new = add(e, plot, 'Steel', 25000, date='2026-11-20', qty=100, unit='kg', rate=250)
        form = e.get('/api/assist/typical?description=Steel&amount=25000&qty=100&unit=kg&rate=250')[1]
        sm = e.get(f'/api/expense/{new}/insight')[1]['smart']
        self.assertIsNone(form['flag'])
        self.assertIsNone((sm.get('typical') or {}).get('flag'), sm)
        heavy = add(e, plot, 'Steel', 5000000, date='2026-11-21', qty=2, unit='ton', rate=2500000)
        self.assertEqual(e.get(f'/api/expense/{heavy}/insight')[1]['smart']['typical']['flag'], 'high', 'same unit: still caught')

    def test_m6_quantity_written_in_the_description(self):
        e = Env('audit-descqty'); self.addCleanup(e.close)
        home = e.post('/api/ledgers', {'name': 'Home', 'type': 'general', 'opening': 0})[1]['id']
        for day in ('2026-09-02', '2026-10-02', '2026-11-02'):
            add(e, home, 'Cement 10 bags', 12500, date=day)
        r = e.get('/api/assist/typical?description=Cement%20100%20bags&amount=125000')[1]
        self.assertEqual((r['flag'], r['basis'], r['typical'], r['value']), (None, 'unit', 1250, 1250))
        r = e.get('/api/assist/typical?description=Cement%2010%20bags&amount=125000')[1]
        self.assertEqual((r['flag'], r['basis']), ('high', 'unit'), 'an extra zero in the amount is still caught')
        self.assertEqual(e.get('/api/assist/typical?description=Cement&amount=125000&qty=abc')[0], 200, 'a bad quantity is not a crash')


class ReceiptReading(unittest.TestCase):
    def test_m7_image_between_60_and_120_megapixels_is_refused(self):
        from PIL import Image
        tmp = Path(tempfile.mkdtemp()); self.addCleanup(lambda: __import__('shutil').rmtree(tmp, ignore_errors=True))
        big = tmp / 'big.png'
        Image.new('L', (11000, 10000), 255).save(big)                   # 110 megapixels: Pillow alone only warns
        with self.assertRaises(rr.ReceiptError) as cm:
            rr._prepare(big, tmp)
        self.assertIn('too large', str(cm.exception))
        self.assertEqual(list(tmp.glob('ocr-*.png')), [], 'nothing was decoded or written')

    def test_m8_tax_numbers_landlines_total_bill_and_quantity_column(self):
        ex = lambda rows: rr.extract(rows, TODAY)
        self.assertEqual(ex(['Madina Hardware', 'NTN 1234567-8', 'Cement 10 bags 12,500', 'Total 12,500'])['amount'], 12500)
        for phone in ('042 35761234', '042-35761234', '(042) 3576 1234', '+92 42 35761234'):
            self.assertEqual(ex(['Madina Hardware', phone, 'Cement 10 bags 12,500', 'Grand Total 12,500'])['amount'], 12500, phone)
        s = ex(['Madina Hardware', 'Cement 10 bags 12500', 'Total Bill 12500'])
        self.assertEqual((s['amount'], s['bill_no']), (12500, None))
        self.assertEqual(ex(['Madina Hardware', 'Bill No: 77', 'Steel 5000', 'Bill 5000'])['bill_no'], '77')
        s = ex(['Madina Hardware', 'Total 3 750'])
        self.assertEqual((s['amount'], s['amount_sure']), (750, False), 'a quantity next to the total is not joined to it')
        s = ex(['Shop', 'Cement 62 500', 'Steel 3 800', 'GRAND TOTAL 66 500'])
        self.assertEqual((s['amount'], s['amount_sure']), (66500, False), 'a receipt that writes figures with spaces keeps them whole')
        self.assertEqual(ex(['Cash Memo', 'Khan Sanitary', 'Challan No: 0042', 'Net Payable 7,250'])['amount'], 7250)


class AiAmountGuard(unittest.TestCase):
    def test_m9_rupee_amounts_are_always_checked(self):
        for text in ('Pay Rs 999.', 'Pay Rs 999 now', 'Rs 99 now', 'Rs 2026 now', 'Pay 999.', 'Pay PKR 5', '500 rupees today'):
            out, removed = ai_chat.check_figures(text, set())
            self.assertEqual(removed, 1, text)
            self.assertIn('[amount not checked]', out)
        for text in ('In 2026 you paid 3 bills.', 'Use 2 or 3 sentences.', 'Version 2.8.1', 'Step 1. Open Accounts.'):
            self.assertEqual(ai_chat.check_figures(text, set()), (text, 0), text)
        self.assertEqual(ai_chat.check_figures('Pay Rs 999.', ai_chat.figures('can I pay rs 999?')), ('Pay Rs 999.', 0), 'the user’s own figure may come back')


if __name__ == '__main__':
    unittest.main()
