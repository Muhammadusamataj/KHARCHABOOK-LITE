"""The phone's Books Assistant (Android 1.0.22) writes plain register entries; the computer's Assistant must pick
them up after sync. The entries below are exactly what android/src/core/saathi.js saves for
"500 bori cement 1450 rate pe kharidi aur mistri ko 25 hazar diye raft pe" (android/test/saathi.mjs checks that side).
"""
import os
import sys
import unittest
from uuid import uuid4

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_backend import Env, add  # noqa: E402
import test_saathi_fixes as TF  # noqa: E402  (module import: pytest must not collect Fixes here)

PHONE = [
    {'description': 'Cement 500 bag @1450', 'amount': 725000, 'category': 'Material', 'subcategory': 'Cement', 'qty': 500,
     'unit': 'bag', 'rate': 1450, 'note': 'Hisaab Saathi: 500 bori cement 1450 rate pe kharidi'},
    {'description': 'Mistri — Raft', 'amount': 25000, 'category': 'Labour',
     'note': 'Stage: Foundation - Raft\nHisaab Saathi: mistri ko 25 hazar diye raft pe'},
]


class PhoneEntries(unittest.TestCase):
    def setUp(self):
        self.pc = Env('saathi-phone')
        self.addCleanup(self.pc.close)
        self.pc.app.SAATHI.today = lambda: TF.TODAY
        st, plot, _ = self.pc.post('/api/ledgers', {'name': 'Plot', 'type': 'plot'})
        self.lid = plot['id']
        self.ids = [add(self.pc, self.lid, e['description'], e['amount'], '2026-12-07',
                        **{k: v for k, v in e.items() if k not in ('description', 'amount')}) for e in PHONE]

    def test_the_computer_assistant_offers_to_finish_them(self):
        gaps = self.pc.get('/api/saathi/gaps?ledger=' + self.lid)[1]['gaps']
        stock = next(g for g in gaps if g['kind'] == 'stock')
        self.assertIn('Cement', stock['text'])
        self.assertTrue(stock.get('fix'), stock)
        link = next(g for g in gaps if g['kind'] == 'link')
        self.assertEqual([(r['expense_id'], r['substage']) for r in link['fix'][0]['rows']], [(self.ids[1], 'Raft')])
        # the ready fixes save like typed rows: cement into stock, the mason's pay into the Raft cost
        sid = uuid4().hex
        call = lambda act, **kw: self.pc.post(f'/api/saathi/{act}?ledger={self.lid}', {'session': sid, **kw})[1]
        view = call('add', rows=stock['fix'] + link['fix'])
        self.assertTrue(all(r['status'] == 'ok' for r in view['rows']), view['rows'])
        call('save', token=view['token'])
        state = self.pc.get('/api/construction-stock?ledger=' + self.lid)[1]
        raft = next(r for r in state['report'] if r['substage'] == 'Raft')
        self.assertEqual(raft['breakdown'].get('Labour'), 25000)
        gaps = self.pc.get('/api/saathi/gaps?ledger=' + self.lid)[1]['gaps']
        self.assertFalse([g for g in gaps if g['kind'] in ('stock', 'link')], gaps)


if __name__ == '__main__':
    unittest.main()
