"""Focused customer credit-note tests.

A credit reduces a receivable against a reviewed income account with no cash
movement. It is applied to explicit invoices, counted once by replay ID, and a
correction posts a compensating reversal instead of rewriting posted history.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class CreditNotes(unittest.TestCase):
    def setUp(self):
        self.pc = Env('credits')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {'name': 'Synthetic credits', 'type': 'plot', 'opening': 1000})[1]['id']
        self.invoices = '/api/receivables?ledger=' + self.lid
        self.receipts = '/api/receivables/settle?ledger=' + self.lid
        self.route = '/api/credits?ledger=' + self.lid

    def correction_url(self, action):
        return '/api/credits/' + action + '?ledger=' + self.lid

    def ledger(self):
        return self.pc.get('/api/ledger/' + self.lid)[1]

    def invoice(self, amount=10000, reference='INV-C'):
        payload = {'op_id': uuid4().hex, 'party': 'Synthetic customer', 'reference': reference,
                   'description': 'Customer invoice', 'invoice_date': '2026-11-04',
                   'amount': amount}
        code, result, _ = self.pc.post(self.invoices, payload)
        self.assertEqual(code, 200, result)
        return result['invoice_id']

    def credit(self, allocations, amount=3000, **extra):
        payload = {'op_id': uuid4().hex, 'party': 'Synthetic customer', 'reference': 'CN-001',
                   'description': 'Price adjustment', 'credit_date': '2026-11-10',
                   'amount': amount, 'allocations': allocations, **extra}
        code, result, _ = self.pc.post(self.route, payload)
        self.assertEqual(code, 200, result)
        self.assertEqual(self.pc.post(self.route, payload)[1], result, 'op_id replay is stable')
        return payload, result

    def items(self):
        return self.pc.get(self.route)[1]['items']

    def invoice_row(self, invoice):
        return next(row for row in self.pc.get(self.invoices)[1]['items'] if row['id'] == invoice)

    def journals(self, conn):
        return [dict(row) for row in conn.execute('SELECT source_kind,source_id,needs_review FROM journals')]

    def test_credit_reduces_receivable_without_cash_and_limits_receipts(self):
        before = self.ledger()
        invoice = self.invoice()
        self.credit([{'invoice_id': invoice, 'amount': 3000}])
        row = self.invoice_row(invoice)
        self.assertEqual((row['status'], row['received'], row['credited'], row['outstanding']),
                         ('partial', 0, 3000, 7000))
        self.assertEqual(self.ledger(), before, 'a credit never becomes an expense')

        self.assertEqual(self.pc.post(self.receipts, {'op_id': uuid4().hex, 'invoice_id': invoice,
            'amount': 8000, 'receipt_date': '2026-11-12', 'reference': 'R'})[0], 400,
            'a receipt cannot collect more than the credit-adjusted outstanding')
        self.assertEqual(self.pc.post(self.receipts, {'op_id': uuid4().hex, 'invoice_id': invoice,
            'amount': 7000, 'receipt_date': '2026-11-12', 'reference': 'R'})[0], 200)
        row = self.invoice_row(invoice)
        self.assertEqual((row['status'], row['received'], row['credited'], row['outstanding']),
                         ('paid', 7000, 3000, 0))
        self.assertEqual(self.ledger(), before)

        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            lines = conn.execute('SELECT sum(debit) d,sum(credit) c FROM journal_lines').fetchone()
            self.assertEqual(lines['d'], lines['c'], 'every journal balances')
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertIn('credit', kinds)
            self.assertIn('receipt', kinds)
            credit_lines = conn.execute("SELECT a.account_type,l.debit,l.credit FROM journal_lines l"
                " JOIN journals j ON j.id=l.journal_id JOIN accounts a ON a.id=l.account_id"
                " WHERE j.source_kind='credit'").fetchall()
            self.assertEqual({row['account_type'] for row in credit_lines}, {'income', 'asset'},
                             'a credit touches income and receivable, never cash')
            self.assertEqual(conn.execute('SELECT count(*) FROM expenses').fetchone()[0], 0)

    def test_allocations_must_be_valid_and_counted_once(self):
        first, second = self.invoice(6000, 'INV-A'), self.invoice(5000, 'INV-B')
        self.assertEqual(self.pc.post(self.route, {'op_id': uuid4().hex, 'party': 'Synthetic customer',
            'description': 'Bad split', 'credit_date': '2026-11-10', 'amount': 3000,
            'allocations': [{'invoice_id': first, 'amount': 2000}]})[0], 400,
            'allocations must add up to the credit amount')
        self.assertEqual(self.pc.post(self.route, {'op_id': uuid4().hex, 'party': 'Synthetic customer',
            'description': 'Too much', 'credit_date': '2026-11-10', 'amount': 7000,
            'allocations': [{'invoice_id': first, 'amount': 7000}]})[0], 400,
            'a credit cannot exceed an invoice outstanding')
        self.assertEqual(self.pc.post(self.route, {'op_id': uuid4().hex, 'party': 'Synthetic customer',
            'description': 'Duplicate', 'credit_date': '2026-11-10', 'amount': 2000,
            'allocations': [{'invoice_id': first, 'amount': 1000}, {'invoice_id': first, 'amount': 1000}]})[0], 400,
            'one invoice cannot be listed twice')

        payload, result = self.credit([{'invoice_id': first, 'amount': 2000},
                                       {'invoice_id': second, 'amount': 1000}], amount=3000)
        self.assertEqual(self.pc.post(self.route, {**payload, 'amount': 4000,
            'allocations': [{'invoice_id': first, 'amount': 4000}]})[0], 400,
            'a reused operation ID with different details is rejected')
        self.assertEqual(self.invoice_row(first)['credited'], 2000)
        self.assertEqual(self.invoice_row(second)['credited'], 1000)
        self.assertEqual(len(self.items()), 1, 'one credit document, counted once')
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM journals WHERE source_kind=?',
                                          ('credit',)).fetchone()[0], 1)

    def test_review_flag_is_a_notice_and_reviewed_posting_is_clean(self):
        invoice = self.invoice()
        _, result = self.credit([{'invoice_id': invoice, 'amount': 3000}])
        self.assertTrue(next(row for row in self.items() if row['id'] == result['credit_id'])['needs_review'])

        income = next(row for row in self.pc.get('/api/accounting/state')[1]['accounts']
                      if row['account_type'] == 'income' and not row['grouping'] and row['active'])
        party = self.pc.post('/api/accounting/parties', {'op_id': uuid4().hex, 'name': 'Synthetic customer',
            'kind': 'customer', 'contact': 'Only contact'})[1]
        self.pc.post('/api/accounting/parties/link', {'op_id': uuid4().hex,
            'source_value': 'Synthetic customer', 'party_id': party['id']})
        reviewed_invoice = self.invoice(5000, 'INV-REVIEWED')
        _, reviewed = self.credit([{'invoice_id': reviewed_invoice, 'amount': 1000}],
                                  amount=1000, income_account_id=income['id'])
        row = next(row for row in self.items() if row['id'] == reviewed['credit_id'])
        self.assertFalse(row['needs_review'], 'reviewed income and party clear the flag')
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            posted = [j for j in self.journals(conn)
                      if j['source_kind'] == 'credit' and j['source_id'] == reviewed['credit_id']]
            self.assertFalse(posted[0]['needs_review'])
        self.assertEqual(self.pc.post(self.receipts, {'op_id': uuid4().hex, 'invoice_id': invoice,
            'amount': 7000, 'receipt_date': '2026-11-12', 'reference': 'R'})[0], 200,
            'the notice never blocks recording a receipt')

    def test_reverse_and_archive_compensate_the_journal(self):
        invoice = self.invoice()
        _, result = self.credit([{'invoice_id': invoice, 'amount': 3000}], amount=3000)
        credit_id = result['credit_id']
        self.assertEqual(self.invoice_row(invoice)['outstanding'], 7000)
        reverse = {'op_id': uuid4().hex, 'credit_id': credit_id}
        code, applied, _ = self.pc.post(self.correction_url('reverse'), reverse)
        self.assertEqual(code, 200, applied)
        self.assertEqual(self.pc.post(self.correction_url('reverse'), reverse)[1], applied, 'replay is stable')
        row = next(row for row in self.items() if row['id'] == credit_id)
        self.assertEqual(row['status'], 'reversed')
        self.assertEqual(self.invoice_row(invoice)['credited'], 0, 'reversal releases the allocation')
        self.assertEqual(self.invoice_row(invoice)['outstanding'], 10000)

        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertIn('credit_reversal', kinds)
            lines = conn.execute('SELECT sum(debit) d,sum(credit) c FROM journal_lines').fetchone()
            self.assertEqual(lines['d'], lines['c'])
        self.assertEqual(self.pc.post(self.correction_url('reverse'), {'op_id': uuid4().hex, 'credit_id': credit_id})[0], 400,
                         'an already reversed credit cannot be reversed again')

        code, archived, _ = self.pc.post(self.correction_url('archive'), {'op_id': uuid4().hex,
            'credit_id': credit_id, 'confirmed': True})
        self.assertEqual(code, 200, archived)
        self.assertEqual(next(row for row in self.items() if row['id'] == credit_id)['status'], 'archived')

    def test_party_ledger_shows_credit_and_reversal_once(self):
        invoice = self.invoice()
        _, result = self.credit([{'invoice_id': invoice, 'amount': 3000}], amount=3000)
        credit_id = result['credit_id']
        rows = self.pc.get('/api/accounting/party-ledger')[1]['rows']
        credits = [row for row in rows if row['source_id'] == credit_id]
        self.assertEqual(len(credits), 1)
        self.assertEqual((credits[0]['kind'], credits[0]['balance']), ('credit', -3000))
        self.assertTrue(credits[0]['posted'])
        self.pc.post(self.correction_url('reverse'),
                     {'op_id': uuid4().hex, 'credit_id': credit_id})
        rows = self.pc.get('/api/accounting/party-ledger')[1]['rows']
        reversals = [row for row in rows if row['source_id'] == credit_id and row['kind'] == 'credit_reversal']
        self.assertEqual(len(reversals), 1)
        self.assertEqual(reversals[0]['balance'], 3000)

    def test_backup_merge_is_opt_in_and_idempotent(self):
        folder = str(self.pc.home / 'credit-merge-fixtures')
        baseline = self.pc.post('/api/backup/save', {'folder': folder})[1]['path']
        invoice = self.invoice()
        _, applied = self.credit([{'invoice_id': invoice, 'amount': 3000}], amount=3000)
        before = self.ledger()
        incoming = self.pc.post('/api/backup/save', {'folder': folder})[1]['path']

        def inspect(path):
            code, result, _ = self.pc.post('/api/restore/inspect-path', {'path': path})
            self.assertEqual(code, 200, result)
            return result

        def restore(preview, mode='merge', **flags):
            code, result, _ = self.pc.post('/api/restore/apply', {'token': preview['token'],
                'mode': mode, **flags})
            self.assertEqual(code, 200, result)
            return result

        restore(inspect(baseline), 'replace')
        self.assertEqual(self.items(), [])
        preview = inspect(incoming)
        self.assertEqual(preview['plan']['credits'],
                         {'credit_notes': 1, 'credit_allocations': 1, 'shared_ids': 0})
        result = restore(preview, include_receivables=True, include_accounting=True)
        self.assertEqual(self.items(), [], 'credits stay out unless explicitly included')
        self.assertEqual(self.invoice_row(invoice)['credited'], 0)

        result = restore(inspect(incoming), include_receivables=True, include_accounting=True,
                         include_credits=True)
        self.assertEqual((result['credits_added'], result['credit_allocations_added']), (1, 1))
        self.assertEqual(self.invoice_row(invoice)['credited'], 3000)
        self.assertEqual(self.ledger(), before, 'restore never changes register expenses')

        repeated = restore(inspect(incoming), include_receivables=True, include_accounting=True,
                           include_credits=True)
        self.assertEqual((repeated['credits_added'], repeated['credits_already_here']), (0, 1))
        self.assertEqual(len(self.items()), 1)

        self.pc.post(self.correction_url('reverse'),
                     {'op_id': uuid4().hex, 'credit_id': applied['credit_id']})
        conflict = restore(inspect(incoming), include_receivables=True, include_accounting=True,
                           include_credits=True)
        self.assertEqual(conflict['credits_conflicted'], 1, 'local reversal is kept on conflict')


if __name__ == '__main__':
    unittest.main()
