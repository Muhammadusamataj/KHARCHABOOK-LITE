"""Disposable-data accountant handover traceability checks.

One realistic supplier purchase is followed from the owner's simple facts to the
reports and evidence an accountant opens. Every number must drill back to the
same journal source/entry, the original voucher/date and the exact receipt bytes;
missing facts must stay disclosed, never guessed. This uses only a temporary
KHARCHABOOK_HOME — no live data, installed app or signing key is touched.
"""
import hashlib, io, unittest, uuid, zipfile
from pathlib import Path
from uuid import uuid4
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from test_backend import Env, add
from test_v23 import jpeg


class AccountantHandover(unittest.TestCase):
    def setUp(self):
        self.pc = Env('accountant-handover')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {
            'name': 'Synthetic accountant handover', 'type': 'plot', 'opening': 0})[1]['id']
        self.bills = '/api/payables?ledger=' + self.lid
        self.settle = '/api/payables/settle?ledger=' + self.lid
        options = self.get('/api/accounting/paid-from')['options']
        self.cash = next(o['id'] for o in options if o['name'] == 'Cash in Hand')
        self.material = self.account('construction_material')['id']
        self.party = self.post('/api/accounting/parties', {
            'op_id': uuid4().hex, 'name': 'Handover Suppliers', 'kind': 'supplier'})['id']
        self.post('/api/accounting/parties/link', {
            'op_id': uuid4().hex, 'source_value': 'Handover Suppliers', 'party_id': self.party})
        self.post('/api/accounting/mappings/review', {
            'op_id': uuid4().hex, 'source_kind': 'category', 'scope': 'plot',
            'source_value': '["Material", "", false]', 'account_id': self.material})

    # ---------------------------------------------------------------- helpers
    def get(self, route):
        code, result, _ = self.pc.get(route)
        self.assertEqual(code, 200, (route, result))
        return result

    def post(self, route, data):
        code, result, _ = self.pc.post(route, data)
        self.assertEqual(code, 200, (route, result))
        return result

    def rows(self, table):
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            return [dict(r) for r in c.execute('SELECT * FROM ' + table + ' ORDER BY id')]

    def account(self, key):
        return next(r for r in self.get('/api/accounting/state')['accounts'] if r['system_key'] == key)

    def bill(self, amount=30000, reference='INV-HO-1'):
        # Review the supplier-bill classification so this handover fixture has a
        # fully reviewed purchase; the second test deliberately leaves facts unknown.
        return self.post(self.bills, {
            'op_id': uuid4().hex, 'party': 'Handover Suppliers', 'reference': reference,
            'description': 'Steel for site', 'invoice_date': '2026-11-05', 'amount': amount,
            'account_id': self.material})['bill_id']

    def receipt(self, bill, name='handover_bill.jpg'):
        data = jpeg(seed=11)
        code, saved, _ = self.pc.req('POST', '/api/payables/' + bill + '/attachment', raw=data,
                                     headers={'Content-Type': 'application/octet-stream', 'X-Filename': name})
        self.assertEqual(code, 201, saved)
        return data, hashlib.sha256(data).hexdigest(), saved

    def payment(self, bill, amount=10000, voucher='P-HO-1', account=None):
        body = {'op_id': uuid4().hex, 'bill_id': bill, 'expense': {
            'date': '2026-11-07', 'description': 'Steel part payment', 'voucher': voucher,
            'amount': amount, 'category': 'Material', 'supplier': {'name': 'Handover Suppliers'}}}
        if account:
            body['payment_account_id'] = account
        return self.post(self.settle, body)

    def report(self, route, **query):
        suffix = '?' + '&'.join(f'{k}={v}' for k, v in query.items()) if query else ''
        return self.get(route + suffix)

    # ---------------------------------------------------------------- tests
    def test_bill_payment_receipt_and_reports_share_one_traceable_source(self):
        bill = self.bill()
        raw, digest, saved = self.receipt(bill)
        self.assertEqual(saved['expense_id'], 'bill:' + bill)
        self.assertEqual(saved['sha256'], digest)
        self.assertEqual(self.rows('expenses'), [], 'unpaid receipt invents no entry')
        bill_journal = next(j for j in self.rows('journals')
                            if j['source_kind'] == 'bill' and j['source_id'] == bill)
        journals_before = len(self.rows('journals'))

        paid = self.payment(bill, account=self.cash)
        eid = paid['expense_id']
        sid = paid['settlement_id']
        self.assertEqual(len(self.rows('journals')), journals_before + 1, 'one payment, one posting')
        settlement_journal = next(j for j in self.rows('journals') if j['source_id'] == sid)
        self.assertEqual(settlement_journal['source_kind'], 'settlement')
        lines = [r for r in self.rows('journal_lines') if r['journal_id'] == settlement_journal['id']]
        self.assertEqual(sum(r['debit'] for r in lines), sum(r['credit'] for r in lines))
        self.assertEqual(sum(r['debit'] for r in lines), 10000)
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            codes = {r['id']: r['code'] for r in c.execute('SELECT id,code FROM accounts')}
        self.assertFalse(any(codes.get(r['account_id']) == '9100' for r in lines),
                         'a chosen payment source is never posted as unknown')

        # Receipt moved to the real payment entry, bytes and SHA unchanged.
        moved = self.get('/api/expense/' + eid + '/attachments')['items']
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0]['sha256'], digest)
        self.assertEqual(self.get('/api/attachment/' + moved[0]['id']), raw)
        self.assertEqual(self.get('/api/payables/' + bill + '/attachments')['items'], [])

        # Original owner facts survive unchanged.
        entry = next(r for r in self.rows('expenses') if r['id'] == eid)
        self.assertEqual((entry['date'], entry['voucher'], entry['amount']),
                         ('2026-11-07', 'P-HO-1', 10000))
        stored_bill = next(r for r in self.rows('payable_bills') if r['id'] == bill)
        self.assertEqual((stored_bill['invoice_date'], stored_bill['reference']),
                         ('2026-11-05', 'INV-HO-1'))

        # Account ledger -> journal source -> original voucher/date.
        material_ledger = self.report('/api/accounting/ledger', account_id=self.material,
                                      **{'from': '2026-11-01', 'to': '2026-11-30'})
        source_rows = [r for r in material_ledger['rows'] if r['source_kind'] == 'bill'
                       and r['source_id'] == bill]
        self.assertEqual(len(source_rows), 1)
        self.assertEqual((source_rows[0]['date'], source_rows[0]['debit']), ('2026-11-05', 30000))

        # Party ledger shows the bill and its real part payment once each.
        party_rows = self.report('/api/accounting/party-ledger', party_id=self.party)['rows']
        self.assertEqual(len([r for r in party_rows if r['source_id'] == bill and r['kind'] == 'bill']), 1)
        payments = [r for r in party_rows if r['reference'] == 'P-HO-1']
        self.assertEqual(len(payments), 1)
        self.assertEqual(payments[0]['amount'], 10000)

        # Trial balance, P&L and balance sheet all read the same journal source.
        tb = self.report('/api/accounting/trial-balance', **{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertTrue(tb['balanced'])
        self.assertEqual(tb['totals']['difference'], 0)
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            expected_review = c.execute(
                'SELECT count(*) FROM journal_lines l JOIN journals j ON j.id=l.journal_id'
                ' WHERE j.needs_review=1 AND j.source_date>=? AND j.source_date<=?',
                ('2026-11-01', '2026-11-30')).fetchone()[0]
        self.assertEqual(tb['review_required'], expected_review,
                         'report review count equals the underlying journal-line review flags')
        material_tb = next(r for r in tb['rows'] if r['account_id'] == self.material)
        self.assertEqual(material_tb['debit'], 30000)
        pl = self.report('/api/accounting/profit-loss', **{'from': '2026-11-01', 'to': '2026-11-30'})
        self.assertEqual(pl['totals']['expenses'], 30000, 'a part payment does not double the expense')
        self.assertEqual((pl['unclassified'], pl['unclassified_lines']), (0, 0))
        bs = self.report('/api/accounting/balance-sheet', as_of='2026-11-30')
        self.assertTrue(bs['balanced'], bs['totals'])
        self.assertEqual(bs['totals']['difference'], 0)

        # Accountant's receipts ZIP exports the evidence exactly once, byte-identical.
        status, zbytes, _ = self.pc.get('/export.receipts.zip?ledger=' + self.lid)
        self.assertEqual(status, 200)
        with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
            names = z.namelist()
            self.assertEqual(len(names), 1, names)
            self.assertEqual(hashlib.sha256(z.read(names[0])).hexdigest(), digest)

    def test_unknown_facts_are_disclosed_not_guessed(self):
        bill = self.bill(amount=10000, reference='INV-HO-2')
        self.payment(bill, amount=4000, voucher='P-HO-2')  # no payment source chosen
        add(self.pc, self.lid, 'Odd material', 750, date='2026-11-09',
            voucher='V-HO-ODD', category='Unmapped handover item')

        settlement = next(j for j in self.rows('journals') if j['source_kind'] == 'settlement')
        self.assertEqual(settlement['needs_review'], 1)
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            codes = {r['id']: r['code'] for r in c.execute('SELECT id,code FROM accounts')}
        lines = [r for r in self.rows('journal_lines') if r['journal_id'] == settlement['id']]
        self.assertTrue(any(codes.get(r['account_id']) == '9100' for r in lines),
                        'unknown source stays on Unresolved Payment Source, never invented as cash')
        self.assertEqual(self.report('/api/accounting/ledger', account_id=self.cash)['rows'], [],
                         'no cash balance is inferred from an unknown source')

        from_date = {'from': '2026-11-01', 'to': '2026-11-30'}
        tb = self.report('/api/accounting/trial-balance', **from_date)
        self.assertGreater(tb['review_required'], 0)
        pl = self.report('/api/accounting/profit-loss', **from_date)
        self.assertEqual((pl['unclassified'], pl['unclassified_lines']), (750, 1))
        self.assertEqual(pl['totals']['expenses'], 10000,
                         'only the reviewed bill is an expense; the odd item is not guessed')
        bs = self.report('/api/accounting/balance-sheet', as_of='2026-11-30')
        self.assertEqual(bs['review']['unresolved_classification'], 750)
        self.assertGreater(bs['review']['needs_review'], 0)

        summary = self.get('/api/accounting/summary')
        odd = next(e for e in summary['paid_from_entries'] if e['voucher'] == 'V-HO-ODD')
        self.assertTrue(odd['needs_review'])


if __name__ == '__main__':
    unittest.main()
