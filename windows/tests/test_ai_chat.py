"""AI Phase C: routing (one question -> one answer), built-in accounting guide, streaming answers that can be stopped,
and figures limited to what the app computed. The model and engine are stand-ins here; the routes use a real server."""
import sys, threading, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env, add   # noqa: E402
import ai_chat                        # noqa: E402


class FakeEngine:
    def __init__(self, fail=False): self.fail, self.started, self.last = fail, 0, 0
    def ensure(self, exe, model):
        if self.fail: raise RuntimeError('The AI engine could not start on this PC.')
        self.started += 1; return 'http://engine'
    def stop(self): pass


def streamer(pieces, delay=0.02):
    def run(base, msgs, stop, on):
        run.messages = msgs
        for p in pieces:
            if stop.is_set(): return
            on(p); time.sleep(delay)
    return run


class Ready(ai_chat.Chat):
    def model_ready(self): return ('engine.exe', 'model.gguf', 'small')


def until(fn, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v: return v
        time.sleep(0.02)
    raise AssertionError('timed out')


class EngineStart(unittest.TestCase):
    def test_a_replaced_engine_is_not_reported_as_ready(self):
        e = ai_chat.Engine.__new__(ai_chat.Engine)     # no idle thread for a unit test
        e.proc, e.base, e.model = object(), 'http://new', 'new-model'
        with self.assertRaisesRegex(RuntimeError, 'changed'):
            e._wait(object(), 'http://old')


class Routing(unittest.TestCase):
    def test_previous_period_is_the_same_length_unless_it_is_a_month(self):
        import datetime as dt
        span = lambda p: (p['from'], p['to'])
        self.assertEqual(span(ai_chat._previous({'from': '2026-11-01', 'to': '2026-11-10'}, today=dt.date(2026, 12, 1))),
                         ('2026-10-22', '2026-10-31'), 'a custom 10-day range compares with 10 days')
        self.assertEqual(span(ai_chat._previous({'from': '2026-11-01', 'to': '2026-11-30'}, today=dt.date(2026, 12, 1))),
                         ('2026-10-01', '2026-10-31'), 'a whole month compares with the month before')
        self.assertEqual(span(ai_chat._previous({'from': '2026-11-01', 'to': '2026-11-25'}, today=dt.date(2026, 11, 25))),
                         ('2026-10-01', '2026-10-31'), 'this month so far compares with the whole month before')

    def test_data_questions_stay_with_ask(self):
        for q in ['steel', 'cement november', 'head wise', 'is mahine total', 'kis ko kitna diya', 'pichle mahine labour', 'Plot 883 steel 1 nov se 20 nov']:
            self.assertEqual(ai_chat.route(q), 'data', q)

    def test_amount_questions_stay_exact_even_with_kya_hai_or_how_much(self):
        # 2026-11-27 review: these had started going to the guide (Ask answered them exactly before the AI guide).
        for q in ['november total kya hai', 'is mahine total kya hai?', 'how much did I spend on steel', 'what is my total',
                  'aaj ka kharcha kya hai', 'pichle mahine labour kitna', 'head wise total']:
            self.assertEqual(ai_chat.route(q), 'data', q)
        for q in ['stock kitna bacha kaise dekhun', 'how do I record a refund this month', 'trial balance kya hai']:
            self.assertEqual(ai_chat.route(q), 'guide', q)

    def test_how_to_and_accounting_questions_go_to_the_guide(self):
        for q in ['advance kaise likhun', 'cash ya bank?', 'generator asset ya expense', 'cement konsa head mein', 'refund kahan likhun',
                  'what is a trial balance', 'debit credit ka matlab', 'why is my balance sheet different']:
            self.assertEqual(ai_chat.route(q), 'guide', q)

    def test_builtin_guide_picks_the_topic(self):
        self.assertEqual(ai_chat.guide_answer('advance kaise likhun')[0], 'advance')
        self.assertEqual(ai_chat.guide_answer('cash ya bank?')[0], 'cash_bank')
        self.assertEqual(ai_chat.guide_answer('generator asset ya expense')[0], 'asset_expense')
        self.assertEqual(ai_chat.guide_answer('xyz kaise')[0], 'general')

    def test_more_topics_from_the_audit(self):
        # 2026-11-26 audit: anything outside the first 7 topics only got the general answer.
        cases = {'udhaar kaise likhun': 'payables', 'supplier ka bill baqi dena hai kaise record karun': 'payables',
                 'client se paise lene hain kaise likhun': 'receivables', 'thekedar ka agreement kaise banaun': 'contractor',
                 'project beech mein shuru kiya opening kaise dalun': 'opening', 'voucher number kya hota hai': 'voucher',
                 'backup kaise lun': 'backup', 'naye computer pe data kaise laun': 'backup', 'phone sync kaise karun': 'phone',
                 'mistri ki tankhwah kaise likhun': 'payroll', 'stock kitna bacha kaise dekhun': 'stock', 'budget kaise banaun': 'budget',
                 'galti se entry delete ho gayi kya karun': 'undo', 'contractor ko advance kaise dun': 'advance'}
        for q, topic in cases.items():
            self.assertEqual((ai_chat.route(q), ai_chat.guide_answer(q)[0]), ('guide', topic), q)
        for topic, keys, text in ai_chat.GUIDE:
            self.assertTrue(keys and 40 < len(text) < 600, topic)
        self.assertEqual(len({t for t, _, _ in ai_chat.GUIDE}), len(ai_chat.GUIDE), 'topic names are unique')
        for q in ['steel', 'kis ko kitna diya', 'deleted entries', 'stock']:
            self.assertEqual(ai_chat.route(q), 'data', q)

    def test_only_the_apps_figures_survive(self):
        text, removed = ai_chat.check_figures('Steel was Rs 245,000 and cement 62,500 in 2026; maybe 999,999 too.', {245000, 62500})
        self.assertEqual(removed, 1)
        self.assertIn('Rs 245,000', text); self.assertIn('62,500', text); self.assertIn('2026', text)
        self.assertNotIn('999,999', text); self.assertIn('[amount not checked]', text)


class Answers(unittest.TestCase):
    def setUp(self):
        self.e = Env('ai-chat'); self.addCleanup(self.e.close)
        lid = self.e.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot', 'opening': 0})[1]['id']
        add(self.e, lid, 'Steel 2 ton', 245000, date='2026-11-01', category='Material')
        self.c = self.e.app.connection().__enter__(); self.addCleanup(self.c.close)

    def test_without_a_model_the_builtin_guide_answers_once_and_instantly(self):
        chat = ai_chat.Chat(manager=type('M', (), {'_get': lambda s: {}, 'server_in_use': lambda s: None, 'engine_path': lambda s: None, 'model_path': lambda s, i: None})(), engine=FakeEngine())
        self.assertEqual(chat.ask(self.c, 'steel november'), {'route': 'data', 'chat': False, 'explain': False}, 'data questions: no guide, no model')
        a = chat.ask(self.c, 'advance kaise likhun')
        self.assertEqual((a['route'], a['state'], a['model'], a['topic']), ('guide', 'done', None, 'advance'))
        self.assertIn('Contractor Agreements', a['guide'])

    def test_model_explains_the_help_note_and_keeps_only_amounts_the_user_typed(self):
        # Real hardware (2.7.23): given the book's figures, the model misused them; it now gets only the help note.
        eng = FakeEngine(); chat = Ready(manager=None, engine=eng, streamer=streamer(['A generator ', 'of 85,000 ', 'is kept for years; ', 'maybe 12,500 more.']))
        a = chat.ask(self.c, 'generator 85000 ka liya, asset ya expense?')
        self.assertEqual(a['state'], 'starting')
        done = until(lambda: (lambda x: x if x['state'] == 'done' else None)(chat.get(a['id'])))
        self.assertIn('85,000', done['text'], 'an amount the user typed stays')
        self.assertNotIn('12,500', done['text']); self.assertEqual(done['removed'], 1)
        sysmsg = chat.streamer.messages[0]['content']
        self.assertIn('HELP NOTE: ' + a['guide'], sysmsg)
        self.assertIn('ONLY in simple English', sysmsg); self.assertIn('Do not add rules, numbers or amounts', sysmsg)
        self.assertNotIn('245000', sysmsg, 'the book\'s figures are not given to the model')

    def test_answer_in_another_script_is_stopped_and_the_guide_is_shown(self):
        # Real hardware (2.7.21 + Phi-3.5): Roman Urdu questions got answers mixing Urdu and Hindi script.
        for pieces in (['Advance ka ', 'invent karna, ', 'ایک سزار ', 'more ', 'words'], ['Labour head ', 'पर ', 'more']):
            chat = Ready(manager=None, engine=FakeEngine(), streamer=streamer(pieces))
            a = chat.ask(self.c, 'advance kaise likhun')
            st = until(lambda: (lambda x: x if x['state'] in ('done', 'error') else None)(chat.get(a['id'])))
            self.assertEqual((st['state'], st['error'], st['text']), ('error', 'its answer was not clear', ''), pieces)
            self.assertIn('Contractor Agreements', st['guide'], 'the built-in guide answer stays')

    def test_long_answer_stops_after_three_sentences(self):
        # Real hardware: asked for 2-3 sentences, the model rambled on for a paragraph.
        seen = []
        pieces = ['Pay Rs. 500 ', 'from Cash. ', 'The head stays ', 'the same. ', 'Only the money side changes. ', 'If unsure, ', 'ask me again. ', 'More text. '] + ['x '] * 50
        def run(base, msgs, stop, on):
            for p in pieces:
                if stop.is_set(): return
                seen.append(p); on(p)
        chat = Ready(manager=None, engine=FakeEngine(), streamer=run)
        a = chat.ask(self.c, 'cash ya bank?')
        st = until(lambda: (lambda x: x if x['state'] in ('done', 'error', 'stopped') else None)(chat.get(a['id'])))
        self.assertEqual(st['state'], 'done')
        self.assertEqual(st['text'], 'Pay [amount not checked] from Cash. The head stays the same. Only the money side changes.')
        self.assertLess(len(seen), 10, 'the stream stops once three sentences are written')

    def test_answer_that_repeats_itself_is_stopped(self):
        seen = []
        def run(base, msgs, stop, on):
            for _ in range(200):
                if stop.is_set(): return
                seen.append(1); on('kharcha khanaan urdu se ')
        chat = Ready(manager=None, engine=FakeEngine(), streamer=run)
        a = chat.ask(self.c, 'generator asset ya expense')
        st = until(lambda: (lambda x: x if x['state'] in ('done', 'error') else None)(chat.get(a['id'])))
        self.assertEqual((st['state'], st['text']), ('error', ''))
        self.assertLess(len(seen), 20, 'the stream is stopped early, not run to the end')
        self.assertFalse(ai_chat.looping('Record the advance as usual, then link it to the contractor in Contractor Agreements as an advance; the agreement shows what is paid and what remains.'))

    def test_a_new_question_replaces_the_old_answer_and_stop_works(self):
        chat = Ready(manager=None, engine=FakeEngine(), streamer=streamer(['word '] * 200, delay=0.02))
        first = chat.ask(self.c, 'advance kaise likhun')
        until(lambda: chat.get(first['id'])['state'] == 'writing')
        second = chat.ask(self.c, 'cash ya bank?')
        self.assertEqual(chat.get(first['id'])['state'], 'replaced', 'only the latest question has an answer')
        until(lambda: chat.get(second['id'])['text'])
        chat.stop(second['id'])
        st = until(lambda: (lambda x: x if x['state'] == 'stopped' else None)(chat.get(second['id'])))
        n = len(st['text']); time.sleep(0.2)
        self.assertEqual(len(chat.get(second['id'])['text']), n, 'nothing more is written after Stop')

    def test_engine_failure_keeps_the_builtin_answer(self):
        chat = Ready(manager=None, engine=FakeEngine(fail=True), streamer=streamer(['x']))
        a = chat.ask(self.c, 'asset ya expense')
        st = until(lambda: (lambda x: x if x['state'] == 'error' else None)(chat.get(a['id'])))
        self.assertIn('could not start', st['error']); self.assertTrue(st['guide'])

    def test_routes(self):
        st, r, _ = self.e.post('/api/ai/ask', {'q': 'steel'}); self.assertEqual((st, r), (200, {'route': 'data', 'chat': False, 'explain': False}))
        st, r, _ = self.e.post('/api/ai/ask', {'q': 'refund kahan likhun', 'model': False})
        self.assertEqual((st, r['route'], r['topic'], r['state']), (200, 'guide', 'refund', 'done'))
        self.assertEqual(self.e.get('/api/ai/answer?id=' + r['id'])[1]['state'], 'done')
        self.assertEqual(self.e.post('/api/ai/ask', {'q': '   '})[0], 400)
        self.assertEqual(self.e.post('/api/ai/stop', {'id': r['id']})[0], 200)
        self.assertEqual(self.e.get('/api/ask?q=steel')[1]['amount'], 245000, 'Ask itself is unchanged')


if __name__ == '__main__':
    unittest.main()
