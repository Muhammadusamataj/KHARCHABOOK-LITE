"""2.9.x site tools: budget alerts, the weekly report, numbering entries without a voucher, and what is stuck on a
paired phone. Disposable data only."""
import datetime
import sqlite3
import sys
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_backend import Env, add
from test_sync import Phone


class SiteTools(unittest.TestCase):
    def setUp(self):
        self.e = Env('site-tools')
        self.addCleanup(self.e.close)
        self.plot = self.e.post('/api/ledgers', {'name': 'Tools Plot', 'type': 'plot', 'opening': 0})[1]['id']
        self.home = self.e.post('/api/ledgers', {'name': 'Tools Home', 'type': 'general'})[1]['id']

    def voucher(self, eid):
        with sqlite3.connect(self.e.home / 'kharchabook.sqlite3') as c:
            return c.execute('SELECT voucher FROM expenses WHERE id=?', (eid,)).fetchone()[0]

    def history(self):
        with sqlite3.connect(self.e.home / 'kharchabook.sqlite3') as c:
            return c.execute('SELECT COUNT(*) FROM history').fetchone()[0]

    # ---- budget alerts
    def test_budget_alerts_at_80_and_100_percent(self):
        add(self.e, self.plot, 'Cement', 85000, category='Material')
        add(self.e, self.plot, 'Mistri', 30000, category='Labour')
        put = lambda body: self.e.put('/api/plot-budget?ledger=' + self.plot, body)
        self.assertEqual(put({'scope': 'project', 'target': 1000000})[0], 200)   # 11.5%: no alert
        self.assertEqual(put({'phase': 'Material', 'budget': 100000})[0], 200)   # 85%: near
        self.assertEqual(put({'phase': 'Labour', 'budget': 25000})[0], 200)      # 120%: over
        before = self.history()
        alerts = self.e.get('/api/dashboard')[1]['budget_alerts']
        self.assertEqual([(a['name'], a['level'], a['percent']) for a in alerts],
                         [('Labour', 'over', 120.0), ('Material', 'near', 85.0)], 'over first, then the nearest')
        self.assertEqual(alerts[0]['left'], -5000)
        self.assertEqual(alerts[0]['ledger'], 'Tools Plot')
        self.assertEqual(self.history(), before, 'reading alerts writes nothing')

    def test_overview_writes_nothing_to_the_books(self):
        # The Overview is read while saves run; a write inside it failed as 'database is locked' (found by the e2e suite).
        add(self.e, self.plot, 'Cement', 62500, category='Miscellaneous')
        add(self.e, self.home, 'School fee', 46500, category='Education')
        db = self.e.home / 'kharchabook.sqlite3'
        with sqlite3.connect(db) as c:   # a head the accounts have not seen yet (as after an import or a phone sync)
            c.execute("UPDATE expenses SET category='Shuttering hire' WHERE ledger_id=?", (self.plot,))
        count = lambda: sqlite3.connect(db).execute('SELECT (SELECT COUNT(*) FROM account_mappings), (SELECT COUNT(*) FROM history)').fetchone()
        before = count()
        self.assertEqual(self.e.get('/api/dashboard')[0], 200)
        self.assertEqual(count(), before)
        import budget_alerts, insights_snapshot, store
        c = store.connect(str(db))
        try:
            budget_alerts.alerts(c); insights_snapshot.stages(c)
            self.assertEqual(c.total_changes, 0, 'budget alerts and the Stage Hisaab snapshot only read')
        finally:
            c.rollback(); c.close()

    # ---- weekly report
    def test_weekly_report_covers_monday_to_sunday_with_incomplete_entries(self):
        import weekly_report
        today = datetime.date.today()
        monday, sunday = weekly_report.week_of(today)
        self.assertEqual(monday.weekday(), 0)
        self.assertEqual((sunday - monday).days, 6)
        add(self.e, self.home, 'Bijli bill', 4000, monday.isoformat(), 'V7', category='Utilities')
        add(self.e, self.home, 'Doodh', 900, monday.isoformat())                      # no voucher number
        add(self.e, self.home, 'Last week', 5000, (monday - datetime.timedelta(days=2)).isoformat(), 'V6', category='Food')
        w = self.e.get('/api/weekly-report')[1]
        self.assertEqual((w['from'], w['to']), (monday.isoformat(), sunday.isoformat()))
        home = next(r for r in w['registers'] if r['name'] == 'Tools Home')
        self.assertEqual((home['spent'], home['entries'], home['previous']), (4900, 2, 5000))
        self.assertEqual(home['incomplete_count'], 1)
        self.assertIn('voucher', home['incomplete'][0]['missing'])
        self.assertEqual(home['incomplete'][0]['description'], 'Doodh')
        before = self.e.get('/api/weekly-report?back=1')[1]
        self.assertEqual(before['to'], (monday - datetime.timedelta(days=1)).isoformat())
        self.assertEqual(next(r for r in before['registers'] if r['name'] == 'Tools Home')['spent'], 5000)

    # ---- entries without a voucher number
    def test_missing_vouchers_preview_then_confirm_one_number_per_date(self):
        add(self.e, self.home, 'Had one', 100, '2026-11-01', 'H9')
        a = add(self.e, self.home, 'First', 200, '2026-11-03')
        b = add(self.e, self.home, 'Second same day', 300, '2026-11-03')
        c = add(self.e, self.home, 'Next day', 400, '2026-11-04')
        p = self.e.get('/api/missing-vouchers?ledger=' + self.home)[1]
        self.assertEqual([(r['id'], r['voucher']) for r in p['items']], [(a, 'H10'), (b, 'H10'), (c, 'H11')])
        each = self.e.get('/api/missing-vouchers?ledger=' + self.home + '&mode=each')[1]
        self.assertEqual([r['voucher'] for r in each['items']], ['H10', 'H11', 'H12'])
        # a stale preview is refused and nothing is saved
        stale = [[a, 'H10'], [b, 'H10']]
        st, out = self.e.post('/api/missing-vouchers/assign?ledger=' + self.home, {'mode': 'by_date', 'plan': stale})[:2]
        self.assertNotEqual(st, 200, out)
        self.assertEqual(self.voucher(a), '')
        plan = [[r['id'], r['voucher']] for r in p['items']]
        st, out = self.e.post('/api/missing-vouchers/assign?ledger=' + self.home, {'mode': 'by_date', 'plan': plan})[:2]
        self.assertEqual(st, 200, out)
        self.assertEqual(out, {'saved': 3, 'vouchers': 2})
        self.assertEqual([self.voucher(x) for x in (a, b, c)], ['H10', 'H10', 'H11'])
        self.assertEqual(self.e.get('/api/missing-vouchers?ledger=' + self.home)[1]['items'], [])

    # ---- stuck on a phone
    def test_phone_reports_what_is_stuck_and_the_overview_shows_it(self):
        self.e.app.update_settings(lambda s: s.setdefault('lan', {}).update(enabled=True))
        phone = Phone(self.e, 'Site phone')
        self.assertEqual(phone.pair()[0], 200)
        status, hello = phone.call('hello')
        self.assertEqual(status, 200, hello)
        self.assertIs(hello['phone_attention'], True)
        items = [{'kind': 'receipt', 'description': 'Possession fee', 'register': 'Tools Plot', 'reason': 'Refused'},
                 {'kind': 'voucher', 'description': 'Doodh', 'date': '2026-11-03', 'amount': 900, 'register': 'Tools Home',
                  'reason': 'No voucher number yet'},
                 {'kind': 'nonsense', 'description': 'dropped'}]
        status, out = phone.call('phone_attention', {'items': items, 'total': 2})
        self.assertEqual((status, out), (200, {'status': 'ok'}))
        stuck = self.e.get('/api/dashboard')[1]['phone_attention']
        self.assertEqual([p['name'] for p in stuck], ['Site phone'])
        self.assertEqual([(x['kind'], x['description'], x['amount']) for x in stuck[0]['items']],
                         [('receipt', 'Possession fee', None), ('voucher', 'Doodh', 900)])
        phone.call('phone_attention', {'items': [], 'total': 0})
        self.assertEqual(self.e.get('/api/dashboard')[1]['phone_attention'], [], 'a clean phone clears the list')


if __name__ == '__main__':
    unittest.main()
