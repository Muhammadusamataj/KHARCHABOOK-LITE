"""Backup Merge of accounting: a journal is never copied with a line whose account could not come."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import store, accounting  # noqa: E402


class MergeAccountConflicts(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb-merge-accounts-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.A, self.B = self.tmp / 'a.sqlite3', self.tmp / 'b.sqlite3'
        for d in (self.A, self.B):
            store.migrate(d, self.tmp / 'safety', 'test')

    def test_a_journal_whose_account_conflicts_is_not_half_copied(self):
        with store.connect(self.A) as a:
            accounting.ensure_defaults(a)
            custom = accounting.create_account(a, {
                'name': 'Incoming custom', 'account_type': 'expense', 'normal_balance': 'debit',
                'parent_id': accounting.account_by_key(a, 'expenses')['id'], 'grouping': False}, 'test')
            cash = accounting.account_by_key(a, 'cash_in_hand')
            jid = accounting.post_journal(
                a, 'test_source', 'one', '2026-11-01', 'Test', None, None,
                [{'account_id': custom['id'], 'debit': 500, 'credit': 0},
                 {'account_id': cash['id'], 'debit': 0, 'credit': 500}])['id']
        with store.connect(self.B) as b:
            accounting.ensure_defaults(b)
            local = accounting.create_account(b, {
                'name': 'Local custom', 'account_type': 'expense', 'normal_balance': 'debit',
                'parent_id': accounting.account_by_key(b, 'expenses')['id'], 'grouping': False}, 'test')
            self.assertEqual(local['code'], custom['code'], 'the test needs a code conflict')
            self.assertNotEqual(local['id'], custom['id'])
        cur, inc = store.connect(self.B), store.connect(self.A)
        try:
            cur.execute('BEGIN IMMEDIATE')
            accounting.merge(cur, inc)
            cur.commit()
        finally:
            cur.close()
            inc.close()
        with store.connect(self.B) as b:
            journal = b.execute('SELECT id FROM journals WHERE id=?', (jid,)).fetchone()
            dangling = b.execute('SELECT account_id FROM journal_lines WHERE journal_id=?'
                                 ' AND account_id NOT IN (SELECT id FROM accounts)', (jid,)).fetchall()
        self.assertEqual(dangling, [], 'no journal line may point at an account that is not here')
        self.assertIsNone(journal, 'the whole journal is skipped, not half copied')


if __name__ == '__main__':
    unittest.main()
