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


class Routing(unittest.TestCase):
    def test_data_questions_stay_with_ask(self):
        for q in ['steel', 'cement november', 'head wise', 'is mahine total', 'kis ko kitna diya', 'pichle mahine labour', 'Plot 883 steel 1 nov se 20 nov']:
            self.assertEqual(ai_chat.route(q), 'data', q)

    def test_how_to_and_accounting_questions_go_to_the_guide(self):
        for q in ['advance kaise likhun', 'cash ya bank?', 'generator asset ya expense', 'cement konsa head mein', 'refund kahan likhun',
                  'what is a trial balance', 'debit credit ka matlab', 'why is my balance sheet different']:
            self.assertEqual(ai_chat.route(q), 'guide', q)

    def test_builtin_guide_picks_the_topic(self):
        self.assertEqual(ai_chat.guide_answer('advance kaise likhun')[0], 'advance')
        self.assertEqual(ai_chat.guide_answer('cash ya bank?')[0], 'cash_bank')
        self.assertEqual(ai_chat.guide_answer('generator asset ya expense')[0], 'asset_expense')
        self.assertEqual(ai_chat.guide_answer('xyz kaise')[0], 'general')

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
        chat = ai_chat.Chat(manager=type('M', (), {'_get': lambda s: {}, 'engine_path': lambda s: None, 'model_path': lambda s, i: None})(), engine=FakeEngine())
        self.assertEqual(chat.ask(self.c, 'steel november'), {'route': 'data'}, 'data questions: no guide, no model')
        a = chat.ask(self.c, 'advance kaise likhun')
        self.assertEqual((a['route'], a['state'], a['model'], a['topic']), ('guide', 'done', None, 'advance'))
        self.assertIn('Contractor Agreements', a['guide'])

    def test_model_answer_streams_keeps_facts_and_removes_invented_amounts(self):
        eng = FakeEngine(); chat = Ready(manager=None, engine=eng, streamer=streamer(['Steel ', 'total ', 'Rs 245,000', ' hai; ', 'labour 777,000 bhi.']))
        a = chat.ask(self.c, 'steel ka kharcha kaise samjhun')
        self.assertEqual(a['state'], 'starting')
        done = until(lambda: (lambda x: x if x['state'] == 'done' else None)(chat.get(a['id'])))
        self.assertIn('Rs 245,000', done['text']); self.assertNotIn('777,000', done['text']); self.assertEqual(done['removed'], 1)
        sysmsg = chat.streamer.messages[0]['content']
        self.assertIn('"total_spent": 245000', sysmsg, 'the model is given the app\'s own figures')
        self.assertIn('never state an amount', sysmsg)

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
        st, r, _ = self.e.post('/api/ai/ask', {'q': 'steel'}); self.assertEqual((st, r), (200, {'route': 'data'}))
        st, r, _ = self.e.post('/api/ai/ask', {'q': 'refund kahan likhun', 'model': False})
        self.assertEqual((st, r['route'], r['topic'], r['state']), (200, 'guide', 'refund', 'done'))
        self.assertEqual(self.e.get('/api/ai/answer?id=' + r['id'])[1]['state'], 'done')
        self.assertEqual(self.e.post('/api/ai/ask', {'q': '   '})[0], 400)
        self.assertEqual(self.e.post('/api/ai/stop', {'id': r['id']})[0], 200)
        self.assertEqual(self.e.get('/api/ask?q=steel')[1]['amount'], 245000, 'Ask itself is unchanged')


if __name__ == '__main__':
    unittest.main()
