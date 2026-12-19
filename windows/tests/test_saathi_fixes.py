"""Hisaab Saathi fixes what is already saved (2026-12-08): the owner's real Plot 883 corrections, said in plain words,
through the ordinary Windows API on disposable data. Every change is a preview first and the same engine correction
the Stock screen uses."""
import datetime
import unittest
from decimal import Decimal
from uuid import uuid4

from test_backend import Env, add

import saathi_ai as A
import saathi_words as W

TODAY = datetime.date(2026, 12, 8)
STAGES = [('Foundation', 'Compaction')]


def said(text):
    return [{k: (format(v, 'f') if isinstance(v, Decimal) else v) for k, v in i.items() if v not in (None, '', False) and k != 'words'}
            for i in W.parse(text, TODAY, STAGES)]


class Words(unittest.TestCase):
    def test_corrections_in_the_owners_words(self):
        self.assertEqual(said('10 kg steel asal mein binding wire thi'),
                         [{'type': 'rename', 'item': 'Steel', 'new_item': 'Binding Wire', 'quantity': '10', 'unit': 'kg'}])
        self.assertEqual(said('binding wire thi, steel nahi')[0]['item'], 'Steel')
        self.assertEqual(said('gera lean ki bajaye compaction pe thi'),
                         [{'type': 'move', 'item': 'Gera', 'stage': 'Foundation', 'substage': 'Lean / PCC',
                           'to_stage': 'Foundation', 'to_substage': 'Compaction'}])
        self.assertEqual(said('gera lean pe nahi compaction pe lagi thi')[0]['substage'], 'Lean / PCC')
        self.assertEqual(said('2 nov wala water bowser compaction ka tha'),
                         [{'type': 'move', 'date': '2026-11-02', 'to_stage': 'Foundation', 'to_substage': 'Compaction'}])
        self.assertEqual(said('raft pe steel 8372 kg laga tha, 8382 nahi'),
                         [{'type': 'fix_qty', 'item': 'Steel', 'quantity': '8372', 'old_quantity': '8382', 'unit': 'kg',
                           'stage': 'Foundation', 'substage': 'Raft'}])
        self.assertEqual(said('2 nov wali bricks ki entry stock se nikalo aur delete karo'),
                         [{'type': 'unstock', 'item': 'Bricks', 'date': '2026-11-02', 'delete': True}])
        self.assertEqual(said('baber ka theka excavation aur backfilling 5 lakh ka hai'),
                         [{'type': 'contract', 'who': 'Baber', 'amount': 500000, 'phase': 'Excavation + Backfilling'}])

    def test_ordinary_sentences_are_not_corrections(self):
        self.assertEqual(said('raft ka kaam shuru hua'), [])
        self.assertEqual(said('raft ka kharcha kitna hai?'), [])
        self.assertEqual([i['type'] for i in W.parse('376 bori raft pe lagi. steel 7 ton abhi nahi aaya', TODAY)],
                         ['use', 'receive'])
        self.assertEqual(said('lean pe mistri ko 25 hazar diye')[0]['type'], 'labour')

    def test_ai_rows_keep_only_figures_the_owner_typed(self):
        raw = {'reply': 'ok', 'changes': [], 'remove': [], 'new_intents': [
            {'type': 'fix_qty', 'item': 'steel', 'quantity': 8372, 'unit': 'kg', 'left_after': None, 'amount': None,
             'rate': None, 'substage': 'raft', 'who': None, 'date': None, 'new_item': None, 'to_substage': None,
             'old_quantity': 8382, 'phase': None, 'delete': False, 'words': 'raft pe steel 8372'},
            {'type': 'move', 'item': 'gera', 'quantity': None, 'unit': None, 'left_after': None, 'amount': None,
             'rate': None, 'substage': 'lean', 'who': None, 'date': None, 'new_item': None, 'to_substage': 'Compaction',
             'old_quantity': None, 'phase': None, 'delete': False, 'words': 'gera'}]}
        intents, _, _, _, warnings = A.check(raw, ['raft pe steel 8372 kg laga tha', 'gera lean ki bajaye compaction'],
                                             TODAY, 0, STAGES)
        self.assertEqual([i['type'] for i in intents], ['move'])   # 8382 was never typed: that row is dropped
        self.assertEqual(intents[0]['to_substage'], 'Compaction')
        self.assertEqual(len(warnings), 1)

    def test_ai_row_numbers_must_be_real_integers(self):
        raw = {'reply': '', 'new_intents': [],
               'changes': [{'row': True, 'field': 'quantity', 'value': '5'}], 'remove': [True]}
        intents, changes, removes, _, _ = A.check(raw, ['5 bags'], TODAY, 1, STAGES)
        self.assertEqual((changes, removes), ([], []), 'JSON true is not row 1')


