"""F6: read-only audit/activity log view over existing append-only history.

The audit log must only read recorded history, never mutate data, never post
accounting, and never invent information. Existing behavior remains unchanged.
"""
import unittest

from test_backend import Env, add   # first: it puts the app folder on sys.path
import store


class AuditLogView(unittest.TestCase):
    def setUp(self):
        self.pc = Env('auditlog')
        self.addCleanup(self.pc.close)
        self.plot = self.pc.post('/api/ledgers', {'name': 'Synthetic audit plot', 'type': 'plot', 'opening': 0})[1]['id']
        self.home = self.pc.post('/api/ledgers', {'name': 'Synthetic audit home', 'type': 'general'})[1]['id']

    def get(self, route):
        code, result, _ = self.pc.get(route)
        self.assertEqual(code, 200, result)
        return result

    def snapshot(self):
        with store.connect(self.pc.home / 'kharchabook.sqlite3') as c:
            return {
                'expenses': c.execute('SELECT COUNT(*) FROM expenses').fetchone()[0],
                'history': c.execute('SELECT COUNT(*) FROM history').fetchone()[0],
                'journals': c.execute('SELECT COUNT(*) FROM journals').fetchone()[0],
                'ledgers': c.execute('SELECT COUNT(*) FROM ledgers').fetchone()[0],
            }

    def test_read_only_over_existing_history(self):
        add(self.pc, self.plot, 'Cement', 1000, date='2026-11-01', category='Material')
        add(self.pc, self.home, 'Tea', 200, date='2026-11-02', category='Food')
        before = self.snapshot()
        data = self.get('/api/accounting/audit-log')
        after = self.snapshot()
        self.assertEqual(before, after, 'audit log view must not mutate any data')
        self.assertGreaterEqual(data['count'], 2)
        self.assertEqual(len(data['items']), data['count'])
        self.assertTrue(data['actions'])
        self.assertTrue(data['entities'])
        item = data['items'][0]
        for key in ('id', 'at', 'action', 'entity', 'summary', 'source'):
            self.assertIn(key, item)
        # newest first by id
        ids = [i['id'] for i in data['items']]
        self.assertEqual(ids, sorted(ids, reverse=True))

    def test_filters_and_search(self):
        add(self.pc, self.plot, 'Bricks for wall', 5000, date='2026-11-03', category='Material')
        add(self.pc, self.home, 'Groceries', 700, date='2026-11-04', category='Food')
        # ledger filter
        plot_only = self.get('/api/accounting/audit-log?ledger=' + self.plot)
        self.assertTrue(plot_only['items'])
        self.assertTrue(all(i.get('ledger_id') == self.plot for i in plot_only['items']))
        # action/entity filters (expense creates exist)
        create = self.get('/api/accounting/audit-log?action=create')
        self.assertTrue(create['items'])
        self.assertTrue(all(i['action'] == 'create' for i in create['items']))
        expense_ent = self.get('/api/accounting/audit-log?entity=expense')
        self.assertTrue(expense_ent['items'])
        self.assertTrue(all(i['entity'] == 'expense' for i in expense_ent['items']))
        # search q (case-insensitive in summary/action/entity/source text)
        found = self.get('/api/accounting/audit-log?q=bricks')
        self.assertTrue(any('Bricks' in (i.get('summary') or '') for i in found['items']))
        none = self.get('/api/accounting/audit-log?q=__no_such_summary_token__')
        self.assertEqual(none['items'], [])
        self.assertEqual(none['count'], 0)
        # from/to by event date (at prefix)
        ranged = self.get('/api/accounting/audit-log?from=2099-01-01&to=2099-12-31')
        self.assertEqual(ranged['count'], 0)

    def test_invalid_inputs_rejected(self):
        bad_ledger = self.pc.get('/api/accounting/audit-log?ledger=does-not-exist')
        self.assertEqual(bad_ledger[0], 400)
        bad_before = self.pc.get('/api/accounting/audit-log?before=abc')
        self.assertEqual(bad_before[0], 400)
        bad_range = self.pc.get('/api/accounting/audit-log?from=2026-12-31&to=2026-01-01')
        self.assertEqual(bad_range[0], 400)


if __name__ == '__main__':
    unittest.main()
