"""2.9.2 simple stock: came is read from the register's own entries, used is told per piece of work, left follows.
The case is the owner's own (cement 130 + 350 came, 87 used, counted 43, 150 came, 126 used: 67 left),
on disposable synthetic data."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env   # noqa: E402
import site_stock              # noqa: E402


class ReadEntries(unittest.TestCase):
    def test_reading_what_an_entry_brought(self):
        r = site_stock.read_entry
        self.assertEqual((r({'description': 'Cement 150 bags @1370', 'subcategory': 'Cement', 'qty': 150, 'unit': 'bags'}) or {})['qty'], 150)
        self.assertEqual(r({'description': 'Steel 5 ton @235,000', 'subcategory': 'Steel', 'qty': 5, 'unit': 'Ton'})['qty'], 5000, 'steel in kg')
        g = r({'description': 'GERA 06 DUMPER', 'subcategory': '', 'qty': 1, 'unit': ''})
        self.assertEqual((g['item'], g['qty'], g['unit'], g['sure']), ('Gera', 6, 'dumper', False), 'quantity read from the words, confirm once')
        self.assertTrue(r({'description': 'Crush 02 Dumper', 'qty': 2, 'unit': ''})['sure'])
        self.assertEqual(r({'description': 'BRICKS', 'qty': 9000, 'unit': ''})['qty'], 9000)
        self.assertIn('maybe_not_arrived', r({'description': 'STEEL 7 TON (delivery pending)', 'subcategory': 'Steel', 'qty': 7, 'unit': 'TON'})['why'])
        self.assertEqual(r({'description': 'Binding Wire', 'qty': 10, 'unit': 'KG'})['item'], 'Binding Wire')
        for not_stock in ('Steel Nail 2 inch for layout', 'GERA Spreading charges', 'loader rent', 'WATER BOUZER for RAFT'):
            self.assertIsNone(r({'description': not_stock, 'qty': 1, 'unit': ''}), not_stock)


class SiteStock(unittest.TestCase):
    def setUp(self):
        self.e = Env('site-stock'); self.addCleanup(self.e.close)
        self.lid = self.e.post('/api/ledgers', {'name': 'Zq Plot 5', 'type': 'plot', 'opening': 0})[1]['id']
        for d, desc, sub, q, u, amt in [('2026-11-14', 'Cement 130 bags @1380', 'Cement', 130, 'bags', 179400), ('2026-11-30', 'Cement 350 bags', 'Cement', 350, '', 483000),
                                        ('2026-12-09', 'Cement 150 bags @1370', 'Cement', 150, 'bags', 205500), ('2026-11-03', 'GERA 06 DUMPER', '', 1, '', 258000),
                                        ('2026-11-11', 'STEEL 7 TON (delivery pending)', 'Steel', 7, 'TON', 1645000), ('2026-11-02', 'Mason weekly', '', 1, '', 18000)]:
            st, r, _ = self.e.post('/api/expenses', {'ledger_id': self.lid, 'date': d, 'description': desc, 'category': 'Material' if sub or 'DUMPER' in desc or 'STEEL' in desc else 'Labour',
                                                    'subcategory': sub, 'qty': q, 'unit': u, 'amount': amt})
            self.assertEqual(st, 200, r)
        self.q = '/api/site-stock?ledger=' + self.lid

    def post(self, act, body, status=200):
        st, r, _ = self.e.post(f'/api/site-stock/{act}?ledger={self.lid}', body); self.assertEqual(st, status, r); return r

    def cement(self, s):
        return next(m for m in s['materials'] if m['item'] == 'Cement')

    def test_owner_case_left_follows_came_used_and_count(self):
        before = self.e.get('/api/ledger/' + self.lid)[1]
        s = self.e.get(self.q)[1]
        self.assertEqual(self.cement(s)['came'], '630')
        self.assertEqual({x['description'] for x in s['check']}, {'GERA 06 DUMPER', 'STEEL 7 TON (delivery pending)'})
        self.assertFalse(any(m['item'] == 'Steel' for m in s['materials']), 'a pending delivery is not counted until confirmed')
        self.post('use', {'work': 'Lean / PCC', 'date': '2026-11-15', 'lines': [{'item': 'Cement', 'qty': '61', 'unit': 'bag'}], 'labour': 3300})
        self.post('use', {'work': 'Raft', 'date': '2026-12-01', 'lines': [{'item': 'Cement', 'qty': 26, 'unit': 'bag'}, {'item': 'Gera', 'qty': 2, 'unit': 'dumper'}], 'labour': 17950})
        self.post('count', {'item': 'Cement', 'qty': 43, 'unit': 'bag', 'date': '2026-12-05'})
        s = self.post('use', {'work': 'Retaining wall', 'date': '2026-12-10', 'lines': [{'item': 'Cement', 'qty': 126, 'unit': 'bags'}]})
        c = self.cement(s)
        self.assertEqual((c['came'], c['used'], c['left']), ('630', '213', '67'))
        raft = next(w for w in s['works'] if w['work'] == 'Raft')
        self.assertEqual(raft['labour'], 17950)
        self.assertEqual(raft['material_cost'] + raft['labour'], raft['total'])
        self.assertTrue(all(m['cost'] for m in raft['materials']), 'priced at the average purchase rate')
        g = next(x for x in s['check'] if x['description'] == 'GERA 06 DUMPER')
        s = self.post('confirm', {'expense_id': g['expense_id'], 'item': 'Gera', 'qty': 6, 'unit': 'dumper'})
        self.assertEqual(next(m for m in s['materials'] if m['item'] == 'Gera')['left'], '4')
        self.assertEqual(self.e.get('/api/ledger/' + self.lid)[1], before, 'entries and money are not touched')
        use = next(u for u in s['uses'] if u['work'] == 'Retaining wall')
        s = self.post('use/delete', {'id': use['id']})
        self.assertEqual(self.cement(s)['left'], '193')
        self.post('use', {'work': '', 'date': '2026-12-10', 'lines': [{'item': 'Cement', 'qty': 1}]}, status=400)
        self.post('use', {'work': 'X', 'date': '2026-12-10', 'lines': [{'item': 'Cement', 'qty': 0}]}, status=400)

    def test_backup_merge_and_replace_carry_the_stock_records(self):
        self.post('use', {'work': 'Raft', 'date': '2026-12-01', 'lines': [{'item': 'Cement', 'qty': 26, 'unit': 'bag'}], 'labour': 100})
        st, saved, _ = self.e.post('/api/backup/save', {'folder': str(self.e.home / 'bk')}); self.assertEqual(st, 200, saved)
        for mode in ('merge', 'replace'):
            other = Env('site-stock-' + mode); self.addCleanup(other.close)
            st, ins, _ = other.upload('/api/restore/inspect', saved['path']); self.assertEqual(st, 200, ins)
            st, done, _ = other.post('/api/restore/apply', {'token': ins['token'], 'mode': mode}); self.assertEqual(st, 200, done)
            with other.app.connection() as c:
                lid = c.execute("SELECT id FROM ledgers WHERE name='Zq Plot 5'").fetchone()[0]
            s = other.get('/api/site-stock?ledger=' + lid)[1]
            self.assertEqual([w['work'] for w in s['works']], ['Raft'], mode)

    def test_earlier_stock_records_never_count_twice_and_can_be_changed(self):
        import uuid
        route = '/api/construction-stock?ledger=' + self.lid
        st, r, _ = self.e.post(route, {'operation': uuid.uuid4().hex, 'kind': 'order', 'date': '2026-12-09', 'item': 'Cement', 'unit': 'bags',
                                       'quantity': 150, 'received': 150, 'cost': 205500}); self.assertEqual(st, 200, r)
        issue = {'item': 'Cement', 'unit': 'bags', 'kind': 'issue', 'date': '2026-12-10', 'quantity': 20, 'stage': 'Foundation', 'substage': 'Raft'}
        prev = self.e.post(route.replace('?', '/preview?'), issue)[1]
        st, r, _ = self.e.post(route, {**issue, 'operation': uuid.uuid4().hex, 'confirmed_parts': prev['parts']}); self.assertEqual(st, 200, r)
        s = self.e.get(self.q)[1]
        self.assertEqual(self.cement(s)['came'], '630', 'the delivery saved in Construction Stock is not added to the entries again')
        self.assertEqual(len(s['not_counted']), 1); old = s['not_counted'][0]
        self.assertEqual(self.cement(s)['used'], '20', 'the earlier stage use still counts')
        s = self.post('counted', {'id': old['id'], 'count': True}); self.assertEqual(self.cement(s)['came'], '780', 'counted only when the owner says so')
        s = self.post('counted', {'id': old['id'], 'count': False}); self.assertEqual(self.cement(s)['came'], '630')
        use = next(u for u in s['uses'] if u.get('source'))
        s = self.post('use', {'replaces': use['id'], 'work': 'Raft', 'date': '2026-12-10', 'lines': [{'item': 'Cement', 'qty': 26, 'unit': 'bags'}]})
        self.assertEqual(self.cement(s)['used'], '26', 'the edited record counts instead of the earlier one')
        self.assertEqual([u['id'] for u in s['uses_off']], [use['id']])
        s = self.post('counted', {'id': use['id'], 'count': True}); self.assertEqual(self.cement(s)['used'], '46', 'and the earlier one can be counted again')
        self.post('counted', {'id': 'not-an-earlier-record', 'count': False}, status=400)

    def test_a_site_count_of_zero_is_saved(self):
        s = self.post('count', {'item': 'Cement', 'qty': '0', 'unit': 'bags', 'date': '2026-12-11'})
        self.assertEqual(self.cement(s)['left'], '0', 'nothing left on site')
        self.post('count', {'item': 'Cement', 'qty': '', 'unit': 'bags', 'date': '2026-12-11'}, status=400)
        self.post('count', {'item': 'Cement', 'qty': 'abc', 'unit': 'bags', 'date': '2026-12-11'}, status=400)
        self.post('use', {'work': 'X', 'date': '2026-12-11', 'lines': [{'item': 'Cement', 'qty': 0}]}, status=400)

    def test_multi_item_bill_counts_every_material_and_keeps_its_own_cost(self):
        import uuid
        st, e, _ = self.e.post('/api/expenses', {'ledger_id': self.lid, 'date': '2026-12-12',
                                                'description': 'Cement and steel bill', 'category': 'Material',
                                                'amount': 13000})
        self.assertEqual(st, 200, e)
        payload = {'operation': uuid.uuid4().hex, 'kind': 'order', 'date': '2026-12-12', 'expense_id': e['id'],
                   'lines': [{'item': 'Cement', 'quantity': 10, 'unit': 'bags', 'gross_value': 5000, 'received': 10},
                             {'item': 'Steel', 'quantity': 1, 'unit': 'ton', 'gross_value': 8000, 'received': 1}]}
        st, r, _ = self.e.post('/api/construction-stock?ledger=' + self.lid, payload)
        self.assertEqual(st, 200, r)
        s = self.e.get(self.q)[1]
        rows = {x['item']: x for x in s['came'] if x['expense_id'] == e['id']}
        self.assertEqual(set(rows), {'Cement', 'Steel'}, 'every material of one bill is counted')
        self.assertEqual((rows['Cement']['qty'], rows['Cement']['amount']), ('10', 5000))
        self.assertEqual((rows['Steel']['qty'], rows['Steel']['amount']), ('1000', 8000), '1 ton is 1000 kg')
        self.assertEqual(sum(x['amount'] for x in rows.values()), 13000, 'the amount is split, never counted twice')
        self.assertEqual(self.cement(s)['came'], '640')
        steel = next(m for m in s['materials'] if m['item'] == 'Steel')
        self.assertEqual((steel['came'], steel['average_rate']), ('1000', '8'), '8000 for 1000 kg')

    def test_general_register_is_refused(self):
        hid = self.e.post('/api/ledgers', {'name': 'Zq Home', 'type': 'general', 'opening': 0})[1]['id']
        self.assertEqual(self.e.get('/api/site-stock?ledger=' + hid)[0], 400)


if __name__ == '__main__':
    unittest.main()
