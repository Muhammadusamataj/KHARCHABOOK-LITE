"""Books Assistant answers questions from the books (owner request 2026-12-09)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import saathi_answers as SA  # noqa: E402
from test_backend import add  # noqa: E402
import test_saathi_fixes as TF  # noqa: E402  (module import: pytest must not collect Fixes here)



class Base(unittest.TestCase):
    """The Plot 883 test books of test_saathi_fixes (setUp and helpers only, not its tests)."""
    setUp, record, issue, call, state, stage, say_and_save = (
        TF.Fixes.setUp, TF.Fixes.record, TF.Fixes.issue, TF.Fixes.call, TF.Fixes.state, TF.Fixes.stage, TF.Fixes.say_and_save)


class Questions(unittest.TestCase):
    def test_question_or_not(self):
        for q in ('raft pe kitna kharcha hua?', 'cement kitna bacha', 'how much steel was used', 'Baber ko kitne diye?'):
            self.assertTrue(SA.is_question(q), q)
        for s in ('376 bori raft pe lagi', 'bought 500 bags cement at 1450', 'mistri ko 25000 diye'):
            self.assertFalse(SA.is_question(s), s)


class Parsing(unittest.TestCase):
    def parse(self, text):
        import datetime
        import saathi_words as W
        with W.knowing(['Baber']):
            return W.parse(text, datetime.date(2026, 12, 9), [('Foundation', 'Raft'), ('Foundation', 'Excavation')])

    def test_ke_liye_means_for(self):
        got = self.parse('mistri ko 25000 diye raft ke liye')
        self.assertEqual([(i['type'], i['who'], i['amount'], i['substage']) for i in got], [('labour', 'Mistri', 25000, 'Raft')])

    def test_known_name_is_a_payee(self):
        got = self.parse('babar ko 50000 diye excavation ke liye')
        self.assertEqual([(i['type'], i['who'], i['substage']) for i in got], [('labour', 'Babar', 'Excavation')])

    def test_rate_after_the_verb(self):
        got = self.parse('cement 500 bori liye 1450 rate')
        self.assertEqual([(i['type'], i['item'], str(i['rate'])) for i in got], [('purchase', 'Cement', '1450')])


class Answers(Base):

    def ask(self, text):
        view = self.call('say', text=text)
        self.assertEqual(view['rows'], [], view)        # nothing drafted
        reply = view['messages'][-1]
        self.assertEqual(reply['role'], 'saathi')
        return reply['text']

    def test_stage_cost(self):
        text = self.ask('raft pe kitna kharcha hua?')
        cost, _ = self.stage('Raft')
        self.assertIn('Raft: kul', text)
        self.assertIn(f'{cost:,}', text)
        self.assertIn('Steel', text)
        self.assertIn('Mazdoori abhi darj nahi', text)

    def test_stage_cost_in_english(self):
        text = self.ask('how much was spent on raft?')
        self.assertIn('Raft: total', text)
        self.assertIn('No labour recorded yet', text)

    def test_main_stage_lists_substages(self):
        text = self.ask('foundation ka total kharcha kitna hai?')
        self.assertIn('Foundation kul', text)
        for sub in ('Raft', 'Lean / PCC', 'Excavation'):
            self.assertIn(sub, text)

    def test_stock_left(self):
        text = self.ask('bricks kitni bachi hain?')
        self.assertIn('Bricks: stock mein 30,000', text)

    def test_item_used_where(self):
        text = self.ask('how much steel was used?')
        self.assertIn('Used: Raft', text)
        self.assertIn('8.392 ton', text)   # 8382 kg issued + 10 kg direct

    def test_person_payments(self):
        text = self.ask('Baber ko kitne diye?')
        self.assertIn('200,000', text)
        self.assertIn('Theka darj nahi', text)

    def test_not_a_question_still_drafts(self):
        view = self.call('say', text='mistri ko 25000 diye raft ke liye')
        self.assertTrue(view['rows'])


class Memory(Base):

    def test_purchase_without_price_offers_last_rate(self):
        view = self.call('say', text='2 ton steel kharida')
        q = view['rows'][0]['question']
        self.assertEqual(q['field'], 'amount')
        self.assertIn('Pichla rate 235000/ton', q['text'])
        self.assertEqual(q['options'][0]['value'], '470000')
        self.assertEqual(q['kind'], 'number')          # the owner can still type a different total
        view = self.call('answer', row=0, field='amount', value='470000')
        self.assertEqual(view['rows'][0]['status'], 'ok', view['rows'])

    def test_price_far_from_last_is_flagged(self):
        view = self.call('say', text='2 ton steel 300000 rate pe kharida')
        notes = ' '.join(view['rows'][0]['notes'])
        self.assertIn('pichla rate 235000/ton', notes)

    def test_misspelt_contractor_uses_books_spelling(self):
        self.say_and_save('Baber ka theka excavation 500000')
        view = self.call('say', text='excavation pe babar ko 50000 diye')
        row = view['rows'][0]
        self.assertTrue(row['title'].startswith('Baber'), row)
        self.assertIn('‘Babar’ ko ‘Baber’ samjha', ' '.join(row['notes']))
        text = self.call('say', text='babar ko kitne diye?')['messages'][-1]['text']
        self.assertIn('Baber — Excavation: theka Rs 500,000', text)


class Weekly(Base):

    def test_week_summary(self):
        import datetime
        self.pc.app.SAATHI.today = lambda: datetime.date(2026, 11, 30)
        self.say_and_save('Baber ka theka excavation 500000')
        view = self.call('say', text='is hafte ka hisaab')
        self.assertEqual(view['rows'], [])
        text = view['messages'][-1]['text']
        self.assertIn('Is hafte (24 Nov', text)
        self.assertIn('Stock laga: Raft Steel 8.382 ton', text)
        self.assertIn('is hafte mazdoori darj nahi: Raft', text)
        self.assertIn('Baber (Excavation): baaki Rs 300,000', text)
        self.assertIn('“Kya missing hai”', text)
        text = self.call('say', text='weekly check')['messages'][-1]['text']
        self.assertIn('This week (24 Nov', text)


class Undo(Base):

    def books(self):
        """Everything an Assistant save can touch, as plain data."""
        with self.pc.app.connection() as c:
            out = {}
            for table in ('orders', 'work', 'movements', 'stages', 'measurements', 'items', 'quotes'):
                out[table] = [tuple(r) for r in c.execute(f'SELECT * FROM construction_{table} WHERE ledger_id=? ORDER BY id',
                                                           (self.lid,))]
            out['parts'] = [tuple(r) for r in c.execute('SELECT * FROM construction_parts ORDER BY movement_id,ordinal')]
            out['expenses'] = [tuple(r) for r in c.execute('SELECT * FROM expenses WHERE ledger_id=? ORDER BY id', (self.lid,))]
            out['deals'] = c.execute("SELECT value FROM app_meta WHERE key=?", ('plot_commitments:' + self.lid,)).fetchone()
            out['deals'] = out['deals'] and tuple(out['deals'])
        return out

    def undo_and_compare(self, before):
        view = self.call('say', text='abhi wala save wapas karo')
        self.assertTrue(view['undo'], view['messages'][-1])
        self.assertIn('Ye wapas hoga', view['messages'][-1]['text'])
        self.call('undo', status=400, confirm='wrong')
        view = self.call('undo', confirm=view['undo'])
        self.assertTrue(view['undone'])
        self.assertIn('Wapas ho gaya', view['messages'][-1]['text'])
        self.assertEqual(self.books(), before)
        # once only
        self.assertIn('koi Assistant save nahi', self.call('say', text='undo')['messages'][-1]['text'])

    def test_undo_new_purchase_and_use(self):
        before = self.books()
        self.say_and_save('500 bori cement 1450 rate pe kharidi, 60 bori lean pe lagi', rows=2)
        self.assertNotEqual(self.books(), before)
        self.undo_and_compare(before)
        with self.pc.app.connection() as c:   # the new entry waits in Recently Deleted
            self.assertEqual(c.execute("SELECT COUNT(*) FROM history WHERE action='delete' AND entity='expense'").fetchone()[0], 1)

    def test_undo_only_the_last_save(self):
        self.say_and_save('mistri ko 25000 diye raft ke liye')
        middle = self.books()
        self.say_and_save('Baber ka theka excavation 500000')
        self.assertNotEqual(self.books()['deals'], middle['deals'])
        self.undo_and_compare(middle)            # the contract goes; the labour payment stays

    def test_undo_correction(self):
        before = self.books()
        self.say_and_save('10 kg steel asal mein binding wire thi')
        self.undo_and_compare(before)

    def test_undo_move_between_stages(self):
        before = self.books()
        self.say_and_save('gera lean pe nahi compaction pe laga tha')
        self.undo_and_compare(before)

    def test_no_undo_after_other_changes(self):
        self.say_and_save('mistri ko 25000 diye raft ke liye')
        add(self.pc, self.lid, 'Tea', 500, '2026-12-01')
        view = self.call('say', text='abhi wala save wapas karo')
        self.assertFalse(view['undo'])
        self.assertIn('History', view['messages'][-1]['text'])


if __name__ == '__main__':
    unittest.main()
