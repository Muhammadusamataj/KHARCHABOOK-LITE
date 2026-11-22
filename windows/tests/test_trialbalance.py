"""Focused trial balance tests.

The trial balance sums debit and credit by account for a period from the
balanced journal source only. It never reads expense-register totals, never
infers a cash, revenue, capital or balancing entry, and never posts or changes
a journal. Every account total must reconcile with the journal lines that feed
its account ledger.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class TrialBalance(unittest.TestCase):
    def setUp(self):
        self.pc = Env('trialbalance')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {
            'name': 'Synthetic trial balance', 'type': 'plot', 'opening': 0})[1]['id']
        self.route = '/api/accounting/trial-balance'

    # ---------------------------------------------------------------- helpers
    def post(self, route, data):
        code, result, _ = self.pc.post(route, data)
        self.assertEqual(code, 200, result)
        return result

    def report(self, **query):
        suffix = '?' + '&'.join(f'{k}={v}' for k, v in query.items()) if query else ''
        code, result, _ = self.pc.get(self.route + suffix)
        self.assertEqual(code, 200, result)
        return result

    def gl_account(self, name, code):
        return self.post('/api/accounting/accounts', {'op_id': uuid4().hex, 'name': name,
                         'account_type': 'asset', 'code': code, 'grouping': 0})['id']

    def bank_pair(self):
        accounts = '/api/cashbank/accounts?ledger=' + self.lid
        source = self.post(accounts, {'reference': 'BANK-A', 'name': 'Bank A', 'account_type': 'bank',
                                      'account_id': self.gl_account('Bank A GL', '1190')})
        target = self.post(accounts, {'reference': 'BANK-B', 'name': 'Bank B', 'account_type': 'bank',
                                      'account_id': self.gl_account('Bank B GL', '1191')})
        return source, target

    def transfer(self, source, target, amount=2500, when='2026-11-15'):
        return self.post('/api/cashbank/transfers?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'from_account_id': source['id'], 'to_account_id': target['id'],
            'amount': amount, 'transfer_date': when, 'reference': 'TR-' + uuid4().hex[:6],
            'description': 'Move between reviewed accounts'})

    def bill(self, amount=1000, when='2026-11-10'):
        return self.post('/api/payables?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'party': 'Trial Suppliers', 'reference': 'INV-' + uuid4().hex[:6],
            'description': 'Material invoice', 'invoice_date': when, 'amount': amount})

    def expected_by_account(self, from_date=None, to_date=None):
        """Independently sum the journal source for the same period."""
        sql = ('SELECT l.account_id, sum(l.debit) debit, sum(l.credit) credit, count(*) lines '
               'FROM journal_lines l JOIN journals j ON j.id=l.journal_id WHERE 1=1')
        params = []
        if from_date:
            sql += ' AND j.source_date>=?'
            params.append(from_date)
        if to_date:
            sql += ' AND j.source_date<=?'
            params.append(to_date)
        sql += ' GROUP BY l.account_id'
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            return {row['account_id']: (row['debit'], row['credit'], row['lines'])
                    for row in conn.execute(sql, params)}

    def journal_count(self):
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            return conn.execute('SELECT count(*) FROM journals').fetchone()[0]

    # ---------------------------------------------------------------- tests
    def test_totals_balance_and_match_the_journal_source(self):
        source, target = self.bank_pair()
        self.transfer(source, target, 2500)
        self.bill(1000)

        data = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertTrue(data['balanced'])
        self.assertEqual(data['totals']['debit'], data['totals']['credit'])
        self.assertEqual(data['totals']['difference'], 0)
        self.assertEqual(data['totals']['debit'], 3500, 'one 2500 transfer plus one 1000 bill')
        self.assertEqual(data['postings'], self.journal_count())

        expected = self.expected_by_account('2026-11-01', '2026-11-30')
        self.assertEqual(set(expected), {row['account_id'] for row in data['rows']})
        for row in data['rows']:
            debit, credit, lines = expected[row['account_id']]
            self.assertEqual((row['debit'], row['credit'], row['lines']), (debit, credit, lines))

    def test_no_cash_revenue_or_balancing_entry_is_inferred_from_expenses(self):
        add(self.pc, self.lid, 'Bricks', 900, date='2026-11-12', voucher='V-EXP', category='Material')
        data = self.report()
        self.assertTrue(data['balanced'])
        self.assertEqual(data['totals'], {'debit': 0, 'credit': 0, 'difference': 0})
        self.assertEqual(data['rows'], [], 'an unposted register expense is not a journal')
        self.assertEqual(data['postings'], 0, 'no journal was posted for the expense')

        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertNotIn('expense', kinds)
            self.assertEqual(conn.execute('SELECT count(*) FROM expenses').fetchone()[0], 1)

    def test_period_filter_and_invalid_ranges(self):
        source, target = self.bank_pair()
        self.transfer(source, target, 2500, when='2026-11-15')
        self.transfer(source, target, 700, when='2026-10-05')

        november = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertEqual(november['totals']['debit'], 2500)
        october = self.report(**{'from': '2026-10-01', 'to': '2026-10-31'})
        self.assertEqual(october['totals']['debit'], 700)
        full = self.report()
        self.assertEqual(full['totals']['debit'], 3200)

        code, _, _ = self.pc.get(self.route + '?from=2026-11-30&to=2026-11-01')
        self.assertEqual(code, 400, 'from after to is rejected')
        code, _, _ = self.pc.get(self.route + '?from=2026-15-99')
        self.assertEqual(code, 400, 'a bad date is rejected')

    def test_each_account_reconciles_with_its_account_ledger(self):
        source, target = self.bank_pair()
        self.transfer(source, target, 2500)
        self.bill(1000)

        data = self.report(**{'from': '2026-11-01', 'to': '2026-11-30'})
        for row in data['rows']:
            ledger = self.pc.get('/api/accounting/ledger?account_id=' + row['account_id']
                                 + '&from=2026-11-01&to=2026-11-30')[1]
            posted = [item for item in ledger['rows'] if item['posted']]
            self.assertEqual(sum(item['debit'] for item in posted), row['debit'])
            self.assertEqual(sum(item['credit'] for item in posted), row['credit'])
            self.assertEqual(len(posted), row['lines'],
                             'the ledger journal rows and the trial balance agree line for line')

    def test_reversal_compensates_and_read_only_report_never_posts(self):
        source, target = self.bank_pair()
        transfer = self.transfer(source, target, 2500)
        before = self.journal_count()
        first = self.report()
        self.assertEqual(self.journal_count(), before, 'a report posts no journal')
        self.assertEqual(self.report(), first, 'a report is deterministic')

        self.post('/api/cashbank/transfers/reverse?ledger=' + self.lid,
                  {'op_id': uuid4().hex, 'transfer_id': transfer['transfer_id']})
        after = self.report()
        self.assertTrue(after['balanced'])
        self.assertEqual(after['totals']['debit'], after['totals']['credit'])
        self.assertEqual(after['postings'], before + 1, 'the compensating reversal is counted once')
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertIn('cash_bank_transfer_reversal', kinds)


if __name__ == '__main__':
    unittest.main()
