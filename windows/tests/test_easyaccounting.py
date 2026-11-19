"""Easy accounting: plain summary, health checks and trial balance with register entries.

All figures must come from the existing account-ledger rows: every register
entry is counted exactly once, plot purchases stay assets, unreviewed
categories are disclosed (never guessed) and nothing is posted or changed.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class EasyAccounting(unittest.TestCase):
    def setUp(self):
        self.pc = Env('easyaccounting')
        self.addCleanup(self.pc.close)
        self.plot = self.pc.post('/api/ledgers', {'name': 'Synthetic plot', 'type': 'plot', 'opening': 0})[1]['id']
        self.home = self.pc.post('/api/ledgers', {'name': 'Synthetic home', 'type': 'general'})[1]['id']

    def get(self, route):
        code, result, _ = self.pc.get(route)
        self.assertEqual(code, 200, result)
        return result

    def post(self, route, data):
        code, result, _ = self.pc.post(route, data)
        self.assertEqual(code, 200, result)
        return result

    def summary(self):
        return self.get('/api/accounting/summary')

    def approve_all(self):
        for m in self.get('/api/accounting/state')['mappings']:
            if m['status'] != 'reviewed' and m['account_id']:
                self.post('/api/accounting/mappings/review', {
                    'op_id': uuid4().hex, 'source_kind': m['source_kind'], 'scope': m['scope'],
                    'source_value': m['source_value'], 'account_id': m['account_id']})

    def snapshot(self):
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            return (c.execute('SELECT * FROM expenses ORDER BY id').fetchall(),
                    c.execute('SELECT count(*) FROM journals').fetchone()[0])

    def seed(self):
        add(self.pc, self.plot, 'Cement', 72500, category='Material')
        add(self.pc, self.plot, 'Mason', 36000, category='Labour')
        add(self.pc, self.plot, 'Plot registry', 399000, category='Registry', plot_acquisition=True)
        add(self.pc, self.plot, 'Cement returned', 2500, category='Material', direction='adjustment')
        add(self.pc, self.home, 'Electricity', 18450, category='Utilities')

    def test_unreviewed_categories_are_disclosed_and_entries_still_reconcile(self):
        self.seed()
        s = self.summary()
        self.assertEqual(s['register_total'], 72500 + 36000 + 399000 - 2500 + 18450)
        self.assertTrue(s['reconciles'], s)
        self.assertEqual(s['difference'], 0)
        self.assertEqual(s['entries'], 5)
        self.assertEqual(s['spending_total'], 0, 'nothing is guessed as an expense before review')
        self.assertEqual(s['unchecked_total'], s['register_total'])
        self.assertEqual({c['key'] for c in s['checks']}, {'categories', 'paid_from'})
        self.assertEqual(sum(p['entries'] for p in s['pending_categories']), 5)
        self.assertTrue(all(p['suggested_account_id'] for p in s['pending_categories']))

    def test_after_review_heads_assets_and_registers_add_up(self):
        self.seed()
        before = self.snapshot()
        self.approve_all()
        s = self.summary()
        self.assertTrue(s['reconciles'], s)
        self.assertEqual(s['pending_categories'], [])
        self.assertEqual(s['unchecked_total'], 0)
        self.assertEqual(s['asset_total'], 399000, 'plot purchase stays an asset')
        self.assertEqual(s['spending_total'], 72500 + 36000 - 2500 + 18450)
        self.assertEqual(s['spending_total'] + s['asset_total'], s['register_total'])
        pl = self.get('/api/accounting/profit-loss')
        self.assertEqual(pl['totals']['expenses'], s['spending_total'], 'matches Profit & Loss')
        spent = {r['name']: r['spent'] for r in s['registers']}
        self.assertEqual(spent, {'Synthetic plot': 72500 + 36000 + 399000 - 2500, 'Synthetic home': 18450})
        self.assertEqual([c['key'] for c in s['checks']], ['paid_from'])
        self.assertEqual(self.snapshot(), (before[0], before[1]), 'summary changes no entry and posts no journal')

    def test_bill_payment_entries_are_counted_once(self):
        add(self.pc, self.plot, 'Cement', 10000, category='Material')
        bill = self.post('/api/payables?ledger=' + self.plot, {
            'op_id': uuid4().hex, 'party': 'Synthetic Supplier', 'reference': 'INV-1',
            'description': 'Steel invoice', 'invoice_date': '2026-11-02', 'amount': 50000})
        self.post('/api/payables/settle?ledger=' + self.plot, {
            'op_id': uuid4().hex, 'bill_id': bill['bill_id'],
            'expense': {'description': 'Steel part payment', 'voucher': 'P1', 'date': '2026-11-03', 'amount': 20000}})
        s = self.summary()
        self.assertTrue(s['reconciles'], s)
        self.assertEqual(s['register_total'], 30000)
        self.assertEqual(s['bill_payments_total'], 20000)
        self.assertEqual(s['owed_to_suppliers'], 30000)
        self.assertEqual(s['open_bills'], 1)

    def test_trial_balance_can_include_register_entries_and_stays_balanced(self):
        self.seed()
        self.approve_all()
        plain = self.get('/api/accounting/trial-balance')
        self.assertEqual(plain['totals']['debit'], 0, 'journals only by default (unchanged)')
        self.assertFalse(plain['include_register'])
        full = self.get('/api/accounting/trial-balance?register=1')
        self.assertTrue(full['include_register'])
        self.assertTrue(full['balanced'], full['totals'])
        self.assertEqual(full['register_lines'], 10, 'each of 5 entries is one debit/credit pair')
        gross = 72500 + 36000 + 399000 + 18450
        self.assertEqual(full['totals']['debit'], gross + 2500)
        by_name = {r['name']: r for r in full['rows']}
        self.assertEqual(by_name['Plot Acquisition']['balance'], 399000)
        period = self.get('/api/accounting/trial-balance?register=1&from=2026-12-01')
        self.assertEqual(period['register_lines'], 0)
        self.assertTrue(period['balanced'])


if __name__ == '__main__':
    unittest.main()
