"""Regressions for the nine accounting findings proven on installed 2.7.26.

Every assertion uses the real backend over HTTP on disposable data.
"""
import unittest
from uuid import uuid4

from test_backend import Env


class DeepAuditFixes(unittest.TestCase):
    def setUp(self):
        self.pc = Env('deepaudit')
        self.addCleanup(self.pc.close)

    def op(self):
        return uuid4().hex

    def req(self, method, path, data=None):
        return self.pc.req(method, path, data)

    def ok(self, method, path, data=None):
        code, result, _ = self.req(method, path, data)
        self.assertIn(code, (200, 201), (method, path, data, code, result))
        return result

    def bad(self, method, path, data=None):
        code, result, _ = self.req(method, path, data)
        self.assertEqual(code, 400, (method, path, code, result))
        return result

    def key(self, name):
        state = self.ok('GET', '/api/accounting/state')
        return next(a['id'] for a in state['accounts'] if a['system_key'] == name)

    def ledger(self, name, typ='plot'):
        return self.ok('POST', '/api/ledgers', {'name': name, 'type': typ, 'opening': 0})['id']

    def expense(self, lid, desc, amount, **kw):
        return self.ok('POST', '/api/expenses', {'ledger_id': lid, 'date': '2026-11-01',
                                                 'description': desc, 'amount': amount, **kw})['id']

    def balances(self):
        return self.ok('GET', '/api/accounting/ledger')['balances']

    def test_01_generic_reversal_then_archive_does_not_reverse_twice(self):
        lid = self.ledger('Reversal plot')
        ap, ar = self.key('trade_payables'), self.key('receivables')
        bill = self.ok('POST', f'/api/payables?ledger={lid}', {
            'op_id': self.op(), 'party': 'Steel Co', 'description': 'Rods',
            'invoice_date': '2026-11-01', 'amount': 1000})['bill_id']
        journal = next(j for j in self.ok('GET', '/api/accounting/journals?kind=bill')['journals']
                       if j['source_id'] == bill)
        self.ok('POST', '/api/accounting/journals/reverse', {
            'op_id': self.op(), 'journal_id': journal['id'], 'reason': 'test'})
        self.assertEqual(self.balances().get(ap, 0), 0)
        self.ok('POST', f'/api/payables/archive?ledger={lid}', {
            'op_id': self.op(), 'bill_id': bill, 'confirmed': True})
        self.assertEqual(self.balances().get(ap, 0), 0, 'archive must not reverse an already reversed bill')
        self.assertEqual(self.ok('GET', f'/api/payables/aging?ledger={lid}')['grand_total'], 0)
        correction = self.ok('GET', '/api/accounting/journals?kind=bill_correction')['journals']
        if correction:
            self.bad('POST', '/api/accounting/journals/reverse', {
                'op_id': self.op(), 'journal_id': correction[-1]['id'], 'reason': 'again'})
        invoice = self.ok('POST', f'/api/receivables?ledger={lid}', {
            'op_id': self.op(), 'party': 'Buyer', 'description': 'Flat',
            'invoice_date': '2026-11-01', 'amount': 500})['invoice_id']
        j = next(j for j in self.ok('GET', '/api/accounting/journals?kind=invoice')['journals']
                 if j['source_id'] == invoice)
        self.ok('POST', '/api/accounting/journals/reverse', {
            'op_id': self.op(), 'journal_id': j['id'], 'reason': 'test'})
        self.ok('POST', f'/api/receivables/archive?ledger={lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'confirmed': True})
        self.assertEqual(self.balances().get(ar, 0), 0)

    def test_02_one_payment_cannot_be_advance_and_settlement(self):
        lid = self.ledger('Double cash plot')
        cash = self.key('cash_in_hand')
        self.ok('POST', '/api/accounting/paid-from/default', {'ledger_id': lid, 'account_id': cash})
        pay = self.expense(lid, 'Paid contractor', 1000)
        self.ok('POST', '/api/accounting/advances', {
            'op_id': self.op(), 'expense_id': pay, 'payment_account_id': cash})
        bill = self.ok('POST', f'/api/payables?ledger={lid}', {
            'op_id': self.op(), 'party': 'Ramesh', 'description': 'Labour',
            'invoice_date': '2026-11-01', 'amount': 1000})['bill_id']
        self.bad('POST', f'/api/payables/settle?ledger={lid}', {
            'op_id': self.op(), 'bill_id': bill, 'expense_id': pay, 'payment_account_id': cash})
        self.assertEqual(self.balances().get(cash, 0), -1000, 'one money movement only')
        pay2 = self.expense(lid, 'Other payment', 400, date='2026-11-02')
        bill2 = self.ok('POST', f'/api/payables?ledger={lid}', {
            'op_id': self.op(), 'party': 'Suresh', 'description': 'Bill',
            'invoice_date': '2026-11-02', 'amount': 400})['bill_id']
        self.ok('POST', f'/api/payables/settle?ledger={lid}', {
            'op_id': self.op(), 'bill_id': bill2, 'expense_id': pay2, 'payment_account_id': cash})
        self.bad('POST', '/api/accounting/advances', {
            'op_id': self.op(), 'expense_id': pay2, 'payment_account_id': cash})
        self.assertEqual(self.balances().get(cash, 0), -1400)

    def test_03_linked_payment_amount_edit_unlinks_and_delete_is_allowed(self):
        lid = self.ledger('Linked payment plot')
        cash, ap = self.key('cash_in_hand'), self.key('trade_payables')
        self.ok('POST', '/api/accounting/paid-from/default', {'ledger_id': lid, 'account_id': cash})
        bill = self.ok('POST', f'/api/payables?ledger={lid}', {
            'op_id': self.op(), 'party': 'A Traders', 'description': 'Material',
            'invoice_date': '2026-11-01', 'amount': 1000})['bill_id']
        paid = self.ok('POST', f'/api/payables/settle?ledger={lid}', {
            'op_id': self.op(), 'bill_id': bill, 'payment_account_id': cash,
            'expense': {'date': '2026-11-05', 'description': 'Paid A Traders', 'amount': 600}})
        eid = paid['expense_id']
        code, result, _ = self.req('PUT', '/api/expense/' + eid, {'ledger_id': lid, 'date': '2026-11-05',
                                                                 'description': 'Paid A Traders', 'amount': 800})
        self.assertEqual(code, 200, result)
        row = next(r for r in self.ok('GET', f'/api/payables?ledger={lid}')['items'] if r['id'] == bill)
        self.assertEqual((row['status'], row['paid'], row['outstanding']), ('unpaid', 0, 1000),
                         'the link was detached instead of blocking the entry')
        self.assertEqual(self.req('DELETE', '/api/expense/' + eid)[0], 200)
        bal = self.balances()
        self.assertEqual(bal.get(cash, 0), 0, 'the payment and its detached journal cancel; the entry is gone')
        self.assertEqual(bal.get(ap, 0), 1000, 'the bill liability is fully restored')
        row = next(r for r in self.ok('GET', f'/api/payables?ledger={lid}')['items'] if r['id'] == bill)
        self.assertEqual(row['status'], 'unpaid')
        aging = self.ok('GET', f'/api/payables/aging?ledger={lid}')
        self.assertEqual((aging['grand_total'], aging['review_outstanding']), (1000, 0))
        self.assertEqual(self.ok('GET', '/api/accounting/summary')['owed_to_suppliers'], 1000)

    def test_04_advance_counts_once_and_detaches_on_edit_or_delete(self):
        lid = self.ledger('Advance plot')
        cash, adv = self.key('cash_in_hand'), self.key('contractor_advances')
        self.ok('POST', '/api/accounting/paid-from/default', {'ledger_id': lid, 'account_id': cash})
        before = self.ok('GET', '/api/accounting/summary')
        eid = self.expense(lid, 'Advance to mason', 2500)
        self.ok('POST', '/api/accounting/advances', {
            'op_id': self.op(), 'expense_id': eid, 'payment_account_id': cash})
        after = self.ok('GET', '/api/accounting/summary')
        self.assertTrue(before['reconciles'])
        self.assertTrue(after['reconciles'], after)
        self.assertEqual(after['difference'], 0)
        code, result, _ = self.req('PUT', '/api/expense/' + eid, {'ledger_id': lid, 'date': '2026-11-06',
                                                                 'description': 'Advance to mason', 'amount': 2600})
        self.assertEqual(code, 200, result)
        bal = self.balances()
        self.assertEqual(bal.get(adv, 0), 0, 'the advance journal was cancelled')
        self.assertEqual(bal.get(cash, 0), -2600, 'the entry is an ordinary payment once')
        self.assertEqual(self.ok('GET', '/api/accounting/summary')['difference'], 0)
        self.assertEqual(self.req('DELETE', '/api/expense/' + eid)[0], 200)
        self.assertEqual(self.balances().get(cash, 0), 0)

    def test_05_archived_documents_leave_party_ledger(self):
        lid = self.ledger('Archive plot')
        ap, ar = self.key('trade_payables'), self.key('receivables')
        sup = self.ok('POST', '/api/accounting/parties', {
            'op_id': self.op(), 'name': 'Kumar Steel', 'kind': 'supplier'})['id']
        cus = self.ok('POST', '/api/accounting/parties', {
            'op_id': self.op(), 'name': 'Flat Buyer', 'kind': 'customer'})['id']
        bill = self.ok('POST', f'/api/payables?ledger={lid}', {
            'op_id': self.op(), 'party': 'Kumar Steel', 'party_id': sup, 'description': 'Rods',
            'invoice_date': '2026-11-01', 'amount': 1000})['bill_id']
        self.ok('POST', f'/api/payables/archive?ledger={lid}', {
            'op_id': self.op(), 'bill_id': bill, 'confirmed': True})
        inv = self.ok('POST', f'/api/receivables?ledger={lid}', {
            'op_id': self.op(), 'party': 'Flat Buyer', 'party_id': cus, 'description': 'Booking',
            'invoice_date': '2026-11-01', 'amount': 700})['invoice_id']
        self.ok('POST', f'/api/receivables/archive?ledger={lid}', {
            'op_id': self.op(), 'invoice_id': inv, 'confirmed': True})
        self.assertEqual(self.ok('GET', f'/api/accounting/party-ledger?party_id={sup}')['closing'], 0)
        self.assertEqual(self.ok('GET', f'/api/accounting/party-ledger?party_id={cus}')['closing'], 0)
        self.assertEqual(self.balances().get(ap, 0), 0)
        self.assertEqual(self.balances().get(ar, 0), 0)

    def test_06_relinked_contractor_does_not_split_the_control(self):
        lid = self.ledger('Contractor plot')
        cash, ap, cp = self.key('cash_in_hand'), self.key('trade_payables'), self.key('contractor_payables')
        bill = self.ok('POST', f'/api/payables?ledger={lid}', {
            'op_id': self.op(), 'party': 'Raju Contractor', 'description': 'Slab labour',
            'invoice_date': '2026-11-02', 'amount': 5000})['bill_id']
        con = self.ok('POST', '/api/accounting/parties', {
            'op_id': self.op(), 'name': 'Raju Contractor', 'kind': 'contractor'})['id']
        self.ok('POST', '/api/accounting/parties/link', {
            'op_id': self.op(), 'source_value': 'Raju Contractor', 'party_id': con})
        self.ok('POST', f'/api/payables/settle?ledger={lid}', {
            'op_id': self.op(), 'bill_id': bill, 'payment_account_id': cash,
            'expense': {'date': '2026-11-03', 'description': 'Paid Raju', 'amount': 5000}})
        bal = self.balances()
        self.assertEqual(bal.get(ap, 0), 0)
        self.assertEqual(bal.get(cp, 0), 0)

    def test_07_register_with_open_documents_cannot_be_deleted(self):
        lid = self.ledger('Protected register')
        ap, ar = self.key('trade_payables'), self.key('receivables')
        self.ok('POST', f'/api/payables?ledger={lid}', {
            'op_id': self.op(), 'party': 'Steel', 'description': 'Rods',
            'invoice_date': '2026-11-01', 'amount': 1200})
        self.ok('POST', f'/api/receivables?ledger={lid}', {
            'op_id': self.op(), 'party': 'Buyer', 'description': 'Booking',
            'invoice_date': '2026-11-01', 'amount': 900})
        self.bad('DELETE', '/api/ledger/' + lid)
        bal = self.balances()
        summary = self.ok('GET', '/api/accounting/summary')
        self.assertEqual(bal.get(ap, 0), 1200)
        self.assertEqual(bal.get(ar, 0), 900)
        self.assertEqual(summary['owed_to_suppliers'], 1200)
        self.assertEqual(summary['owed_by_customers'], 900)

    def test_08_bank_paid_register_entry_is_matchable(self):
        lid = self.ledger('Bank plot', 'general')
        bank = self.key('bank_account')
        acct = self.ok('POST', f'/api/cashbank/accounts?ledger={lid}', {
            'account_type': 'bank', 'reference': 'SBI', 'name': 'SBI Savings', 'account_id': bank})
        self.ok('POST', '/api/accounting/opening-balances', {
            'op_id': self.op(), 'account_id': bank, 'effective_date': '2026-10-31',
            'side': 'debit', 'amount': 10000})
        self.expense(lid, 'Electricity by netbanking', 1500, date='2026-11-03', paid_from=bank)
        self.ok('POST', f'/api/bankrecon/statements?ledger={lid}', {
            'op_id': self.op(), 'account_id': acct['id'],
            'lines': [{'statement_date': '2026-11-03', 'description': 'NEFT electricity',
                       'amount': 1500, 'direction': 'money_out'}]})
        rep = self.ok('GET', f'/api/bankrecon/report?ledger={lid}&account_id={acct["id"]}'
                             f'&from=2026-11-01&to=2026-11-30')
        self.assertEqual(rep['summary']['book_money_out'], 1500)
        self.assertEqual(rep['summary']['statement_money_out'], 1500)
        self.assertEqual(rep['summary']['unexplained_difference'], 0)
        self.assertTrue(any(line['amount'] == 1500 and line['direction'] == 'money_out'
                            for line in rep['book_lines']))

    def test_09_payroll_follows_register_amount(self):
        lid = self.ledger('Payroll plot', 'general')
        state = self.ok('GET', '/api/payroll')
        employee = {'id': 'e1', 'name': 'Test worker', 'role': '', 'monthly_salary': 1000, 'active': True}
        entries = [
            {'id': 'salary1', 'employee_id': 'e1', 'kind': 'salary', 'month': '2026-11',
             'date': '2026-11-01', 'amount': 1000, 'note': ''},
            {'id': 'payment1', 'employee_id': 'e1', 'kind': 'payment', 'month': '2026-11',
             'date': '2026-11-02', 'amount': 100, 'note': '', 'post_register': True, 'register_id': lid},
        ]
        saved = self.ok('POST', '/api/payroll/save', {'revision': state['revision'],
                                                     'employees': [employee], 'entries': entries})
        eid = next(x['expense_id'] for x in saved['entries'] if x['id'] == 'payment1')
        self.assertEqual(saved['employees'][0]['paid'], 100)
        self.ok('PUT', '/api/expense/' + eid, {'ledger_id': lid, 'date': '2026-11-02',
                                               'description': 'Test worker - salary payment 2026-11',
                                               'amount': 200})
        state = self.ok('GET', '/api/payroll')
        self.assertEqual(self.ok('GET', '/api/accounting/summary')['register_total'], 200)
        self.assertEqual(state['employees'][0]['paid'], 200)
        self.assertEqual(state['employees'][0]['balance'], 800)
        self.assertEqual(self.req('DELETE', '/api/expense/' + eid)[0], 200)
        state = self.ok('GET', '/api/payroll')
        self.assertEqual(state['employees'][0]['paid'], 0)
        self.assertTrue(next(e for e in state['entries'] if e['id'] == 'payment1')['register_entry_missing'])


if __name__ == '__main__':
    unittest.main()
