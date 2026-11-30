"""Focused customer invoice and receipt tests.

Income is recognised only from an explicit invoice document and cash only from
an explicit receipt — never inferred from expense-register totals. Corrections
post compensating journals instead of rewriting posted financial history.
"""
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from test_backend import Env, add


class ReceivablePosting(unittest.TestCase):
    def setUp(self):
        self.pc = Env('receivables')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {'name': 'Synthetic receivable', 'type': 'plot', 'opening': 1000})[1]['id']
        self.route = '/api/receivables?ledger=' + self.lid
        self.settle = '/api/receivables/settle?ledger=' + self.lid

    def ledger(self):
        return self.pc.get('/api/ledger/' + self.lid)[1]

    def create(self, reference='INV-001', amount=10000, **extra):
        payload = {'op_id': uuid4().hex, 'party': 'Synthetic customer', 'reference': reference,
                   'description': 'Customer invoice', 'invoice_date': '2026-11-04',
                   'due_date': '2026-12-04', 'amount': amount, **extra}
        status, result, _ = self.pc.post(self.route, payload)
        self.assertEqual(status, 200, result)
        self.assertEqual(self.pc.post(self.route, payload)[1], result)
        return result['invoice_id']

    def invoices(self):
        return self.pc.get(self.route)[1]['items']

    def new_receipt(self, invoice, amount, **extra):
        return {'op_id': uuid4().hex, 'invoice_id': invoice, 'amount': amount,
                'receipt_date': '2026-11-08', 'reference': 'RCP-001', **extra}

    def receipt(self, invoice, amount, **extra):
        return self.pc.post(self.settle, self.new_receipt(invoice, amount, **extra))

    def row(self, invoice):
        return next(row for row in self.invoices() if row['id'] == invoice)

    def status(self, invoice, state, received, outstanding):
        row = self.row(invoice)
        self.assertEqual((row['status'], row['received'], row['outstanding']),
                         (state, received, outstanding))
        return row

    def journals(self, c):
        return [dict(r) for r in c.execute('SELECT source_kind,source_id,needs_review FROM journals')]

    def test_invoice_receipt_partial_retry_and_refund_do_not_touch_expenses(self):
        before = self.ledger()
        invoice = self.create()
        self.status(invoice, 'unpaid', 0, 10000)
        self.assertEqual(self.ledger(), before, 'an invoice never becomes an expense')

        payment = self.new_receipt(invoice, 2000)
        status, applied, _ = self.pc.post(self.settle, payment)
        self.assertEqual(status, 200, applied)
        self.assertEqual(self.pc.post(self.settle, payment)[1], applied, 'op_id replay is stable')
        self.assertEqual(self.pc.post(self.settle, {**payment, 'amount': 2500})[0], 400, 'changed details are rejected')
        self.status(invoice, 'partial', 2000, 8000)
        self.assertEqual(self.ledger(), before)

        self.assertEqual(self.receipt(invoice, 3000)[0], 200)
        self.assertEqual(self.receipt(invoice, 5000)[0], 200)
        self.status(invoice, 'paid', 10000, 0)

        refund = self.new_receipt(invoice, -500, reverses=applied['receipt_id'])
        code, refunded, _ = self.pc.post(self.settle, refund)
        self.assertEqual(code, 200, refunded)
        self.assertEqual(self.pc.post(self.settle, self.new_receipt(invoice, -1600, reverses=applied['receipt_id']))[0], 400,
                         'refund cannot exceed the remaining amount of that receipt')
        self.status(invoice, 'partial', 9500, 500)
        self.assertEqual(self.ledger(), before, 'receipts still never touch expenses')

        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            self.assertEqual(conn.execute('PRAGMA quick_check').fetchone()[0], 'ok')
            lines = conn.execute('SELECT sum(debit) d,sum(credit) c FROM journal_lines').fetchone()
            self.assertEqual(lines['d'], lines['c'], 'every journal balances')
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertIn('invoice', kinds)
            self.assertIn('receipt', kinds)
            self.assertEqual(conn.execute('SELECT count(*) FROM expenses').fetchone()[0], 0)

    def test_review_flags_and_partial_payment_account_never_assume_cash(self):
        invoice = self.create()
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            self.assertTrue(self.journals(conn)[0]['needs_review'], 'default income classification needs review')
        self.assertEqual(self.receipt(invoice, 1000, payment_account_id=None)[0], 200,
                         'unresolved deposit is allowed but flagged, never assumed to be cash')
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            receipts = [row for row in self.journals(conn) if row['source_kind'] == 'receipt']
            self.assertTrue(receipts and all(row['needs_review'] for row in receipts))
        self.assertTrue(self.row(invoice)['needs_review'], 'review flag is surfaced as a notice')
        self.status(invoice, 'partial', 1000, 9000)

        account = self.pc.get('/api/accounting/state')[1]['accounts'][0]
        wrong = self.pc.post(self.route, {'op_id': uuid4().hex, 'party': 'Synthetic customer',
            'description': 'Wrong posting account', 'invoice_date': '2026-11-04',
            'amount': 4000, 'income_account_id': account['id']})
        self.assertEqual(wrong[0], 400, 'income account must be an income account')
        income = next(row for row in self.pc.get('/api/accounting/state')[1]['accounts']
                      if row['account_type'] == 'income' and not row['grouping'])
        party = self.pc.post('/api/accounting/parties', {'op_id': uuid4().hex,
            'name': 'Synthetic customer', 'kind': 'customer', 'contact': 'Only contact'})[1]
        self.pc.post('/api/accounting/parties/link', {'op_id': uuid4().hex,
            'source_value': 'Synthetic customer', 'party_id': party['id']})
        resolved = self.create('INV-REVIEWED', 4000, income_account_id=income['id'])
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            posted = [row for row in self.journals(conn)
                      if row['source_kind'] == 'invoice' and row['source_id'] == resolved]
            self.assertFalse(posted[0]['needs_review'], 'reviewed income and party clear the flag')
        self.assertEqual(self.receipt(resolved, 4000)[0], 200)
        self.status(resolved, 'paid', 4000, 0)

    def test_party_ledger_shows_invoice_and_receipt_once(self):
        invoice = self.create()
        self.assertEqual(self.receipt(invoice, 2500)[0], 200)
        state = self.pc.get('/api/accounting/state')[1]
        rows = self.pc.get('/api/accounting/party-ledger')[1]['rows']
        invoice_rows = [row for row in rows if row['source_id'] == invoice]
        self.assertEqual(len(invoice_rows), 1)
        self.assertEqual(invoice_rows[0]['kind'], 'invoice')
        receipts = [row for row in rows if row['kind'] == 'receipt']
        self.assertEqual(len(receipts), 1)
        self.assertEqual(receipts[0]['amount'], 2500)
        self.assertTrue(invoice_rows[0]['posted'] and receipts[0]['posted'])

    def test_edit_unlink_and_archive_preserve_posted_financial_record(self):
        invoice = self.create(amount=5000)
        applied = self.receipt(invoice, 1250)[1]['receipt_id']
        before = self.ledger()
        current = self.row(invoice)

        def apply(action, **data):
            return self.pc.post('/api/receivables/' + action + '?ledger=' + self.lid,
                                {'op_id': uuid4().hex, 'invoice_id': invoice, **data})

        def edit(amount, revision):
            return apply('edit', party=current['party'], reference=current['reference'],
                         description='Updated invoice', invoice_date=current['invoice_date'],
                         due_date=current['due_date'], amount=amount, revision=revision)

        self.assertEqual(edit(1000, current['revision'])[0], 400, 'cannot reduce below received')
        self.assertEqual(edit(4500, current['revision'])[0], 200)
        self.assertEqual(edit(4000, current['revision'] + 5)[0], 400, 'stale revision rejected')
        self.assertEqual(apply('archive', confirmed=True)[0], 400, 'cannot archive a settled invoice')
        self.assertEqual(apply('unlink', receipt_id=applied, reason='')[0], 400)

        correction = {'op_id': uuid4().hex, 'invoice_id': invoice, 'receipt_id': applied,
                      'reason': 'This receipt belongs to a separate invoice'}
        route = '/api/receivables/unlink?ledger=' + self.lid
        code, corrected, _ = self.pc.post(route, correction)
        self.assertEqual(code, 200, corrected)
        self.assertEqual(self.pc.post(route, correction)[1], corrected, 'replay is stable')
        self.status(invoice, 'unpaid', 0, 4500)
        self.assertTrue(self.row(invoice)['receipts'][0]['unlinked_at'])

        self.assertEqual(apply('archive', confirmed=True)[0], 200)
        self.assertEqual(self.row(invoice)['status'], 'archived')
        self.assertEqual(self.receipt(invoice, 500)[0], 400, 'archived invoice cannot settle')
        self.assertEqual(self.ledger(), before)

        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertIn('invoice_correction', kinds)
            self.assertIn('receipt_unlink', kinds)
            lines = conn.execute('SELECT sum(debit) d,sum(credit) c FROM journal_lines').fetchone()
            self.assertEqual(lines['d'], lines['c'])

    def test_racing_receipts_cannot_overpay(self):
        invoice = self.create(amount=3000)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(
                lambda amt: self.pc.post(self.settle, {
                    'op_id': uuid4().hex, 'invoice_id': invoice, 'amount': amt,
                    'receipt_date': '2026-11-09', 'reference': 'R'})[0],
                [2000, 2000]))
        self.assertEqual(sorted(replies), [200, 400])
        self.status(invoice, 'partial', 2000, 1000)

    def test_verified_schema_upgrade_preserves_history_and_aborts_on_backup_failure(self):
        from unittest.mock import patch
        from test_v23 import jpeg

        expense = add(self.pc, self.lid, 'Original unrelated expense', 450, voucher='V3')
        data = jpeg()
        status, receipt, _ = self.pc.post('/api/expense/' + expense + '/attachments', raw=data,
            headers={'X-Filename': 'original.jpg', 'Content-Type': 'image/jpeg'})
        self.assertEqual(status, 201, receipt)
        before = self.ledger()
        app = self.pc.app
        with app.store.connect(app.DB) as conn:
            for table in ('receivable_operations', 'receivable_receipts', 'receivable_invoices'):
                conn.execute('DROP TABLE IF EXISTS ' + table)
            conn.execute('PRAGMA user_version=8')
        with patch.object(app, 'safety_backup', side_effect=app.backup.BackupError('Synthetic disk failure')):
            app.setup()
        self.assertIn('Synthetic disk failure', app.SAFE_MODE)
        with app.store.connect(app.DB) as conn:
            self.assertEqual(conn.execute('PRAGMA user_version').fetchone()[0], 8)
            self.assertIsNone(conn.execute("SELECT 1 FROM sqlite_master WHERE name='receivable_invoices'").fetchone())
        app.setup()
        self.assertIsNone(app.SAFE_MODE)
        with app.store.connect(app.DB) as conn:
            self.assertEqual(conn.execute('PRAGMA user_version').fetchone()[0], app.store.SCHEMA_VERSION)
        pre_upgrade, = app.SAFETY.glob('Before migration from data v8 *.kbackup')
        code, verified, _ = self.pc.post('/api/backup/verify', {'path': str(pre_upgrade)})
        self.assertEqual(code, 200, verified)
        self.assertTrue(verified['ok'])
        self.assertEqual(verified['counts']['expenses'], 1)
        self.assertEqual(self.ledger(), before)
        self.assertEqual(self.pc.get('/api/attachment/' + receipt['id'])[1], data)
        self.assertEqual(self.invoices(), [])

    def test_encrypted_replace_preserves_invoice_receipt_and_retry_identity(self):
        invoice = self.create(amount=3000)
        retry = self.new_receipt(invoice, 1750)
        applied = self.pc.post(self.settle, retry)[1]
        books = self.ledger()
        expected = self.invoices()
        password = 'Synthetic Receivable Backup Only'
        code, backup, _ = self.pc.post('/api/backup/save', {
            'folder': str(self.pc.home / 'backups-test'), 'password': password})
        self.assertEqual(code, 200, backup)
        self.assertTrue(backup['encrypted'])
        code, verified, _ = self.pc.post('/api/backup/verify', {'path': backup['path'], 'password': password})
        self.assertEqual(code, 200, verified)
        self.assertTrue(verified['ok'])
        self.assertEqual(self.receipt(invoice, 500)[0], 200)
        code, locked, _ = self.pc.post('/api/restore/inspect-path', {'path': backup['path']})
        self.assertEqual(code, 200, locked)
        self.assertTrue(locked['needs_password'])
        code, inspected, _ = self.pc.post('/api/restore/unlock', {'token': locked['token'], 'password': password})
        self.assertEqual(code, 200, inspected)
        code, restored, _ = self.pc.post('/api/restore/apply', {'token': inspected['token'], 'mode': 'replace'})
        self.assertEqual(code, 200, restored)
        self.assertEqual(self.invoices(), expected)
        self.assertEqual(self.ledger(), books)
        self.assertEqual(self.pc.post(self.settle, retry)[1], applied, 'retry identity survives replace')
        self.assertEqual(self.ledger(), books)

    def test_merge_opt_in_retries_and_preserves_local_invoice_on_conflict(self):
        folder = str(self.pc.home / 'merge-fixtures')
        baseline = self.pc.post('/api/backup/save', {'folder': folder})[1]['path']
        invoice = self.create()
        retry = self.new_receipt(invoice, 2500)
        applied = self.pc.post(self.settle, retry)[1]
        before = self.ledger()
        incoming = self.pc.post('/api/backup/save', {'folder': folder})[1]['path']

        def inspect(backup):
            code, result, _ = self.pc.post('/api/restore/inspect-path', {'path': backup})
            self.assertEqual(code, 200, result)
            return result

        def restore(preview, mode, include=False):
            code, result, _ = self.pc.post('/api/restore/apply', {
                'token': preview['token'], 'mode': mode, 'include_receivables': include})
            self.assertEqual(code, 200, result)
            return result

        restore(inspect(baseline), 'replace')
        self.assertEqual(self.invoices(), [])
        preview = inspect(incoming)
        self.assertEqual(preview['plan']['receivables'], {'invoices': 1, 'receipts': 1, 'shared_ids': 0})
        restore(preview, 'merge')
        self.assertEqual(self.invoices(), [])
        self.assertEqual(self.ledger()['total'], before['total'])

        result = restore(inspect(incoming), 'merge', True)
        self.assertEqual((result['receivables_added'], result['receivable_receipts_added']), (1, 1))
        row = self.status(invoice, 'partial', 2500, 7500)
        self.assertEqual(row['receipts'][0]['id'], applied['receipt_id'])
        self.assertEqual(self.pc.post(self.settle, retry)[1], applied)
        repeated = restore(inspect(incoming), 'merge', True)
        self.assertEqual((repeated['receivables_added'], repeated['receivables_already_here']), (0, 1))
        self.assertEqual(len(self.invoices()), 1)
        self.assertEqual(len([r for r in self.pc.get(self.route)[1]['items'][0]['receipts'] if not r['unlinked_at']]), 1)

        edited = {key: row[key] for key in ('party', 'reference', 'description', 'invoice_date', 'due_date', 'amount', 'revision')}
        edited.update({'op_id': uuid4().hex, 'invoice_id': invoice, 'amount': 9000})
        self.assertEqual(self.pc.post('/api/receivables/edit?ledger=' + self.lid, edited)[0], 200)
        result = restore(inspect(incoming), 'merge', True)
        self.assertEqual((result['receivables_added'], result['receivables_conflicted']), (0, 1))
        self.status(invoice, 'partial', 2500, 6500)
        self.assertEqual(len(self.pc.get(self.route)[1]['items'][0]['receipts']), 1)


    def test_aging_buckets_and_statement_export(self):
        from datetime import date, timedelta
        today = date(2026, 11, 20)
        # reviewed income account + linked party so invoices are not flagged needs_review
        income = next(row for row in self.pc.get('/api/accounting/state')[1]['accounts']
                      if row.get('system_key') == 'other_income')
        party = self.pc.post('/api/accounting/parties', {'op_id': uuid4().hex,
                             'name': 'Aging customer party'})[1]
        self.pc.post('/api/accounting/parties/link', {'op_id': uuid4().hex,
                     'source_value': 'Aging customer', 'party_id': party['id']})

        def mk(due, ref, amount=1000, party_name='Aging customer', income_id=income['id'], **extra):
            payload = {'op_id': uuid4().hex, 'party': party_name, 'reference': ref,
                       'description': 'Invoice ' + ref, 'invoice_date': '2026-01-01',
                       'amount': amount, **extra}
            if income_id:
                payload['income_account_id'] = income_id
            if due is not False:
                payload['due_date'] = due
            status, result, _ = self.pc.post(self.route, payload)
            self.assertEqual(status, 200, result)
            return result['invoice_id']

        mk((today - timedelta(days=5)).isoformat(), 'I0', 1000)
        mk((today - timedelta(days=31)).isoformat(), 'I31', 2000)
        mk((today - timedelta(days=61)).isoformat(), 'I61', 3000)
        mk((today - timedelta(days=91)).isoformat(), 'I90', 4000)
        mk(False, 'INODUE', 500)
        mk((today + timedelta(days=10)).isoformat(), 'IFUT', 600)
        paid = mk((today - timedelta(days=10)).isoformat(), 'IPAID', 700)
        code, rec, _ = self.receipt(paid, 700)
        self.assertEqual(code, 200, rec)
        archived = mk((today - timedelta(days=10)).isoformat(), 'IARCH', 800)
        self.pc.post('/api/receivables/archive?ledger=' + self.lid, {'op_id': uuid4().hex, 'invoice_id': archived, 'confirmed': True})
        # needs_review (income not set) must be disclosed separately, not aged
        review_inv = mk((today - timedelta(days=10)).isoformat(), 'IREV', 900, income_id=None)

        code, aging, _ = self.pc.get('/api/receivables/aging?ledger=' + self.lid + '&as_of=' + today.isoformat())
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
        rev = next(i for i in aging['items'] if i['id'] == review_inv)
        self.assertEqual(rev['bucket'], 'needs_review')
        self.assertEqual(rev['outstanding'], 900)
        self.assertEqual(aging['total_outstanding'], 11100)
        self.assertEqual(aging['total_count'], 7)

        code, parties, _ = self.pc.get('/api/receivables/statement-parties?ledger=' + self.lid)
        self.assertEqual(code, 200, parties)
        party_row = next(p for p in parties['items'] if p['party'] == 'Aging customer')
        self.assertEqual(party_row['party_id'], party['id'])
        code, data, _ = self.pc.get('/api/receivables/statement?ledger=' + self.lid + '&party=Aging%20customer&format=xlsx')
        self.assertEqual(code, 200)
        self.assertEqual(data[:2], b'PK')
        code, data, _ = self.pc.get('/api/receivables/statement?ledger=' + self.lid + '&party=Aging%20customer&format=pdf')
        self.assertEqual(code, 200)
        self.assertTrue(data.startswith(b'%PDF'))
        code, _, _ = self.pc.get('/api/receivables/statement?ledger=' + self.lid + '&party=Nobody&format=xlsx')
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
