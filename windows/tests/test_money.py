"""People + money (2.7.19): money received, project picture, monthly reminders, people answer.
Disposable data. Money received is not an accounting posting: entries and journals must not change."""
import datetime, sys, unittest, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env, add   # noqa: E402


class Money(unittest.TestCase):
    def setUp(self):
        self.e = Env('money'); self.addCleanup(self.e.close)
        self.plot = self.e.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot', 'opening': 19100000})[1]['id']
        self.home = self.e.post('/api/ledgers', {'name': 'Home', 'type': 'general', 'opening': 0})[1]['id']

    def test_funds_add_update_remove_with_history_and_no_posting(self):
        e, lid = self.e, self.plot
        add(e, lid, 'Cement', 62500, date='2026-11-10', category='Material')
        journals_before = e.get('/api/accounting/journals')[1]
        st, r, _ = e.post(f'/api/funds?ledger={lid}', {'op': 'add', 'item': {'date': '2026-11-01', 'amount': 500000, 'source': 'Abbu', 'note': 'first'}})
        self.assertEqual(st, 200, r)
        self.assertEqual((r['received'], r['spent'], r['balance']), (500000, 62500, 437500))
        fid = r['items'][0]['id']
        r = e.post(f'/api/funds?ledger={lid}', {'op': 'update', 'item': {'id': fid, 'date': '2026-11-01', 'amount': 600000, 'source': 'Abbu'}})[1]
        self.assertEqual(r['balance'], 537500)
        r = e.post(f'/api/funds?ledger={lid}', {'op': 'remove', 'item': {'id': fid}})[1]
        self.assertEqual((r['received'], r['items']), (0, []))
        hist = [h for h in e.get(f'/api/history?ledger={lid}')[1]['items'] if h['entity'] == 'funds']
        self.assertEqual([h['action'] for h in hist], ['delete', 'update', 'create'], 'every change is in History')
        self.assertEqual(e.get('/api/accounting/journals')[1], journals_before, 'money received posts nothing')
        for bad in ({'date': 'x', 'amount': 5, 'source': 'A'}, {'date': '2026-11-01', 'amount': 0, 'source': 'A'},
                    {'date': '2026-11-01', 'amount': 5, 'source': ''}, {'date': '2026-11-01', 'amount': 2.5, 'source': 'A'}):
            self.assertEqual(e.post(f'/api/funds?ledger={lid}', {'op': 'add', 'item': bad})[0], 400, bad)
        self.assertEqual(e.post(f'/api/funds?ledger={lid}', {'op': 'remove', 'item': {'id': 'nope'}})[0], 400)
        self.assertEqual(e.post('/api/funds?ledger=nope', {'op': 'add', 'item': {'date': '2026-11-01', 'amount': 5, 'source': 'A'}})[0], 400)

    def test_project_picture_and_estimate(self):
        e, lid = self.e, self.plot
        fee = add(e, lid, 'Stamp duty', 282000, date='2026-03-05', category='Registry', plot_acquisition=True)
        add(e, lid, 'STEEL 15 TON @ 235,000', 3525000, date='2026-11-22', category='Material')
        add(e, lid, 'Weekly Labour', 30000, date='2026-10-22', category='Labour')
        p = e.get(f'/api/project-picture?ledger={lid}')[1]
        self.assertEqual((p['plot_price'], p['acquisition'], p['construction']), (19100000, 282000, 3555000))
        self.assertEqual(p['total'], 19100000 + 282000 + 3555000)
        self.assertEqual([h['head'] for h in p['heads']], ['Material', 'Labour'], 'plot fees are not construction heads')
        self.assertEqual([m['month'] for m in p['months']], ['2026-10', '2026-11'])
        p = e.post(f'/api/project-estimate?ledger={lid}', {'amount': 7110000})[1]
        self.assertEqual((p['estimate'], p['estimate_used']), (7110000, 50.0))
        self.assertEqual(e.post(f'/api/project-estimate?ledger={lid}', {'amount': -5})[0], 400)
        p = e.post(f'/api/project-estimate?ledger={lid}', {'amount': None})[1]
        self.assertIsNone(p['estimate'])
        self.assertTrue(any(h['entity'] == 'project_estimate' for h in e.get(f'/api/history?ledger={lid}')[1]['items']))
        g = e.get(f'/api/project-picture?ledger={self.home}')[1]
        self.assertEqual((g['plot_price'], g['acquisition']), (0, 0), 'a general register has no plot figures')

    def test_monthly_candidates_and_reminder(self):
        e, h = self.e, self.home
        for d in ('2026-09-10', '2026-10-10', '2026-11-11'):
            add(e, h, 'School fee', 46500, date=d, category='Education')
        add(e, h, 'Electricity bill', 3200, date='2026-10-12', category='Utilities')
        add(e, h, 'Electricity bill', 9800, date='2026-11-12', category='Utilities')          # varies too much: not fixed
        add(e, h, 'Laptop', 150000, date='2026-11-01', category='Office')                    # once only
        c = e.get('/api/monthly-candidates')[1]['items']
        self.assertEqual([x['description'] for x in c], ['School fee'])
        self.assertEqual((c[0]['amount'], c[0]['day'], len(c[0]['months'])), (46500, 10, 3))
        entries_before = e.get('/api/ledger/' + h)[1]['items']
        st, r, _ = e.post('/api/monthly-reminder', {'candidate': c[0]})
        self.assertEqual(st, 200, r)
        rec = e.get('/api/recurring')[1]
        items = rec.get('items') or rec.get('entries') or []
        self.assertEqual(len(items), 1); self.assertEqual(items[0]['amount'], 46500); self.assertTrue(items[0]['active'])
        self.assertEqual(e.get('/api/ledger/' + h)[1]['items'], entries_before, 'a reminder posts nothing by itself')
        self.assertEqual(e.get('/api/monthly-candidates')[1]['items'], [], 'no longer offered once it has a reminder')

    def test_people_answer_and_names(self):
        e = self.e
        add(e, self.plot, 'Bricks', 12000, date='2026-11-20', category='Material', supplier={'name': 'Ali Traders'})
        add(e, self.plot, 'Cement', 62500, date='2026-11-21', category='Material', supplier={'name': 'Ali Traders'})
        add(e, self.home, 'Plumbing', 8000, date='2026-11-22', category='Labour', supplier={'name': 'Mistri Aslam'})
        add(e, self.home, 'Milk', 3000, date='2026-11-22', category='Groceries')
        r = e.get('/api/ask?q=' + urllib.parse.quote('kis ko kitna diya'))[1]
        self.assertEqual(r['kind'], 'people')
        self.assertEqual([(p['name'], p['amount'], p['count']) for p in r['people']], [('Ali Traders', 74500, 2), ('Mistri Aslam', 8000, 1)])
        self.assertEqual(r['unnamed'], 1)
        self.assertIn('Paid to', r['explain'][0])
        self.assertEqual(e.get('/api/ask?q=paid%20to')[1]['kind'], 'people')
        self.assertEqual(e.get('/api/ask?q=ali%20traders')[1]['amount'], 74500, 'a name finds that person\'s entries')
        self.assertEqual(e.get('/api/people/names')[1]['names'][:2], ['Ali Traders', 'Mistri Aslam'])


if __name__ == '__main__':
    unittest.main()
