"""Regression tests for Windows 2.9.12: refreshView export + Cloud AI auto-connect latest model."""
import sys
import unittest
from pathlib import Path

WIN = Path(__file__).resolve().parents[1]
if str(WIN) not in sys.path:
    sys.path.insert(0, str(WIN))

import saathi_ai


class TestRelease2912(unittest.TestCase):
    def test_refresh_view_exported_and_awaited_in_missing_vouchers(self):
        app_js = (WIN / 'static' / 'app.js').read_text(encoding='utf-8')
        self.assertIn('refreshStatus, refreshView, boot', app_js)
        mv_js = (WIN / 'static' / 'missing_vouchers.js').read_text(encoding='utf-8')
        self.assertEqual(mv_js.count('K.refreshView ? K.refreshView({}) : K.render()'), 2)

    def test_sort_models_ranks_latest_stable_gemini_first(self):
        ranked = saathi_ai._sort_models('gemini', [
            'text-embedding-004',
            'gemini-1.5-pro',
            'gemini-2.0-flash',
            'gemini-2.5-flash-preview-05-20',
            'gemini-2.5-flash',
            'gemini-3.0-flash',
            'imagen-3.0-generate-002',
            'gemini-2.5-pro',
        ])
        self.assertEqual(ranked[0], 'gemini-3.0-flash')
        self.assertEqual(ranked[1], 'gemini-2.5-flash')
        self.assertEqual(ranked[2], 'gemini-2.5-pro')
        self.assertEqual(ranked[-2:], ['imagen-3.0-generate-002', 'text-embedding-004'])

    def test_cloud_auto_use_falls_back_to_second_model(self):
        mem = {}
        cloud = saathi_ai.Cloud(lambda: mem, lambda fn: fn(mem), lambda k: 'ENC:' + k, lambda e: e[4:])
        cloud.set_key('gemini', 'AIzaSyFakeKeyAutoUseTest0123456789')
        tried = []

        def fake_use(m):
            tried.append(m)
            if m == 'gemini-3.0-flash':
                raise saathi_ai.AIError('busy')
            cloud._save(model=m, on=True)
            return cloud.status()

        out = cloud.auto_use(models_fn=lambda: ['gemini-3.0-flash', 'gemini-2.5-flash', 'gemini-2.0-flash'], use_fn=fake_use)
        self.assertEqual(tried, ['gemini-3.0-flash', 'gemini-2.5-flash'])
        self.assertTrue(out['on'])
        self.assertEqual(out['model'], 'gemini-2.5-flash')
        self.assertEqual(out['auto_model'], 'gemini-2.5-flash')
        self.assertEqual(len(out['models']), 3)

    def test_ui_calls_cloud_auto_and_hides_manual_picker_in_details(self):
        features = (WIN / 'static' / 'features.js').read_text(encoding='utf-8')
        self.assertIn("api('saathi/cloud/auto'", features)
        self.assertIn('Choose model manually (optional', features)
        self.assertIn('id="aiCloudAuto"', features)
        saathi_js = (WIN / 'static' / 'saathi.js').read_text(encoding='utf-8')
        self.assertIn("api('saathi/cloud/auto'", saathi_js)
        self.assertIn('data-auto', saathi_js)


if __name__ == '__main__':
    unittest.main()
