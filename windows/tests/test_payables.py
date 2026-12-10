"""Focused payable tests. The Windows ledger remains the record of booked spend."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from uuid import uuid4

from test_backend import Env, add


class PayablePosting(unittest.TestCase):
    def setUp(self):
        self.pc = Env('payables')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {'name': 'Synthetic payable', 'type': 'plot', 'opening': 1000})[1]['id']
        self.route = '/api/payables?ledger=' + self.lid
        self.settlement = '/api/payables/settle?ledger=' + self.lid

    def ledger(self):
        # the books only: 'pay' is the register's Status pill, which rightly changes when a payment is linked
        data = self.pc.get('/api/ledger/' + self.lid)[1]
        for item in data.get('items', []):
            item.pop('pay', None)
        return data

    def pills(self):
        return {x['description']: x.get('pay') for x in self.pc.get('/api/ledger/' + self.lid)[1]['items']}

    def create(self, reference='INV-001', amount=10000):
        payload = {'op_id': uuid4().hex, 'party': 'Synthetic supplier', 'reference': reference,
                   'description': 'Materials invoice', 'invoice_date': '2026-11-04',
                   'due_date': '2026-12-04', 'amount': amount}
        status, result, _ = self.pc.post(self.route, payload)
        self.assertEqual(status, 200, result)
        self.assertEqual(self.pc.post(self.route, payload)[1], result)
        return result['bill_id']

    def bills(self):
        return self.pc.get(self.route)[1]['items']

    def link(self, bill, entry, reverses=None):
        body = {'op_id': uuid4().hex, 'bill_id': bill, 'expense_id': entry}
        if reverses:
            body['reverses'] = reverses
        return self.pc.post(self.settlement, body)

    def new_payment(self, bill, amount, suffix):
        return {'op_id': uuid4().hex, 'bill_id': bill,
                'expense': {'description': 'Synthetic payment ' + suffix, 'voucher': 'V' + suffix,
                            'date': '2026-11-08', 'amount': amount}}

    def status(self, state, paid, outstanding):
        row = self.bills()[0]
        self.assertEqual((row['status'], row['paid'], row['outstanding']), (state, paid, outstanding))
        return row

    def test_overview_owed_matches_open_bills(self):
        # Overview 2.9.0: "Owed to suppliers" is what the open bills still owe, read only
        self.assertEqual(self.pc.get('/api/dashboard')[1]['owed'], {'total': 0, 'parties': 0, 'top': []})
        bill = self.create(amount=10000)
        self.create(reference='INV-002', amount=2500)
        self.assertEqual(self.pc.get('/api/dashboard')[1]['owed'],
                         {'total': 12500, 'parties': 1, 'top': [{'name': 'Synthetic supplier', 'amount': 12500}]})
        status, result, _ = self.pc.post(self.settlement, self.new_payment(bill, 4000, '91'))
        self.assertEqual(status, 200, result)
        self.assertEqual(self.pc.get('/api/dashboard')[1]['owed']['total'], 8500)
        led = next(x for x in self.pc.get('/api/dashboard')[1]['ledgers'] if x['id'] == self.lid)
        self.assertEqual([x['total'] for x in led['top']], [4000])

    def test_unpaid_link_post_retry_and_reversal(self):
        existing = add(self.pc, self.lid, 'Already posted first payment', 2000, voucher='V9')
        old = self.ledger()
        bill = self.create()
        self.status('unpaid', 0, 10000)
        self.assertEqual(self.ledger(), old)
        status, link, _ = self.link(bill, existing)
        self.assertEqual(status, 200, link)
        self.assertEqual(self.ledger(), old)
        self.status('partial', 2000, 8000)
        self.assertEqual(self.pills(), {'Already posted first payment': 'partial'})
        payment = self.new_payment(bill, 3000, '10')
        code, result, _ = self.pc.post(self.settlement, payment)
        self.assertEqual(code, 200, result)
        self.assertEqual(self.pc.post(self.settlement, payment)[1], result)
        self.assertEqual(self.pc.post(self.settlement, {**payment, 'expense': {**payment['expense'], 'amount': 3100}})[0], 400)
        self.status('partial', 5000, 5000)
        final = self.pc.post(self.settlement, self.new_payment(bill, 5000, '11'))
        self.assertEqual(final[0], 200, final[1])
        self.status('paid', 10000, 0)
        refund = add(self.pc, self.lid, 'Returned cash', 500, voucher='V12', direction='adjustment')
        recorded = self.ledger()
        self.assertEqual(self.link(bill, refund, link['settlement_id'])[0], 200)
        self.status('partial', 9500, 500)
        self.assertEqual(self.ledger(), recorded)
        self.assertEqual(recorded['total'], 10500)
        self.assertEqual(len(recorded['items']), 4)
        self.assertEqual(next(row for row in recorded['items'] if row['id'] == existing), old['items'][0])
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM history WHERE entity LIKE 'payable%'").fetchone()[0], 5)

    def test_duplicate_review_and_racing_payments(self):
        bill = self.create(amount=3000)
        payment = self.new_payment(bill, 1000, '20')
        known = add(self.pc, self.lid, payment['expense']['description'], 1000,
                    date=payment['expense']['date'], voucher=payment['expense']['voucher'])
        before = self.ledger()
        code, review, _ = self.pc.post(self.settlement, payment)
        self.assertEqual(code, 200, review)
        self.assertTrue(review['duplicate_review'])
        self.assertEqual(self.ledger(), before)
        self.assertEqual(self.link(bill, known)[0], 200)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda data: self.pc.post(self.settlement, data)[0],
                                    [self.new_payment(bill, 2000, '21'), self.new_payment(bill, 2000, '22')]))
        self.assertEqual(sorted(replies), [200, 400])
        self.status('paid', 3000, 0)
        self.assertEqual(len(self.ledger()['items']), 2)

    def test_cross_bill_and_cross_register_rejected_and_deleted_payment_marked(self):
        bill = self.create()
        other_bill = self.create('INV-002')
        other_ledger = self.pc.post('/api/ledgers', {'name': 'Other', 'type': 'general'})[1]['id']
        outside = add(self.pc, other_ledger, 'Other expense', 1000)
        self.assertEqual(self.link(bill, outside)[0], 400)
        inside = add(self.pc, self.lid, 'Funds applied', 1000, voucher='V8')
        linked = self.link(bill, inside)
        self.assertEqual(linked[0], 200)
        self.assertEqual(self.link(other_bill, inside)[0], 400)
        self.assertEqual(self.pc.delete('/api/expense/' + inside)[0], 200)
        row = next(r for r in self.bills() if r['id'] == bill)
        self.assertEqual(row['status'], 'needs_review')
        self.assertIsNone(row['outstanding'])
        self.assertEqual(self.pc.post(self.settlement, self.new_payment(bill, 500, '30'))[0], 400)
        self.assertEqual(self.ledger()['items'], [])

    def test_verified_schema_upgrade_preserves_existing_receipt_and_aborts_on_backup_failure(self):
        from unittest.mock import patch
        from test_v23 import jpeg

        expense = add(self.pc, self.lid, 'Original unpaid-unrelated expense', 450, voucher='V3')
        data = jpeg()
        status, receipt, _ = self.pc.post('/api/expense/' + expense + '/attachments', raw=data,
            headers={'X-Filename': 'original.jpg', 'Content-Type': 'image/jpeg'})
        self.assertEqual(status, 201, receipt)
        before = self.ledger()
        app = self.pc.app
        with app.store.connect(app.DB) as conn:
            for table in ('payable_operations', 'payable_settlements', 'payable_bills'):
                conn.execute('DROP TABLE ' + table)
            conn.execute('PRAGMA user_version=5')
        with patch.object(app, 'safety_backup', side_effect=app.backup.BackupError('Synthetic disk failure')):
            app.setup()
        self.assertIn('Synthetic disk failure', app.SAFE_MODE)
        with app.store.connect(app.DB) as conn:
            self.assertEqual(conn.execute('PRAGMA user_version').fetchone()[0], 5)
            self.assertIsNone(conn.execute("SELECT 1 FROM sqlite_master WHERE name='payable_bills'").fetchone())
        app.setup()
        self.assertIsNone(app.SAFE_MODE)
        with app.store.connect(app.DB) as conn:
            self.assertEqual(conn.execute('PRAGMA user_version').fetchone()[0], app.store.SCHEMA_VERSION)
        pre_upgrade, = app.SAFETY.glob('Before migration from data v5 *.kbackup')
        code, verified, _ = self.pc.post('/api/backup/verify', {'path': str(pre_upgrade)})
        self.assertEqual(code, 200, verified)
        self.assertTrue(verified['ok'])
        self.assertEqual(verified['counts']['expenses'], 1)
        self.assertEqual(self.ledger(), before)
        self.assertEqual(self.pc.get('/api/attachment/' + receipt['id'])[1], data)
        self.assertEqual(self.bills(), [])

    def test_encrypted_replace_preserves_bill_settlement_and_retry_identity(self):
        bill = self.create(amount=3000)
        payment = self.new_payment(bill, 1750, '40')
        code, settlement, _ = self.pc.post(self.settlement, payment)
        self.assertEqual(code, 200, settlement)
        books = self.ledger()
        expected = self.bills()
        password = 'Synthetic Payable Backup Only'
        code, backup, _ = self.pc.post('/api/backup/save', {
            'folder': str(self.pc.home / 'backups-test'), 'password': password})
        self.assertEqual(code, 200, backup)
        self.assertTrue(backup['encrypted'])
        code, verified, _ = self.pc.post('/api/backup/verify', {'path': backup['path'], 'password': password})
        self.assertEqual(code, 200, verified)
        self.assertTrue(verified['ok'])
        self.assertEqual(self.pc.delete('/api/expense/' + settlement['expense_id'])[0], 200)
        self.assertEqual(self.bills()[0]['status'], 'needs_review')
        code, locked, _ = self.pc.post('/api/restore/inspect-path', {'path': backup['path']})
        self.assertEqual(code, 200, locked)
        self.assertTrue(locked['needs_password'])
        code, inspected, _ = self.pc.post('/api/restore/unlock', {'token': locked['token'], 'password': password})
        self.assertEqual(code, 200, inspected)
        code, restored, _ = self.pc.post('/api/restore/apply', {'token': inspected['token'], 'mode': 'replace'})
        self.assertEqual(code, 200, restored)
        self.assertEqual(self.bills(), expected)
        self.assertEqual(self.ledger(), books)
        self.assertEqual(self.pc.post(self.settlement, payment)[1], settlement)
        self.assertEqual(self.ledger(), books)

    def test_edit_unlink_and_archive_preserve_posted_financial_record(self):
        from test_v23 import jpeg

        bill = self.create(amount=5000)
        expense = add(self.pc, self.lid, 'Payment linked to wrong bill', 1250, voucher='V50')
        receipt = self.pc.post('/api/expense/' + expense + '/attachments', raw=jpeg(),
            headers={'X-Filename': 'invoice.jpg', 'Content-Type': 'image/jpeg'})[1]
        code, applied, _ = self.link(bill, expense)
        self.assertEqual(code, 200, applied)
        old = self.ledger()
        active = self.bills()[0]
        def apply(action, **data):
            return self.pc.post('/api/payables/' + action + '?ledger=' + self.lid,
                                {'op_id': uuid4().hex, 'bill_id': bill, **data})
        def edit(amount, revision):
            return apply('edit', party=active['party'], reference=active['reference'], description='Updated invoice',
                         invoice_date=active['invoice_date'], due_date=active['due_date'], amount=amount,
                         revision=revision)
        self.assertEqual(edit(1000, active['revision'])[0], 400)
        self.assertEqual(edit(4500, active['revision'])[0], 200)
        self.assertEqual(edit(4000, active['revision'])[0], 400)
        self.assertEqual(apply('archive', confirmed=True)[0], 400)
        self.assertEqual(apply('unlink', settlement_id=applied['settlement_id'], reason='')[0], 400)
        correction = {'op_id': uuid4().hex, 'bill_id': bill, 'settlement_id': applied['settlement_id'],
                      'reason': 'This payment belongs to a separate invoice'}
        route = '/api/payables/unlink?ledger=' + self.lid
        code, corrected, _ = self.pc.post(route, correction)
        self.assertEqual(code, 200, corrected)
        self.assertEqual(self.pc.post(route, correction)[1], corrected)
        current = self.status('unpaid', 0, 4500)
        self.assertTrue(current['settlements'][0]['unlinked_at'])
        self.assertEqual(apply('archive')[0], 400)
        self.assertEqual(apply('archive', confirmed=True)[0], 200)
        self.assertEqual(self.bills()[0]['status'], 'archived')
        self.assertEqual(self.link(bill, expense)[0], 400)
        other = self.create('INV-CORRECT')
        self.assertEqual(self.link(other, expense)[0], 200)
        self.assertEqual(self.ledger(), old)
        self.assertEqual(self.pc.get('/api/attachment/' + receipt['id'])[1], jpeg())
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            events = conn.execute("SELECT action,count(*) FROM history WHERE entity LIKE 'payable%' GROUP BY action").fetchall()
        self.assertEqual(dict(events), {'create': 4, 'update': 1, 'unlink': 1, 'archive': 1})

    def test_unlink_requires_reversals_first_and_cannot_create_overpayment(self):
        bill = self.create(amount=2000)
        p1 = add(self.pc, self.lid, 'Original settlement', 1500)
        p2 = add(self.pc, self.lid, 'Additional settlement', 1000)
        refund = add(self.pc, self.lid, 'Part returned', 500, direction='adjustment')
        a = self.link(bill, p1)[1]['settlement_id']
        back = self.link(bill, refund, a)[1]['settlement_id']
        self.assertEqual(self.link(bill, p2)[0], 200)
        def unlink(settlement):
            return self.pc.post('/api/payables/unlink?ledger=' + self.lid, {
                'op_id': uuid4().hex, 'bill_id': bill, 'settlement_id': settlement, 'reason': 'Correct mapping'})
        self.assertEqual(unlink(a)[0], 400)
        self.assertEqual(unlink(back)[0], 400)
        self.status('paid', 2000, 0)

    def test_merge_opt_in_retries_and_preserves_the_local_bill_on_conflict(self):
        folder = str(self.pc.home / 'merge-fixtures')
        baseline = self.pc.post('/api/backup/save', {'folder': folder})[1]['path']
        bill = self.create()
        payment = self.new_payment(bill, 2500, '60')
        code, settlement, _ = self.pc.post(self.settlement, payment)
        self.assertEqual(code, 200, settlement)
        before = self.ledger()
        incoming = self.pc.post('/api/backup/save', {'folder': folder})[1]['path']

        def inspect(backup):
            code, result, _ = self.pc.post('/api/restore/inspect-path', {'path': backup})
            self.assertEqual(code, 200, result)
            return result

        def restore(preview, mode, include=False):
            code, result, _ = self.pc.post('/api/restore/apply', {
                'token': preview['token'], 'mode': mode, 'include_payables': include})
            self.assertEqual(code, 200, result)
            return result

        restore(inspect(baseline), 'replace')
        self.assertEqual(self.bills(), [])
        preview = inspect(incoming)
        self.assertEqual(preview['plan']['payables'], {'bills': 1, 'links': 1, 'shared_ids': 0})
        restore(preview, 'merge')
        self.assertEqual(self.bills(), [])
        self.assertEqual(self.ledger()['total'], before['total'])

        existing = self.ledger()['items'][0]
        expense_route = '/api/expense/' + existing['id']
        self.assertEqual(self.pc.put(expense_route, {**existing, 'amount': 2600})[0], 200)
        unsafe = restore(inspect(incoming), 'merge', True)
        self.assertEqual((unsafe['payables_added'], unsafe['payables_unmatched']), (0, 1))
        self.assertEqual(self.bills(), [])
        self.assertEqual(self.ledger()['items'][0]['amount'], 2600)
        self.assertEqual(self.pc.put(expense_route, existing)[0], 200)

        result = restore(inspect(incoming), 'merge', True)
        self.assertEqual((result['payables_added'], result['payable_links_added']), (1, 1))
        row = self.status('partial', 2500, 7500)
        self.assertEqual(row['settlements'][0]['expense_id'], settlement['expense_id'])
        self.assertEqual(self.pc.post(self.settlement, payment)[1], settlement)
        self.assertEqual(len(self.ledger()['items']), 1)
        repeated = restore(inspect(incoming), 'merge', True)
        self.assertEqual((repeated['payables_added'], repeated['payables_already_here']), (0, 1))

        edited = {key: row[key] for key in ('party', 'reference', 'description', 'invoice_date', 'due_date', 'amount', 'revision')}
        edited.update({'op_id': uuid4().hex, 'bill_id': bill, 'amount': 9000})
        self.assertEqual(self.pc.post('/api/payables/edit?ledger=' + self.lid, edited)[0], 200)
        result = restore(inspect(incoming), 'merge', True)
        self.assertEqual((result['payables_added'], result['payables_conflicted']), (0, 1))
        self.status('partial', 2500, 6500)
        self.assertEqual(len(self.ledger()['items']), 1)


    def test_aging_buckets_and_statement_export(self):
        from datetime import date, timedelta
        today = date(2026, 11, 20)

        def mk(due, ref, amount=1000, party='Aging supplier'):
            payload = {'op_id': uuid4().hex, 'party': party, 'reference': ref,
                       'description': 'Bill ' + ref, 'invoice_date': '2026-01-01',
                       'amount': amount}
            if due is not False:
                payload['due_date'] = due
            status, result, _ = self.pc.post(self.route, payload)
            self.assertEqual(status, 200, result)
            return result['bill_id']

        mk((today - timedelta(days=5)).isoformat(), 'A0', 1000)      # 0-30
        mk((today - timedelta(days=31)).isoformat(), 'A31', 2000)    # 31-60
        mk((today - timedelta(days=61)).isoformat(), 'A61', 3000)    # 61-90
        mk((today - timedelta(days=91)).isoformat(), 'A90', 4000)    # 90+
        mk(False, 'ANODUE', 500)                                     # no due date
        mk((today + timedelta(days=10)).isoformat(), 'AFUT', 600)   # not yet due -> 0-30
        paid = mk((today - timedelta(days=10)).isoformat(), 'APAID', 700)
        code, pay, _ = self.pc.post(self.settlement, self.new_payment(paid, 700, 'P1'))
        self.assertEqual(code, 200, pay)
        archived = mk((today - timedelta(days=10)).isoformat(), 'AARCH', 800)
        self.pc.post('/api/payables/archive?ledger=' + self.lid, {'op_id': uuid4().hex, 'bill_id': archived, 'confirmed': True})
        # needs_review: linked payment missing -> outstanding unknown, must not be aged
        review_bill = mk((today - timedelta(days=10)).isoformat(), 'AREV', 900)
        ex = add(self.pc, self.lid, 'Temp payment', 300, voucher='VREV', date='2026-11-10')
        self.assertEqual(self.link(review_bill, ex)[0], 200)
        self.assertEqual(self.pc.delete('/api/expense/' + ex)[0], 200)

        code, aging, _ = self.pc.get('/api/payables/aging?ledger=' + self.lid + '&as_of=' + today.isoformat())
        self.assertEqual(code, 200, aging)
        buckets = {b['key']: b for b in aging['buckets']}
        self.assertEqual((buckets['0_30']['count'], buckets['0_30']['amount']), (2, 1600))
        self.assertEqual((buckets['31_60']['count'], buckets['31_60']['amount']), (1, 2000))
        self.assertEqual((buckets['61_90']['count'], buckets['61_90']['amount']), (1, 3000))
        self.assertEqual((buckets['90_plus']['count'], buckets['90_plus']['amount']), (1, 4000))
        self.assertEqual((buckets['no_due_date']['count'], buckets['no_due_date']['amount']), (1, 500))
        self.assertEqual(buckets['needs_review']['count'], 1)
        ids = [i['id'] for i in aging['items']]
        self.assertNotIn(paid, ids)
        self.assertNotIn(archived, ids)
        rev = next(i for i in aging['items'] if i['id'] == review_bill)
        self.assertEqual(rev['bucket'], 'needs_review')
        self.assertIsNone(rev['outstanding'])
        self.assertEqual(aging['total_outstanding'], 11100)
        self.assertEqual(aging['total_count'], 7)

        code, parties, _ = self.pc.get('/api/payables/statement-parties?ledger=' + self.lid)
        self.assertEqual(code, 200, parties)
        party_row = next(p for p in parties['items'] if p['party'] == 'Aging supplier')
        self.assertIsNone(party_row['party_id'])
        code, err, _ = self.pc.get('/api/payables/statement?ledger=' + self.lid + '&party=Aging%20supplier&format=xlsx')
        self.assertEqual(code, 400, err)
        party = self.pc.post('/api/accounting/parties', {'op_id': uuid4().hex, 'name': 'Aging supplier party'})[1]
        self.pc.post('/api/accounting/parties/link', {'op_id': uuid4().hex, 'source_value': 'Aging supplier', 'party_id': party['id']})
        code, parties, _ = self.pc.get('/api/payables/statement-parties?ledger=' + self.lid)
        self.assertEqual(next(p for p in parties['items'] if p['party'] == 'Aging supplier')['party_id'], party['id'])
        code, data, _ = self.pc.get('/api/payables/statement?ledger=' + self.lid + '&party=Aging%20supplier&format=xlsx')
        self.assertEqual(code, 200)
        self.assertEqual(data[:2], b'PK')
        code, data, _ = self.pc.get('/api/payables/statement?ledger=' + self.lid + '&party=Aging%20supplier&format=pdf')
        self.assertEqual(code, 200)
        self.assertTrue(data.startswith(b'%PDF'))
        code, _, _ = self.pc.get('/api/payables/statement?ledger=' + self.lid + '&party=Nobody&format=xlsx')
        self.assertEqual(code, 400)

