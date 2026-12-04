"""The owner's own AI server (Ollama over Tailscale, owner-approved 2026-12-04). One test per rule in ai_server.py.
A small local server stands in for Ollama (same /v1/models and streaming /v1/chat/completions replies)."""
import http.server, json, os, socket, sys, threading, time, unittest

sys.path.insert(0, str(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import ai_server, ai_models, ai_chat   # noqa: E402
from test_backend import Env, add      # noqa: E402


class FakeOllama:
    """Answers like Ollama: model list, streamed chat. `delay` between words sets the speed; records every body."""
    def __init__(self, models=('qwen2.5:7b',), words=None, delay=0.01):
        self.models, self.delay, self.bodies = list(models), delay, []
        self.words = words or ['An ', 'advance ', 'is ', 'paid ', 'before ', 'the ', 'work. ', 'Link ', 'it ', 'to ', 'the ', 'agreement. ']
        outer = self
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                if self.path == '/v1/models':
                    b = json.dumps({'object': 'list', 'data': [{'id': m, 'object': 'model'} for m in outer.models]}).encode()
                    self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
                elif self.path == '/jump/v1/models':
                    self.send_response(302); self.send_header('Location', 'http://8.8.8.8/v1/models'); self.end_headers()
                else:
                    self.send_response(404); self.end_headers()
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                outer.bodies.append(body)
                self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.end_headers()
                for w in outer.words[:body.get('max_tokens') or 999]:
                    chunk = {'object': 'chat.completion.chunk', 'model': body.get('model'), 'choices': [{'index': 0, 'delta': {'content': w}}]}
                    self.wfile.write(b'data: ' + json.dumps(chunk).encode() + b'\n\n'); self.wfile.flush(); time.sleep(outer.delay)
                self.wfile.write(b'data: [DONE]\n\n')
        self.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f'127.0.0.1:{self.httpd.server_port}'
        self.base = 'http://' + self.url

    def close(self):
        self.httpd.shutdown(); self.httpd.server_close()


def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def wait(m, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        if not m.lock.locked() and m.job.get('state') != 'running':
            return m.job
        time.sleep(0.02)
    raise AssertionError('job did not finish: %r' % m.job)


def until(fn, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v: return v
        time.sleep(0.02)
    raise AssertionError('timed out')


class Address(unittest.TestCase):
    def test_short_forms_become_one_address_with_ollamas_port(self):
        n = ai_server.normalize
        self.assertEqual(n('usamatajbaloch'), 'http://usamatajbaloch:11434')
        self.assertEqual(n(' 100.126.4.111 '), 'http://100.126.4.111:11434')
        self.assertEqual(n('http://mypc.tail1234.ts.net:11434/v1/'), 'http://mypc.tail1234.ts.net:11434')
        self.assertEqual(n('https://mypc.tail1234.ts.net'), 'https://mypc.tail1234.ts.net:443')
        self.assertEqual(n('[fd7a:115c:a1e0::1]:11434'), 'http://[fd7a:115c:a1e0::1]:11434')
        for bad in ('', 'ftp://pc:21', 'http://user:pw@pc:11434', 'pc:11434/api/other', 'pc:11434/?x=1', 'pc:99999', 'x' * 201):
            with self.assertRaises(ai_server.ServerError, msg=bad):
                n(bad)

    def test_only_this_pc_private_network_and_tailscale_are_allowed(self):
        for ip in ('127.0.0.1', '192.168.1.20', '10.0.0.5', '172.20.1.1', '100.64.0.1', '100.126.4.111', '100.127.255.254', '::1', 'fd7a:115c:a1e0::5'):
            self.assertTrue(ai_server.allowed_ip(ip), ip)
        for ip in ('8.8.8.8', '1.1.1.1', '100.128.0.1', '100.63.255.255', '169.254.1.1', '0.0.0.0', '2001:4860::8888', '::ffff:8.8.8.8', '172.32.0.1'):
            self.assertFalse(ai_server.allowed_ip(ip), ip)

    def test_a_name_must_give_only_private_addresses(self):
        def resolver(*ips):
            return lambda host, port, proto=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, port)) for ip in ips]
        self.assertEqual(ai_server.check_private('http://mypc:11434', resolver('100.126.4.111')), ['100.126.4.111'])
        with self.assertRaises(ai_server.ServerError) as e:
            ai_server.check_private('http://evil.example:11434', resolver('100.126.4.111', '93.184.216.34'))
        self.assertIn('on the internet', str(e.exception))
        def missing(*a, **k): raise socket.gaierror('no such name')
        with self.assertRaises(ai_server.ServerError) as e:
            ai_server.check_private('http://nopc:11434', missing)
        self.assertIn('could not be found', str(e.exception))

    def test_an_off_server_is_reported_in_seconds(self):
        t = time.time()
        with self.assertRaises(ai_server.ServerError) as e:
            ai_server.ready(f'127.0.0.1:{free_port()}')
        self.assertLess(time.time() - t, ai_server.REACH_TIMEOUT + 2)
        self.assertIn('did not answer', str(e.exception))


class Talking(unittest.TestCase):
    def setUp(self):
        self.o = FakeOllama(); self.addCleanup(self.o.close)

    def test_lists_models(self):
        self.assertEqual(ai_server.list_models(ai_server.ready(self.o.url)), ['qwen2.5:7b'])

    def test_no_redirects_and_no_proxy(self):
        with self.assertRaises(ai_server.ServerError) as e:
            ai_server.list_models(self.o.base + '/jump')
        self.assertIn('another address', str(e.exception))
        old = {k: os.environ.get(k) for k in ('HTTP_PROXY', 'http_proxy', 'NO_PROXY', 'no_proxy')}
        os.environ.update(HTTP_PROXY='http://127.0.0.1:9', http_proxy='http://127.0.0.1:9', NO_PROXY='', no_proxy='')
        try:
            self.assertEqual(ai_server.list_models(self.o.base), ['qwen2.5:7b'], 'a system proxy is never used')
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def test_stream_sends_the_model_name_and_stops_on_request(self):
        got, stop = [], threading.Event()
        def on(p):
            got.append(p)
            if len(got) == 3: stop.set()
        ai_server.stream_chat(self.o.base, [{'role': 'user', 'content': 'hi'}], stop, on, model='qwen2.5:7b')
        self.assertEqual(len(got), 3)
        self.assertEqual(self.o.bodies[-1]['model'], 'qwen2.5:7b'); self.assertTrue(self.o.bodies[-1]['stream'])


class Manager(unittest.TestCase):
    def setUp(self):
        self.settings = {}
        self.m = ai_models.Manager(lambda: dict(self.settings), lambda fn: fn(self.settings))

    def test_find_models_saves_nothing(self):
        o = FakeOllama(); self.addCleanup(o.close)
        self.assertEqual(self.m.server_models(o.url), {'url': o.base, 'models': ['qwen2.5:7b']})
        self.assertEqual(self.settings, {})
        with self.assertRaises(ai_models.AIError):
            self.m.server_models('8.8.8.8:11434')
        empty = FakeOllama(models=()); self.addCleanup(empty.close)
        with self.assertRaisesRegex(ai_models.AIError, 'ollama pull'):
            self.m.server_models(empty.url)

    def test_used_only_after_a_fast_enough_test(self):
        o = FakeOllama(delay=0.01); self.addCleanup(o.close)
        self.assertIsNone(self.m.server_in_use())
        self.m.server_use(o.url, 'qwen2.5:7b'); job = wait(self.m)
        self.assertEqual(job['state'], 'done', job)
        srv = self.m.status()['server']
        self.assertTrue(srv['on']); self.assertTrue(srv['speed']['ok']); self.assertGreaterEqual(srv['speed']['tps'], ai_models.SPEED_OK)
        self.assertEqual(self.m.server_in_use(), (o.base, 'qwen2.5:7b'))
        self.m.server_off()
        self.assertIsNone(self.m.server_in_use()); self.assertEqual(self.m.server()['url'], o.base, 'address kept for turning on again')

    def test_too_slow_is_saved_but_not_used(self):
        o = FakeOllama(delay=0.4, words=['a '] * 6); self.addCleanup(o.close)
        self.m.server_use(o.url, 'qwen2.5:7b'); job = wait(self.m)
        self.assertEqual(job['state'], 'done', job)
        srv = self.m.server()
        self.assertFalse(srv['on']); self.assertFalse(srv['speed']['ok'])
        self.assertIsNone(self.m.server_in_use())

    def test_unknown_model_or_off_server_is_one_plain_error(self):
        o = FakeOllama(); self.addCleanup(o.close)
        self.m.server_use(o.url, 'llama3:70b'); job = wait(self.m)
        self.assertEqual(job['state'], 'error'); self.assertIn('does not have', job['error'])
        self.m.server_use(f'127.0.0.1:{free_port()}', 'qwen2.5:7b'); job = wait(self.m)
        self.assertEqual(job['state'], 'error'); self.assertIn('did not answer', job['error'])
        self.assertEqual(self.settings, {}, 'a failed test changes nothing')
        with self.assertRaisesRegex(ai_models.AIError, 'Choose a model'):
            self.m.server_use(o.url, '')


class Answers(unittest.TestCase):
    """Ask box: the server answers under the same rules as the PC's model; only the question and help note leave."""
    def setUp(self):
        self.e = Env('ai-server'); self.addCleanup(self.e.close)
        lid = self.e.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot', 'opening': 0})[1]['id']
        add(self.e, lid, 'Steel 2 ton', 245000, date='2026-11-01', category='Material')
        self.c = self.e.app.connection().__enter__(); self.addCleanup(self.c.close)

    def chat(self, settings):
        m = ai_models.Manager(lambda: settings, lambda fn: fn(settings))
        return ai_chat.Chat(m, engine=type('E', (), {'last': 0, 'ensure': lambda *a: self.fail('the PC engine must not start'), 'stop': lambda s: None})())

    def server(self, o, ok=True):
        return {'server': {'url': o.base, 'model': 'qwen2.5:7b', 'on': True, 'speed': {'ok': ok, 'tps': 20.0}}}

    def test_server_answers_and_only_question_and_help_note_are_sent(self):
        o = FakeOllama(words=['An advance ', 'of Rs 99,000 ', 'is paid first. ', 'Link it. ', 'Done. ']); self.addCleanup(o.close)
        chat = self.chat(self.server(o))
        typing = chat.ask(self.c, 'advance kaise likhun', use_model=False)
        self.assertEqual((typing['state'], typing['ai_source']), ('done', 'server'))
        a = chat.ask(self.c, 'advance kaise likhun')
        self.assertEqual((a['source'], a['model']), ('server', 'qwen2.5:7b'))
        done = until(lambda: (lambda x: x if x['state'] in ('done', 'error') else None)(chat.get(a['id'])))
        self.assertEqual(done['state'], 'done', done)
        self.assertNotIn('99,000', done['text']); self.assertEqual(done['removed'], 1)
        sent = json.dumps(o.bodies[-1])
        self.assertEqual(o.bodies[-1]['model'], 'qwen2.5:7b')
        self.assertEqual([m['role'] for m in o.bodies[-1]['messages']], ['system', 'user'])
        self.assertIn('HELP NOTE: ' + a['guide'], o.bodies[-1]['messages'][0]['content'])
        self.assertEqual(o.bodies[-1]['messages'][1]['content'], 'advance kaise likhun')
        for private in ('245000', '245,000', 'Steel', 'Plot 883'):
            self.assertNotIn(private, sent, 'no entries leave this PC')

    def test_data_questions_never_reach_the_server(self):
        o = FakeOllama(); self.addCleanup(o.close)
        self.assertEqual(self.chat(self.server(o)).ask(self.c, 'steel november'), {'route': 'data', 'chat': True, 'explain': False})
        self.assertEqual(o.bodies, [])

    def test_server_off_shows_the_builtin_guide_with_one_message(self):
        dead = type('O', (), {'base': f'http://127.0.0.1:{free_port()}'})()
        chat = self.chat(self.server(dead))
        a = chat.ask(self.c, 'advance kaise likhun')
        st = until(lambda: (lambda x: x if x['state'] in ('done', 'error') else None)(chat.get(a['id'])))
        self.assertEqual(st['state'], 'error'); self.assertIn('did not answer', st['error'])
        self.assertIn('Contractor Agreements', st['guide'])

    def test_address_changed_to_the_internet_is_refused_before_sending(self):
        chat = self.chat({'server': {'url': 'http://8.8.8.8:11434', 'model': 'm', 'on': True, 'speed': {'ok': True}}})
        a = chat.ask(self.c, 'advance kaise likhun')
        st = until(lambda: (lambda x: x if x['state'] in ('done', 'error') else None)(chat.get(a['id'])))
        self.assertEqual(st['state'], 'error'); self.assertIn('on the internet', st['error'])

    def test_untested_or_slow_server_is_not_used(self):
        o = FakeOllama(); self.addCleanup(o.close)
        a = self.chat(self.server(o, ok=False)).ask(self.c, 'advance kaise likhun')
        self.assertEqual((a['state'], a['model'], a['ai_available']), ('done', None, False))

    def test_routes_on_this_pc(self):
        o = FakeOllama(); self.addCleanup(o.close)
        s, d, _ = self.e.req('POST', '/api/ai/server-models', {'url': o.url})
        self.assertEqual((s, d), (200, {'url': o.base, 'models': ['qwen2.5:7b']}))
        s, d, _ = self.e.req('POST', '/api/ai/server-models', {'url': '1.1.1.1'})
        self.assertEqual(s, 400); self.assertIn('on the internet', d['error'])
        s, d, _ = self.e.req('POST', '/api/ai/server-use', {'url': o.url, 'model': 'qwen2.5:7b'})
        self.assertEqual(s, 200)
        wait(self.e.app.AI)
        st = self.e.req('GET', '/api/ai/status')[1]['server']
        self.assertTrue(st['on'], st)
        self.assertTrue(self.e.req('POST', '/api/ai/server-off', {})[1]['server']['on'] is False)
        self.assertEqual(self.e.app.load_settings()['ai']['server']['url'], o.base, 'saved in settings, survives restarts')


class Phone(unittest.TestCase):
    """A paired phone asks over the sealed sync channel (ai_ask / ai_answer / ai_stop) and gets the same guide answer."""
    def setUp(self):
        from test_sync import Phone as P
        sys.modules.pop('sync', None)
        self.e = Env('ai-phone'); self.addCleanup(self.e.close)
        self.e.app.update_settings(lambda s: s.setdefault('lan', {}).update(enabled=True))
        lid = self.e.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot', 'opening': 0})[1]['id']
        add(self.e, lid, 'Steel 2 ton', 245000, date='2026-11-01', category='Material')
        self.p = P(self.e); st, _ = self.p.pair(); self.assertEqual(st, 200)

    def answer(self, a):
        end = time.time() + 15
        while a.get('state') in ('starting', 'writing') and time.time() < end:
            time.sleep(0.1); st, a = self.p.call('ai_answer', {'id': a['id']}); self.assertEqual(st, 200)
        return a

    def test_without_ai_the_phone_gets_the_builtin_guide(self):
        st, a = self.p.call('ai_ask', {'q': 'advance kaise likhun'})
        self.assertEqual(st, 200)
        self.assertEqual((a['route'], a['state'], a['model'], a['topic']), ('guide', 'done', None, 'advance'))
        self.assertIn('Contractor Agreements', a['guide'])
        self.assertEqual(self.p.call('ai_ask', {'q': 'steel november'})[1], {'route': 'data'})
        self.assertEqual(self.p.call('ai_ask', {'q': '  '})[1]['error'], 'invalid')

    def test_phone_question_uses_the_computers_ai_server_and_sends_no_entries(self):
        o = FakeOllama(); self.addCleanup(o.close)
        self.e.app.update_settings(lambda s: s.setdefault('ai', {}).update(server={'url': o.base, 'model': 'qwen2.5:7b', 'on': True, 'speed': {'ok': True, 'tps': 20}}))
        st, a = self.p.call('ai_ask', {'q': 'advance kaise likhun'})
        self.assertEqual((st, a['state'], a['source']), (200, 'starting', 'server'))
        done = self.answer(a)
        self.assertEqual(done['state'], 'done', done); self.assertIn('advance', done['text'].lower())
        sent = json.dumps(o.bodies[-1])
        for private in ('245000', 'Steel', 'Plot 883'):
            self.assertNotIn(private, sent)
        st, a = self.p.call('ai_ask', {'q': 'cash ya bank?'})
        self.assertEqual(self.p.call('ai_stop', {'id': a['id']})[1], {'ok': True})
        self.assertIn(self.answer(self.p.call('ai_answer', {'id': a['id']})[1])['state'], ('stopped', 'done'))

    def test_a_question_on_the_computer_does_not_replace_the_phones_answer(self):
        o = FakeOllama(delay=0.05); self.addCleanup(o.close)
        self.e.app.update_settings(lambda s: s.setdefault('ai', {}).update(server={'url': o.base, 'model': 'qwen2.5:7b', 'on': True, 'speed': {'ok': True, 'tps': 20}}))
        a = self.p.call('ai_ask', {'q': 'advance kaise likhun'})[1]
        self.e.post('/api/ai/ask', {'q': 'cash ya bank?'})
        self.assertEqual(self.answer(a)['state'], 'done')

    def test_routes_are_not_offered_without_the_app_hook(self):
        self.e.app.SYNC.ai = None
        self.assertEqual(self.p.call('ai_ask', {'q': 'advance kaise likhun'})[1]['error'], 'unknown_route')


if __name__ == '__main__':
    unittest.main()
