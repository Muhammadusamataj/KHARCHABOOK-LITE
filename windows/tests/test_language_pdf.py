"""2.9.2 Roman Urdu PDFs: with the language set to Roman Urdu the statement's labels are in Roman Urdu,
the owner's own words (descriptions, register name, categories) stay exactly as typed, and English mode
is unchanged. Disposable data only."""
import io, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env   # noqa: E402
import i18n                    # noqa: E402


def pdf_text(pdf):
    from pypdf import PdfReader
    return ' '.join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)


class RomanUrduPdf(unittest.TestCase):
    def test_statement_labels_follow_the_language_data_does_not(self):
        e = Env('lang-pdf'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Zq Plot 9', 'type': 'plot', 'opening': 0})[1]['id']
        st, r, _ = e.post('/api/expenses', {'ledger_id': lid, 'date': '2026-11-13', 'voucher': 'V9', 'description': 'Zq cement bags',
                                           'amount': 62500, 'category': 'Material'})
        self.assertEqual(st, 200, r)
        st, english, _ = e.get('/export.pdf?ledger=' + lid); self.assertEqual(st, 200)
        en = pdf_text(english)
        self.assertIn('Zq cement bags', en)
        st, r, _ = e.post('/api/prefs/set', {'language': 'ur'}); self.assertEqual((st, r['language']), (200, 'ur'))
        st, roman, _ = e.get('/export.pdf?ledger=' + lid); self.assertEqual(st, 200)
        ur = pdf_text(roman)
        for word in ('Zq cement bags', 'Zq Plot 9', 'Material', 'V9', '62,500'):
            self.assertIn(word, ur, f'{word} is the owner\'s own data and stays as typed')
        changed = [w for w in ('Description', 'Amount', 'Date', 'Voucher', 'Category') if w in en and w not in ur]
        self.assertTrue(changed, 'column labels are in Roman Urdu: ' + ur[:400])
        self.assertTrue(any(w in ur for w in ('Tafseel', 'Raqam', 'Tareekh')), ur[:400])
        st, r, _ = e.post('/api/prefs/set', {'language': 'en'}); self.assertEqual(st, 200)
        st, back, _ = e.get('/export.pdf?ledger=' + lid)
        self.assertEqual(pdf_text(back).split()[:40], en.split()[:40], 'English mode is unchanged')

    def test_every_statement_kind_has_no_english_left(self):
        import re
        e = Env('lang-pdf-all'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Zq Plot 9', 'type': 'plot', 'opening': 2500000})[1]['id']
        hid = e.post('/api/ledgers', {'name': 'Zq Home', 'type': 'general', 'opening': 0})[1]['id']
        for i, (d, a, c) in enumerate([('Zq cement 50 bags', 62500, 'Material'), ('Zq mason weekly', 18000, 'Labour'), ('Zq steel 1 ton', 265000, 'Material')]):
            e.post('/api/expenses', {'ledger_id': lid, 'date': f'2026-11-1{i}', 'voucher': f'V{i + 1}', 'description': d, 'amount': a, 'category': c})
        e.post('/api/expenses', {'ledger_id': hid, 'date': '2026-11-02', 'description': 'Zq groceries', 'amount': 4000, 'category': 'Groceries'})
        e.post('/api/prefs/set', {'language': 'ur'})
        i18n.clear_missing()
        for q in ('', '&mode=summary', '&vouchers=1&receipts=1', '&book=combined', '&book=handover', '&book=bills', '&from=2026-11-11&to=2026-11-12'):
            st, body, _ = e.get(f'/export.pdf?ledger={lid}{q}'); self.assertEqual(st, 200, q)
        st, body, _ = e.get(f'/export.pdf?ledger={hid}'); self.assertEqual(st, 200)
        seeded = re.compile(r'\b(Water bill|Other|Material|Labour|Groceries|Household|Miscellaneous)\b')
        values = re.compile(r'Zq[\w ]*|-?Rs [\d,]+|(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}|\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*( \d{4})?')
        left = [m for m in i18n.missing() if re.search('[A-Za-z]{2}', seeded.sub('', values.sub('', m)))]
        self.assertEqual(left, [], 'English left in Roman Urdu PDFs')

    def test_tr_rules(self):
        self.assertEqual(i18n.tr('Amount', 'ur'), 'Raqam')
        self.assertEqual(i18n.tr('Zq cement bags', 'ur'), 'Zq cement bags', 'unknown text is never changed')
        self.assertEqual(i18n.tr('Amount', 'en'), 'Amount')
        self.assertEqual(i18n.tr('3 entries', 'ur'), '3 entries')
        self.assertEqual(i18n.tr('Register “Zq Home” created', 'ur'), 'Register “Zq Home” ban gaya')
        self.assertEqual(i18n.tr_markup('<b>Amount</b> Zq', 'ur'), '<b>Raqam</b> Zq')


if __name__ == '__main__':
    unittest.main()
