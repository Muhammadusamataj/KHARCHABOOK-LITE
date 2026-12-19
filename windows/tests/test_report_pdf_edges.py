"""PDF layout edge cases: empty period, adjustments only, open-ended periods, a search
with markup characters and the one-page summary guarantee with many categories."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import report_pdf   # noqa: E402

FONTS = str(ROOT / 'static' / 'fonts')


def item(i, **kw):
    return {'date': '2026-01-%02d' % (i % 28 + 1), 'description': f'Entry {i} & <tag>',
            'category': f'Cat {i}', 'subcategory': '', 'amount': 100 + i,
            'direction': 'expense', 'voucher': f'V{i}', 'qty': 1, 'unit': '', **kw}


class ReportPdfEdges(unittest.TestCase):
    def build(self, items, dfrom=None, dto=None, **options):
        ledger = {'name': 'Edge register', 'type': 'general', 'opening': 5000}
        data = report_pdf.build(ledger, items, dfrom, dto, fontdir=FONTS, options=options)
        self.assertTrue(data.startswith(b'%PDF'))
        self.assertGreaterEqual(report_pdf.pdf_pages(data), 1)
        return data

    def test_empty_register(self):
        self.build([])

    def test_adjustment_only(self):
        self.build([item(1, direction='adjustment', amount=2000)])

    def test_open_ended_periods(self):
        rows = [item(1), item(2)]
        self.build(rows, dto='2026-01-01')
        self.build(rows, dfrom='2026-01-02')

    def test_search_with_markup_characters(self):
        self.build([item(1, description='Cement & steel <50 bags>')], match='&', mode='full')

    def test_summary_stays_on_one_page_with_many_categories(self):
        data = self.build([item(i) for i in range(120)], mode='summary')
        self.assertEqual(report_pdf.pdf_pages(data), 1)


if __name__ == '__main__':
    unittest.main()
