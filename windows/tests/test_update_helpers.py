"""Deep audit 2026-11-28, update findings H4, H8, M10 and L7: the rollback helper, the background updater after a
failed download, the update helper on a non-ASCII path and pre-release ordering. Everything runs on fake install
folders and a throwaway signing key inside the test's own temporary folder; no real installer, registry change or
program start happens (those lines of the helpers are replaced with a marker file before they run)."""
import base64, datetime, hashlib, json, os, shutil, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import updates   # noqa: E402

NO_WINDOW = 0x08000000


def tree(p):
    return sorted((str(x.relative_to(p)), x.read_text() if x.is_file() else None) for x in Path(p).rglob('*'))


class Order(unittest.TestCase):
    def test_l7_release_candidate_comes_after_beta_and_before_the_release(self):
        v = updates.vtuple
        self.assertLess(v('2.8.0-beta.2'), v('2.8.0-rc.1'))
        self.assertLess(v('2.8.0-rc.1'), v('2.8.0-rc.2'))
        self.assertLess(v('2.8.0-rc.9'), v('2.8.0'))
        self.assertEqual(v('2.8.0-b.3'), v('2.8.0-beta.3'))
        self.assertLess(v('2.7.9'), v('2.8.0-beta.1'))
        man = {'sequence': 1, 'releases': [{'version': '2.9.0-beta.4', 'channel': 'beta'}, {'version': '2.9.0-rc.1', 'channel': 'beta'}]}
        self.assertEqual(updates.select_release(man, 'beta', '2.8.0', 1)['version'], '2.9.0-rc.1', 'the newer rc is offered, not the beta')
        man = {'sequence': 1, 'releases': [{'version': '2.9.0-beta.4', 'channel': 'beta'}]}
        self.assertIsNone(updates.select_release(man, 'beta', '2.9.0-rc.1', 1), 'a beta is never offered over a newer rc')


