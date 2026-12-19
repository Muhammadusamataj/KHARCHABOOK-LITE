"""A register entry linked to a construction stage can still be corrected; the stage cost follows it.

Owner report 2026-12-02: editing an entry that had been linked to Foundation › Raft failed with
"linked to construction stock or stage costing ... cannot be edited directly", with no way out.
"""
import unittest
from contextlib import closing
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from test_backend import Env
import construction_stock
import store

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

    def raft(self, pc=None):
        report = (pc or self.pc).get(self.route)[1]['report']
        return next(r for r in report if (r['stage'], r['substage']) == ('Foundation', 'Raft'))

    def amount(self, eid, pc=None):
        # (GET /api/expense/<id> is not a route; the register lists the saved amount.)
        items = (pc or self.pc).get('/api/ledger/' + self.lid)[1]['items']
        return next(x['amount'] for x in items if x['id'] == eid)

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

    def test_a_replaced_stage_line_counts_as_a_change_so_history_is_kept(self):
        eid, _ = self.expense('Raft labour', 27000)
        self.record('labour', '2026-11-25', **STAGE, expense_id=eid)
        incoming = self.pc.home / 'incoming.sqlite3'
        store.snapshot(self.pc.app.DB, incoming)
        with self.pc.app.connection() as c:
            data = construction_stock._project(c, self.lid)
            data['work'][0]['date'] = '2026-11-01'
            construction_stock._save(c, self.lid, data)
        cur, inc = store.connect(self.pc.app.DB), store.connect(incoming)
        try:
            cur.execute('BEGIN IMMEDIATE')
            theirs = construction_stock._project(inc, self.lid)['work'][0]
            with patch.object(construction_stock, '_followed_line', return_value=theirs):
                n = construction_stock.merge(cur, inc, {self.lid: self.lid}, 'merge-count', 'restore', taken={eid})
            cur.commit()
        finally:
            cur.close(); inc.close()
        self.assertEqual(n, 1, 'a replaced line is a change, not zero')
        with self.pc.app.connection() as c:
            self.assertEqual(construction_stock._project(c, self.lid)['work'][0]['date'], '2026-11-25',
                             'the backup version was applied')
            self.assertTrue(c.execute("SELECT 1 FROM history WHERE entity='construction' AND action='import'"
                                      " AND entity_id='merge-count'").fetchone(), 'the merge is recorded')

    def test_description_and_note_edits_leave_the_stage_untouched(self):
        eid, body = self.expense('Raft labour', 27000)
        self.record('labour', '2026-11-25', **STAGE, expense_id=eid)
        before = self.pc.get(self.route)[1]['report']
        self.assertEqual(self.pc.put('/api/expense/' + eid, {**body, 'description': 'Raft labour Baber', 'note': 'x'})[0], 200)
        self.assertEqual(self.pc.get(self.route)[1]['report'], before)

    def test_moving_a_linked_entry_detaches_and_keeps_the_stage_history(self):
        eid, body = self.expense('Raft labour', 27000)
        self.record('labour', '2026-11-25', **STAGE, expense_id=eid)
        other = self.pc.post('/api/ledgers', {'name': 'Other Plot', 'type': 'plot'})[1]['id']
        self.assertEqual(self.pc.put('/api/expense/' + eid, {**body, 'ledger_id': other})[0], 200,
                         'the entry is the owner’s; the stage link lets go')
        self.assertEqual(self.raft()['known_cost'], 27000, 'the saved stage cost stays in its own history')

    def test_completed_stage_still_refuses_with_a_clear_reason(self):
        eid, body = self.expense('Raft labour', 27000)
        self.record('labour', '2026-11-25', **STAGE, expense_id=eid)
        self.record('stage_complete', '2026-11-26', **STAGE, confirmed=True, item='Concrete', unit='m3', quantity=3)
        code, result, _ = self.pc.put('/api/expense/' + eid, {**body, 'amount': 30000})
        self.assertEqual(code, 400)
        self.assertIn('Reopen', result['error'])
        self.assertEqual(self.amount(eid), 27000)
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

    def test_stock_booking_detaches_instead_of_refusing_register_edits(self):
        body = {'ledger_id': self.lid, 'date': '2026-11-25', 'voucher': 'V2', 'description': 'Cement 100 bags',
                'amount': 140000, 'construction': {'item': 'Cement', 'unit': 'bags', 'kind': 'order', 'quantity': 100,
                                                   'received': 100, 'operation': uuid4().hex}}
        code, purchase, _ = self.pc.post('/api/expenses', body)
        self.assertEqual(code, 200, purchase)
        plain = {k: v for k, v in body.items() if k != 'construction'}
        code, result, _ = self.pc.put('/api/expense/' + purchase['id'], {**plain, 'amount': 150000})
        self.assertEqual(code, 200, result)
        self.assertEqual(self.amount(purchase['id']), 150000)
        self.assertEqual(self.pc.get(self.route)[1]['stock'], [], 'the unused booking was removed, not kept as a block')

    # R2: direct material saved in another unit than the register entry (steel tons -> kg)
    def test_direct_steel_in_tons_follows_in_kg(self):
        eid, body = self.expense('Steel 1.5 ton', 375000, qty=1.5, unit='ton', rate=250000)
        self.record('direct', '2026-11-25', **STAGE, expense_id=eid, item='Steel', unit='ton', quantity=1.5)
        line, = self.raft()['lines']
        self.assertEqual((line['unit'], Decimal(line['quantity'])), ('kg', Decimal(1500)))
        code, result, _ = self.pc.put('/api/expense/' + eid, {**body, 'qty': 2, 'amount': 500000})
        self.assertEqual(code, 200, result)
        line, = self.raft()['lines']
        self.assertEqual((line['cost'], line['unit'], Decimal(line['quantity'])), (500000, 'kg', Decimal(2000)))
        # The same weight written in kg is no change; a unit steel cannot be weighed in is refused plainly.
        body = {**body, 'qty': 2, 'amount': 500000}
        code, result, _ = self.pc.put('/api/expense/' + eid, {**body, 'qty': 2000, 'unit': 'kg', 'rate': 250})
        self.assertEqual(code, 200, result)
        line, = self.raft()['lines']
        self.assertEqual((line['unit'], Decimal(line['quantity'])), ('kg', Decimal(2000)))
        body = {**body, 'qty': 2000, 'unit': 'kg', 'rate': 250}
        code, result, _ = self.pc.put('/api/expense/' + eid, {**body, 'qty': 40, 'unit': 'bundle', 'rate': 12500})
        self.assertEqual(code, 400, result)
        self.assertIn('kg', result['error'])
        line, = self.raft()['lines']
        self.assertEqual((line['unit'], Decimal(line['quantity'])), ('kg', Decimal(2000)))

    # R3: a work quantity carried from the entry also takes the entry's new unit
    def test_unit_only_edit_of_a_service_entry_moves_the_stage_unit(self):
        eid, body = self.expense('Water bowser for raft', 12900, qty=3, unit='trip', rate=4300)
        self.record('service', '2026-11-25', **STAGE, expense_id=eid)
        code, result, _ = self.pc.put('/api/expense/' + eid, {**body, 'unit': 'load'})
        self.assertEqual(code, 200, result)
        line, = self.raft()['lines']
        self.assertEqual((line['quantity'], line['unit'], line['cost']), ('3', 'load', 12900))

    # R1: backup Merge after a stage-linked entry was edited on one computer
    def save_backup(self, pc, name):
        code, saved, _ = pc.post('/api/backup/save', {'folder': str(pc.home / name)})
        self.assertEqual(code, 200, saved)
        return saved['path']

    def merge(self, pc, path, conflicts='keep'):
        code, inspected, _ = pc.upload('/api/restore/inspect', path)
        self.assertEqual(code, 200, inspected)
        return pc.post('/api/restore/apply', {'token': inspected['token'], 'mode': 'merge', 'conflicts': conflicts})[:2]

    def two_computers(self, new_stage_cost_on='a'):
        """PC-A (self.pc) and PC-B share one book with a stage-linked entry; PC-B then edits it."""
        eid, body = self.expense('Water bowser for raft', 12900, qty=3, unit='trip', rate=4300)
        self.record('service', '2026-11-25', **STAGE, expense_id=eid)
        shared = self.save_backup(self.pc, 'shared')
        pcb = Env('stage-linked-edit-b')
        self.addCleanup(pcb.close)
        code, inspected, _ = pcb.upload('/api/restore/inspect', shared)
        self.assertEqual(code, 200, inspected)
        self.assertEqual(pcb.post('/api/restore/apply', {'token': inspected['token'], 'mode': 'replace'})[0], 200)
        edited = {**body, 'qty': 4, 'amount': 17200, 'date': '2026-11-28'}
        code, result, _ = pcb.put('/api/expense/' + eid, edited)
        self.assertEqual(code, 200, result)
        # PC-A keeps working meanwhile (one unrelated entry); one computer also adds a stage cost.
        other, _ = self.expense('Site guard', 5000)
        if new_stage_cost_on == 'a':
            labour, _ = self.expense('Raft labour', 27000)
            self.record('labour', '2026-11-26', **STAGE, expense_id=labour)
        else:
            body = {'ledger_id': self.lid, 'date': '2026-11-26', 'voucher': 'V3', 'description': 'Raft labour', 'amount': 27000}
            code, result, _ = pcb.post('/api/expenses', body)
            self.assertEqual(code, 200, result)
            labour = result['id']
            code, result, _ = pcb.post(self.route, {'operation': uuid4().hex, 'kind': 'labour', 'date': '2026-11-26',
                                                    **STAGE, 'expense_id': labour})
            self.assertEqual(code, 200, result)
        return eid, other, labour, pcb

    def line(self, eid, pc):
        row = next(r for r in self.raft(pc)['lines'] if r.get('expense_id') == eid)
        return row['date'], row.get('quantity'), row['cost']

    def test_keep_merge_of_older_copy_after_edit_on_this_computer(self):
        eid, other, labour, pcb = self.two_computers()
        older = self.save_backup(self.pc, 'pc-a')
        code, merged = self.merge(pcb, older)          # PC-A's copy merged on PC-B (where the edit was made)
        self.assertEqual(code, 200, merged)
        self.assertEqual(self.amount(eid, pcb), 17200)
        self.assertEqual(self.line(eid, pcb), ('2026-11-28', '4', 17200))
        self.assertEqual(self.amount(other, pcb), 5000, 'an unrelated entry must not be dropped')
        self.assertEqual(self.line(labour, pcb), ('2026-11-26', None, 27000))
        self.assertEqual(self.raft(pcb)['known_cost'], 17200 + 27000)
        # Merging the same copy again changes nothing and still succeeds.
        code, again = self.merge(pcb, older)
        self.assertEqual(code, 200, again)
        self.assertEqual(self.raft(pcb)['known_cost'], 17200 + 27000)

    def test_keep_merge_of_edited_copy_on_the_other_computer(self):
        eid, other, labour, pcb = self.two_computers(new_stage_cost_on='b')
        edited = self.save_backup(pcb, 'pc-b')
        code, merged = self.merge(self.pc, edited)    # PC-B's copy merged on PC-A
        self.assertEqual(code, 200, merged)
        self.assertEqual(self.amount(eid), 12900)
        self.assertEqual(self.line(eid, self.pc), ('2026-11-25', '3', 12900))
        self.assertEqual(self.line(labour, self.pc), ('2026-11-26', None, 27000), 'the new stage cost came across')
        self.assertEqual(self.amount(other), 5000)
        self.assertEqual(self.raft()['known_cost'], 12900 + 27000)
        with self.pc.app.connection() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM history WHERE action='construction.follow_expense'").fetchone(),
                              'the other computer\'s stage follow-up was not applied here, so it is not in History')

    def test_theirs_merge_brings_the_stage_line_along_both_ways(self):
        eid, other, labour, pcb = self.two_computers()
        older, edited = self.save_backup(self.pc, 'pc-a'), self.save_backup(pcb, 'pc-b')
        code, merged = self.merge(pcb, older, 'theirs')
        self.assertEqual(code, 200, merged)
        self.assertEqual(self.amount(eid, pcb), 12900)
        self.assertEqual(self.line(eid, pcb), ('2026-11-25', '3', 12900))
        self.assertEqual(self.amount(other, pcb), 5000)
        self.assertEqual(self.raft(pcb)['known_cost'], 12900 + 27000)
        code, merged = self.merge(self.pc, edited, 'theirs')
        self.assertEqual(code, 200, merged)
        self.assertEqual(self.amount(eid), 17200)
        self.assertEqual(self.line(eid, self.pc), ('2026-11-28', '4', 17200))
        self.assertEqual(self.raft()['known_cost'], 17200 + 27000)

    def test_merge_still_refuses_a_stage_line_that_differs_beyond_the_followed_facts(self):
        eid, other, labour, pcb = self.two_computers()
        with pcb.app.connection() as c:     # a different stage on PC-B is a real history difference
            c.execute("UPDATE construction_work SET details=json_set(details,'$.substage','Footings') WHERE expense_id=?", (eid,))
        code, refused = self.merge(pcb, self.save_backup(self.pc, 'pc-a'))
        self.assertEqual(code, 400, refused)
        self.assertIn('Construction histories differ', refused['error'])
        self.assertEqual(len(pcb.get('/api/ledger/' + self.lid)[1]['items']), 1, 'nothing merged')
        # The other way round the same plain reason is shown (it was "That request wasn't valid.").
        code, refused = self.merge(self.pc, self.save_backup(pcb, 'pc-b'))
        self.assertEqual(code, 400, refused)
        self.assertIn('Construction histories differ', refused['error'])
        self.assertEqual(len(self.pc.get('/api/ledger/' + self.lid)[1]['items']), 3, 'nothing merged')


