"""My Pages (Windows 2.8.15): read-only pages from the books, made from the owner's words by the app rules or the
AI when it is on. Every figure comes from compute(); saving a page never changes an entry."""
import datetime
import json
import os
import sys
import unittest
from uuid import uuid4

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_backend import Env, add  # noqa: E402
import pages as P  # noqa: E402
import saathi_ai  # noqa: E402

TODAY = datetime.date(2026, 12, 10)


class FakeCloud:
    def ready(self):
        return 'anthropic', 'claude-test'

    def key(self):
        return 'k'


class Pages(unittest.TestCase):
    def setUp(self):
        self.pc = Env('pages')
        self.addCleanup(self.pc.close)
        app = self.pc.app
        app.SAATHI.today = app.PAGES.today = lambda: TODAY
        app.PAGES.cloud = None
        app.PAGES.server = lambda: None
        self.plot = self.pc.post('/api/ledgers', {'name': 'Plot 9', 'type': 'plot'})[1]['id']
        self.home = self.pc.post('/api/ledgers', {'name': 'Ghar', 'type': 'general'})[1]['id']
        add(self.pc, self.plot, 'Cement 500 bag @1450', 725000, '2026-11-20', category='Material', subcategory='Cement',
            qty=500, unit='bag', rate=1450)
        add(self.pc, self.plot, 'Baber — Excavation', 40000, '2026-12-02', category='Labour',
            note='Stage: Foundation - Excavation')
        add(self.pc, self.plot, 'Sariya 500 kg', 140000, '2026-12-05', category='Material', subcategory='Steel', qty=500,
            unit='kg')
        add(self.pc, self.home, 'Bijli bill', 9000, '2026-12-03', category='Utilities')
        add(self.pc, self.home, 'Bijli bill', 8000, '2026-11-03', category='Utilities')
        # stage figures through the Books Assistant: cement into stock, 100 bags used on the Raft
        sid = uuid4().hex
        call = lambda act, **kw: self.pc.post(f'/api/saathi/{act}?ledger={self.plot}', {'session': sid, **kw})[1]
        gaps = self.pc.get('/api/saathi/gaps?ledger=' + self.plot)[1]['gaps']
        stock = next(g for g in gaps if g['kind'] == 'stock')
        view = call('add', rows=stock['fix'])
        call('save', token=view['token'])
        sid = uuid4().hex
        view = call('say', text='100 bori cement raft pe lagi')
        self.assertTrue(view['token'], view)
        call('save', token=view['token'])
        self.books = self.snapshot()

    def snapshot(self):
        with self.pc.app.connection() as c:
            return [tuple(r) for r in c.execute('SELECT id,date,description,amount,qty,unit,category FROM expenses ORDER BY id')]

    def preview(self, text, **kw):
        st, r, _ = self.pc.post('/api/pages/preview', {'text': text, **kw})
        self.assertEqual(st, 200, r)
        return r

    def test_stage_page_from_construction_stock(self):
        r = self.preview('cement ka stage-wise hisaab', ledger=self.plot)
        self.assertEqual((r['spec']['source'], r['spec']['measure'], r['spec']['items']), ('stages', 'qty', ['Cement']))
        raft = next(g for g in r['page']['groups'] if g['label'] == 'Raft')
        self.assertEqual((raft['value'], raft['unit'], raft['amount']), (100, 'bag', 145000))
        self.assertEqual(r['via'], 'app ke qaide')

    def test_register_pages_by_category_month_person(self):
        r = self.preview('is mahine ka kharcha category wise')
        self.assertEqual(r['spec']['period'], 'this_month')
        self.assertEqual([(g['label'], g['value']) for g in r['page']['groups']],
                         [('Material', 140000), ('Labour', 40000), ('Utilities', 9000)])
        self.assertTrue(r['page']['spec']['chart'])
        r = self.preview('bijli bill har mahine', ledger=self.home)
        self.assertEqual((r['spec']['words'], r['spec']['stages']), (['bijli', 'bill'], []))
        self.assertEqual([(g['label'], g['value']) for g in r['page']['groups']], [('Nov 2026', 8000), ('Dec 2026', 9000)])
        r = self.preview('Baber ko kitne diye')
        self.assertEqual((r['page']['total']['value'], r['spec']['words']), (40000, ['baber']))
        r = self.preview('Show spending by register this month')
        self.assertEqual(r['spec']['lang'], 'en')
        self.assertIn('this month', r['page']['title'])
        self.assertEqual([(g['label'], g['value']) for g in r['page']['groups']], [('Plot 9', 180000), ('Ghar', 9000)])

    def test_save_open_remove_never_touch_the_entries(self):
        spec = self.preview('kitni bori cement aayi', ledger=self.plot)['spec']
        st, saved, _ = self.pc.post('/api/pages/save', {'spec': {**spec, 'title': 'Cement aayi'}})
        self.assertEqual(st, 200, saved)
        pages = self.pc.get('/api/pages')[1]['pages']
        self.assertEqual([p['title'] for p in pages], ['Cement aayi'])
        page = self.pc.get('/api/pages/open?id=' + saved['id'])[1]
        self.assertEqual((page['total']['value'], page['total']['unit']), (500, 'bag'))
        other = self.pc.post('/api/pages/save', {'spec': self.preview('pichle mahine ka kharcha')['spec']})[1]
        self.pc.post('/api/pages/move', {'id': other['id'], 'step': -1})
        self.assertEqual([p['id'] for p in self.pc.get('/api/pages')[1]['pages']], [other['id'], saved['id']])
        self.assertEqual(self.pc.post('/api/pages/remove', {'id': saved['id']})[0], 200)
        self.assertEqual(self.pc.get('/api/pages/open?id=' + saved['id'])[0], 404)
        self.assertEqual(self.snapshot(), self.books)
        self.assertEqual(self.pc.post('/api/pages/preview', {'text': '  '})[0], 400)

    def test_ai_page_is_checked_and_sees_no_books(self):
        seen = {}

        def fake(key, model, body, system=None, schema=None):
            seen['body'] = json.loads(body)
            seen['schema'] = schema
            return {'title': 'Kharcha category-wise', 'source': 'register', 'period': 'custom', 'from': '2026-12-01',
                    'to': '2026-12-31', 'categories': ['Material', 'Hacked'], 'subcategories': [], 'items': ['Sona'],
                    'stages': ['Moon'], 'words': ['mistri', 'secret'], 'group': 'subcategory', 'measure': 'amount',
                    'chart': True, 'entries': False, 'top': 0}
        app = self.pc.app
        app.PAGES.cloud, app.PAGES.ai_call = FakeCloud(), fake
        r = self.preview('december mein material ka kharcha sub category wise, mistri wala bhi')
        spec = r['spec']
        self.assertEqual(r['via'], saathi_ai.PROVIDERS['anthropic'])
        self.assertEqual((spec['categories'], spec['items'], spec['stages'], spec['words']), (['Material'], [], [], ['mistri']))
        self.assertEqual(seen['schema']['required'][0], 'title')
        sent = json.dumps(seen['body'])
        for private in ('Plot 9', 'Ghar', 'Baber', '725000', '140000', 'Bijli'):
            self.assertNotIn(private, sent)
        # the AI fails: the rules' page stands and says why
        def broken(*a, **k):
            raise saathi_ai.AIError('offline')
        app.PAGES.ai_call = broken
        r = self.preview('is mahine ka kharcha category wise')
        self.assertEqual(r['via'], 'app ke qaide')
        self.assertIn('offline', r['page']['notes'][0])
        self.assertEqual(r['page']['total']['value'], 189000)

    def test_phone_list_carries_stage_figures(self):
        spec = self.preview('cement ka stage-wise hisaab', ledger=self.plot)['spec']
        self.pc.post('/api/pages/save', {'spec': spec})
        self.pc.post('/api/pages/save', {'spec': self.preview('is mahine ka kharcha')['spec']})
        with self.pc.app.connection() as c:
            out = P.for_phone(c, TODAY)['pages']
        self.assertEqual([bool(p['snapshot']) for p in out], [True, False])
        self.assertEqual(out[0]['snapshot']['groups'][0]['value'], 100)
        # over the sealed phone sync, as the phone asks for it
        from test_sync import Phone
        self.pc.app.update_settings(lambda s: s.setdefault('lan', {}).update(enabled=True))
        phone = Phone(self.pc, 'Pages phone')
        self.assertEqual(phone.pair()[0], 200)
        status, got = phone.call('pages_list', {})
        self.assertEqual(status, 200, got)
        self.assertEqual([p['spec']['title'] for p in got['pages']], [p['spec']['title'] for p in out])
        self.assertEqual(self.snapshot(), self.books)


