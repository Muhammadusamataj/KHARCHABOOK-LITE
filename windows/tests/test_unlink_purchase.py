"""Remove from stock: a wrong Plot purchase can be taken out of Construction Stock and then deleted,
only while nothing it brought in has been used. Ordinary Windows API, disposable data."""
import unittest
from uuid import uuid4

from test_backend import Env


class UnlinkPurchase(unittest.TestCase):
    def setUp(self):
        self.pc = Env('unlink-purchase')
        self.addCleanup(self.pc.close)
        status, plot, _ = self.pc.post('/api/ledgers', {'name': 'Test Plot', 'type': 'plot'})
        self.assertEqual(status, 201)
        self.lid = plot['id']
        self.route = '/api/construction-stock?ledger=' + self.lid
        self.preview_route = '/api/construction-stock/preview?ledger=' + self.lid

    def expense(self, description, amount, date='2026-11-02', voucher='V2'):
        status, result, _ = self.pc.post('/api/expenses', {
            'ledger_id': self.lid, 'date': date, 'voucher': voucher, 'description': description, 'amount': amount})
        self.assertEqual(status, 200, result)
        return result['id']

    def record(self, kind, status=200, **data):
        code, result, _ = self.pc.post(self.route, {'operation': uuid4().hex, 'kind': kind, 'date': '2026-11-30', **data})
        self.assertEqual(code, status, result)
        return result

    def bricks(self, eid, quantity):
        self.record('order', expense_id=eid, item='Bricks', unit='brick', quantity=quantity, received=quantity)

    def remove(self, eid, status=200, note='Entered twice'):
        body = {'kind': 'unlink_purchase', 'expense_id': eid, 'date': '2026-12-08', 'note': note}
        code, preview, _ = self.pc.post(self.preview_route, body)
        if code != 200:
            self.assertEqual(code, status, preview)
            return preview
        code, result, _ = self.pc.post(self.route, {**body, 'operation': uuid4().hex, 'confirmed_removal': preview['confirmation']})
        self.assertEqual(code, status, result)
        return preview

    def stock(self):
        return {r['item']: r['available'] for r in self.pc.get(self.route)[1]['stock']}

    def test_wrong_purchase_is_removed_from_stock_then_deleted(self):
        wrong, kept = self.expense('BRICKS', 200700), self.expense('Bricks 7000 3 trucks', 483000, '2026-11-19', 'v9')
        self.bricks(wrong, 9000)
        self.bricks(kept, 21000)
        self.assertEqual(self.stock(), {'Bricks': '30000'})

        body = {'kind': 'unlink_purchase', 'expense_id': wrong, 'date': '2026-12-08', 'note': 'Entered twice'}
        preview = self.pc.post(self.preview_route, body)[1]
        self.assertEqual([(r['quantity'], r['item']) for r in preview['receipts']], [('9000', 'Bricks')])
        self.assertEqual(preview['stock_after'], [{'item': 'Bricks', 'unit': 'brick', 'specification': '', 'available': '21000'}])
        self.assertEqual(self.stock(), {'Bricks': '30000'}, 'a preview changes nothing')
        unconfirmed = self.pc.post(self.route, {**body, 'operation': uuid4().hex, 'confirmed_removal': 'x'})
        self.assertEqual(unconfirmed[0], 400)
        self.pc.post(self.route, {**body, 'operation': uuid4().hex, 'confirmed_removal': preview['confirmation']})

        self.assertEqual(self.stock(), {'Bricks': '21000'})
        orders = self.pc.get(self.route)[1]['orders']
        self.assertEqual([o['expense_id'] for o in orders], [kept])
        self.assertEqual(self.pc.delete('/api/expense/' + wrong)[0], 200)
        self.assertEqual(self.pc.delete('/api/expense/' + kept)[0], 200, 'an entry is never blocked by its stock link')
        with self.pc.app.connection() as c:
            row = c.execute("SELECT after FROM history WHERE action='construction.unlink_purchase'").fetchone()
        self.assertIn('Entered twice', row[0])
        self.assertIn(wrong, row[0])

    def test_refused_once_any_of_it_is_used(self):
        eid = self.expense('BRICKS', 200700)
        self.bricks(eid, 9000)
        issue = {'date': '2026-12-01', 'item': 'Bricks', 'unit': 'brick', 'quantity': 500,
                 'stage': 'Foundation', 'substage': 'Plinth Brick Work'}
        parts = self.pc.post(self.preview_route, {'kind': 'issue', **issue})[1]['parts']
        self.record('issue', **{**issue, 'confirmed_parts': parts})
        refused = self.remove(eid, status=400)
        self.assertIn('already used', refused['error'])
        self.assertIn('Plinth Brick Work', refused['error'])
        self.assertEqual(self.stock(), {'Bricks': '8500'})

    def test_stage_cost_line_is_removed_too(self):
        eid = self.expense('Cement 350 bags', 483000, '2026-11-30', 'v11')
        self.record('direct', expense_id=eid, item='Cement', unit='bag', quantity=350, stage='Foundation', substage='Raft')
        report = self.pc.get(self.route)[1]['report']
        self.assertEqual(report[0]['known_cost'], 483000)
        preview = self.remove(eid)
        self.assertEqual(len(preview['work']), 1)
        self.assertEqual(self.pc.get(self.route)[1]['report'], [])
        self.assertEqual(self.pc.delete('/api/expense/' + eid)[0], 200)

    def test_needs_a_linked_entry_and_a_reason(self):
        loose = self.expense('Stationery', 1260)
        self.assertIn('not in Construction Stock', self.remove(loose, status=400)['error'])
        eid = self.expense('BRICKS', 200700)
        self.bricks(eid, 9000)
        self.assertIn('reason', self.remove(eid, status=400, note='')['error'])
        self.assertEqual(self.stock(), {'Bricks': '9000'})

    def test_purchase_from_the_expense_form_is_removed_and_deleted(self):
        body = {'ledger_id': self.lid, 'date': '2026-11-02', 'description': 'Binding wire', 'amount': 1000,
                'category': 'Material', 'qty': 10, 'unit': 'kg',
                'construction': {'operation': uuid4().hex, 'kind': 'direct', 'stage': 'Foundation',
                                 'substage': 'Raft', 'item': 'Binding Wire', 'unit': 'kg', 'quantity': 10}}
        status, result, _ = self.pc.post('/api/expenses', body)
        self.assertEqual(status, 200, result)
        eid = result['id']
        self.remove(eid)
        self.assertEqual(self.pc.delete('/api/expense/' + eid)[0], 200,
                         'the save replay record must not keep the entry alive')
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1]['items'], [])
        status, again, _ = self.pc.post('/api/expenses', body)
        self.assertEqual(status, 400, 'the same operation is refused, never saved twice')

    def test_editing_a_stock_linked_entry_is_allowed_and_unused_stock_detaches(self):
        eid = self.expense('BRICKS', 200700)
        self.bricks(eid, 9000)
        row = next(x for x in self.pc.get('/api/ledger/' + self.lid)[1]['items'] if x['id'] == eid)
        body = {k: row.get(k) for k in ('ledger_id', 'date', 'voucher', 'description', 'category',
                                       'subcategory', 'qty', 'unit', 'rate', 'amount', 'direction')}
        body['amount'] = 201000
        status, result, _ = self.pc.put('/api/expense/' + eid, body)
        self.assertEqual(status, 200, result)
        self.assertEqual(self.stock(), {}, 'the unused booking was removed instead of blocking the entry')
        self.assertEqual(next(x for x in self.pc.get('/api/ledger/' + self.lid)[1]['items']
                              if x['id'] == eid)['amount'], 201000)

    def test_deleting_a_used_stock_linked_entry_keeps_the_stock_history(self):
        eid = self.expense('BRICKS', 200700)
        self.bricks(eid, 9000)
        issue = {'date': '2026-12-01', 'item': 'Bricks', 'unit': 'brick', 'quantity': 500,
                 'stage': 'Foundation', 'substage': 'Plinth Brick Work'}
        parts = self.pc.post(self.preview_route, {'kind': 'issue', **issue})[1]['parts']
        self.record('issue', **{**issue, 'confirmed_parts': parts})
        status, result, _ = self.pc.delete('/api/expense/' + eid)
        self.assertEqual(status, 200, result)
        with self.pc.app.connection() as c:
            self.assertEqual([r[0] for r in c.execute('SELECT expense_id FROM construction_orders')], [None],
                             'stock keeps its record; only the entry link goes')
        self.assertEqual(self.stock(), {'Bricks': '8500'})


if __name__ == '__main__':
    unittest.main()
