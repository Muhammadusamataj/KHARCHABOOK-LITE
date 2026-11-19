import unittest
import test_sync
from test_backend import Env


class RateBasis(unittest.TestCase):
    def test_sync_legacy_and_current(self):
        lab = test_sync.Sync()
        lab.setUp()
        self.addCleanup(lab.tearDown)
        p, lid = lab.p, lab.plot
        op = p.create(lid, 'Steel', 161000, qty=7000, rate=23000, rate_basis=1000)
        first = p.push([op])[0]
        self.assertEqual(first['status'], 'ok')
        self.assertEqual(p.push([op])[0], {**first, 'replayed': True})
        self.assertTrue(p.push([{**op, 'op_id': test_sync.uid()}])[0]['already'])
        old = p.call('pull')[1]['changed'][lid][0]
        row = p.call('pull', {'rate_basis': True})[1]['changed'][lid][0]
        self.assertEqual((old['amount'], old['rate']), (161000, None))
        self.assertEqual((row['rate'], row['rate_basis']), (23000, 1000))
        edit = {'kind': 'edit', 'id': row['id'], 'revision': row['revision'],
                'epoch': lab.app.SYNC.epoch(), 'baseline': row}
        result = p.push([{**edit, 'op_id': test_sync.uid(), 'patch': {'amount': 1}}])[0]
        self.assertNotEqual(result['status'], 'ok')
        result = p.push([{**edit, 'op_id': test_sync.uid(), 'patch': {'rate_basis': 1000, 'description': 'Steel revised'}}])[0]
        self.assertEqual(result['status'], 'ok', result)
        after = lab.ledger(lid)['items'][0]
        self.assertEqual((after['amount'], after['rate_basis'], after['created_at'], after['voucher']),
                         (161000, 1000, row['created_at'], row['voucher']))

    def test_manual_excel_and_backup(self):
        e = Env('kb22-source')
        self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Disposable', 'type': 'plot'})[1]['id']
        data = {'ledger_id': lid, 'date': '2026-11-13', 'voucher': 'V5',
                'description': 'Steel', 'qty': 7000, 'rate': 23000,
                'rate_basis': 1000, 'amount': 144900,
                'discount': {'mode': 'percent', 'gross': 161000, 'value': '10'}}
        st, result, _ = e.post('/api/expenses', data)
        self.assertEqual(st, 200, result)
        self.assertEqual(e.post('/api/expenses', {**data, 'rate_basis': 0})[0], 400)
        old = {**data, 'voucher': 'V6', 'description': 'Historical', 'amount': 370}
        old.pop('rate_basis')
        old.pop('discount')
        self.assertEqual(e.post('/api/expenses', old)[0], 200)
        target = Env('kb22-excel')
        self.addCleanup(target.close)
        st, binary, _ = e.get('/export.xlsx?ledger='+lid)
        self.assertEqual(st, 200)
        xlsx = target.home/'based.xlsx'
        xlsx.write_bytes(binary)
        st, ins, _ = target.upload('/api/import/inspect', xlsx)
        self.assertEqual(st, 200, ins)
        payload = {'token': ins['token'], 'header_row': ins['detected']['header_row'],
                   'mapping': ins['detected']['mapping']}
        st, preview, _ = target.post('/api/import/preview', {**payload, 'ledger_id': ''})
        self.assertEqual(st, 200, preview)
        st, result, _ = target.post('/api/import/apply', {**payload,
            'new_ledger': {'name': 'Imported', 'type': 'plot'},
            'preview_id': preview['preview_id'], 'rows': [r['row'] for r in preview['items']]})
        self.assertEqual(st, 200, result)
        imported = target.get('/api/ledger/'+result['ledger_id'])[1]['items']
        self.check_rows(imported)
        st, saved, _ = e.post('/api/backup/save', {'folder': str(e.home/'backup')})
        self.assertEqual(st, 200, saved)
        for mode in ('replace', 'merge'):
            restored = Env('kb22-'+mode)
            self.addCleanup(restored.close)
            st, preview, _ = restored.upload('/api/restore/inspect', saved['path'])
            self.assertEqual(st, 200, preview)
            st, result, _ = restored.post('/api/restore/apply', {'token': preview['token'], 'mode': mode})
            self.assertEqual(st, 200, result)
            self.check_rows(restored.get('/api/ledger/'+lid)[1]['items'])

    def check_rows(self, rows):
        by_name = {r['description']: r for r in rows}
        steel, historical = by_name['Steel'], by_name['Historical']
        self.assertEqual((steel['voucher'], steel['amount'], steel['rate'], steel['rate_basis']),
                         ('V5', 144900, 23000, 1000))
        self.assertEqual((historical['amount'], historical['rate_basis']), (370, None))
