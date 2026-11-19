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
        first = self.post('restore/apply', {'token': preview['token'], 'mode': 'merge',
                                            'include_accounting': True})
        self.assertEqual((first['parties_added'], first['journals_added']), (1, 2))
        after_merge = self.state()
        preview = self.post('restore/inspect-path', {'path': incoming})
        second = self.post('restore/apply', {'token': preview['token'], 'mode': 'merge',
                                             'include_accounting': True})
        self.assertEqual((second['parties_added'], second['journals_added'],
                          second['accounts_conflicted'], second['journals_conflicted']), (0, 0, 0, 0))
        self.assertEqual((second['accounts_already_here'], second['parties_already_here'],
                          second['journals_already_here'], second['advances_already_here']),
                         (len(after_merge['accounts']), 1, 2, 0))
        self.assertEqual(self.state(), after_merge)


if __name__ == '__main__':
    unittest.main()
