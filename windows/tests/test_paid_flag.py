"""Simple paid/unpaid marker on register entries.

The marker is visual only: the entry and its amount stay in the register either way,
and the register total is never changed by toggling it. It is how an entry that is
linked to construction stock (or to a supplier bill) can still be marked "Unpaid"
without turning it into a bill or touching the stock. Disposable data only.
"""
import unittest
from uuid import uuid4
from test_backend import Env, add


class PaidFlagTest(unittest.TestCase):
    def setUp(self):
        self.e = Env('paid-flag')
        self.addCleanup(self.e.close)
        self.lid = self.e.post('/api/ledgers', {'name': 'Test Ledger', 'type': 'general'})[1]['id']

    def total(self):
        return self.e.get('/api/ledger/' + self.lid)[1]['total']

    def row(self, eid):
        st, data, _ = self.e.get('/api/ledger/' + self.lid)
        self.assertEqual(st, 200)
        found = next((x for x in data['items'] if x['id'] == eid), None)
        self.assertIsNotNone(found, 'the entry is still in the register')
        return found

    def toggle(self, eid):
        st, r, _ = self.e.post('/api/expense/toggle-unpaid', {'expense_id': eid})
        self.assertEqual(st, 200, r)
        return r

    def test_new_entry_is_paid_by_default(self):
        eid = add(self.e, self.lid, 'Cement', 50000)
        self.assertFalse(self.row(eid).get('unpaid'), 'a new entry has no unpaid marker')

    def test_toggle_to_unpaid_keeps_entry_in_register(self):
        eid = add(self.e, self.lid, 'Steel', 80000)
        before_total = self.total()
        result = self.toggle(eid)
        self.assertTrue(result['unpaid'], 'now marked unpaid')
        self.assertEqual(self.total(), before_total, 'the register total never changes')
        row = self.row(eid)
        self.assertTrue(row['unpaid'])
        self.assertEqual(row['amount'], 80000, 'same entry, same amount')

    def test_toggle_back_to_paid(self):
        eid = add(self.e, self.lid, 'Sand', 15000)
        self.toggle(eid)
        result = self.toggle(eid)
        self.assertFalse(result['unpaid'])
        self.assertFalse(self.row(eid).get('unpaid'))

    def test_adjustment_cannot_be_marked_unpaid(self):
        eid = add(self.e, self.lid, 'Refund', 5000, direction='adjustment')
        st, r, _ = self.e.post('/api/expense/toggle-unpaid', {'expense_id': eid})
        self.assertEqual(st, 400, r)
        self.assertFalse(self.row(eid).get('unpaid'), 'an adjustment has no paid/unpaid marker')

    def test_toggle_unknown_entry_returns_400(self):
        st, r, _ = self.e.post('/api/expense/toggle-unpaid', {'expense_id': 'nonexistent' * 2})
        self.assertEqual(st, 400, r)

    def test_marker_recorded_in_change_history(self):
        eid = add(self.e, self.lid, 'Bricks', 20000)
        self.toggle(eid)
        st, hist, _ = self.e.get('/api/expense/' + eid + '/history')
        self.assertEqual(st, 200)
        updates = [ev for ev in hist['items'] if ev.get('action') == 'update']
        self.assertTrue(any('unpaid' in str(ev) or 'Marked unpaid' in str(ev) for ev in updates), 'toggle is in the history')

    def test_change_history_undo_restores_the_marker(self):
        eid = add(self.e, self.lid, 'Marble', 12000)
        self.toggle(eid)
        self.assertTrue(self.row(eid)['unpaid'])
        st, hist, _ = self.e.get('/api/expense/' + eid + '/history')
        change = next(ev for ev in hist['items'] if ev.get('action') == 'update')
        st, r, _ = self.e.post('/api/history/' + str(change['id']) + '/restore')
        self.assertEqual(st, 200, r)
        self.assertFalse(self.row(eid).get('unpaid'), 'Undo in Change history clears the marker')

    def test_bill_payment_cannot_be_marked_unpaid(self):
        st, bill, _ = self.e.post('/api/payables?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'party': 'Supplier', 'description': 'Steel bill',
            'invoice_date': '2026-11-20', 'amount': 10000})
        self.assertEqual(st, 200, bill)
        eid = add(self.e, self.lid, 'Steel payment', 4000)
        st, r, _ = self.e.post('/api/payables/settle?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'bill_id': bill['bill_id'], 'expense_id': eid})
        self.assertEqual(st, 200, r)
        st, r, _ = self.e.post('/api/expense/toggle-unpaid', {'expense_id': eid})
        self.assertEqual(st, 400, r)
        self.assertIn('supplier bill', r['error'])
        self.assertFalse(self.row(eid).get('unpaid'))

    def test_save_new_entry_as_unpaid(self):
        st, r, _ = self.e.post('/api/expenses', {
            'ledger_id': self.lid, 'date': '2026-12-13',
            'description': 'Unpaid cement', 'amount': 45000,
            'category': 'Material', 'unpaid': True})
        self.assertEqual(st, 200, r)
        row = self.row(r['id'])
        self.assertTrue(row['unpaid'])
        self.assertEqual(row['amount'], 45000)
        self.assertEqual(self.total(), 45000, 'still counted in the register total')

    def edit(self, eid, **kw):
        row = self.row(eid)
        body = {k: row.get(k) for k in ('ledger_id', 'date', 'voucher', 'description', 'category', 'subcategory', 'qty', 'unit', 'rate', 'amount', 'direction')}
        body.update(kw)
        return self.e.put('/api/expense/' + eid, body)

    def test_edit_entry_sets_and_clears_the_marker(self):
        eid = add(self.e, self.lid, 'Paint', 7000)
        st, r, _ = self.edit(eid, unpaid=True)
        self.assertEqual(st, 200, r)
        self.assertTrue(self.row(eid)['unpaid'])
        st, r, _ = self.edit(eid, unpaid=False)
        self.assertEqual(st, 200, r)
        self.assertFalse(self.row(eid).get('unpaid'))


if __name__ == '__main__':
    unittest.main()
