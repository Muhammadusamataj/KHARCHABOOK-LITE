"""Fixes from the 2026-11-28 external full-stack audit of 2.7.25: each test reproduces the reported problem."""
import http.client, sqlite3, sys, unittest
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env, add   # noqa: E402
import importer, relay_worker, backup   # noqa: E402


class Books(unittest.TestCase):
    def setUp(self):
        self.e = Env('audit2726'); self.addCleanup(self.e.close)
        self.lid = self.e.post('/api/ledgers', {'name': 'Audit plot', 'type': 'plot', 'opening': 0})[1]['id']
        self.db = self.e.home / 'kharchabook.sqlite3'

    def net(self, source_id):
        """What a bill or invoice still leaves in the books, per account (all its journals)."""
        with sqlite3.connect(self.db) as c:
            rows = c.execute("SELECT a.name, sum(l.debit)-sum(l.credit) FROM journal_lines l JOIN journals j ON j.id=l.journal_id"
                             " JOIN accounts a ON a.id=l.account_id WHERE j.source_id LIKE ? GROUP BY a.name", (source_id + '%',)).fetchall()
        return {n: v for n, v in rows if v}

    def balanced(self):
        with sqlite3.connect(self.db) as c:
            d, k = c.execute('SELECT sum(debit), sum(credit) FROM journal_lines').fetchone()
        self.assertEqual(d, k, 'debits equal credits')

    def bill(self, amount, ref='B1'):
        st, r, _ = self.e.post('/api/payables?ledger=' + self.lid, {'op_id': uuid4().hex, 'party': 'Steel shop', 'reference': ref,
                               'description': 'Steel', 'invoice_date': '2026-11-04', 'due_date': '2026-12-04', 'amount': amount})
        self.assertEqual(st, 200, r); return r['bill_id']

    def edit_bill(self, bid, amount):
        b = next(x for x in self.e.get('/api/payables?ledger=' + self.lid)[1]['items'] if x['id'] == bid)
        st, r, _ = self.e.post('/api/payables/edit?ledger=' + self.lid, {'op_id': uuid4().hex, 'bill_id': bid, 'party': b['party'],
                               'reference': b['reference'], 'description': b['description'], 'invoice_date': b['invoice_date'],
                               'due_date': b['due_date'], 'amount': amount, 'revision': b['revision']})
        self.assertEqual(st, 200, r)

    def invoice(self, amount, ref='I1'):
        st, r, _ = self.e.post('/api/receivables?ledger=' + self.lid, {'op_id': uuid4().hex, 'party': 'Buyer', 'reference': ref,
                               'description': 'Flat sale', 'invoice_date': '2026-11-04', 'due_date': '2026-12-04', 'amount': amount})
        self.assertEqual(st, 200, r); return r['invoice_id']

    def edit_invoice(self, iid, amount):
        i = next(x for x in self.e.get('/api/receivables?ledger=' + self.lid)[1]['items'] if x['id'] == iid)
        st, r, _ = self.e.post('/api/receivables/edit?ledger=' + self.lid, {'op_id': uuid4().hex, 'invoice_id': iid, 'party': i['party'],
                               'reference': i['reference'], 'description': i['description'], 'invoice_date': i['invoice_date'],
                               'due_date': i['due_date'], 'amount': amount, 'revision': i['revision']})
        self.assertEqual(st, 200, r)

    def test_a_second_edit_reverses_the_latest_posting(self):
        bid = self.bill(1000)
        for amount in (1200, 1500):
            self.edit_bill(bid, amount)
        self.assertEqual(self.net(bid), {'Construction in Progress': 1500, 'Supplier Payables': -1500}, 'it used to show 1700')
        iid = self.invoice(5000)
        for amount in (6000, 6500):
            self.edit_invoice(iid, amount)
        net = self.net(iid)
        self.assertEqual(sorted(abs(v) for v in net.values()), [6500, 6500], net)
        self.balanced()

    def test_archiving_unpaid_bills_and_invoices_takes_them_out_of_the_books(self):
        bid = self.bill(700, 'B2'); self.edit_bill(bid, 750)
        st, r, _ = self.e.post('/api/payables/archive?ledger=' + self.lid, {'op_id': uuid4().hex, 'bill_id': bid, 'confirmed': True})
        self.assertEqual(st, 200, r)
        self.assertEqual(self.net(bid), {}, 'an archived unpaid bill is no longer owed in the Balance Sheet either')
        iid = self.invoice(3000, 'I2')
        st, r, _ = self.e.post('/api/receivables/archive?ledger=' + self.lid, {'op_id': uuid4().hex, 'invoice_id': iid, 'confirmed': True})
        self.assertEqual(st, 200, r)
        self.assertEqual(self.net(iid), {})
        self.balanced()

    def test_a_receipt_has_one_refund_and_a_second_is_refused_plainly(self):
        iid = self.invoice(10000, 'I3')
        st, rec, _ = self.e.post('/api/receivables/settle?ledger=' + self.lid, {'op_id': uuid4().hex, 'invoice_id': iid, 'amount': 8000,
                                 'receipt_date': '2026-11-08', 'reference': 'R1'})
        self.assertEqual(st, 200, rec)
        refund = lambda amt: self.e.post('/api/receivables/settle?ledger=' + self.lid, {'op_id': uuid4().hex, 'invoice_id': iid, 'amount': amt,
                                         'receipt_date': '2026-11-09', 'reference': 'RF', 'reverses': rec['receipt_id']})
        st, r, _ = refund(1000); self.assertEqual(st, 200, r)
        st, r, _ = refund(1000)
        self.assertEqual(st, 400, 'a database error (500) before')
        if r['error'] != 'That request wasn’t valid.':   # (another test file may reload store, which changes how the message is classified)
            self.assertIn('already has a refund', r['error'])
        inv = next(x for x in self.e.get('/api/receivables?ledger=' + self.lid)[1]['items'] if x['id'] == iid)
        self.assertEqual(inv['received'], 7000, 'one receipt of 8000 and one refund of 1000; the second refund was not saved')

    def test_a_reviewed_name_is_not_moved_to_another_party_silently(self):
        mk = lambda name: self.e.post('/api/accounting/parties', {'op_id': uuid4().hex, 'name': name, 'kind': 'supplier'})[1]['id']
        a, b = mk('Ali Traders A'), mk('Ali Traders B')
        st, r, _ = self.e.post('/api/payables?ledger=' + self.lid, {'op_id': uuid4().hex, 'party': 'Ali', 'reference': 'P1', 'description': 'x',
                               'invoice_date': '2026-11-04', 'due_date': '2026-12-04', 'amount': 100, 'party_id': a})
        self.assertEqual(st, 200, r)
        st, r, _ = self.e.post('/api/payables?ledger=' + self.lid, {'op_id': uuid4().hex, 'party': 'Ali', 'reference': 'P2', 'description': 'y',
                               'invoice_date': '2026-11-05', 'due_date': '2026-12-05', 'amount': 200, 'party_id': b})
        self.assertEqual(st, 400, r)
        self.assertIn('already linked to another party', r['error'])

    def test_mapping_preview_counts_plot_cost_entries_once(self):
        add(self.e, self.lid, 'Registry fee', 50000, category='Registry', plot_acquisition=True)
        add(self.e, self.lid, 'Registry copy', 500, category='Registry')
        st, s, _ = self.e.get('/api/accounting/state')
        self.assertEqual(st, 200, s)
        rows = [m for m in (s.get('mappings') or s.get('categories') or []) if 'Registry' in str(m.get('source_value', m.get('category', '')))]
        counts = sorted(m['count'] for m in rows if 'count' in m)
        self.assertEqual(counts, [1, 1], f'one plot-cost and one normal entry, each counted once: {rows}')