class Fixes(unittest.TestCase):
    def setUp(self):
        self.pc = Env('saathi-fixes')
        self.addCleanup(self.pc.close)
        self.pc.app.SAATHI.today = lambda: TODAY
        st, plot, _ = self.pc.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot'})
        self.lid = plot['id']
        self.sid = uuid4().hex
        self.route = '/api/construction-stock?ledger=' + self.lid
        lid = self.lid
        self.wire = add(self.pc, lid, 'Binding Wire', 3800, '2026-11-25', 'v10', qty=10, unit='KG', category='Steel wire')
        self.record('direct', expense_id=self.wire, item='Steel', unit='kg', quantity='10', stage='Foundation',
                    substage='Raft', date='2026-11-25')
        gera = add(self.pc, lid, 'GERA 09 DUMPER', 378000, '2026-11-03', 'V2', qty=9, category='Material')
        self.record('order', expense_id=gera, item='Gera', unit='dumper', quantity='9', received='9', date='2026-11-03')
        self.issue('Gera', 'dumper', '9', 'Lean / PCC', '2026-11-14')
        for desc, amount, q in (('STEEL 8 TON @ 235,000', 1880000, '8000'), ('Steel 400 KG', 94000, '400')):
            eid = add(self.pc, lid, desc, amount, '2026-11-11', 'V5', category='Material')
            self.record('order', expense_id=eid, item='Steel', unit='kg', quantity=q, received=q, date='2026-11-11')
        self.issue('Steel', 'kg', '8382', 'Raft', '2026-11-28')
        self.water = add(self.pc, lid, 'WATER BOUZER', 3680, '2026-11-02', 'V2', category='Water')
        add(self.pc, lid, 'WATER BOUZER for Lean', 3300, '2026-11-14', 'v8', category='Water')
        self.test = add(self.pc, lid, 'Compaction Test', 15000, '2026-11-03', 'V2', category='Professional Fees')
        add(self.pc, lid, 'Store labour etc', 16730, '2026-09-27', category='Labour')
        self.dup = add(self.pc, lid, 'BRICKS', 200700, '2026-11-02', 'V2', category='Material')
        kept = add(self.pc, lid, 'Bricks 7000 3 trucks', 483000, '2026-11-19', 'v9', category='Material')
        for eid, q in ((self.dup, '9000'), (kept, '21000')):
            self.record('order', expense_id=eid, item='Bricks', unit='brick', quantity=q, received=q, date='2026-11-19')
        self.baber = add(self.pc, lid, 'Excavation Baber 1st payment', 200000, '2026-09-27', 'v2', category='Excavation')
        self.record('link_stage_batch', rows=[{'kind': 'service', 'expense_id': self.baber, 'stage': 'Foundation',
                                               'substage': 'Excavation'}], confirm='confirmed_batch')

    # -- helpers
    def record(self, kind, confirm=None, **data):
        body = {'kind': kind, 'date': '2026-11-30', **data}
        if confirm:
            code, preview, _ = self.pc.post('/api/construction-stock/preview?ledger=' + self.lid, body)
            self.assertEqual(code, 200, preview)
            body[confirm] = preview['confirmation']
        code, result, _ = self.pc.post(self.route, {'operation': uuid4().hex, **body})
        self.assertEqual(code, 200, result)
        return result

    def issue(self, item, unit, quantity, substage, date):
        body = {'kind': 'issue', 'item': item, 'unit': unit, 'quantity': quantity, 'stage': 'Foundation',
                'substage': substage, 'date': date}
        code, preview, _ = self.pc.post('/api/construction-stock/preview?ledger=' + self.lid, body)
        self.assertEqual(code, 200, preview)
        self.record('issue', confirmed_parts=preview['parts'], **{k: v for k, v in body.items() if k != 'kind'})

    def call(self, act, status=200, **body):
        code, result, _ = self.pc.post(f'/api/saathi/{act}?ledger={self.lid}', {'session': self.sid, **body})
        self.assertEqual(code, status, result)
        return result

    def state(self):
        return self.pc.get(self.route)[1]

    def stage(self, substage):
        report = next((r for r in self.state()['report'] if r['substage'] == substage), None)
        if not report:
            return None, {}
        return report['known_cost'], {q['item']: q['quantity'] for q in report['quantities'] if Decimal(q['quantity'])}

    def say_and_save(self, text, rows=1):
        view = self.call('say', text=text)
        self.assertEqual([r['status'] for r in view['rows']], ['ok'] * rows, view['rows'])
        self.assertTrue(view['ready'])
        return view, self.call('save', token=view['token'])

    # -- the owner's cases
    def test_binding_wire_saved_as_steel_is_renamed_and_cost_kept(self):
        before = self.stage('Raft')
        view, saved = self.say_and_save('10 kg steel asal mein binding wire thi')
        self.assertEqual(view['rows'][0]['title'], 'Steel → Binding Wire: Raft 10 kg')
        cost, items = self.stage('Raft')
        self.assertEqual(cost, before[0])
        self.assertEqual(items['binding wire'], '10')
        self.assertEqual(items['steel'], '8382')
        actions = [h['action'] for h in self.pc.get('/api/history?ledger=' + self.lid)[1]['items']]
        self.assertIn('construction.correct_work', actions)     # the original line is kept in History
        self.assertIn('saathi.save', actions)

    def test_gera_moves_from_lean_to_compaction_and_preview_changes_nothing(self):
        before = self.state()
        view = self.call('say', text='gera lean ki bajaye compaction pe thi')
        self.assertEqual(view['rows'][0]['status'], 'ok', view['rows'])
        self.assertEqual(self.state()['report'], before['report'], 'the preview saved nothing')
        self.call('save', token=view['token'])
        self.assertEqual(self.stage('Compaction'), (378000, {'gera': '9'}))
        self.assertEqual(self.stage('Lean / PCC')[1], {})

    def test_unlinked_entry_found_by_its_name_and_date(self):
        self.say_and_save('2 nov wala water bowser compaction ka tha')
        self.assertEqual(self.stage('Compaction')[0], 3680)
        work = [w for w in self.state()['work'] if w.get('expense_id') == self.water]
        self.assertEqual([(w['kind'], w['substage']) for w in work], [('service', 'Compaction')])

    def test_entry_names_decide_between_similar_entries(self):
        add(self.pc, self.lid, 'Soil test', 20000, '2026-03-09', category='Professional Fees')
        spread = add(self.pc, self.lid, 'GERA Spreading charges', 3000, '2026-11-02', 'V2', category='Material')
        view = self.call('say', text='compaction test compaction ka tha. gera spreading charges compaction ke the')
        self.assertEqual([r['title'] for r in view['rows']],
                         ['Compaction Test: koi stage nahi → Compaction', 'GERA Spreading charges: koi stage nahi → Compaction'])
        self.call('save', token=view['token'])
        linked = {w['expense_id']: (w['kind'], w['substage']) for w in self.state()['work']}
        self.assertEqual((linked[self.test], linked[spread]), (('service', 'Compaction'), ('service', 'Compaction')))
        self.assertEqual(self.stage('Lean / PCC')[1], {'gera': '9'}, 'the gera used on lean is untouched')

    def test_wrong_quantity_on_a_stage(self):
        self.say_and_save('raft pe steel 8372 kg laga tha, 8382 nahi')
        issued = [m['quantity'] for m in self.state()['movements'] if m['kind'] == 'issue' and m['item'] == 'Steel']
        self.assertEqual(issued, ['8372'])                      # the stock issue; the 10 kg direct line is untouched
        self.assertEqual(self.stage('Raft')[1]['steel'], '8382')
        stock = {r['item']: r['available'] for r in self.state()['stock']}
        self.assertEqual(Decimal(stock['Steel']), Decimal(28))

    def test_duplicate_purchase_out_of_stock_and_deleted(self):
        view, _ = self.say_and_save('2 nov wali bricks ki entry stock se nikalo aur delete karo')
        self.assertIn('Is ke baad stock: Bricks 21,000 eenten.', view['rows'][0]['lines'])
        self.assertEqual({r['item']: r['available'] for r in self.state()['stock']}['Bricks'], '21000')
        ids = {e['id'] for e in self.pc.get('/api/ledger/' + self.lid)[1]['items']}
        self.assertNotIn(self.dup, ids)

    def test_contract_with_the_payment_already_made(self):
        preview = self.call('say', text='Baber ka theka excavation aur backfilling 5 lakh ka hai')
        self.assertEqual(self.pc.get('/api/plot-commitments?ledger=' + self.lid)[1]['items'], [], 'a preview saves nothing')
        self.call('clear')
        view, _ = self.say_and_save('Baber ka theka excavation aur backfilling 5 lakh ka hai')
        self.assertEqual(view['rows'][0]['lines'], preview['rows'][0]['lines'])
        self.assertIn('Diye: Rs 200,000. Baaki: Rs 300,000.', view['rows'][0]['lines'])
        items = self.pc.get('/api/plot-commitments?ledger=' + self.lid)[1]['items']
        self.assertEqual([(i['vendor'], i['phase'], i['agreed'], i['paid']) for i in items],
                         [('Baber', 'Excavation + Backfilling', 500000, 200000)])

    def test_two_matching_lines_ask_which_one(self):
        other = add(self.pc, self.lid, 'Steel offcut', 1000, '2026-11-26', 'v10', qty=10, unit='KG', category='Material')
        self.record('direct', expense_id=other, item='Steel', unit='kg', quantity='10', stage='Foundation',
                    substage='Raft', date='2026-11-26')
        view = self.call('say', text='10 kg steel asal mein binding wire thi')
        row = view['rows'][0]
        self.assertEqual((row['status'], row['question']['field']), ('ask', 'target'))
        choice = next(o for o in row['question']['options'] if 'Binding Wire' in o['label'])
        view = self.call('answer', row=row['i'], field='target', value=choice['value'], label=choice['label'])
        self.assertEqual(view['rows'][0]['status'], 'ok')
        self.call('save', token=view['token'])
        lines = {w['expense_id']: w['item'] for w in self.state()['work'] if w['kind'] == 'direct'}
        self.assertEqual((lines[self.wire], lines[other]), ('Binding Wire', 'Steel'))

    def test_check_my_entries_lists_what_to_fix_with_ready_fixes(self):
        view = self.call('say', text='meri entries check karo')
        self.assertTrue(view['review'])
        self.assertEqual(view['rows'], [])
        self.assertTrue(view['messages'][-1]['text'].startswith('Maine entries dekhi:'))
        gaps = self.pc.get('/api/saathi/gaps?ledger=' + self.lid)[1]['gaps']
        texts = ' | '.join(g['text'] for g in gaps)
        self.assertIn('Binding Wire', texts)
        self.assertIn('Store labour etc', texts)
        self.assertIn('Excavation Baber 1st payment', texts)
        link = next(g for g in gaps if g['kind'] == 'link')
        self.assertIn(self.test, [r['expense_id'] for r in link['fix'][0]['rows']])   # 'WATER BOUZER for Lean' too
        contract = next(g for g in gaps if g['kind'] == 'contract')
        self.assertEqual(contract['ask'], 'Baber ka theka Excavation kul')
        # the ready fixes go into the draft, are previewed and saved like typed ones
        rename = next(g for g in gaps if g.get('fix') and g['fix'][0]['type'] == 'rename')
        self.call('add', rows=rename['fix'] + link['fix'])
        view = self.call('say', text='Baber ka theka Excavation kul: 5 lakh')
        self.assertEqual([r['status'] for r in view['rows']], ['ok', 'ok', 'ok'], view['rows'])
        self.call('save', token=view['token'])
        self.assertEqual(self.stage('Raft')[1]['binding wire'], '10')
        self.assertEqual(self.stage('Compaction')[0], 15000)
        labour = next(g for g in self.pc.get('/api/saathi/gaps?ledger=' + self.lid)[1]['gaps'] if g['kind'] == 'labour' and g.get('fix'))
        view = self.call('add', rows=labour['fix'])
        row = view['rows'][0]
        self.assertEqual((row['status'], row['question']['field']), ('ask', 'to_substage'))

    def test_a_used_purchase_is_not_removed(self):
        view = self.call('say', text='gera ki entry stock se nikalo')
        row = view['rows'][0]
        self.assertEqual(row['status'], 'error')
        self.assertIn('already used', row['error'])
        self.assertFalse(view['ready'])


if __name__ == '__main__':
    unittest.main()
