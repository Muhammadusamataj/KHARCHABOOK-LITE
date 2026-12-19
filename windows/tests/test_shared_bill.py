"""Focused tests: one shared original bill for a multi-line voucher.

The voucher remains ordinary expense rows. Purchase-group metadata (stable id + exact
member ids) and one content-addressed attachment are the only additions. Disposable
test homes/ports only; no live SQLite, real bill or installed app is touched.
"""
import hashlib,io,json,uuid,unittest,zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
import sys
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from test_backend import Env, add
from test_v23 import jpeg, png, pdf


class SharedBill(unittest.TestCase):
    def setUp(self):
        self.envs = []

    def tearDown(self):
        for e in self.envs:
            try:
                e.close()
            except Exception:
                pass

    def env(self, name='shared'):
        e = Env(name)
        self.envs.append(e)
        return e

    def book(self, e, name='Synthetic Home', opening=0):
        return e.post('/api/ledgers', {'name': name, 'type': 'general', 'opening': opening})[1]['id']

    def voucher(self, e, lid, gid, voucher='BILL-7', date='2026-11-15', lines=None):
        lines = lines if lines is not None else [
            {'description': 'Cement 50 bags', 'amount': 67500, 'category': 'Material'},
            {'description': 'Labour week 1', 'amount': 25000, 'category': 'Labour'},
            {'description': 'Sand 3 trucks', 'amount': 12500, 'category': 'Material'},
        ]
        return e.post('/api/expenses/batch', {'ledger_id': lid, 'date': date,
                                             'voucher': voucher, 'lines': lines,
                                             'group': {'id': gid}})

    def up(self, e, gid, data, name, aid=None):
        headers = {'Content-Type': 'application/octet-stream', 'X-Filename': name}
        if aid:
            headers['X-Attachment-Id'] = aid
        return e.req('POST', '/api/purchase-group/' + gid + '/bill', raw=data, headers=headers)

    def rows(self, e, lid):
        with e.app.connection() as c:
            return [dict(r) for r in c.execute(
                'SELECT id,date,voucher,description,category,amount,created_at '
                'FROM expenses WHERE ledger_id=? ORDER BY rowid', (lid,))]

    def group(self, e, gid):
        st, r, _ = e.get('/api/purchase-group/' + gid)
        self.assertEqual(st, 200, r)
        return r

    # ------------------------------------------------------------------ core flow
    def test_bulk_delete_preview_names_shared_bill_members(self):
        e = self.env(); lid = self.book(e); gid = uuid.uuid4().hex
        st, saved, _ = self.voucher(e, lid, gid)
        self.assertEqual(st, 200, saved)
        st, preview, _ = e.post('/api/expenses/delete-preview', {'ledger_id': lid, 'ids': saved['ids'][:2]})
        self.assertEqual(st, 200, preview)
        self.assertEqual(preview['shared_bill_members'], 2,
                         'the owner is warned that the shared bill total will change')
        self.assertTrue(all(x['shared_bill'] == gid for x in preview['items']))

    def test_ungroup_with_no_items_left_retires_the_bill_reference(self):
        e = self.env(); lid = self.book(e); gid = uuid.uuid4().hex
        st, saved, _ = self.voucher(e, lid, gid)
        self.assertEqual(st, 200, saved)
        raw = jpeg(); st, a, _ = self.up(e, gid, raw, 'one original bill.jpg', uuid.uuid4().hex)
        self.assertEqual(st, 201, a)
        for eid in saved['ids']:
            self.assertEqual(e.delete('/api/expense/' + eid)[0], 200)
        self.assertIsNotNone(self.group(e, gid)['bill'], 'the group still owns the original bill')
        st, r, _ = e.post('/api/purchase-group/' + gid + '/ungroup', {})
        self.assertEqual(st, 200, r)
        self.assertIsNone(r['receipt_kept_on'])
        g = self.group(e, gid)
        self.assertEqual(g['status'], 'ungrouped')
        self.assertIsNone(g['attachment_id'])
        self.assertIsNone(g['bill'], 'the retired reference is no longer active')
        with e.app.connection() as c:
            row = c.execute('SELECT deleted_at FROM attachments WHERE id=?', (a['id'],)).fetchone()
        self.assertTrue(row['deleted_at'], 'it waits in Recently Deleted instead of being unreachable')

    def test_register_with_an_active_shared_bill_is_not_deleted(self):
        e = self.env(); lid = self.book(e); gid = uuid.uuid4().hex
        st, saved, _ = self.voucher(e, lid, gid)
        self.assertEqual(st, 200, saved)
        st, r, _ = e.delete('/api/ledger/' + lid)
        self.assertEqual(st, 400, r)
        self.assertIn('Shared Bills', r['error'])
        st, r, _ = e.post('/api/purchase-group/' + gid + '/ungroup', {})
        self.assertEqual(st, 200, r)
        st, r, _ = e.delete('/api/ledger/' + lid)
        self.assertEqual(st, 200, r)

    def test_three_items_one_bill_one_posting_and_all_views(self):
        e = self.env(); lid = self.book(e); gid = uuid.uuid4().hex
        st, saved, _ = self.voucher(e, lid, gid)
        self.assertEqual(st, 200, saved)
        ids = saved['ids']
        self.assertEqual(len(ids), 3)
        self.assertEqual(len(set(ids)), 3)
        self.assertEqual(saved['group']['id'], gid)
        self.assertEqual(saved['group']['status'], 'active')
        self.assertEqual(saved['group']['expense_ids'], ids)
        self.assertEqual(len([r for r in self.rows(e, lid)]), 3, 'no extra group-total row')
        self.assertEqual(sum(r['amount'] for r in self.rows(e, lid)), 105000)
        self.assertFalse(any('total' in r['description'].lower() for r in self.rows(e, lid)))

        before = self.group(e, gid)
        self.assertEqual((before['item_count'], before['total'], before['bill']), (3, 105000.0, None))
        self.assertEqual([x['id'] for x in before['items']], ids)

        raw = jpeg(); digest = hashlib.sha256(raw).hexdigest(); aid = uuid.uuid4().hex
        st, a, _ = self.up(e, gid, raw, 'one original bill.jpg', aid)
        self.assertEqual(st, 201, a)
        self.assertEqual((a['group_id'], a['sha256'], a['size']), (gid, digest, len(raw)))
        st, replay, _ = self.up(e, gid, raw, 'one original bill.jpg', aid)
        self.assertEqual(st, 200, replay)
        self.assertTrue(replay['replayed'])
        self.assertEqual(replay['id'], a['id'])

        after = self.group(e, gid)
        self.assertEqual(after['bill']['id'], a['id'])
        self.assertEqual(after['item_count'], 3)
        self.assertEqual(after['total'], 105000.0)
        self.assertEqual(after['expense_ids'], ids, 'bill upload never changes membership')
        files = [p for p in (e.home / 'Attachments').glob('??/*') if not p.name.endswith('.part')]
        self.assertEqual(len(files), 1, 'original bytes stored once')
        self.assertEqual(files[0].name, digest + '.jpg')
        self.assertEqual(e.get('/api/attachment/' + a['id'])[1], raw)

        for eid in ids:
            st, att, _ = e.get('/api/expense/' + eid + '/attachments')
            self.assertEqual(st, 200)
            self.assertEqual([x['id'] for x in att['items']], [a['id']], eid)
            self.assertEqual(att['items'][0]['shared_group'], gid)
            st, found, _ = e.get('/api/expense/' + eid + '/purchase-group')
            self.assertEqual((st, found['group']['id']), (200, gid))
            self.assertEqual(found['group']['item_count'], 3)
            self.assertEqual(found['group']['total'], 105000.0)
        st, gb, _ = e.get('/api/purchase-group/' + gid + '/bill')
        self.assertEqual((st, len(gb['items'])), (200, 1))

        led = e.get('/api/ledger/' + lid)[1]
        self.assertEqual({x['id']: x['att'] for x in led['items']}, {x: 1 for x in ids})
        self.assertTrue(all(x['shared_group']['id'] == gid for x in led['items']))
        self.assertEqual(led['expenses'], 105000)
        self.assertEqual(self.rows(e, lid), [
            {'id': x['id'], 'date': x['date'], 'voucher': x['voucher'],
             'description': x['description'], 'category': x['category'],
             'amount': x['amount'], 'created_at': x['created_at']}
            for x in before['items']], 'expense identity and timestamps are untouched')

        # Single Expense entry stays ordinary and keeps its own receipt.
        own = add(e, lid, 'Single pencil purchase', 120, voucher='SOLO-1', category='Stationery')
        own_att = e.post('/api/expense/' + own + '/attachments', raw=png(),
                         headers={'X-Filename': 'pencil.png', 'Content-Type': 'image/png'})[1]
        self.assertIsNone(e.get('/api/expense/' + own + '/purchase-group')[1]['group'])
        self.assertEqual([x['id'] for x in e.get('/api/expense/' + own + '/attachments')[1]['items']],
                         [own_att['id']])
        self.assertEqual(len([p for p in (e.home / 'Attachments').glob('??/*')]), 2)

    # ------------------------------------------------------------ replay / cancel
    def test_retry_is_idempotent_changed_draft_is_rejected_and_v_is_not_membership(self):
        e = self.env(); lid = self.book(e); gid = uuid.uuid4().hex
        payload = {'ledger_id': lid, 'date': '2026-11-15', 'voucher': 'SAME-V',
                   'lines': [
                       {'description': 'Bricks', 'amount': 1000, 'category': 'Material'},
                       {'description': 'Transport', 'amount': 250, 'category': 'Labour'},
                   ], 'group': {'id': gid}}
        st, first, _ = e.post('/api/expenses/batch', payload)
        self.assertEqual(st, 200, first)
        rows_before = self.rows(e, lid)

        st, again, _ = e.post('/api/expenses/batch', payload)
        self.assertEqual((st, again['replayed']), (200, True))
        self.assertEqual((again['ids'], again['batch'], again['group']['id']),
                         (first['ids'], first['batch'], gid))
        self.assertEqual(self.rows(e, lid), rows_before, 'retry posts nothing new')

        changed = {**payload, 'voucher': 'SAME-V-CHANGED'}
        st, err, _ = e.post('/api/expenses/batch', changed)
        self.assertEqual(st, 400, err)
        self.assertEqual(self.rows(e, lid), rows_before, 'changed draft cannot reuse the group')
        self.assertEqual(self.group(e, gid)['voucher'], 'SAME-V')

        solo = add(e, lid, 'Unrelated same voucher', 300, date='2026-11-15', voucher='SAME-V')
        self.assertIsNone(e.get('/api/expense/' + solo + '/purchase-group')[1]['group'])
        self.assertEqual(self.group(e, gid)['item_count'], 2, 'never infer membership from V#')

        gid2 = uuid.uuid4().hex
        st, second, _ = self.voucher(e, lid, gid2, voucher='SAME-V', lines=[
            {'description': 'Second purchase line', 'amount': 77, 'category': 'Other'}])
        self.assertEqual(st, 200, second)
        self.assertNotEqual(second['group']['id'], gid)
        self.assertEqual(self.group(e, gid)['expense_ids'], first['ids'])
        self.assertEqual(self.group(e, gid2)['expense_ids'], second['ids'])
        self.assertEqual(len([r for r in self.rows(e, lid)]), 4)

        # Undo of the posting batch preserves group identity/history and removes the bill.
        self.up(e, gid, jpeg(), 'shared.jpg', uuid.uuid4().hex)
        self.assertIsNotNone(self.group(e, gid)['bill'])
        st, undone, _ = e.post('/api/batch/' + first['batch'] + '/undo', {})
        self.assertEqual(st, 200, undone)
        self.assertEqual(undone['removed'], 2)
        remaining = {r['id'] for r in self.rows(e, lid)}
        self.assertFalse(set(first['ids']) & remaining)
        after = self.group(e, gid)
        self.assertEqual((after['id'], after['status'], after['bill']), (gid, 'undone', None))
        self.assertEqual(after['expense_ids'], first['ids'], 'exact membership kept in history')
        self.assertEqual(self.group(e, gid2)['bill'], None)
        hist = e.get('/api/history')[1]['items']
        self.assertTrue(any(h['entity'] == 'purchase_group' and h['entity_id'] == gid and h['action'] == 'undo'
                            for h in hist), 'group undo recorded in History')

    # ------------------------------------------------- failure / replace / restore
    def test_partial_upload_failure_then_replace_remove_and_restore(self):
        e = self.env(); lid = self.book(e); gid = uuid.uuid4().hex
        st, saved, _ = self.voucher(e, lid, gid)
        self.assertEqual(st, 200, saved)
        self.assertIsNone(self.group(e, gid)['bill'])

        st, err, _ = self.up(e, gid, b'not really a jpeg', 'broken.jpg', uuid.uuid4().hex)
        self.assertEqual(st, 400, err)
        self.assertIsNone(self.group(e, gid)['bill'])
        with e.app.connection() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM attachments').fetchone()[0], 0)

        first = jpeg(); first_sha = hashlib.sha256(first).hexdigest(); aid = uuid.uuid4().hex
        st, a, _ = self.up(e, gid, first, 'first.jpg', aid)
        self.assertEqual(st, 201, a)
        self.assertEqual(a['id'], aid, 'stable X-Attachment-Id makes retries safe')
        self.assertEqual(self.group(e, gid)['bill']['sha256'], first_sha)
        with e.app.connection() as c:
            owner = c.execute('SELECT expense_id FROM attachments WHERE id=?', (aid,)).fetchone()[0]
        self.assertEqual(owner, 'group:' + gid)

        st, second, _ = e.req('POST', '/api/attachment/' + aid + '/replace', raw=png(seed=8),
                              headers={'X-Filename': 'corrected.png', 'Content-Type': 'image/png'})
        self.assertEqual(st, 201, second)
        g = self.group(e, gid)
        self.assertEqual(g['bill']['id'], second['id'])
        self.assertEqual(g['bill']['name'], 'corrected.png')
        self.assertEqual(g['expense_ids'], saved['ids'], 'replace never changes membership')
        self.assertEqual(e.get('/api/attachment/' + aid, headers=None)[1], first,
                         'old original stays readable for History/backups')
        with e.app.connection() as c:
            old = c.execute('SELECT deleted_at FROM attachments WHERE id=?', (aid,)).fetchone()[0]
        self.assertTrue(old, 'replaced bill is recoverable, not destroyed')

        self.assertEqual(e.delete('/api/attachment/' + second['id'])[0], 200)
        self.assertIsNone(self.group(e, gid)['bill'])
        deleted = [d for d in e.get('/api/deleted')[1]['items']
                   if d['entity'] == 'attachment' and d['entity_id'] == second['id']]
        self.assertEqual(len(deleted), 1)
        st, restored, _ = e.post('/api/history/' + str(deleted[0]['id']) + '/restore')
        self.assertEqual(st, 200, restored)
        self.assertEqual(self.group(e, gid)['bill']['id'], second['id'])
        with e.app.connection() as c:
            owner = c.execute('SELECT expense_id FROM attachments WHERE id=?', (second['id'],)).fetchone()[0]
        self.assertEqual(owner, 'group:' + gid)

    # ------------------------------------------------------------ backup transfer
    def test_backup_verify_replace_and_opt_in_merge_keep_identity_and_bytes(self):
        e = self.env(); folder = str(e.home / 'backups')
        baseline = e.post('/api/backup/save', {'folder': folder})[1]['path']
        lid = self.book(e); gid = uuid.uuid4().hex
        st, saved, _ = self.voucher(e, lid, gid)
        self.assertEqual(st, 200, saved)
        raw = jpeg(seed=3); digest = hashlib.sha256(raw).hexdigest()
        bill = self.up(e, gid, raw, 'transfer bill.jpg', uuid.uuid4().hex)[1]
        before_rows = self.rows(e, lid)
        before_group = self.group(e, gid)
        incoming = e.post('/api/backup/save', {'folder': folder})[1]['path']

        verified = e.post('/api/backup/verify', {'path': incoming})[1]
        self.assertTrue(verified['ok'])

        add(e, lid, 'Unrelated after backup', 9, voucher='LATE')
        tok = e.post('/api/restore/inspect-path', {'path': incoming})[1]['token']
        self.assertTrue(e.post('/api/restore/apply', {'token': tok, 'mode': 'replace'})[1]['ok'])
        self.assertEqual(self.rows(e, lid), before_rows)
        self.assertEqual(self.group(e, gid), before_group)
        self.assertEqual(hashlib.sha256(e.get('/api/attachment/' + bill['id'])[1]).hexdigest(), digest)
        self.assertEqual(e.get('/api/attachments/check?deep=1')[1]['problems'], [])

        # Move back to the pre-group snapshot, then merge: groups are opt-in and idempotent.
        tok = e.post('/api/restore/inspect-path', {'path': baseline})[1]['token']
        e.post('/api/restore/apply', {'token': tok, 'mode': 'replace'})
        self.assertEqual(e.get('/api/purchase-group/' + gid)[0], 404)

        # A normal merge brings back the register and entries, but never the group.
        tok = e.post('/api/restore/inspect-path', {'path': incoming})[1]['token']
        plain = e.post('/api/restore/apply', {'token': tok, 'mode': 'merge'})[1]
        self.assertEqual(plain.get('purchase_groups_added', 0), 0, 'no silent group merge')
        self.assertEqual(e.get('/api/purchase-group/' + gid)[0], 404)
        with e.app.connection() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM attachments WHERE expense_id=?',
                                       ('group:' + gid,)).fetchone()[0], 0)

        preview = e.post('/api/restore/inspect-path', {'path': incoming})[1]
        self.assertEqual(preview['plan']['purchase_groups']['new'], 1)

        tok = e.post('/api/restore/inspect-path', {'path': incoming})[1]['token']
        merged = e.post('/api/restore/apply', {'token': tok, 'mode': 'merge',
                                               'include_purchase_groups': True})[1]
        self.assertEqual(merged['purchase_groups_added'], 1, merged)
        self.assertEqual(self.rows(e, lid), before_rows)
        self.assertEqual(self.group(e, gid), before_group)
        self.assertEqual(hashlib.sha256(e.get('/api/attachment/' + bill['id'])[1]).hexdigest(), digest)

        preview = e.post('/api/restore/inspect-path', {'path': incoming})[1]
        self.assertEqual(preview['plan']['purchase_groups'], {'new': 0, 'conflicts': [], 'already_here': 1})
        again = e.post('/api/restore/apply', {'token': preview['token'], 'mode': 'merge',
                                              'include_purchase_groups': True})[1]
        self.assertEqual((again['purchase_groups_added'], again['purchase_group_conflicts'],
                          again['purchase_groups_already_here']), (0, 0, 1))
        self.assertEqual(self.group(e, gid), before_group)
        with e.app.connection() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM attachments WHERE expense_id=?',
                                       ('group:' + gid,)).fetchone()[0], 1)

    # -------------------------------------------------- exports / attention / edit
    def test_exports_needs_attention_and_item_edits_keep_the_shared_bill(self):
        e = self.env(); lid = self.book(e); gid = uuid.uuid4().hex
        st, saved, _ = self.voucher(e, lid, gid)
        self.assertEqual(st, 200, saved)
        raw = jpeg(seed=6); aid = uuid.uuid4().hex
        self.up(e, gid, raw, 'hardware bill.jpg', aid)
        own = add(e, lid, 'Notebook', 350, voucher='SOLO-9', category='Stationery')
        e.post('/api/expense/' + own + '/attachments', raw=pdf('Notebook invoice'),
               headers={'X-Filename': 'notebook.pdf', 'Content-Type': 'application/pdf'})

        attention = e.get('/api/needs-attention?ledger=' + lid)[1]
        flagged = {x['id']: x['flags'] for x in attention['items']}
        for eid in saved['ids']:
            self.assertNotIn('No receipt attached', flagged.get(eid, []), eid)
            self.assertNotIn('Same receipt file linked to another entry', flagged.get(eid, []), eid)
        self.assertNotIn('No receipt attached', flagged.get(own, []))

        st, zbytes, _ = e.get('/export.receipts.zip?ledger=' + lid)
        self.assertEqual(st, 200)
        names = zipfile.ZipFile(io.BytesIO(zbytes)).namelist()
        self.assertEqual(len(names), 2, f'shared bill exported once, own receipt once: {names}')
        self.assertTrue(any('hardware_bill' in n for n in names), names)
        self.assertTrue(any('notebook' in n for n in names))

        st, pdf_bytes, _ = e.get('/export.pdf?ledger=' + lid + '&book=bills')
        self.assertEqual(st, 200)
        self.assertTrue(pdf_bytes.startswith(b'%PDF'))
        from pypdf import PdfReader
        text = ' '.join(' '.join((p.extract_text() or '').split())
                        for p in PdfReader(io.BytesIO(pdf_bytes)).pages)
        for eid in saved['ids']:
            self.assertNotIn('No receipt attached', text, 'index must show the shared bill for every item')
        self.assertIn('shared bill references', text)
        self.assertIn('Cement 50 bags', text)
        self.assertIn('Labour week 1', text)
        self.assertIn('Sand 3 trucks', text)

        # Edit one item and remove another: neither detaches nor destroys the bill.
        with e.app.connection() as c:
            row = dict(c.execute('SELECT * FROM expenses WHERE id=?', (saved['ids'][0],)).fetchone())
        row['description'] = 'Cement 50 bags (edited)'
        row['amount'] = 68000
        st, changed, _ = e.put('/api/expense/' + row['id'], row)
        self.assertEqual(st, 200, changed)
        self.assertEqual(e.delete('/api/expense/' + saved['ids'][2])[0], 200)
        g = self.group(e, gid)
        self.assertEqual(g['bill']['id'], aid)
        self.assertEqual(g['expense_ids'], saved['ids'], 'membership stays exact after edits/removal')
        self.assertEqual(g['item_count'], 2, 'removed item is no longer listed')
        self.assertEqual(g['total'], 68000 + 25000)
        self.assertIn('Cement 50 bags (edited)', [x['description'] for x in g['items']])
        self.assertEqual(e.get('/api/attachment/' + aid)[1], raw)
        with e.app.connection() as c:
            self.assertEqual(c.execute('SELECT expense_id FROM attachments WHERE id=?', (aid,)).fetchone()[0],
                             'group:' + gid)


if __name__ == '__main__':
    unittest.main()
