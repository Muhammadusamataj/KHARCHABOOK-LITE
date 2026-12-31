"""Regression tests for Windows 2.9.11: Show amounts instant unmask & customizable top floating Quick Pill."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

WIN = Path(__file__).resolve().parents[1]
if str(WIN) not in sys.path:
    sys.path.insert(0, str(WIN))

import store


class TestRelease2911(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb_rel2911_'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        db = self.tmp / 'test.sqlite3'
        store.migrate(db)
        self.c = store.connect(db)
        self.addCleanup(self.c.close)

    def test_pill_prefs_default_and_validation(self):
        p = store.get_prefs(self.c)
        self.assertTrue(p['pill']['enabled'])
        self.assertEqual(p['pill']['items'], ['sidebar', 'registers', 'ask', 'new', 'stock', 'privacy'])
        # Unknown items filtered, duplicates removed, order preserved, enabled toggled
        updated = store.set_prefs(self.c, {'pill': {'enabled': False, 'items': ['new', 'vouchers', 'bogus', 'new', 'privacy']}})
        self.assertFalse(updated['pill']['enabled'])
        self.assertEqual(updated['pill']['items'], ['new', 'vouchers', 'privacy'])
        # Reload from DB to verify persistence
        again = store.get_prefs(self.c)
        self.assertEqual(again['pill'], {'enabled': False, 'items': ['new', 'vouchers', 'privacy']})
        # Reject invalid types
        with self.assertRaises(store.Invalid):
            store.set_prefs(self.c, {'pill': {'enabled': 'yes'}})
        with self.assertRaises(store.Invalid):
            store.set_prefs(self.c, {'pill': {'items': 'new'}})

    def test_show_amounts_unmasks_in_place_without_reload(self):
        js = (WIN / 'static' / 'privacy.js').read_text(encoding='utf-8')
        self.assertIn('function stopMasking()', js)
        self.assertIn('P.syncStatus', js)
        self.assertIn("classList.remove('kb-hide-amounts')", js)
        show_fn = js.split('P.showAmounts =', 1)[1].split('P.onLocked =', 1)[0]
        self.assertIn('stopMasking()', show_fn)
        self.assertNotIn('location.reload()', show_fn)

    def test_top_pill_markup_and_customization_controls_present(self):
        html = (WIN / 'static' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('id="topPillWrap"', html)
        self.assertIn('id="topPill"', html)
        features = (WIN / 'static' / 'features.js').read_text(encoding='utf-8')
        self.assertIn('id="stPillGroup"', features)
        self.assertIn('id="stPillOn"', features)
        self.assertIn('id="stPillReset"', features)
        self.assertIn('data-pill-tog=', features)

    def test_cloud_key_strips_quotes_and_sorts_models_and_auto_fetches(self):
        import saathi_ai
        mem = {}
        cloud = saathi_ai.Cloud(lambda: mem, lambda fn: fn(mem), lambda k: 'ENC:' + k, lambda e: e[4:])
        st = cloud.set_key('gemini', '  "AIzaSyFakeKeyWithQuotes0123456789"  ')
        self.assertTrue(st['has_key'])
        self.assertEqual(cloud.key(), 'AIzaSyFakeKeyWithQuotes0123456789')
        ranked = saathi_ai._sort_models('gemini', ['text-embedding-004', 'gemini-1.5-pro', 'gemini-2.5-flash', 'gemini-2.0-flash'])
        self.assertEqual(ranked[0], 'gemini-2.5-flash')
        self.assertEqual(len(ranked), 4)
        self.assertEqual(ranked[-1], 'text-embedding-004')
        features = (WIN / 'static' / 'features.js').read_text(encoding='utf-8')
        self.assertIn('autoLoadModels', features)
        self.assertIn('A.cloudErr', features)
        self.assertIn('A.cloudMsg', features)
        saathi_js = (WIN / 'static' / 'saathi.js').read_text(encoding='utf-8')
        self.assertIn("api('saathi/cloud/models'", saathi_js)


if __name__ == '__main__':
    unittest.main()
