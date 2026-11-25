"""Focused tests: add a forgotten saved entry to an existing Shared Bill.

Metadata-only operation. The caller's expense rows, vouchers, amounts, journals,
payments and the group's original receipt must not change. Disposable homes only.
"""
import hashlib, io, json, unittest, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
import sys
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import purchase_groups, store
from test_backend import Env, add
from test_v23 import jpeg
from pypdf import PdfReader


class AddExistingMember(unittest.TestCase):
    def setUp(self):
        self.envs = []

    def tearDown(self):
        for e in self.envs:
            try:
                e.close()
            except Exception:
                pass

    def env(self):
        e = Env('shared-add-existing')
        self.envs.append(e)
        return e

    def book(self, e, name='Synthetic Add Existing Home'):
        return e.post('/api/ledgers', {'name': name, 'type': 'general'})[1]['id']

    def entries(self, e, lid, count=3, prefix='OLD'):
        out = []
        for i in range(count):
            out.append(add(e, lid, prefix + ' item ' + str(i + 1), 1000 * (i + 1),
                           date='2026-11-0' + str(i + 1), voucher=prefix + '-' + str(i),
                           category='Material', qty=i + 1))
        return out

    def rows(self, e, lid):
        with e.app.connection() as c:
            return [dict(r) for r in c.execute(
                'SELECT id,date,voucher,description,category,qty,amount,created_at '
                'FROM expenses WHERE ledger_id=? ORDER BY rowid', (lid,))]

    def counts(self, e):
        with e.app.connection() as c:
            return (c.execute('SELECT count(*) FROM journals').fetchone()[0],
                    c.execute('SELECT count(*) FROM journal_lines').fetchone()[0],
                    c.execute("SELECT count(*) FROM attachments WHERE expense_id LIKE 'group:%' AND deleted_at IS NULL").fetchone()[0])

    def hist_count(self, e, gid, like):
        with e.app.connection() as c:
            return c.execute('SELECT count(*) FROM history WHERE entity=? AND entity_id=? AND summary LIKE ?',
                             ('purchase_group', gid, like)).fetchone()[0]

    def make_group(self, e, lid, ids, gid, voucher='One supplier bill'):
        st, made, _ = e.post('/api/purchase-group/from-existing',
                             {'id': gid, 'ledger_id': lid, 'expense_ids': ids, 'voucher': voucher})
        self.assertEqual(st, 200, made)
        return made

    def group(self, e, gid, query=''):
        st, r, _ = e.get('/api/purchase-group/' + gid + query)
        self.assertEqual(st, 200, r)
        return r

    def add_member(self, e, gid, lid, ids, **extra):
        return e.post('/api/purchase-group/' + gid + '/add-existing',
                      {'ledger_id': lid, 'expense_ids': ids, **extra})

    def preview(self, e, gid, lid, eid):
        return e.get('/api/purchase-group/' + gid + '?ledger=' + lid + '&preview_expense=' + eid)

    # ------------------------------------------------------------- happy path
    def test_fourth_entry_is_appended_without_touching_rows_journals_or_total(self):
        e = self.env(); lid = self.book(e)
        ids = self.entries(e, lid)
        fourth = add(e, lid, 'Forgotten item', 4000, date='2026-11-04',
                     voucher='NEW-4', category='Material', qty=4)
        gid = uuid.uuid4().hex
        self.make_group(e, lid, ids, gid)
        before_rows, before_counts, before_ledger = self.rows(e, lid), self.counts(e), e.get('/api/ledger/' + lid)[1]
        before_hist = self.hist_count(e, gid, 'Shared bill item added%')

        st, p, _ = self.preview(e, gid, lid, fourth)
        self.assertEqual(st, 200, p)
        self.assertEqual([x['id'] for x in p['items']], ids + [fourth])
        self.assertEqual((p['item_count'], p['total']), (4, 10000))
        self.assertEqual(p['new_expense_ids'], [fourth])
        self.assertFalse(p['replayed'])
        self.assertEqual(self.group(e, gid)['item_count'], 3, 'preview is read-only')
        self.assertEqual(self.hist_count(e, gid, 'Shared bill item added%'), before_hist)

        st, made, _ = self.add_member(e, gid, lid, [fourth])
        self.assertEqual(st, 200, made)
        self.assertFalse(made['replayed'])
        self.assertEqual(made['group']['expense_ids'], ids + [fourth])
        self.assertEqual((made['group']['item_count'], made['group']['total']), (4, 10000))
        self.assertEqual(made['group']['date'], '2026-11-01', 'original date preserved')
        self.assertEqual(made['group']['voucher'], 'One supplier bill', 'original voucher preserved')
        self.assertEqual(self.rows(e, lid), before_rows, 'no entry, amount, voucher or timestamp changed')
        self.assertEqual(self.counts(e), before_counts, 'no second posting or attachment')
        after_ledger = e.get('/api/ledger/' + lid)[1]
        self.assertEqual([x['id'] for x in after_ledger['items']],
                         [x['id'] for x in before_ledger['items']], 'no extra register row')
        self.assertEqual(after_ledger['expenses'], before_ledger['expenses'], 'register not double counted')
        self.assertEqual({x['id']: x['att'] for x in after_ledger['items']}, {x: 1 for x in ids + [fourth]},
                         'one shared-bill clip per member, including the new one')
        for eid in ids + [fourth]:
            self.assertEqual(e.get('/api/expense/' + eid + '/purchase-group')[1]['group']['id'], gid)
        self.assertEqual(self.hist_count(e, gid, 'Shared bill item added%'), before_hist + 1)

    def test_original_group_receipt_and_new_item_receipt_are_untouched(self):
        e = self.env(); lid = self.book(e)
        ids = self.entries(e, lid)
        raw = jpeg(seed=51); digest = hashlib.sha256(raw).hexdigest()
        st, item_att, _ = e.req('POST', '/api/expense/' + ids[0] + '/attachments', raw=raw,
                                headers={'Content-Type': 'application/octet-stream', 'X-Filename': 'group-original.jpg'})
        self.assertEqual(st, 201, item_att)
        gid = uuid.uuid4().hex
        self.make_group(e, lid, ids, gid)
        st, reused, _ = e.post('/api/purchase-group/' + gid + '/reuse-bill', {'attachment_id': item_att['id']})
        self.assertEqual(st, 200, reused)
        original_bill = self.group(e, gid)['bill']

        fourth = add(e, lid, 'Forgotten item', 4000, date='2026-11-04', voucher='NEW-4')
        own = jpeg(seed=52); own_digest = hashlib.sha256(own).hexdigest()
        st, own_att, _ = e.req('POST', '/api/expense/' + fourth + '/attachments', raw=own,
                               headers={'Content-Type': 'application/octet-stream', 'X-Filename': 'own-receipt.jpg'})
        self.assertEqual(st, 201, own_att)
        before_rows, before_counts = self.rows(e, lid), self.counts(e)

        st, made, _ = self.add_member(e, gid, lid, [fourth])
        self.assertEqual(st, 200, made)
        after = self.group(e, gid)
        self.assertEqual(after['bill'], original_bill, 'same receipt id, name and bytes')
        self.assertEqual(after['bill']['sha256'], digest)
        self.assertEqual(self.counts(e), before_counts, 'exactly one group-owned receipt remains')
        fourth_atts = e.get('/api/expense/' + fourth + '/attachments')[1]['items']
        self.assertTrue(any(a['sha256'] == own_digest for a in fourth_atts), 'new item keeps its own receipt')
        self.assertFalse(any(a['sha256'] == own_digest for a in [after['bill']]), 'own receipt was not merged')

        st, pdf, _ = e.get('/export.pdf?ledger=' + lid + '&receipts=1')
        self.assertEqual(st, 200)
        text = '\n'.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(pdf)).pages).replace('\n', ' ')
        self.assertIn('1 receipt', text, 'the shared bill is still one receipt per original member')

        st, undone, _ = e.post('/api/purchase-group/' + gid + '/ungroup', {})
        self.assertEqual(st, 200, undone)
        self.assertEqual(undone['expense_ids'], ids + [fourth])
        for eid in ids + [fourth]:
            self.assertIsNone(e.get('/api/expense/' + eid + '/purchase-group')[1]['group'])
        served = e.get('/api/attachment/' + original_bill['id'])[1]
        self.assertEqual(hashlib.sha256(served).hexdigest(), digest)
        self.assertEqual(self.rows(e, lid), before_rows)
        self.assertEqual(self.counts(e)[0:2], before_counts[0:2], 'ungroup after add posts nothing')

    # ----------------------------------------------------------- retry safety
    def test_retry_is_idempotent_and_cannot_shrink_or_move_the_group(self):
        e = self.env(); lid = self.book(e)
        ids = self.entries(e, lid)
        fourth = add(e, lid, 'Forgotten item', 4000, date='2026-11-04', voucher='NEW-4')
        gid = uuid.uuid4().hex
        self.make_group(e, lid, ids, gid)

        first = self.add_member(e, gid, lid, [fourth])
        again = self.add_member(e, gid, lid, [fourth], voucher='changed', date='1999-01-01')
        third = self.add_member(e, gid, lid, [fourth])
        self.assertEqual([first[0], again[0], third[0]], [200, 200, 200])
        self.assertFalse(first[1]['replayed'])
        self.assertTrue(again[1]['replayed'])
        self.assertTrue(third[1]['replayed'])
        g = self.group(e, gid)
        self.assertEqual(g['expense_ids'], ids + [fourth], 'no duplicate link on retry')
        self.assertEqual(g['item_count'], 4)
        self.assertEqual(g['date'], '2026-11-01')
        self.assertEqual(g['voucher'], 'One supplier bill')
        self.assertEqual(self.hist_count(e, gid, 'Shared bill item added%'), 1)

        other_ids = self.entries(e, lid, 2, 'OTHER')
        gid2 = uuid.uuid4().hex
        self.make_group(e, lid, other_ids, gid2, 'Other bill')
        self.assertEqual(self.add_member(e, gid2, lid, [fourth])[0], 400,
                         'an entry cannot belong to two active shared bills')
        self.assertEqual(self.group(e, gid2)['expense_ids'], other_ids)
        self.assertEqual(self.add_member(e, gid, lid, ids)[0], 200, 'old ids are already members')
        self.assertEqual(self.group(e, gid)['expense_ids'], ids + [fourth])

        st, _, _ = e.post('/api/purchase-group/from-existing',
                          {'id': gid, 'ledger_id': lid, 'expense_ids': ids, 'voucher': 'One supplier bill'})
        self.assertEqual(st, 400, 'old voucher replay must not shrink the group')
        self.assertEqual(self.group(e, gid)['expense_ids'], ids + [fourth])

    # ------------------------------------------------------------- validation
    def test_invalid_requests_write_nothing(self):
        e = self.env(); lid = self.book(e); other = self.book(e, 'Other register')
        ids = self.entries(e, lid)
        fourth = add(e, lid, 'Forgotten item', 4000, date='2026-11-04', voucher='NEW-4')
        outsider = add(e, other, 'Other register item', 500)
        gid = uuid.uuid4().hex
        self.make_group(e, lid, ids, gid)
        before = self.group(e, gid)
        hist = self.hist_count(e, gid, 'Shared bill item added%')

        bad = [
            ([outsider], {'ledger_id': lid}),
            ([uuid.uuid4().hex], {'ledger_id': lid}),
            ([fourth, fourth], {'ledger_id': lid}),
            ([], {'ledger_id': lid}),
            ([fourth], {'ledger_id': other}),
            ([fourth], {}),
        ]
        for expense_ids, extra in bad:
            st, body, _ = e.post('/api/purchase-group/' + gid + '/add-existing',
                                 {'expense_ids': expense_ids, **extra})
            self.assertEqual(st, 400, (expense_ids, extra, body))
        self.assertEqual(e.post('/api/purchase-group/' + uuid.uuid4().hex + '/add-existing',
                                {'ledger_id': lid, 'expense_ids': [fourth]})[0], 400)

        with e.app.connection() as c:
            raw_groups = c.execute('SELECT value FROM app_meta WHERE key=?',
                                   ('purchase_groups_v1',)).fetchone()[0]
            groups = json.loads(raw_groups)
            groups[gid]['expense_ids'] = [uuid.uuid4().hex for _ in range(purchase_groups.MAX_MEMBERS)]
            c.execute('UPDATE app_meta SET value=? WHERE key=?', (json.dumps(groups), 'purchase_groups_v1'))
        self.assertEqual(self.add_member(e, gid, lid, [fourth])[0], 400, 'member cap enforced')
        with e.app.connection() as c:
            c.execute('UPDATE app_meta SET value=? WHERE key=?', (raw_groups, 'purchase_groups_v1'))

        self.assertEqual(self.group(e, gid)['expense_ids'], before['expense_ids'])
        self.assertEqual(self.group(e, gid)['signature'], before['signature'])
        self.assertEqual(self.hist_count(e, gid, 'Shared bill item added%'), hist)

    # ---------------------------------------------------------- bill-less flow
    def test_billless_group_stays_billless_then_takes_exactly_one_bill(self):
        e = self.env(); lid = self.book(e)
        ids = self.entries(e, lid)
        fourth = add(e, lid, 'Forgotten item', 4000, date='2026-11-04', voucher='NEW-4')
        gid = uuid.uuid4().hex
        self.make_group(e, lid, ids, gid)
        before_rows, before_counts = self.rows(e, lid), self.counts(e)

        listed = e.get('/api/purchase-groups?ledger=' + lid)[1]['groups']
        self.assertEqual([g['id'] for g in listed], [gid])
        self.assertEqual((listed[0]['item_count'], listed[0]['total'], listed[0]['bill']), (3, 6000, None))

        self.assertEqual(self.add_member(e, gid, lid, [fourth])[0], 200)
        g = self.group(e, gid)
        self.assertIsNone(g['bill'], 'bill-less group remains bill-less')
        listed = e.get('/api/purchase-groups?ledger=' + lid)[1]['groups']
        self.assertEqual((listed[0]['item_count'], listed[0]['total'], listed[0]['bill']), (4, 10000, None))
        led = e.get('/api/ledger/' + lid)[1]
        self.assertEqual({x['id']: x['att'] for x in led['items']}, {x: 1 for x in ids + [fourth]})

        raw = jpeg(seed=61); digest = hashlib.sha256(raw).hexdigest()
        st, added, _ = e.req('POST', '/api/purchase-group/' + gid + '/bill', raw=raw,
                             headers={'Content-Type': 'application/octet-stream', 'X-Filename': 'later.jpg'})
        self.assertIn(st, (200, 201), added)
        g = self.group(e, gid)
        self.assertEqual(g['bill']['sha256'], digest)
        self.assertEqual(self.counts(e)[2], before_counts[2] + 1, 'one group-owned receipt in total')
        self.assertEqual(self.rows(e, lid), before_rows)
        self.assertEqual(self.counts(e)[0:2], before_counts[0:2])

    # -------------------------------------------------------------- portability
    def test_backup_replace_keeps_the_added_member_and_receipt(self):
        e = self.env(); folder = str(e.home / 'backups')
        lid = self.book(e)
        ids = self.entries(e, lid)
        raw = jpeg(seed=71); digest = hashlib.sha256(raw).hexdigest()
        st, att, _ = e.req('POST', '/api/expense/' + ids[0] + '/attachments', raw=raw,
                           headers={'Content-Type': 'application/octet-stream', 'X-Filename': 'one.jpg'})
        self.assertEqual(st, 201, att)
        gid = uuid.uuid4().hex
        self.make_group(e, lid, ids, gid)
        e.post('/api/purchase-group/' + gid + '/reuse-bill', {'attachment_id': att['id']})
        fourth = add(e, lid, 'Forgotten item', 4000, date='2026-11-04', voucher='NEW-4')
        self.assertEqual(self.add_member(e, gid, lid, [fourth])[0], 200)
        before = self.group(e, gid)

        path = e.post('/api/backup/save', {'folder': folder})[1]['path']
        self.assertTrue(e.post('/api/backup/verify', {'path': path})[1]['ok'])
        tok = e.post('/api/restore/inspect-path', {'path': path})[1]['token']
        self.assertTrue(e.post('/api/restore/apply', {'token': tok, 'mode': 'replace'})[1]['ok'])
        self.assertEqual(self.group(e, gid), before, 'group signature and 4 ids survive restore')
        self.assertEqual(self.group(e, gid)['bill']['sha256'], digest)


if __name__ == '__main__':
    unittest.main()
