"""Owner-facing unpaid / part-paid purchase flow.

It must compose the existing payable engine only: an explicitly unpaid purchase
creates a bill (not a register expense), a part payment creates exactly one
register entry as payment evidence, and the simple summary reconciles both
without double counting or inventing a liability from ordinary entries.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class SimpleUnpaidPartial(unittest.TestCase):
    def setUp(self):
        self.pc = Env('simple-unpaid-partial')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {'name': 'Synthetic supplier register', 'type': 'general'})[1]['id']
        self.route = '/api/payables?ledger=' + self.lid
        self.settle_route = '/api/payables/settle?ledger=' + self.lid
        options = self.get('/api/accounting/paid-from')['options']
        self.cash = next(o['id'] for o in options if o['name'] == 'Cash in Hand')

    def get(self, route):
        code, result, _ = self.pc.get(route)
        self.assertEqual(code, 200, result)
        return result

    def post(self, route, data):
        code, result, _ = self.pc.post(route, data)
        self.assertEqual(code, 200, result)
        return result

    def rows(self, table):
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            return [dict(row) for row in c.execute('SELECT * FROM ' + table + ' ORDER BY id')]

    def bills(self):
        return self.get(self.route)['items']

    def bill(self, amount=30000, reference='INV-7'):
        payload = {'op_id': uuid4().hex, 'party': 'Synthetic Supplier', 'reference': reference,
                   'description': 'Steel purchase', 'invoice_date': '2026-11-20', 'amount': amount}
        result = self.post(self.route, payload)
        self.assertEqual(self.post(self.route, payload)['bill_id'], result['bill_id'])
        return result['bill_id'], payload

    def payment(self, bill, amount, op_id=None, account=None, suffix='1'):
        payload = {'op_id': op_id or uuid4().hex, 'bill_id': bill,
                   'expense': {'date': '2026-11-21', 'description': 'Steel payment ' + suffix,
                               'voucher': 'P' + suffix, 'amount': amount, 'category': 'Material',
                               'supplier': {'name': 'Synthetic Supplier'}}}
        if account is not None:
            payload['payment_account_id'] = account
        return self.post(self.settle_route, payload)

    def test_unpaid_purchase_creates_a_bill_without_touching_ordinary_entries(self):
        add(self.pc, self.lid, 'Already entered in the register', 1000, category='Material')
        before = self.rows('expenses')
        bill, _ = self.bill(50000)
        row = next(b for b in self.bills() if b['id'] == bill)
        self.assertEqual((row['status'], row['paid'], row['outstanding']), ('unpaid', 0, 50000))
        self.assertEqual(self.rows('expenses'), before, 'an unpaid purchase never becomes a register expense')
        journals = [j for j in self.rows('journals') if j['source_kind'] == 'bill' and j['source_id'] == bill]
        self.assertEqual(len(journals), 1)
        s = self.get('/api/accounting/summary')
        self.assertTrue(s['reconciles'], s)
        self.assertEqual(s['register_total'], 1000)
        self.assertEqual(s['bill_payments_total'], 0)
        self.assertEqual(s['owed_to_suppliers'], 50000)
        self.assertEqual(s['open_bills'], 1)

    def test_partial_payment_posts_one_entry_once_and_tracks_the_remainder(self):
        ordinary = add(self.pc, self.lid, 'Already posted material', 2000, category='Material')
        bill, _ = self.bill(30000)
        op_id = uuid4().hex
        first = self.payment(bill, 10000, op_id, self.cash)
        self.assertEqual(self.payment(bill, 10000, op_id, self.cash), first, 'retry is idempotent')
        row = next(b for b in self.bills() if b['id'] == bill)
        self.assertEqual((row['status'], row['paid'], row['outstanding']), ('partial', 10000, 20000))
        entries = [e for e in self.rows('expenses') if e['id'] != ordinary]
        self.assertEqual(len(entries), 1, 'the payment is one register entry, not a second copy of the bill')
        self.assertEqual(entries[0]['amount'], 10000)
        self.assertEqual([j['source_kind'] for j in self.rows('journals')].count('settlement'), 1)
        s = self.get('/api/accounting/summary')
        self.assertTrue(s['reconciles'], s)
        self.assertEqual(s['register_total'], 12000)
        self.assertEqual(s['bill_payments_total'], 10000)
        self.assertEqual(s['owed_to_suppliers'], 20000)
        self.assertEqual(self.get('/api/accounting/ledger?account_id=' + self.cash)['closing'], -10000)

        self.payment(bill, 5000, account=self.cash, suffix='2')
        row = next(b for b in self.bills() if b['id'] == bill)
        self.assertEqual((row['status'], row['paid'], row['outstanding']), ('partial', 15000, 15000))
        over = {'op_id': uuid4().hex, 'bill_id': bill, 'payment_account_id': self.cash,
                'expense': {'date': '2026-11-22', 'description': 'Over payment',
                            'amount': 20000, 'category': 'Material'}}
        code, result, _ = self.pc.post(self.settle_route, over)
        self.assertNotEqual(code, 200, 'a payment above the outstanding amount is rejected')

    def test_linking_a_marked_unpaid_entry_as_a_payment_clears_the_marker(self):
        bill, _ = self.bill(1000)
        eid = add(self.pc, self.lid, 'Marked unpaid cement', 400, unpaid=True)
        self.post(self.settle_route, {'op_id': uuid4().hex, 'bill_id': bill, 'expense_id': eid})
        row = next(x for x in self.get('/api/ledger/' + self.lid)['items'] if x['id'] == eid)
        self.assertFalse(row.get('unpaid'), 'the bill tracks the rest, not the register marker')
        bill_row = next(b for b in self.bills() if b['id'] == bill)
        self.assertEqual((bill_row['status'], bill_row['paid'], bill_row['outstanding']), ('partial', 400, 600))

    def test_part_payment_conversion_clears_the_unpaid_marker(self):
        eid = add(self.pc, self.lid, 'Marked unpaid cement', 30000, unpaid=True)
        row = next(x for x in self.get('/api/ledger/' + self.lid)['items'] if x['id'] == eid)
        self.assertTrue(row['unpaid'])
        result = self.post('/api/payables/convert-paid?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'expense_id': eid, 'mode': 'partial',
            'paid_now': 10000, 'party': 'Synthetic Supplier'})
        row = next(x for x in self.get('/api/ledger/' + self.lid)['items'] if x['id'] == eid)
        self.assertFalse(row.get('unpaid'), 'the bill now tracks the remainder, not the register marker')
        bill = next(b for b in self.bills() if b['id'] == result['bill_id'])
        self.assertEqual((bill['status'], bill['paid'], bill['outstanding']), ('partial', 10000, 20000))

    def test_editing_a_bill_payment_unlinks_it_instead_of_refusing(self):
        bill, _ = self.bill(1000)
        eid = add(self.pc, self.lid, 'Steel payment', 400)
        self.post(self.settle_route, {'op_id': uuid4().hex, 'bill_id': bill, 'expense_id': eid})
        row = next(x for x in self.get('/api/ledger/' + self.lid)['items'] if x['id'] == eid)
        body = {k: row.get(k) for k in ('ledger_id', 'date', 'voucher', 'description', 'category',
                                       'subcategory', 'qty', 'unit', 'rate', 'amount', 'direction')}
        body['amount'] = 500
        code, result, _ = self.pc.put('/api/expense/' + eid, body)
        self.assertEqual(code, 200, result)
        bill_row = next(b for b in self.bills() if b['id'] == bill)
        self.assertEqual((bill_row['status'], bill_row['paid'], bill_row['outstanding']), ('unpaid', 0, 1000),
                         'the link was detached with its journal; the bill is owed again')

    def test_unknown_payment_source_is_marked_for_review_not_guessed(self):
        bill, _ = self.bill(10000)
        self.payment(bill, 4000)  # no account chosen: real-world fact is still unknown
        journal = next(j for j in self.rows('journals') if j['source_kind'] == 'settlement')
        self.assertEqual(journal['needs_review'], 1)
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            accounts = {r['id']: r['code'] for r in c.execute('SELECT id,code FROM accounts')}
        lines = [r for r in self.rows('journal_lines') if r['journal_id'] == journal['id']]
        self.assertTrue(any('9100' == accounts.get(r['account_id']) for r in lines),
                        'unknown source is shown, never invented as cash or bank')


if __name__ == '__main__':
    unittest.main()