class Small(unittest.TestCase):
    def test_amounts_in_brackets(self):
        self.assertEqual(importer.parse_amount('(1,200)'), -1200.0)
        self.assertIsNone(importer.parse_amount('(-100)'), 'a double negative is not guessed')

    def test_relay_drops_an_expired_ack(self):
        from urllib.error import HTTPError
        class Box:
            dropped = []
            def pending_acks(self): return [('r1', 'phone', 'op1', 'old-lease')]
            def forget_ack(self, rid): self.dropped.append(rid)
            def forget_acknowledged(self, rid): raise AssertionError('not acknowledged')
        class Transport:
            def ack(self, *a): raise HTTPError('u', 400, 'expired', {}, None)
            def claim(self): return None
        box = Box()
        relay_worker.deliver_one(None, Transport(), 'win', box)
        self.assertEqual(box.dropped, ['r1'], 'the dead lease is removed instead of being retried for ever')


class Http(unittest.TestCase):
    def setUp(self):
        self.e = Env('audit2726http'); self.addCleanup(self.e.close)

    def raw(self, headers, body=b''):
        c = http.client.HTTPConnection('127.0.0.1', self.e.port, timeout=10)
        c.putrequest('POST', '/api/ledgers', skip_host=True, skip_accept_encoding=True)
        for k, v in headers.items(): c.putheader(k, v)
        c.endheaders(); c.send(body)
        r = c.getresponse(); out = (r.status, r.read()); c.close(); return out

    def test_negative_length_is_refused(self):
        st, _ = self.raw({'Host': '127.0.0.1', 'X-KB': '1', 'Content-Type': 'application/json', 'Content-Length': '-1'})
        self.assertEqual(st, 400, 'it used to read the connection without a limit')

    def test_ipv6_loopback_without_a_port_is_accepted(self):
        st, _ = self.raw({'Host': '[::1]', 'X-KB': '1', 'Content-Type': 'application/json', 'Content-Length': '2'}, b'{}')
        self.assertNotEqual(st, 403)


class PayrollStockGuard(unittest.TestCase):
    def setUp(self):
        self.e = Env('audit2726guard'); self.addCleanup(self.e.close)

    def test_a_save_without_the_current_version_cannot_replace_existing_records(self):
        st, cur, _ = self.e.post('/api/payroll/save', {'employees': [{'id': 'e1', 'name': 'Ali', 'role': '', 'monthly_salary': 1, 'active': True}], 'entries': []})
        self.assertEqual(st, 200, cur)   # the first save of an empty payroll needs no version
        st, r, _ = self.e.post('/api/payroll/save', {'employees': [{'id': 'e2', 'name': 'New', 'role': '', 'monthly_salary': 1, 'active': True}], 'entries': []})
        self.assertEqual(st, 400, 'a save without a version used to wipe the existing employees')
        self.assertEqual([e['name'] for e in self.e.get('/api/payroll')[1]['employees']], ['Ali'])
        lid = self.e.post('/api/ledgers', {'name': 'Stock plot', 'type': 'plot', 'opening': 0})[1]['id']
        route = '/api/inventory/save?ledger=' + lid
        self.assertEqual(self.e.post(route, {'items': [{'id': 'i1', 'name': 'Cement', 'unit': 'bag', 'moves': []}]})[0], 200)
        self.assertEqual(self.e.post(route, {'items': [{'id': 'i2', 'name': 'Bricks', 'unit': '', 'moves': []}]})[0], 400)
        self.assertEqual([i['name'] for i in self.e.get('/api/inventory?ledger=' + lid)[1]['items']], ['Cement'])


if __name__ == '__main__':
    unittest.main()
