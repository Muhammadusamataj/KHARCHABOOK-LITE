"""A register entry linked to a construction stage can still be corrected; the stage cost follows it.

Owner report 2026-12-02: editing an entry that had been linked to Foundation › Raft failed with
"linked to construction stock or stage costing ... cannot be edited directly", with no way out.
"""
import unittest
from uuid import uuid4

from test_backend import Env

STAGE = {'stage': 'Foundation', 'substage': 'Raft'}


class StageLinkedEdit(unittest.TestCase):
    def setUp(self):
        self.pc = Env('stage-linked-edit')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {'name': 'Test Plot', 'type': 'plot'})[1]['id']
        self.route = '/api/construction-stock?ledger=' + self.lid

    def record(self, kind, date, status=200, **data):
        code, result, _ = self.pc.post(self.route, {'operation': uuid4().hex, 'kind': kind, 'date': date, **data})
        self.assertEqual(code, status, result)
        return result

    def expense(self, description, amount, **extra):
        body = {'ledger_id': self.lid, 'date': '2026-11-25', 'voucher': 'V1', 'description': description,
                'amount': amount, **extra}
        code, result, _ = self.pc.post('/api/expenses', body)
        self.assertEqual(code, 200, result)
        return result['id'], body

    def raft(self):
        report = self.pc.get(self.route)[1]['report']
        return next(r for r in report if (r['stage'], r['substage']) == ('Foundation', 'Raft'))

    def test_amount_date_and_quantity_edits_carry_into_the_stage_cost(self):
        eid, body = self.expense('Water bowser for raft', 12900, qty=3, unit='trip', rate=4300)
        self.record('service', '2026-11-25', **STAGE, expense_id=eid)
        self.assertEqual(self.raft()['known_cost'], 12900)
        edited = {**body, 'qty': 4, 'amount': 17200, 'date': '2026-11-28', 'note': 'one more trip'}
        code, result, _ = self.pc.put('/api/expense/' + eid, edited)
        self.assertEqual(code, 200, result)
        raft = self.raft()
        self.assertEqual(raft['known_cost'], 17200)
        line, = raft['lines']
        self.assertEqual((line['date'], line['quantity'], line['unit'], line['cost']), ('2026-11-28', '4', 'trip', 17200))
        # Undo of the edit puts the stage cost back too.
        with self.pc.app.connection() as c:
            hid = c.execute("SELECT id FROM history WHERE entity='expense' AND entity_id=? AND action='update'",
                            (eid,)).fetchone()[0]
        self.assertEqual(self.pc.post(f'/api/history/{hid}/restore')[0], 200)
        line, = self.raft()['lines']
        self.assertEqual((line['date'], line['quantity'], line['cost']), ('2026-11-25', '3', 12900))

    def test_direct_material_quantity_entered_separately_is_kept(self):
        eid, body = self.expense('Binding wire', 3800)
        self.record('direct', '2026-11-25', **STAGE, expense_id=eid, item='Binding Wire', unit='kg', quantity=10)
        code, result, _ = self.pc.put('/api/expense/' + eid, {**body, 'amount': 4180})
        self.assertEqual(code, 200, result)
        line, = self.raft()['lines']
        self.assertEqual((line['cost'], line['quantity']), (4180, '10'))

    def test_description_and_note_edits_leave_the_stage_untouched(self):
        eid, body = self.expense('Raft labour', 27000)
        self.record('labour', '2026-11-25', **STAGE, expense_id=eid)
        before = self.pc.get(self.route)[1]['report']
        self.assertEqual(self.pc.put('/api/expense/' + eid, {**body, 'description': 'Raft labour Baber', 'note': 'x'})[0], 200)
        self.assertEqual(self.pc.get(self.route)[1]['report'], before)

    def test_moving_or_completed_stage_still_refuses_with_a_clear_reason(self):
        eid, body = self.expense('Raft labour', 27000)
        self.record('labour', '2026-11-25', **STAGE, expense_id=eid)
        other = self.pc.post('/api/ledgers', {'name': 'Other Plot', 'type': 'plot'})[1]['id']
        code, result, _ = self.pc.put('/api/expense/' + eid, {**body, 'ledger_id': other})
        self.assertEqual(code, 400)
        self.assertIn('another register', result['error'])
        self.record('stage_complete', '2026-11-26', **STAGE, confirmed=True, item='Concrete', unit='m3', quantity=3)
        code, result, _ = self.pc.put('/api/expense/' + eid, {**body, 'amount': 30000})
        self.assertEqual(code, 400)
        self.assertIn('Reopen', result['error'])
        self.assertEqual(self.pc.get('/api/expense/' + eid)[1].get('amount', 27000), 27000)
        self.assertEqual(self.raft()['known_cost'], 27000)
        self.record('stage_reopen', '2026-11-27', **STAGE, note='Late bill correction')
        self.assertEqual(self.pc.put('/api/expense/' + eid, {**body, 'amount': 30000})[0], 200)
        self.assertEqual(self.raft()['known_cost'], 30000)

    def test_data_v13_book_is_upgraded_so_a_stage_linked_entry_can_be_edited(self):
        eid, body = self.expense('Polythene sheet', 3050)
        self.record('service', '2026-11-25', **STAGE, expense_id=eid)
        app = self.pc.app
        with app.store.connect(app.DB) as conn:   # put back the 2.8.1 (data v13) database guard
            for name in ('protect_construction_booked_expenses', 'protect_construction_stage_expenses'):
                conn.execute('DROP TRIGGER ' + name)
            conn.execute("""CREATE TRIGGER protect_construction_expenses BEFORE UPDATE OF ledger_id,amount,date,qty,rate,unit,direction ON expenses
                WHEN (OLD.amount IS NOT NEW.amount OR OLD.date IS NOT NEW.date) AND (
                    EXISTS (SELECT 1 FROM construction_orders WHERE expense_id=OLD.id)
                    OR EXISTS (SELECT 1 FROM construction_work WHERE expense_id=OLD.id))
                BEGIN SELECT RAISE(ABORT, 'This purchase is linked to construction costing'); END""")
            conn.execute('PRAGMA user_version=13')
        app.setup()
        with app.store.connect(app.DB) as conn:
            self.assertEqual(conn.execute('PRAGMA user_version').fetchone()[0], app.store.SCHEMA_VERSION)
            self.assertIsNone(conn.execute("SELECT 1 FROM sqlite_master WHERE name='protect_construction_expenses'").fetchone())
        code, result, _ = self.pc.put('/api/expense/' + eid, {**body, 'amount': 3350})
        self.assertEqual(code, 200, result)
        self.assertEqual(self.raft()['known_cost'], 3350)


if __name__ == '__main__':
    unittest.main()
