"""Focused Windows accounting tests: COA, ledgers, parties and no double counting."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from urllib.parse import urlencode
from uuid import uuid4

from test_backend import Env, add


class AccountingLedgers(unittest.TestCase):
    def setUp(self):
        self.pc = Env('accounting-ledgers')
        self.addCleanup(self.pc.close)

    def post(self, route, data=None):
        if data is None:
            status, result, _ = self.pc.get('/api/' + route)
        else:
            status, result, _ = self.pc.post('/api/' + route, data)
        self.assertIn(status, (200, 201), f'{route}: {result}')
        return result

    def state(self):
        return self.post('accounting/state')

    def account(self, key):
        return next(row for row in self.state()['accounts'] if row['system_key'] == key)

    def ledger(self, account_id, **query):
        suffix = '&' + '&'.join(f'{k}={v}' for k, v in query.items()) if query else ''
        return self.post(f'accounting/ledger?account_id={account_id}{suffix}')

    def party_ledger(self, party_id=None, **query):
        params = dict(query)
        if party_id:
            params['party_id'] = party_id
        suffix = '?' + urlencode(params) if params else ''
        return self.post('accounting/party-ledger' + suffix)

    def bill(self, **extra):
        return self.post('payables?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'party': 'Twin Suppliers', 'reference': 'INV-' + uuid4().hex[:6],
            'description': 'Construction material invoice', 'invoice_date': '2026-11-04',
            'amount': 1000, **extra})

    def setUpLedger(self):
        self.lid = self.post('ledgers', {'name': 'Accounting verification plot', 'type': 'plot', 'opening': 0})['id']

    def test_accepted_head_is_reused_and_never_replaces_a_review(self):
        self.setUpLedger()
        material = self.account('construction_material')['id']
        before = add(self.pc, self.lid, 'Cement bags', 100, category='Material')
        self.assertEqual(self.ledger(material)['rows'], [])
        accepted = add(self.pc, self.lid, 'More cement', 200, category='Material',
                       suggested_account_id=material)
        later = add(self.pc, self.lid, 'Bricks', 300, category='Material')
        self.assertEqual({row['source_id'] for row in self.ledger(material)['rows']},
                         {before, accepted, later})
        mapping = next(m for m in self.state()['mappings'] if m['category'] == 'Material')
        corrected = self.account('construction_wip')['id']
        self.post('accounting/mappings/review', {
            'op_id': uuid4().hex, 'scope': mapping['scope'], 'source_value': mapping['source_value'],
            'account_id': corrected})
        status, result, _ = self.pc.post('/api/expenses', {
            'ledger_id': self.lid, 'date': '2026-11-05', 'description': 'Stale suggestion',
            'amount': 400, 'category': 'Material', 'suggested_account_id': material})
        self.assertEqual(status, 400, result)
        self.assertEqual(sum(row['debit'] for row in self.ledger(corrected)['rows']), 600)
        self.assertEqual(sum(row['credit'] for row in self.ledger(self.account('unresolved_source')['id'])['rows']), 600)

    def test_automatic_codes_rename_inactive_and_concurrent_creation(self):
        first = self.state()
        self.assertTrue({'Assets', 'Liabilities', 'Equity / Owner Capital', 'Income', 'Expenses'}
                        <= {row['name'] for row in first['accounts'] if not row['parent_id']})
        parent = self.account('expenses')
        payload = {'op_id': uuid4().hex, 'name': 'Site consumables ' + uuid4().hex[:6],
                   'account_type': 'expense', 'parent_id': parent['id'], 'grouping': True}
        made = self.post('accounting/accounts', payload)
        self.assertEqual(self.post('accounting/accounts', payload), made)
        self.assertTrue(made['code'].startswith(parent['code'][:-2]))

        child = self.post('accounting/accounts', {'op_id': uuid4().hex, 'name': 'Small tools',
                                                  'account_type': 'expense', 'parent_id': made['id']})
        self.assertTrue(child['code'].startswith(made['code'] + '.'))

        renamed = self.post('accounting/accounts/update',
                            {'id': made['id'], 'name': 'Renamed consumables', 'active': True})
        self.assertEqual((renamed['id'], renamed['code']), (made['id'], made['code']))
        inactive = self.post('accounting/accounts/update', {'id': made['id'], 'name': renamed['name'], 'active': False})
        self.assertEqual(inactive['active'], 0)
        names = [row for row in self.state()['accounts'] if row['name'] == renamed['name']]
        self.assertEqual(len(names), 1)
        self.assertEqual(names[0]['active'], 0)
        self.assertEqual(self.ledger(made['id'])['rows'], [])

        name = 'Concurrent account ' + uuid4().hex[:6]
        def create():
            return self.pc.post('/api/accounting/accounts', {
                'op_id': uuid4().hex, 'name': name, 'account_type': 'expense', 'parent_id': parent['id']})[0]
        with ThreadPoolExecutor(max_workers=4) as pool:
            codes = list(pool.map(lambda _: create(), range(4)))
        self.assertEqual(codes.count(200), 1)
        self.assertEqual([row for row in self.state()['accounts'] if row['name'] == name].__len__(), 1)

    def test_account_ledger_opening_running_balance_backdate_and_exports(self):
        self.setUpLedger()
        add(self.pc, self.lid, 'Bricks', 1000, date='2026-11-01', voucher='V1', category='Material')
        add(self.pc, self.lid, 'Sand', 500, date='2026-11-05', voucher='V2', category='Material')
        state = self.state()
        mapping = next(row for row in state['mappings'] if row['scope'] == 'plot' and row['category'] == 'Material')
        material = self.account('construction_material')
        self.post('accounting/mappings/review', {'op_id': uuid4().hex, 'source_kind': 'category',
                  'scope': mapping['scope'], 'source_value': mapping['source_value'], 'account_id': material['id']})

        full = self.ledger(material['id'])
        self.assertEqual([row['running'] for row in full['rows']], [1000, 1500])
        self.assertEqual((full['opening'], full['closing']), (0, 1500))
        period = self.ledger(material['id'], **{'from': '2026-11-05'})
        self.assertEqual((period['opening'], period['closing']), (1000, 1500))
        self.assertEqual(len(period['rows']), 1)

        add(self.pc, self.lid, 'Earlier cement', 300, date='2026-10-20', voucher='V0', category='Material')
        backdated = self.ledger(material['id'], **{'from': '2026-11-01'})
        self.assertEqual((backdated['opening'], backdated['totals']['debit'], backdated['closing']), (300, 1500, 1800))

        # A register entry is not assumed to be Cash or Owner Capital. Its
        # counterpart stays in the explicit unresolved-source account.
        source = self.account('unresolved_source')
        source_rows = self.ledger(source['id'])['rows']
        self.assertEqual(sum(row['credit'] for row in source_rows), 1800)
        self.assertEqual(self.ledger(self.account('cash')['id'])['rows'], [])
        code, payload, headers = self.pc.get(f'/api/accounting/export?account_id={material["id"]}&format=xlsx')
        self.assertEqual(code, 200)
        self.assertTrue(payload.startswith(b'PK'))
        code, payload, headers = self.pc.get(f'/api/accounting/export?account_id={material["id"]}&format=pdf')
        self.assertEqual(code, 200)
        self.assertTrue(payload.startswith(b'%PDF'))

    def test_party_master_reviewed_mapping_running_balance_and_advances(self):
        self.setUpLedger()
        first = self.post('accounting/parties', {'op_id': uuid4().hex, 'name': 'Twin Suppliers',
                                                  'kind': 'supplier', 'contact': 'Contact A'})
        second = self.post('accounting/parties', {'op_id': uuid4().hex, 'name': 'twin suppliers',
                                                   'kind': 'supplier', 'contact': 'Contact B'})
        self.assertNotEqual(first['id'], second['id'])
        self.assertTrue(second['possible_duplicate'])
        self.post('accounting/parties/link', {'op_id': uuid4().hex, 'source_value': 'Twin Suppliers',
                                               'party_id': second['id']})
        self.assertEqual(self.party_ledger(first['id'])['rows'], [])

        bill = self.bill(account_id=self.account('construction_wip')['id'])
        bill_ledger = self.party_ledger(second['id'])
        self.assertEqual([row['running'] for row in bill_ledger['rows']], [1000])

        cash = self.account('cash')
        payment = self.post('payables/settle?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'bill_id': bill['bill_id'], 'payment_account_id': cash['id'],
            'expense': {'date': '2026-11-10', 'voucher': 'V60', 'description': 'Partial payment', 'amount': 600}})
        after_payment = self.party_ledger(second['id'])
        self.assertEqual([row['running'] for row in after_payment['rows']], [1000, 400])

        reversal = self.post('payables/settle?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'bill_id': bill['bill_id'], 'payment_account_id': cash['id'],
            'reverses': payment['settlement_id'],
            'expense': {'date': '2026-11-11', 'voucher': 'V61', 'description': 'Payment returned', 'amount': 600}})
        self.assertEqual(reversal['bill_id'], bill['bill_id'])
        self.assertEqual([row['running'] for row in self.party_ledger(second['id'])['rows']], [1000, 400, 1000])

        advance_expense = add(self.pc, self.lid, 'Contractor advance', 300, date='2026-11-12', voucher='V62',
                              category='Labour')
        self.post('accounting/advances', {'op_id': uuid4().hex, 'expense_id': advance_expense,
                                          'party_id': second['id'], 'payment_account_id': cash['id']})
        rows = self.party_ledger(second['id'])['rows']
        self.assertEqual(rows[-1]['kind'], 'advance')
        self.assertEqual(rows[-1]['running'], 700)

    def test_unpaid_bill_payment_link_retry_edit_and_unlink_do_not_double_count(self):
        self.setUpLedger()
        party = self.post('accounting/parties', {'op_id': uuid4().hex, 'name': 'Unique Bill Party',
                                                  'kind': 'supplier', 'contact': 'Only contact'})
        material = self.account('construction_material')
        expense = add(self.pc, self.lid, 'Already booked material', 1000, date='2026-11-02', voucher='V70',
                      category='Material')
        mapping = next(row for row in self.state()['mappings'] if row['scope'] == 'plot' and row['category'] == 'Material')
        self.post('accounting/mappings/review', {'op_id': uuid4().hex, 'source_kind': 'category',
                  'scope': mapping['scope'], 'source_value': mapping['source_value'], 'account_id': material['id']})
        self.assertEqual(len([r for r in self.ledger(material['id'])['rows']
                              if r['source_kind'] == 'expense' and r['source_id'] == expense]), 1)

        bill = self.bill(party='Unique Bill Party', party_id=party['id'],
                         account_id=self.account('construction_wip')['id'])
        payment = {'op_id': uuid4().hex, 'bill_id': bill['bill_id'], 'expense_id': expense,
                   'payment_account_id': self.account('cash')['id']}
        settled = self.post('payables/settle?ledger=' + self.lid, payment)
        self.assertEqual(self.post('payables/settle?ledger=' + self.lid, payment), settled)

        material_rows = self.ledger(material['id'])['rows']
        self.assertEqual([r for r in material_rows if r['source_kind'] == 'expense' and r['source_id'] == expense], [])
        wip = self.account('construction_wip')
        wip_rows = [r for r in self.ledger(wip['id'])['rows'] if r['source_id'] == bill['bill_id']]
        self.assertEqual(len(wip_rows), 1)
        self.assertEqual(wip_rows[0]['debit'], 1000)

        bills = self.post('payables?ledger=' + self.lid)['items']
        current = bills[0]
        self.post('payables/edit?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'bill_id': bill['bill_id'], 'revision': current['revision'],
            'party': current['party'], 'reference': current['reference'], 'description': 'Corrected invoice',
            'invoice_date': current['invoice_date'], 'amount': 1200})
        kinds = {r['source_kind'] for r in self.ledger(wip['id'])['rows']}
        self.assertIn('bill_correction', kinds)
        self.assertIn('bill_repost', kinds)

        current = self.post('payables?ledger=' + self.lid)['items'][0]
        self.post('payables/unlink?ledger=' + self.lid, {
            'op_id': uuid4().hex, 'bill_id': bill['bill_id'],
            'settlement_id': settled['settlement_id'], 'reason': 'Linked to the wrong bill'})
        cash_kinds = {r['source_kind'] for r in self.ledger(self.account('cash')['id'])['rows']}
        self.assertIn('settlement_unlink', cash_kinds)
        self.assertEqual(len([r for r in self.ledger(material['id'])['rows']
                              if r['source_kind'] == 'expense' and r['source_id'] == expense]), 1)

    def test_backup_verify_replace_and_merge_preserve_identity_and_receipts(self):
        import hashlib
        from test_v23 import jpeg

        folder = str(self.pc.home / 'accounting-backups')
        baseline = self.post('backup/save', {'folder': folder})['path']
        self.setUpLedger()
        party = self.post('accounting/parties', {'op_id': uuid4().hex, 'name': 'Backup Verification Party',
                                                  'kind': 'supplier', 'contact': 'Archive desk'})
        material = self.account('construction_material')
        expense = add(self.pc, self.lid, 'Original material purchase', 2200,
                      date='2026-11-03', voucher='BK-ORIGINAL-7', category='Material')
        mapping = next(row for row in self.state()['mappings']
                       if row['scope'] == 'plot' and row['category'] == 'Material')
        self.post('accounting/mappings/review', {'op_id': uuid4().hex, 'source_kind': 'category',
                  'scope': mapping['scope'], 'source_value': mapping['source_value'], 'account_id': material['id']})
        self.post('accounting/opening-balances', {'op_id': uuid4().hex, 'account_id': self.account('cash')['id'],
                  'effective_date': '2024-01-01', 'side': 'debit', 'amount': 50000,
                  'note': 'Confirmed cash included in backup'})
        receipt = self.pc.post('/api/expense/' + expense + '/attachments', raw=jpeg(),
                               headers={'X-Filename': 'accounting-receipt.jpg',
                                        'Content-Type': 'image/jpeg'})[1]
        bill = self.bill(party='Backup Verification Party', party_id=party['id'],
                         account_id=self.account('construction_wip')['id'], amount=2200)
        payment_op = uuid4().hex
        payment = self.post('payables/settle?ledger=' + self.lid, {
            'op_id': payment_op, 'bill_id': bill['bill_id'],
            'payment_account_id': self.account('cash')['id'],
            'expense': {'date': '2026-11-09', 'voucher': 'BK-PAY-7',
                        'description': 'Settlement included in backup', 'amount': 2200}})

        state_before = self.state()
        material_before = self.ledger(material['id'])
        party_before = self.party_ledger(party['id'])
        receipt_before = self.pc.get('/api/attachment/' + receipt['id'])[1]
        digest_before = hashlib.sha256(receipt_before).hexdigest()
        incoming = self.post('backup/save', {'folder': folder})['path']

        verified = self.post('backup/verify', {'path': incoming})
        self.assertTrue(verified['ok'])
        self.assertEqual(verified['counts']['accounts'], len(state_before['accounts']))
        self.assertEqual(verified['counts']['parties'], len(state_before['parties']))
        self.assertGreaterEqual(verified['counts']['journals'], 2)
        self.assertEqual(verified['counts']['opening_balances'], 1)

        # Replace after an unrelated change: every identity, voucher and byte returns.
        self.post('accounting/parties', {'op_id': uuid4().hex, 'name': 'Temporary Party', 'kind': 'other'})
        preview = self.post('restore/inspect-path', {'path': incoming})
        self.assertIn('accounting', preview['plan'])
        replaced = self.post('restore/apply', {'token': preview['token'], 'mode': 'replace'})
        self.assertTrue(replaced['ok'])
        self.assertEqual(self.state(), state_before)
        self.assertEqual(self.ledger(material['id']), material_before)
        self.assertEqual(self.party_ledger(party['id']), party_before)
        self.assertEqual(hashlib.sha256(self.pc.get('/api/attachment/' + receipt['id'])[1]).hexdigest(), digest_before)
        self.assertTrue(any(row['reference'] == 'BK-ORIGINAL-7' for row in material_before['rows']))
        self.assertEqual(self.post('payables/settle?ledger=' + self.lid, {
            'op_id': payment_op, 'bill_id': bill['bill_id'],
            'payment_account_id': self.account('cash')['id'],
            'expense': {'date': '2026-11-09', 'voucher': 'BK-PAY-7',
                        'description': 'Settlement included in backup', 'amount': 2200}}), payment)

        # Merge into the earlier book is opt-in, reviewable and idempotent.
        self.post('restore/apply', {'token': self.post('restore/inspect-path',
                  {'path': baseline})['token'], 'mode': 'replace'})
        preview = self.post('restore/inspect-path', {'path': incoming})
        self.assertEqual(preview['plan']['accounting']['parties'], 1)
        self.assertGreaterEqual(preview['plan']['accounting']['journals'], 2)
        self.assertEqual(preview['plan']['accounting']['opening_balances'], 1)
        first = self.post('restore/apply', {'token': preview['token'], 'mode': 'merge',
                                            'include_accounting': True})
        self.assertEqual((first['parties_added'], first['journals_added'],
                          first['opening_balances_added']), (1, 3, 1))
        after_merge = self.state()
        preview = self.post('restore/inspect-path', {'path': incoming})
        second = self.post('restore/apply', {'token': preview['token'], 'mode': 'merge',
                                             'include_accounting': True})
        self.assertEqual((second['parties_added'], second['journals_added'],
                          second['accounts_conflicted'], second['journals_conflicted']), (0, 0, 0, 0))
        self.assertEqual((second['accounts_already_here'], second['parties_already_here'],
                          second['journals_already_here'], second['advances_already_here'],
                          second['opening_balances_already_here'], second['opening_balances_added']),
                         (len(after_merge['accounts']), 1, 3, 0, 1, 0))
        self.assertEqual(self.state(), after_merge)

    def test_reviewed_opening_balance_posts_balanced_journal_and_reverses_on_correction(self):
        cash = self.account('cash')
        offset = self.account('opening_balance_offset')
        payload = {'op_id':uuid4().hex, 'account_id':cash['id'], 'effective_date':'2024-01-01',
                   'side':'debit', 'amount':50000, 'note':'Confirmed opening cash'}
        first = self.post('accounting/opening-balances', payload)
        self.assertEqual((first['revision'], first['status']), (1, 'reviewed'))
        self.assertEqual(self.post('accounting/opening-balances', payload), first)

        row = next(r for r in self.state()['opening_balances'] if r['account_id'] == cash['id'])
        self.assertEqual((row['amount'], row['side'], row['revision']), (50000, 'debit', 1))
        cash_rows = self.ledger(cash['id'])['rows']
        opening = [r for r in cash_rows if r['source_kind'] == 'opening_balance']
        self.assertEqual(len(opening), 1)
        self.assertEqual(opening[0]['debit'], 50000)
        counterpart = [r for r in self.ledger(offset['id'])['rows'] if r['source_kind'] == 'opening_balance']
        self.assertEqual(len(counterpart), 1)
        self.assertEqual(counterpart[0]['credit'], 50000)
        self.assertEqual(self.ledger(cash['id'], **{'from':'2025-01-01'})['opening'], 50000)

        correction_payload = {'op_id':uuid4().hex, 'account_id':cash['id'], 'effective_date':'2024-01-01',
                              'side':'debit', 'amount':70000, 'note':'Revised after owner review'}
        correction = self.post('accounting/opening-balances', correction_payload)
        self.assertEqual(correction['revision'], 2)
        row = next(r for r in self.state()['opening_balances'] if r['account_id'] == cash['id'])
        self.assertEqual((row['amount'], row['revision']), (70000, 2))
        cash_rows = self.ledger(cash['id'])['rows']
        self.assertEqual(sum(1 for r in cash_rows if r['source_kind'] == 'opening_balance'), 2)
        reversals = [r for r in cash_rows if r['source_kind'] == 'opening_balance_reversal']
        self.assertEqual(len(reversals), 1)
        self.assertEqual(reversals[0]['credit'], 50000)
        after = self.ledger(cash['id'], **{'from':'2025-01-01'})
        self.assertEqual((after['opening'], after['totals']['debit']), (70000, 0))

        state = self.state()
        self.assertEqual(self.post('accounting/opening-balances', correction_payload), correction)
        self.assertEqual(self.state(), state)
        self.assertEqual(sum(1 for r in self.ledger(cash['id'])['rows']
                             if r['source_kind'] == 'opening_balance'), 2)

    def test_v7_to_v8_upgrade_writes_recovery_point_and_preserves_history(self):
        from unittest.mock import patch
        from test_v23 import jpeg

        self.setUpLedger()
        expense = add(self.pc, self.lid, 'Original opening-balance migration entry', 1200,
                      date='2026-11-03', voucher='BK-OB-MIG-7', category='Material')
        data = jpeg()
        status, receipt, _ = self.pc.post('/api/expense/' + expense + '/attachments', raw=data,
            headers={'X-Filename': 'original.jpg', 'Content-Type': 'image/jpeg'})
        self.assertEqual(status, 201, receipt)
        before = self.pc.get('/api/ledger/' + self.lid)[1]
        app = self.pc.app

        # Simulate a genuine v7 database: no opening balances or offset account yet.
        with app.store.connect(app.DB) as conn:
            conn.execute('DROP TABLE IF EXISTS opening_balances')
            conn.execute("DELETE FROM accounts WHERE system_key='opening_balance_offset'")
            conn.execute('PRAGMA user_version=7')

        with patch.object(app, 'safety_backup', side_effect=app.backup.BackupError('Synthetic disk failure')):
            app.setup()
        self.assertIn('Synthetic disk failure', app.SAFE_MODE)
        with app.store.connect(app.DB) as conn:
            self.assertEqual(conn.execute('PRAGMA user_version').fetchone()[0], 7)
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM sqlite_master WHERE name='opening_balances'").fetchone())

        app.setup()
        self.assertIsNone(app.SAFE_MODE)
        with app.store.connect(app.DB) as conn:
            self.assertEqual(conn.execute('PRAGMA user_version').fetchone()[0], app.store.SCHEMA_VERSION)
        self.assertTrue(self.account('opening_balance_offset'))

        pre_upgrade, = app.SAFETY.glob('Before migration from data v7 *.kbackup')
        code, verified, _ = self.pc.post('/api/backup/verify', {'path': str(pre_upgrade)})
        self.assertEqual(code, 200, verified)
        self.assertTrue(verified['ok'])
        self.assertEqual(verified['counts']['expenses'], 1)
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1], before)
        self.assertEqual(self.pc.get('/api/attachment/' + receipt['id'])[1], data)
        cash = self.account('cash')
        reviewed = self.post('accounting/opening-balances', {
            'op_id': uuid4().hex, 'account_id': cash['id'], 'effective_date': '2024-01-01',
            'side': 'debit', 'amount': 9000, 'note': 'Reviewed after migration'})
        self.assertEqual(reviewed['status'], 'reviewed')


if __name__ == '__main__':
    unittest.main()
