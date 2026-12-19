"""Ask KharchaBook + Tidy up. Disposable data written the way real entries are written.
Ask is read-only; Tidy changes only the head of ticked entries, in one undoable batch."""
import datetime, sys, unittest, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env, add   # noqa: E402
import ask, tidy                     # noqa: E402

TODAY = datetime.date(2026, 11, 25)
LEDGERS = [{'id': 'p', 'name': 'Plot 883', 'type': 'plot'}, {'id': 'h', 'name': 'Home', 'type': 'general'}, {'id': 'p2', 'name': 'Plot 12 Bahria', 'type': 'plot'}]


class Understand(unittest.TestCase):
    def u(self, q):
        return ask.understand(q, LEDGERS, TODAY)

    def test_item_period_register(self):
        u = self.u('steel november')
        self.assertEqual((u['kind'], u['item_words'], u['period']['from'], u['period']['to']), ('item', ['steel'], '2026-11-01', '2026-11-30'))
        u = self.u('plot 883 cement')
        self.assertEqual((u['item_words'], u['ledger']['name']), (['cement'], 'Plot 883'))
        u = self.u('bahria transport is mahine')
        self.assertEqual((u['ledger']['name'], u['item_words'], u['period']['label']), ('Plot 12 Bahria', ['transport'], 'This month'))

    def test_roman_urdu_periods_and_ranges(self):
        self.assertEqual(self.u('pichle mahine labour')['period']['from'], '2026-10-01')
        self.assertEqual(self.u('aaj ka kharcha')['period']['from'], '2026-11-25')
        self.assertEqual(self.u('kal')['period']['from'], '2026-11-24')
        r = self.u('steel 1 nov se 20 nov')['period']
        self.assertEqual((r['from'], r['to']), ('2026-11-01', '2026-11-20'))
        self.assertEqual(self.u('cement 2025')['period']['from'], '2025-01-01')
        self.assertEqual(self.u('december cement')['period']['from'], '2025-12-01', 'a month not yet reached this year means last year')

    def test_intents_and_fillers(self):
        self.assertEqual(self.u('head wise')['kind'], 'heads')
        self.assertEqual(self.u('is mahine total kitna hua')['kind'], 'total')
        self.assertEqual(self.u('ali ko kitna dena hai')['kind'], 'owed')
        self.assertEqual(self.u('cement pe kitna kharcha hua')['item_words'], ['cement'])

    def test_synonyms_and_plurals(self):
        self.assertIn('sariya', self.u('steel')['search'])
        self.assertIn('steel', self.u('sariya')['search'])
        self.assertEqual(self.u('bricks')['search'], 'brick, eent, eenten')

    def test_ambiguous_register_word_is_not_a_filter(self):
        self.assertIsNone(self.u('plot cement')['ledger'], '"plot" alone matches two registers')

    def test_quantity_and_rate_from_description(self):
        self.assertEqual(ask.quantity({'description': 'GERA 06 DUMPER', 'qty': 1, 'unit': ''}), (6.0, 'dumper'))
        self.assertEqual(ask.quantity({'description': 'STEEL 15 TON @ 235,000', 'qty': 1, 'unit': ''}), (15.0, 'ton'))
        self.assertEqual(ask.quantity({'description': 'Cement', 'qty': 50, 'unit': 'bags'}), (50.0, 'bag'))
        self.assertEqual(ask.quantity({'description': 'School fee', 'qty': 1, 'unit': ''}), (None, ''))
        self.assertEqual(ask.unit_price({'description': 'Steel @228 3-sutar', 'rate': None}), 228.0)


