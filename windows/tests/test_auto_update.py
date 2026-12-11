"""Background updater (2.7.20; 2.9.3: 15 s after start, then every minute with a tiny signature check; installs by itself).
The real signature/SHA-256 checks live in updates.py and are unchanged; here check/download are recorded."""
import datetime, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env   # noqa: E402


class AutoUpdate(unittest.TestCase):
    def setUp(self):
        self.e = Env('auto-update'); self.addCleanup(self.e.close)
        app = self.e.app; self.app = app; self.calls = []
        self.found = {'version': '9.9.9', 'size': 10}
        orig = (app.check_updates, app.download_update, dict(app.UPD))
        def check(manual=False):
            self.calls.append('check'); app.UPD.update(state='available', release=self.found)
        def download():
            self.calls.append('download'); app.UPD.update(state='ready', staged='x', progress=100, download_failed=False)
        app.check_updates, app.download_update = check, download
        app.UPD.clear(); app.UPD.update(state='idle', error=None, release=None, progress=0, staged=None, checked_at=None)
        def restore():
            app.check_updates, app.download_update = orig[0], orig[1]; app.UPD.clear(); app.UPD.update(orig[2])
        self.addCleanup(restore)

    def put(self, d):
        st, r, _ = self.e.req('PUT', '/api/updates/config', d); self.assertEqual(st, 200, r); return r

    def test_defaults_on_and_found_update_is_downloaded_not_installed(self):
        cfg = self.e.get('/api/updates')[1]['config']
        self.assertEqual((cfg['auto_check'], cfg['auto_download']), (True, True))
        self.app.auto_update_step()
        self.assertEqual(self.calls, ['check', 'download'])
        self.assertEqual(self.app.UPD['state'], 'ready', 'ready to install, nothing installed')
        self.calls.clear(); self.app.auto_update_step()
        self.assertEqual(self.calls, [], 'a ready update is not checked or downloaded again')

    def test_download_switch_off_only_checks(self):
        self.put({'auto_download': False})
        self.assertFalse(self.e.get('/api/updates')[1]['config']['auto_download'])
        self.app.auto_update_step()
        self.assertEqual(self.calls, ['check']); self.assertEqual(self.app.UPD['state'], 'available')

    def test_check_switch_off_does_nothing(self):
        self.put({'auto_check': False})
        self.app.auto_update_step(); self.assertEqual(self.calls, [])

    def test_checked_recently_waits_a_day_and_failed_download_retries(self):
        self.app.update_settings(lambda s: s.setdefault('updates', {}).update(last_check=datetime.datetime.now().isoformat()))
        self.app.auto_update_step(); self.assertEqual(self.calls, [], 'checked less than a day ago')
        self.app.UPD.update(state='error', error='Download failed: offline', release=self.found, download_failed=True)
        self.app.auto_update_step(); self.assertEqual(self.calls, ['download'], 'a failed download is retried, no new check')
        later = datetime.datetime.now() + datetime.timedelta(hours=25)
        self.calls.clear(); self.app.UPD.update(state='uptodate', release=None, download_failed=False)
        self.app.auto_update_step(later); self.assertEqual(self.calls, ['check', 'download'])


    def test_new_controls_default_to_every_minute_and_auto_install(self):
        cfg = self.e.get('/api/updates')[1]['config']
        self.assertEqual(cfg['check_interval'], 60, 'owner decision 2026-12-11: every minute')
        self.assertEqual(cfg['install_mode'], 'auto', 'owner decision 2026-12-11: install by itself')

    def test_interval_and_mode_are_validated(self):
        for bad in ({'check_interval': 1800}, {'check_interval': 'x'}, {'install_mode': 'maybe'}):
            st, _, _ = self.e.req('PUT', '/api/updates/config', bad)
            self.assertEqual(st, 400, bad)
        self.put({'check_interval': 3600, 'install_mode': 'prompt'})
        cfg = self.e.get('/api/updates')[1]['config']
        self.assertEqual((cfg['check_interval'], cfg['install_mode']), (3600, 'prompt'))

    def test_check_interval_actually_controls_the_check(self):
        now = datetime.datetime.now()
        self.put({'check_interval': 86400})
        self.app.update_settings(lambda s: s.setdefault('updates', {}).update(last_check=(now - datetime.timedelta(hours=21)).isoformat()))
        self.app.auto_update_step(now)
        self.assertEqual(self.calls, [], '21 hours is too soon for the daily choice')
        self.put({'check_interval': 3600})
        self.app.auto_update_step(now)
        self.assertEqual(self.calls, ['check', 'download'], 'the hourly choice checks now')

    def test_auto_install_follows_the_choice(self):
        self.put({'install_mode': 'prompt'})
        st, r, _ = self.e.req('POST', '/api/updates/install', {'auto': True})
        self.assertEqual(st, 400); self.assertIn('turned off', str(r))
        # Opt-in: switch to 'auto', but nothing is staged yet
        self.put({'install_mode': 'auto'})
        cfg = self.e.get('/api/updates')[1]['config']
        self.assertEqual(cfg['install_mode'], 'auto')
        st, r, _ = self.e.req('POST', '/api/updates/install', {'auto': True})
        self.assertEqual(st, 400, r)
        self.assertIn('ready', str(r))

    # ---- 2.9.3: start check, minute signature check, retry spacing, tray install, one-time defaults
    def test_start_check_runs_even_if_checked_recently(self):
        self.app.update_settings(lambda s: s.setdefault('updates', {}).update(last_check=datetime.datetime.now().isoformat()))
        self.app.auto_update_step(); self.assertEqual(self.calls, [])
        self.app.auto_update_step(first=True); self.assertEqual(self.calls, ['check', 'download'])

    def test_minute_check_reads_only_the_signature_and_checks_when_it_changes(self):
        import tempfile
        feed = Path(tempfile.mkdtemp(dir=self.e.home)); sig = feed / self.app.updates.SIGNATURE
        self.put({'source': 'folder', 'folder': str(feed)})
        self.app.update_settings(lambda s: s.setdefault('updates', {}).update(last_check=datetime.datetime.now().isoformat()))
        sig.write_bytes(b'one'); self.app.UPD['last_sig'] = b'one'
        self.app.auto_update_step(); self.assertEqual(self.calls, [], 'same signature: nothing fetched')
        sig.write_bytes(b'two')
        self.app.auto_update_step(); self.assertEqual(self.calls, ['check', 'download'], 'a new signed list is read at once')
        self.calls.clear(); self.app.UPD.update(state='uptodate', release=None); self.app.UPD['last_sig'] = b'two'
        later = datetime.datetime.now() + datetime.timedelta(hours=7)
        self.app.auto_update_step(later); self.assertEqual(self.calls[:1], ['check'], 'the full list is read at least every 6 hours')

    def test_failed_download_is_retried_at_most_every_ten_minutes(self):
        import time
        self.app.update_settings(lambda s: s.setdefault('updates', {}).update(last_check=datetime.datetime.now().isoformat()))
        self.app.UPD.update(state='error', release=self.found, download_failed=True, failed_at=time.time())
        now = datetime.datetime.now()
        self.app.auto_update_step(now + datetime.timedelta(minutes=1)); self.assertEqual(self.calls, [])
        self.app.auto_update_step(now + datetime.timedelta(minutes=11)); self.assertEqual(self.calls, ['download'])

    def test_ready_update_installs_in_the_tray_only_when_no_window_is_in_use(self):
        import time
        app = self.app; seen = []
        orig = (app.FROZEN, app.start_install, app.UI_SEEN[0])
        def restore(): app.FROZEN, app.start_install, app.UI_SEEN[0] = orig
        self.addCleanup(restore)
        app.FROZEN = True; app.start_install = lambda **k: seen.append(k)
        app.UPD.update(state='ready', release=self.found, staged='x')
        app.UI_SEEN[0] = time.time()
        app.auto_update_step(); self.assertEqual(seen, [], 'the open window decides (it waits for entry forms)')
        app.UI_SEEN[0] = time.time() - 600
        app.auto_update_step(); self.assertEqual(seen, [{'background': True}], 'window closed: installs from the tray')
        seen.clear(); self.put({'install_mode': 'prompt'})
        app.auto_update_step(); self.assertEqual(seen, [], 'Ask me: never installs by itself')

    def test_window_requests_mark_the_window_in_use(self):
        self.app.UI_SEEN[0] = 0.0
        self.e.get('/api/info'); self.assertGreater(self.app.UI_SEEN[0], 0)

    def test_saved_old_choices_move_once_to_minute_and_auto_install(self):
        app = self.app
        app.update_settings(lambda s: (s.pop('update_defaults', None), s.setdefault('updates', {}).update(install_mode='prompt', check_interval=86400)))
        app.migrate_update_defaults()
        cfg = app.update_cfg(); self.assertEqual((cfg['install_mode'], cfg['check_interval']), ('auto', 60))
        self.put({'install_mode': 'prompt', 'check_interval': 86400})
        app.migrate_update_defaults()
        cfg = app.update_cfg(); self.assertEqual((cfg['install_mode'], cfg['check_interval']), ('prompt', 86400), 'the owner choice is kept after the one move')
        app.update_settings(lambda s: (s.pop('update_defaults', None), s.setdefault('updates', {}).update(install_mode='off')))
        app.migrate_update_defaults(); self.assertEqual(app.update_cfg()['install_mode'], 'off', 'Off is never switched on')

    def test_tray_install_reopens_in_the_tray(self):
        import tempfile
        d = Path(tempfile.mkdtemp(dir=self.e.home))
        s, env = self.app.updates.write_update_script(d / 'setup.exe', d, d / 'r.txt', '9.9.9', tray=True)
        self.assertIn('%KB_ARGS%', s.read_text()); self.assertEqual(env['KB_ARGS'], '--tray')
        s2, env2 = self.app.updates.write_update_script(d / 'setup.exe', d, d / 'r.txt', '9.9.8')
        self.assertNotEqual(env2.get('KB_ARGS'), '--tray', 'an install from the window opens the window again')

    def test_an_already_missing_receipt_file_does_not_stop_an_update_backup(self):
        import tempfile
        app = self.app
        lid = self.e.post('/api/ledgers', {'name': 'Synthetic Plot', 'type': 'plot', 'opening': 0})[1]['id']
        eid = self.e.post('/api/expenses', {'ledger_id': lid, 'date': '2026-12-01', 'description': 'Cement', 'amount': 1000})[1]['id']
        f = Path(tempfile.mkdtemp(dir=self.e.home)) / 'r.pdf'; f.write_bytes(b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n')
        st, r, _ = self.e.upload('/api/expense/' + eid + '/attachments', f); self.assertIn(st, (200, 201), r)
        for x in app.ATTACH.rglob('*'):
            if x.is_file(): x.unlink()          # the receipt file goes missing (as on a real PC)
        with self.assertRaises(Exception): app.safety_backup('restore check')   # restores still insist
        path = app.safety_backup('update to 9.9.9', allow_missing_attachments=True)
        self.assertTrue(Path(path).is_file(), 'the update backup is made and verified without the missing file')


if __name__ == '__main__':
    unittest.main()
