"""Regressions for the deep-audit data findings (C1 legacy snapshots, H13, L1-L5).

Disposable data only; every Env has its own temporary folder.
"""
import hashlib
import io
import json
import os
import shutil
import sqlite3
import sys
import unittest
from pathlib import Path

from test_backend import Env, add
from test_v23 import png


def history_restore(env, action, entity, entity_id):
    st, result, _ = env.get('/api/history')
    assert st == 200, result
    hid = max(int(h['id']) for h in result['items']
              if h['action'] == action and h['entity'] == entity and h['entity_id'] == entity_id)
    return hid


class LegacyRegisterSnapshot(unittest.TestCase):
    """C1: a register deleted before the fix stored raw rows (no note/supplier keys).
    Restoring it must keep the metadata that is still saved, not erase it."""

    def test_restore_of_raw_row_snapshot_keeps_saved_note_and_supplier(self):
        e = Env('legacy-snapshot')
        self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Legacy plot', 'type': 'plot'})[1]['id']
        eid = add(e, lid, 'Cement', 3500, note='Paid in cash\nline 2',
                  supplier={'name': 'Ram Traders'}, qty=10, rate=350, rate_basis=1,
                  plot_acquisition=True)
        # Delete the register exactly as 2.8.1 and earlier did: raw expense rows only.
        store = e.app.store
        with e.app.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            led = store.get_ledger(c, lid)
            items = [dict(r) for r in c.execute('SELECT * FROM expenses WHERE ledger_id=?', (lid,))]
            c.execute('DELETE FROM expenses WHERE ledger_id=?', (lid,))
            c.execute('DELETE FROM ledgers WHERE id=?', (lid,))
            store.hist(c, 'delete', 'ledger', lid, lid, 'Register deleted', before={'ledger': led, 'expenses': items})
        hid = history_restore(e, 'delete', 'ledger', lid)
        st, r, _ = e.post(f'/api/history/{hid}/restore')
        self.assertEqual(st, 200, r)
        item = next(x for x in e.get('/api/ledger/' + lid)[1]['items'] if x['id'] == eid)
        self.assertEqual(item['note'], 'Paid in cash\nline 2')
        self.assertEqual(item['supplier'], {'name': 'Ram Traders'})
        self.assertEqual(item['rate_basis'], 1)
        self.assertTrue(item['plot_acquisition'])


class DamagedReceiptRestore(unittest.TestCase):
    """H13: this PC's own receipt is damaged but keeps its size. Restoring a good
    backup must repair it (the safety backup used to refuse and block the restore)."""

    def make(self):
        e = Env('damaged-receipt')
        self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Plot', 'type': 'plot'})[1]['id']
        eid = add(e, lid, 'Cement', 100)
        raw = png()
        st, att, _ = e.req('POST', '/api/expense/' + eid + '/attachments', raw=raw, headers={
            'Content-Type': 'application/octet-stream', 'X-Filename': 'receipt.png'})
        self.assertEqual(st, 201, att)
        st, saved, _ = e.post('/api/backup/save', {'folder': str(e.home / 'bk')})
        self.assertEqual(st, 200, saved)
        f = e.app.attachments.file_path(att['sha256'], '.png', e.app.ATTACH)
        f.write_bytes(bytes(len(raw)))
        return e, saved, f, raw, att['sha256']

    def check(self, mode):
        e, saved, f, raw, sha = self.make()
        st, ins, _ = e.post('/api/restore/inspect-path', {'path': saved['path']})
        self.assertEqual(st, 200, ins)
        st, res, _ = e.post('/api/restore/apply', {'token': ins['token'], 'mode': mode})
        self.assertEqual(st, 200, res)
        self.assertEqual(res['receipts_repaired'], 1)
        self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(), sha)
        self.assertEqual(e.get('/api/attachments/check?deep=1')[1]['problems'], [])
        kept = list(e.app.SAFETY.glob('Damaged receipts */*.png'))
        self.assertEqual([p.read_bytes() for p in kept], [bytes(len(raw))], 'damaged bytes are kept aside')

    def test_replace_repairs_this_pcs_damaged_receipt(self):
        self.check('replace')

    def test_merge_repairs_this_pcs_damaged_receipt(self):
        self.check('merge')


