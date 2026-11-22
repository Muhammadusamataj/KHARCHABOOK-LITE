"""Recurring entries (rent, salary): template/schedule, explicit confirm only.

Posts real expense entries via existing expense flows in recur-* batches, recorded
in History and reversible (batch undo). Never auto-posted. State in app_meta,
schema 12 unchanged. Additive backup merge only when explicitly included.
"""
import unittest
from datetime import date
from uuid import uuid4

from test_backend import Env, add
import store, recurring


class RecurringEntries(unittest.TestCase):
    def setUp(self):
        self.pc = Env('recurring')
        self.addCleanup(self.pc.close)
        self.home = self.pc.post('/api/ledgers', {'name': 'Synthetic Home', 'type': 'general', 'opening': 0})[1]['id']

    def get(self, route):
        code, result, _ = self.pc.get(route)
        self.assertEqual(code, 200, result)
        return result

    def post(self, route, data, expect=200):
        code, result, _ = self.pc.post(route, data)
        self.assertEqual(code, expect, result)
        return result

    def template(self, **extra):
        data = {'name': 'Rent', 'ledger_id': self.home, 'description': 'Monthly rent',
                'category': 'Rent', 'amount': 5000, 'day': 5, 'active': True}
        data.update(extra)
        return data

    def due_period(self):
        st = self.get('/api/recurring')
        self.assertTrue(st['due'])
        return st['due'][0]['period']

    def history_actions(self):
        return [h['action'] for h in self.get('/api/history')['items']]

    def test_state_save_due_post_idempotent_reversible_and_history(self):
        st = self.get('/api/recurring')
        self.assertEqual(st['items'], [])
        self.assertEqual(st['due'], [])
        self.assertEqual(st['due_count'], 0)
        self.assertTrue(st.get('revision'))

        saved = self.post('/api/recurring', {'revision': st['revision'], 'items': [self.template()]})
        self.assertEqual(len(saved['items']), 1)
        self.assertEqual(saved['due_count'], 1)
        self.assertEqual(saved['due'][0]['name'], 'Rent')
        self.assertEqual(saved['due'][0]['ledger_name'], 'Synthetic Home')
        self.assertTrue(saved['due'][0]['period'])
        self.assertTrue(saved['due'][0]['period_label'])

        # stale revision rejected
        stale = self.pc.post('/api/recurring', {'revision': st['revision'], 'items': []})
        self.assertEqual(stale[0], 409, stale)
        self.assertEqual(len(self.get('/api/recurring')['items']), 1, 'stale write must not change state')

        # never silent auto-post: ledger still empty and summary shows due check
        ledger = self.get('/api/ledger/' + self.home)
        self.assertEqual(ledger['items'], [])
        summary = self.get('/api/accounting/summary')
        self.assertEqual(summary['recurring']['count'], 1)
        self.assertTrue(any(c['key'] == 'recurring_due' and c['title'].startswith('Post Rent for ') for c in summary['checks']))
        checks = self.get('/api/accounting/checks')
        self.assertEqual(checks['recurring_due'], 1)
        self.assertTrue(any(m.startswith('Post Rent for ') for m in checks['recurring_messages']))

        period = self.due_period()
        posted = self.post('/api/recurring/post', {'id': saved['items'][0]['id'], 'period': period})
        self.assertEqual(posted['due_count'], 0)
        self.assertEqual(posted['posted']['name'], 'Rent')
        self.assertEqual(posted['posted']['period'], period)
        self.assertEqual(posted['posted']['ledger_name'], 'Synthetic Home')
        self.assertTrue(posted['posted']['batch'].startswith('recur-'))

        ledger = self.get('/api/ledger/' + self.home)
        self.assertEqual(len(ledger['items']), 1)
        item = ledger['items'][0]
        self.assertEqual(item['amount'], 5000)
        self.assertEqual(item['description'], 'Monthly rent')
        self.assertEqual(item['date'], period + '-05')

        actions = self.history_actions()
        self.assertIn('recurring_save', actions)
        self.assertIn('recurring_post', actions)

        # duplicate post for same month rejected
        again = self.pc.post('/api/recurring/post', {'id': saved['items'][0]['id'], 'period': period})
        self.assertEqual(again[0], 400, again)

        # undo batch makes it due again (undone_batch aware), then repost creates a real entry
        batch = posted['posted']['batch']
        with store.connect(self.pc.app.DB) as c:
            c.execute('BEGIN IMMEDIATE')
            undone = store.undo_batch(c, batch, 'test')
        self.assertGreaterEqual(undone, 1)
        st2 = self.get('/api/recurring')
        self.assertEqual(st2['due_count'], 1)
        checks2 = self.get('/api/accounting/checks')
        self.assertEqual(checks2['recurring_due'], 1)

        reposted = self.post('/api/recurring/post', {'id': st2['items'][0]['id'], 'period': period})
        self.assertEqual(reposted['due_count'], 0)
        ledger = self.get('/api/ledger/' + self.home)
        expenses = [e for e in ledger['items'] if e.get('direction') == 'expense']
        self.assertGreaterEqual(len(expenses), 1)
        self.assertEqual(sum(e['amount'] for e in expenses), 5000)

    def test_skip_idempotent_and_blocks_post_for_that_month(self):
        st = self.get('/api/recurring')
        saved = self.post('/api/recurring', {'revision': st['revision'], 'items': [self.template(name='Salary', amount=8000, description='Monthly salary')]})
        period = saved['due'][0]['period']
        rid = saved['items'][0]['id']

        skipped = self.post('/api/recurring/skip', {'id': rid, 'period': period})
        self.assertEqual(skipped['due_count'], 0)
        self.assertEqual(skipped['skipped']['period'], period)
        self.assertIn('recurring_skip', self.history_actions())
        self.assertEqual(self.get('/api/ledger/' + self.home)['items'], [], 'skip must not create an entry')

        # idempotent skip and cannot post after skip
        again = self.post('/api/recurring/skip', {'id': rid, 'period': period})
        self.assertEqual(again['skipped']['period'], period)
        blocked = self.pc.post('/api/recurring/post', {'id': rid, 'period': period})
        self.assertEqual(blocked[0], 400, blocked)

    def test_inactive_future_start_missing_ledger_filtered_and_limit(self):
        st = self.get('/api/recurring')
        items = [
            self.template(name='Off', active=False),
            {**self.template(name='Future', id='fut'), 'start_period': '2099-01'},
            {**self.template(name='NoLedger', id='nol'), 'ledger_id': 'missing-ledger'},
        ]
        saved = self.post('/api/recurring', {'revision': st['revision'], 'items': items})
        self.assertEqual(saved['due_count'], 0)
        self.assertEqual(self.get('/api/accounting/checks')['recurring_due'], 0)

        st2 = self.get('/api/recurring')
        many = [{**self.template(name=f'R{i}', id=f'r{i}', amount=100 + i, day=1)} for i in range(21)]
        bad = self.pc.post('/api/recurring', {'revision': st2['revision'], 'items': many})
        self.assertEqual(bad[0], 400, bad)

        ok = self.post('/api/recurring', {'revision': st2['revision'], 'items': many[:20]})
        self.assertEqual(len(ok['items']), 20)

    def test_restore_merge_additive_no_overwrite_idempotent_unreadable_limit_and_deleted_register(self):
        src = Env('rec-src')
        tgt = Env('rec-tgt')
        self.addCleanup(src.close)
        self.addCleanup(tgt.close)

        slid = src.post('/api/ledgers', {'name': 'Office', 'type': 'general', 'opening': 0})[1]['id']
        st = src.get('/api/recurring')[1]
        src.post('/api/recurring', {'revision': st['revision'], 'items': [{
            'name': 'Rent', 'ledger_id': slid, 'description': 'Office rent', 'category': 'Rent',
            'amount': 9000, 'day': 3, 'active': True
        }]})
        path = src.post('/api/backup/save', {'folder': str(src.home / 'bk')})[1]['path']

        tlid = tgt.post('/api/ledgers', {'name': 'Office', 'type': 'general', 'opening': 0})[1]['id']
        ins = tgt.upload('/api/restore/inspect', path)[1]
        self.assertEqual(ins['plan']['recurring']['new'], 1)

        # not included by default
        r = tgt.post('/api/restore/apply', {'token': ins['token'], 'mode': 'merge'})
        self.assertEqual(r[0], 200, r)
        self.assertEqual(tgt.get('/api/recurring')[1]['items'], [])

        ins2 = tgt.upload('/api/restore/inspect', path)[1]
        r2 = tgt.post('/api/restore/apply', {'token': ins2['token'], 'mode': 'merge', 'include_recurring': True})
        self.assertEqual(r2[0], 200, r2)
        self.assertEqual(r2[1].get('recurring_added'), 1)
        items = tgt.get('/api/recurring')[1]['items']
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['name'], 'Rent')
        self.assertEqual(items[0]['ledger_id'], tlid, 'ledger mapped to target register')

        # idempotent
        ins3 = tgt.upload('/api/restore/inspect', path)[1]
        self.assertEqual(ins3['plan']['recurring']['new'], 0)
        r3 = tgt.post('/api/restore/apply', {'token': ins3['token'], 'mode': 'merge', 'include_recurring': True})
        self.assertEqual(r3[0], 200, r3)
        self.assertEqual(r3[1].get('recurring_added', 0), 0)
        self.assertEqual(len(tgt.get('/api/recurring')[1]['items']), 1)

        # conflict/no overwrite: local changed, incoming different -> kept local
        stt = tgt.get('/api/recurring')[1]
        local_items = stt['items']
        local_items[0]['amount'] = 1111
        tgt.post('/api/recurring', {'revision': stt['revision'], 'items': local_items})
        src2 = Env('rec-src2')
        self.addCleanup(src2.close)
        s2 = src2.post('/api/ledgers', {'name': 'Office', 'type': 'general', 'opening': 0})[1]['id']
        st2 = src2.get('/api/recurring')[1]
        src2.post('/api/recurring', {'revision': st2['revision'], 'items': [{
            'name': 'Rent', 'ledger_id': s2, 'description': 'Office rent', 'category': 'Rent',
            'amount': 2222, 'day': 3, 'active': True
        }]})
        path2 = src2.post('/api/backup/save', {'folder': str(src2.home / 'bk')})[1]['path']
        ins4 = tgt.upload('/api/restore/inspect', path2)[1]
        self.assertEqual(ins4['plan']['recurring']['new'], 0)
        self.assertIn('Rent', ins4['plan']['recurring']['conflicts'])
        r4 = tgt.post('/api/restore/apply', {'token': ins4['token'], 'mode': 'merge', 'include_recurring': True})
        self.assertEqual(r4[0], 200, r4)
        self.assertEqual(r4[1].get('recurring_added', 0), 0)
        self.assertEqual(tgt.get('/api/recurring')[1]['items'][0]['amount'], 1111)

        # unreadable recurring meta in backup
        badsrc = Env('rec-bad')
        badtgt = Env('rec-badt')
        self.addCleanup(badsrc.close)
        self.addCleanup(badtgt.close)
        with store.connect(badsrc.app.DB) as c:
            store.set_meta(c, recurring.KEY, 'not-a-list')
        badpath = badsrc.post('/api/backup/save', {'folder': str(badsrc.home / 'bk')})[1]['path']
        insb = badtgt.upload('/api/restore/inspect', badpath)[1]
        self.assertTrue(insb['plan']['recurring']['unreadable'])
        self.assertEqual(insb['plan']['recurring']['new'], 0)
        rb = badtgt.post('/api/restore/apply', {'token': insb['token'], 'mode': 'merge', 'include_recurring': True})
        self.assertEqual(rb[0], 200, rb)
        self.assertEqual(rb[1].get('recurring_added', 0), 0)
        self.assertTrue(rb[1].get('recurring_unreadable'))

        # limit
        src3 = Env('rec-src3')
        tgt3 = Env('rec-tgt3')
        self.addCleanup(src3.close)
        self.addCleanup(tgt3.close)
        lid3 = src3.post('/api/ledgers', {'name': 'L', 'type': 'general'})[1]['id']
        st3 = src3.get('/api/recurring')[1]
        src3.post('/api/recurring', {'revision': st3['revision'], 'items': [
            {'name': f'R{i}', 'ledger_id': lid3, 'description': 'd', 'category': 'Other', 'amount': 100 + i, 'day': 1, 'active': True}
            for i in range(20)
        ]})
        path3 = src3.post('/api/backup/save', {'folder': str(src3.home / 'bk')})[1]['path']
        tl3 = tgt3.post('/api/ledgers', {'name': 'L', 'type': 'general'})[1]['id']
        stt3 = tgt3.get('/api/recurring')[1]
        tgt3.post('/api/recurring', {'revision': stt3['revision'], 'items': [
            {'name': 'Local', 'ledger_id': tl3, 'description': 'd', 'category': 'Other', 'amount': 50, 'day': 1, 'active': True}
        ]})
        insl = tgt3.upload('/api/restore/inspect', path3)[1]
        self.assertEqual(insl['plan']['recurring']['new'], 19)
        self.assertEqual(insl['plan']['recurring']['at_limit'], 1)
        rl = tgt3.post('/api/restore/apply', {'token': insl['token'], 'mode': 'merge', 'include_recurring': True})
        self.assertEqual(rl[0], 200, rl)
        self.assertEqual(rl[1].get('recurring_added'), 19)
        self.assertEqual(len(tgt3.get('/api/recurring')[1]['items']), 20)

    def test_deleted_register_recurring_restored_only_when_register_restored(self):
        src = Env('rec-del-src')
        tgt = Env('rec-del-tgt')
        self.addCleanup(src.close)
        self.addCleanup(tgt.close)
        lid = src.post('/api/ledgers', {'name': 'OldReg', 'type': 'general', 'opening': 0})[1]['id']
        st = src.get('/api/recurring')[1]
        src.post('/api/recurring', {'revision': st['revision'], 'items': [{
            'name': 'Sub', 'ledger_id': lid, 'description': 'Sub', 'category': 'Other',
            'amount': 300, 'day': 2, 'active': True
        }]})
        path = src.post('/api/backup/save', {'folder': str(src.home / 'bk')})[1]['path']

        # mark as deleted_here in target, register absent
        with store.connect(tgt.app.DB) as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("INSERT INTO history(at,action,entity,entity_id,ledger_id,summary,before,after,batch,source) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (store.now(), 'delete', 'ledger', lid, None, 'deleted', None, None, None, 'test'))

        ins = tgt.upload('/api/restore/inspect', path)[1]
        self.assertEqual(ins['plan']['registers'][0]['match'], 'deleted_here')
        self.assertEqual(ins['plan']['recurring']['new'], 1)
        r = tgt.post('/api/restore/apply', {'token': ins['token'], 'mode': 'merge', 'include_recurring': True})
        self.assertEqual(r[0], 200, r)
        self.assertEqual(r[1].get('recurring_added', 0), 0, 'must not add dangling recurring when register not restored')
        self.assertEqual(tgt.get('/api/recurring')[1]['items'], [])

        ins2 = tgt.upload('/api/restore/inspect', path)[1]
        r2 = tgt.post('/api/restore/apply', {'token': ins2['token'], 'mode': 'merge', 'include_deleted': True, 'include_recurring': True})
        self.assertEqual(r2[0], 200, r2)
        self.assertEqual(r2[1].get('new_registers', 0), 1)
        self.assertEqual(r2[1].get('recurring_added', 0), 1)
        items = tgt.get('/api/recurring')[1]['items']
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['ledger_id'], lid)
        with store.connect(tgt.app.DB) as c:
            self.assertIsNotNone(store.get_ledger(c, lid))


if __name__ == '__main__':
    unittest.main()
