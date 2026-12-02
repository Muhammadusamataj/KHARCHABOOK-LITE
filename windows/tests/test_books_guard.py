"""Books self-check (integrity.py + the guard in app.py), architecture point 1, 2026-12-02.

A change that would make a bill, invoice, transfer, opening balance, payment or credit disagree
with its accounting entries is refused and nothing of it is saved. Normal work is never blocked,
and a difference already in an old book does not block unrelated saves.
Covers deep-audit finding C3 (a document counted twice after a reviewed journal reversal).
"""
import unittest
import uuid

from test_backend import Env   # first: it puts the app folder on sys.path
import integrity
import store


def op():
    return uuid.uuid4().hex


class BooksGuard(unittest.TestCase):
    def setUp(self):
        self.pc = Env('books-guard')
        self.addCleanup(self.pc.close)
        self.lid = self.ok('POST', '/api/ledgers', {'name': 'Plot', 'type': 'plot', 'opening': 0})['id']
        self.home = self.ok('POST', '/api/ledgers', {'name': 'Home', 'type': 'general'})['id']

    def ok(self, method, path, data=None):
        st, r, _ = self.pc.req(method, path, data)
        self.assertIn(st, (200, 201), (method, path, r))
        return r

    def problems(self):
        with store.connect(self.pc.app.DB) as c:
            return integrity.check(c)

    def journals(self, kind):
        return self.ok('GET', '/api/accounting/journals?kind=' + kind)['journals']

    def key_account(self, key):
        with store.connect(self.pc.app.DB) as c:
            return c.execute('SELECT id FROM accounts WHERE system_key=?', (key,)).fetchone()[0]

    def refused(self, path, data):
        before = len(self.journals('journal_reversal'))
        st, r, _ = self.pc.post(path, data)
        self.assertEqual(st, 400, r)
        self.assertIn('Nothing was saved', r['error'])
        self.assertEqual(len(self.journals('journal_reversal')), before, 'a refused change must leave no journal behind')
        self.assertEqual(self.problems(), {})

    def test_everyday_money_work_passes_and_books_stay_clean(self):
        bill = self.ok('POST', f'/api/payables?ledger={self.lid}', {'op_id': op(), 'party': 'Steel Co', 'description': 'Rods',
                                                                    'invoice_date': '2026-11-01', 'amount': 1000})['bill_id']
        self.ok('POST', f'/api/payables/archive?ledger={self.lid}', {'op_id': op(), 'bill_id': bill, 'confirmed': True})
        inv = self.ok('POST', f'/api/receivables?ledger={self.lid}', {'op_id': op(), 'party': 'Buyer', 'description': 'Flat',
                                                                      'invoice_date': '2026-11-01', 'amount': 500})['invoice_id']
        self.ok('POST', f'/api/receivables/archive?ledger={self.lid}', {'op_id': op(), 'invoice_id': inv, 'confirmed': True})
        t = self.transfer()
        self.ok('POST', f'/api/cashbank/transfers/reverse?ledger={self.home}', {'op_id': op(), 'transfer_id': t})
        cash = self.key_account('cash_in_hand')
        for amount in (1000, 1500):
            self.ok('POST', '/api/accounting/opening-balances', {'op_id': op(), 'account_id': cash, 'effective_date': '2026-10-31',
                                                                 'side': 'debit', 'amount': amount})
        self.assertEqual(self.problems(), {})

    def transfer(self):
        cash, bank = self.key_account('cash_in_hand'), self.key_account('bank_account')
        c = self.ok('POST', f'/api/cashbank/accounts?ledger={self.home}', {'account_type': 'cash', 'reference': 'C', 'name': 'Cash', 'account_id': cash})['id']
        b = self.ok('POST', f'/api/cashbank/accounts?ledger={self.home}', {'account_type': 'bank', 'reference': 'B', 'name': 'Bank', 'account_id': bank})['id']
        return self.ok('POST', f'/api/cashbank/transfers?ledger={self.home}', {'op_id': op(), 'from_account_id': b, 'to_account_id': c,
                       'amount': 3000, 'transfer_date': '2026-11-01', 'description': 'ATM'})['transfer_id']

    def test_double_counting_after_a_reviewed_reversal_is_refused(self):
        """A reviewed journal reversal is allowed (2.8.1 design); counting the same document again is not (finding C3).
        Since the C3 follow-up fix the document's own Edit / Reverse / revision no longer reverse a cancelled
        posting again (they succeed without a second reversal); a reversal that would still count a document
        twice, such as reversing an older posting the document already corrected, is refused by the guard."""
        total = lambda kind: len(self.journals(kind))
        # bill: reversal, then an edit reposts once (no second reversal); reversing a superseded posting is refused
        bill = self.ok('POST', f'/api/payables?ledger={self.lid}', {'op_id': op(), 'party': 'Steel Co', 'description': 'Rods',
                                                                    'invoice_date': '2026-11-01', 'amount': 1000})['bill_id']
        j = next(x for x in self.journals('bill') if x['source_id'] == bill)
        self.ok('POST', '/api/accounting/journals/reverse', {'op_id': op(), 'journal_id': j['id'], 'reason': 'test'})
        self.assertEqual(self.problems(), {})
        bill_row = next(r for r in self.ok('GET', f'/api/payables?ledger={self.lid}')['items'] if r['id'] == bill)
        before = total('bill_correction')
        self.ok('POST', f'/api/payables/edit?ledger={self.lid}', {'op_id': op(), 'bill_id': bill, 'party': 'Steel Co',
                                                                  'description': 'Rods', 'invoice_date': '2026-11-01',
                                                                  'amount': 1200, 'revision': bill_row['revision']})
        self.assertEqual(total('bill_correction'), before, 'the cancelled posting is not reversed a second time')
        self.assertEqual(self.problems(), {})
        bill2 = self.ok('POST', f'/api/payables?ledger={self.lid}', {'op_id': op(), 'party': 'Cement Co', 'description': 'Bags',
                                                                     'invoice_date': '2026-11-01', 'amount': 700})['bill_id']
        row = next(r for r in self.ok('GET', f'/api/payables?ledger={self.lid}')['items'] if r['id'] == bill2)
        self.ok('POST', f'/api/payables/edit?ledger={self.lid}', {'op_id': op(), 'bill_id': bill2, 'party': 'Cement Co',
                                                                  'description': 'Bags', 'invoice_date': '2026-11-01',
                                                                  'amount': 800, 'revision': row['revision']})
        old = next(x for x in self.journals('bill') if x['source_id'] == bill2)
        self.refused('/api/accounting/journals/reverse', {'op_id': op(), 'journal_id': old['id'], 'reason': 'already corrected'})
        self.ok('POST', f'/api/payables/archive?ledger={self.lid}', {'op_id': op(), 'bill_id': bill, 'confirmed': True})
        self.assertEqual(self.problems(), {})
        # transfer: reversal, then the transfer's own Reverse only marks it reversed (no second reversal journal)
        t = self.transfer()
        j = next(x for x in self.journals('cash_bank_transfer') if x['source_id'] == t)
        self.ok('POST', '/api/accounting/journals/reverse', {'op_id': op(), 'journal_id': j['id'], 'reason': 'test'})
        before = total('cash_bank_transfer_reversal')
        self.ok('POST', f'/api/cashbank/transfers/reverse?ledger={self.home}', {'op_id': op(), 'transfer_id': t})
        self.assertEqual(total('cash_bank_transfer_reversal'), before, 'the cancelled transfer is not reversed a second time')
        self.assertEqual(self.problems(), {})
        # ...and a transfer reversed on its own screen cannot be cancelled again from the journal register
        first = self.ok('GET', f'/api/cashbank/transfers?ledger={self.home}')['items'][0]
        t2 = self.ok('POST', f'/api/cashbank/transfers?ledger={self.home}', {
            'op_id': op(), 'from_account_id': first['from_account_id'], 'to_account_id': first['to_account_id'],
            'amount': 500, 'transfer_date': '2026-11-02', 'description': 'ATM 2'})['transfer_id']
        self.ok('POST', f'/api/cashbank/transfers/reverse?ledger={self.home}', {'op_id': op(), 'transfer_id': t2})
        j2 = next(x for x in self.journals('cash_bank_transfer') if x['source_id'] == t2)
        self.refused('/api/accounting/journals/reverse', {'op_id': op(), 'journal_id': j2['id'], 'reason': 'again'})
        # opening balance: reversal, then a revision posts the new figure only; reversing a superseded review is refused
        cash = self.key_account('cash_in_hand')
        self.ok('POST', '/api/accounting/opening-balances', {'op_id': op(), 'account_id': cash, 'effective_date': '2026-10-31',
                                                             'side': 'debit', 'amount': 1000})
        j = self.journals('opening_balance')[0]
        self.ok('POST', '/api/accounting/journals/reverse', {'op_id': op(), 'journal_id': j['id'], 'reason': 'test'})
        self.ok('POST', '/api/accounting/opening-balances', {'op_id': op(), 'account_id': cash, 'effective_date': '2026-10-31',
                                                             'side': 'debit', 'amount': 1500})
        self.assertEqual(total('opening_balance_reversal'), 0, 'the cancelled first review is not reversed a second time')
        self.assertEqual(self.problems(), {})
        self.ok('POST', '/api/accounting/opening-balances', {'op_id': op(), 'account_id': cash, 'effective_date': '2026-10-31',
                                                             'side': 'debit', 'amount': 1800})
        second = self.journals('opening_balance')[1]
        self.refused('/api/accounting/journals/reverse', {'op_id': op(), 'journal_id': second['id'], 'reason': 'already revised'})

    def test_deleted_payment_entry_is_compensated_and_allowed(self):
        cash = self.key_account('cash_in_hand')
        self.ok('POST', '/api/accounting/paid-from/default', {'ledger_id': self.lid, 'account_id': cash})
        bill = self.ok('POST', f'/api/payables?ledger={self.lid}', {'op_id': op(), 'party': 'A Traders', 'description': 'Material',
                                                                    'invoice_date': '2026-11-01', 'amount': 1000})['bill_id']
        paid = self.ok('POST', f'/api/payables/settle?ledger={self.lid}', {'op_id': op(), 'bill_id': bill, 'payment_account_id': cash,
                       'expense': {'date': '2026-11-05', 'description': 'Paid A Traders', 'amount': 600}})
        self.ok('DELETE', '/api/expense/' + paid['expense_id'])
        self.assertEqual(self.problems(), {})

    def paid_bill(self, amount=600):
        cash = self.key_account('cash_in_hand')
        self.ok('POST', '/api/accounting/paid-from/default', {'ledger_id': self.lid, 'account_id': cash})
        bill = self.ok('POST', f'/api/payables?ledger={self.lid}', {'op_id': op(), 'party': 'A Traders', 'description': 'Material',
                                                                    'invoice_date': '2026-11-01', 'amount': 1000})['bill_id']
        paid = self.ok('POST', f'/api/payables/settle?ledger={self.lid}', {'op_id': op(), 'bill_id': bill, 'payment_account_id': cash,
                       'expense': {'date': '2026-11-05', 'description': 'Paid A Traders', 'amount': amount}})
        return bill, paid['expense_id'], cash

    def cash_balance(self, cash):
        return self.ok('GET', '/api/accounting/ledger')['balances'].get(cash, 0)

    def delete_history_id(self, eid):
        return max(int(h['id']) for h in self.ok('GET', '/api/history')['items'] if h['action'] == 'delete' and h['entity_id'] == eid)

    def test_restoring_a_deleted_payment_entry_posts_the_payment_again(self):
        """Review 2026-12-02: History restore of a deleted payment entry was refused (and before the guard it left cash wrong)."""
        bill, eid, cash = self.paid_bill()
        self.ok('DELETE', '/api/expense/' + eid)
        self.assertEqual(self.cash_balance(cash), 0)
        self.ok('POST', f'/api/history/{self.delete_history_id(eid)}/restore')
        self.assertEqual(self.cash_balance(cash), -600, 'the restored payment is posted again')
        row = next(r for r in self.ok('GET', f'/api/payables?ledger={self.lid}')['items'] if r['id'] == bill)
        self.assertEqual((row['status'], row['outstanding']), ('partial', 400))
        self.assertEqual(self.problems(), {})
        # delete and restore a second time: still exactly one payment
        self.ok('DELETE', '/api/expense/' + eid)
        self.ok('POST', f'/api/history/{self.delete_history_id(eid)}/restore')
        self.assertEqual(self.cash_balance(cash), -600)
        self.assertEqual(self.problems(), {})

    def test_bulk_delete_undo_of_a_payment_entry_posts_the_payment_again(self):
        bill, eid, cash = self.paid_bill()
        pv = self.ok('POST', '/api/expenses/delete-preview', {'ledger_id': self.lid, 'ids': [eid]})
        r = self.ok('POST', '/api/expenses/delete-selected', {'token': pv['token'], 'count': pv['count'], 'confirmation': 'delete-selected'})
        self.assertEqual(self.cash_balance(cash), 0)
        self.ok('POST', f'/api/batch/{r["batch"]}/undo')
        self.assertEqual(self.cash_balance(cash), -600)
        self.assertEqual(self.problems(), {})

    def test_old_book_backfill_posts_archived_bills_and_dropped_payments_completely(self):
        """Review 2026-12-02: first posting of pre-accounting documents ignored archive/unlink and blocked saves."""
        bill, eid, cash = self.paid_bill()
        old = self.ok('POST', f'/api/payables?ledger={self.lid}', {'op_id': op(), 'party': 'Old Co', 'description': 'Old bill',
                                                                   'invoice_date': '2026-10-01', 'amount': 700})['bill_id']
        self.ok('POST', f'/api/payables/archive?ledger={self.lid}', {'op_id': op(), 'bill_id': old, 'confirmed': True})
        self.ok('DELETE', '/api/expense/' + eid)          # payment entry deleted: link kept, posting compensated
        # make it look like a book from before accounting: no journals for these documents
        with store.connect(self.pc.app.DB) as c:
            sid = c.execute('SELECT id FROM payable_settlements WHERE expense_id=?', (eid,)).fetchone()[0]
            ids = [r[0] for r in c.execute('SELECT id FROM journals WHERE source_id LIKE ? OR source_id LIKE ? OR source_id LIKE ?',
                                           (bill + '%', old + '%', sid + '%'))]
            self.assertGreaterEqual(len(ids), 4)
            for jid in ids:
                c.execute('DELETE FROM journal_lines WHERE journal_id=?', (jid,))
                c.execute('DELETE FROM journals WHERE id=?', (jid,))
        self.assertEqual(self.problems(), {}, 'unposted documents are not checked yet')
        # an unrelated money save that triggers the lazy first posting must not be refused
        other = self.ok('POST', f'/api/payables?ledger={self.lid}', {'op_id': op(), 'party': 'New Co', 'description': 'New',
                                                                     'invoice_date': '2026-11-02', 'amount': 300})['bill_id']
        self.ok('POST', f'/api/payables/archive?ledger={self.lid}', {'op_id': op(), 'bill_id': other, 'confirmed': True})
        st, r, _ = self.pc.post('/api/accounting/backfill', {'op_id': op()})
        self.assertIn(st, (200, 201), r)
        self.assertEqual(self.problems(), {})
        ap = self.key_account('trade_payables')
        self.assertEqual(self.ok('GET', '/api/accounting/ledger')['balances'].get(ap, 0), 1000,
                         'only the open 1000 bill is owed: the archived bill and the dropped payment add nothing')

    def test_saves_that_do_not_touch_money_skip_the_check(self):
        calls = []
        real = integrity.check
        integrity.check = lambda c: calls.append(1) or real(c)
        self.addCleanup(setattr, integrity, 'check', real)
        self.ok('POST', '/api/expenses', {'ledger_id': self.lid, 'date': '2026-11-03', 'description': 'Cement', 'amount': 700})
        self.assertEqual(calls, [], 'a plain register entry does not scan the books')
        self.ok('POST', f'/api/payables?ledger={self.lid}', {'op_id': op(), 'party': 'X', 'description': 'Y',
                                                             'invoice_date': '2026-11-01', 'amount': 100})
        self.assertEqual(len(calls), 1, 'a money change is checked once (no before-scan on a clean book)')

    def test_old_difference_does_not_block_unrelated_work_but_is_reported(self):
        bill = self.ok('POST', f'/api/payables?ledger={self.lid}', {'op_id': op(), 'party': 'Steel Co', 'description': 'Rods',
                                                                    'invoice_date': '2026-11-01', 'amount': 1000})['bill_id']
        # simulate a book damaged by an older version: the bill's payable line was changed directly
        with store.connect(self.pc.app.DB) as c:
            jid = c.execute("SELECT id FROM journals WHERE source_kind='bill' AND source_id=?", (bill,)).fetchone()[0]
            c.execute('UPDATE journal_lines SET debit=900 WHERE journal_id=? AND debit>0', (jid,))
        found = self.problems()
        self.assertEqual(set(found), {'bill:' + bill, 'unbalanced:' + jid})
        self.ok('POST', '/api/expenses', {'ledger_id': self.lid, 'date': '2026-11-03', 'description': 'Cement', 'amount': 700})
        report = self.ok('GET', '/api/accounting/books-check')
        self.assertEqual(report['count'], 2)
        self.assertFalse(report['ok'])

    def test_check_matches_a_clean_new_book(self):
        self.assertEqual(self.problems(), {})
        self.assertEqual(self.ok('GET', '/api/accounting/books-check'), {'ok': True, 'count': 0, 'problems': []})


if __name__ == '__main__':
    unittest.main()
