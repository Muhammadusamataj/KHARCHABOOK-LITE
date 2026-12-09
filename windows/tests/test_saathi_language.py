"""Books Assistant speaks the owner's language (2026-12-08): the owner writes Roman Urdu or English and every reply,
question, draft line and "What is missing" item comes in that language. The understanding and the saving are the same
in both; the owner's saved books are never translated. Disposable data through the ordinary Windows API."""
import datetime
import unittest
from decimal import Decimal
from uuid import uuid4

from test_backend import add
import test_saathi_fixes as TF  # module import: pytest must not collect Fixes here

import saathi
import saathi_ai as A
import saathi_words as W

TODAY = datetime.date(2026, 12, 8)
STAGES = [('Foundation', 'Compaction')]


def said(text):
    return [{k: (format(v, 'f') if isinstance(v, Decimal) else v) for k, v in i.items() if v not in (None, '', False) and k != 'words'}
            for i in W.parse(text, TODAY, STAGES)]


class Words(unittest.TestCase):
    def test_which_language_the_owner_wrote(self):
        self.assertEqual(W.language_of('376 bags of cement used on raft'), 'en')
        self.assertEqual(W.language_of('check my entries'), 'en')
        self.assertEqual(W.language_of('376 bori raft pe lagi'), 'ur')
        self.assertEqual(W.language_of('meri entries check karo'), 'ur')
        self.assertIsNone(W.language_of('8372'))          # a bare figure keeps the language so far
        self.assertIsNone(W.language_of('raft cement'))

    def test_english_sentences(self):
        self.assertEqual(said('376 bags cement used on raft'),
                         [{'type': 'use', 'item': 'Cement', 'quantity': '376', 'unit': 'bag', 'stage': 'Foundation', 'substage': 'Raft'}])
        self.assertEqual(said('bought 500 bags cement at 1450'),
                         [{'type': 'purchase', 'item': 'Cement', 'quantity': '500', 'unit': 'bag', 'rate': '1450'}])
        self.assertEqual(said('paid the mason 25,000 for raft'),
                         [{'type': 'labour', 'who': 'Mistri', 'amount': 25000, 'stage': 'Foundation', 'substage': 'Raft'}])
        self.assertEqual(said('paid labour for Raft: 50000')[0]['amount'], 50000)   # the "Answer" button's words
        self.assertEqual([i['type'] for i in W.parse('we used 60 bags on lean, 44 are left', TODAY)], ['use', 'count'])

    def test_english_corrections_say_the_wrong_thing_after_not(self):
        move = {'type': 'move', 'item': 'Gera', 'stage': 'Foundation', 'substage': 'Lean / PCC',
                'to_stage': 'Foundation', 'to_substage': 'Compaction'}
        self.assertEqual(said('gera was on compaction, not lean'), [move])
        self.assertEqual(said('gera on compaction instead of lean'), [move])
        self.assertEqual(said('move gera from lean to compaction'), [move])
        self.assertEqual(said('10 kg steel was actually binding wire'),
                         [{'type': 'rename', 'item': 'Steel', 'new_item': 'Binding Wire', 'quantity': '10', 'unit': 'kg'}])
        self.assertEqual(said('it was binding wire, not steel')[0]['item'], 'Steel')
        self.assertEqual(said('steel on raft was 8372 kg, not 8382'),
                         [{'type': 'fix_qty', 'item': 'Steel', 'quantity': '8372', 'old_quantity': '8382', 'unit': 'kg',
                           'stage': 'Foundation', 'substage': 'Raft'}])
        self.assertEqual(said('the water bowser on 2 nov was for compaction'),
                         [{'type': 'move', 'date': '2026-11-02', 'to_stage': 'Foundation', 'to_substage': 'Compaction'}])
        self.assertEqual(said('remove the 2 nov bricks entry from stock and delete it'),
                         [{'type': 'unstock', 'item': 'Bricks', 'date': '2026-11-02', 'delete': True}])
        self.assertEqual(said('contract with Baber for excavation, total 500000'),
                         [{'type': 'contract', 'who': 'Baber', 'amount': 500000, 'phase': 'Excavation'}])

    def test_roman_urdu_reads_as_before(self):
        self.assertEqual([i['type'] for i in W.parse('130 bori cement ai, kuch lean pe lagi, 70 bachi', TODAY)], ['receive', 'use'])
        self.assertEqual(said('376 bori, raft pe lagi')[0]['substage'], 'Raft')
        self.assertEqual(said('12 ton steel bacha tha woh aa gaya'),
                         [{'type': 'receive', 'item': 'Steel', 'quantity': '12', 'unit': 'ton'}])
        self.assertEqual(said('gera lean pe nahi, compaction pe thi')[0]['substage'], 'Lean / PCC')
        self.assertEqual(said('mistri ko 25,000 diye raft pe')[0]['amount'], 25000)

    def test_quantities_and_ai_reply_in_the_language(self):
        with W.speaking('en'):
            self.assertEqual((saathi.qty(Decimal(1), 'bag'), saathi.qty(Decimal(376), 'bag')), ('1 bag', '376 bags'))
            raw = {'reply': 'Gera lean se compaction par shift hogi.', 'changes': [], 'remove': [], 'new_intents': []}
            self.assertEqual(A.check(raw, ['gera was on compaction'], TODAY, 0, STAGES)[3], '')   # Urdu reply dropped
            raw['reply'] = 'Gera will move from lean to compaction.'
            self.assertEqual(A.check(raw, ['gera was on compaction'], TODAY, 0, STAGES)[3], raw['reply'])
        self.assertEqual(saathi.qty(Decimal(376), 'bag'), '376 bori')