class AiSpec(unittest.TestCase):
    def test_list_fields_from_the_ai_must_really_be_lists_of_strings(self):
        import pages_ai
        known = {'categories': ['Material'], 'subcategories': [], 'stages': [['Foundation', 'Raft']], 'ledgers': []}
        out = pages_ai.check({'title': 'x', 'words': 'cement', 'categories': 'Material', 'stages': 'Raft'},
                             'cement 50 bags raft', known, {'ledgers': []})
        self.assertEqual(out['words'], [], 'a string is not a list of words (no single letters)')
        self.assertEqual(out['categories'], [])
        self.assertEqual(out['stages'], [])


class Spec(unittest.TestCase):
    def test_normalize_keeps_only_known_values(self):
        s = P.normalize({'source': 'sql', 'group': 'drop table', 'measure': 'x', 'period': 'custom', 'from': '2026-12-31',
                         'to': '2026-12-01', 'items': ['sariya', 'gold'], 'top': '999', 'evil': 1, 'words': ['A' * 99]})
        self.assertEqual((s['source'], s['group'], s['measure'], s['items'], s['top']), ('register', 'none', 'amount', ['Steel'], 50))
        self.assertEqual((s['from'], s['to']), ('2026-12-01', '2026-12-31'))
        self.assertNotIn('evil', s)
        self.assertEqual(len(s['words'][0]), 40)

    def test_periods(self):
        spec = lambda p: P.normalize({'period': p})
        self.assertEqual(P.date_range(spec('this_week'), TODAY), ('2026-12-07', '2026-12-13'))
        self.assertEqual(P.date_range(spec('last_month'), TODAY), ('2026-11-01', '2026-11-30'))
        self.assertEqual(P.date_range(spec('last_month'), datetime.date(2026, 1, 5)), ('2025-12-01', '2025-12-31'))
        self.assertEqual(P.date_range(spec('this_year'), TODAY), ('2026-01-01', '2026-12-31'))


if __name__ == '__main__':
    unittest.main()
