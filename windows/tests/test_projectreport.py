"""Focused project report tests.

A project is one register. The report scopes the same account-ledger rows the
P&L and balance sheet use to that register, so income, expense and advance
figures reconcile with that project's account ledger. No cash, capital, revenue
or balancing figure is inferred from expense-register totals, and an unreviewed
classification is disclosed rather than guessed as an expense.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class ProjectReport(unittest.TestCase):
    def setUp(self):
        self.pc = Env('projectreport')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {
            'name': 'Synthetic project', 'type': 'plot', 'opening': 0})[1]['id']
        self.other = self.pc.post('/api/ledgers', {
            'name': 'Other project', 'type': 'plot', 'opening': 0})[1]['id']
        self.route = '/api/accounting/project-report'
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

    def invoice(self, amount, ledger_id=None, when='2026-11-04', reference='INV-PR'):
        lid = ledger_id or self.lid
        return self.post('/api/receivables?ledger=' + lid, {
            'op_id': uuid4().hex, 'party': 'Synthetic customer',
            'reference': reference + uuid4().hex[:6], 'description': 'Customer invoice',
            'invoice_date': when, 'due_date': '2027-12-31', 'amount': amount})

    def bill(self, amount, when='2026-11-06'):
        return self.post(self.payables, {'op_id': uuid4().hex, 'party': 'Synthetic supplier',
                         'reference': 'BILL-' + uuid4().hex[:6], 'description': 'Supplier bill',
                         'invoice_date': when, 'due_date': '2026-12-06', 'amount': amount})

    def review_material(self):
        self.post('/api/accounting/mappings/review', {'op_id': uuid4().hex, 'source_kind': 'category',
                  'scope': 'plot', 'source_value': '["Material", "", false]',
                  'account_id': self.account('construction_material')['id']})

    def journal_count(self):
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            return conn.execute('SELECT count(*) FROM journals').fetchone()[0]

    # ---------------------------------------------------------------- tests
    def test_empty_project_reports_zero_with_project_identity(self):
        data = self.report(ledger=self.lid)
        self.assertEqual(data['project']['id'], self.lid)
        self.assertEqual(data['project']['name'], 'Synthetic project')
        self.assertEqual(data['project']['type'], 'plot')
        self.assertEqual(data['totals'], {'income': 0, 'expenses': 0, 'net': 0, 'advances': 0})
        self.assertEqual(data['income'], [])
        self.assertEqual(data['expenses'], [])
        self.assertEqual(data['advances'], [])

    def test_invoice_creates_project_income(self):
        self.invoice(8000)
        data = self.report(ledger=self.lid)
        self.assertEqual(data['totals']['income'], 8000)
        self.assertEqual(data['totals']['expenses'], 0)
        self.assertEqual(data['totals']['net'], 8000)
        income = next(r for r in data['income'] if r['account_id'] == self.account('income')['id'])
        self.assertEqual(income['amount'], 8000)

    def test_report_is_scoped_to_one_project(self):
        self.invoice(8000, ledger_id=self.lid)
        self.invoice(3000, ledger_id=self.other, reference='INV-OTHER')
        mine = self.report(ledger=self.lid)
        theirs = self.report(ledger=self.other)
        self.assertEqual(mine['totals']['income'], 8000)
        self.assertEqual(theirs['totals']['income'], 3000)
        self.assertEqual(mine['project']['name'], 'Synthetic project')
        self.assertEqual(theirs['project']['name'], 'Other project')

    def test_reviewed_expense_is_reported_without_cash_or_capital(self):
        self.review_material()
        add(self.pc, self.lid, 'Bricks', 1200, date='2026-11-06', voucher='V-PR', category='Material')
        data = self.report(ledger=self.lid)
        self.assertEqual(data['totals']['expenses'], 1200)
        self.assertEqual(data['totals']['income'], 0)
        self.assertEqual(data['totals']['net'], -1200)
        expense = next(r for r in data['expenses']
                       if r['account_id'] == self.account('construction_material')['id'])
        self.assertEqual(expense['amount'], 1200)

    def test_unreviewed_classification_is_disclosed_not_guessed(self):
        add(self.pc, self.lid, 'Odd item', 750, date='2026-11-07', voucher='V-ODD', category='Unmapped PR item')
        data = self.report(ledger=self.lid)
        self.assertEqual(data['totals']['expenses'], 0, 'an unreviewed item is never guessed as an expense')
        self.assertEqual(data['unclassified'], 750)
        self.assertEqual(data['unclassified_lines'], 1)

    def test_bill_is_counted_once_in_project_expenses(self):
        payload = {'op_id': uuid4().hex, 'party': 'Synthetic supplier',
                   'reference': 'BILL-' + uuid4().hex[:6], 'description': 'Supplier bill',
                   'invoice_date': '2026-11-06', 'due_date': '2026-12-06', 'amount': 5000,
                   'account_id': self.account('construction_material')['id']}
        bill = self.post(self.payables, payload)
        first = self.report(ledger=self.lid)
        again = self.report(ledger=self.lid)
        self.assertEqual(first, again, 're-reading a single bill never double counts it')
        self.assertEqual(first['totals']['expenses'], 5000)
        self.assertEqual(first['totals']['income'], 0)
        # Replaying the same operation id cannot create a second posting.
        self.assertEqual(self.post(self.payables, payload), bill)
        self.assertEqual(self.report(ledger=self.lid), first)

    def test_period_filters_select_rows_within_project(self):
        self.invoice(4000, when='2026-11-04', reference='INV-NOV')
        self.invoice(6000, when='2026-12-05', reference='INV-DEC')
        november = self.report(ledger=self.lid, **{'from': '2026-11-01', 'to': '2026-11-30'})
        december = self.report(ledger=self.lid, **{'from': '2026-12-01', 'to': '2026-12-31'})
        full = self.report(ledger=self.lid)
        self.assertEqual(november['totals']['income'], 4000)
        self.assertEqual(december['totals']['income'], 6000)
        self.assertEqual(full['totals']['income'], 10000)

    def test_each_section_reconciles_with_project_account_ledger(self):
        self.invoice(9000)
        self.review_material()
        add(self.pc, self.lid, 'Cement', 2500, date='2026-11-08', voucher='V-REC', category='Material')
        data = self.report(ledger=self.lid)
        for row in data['income'] + data['expenses']:
            scoped = self.ledger(row['account_id'], ledger_id=self.lid)['rows']
            sign = -1 if self.account_by_normal(row['account_id']) == 'credit' else 1
            expected = sum((r['debit'] - r['credit']) * sign for r in scoped)
            self.assertEqual(row['amount'], expected, row['code'])

    def account_by_normal(self, account_id):
        return next(a['normal_balance'] for a in self.pc.get('/api/accounting/state')[1]['accounts']
                    if a['id'] == account_id)

    def test_advances_are_reported_from_reviewed_advances_account(self):
        cash = self.account('cash')
        party = self.post('/api/accounting/parties', {'op_id': uuid4().hex, 'name': 'Advance Contractor',
                           'kind': 'supplier', 'contact': 'C'})
        expense = add(self.pc, self.lid, 'Contractor advance', 300, date='2026-11-12',
                      voucher='V-ADV', category='Labour')
        self.post('/api/accounting/advances', {'op_id': uuid4().hex, 'expense_id': expense,
                  'party_id': party['id'], 'payment_account_id': cash['id']})
        data = self.report(ledger=self.lid)
        advance = next(r for r in data['advances']
                       if r['account_id'] == self.account('contractor_advances')['id'])
        self.assertEqual(advance['amount'], 300)

    def test_read_only_deterministic_and_validates_inputs(self):
        self.invoice(1000)
        before = self.journal_count()
        first = self.report(ledger=self.lid)
        self.assertEqual(self.journal_count(), before, 'the report posts no journal')
        self.assertEqual(self.report(ledger=self.lid), first, 'deterministic')
        code, _, _ = self.pc.get(self.route + '?ledger=missing-register')
        self.assertEqual(code, 400)
        code, _, _ = self.pc.get(self.route)
        self.assertEqual(code, 400)
        code, _, _ = self.pc.get(self.route + '?ledger=' + self.lid + '&from=2026-15-99')
        self.assertEqual(code, 400)
        code, _, _ = self.pc.get(self.route + '?ledger=' + self.lid +
                                 '&from=2026-12-01&to=2026-11-01')
        self.assertEqual(code, 400)

    def test_head_budgets_show_actuals_excluding_acquisition_and_unreviewed_with_period(self):
        material = self.account('construction_material')['id']
        self.review_material()
        add(self.pc, self.lid, 'Nov cement', 90000, date='2026-11-06', voucher='V-HB1', category='Material')
        add(self.pc, self.lid, 'Dec cement', 20000, date='2026-12-06', voucher='V-HB2', category='Material')
        add(self.pc, self.lid, 'Registry', 399000, date='2026-11-07', voucher='V-HB3', category='Registry', plot_acquisition=True)
        add(self.pc, self.lid, 'Mystery', 5000, date='2026-11-08', voucher='V-HB4', category='Unmapped PR HB')
        st, _, _ = self.pc.put('/api/plot-budget?ledger=' + self.lid,
                               {'scope': 'head', 'head_budgets': {material: 100000}})
        self.assertEqual(st, 200)
        data = self.report(ledger=self.lid, **{'from': '2026-11-01', 'to': '2026-11-30'})
        hb = data.get('head_budgets') or {}
        item = next(i for i in hb.get('items', []) if i['account_id'] == material)
        self.assertEqual(item['budget'], 100000)
        self.assertEqual(item['spent'], 90000, 'asset/unreviewed excluded and period filtered')
        self.assertEqual(item['left'], 10000)
        self.assertTrue(item['near'])
        self.assertEqual(hb.get('from'), '2026-11-01')
        self.assertEqual(hb.get('to'), '2026-11-30')
        full = self.report(ledger=self.lid)
        full_item = next(i for i in (full.get('head_budgets') or {}).get('items', []) if i['account_id'] == material)
        self.assertEqual(full_item['spent'], 110000)
        self.assertTrue(full_item['over'])
        self.assertEqual(full_item['left'], -10000)


if __name__ == '__main__':
    unittest.main()
