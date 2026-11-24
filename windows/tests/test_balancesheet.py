"""Focused balance sheet tests.

The balance sheet is a read-only, point-in-time snapshot from the same account
ledger source the P&L uses. It derives no plug, cash, capital or balancing
figure from expense-register totals: the accounting equation holds only because
every posted journal and every derived reviewed row balances. Retained earnings
are cumulative reviewed income less expenses and tie to the P&L net; every
account balance ties to its own account ledger.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class BalanceSheet(unittest.TestCase):
    def setUp(self):
        self.pc = Env('balancesheet')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {
            'name': 'Synthetic balance sheet', 'type': 'plot', 'opening': 0})[1]['id']
        self.route = '/api/accounting/balance-sheet'
        self.invoices = '/api/receivables?ledger=' + self.lid
        self.payables = '/api/payables?ledger=' + self.lid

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

    def invoice(self, amount, when='2026-11-04', reference='INV-BS'):
        return self.post(self.invoices, {'op_id': uuid4().hex, 'party': 'Synthetic customer',
                         'reference': reference + uuid4().hex[:6], 'description': 'Customer invoice',
                         'invoice_date': when, 'due_date': '2027-12-31', 'amount': amount})

    def bill(self, amount, when='2026-11-06'):
        return self.post(self.payables, {'op_id': uuid4().hex, 'party': 'Synthetic supplier',
                         'reference': 'BILL-' + uuid4().hex[:6], 'description': 'Supplier bill',
                         'invoice_date': when, 'due_date': '2026-12-06', 'amount': amount})

    def opening_cash(self, amount, when='2024-01-01'):
        return self.post('/api/accounting/opening-balances', {'op_id': uuid4().hex,
                         'account_id': self.account('cash')['id'], 'effective_date': when,
                         'side': 'debit', 'amount': amount, 'note': 'Confirmed opening cash'})

    def review_material(self):
        self.post('/api/accounting/mappings/review', {'op_id': uuid4().hex, 'source_kind': 'category',
                  'scope': 'plot', 'source_value': '["Material", "", false]',
                  'account_id': self.account('construction_material')['id']})

    def journal_count(self):
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            return conn.execute('SELECT count(*) FROM journals').fetchone()[0]

    # ---------------------------------------------------------------- tests
    def test_empty_books_are_balanced_at_zero(self):
        data = self.report()
        self.assertTrue(data['balanced'])
        self.assertEqual(data['totals']['difference'], 0)
        self.assertEqual(data['totals']['assets'], 0)
        self.assertEqual(data['totals']['liabilities'], 0)
        self.assertEqual(data['totals']['retained_earnings'], 0)
        self.assertEqual(data['assets'], [])
        self.assertEqual(data['liabilities'], [])
        self.assertEqual(data['equity'], [])

    def test_invoice_creates_receivable_asset_and_retained_earnings(self):
        self.invoice(8000)
        data = self.report(as_of='2026-11-30')
        self.assertTrue(data['balanced'])
        self.assertEqual(data['totals']['difference'], 0)
        self.assertEqual(data['income'], 8000)
        self.assertEqual(data['totals']['retained_earnings'], 8000)
        receivable = next(r for r in data['assets'] if r['account_id'] == self.account('receivables')['id'])
        self.assertEqual(receivable['balance'], 8000)
        self.assertEqual(data['totals']['assets'], data['totals']['liabilities_and_equity'])

    def test_bill_creates_asset_and_equal_liability(self):
        self.bill(5000)
        data = self.report(as_of='2026-11-30')
        self.assertTrue(data['balanced'])
        self.assertEqual(data['totals']['liabilities'], 5000)
        payable = next(r for r in data['liabilities']
                       if r['account_id'] == self.account('trade_payables')['id'])
        self.assertEqual(payable['balance'], 5000)
        wip = next(r for r in data['assets'] if r['account_id'] == self.account('construction_wip')['id'])
        self.assertEqual(wip['balance'], 5000)
        self.assertEqual(data['totals']['retained_earnings'], 0, 'a bill is not income or expense')

    def test_opening_balance_counterpart_is_disclosed(self):
        self.opening_cash(50000)
        data = self.report(as_of='2026-11-30')
        self.assertTrue(data['balanced'])
        cash = next(r for r in data['assets'] if r['account_id'] == self.account('cash')['id'])
        self.assertEqual(cash['balance'], 50000)
        # The reviewed opening counterpart is opening equity, not a negative asset.
        offset_id = self.account('opening_balance_offset')['id']
        self.assertFalse(any(r['account_id'] == offset_id for r in data['assets']))
        offset = next(r for r in data['equity'] if r['account_id'] == offset_id)
        self.assertEqual((offset['name'], offset['balance']), ('Opening Balance Equity', 50000))
        self.assertTrue(offset['review'])
        self.assertEqual(data['totals']['assets'], 50000)
        self.assertEqual(data['totals']['contributed_equity'], 50000)
        self.assertEqual(data['review']['opening_balance_offset'], -50000)

    def test_reviewed_expense_reduces_retained_earnings_without_cash_or_capital(self):
        self.review_material()
        add(self.pc, self.lid, 'Bricks', 1200, date='2026-11-06', voucher='V-BS', category='Material')
        data = self.report(as_of='2026-11-30')
        self.assertTrue(data['balanced'])
        self.assertEqual(data['expenses'], 1200)
        self.assertEqual(data['totals']['retained_earnings'], -1200)
        material = next(r for r in data['assets'] + [] if r['account_id'] == self.account('construction_material')['id']) \
            if any(r['account_id'] == self.account('construction_material')['id'] for r in data['assets']) else None
        # construction_material is an expense account, not an asset.
        self.assertIsNone(material)
        expense = next(r for r in self.pc.get('/api/accounting/profit-loss')[1]['expenses']
                       if r['account_id'] == self.account('construction_material')['id'])
        self.assertEqual(expense['amount'], 1200)
        self.assertEqual(data['totals']['assets'], -1200, 'the unresolved-source counterpart carries the reduction')
        self.assertEqual(data['totals']['assets'], data['totals']['liabilities_and_equity'])

    def test_unreviewed_classification_is_disclosed_not_guessed(self):
        add(self.pc, self.lid, 'Odd item', 750, date='2026-11-07', voucher='V-ODD', category='Unmapped BS item')
        data = self.report(as_of='2026-11-30')
        self.assertTrue(data['balanced'])
        self.assertEqual(data['expenses'], 0, 'an unreviewed item is never guessed as an expense')
        self.assertEqual(data['totals']['retained_earnings'], 0)
        self.assertEqual(data['review']['unresolved_classification'], 750)
        self.assertEqual(data['review']['unresolved_source'], -750)

    def test_retained_earnings_tie_to_profit_and_loss(self):
        self.invoice(9000)['invoice_id']
        self.review_material()
        add(self.pc, self.lid, 'Cement', 2500, date='2026-11-08', voucher='V-TIE', category='Material')
        bs = self.report(as_of='2026-12-31')
        pl = self.pc.get('/api/accounting/profit-loss')[1]
        self.assertEqual(bs['totals']['retained_earnings'], pl['totals']['net'])
        self.assertEqual(bs['income'], pl['totals']['revenue'])
        self.assertEqual(bs['expenses'], pl['totals']['expenses'])

    def test_as_of_date_is_cumulative_and_point_in_time(self):
        self.invoice(4000, when='2026-11-04')
        self.invoice(6000, when='2026-12-05', reference='INV-DEC')
        november = self.report(as_of='2026-11-30')
        self.assertEqual(november['income'], 4000)
        december = self.report(as_of='2026-12-31')
        self.assertEqual(december['income'], 10000)
        self.assertTrue(november['balanced'] and december['balanced'])

    def test_each_account_balance_reconciles_with_its_ledger(self):
        self.invoice(7000)
        self.bill(3000)
        self.review_material()
        add(self.pc, self.lid, 'Timber', 1000, date='2026-11-09', voucher='V-REC-BS', category='Material')
        data = self.report(as_of='2026-12-31')
        for row in data['assets'] + data['liabilities'] + data['equity']:
            ledger = self.ledger(row['account_id'], **{'to': '2026-12-31'})
            sign = -1 if row['normal_balance'] == 'credit' else 1
            expected = sum((r['debit'] - r['credit']) * sign for r in ledger['rows'])
            if row['normal_balance'] == 'debit' and row['account_type'] == 'equity':
                expected = -expected
            self.assertEqual(row['balance'], expected, row['code'])

    def test_report_is_read_only_and_validates_dates(self):
        self.invoice(1000)
        before = self.journal_count()
        first = self.report(as_of='2026-11-30')
        self.assertEqual(self.journal_count(), before, 'the report posts no journal')
        self.assertEqual(self.report(as_of='2026-11-30'), first, 'deterministic')
        code, _, _ = self.pc.get(self.route + '?as_of=2026-15-99')
        self.assertEqual(code, 400)
        code, _, _ = self.pc.get(self.route + '?as_of=not-a-date')
        self.assertEqual(code, 400)


if __name__ == '__main__':
    unittest.main()
