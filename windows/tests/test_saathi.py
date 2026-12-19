"""Hisaab Saathi (saathi.py, saathi_words.py, saathi_ai.py) through the ordinary Windows API, on disposable data."""
import datetime
import unittest
from decimal import Decimal
from uuid import uuid4

from test_backend import Env, add

import saathi_words as W

TODAY = datetime.date(2026, 12, 7)
OWNER = ('130 bori cement ai usmei kuch lean py lg baqi 70 bori bach gai phir 350 bags orr aye or 376 bags raft py lg '
         '8.5kg raft mn steel lg gy. 12 ton steel remaining recieve hogya')


def plain(intents):
    return [{k: (format(v, 'f') if isinstance(v, Decimal) else v) for k, v in i.items() if v not in (None, '') and k != 'words'}
            for i in intents]


class Words(unittest.TestCase):
    def test_owner_sentence(self):
        got = plain(W.parse(OWNER, TODAY))
        self.assertEqual(got, [
            {'type': 'receive', 'item': 'Cement', 'quantity': '130', 'unit': 'bag'},
            {'type': 'use', 'item': 'Cement', 'unit': 'bag', 'left_after': '70', 'stage': 'Foundation', 'substage': 'Lean / PCC'},
            {'type': 'receive', 'item': 'Cement', 'quantity': '350', 'unit': 'bag'},
            {'type': 'use', 'item': 'Cement', 'quantity': '376', 'unit': 'bag', 'stage': 'Foundation', 'substage': 'Raft'},
            {'type': 'use', 'item': 'Steel', 'quantity': '8.5', 'unit': 'kg', 'stage': 'Foundation', 'substage': 'Raft'},
            {'type': 'receive', 'item': 'Steel', 'quantity': '12', 'unit': 'ton'},
        ])

    def test_money_dates_and_two_word_actions(self):
        self.assertEqual(plain(W.parse('lean pe mistri ko 25 hazar diye', TODAY)),
                         [{'type': 'labour', 'amount': 25000, 'stage': 'Foundation', 'substage': 'Lean / PCC', 'who': 'Mistri'}])
        self.assertEqual(plain(W.parse('raft ki labour 1 lakh 20 hazar di', TODAY))[0]['amount'], 120000)
        self.assertEqual(plain(W.parse('50 bori cement 1380 rate se kharidi 30 nov', TODAY)),
                         [{'type': 'purchase', 'item': 'Cement', 'quantity': '50', 'unit': 'bag', 'rate': '1380', 'date': '2026-11-30'}])
        self.assertEqual(plain(W.parse('steel 7 ton baqi tha woh bhi aa gaya', TODAY)),
                         [{'type': 'receive', 'item': 'Steel', 'quantity': '7', 'unit': 'ton'}])
        self.assertEqual(plain(W.parse('kal 2 dumper rait aaya', TODAY)),
                         [{'type': 'receive', 'item': 'Rait', 'quantity': '2', 'unit': 'dumper', 'date': '2026-12-06'}])
        self.assertEqual(plain(W.parse('2026-11-30 cement aya', TODAY)),
                         [{'type': 'receive', 'item': 'Cement', 'date': '2026-11-30'}],
                         'an ISO date is one date, never 26 Nov plus a quantity')
        self.assertEqual(plain(W.parse('2026-11-30 cement aya', datetime.date(2025, 6, 1)))[0]['date'], '2026-11-30',
                         'an explicit year is kept even when it is in the future')
        self.assertEqual(plain(W.parse('cement aya 30/11/2026', TODAY))[0]['date'], '2026-11-30')
        self.assertEqual(plain(W.parse('44 bori cement bachi hai', TODAY)),
                         [{'type': 'count', 'item': 'Cement', 'quantity': '44', 'unit': 'bag'}])
        self.assertEqual(plain(W.parse('chai pani ho gaya', TODAY)), [])

    def test_numbers_the_owner_typed(self):
        self.assertEqual(W.numbers_in('raft ki labour 1 lakh 20 hazar, 8.5kg, 1,380 rate'),
                         {Decimal(1), Decimal(100000), Decimal(20000), Decimal(120000), Decimal('8.5'), Decimal(1380)})


