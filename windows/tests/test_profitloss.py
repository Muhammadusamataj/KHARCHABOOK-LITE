"""Focused profit and loss tests.

Revenue is recognised only from posted income journals (invoices, less credit
notes). Expenses are the reviewed classification of registered expenses plus
posted bill journals. No revenue, cash, capital or balancing figure is inferred
from expense-register totals; ambiguous classifications are disclosed, not
guessed. Every P&L figure comes from the same row source as the account ledger,
so the two reconcile line for line.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class ProfitAndLoss(unittest.TestCase):
    def setUp(self):
        self.pc = Env('profitloss')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {
            'name': 'Synthetic profit and loss', 'type': 'plot', 'opening': 0})[1]['id']
        self.route = '/api/accounting/profit-loss'
        self.invoices = '/api/receivables?ledger=' + self.lid
        self.credits = '/api/credits?ledger=' + self.lid

    def post(self, route, data):
        code, result, _ = self.pc.post(route, data)
        self.assertEqual(code, 200, result)
        return result

    def report(self, **query):
        suffix = '?' + '&'.join(f'{k}={v}' for k, v in query.items()) if query else ''
        code, result, _ = self.pc.get(self.route + suffix)
        self.assertEqual(code, 200, result)
        return result

    def account(self, key):
        return next(row for row in self.pc.get('/api/accounting/state')[1]['accounts']
                    if row['system_key'] == key)

    def ledger(self, account_id, **query):
        suffix = '&' + '&'.join(f'{k}={v}' for k, v in query.items()) if query else ''
        return self.pc.get('/api/accounting/ledger?account_id=' + account_id + suffix)[1]

    def invoice(self, amount, when='2026-11-04', reference='INV-PL'):
        return self.post(self.invoices, {'op_id': uuid4().hex, 'party': 'Synthetic customer',
                         'reference': reference + uuid4().hex[:6], 'description': 'Customer invoice',
                         'invoice_date': when, 'due_date': '2026-12-04', 'amount': amount})

    def credit(self, invoice_id, amount):
        allocated = self.pc.get(self.invoices)[1]['items']
        row = next(r for r in allocated if r['id'] == invoice_id)
        self.post(self.credits, {'op_id': uuid4().hex, 'party': 'Synthetic customer',
                  'reference': 'CN-' + uuid4().hex[:6], 'description': 'Price adjustment',
                  'credit_date': '2026-11-10', 'amount': amount,
                  'allocations': [{'invoice_id': invoice_id, 'amount': amount}]})

    def review_material(self):
        # The canonical category key is a JSON triple [category, subcategory,
        # plot_acquisition]; review_mapping upserts it directly.
        self.post('/api/accounting/mappings/review', {'op_id': uuid4().hex, 'source_kind': 'category',
                  'scope': 'plot', 'source_value': '["Material", "", false]',
                  'account_id': self.account('construction_material')['id']})

    def journal_count(self):
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            return conn.execute('SELECT count(*) FROM journals').fetchone()[0]

    # ---------------------------------------------------------------- tests
    def test_revenue_from_invoices_less_credit_notes(self):
        inv = self.invoice(8000)['invoice_id']
        data = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertEqual(data['totals']['revenue'], 8000)
        self.assertEqual(data['totals']['expenses'], 0)
        self.assertEqual(data['totals']['net'], 8000)
        self.assertEqual(len(data['revenue']), 1)
        self.assertEqual(data['revenue'][0]['account_id'], self.account('income')['id'])

        self.credit(inv, 2000)
        data = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertEqual(data['totals']['revenue'], 6000, 'a credit debits income and reduces revenue')
        self.assertEqual(data['totals']['net'], 6000)
        self.assertEqual(data['totals']['expenses'], 0)

    def test_expense_from_reviewed_category_classification(self):
        self.review_material()
        add(self.pc, self.lid, 'Bricks', 1200, date='2026-11-06', voucher='V-PL', category='Material')
        data = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertEqual(data['totals']['revenue'], 0)
        self.assertEqual(data['totals']['expenses'], 1200)
        self.assertEqual(data['totals']['net'], -1200)
        self.assertEqual(data['revenue'], [])
        self.assertEqual(len(data['expenses']), 1)
        self.assertEqual(data['expenses'][0]['account_id'], self.account('construction_material')['id'])

    def test_unreviewed_classification_is_disclosed_not_guessed(self):
        add(self.pc, self.lid, 'Odd item', 750, date='2026-11-07', voucher='V-ODD', category='Unmapped P&L item')
        data = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertEqual(data['totals']['expenses'], 0, 'an unreviewed item is not guessed as an expense')
        self.assertEqual(data['totals']['revenue'], 0)
        self.assertEqual(data['totals']['net'], 0)
        self.assertEqual(data['unclassified'], 750, 'the ambiguous amount is disclosed')
        self.assertEqual(data['unclassified_lines'], 1)
        self.assertEqual(len([r for r in data['expenses'] if r['account_id'] == self.account('unresolved_classification')['id']]), 0)

    def test_no_cash_capital_or_balancing_figure_from_expenses(self):
        self.review_material()
        add(self.pc, self.lid, 'Cement', 900, date='2026-11-08', voucher='V-CASH', category='Material')
        data = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertEqual(data['totals'], {'revenue': 0, 'expenses': 900, 'net': -900})
        for row in data['revenue'] + data['expenses']:
            self.assertIn(row['account_id'], [self.account('construction_material')['id']])
        self.assertEqual(self.ledger(self.account('cash')['id'])['rows'], [], 'no cash line inferred')
        self.assertEqual(self.ledger(self.account('owner_capital')['id'])['rows'], [], 'no capital line inferred')
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            kinds = {row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')}
            self.assertNotIn('expense', kinds)
            self.assertEqual(conn.execute('SELECT count(*) FROM expenses').fetchone()[0], 1)

    def test_period_filter_and_invalid_ranges(self):
        inv = self.invoice(5000, when='2026-11-04')['invoice_id']
        self.review_material()
        add(self.pc, self.lid, 'December bricks', 400, date='2026-12-05', voucher='V-DEC', category='Material')

        november = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertEqual(november['totals'], {'revenue': 5000, 'expenses': 0, 'net': 5000})
        december = self.report(**{'from': '2026-12-01', 'to': '2026-12-31'})
        self.assertEqual(december['totals'], {'revenue': 0, 'expenses': 400, 'net': -400})
        full = self.report()
        self.assertEqual(full['totals'], {'revenue': 5000, 'expenses': 400, 'net': 4600})

        code, _, _ = self.pc.get(self.route + '?from=2026-11-30&to=2026-11-01')
        self.assertEqual(code, 400)
        code, _, _ = self.pc.get(self.route + '?from=2026-15-99')
        self.assertEqual(code, 400)

    def test_reconciles_with_each_account_ledger_and_is_read_only(self):
        self.invoice(7000)['invoice_id']
        self.review_material()
        add(self.pc, self.lid, 'Timber', 1500, date='2026-11-09', voucher='V-REC', category='Material')

        before = self.journal_count()
        data = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertEqual(self.journal_count(), before, 'the report posts no journal')
        self.assertEqual(self.report(**{'from': '2026-11-01', 'to': '2026-11-30'}), data, 'deterministic')

        for row in data['revenue'] + data['expenses']:
            ledger = self.ledger(row['account_id'], **{'from': '2026-11-01', 'to': '2026-11-30'})
            account = self.account('income') if row['account_id'] == self.account('income')['id'] else None
            if account:
                self.assertEqual(sum(item['credit'] - item['debit'] for item in ledger['rows']), row['amount'])
            else:
                self.assertEqual(sum(item['debit'] - item['credit'] for item in ledger['rows']), row['amount'])
            self.assertEqual(len(ledger['rows']), row['lines'], 'P&L and ledger reconcile line for line')


if __name__ == '__main__':
    unittest.main()