class English(unittest.TestCase):
    """The owner's Plot 883 cases (test_saathi_fixes.py), written in English."""
    setUp, record, issue, call, state, stage = (TF.Fixes.setUp, TF.Fixes.record, TF.Fixes.issue, TF.Fixes.call,
                                                TF.Fixes.state, TF.Fixes.stage)

    def test_a_correction_in_english_is_answered_and_saved_in_english(self):
        view = self.call('say', text='gera was on compaction, not lean')
        self.assertEqual(view['lang'], 'en')
        row = view['rows'][0]
        self.assertEqual((row['status'], row['title']), ('ok', 'Gera: Lean / PCC → Compaction'))
        self.assertIn('from Lean / PCC to Compaction', row['lines'][0])
        self.assertEqual(row['lines'][1], 'The stage costs change to match. The old line stays in History.')
        self.assertEqual(view['messages'][-1]['text'], 'I understood 1 thing. Please check below.')
        self.assertEqual(view['messages'][-1]['via'], 'app rules')
        saved = self.call('save', token=view['token'])
        self.assertTrue(saved['messages'][-1]['text'].startswith('Saved: '))
        self.assertEqual(self.stage('Compaction'), (378000, {'gera': '9'}))

    def test_the_draft_follows_the_language_of_the_latest_message(self):
        self.call('say', text='gera was on compaction, not lean')
        view = self.call('say', text='raft pe steel 8372 kg laga tha, 8382 nahi')
        self.assertEqual(view['lang'], 'ur')
        self.assertIn('se Compaction par', view['rows'][0]['lines'][0])            # the English row, now in Urdu
        self.assertEqual(view['rows'][1]['lines'][0], 'Raft par Steel ab 8.372 ton darj hoga.')
        view = self.call('say', text='8372')                                        # a bare figure keeps Urdu
        self.assertEqual(view['lang'], 'ur')
        seen_in_urdu = view['token']
        view = self.call('say', text='what is the stock now?')                      # English again: the draft too
        self.assertEqual((view['lang'], view['rows'][1]['lines'][0]), ('en', 'Steel on Raft will now be 8.372 ton.'))
        self.call('save', token=seen_in_urdu, status=400)    # saving is exactly what the owner last saw
        self.call('save', token=view['token'])
        self.assertEqual(self.stage('Raft')[1]['steel'], '8382')   # 8,372 issued + the 10 kg direct line

    def test_questions_and_answers_in_english(self):
        view = self.call('say', text='bought 500 bags of cement')
        q = view['rows'][0]['question']
        self.assertEqual(q['text'], 'What was the total amount for 500 bags Cement?')
        view = self.call('answer', row=0, field='amount', value='725000')
        self.assertEqual(view['rows'][0]['lines'], ['New register entry (Material › Cement) Rs 725,000.', '500 bags into stock, arrived.'])
        self.call('save', token=view['token'])

    def test_contract_in_english(self):
        view = self.call('say', text='contract with Baber for excavation and backfilling, total 500000')
        self.assertIn('Paid: Rs 200,000. Left to pay: Rs 300,000.', view['rows'][0]['lines'])
        self.assertEqual(view['rows'][0]['title'], 'Contract: Baber (Excavation + Backfilling)')

    def test_check_my_entries_and_the_missing_list_in_english(self):
        view = self.call('say', text='check my entries')
        self.assertTrue(view['review'])
        self.assertTrue(view['messages'][-1]['text'].startswith('I checked the entries: '), view['messages'][-1])
        st, english, _ = self.pc.get(f'/api/saathi/gaps?ledger={self.lid}&session={self.sid}')
        st2, urdu, _ = self.pc.get(f'/api/saathi/gaps?ledger={self.lid}')
        self.assertEqual((st, st2), (200, 200))
        labour = lambda g: next(x['text'] for x in g['gaps'] if 'Store labour etc' in x['text'])
        self.assertIn('is labour but on no stage', labour(english))
        self.assertIn('mazdoori hai magar kisi stage par nahi', labour(urdu))
        contract = next(x for x in english['gaps'] if x['kind'] == 'contract')
        self.assertEqual(contract['ask'], 'Baber contract for Excavation total')
        self.assertEqual(said(contract['ask'] + ': 500000')[0]['amount'], 500000)   # "Answer" then a figure


if __name__ == '__main__':
    unittest.main()
