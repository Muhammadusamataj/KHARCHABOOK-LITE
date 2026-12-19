"""Focused bank reconciliation tests.

A bank statement line is external evidence: it never posts a journal and never
changes a register expense. Clearing is an explicit, replay-protected match
between one statement line and one journal line on the reviewed cash/bank GL,
requiring exact agreement on amount and direction. A correction reverses a
match before the line can be archived. Nothing is inferred from expense totals.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class BankReconciliation(unittest.TestCase):
    def setUp(self):
        self.pc = Env('bankrecon')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {
            'name': 'Synthetic bank recon', 'type': 'plot', 'opening': 1000})[1]['id']
        self.cb_accounts = '/api/cashbank/accounts?ledger=' + self.lid
        self.transfer_route = '/api/cashbank/transfers?ledger=' + self.lid
        self.statements = '/api/bankrecon/statements?ledger=' + self.lid
        self.report_route = '/api/bankrecon/report?ledger=' + self.lid
        self.match_route = '/api/bankrecon/match?ledger=' + self.lid
        self.reverse_route = '/api/bankrecon/reverse?ledger=' + self.lid
        self.archive_route = '/api/bankrecon/archive?ledger=' + self.lid

    # ---------------------------------------------------------------- helpers
    def post(self, path, data):
        code, result, _ = self.pc.post(path, data)
        self.assertEqual(code, 200, result)
        return result

    def gl_account(self, name, code):
        payload = {'op_id': uuid4().hex, 'name': name, 'account_type': 'asset',
                   'code': code, 'grouping': 0}
        code_no, result, _ = self.pc.post('/api/accounting/accounts', payload)
        self.assertEqual(code_no, 200, result)
        return result['id']

    def cb_account(self, reference, name, gl_id):
        return self.post(self.cb_accounts, {'reference': reference, 'name': name,
                                            'account_type': 'bank', 'account_id': gl_id})

    def pair(self):
        source = self.cb_account('BANK-A', 'Bank A', self.gl_account('Bank A GL', '1190'))
        target = self.cb_account('BANK-B', 'Bank B', self.gl_account('Bank B GL', '1191'))
        return source, target

    def transfer(self, source, target, amount=2500):
        return self.post(self.transfer_route, {
            'op_id': uuid4().hex, 'from_account_id': source['id'], 'to_account_id': target['id'],
            'amount': amount, 'transfer_date': '2026-11-15', 'reference': 'TR-001',
            'description': 'Move to second account'})

    def ledger(self):
        return self.pc.get('/api/ledger/' + self.lid)[1]

    def report(self, account):
        return self.pc.get(self.report_route + '&account_id=' + account['id'])[1]

    def statement_page(self, account=None):
        route = self.statements + ('&account_id=' + account['id'] if account else '')
        return self.pc.get(route)[1]['items']

    def line(self, amount, direction, date='2026-11-15', reference='TXN'):
        return {'statement_date': date, 'description': 'Bank ' + direction,
                'reference': reference, 'amount': amount, 'direction': direction}

    def import_lines(self, account, lines, ref='STMT-01'):
        payload = {'op_id': uuid4().hex, 'account_id': account['id'],
                   'statement_ref': ref, 'lines': lines}
        return payload, self.post(self.statements, payload)

    def match(self, account, posting, statement_line):
        return self.post(self.match_route, {
            'op_id': uuid4().hex, 'account_id': account['id'],
            'statement_line_id': statement_line['id'], 'journal_line_id': posting['journal_line_id']})

    # ---------------------------------------------------------------- tests
    def test_statement_lines_are_external_evidence_and_replay_safe(self):
        source, target = self.pair()
        self.transfer(source, target, 2500)
        before = self.ledger()
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            journals_before = conn.execute('SELECT count(*) FROM journals').fetchone()[0]

        payload, result = self.import_lines(source, [self.line(2500, 'money_out')])
        self.assertEqual(len(result['line_ids']), 1)
        self.assertEqual(self.pc.post(self.statements, payload)[1], result, 'op_id replay is stable')
        self.assertEqual(self.pc.post(self.statements, {**payload, 'statement_ref': 'CHANGED'})[0], 400,
                         'a reused operation ID with different details is rejected')
        self.assertEqual(len(self.statement_page(source)), 1, 'replay does not duplicate lines')
        self.assertEqual(self.ledger(), before, 'statement lines never change register expenses')

        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM expenses').fetchone()[0], 0)
            self.assertEqual(conn.execute('SELECT count(*) FROM journals').fetchone()[0], journals_before,
                             'recording a statement posts no journal')
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertNotIn('bank_statement', kinds)

    def test_match_requires_exact_amount_and_direction_and_is_single(self):
        source, target = self.pair()
        self.transfer(source, target, 2500)
        self.import_lines(source, [self.line(2500, 'money_out'), self.line(900, 'money_in', reference='CR')])
        rep = self.report(source)
        posting = next(row for row in rep['book_lines'] if row['direction'] == 'money_out')
        out_line = next(row for row in rep['statement_lines'] if row['direction'] == 'money_out')
        in_line = next(row for row in rep['statement_lines'] if row['direction'] == 'money_in')

        self.assertEqual(self.pc.post(self.match_route, {
            'op_id': uuid4().hex, 'account_id': source['id'],
            'statement_line_id': in_line['id'], 'journal_line_id': posting['journal_line_id']})[0], 400,
            'a mismatched amount and direction cannot be matched')
        matched = self.match(source, posting, out_line)
        self.assertTrue(matched['match_id'])
        self.assertEqual(self.pc.post(self.match_route, {
            'op_id': uuid4().hex, 'account_id': source['id'],
            'statement_line_id': out_line['id'], 'journal_line_id': posting['journal_line_id']})[0], 400,
            'a cleared line cannot be matched again')
        cleared = next(row for row in self.statement_page(source) if row['id'] == out_line['id'])
        self.assertTrue(cleared['cleared'])
        self.assertEqual(cleared['match_id'], matched['match_id'])

    def test_unreviewed_account_cannot_clear_a_line(self):
        source, target = self.pair()
        self.transfer(source, target, 2500)
        self.import_lines(source, [self.line(2500, 'money_out')])
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            conn.execute("DELETE FROM account_mappings WHERE source_kind='cash_account' AND source_value=?",
                         (source['id'],))
        rep = self.report(source)
        posting = rep['book_lines'][0]
        out_line = rep['statement_lines'][0]
        self.assertTrue(rep['needs_review'])
        self.assertEqual(self.pc.post(self.match_route, {
            'op_id': uuid4().hex, 'account_id': source['id'],
            'statement_line_id': out_line['id'], 'journal_line_id': posting['journal_line_id']})[0], 400,
            'an unreviewed cash/bank account cannot clear statement lines')

    def test_changed_entry_leaves_a_cleared_line_for_review(self):
        source, target = self.pair()
        eid = add(self.pc, self.lid, 'Paid from bank', 1200)
        self.post('/api/accounting/paid-from', {'expense_ids': [eid], 'account_id': source['account_id']})
        self.import_lines(source, [self.line(1200, 'money_out')])
        rep = self.report(source)
        posting = next(row for row in rep['book_lines'] if row['source_id'] == eid)
        out_line = next(row for row in rep['statement_lines'] if row['direction'] == 'money_out')
        self.match(source, posting, out_line)
        self.assertFalse(self.report(source)['orphan_matches'])

        row = next(x for x in self.ledger()['items'] if x['id'] == eid)
        body = {k: row.get(k) for k in ('ledger_id', 'date', 'voucher', 'description', 'category',
                                       'subcategory', 'qty', 'unit', 'rate', 'amount', 'direction')}
        body['amount'] = 1300
        code, result, _ = self.pc.put('/api/expense/' + eid, body)
        self.assertEqual(code, 200, result)
        after = self.report(source)
        self.assertEqual(len(after['orphan_matches']), 1,
                         'a clearing whose posting changed is shown, not trusted as cleared')
        self.assertEqual(after['summary']['orphan_matches'], 1)

    def test_report_separates_book_statement_and_unexplained_difference(self):
        source, target = self.pair()
        self.transfer(source, target, 2500)
        self.import_lines(source, [self.line(2500, 'money_out'), self.line(900, 'money_in', reference='CR')])
        rep = self.report(source)
        summary = rep['summary']
        self.assertEqual(summary['book_money_out'], 2500)
        self.assertEqual(summary['statement_money_out'], 2500)
        self.assertEqual(summary['statement_money_in'], 900)
        self.assertEqual(summary['unexplained_difference'], 900,
                         'the unmatched statement-only money in is a reconciling item')
        self.assertEqual(summary['uncleared_statement_lines'], 2)

        posting = next(row for row in rep['book_lines'] if row['direction'] == 'money_out')
        out_line = next(row for row in rep['statement_lines'] if row['direction'] == 'money_out')
        self.match(source, posting, out_line)
        summary = self.report(source)['summary']
        self.assertEqual(summary['matched_book_out'], 2500)
        self.assertEqual(summary['matched_statement_out'], 2500)
        self.assertEqual(summary['uncleared_statement_lines'], 1)
        self.assertEqual(summary['unexplained_difference'], 900)

    def test_reverse_then_archive_correction_keeps_history(self):
        source, target = self.pair()
        self.transfer(source, target, 2500)
        self.import_lines(source, [self.line(2500, 'money_out')])
        rep = self.report(source)
        posting, out_line = rep['book_lines'][0], rep['statement_lines'][0]
        match_id = self.match(source, posting, out_line)['match_id']

        self.assertEqual(self.pc.post(self.archive_route, {'op_id': uuid4().hex,
            'statement_line_id': out_line['id'], 'confirmed': True})[0], 400,
            'a cleared line must be reversed before archiving')
        reverse = {'op_id': uuid4().hex, 'match_id': match_id}
        result = self.post(self.reverse_route, reverse)
        self.assertEqual(self.pc.post(self.reverse_route, reverse)[1], result, 'reverse replay is stable')
        self.assertEqual(self.pc.post(self.reverse_route, {'op_id': uuid4().hex, 'match_id': match_id})[0], 400,
                         'an already reversed match cannot be reversed again')
        self.assertFalse(next(row for row in self.statement_page(source) if row['id'] == out_line['id'])['cleared'])

        archive = {'op_id': uuid4().hex, 'statement_line_id': out_line['id'], 'confirmed': True}
        archived = self.post(self.archive_route, archive)
        self.assertEqual(self.pc.post(self.archive_route, archive)[1], archived, 'archive replay is stable')
        self.assertEqual(self.statement_page(source), [], 'archived line leaves the active view')

    def test_backup_merge_is_opt_in_and_idempotent(self):
        folder = str(self.pc.home / 'bankrecon-merge-fixtures')
        baseline = self.pc.post('/api/backup/save', {'folder': folder})[1]['path']
        source, target = self.pair()
        self.transfer(source, target, 2500)
        self.import_lines(source, [self.line(2500, 'money_out')])
        rep = self.report(source)
        self.match(source, rep['book_lines'][0], rep['statement_lines'][0])
        before = self.ledger()
        incoming = self.pc.post('/api/backup/save', {'folder': folder})[1]['path']

        def inspect(path):
            code, result, _ = self.pc.post('/api/restore/inspect-path', {'path': path})
            self.assertEqual(code, 200, result)
            return result

        def restore(preview, mode='merge', **flags):
            code, result, _ = self.pc.post('/api/restore/apply', {'token': preview['token'],
                'mode': mode, **flags})
            self.assertEqual(code, 200, result)
            return result

        restore(inspect(baseline), 'replace')
        self.assertEqual(self.statement_page(), [])
        preview = inspect(incoming)
        self.assertEqual(preview['plan']['bankrecon'],
                         {'bank_statement_lines': 1, 'bank_recon_matches': 1, 'shared_ids': 0})
        restore(preview, include_accounting=True, include_cashbank=True)
        self.assertEqual(self.statement_page(), [], 'bank reconciliation stays out unless explicitly included')

        result = restore(inspect(incoming), include_accounting=True, include_cashbank=True,
                         include_bankrecon=True)
        self.assertEqual((result['bank_statement_lines_added'], result['bank_recon_matches_added']), (1, 1))
        self.assertEqual(len(self.statement_page()), 1)
        self.assertEqual(self.ledger(), before, 'restore never changes register expenses')

        repeated = restore(inspect(incoming), include_accounting=True, include_cashbank=True,
                           include_bankrecon=True)
        self.assertEqual((repeated['bank_statement_lines_added'], repeated['bank_statement_lines_already_here']),
                         (0, 1))
        self.assertEqual(len(self.statement_page()), 1)



    # ---------------------------------------------------------------- statement CSV import (Feature 3, evidence-only)
    def statement_csv(self, rows, name='stmt.csv'):
        path = self.pc.home / name
        content = '\n'.join([','.join([str(c) for c in r]) for r in rows]) + '\n'
        path.write_text(content, encoding='utf-8')
        return str(path)

    def import_inspect(self, path):
        code, result, _ = self.pc.upload('/api/bankrecon/import/inspect?ledger=' + self.lid, path)
        self.assertEqual(code, 200, result)
        return result

    def import_preview(self, token, account_id, header_row, mapping, date_order='dmy'):
        payload = {'token': token, 'account_id': account_id, 'header_row': header_row,
                   'mapping': mapping, 'date_order': date_order}
        code, result, _ = self.pc.post('/api/bankrecon/import/preview?ledger=' + self.lid, payload)
        self.assertEqual(code, 200, result)
        return result

    def import_apply(self, token, preview_id, account_id, rows, reviewed_rows=None, op_id=None, expect=200):
        payload = {'op_id': op_id or uuid4().hex, 'token': token, 'preview_id': preview_id,
                   'account_id': account_id, 'rows': rows, 'reviewed_rows': reviewed_rows or []}
        code, result, _ = self.pc.post('/api/bankrecon/import/apply?ledger=' + self.lid, payload)
        if expect == 200:
            self.assertEqual(code, 200, result)
        else:
            self.assertEqual(code, expect, result)
        return result

    def test_statement_csv_import_preview_mapping_and_apply_evidence_only(self):
        source, target = self.pair()
        before = self.ledger()
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            journals_before = conn.execute('SELECT count(*) FROM journals').fetchone()[0]
        csv_path = self.statement_csv([
            ['Date', 'Description', 'Money in', 'Money out', 'Reference'],
            ['01/11/2026', 'Salary deposit', '5000', '', 'S1'],
            ['02/11/2026', 'Tea', '', '200', 'T1'],
        ])
        ins = self.import_inspect(csv_path)
        self.assertEqual(ins['rows'], 3)
        det = ins['detected']
        self.assertEqual(det['header_row'], 0)
        self.assertIn('date', det['mapping'])
        self.assertIn('description', det['mapping'])
        prev = self.import_preview(ins['token'], source['id'], det['header_row'], det['mapping'])
        self.assertEqual(prev['counts'], {'new': 2, 'possible': 0, 'error': 0})
        rows = [i['row'] for i in prev['items']]
        op_id = uuid4().hex
        result = self.import_apply(ins['token'], prev['preview_id'], source['id'], rows, op_id=op_id)
        self.assertEqual(result['imported'], 2)
        self.assertEqual(len(result['line_ids']), 2)
        # replay safe
        again = self.import_apply(ins['token'], prev['preview_id'], source['id'], rows, op_id=op_id)
        self.assertEqual(again, result)
        lines = self.statement_page(source)
        self.assertEqual(len(lines), 2)
        by_desc = {l['description']: l for l in lines}
        self.assertEqual((by_desc['Salary deposit']['amount'], by_desc['Salary deposit']['direction']), (5000, 'money_in'))
        self.assertEqual((by_desc['Tea']['amount'], by_desc['Tea']['direction']), (200, 'money_out'))
        self.assertEqual(by_desc['Salary deposit']['reference'], 'S1')
        self.assertFalse(any(l['cleared'] for l in lines))
        self.assertEqual(self.ledger(), before, 'importing statements never changes register expenses')
        with self.pc.app.store.connect(self.pc.app.DB) as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM expenses').fetchone()[0], 0)
            self.assertEqual(conn.execute('SELECT count(*) FROM journals').fetchone()[0], journals_before,
                             'importing statements posts no journal')
            kinds = [row[0] for row in conn.execute('SELECT DISTINCT source_kind FROM journals')]
            self.assertNotIn('bank_statement', kinds)

    def test_statement_csv_import_duplicate_flags_and_review_required(self):
        source, _ = self.pair()
        # existing line to trigger possible duplicate
        self.import_lines(source, [self.line(5000, 'money_in', date='2026-11-01', reference='S1')])
        csv_path = self.statement_csv([
            ['Date', 'Description', 'Amount', 'Reference'],
            ['01/11/2026', 'Salary deposit', '5000', 'S1'],   # possible duplicate of existing
            ['02/11/2026', 'Shop', '-300', 'X1'],              # new
            ['02/11/2026', 'Shop', '-300', 'X1'],              # repeated in file -> possible/review
            ['bad', 'Broken', 'abc', ''],                      # error
        ])
        ins = self.import_inspect(csv_path)
        det = ins['detected']
        prev = self.import_preview(ins['token'], source['id'], det['header_row'], det['mapping'])
        by_row = {i['row']: i for i in prev['items']}
        self.assertEqual(by_row[2]['status'], 'possible')
        self.assertTrue(by_row[2]['requires_review'])
        self.assertEqual(by_row[3]['status'], 'new')
        self.assertEqual(by_row[4]['status'], 'possible')  # repeated in file
        self.assertTrue(by_row[4]['requires_review'])
        self.assertEqual(by_row[5]['status'], 'error')
        self.assertEqual(prev['counts']['error'], 1)
        # selecting error row rejected
        self.import_apply(ins['token'], prev['preview_id'], source['id'], [5], expect=400)
        # flagged row without review rejected
        self.import_apply(ins['token'], prev['preview_id'], source['id'], [2, 3], reviewed_rows=[], expect=400)
        # import row 3 (new but warning-flagged: negative amount treated as money out) only with explicit review
        result = self.import_apply(ins['token'], prev['preview_id'], source['id'], [3], reviewed_rows=[3])
        self.assertEqual(result['imported'], 1)
        self.assertEqual(len(self.statement_page(source)), 2)  # 1 existing + 1 imported
        # after apply, re-preview against current state marks that row as possible duplicate
        prev2 = self.import_preview(ins['token'], source['id'], det['header_row'], det['mapping'])
        by2 = {i['row']: i for i in prev2['items']}
        self.assertEqual(by2[3]['status'], 'possible')
        self.assertTrue(by2[3]['requires_review'])
        # reviewed import of flagged rows works when explicitly reviewed
        ins2 = self.import_inspect(csv_path)
        prev3 = self.import_preview(ins2['token'], source['id'], ins2['detected']['header_row'], ins2['detected']['mapping'])
        flagged = [i['row'] for i in prev3['items'] if i['status'] == 'possible']
        self.assertTrue(flagged)
        res = self.import_apply(ins2['token'], prev3['preview_id'], source['id'], flagged, reviewed_rows=flagged)
        self.assertEqual(res['imported'], len(flagged))


if __name__ == '__main__':
    unittest.main()
