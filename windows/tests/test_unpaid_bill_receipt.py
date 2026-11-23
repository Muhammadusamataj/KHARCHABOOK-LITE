"""Focused tests: receipt saved on a FULLY UNPAID supplier bill.

Owner choice: "Pehli payment par auto-attach". While a bill is unpaid the receipt is
stored with owner `bill:<bill_id>` in the existing immutable attachment store — there is
NO fake expense, payment date, payment source or journal. The first real settlement
moves that receipt onto the payment entry in the same transaction. Delete / restore /
backup-merge preserve the bill-owned receipt. Disposable homes only.
"""
import hashlib, io, json, unittest, uuid, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
import sys
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from test_backend import Env, add
from test_v23 import jpeg


class UnpaidBillReceipt(unittest.TestCase):
    def setUp(self):
        self.envs = []

    def tearDown(self):
        for e in self.envs:
            try:
                e.close()
            except Exception:
                pass

    def env(self, name='unpaid-receipt'):
        e = Env(name)
        self.envs.append(e)
        return e

    def book(self, e, name='Synthetic unpaid register'):
        return e.post('/api/ledgers', {'name': name, 'type': 'general'})[1]['id']

    def bill(self, e, lid, amount=30000, op_id=None):
        payload = {'op_id': op_id or uuid.uuid4().hex, 'party': 'Synthetic Supplier',
                   'reference': 'INV-U-' + uuid.uuid4().hex[:6], 'description': 'Steel purchase',
                   'invoice_date': '2026-11-20', 'amount': amount}
        result = e.post('/api/payables?ledger=' + lid, payload)[1]
        return result['bill_id'], payload

    def upload(self, e, bill, data=None, name='unpaid.jpg'):
        data = data if data is not None else jpeg()
        return e.req('POST', '/api/payables/' + bill + '/attachment', raw=data,
                     headers={'Content-Type': 'application/octet-stream', 'X-Filename': name})

    def receipts(self, e, bill):
        code, result, _ = e.get('/api/payables/' + bill + '/attachments')
        self.assertEqual(code, 200, result)
        return result['items']

    def rows(self, e, table):
        with e.app.connection() as c:
            return [dict(r) for r in c.execute('SELECT * FROM ' + table + ' ORDER BY rowid')]

    def settlement(self, e, lid, bill, amount=10000, op_id=None, account=None):
        # op_id must be a stable uuid-hex token (retries reuse the same id).
        payload = {'op_id': op_id or uuid.uuid4().hex, 'bill_id': bill,
                   'expense': {'date': '2026-11-21', 'description': 'Steel payment', 'voucher': 'P-U1',
                               'amount': amount, 'category': 'Material',
                               'supplier': {'name': 'Synthetic Supplier'}}}
        if account:
            payload['payment_account_id'] = account
        return e.post('/api/payables/settle?ledger=' + lid, payload)

    # ---------------------------------------------------------------- unpaid save
    def test_unpaid_receipt_stored_without_expense_or_payment(self):
        e = self.env('unpaid-store'); lid = self.book(e)
        before_exp = self.rows(e, 'expenses')
        bill, _ = self.bill(e, lid)
        # The bill itself legitimately posts a liability journal. The receipt must not add one.
        after_bill_j = self.rows(e, 'journals')
        code, saved, _ = self.upload(e, bill)
        self.assertEqual(code, 201, saved)
        self.assertEqual(saved['expense_id'], 'bill:' + bill)
        self.assertEqual(len(self.receipts(e, bill)), 1)
        self.assertEqual(self.rows(e, 'expenses'), before_exp, 'no expense for an unpaid bill')
        self.assertEqual(self.rows(e, 'journals'), after_bill_j, 'receipt adds no posting/journal')
        self.assertFalse([r for r in self.rows(e, 'payable_settlements') if r['bill_id'] == bill],
                         'no payment invented to hold the receipt')
        b = next(x for x in e.get('/api/payables?ledger=' + lid)[1]['items'] if x['id'] == bill)
        self.assertEqual(b['status'], 'unpaid')
        self.assertEqual(b['receipt_count'], 1)

    def test_duplicate_file_upload_is_replayed_not_duplicated(self):
        e = self.env('unpaid-dup'); lid = self.book(e)
        bill, _ = self.bill(e, lid)
        data = jpeg(seed=7)
        c1, r1, _ = self.upload(e, bill, data)
        c2, r2, _ = self.upload(e, bill, data)
        self.assertEqual((c1, c2), (201, 200))
        self.assertTrue(r2.get('replayed'))
        self.assertEqual(r1['id'], r2['id'])
        self.assertEqual(len(self.receipts(e, bill)), 1)

    def test_multiple_receipts_kept_distinct_on_unpaid_bill(self):
        e = self.env('unpaid-multi'); lid = self.book(e)
        bill, _ = self.bill(e, lid)
        self.assertEqual(self.upload(e, bill, jpeg(seed=1), 'a.jpg')[0], 201)
        self.assertEqual(self.upload(e, bill, jpeg(seed=2), 'b.jpg')[0], 201)
        items = self.receipts(e, bill)
        self.assertEqual(len(items), 2)
        self.assertEqual({x['name'] for x in items}, {'a.jpg', 'b.jpg'})

    # ---------------------------------------------------------------- first payment
    def test_first_settlement_moves_all_receipts_to_payment_entry(self):
        e = self.env('unpaid-move'); lid = self.book(e)
        bill, _ = self.bill(e, lid)
        self.upload(e, bill, jpeg(seed=1), 'a.jpg')
        self.upload(e, bill, jpeg(seed=2), 'b.jpg')
        code, result, _ = self.settlement(e, lid, bill, amount=10000)
        self.assertEqual(code, 200, result)
        eid = result['expense_id']
        self.assertEqual(self.receipts(e, bill), [], 'bill no longer owns receipts')
        moved = e.get('/api/expense/' + eid + '/attachments')[1]['items']
        self.assertEqual(len(moved), 2)
        self.assertEqual({x['name'] for x in moved}, {'a.jpg', 'b.jpg'})
        self.assertTrue(all(x['expense_id'] == eid for x in moved))
        b = next(x for x in e.get('/api/payables?ledger=' + lid)[1]['items'] if x['id'] == bill)
        self.assertEqual(b['receipt_count'], 0)
        self.assertEqual(b['status'], 'partial')

    def test_second_payment_does_not_duplicate_posting_or_receipt(self):
        e = self.env('unpaid-second'); lid = self.book(e)
        bill, _ = self.bill(e, lid, amount=30000)
        self.upload(e, bill)
        first_op = uuid.uuid4().hex
        second_op = uuid.uuid4().hex
        first = self.settlement(e, lid, bill, amount=10000, op_id=first_op)[1]
        again = self.settlement(e, lid, bill, amount=10000, op_id=first_op)[1]
        self.assertEqual(first, again, 'retry is idempotent')
        self.assertEqual(len([x for x in self.rows(e, 'expenses')]), 1)
        self.assertEqual(len([j for j in self.rows(e, 'journals') if j['source_kind'] == 'settlement']), 1)
        second = self.settlement(e, lid, bill, amount=5000, op_id=second_op)[1]
        self.assertNotEqual(second['expense_id'], first['expense_id'])
        self.assertEqual(len([j for j in self.rows(e, 'journals') if j['source_kind'] == 'settlement']), 2)
        self.assertEqual(len(e.get('/api/expense/' + first['expense_id'] + '/attachments')[1]['items']), 1)
        self.assertEqual(self.receipts(e, bill), [])

    def test_existing_entry_payment_also_receives_bill_receipt(self):
        e = self.env('unpaid-existing'); lid = self.book(e)
        entry = add(e, lid, 'Cash already in register', 10000, category='Material')
        bill, _ = self.bill(e, lid)
        self.upload(e, bill, name='linked.jpg')
        payload = {'op_id': uuid.uuid4().hex, 'bill_id': bill, 'expense_id': entry}
        code, result, _ = e.post('/api/payables/settle?ledger=' + lid, payload)
        self.assertEqual(code, 200, result)
        self.assertEqual(result['expense_id'], entry)
        moved = e.get('/api/expense/' + entry + '/attachments')[1]['items']
        self.assertEqual([x['name'] for x in moved], ['linked.jpg'])
        self.assertEqual(self.receipts(e, bill), [])

    def test_receipts_uploaded_after_partial_still_go_to_bill_then_move_on_next_payment(self):
        e = self.env('unpaid-late'); lid = self.book(e)
        bill, _ = self.bill(e, lid, amount=30000)
        first = self.settlement(e, lid, bill, amount=5000, op_id=uuid.uuid4().hex)[1]
        self.assertEqual(self.receipts(e, bill), [])
        self.upload(e, bill, name='late.jpg')
        self.assertEqual(len(self.receipts(e, bill)), 1, 'still pending after the first payment')
        # distinct amount so ordinary duplicate detection does not reject the second payment
        second = self.settlement(e, lid, bill, amount=6000, op_id=uuid.uuid4().hex)[1]
        self.assertEqual([x['name'] for x in e.get('/api/expense/' + second['expense_id'] + '/attachments')[1]['items']], ['late.jpg'])
        self.assertEqual(e.get('/api/expense/' + first['expense_id'] + '/attachments')[1]['items'], [])

    # ---------------------------------------------------------------- delete / restore
    def test_remove_and_restore_bill_receipt(self):
        e = self.env('unpaid-restore'); lid = self.book(e)
        bill, _ = self.bill(e, lid)
        rid = self.upload(e, bill)[1]['id']
        code, res, _ = e.delete('/api/attachment/' + rid)
        self.assertEqual(code, 200, res)
        self.assertEqual(self.receipts(e, bill), [], 'removed receipt hidden')
        code, _, _ = e.post('/api/history/' + str(res['history_id']) + '/restore')
        self.assertEqual(code, 200)
        self.assertEqual(len(self.receipts(e, bill)), 1, 'restored to the same bill')
        self.assertEqual(self.receipts(e, bill)[0]['id'], rid)

    def test_replace_bill_receipt_keeps_owner_and_single_row(self):
        e = self.env('unpaid-replace'); lid = self.book(e)
        bill, _ = self.bill(e, lid)
        rid = self.upload(e, bill, name='old.jpg')[1]['id']
        code, res, _ = e.req('POST', '/api/attachment/' + rid + '/replace', raw=jpeg(seed=9),
                             headers={'Content-Type': 'application/octet-stream', 'X-Filename': 'new.jpg'})
        self.assertEqual(code, 201, res)
        items = self.receipts(e, bill)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['name'], 'new.jpg')
        self.assertEqual(items[0]['owner'] if 'owner' in items[0] else items[0]['expense_id'], 'bill:' + bill)

    # ---------------------------------------------------------------- corrections keep evidence
    def test_reversal_keeps_receipt_on_original_payment_and_trace(self):
        e = self.env('unpaid-reversal'); lid = self.book(e)
        bill, _ = self.bill(e, lid)
        _, saved, _ = self.upload(e, bill, name='reversal.jpg')
        digest = saved['sha256']
        cash = next(o['id'] for o in e.get('/api/accounting/paid-from')[1]['options']
                    if o['name'] == 'Cash in Hand')
        first = self.settlement(e, lid, bill, amount=10000, account=cash)[1]
        eid = first['expense_id']
        raw = e.get('/api/attachment/' + saved['id'])[1]

        code, reversed_, _ = e.post('/api/payables/settle?ledger=' + lid, {
            'op_id': uuid.uuid4().hex, 'bill_id': bill, 'payment_account_id': cash,
            'reverses': first['settlement_id'],
            'expense': {'date': '2026-11-22', 'description': 'Payment returned',
                        'voucher': 'P-REV', 'amount': 4000, 'category': 'Material'}})
        self.assertEqual(code, 200, reversed_)
        self.assertNotEqual(reversed_['expense_id'], eid)
        # The receipt belongs to the real payment, never to the reversing adjustment.
        self.assertEqual([x['name'] for x in e.get('/api/expense/' + eid + '/attachments')[1]['items']],
                         ['reversal.jpg'])
        self.assertEqual(e.get('/api/expense/' + reversed_['expense_id'] + '/attachments')[1]['items'], [])
        self.assertEqual(e.get('/api/attachment/' + saved['id'])[1], raw)
        with e.app.connection() as c:
            journals = [dict(r) for r in c.execute("SELECT * FROM journals WHERE source_kind='settlement'")]
            self.assertEqual(len(journals), 2)
            self.assertTrue(any(j['reversal_of'] for j in journals), 'reversal keeps its original link')
        b = next(x for x in e.get('/api/payables?ledger=' + lid)[1]['items'] if x['id'] == bill)
        self.assertEqual((b['paid'], b['outstanding']), (6000, 24000))

    def test_unlink_keeps_receipt_and_settlement_history(self):
        e = self.env('unpaid-unlink'); lid = self.book(e)
        bill, _ = self.bill(e, lid)
        _, saved, _ = self.upload(e, bill, name='unlink.jpg')
        digest = saved['sha256']
        paid = self.settlement(e, lid, bill, amount=10000)[1]
        eid = paid['expense_id']

        code, res, _ = e.post('/api/payables/unlink?ledger=' + lid, {
            'op_id': uuid.uuid4().hex, 'bill_id': bill, 'settlement_id': paid['settlement_id'],
            'reason': 'Wrong payment entry linked'})
        self.assertEqual(code, 200, res)
        # Correcting the link must not delete the evidence that travelled with it.
        attached = e.get('/api/expense/' + eid + '/attachments')[1]['items']
        self.assertEqual([a['sha256'] for a in attached], [digest])
        self.assertEqual(hashlib.sha256(e.get('/api/attachment/' + saved['id'])[1]).hexdigest(), digest)
        with e.app.connection() as c:
            link = dict(c.execute('SELECT * FROM payable_settlements WHERE id=?',
                                  (paid['settlement_id'],)).fetchone())
            self.assertTrue(link['unlinked_at'])
            self.assertEqual(link['unlink_reason'], 'Wrong payment entry linked')
            changes = [dict(r) for r in c.execute(
                "SELECT * FROM history WHERE entity='payable_settlement' AND action='unlink'")]
            self.assertTrue(any(r['entity_id'] == paid['settlement_id'] for r in changes))
        b = next(x for x in e.get('/api/payables?ledger=' + lid)[1]['items'] if x['id'] == bill)
        self.assertEqual((b['status'], b['paid'], b['outstanding']), ('unpaid', 0, 30000))

    # ---------------------------------------------------------------- accountant handover
    def test_unpaid_bill_receipt_is_included_in_register_receipt_export(self):
        """An unpaid bill's receipt is evidence: the accountant ZIP export must include it.

        Before the fix, the ZIP builder looked only at expense/group owners, so a bill-owned
        receipt was silently missing until a payment moved it.
        """
        e = self.env('unpaid-export'); lid = self.book(e)
        bill, _ = self.bill(e, lid)
        rid = self.upload(e, bill, name='unpaid_bill_scan.jpg')[1]['id']
        st, zbytes, _ = e.get('/export.receipts.zip?ledger=' + lid)
        self.assertEqual(st, 200)
        names = zipfile.ZipFile(io.BytesIO(zbytes)).namelist()
        self.assertEqual(len(names), 1, names)
        self.assertTrue(any('unpaid_bill_scan' in n for n in names), names)

    def test_archived_unpaid_bill_receipt_still_exports(self):
        """Archive is a soft flag, not deletion: an unpaid bill's receipt stays evidence."""
        e = self.env('unpaid-export-archive'); lid = self.book(e)
        bill, _ = self.bill(e, lid)
        saved = self.upload(e, bill, name='archived_bill_scan.jpg')[1]
        digest = hashlib.sha256(e.get('/api/attachment/' + saved['id'])[1]).hexdigest()
        st, result, _ = e.post('/api/payables/archive?ledger=' + lid,
                               {'op_id': uuid.uuid4().hex, 'bill_id': bill, 'confirmed': True})
        self.assertEqual(st, 200, result)
        b = next(x for x in e.get('/api/payables?ledger=' + lid)[1]['items'] if x['id'] == bill)
        self.assertEqual(b['status'], 'archived')
        st, zbytes, _ = e.get('/export.receipts.zip?ledger=' + lid)
        self.assertEqual(st, 200, zbytes)
        with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
            exported = [hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()]
        self.assertEqual(exported, [digest], 'archive must not hide the original bill receipt')

    def test_export_date_range_filters_bill_receipt_and_never_duplicates_after_payment(self):
        """The bill's invoice date drives the range filter; after payment the same
        bytes appear exactly once (sha dedup between bill owner and payment entry)."""
        e = self.env('unpaid-export-range'); lid = self.book(e)
        bill, _ = self.bill(e, lid)  # invoice_date 2026-11-20
        saved = self.upload(e, bill, name='range_scan.jpg')[1]
        raw = e.get('/api/attachment/' + saved['id'])[1]
        digest = hashlib.sha256(raw).hexdigest()

        def digests(query):
            st, zbytes, _ = e.get('/export.receipts.zip?' + query)
            if st == 400 and 'no receipts attached' in str(zbytes).lower():
                return []  # the route rejects an empty selection with a plain message
            self.assertEqual(st, 200, zbytes)
            with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
                return [hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()]

        base = 'ledger=' + lid
        self.assertEqual(digests(base + '&from=2026-11-01&to=2026-11-30'), [digest])
        self.assertEqual(digests(base + '&from=2026-12-01&to=2026-12-31'), [],
                         'an out-of-range unpaid bill must not leak its receipt')
        self.assertEqual(digests(base + '&from=2026-11-20&to=2026-11-20'), [digest],
                         'invoice date is inclusive at both ends')

        self.settlement(e, lid, bill)  # moves receipt onto the real payment entry
        self.assertEqual(digests(base + '&from=2026-11-01&to=2026-11-30'), [digest],
                         'receipt must not be exported twice after it moves to the payment')
        self.assertEqual(saved['sha256'], digest)

    # ---------------------------------------------------------------- backup / merge
    def test_backup_replace_keeps_unpaid_receipt(self):
        a = self.env('unpaid-backup-a'); lid = self.book(a)
        bill, _ = self.bill(a, lid)
        rid = self.upload(a, bill)[1]['id']
        st, saved, _ = a.post('/api/backup/save', {'folder': str(a.home / 'out')})
        self.assertEqual(st, 200, saved)
        dest = Path(saved['path'])
        b = self.env('unpaid-backup-b')
        ins = b.upload('/api/restore/inspect', dest)[1]
        st, res, _ = b.post('/api/restore/apply', {'token': ins['token'], 'mode': 'replace'})
        self.assertEqual(st, 200, res)
        self.assertEqual([x['id'] for x in self.receipts(b, bill)], [rid])
        self.assertEqual(b.get('/api/attachment/' + rid)[1], jpeg())

    def test_merge_keeps_unpaid_receipt_when_bill_is_merged(self):
        a = self.env('unpaid-merge-a'); lid_a = self.book(a, 'Shared supplier register')
        bill, _ = self.bill(a, lid_a)
        rid = self.upload(a, bill)[1]['id']
        st, saved, _ = a.post('/api/backup/save', {'folder': str(a.home / 'out')})
        self.assertEqual(st, 200, saved)
        dest = Path(saved['path'])

        b = self.env('unpaid-merge-b'); self.book(b, 'Shared supplier register')
        ins = b.upload('/api/restore/inspect', dest)[1]
        st, res, _ = b.post('/api/restore/apply', {'token': ins['token'], 'mode': 'merge',
                                                  'include_payables': True})
        self.assertEqual(st, 200, res)
        with b.app.connection() as c:
            self.assertTrue(c.execute('SELECT 1 FROM payable_bills WHERE id=?', (bill,)).fetchone())
            self.assertTrue(c.execute('SELECT 1 FROM attachments WHERE id=? AND expense_id=?',
                                      (rid, 'bill:' + bill)).fetchone())
            self.assertEqual(c.execute('SELECT count(*) FROM expenses').fetchone()[0], 0,
                             'merge must not invent an expense to hold the unpaid receipt')


if __name__ == '__main__':
    unittest.main()