class Answers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = Env('ask-answers')
        e = cls.e
        cls.plot = e.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot', 'opening': 19100000})[1]['id']
        cls.home = e.post('/api/ledgers', {'name': 'Home', 'type': 'general', 'opening': 0})[1]['id']
        for d, a, day, cat in [('STEEL 15 TON @ 235,000', 3525000, '2026-11-22', 'Material'), ('Steel @228 3-sutar 30 lengths', 42000, '2026-10-16', 'Material'),
                               ('Steel @226 6-sutar 6 lengths', 42391, '2026-11-02', 'Material'), ('GERA 3 DUMPER', 126000, '2026-11-10', 'Material'),
                               ('GERA 06 DUMPER', 252000, '2026-11-22', 'Material'), ('Cement', 62500, '2026-11-22', 'Miscellaneous'),
                               ('Weekly Labour', 30000, '2026-11-22', 'Miscellaneous'), ('Stamp vender fee', 0, '2026-03-05', 'Registry')]:
            add(e, cls.plot, d, a, date=day, category=cat)
        for d, a, day, cat in [('School fee', 46500, '2026-11-10', 'Education'), ('School fee', 46500, '2026-11-10', 'Education'),
                               ('cash transfer to bank acc', 50000, '2026-11-12', 'Miscellaneous')]:
            add(e, cls.home, d, a, date=day, category=cat)

    @classmethod
    def tearDownClass(cls):
        cls.e.close()

    def ask(self, q):
        st, r, _ = self.e.get('/api/ask?q=' + urllib.parse.quote(q))
        self.assertEqual(st, 200, r)
        return r

    def test_item_totals_quantities_and_rates_across_dates(self):
        before = self.e.get('/api/ledger/' + self.plot)[1]
        r = self.ask('steel')
        self.assertEqual((r['kind'], r['count'], r['amount']), ('item', 3, 3609391))
        self.assertEqual(r['quantities'], [{'unit': 'ton', 'qty': 15.0}])
        self.assertEqual([x['price'] for x in r['rates']], [228.0, 226.0, 235000.0])
        self.assertEqual(self.ask('sariya')['amount'], 3609391, 'local spelling finds the same entries')
        g = self.ask('gera')
        self.assertEqual((g['amount'], g['quantities']), (378000, [{'unit': 'dumper', 'qty': 9.0}]))
        self.assertEqual(self.e.get('/api/ledger/' + self.plot)[1], before, 'asking changes nothing')

    def test_period_and_register_filters(self):
        self.assertEqual(self.ask('steel november')['amount'], 3567391)
        self.assertEqual(self.ask('steel 1 nov se 20 nov')['amount'], 42391)
        r = self.ask('home school')
        self.assertEqual((r['understood']['ledger']['name'], r['amount']), ('Home', 93000))

    def test_heads_total_and_nothing(self):
        r = self.ask('head wise')
        self.assertEqual(r['kind'], 'heads')
        self.assertEqual(r['by_head'][0]['head'], 'Material')
        self.assertIn('Head means the category', r['explain'][0])
        self.assertEqual(sum(h['amount'] for h in r['by_head']), r['amount'])
        self.assertEqual(self.ask('xyzzy')['kind'], 'nothing')
        self.assertEqual(self.ask('')['kind'], 'empty')
        o = self.ask('kitna dena hai')
        self.assertEqual((o['kind'], o['amount']), ('owed', 0))
        self.assertIn('Unpaid (udhaar)', o['explain'][0])

    def test_printable_answer(self):
        st, body, h = self.e.get('/ask/print?q=steel')
        self.assertEqual(st, 200); self.assertIn('text/html', h.get('Content-Type'))
        self.assertIn(b'STEEL 15 TON', body); self.assertIn(b'Rs 3,609,391', body)

    def test_tidy_review_suggests_heads_and_finds_checks(self):
        r = self.e.get('/api/tidy')[1]
        heads = {h['description']: h['suggested'] for h in r['heads']}
        self.assertEqual(heads['Cement'], 'Material')
        self.assertEqual(heads['Weekly Labour'], 'Labour')
        self.assertIsNone(heads['cash transfer to bank acc'], 'a money transfer gets no head')
        kinds = sorted({c['kind'] for c in r['checks']})
        self.assertEqual(kinds, ['duplicate', 'receipt', 'transfer', 'zero'])
        dup = next(c for c in r['checks'] if c['kind'] == 'duplicate')
        self.assertEqual(len(dup['entries']), 2)


