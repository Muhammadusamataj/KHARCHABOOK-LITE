"""Feature 5: customer estimates/quotations converted to invoices.

Estimates are non-posting drafts stored in app_meta (schema 12 unchanged): no
revenue, receivable, journal or cash is recorded until an estimate is explicitly
converted to a real customer invoice. Conversion uses the existing invoice flow.
Nothing is posted or converted silently.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add
import store, recurring  # ensure environment consistent
import estimates


class EstimateConversion(unittest.TestCase):
    def setUp(self):
        self.pc = Env('estimates')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {'name': 'Synthetic estimates', 'type': 'plot', 'opening': 0})[1]['id']
        self.base = '/api/receivables/estimates?ledger=' + self.lid
        self.inv_route = '/api/receivables?ledger=' + self.lid

    def ledger(self):
        return self.pc.get('/api/ledger/' + self.lid)[1]

    def create(self, **extra):
        payload = {'op_id': uuid4().hex, 'party': 'Synthetic customer', 'reference': 'EST-001',
                   'description': 'Quote', 'estimate_date': '2026-11-01', 'valid_until': '2026-11-30',
                   'amount': 10000}
        payload.update(extra)
        status, result, _ = self.pc.post(self.base, payload)
        self.assertEqual(status, 200, result)
        return result

    def state(self):
        status, result, _ = self.pc.get(self.base)
        self.assertEqual(status, 200, result)
        return result

    def test_estimate_is_non_posting_until_explicit_convert(self):
        before = self.ledger()
        self.create()
        st = self.state()
        self.assertEqual(len(st['items']), 1)
        est = st['items'][0]
        self.assertEqual(est['status'], 'draft')
        self.assertIsNone(est.get('converted_invoice_id'))
        # no invoice, no revenue, no ledger impact
        inv = self.pc.get(self.inv_route)[1]
        self.assertEqual(inv['items'], [])
        self.assertEqual(self.ledger()['expenses'], before['expenses'])
        self.assertEqual(self.ledger()['total'], before['total'])
        with store.connect(self.pc.home / 'kharchabook.sqlite3') as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM journals WHERE source_kind='invoice'").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM journal_lines").fetchone()[0], 0)

        # explicit convert
        status, result, _ = self.pc.post('/api/receivables/estimates/convert?ledger=' + self.lid,
                                         {'estimate_id': est['id'], 'invoice_date': '2026-11-05'})
        self.assertEqual(status, 200, result)
        self.assertTrue(result.get('invoice_id'))

        st = self.state()['items'][0]
        self.assertEqual(st['status'], 'converted')
        self.assertEqual(st['converted_invoice_id'], result['invoice_id'])
        inv = self.pc.get(self.inv_route)[1]
        self.assertEqual(len(inv['items']), 1)
        self.assertEqual(inv['items'][0]['amount'], 10000)
        self.assertEqual(inv['items'][0]['invoice_date'], '2026-11-05')
        self.assertEqual(inv['items'][0]['status'], 'unpaid')
        self.assertEqual(self.ledger()['expenses'], before['expenses'])
        self.assertEqual(self.ledger()['total'], before['total'])
        with store.connect(self.pc.home / 'kharchabook.sqlite3') as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM journals WHERE source_kind='invoice'").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM receivable_invoices").fetchone()[0], 1)

    def test_convert_is_idempotent_and_archived_cannot_convert(self):
        self.create()
        est = self.state()['items'][0]
        r1 = self.pc.post('/api/receivables/estimates/convert?ledger=' + self.lid,
                          {'estimate_id': est['id'], 'invoice_date': '2026-11-05'})[1]
        r2 = self.pc.post('/api/receivables/estimates/convert?ledger=' + self.lid,
                          {'estimate_id': est['id'], 'invoice_date': '2026-11-05'})[1]
        self.assertEqual(r1['invoice_id'], r2['invoice_id'])
        self.assertTrue(r2.get('already_converted'))
        inv = self.pc.get(self.inv_route)[1]
        self.assertEqual(len(inv['items']), 1)

        # archived draft cannot convert
        self.create(reference='EST-002')
        est2 = [e for e in self.state()['items'] if e['reference'] == 'EST-002'][0]
        status, _, _ = self.pc.post('/api/receivables/estimates/archive?ledger=' + self.lid,
                                    {'estimate_id': est2['id'], 'confirmed': True})
        self.assertEqual(status, 200)
        status, _, _ = self.pc.post('/api/receivables/estimates/convert?ledger=' + self.lid,
                                    {'estimate_id': est2['id']})
        self.assertEqual(status, 400)
        est2_after = [e for e in self.state()['items'] if e['reference'] == 'EST-002'][0]
        self.assertEqual(est2_after['status'], 'archived')
        self.assertIsNone(est2_after.get('converted_invoice_id'))
        self.assertEqual(len(self.pc.get(self.inv_route)[1]['items']), 1)

    def test_stale_estimate_edit_is_refused(self):
        self.create(description='First')
        est = self.state()['items'][0]
        body = {'estimate_id': est['id'], 'party': 'Synthetic customer', 'reference': 'EST-001',
                'description': 'First edit', 'estimate_date': '2026-11-02', 'amount': 12000}
        status, _, _ = self.pc.post('/api/receivables/estimates/edit?ledger=' + self.lid,
                                    {**body, 'revision': est['revision']})
        self.assertEqual(status, 200)
        status, result, _ = self.pc.post('/api/receivables/estimates/edit?ledger=' + self.lid,
                                         {**body, 'revision': est['revision']})
        self.assertEqual(status, 400, result)
        self.assertIn('changed', result['error'])
        self.assertEqual(self.state()['items'][0]['description'], 'First edit', 'the newer edit is not overwritten')

    def test_edit_archive_and_converted_immutable(self):
        self.create(description='Draft quote')
        est = self.state()['items'][0]
        status, _, _ = self.pc.post('/api/receivables/estimates/edit?ledger=' + self.lid,
                                    {'estimate_id': est['id'], 'revision': est['revision'],
                                     'party': 'Synthetic customer',
                                     'reference': 'EST-001', 'description': 'Updated quote',
                                     'estimate_date': '2026-11-02', 'amount': 12000})
        self.assertEqual(status, 200)
        est = self.state()['items'][0]
        self.assertEqual(est['description'], 'Updated quote')
        self.assertEqual(est['amount'], 12000)
        # archive
        status, _, _ = self.pc.post('/api/receivables/estimates/archive?ledger=' + self.lid,
                                    {'estimate_id': est['id'], 'confirmed': True})
        self.assertEqual(status, 200)
        self.assertEqual(self.state()['items'][0]['status'], 'archived')
        # cannot edit archived
        status, _, _ = self.pc.post('/api/receivables/estimates/edit?ledger=' + self.lid,
                                    {'estimate_id': est['id'], 'party': 'Synthetic customer',
                                     'reference': 'EST-001', 'description': 'Nope',
                                     'estimate_date': '2026-11-02', 'amount': 12000})
        self.assertEqual(status, 400)

        # converted cannot edit
        self.create(reference='EST-003')
        est3 = [e for e in self.state()['items'] if e['reference'] == 'EST-003'][0]
        self.pc.post('/api/receivables/estimates/convert?ledger=' + self.lid, {'estimate_id': est3['id']})
        status, _, _ = self.pc.post('/api/receivables/estimates/edit?ledger=' + self.lid,
                                    {'estimate_id': est3['id'], 'party': 'Synthetic customer',
                                     'reference': 'EST-003', 'description': 'Nope',
                                     'estimate_date': '2026-11-01', 'amount': 10000})
        self.assertEqual(status, 400)


if __name__ == '__main__':
    unittest.main()
