"""Routine questions on the owner's AI server, the guide it reads, and the owner's ratings (owner-approved 2026-12-04).
One test per rule in ai_chat.py. A small local server stands in for Ollama (see test_ai_server.FakeOllama)."""
import datetime as dt, json, os, re, sys, tempfile, time, unittest
from pathlib import Path

sys.path.insert(0, str(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import ai_models, ai_chat   # noqa: E402
from test_backend import Env, add   # noqa: E402
from test_ai_server import FakeOllama, until   # noqa: E402

TODAY = dt.date.today()
THIS = TODAY.replace(day=1)
LAST = (THIS - dt.timedelta(days=1)).replace(day=1)


def done(chat, a):
    return until(lambda: (lambda x: x if x['state'] not in ('starting', 'writing') else None)(chat.get(a['id'])))


class Routing(unittest.TestCase):
    def test_why_questions_about_spending_are_explained(self):
        for q in ['is mahine kharcha itna zyada kyun hai', 'november ka kharcha samjhao', 'labour itni zyada kyun', 'why is spending high this month']:
            self.assertEqual(ai_chat.route(q), 'explain', q)
        for q, r in [('why is my balance sheet different', 'guide'), ('refund kyun minus hota hai', 'guide'), ('advance kaise likhun', 'guide'),
                     ('steel', 'data'), ('is mahine total', 'data')]:
            self.assertEqual(ai_chat.route(q), r, q)

    def test_ask_reads_why_questions_as_the_plain_question(self):
        import ask
        u = ask.understand('is mahine kharcha itna zyada kyun hai', [], None)
        self.assertEqual((u['kind'], u['item_words'], u['period']['label']), ('total', [], 'This month'))
        self.assertEqual(ask.understand('labour itni zyada kyun', [], None)['item_words'], ['labour'])


class Base(unittest.TestCase):
    def setUp(self):
        self.e = Env('ai-routine'); self.addCleanup(self.e.close)
        lid = self.e.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot', 'opening': 0})[1]['id']
        for d, desc, amt, cat in [(LAST, 'Cement 100 bags', 145000, 'Material'), (LAST, 'Mistri dihari', 90000, 'Labour'),
                                  (THIS, 'Steel 2 ton', 245000, 'Material'), (THIS, 'Labour week 1', 60000, 'Labour')]:
            add(self.e, lid, desc, amt, date=d.isoformat(), category=cat)
        self.c = self.e.app.connection().__enter__(); self.addCleanup(self.c.close)
        self.tmp = Path(tempfile.mkdtemp())

    def chat(self, o=None, notes=None, ok=True):
        s = {'server': {'url': o.base, 'model': 'qwen2.5:7b', 'on': True, 'speed': {'ok': ok, 'tps': 20.0}}} if o else {}
        m = ai_models.Manager(lambda: s, lambda fn: fn(s))
        engine = type('E', (), {'last': 0, 'ensure': lambda *a: self.fail('the PC engine must not start'), 'stop': lambda s: None})()
        return ai_chat.Chat(m, engine=engine, feedback=ai_chat.Feedback(self.tmp / 'ai-feedback.jsonl'),
                            knowledge=ai_chat.Knowledge(notes=notes or self.tmp / 'AI notes.txt'))

    def server(self, words=None):
        o = FakeOllama(words=words); self.addCleanup(o.close); return o


class Facts(Base):
    def test_facts_are_asks_exact_figures_with_last_month(self):
        text, kind = ai_chat.facts(self.c, 'is mahine kharcha itna zyada kyun hai')
        self.assertEqual(kind, 'total')
        self.assertIn('Total spent: Rs 305,000 in 2 entries', text)
        self.assertIn('- Material: Rs 245,000', text)
        self.assertIn(f'Period before ({LAST.isoformat()} to {(THIS - dt.timedelta(days=1)).isoformat()}): Rs 235,000 in 2 entries', text)
        self.assertIn('Difference: Rs 70,000 more this period.', text)
        self.assertEqual(ai_chat.facts(self.c, 'xyzzy plaster rang'), (None, 'nothing'))


class Routine(Base):
    def test_no_entries_match_the_server_gives_a_general_answer_and_invented_amounts_are_removed(self):
        o = self.server(['A mason ', 'costs Rs 1,500 ', 'a day. ', 'Compare 2-3 quotes. '])
        chat = self.chat(o)
        self.assertEqual(chat.ask(self.c, 'mistri roz ka kitna leta hai'), {'route': 'data', 'chat': True, 'explain': False})
        a = chat.ask(self.c, 'mistri roz ka kitna leta hai', mode='chat')
        self.assertEqual((a['route'], a['source']), ('chat', 'server'))
        x = done(chat, a)
        self.assertEqual(x['state'], 'done', x)
        self.assertNotIn('1,500', x['text']); self.assertIn('[amount not checked]', x['text']); self.assertEqual(x['removed'], 1)
        sent = json.dumps(o.bodies[-1])
        for private in ('245000', '245,000', 'Steel', 'Plot 883'):
            self.assertNotIn(private, sent, 'a general question sends no entries')
        self.assertIn('never say a price is fair', o.bodies[-1]['messages'][0]['content'])

    def test_why_question_sends_asks_figures_and_keeps_only_those(self):
        o = self.server(['Spending is ', 'Rs 305,000, ', 'Rs 70,000 more, ', 'mostly steel at Rs 245,000. ', 'Labour was Rs 99,999. '])
        chat = self.chat(o)
        self.assertEqual(chat.ask(self.c, 'is mahine kharcha zyada kyun'), {'route': 'data', 'chat': True, 'explain': True})
        x = done(chat, chat.ask(self.c, 'is mahine kharcha zyada kyun', mode='explain'))
        self.assertEqual((x['state'], x['route']), ('done', 'explain'), x)
        for keep in ('Rs 305,000', 'Rs 70,000', 'Rs 245,000'):
            self.assertIn(keep, x['text'])
        self.assertNotIn('99,999', x['text']); self.assertEqual(x['removed'], 1)
        self.assertIn('FACTS:\nUnderstood as: period This month', o.bodies[-1]['messages'][0]['content'])

    def test_why_question_with_no_entries_becomes_a_general_answer(self):
        o = self.server()
        chat = self.chat(o)
        x = done(chat, chat.ask(self.c, 'plaster itna mehenga kyun', mode='explain'))
        self.assertEqual(x['route'], 'chat'); self.assertNotIn('FACTS', o.bodies[-1]['messages'][0]['content'])

    def test_routine_answers_need_the_owners_server(self):
        chat = self.chat()
        self.assertEqual(chat.ask(self.c, 'hello', mode='chat'), {'route': 'data', 'chat': False, 'explain': False})
        self.assertEqual(chat.ask(self.c, 'is mahine kharcha zyada kyun'), {'route': 'data', 'chat': False, 'explain': False})
        o = self.server()
        self.assertEqual(self.chat(o, ok=False).ask(self.c, 'hello', mode='chat')['chat'], False, 'a server that failed its test is not used')
        self.assertEqual(o.bodies, [])

    def test_how_to_question_with_no_help_note_goes_to_the_server(self):
        o = self.server()
        chat = self.chat(o)
        self.assertEqual(ai_chat.route('bajri aur ret mein farq'), 'guide')
        self.assertEqual(chat.ask(self.c, 'bajri aur ret mein farq', use_model=False)['route'], 'guide', 'typing shows the built-in guide')
        self.assertEqual(done(chat, chat.ask(self.c, 'bajri aur ret mein farq'))['route'], 'chat')
        self.assertEqual(done(chat, chat.ask(self.c, 'advance kaise likhun'))['route'], 'guide', 'a help note still leads')

    def test_one_answer_at_a_time(self):
        o = FakeOllama(delay=0.05); self.addCleanup(o.close)
        chat = self.chat(o)
        first = chat.ask(self.c, 'hello there', mode='chat')
        second = chat.ask(self.c, 'is mahine kharcha zyada kyun', mode='explain')
        self.assertEqual(chat.get(first['id'])['state'], 'replaced')
        self.assertEqual(done(chat, second)['state'], 'done')


class Guide(Base):
    def test_every_section_has_keywords_and_stays_short(self):
        secs = ai_chat._sections(ai_chat.GUIDE_FILE.read_text(encoding='utf-8'), 'guide')
        self.assertGreaterEqual(len(secs), 25)
        self.assertEqual(len({s['title'] for s in secs}), len(secs), 'titles are unique')
        for s in secs:
            self.assertTrue(s['keys'], s['title'])
            self.assertLess(len(s['body'].split()), 200, s['title'])
            self.assertFalse(re.search(r'Rs ?\d', s['body']), 'no amounts in the guide: ' + s['title'])

    def test_search_finds_the_right_topic(self):
        k = ai_chat.Knowledge(notes=self.tmp / 'none.txt')
        for q, title in [('advance kaise likhun', 'Advance to a contractor'), ('naye computer pe data kaise laun', 'Backups and moving to a new PC'),
                         ('cement bags kitne bache kaise dekhun', 'Stock count'), ('phone bahar se sync', 'Phone app and sync'),
                         ('udhaar kaise likhun', 'Money you owe (payables)')]:
            self.assertEqual(k.search(q)[0]['title'], title, q)
        self.assertEqual(k.search('hello'), [])

    def test_owners_notes_are_read_and_the_template_is_ignored(self):
        notes = self.tmp / 'AI notes.txt'
        k = ai_chat.Knowledge(notes=notes)
        k.ensure_notes()
        self.assertEqual(k.counts()['notes'], 0, 'the template and examples are not notes')
        notes.write_text(notes.read_text(encoding='utf-8') + '\nHamara thekedar Rafiq hai.\n\nCement hamesha Bismillah traders se.\n', encoding='utf-8')
        k.ensure_notes()   # never overwrites
        self.assertEqual(k.counts()['notes'], 2)
        self.assertEqual([x['body'] for x in k.search('thekedar ki payment') if x['source'] == 'notes'], ['Hamara thekedar Rafiq hai.'])

    def test_the_server_reads_the_guide_and_notes_the_pc_model_does_not(self):
        notes = self.tmp / 'AI notes.txt'; notes.write_text('Hamara thekedar Rafiq hai.\n', encoding='utf-8')
        o = self.server()
        chat = self.chat(o, notes=notes)
        done(chat, chat.ask(self.c, 'thekedar ko advance kaise dun'))
        system = o.bodies[-1]['messages'][0]['content']
        self.assertIn('KHARCHABOOK GUIDE', system); self.assertIn('Advance to a contractor:', system)
        self.assertIn("THE OWNER'S OWN NOTES (follow them):\nHamara thekedar Rafiq hai.", system)
        ans = {'route': 'guide', 'guide': 'note', 'question': 'thekedar ko advance kaise dun'}
        self.assertNotIn('KHARCHABOOK GUIDE (', chat.messages(ans, server=False)[0]['content'])


class Ratings(Base):
    def test_rating_is_saved_on_this_pc_and_the_latest_counts(self):
        o = self.server()
        chat = self.chat(o)
        x = done(chat, chat.ask(self.c, 'ghar ka rang kaun sa acha hai', mode='chat'))
        self.assertEqual(chat.rate(x['id'], True), {'ok': True, 'rated': 'good'})
        self.assertEqual(chat.get(x['id'])['rated'], 'good')
        chat.rate(x['id'], False, '  Light colours keep the house cool.  ')
        self.assertEqual(chat.fb.counts() | {'path': None}, {'good': 0, 'wrong': 1, 'corrections': 1, 'path': None, 'exists': True})
        rec = json.loads((self.tmp / 'ai-feedback.jsonl').read_text(encoding='utf-8').splitlines()[-1])
        self.assertEqual((rec['question'], rec['mode'], rec['better'], rec['where']), ('ghar ka rang kaun sa acha hai', 'chat', 'Light colours keep the house cool.', 'pc'))
        with self.assertRaises(ValueError):
            chat.rate('nope', True)

    def test_corrections_teach_similar_questions_but_not_spending_ones(self):
        o = self.server()
        chat = self.chat(o)
        x = done(chat, chat.ask(self.c, 'ghar ka rang kaun sa acha hai', mode='chat'))
        chat.rate(x['id'], False, 'Light colours keep the house cool.')
        done(chat, chat.ask(self.c, 'ghar ka rang kaun sa behtar', mode='chat'))
        self.assertEqual(o.bodies[-1]['messages'][1:3], [{'role': 'user', 'content': 'ghar ka rang kaun sa acha hai'},
                                                          {'role': 'assistant', 'content': 'Light colours keep the house cool.'}])
        done(chat, chat.ask(self.c, 'is mahine kharcha zyada kyun', mode='explain'))
        self.assertEqual([m['role'] for m in o.bodies[-1]['messages']], ['system', 'user'], 'a spending question gets no old examples')
        y = done(chat, chat.ask(self.c, 'is mahine kharcha zyada kyun', mode='explain'))
        chat.rate(y['id'], False, 'It was Rs 1 only.')
        done(chat, chat.ask(self.c, 'is mahine kharcha zyada hai kyun', mode='chat'))
        self.assertNotIn('It was Rs 1 only.', json.dumps(o.bodies[-1]), 'a correction with old figures is never reused')

    def test_api_rate_status_and_errors(self):
        st, r, _ = self.e.post('/api/ai/rate', {'id': 'nope', 'good': True})
        self.assertEqual(st, 400); self.assertIn('can no longer be rated', r['error'])
        st, s, _ = self.e.get('/api/ai/status')
        self.assertEqual((s['feedback']['good'], s['feedback']['exists'], s['knowledge']['notes']), (0, False, 0))
        self.assertGreaterEqual(s['knowledge']['guide'], 25)
        self.assertEqual(self.e.post('/api/ai/feedback-show', {})[0], 400)


class Phone(unittest.TestCase):
    """The phone (1.0.20+) asks with mode 'auto': how-to questions get the guide, spending questions the app's
    figures explained, anything else a general answer. Ratings go to this PC."""
    def setUp(self):
        from test_sync import Phone as P
        sys.modules.pop('sync', None)
        self.e = Env('ai-phone-routine'); self.addCleanup(self.e.close)
        self.e.app.update_settings(lambda s: s.setdefault('lan', {}).update(enabled=True))
        lid = self.e.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot', 'opening': 0})[1]['id']
        add(self.e, lid, 'Cement 100 bags', 145000, date=THIS.isoformat(), category='Material')
        self.p = P(self.e); st, _ = self.p.pair(); self.assertEqual(st, 200)
        self.o = FakeOllama(words=['Cement ', 'cost ', 'Rs 145,000. ']); self.addCleanup(self.o.close)
        self.e.app.update_settings(lambda s: s.setdefault('ai', {}).update(server={'url': self.o.base, 'model': 'qwen2.5:7b', 'on': True, 'speed': {'ok': True, 'tps': 20}}))

    def answer(self, a):
        end = time.time() + 15
        while a.get('state') in ('starting', 'writing') and time.time() < end:
            time.sleep(0.1); a = self.p.call('ai_answer', {'id': a['id']})[1]
        return a

    def test_auto_mode_and_rating(self):
        a = self.answer(self.p.call('ai_ask', {'q': 'cement kitna laga', 'mode': 'auto'})[1])
        self.assertEqual((a['route'], a['state'], a['text'].strip()), ('explain', 'done', 'Cement cost Rs 145,000.'))
        self.assertIn('Rs 145,000', self.o.bodies[-1]['messages'][0]['content'])
        self.assertEqual(self.answer(self.p.call('ai_ask', {'q': 'hello', 'mode': 'auto'})[1])['route'], 'chat')
        self.assertEqual(self.answer(self.p.call('ai_ask', {'q': 'advance kaise likhun', 'mode': 'auto'})[1])['route'], 'guide')
        self.assertEqual(self.p.call('ai_rate', {'id': a['id'], 'good': True})[1], {'ok': True, 'rated': 'good'})
        self.assertEqual(self.p.call('ai_rate', {'id': 'nope', 'good': True})[1]['ok'], False)
        self.assertEqual(self.e.app.AI_FEEDBACK.all()[-1]['where'], 'phone')
        self.assertEqual(self.p.call('ai_ask', {'q': 'cement kitna laga'})[1], {'route': 'data'}, 'a 1.0.19 phone is unchanged')


if __name__ == '__main__':
    unittest.main()
