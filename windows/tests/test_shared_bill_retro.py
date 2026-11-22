"""Focused tests: group previously saved entries under one shared bill.

Extends PR #60's metadata-only purchase_groups.py. No new expense, journal or
schema row is created for the group itself. Disposable homes only.
"""
import hashlib, io, unittest, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
import sys
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from test_backend import Env, add
from test_v23 import jpeg


class RetroSharedBill(unittest.TestCase):
    def setUp(self):
        self.envs = []

    def tearDown(self):
        for e in self.envs:
            try:
                e.close()
            except Exception:
                pass

    def env(self):
        e = Env('shared-retro')
        self.envs.append(e)
        return e

    def book(self, e, name='Synthetic Retro Home'):
        return e.post('/api/ledgers', {'name': name, 'type': 'general'})[1]['id']

    def rows(self, e, lid):
        with e.app.connection() as c:
            return [dict(r) for r in c.execute(
                'SELECT id,date,voucher,description,category,qty,amount,created_at '
                'FROM expenses WHERE ledger_id=? ORDER BY rowid', (lid,))]

    def counts(self, e):
        with e.app.connection() as c:
            return (c.execute('SELECT count(*) FROM journals').fetchone()[0],
                    c.execute('SELECT count(*) FROM journal_lines').fetchone()[0])

    def group(self, e, gid):
        st, r, _ = e.get('/api/purchase-group/' + gid)
        self.assertEqual(st, 200, r)
        return r

    def make_entries(self, e, lid):
        ids = [add(e, lid, 'Saved item ' + str(i), 1000 * (i + 1),
                   date='2026-11-0' + str(i + 1), voucher='OLD-' + str(i),
                   category='Material', qty=i + 1) for i in range(3)]
        return ids

    def group_existing(self, e, lid, ids, gid, voucher='One bill'):
        return e.post('/api/purchase-group/from-existing',
                      {'id': gid, 'ledger_id': lid, 'expense_ids': ids, 'voucher': voucher})

    # ------------------------------------------------------------------ core flow
    def test_group_existing_keeps_every_entry_and_posts_nothing(self):
        e = self.env(); lid = self.book(e); ids = self.make_entries(e, lid)
        before_rows, before_counts = self.rows(e, lid), self.counts(e)
        gid = uuid.uuid4().hex
        st, made, _ = self.group_existing(e, lid, ids, gid)
        self.assertEqual(st, 200, made)
        self.assertEqual(made['group']['status'], 'active')
        self.assertEqual(made['group']['expense_ids'], ids)
        g = self.group(e, gid)
        self.assertEqual([x['id'] for x in g['items']], ids)
        self.assertEqual(g['total'], 6000)
        self.assertEqual(g['item_count'], 3)
        self.assertEqual(g['date'], '2026-11-01', 'date derived from entries, never invented')
        self.assertEqual(self.rows(e, lid), before_rows, 'original ids/vouchers/qty/amounts/timestamps kept')
        self.assertEqual(self.counts(e), before_counts, 'no second posting')
        for eid in ids:
            st, ref, _ = e.get('/api/expense/' + eid + '/purchase-group')
            self.assertEqual(st, 200, ref)
            self.assertEqual(ref['group']['id'], gid)
        with e.app.connection() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM expenses WHERE ledger_id=?', (lid,)).fetchone()[0], 3)

    def test_rejects_already_grouped_and_cross_register_and_is_idempotent(self):
        e = self.env(); lid = self.book(e); other = self.book(e, 'Other')
        ids = self.make_entries(e, lid); gid = uuid.uuid4().hex
        self.assertEqual(self.group_existing(e, lid, ids, gid)[0], 200)
        self.assertEqual(self.group_existing(e, lid, [ids[0], ids[1]], uuid.uuid4().hex)[0], 400)
        outsider = add(e, other, 'Other register item', 700)
        self.assertEqual(self.group_existing(e, lid, [ids[0], outsider], uuid.uuid4().hex)[0], 400)
        self.assertEqual(self.group_existing(e, lid, [ids[0], ids[0]], uuid.uuid4().hex)[0], 400)
        self.assertEqual(self.group_existing(e, lid, [ids[0]], uuid.uuid4().hex)[0], 400)
        replay = self.group_existing(e, lid, ids, gid)
        self.assertEqual(replay[0], 200, replay[1])
        self.assertEqual(replay[1]['group']['expense_ids'], ids)
        self.assertEqual(self.group_existing(e, lid, ids, gid, voucher='changed')[0], 400)

    def test_reuse_one_item_receipt_then_ungroup_keeps_it(self):
        e = self.env(); lid = self.book(e); ids = self.make_entries(e, lid)
        raw = jpeg(seed=11); digest = hashlib.sha256(raw).hexdigest()
        st, item_att, _ = e.req('POST', '/api/expense/' + ids[0] + '/attachments', raw=raw,
                               headers={'Content-Type': 'application/octet-stream', 'X-Filename': 'one.jpg'})
        self.assertEqual(st, 201, item_att)
        gid = uuid.uuid4().hex
        self.assertEqual(self.group_existing(e, lid, ids, gid)[0], 200)
        st, reused, _ = e.post('/api/purchase-group/' + gid + '/reuse-bill',
                               {'attachment_id': item_att['id']})
        self.assertEqual(st, 200, reused)
        g = self.group(e, gid)
        self.assertEqual(g['bill']['sha256'], digest)
        self.assertEqual(g['bill']['name'], 'one.jpg')
        self.assertEqual(len(g['items']), 3)
        for eid in ids:
            st, refs, _ = e.get('/api/expense/' + eid + '/attachments')
            self.assertEqual(st, 200, refs)
            self.assertTrue(any(x['id'] == reused['id'] or x['id'] == item_att['id'] for x in refs['items']))
        self.assertEqual(e.post('/api/purchase-group/' + gid + '/reuse-bill',
                                {'attachment_id': item_att['id']})[0], 400, 'only one shared bill')
        before_rows, before_counts = self.rows(e, lid), self.counts(e)
        st, undone, _ = e.post('/api/purchase-group/' + gid + '/ungroup', {})
        self.assertEqual(st, 200, undone)
        self.assertEqual(undone['expense_ids'], ids)
        self.assertEqual(undone['receipt_kept_on'], ids[0])
        with e.app.connection() as c:
            status = __import__('json').loads(c.execute('SELECT value FROM app_meta WHERE key=?',
                                                       ('purchase_groups_v1',)).fetchone()[0])[gid]['status']
            self.assertEqual(status, 'ungrouped')
        st, ref, _ = e.get('/api/expense/' + ids[0] + '/purchase-group')
        self.assertEqual(st, 200, ref)
        self.assertIsNone(ref['group'], 'ungrouped entries are ordinary entries again')
        st, refs, _ = e.get('/api/expense/' + ids[0] + '/attachments')
        self.assertTrue(any(x['sha256'] == digest for x in refs['items']), 'the one original receipt survives')
        st, raw_back, _ = e.get('/api/attachment/' + item_att['id'])
        self.assertEqual(st, 200, raw_back)
        self.assertEqual(hashlib.sha256(raw_back).hexdigest(), digest)
        self.assertEqual(self.rows(e, lid), before_rows)
        self.assertEqual(self.counts(e), before_counts, 'ungrouping posts nothing')

    def test_bill_less_group_stays_visible_in_register_and_takes_a_bill_later(self):
        # Regression: by_register() skipped groups without attachment_id, so a group
        # made with "No receipt yet" lost its clip and the viewer was unreachable.
        e = self.env(); lid = self.book(e); ids = self.make_entries(e, lid)
        gid = uuid.uuid4().hex
        self.assertEqual(self.group_existing(e, lid, ids, gid)[0], 200)
        before_rows, before_counts = self.rows(e, lid), self.counts(e)
        g = self.group(e, gid)
        self.assertIsNone(g['bill'], 'no receipt yet')
        st, led, _ = e.get('/api/ledger/' + lid)
        self.assertEqual(st, 200, led)
        self.assertEqual({x['id']: x['att'] for x in led['items']}, {x: 1 for x in ids},
                         'clip must show even before a receipt exists')
        self.assertTrue(all(x['shared_group']['id'] == gid for x in led['items']),
                        'every member reaches the shared-bill viewer')
        st, ref, _ = e.get('/api/expense/' + ids[0] + '/purchase-group')
        self.assertEqual((st, ref['group']['id']), (200, gid))
        st, summary, _ = e.get('/api/purchase-group/' + gid)
        self.assertEqual((st, summary['bill']), (200, None))
        # Upload a brand-new bill straight into the group (what the viewer now offers).
        raw = jpeg(seed=23); digest = hashlib.sha256(raw).hexdigest()
        st, added, _ = e.req('POST', '/api/purchase-group/' + gid + '/bill', raw=raw,
                             headers={'Content-Type': 'application/octet-stream', 'X-Filename': 'later.jpg'})
        self.assertIn(st, (200, 201), added)
        g = self.group(e, gid)
        self.assertEqual(g['bill']['sha256'], digest)
        st, led, _ = e.get('/api/ledger/' + lid)
        self.assertEqual({x['id']: x['att'] for x in led['items']}, {x: 1 for x in ids},
                         'one shared bill, never one per item')
        self.assertEqual(self.rows(e, lid), before_rows)
        self.assertEqual(self.counts(e), before_counts, 'attaching a bill posts nothing')

    def test_export_does_not_claim_a_receipt_for_a_bill_less_group(self):
        # The register clip must show for a bill-less group, but an accountant PDF
        # must not say "1 receipt" until a bill actually exists.
        e = self.env(); lid = self.book(e); ids = self.make_entries(e, lid)
        gid = uuid.uuid4().hex
        self.assertEqual(self.group_existing(e, lid, ids, gid)[0], 200)
        before_counts = self.counts(e)
        st, pdf_bytes, _ = e.get('/export.pdf?ledger=' + lid + '&receipts=1')
        self.assertEqual(st, 200)
        self.assertTrue(pdf_bytes.startswith(b'%PDF'))
        from pypdf import PdfReader
        text = '\n'.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(pdf_bytes)).pages)
        self.assertTrue(text.strip(), 'sanity: PDF text extracted')
        self.assertNotIn('1 receipt', text, 'no bill yet: the PDF must not claim a receipt')

        raw = jpeg(seed=31)
        st, _, _ = e.req('POST', '/api/purchase-group/' + gid + '/bill', raw=raw,
                         headers={'Content-Type': 'application/octet-stream', 'X-Filename': 'later.jpg'})
        self.assertIn(st, (200, 201))
        st, pdf_bytes, _ = e.get('/export.pdf?ledger=' + lid + '&receipts=1')
        text = '\n'.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(pdf_bytes)).pages)
        self.assertIn('1 receipt', text.replace('\n', ' '), 'with a bill: the PDF may show the receipt count')
        self.assertEqual(self.counts(e), before_counts, 'attaching a bill still posts nothing')

    def test_backup_restore_and_opt_in_merge_keep_the_retro_group(self):
        e = self.env(); folder = str(e.home / 'backups')
        baseline = e.post('/api/backup/save', {'folder': folder})[1]['path']
        lid = self.book(e); ids = self.make_entries(e, lid); gid = uuid.uuid4().hex
        self.assertEqual(self.group_existing(e, lid, ids, gid)[0], 200)
        before_rows, before_group = self.rows(e, lid), self.group(e, gid)
        path = e.post('/api/backup/save', {'folder': folder})[1]['path']
        self.assertTrue(e.post('/api/backup/verify', {'path': path})[1]['ok'])
        add(e, lid, 'After backup', 10)
        tok = e.post('/api/restore/inspect-path', {'path': path})[1]['token']
        self.assertTrue(e.post('/api/restore/apply', {'token': tok, 'mode': 'replace'})[1]['ok'])
        self.assertEqual(self.rows(e, lid), before_rows)
        self.assertEqual(self.group(e, gid), before_group)
        # Go back to the pre-group snapshot so the backup's group is genuinely new.
        tok = e.post('/api/restore/inspect-path', {'path': baseline})[1]['token']
        self.assertTrue(e.post('/api/restore/apply', {'token': tok, 'mode': 'replace'})[1]['ok'])
        self.assertEqual(e.get('/api/purchase-group/' + gid)[0], 404)
        # An ordinary merge restores the entries but never the group (opt-in rule).
        tok = e.post('/api/restore/inspect-path', {'path': path})[1]['token']
        plain = e.post('/api/restore/apply', {'token': tok, 'mode': 'merge'})[1]
        self.assertEqual(plain.get('purchase_groups_added', 0), 0)
        self.assertEqual(e.get('/api/purchase-group/' + gid)[0], 404)
        preview = e.post('/api/restore/inspect-path', {'path': path})[1]
        self.assertEqual(preview['plan']['purchase_groups']['new'], 1)
        tok = e.post('/api/restore/inspect-path', {'path': path})[1]['token']
        merged = e.post('/api/restore/apply', {'token': tok, 'mode': 'merge',
                                               'include_purchase_groups': True})[1]
        self.assertEqual(merged['purchase_groups_added'], 1, merged)
        self.assertEqual(self.group(e, gid), before_group)


if __name__ == '__main__':
    unittest.main()