class MergeCountsAndTimestamps(unittest.TestCase):
    def test_merge_reports_entry_count_and_keeps_updated_at(self):
        a = Env('merge-src')
        self.addCleanup(a.close)
        lid = a.post('/api/ledgers', {'name': 'Plot', 'type': 'plot'})[1]['id']
        e1 = add(a, lid, 'Cement', 3600, qty=10, rate=360, rate_basis=1)
        add(a, lid, 'Sand', 500)
        st, r, _ = a.put('/api/expense/' + e1, {'ledger_id': lid, 'date': '2026-11-01', 'description': 'Cement edited',
                                                'amount': 3600, 'qty': 10, 'rate': 360, 'rate_basis': 1})
        self.assertEqual(st, 200, r)
        acct = a.get('/api/accounting/state')[1]
        aid = next(x['id'] for x in acct['accounts'] if not x.get('grouping') and x.get('account_type') == 'expense')
        st, r, _ = a.put('/api/plot-budget?ledger=' + lid, {'scope': 'head', 'account_id': aid, 'budget': 50000})
        self.assertEqual(st, 200, r)
        st, b, _ = a.post('/api/backup/save', {'folder': str(a.home / 'bk')})
        self.assertEqual(st, 200, b)
        with sqlite3.connect(a.home / 'kharchabook.sqlite3') as c:
            stamp = c.execute('SELECT updated_at FROM expenses WHERE id=?', (e1,)).fetchone()[0]
        self.assertTrue(stamp)
        t = Env('merge-dst')
        self.addCleanup(t.close)
        st, ins, _ = t.post('/api/restore/inspect-path', {'path': b['path']})
        self.assertEqual(st, 200, ins)
        st, res, _ = t.post('/api/restore/apply', {'token': ins['token'], 'mode': 'merge'})
        self.assertEqual(st, 200, res)
        self.assertEqual(res['added'], 2)  # L1: a number, not the head-budget dict
        with sqlite3.connect(t.home / 'kharchabook.sqlite3') as c:
            line = c.execute("SELECT summary FROM history WHERE entity='backup' AND action='import' ORDER BY id DESC").fetchone()[0]
            merged = c.execute('SELECT updated_at FROM expenses WHERE id=?', (e1,)).fetchone()[0]
        self.assertIn('2 entries added', line)
        self.assertEqual(merged, stamp)  # L5


class FilteredExportNote(unittest.TestCase):
    def test_filtered_export_keeps_note_when_rate_basis_columns_exist(self):
        from openpyxl import load_workbook
        e = Env('filtered-note')
        self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Plot', 'type': 'plot'})[1]['id']
        add(e, lid, 'Cement', 3600, qty=10, rate=360, rate_basis=1)
        add(e, lid, 'Sand', 500)
        st, x, _ = e.get('/export.xlsx?ledger=%s&q=Cement' % lid)
        self.assertEqual(st, 200)
        header = [c.value for c in load_workbook(io.BytesIO(x)).active[2]]
        self.assertIn('Rate basis', header)
        self.assertTrue(any(str(v or '').startswith('Filtered') for v in header), header)


