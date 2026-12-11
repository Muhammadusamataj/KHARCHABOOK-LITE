"""2.9.2 payment status after saving: a Paid entry becomes Unpaid (udhaar) or Part payment in one step, never
counted twice; the rest of a part payment can be paid. Disposable data only."""
import sys, unittest
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env   # noqa: E402


class PaymentStatus(unittest.TestCase):
    def setUp(self):
        self.e = Env('pay-status'); self.addCleanup(self.e.close)
        self.lid = self.e.post('/api/ledgers', {'name': 'Zq Plot 6', 'type': 'plot', 'opening': 0})[1]['id']

    def entry(self, amount=100000, supplier='Zq Traders'):
        st, r, _ = self.e.post('/api/expenses', {'ledger_id': self.lid, 'date': '2026-12-01', 'voucher': 'V7', 'description': 'Zq cement',
                                                'amount': amount, 'category': 'Material', 'supplier': {'name': supplier}})
        self.assertEqual(st, 200, r); return r['id']

    def total(self):
        return self.e.get('/api/ledger/' + self.lid)[1]['total']

    def bills(self):
        return self.e.get('/api/payables?ledger=' + self.lid)[1]['items']

    def convert(self, eid, **kw):
        return self.e.post('/api/payables/convert-paid?ledger=' + self.lid, {'op_id': uuid4().hex, 'expense_id': eid, **kw})

    def test_paid_to_unpaid_moves_the_amount_to_a_supplier_bill(self):
        eid = self.entry(); self.assertEqual(self.total(), 100000)
        st, r, _ = self.convert(eid, mode='unpaid'); self.assertEqual(st, 200, r)
        self.assertEqual(self.total(), 0, 'not paid: no longer register spending')
        b = self.bills()[0]
        self.assertEqual((b['party'], b['amount'], b['outstanding'], b['status']), ('Zq Traders', 100000, 100000, 'unpaid'))
        st, deleted, _ = self.e.get('/api/deleted')
        self.assertTrue(any(d.get('entity_id') == eid for d in deleted['items']), 'the entry waits in Recently Deleted')

    def test_paid_to_part_payment_keeps_what_was_paid_and_owes_the_rest(self):
        eid = self.entry()
        st, r, _ = self.convert(eid, mode='partial', paid_now=40000); self.assertEqual(st, 200, r)
        self.assertEqual(self.total(), 40000)
        b = self.bills()[0]
        self.assertEqual((b['amount'], b['paid'], b['outstanding'], b['status']), (100000, 40000, 60000, 'partial'))
        # the rest, as the form's "Pay the rest now" sends it
        st, r, _ = self.e.post('/api/payables/settle?ledger=' + self.lid, {'op_id': uuid4().hex, 'bill_id': b['id'], 'review_duplicates': False,
            'expense': {'date': '2026-12-05', 'voucher': 'P-V7', 'description': 'Zq cement — payment', 'amount': 60000, 'category': 'Material'}})
        self.assertEqual(st, 200, r)
        self.assertEqual(self.total(), 100000)
        self.assertEqual(self.bills()[0]['status'], 'paid')

    def test_refusals(self):
        eid = self.entry(supplier='')
        self.assertEqual(self.convert(eid, mode='unpaid')[0], 400, 'a supplier name is needed')
        self.assertEqual(self.convert(eid, mode='partial', party='Zq', paid_now=100000)[0], 400, 'part must be less than the bill')
        self.assertEqual(self.convert(eid, mode='other', party='Zq')[0], 400)
        st, r, _ = self.convert(eid, mode='partial', party='Zq', paid_now=1)
        self.assertEqual(st, 200, r)
        self.assertEqual(self.convert(eid, mode='unpaid', party='Zq')[0], 400, 'already pays a bill')
        self.assertEqual(self.total(), 1)


if __name__ == '__main__':
    unittest.main()
