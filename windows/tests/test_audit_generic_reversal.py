"""Regressions for deep-audit C3 and C5 (2026-12-02 recheck of 2.8.1).

A reviewed journal reversal (Accounts > Journals) cancels a document's latest posting (2.8.1 design).
Afterwards the document's own screen must not reverse the same posting a second time, every
outstanding figure (aging, summary) must agree with the books, and the document must stay fixable.
Bills in review must show what the supplier account still says, not the full billed amount.
Real backend over HTTP, disposable data only.
"""
import sys
import unittest
from uuid import uuid4

from test_backend import Env


class GenericReversalFollowUps(unittest.TestCase):
    def setUp(self):
        sys.modules.pop('journalcorrection', None)    # load it with this server's store, so its refusals keep their wording
        self.pc = Env('genrev')
        self.addCleanup(self.pc.close)
        self.lid = self.ok('POST', '/api/ledgers', {'name': 'Reversal plot', 'type': 'plot', 'opening': 0})['id']
        self.cash = self.key('cash_in_hand')
        self.ok('POST', '/api/accounting/paid-from/default', {'ledger_id': self.lid, 'account_id': self.cash})

    def tearDown(self):
        check = self.ok('GET', '/api/accounting/books-check')
        self.assertEqual(check['problems'], [], 'books self-check must stay green')

    # helpers
    def op(self):
        return uuid4().hex

    def call(self, method, path, data=None):
        code, result, _ = self.pc.req(method, path, data)
        return code, result

    def ok(self, method, path, data=None):
        code, result = self.call(method, path, data)
        self.assertIn(code, (200, 201), (method, path, data, code, result))
        return result

    def bad(self, method, path, data=None):
        code, result = self.call(method, path, data)
        self.assertEqual(code, 400, (method, path, code, result))
        return result

    def key(self, name):
        return next(a['id'] for a in self.ok('GET', '/api/accounting/state')['accounts'] if a['system_key'] == name)

    def gl(self, name):
        return self.ok('GET', '/api/accounting/ledger')['balances'].get(self.key(name), 0)

    def journal(self, kind, source_id, prefix=False):
        rows = self.ok('GET', f'/api/accounting/journals?kind={kind}')['journals']
        return [j for j in rows if (j['source_id'].startswith(source_id + ':') if prefix else j['source_id'] == source_id)][-1]['id']

    def reverse(self, journal_id):
        return self.ok('POST', '/api/accounting/journals/reverse', {'op_id': self.op(), 'journal_id': journal_id, 'reason': 'audit'})

    def summary(self):
        return self.ok('GET', '/api/accounting/summary')

    def bill(self, bill_id):
        return next(b for b in self.ok('GET', f'/api/payables?ledger={self.lid}')['items'] if b['id'] == bill_id)

    def invoice(self, invoice_id):
        return next(i for i in self.ok('GET', f'/api/receivables?ledger={self.lid}')['items'] if i['id'] == invoice_id)

    def new_bill(self, amount, party='Steel Co'):
        return self.ok('POST', f'/api/payables?ledger={self.lid}', {
            'op_id': self.op(), 'party': party, 'description': 'Rods', 'invoice_date': '2026-11-01', 'amount': amount})['bill_id']

    def edit_bill(self, bill_id, amount):
        return self.call('POST', f'/api/payables/edit?ledger={self.lid}', {
            'op_id': self.op(), 'bill_id': bill_id, 'revision': self.bill(bill_id)['revision'], 'party': 'Steel Co',
            'description': 'Rods', 'invoice_date': '2026-11-01', 'amount': amount})

    def pay(self, bill_id, amount, day='2026-11-02'):
        return self.ok('POST', f'/api/payables/settle?ledger={self.lid}', {
            'op_id': self.op(), 'bill_id': bill_id, 'payment_account_id': self.cash,
            'expense': {'date': day, 'description': 'Paid ' + str(amount), 'amount': amount}})

    def new_invoice(self, amount, party='Buyer'):
        return self.ok('POST', f'/api/receivables?ledger={self.lid}', {
            'op_id': self.op(), 'party': party, 'description': 'Flat', 'invoice_date': '2026-11-01', 'amount': amount})['invoice_id']

    def payables_total(self):
        return self.ok('GET', f'/api/payables/aging?ledger={self.lid}')['grand_total']

    def receivables_total(self):
        return self.ok('GET', f'/api/receivables/aging?ledger={self.lid}')['grand_total']

    # C3: bills
    def test_reversed_bill_agrees_with_books_and_can_be_edited_twice_then_archived(self):
        bill = self.new_bill(1000)
        self.reverse(self.journal('bill', bill))
        self.assertEqual(self.gl('trade_payables'), 0)
        row = self.bill(bill)
        self.assertEqual(row['status'], 'needs_review')
        self.assertEqual(self.payables_total(), 0, 'aging must agree with the supplier account')
        self.assertEqual(self.summary()['owed_to_suppliers'], 0)
        self.bad('POST', f'/api/payables/settle?ledger={self.lid}', {
            'op_id': self.op(), 'bill_id': bill, 'payment_account_id': self.cash,
            'expense': {'date': '2026-11-02', 'description': 'p', 'amount': 100}})
        for amount in (1200, 1300):      # the second edit must reverse the first edit's repost
            code, result = self.edit_bill(bill, amount)
            self.assertEqual(code, 200, result)
            self.assertEqual(self.gl('trade_payables'), amount)
            self.assertEqual(self.payables_total(), amount)
        self.ok('POST', f'/api/payables/archive?ledger={self.lid}', {'op_id': self.op(), 'bill_id': bill, 'confirmed': True})
        self.assertEqual(self.gl('trade_payables'), 0)

    def test_reversed_bill_edited_then_archived_leaves_nothing_owed(self):
        bill = self.new_bill(500)
        self.reverse(self.journal('bill', bill))
        code, result = self.edit_bill(bill, 600)
        self.assertEqual(code, 200, result)
        self.ok('POST', f'/api/payables/archive?ledger={self.lid}', {'op_id': self.op(), 'bill_id': bill, 'confirmed': True})
        self.assertEqual(self.gl('trade_payables'), 0)
        self.assertEqual(self.payables_total(), 0)

    def test_reversed_bill_payment_needs_review_and_unlink_posts_nothing_more(self):
        bill = self.new_bill(1000)
        paid = self.pay(bill, 400)
        self.reverse(self.journal('settlement', paid['settlement_id']))
        self.assertEqual(self.gl('trade_payables'), 1000)
        self.assertEqual(self.bill(bill)['status'], 'needs_review')
        self.assertEqual(self.payables_total(), 1000)
        self.assertEqual(self.summary()['owed_to_suppliers'], 1000)
        self.ok('POST', f'/api/payables/unlink?ledger={self.lid}', {
            'op_id': self.op(), 'bill_id': bill, 'settlement_id': paid['settlement_id'], 'reason': 'wrong bill'})
        self.assertEqual(self.gl('trade_payables'), 1000, 'unlink must not compensate a cancelled payment again')
        self.assertEqual(self.gl('cash_in_hand'), -400, 'the register entry now counts once, as an ordinary payment')
        row = self.bill(bill)
        self.assertEqual((row['status'], row['outstanding']), ('unpaid', 1000))

    # C3: invoices, receipts, credits
    def test_reversed_bill_with_a_payment_never_shows_a_negative_booked_amount(self):
        bill = self.new_bill(1000)
        self.pay(bill, 400)
        self.reverse(self.journal('bill', bill))
        row = self.bill(bill)
        self.assertEqual(row['status'], 'needs_review')
        self.assertIsNone(row['booked_outstanding'], 'a cancelled bill posting has no verified amount to show')
        aging = self.ok('GET', f'/api/payables/aging?ledger={self.lid}')
        review = next(b for b in aging['buckets'] if b['key'] == 'needs_review')
        self.assertEqual(review['amount'], 0, 'the review bucket is never reduced by a negative amount')

    def test_reversed_invoice_agrees_with_books_and_can_be_edited_twice_then_archived(self):
        invoice = self.new_invoice(1000)
        self.reverse(self.journal('invoice', invoice))
        self.assertEqual(self.gl('receivables'), 0)
        self.assertEqual(self.invoice(invoice)['status'], 'needs_review')
        self.assertEqual(self.receivables_total(), 0)
        self.assertEqual(self.summary()['owed_by_customers'], 0)
        self.bad('POST', f'/api/receivables/settle?ledger={self.lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'amount': 100, 'receipt_date': '2026-11-03', 'payment_account_id': self.cash})
        for amount in (1100, 1200):
            self.ok('POST', f'/api/receivables/edit?ledger={self.lid}', {
                'op_id': self.op(), 'invoice_id': invoice, 'revision': self.invoice(invoice)['revision'], 'party': 'Buyer',
                'description': 'Flat', 'invoice_date': '2026-11-01', 'amount': amount})
            self.assertEqual(self.gl('receivables'), amount)
            self.assertEqual(self.receivables_total(), amount)
        self.ok('POST', f'/api/receivables/archive?ledger={self.lid}', {'op_id': self.op(), 'invoice_id': invoice, 'confirmed': True})
        self.assertEqual(self.gl('receivables'), 0)

    def test_reversed_invoice_with_a_receipt_never_shows_a_negative_outstanding(self):
        invoice = self.new_invoice(1000, 'Customer F')
        self.ok('POST', f'/api/receivables/settle?ledger={self.lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'amount': 400, 'receipt_date': '2026-11-03',
            'payment_account_id': self.cash})
        self.reverse(self.journal('invoice', invoice))
        row = self.invoice(invoice)
        self.assertEqual(row['status'], 'needs_review')
        self.assertIsNone(row['outstanding'], 'a cancelled invoice posting has no verified balance to show')
        aging = self.ok('GET', f'/api/receivables/aging?ledger={self.lid}')
        review = next(b for b in aging['buckets'] if b['key'] == 'needs_review')
        self.assertEqual(review['amount'], 0, 'the review bucket is never reduced by a negative amount')
        self.assertEqual(aging['grand_total'], 0)
        self.bad('POST', f'/api/receivables/settle?ledger={self.lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'amount': 100, 'receipt_date': '2026-11-04',
            'payment_account_id': self.cash})

    def test_credit_cannot_be_applied_to_an_invoice_with_a_cancelled_posting(self):
        invoice = self.new_invoice(1000, 'Customer G')
        self.reverse(self.journal('invoice', invoice))
        result = self.bad('POST', f'/api/credits?ledger={self.lid}', {
            'op_id': self.op(), 'party': 'Customer G', 'description': 'discount',
            'credit_date': '2026-11-05', 'amount': 200,
            'allocations': [{'invoice_id': invoice, 'amount': 200}]})
        self.assertIn('Review this customer invoice', result['error'])

    def test_reversed_receipt_needs_review_no_refund_and_unlink_posts_nothing_more(self):
        invoice = self.new_invoice(1000, 'Customer C')
        receipt = self.ok('POST', f'/api/receivables/settle?ledger={self.lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'amount': 400, 'receipt_date': '2026-11-03',
            'payment_account_id': self.cash})['receipt_id']
        self.reverse(self.journal('receipt', receipt))
        self.assertEqual(self.gl('receivables'), 1000)
        row = self.invoice(invoice)
        self.assertEqual((row['status'], row['outstanding']), ('needs_review', 1000))
        self.assertEqual(self.receivables_total(), 1000)
        self.bad('POST', f'/api/receivables/settle?ledger={self.lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'amount': 100, 'reverses': receipt,
            'receipt_date': '2026-11-04', 'payment_account_id': self.cash})
        self.ok('POST', f'/api/receivables/unlink?ledger={self.lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'receipt_id': receipt, 'reason': 'wrong invoice'})
        self.assertEqual((self.gl('receivables'), self.gl('cash_in_hand')), (1000, 0))
        self.assertEqual(self.invoice(invoice)['status'], 'unpaid')

    def test_receipt_unlink_is_dated_on_the_receipt_date(self):
        invoice = self.new_invoice(1000, 'Customer D')
        receipt = self.ok('POST', f'/api/receivables/settle?ledger={self.lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'amount': 300, 'receipt_date': '2026-09-03',
            'payment_account_id': self.cash})['receipt_id']
        self.ok('POST', f'/api/receivables/unlink?ledger={self.lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'receipt_id': receipt, 'reason': 'wrong invoice'})
        dates = [j['date'] for j in self.ok('GET', '/api/accounting/journals?kind=receipt_unlink')['journals']]
        self.assertEqual(dates, ['2026-09-03'])

    def test_reversed_credit_note_stops_reducing_the_invoice_and_screen_reverse_posts_nothing_more(self):
        invoice = self.new_invoice(1000, 'Customer E')
        credit = self.ok('POST', f'/api/credits?ledger={self.lid}', {
            'op_id': self.op(), 'party': 'Customer E', 'description': 'discount', 'credit_date': '2026-11-05',
            'amount': 200, 'allocations': [{'invoice_id': invoice, 'amount': 200}]})['credit_id']
        self.reverse(self.journal('credit', credit))
        self.assertEqual(self.gl('receivables'), 1000)
        self.assertEqual(self.invoice(invoice)['outstanding'], 1000)
        self.assertEqual(self.receivables_total(), 1000)
        row = next(x for x in self.ok('GET', f'/api/credits?ledger={self.lid}')['items'] if x['id'] == credit)
        self.assertEqual(row['applied'], 0, 'a cancelled posting is not shown as applied')
        self.ok('POST', f'/api/credits/reverse?ledger={self.lid}', {'op_id': self.op(), 'credit_id': credit})
        self.assertEqual(self.gl('receivables'), 1000)
        self.assertEqual(self.gl('income'), 1000, 'income back to the full invoice, reduced once and restored once')

    # C3: transfer, opening balance, advance
    def test_reversed_transfer_can_be_marked_reversed_without_a_second_reversal(self):
        bank = self.key('bank_account')
        c = self.ok('POST', f'/api/cashbank/accounts?ledger={self.lid}', {'account_type': 'cash', 'reference': 'C', 'name': 'Cash', 'account_id': self.cash})['id']
        b = self.ok('POST', f'/api/cashbank/accounts?ledger={self.lid}', {'account_type': 'bank', 'reference': 'B', 'name': 'Bank', 'account_id': bank})['id']
        transfer = self.ok('POST', f'/api/cashbank/transfers?ledger={self.lid}', {
            'op_id': self.op(), 'from_account_id': b, 'to_account_id': c, 'amount': 3000,
            'transfer_date': '2026-11-01', 'description': 'ATM'})['transfer_id']
        self.reverse(self.journal('cash_bank_transfer', transfer))
        row = self.ok('GET', f'/api/cashbank/transfers?ledger={self.lid}')['items'][0]
        self.assertTrue(row['posting_reversed'])
        self.ok('POST', f'/api/cashbank/transfers/reverse?ledger={self.lid}', {'op_id': self.op(), 'transfer_id': transfer})
        self.assertEqual((self.gl('cash_in_hand'), self.gl('bank_account')), (0, 0))
        self.assertEqual(self.ok('GET', f'/api/cashbank/transfers?ledger={self.lid}')['items'][0]['status'], 'reversed')

    def test_reversed_opening_balance_can_be_entered_again_and_revised(self):
        bank = self.key('bank_account')
        body = {'account_id': bank, 'effective_date': '2026-10-31', 'side': 'debit', 'amount': 1000}
        self.ok('POST', '/api/accounting/opening-balances', {'op_id': self.op(), **body})
        self.reverse(self.ok('GET', '/api/accounting/journals?kind=opening_balance')['journals'][-1]['id'])
        self.assertEqual(self.gl('bank_account'), 0)
        result = self.ok('POST', '/api/accounting/opening-balances', {'op_id': self.op(), **body})
        self.assertEqual(result['status'], 'reviewed', 'the same figure re-entered after a reversal is posted again')
        self.assertEqual(self.gl('bank_account'), 1000)
        self.ok('POST', '/api/accounting/opening-balances', {'op_id': self.op(), **body, 'amount': 1500})
        self.assertEqual(self.gl('bank_account'), 1500)

    def test_reversed_advance_cannot_be_reversed_again(self):
        entry = self.ok('POST', '/api/expenses', {'ledger_id': self.lid, 'date': '2026-11-01', 'description': 'Advance mason', 'amount': 2500})['id']
        advance = self.ok('POST', '/api/accounting/advances', {'op_id': self.op(), 'expense_id': entry, 'payment_account_id': self.cash})['advance_id']
        self.reverse(self.journal('advance', advance))
        back = self.ok('POST', '/api/expenses', {'ledger_id': self.lid, 'date': '2026-11-02', 'description': 'Advance returned', 'amount': 2500})['id']
        self.bad('POST', '/api/accounting/advances', {'op_id': self.op(), 'expense_id': back, 'payment_account_id': self.cash, 'reverses': advance})
        self.assertEqual(self.gl('contractor_advances'), 0)

    # C5: bill with one deleted and one kept payment
    def test_deleted_payment_bill_shows_what_the_books_owe_and_its_link_can_be_corrected(self):
        bill = self.new_bill(1000, 'Cement Co')
        first = self.pay(bill, 300)
        self.pay(bill, 200, '2026-11-03')
        self.assertEqual(self.call('DELETE', '/api/expense/' + first['expense_id'])[0], 200)
        self.assertEqual(self.gl('trade_payables'), 800)
        self.assertEqual(self.bill(bill)['status'], 'needs_review')
        aging = self.ok('GET', f'/api/payables/aging?ledger={self.lid}')
        self.assertEqual((aging['review_outstanding'], aging['grand_total']), (800, 800))
        self.assertEqual(self.summary()['owed_to_suppliers'], 800)
        self.ok('POST', f'/api/payables/unlink?ledger={self.lid}', {
            'op_id': self.op(), 'bill_id': bill, 'settlement_id': first['settlement_id'], 'reason': 'entry deleted'})
        self.assertEqual(self.gl('trade_payables'), 800, 'the deleted payment was already compensated once')
        row = self.bill(bill)
        self.assertEqual((row['status'], row['outstanding']), ('partial', 800))
        self.assertEqual(self.payables_total(), 800)

    # Review round 2: advance reversed on its screen, then its journal reversed from Accounts > Journals
    def advance(self, amount=2500, party_id=None):
        entry = self.ok('POST', '/api/expenses', {'ledger_id': self.lid, 'date': '2026-11-01', 'description': 'Advance mason', 'amount': amount})['id']
        body = {'op_id': self.op(), 'expense_id': entry, 'payment_account_id': self.cash}
        if party_id:
            body['party_id'] = party_id
        return self.ok('POST', '/api/accounting/advances', body)['advance_id']

    def advance_back(self, advance, day='2026-11-02', amount=2500):
        back = self.ok('POST', '/api/expenses', {'ledger_id': self.lid, 'date': day, 'description': 'Advance returned', 'amount': amount})['id']
        return self.call('POST', '/api/accounting/advances', {'op_id': self.op(), 'expense_id': back,
                                                              'payment_account_id': self.cash, 'reverses': advance})

    def test_advance_reversed_on_its_screen_cannot_be_reversed_again_from_journals(self):
        advance = self.advance()
        code, result = self.advance_back(advance)
        self.assertEqual(code, 200, result)
        self.assertEqual(self.gl('contractor_advances'), 0)
        cash = self.gl('cash_in_hand')
        result = self.bad('POST', '/api/accounting/journals/reverse', {'op_id': self.op(), 'journal_id': self.journal('advance', advance), 'reason': 'again'})
        self.assertIn('advance', result['error'].lower())
        self.assertEqual((self.gl('contractor_advances'), self.gl('cash_in_hand')), (0, cash))
        # ...and the same advance cannot be reversed a second time on its own screen either
        code, result = self.advance_back(advance, '2026-11-03')
        self.assertEqual(code, 400, result)
        self.assertEqual(self.gl('contractor_advances'), 0)

    def test_books_check_reports_an_advance_cancelled_twice(self):
        import accounting
        import integrity
        import store
        advance = self.advance()
        code, result = self.advance_back(advance)
        self.assertEqual(code, 200, result)
        jid = self.journal('advance', advance)
        with store.connect(self.pc.app.DB) as c:     # an old book that already holds both reversals
            lines = [{'account_id': l['account_id'], 'debit': l['credit'], 'credit': l['debit']}
                     for l in c.execute('SELECT * FROM journal_lines WHERE journal_id=?', (jid,))]
            accounting.post_journal(c, 'journal_reversal', jid + ':old', '2026-11-01', 'old', self.lid, None, lines,
                                    needs_review=1, reversal_of=jid)
            problems = integrity.check(c)
            c.rollback()
        self.assertIn('advance:' + advance, problems)

    # Review round 2: the party ledger agrees with the books after a journal reversal or a deleted payment
    def party(self, name):
        rows = self.ok('GET', '/api/accounting/party-ledger')['rows']
        return sum(r['balance'] for r in rows if r['party'] == name)

    def test_party_ledger_drops_a_bill_cancelled_by_a_journal_reversal(self):
        bill = self.new_bill(1000, 'Steel Co')
        self.assertEqual(self.party('Steel Co'), 1000)
        self.reverse(self.journal('bill', bill))
        self.assertEqual((self.gl('trade_payables'), self.payables_total(), self.party('Steel Co')), (0, 0, 0))
        code, result = self.edit_bill(bill, 1200)     # editing posts it again, once
        self.assertEqual(code, 200, result)
        self.assertEqual((self.gl('trade_payables'), self.party('Steel Co')), (1200, 1200))

    def test_party_ledger_drops_a_receipt_cancelled_by_a_journal_reversal(self):
        invoice = self.new_invoice(1000, 'Buyer')
        receipt = self.ok('POST', f'/api/receivables/settle?ledger={self.lid}', {
            'op_id': self.op(), 'invoice_id': invoice, 'amount': 400, 'receipt_date': '2026-11-03',
            'payment_account_id': self.cash})['receipt_id']
        self.assertEqual(self.party('Buyer'), 600)
        self.reverse(self.journal('receipt', receipt))
        self.assertEqual((self.gl('receivables'), self.receivables_total(), self.party('Buyer')), (1000, 1000, 1000))

    def test_party_ledger_drops_invoice_payment_credit_and_advance_cancelled_by_journal_reversals(self):
        invoice = self.new_invoice(1000, 'Customer F')
        self.reverse(self.journal('invoice', invoice))
        self.assertEqual((self.gl('receivables'), self.party('Customer F')), (0, 0))
        bill = self.new_bill(1000, 'Brick Co')
        paid = self.pay(bill, 400)
        self.reverse(self.journal('settlement', paid['settlement_id']))
        self.assertEqual((self.gl('trade_payables'), self.party('Brick Co')), (1000, 1000))
        invoice2 = self.new_invoice(1000, 'Customer G')
        credit = self.ok('POST', f'/api/credits?ledger={self.lid}', {
            'op_id': self.op(), 'party': 'Customer G', 'description': 'discount', 'credit_date': '2026-11-05',
            'amount': 200, 'allocations': [{'invoice_id': invoice2, 'amount': 200}]})['credit_id']
        self.reverse(self.journal('credit', credit))
        self.assertEqual(self.party('Customer G'), 1000)
        self.ok('POST', f'/api/credits/reverse?ledger={self.lid}', {'op_id': self.op(), 'credit_id': credit})
        self.assertEqual(self.party('Customer G'), 1000, 'the screen reversal of a cancelled credit is not counted again')
        self.assertEqual(self.gl('receivables'), 1000)
        advance = self.advance()
        self.assertEqual(self.party(''), -2500)
        self.reverse(self.journal('advance', advance))
        self.assertEqual((self.gl('contractor_advances'), self.party('')), (0, 0))

    def test_party_ledger_drops_a_payment_whose_entry_was_deleted(self):
        bill = self.new_bill(1000, 'Cement Co')
        first = self.pay(bill, 300)
        self.pay(bill, 200, '2026-11-03')
        self.assertEqual(self.party('Cement Co'), 500)
        self.assertEqual(self.call('DELETE', '/api/expense/' + first['expense_id'])[0], 200)
        self.assertEqual((self.gl('trade_payables'), self.payables_total(), self.party('Cement Co')), (800, 800, 800))
        self.ok('POST', f'/api/payables/unlink?ledger={self.lid}', {
            'op_id': self.op(), 'bill_id': bill, 'settlement_id': first['settlement_id'], 'reason': 'entry deleted'})
        self.assertEqual((self.gl('trade_payables'), self.party('Cement Co')), (800, 800))

if __name__ == '__main__':
    unittest.main()