class SafeModeReplaceEpoch(unittest.TestCase):
    """L3: Replace from the damaged-database screen must tell phones the PC data was replaced."""

    def test_safe_mode_replace_bumps_sync_epoch(self):
        a = Env('safe-epoch')
        home = a.home
        lid = a.post('/api/ledgers', {'name': 'Home', 'type': 'general'})[1]['id']
        add(a, lid, 'Milk', 450)
        bk = a.post('/api/backup/save', {'folder': str(home / 'out')})[1]['path']
        before = a.app.SYNC.epoch()
        keep = os.environ.get('KB_KEEP_TEST_HOME')
        os.environ['KB_KEEP_TEST_HOME'] = '1'
        try:
            a.close()
        finally:
            if keep is None:
                os.environ.pop('KB_KEEP_TEST_HOME', None)
            else:
                os.environ['KB_KEEP_TEST_HOME'] = keep
        self.addCleanup(shutil.rmtree, home, True)
        db = home / 'kharchabook.sqlite3'
        for ext in ('-wal', '-shm'):
            Path(str(db) + ext).unlink(missing_ok=True)
        data = bytearray(db.read_bytes())
        data[100:3000] = b'\x07' * 2900
        db.write_bytes(bytes(data))
        os.environ['KHARCHABOOK_HOME'] = str(home)
        b = Env.__new__(Env)
        for m in ('app', 'store', 'backup', 'importer', 'lan', 'report_pdf', 'ledger_excel', 'attachments', 'updates',
                  'project_file', 'bill_book', 'sync', 'recovery', 'expense_templates'):
            sys.modules.pop(m, None)
        import app
        b.app = app
        b.home = home
        app.setup()
        self.assertTrue(app.SAFE_MODE)
        b.start()
        self.addCleanup(b.close)
        tok = b.upload('/api/restore/inspect', bk)[1]['token']
        st, r, _ = b.post('/api/restore/apply', {'token': tok, 'mode': 'replace'})
        self.assertEqual(st, 200, r)
        self.assertEqual(app.SYNC.epoch(), before + 1)
        self.assertIn('restore', app.SYNC.cfg().get('epoch_reason', ''))


class ReceiptChunkWithoutSyncTables(unittest.TestCase):
    """L4: a database without sync tables (restored or never synced) must answer a
    receipt chunk without crashing. Since 2.8.16 a paired phone may add a receipt to a computer entry, so it is taken."""

    def setUp(self):
        import importlib
        from test_sync import Phone
        self.e = Env('relay-no-ops')
        self.addCleanup(self.e.close)
        import relay_worker
        self.relay_worker = importlib.reload(relay_worker)
        self.e.app.update_settings(lambda s: s.setdefault('lan', {}).update(enabled=True))
        self.lid = self.e.post('/api/ledgers', {'name': 'Plot', 'type': 'plot'})[1]['id']
        self.eid = add(self.e, self.lid, 'PC entry', 100)
        self.phone = Phone(self.e)
        self.assertEqual(self.phone.pair()[0], 200)
        with sqlite3.connect(self.e.home / 'kharchabook.sqlite3') as c:
            c.execute('DROP TABLE IF EXISTS sync_ops')
            c.execute('DROP TABLE IF EXISTS sync_vouchers')

    def blob(self, index=0):
        import base64
        import uuid
        data = png()
        return {'att_id': uuid.uuid4().hex, 'expense_id': self.eid, 'sha256': hashlib.sha256(data).hexdigest(),
                'size': len(data), 'name': 'r.png', 'index': index, 'total': 1,
                'data': base64.b64encode(data).decode()}

    def test_relay_receipt_chunk_is_answered_not_crashed(self):
        import uuid
        sync = self.e.app.sync
        oid = uuid.uuid4().hex
        ctx = (self.phone.id + '|' + oid).encode()
        sealed = sync.seal(self.phone.key, {'op_id': oid, 'kind': 'receipt_chunk', 'blob': self.blob()},
                           b'kbrelay1|operation|' + ctx)
        out = self.relay_worker.consume_operation(self.e.app.SYNC, self.phone.id, oid, json.dumps(sealed).encode())
        result = sync.unseal(self.phone.key, json.loads(out), b'kbrelay1|result|' + ctx)
        self.assertEqual(result['status'], 'ok', result)

    def test_direct_receipt_chunk_is_answered_not_crashed(self):
        st, r = self.phone.call('blob', self.blob())
        self.assertEqual(st, 200, r)
        self.assertEqual(r['status'], 'ok', r)


if __name__ == '__main__':
    unittest.main()
