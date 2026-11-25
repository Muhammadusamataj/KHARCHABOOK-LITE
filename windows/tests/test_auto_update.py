"""Background updater (2.7.20): check once a day, download a found update automatically, never install.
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
        later = datetime.datetime.now() + datetime.timedelta(hours=21)
        self.calls.clear(); self.app.UPD.update(state='uptodate', release=None, download_failed=False)
        self.app.auto_update_step(later); self.assertEqual(self.calls, ['check', 'download'])


if __name__ == '__main__':
    unittest.main()
