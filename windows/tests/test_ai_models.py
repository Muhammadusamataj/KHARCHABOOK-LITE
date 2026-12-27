"""AI model manager (Phase B): the owner's storage rules, one test each. A local test server and small fake model
files stand in for the real downloads; the real catalogue is checked for pinned sizes/fingerprints only."""
import hashlib, http.server, io, json, os, shutil, sys, tempfile, threading, time, unittest, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ai_models   # noqa: E402

GB = 1024 ** 3


def wait(m, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        if not m.lock.locked() and m.job.get('state') != 'running':
            return m.job
        time.sleep(0.02)
    raise AssertionError('job did not finish: %r' % m.job)


class Server:
    """Serves fixed blobs with HTTP Range support; can cut a response short to simulate a dropped connection."""
    def __init__(self, blobs):
        self.blobs, self.hits, self.cut_after = blobs, [], None
        self.no_range = False
        outer = self
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                name = self.path.lstrip('/'); data = outer.blobs.get(name)
                outer.hits.append((name, self.headers.get('Range')))
                if data is None:
                    self.send_response(404); self.end_headers(); return
                start = 0; rng = None if outer.no_range else self.headers.get('Range')
                if rng:
                    start = int(rng.split('=')[1].split('-')[0])
                    self.send_response(206); self.send_header('Content-Range', f'bytes {start}-{len(data)-1}/{len(data)}')
                else:
                    self.send_response(200)
                body = data[start:]
                self.send_header('Content-Length', str(len(body))); self.end_headers()
                if outer.cut_after is not None:
                    self.wfile.write(body[:outer.cut_after]); outer.cut_after = None; self.wfile.flush(); self.connection.close(); return
                self.wfile.write(body)
        self.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f'http://127.0.0.1:{self.httpd.server_port}/'

    def close(self):
        self.httpd.shutdown(); self.httpd.server_close()


class AIModels(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb-ai-')); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.small = os.urandom(3 * 1024 * 1024 + 17); self.medium = os.urandom(5 * 1024 * 1024 + 3)
        zb = io.BytesIO()
        with zipfile.ZipFile(zb, 'w') as z:
            z.writestr('llama-server.exe', b'MZ fake engine'); z.writestr('ggml.dll', b'fake')
        self.engine = zb.getvalue()
        self.srv = Server({'s.gguf': self.small, 'm.gguf': self.medium, 'e.zip': self.engine}); self.addCleanup(self.srv.close)
        sha = lambda b: hashlib.sha256(b).hexdigest()
        cat = {'engine': {'id': 'eng-1', 'name': 'AI engine', 'file': 'e.zip', 'url': self.srv.base + 'e.zip', 'size': len(self.engine), 'sha256': sha(self.engine)},
               'models': [{'id': 'small', 'name': 'Small', 'file': 's.gguf', 'url': self.srv.base + 's.gguf', 'size': len(self.small), 'sha256': sha(self.small), 'min_ram_gb': 6},
                          {'id': 'medium', 'name': 'Medium', 'file': 'm.gguf', 'url': self.srv.base + 'm.gguf', 'size': len(self.medium), 'sha256': sha(self.medium), 'min_ram_gb': 12}]}
        (self.tmp / 'cat.json').write_text(json.dumps(cat)); os.environ['KHARCHABOOK_AI_CATALOG'] = str(self.tmp / 'cat.json')
        self.addCleanup(os.environ.pop, 'KHARCHABOOK_AI_CATALOG', None)
        # The catalogue override is a test hook: like the others it is only honoured in a test copy.
        self._home = os.environ.get('KHARCHABOOK_HOME')
        os.environ['KHARCHABOOK_HOME'] = str(self.tmp)
        self.addCleanup(lambda: os.environ.__setitem__('KHARCHABOOK_HOME', self._home) if self._home is not None
                        else os.environ.pop('KHARCHABOOK_HOME', None))
        self.settings = {}

    def mgr(self):
        return ai_models.Manager(lambda: dict(self.settings), lambda fn: fn(self.settings))

    def state(self, m, i):
        return next(r for r in m.status()['items'] if r['id'] == i)

    def test_pinned_catalogue_is_complete(self):
        os.environ.pop('KHARCHABOOK_AI_CATALOG')
        for x in ai_models.items():
            self.assertTrue(x['url'].startswith('https://'), x['id'])
            self.assertRegex(x['sha256'], r'^[0-9a-f]{64}$'); self.assertGreater(x['size'], 1_000_000)
            self.assertNotIn('/main/', x['url'], 'pinned to a fixed commit, not a moving branch')

    def test_catalogue_override_is_ignored_outside_a_test_copy(self):
        self.assertEqual(ai_models.catalog()['engine']['id'], 'eng-1', 'the test copy may use its own list')
        home = os.environ.pop('KHARCHABOOK_HOME')
        try:
            self.assertIs(ai_models.catalog(), ai_models.CATALOG,
                          'a real install cannot be pointed at another model list by the environment')
        finally:
            os.environ['KHARCHABOOK_HOME'] = home

    def test_recommendation_and_suggested_folder(self):
        hw = {'ram_total': 16 * GB, 'threads': 8, 'drives': [{'drive': 'C:', 'free': 30 * GB}, {'drive': 'J:', 'free': 90 * GB}]}
        os.environ.pop('KHARCHABOOK_AI_CATALOG')
        self.assertEqual(ai_models.recommend(hw), 'medium')
        self.assertEqual(ai_models.recommend({**hw, 'ram_total': 4 * GB}), 'basic', 'too little memory: no download')
        self.assertEqual(ai_models.recommend({**hw, 'ram_total': 32 * GB, 'threads': 4}), 'medium', 'large needs 6+ threads')
        self.assertEqual(ai_models.recommend({**hw, 'ram_total': 32 * GB}), 'large')
        self.assertEqual(ai_models.recommend(hw, free_space=2 * GB), 'small', 'not enough disk for medium')
        self.assertTrue(ai_models.suggest_folder(hw).startswith('J:'), 'the drive with the most space')

    def test_rule1_folder_chosen_once_survives_restart(self):
        m = self.mgr(); folder = self.tmp / 'models'
        m.choose_folder(str(folder))
        self.assertEqual(self.mgr().folder(), str(folder), 'a new start reads the same folder')
        self.assertTrue((folder / ai_models.MANIFEST).is_file(), 'rule 7: the folder carries its own list')
        self.assertEqual(m.status()['folder'], str(folder))

    def test_rule2_existing_folder_is_adopted_without_download(self):
        folder = self.tmp / 'copied'; folder.mkdir()
        (folder / 's.gguf').write_bytes(self.small)
        (folder / 'my medium copy.gguf').write_bytes(self.medium)        # renamed copy: matched by size + fingerprint
        m = self.mgr(); m.choose_folder(str(folder), 'existing'); wait(m)
        self.assertEqual((self.state(m, 'small')['state'], self.state(m, 'medium')['state']), ('ready', 'ready'))
        self.assertEqual(self.srv.hits, [], 'nothing was downloaded')
        with self.assertRaisesRegex(ai_models.AIError, 'not downloaded again'):
            m.download('small')
        man = ai_models.read_manifest(folder); self.assertEqual(man['files']['medium']['path'], 'my medium copy.gguf')

    def test_rule2_damaged_copy_is_not_used_and_not_deleted(self):
        folder = self.tmp / 'bad'; folder.mkdir()
        bad = bytearray(self.small); bad[100] ^= 1; (folder / 's.gguf').write_bytes(bad)
        m = self.mgr(); m.choose_folder(str(folder), 'existing'); wait(m)
        self.assertEqual(self.state(m, 'small')['state'], 'unchecked')
        self.assertIsNone(m.model_path('small'), 'a file that fails the check is never used')
        self.assertTrue((folder / 's.gguf').is_file(), 'rule 6: and it is not deleted')

    def test_rule4_interrupted_download_resumes_with_range(self):
        folder = self.tmp / 'dl'; m = self.mgr(); m.choose_folder(str(folder))
        m.download('eng-1'); wait(m)                                 # engine first, so only the model download is cut
        self.srv.cut_after = 1024 * 1024 + 5
        m.download('small'); j = wait(m)
        self.assertEqual(j['state'], 'error'); self.assertIn('Resume', j['error'])
        self.assertEqual(self.state(m, 'small')['state'], 'partial')
        self.assertEqual(self.state(m, 'small')['partial'], 1024 * 1024 + 5)
        m.download('small'); self.assertEqual(wait(m)['state'], 'done')
        self.assertEqual(self.srv.hits[-1], ('s.gguf', 'bytes=1048581-'), 'continued from the partial file')
        self.assertEqual((folder / 's.gguf').read_bytes(), self.small)
        self.assertFalse((folder / 's.gguf.part').exists())
        self.assertEqual(self.state(m, 'small')['state'], 'ready')

    def test_a_server_that_ignores_resume_starts_over_instead_of_failing(self):
        folder = self.tmp / 'no-range'; m = self.mgr(); m.choose_folder(str(folder))
        m.download('eng-1'); wait(m)
        (folder / 's.gguf.part').write_bytes(self.small[:100000])
        self.srv.no_range = True
        self.addCleanup(setattr, self.srv, 'no_range', False)
        m.download('small'); self.assertEqual(wait(m)['state'], 'done')
        self.assertEqual((folder / 's.gguf').read_bytes(), self.small, 'the part was replaced, not appended')

    def test_a_complete_partial_file_is_checked_not_downloaded_again(self):
        # 2026-11-28 audit: a .part file that was already complete asked the server for 'bytes=<size>-' (an error).
        folder = self.tmp / 'full'; m = self.mgr(); m.choose_folder(str(folder))
        m.download('eng-1'); wait(m); hits = len(self.srv.hits)
        (folder / 's.gguf.part').write_bytes(self.small)
        m.download('small'); self.assertEqual(wait(m)['state'], 'done')
        self.assertEqual(len(self.srv.hits), hits, 'nothing was requested')
        self.assertEqual(self.state(m, 'small')['state'], 'ready')

    def test_move_leaves_no_engine_behind(self):
        old = self.tmp / 'mv-old'; m = self.mgr(); m.choose_folder(str(old)); m.download('small'); wait(m)
        self.assertTrue((old / 'engine').is_dir())
        m.choose_folder(str(self.tmp / 'mv-new'), 'move'); self.assertEqual(wait(m)['state'], 'done')
        self.assertFalse((old / 'engine').exists(), 'the unpacked engine moved too')
        self.assertTrue(m.engine_path())

    def test_cancel_keeps_partial_and_bad_download_is_set_aside(self):
        folder = self.tmp / 'c'; m = self.mgr(); m.choose_folder(str(folder))
        self.srv.blobs['s.gguf'] = bytes(len(self.small))      # wrong bytes, right size
        m.download('small'); j = wait(m)
        self.assertEqual(j['state'], 'error'); self.assertIn('did not match', j['error'])
        self.assertFalse((folder / 's.gguf').exists(), 'a file that fails the fingerprint is never used')
        self.assertTrue((folder / 's.gguf.part.bad').exists(), 'it is set aside, not silently deleted')

    def test_rule3_move_copies_verifies_then_removes_old_without_download(self):
        old = self.tmp / 'old'; m = self.mgr(); m.choose_folder(str(old)); m.download('small'); wait(m)
        hits = len(self.srv.hits)
        new = self.tmp / 'new'; m.choose_folder(str(new), 'move'); self.assertEqual(wait(m)['state'], 'done')
        self.assertEqual(len(self.srv.hits), hits, 'moving never downloads')
        self.assertEqual(m.folder(), str(new)); self.assertEqual(self.state(m, 'small')['state'], 'ready')
        self.assertEqual((new / 's.gguf').read_bytes(), self.small); self.assertFalse((old / 's.gguf').exists())

    def test_rule5_missing_folder_is_reported_and_never_redownloaded(self):
        folder = self.tmp / 'usb'; m = self.mgr(); m.choose_folder(str(folder)); m.download('small'); wait(m)
        shutil.rmtree(folder); hits = len(self.srv.hits)
        st = m.status()
        self.assertFalse(st['folder_exists']); self.assertEqual(self.state(m, 'small')['state'], 'folder_missing')
        with self.assertRaisesRegex(ai_models.AIError, 'cannot be found .*Nothing will be downloaded again by itself'):
            m.download('small')
        self.assertEqual(len(self.srv.hits), hits)
        self.assertEqual(m.folder(), str(folder), 'the saved folder is not changed behind the owner\'s back')

    def test_rule6_only_owner_delete_removes_a_model(self):
        folder = self.tmp / 'd'; m = self.mgr(); m.choose_folder(str(folder)); m.download('small'); wait(m)
        self.mgr().status(); m.choose_folder(str(folder))           # restarts / re-choosing never remove anything
        with self.assertRaisesRegex(ai_models.AIError, 'Please wait'):
            m.delete('small')                                        # never while a check is running
        wait(m)
        self.assertTrue((folder / 's.gguf').is_file())
        self.assertEqual(m.delete('small'), ['s.gguf']); self.assertEqual(self.state(m, 'small')['state'], 'missing')

    def test_delete_holds_the_job_lock_not_just_a_peek(self):
        folder = self.tmp / 'dl'; m = self.mgr(); m.choose_folder(str(folder)); m.download('small'); wait(m)
        class LooksFree:
            def locked(self): return False
            def acquire(self, blocking=False): return False
            def release(self): raise AssertionError('released a lock it never took')
        m.lock = LooksFree()
        with self.assertRaisesRegex(ai_models.AIError, 'Please wait'):
            m.delete('small')
        self.assertTrue((folder / 's.gguf').is_file(), 'nothing is removed without the lock')

    def test_h5_manifest_path_outside_the_folder_is_never_used_moved_or_deleted(self):
        # Deep audit H5: the folder's own list (kharchabook-models.json) can be edited or copied from anywhere.
        # A path in it that leaves the AI folder must never make a file Ready, be moved, or be deleted.
        old = self.tmp / 'h5' / 'ai'; outside = self.tmp / 'h5' / 'victim.gguf'
        m = self.mgr(); m.choose_folder(str(old))
        outside.write_bytes(self.small)                                  # a valid model file OUTSIDE the AI folder
        sha = hashlib.sha256(self.small).hexdigest()
        man = ai_models.read_manifest(old)
        man['files']['small'] = {'path': '../victim.gguf', 'size': len(self.small), 'sha256': sha}
        ai_models.write_manifest(old, man)
        self.assertEqual(self.state(m, 'small')['state'], 'missing', 'a file outside the AI folder is never Ready')
        self.assertIsNone(m.model_path('small'))
        (old / 'victim.gguf').write_bytes(self.small)                    # same name inside the folder
        m.choose_folder(str(self.tmp / 'h5' / 'new'), 'move'); wait(m)
        self.assertTrue(outside.is_file(), 'moving the AI folder never deletes a file outside it')
        self.assertEqual(outside.read_bytes(), self.small)
        for bad in ('C:/Windows/notepad.exe', '..', '.', '', 5, None):
            ai_models.write_manifest(old, {'files': {'small': {'path': bad, 'size': 1, 'sha256': sha}, 'junk': 'x'}})
            self.assertEqual(ai_models.read_manifest(old)['files'], {}, f'unsafe entry {bad!r} is dropped')

    def test_h6_existing_folder_with_a_stale_list_does_not_keep_a_damaged_model_ready(self):
        # Deep audit H6: a copied folder whose list says Ready, but the model file was damaged in the copy.
        src = self.tmp / 'h6a'; m = self.mgr(); m.choose_folder(str(src)); m.download('small'); wait(m)
        copy = self.tmp / 'h6b'; shutil.copytree(src, copy)
        bad = bytearray(self.small); bad[200] ^= 1; (copy / 's.gguf').write_bytes(bad)
        other = self.mgr(); other.choose_folder(str(copy), 'existing'); self.assertEqual(wait(other)['state'], 'done')
        self.assertNotEqual(self.state(other, 'small')['state'], 'ready')
        self.assertIsNone(other.model_path('small'))
        self.assertNotIn('small', ai_models.read_manifest(copy)['files'])
        self.assertTrue((copy / 's.gguf').is_file(), 'a damaged copy is not deleted')

    def test_h7_folder_cannot_change_while_a_download_runs(self):
        # Deep audit H7: choosing another AI folder during a download switched the saved folder anyway.
        a = self.tmp / 'h7a'; b = self.tmp / 'h7b'; m = self.mgr(); m.choose_folder(str(a))
        gate = threading.Event(); real = ai_models._sha256
        def slow(*args, **kw):
            gate.wait(10); return real(*args, **kw)
        ai_models._sha256 = slow; self.addCleanup(setattr, ai_models, '_sha256', real)
        (a / 's.gguf').write_bytes(self.small); m.choose_folder(str(a), 'existing')   # a check job is now running
        for mode in ('new', 'existing', 'move'):
            with self.assertRaisesRegex(ai_models.AIError, 'Wait for the current AI task'):
                m.choose_folder(str(b), mode)
        self.assertEqual(m.folder(), str(a), 'the saved AI folder did not change')
        self.assertFalse(b.exists(), 'nothing was created in the other folder')
        gate.set(); wait(m)
        self.assertEqual(self.state(m, 'small')['state'], 'ready')

    def test_rule7_another_install_recognises_the_folder(self):
        folder = self.tmp / 'shared'; m = self.mgr(); m.choose_folder(str(folder)); m.download('medium'); wait(m)
        self.settings = {}                                              # a fresh install on another PC
        other = self.mgr(); other.choose_folder(str(folder)); wait(other)
        self.assertEqual(self.state(other, 'medium')['state'], 'ready')

    def test_engine_unpacks_and_one_job_at_a_time(self):
        folder = self.tmp / 'e'; m = self.mgr(); m.choose_folder(str(folder))
        m.download('eng-1'); wait(m)
        self.assertTrue(m.engine_path() and m.engine_path().name == 'llama-server.exe')
        gate = threading.Event()
        def slow(exe, model, stop):
            gate.wait(5); return 3.2, 'ok'
        m.download('small'); wait(m)
        m.speed_test('small', runner=slow)
        with self.assertRaisesRegex(ai_models.AIError, 'Please wait'):
            m.download('medium')
        gate.set(); j = wait(m)
        self.assertEqual(j['result']['suggest'], 'basic', 'too slow for the smallest model: AI off suggested')
        self.assertFalse(self.settings['speed']['ok'])

    def test_model_download_brings_the_engine_it_needs(self):
        # Found on the owner's PC (2.7.21): the model was downloaded, but not the separate engine, so the AI could not run.
        folder = self.tmp / 'g'; m = self.mgr(); m.choose_folder(str(folder))
        m.download('medium'); self.assertEqual(wait(m)['state'], 'done')
        self.assertEqual([h[0] for h in self.srv.hits], ['e.zip', 'm.gguf'], 'engine first, then the model, in one click')
        self.assertEqual((self.state(m, 'eng-1')['state'], self.state(m, 'medium')['state']), ('ready', 'ready'))
        self.assertTrue(m.engine_path())
        m.download('small'); wait(m)
        self.assertEqual([h[0] for h in self.srv.hits], ['e.zip', 'm.gguf', 's.gguf'], 'the engine is never downloaded twice')

    @unittest.skipUnless(os.name == 'nt', 'Windows job objects')
    def test_engine_never_outlives_the_app(self):
        # Found on real hardware: the app quits with os._exit, so llama-server stayed in memory (5.4 GB) after it ended.
        import subprocess
        pidfile = self.tmp / 'engine.pid'
        app = (f"import os, subprocess, sys, time; sys.path.insert(0, {str(Path(ai_models.__file__).parent)!r}); import ai_models\n"
               f"p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
               f"assert ai_models.bind_to_app(p)\n"
               f"open({str(pidfile)!r}, 'w').write(str(p.pid)); time.sleep(0.3); os._exit(0)\n")
        subprocess.run([sys.executable, '-c', app], timeout=30, check=True)
        pid = int(pidfile.read_text())
        end = time.time() + 10
        while time.time() < end:
            alive = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True, text=True).stdout
            if str(pid) not in alive:
                break
            time.sleep(0.2)
        self.assertNotIn(str(pid), alive, 'the engine process ended together with the app')

    def test_speed_ok_makes_model_active(self):
        folder = self.tmp / 'f'; m = self.mgr(); m.choose_folder(str(folder)); m.download('medium'); wait(m)
        m.speed_test('medium', runner=lambda e, mo, s: (9.4, 'fine')); wait(m)
        self.assertEqual((self.settings['speed']['tps'], self.settings['active']), (9.4, 'medium'))
        m.speed_test('medium', runner=lambda e, mo, s: (2.0, 'slow')); j = wait(m)
        self.assertEqual(j['result']['suggest'], 'small')


if __name__ == '__main__':
    unittest.main()
