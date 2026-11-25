"""Backup & Recovery tab opens fast: status without the list, each backup manifest read once."""
import sys, tempfile, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env   # noqa: E402
import backup                  # noqa: E402


class BackupTabFast(unittest.TestCase):
    def test_status_only_skips_listing_and_full_keeps_it(self):
        e = Env('backup-tab'); self.addCleanup(e.close)
        self.assertEqual(e.post('/api/backup/now', {})[0], 200)
        for _ in range(100):
            if not e.get('/api/backups?list=0')[1]['running']:
                break
            time.sleep(0.2)
        quick = e.get('/api/backups?list=0')[1]
        self.assertNotIn('backups', quick)
        self.assertIn('destinations', quick)
        full = e.get('/api/backups')[1]
        self.assertGreaterEqual(len(full['backups']), 1, 'the full listing is unchanged')

    def test_manifest_read_once_per_unchanged_file(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__('shutil').rmtree(folder, ignore_errors=True))
        for i in range(3):
            (folder / f'KharchaBook Backup {i}.kbackup').write_bytes(b'PK not a real zip')
        calls = []
        real = backup.read_manifest
        backup.read_manifest = lambda p: calls.append(p.name) or {'counts': {'expenses': 7}}
        self.addCleanup(setattr, backup, 'read_manifest', real)
        backup._MANIFESTS.clear()
        first = backup.list_backups([('auto', str(folder))])
        second = backup.list_backups([('auto', str(folder))])
        self.assertEqual(len(calls), 3, 'three files read once each')
        self.assertEqual([x['entries'] for x in second], [7, 7, 7])
        self.assertEqual(first, second)
        p = folder / 'KharchaBook Backup 1.kbackup'
        p.write_bytes(b'PK changed and longer now')
        backup.list_backups([('auto', str(folder))])
        self.assertEqual(len(calls), 4, 'a changed file is read again')


if __name__ == '__main__':
    unittest.main()
