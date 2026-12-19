"""Focused reviewed cash/bank account and transfer tests.

A transfer moves money between two reviewed cash/bank accounts through one
balanced journal, is counted once by replay ID, and never changes a register
expense. A correction posts a compensating reversal instead of rewriting
posted history.
"""
import unittest
from uuid import uuid4

from test_backend import Env


class CashBankTransfers(unittest.TestCase):
    def setUp(self):
        self.pc = Env('cashbank')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {'name': 'Synthetic cash/bank', 'type': 'plot', 'opening': 1000})[1]['id']
        self.accounts = '/api/cashbank/accounts?ledger=' + self.lid
        self.route = '/api/cashbank/transfers?ledger=' + self.lid

    def correction_url(self, action):
        return '/api/cashbank/transfers/' + action + '?ledger=' + self.lid

    def ledger(self):
        return self.pc.get('/api/ledger/' + self.lid)[1]

    def gl_account(self, name, code):
        payload = {'op_id': uuid4().hex, 'name': name, 'account_type': 'asset',
                   'code': code, 'grouping': 0}
        code_no, result, _ = self.pc.post('/api/accounting/accounts', payload)
        self.assertEqual(code_no, 200, result)
        return result['id']

    def cb_account(self, reference='CASH', name='Petty cash', account_type='cash', gl_id=None):
        payload = {'reference': reference, 'name': name, 'account_type': account_type,
                   'account_id': gl_id or self.gl_account('GL ' + reference, '11' + reference.zfill(2))}
        code, result, _ = self.pc.post(self.accounts, payload)
        self.assertEqual(code, 200, result)
        return result

    def pair(self):
        source = self.cb_account('BANK-A', 'Bank A', 'bank', self.gl_account('Bank A GL', '1190'))
        target = self.cb_account('BANK-B', 'Bank B', 'bank', self.gl_account('Bank B GL', '1191'))
        return source, target

    def transfer(self, source, target, amount=2500, **extra):
        payload = {'op_id': uuid4().hex, 'from_account_id': source['id'], 'to_account_id': target['id'],
                   'amount': amount, 'transfer_date': '2026-11-15', 'reference': 'TR-001',
                   'description': 'Move to second account', **extra}
        code, result, _ = self.pc.post(self.route, payload)
        self.assertEqual(code, 200, result)
        self.assertEqual(self.pc.post(self.route, payload)[1], result, 'op_id replay is stable')
        return payload, result

    def items(self):
        return self.pc.get(self.route)[1]['items']

    def test_transfer_posts_balanced_journal_without_touching_expenses(self):
        source, target = self.pair()
        before = self.ledger()
        _, result = self.transfer(source, target, 2500)
        self.assertEqual(self.ledger(), before, 'a transfer never becomes a register expense')

        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            totals = conn.execute('SELECT sum(debit) d,sum(credit) c FROM journal_lines').fetchone()
            self.assertEqual(totals['d'], totals['c'], 'every journal balances')
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertIn('cash_bank_transfer', kinds)
            lines = conn.execute("SELECT a.code,l.debit,l.credit FROM journal_lines l"
                                 " JOIN journals j ON j.id=l.journal_id JOIN accounts a ON a.id=l.account_id"
                                 " WHERE j.source_kind='cash_bank_transfer'").fetchall()
            by_code = {row['code']: (row['debit'], row['credit']) for row in lines}
            self.assertEqual(by_code['1190'], (0, 2500))
            self.assertEqual(by_code['1191'], (2500, 0))
            self.assertEqual(conn.execute('SELECT count(*) FROM expenses').fetchone()[0], 0)

        accounts = {row['reference']: row for row in self.pc.get(self.accounts)[1]['items']}
        self.assertEqual(accounts['BANK-A']['balance'], -2500)
        self.assertEqual(accounts['BANK-B']['balance'], 2500)
        self.assertEqual(len(self.items()), 1, 'one transfer document, counted once')

    def test_reviewed_accounts_distinct_and_amounts_are_enforced(self):
        source, target = self.pair()
        self.assertEqual(self.pc.post(self.route, {'op_id': uuid4().hex,
            'from_account_id': source['id'], 'to_account_id': source['id'],
            'amount': 100, 'transfer_date': '2026-11-15', 'description': 'Same account'})[0], 400,
            'a transfer needs two different accounts')
        self.assertEqual(self.pc.post(self.route, {'op_id': uuid4().hex,
            'from_account_id': source['id'], 'to_account_id': target['id'],
            'amount': -100, 'transfer_date': '2026-11-15', 'description': 'Negative'})[0], 400)
        self.assertEqual(self.pc.post(self.route, {'op_id': uuid4().hex,
            'from_account_id': source['id'], 'to_account_id': target['id'],
            'amount': 100, 'transfer_date': '2026-15-99', 'description': 'Bad date'})[0], 400)

        shared_gl = self.gl_account('Shared cash GL', '1195')
        same_a = self.cb_account('SH-A', 'Shop A', 'cash', shared_gl)
        same_b = self.cb_account('SH-B', 'Shop B', 'cash', shared_gl)
        self.assertEqual(self.pc.post(self.route, {'op_id': uuid4().hex,
            'from_account_id': same_a['id'], 'to_account_id': same_b['id'],
            'amount': 100, 'transfer_date': '2026-11-15', 'description': 'Same GL'})[0], 400,
            'two accounts posting to one account cannot make a real transfer')

        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            conn.execute("DELETE FROM account_mappings WHERE source_kind='cash_account' AND source_value=?",
                         (source['id'],))
        self.assertEqual(self.pc.post(self.route, {'op_id': uuid4().hex,
            'from_account_id': source['id'], 'to_account_id': target['id'],
            'amount': 100, 'transfer_date': '2026-11-15', 'description': 'Unreviewed'})[0], 400,
            'an unreviewed account cannot be a transfer source')

    def test_operation_id_replay_and_single_count(self):
        source, target = self.pair()
        payload, result = self.transfer(source, target, 2500)
        self.assertEqual(self.pc.post(self.route, {**payload, 'amount': 9000})[0], 400,
                         'a reused operation ID with different details is rejected')
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM journals WHERE source_kind=?',
                                          ('cash_bank_transfer',)).fetchone()[0], 1)
            self.assertEqual(conn.execute('SELECT count(*) FROM cash_bank_operations').fetchone()[0], 1)

    def test_reverse_and_archive_compensate_the_journal(self):
        source, target = self.pair()
        _, result = self.transfer(source, target, 2500)
        transfer_id = result['transfer_id']
        reverse = {'op_id': uuid4().hex, 'transfer_id': transfer_id}
        code, applied, _ = self.pc.post(self.correction_url('reverse'), reverse)
        self.assertEqual(code, 200, applied)
        self.assertEqual(self.pc.post(self.correction_url('reverse'), reverse)[1], applied, 'replay is stable')
        row = next(row for row in self.items() if row['id'] == transfer_id)
        self.assertEqual(row['status'], 'reversed')
        accounts = {row['reference']: row for row in self.pc.get(self.accounts)[1]['items']}
        self.assertEqual((accounts['BANK-A']['balance'], accounts['BANK-B']['balance']), (0, 0))

        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertIn('cash_bank_transfer_reversal', kinds)
            totals = conn.execute('SELECT sum(debit) d,sum(credit) c FROM journal_lines').fetchone()
            self.assertEqual(totals['d'], totals['c'], 'reversal keeps the ledger balanced')
        self.assertEqual(self.pc.post(self.correction_url('reverse'), {'op_id': uuid4().hex,
            'transfer_id': transfer_id})[0], 400, 'an already reversed transfer cannot be reversed again')

        code, archived, _ = self.pc.post(self.correction_url('archive'), {'op_id': uuid4().hex,
            'transfer_id': transfer_id, 'confirmed': True})
        self.assertEqual(code, 200, archived)
        self.assertEqual(next(row for row in self.items() if row['id'] == transfer_id)['status'], 'archived')

    def test_backup_merge_is_opt_in_and_idempotent(self):
        folder = str(self.pc.home / 'cashbank-merge-fixtures')
        baseline = self.pc.post('/api/backup/save', {'folder': folder})[1]['path']
        source, target = self.pair()
        _, applied = self.transfer(source, target, 2500)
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
        self.assertEqual(preview['plan']['cashbank'],
                         {'cash_bank_accounts': 2, 'cash_bank_transfers': 1, 'shared_ids': 0})
        restore(preview, include_accounting=True)
        self.assertEqual(self.items(), [], 'cash/bank stays out unless explicitly included')

        result = restore(inspect(incoming), include_accounting=True, include_cashbank=True)
        self.assertEqual((result['cash_bank_accounts_added'], result['cash_bank_transfers_added']), (2, 1))
        self.assertEqual(len(self.items()), 1)
        self.assertEqual(self.ledger(), before, 'restore never changes register expenses')

        repeated = restore(inspect(incoming), include_accounting=True, include_cashbank=True)
        self.assertEqual((repeated['cash_bank_transfers_added'], repeated['cash_bank_transfers_already_here']), (0, 1))
        self.assertEqual(len(self.items()), 1)

        self.pc.post(self.correction_url('reverse'), {'op_id': uuid4().hex,
            'transfer_id': applied['transfer_id']})
        conflict = restore(inspect(incoming), include_accounting=True, include_cashbank=True)
        self.assertEqual(conflict['cash_bank_transfers_conflicted'], 1, 'local reversal is kept on conflict')


if __name__ == '__main__':
    unittest.main()
