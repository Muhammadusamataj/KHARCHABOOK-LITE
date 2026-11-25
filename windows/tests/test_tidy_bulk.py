"""Tidy / Needs Attention bulk actions (2.7.19): dismiss several checks, weak head guesses stay unticked,
mark several entries 'receipt not required' in one batch. Nothing here changes an entry's figures."""
import sys, unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env, add   # noqa: E402
import tidy                          # noqa: E402


class TidyBulk(unittest.TestCase):
    def test_dismiss_many_validates_caps_and_is_idempotent(self):
        e = Env('tidy-many'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Home', 'type': 'general', 'opening': 0})[1]['id']
        a = add(e, lid, 'Stamp', 0, date='2026-11-01'); b = add(e, lid, 'Fee', 0, date='2026-11-02')
        keys = ['zero:' + a, 'zero:' + b]
        self.assertTrue(set(keys) <= {c['key'] for c in e.get('/api/tidy')[1]['checks']})
        st, r, _ = e.post('/api/tidy/dismiss', {'keys': keys})
        self.assertEqual((st, r['count']), (200, 2))
        self.assertFalse(set(keys) & {c['key'] for c in e.get('/api/tidy')[1]['checks']})
        self.assertEqual(e.post('/api/tidy/dismiss', {'keys': keys})[1]['count'], 0, 'repeat adds nothing')
        self.assertEqual(e.post('/api/tidy/dismiss', {'keys': []})[0], 400)
        self.assertEqual(e.post('/api/tidy/dismiss', {'keys': ['zero:' + a, 'drop table']})[0], 400)
        self.assertEqual(e.post('/api/tidy/dismiss', {'keys': ['zero:x%d' % i for i in range(501)]})[0], 400)
        self.assertEqual(e.post('/api/tidy/dismiss', {'key': 'zero:' + a})[0], 200, 'single dismiss still works')

    def test_similar_word_guess_is_weak(self):
        hist = {'zubair khata': Counter({'Material': 3})}   # no dictionary word: only a shared name
        head, why = tidy.suggest('Zubair visit', 'plot', hist)
        self.assertEqual(head, 'Material')
        self.assertTrue(why.startswith('similar to past'))
        e = Env('tidy-weak'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Plot 9', 'type': 'plot', 'opening': 0})[1]['id']
        for i in range(3):
            add(e, lid, 'Zubair khata', 1000 + i, date='2026-11-0%d' % (i + 1), category='Material')
        add(e, lid, 'Zubair visit', 500, date='2026-11-05', category='Miscellaneous')
        row = next(h for h in e.get('/api/tidy')[1]['heads'] if h['description'] == 'Zubair visit')
        self.assertEqual((row['suggested'], row['weak']), ('Material', True))

    def test_receipt_not_required_many_one_batch_and_tidy_skips_them(self):
        e = Env('receipt-many'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Plot 9', 'type': 'plot', 'opening': 0})[1]['id']
        other = e.post('/api/ledgers', {'name': 'Home', 'type': 'general', 'opening': 0})[1]['id']
        a = add(e, lid, 'Labour cash', 30000, date='2026-11-01', category='Labour')
        b = add(e, lid, 'Labour cash 2', 25000, date='2026-11-02', category='Labour')
        x = add(e, other, 'Rent', 40000, date='2026-11-02', category='Rent')
        before = e.get('/api/ledger/' + lid)[1]
        self.assertEqual({c['entries'][0]['id'] for c in e.get('/api/tidy')[1]['checks'] if c['kind'] == 'receipt'} >= {a, b}, True)
        st, r, _ = e.req('PUT', f'/api/receipt-policy?ledger={lid}', {'ids': [a, b], 'not_required': True})
        self.assertEqual((st, r['changed']), (200, 2))
        receipt_ids = {c['entries'][0]['id'] for c in e.get('/api/tidy')[1]['checks'] if c['kind'] == 'receipt'}
        self.assertFalse({a, b} & receipt_ids, 'Tidy no longer flags entries marked receipt not required')
        hist = [h for h in e.get(f'/api/history?ledger={lid}')[1]['items'] if h['entity'] == 'receipt_policy']
        self.assertEqual(len(hist), 2); self.assertEqual(len({h['batch'] for h in hist}), 1, 'one batch')
        self.assertEqual(e.get('/api/ledger/' + lid)[1], before, 'entries and figures unchanged')
        self.assertEqual(e.req('PUT', f'/api/receipt-policy?ledger={lid}', {'ids': [a, x], 'not_required': True})[0], 400, 'other register refused')
        self.assertEqual(e.req('PUT', f'/api/receipt-policy?ledger={lid}', {'ids': [a], 'not_required': 'yes'})[0], 400)
        self.assertEqual(e.req('PUT', f'/api/receipt-policy?ledger={lid}', {'ids': [a, b], 'not_required': False})[1]['changed'], 2, 'undo puts them back')
        self.assertEqual(e.req('PUT', f'/api/receipt-policy?ledger={lid}', {'id': a, 'not_required': True})[0], 200, 'single entry route unchanged')


if __name__ == '__main__':
    unittest.main()
