"""Tests for Settings/Updates loading fix and Safety folder scan cache."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class UxSpeedUpdatesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb_ux_'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_safety_update_backups_cache_avoids_repeated_disk_scans(self):
        os.environ.setdefault('KHARCHABOOK_HOME', str(self.tmp / 'kb_home'))
        import app as kb_app
        old_safety = kb_app.SAFETY
        kb_app.SAFETY = self.tmp / 'Safety'
        kb_app.SAFETY.mkdir(parents=True, exist_ok=True)
        kb_app.Handler._SAFETY_BACKUPS_CACHE.update(key=None, at=0.0, items=[])
        self.addCleanup(setattr, kb_app, 'SAFETY', old_safety)
        calls = []

        def fake_list(folders):
            calls.append(folders)
            return [{'name': 'Before update to 2.9.7.kbackup', 'path': 'x'}]

        with patch.object(kb_app.backup, 'list_backups', side_effect=fake_list):
            r1 = kb_app.Handler._cached_safety_update_backups()
            r2 = kb_app.Handler._cached_safety_update_backups()
            r3 = kb_app.Handler._cached_safety_update_backups()
        self.assertEqual(len(calls), 1, 'rapid /api/updates polls must reuse the cached Safety scan')
        self.assertEqual(r1, r2)
        self.assertEqual(r2, r3)

    def test_features_js_polls_both_checking_and_staging(self):
        js = (ROOT / 'static' / 'features.js').read_text(encoding='utf-8')
        self.assertIn("u.status.state === 'checking' || u.status.state === 'staging'", js)
        self.assertIn("updates/check?async=1", js)


if __name__ == '__main__':
    unittest.main()
