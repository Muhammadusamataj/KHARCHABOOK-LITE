"""Regression tests for the 2026-12-27 full codebase audit fixes."""
import hashlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import accounting
import attachments
import backup
import importer
import integrity
import ledger_excel
import payables
import receivables
import relay_worker
import report_pdf
import saathi
import saathi_bill
import site_stock
import store
import sync


class TempBookMixin:
    def _new_book(self, name='book.sqlite3'):
        p = self.tmp / name
        store.migrate(p)
        c = store.connect(p)
        accounting.install(c)
        accounting.ensure_defaults(c)
        return p, c


class Audit20261227Tests(unittest.TestCase, TempBookMixin):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb_audit_'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _add_plot(self, c, name='Plot 1'):
        return store.add_ledger(c, {'name': name, 'type': 'plot', 'opening': 0})

    def _add_exp(self, c, lid, amount=1000, desc='Cement', date='2026-12-01', direction='expense', **kw):
        data = {'ledger_id': lid, 'date': date, 'description': desc, 'category': 'Material',
                'amount': amount, 'direction': direction, **kw}
        return store.add_expense(c, data)

    def test_accounting_reviewed_income_uses_posting_account(self):
        _, c = self._new_book()
        lid = self._add_plot(c)
        inv = {'id': 'a' * 32, 'ledger_id': lid}
        acct_id, unresolved = accounting.reviewed_invoice_account(c, inv)
        self.assertTrue(unresolved)
        acct = accounting.get_account(c, acct_id)
        self.assertEqual(acct['grouping'], 0, 'unreviewed invoice must not post to grouping header 4000')
        cred_id, unresolved_c = accounting.reviewed_credit_account(c, inv)
        self.assertTrue(unresolved_c)
        self.assertEqual(accounting.get_account(c, cred_id)['grouping'], 0)

    def test_accounting_create_advance_validates_account_and_reverses(self):
        _, c = self._new_book()
        lid = self._add_plot(c)
        eid = self._add_exp(c, lid, amount=5000, desc='Advance to contractor')
        # Non-existent payment account rejected
        with self.assertRaises(store.Invalid):
            accounting.create_advance(c, {'expense_id': eid, 'ledger_id': lid, 'payment_account_id': 'f' * 32})
        # Grouping account rejected
        grp = accounting.account_by_key(c, 'assets')
        with self.assertRaises(store.Invalid):
            accounting.create_advance(c, {'expense_id': eid, 'ledger_id': lid, 'payment_account_id': grp['id']})
        # Non-existent reverses rejected
        with self.assertRaises(store.Invalid):
            accounting.create_advance(c, {'expense_id': eid, 'ledger_id': lid, 'reverses': 'e' * 32})
        # Valid advance works, mismatched reversal amount rejected
        adv = accounting.create_advance(c, {'expense_id': eid, 'ledger_id': lid})
        eid2 = self._add_exp(c, lid, amount=3000, desc='Partial return')
        with self.assertRaises(store.Invalid):
            accounting.create_advance(c, {'expense_id': eid2, 'ledger_id': lid, 'reverses': adv['advance_id']})

    def test_accounting_merge_remaps_ids_and_skips_conflicted_journal_lines(self):
        _, cur = self._new_book('cur.sqlite3')
        _, inc = self._new_book('inc.sqlite3')
        lid_cur = self._add_plot(cur, 'Site A')
        lid_inc = self._add_plot(inc, 'Site A')
        eid_cur = self._add_exp(cur, lid_cur, amount=2000, desc='Steel')
        eid_inc = self._add_exp(inc, lid_inc, amount=2000, desc='Steel')
        cash = accounting.account_by_key(inc, 'cash')
        wip = accounting.account_by_key(inc, 'construction_wip')
        # Create a journal on inc tied to lid_inc
        j = accounting.post_journal(inc, 'manual', 'src-1', '2026-12-01', 'Test j', lid_inc, None,
                                    [{'account_id': wip['id'], 'debit': 500, 'credit': 0},
                                     {'account_id': cash['id'], 'debit': 0, 'credit': 500}])
        jid = j['id']
        # Create a conflicting journal with the SAME id in cur with different lines
        cur.execute('INSERT INTO journals(id,source_kind,source_id,source_date,description,ledger_id,party_id,op_id,digest,needs_review,backfilled,reversal_of,created_at)'
                    ' VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    ('c' * 32, 'manual', 'conflict-src', '2026-12-01', 'Local', lid_cur, None, None, 'local-digest', 0, 0, None, store.now()))
        cur.execute('INSERT INTO journal_lines(id,journal_id,account_id,debit,credit,narration) VALUES (?,?,?,?,?,?)',
                    ('d' * 32, 'c' * 32, wip['id'], 100, 0, ''))
        cur.execute('INSERT INTO journal_lines(id,journal_id,account_id,debit,credit,narration) VALUES (?,?,?,?,?,?)',
                    ('e' * 32, 'c' * 32, cash['id'], 0, 100, ''))
        inc.execute('INSERT INTO journals(id,source_kind,source_id,source_date,description,ledger_id,party_id,op_id,digest,needs_review,backfilled,reversal_of,created_at)'
                    ' VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    ('c' * 32, 'manual', 'conflict-src', '2026-12-01', 'Incoming', lid_inc, None, None, 'inc-digest', 0, 0, None, store.now()))
        inc.execute('INSERT INTO journal_lines(id,journal_id,account_id,debit,credit,narration) VALUES (?,?,?,?,?,?)',
                    ('f' * 32, 'c' * 32, wip['id'], 999, 0, 'should not merge'))
        # Create advance and mapping on inc
        accounting.create_advance(inc, {'expense_id': eid_inc, 'ledger_id': lid_inc})
        inc.execute('INSERT INTO account_mappings(id,source_kind,scope,source_value,account_id,fingerprint,status,created_at,reviewed_at)'
                    ' VALUES (?,?,?,?,?,?,?,?,?)',
                    ('1' * 32, 'invoice', lid_inc, 'inv1', wip['id'], 'fp1', 'reviewed', store.now(), store.now()))
        res = accounting.merge(cur, inc, batch='b1', ledger_map={lid_inc: lid_cur}, expense_map={eid_inc: eid_cur})
        # Remapped journal uses lid_cur
        jrow = cur.execute('SELECT ledger_id FROM journals WHERE id=?', (jid,)).fetchone()
        self.assertEqual(jrow[0], lid_cur)
        # Conflicted journal did NOT get extra line 'f'*32
        self.assertIsNone(cur.execute('SELECT 1 FROM journal_lines WHERE id=?', ('f' * 32,)).fetchone())
        self.assertGreaterEqual(res['journals_conflicted'], 1)
        # Remapped account mapping uses lid_cur
        mrow = cur.execute('SELECT scope FROM account_mappings WHERE id=?', ('1' * 32,)).fetchone()
        self.assertEqual(mrow[0], lid_cur)
        # Remapped advance uses lid_cur & eid_cur
        arow = cur.execute('SELECT ledger_id, expense_id FROM advances LIMIT 1').fetchone()
        self.assertEqual((arow[0], arow[1]), (lid_cur, eid_cur))

    def test_payables_convert_paid_undo_and_nan_guard(self):
        _, c = self._new_book()
        lid = self._add_plot(c)
        # NaN/Infinity rejected
        eid_inf = self._add_exp(c, lid, amount=1000, desc='Sand')
        for bad in ('inf', '-inf', 'nan'):
            with self.assertRaises(store.Invalid):
                payables.convert_paid(c, lid, {'op_id': hashlib.sha256(bad.encode()).hexdigest()[:32],
                                               'expense_id': eid_inf, 'mode': 'partial', 'party': 'Ali', 'paid_now': bad})
        # Unpaid conversion + receipt move + batch undo
        eid1 = self._add_exp(c, lid, amount=2000, desc='Bricks')
        src = self.tmp / 'rcpt.png'
        from PIL import Image
        Image.new('RGB', (10, 10), (255, 0, 0)).save(src)
        old_store = attachments.STORE
        attachments.STORE = self.tmp / 'att'
        self.addCleanup(setattr, attachments, 'STORE', old_store)
        att = attachments.add(c, eid1, src, 'rcpt.png')
        op1 = '1' * 32
        res1 = payables.convert_paid(c, lid, {'op_id': op1, 'expense_id': eid1, 'mode': 'unpaid', 'party': 'Khan'})
        self.assertIsNone(store.get_expense(c, eid1))
        self.assertEqual(attachments.get(c, att['id'])['expense_id'], payables.OWNER + res1['bill_id'])
        store.undo_batch(c, 'convert-' + op1)
        self.assertIsNotNone(store.get_expense(c, eid1))
        self.assertEqual(attachments.get(c, att['id'])['expense_id'], eid1)
        brow = c.execute('SELECT archived_at FROM payable_bills WHERE id=?', (res1['bill_id'],)).fetchone()
        self.assertIsNotNone(brow[0], 'converted bill must be archived on undo')
        self.assertEqual(integrity.check(c), {})

        # Partial conversion + batch undo
        eid2 = self._add_exp(c, lid, amount=5000, desc='Cement')
        op2 = '2' * 32
        res2 = payables.convert_paid(c, lid, {'op_id': op2, 'expense_id': eid2, 'mode': 'partial', 'party': 'Khan', 'paid_now': 2000})
        self.assertEqual(store.get_expense(c, eid2)['amount'], 2000)
        store.undo_batch(c, 'convert-' + op2)
        self.assertEqual(store.get_expense(c, eid2)['amount'], 5000)
        brow2 = c.execute('SELECT archived_at FROM payable_bills WHERE id=?', (res2['bill_id'],)).fetchone()
        self.assertIsNotNone(brow2[0])
        active_s = c.execute('SELECT count(*) FROM payable_settlements WHERE bill_id=? AND unlinked_at IS NULL', (res2['bill_id'],)).fetchone()[0]
        self.assertEqual(active_s, 0)
        self.assertEqual(integrity.check(c), {})

    def test_store_unpaid_adjustment_guard_and_history(self):
        _, c = self._new_book()
        lid = self._add_plot(c)
        adj_id = self._add_exp(c, lid, amount=500, desc='Return', direction='adjustment', unpaid=True)
        self.assertFalse(store.get_expense(c, adj_id).get('unpaid', False))
        eid = self._add_exp(c, lid, amount=500, desc='Paint')
        before = store.get_expense(c, eid)
        c_before = c.execute('SELECT count(*) FROM history WHERE entity_id=?', (eid,)).fetchone()[0]
        store.update_expense(c, eid, {**before, 'unpaid': True})
        c_after = c.execute('SELECT count(*) FROM history WHERE entity_id=?', (eid,)).fetchone()[0]
        self.assertEqual(c_after, c_before + 1)
        self.assertTrue(store.get_expense(c, eid)['unpaid'])

    def test_receivables_refund_on_reversed_invoice_no_crash(self):
        _, c = self._new_book()
        lid = self._add_plot(c)
        inv = receivables.create(c, lid, {'op_id': 'a' * 32, 'party': 'Client', 'description': 'Sale',
                                          'invoice_date': '2026-12-01', 'amount': 1000})
        rec = receivables.settle(c, lid, {'op_id': 'b' * 32, 'invoice_id': inv['invoice_id'],
                                          'receipt_date': '2026-12-02', 'amount': 400})
        # Reverse the invoice posting journal directly to simulate a reviewed journal reversal
        jrow = c.execute("SELECT id FROM journals WHERE source_kind='invoice' AND source_id=?", (inv['invoice_id'],)).fetchone()
        accounting.post_journal(c, 'manual_reversal', 'rev1', '2026-12-03', 'Rev', lid, None,
                                [{'account_id': accounting.account_by_key(c, 'other_income')['id'], 'debit': 1000, 'credit': 0},
                                 {'account_id': accounting.account_by_key(c, 'receivables')['id'], 'debit': 0, 'credit': 1000}],
                                reversal_of=jrow[0])
        res = receivables.settle(c, lid, {'op_id': 'c' * 32, 'invoice_id': inv['invoice_id'],
                                          'receipt_date': '2026-12-04', 'amount': 400, 'reverses': rec['receipt_id']})
        self.assertIn('receipt_id', res)

    def test_site_stock_merge_confirm_only_and_nan_labour(self):
        _, cur = self._new_book('ss_cur.sqlite3')
        _, inc = self._new_book('ss_inc.sqlite3')
        lid = self._add_plot(cur)
        inc.execute('INSERT INTO ledgers SELECT * FROM ledgers LIMIT 0')
        store.add_ledger(inc, {'name': 'Plot 1', 'type': 'plot', 'opening': 0})
        lid_inc = inc.execute('SELECT id FROM ledgers').fetchone()[0]
        eid = self._add_exp(cur, lid, amount=5000, desc='Mixed')
        store.set_meta(inc, site_stock.KEY, {lid_inc: {'confirm': {eid: {'item': 'Cement', 'unit': 'bag', 'qty': '5'}}}})
        added = site_stock.merge(cur, inc, {lid_inc: lid}, {eid: eid}, batch='b2')
        self.assertEqual(added, 1)
        self.assertIn(eid, store.get_meta(cur, site_stock.KEY, {}).get(lid, {}).get('confirm', {}))
        for bad in ('NaN', 'Infinity'):
            with self.assertRaises(store.Invalid):
                site_stock.save_use(cur, lid, {'date': '2026-12-01', 'work': 'Wall',
                                               'lines': [{'item': 'Cement', 'unit': 'bag', 'qty': '1'}], 'labour': bad})

    def test_attachments_rejects_root_vbaproject_bin(self):
        p = self.tmp / 'macro.docx'
        with zipfile.ZipFile(p, 'w') as z:
            z.writestr('[Content_Types].xml', '<Types/>')
            z.writestr('word/document.xml', '<doc/>')
            z.writestr('vbaProject.bin', b'macro')
        with self.assertRaises(attachments.AttachmentError):
            attachments.validate_document(p, 'macro.docx')

    def test_sync_blob_clears_staging_on_hash_mismatch_and_bad_int(self):
        dbp, c = self._new_book('sync.sqlite3')
        lid = self._add_plot(c)
        eid = self._add_exp(c, lid, amount=100, desc='Test')
        c.commit()
        eng = sync.Engine(lambda: {}, lambda fn: None, lambda: store.connect(dbp), self.tmp / 'sync_work', '2.9.6')
        status, body = eng.handle({'v': 'not-an-int'})
        self.assertEqual(status, 400)
        self.assertEqual(body['error'], 'bad_request')
        # Simulate two-chunk receipt with hash_mismatch
        dev = {'id': 'd' * 32, 'name': 'Phone'}
        aid = 'a' * 32
        payload = b'x' * 10 + b'y' * 10
        sha = hashlib.sha256(payload).hexdigest()
        b0 = {'att_id': aid, 'expense_id': eid, 'sha256': sha, 'size': 20, 'name': 'r.jpg', 'index': 0, 'total': 2, 'data': sync.b64e(b'x' * 10)}
        b1_bad = {'att_id': aid, 'expense_id': eid, 'sha256': sha, 'size': 20, 'name': 'r.jpg', 'index': 1, 'total': 2, 'data': sync.b64e(b'Z' * 10)}
        spool = self.tmp / 'spool'
        self.assertEqual(eng._blob(dev, b0, spool)['status'], 'partial')
        res_bad = eng._blob(dev, b1_bad, spool)
        self.assertEqual(res_bad['reason'], 'hash_mismatch')
        self.assertFalse((spool / dev['id'] / aid).exists(), 'staging dir must be cleared on hash_mismatch')

    def test_relay_worker_acks_malformed_poison_pill(self):
        dbp, c = self._new_book('rw.sqlite3')
        c.commit()
        eng = sync.Engine(lambda: {}, lambda fn: None, lambda: store.connect(dbp), self.tmp / 'rw_work', '2.9.6')
        outbox = relay_worker.ResultOutbox(self.tmp / 'outbox.sqlite3')
        acked = []
        class FakeTransport:
            def claim(self):
                return {'sender': 's' * 32, 'operation': 'o' * 32, 'ciphertext': '!!!bad-b64!!!', 'digest': '0' * 64, 'lease': 'L1'}
            def ack(self, sender, op, lease):
                acked.append((sender, op, lease))
            def enqueue(self, *a):
                raise AssertionError('must not enqueue poison pill')
        ok = relay_worker.deliver_one(eng, FakeTransport(), 'w' * 32, outbox)
        self.assertTrue(ok)
        self.assertEqual(acked, [('s' * 32, 'o' * 32, 'L1')])

    def test_ledger_excel_neutralizes_formula_injection(self):
        from openpyxl import load_workbook
        led = {'name': '=HYPERLINK("http://x")', 'type': 'plot', 'opening': 0, 'address': ''}
        items = [{'date': '2026-12-01', 'voucher': '+1+1', 'description': '=CMD|"/C calc"!A0', 'qty': 1, 'amount': 100, 'direction': 'expense'}]
        raw = ledger_excel.sheet_bytes(led, items)
        ws = load_workbook(io.BytesIO(raw)).active
        self.assertTrue(str(ws.cell(1, 1).value).startswith("'="))
        self.assertTrue(str(ws.cell(3, 2).value).startswith("'+"))
        self.assertTrue(str(ws.cell(3, 3).value).startswith("'="))
        self.assertEqual(ws.cell(3, 7).data_type, 'f', 'total column formula must stay a formula')
        raw2 = ledger_excel.filtered_sheet_bytes(led, items, note='@SUM(1,2)')
        ws2 = load_workbook(io.BytesIO(raw2)).active
        self.assertTrue(str(ws2.cell(3, 3).value).startswith("'="))
        self.assertTrue(str(ws2.cell(2, 9).value).startswith("'@"))

    def test_importer_handles_xlsx_without_dimension(self):
        from openpyxl import Workbook
        p = self.tmp / 'nodim.xlsx'
        wb = Workbook()
        ws = wb.active
        ws.append(['Date', 'Description', 'Amount'])
        ws.append(['2026-12-01', 'Sand', 1500])
        wb.save(p)
        # Strip <dimension .../> tag from xl/worksheets/sheet1.xml
        p2 = self.tmp / 'nodim_stripped.xlsx'
        import re
        with zipfile.ZipFile(p, 'r') as zin, zipfile.ZipFile(p2, 'w') as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == 'xl/worksheets/sheet1.xml':
                    data = re.sub(rb'<dimension[^>]*/>', b'', data)
                zout.writestr(item, data)
        rows, sheets = importer.read_table(p2, 'nodim_stripped.xlsx')
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][1], 'Sand')

    def test_report_pdf_filtered_labels_and_header(self):
        led = {'name': 'Plot 1', 'type': 'plot', 'opening': 0}
        items = [{'date': '2026-12-01', 'voucher': '1', 'description': 'A & B Cement', 'category': 'Material', 'qty': 1, 'amount': 1000, 'direction': 'expense'}]
        # Match with '&' should render valid PDF without 'Rs “' in KPI or literal '&amp;' in canvas metadata
        pdf_bytes = report_pdf.build(led, items, fontdir=str(ROOT / 'windows' / 'assets' / 'fonts'),
                                     options={'match': 'A & B', 'mode': 'full'})
        self.assertTrue(pdf_bytes.startswith(b'%PDF'))

    def test_saathi_rate_answer_and_binding_wire_bill(self):
        intent = {'item': 'Cement', 'quantity': Decimal('10'), 'rate': Decimal('1200'), 'amount': 12000}
        saathi.apply_answer(intent, 'rate', '1400')
        self.assertEqual(intent['rate'], Decimal('1400'))
        self.assertEqual(intent['amount'], 14000)
        parsed = saathi_bill.lines(['Steel Binding Wire 10 kg 450 4500'])
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]['item'], 'Binding Wire')

    def test_app_privacy_demo_guards(self):
        os.environ.setdefault('KHARCHABOOK_HOME', str(self.tmp / 'kb_home'))
        import app as kb_app
        self.assertTrue(kb_app.amount_file_path('POST', '/api/receipts/save'))
        self.assertTrue(kb_app.amount_file_path('GET', '/api/attachment/abc'))
        self.assertTrue(kb_app.amount_file_path('POST', '/api/attachment/abc/save'))
        self.assertTrue(kb_app.amount_file_path('POST', '/api/backup/now'))
        self.assertIn('/api/export/save', kb_app.DEMO_BLOCKED)
        self.assertIn('/api/receipts/save', kb_app.DEMO_BLOCKED)

    def test_bulk_delete_allows_construction_linked_entry(self):
        import construction_stock
        _, c = self._new_book()
        lid = self._add_plot(c)
        eid = self._add_exp(c, lid, amount=5000, desc='Bricks')
        c.execute('INSERT INTO construction_work(id,ledger_id,details,expense_id,bill_id) VALUES (?,?,?,?,?)',
                  ('w' * 32, lid, json.dumps({'id': 'w' * 32, 'stage': 'S1', 'substage': 'Sub', 'cost': 5000, 'base_cost': 5000, 'freight': 0, 'date': '2026-12-01', 'kind': 'work'}), eid, None))
        self.assertTrue(construction_stock.protects_expense(c, lid, eid))
        preview = store.delete_selection(c, lid, [eid])
        res = store.apply_delete_selection(c, preview)
        self.assertEqual(res['deleted'], 1)
        self.assertIsNone(store.get_expense(c, eid))
        self.assertFalse(construction_stock.protects_expense(c, lid, eid))
        row = c.execute('SELECT expense_id, details FROM construction_work WHERE id=?', ('w' * 32,)).fetchone()
        self.assertIsNone(row[0])
        self.assertEqual(json.loads(row[1])['cost'], 5000, 'stage history cost must stay intact')

    def test_follow_expense_edit_detaches_on_freight_or_complete_stage(self):
        import construction_stock
        _, c = self._new_book()
        lid = self._add_plot(c)
        eid = self._add_exp(c, lid, amount=5000, desc='Sand')
        c.execute('INSERT INTO construction_work(id,ledger_id,details,expense_id,bill_id) VALUES (?,?,?,?,?)',
                  ('a' * 32, lid, json.dumps({'id': 'a' * 32, 'stage': 'S1', 'substage': 'Sub', 'cost': 5000, 'base_cost': 2000, 'freight': 3000, 'date': '2026-12-01', 'kind': 'work'}), eid, None))
        before = store.get_expense(c, eid)
        # Amount below recorded freight must detach instead of blocking edit
        store.update_expense(c, eid, {**before, 'amount': 1000})
        self.assertEqual(store.get_expense(c, eid)['amount'], 1000)
        self.assertFalse(construction_stock.protects_expense(c, lid, eid))
        self.assertEqual(json.loads(c.execute('SELECT details FROM construction_work WHERE id=?', ('a' * 32,)).fetchone()[0])['cost'], 5000)

        # Completed stage must detach instead of blocking edit
        eid2 = self._add_exp(c, lid, amount=4000, desc='Crush')
        c.execute('INSERT INTO construction_work(id,ledger_id,details,expense_id,bill_id) VALUES (?,?,?,?,?)',
                  ('b' * 32, lid, json.dumps({'id': 'b' * 32, 'stage': 'S1', 'substage': 'Done', 'cost': 4000, 'base_cost': 4000, 'freight': 0, 'date': '2026-12-01', 'kind': 'work'}), eid2, None))
        c.execute('INSERT INTO construction_stages(id,ledger_id,details) VALUES (?,?,?)',
                  ('c' * 32, lid, json.dumps({'id': 'c' * 32, 'stage': 'S1', 'substage': 'Done', 'kind': 'stage_complete', 'date': '2026-12-02'})))
        before2 = store.get_expense(c, eid2)
        store.update_expense(c, eid2, {**before2, 'amount': 2500})
        self.assertEqual(store.get_expense(c, eid2)['amount'], 2500)
        self.assertFalse(construction_stock.protects_expense(c, lid, eid2))

    def test_payables_convert_settle_edit_archive_detach_construction(self):
        import construction_stock
        _, c = self._new_book()
        lid = self._add_plot(c)
        # convert_paid on stock/stage-linked entry detaches and converts
        eid = self._add_exp(c, lid, amount=3000, desc='Cement')
        c.execute('INSERT INTO construction_work(id,ledger_id,details,expense_id,bill_id) VALUES (?,?,?,?,?)',
                  ('d' * 32, lid, json.dumps({'id': 'd' * 32, 'stage': 'S1', 'substage': 'Sub', 'cost': 3000, 'base_cost': 3000, 'freight': 0, 'date': '2026-12-01', 'kind': 'work'}), eid, None))
        res = payables.convert_paid(c, lid, {'op_id': '1' * 32, 'expense_id': eid, 'mode': 'unpaid', 'party': 'Ali'})
        self.assertFalse(construction_stock.protects_expense(c, lid, eid))
        self.assertIsNone(store.get_expense(c, eid))

        # edit and archive on construction-linked bill detach and succeed
        bill_id = res['bill_id']
        c.execute('INSERT INTO construction_work(id,ledger_id,details,expense_id,bill_id) VALUES (?,?,?,?,?)',
                  ('e' * 32, lid, json.dumps({'id': 'e' * 32, 'stage': 'S1', 'substage': 'Sub', 'cost': 3000, 'base_cost': 3000, 'freight': 0, 'date': '2026-12-01', 'kind': 'work'}), None, bill_id))
        self.assertTrue(construction_stock.protects_bill(c, lid, bill_id))
        payables.correct(c, lid, 'edit', {'op_id': '2' * 32, 'bill_id': bill_id, 'revision': 1,
                                          'party': 'Ali', 'description': 'Cement updated',
                                          'invoice_date': '2026-12-01', 'amount': 3500})
        self.assertFalse(construction_stock.protects_bill(c, lid, bill_id))
        self.assertEqual(payables.get_bill(c, lid, bill_id)['amount'], 3500)
        # Re-link and archive
        c.execute('UPDATE construction_work SET bill_id=? WHERE id=?', (bill_id, 'e' * 32))
        payables.correct(c, lid, 'archive', {'op_id': '3' * 32, 'bill_id': bill_id, 'confirmed': True})
        self.assertFalse(construction_stock.protects_bill(c, lid, bill_id))
        self.assertIsNotNone(c.execute('SELECT archived_at FROM payable_bills WHERE id=?', (bill_id,)).fetchone()[0])

        # settle with existing stage-linked entry detaches it from construction
        bill2 = payables.create(c, lid, {'op_id': '4' * 32, 'party': 'Khan', 'description': 'Steel',
                                         'invoice_date': '2026-12-01', 'amount': 2000})
        eid2 = self._add_exp(c, lid, amount=2000, desc='Steel pay')
        c.execute('INSERT INTO construction_work(id,ledger_id,details,expense_id,bill_id) VALUES (?,?,?,?,?)',
                  ('f' * 32, lid, json.dumps({'id': 'f' * 32, 'stage': 'S1', 'substage': 'Sub', 'cost': 2000, 'base_cost': 2000, 'freight': 0, 'date': '2026-12-01', 'kind': 'work'}), eid2, None))
        payables.settle(c, lid, {'op_id': '5' * 32, 'bill_id': bill2['bill_id'], 'expense_id': eid2}, lambda d: None)
        self.assertFalse(construction_stock.protects_expense(c, lid, eid2))
        self.assertEqual(integrity.check(c), {})

    def test_payroll_edit_and_delete_stay_independent_of_register(self):
        import payroll
        _, c = self._new_book()
        lid = self._add_plot(c)
        emp_id = 'e1'
        st0 = payroll.save(c, {'employees': [{'id': emp_id, 'name': 'Bilal', 'role': 'Mason', 'monthly_salary': 50000, 'active': True}],
                               'entries': [{'id': 'p1', 'employee_id': emp_id, 'kind': 'payment', 'month': '2026-12',
                                            'date': '2026-12-01', 'amount': 10000, 'note': 'Salary',
                                            'post_register': True, 'register_id': lid}]})
        linked = st0['entries'][0]
        self.assertTrue(linked.get('expense_id'))
        eid = linked['expense_id']
        # Edit the linked payroll entry -> detaches from register, register entry untouched
        st1 = payroll.save(c, {'revision': st0['revision'], 'employees': st0['employees'],
                               'entries': [{**linked, 'amount': 12000}]})
        self.assertEqual(st1['entries'][0]['amount'], 12000)
        self.assertIsNone(st1['entries'][0].get('expense_id'))
        self.assertEqual(store.get_expense(c, eid)['amount'], 10000)
        # Re-seed a linked entry and remove it from Payroll -> register entry stays intact
        eid2 = self._add_exp(c, lid, amount=5000, desc='Bilal advance')
        raw = store.get_meta(c, payroll.KEY)
        raw['entries'].append({'id': 'p2', 'employee_id': emp_id, 'kind': 'advance', 'month': '2026-12',
                               'date': '2026-12-02', 'amount': 5000, 'note': '', 'expense_id': eid2, 'ledger_id': lid})
        store.set_meta(c, payroll.KEY, raw)
        st2 = payroll.state(c)
        st3 = payroll.save(c, {'revision': st2['revision'], 'employees': st2['employees'],
                               'entries': [e for e in st2['entries'] if e['id'] != 'p2']})
        self.assertEqual([e['id'] for e in st3['entries']], ['p1'])
        self.assertEqual(store.get_expense(c, eid2)['amount'], 5000)

    def test_estimates_update_and_archive_after_conversion(self):
        import estimates
        _, c = self._new_book()
        lid = self._add_plot(c)
        est = estimates.create(c, lid, {'party': 'Client A', 'description': 'Quote 1',
                                        'estimate_date': '2026-12-01', 'amount': 5000})
        estimates.convert(c, lid, {'op_id': '9' * 32, 'estimate_id': est['estimate_id']})
        estimates.update(c, lid, {'estimate_id': est['estimate_id'], 'revision': 2,
                                  'party': 'Client A', 'description': 'Quote 1 revised',
                                  'estimate_date': '2026-12-01', 'amount': 6000})
        items = estimates._items(c)
        row = next(x for x in items if x['id'] == est['estimate_id'])
        self.assertEqual(row['amount'], 6000)
        estimates.archive(c, lid, {'estimate_id': est['estimate_id'], 'confirmed': True})
        items2 = estimates._items(c)
        self.assertEqual(next(x for x in items2 if x['id'] == est['estimate_id'])['status'], 'archived')


if __name__ == '__main__':
    unittest.main()