class Saathi(unittest.TestCase):
    def setUp(self):
        self.pc = Env('saathi')
        self.addCleanup(self.pc.close)
        self.pc.app.SAATHI.today = lambda: TODAY
        st, plot, _ = self.pc.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot'})
        self.lid = plot['id']
        self.sid = uuid4().hex
        m = dict(category='Material')
        add(self.pc, self.lid, 'Cement 130 bags @1380', 179400, '2026-11-14', qty=130, unit='bags', rate=1380, subcategory='Cement', **m)
        add(self.pc, self.lid, 'STEEL 8 TON @ 235,000 (received, of 15 ton order)', 1880000, '2026-11-11', qty=8, unit='TON', rate=235000, subcategory='Steel', **m)
        add(self.pc, self.lid, 'STEEL 7 TON @ 235,000 (balance of 15 ton order, delivery pending)', 1645000, '2026-11-11', qty=7, unit='TON', rate=235000, subcategory='Steel', **m)
        add(self.pc, self.lid, 'Steel 5 ton @235,000', 1175000, '2026-12-02', qty=5, unit='Ton', rate=235000, subcategory='Steel',
            note='Total Demand 12 TON\nBalance 7 TON\nNew Order 5 TON\nStage: Stock - Steel', **m)
        add(self.pc, self.lid, 'Cement 350 bags', 483000, '2026-11-30', qty=350, subcategory='Cement', note='Stage: Foundation - Raft', **m)
        add(self.pc, self.lid, 'WATER BOUZER for RAFT', 12900, '2026-11-28', qty=3, rate=4300, category='Utilities', note='Stage: Foundation - Raft')

    def call(self, act, status=200, **body):
        code, result, _ = self.pc.post(f'/api/saathi/{act}?ledger={self.lid}', {'session': self.sid, **body})
        self.assertEqual(code, status, result)
        return result

    def stock(self):
        st, data, _ = self.pc.get('/api/construction-stock?ledger=' + self.lid)
        return {(r['item'], r['unit']): Decimal(r['available']) for r in data['stock']}, data

    def entries(self):
        return self.pc.get('/api/ledger/' + self.lid)[1]['items']

    def test_contract_keeps_the_advance_kind_of_linked_payments(self):
        eid = add(self.pc, self.lid, 'Ali payment one', 1000, '2026-12-01', category='Labour')
        st, saved, _ = self.pc.put('/api/plot-commitments?ledger=' + self.lid, {
            'vendor': 'Ali', 'phase': 'Construction', 'agreed': 5000, 'adjustment': 0,
            'certified': None, 'payments': {eid: 'advance'}})
        self.assertEqual(st, 200, saved)
        view = self.call('say', text='Ali ka theka 5000')
        row = next(r for r in view['rows'] if r['type'] == 'contract')
        self.assertEqual(row['status'], 'ok', row)
        self.call('save', token=view['token'])
        items = self.pc.get('/api/plot-commitments?ledger=' + self.lid)[1]['items']
        mine = next(x for x in items if x['vendor'] == 'Ali')
        self.assertEqual(mine['payments'].get(eid), 'advance',
                         'a re-stated contract does not turn an advance into a payment')

    def test_amount_rate_disagreement_is_asked_once(self):
        view = self.call('say', text='10 bori cement 100 rate se kharidi Rs 1200')
        row = view['rows'][0]
        self.assertEqual(row['question']['field'], 'amount')
        self.assertEqual([o['value'] for o in row['question']['options']], ['1000', '1200'])
        before = {e['id'] for e in self.entries()}
        view = self.call('answer', row=0, field='amount', value='1200')
        self.assertEqual(view['rows'][0]['status'], 'ok', view['rows'][0])
        self.assertNotIn('question', view['rows'][0], 'the owner\'s answer ends the question')
        self.call('save', token=view['token'])
        added = [e for e in self.entries() if e['id'] not in before]
        self.assertEqual([(e['description'], e['amount']) for e in added], [('Cement 10 bag @100', 1200)])

    def test_owner_example_previews_asks_then_saves_exactly(self):
        before = len(self.entries())
        view = self.call('say', text=OWNER)
        rows = view['rows']
        self.assertEqual([r['status'] for r in rows], ['ok', 'ok', 'ok', 'ok', 'ask', 'ok'])
        self.assertIn('130 bori mein se 70 bori bacha, to Lean / PCC par 60 bori laga.', rows[1]['lines'])
        self.assertIn('Raft par 376 bori istemal. Ab stock mein 44 bori bacha.', rows[3]['lines'])
        self.assertEqual(rows[4]['question']['field'], 'unit')
        self.assertFalse(view['ready'])
        self.assertEqual(self.stock()[0], {})                       # preview saved nothing
        view = self.call('answer', row=4, field='unit', value='ton', label='8.5 ton')
        self.assertTrue(view['ready'])
        self.assertIn('Steel: 11.5 ton', [s['text'] for s in view['stock']])
        saved = self.call('save', token=view['token'])
        self.assertEqual(saved['saved'], 10)
        stock, data = self.stock()
        self.assertEqual(stock[('Cement', 'bag')], 44)
        self.assertEqual(stock[('Steel', 'kg')], Decimal('11500'))
        self.assertEqual(len(self.entries()), before)              # stock rows only; no register entry added
        issued = {(m['substage'], m['item']): Decimal(m['quantity']) for m in data['movements'] if m['kind'] == 'issue'}
        self.assertEqual(issued, {('Lean / PCC', 'Cement'): 60, ('Raft', 'Cement'): 376, ('Raft', 'Steel'): 8500})
        self.assertFalse([o for o in data['orders'] if Decimal(o['pending'])])   # the 7 + 5 ton bookings are received
        self.assertEqual(self.call('save', 400, token=view['token'])['error'][:5], 'Books')   # nothing left to save twice

    def test_labour_creates_entry_and_stage_cost_and_asks_before_a_duplicate(self):
        view = self.call('say', text='lean pe mistri ko 25 hazar diye')
        self.assertTrue(view['ready'])
        self.call('save', token=view['token'])
        labour = [e for e in self.entries() if e['category'] == 'Labour']
        self.assertEqual([(e['description'], e['amount'], e['date']) for e in labour], [('Mistri — Lean / PCC', 25000, '2026-12-07')])
        work = self.stock()[1]['work']
        self.assertEqual([(w['kind'], w['substage'], w['cost']) for w in work], [('labour', 'Lean / PCC', 25000)])
        view = self.call('say', text='lean pe mistri ko 25 hazar diye')
        self.assertEqual(view['rows'][0]['question']['field'], 'duplicate_ok')
        view = self.call('answer', row=0, field='duplicate_ok', value='yes')
        self.assertTrue(view['ready'])

    def test_books_changed_after_preview_means_preview_again(self):
        view = self.call('say', text='44 bori cement bachi hai')
        self.assertTrue(view['ready'])
        add(self.pc, self.lid, 'Tea', 200, '2026-12-07')
        self.assertIn('Dobara preview', self.call('save', 400, token=view['token'])['error'])
        view = self.call('answer', row=0, field='date', value='2026-12-07')   # any change previews again
        self.call('save', token=view['token'])

    def test_missing_figures_are_asked_never_guessed(self):
        rows = self.call('say', text='raft pe mistri ko paise diye. kuch cement lean pe lagi')['rows']
        self.assertEqual([r['question']['field'] for r in rows], ['amount', 'quantity'])
        rows = self.call('say', text='5 ton aaya')['rows']
        self.assertEqual(rows[-1]['question']['field'], 'item')

    def test_move_fix_to_an_unknown_stage_asks_instead_of_refusing(self):
        view = self.call('add', rows=[{'type': 'move', 'target': 'expense:' + 'a' * 32,
                                      'to_substage': 'Brand New Stage'}])
        self.assertEqual(len(view['rows']), 1)
        self.assertEqual(view['rows'][0]['status'], 'ask')
        self.assertEqual(view['rows'][0]['question']['field'], 'to_substage',
                         'the planner asks which stage it is instead of rejecting the fix')

    def test_gaps_and_their_fixes(self):
        gaps = self.pc.get(f'/api/saathi/gaps?ledger={self.lid}')[1]['gaps']
        kinds = {g['kind'] for g in gaps}
        self.assertTrue({'stock', 'link'} <= kinds, gaps)
        link = next(g for g in gaps if g['kind'] == 'link')
        view = self.call('add', rows=link['fix'])
        self.assertTrue(view['ready'], view['rows'])
        self.call('save', token=view['token'])
        work = self.stock()[1]['work']
        self.assertEqual([(w['kind'], w['substage'], w['cost']) for w in work], [('service', 'Raft', 12900)])
        steel = next(g for g in self.pc.get(f'/api/saathi/gaps?ledger={self.lid}')[1]['gaps'] if g['text'].startswith('Steel'))
        view = self.call('add', rows=steel['fix'])
        self.call('save', token=view['token'])
        stock, data = self.stock()
        self.assertEqual(stock[('Steel', 'kg')], 8000)
        self.assertEqual(sorted(Decimal(o['pending']) for o in data['orders']), [0, 5000, 7000])
        due = [g['text'] for g in self.pc.get(f'/api/saathi/gaps?ledger={self.lid}')[1]['gaps'] if g['kind'] == 'due']
        self.assertEqual([t.split(' (')[0] for t in due], ['Steel: 7 ton abhi aana hai', 'Steel: 5 ton abhi aana hai'])
        view = self.call('say', text='12 ton steel remaining recieve hogya')
        self.call('save', token=view['token'])
        self.assertFalse([g for g in self.pc.get(f'/api/saathi/gaps?ledger={self.lid}')[1]['gaps'] if g['kind'] == 'due'])
        self.assertEqual(self.stock()[0][('Steel', 'kg')], 20000)

    def test_received_quantity_made_of_two_purchases(self):
        add(self.pc, self.lid, 'Steel 3 ton', 705000, '2026-12-03', qty=3, unit='ton', subcategory='Steel', category='Material')
        view = self.call('say', text='15 ton steel aaya')
        q = view['rows'][0]['question']
        self.assertEqual(q['field'], 'source')
        mix = next(o for o in q['options'] if o['value'].startswith('mix:'))
        self.assertEqual(mix['label'], '7 ton kharidari 11 Nov 2026 + 5 ton kharidari 2 Dec 2026 + 3 ton kharidari 3 Dec 2026 = 15 ton')
        self.assertEqual(self.call('answer', 400, row=0, field='source', value='mix:../../x')['error'], 'Ye jawab samajh nahi aaya. Dobara chunein.')
        view = self.call('answer', row=0, field='source', value=mix['value'], label=mix['label'])
        self.assertTrue(view['ready'], view['rows'])
        self.call('save', token=view['token'])
        self.assertEqual(self.stock()[0][('Steel', 'kg')], 15000)

    def test_ai_answer_is_checked(self):
        class Cloud:
            def ready(self): return ('anthropic', 'test-model')
            def key(self): return 'test-key'
        seen = []

        def fake(key, model, text):
            seen.append(text)
            if len(seen) == 1:
                return {'reply': 'Samajh gaya.', 'changes': [], 'remove': [], 'new_intents': [
                    {'type': 'use', 'item': 'Cement', 'quantity': 376, 'unit': 'bags', 'left_after': None, 'amount': None,
                     'rate': None, 'substage': 'raft', 'who': None, 'date': None, 'words': '376 raft'},
                    {'type': 'labour', 'item': None, 'quantity': None, 'unit': None, 'left_after': None, 'amount': 1500,
                     'rate': None, 'substage': 'Raft', 'who': 'Mistri', 'date': None, 'words': 'mistri daily'}]}
            return {'reply': 'Theek kiya.', 'new_intents': [], 'remove': [],
                    'changes': [{'row': 1, 'field': 'quantity', 'value': '350'}, {'row': 1, 'field': 'quantity', 'value': '999'}]}
        app = self.pc.app.SAATHI
        app.cloud, app.ai_call = Cloud(), fake
        view = self.call('say', text='376 bori raft pe lagi aur mistri ki dihari bhi')
        self.assertEqual([r['type'] for r in view['rows']], ['use'])          # 1500 was never typed: dropped
        self.assertIn('nahi likha', ' '.join(view['messages'][-1]['warnings']))
        self.assertEqual(view['messages'][-1]['via'], 'Claude (Anthropic)')
        self.assertNotIn('179400', seen[0])                                   # no amounts from the books leave the PC
        self.assertNotIn('STEEL 8 TON', seen[0])
        view = self.call('say', text='nahi 350 thi')
        self.assertIn('350 bori Raft par laga', view['rows'][0]['title'])     # 350 typed: changed; 999 not typed: refused
        self.assertIn('nahi likha', ' '.join(view['messages'][-1]['warnings']))

    def test_button_answers_quoting_the_books_stay_on_the_pc(self):
        q = self.call('say', text='20 bori cement aayi')['rows'][0]['question']   # built-in rules: asks which purchase
        opt = next(o for o in q['options'] if o['value'].startswith('expense:'))
        self.assertIn('Rs ', opt['label'])
        self.call('answer', row=0, field='source', value=opt['value'], label=opt['label'])

        class Cloud:
            def ready(self): return ('anthropic', 'm')
            def key(self): return 'k'
        seen = []
        app = self.pc.app.SAATHI
        app.cloud, app.ai_call = Cloud(), lambda key, model, text: seen.append(text) or {
            'reply': 'Theek.', 'new_intents': [], 'changes': [], 'remove': []}
        self.call('say', text='theek hai')
        self.assertEqual(len(seen), 1)
        self.assertNotIn(opt['label'], seen[0])
        self.assertNotIn('Rs ', seen[0])

    def test_ai_failure_falls_back_to_rules(self):
        import saathi_ai

        class Cloud:
            def ready(self): return ('anthropic', 'm')
            def key(self): return 'k'

        def down(*a):
            raise saathi_ai.AIError('Internet se Claude tak nahi pohanch saka.')
        app = self.pc.app.SAATHI
        app.cloud, app.ai_call = Cloud(), down
        view = self.call('say', text='44 bori cement bachi hai')
        self.assertEqual(view['rows'][0]['type'], 'count')
        self.assertEqual(view['messages'][-1]['via'], 'app ke qaide')
        self.assertIn('Internet', view['messages'][-1]['warnings'][0])

    def test_cloud_key_is_protected_and_never_returned(self):
        status = self.pc.post('/api/saathi/cloud/key', {'provider': 'anthropic', 'key': 'sk-ant-test-0123456789abcdefghij'})[1]
        self.assertEqual((status['has_key'], status['on']), (True, False))
        settings = (self.pc.home / 'settings.json').read_text(encoding='utf-8')
        self.assertNotIn('sk-ant-test-0123456789abcdefghij', settings)
        self.assertNotIn('sk-ant', str(self.pc.get('/api/saathi/cloud')[1]))
        self.assertEqual(self.pc.post('/api/saathi/cloud/key', {'provider': 'x', 'key': 'short'})[0], 400)
        self.assertFalse(self.pc.post('/api/saathi/cloud/forget', {})[1]['has_key'])


if __name__ == '__main__':
    unittest.main()
