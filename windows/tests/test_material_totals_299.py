"""Regression tests for Windows 2.9.9: one-page totals from entries, Water Bowser totals,
and Ask empty-unit quantity reading. Uses synthetic data only."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import accounting
import ask
import site_stock
import store


class MaterialTotals299Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb_tot299_'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = self.tmp / 'book.sqlite3'
        store.migrate(p)
        self.c = store.connect(p)
        accounting.install(self.c)
        accounting.ensure_defaults(self.c)
        self.lid = store.add_ledger(self.c, {'name': 'Demo Plot 10', 'type': 'plot', 'opening': 0})

    def _add(self, date, desc, cat='Material', sub='', qty=1, unit='', amt=1000, direction='expense'):
        return store.add_expense(self.c, {
            'ledger_id': self.lid, 'date': date, 'description': desc,
            'category': cat, 'subcategory': sub, 'qty': qty, 'unit': unit,
            'amount': amt, 'direction': direction,
        })

    def test_totals_from_entries_includes_water_bowsers_and_empty_units(self):
        self._add('2026-10-01', 'BRICKS', sub='Bricks', qty=4000, unit='', amt=80000)
        self._add('2026-10-02', 'Bricks 3000', sub='', qty=3000, unit='', amt=60000)
        self._add('2026-10-03', 'Cement 50 bags @1300', sub='Cement', qty=50, unit='bags', amt=65000)
        self._add('2026-10-04', 'Cement 100 bags', sub='Cement', qty=100, unit='', amt=130000)
        self._add('2026-10-05', 'Steel 2 ton', sub='Steel', qty=2, unit='TON', amt=460000)
        self._add('2026-10-06', 'Steel 3 ton (delivery pending)', sub='Steel', qty=3, unit='TON', amt=690000)
        self._add('2026-10-07', 'RAIT 02 DUMPER', sub='', qty=2, unit='', amt=90000)
        self._add('2026-10-08', 'RAIT 01 DUMPER', sub='Sand', qty=1, unit='Dumper', amt=45000)
        self._add('2026-10-09', 'WATER BOUZER', cat='Water', qty=1, unit='', amt=3500)
        self._add('2026-10-10', 'WATER BOUZER for slab', cat='Utilities', sub='Water bill', qty=3, unit='Bozer', amt=9000)
        self._add('2026-10-11', 'Site hardware 12mm', sub='', qty=1, unit='', amt=15000)

        # Physical read_entry must still exclude Water Bowser from leftover site stock
        self.assertIsNone(site_stock.read_entry({'description': 'WATER BOUZER', 'qty': 1, 'unit': ''}))

        st = site_stock.state(self.c, self.lid)
        by_item = {r['item']: r for r in st['totals_from_entries']}
        self.assertEqual((by_item['Bricks']['qty'], by_item['Bricks']['entries'], by_item['Bricks']['amount']), ('7000', 2, 140000))
        self.assertEqual((by_item['Cement']['qty'], by_item['Cement']['entries'], by_item['Cement']['amount']), ('150', 2, 195000))
        self.assertEqual((by_item['Steel']['qty'], by_item['Steel']['unit'], by_item['Steel']['entries']), ('2000', 'kg', 1))
        self.assertEqual((by_item['Rait']['qty'], by_item['Rait']['entries'], by_item['Rait']['amount']), ('3', 2, 135000))
        self.assertEqual((by_item['Water Bowser']['qty'], by_item['Water Bowser']['unit'], by_item['Water Bowser']['entries'], by_item['Water Bowser']['amount']),
                         ('4', 'bowser', 2, 12500))

        # Existing materials cards include total_amount even after stock is used
        site_stock.save_use(self.c, self.lid, {'date': '2026-10-12', 'work': 'Wall',
                                               'lines': [{'item': 'Cement', 'qty': 150, 'unit': 'bag'}]})
        st2 = site_stock.state(self.c, self.lid)
        cem_mat = next(m for m in st2['materials'] if m['item'] == 'Cement')
        self.assertEqual(cem_mat['left'], '0')
        self.assertEqual(cem_mat['total_amount'], 195000)
        cem_tot = next(r for r in st2['totals_from_entries'] if r['item'] == 'Cement')
        self.assertEqual((cem_tot['qty'], cem_tot['amount']), ('150', 195000))

    def test_ask_reads_empty_units_and_water_bowsers_without_guessing_qty1(self):
        self._add('2026-10-01', 'BRICKS', sub='Bricks', qty=4000, unit='', amt=80000)
        self._add('2026-10-02', 'BRICKS', sub='Bricks', qty=3000, unit='', amt=60000)
        self._add('2026-10-03', 'Cement 50 bags @1300', sub='Cement', qty=50, unit='bags', amt=65000)
        self._add('2026-10-04', 'Cement 100 bags', sub='Cement', qty=100, unit='', amt=130000)
        self._add('2026-10-05', 'WATER BOUZER', cat='Water', qty=1, unit='', amt=3500)
        self._add('2026-10-06', 'WATER BOUZER for slab', cat='Utilities', sub='Water bill', qty=3, unit='Bozer', amt=9000)
        self._add('2026-10-07', 'RAIT 02 DUMPER', sub='', qty=2, unit='', amt=90000)
        self._add('2026-10-08', 'RAIT 01 DUMPER', sub='Sand', qty=1, unit='Dumper', amt=45000)

        a_bricks = ask.answer(self.c, 'bricks')
        self.assertEqual(a_bricks['quantities'], [{'unit': 'brick', 'qty': 7000.0}])
        a_cem = ask.answer(self.c, 'cement')
        self.assertEqual(a_cem['quantities'], [{'unit': 'bag', 'qty': 150.0}])
        a_bw = ask.answer(self.c, 'water bouzer')
        self.assertEqual(a_bw['quantities'], [{'unit': 'bowser', 'qty': 4.0}])
        a_bw2 = ask.answer(self.c, 'bowser')
        self.assertEqual(a_bw2['quantities'], [{'unit': 'bowser', 'qty': 4.0}])
        a_rait = ask.answer(self.c, 'rait')
        self.assertEqual(a_rait['quantities'], [{'unit': 'dumper', 'qty': 3.0}])
        # Ambiguous qty=1 without unit or explicit bowser/number-unit phrase stays (None, '')
        self.assertEqual(ask.quantity({'description': 'Steel bars 12mm', 'qty': 1, 'unit': ''}), (None, ''))


if __name__ == '__main__':
    unittest.main()
