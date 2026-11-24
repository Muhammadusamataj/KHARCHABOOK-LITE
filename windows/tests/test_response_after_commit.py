"""Regression: HTTP success must not be written before SQLite commits.

The upload routes previously called self.send(...) inside `with connection() as c:`.
store.Conn.__exit__ commits only when that block ends, so a client could be told a
receipt was saved while a second connection still saw the pre-commit state. These
tests patch Handler.send and read from a fresh connection at the moment the response
is written. They also simulate a failed commit and assert that no 2xx is emitted.
Disposable homes/ports only; no existing assertion or fixture is weakened.
"""
import hashlib
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from test_backend import Env
from test_v23 import jpeg, png


class FailingCommit:
    """Context manager that runs the route body but fails before its commit."""

    def __init__(self, factory):
        self.factory = factory
        self.conn = None

    def __enter__(self):
        self.conn = self.factory()
        return self.conn.__enter__()

    def __exit__(self, *exc):
        try:
            self.conn.rollback()
        finally:
            self.conn.close()
        raise OSError('simulated commit failure')


class ResponseAfterCommit(unittest.TestCase):
    def setUp(self):
        self.envs = []

    def tearDown(self):
        for e in self.envs:
            try:
                e.close()
            except Exception:
                pass

    def env(self, name):
        e = Env(name)
        self.envs.append(e)
        return e

    def test_shared_bill_upload_replay_replace_and_sha_are_committed_at_response(self):
        e = self.env('commit-shared-bill')
        lid = e.post('/api/ledgers', {'name': 'Commit Shared', 'type': 'general'})[1]['id']
        gid = uuid.uuid4().hex
        code, saved, _ = e.post('/api/expenses/batch', {
            'ledger_id': lid, 'date': '2026-11-15', 'voucher': 'COMMIT-1',
            'lines': [{'description': 'Cement', 'amount': 1000, 'category': 'Material'}],
            'group': {'id': gid},
        })
        self.assertEqual(code, 200, saved)

        app = e.app
        original_send = app.Handler.send
        observed = []
        path = '/api/purchase-group/' + gid + '/bill'
        aid = uuid.uuid4().hex
        replace_path = None

        def guard(handler, status, data, *args, **kwargs):
            method = getattr(handler, 'command', '')
            request_path = getattr(handler, 'path', '')
            if method == 'POST' and request_path == path:
                with app.connection() as c:
                    group = app.purchase_groups.get(c, gid) or {}
                    rows = c.execute(
                        'SELECT count(*) FROM attachments WHERE expense_id=?',
                        ('group:' + gid,)).fetchone()[0]
                observed.append(('upload', status, bool(group.get('attachment_id')), rows))
            elif method == 'POST' and request_path == replace_path and isinstance(data, dict):
                with app.connection() as c:
                    group = app.purchase_groups.get(c, gid) or {}
                    new = app.attachments.get(c, data['id'])
                    old = app.attachments.get(c, aid, include_deleted=True)
                observed.append(('replace', status,
                                 group.get('attachment_id') == data['id'],
                                 bool(new and new['sha256'] == data['sha256']),
                                 bool(old and old.get('deleted_at'))))
            return original_send(handler, status, data, *args, **kwargs)

        raw = jpeg(seed=11)
        raw_sha = hashlib.sha256(raw).hexdigest()
        headers = {
            'Content-Type': 'application/octet-stream',
            'X-Filename': 'committed.jpg',
            'X-Attachment-Id': aid,
        }
        with patch.object(app.Handler, 'send', new=guard):
            status, result, _ = e.req('POST', path, raw=raw, headers=headers)
            self.assertEqual(status, 201, result)
            replay_status, replay, _ = e.req('POST', path, raw=raw, headers=headers)
            self.assertEqual(replay_status, 200, replay)
            replace_path = '/api/attachment/' + aid + '/replace'
            new_raw = png(seed=21)
            new_sha = hashlib.sha256(new_raw).hexdigest()
            replace_status, replaced, _ = e.req('POST', replace_path, raw=new_raw, headers={
                'Content-Type': 'application/octet-stream',
                'X-Filename': 'committed.png',
            })
            self.assertEqual(replace_status, 201, replaced)

        self.assertEqual(observed[0], ('upload', 201, True, 1), observed)
        self.assertEqual(observed[1], ('upload', 200, True, 1), observed)
        self.assertEqual(observed[2], ('replace', 201, True, True, True), observed)
        self.assertEqual(result['id'], aid)
        self.assertEqual(result['sha256'], raw_sha)
        self.assertTrue(replay['replayed'])
        self.assertEqual(replay['id'], aid)
        self.assertEqual(replay['sha256'], raw_sha)
        self.assertEqual(replaced['sha256'], new_sha)
        self.assertNotEqual(replaced['id'], aid)
        follow = e.get(path)
        self.assertEqual(follow[0], 200)
        self.assertEqual([x['sha256'] for x in follow[1]['items']], [new_sha])
        self.assertEqual(e.get('/api/attachment/' + replaced['id'])[1], new_raw)

    def test_unpaid_bill_receipt_upload_and_replay_are_committed_at_response(self):
        e = self.env('commit-bill-receipt')
        lid = e.post('/api/ledgers', {'name': 'Commit Bill', 'type': 'general'})[1]['id']
        bill = e.post('/api/payables?ledger=' + lid, {
            'op_id': uuid.uuid4().hex,
            'party': 'Synthetic Supplier',
            'reference': 'INV-COMMIT',
            'description': 'Steel',
            'invoice_date': '2026-11-20',
            'amount': 30000,
        })[1]['bill_id']

        app = e.app
        original_send = app.Handler.send
        observed = []
        path = '/api/payables/' + bill + '/attachment'

        def guard(handler, status, data, *args, **kwargs):
            if getattr(handler, 'command', '') == 'POST' and getattr(handler, 'path', '') == path:
                with app.connection() as c:
                    rows = len(app.payables.bill_receipts(c, bill))
                observed.append((status, rows))
            return original_send(handler, status, data, *args, **kwargs)

        raw = jpeg(seed=12)
        raw_sha = hashlib.sha256(raw).hexdigest()
        with patch.object(app.Handler, 'send', new=guard):
            status, result, _ = e.req('POST', path, raw=raw, headers={
                'Content-Type': 'application/octet-stream',
                'X-Filename': 'committed-bill.jpg',
            })
            self.assertEqual(status, 201, result)
            replay_status, replay, _ = e.req('POST', path, raw=raw, headers={
                'Content-Type': 'application/octet-stream',
                'X-Filename': 'committed-bill.jpg',
            })
            self.assertEqual(replay_status, 200, replay)

        self.assertEqual(observed, [(201, 1), (200, 1)], observed)
        self.assertEqual(result['sha256'], raw_sha)
        self.assertTrue(replay['replayed'])
        self.assertEqual(replay['id'], result['id'])
        self.assertEqual(replay['sha256'], raw_sha)
        items = e.get('/api/payables/' + bill + '/attachments')[1]['items']
        self.assertEqual([x['sha256'] for x in items], [raw_sha])
        self.assertEqual(e.get('/api/attachment/' + result['id'])[1], raw)

    def test_expense_and_batch_writes_are_committed_when_response_is_sent(self):
        e = self.env('commit-expense')
        lid = e.post('/api/ledgers', {'name': 'Commit Expense', 'type': 'general'})[1]['id']
        app = e.app
        original_send = app.Handler.send
        observed = []
        edited_id = None

        def guard(handler, status, data, *args, **kwargs):
            nonlocal edited_id
            method = getattr(handler, 'command', '')
            path = getattr(handler, 'path', '')
            if method == 'POST' and path == '/api/expenses' and isinstance(data, dict) and data.get('id'):
                with app.connection() as c:
                    rows = c.execute('SELECT count(*) FROM expenses WHERE id=?', (data['id'],)).fetchone()[0]
                observed.append(('expense', rows))
            elif method == 'POST' and path == '/api/expenses/batch' and isinstance(data, dict) and data.get('ids'):
                with app.connection() as c:
                    stored = {r[0] for r in c.execute('SELECT id FROM expenses')}
                observed.append(('batch', sum(1 for x in data['ids'] if x in stored)))
            elif method == 'PUT' and edited_id and path == '/api/expense/' + edited_id:
                with app.connection() as c:
                    amount = c.execute('SELECT amount FROM expenses WHERE id=?', (edited_id,)).fetchone()[0]
                observed.append(('edit', amount))
            return original_send(handler, status, data, *args, **kwargs)

        with patch.object(app.Handler, 'send', new=guard):
            status, one, _ = e.post('/api/expenses', {
                'ledger_id': lid, 'date': '2026-11-15', 'description': 'First',
                'amount': 100, 'voucher': 'C-1',
            })
            self.assertEqual(status, 200, one)
            edited_id = one['id']
            status, edited, _ = e.put('/api/expense/' + edited_id, {
                'ledger_id': lid, 'date': '2026-11-15', 'description': 'First',
                'amount': 125, 'voucher': 'C-1',
            })
            self.assertEqual(status, 200, edited)
            status, batch, _ = e.post('/api/expenses/batch', {
                'ledger_id': lid, 'date': '2026-11-16', 'voucher': 'C-2',
                'lines': [{'description': 'Second', 'amount': 200, 'category': 'Material'}],
            })
            self.assertEqual(status, 200, batch)

        self.assertIn(('expense', 1), observed, observed)
        self.assertIn(('edit', 125), observed, observed)
        self.assertIn(('batch', len(batch['ids'])), observed, observed)

    def test_commit_failure_never_emits_a_success_response(self):
        e = self.env('commit-failure')
        app = e.app
        real_connection = app.connection
        original_send = app.Handler.send
        seen = []

        def guard(handler, status, data, *args, **kwargs):
            seen.append(status)
            return original_send(handler, status, data, *args, **kwargs)

        lid = e.post('/api/ledgers', {'name': 'Commit Failure', 'type': 'general'})[1]['id']
        gid = uuid.uuid4().hex
        e.post('/api/expenses/batch', {
            'ledger_id': lid, 'date': '2026-11-15', 'voucher': 'COMMIT-FAIL',
            'lines': [{'description': 'Cement', 'amount': 1000, 'category': 'Material'}],
            'group': {'id': gid},
        })
        bill = e.post('/api/payables?ledger=' + lid, {
            'op_id': uuid.uuid4().hex, 'party': 'Synthetic Supplier',
            'reference': 'INV-FAIL', 'description': 'Steel',
            'invoice_date': '2026-11-20', 'amount': 30000,
        })[1]['bill_id']

        with patch.object(app, 'connection', lambda: FailingCommit(real_connection)), \
                patch.object(app.Handler, 'send', new=guard):
            status, result, _ = e.req('POST', '/api/purchase-group/' + gid + '/bill',
                                      raw=jpeg(seed=31), headers={
                                          'Content-Type': 'application/octet-stream',
                                          'X-Filename': 'fail.jpg',
                                      })
            self.assertEqual(status, 500, result)
            self.assertIn('simulated commit failure', str(result))
            status2, result2, _ = e.req('POST', '/api/payables/' + bill + '/attachment',
                                        raw=jpeg(seed=32), headers={
                                            'Content-Type': 'application/octet-stream',
                                            'X-Filename': 'fail-bill.jpg',
                                        })
            self.assertEqual(status2, 500, result2)
            self.assertIn('simulated commit failure', str(result2))

        self.assertEqual(seen, [500, 500], 'no 2xx may be sent when commit fails')
        with real_connection() as c:
            group = app.purchase_groups.get(c, gid) or {}
            self.assertIsNone(group.get('attachment_id'))
            self.assertEqual(c.execute(
                'SELECT count(*) FROM attachments WHERE expense_id=?',
                ('group:' + gid,)).fetchone()[0], 0)
            self.assertEqual(app.payables.bill_receipts(c, bill), [])


if __name__ == '__main__':
    unittest.main()
