"""Focused journal correction tests.

The register reads only the posted journal source with its exact lines. A
correction posts one compensating, balanced reversal (every original line's
debit and credit swapped), marks it for review, replay-protects it by operation
ID and leaves the original journal and lines untouched in append-only history.
No revenue, cash, capital or balancing figure is inferred or invented, and an
account ledger returns to its pre-posting balance once a journal is reversed.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class JournalCorrection(unittest.TestCase):
    def setUp(self):
        self.pc = Env('journalcorrection')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {
            'name': 'Synthetic correction plot', 'type': 'plot', 'opening': 0})[1]['id']
        self.other = self.pc.post('/api/ledgers', {
            'name': 'Other plot', 'type': 'plot', 'opening': 0})[1]['id']
        self.journals_route = '/api/accounting/journals'
        self.reverse_route = '/api/accounting/journals/reverse'
        self.invoices = '/api/receivables?ledger=' + self.lid
        self.payables = '/api/payables?ledger=' + self.lid

    def post(self, route, data):
        code, result, _ = self.pc.post(route, data)
        self.assertIn(code, (200, 201), result)
        return result

    def register(self, **query):
        suffix = '?' + '&'.join(f'{k}={v}' for k, v in query.items()) if query else ''
        code, result, _ = self.pc.get(self.journals_route + suffix)
        self.assertEqual(code, 200, result)
        return result

    def account(self, key):
        return next(row for row in self.pc.get('/api/accounting/state')[1]['accounts']
                    if row['system_key'] == key)

    def ledger(self, account_id, **query):
        suffix = '&' + '&'.join(f'{k}={v}' for k, v in query.items()) if query else ''
        return self.pc.get('/api/accounting/ledger?account_id=' + account_id + suffix)[1]

    def invoice(self, amount=9000, ledger_id=None, when='2026-11-04'):
        result = self.post('/api/receivables?ledger=' + (ledger_id or self.lid), {
            'op_id': uuid4().hex, 'party': 'Synthetic customer',
            'reference': 'INV-' + uuid4().hex[:6], 'description': 'Customer invoice',
            'invoice_date': when, 'due_date': '2027-12-31', 'amount': amount})
        return result['invoice_id']

    def bill(self, amount=4000, when='2026-11-06'):
        result = self.post(self.payables, {
            'op_id': uuid4().hex, 'party': 'Synthetic supplier',
            'reference': 'BILL-' + uuid4().hex[:6], 'description': 'Supplier bill',
            'invoice_date': when, 'due_date': '2026-12-06', 'amount': amount})
        return result['bill_id']

    def journal_for(self, source_kind, source_id):
        return next(j for j in self.register(kind=source_kind)['journals']
                    if j['source_id'] == source_id)

    def reversal_for(self, original_id):
        return next(j for j in self.register(kind='journal_reversal')['journals']
                    if j['reversal_of'] == original_id)

    def journal_count(self):
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            return conn.execute('SELECT count(*) FROM journals').fetchone()[0]

    def reverse(self, journal_id, op_id=None, reason='Review found a wrong account'):
        return self.post(self.reverse_route, {
            'op_id': op_id or uuid4().hex, 'journal_id': journal_id, 'reason': reason})

    # ---------------------------------------------------------------- tests
    def test_empty_register_lists_no_journals(self):
        data = self.register()
        self.assertEqual(data['count'], 0)
        self.assertEqual(data['journals'], [])
        self.assertEqual(data['review_required'], 0)
        self.assertEqual(data['unbalanced'], 0)

    def test_invoice_journal_is_listed_with_its_exact_lines(self):
        invoice = self.invoice(9000)
        data = self.register()
        self.assertEqual(data['count'], 1)
        journal = data['journals'][0]
        self.assertEqual(journal['source_kind'], 'invoice')
        self.assertEqual(journal['source_id'], invoice)
        self.assertEqual(journal['ledger_id'], self.lid)
        self.assertEqual(journal['debit'], 9000)
        self.assertEqual(journal['credit'], 9000)
        self.assertTrue(journal['balanced'])
        self.assertEqual(len(journal['lines']), 2)
        self.assertEqual({(line['debit'], line['credit']) for line in journal['lines']},
                         {(9000, 0), (0, 9000)})

    def test_filters_ledger_date_kind_and_review(self):
        self.invoice(9000, when='2026-11-04')
        self.invoice(3000, ledger_id=self.other, when='2026-11-05')
        self.bill(4000, when='2026-12-06')
        self.assertEqual(self.register(ledger=self.lid)['count'], 2, 'invoice and bill on this plot')
        self.assertEqual(self.register(ledger=self.other)['count'], 1)
        self.assertEqual(self.register(kind='bill')['count'], 1)
        self.assertEqual(self.register(**{'from': '2026-12-01', 'to': '2026-12-31'})['count'], 1)
        self.assertEqual(self.register(**{'from': '2026-11-01', 'to': '2026-11-30'})['count'], 2)
        self.assertGreaterEqual(self.register(review='1')['count'], 1)

    def test_reversal_posts_compensating_lines_and_leaves_original(self):
        invoice = self.invoice(9000)
        original = self.journal_for('invoice', invoice)
        result = self.reverse(original['id'])
        reversal = self.reversal_for(original['id'])
        self.assertEqual(result['reversal_id'], reversal['id'])
        self.assertEqual(reversal['reversal_of'], original['id'])
        self.assertEqual(reversal['debit'], original['debit'])
        self.assertEqual(reversal['credit'], original['credit'])
        self.assertTrue(reversal['needs_review'])
        self.assertEqual(
            {(line['debit'], line['credit']) for line in reversal['lines']},
            {(line['credit'], line['debit']) for line in original['lines']})
        untouched = self.journal_for('invoice', invoice)
        self.assertEqual(untouched['lines'], original['lines'])
        self.assertTrue(untouched['corrected'], 'the original is flagged as corrected, never rewritten')

    def test_reversal_reconciles_account_ledger_to_zero(self):
        invoice = self.invoice(9000)
        income_id = self.account('income')['id']
        before = self.ledger(income_id)
        self.assertEqual(before['closing'], 9000)
        original = self.journal_for('invoice', invoice)
        self.reverse(original['id'])
        after = self.ledger(income_id)
        self.assertEqual(after['totals']['debit'], 9000)
        self.assertEqual(after['totals']['credit'], 9000)
        self.assertEqual(after['closing'], 0, 'reversal returns the account to zero')

    def test_bill_journal_can_be_reversed_without_touching_the_bill(self):
        bill = self.bill(4000)
        original = self.journal_for('bill', bill)
        self.reverse(original['id'], reason='Wrong posting account')
        reversal = self.reversal_for(original['id'])
        self.assertEqual(reversal['amount'] if 'amount' in reversal else reversal['debit'], 4000)
        self.assertEqual(self.journal_for('bill', bill)['lines'], original['lines'])
        code, bills, _ = self.pc.get(self.payables)
        self.assertEqual(code, 200)
        self.assertEqual(len(bills['items']), 1, 'the bill record itself is unchanged')

    def test_same_op_id_replays_without_a_second_reversal(self):
        invoice = self.invoice(9000)
        original = self.journal_for('invoice', invoice)
        op = uuid4().hex
        first = self.reverse(original['id'], op_id=op)
        again = self.reverse(original['id'], op_id=op, reason='Review found a wrong account')
        self.assertEqual(first, again, 'a replayed operation returns the same result')
        count = self.journal_count()
        self.assertEqual(self.register()['count'], count)
        self.assertEqual(sum(1 for j in self.register()['journals']
                             if j['source_kind'] == 'journal_reversal'), 1)

    def test_a_second_reversal_with_a_new_op_id_is_rejected(self):
        invoice = self.invoice(9000)
        original = self.journal_for('invoice', invoice)
        self.reverse(original['id'])
        code, _, _ = self.pc.post(self.reverse_route, {
            'op_id': uuid4().hex, 'journal_id': original['id'], 'reason': 'try again'})
        self.assertEqual(code, 400)

    def test_a_reversal_cannot_itself_be_reversed(self):
        invoice = self.invoice(9000)
        original = self.journal_for('invoice', invoice)
        self.reverse(original['id'])
        reversal = self.reversal_for(original['id'])
        code, _, _ = self.pc.post(self.reverse_route, {
            'op_id': uuid4().hex, 'journal_id': reversal['id'], 'reason': 'undo'})
        self.assertEqual(code, 400)

    def test_register_is_read_only_and_inputs_are_validated(self):
        self.invoice(9000)
        before = self.journal_count()
        self.register()
        self.assertEqual(self.journal_count(), before, 'reading the register posts nothing')
        code, _, _ = self.pc.get(self.journals_route + '?from=2026-15-99')
        self.assertEqual(code, 400)
        code, _, _ = self.pc.get(self.journals_route + '?from=2026-12-01&to=2026-11-01')
        self.assertEqual(code, 400)
        code, _, _ = self.pc.post(self.reverse_route, {
            'op_id': uuid4().hex, 'journal_id': 'not-a-journal', 'reason': 'x'})
        self.assertEqual(code, 400)
        code, _, _ = self.pc.post(self.reverse_route, {
            'op_id': uuid4().hex, 'journal_id': 'f' * 32, 'reason': 'missing'})
        self.assertEqual(code, 400)
        long_journal = self.journal_for('invoice', self.invoice(amount=1234))
        code, _, _ = self.pc.post(self.reverse_route, {
            'op_id': uuid4().hex, 'journal_id': long_journal['id'], 'reason': 'x' * 300})
        self.assertEqual(code, 400)
        code, _, _ = self.pc.post(self.reverse_route, {
            'op_id': uuid4().hex, 'journal_id': long_journal['id'], 'reason': '   '})
        self.assertEqual(code, 400, 'a reversal without a review reason is refused')

    def test_no_figure_is_invented_and_reversal_amount_matches_original(self):
        invoice = self.invoice(7777)
        original = self.journal_for('invoice', invoice)
        result = self.reverse(original['id'])
        self.assertEqual(result['amount'], 7777)
        self.assertEqual(result['lines'], 2)
        reversal = self.reversal_for(original['id'])
        self.assertEqual(reversal['debit'], 7777)
        self.assertEqual(reversal['credit'], 7777)
        # The reversal only mirrors original accounts: no new cash/capital/inferred line.
        self.assertEqual({line['account_id'] for line in reversal['lines']},
                         {line['account_id'] for line in original['lines']})


if __name__ == '__main__':
    unittest.main()
