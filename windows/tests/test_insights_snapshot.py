"""Issue #79: sealed, additive, read-only Android financial snapshots. Disposable data only."""
import json
import sqlite3
import sys
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_backend import Env, add
from test_sync import Phone

VIEWS = ('hisab', 'udhaar', 'parties', 'party_detail', 'projects', 'stages')


class Insights(unittest.TestCase):
    def setUp(self):
        self.e = Env('insights')
        self.app = self.e.app
        self.app.update_settings(lambda s: s.setdefault('lan', {}).update(enabled=True))
        self.plot = self.e.post('/api/ledgers', {'name': 'Insight Plot', 'type': 'plot', 'opening': 100000})[1]['id']
        add(self.e, self.plot, 'Material on site', 45000, '2026-11-10', 'V1')
        bill = self.e.post('/api/payables?ledger=' + self.plot, {
            'op_id': uuid.uuid4().hex, 'party': 'Alam Timber', 'reference': 'BILL-77',
            'description': 'Timber supply', 'invoice_date': '2026-11-11', 'amount': 30000,
        })
        self.assertEqual(bill[0], 200, bill[1])
        self.bill = bill[1]['bill_id']
        settled = self.e.post('/api/payables/settle?ledger=' + self.plot, {
            'op_id': uuid.uuid4().hex, 'bill_id': self.bill,
            'expense': {'date': '2026-11-12', 'description': 'Part payment to Alam Timber',
                        'amount': 12000, 'voucher': 'V2', 'category': 'Material'},
        })
        self.assertEqual(settled[0], 200, settled[1])
        with sqlite3.connect(self.e.home / 'kharchabook.sqlite3') as c:
            self.history_count = c.execute('SELECT COUNT(*) FROM history').fetchone()[0]
        self.phone = Phone(self.e, 'Insights phone')
        status, paired = self.phone.pair()
        self.assertEqual(status, 200, paired)

    def tearDown(self):
        self.e.close()

    def db(self, sql, args=()):
        with sqlite3.connect(self.e.home / 'kharchabook.sqlite3') as c:
            return c.execute(sql, args).fetchall()

    def call(self, view, **body):
        status, out = self.phone.call('insights_snapshot', {'view': view, **body})
        self.assertEqual(status, 200, out)
        self.assertNotIn('error', out, out)
        self.assertEqual(out['format'], 1)
        self.assertEqual(out['view'], view)
        self.assertEqual(out['source']['protocol'], 1)
        self.assertEqual(out['source']['app_version'], self.app.VERSION)
        return out['data']

    def test_all_views_return_windows_authoritative_facts_over_sealed_protocol(self):
        before_rows = self.e.get('/api/ledger/' + self.plot)[1]
        before_bills = self.e.get('/api/payables?ledger=' + self.plot)[1]
        before_schema = self.db("SELECT type,name,sql FROM sqlite_master ORDER BY type,name")

        hisab = self.call('hisab')
        self.assertEqual(hisab['register_total'], 57000)
        self.assertIsInstance(hisab['reconciles'], bool)
        self.assertIsInstance(hisab['money_accounts'], list)
        self.assertTrue(hisab['money_accounts'] or any(f.get('key') == 'paid_from' for f in hisab['flags']),
                        'Cash/Bank must either show a verified balance or an explicit unknown flag')

        udhaar = self.call('udhaar')
        bill = next(b for b in udhaar['bills'] if b['id'] == self.bill)
        self.assertEqual((bill['party'], bill['amount'], bill['paid'], bill['remaining']),
                         ('Alam Timber', 30000, 12000, 18000))
        self.assertEqual(bill['status'], 'partial')
        self.assertTrue(bill['verified'])
        self.assertEqual(udhaar['total_outstanding'], 18000)

        party_list = self.call('parties')
        timber = next(p for p in party_list['parties'] if p['name'] == 'Alam Timber')
        detail = self.call('party_detail', party_key=timber['id'])
        self.assertEqual(detail['party'], 'Alam Timber')
        self.assertEqual(detail['closing'], 18000)
        kinds = {row['kind'] for row in detail['rows']}
        self.assertTrue({'bill', 'payment'} <= kinds, kinds)

        projects = self.call('projects')
        project = next(p for p in projects['projects'] if p['id'] == self.plot)
        self.assertEqual(project['name'], 'Insight Plot')
        self.assertIn('expenses', project)

        wire = json.dumps(self.phone.last_env).encode()
        for secret in (b'Alam Timber', b'BILL-77', b'57000'):
            self.assertNotIn(secret, wire, 'sealed wire leaked a financial fact')

        self.assertEqual(self.e.get('/api/ledger/' + self.plot)[1], before_rows)
        self.assertEqual(self.e.get('/api/payables?ledger=' + self.plot)[1], before_bills)
        self.assertEqual(self.db("SELECT type,name,sql FROM sqlite_master ORDER BY type,name"), before_schema)
        self.assertEqual(self.db('SELECT COUNT(*) FROM history')[0][0], self.history_count)

    def test_period_filters_match_windows_project_report(self):
        direct = self.e.get('/api/accounting/project-report?ledger=' + self.plot +
                            '&from=2026-11-01&to=2026-11-30')[1]['totals']
        period = self.call('hisab', **{'from': '2026-11-01', 'to': '2026-11-30'})['period_totals']
        self.assertEqual(period['expenses'], direct['expenses'])
        self.assertEqual(period['income'], direct['income'])
        self.assertEqual(len(period['registers']), 1)

    def test_unpaired_device_cannot_read_a_snapshot(self):
        stranger = Phone(self.e, 'Unpaired phone')
        status, out = stranger.call('insights_snapshot', {'view': 'hisab'})
        self.assertEqual(status, 401, out)
        self.assertEqual(out, {'error': 'unknown_device'})

    def test_unknown_view_and_missing_party_are_refused(self):
        status, out = self.phone.call('insights_snapshot', {'view': 'post_journal'})
        self.assertEqual(status, 200)
        self.assertIn('error', out)
        status, out = self.phone.call('insights_snapshot', {'view': 'party_detail'})
        self.assertEqual(status, 200)
        self.assertIn('error', out)


    def test_stage_hisaab_matches_construction_stock_and_budget(self):
        route = '/api/construction-stock?ledger=' + self.plot
        cement = {'item': 'Cement', 'unit': 'bags'}
        def record(kind, date, **data):
            code, out = self.e.post(route, {'operation': uuid.uuid4().hex, 'kind': kind, 'date': date, **data})[:2]
            self.assertEqual(code, 200, out)
            return out
        record('order', '2026-11-01', **cement, quantity=100, received=100, cost=140000)
        payload = {**cement, 'kind': 'issue', 'date': '2026-11-05', 'quantity': 60, 'stage': 'Foundation', 'substage': 'Raft'}
        code, preview = self.e.post(route.replace('?', '/preview?'), payload)[:2]
        self.assertEqual(code, 200, preview)
        record('issue', '2026-11-05', **{k: v for k, v in payload.items() if k not in ('kind', 'date')},
               confirmed_parts=preview['parts'])
        with sqlite3.connect(self.e.home / 'kharchabook.sqlite3') as c:
            history = c.execute('SELECT COUNT(*) FROM history').fetchone()[0]
        desk = self.e.get(route)[1]
        data = self.call('stages')
        self.assertEqual([p['name'] for p in data['plots']], ['Insight Plot'], 'only Plot registers')
        plot = data['plots'][0]
        self.assertEqual([(r['stage'], r['substage']) for r in plot['stages']], [(r['stage'], r['substage']) for r in desk['report']])
        raft = plot['stages'][0]
        self.assertEqual(raft['cost'], desk['report'][0]['known_cost'])
        self.assertEqual(raft['cost'], 84000)
        self.assertEqual(raft['breakdown'], {'Stock issued': 84000})
        self.assertEqual(raft['quantities'][0]['quantity'], '60')
        self.assertEqual(raft['lines'], 1, 'a count, not the rows')
        self.assertEqual(plot['stage_cost'], 84000)
        self.assertEqual([(s['item'], s['available']) for s in plot['stock']], [('Cement', '40')])
        self.assertIn('target', plot['budget'])
        with sqlite3.connect(self.e.home / 'kharchabook.sqlite3') as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM history').fetchone()[0], history, 'reading the snapshot writes nothing')

    def test_rate_summary_gives_latest_change_month_and_supplier_averages(self):
        route = '/api/construction-stock?ledger=' + self.plot
        cement = {'item': 'Cement', 'unit': 'bags'}
        def buy(date, qty, cost, supplier):
            code, out = self.e.post(route, {'operation': uuid.uuid4().hex, 'kind': 'order', 'date': date, **cement,
                                            'quantity': qty, 'received': qty, 'cost': cost, 'supplier': supplier})[:2]
            self.assertEqual(code, 200, out)
        buy('2026-10-05', 100, 140000, 'Lucky Traders')
        buy('2026-10-20', 50, 71000, 'Bestway Depot')
        buy('2026-11-03', 100, 150000, 'Lucky Traders')
        rates = self.call('stages')['plots'][0]['rates']
        self.assertEqual([r['item'].casefold() for r in rates], ['cement'])
        r = rates[0]
        self.assertEqual((r['latest_rate'], r['latest_date'], r['latest_supplier']), ('1500.00', '2026-11-03', 'Lucky Traders'))
        self.assertEqual(r['previous_rate'], '1420.00')
        self.assertEqual(r['change_percent'], '5.63')
        self.assertEqual(r['average_rate'], '1444.00', '361000 / 250 bags, weighted by quantity')
        self.assertEqual(r['buys'], 3)
        self.assertEqual([(m['month'], m['rate'], m['quantity']) for m in r['months']],
                         [('2026-10', '1406.67', '150'), ('2026-11', '1500.00', '100')])
        self.assertEqual([(s['supplier'], s['rate'], s['buys']) for s in r['suppliers']],
                         [('Bestway Depot', '1420.00', 1), ('Lucky Traders', '1450.00', 2)], 'lowest rate first')

if __name__ == '__main__':
    unittest.main()