class TidyDuplicates(unittest.TestCase):
    def test_duplicate_check_compares_every_entry_in_a_group(self):
        e = Env('tidy-dups'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Dup', 'type': 'general', 'opening': 0})[1]['id']
        for desc in ('Cement purchase', 'Steel purchase', 'Cement purchase'):
            add(e, lid, desc, 5000, date='2026-11-10')
        checks = e.get('/api/tidy')[1]['checks']
        dup = [x for x in checks if x['kind'] == 'duplicate']
        self.assertEqual(len(dup), 1)
        self.assertEqual(len(dup[0]['entries']), 2, 'the two Cement entries are found even with Steel between them')


class TidyApply(unittest.TestCase):
    def test_apply_changes_only_heads_and_undo_restores(self):
        e = Env('tidy-apply'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Plot 9', 'type': 'plot', 'opening': 0})[1]['id']
        a = add(e, lid, 'Cement', 62500, date='2026-11-22', category='Miscellaneous', voucher='V7', note='bags from Ali')
        b = add(e, lid, 'Weekly Labour', 30000, date='2026-11-22', category='Miscellaneous')
        before = {x['id']: x for x in e.get('/api/ledger/' + lid)[1]['items']}
        st, r, _ = e.post('/api/tidy/heads', {'changes': [{'id': a, 'category': 'Material'}, {'id': b, 'category': 'Labour'}]})
        self.assertEqual((st, r['updated'], r['failed']), (200, 2, []))
        after = {x['id']: x for x in e.get('/api/ledger/' + lid)[1]['items']}
        self.assertEqual((after[a]['category'], after[b]['category']), ('Material', 'Labour'))
        for k in ('amount', 'date', 'voucher', 'description', 'note', 'qty', 'created_at'):
            self.assertEqual(after[a][k], before[a][k], k + ' unchanged')
        self.assertEqual(e.post('/api/batch/' + r['batch'] + '/undo')[0], 200)
        undone = {x['id']: x for x in e.get('/api/ledger/' + lid)[1]['items']}
        self.assertEqual((undone[a]['category'], undone[b]['category']), ('Miscellaneous', 'Miscellaneous'))
        self.assertEqual(e.post('/api/tidy/heads', {'changes': []})[0], 400)
        self.assertEqual(e.post('/api/tidy/heads', {'changes': [{'id': a, 'category': ''}]})[0], 400)

    def test_dismissed_check_stays_dismissed(self):
        e = Env('tidy-dismiss'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Home', 'type': 'general', 'opening': 0})[1]['id']
        z = add(e, lid, 'Stamp', 0, date='2026-11-01')
        key = 'zero:' + z
        self.assertIn(key, [c['key'] for c in e.get('/api/tidy')[1]['checks']])
        self.assertEqual(e.post('/api/tidy/dismiss', {'key': key})[0], 200)
        self.assertNotIn(key, [c['key'] for c in e.get('/api/tidy')[1]['checks']])
        self.assertEqual(e.post('/api/tidy/dismiss', {'key': 'rm -rf'})[0], 400)


class Suggest(unittest.TestCase):
    def test_history_beats_dictionary_and_words_cover_local_terms(self):
        hist = {'cement': __import__('collections').Counter({'Construction Material': 3})}
        self.assertEqual(tidy.suggest('Cement 10 bags', 'plot', hist)[0], 'Construction Material')
        for d, h in [('Matti Trolley', 'Material'), ('Sadqa', 'Charity'), ('Compaction Test', 'Professional Fees'), ('STORE & WATCHMAN ITEMS', 'Security'), ('Rent Fayyaz', 'Rent'),
                     ('Fertilizer', 'Farm'), ('Fertilizer Wheat', 'Farm'), ('Hal Tractor Plough', 'Farm'), ('Chara for cows', 'Farm'),
                     ('Maali Plants gardener', 'Labour'), ('Gardener salaries', 'Salary'), ('SITE store items etc', 'Material')]:
            self.assertEqual(tidy.suggest(d, 'plot', {})[0], h, d)
        self.assertEqual(tidy.suggest('Losan', 'plot', {})[0], 'Farm', 'farm costs stay apart from construction Material')
        self.assertEqual(tidy.suggest('Cows Minerals', 'general', {})[0], 'Farm')
        self.assertEqual(tidy.suggest('Cement 10 bags', 'plot', {})[0], 'Material')
        self.assertNotEqual(tidy.suggest('khali plot', 'general', {})[0], 'Farm', 'short farm words never match inside other words')


class PeopleScope(unittest.TestCase):
    def test_agreement_columns_follow_the_register_asked(self):
        e = Env('ask-people'); self.addCleanup(e.close)
        a = e.post('/api/ledgers', {'name': 'Alpha Plot', 'type': 'plot', 'opening': 0})[1]['id']
        b = e.post('/api/ledgers', {'name': 'Beta Plot', 'type': 'plot', 'opening': 0})[1]['id']
        for lid, amt in ((a, 1000), (b, 2000)):
            st, r, _ = e.put('/api/plot-commitments?ledger=' + lid,
                             {'vendor': 'Ali', 'phase': 'Labour', 'agreed': amt, 'adjustment': 0,
                              'certified': None, 'payments': {}})
            self.assertEqual(st, 200, r)
        add(e, a, 'Mason work', 500, supplier={'name': 'Ali'})
        add(e, b, 'Mason work', 700, supplier={'name': 'Ali'})
        ask = lambda q: e.get('/api/ask?q=' + urllib.parse.quote(q))[1]
        row = next(x for x in ask('alpha kis ko kitna diya')['people'] if x['name'] == 'Ali')
        self.assertEqual(row['agreed'], 1000, 'only the register that was asked')
        row = next(x for x in ask('kis ko kitna diya')['people'] if x['name'] == 'Ali')
        self.assertEqual(row['agreed'], 3000, 'every register when none is named')


if __name__ == '__main__':
    unittest.main()