class GoBackDataFormat(unittest.TestCase):
    """R5: Go Back never offers an app that cannot open this computer's data format."""
    def setUp(self):
        self.pc = Env('go-back-format')
        self.addCleanup(self.pc.close)
        self.install = self.pc.home / 'install'
        (self.install / 'previous').mkdir(parents=True)
        (self.install / 'previous' / 'KharchaBook.exe').write_bytes(b'')
        self.pc.app.INSTALL_DIR = self.install

    def previous(self, version):
        (self.install / 'previous' / 'version.txt').write_text(version)
        return self.pc.get('/api/updates')[1]

    def test_previous_version_that_reads_an_older_data_format_is_refused(self):
        store = self.pc.app.store
        self.assertIn(store.SCHEMA_VERSION, store.FIRST_APP_FOR_DATA, 'record the first app version for a new data format')
        first = store.FIRST_APP_FOR_DATA[store.SCHEMA_VERSION]
        self.assertEqual(first, '2.8.2')
        for version in ('2.8.0', '2.8.1', '2.7.29', 'previous version'):
            state = self.previous(version)
            self.assertTrue(state['rollback_incompatible'], version)
            self.assertFalse(state['can_rollback'], version)
            code, result, _ = self.pc.post('/api/rollback')
            self.assertEqual(code, 400, result)
            self.assertIn(f'data format {store.SCHEMA_VERSION}', result['error'])
            self.assertIn(first, result['error'])
        state = self.previous('2.8.2')
        self.assertFalse(state['rollback_incompatible'])

    def test_newer_data_format_backup_is_refused_with_plain_words_and_current_one_restores(self):
        app = self.pc.app
        self.pc.post('/api/ledgers', {'name': 'Plot', 'type': 'plot'})
        code, saved, _ = self.pc.post('/api/backup/save', {'folder': str(self.pc.home / 'b')})
        self.assertEqual(code, 200, saved)
        code, inspected, _ = self.pc.upload('/api/restore/inspect', saved['path'])
        self.assertEqual(code, 200, inspected)
        self.assertEqual(self.pc.post('/api/restore/apply', {'token': inspected['token'], 'mode': 'replace'})[0], 200)
        newer = self.pc.home / 'newer.sqlite3'
        with app.store.connect(app.DB) as c:
            c.execute('VACUUM INTO ?', (str(newer),))
        import sqlite3
        with closing(sqlite3.connect(newer)) as c:
            c.execute(f'PRAGMA user_version={app.store.SCHEMA_VERSION + 1}')
            c.commit()
        code, refused, _ = self.pc.upload('/api/restore/inspect', newer)
        self.assertEqual(code, 400, refused)
        self.assertIn('newer Diwan-e-Hisaab', refused['error'])
        self.assertIn(f'data format {app.store.SCHEMA_VERSION + 1}', refused['error'])


if __name__ == '__main__':
    unittest.main()
