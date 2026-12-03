"""Regressions for deep-audit C7/C8/C14/L6: periods, credit customers, half-up rupees."""
import unittest
from uuid import uuid4

from test_backend import Env, add

op = lambda: uuid4().hex


class PeriodAndCredit(unittest.TestCase):
    def setUp(self):
        self.env = Env('period-credit')
        self.addCleanup(self.env.close)

    def ok(self, method, route, body=None):
        fn = getattr(self.env, method)
        status, result, _ = fn(route, body) if body is not None else fn(route)
        self.assertIn(status, (200, 201), (route, result))
        return result

    def pl(self, start, end):
        totals = self.ok('get', f'/api/accounting/profit-loss?from={start}&to={end}')['totals']
        return totals['revenue'], totals['expenses']

    def account(self, key):
        return next(a for a in self.ok('get', '/api/accounting/state')['accounts']
                    if a['system_key'] == key)['id']

    def test_bill_date_edit_moves_cost_to_new_period(self):
        lid = self.ok('post', '/api/ledgers', {'name': 'Audit bill period', 'type': 'general'})['id']
        self.ok('post', '/api/accounting/paid-from/default',
                {'ledger_id': lid, 'account_id': self.account('cash_in_hand')})
        bill = self.ok('post', f'/api/payables?ledger={lid}',
                       {'op_id': op(), 'party': 'Plumber', 'description': 'Repair',
                        'invoice_date': '2026-10-10', 'amount': 600})['bill_id']
        current = self.ok('get', f'/api/payables?ledger={lid}')['items'][0]
        self.ok('post', f'/api/payables/edit?ledger={lid}',
                {'op_id': op(), 'bill_id': bill, 'revision': current['revision'],
                 'party': 'Plumber', 'description': 'Repair', 'invoice_date': '2026-11-10', 'amount': 600})
        self.assertEqual(self.pl('2026-10-01', '2026-10-31')[1], 0)
        self.assertEqual(self.pl('2026-11-01', '2026-11-30')[1], 600)

    def test_invoice_date_edit_moves_revenue_to_new_period(self):
        lid = self.ok('post', '/api/ledgers', {'name': 'Audit invoice period', 'type': 'plot'})['id']
        invoice = self.ok('post', f'/api/receivables?ledger={lid}',
                          {'op_id': op(), 'party': 'Buyer', 'description': 'Flat',
                           'invoice_date': '2026-10-15', 'amount': 1000})['invoice_id']
        current = self.ok('get', f'/api/receivables?ledger={lid}')['items'][0]
        self.ok('post', f'/api/receivables/edit?ledger={lid}',
                {'op_id': op(), 'invoice_id': invoice, 'revision': current['revision'],
                 'party': 'Buyer', 'description': 'Flat', 'invoice_date': '2026-11-15', 'amount': 1000})
        self.assertEqual(self.pl('2026-10-01', '2026-10-31')[0], 0)
        self.assertEqual(self.pl('2026-11-01', '2026-11-30')[0], 1000)

    def test_unlink_uses_payment_date(self):
        lid = self.ok('post', '/api/ledgers', {'name': 'Audit unlink date', 'type': 'plot'})['id']
        cash = self.account('cash_in_hand')
        self.ok('post', '/api/accounting/paid-from/default', {'ledger_id': lid, 'account_id': cash})
        bill = self.ok('post', f'/api/payables?ledger={lid}',
                       {'op_id': op(), 'party': 'Sand Co', 'description': 'Sand',
                        'invoice_date': '2026-09-01', 'amount': 800})['bill_id']
        payment = self.ok('post', f'/api/payables/settle?ledger={lid}',
                          {'op_id': op(), 'bill_id': bill, 'payment_account_id': cash,
                           'expense': {'date': '2026-09-05', 'description': 'Paid Sand Co', 'amount': 800}})
        self.ok('post', f'/api/payables/unlink?ledger={lid}',
                {'op_id': op(), 'bill_id': bill, 'settlement_id': payment['settlement_id'],
                 'reason': 'linked to wrong bill'})
        journals = self.ok('get', '/api/accounting/journals?kind=settlement_unlink')['journals']
        self.assertEqual(journals[0]['date'], '2026-09-05')
        sheet = self.ok('get', '/api/accounting/balance-sheet?as_of=2026-09-30')
        balance = next((a['balance'] for a in sheet['assets'] if a['account_id'] == cash), 0)
        self.assertEqual(balance, -800)

    def test_credit_note_must_match_invoice_customer(self):
        lid = self.ok('post', '/api/ledgers', {'name': 'Audit credit party', 'type': 'plot'})['id']
        invoice = self.ok('post', f'/api/receivables?ledger={lid}',
                          {'op_id': op(), 'party': 'Customer A', 'description': 'Unit 1',
                           'invoice_date': '2026-11-01', 'amount': 5000})['invoice_id']
        wrong = dict(op_id=op(), party='Customer B', description='discount',
                     credit_date='2026-11-02', amount=2000,
                     allocations=[{'invoice_id': invoice, 'amount': 2000}])
        status, result, _ = self.env.post(f'/api/credits?ledger={lid}', wrong)
        self.assertEqual(status, 400, result)
        right = {**wrong, 'op_id': op(), 'party': 'Customer A'}
        self.ok('post', f'/api/credits?ledger={lid}', right)

    def test_expense_amounts_round_half_up(self):
        lid = self.ok('post', '/api/ledgers', {'name': 'Audit rounding', 'type': 'general'})['id']
        for value, expected in ((2.5, 3), (3.5, 4), (100.5, 101), (101.5, 102)):
            eid = add(self.env, lid, f'amount {value}', value)
            item = next(r for r in self.ok('get', f'/api/ledger/{lid}')['items'] if r['id'] == eid)
            self.assertEqual(item['amount'], expected)

    def test_imported_amounts_and_register_opening_round_half_up(self):
        import importer
        rows = [['Date', 'Description', 'Amount'], ['2026-11-01', 'Sand', 2.5], ['2026-11-02', 'Bricks', 100.5]]
        items, _ = importer.parse(rows, 0, {'date': 0, 'description': 1, 'amount': 2}, scope='general')
        self.assertEqual([row['amount'] for row in items], [3, 101])
        lid = self.ok('post', '/api/ledgers', {'name': 'Audit opening rounding', 'type': 'plot', 'opening': 2.5})['id']
        self.assertEqual(self.ok('get', f'/api/ledger/{lid}')['ledger']['opening'], 3)


if __name__ == '__main__':
    unittest.main()
