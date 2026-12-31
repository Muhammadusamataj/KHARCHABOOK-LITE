"""Regression tests for Windows 2.9.10: material rate display, voucher re-sequencing, multi-provider AI & Vision."""
import datetime
import json
import os
import shutil
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

WIN = Path(__file__).resolve().parents[1]
if str(WIN) not in sys.path:
    sys.path.insert(0, str(WIN))

import accounting
import missing_vouchers
import saathi_ai
import site_stock
import store


class TestRelease2910(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb_rel2910_'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.db_path = self.tmp / 'test.db'
        store.migrate(self.db_path)
        self.c = store.connect(self.db_path)
        accounting.install(self.c)
        accounting.ensure_defaults(self.c)
        self.lid = store.add_ledger(self.c, {'name': 'Synthetic Plot', 'type': 'plot', 'opening': 0})

    def tearDown(self):
        self.c.close()

    def _add(self, date, desc, amount, qty=None, unit='', voucher='', cat='Material'):
        return store.add_expense(self.c, {
            'ledger_id': self.lid, 'date': date, 'voucher': voucher,
            'description': desc, 'category': cat, 'direction': 'expense',
            'amount': amount, 'qty': qty, 'unit': unit,
        })

    def test_material_rate_display_metadata(self):
        # Bricks: Rs 22,500 / 1,000 (alt Rs 22.5 / brick)
        self._add('2026-10-01', 'Bricks delivery', 225000, qty=10000, unit='brick')
        # Steel >= 1 ton: 2,500 kg for Rs 625,000 -> Rs 250,000 / ton (alt Rs 250 / kg)
        self._add('2026-10-02', 'Steel 2.5 ton', 625000, qty=2.5, unit='ton')
        # Cement: fractional rate preserved with unit
        self._add('2026-10-03', 'Cement 3 bags', 4000, qty=3, unit='bag')
        st = site_stock.state(self.c, self.lid)
        by_item = {r['item']: r for r in st['totals_from_entries']}
        bricks = by_item['Bricks']
        self.assertEqual(bricks['average_rate'], '22.5')
        self.assertEqual(bricks['display_rate'], '22500')
        self.assertEqual(bricks['rate_unit'], '1,000')
        self.assertEqual(bricks['alt_rate'], '22.5')
        self.assertEqual(bricks['alt_unit'], 'brick')
        steel = by_item['Steel']
        self.assertEqual(steel['average_rate'], '250')
        self.assertEqual(steel['display_qty'], '2.5')
        self.assertEqual(steel['display_unit'], 'ton')
        self.assertEqual(steel['display_rate'], '250000')
        self.assertEqual(steel['rate_unit'], 'ton')
        self.assertEqual(steel['alt_rate'], '250')
        self.assertEqual(steel['alt_unit'], 'kg')
        cem = by_item['Cement']
        self.assertEqual(cem['display_rate'], '1333.33')
        self.assertEqual(cem['rate_unit'], 'bag')

    def test_steel_under_one_ton_stays_per_kg(self):
        self._add('2026-10-02', 'Steel 200 kg', 46000, qty=200, unit='kg')
        st = site_stock.state(self.c, self.lid)
        steel = next(r for r in st['totals_from_entries'] if r['item'] == 'Steel')
        self.assertNotIn('display_qty', steel)
        self.assertEqual(steel['display_rate'], '230')
        self.assertEqual(steel['rate_unit'], 'kg')

    def test_resequence_protects_old_physical_vouchers_and_allows_inline_edit(self):
        e1 = self._add('2026-10-01', 'Item A', 1000, voucher='V5')
        e2 = self._add('2026-10-05', 'Item B', 2000, voucher='V2')
        e3 = self._add('2026-10-05', 'Item C', 3000, voucher='')
        e4 = self._add('2026-10-08', 'Item D', 4000, voucher='V1')
        # Protect entries before 2026-10-05 (so V5 stays locked, new sequence starts at V6)
        p = missing_vouchers.resequence_preview(self.c, self.lid, mode='by_date', keep_before='2026-10-05', prefix='V', start=1)
        self.assertEqual(p['locked_count'], 1)
        self.assertEqual(p['total_count'], 3)
        self.assertEqual([r['voucher'] for r in p['items']], ['V6', 'V6', 'V7'])
        # User inline-edits the last item before applying
        plan = [[r['id'], 'V99' if r['id'] == e4 else r['voucher']] for r in p['items']]
        out = missing_vouchers.resequence_apply(self.c, self.lid, plan)
        self.assertEqual(out['saved'], 3)
        self.assertEqual(store.get_expense(self.c, e1)['voucher'], 'V5')
        self.assertEqual(store.get_expense(self.c, e2)['voucher'], 'V6')
        self.assertEqual(store.get_expense(self.c, e3)['voucher'], 'V6')
        self.assertEqual(store.get_expense(self.c, e4)['voucher'], 'V99')

    def test_resequence_full_chronological_each_mode(self):
        e1 = self._add('2026-10-02', 'First', 1000, voucher='V9')
        e2 = self._add('2026-10-02', 'Second', 1200, voucher='V3')
        p = missing_vouchers.resequence_preview(self.c, self.lid, mode='each', prefix='P-', start=10)
        self.assertEqual([r['voucher'] for r in p['items']], ['P-10', 'P-11'])
        self.assertEqual(p['changed_count'], 2)
        missing_vouchers.resequence_apply(self.c, self.lid, [[r['id'], r['voucher']] for r in p['items']])
        self.assertEqual(store.get_expense(self.c, e1)['voucher'], 'P-10')
        self.assertEqual(store.get_expense(self.c, e2)['voucher'], 'P-11')

    def test_saathi_ai_multi_provider_rules_and_vision(self):
        for p in ('gemini', 'anthropic', 'openai', 'openrouter', 'groq'):
            self.assertIn(p, saathi_ai.PROVIDERS)
            self.assertIn(p, saathi_ai.CALL)
            self.assertIn(p, saathi_ai.MODELS)
            self.assertIn(p, saathi_ai.DEFAULT_MODEL)
        # Fenced JSON parsing
        self.assertEqual(saathi_ai._strip_json('```json\n{"a": 1}\n```'), {'a': 1})
        # Cloud rules persistence
        mem = {}
        cloud = saathi_ai.Cloud(lambda: mem, lambda fn: fn(mem), lambda k: 'ENC:' + k, lambda e: e[4:])
        cloud.set_key('gemini', 'AIzaSyFakeKeyForUnitTest0123456789')
        cloud._save(model='gemini-2.5-flash', on=True)
        cloud.set_rules('Keep simple entries. One voucher per date.')
        self.assertEqual(cloud.status()['rules'], 'Keep simple entries. One voucher per date.')
        # Rules passed into system prompt in understand()
        seen = {}
        def fake_caller(key, model, text, system=None, schema=None, image_b64=None, image_mime=None):
            seen['system'] = system
            seen['image_b64'] = image_b64
            seen['image_mime'] = image_mime
            return {'reply': 'OK', 'new_intents': [], 'changes': [], 'remove': []}
        saathi_ai.understand(cloud, None, [{'role': 'owner', 'text': 'hello'}], [], [('Foundation', 'Lean')],
                             datetime.date(2026, 12, 31), caller=fake_caller)
        self.assertIn('Keep simple entries', seen['system'])
        # Vision bill reading validates numeric fields and drops zero/invalid rows
        def fake_vision(key, model, text, system=None, schema=None, image_b64=None, image_mime=None):
            seen['v_mime'] = image_mime
            seen['v_sys'] = system
            return {
                'reply': 'Total 5000 checked.',
                'date': '2026-12-20',
                'supplier': 'Test Supplier',
                'voucher': 'V12',
                'items': [
                    {'type': 'purchase', 'item': 'water bowser', 'quantity': 2, 'unit': 'bowser',
                     'rate': 2500, 'amount': 5000, 'substage': 'Lean', 'who': None, 'date': None, 'words': '2 bowsers'},
                    {'type': 'purchase', 'item': 'Cement', 'quantity': -5, 'unit': 'bag',
                     'rate': None, 'amount': 0, 'substage': None, 'who': None, 'date': None, 'words': 'bad row'},
                ],
            }
        intents, reply, prov = saathi_ai.read_bill_image(
            cloud, b'\x89PNGfake', 'image/png', [('Foundation', 'Lean')],
            datetime.date(2026, 12, 31), caller=fake_vision)
        self.assertEqual(prov, saathi_ai.PROVIDERS['gemini'])
        self.assertEqual(seen['v_mime'], 'image/png')
        self.assertIn('Keep simple entries', seen['v_sys'])
        self.assertEqual(len(intents), 1)
        self.assertEqual(intents[0]['amount'], 5000)
        self.assertEqual(intents[0]['quantity'], Decimal('2'))
        self.assertTrue(intents[0]['bill'])
        self.assertIn('5000', reply)

    def test_openai_compat_caller_mock(self):
        captured = {}
        class FakeResp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n=-1):
                return json.dumps({'choices': [{'message': {'content': '```json\n{"reply":"ok","new_intents":[],"changes":[],"remove":[]}\n```'}}]}).encode()
        def fake_urlopen(req, timeout=0):
            captured['url'] = req.full_url
            captured['auth'] = req.get_header('Authorization')
            captured['body'] = json.loads(req.data.decode())
            return FakeResp()
        with mock.patch('urllib.request.urlopen', fake_urlopen):
            res = saathi_ai.CALL['openrouter']('sk-or-test-key-0123456789012345', 'google/gemini-2.5-flash',
                                               'hello', image_b64='AAAA', image_mime='image/jpeg')
        self.assertEqual(captured['url'], 'https://openrouter.ai/api/v1/chat/completions')
        self.assertEqual(captured['auth'], 'Bearer sk-or-test-key-0123456789012345')
        self.assertEqual(captured['body']['messages'][1]['content'][1]['type'], 'image_url')
        self.assertEqual(res['reply'], 'ok')


if __name__ == '__main__':
    unittest.main()