@unittest.skipUnless(os.name == 'nt', 'Windows batch helpers')
class Helpers(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb-upd-')); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.odd = self.tmp / 'Müller عمر'                       # a user / install folder with non-ASCII letters
        (self.odd / 'Temp').mkdir(parents=True)
        old = tempfile.tempdir; tempfile.tempdir = str(self.odd / 'Temp'); self.addCleanup(setattr, tempfile, 'tempdir', old)

    def run_script(self, script, env, timeout=120):
        return subprocess.run(updates.helper_command(script), env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              creationflags=NO_WINDOW, timeout=timeout)

    def test_m10_update_helper_runs_the_installer_from_a_non_ascii_folder(self):
        data = self.odd / 'KharchaBookLite'; (data / 'Updates').mkdir(parents=True)
        inst = self.odd / 'Programs' / 'KharchaBook Lite'; inst.mkdir(parents=True)
        shutil.copy(Path(os.environ['SystemRoot']) / 'System32' / 'whoami.exe', inst / 'KharchaBook.exe')
        installer = data / 'Updates' / 'KharchaBook-Lite-Setup-9.9.9.exe'
        shutil.copy(Path(os.environ['SystemRoot']) / 'System32' / 'whoami.exe', installer)   # stand-in installer
        expected = subprocess.run([str(installer), '/S'], capture_output=True, creationflags=NO_WINDOW).returncode
        result = data / '.update_result'
        script, env = updates.write_update_script(installer, inst, result, '9.9.9')
        text = script.read_text(encoding='ascii')                  # the file itself is plain ASCII
        self.assertNotIn('Müller', text)
        start = 'start "" "%KB_INST%\\KharchaBook.exe"'
        self.assertEqual(text.count(start), 1)
        script.write_text(text.replace(start, 'if exist "%KB_INST%\\KharchaBook.exe" >"%KB_RESULT%.restart" echo yes'), encoding='ascii')
        self.run_script(script, env)
        self.assertTrue(result.is_file(), 'the installer ran and its result was written in the data folder')
        self.assertEqual(result.read_text().strip(), str(expected))
        self.assertTrue(Path(str(result) + '.restart').is_file(), 'the app restart finds the non-ASCII install folder')
        with self.assertRaises(updates.UpdateError):
            updates.write_update_script(installer, inst, str(result) + '"&x', '9.9.9')

    # ---- H4: rollback helper
    def make_install(self):
        inst = self.odd / 'Install'
        (inst / '_internal').mkdir(parents=True); (inst / 'previous' / '_internal').mkdir(parents=True)
        (inst / 'KharchaBook.exe').write_text('NEW exe'); (inst / '_internal' / 'new.dll').write_text('NEW runtime')
        (inst / 'previous' / 'KharchaBook.exe').write_text('OLD exe'); (inst / 'previous' / '_internal' / 'old.dll').write_text('OLD runtime')
        (inst / 'previous' / 'version.txt').write_text('2.8.0')
        return inst

    def rollback(self, inst, hold=None, release_after=None, pid=None, image='KharchaBook.exe', wait=60):
        sys.modules.pop('app', None); old = os.environ.get('KHARCHABOOK_HOME')
        os.environ['KHARCHABOOK_HOME'] = str(self.tmp / 'home')
        try:
            import app
        finally:
            if old is None:
                os.environ.pop('KHARCHABOOK_HOME', None)
            else:
                os.environ['KHARCHABOOK_HOME'] = old
        # By default the "app" is this test process: its program is python.exe, not KharchaBook.exe, so it counts as exited.
        script, env = app.write_rollback_script(inst, '2.8.0', pid=pid or os.getpid(), image=image, wait=wait)
        text = script.read_text(encoding='ascii'); self.assertNotIn('Install', text)
        start = 'start "" "%INST%\\KharchaBook.exe"'
        self.assertEqual(text.count(start), 2)
        marker = self.tmp / 'started.txt'; marker.unlink(missing_ok=True)
        text = text.replace(start, f'>>"{marker}" type "%INST%\\KharchaBook.exe"').replace('reg add', 'rem reg add')
        script.write_text(text, encoding='ascii')
        f = open(hold, 'rb') if hold else None
        if f and release_after:
            threading.Timer(release_after, f.close).start()
        try:
            self.run_script(script, env)
        finally:
            if f:
                f.close()
        return marker.read_text(errors='replace').strip() if marker.is_file() else None

    def start_fake_app(self, inst, seconds):
        """A real running KharchaBook.exe (a copy of ping.exe) in the install folder, like the app that is closing."""
        exe = inst / 'KharchaBook.exe'; exe.unlink()
        shutil.copy(Path(os.environ['SystemRoot']) / 'System32' / 'PING.EXE', exe)
        proc = subprocess.Popen([str(exe), '-n', str(seconds + 1), '127.0.0.1'], stdout=subprocess.DEVNULL, creationflags=NO_WINDOW)
        self.addCleanup(lambda: (proc.poll() is None and proc.kill(), proc.wait()))
        time.sleep(0.3)
        exe.rename(inst / 'renamed.exe'); (inst / 'renamed.exe').rename(exe)   # a running exe CAN be renamed on Windows
        return proc, exe.read_bytes()

    def test_h4_rollback_waits_for_the_running_app_process_to_exit(self):
        inst = self.make_install(); proc, _ = self.start_fake_app(inst, 5)
        t0 = time.monotonic()
        started = self.rollback(inst, pid=proc.pid)
        self.assertIsNotNone(proc.poll(), 'the helper finished only after the app process had exited')
        self.assertGreater(time.monotonic() - t0, 4)
        self.assertEqual((inst / 'KharchaBook.exe').read_text(), 'OLD exe')
        self.assertEqual(sorted(str(x.relative_to(inst)) for x in inst.rglob('*')),
                         ['KharchaBook.exe', '_internal', '_internal\\old.dll', 'version.txt'], 'no _rb or previous left behind')
        self.assertEqual(started, 'OLD exe', 'the previous version is started')

    def test_h4_rollback_helper_waits_for_this_process_by_default(self):
        sys.modules.pop('app', None); old = os.environ.get('KHARCHABOOK_HOME')
        os.environ['KHARCHABOOK_HOME'] = str(self.tmp / 'home')
        try:
            import app
        finally:
            if old is None:
                os.environ.pop('KHARCHABOOK_HOME', None)
            else:
                os.environ['KHARCHABOOK_HOME'] = old
        script, env = app.write_rollback_script(self.make_install(), '2.8.0')   # what rollback() starts
        self.assertEqual((env['KB_PID'], env['KB_IMAGE'], env['KB_WAIT']), (str(os.getpid()), Path(sys.executable).name, '60'))
        self.assertIn('tasklist', script.read_text(encoding='ascii'))
        with self.assertRaises(app.updates.UpdateError):
            app.write_rollback_script(self.odd, '2.8.0', image='a" & calc.exe')

    def test_h4_rollback_gives_up_unchanged_while_the_app_keeps_running(self):
        inst = self.make_install(); proc, running = self.start_fake_app(inst, 30)
        started = self.rollback(inst, pid=proc.pid, wait=3)
        self.assertIsNone(proc.poll(), 'the app was still running')
        self.assertEqual((inst / 'KharchaBook.exe').read_bytes(), running, 'the running version was not moved')
        self.assertEqual((inst / '_internal' / 'new.dll').read_text(), 'NEW runtime')
        self.assertEqual((inst / 'previous' / 'KharchaBook.exe').read_text(), 'OLD exe', 'the previous copy is kept')
        self.assertFalse((inst / '_rb').exists())
        self.assertIsNotNone(started, 'the current version is opened again')

    def test_h4_rollback_waits_for_the_app_to_exit_then_swaps_versions(self):
        inst = self.make_install()
        started = self.rollback(inst, hold=inst / 'KharchaBook.exe', release_after=2.5)   # the app is still closing
        self.assertEqual(tree(inst), [('KharchaBook.exe', 'OLD exe'), ('_internal', None), ('_internal\\old.dll', 'OLD runtime'),
                                      ('version.txt', '2.8.0')])
        self.assertEqual(started, 'OLD exe', 'the previous version is started')

    def test_h4_rollback_with_a_runtime_file_open_changes_nothing_and_restarts(self):
        inst = self.make_install(); before = tree(inst)
        started = self.rollback(inst, hold=inst / '_internal' / 'new.dll')
        self.assertEqual(tree(inst), before, 'nothing changed; the previous copy is kept')
        self.assertEqual(started, 'NEW exe', 'the current version is started again')

    def test_h4_rollback_failing_late_undoes_every_step(self):
        inst = self.make_install(); before = tree(inst)
        started = self.rollback(inst, hold=inst / 'previous' / 'KharchaBook.exe')   # the last move fails
        self.assertEqual(tree(inst), before, 'old runtime back in previous, new runtime and exe back on top, no nesting')
        self.assertEqual(started, 'NEW exe')

    def test_h4_rollback_never_deletes_leftovers_of_an_earlier_attempt(self):
        inst = self.make_install(); (inst / '_rb').mkdir(); (inst / '_rb' / 'KharchaBook.exe').write_text('kept')
        before = tree(inst)
        started = self.rollback(inst)
        self.assertEqual(tree(inst), before, 'an earlier attempt\'s files are kept, nothing swapped')
        self.assertEqual(started, 'NEW exe')


class OfficialSource(unittest.TestCase):
    """Owner 2026-12-08: Settings shows "KharchaBook official updates (signed)"; the address sits under Advanced."""
    def setUp(self):
        from test_backend import Env
        self.e = Env('upd-official'); self.addCleanup(self.e.close); self.app = self.e.app

    def test_a_real_install_starts_with_the_official_address_and_a_test_home_with_none(self):
        app = self.app
        self.assertEqual(app.update_cfg()['source'], 'folder', 'a KHARCHABOOK_HOME copy never reaches the internet by itself')
        home = os.environ.pop('KHARCHABOOK_HOME', None)
        try: cfg = app.update_cfg()
        finally:
            if home is not None: os.environ['KHARCHABOOK_HOME'] = home
        self.assertEqual((cfg['source'], cfg['url']), ('https', app.OFFICIAL_UPDATES))
        self.assertTrue(app.official_updates(cfg))
        self.assertTrue(app.official_updates({'source': 'https', 'url': app.OFFICIAL_UPDATES + '/releases/latest/download/'}))
        self.assertFalse(app.official_updates({'source': 'https', 'url': 'https://example.com/feed'}))
        self.assertFalse(app.official_updates({'source': 'folder', 'url': app.OFFICIAL_UPDATES}))

    def test_use_official_sets_the_official_address_and_the_screen_is_told(self):
        s, d, _ = self.e.put('/api/updates/config', {'source': 'https', 'url': 'https://example.com/feed'})
        self.assertEqual(s, 200); self.assertFalse(d['config']['official'])
        s, d, _ = self.e.put('/api/updates/config', {'official': True})
        self.assertEqual(s, 200)
        self.assertEqual((d['config']['source'], d['config']['url'], d['config']['official']), ('https', self.app.OFFICIAL_UPDATES, True))


class BackgroundUpdater(unittest.TestCase):
    """H8 with the real check, signature, download and SHA-256 code; only the signing key is a test key."""
    def setUp(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization
        from test_backend import Env
        self.e = Env('upd-h8'); self.addCleanup(self.e.close); app = self.app = self.e.app
        self.key = Ed25519PrivateKey.generate()
        pub = base64.b64encode(self.key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
        keys = list(app.updates.TRUSTED_KEYS); app.updates.TRUSTED_KEYS[:] = [pub]
        self.addCleanup(app.updates.TRUSTED_KEYS.__setitem__, slice(None), keys)
        saved = dict(app.UPD); self.addCleanup(lambda: (app.UPD.clear(), app.UPD.update(saved)))
        app.UPD.clear(); app.UPD.update(state='idle', error=None, release=None, progress=0, staged=None, checked_at=None)
        self.feed = self.e.home / 'feed'; self.feed.mkdir()
        self.exe = b'MZ' + os.urandom(4000)
        (self.feed / 'KharchaBook-Lite-Setup-99.0.0.exe').write_bytes(self.exe)
        app.update_settings(lambda s: s.update(updates={'source': 'folder', 'folder': str(self.feed), 'last_sequence': 0, 'check_interval': 86400}))   # H8 is about the daily choice
        self.calls = {'check': 0, 'download': 0}
        real_check, real_dl = app.check_updates, app.download_update
        self.clock = None
        def check(manual=False):          # the real check stamps the wall clock; the test's clock is simulated
            self.calls['check'] += 1; r = real_check(manual)
            if app.UPD['state'] in ('available', 'uptodate'):   # a successful check saved last_check
                app.update_settings(lambda s: s['updates'].update(last_check=self.clock.isoformat(timespec='seconds')))
            return r
        def download():
            self.calls['download'] += 1; return real_dl()
        app.check_updates, app.download_update = check, download
        self.addCleanup(setattr, app, 'check_updates', real_check); self.addCleanup(setattr, app, 'download_update', real_dl)

    def publish(self, seq, sha):
        rel = {'version': '99.0.0', 'channel': 'stable', 'installer': 'KharchaBook-Lite-Setup-99.0.0.exe', 'sha256': sha,
               'size': len(self.exe), 'schema': self.app.store.SCHEMA_VERSION}
        data = json.dumps({'format': updates.FORMAT, 'sequence': seq, 'releases': [rel]}).encode()
        (self.feed / updates.MANIFEST).write_bytes(data); (self.feed / updates.SIGNATURE).write_bytes(base64.b64encode(self.key.sign(data)))

    def test_h8_failed_download_keeps_daily_checks_and_stops_hourly_redownloads(self):
        app = self.app
        self.publish(10, '1' * 64)                       # the publisher's first manifest pins a wrong hash
        t0 = datetime.datetime.now().replace(microsecond=0)
        def step(at):
            self.clock = at; app.auto_update_step(at)
        step(t0)
        self.assertEqual((app.UPD['state'], self.calls), ('error', {'check': 1, 'download': 1}))
        for h in range(1, 24):                           # the rest of the first day, hourly
            step(t0 + datetime.timedelta(hours=h))
        self.assertEqual(self.calls, {'check': 1, 'download': app.DOWNLOAD_TRIES}, 'a few retries, not one every hour')
        for h in range(24, 49):                          # the bad release is still published the next day
            step(t0 + datetime.timedelta(hours=h, minutes=30))
        self.assertEqual(self.calls['check'], 2, 'the daily check still runs after a failed download')
        self.assertEqual(self.calls['download'], 2 * app.DOWNLOAD_TRIES)
        self.publish(11, hashlib.sha256(self.exe).hexdigest())   # the publisher fixes it with a new signed manifest
        for h in range(49, 74):
            step(t0 + datetime.timedelta(hours=h, minutes=45))
        self.assertEqual(app.UPD['state'], 'ready', app.UPD.get('error'))
        self.assertEqual(Path(app.UPD['staged']).read_bytes(), self.exe)
        self.assertEqual(self.calls['check'], 3)


if __name__ == '__main__':
    unittest.main()
