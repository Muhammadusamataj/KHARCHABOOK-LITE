"""Regressions for two data-safety findings confirmed on 2.7.26/2.7.27.

1. A same-size damaged receipt in the destination had to be replaced by Restore,
   not silently kept while success was reported.
2. Undo of a Merge conflict had to restore discount, supplier, rate basis and
   plot-cost classification along with the amount.

Disposable data only; no live installation, database or key is touched.
"""
import hashlib
import unittest

from test_backend import Env, add
from test_v23 import png


class RestoreReceiptIntegrity(unittest.TestCase):
    def test_replace_repairs_same_size_damaged_receipt(self):
        src = Env('restore-src')
        dst = Env('restore-dst')
        try:
            lid = src.post('/api/ledgers', {'name': 'Synthetic plot', 'type': 'plot'})[1]['id']
            eid = add(src, lid, 'Synthetic receipt', 100)
            raw = png()
            st, att, _ = src.req('POST', '/api/expense/' + eid + '/attachments', raw=raw, headers={
                'Content-Type': 'application/octet-stream', 'X-Filename': 'receipt.png'})
            self.assertEqual(st, 201, att)
            digest = hashlib.sha256(raw).hexdigest()
            st, saved, _ = src.post('/api/backup/save', {'folder': str(src.home / 'backup')})
            self.assertEqual(st, 200, saved)

            # Destination has a DIFFERENT file with exactly the same byte length.
            damaged = dst.app.attachments.file_path(att['sha256'], '.png', dst.app.ATTACH)
            damaged.parent.mkdir(parents=True, exist_ok=True)
            damaged.write_bytes(b'X' * len(raw))
            self.assertEqual(damaged.stat().st_size, len(raw))

            st, ins, _ = dst.upload('/api/restore/inspect', saved['path'])
            self.assertEqual(st, 200, ins)
            st, result, _ = dst.post('/api/restore/apply', {'token': ins['token'], 'mode': 'replace'})
            self.assertEqual(st, 200, result)
            self.assertTrue(result['ok'])
            self.assertEqual(hashlib.sha256(damaged.read_bytes()).hexdigest(), digest,
                             'the verified backup bytes must replace the damaged file')
            check = dst.get('/api/attachments/check?deep=1')[1]
            self.assertEqual(check['problems'], [], check)
        finally:
            dst.close()
            src.close()


class MergeUndoIntegrity(unittest.TestCase):
    def test_undo_merge_theirs_restores_every_entry_field(self):
        e = Env('merge-undo')
        try:
            lid = e.post('/api/ledgers', {'name': 'Synthetic plot', 'type': 'plot'})[1]['id']
            eid = add(e, lid, 'Cement', 3500, qty=10, rate=360, rate_basis=1, unit='bag',
                      discount={'mode': 'fixed', 'gross': 3600, 'value': '100'},
                      supplier={'name': 'Backup Supplier'},
                      plot_acquisition=True, note='backup note')
            st, saved, _ = e.post('/api/backup/save', {'folder': str(e.home / 'bk')})
            self.assertEqual(st, 200, saved)

            local = {'ledger_id': lid, 'date': '2026-11-01', 'description': 'Cement',
                     'amount': 4000, 'qty': 10, 'rate': 400, 'rate_basis': 1, 'unit': 'bag',
                     'discount': None, 'supplier': {'name': 'Local Supplier'},
                     'plot_acquisition': False, 'note': 'local note', 'category': 'Material'}
            st, result, _ = e.put('/api/expense/' + eid, local)
            self.assertEqual(st, 200, result)

            def entry():
                with e.app.connection() as c:
                    return e.app.store.get_expense(c, eid)

            before = entry()
            st, ins, _ = e.post('/api/restore/inspect-path', {'path': saved['path']})
            self.assertEqual(st, 200, ins)
            st, merged, _ = e.post('/api/restore/apply', {'token': ins['token'],
                                                          'mode': 'merge', 'conflicts': 'theirs'})
            self.assertEqual(st, 200, merged)
            self.assertEqual(entry()['amount'], 3500)

            st, undone, _ = e.post('/api/batch/' + merged['batch'] + '/undo')
            self.assertEqual(st, 200, undone)
            after = entry()
            keys = ('amount', 'rate', 'discount', 'supplier', 'plot_acquisition', 'note', 'rate_basis')
            self.assertEqual({k: before.get(k) for k in keys}, {k: after.get(k) for k in keys})
        finally:
            e.close()


if __name__ == '__main__':
    unittest.main()
