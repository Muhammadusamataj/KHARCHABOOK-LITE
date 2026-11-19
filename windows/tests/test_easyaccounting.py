"""Easy accounting: plain summary, health checks and trial balance with register entries.

All figures must come from the existing account-ledger rows: every register
entry is counted exactly once, plot purchases stay assets, unreviewed
categories are disclosed (never guessed) and nothing is posted or changed.
"""
import unittest
from uuid import uuid4

from test_backend import Env, add


class EasyAccounting(unittest.TestCase):
    def setUp(self):
        self.pc = Env('easyaccounting')
        self.addCleanup(self.pc.close)
        self.plot = self.pc.post('/api/ledgers', {'name': 'Synthetic plot', 'type': 'plot', 'opening': 0})[1]['id']
        self.home = self.pc.post('/api/ledgers', {'name': 'Synthetic home', 'type': 'general'})[1]['id']

    def get(self, route):
        code, result, _ = self.pc.get(route)
        self.assertEqual(code, 200, result)
        return result

    def post(self, route, data):
        code, result, _ = self.pc.post(route, data)
        self.assertEqual(code, 200, result)
        return result

    def summary(self):
        return self.get('/api/accounting/summary')

    def approve_all(self):
        for m in self.get('/api/accounting/state')['mappings']:
            if m['status'] != 'reviewed' and m['account_id']:
                self.post('/api/accounting/mappings/review', {
                    'op_id': uuid4().hex, 'source_kind': m['source_kind'], 'scope': m['scope'],
                    'source_value': m['source_value'], 'account_id': m['account_id']})

    def snapshot(self):
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            return (c.execute('SELECT * FROM expenses ORDER BY id').fetchall(),
                    c.execute('SELECT count(*) FROM journals').fetchone()[0])

    def seed(self):
        add(self.pc, self.plot, 'Cement', 72500, category='Material')
        add(self.pc, self.plot, 'Mason', 36000, category='Labour')
        add(self.pc, self.plot, 'Plot registry', 399000, category='Registry', plot_acquisition=True)
        add(self.pc, self.plot, 'Cement returned', 2500, category='Material', direction='adjustment')
        add(self.pc, self.home, 'Electricity', 18450, category='Utilities')

    def test_unreviewed_categories_are_disclosed_and_entries_still_reconcile(self):
        self.seed()
        s = self.summary()
        self.assertEqual(s['register_total'], 72500 + 36000 + 399000 - 2500 + 18450)
        self.assertTrue(s['reconciles'], s)
        self.assertEqual(s['difference'], 0)
        self.assertEqual(s['entries'], 5)
        self.assertEqual(s['spending_total'], 0, 'nothing is guessed as an expense before review')
        self.assertEqual(s['unchecked_total'], s['register_total'])
        self.assertEqual({c['key'] for c in s['checks']}, {'categories', 'paid_from'})
        self.assertEqual(sum(p['entries'] for p in s['pending_categories']), 5)
        self.assertTrue(all(p['suggested_account_id'] for p in s['pending_categories']))

    def test_after_review_heads_assets_and_registers_add_up(self):
        self.seed()
        before = self.snapshot()
        self.approve_all()
        s = self.summary()
        self.assertTrue(s['reconciles'], s)
        self.assertEqual(s['pending_categories'], [])
        self.assertEqual(s['unchecked_total'], 0)
        self.assertEqual(s['asset_total'], 399000, 'plot purchase stays an asset')
        self.assertEqual(s['spending_total'], 72500 + 36000 - 2500 + 18450)
        self.assertEqual(s['spending_total'] + s['asset_total'], s['register_total'])
        pl = self.get('/api/accounting/profit-loss')
        self.assertEqual(pl['totals']['expenses'], s['spending_total'], 'matches Profit & Loss')
        spent = {r['name']: r['spent'] for r in s['registers']}
        self.assertEqual(spent, {'Synthetic plot': 72500 + 36000 + 399000 - 2500, 'Synthetic home': 18450})
        self.assertEqual([c['key'] for c in s['checks']], ['paid_from'])
        self.assertEqual(self.snapshot(), (before[0], before[1]), 'summary changes no entry and posts no journal')

    def test_bill_payment_entries_are_counted_once(self):
        add(self.pc, self.plot, 'Cement', 10000, category='Material')
        bill = self.post('/api/payables?ledger=' + self.plot, {
            'op_id': uuid4().hex, 'party': 'Synthetic Supplier', 'reference': 'INV-1',
            'description': 'Steel invoice', 'invoice_date': '2026-11-02', 'amount': 50000})
        self.post('/api/payables/settle?ledger=' + self.plot, {
            'op_id': uuid4().hex, 'bill_id': bill['bill_id'],
            'expense': {'description': 'Steel part payment', 'voucher': 'P1', 'date': '2026-11-03', 'amount': 20000}})
        s = self.summary()
        self.assertTrue(s['reconciles'], s)
        self.assertEqual(s['register_total'], 30000)
        self.assertEqual(s['bill_payments_total'], 20000)
        self.assertEqual(s['owed_to_suppliers'], 30000)
        self.assertEqual(s['open_bills'], 1)

    def test_trial_balance_can_include_register_entries_and_stays_balanced(self):
        self.seed()
        self.approve_all()
        plain = self.get('/api/accounting/trial-balance')
        self.assertEqual(plain['totals']['debit'], 0, 'journals only by default (unchanged)')
        self.assertFalse(plain['include_register'])
        full = self.get('/api/accounting/trial-balance?register=1')
        self.assertTrue(full['include_register'])
        self.assertTrue(full['balanced'], full['totals'])
        self.assertEqual(full['register_lines'], 10, 'each of 5 entries is one debit/credit pair')
        gross = 72500 + 36000 + 399000 + 18450
        self.assertEqual(full['totals']['debit'], gross + 2500)
        by_name = {r['name']: r for r in full['rows']}
        self.assertEqual(by_name['Plot Acquisition']['balance'], 399000)
        period = self.get('/api/accounting/trial-balance?register=1&from=2026-12-01')
        self.assertEqual(period['register_lines'], 0)
        self.assertTrue(period['balanced'])

    # ------------------------------------------------------------- paid from
    def money(self, name):
        return next(o['id'] for o in self.get('/api/accounting/paid-from')['options'] if o['name'] == name)

    def balance(self, account_id):
        return self.get('/api/accounting/ledger?account_id=' + account_id)['closing']

    def test_paid_from_options_exclude_non_money_accounts(self):
        names = [o['name'] for o in self.get('/api/accounting/paid-from')['options']]
        self.assertIn('Cash in Hand', names)
        self.assertIn('Bank Account', names)
        for not_money in ('Plot Acquisition', 'Unresolved Payment Source', 'Accounts Receivable', 'Contractor Advances'):
            self.assertNotIn(not_money, names)

    def test_register_default_applies_to_all_entries_including_later_ones(self):
        self.seed()
        self.approve_all()
        cash = self.money('Cash in Hand')
        before = self.snapshot()
        self.post('/api/accounting/paid-from/default', {'ledger_id': self.plot, 'account_id': cash})
        s = self.summary()
        self.assertEqual(s['paid_from_unknown'], 1, 'only the home register entry is still unknown')
        self.assertEqual(self.balance(cash), -(72500 + 36000 + 399000 - 2500))
        # an entry added later (e.g. from the phone, without any choice) follows the register default
        add(self.pc, self.plot, 'Sand', 5000, category='Material')
        self.assertEqual(self.balance(cash), -(72500 + 36000 + 399000 - 2500 + 5000))
        self.assertTrue(self.summary()['reconciles'])
        self.assertTrue(self.get('/api/accounting/trial-balance?register=1')['balanced'])
        now = [tuple(r) for r in self.snapshot()[0]]
        self.assertTrue(all(tuple(r) in now for r in before[0]), 'existing entries are untouched')
        self.assertEqual(len(now), len(before[0]) + 1)
        # clearing the default puts entries back on "not set"
        self.post('/api/accounting/paid-from/default', {'ledger_id': self.plot, 'account_id': ''})
        self.assertEqual(self.summary()['paid_from_unknown'], 6)
        self.assertEqual(self.balance(cash), 0)

    def test_entry_choice_overrides_default_and_entry_is_unchanged(self):
        self.seed()
        cash, bank = self.money('Cash in Hand'), self.money('Bank Account')
        self.post('/api/accounting/paid-from/default', {'ledger_id': self.plot, 'account_id': cash})
        code, made, _ = self.pc.post('/api/expenses', {'ledger_id': self.plot, 'date': '2026-11-20', 'description': 'Steel by cheque',
                                                       'amount': 100000, 'category': 'Material', 'paid_from': bank})
        self.assertEqual(code, 200, made)
        self.assertEqual(self.balance(bank), -100000)
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            row = dict(c.execute('SELECT * FROM expenses WHERE id=?', (made['id'],)).fetchone())
        # editing the entry back to the register default (empty) moves it to cash
        item = self.get('/api/ledger/' + self.plot)['items']
        entry = next(i for i in item if i['id'] == made['id'])
        code, _, _ = self.pc.put('/api/expense/' + made['id'], {**entry, 'paid_from': ''})
        self.assertEqual(code, 200)
        self.assertEqual(self.balance(bank), 0)
        with self.pc.app.store.connect(self.pc.app.DB) as c:
            after = dict(c.execute('SELECT * FROM expenses WHERE id=?', (made['id'],)).fetchone())
        for key in ('amount', 'voucher', 'date', 'created_at', 'description'):
            self.assertEqual(after[key], row[key])
        bad = self.pc.post('/api/accounting/paid-from', {'expense_ids': [made['id']],
                                                         'account_id': self.money('Cash in Hand')[:-1] + 'x'})
        self.assertNotEqual(bad[0], 200)

    def test_negative_cash_asks_for_opening_balance(self):
        self.seed()
        self.approve_all()
        cash = self.money('Cash in Hand')
        self.post('/api/accounting/paid-from/default', {'ledger_id': self.home, 'account_id': cash})
        checks = {c['key']: c for c in self.summary()['checks']}
        self.assertIn('money_negative', checks)
        self.assertEqual(checks['money_negative']['account_id'], cash)
        self.post('/api/accounting/opening-balances', {'op_id': uuid4().hex, 'account_id': cash, 'effective_date': '2026-01-01',
                                                      'side': 'debit', 'amount': 50000, 'note': 'Cash at start'})
        s = self.summary()
        self.assertNotIn('money_negative', {c['key'] for c in s['checks']})
        self.assertEqual(next(m for m in s['money_accounts'] if m['id'] == cash)['balance'], 50000 - 18450)

    def test_add_bank_account_becomes_a_choice(self):
        made = self.post('/api/accounting/paid-from/new', {'op_id': uuid4().hex, 'name': 'Meezan Bank'})
        options = self.get('/api/accounting/paid-from')['options']
        self.assertIn('Meezan Bank', [o['name'] for o in options])
        self.assertTrue(any(o['id'] == (made.get('id') or made.get('account_id')) for o in options))

    def _approve_all_env(self, env):
        for m in env.get('/api/accounting/state')[1]['mappings']:
            if m['status'] != 'reviewed' and m['account_id']:
                env.post('/api/accounting/mappings/review', {
                    'op_id': uuid4().hex, 'source_kind': m['source_kind'], 'scope': m['scope'],
                    'source_value': m['source_value'], 'account_id': m['account_id']})

    def test_backup_merge_preserves_paid_from_choices_and_reconciliation(self):
        src = Env('easy-merge-src')
        self.addCleanup(src.close)
        options = src.get('/api/accounting/paid-from')[1]['options']
        cash = next(o['id'] for o in options if o['name'] == 'Cash in Hand')
        bank = next(o['id'] for o in options if o['name'] == 'Bank Account')
        plot_src = src.post('/api/ledgers', {'name': 'Merge Plot', 'type': 'plot', 'opening': 0})[1]['id']
        e1 = add(src, plot_src, 'Cement', 10000, date='2026-11-02', category='Material')
        e2 = add(src, plot_src, 'Steel', 5000, date='2026-11-03', category='Material')
        self._approve_all_env(src)
        st, _, _ = src.post('/api/accounting/paid-from/default', {'ledger_id': plot_src, 'account_id': cash})
        self.assertEqual(st, 200)
        st, _, _ = src.post('/api/accounting/paid-from', {'expense_ids': [e2], 'account_id': bank})
        self.assertEqual(st, 200)
        ssrc = src.get('/api/accounting/summary')[1]
        self.assertTrue(ssrc['reconciles'], ssrc)
        self.assertEqual(ssrc['paid_from_unknown'], 0)
        self.assertEqual(ssrc['difference'], 0)
        path = src.post('/api/backup/save', {'folder': str(src.home / 'bk')})[1]['path']

        # Merge into a target whose register has the same name but a different id.
        tgt = Env('easy-merge-tgt')
        self.addCleanup(tgt.close)
        plot_tgt = tgt.post('/api/ledgers', {'name': 'Merge Plot', 'type': 'plot', 'opening': 0})[1]['id']
        self.assertNotEqual(plot_src, plot_tgt)
        ins = tgt.upload('/api/restore/inspect', path)[1]
        st, merged, _ = tgt.post('/api/restore/apply', {'token': ins['token'], 'mode': 'merge', 'include_accounting': True})
        self.assertEqual(st, 200, merged)
        pf = tgt.get('/api/accounting/paid-from')[1]
        self.assertEqual(pf['defaults'].get(plot_tgt), cash, 'register default copied to matched target register')
        self.assertEqual(pf['entries'].get(e2), bank, 'per-entry choice copied to merged entry')
        self._approve_all_env(tgt)
        stgt = tgt.get('/api/accounting/summary')[1]
        self.assertTrue(stgt['reconciles'], stgt)
        self.assertEqual(stgt['paid_from_unknown'], 0)
        self.assertEqual(stgt['difference'], 0)
        self.assertEqual(stgt['register_total'], 15000)

        # Idempotent merge keeps paid-from choices unchanged.
        ins2 = tgt.upload('/api/restore/inspect', path)[1]
        st, _, _ = tgt.post('/api/restore/apply', {'token': ins2['token'], 'mode': 'merge', 'include_accounting': True})
        self.assertEqual(st, 200)
        pf2 = tgt.get('/api/accounting/paid-from')[1]
        self.assertEqual(pf2['defaults'].get(plot_tgt), cash)
        self.assertEqual(pf2['entries'].get(e2), bank)

    def test_backup_merge_does_not_overwrite_local_paid_from_choice(self):
        src = Env('easy-merge-src-local')
        self.addCleanup(src.close)
        options = src.get('/api/accounting/paid-from')[1]['options']
        cash = next(o['id'] for o in options if o['name'] == 'Cash in Hand')
        bank = next(o['id'] for o in options if o['name'] == 'Bank Account')
        plot = src.post('/api/ledgers', {'name': 'Local Plot', 'type': 'plot', 'opening': 0})[1]['id']
        e1 = add(src, plot, 'Local cement', 7000, date='2026-11-04', category='Material')
        self._approve_all_env(src)
        src.post('/api/accounting/paid-from/default', {'ledger_id': plot, 'account_id': bank})
        src.post('/api/accounting/paid-from', {'expense_ids': [e1], 'account_id': bank})
        path = src.post('/api/backup/save', {'folder': str(src.home / 'bk')})[1]['path']

        tgt = Env('easy-merge-tgt-local')
        self.addCleanup(tgt.close)
        # Bring same register/entry ids into target, then set a different local choice.
        ins0 = tgt.upload('/api/restore/inspect', path)[1]
        tgt.post('/api/restore/apply', {'token': ins0['token'], 'mode': 'replace'})
        tgt.post('/api/accounting/paid-from/default', {'ledger_id': plot, 'account_id': cash})
        tgt.post('/api/accounting/paid-from', {'expense_ids': [e1], 'account_id': cash})
        # Change source choices differently and merge again; local choices must be preserved.
        src.post('/api/accounting/paid-from/default', {'ledger_id': plot, 'account_id': bank})
        src.post('/api/accounting/paid-from', {'expense_ids': [e1], 'account_id': bank})
        path2 = src.post('/api/backup/save', {'folder': str(src.home / 'bk2')})[1]['path']
        ins = tgt.upload('/api/restore/inspect', path2)[1]
        st, _, _ = tgt.post('/api/restore/apply', {'token': ins['token'], 'mode': 'merge', 'include_accounting': True})
        self.assertEqual(st, 200)
        pf = tgt.get('/api/accounting/paid-from')[1]
        self.assertEqual(pf['defaults'].get(plot), cash, 'local register default preserved')
        self.assertEqual(pf['entries'].get(e1), cash, 'local per-entry choice preserved')
        self._approve_all_env(tgt)
        stgt = tgt.get('/api/accounting/summary')[1]
        self.assertTrue(stgt['reconciles'], stgt)
        self.assertEqual(stgt['paid_from_unknown'], 0)

    def test_backup_replace_keeps_paid_from_choices(self):
        src = Env('easy-replace-src')
        self.addCleanup(src.close)
        options = src.get('/api/accounting/paid-from')[1]['options']
        cash = next(o['id'] for o in options if o['name'] == 'Cash in Hand')
        bank = next(o['id'] for o in options if o['name'] == 'Bank Account')
        plot = src.post('/api/ledgers', {'name': 'Replace Plot', 'type': 'plot', 'opening': 0})[1]['id']
        e1 = add(src, plot, 'Replace cement', 9000, date='2026-11-05', category='Material')
        e2 = add(src, plot, 'Replace steel', 4000, date='2026-11-06', category='Material')
        self._approve_all_env(src)
        src.post('/api/accounting/paid-from/default', {'ledger_id': plot, 'account_id': cash})
        src.post('/api/accounting/paid-from', {'expense_ids': [e2], 'account_id': bank})
        path = src.post('/api/backup/save', {'folder': str(src.home / 'bk')})[1]['path']

        tgt = Env('easy-replace-tgt')
        self.addCleanup(tgt.close)
        ins = tgt.upload('/api/restore/inspect', path)[1]
        st, restored, _ = tgt.post('/api/restore/apply', {'token': ins['token'], 'mode': 'replace'})
        self.assertEqual(st, 200, restored)
        pf = tgt.get('/api/accounting/paid-from')[1]
        self.assertEqual(pf['defaults'].get(plot), cash)
        self.assertEqual(pf['entries'].get(e2), bank)
        self._approve_all_env(tgt)
        stgt = tgt.get('/api/accounting/summary')[1]
        self.assertTrue(stgt['reconciles'], stgt)
        self.assertEqual(stgt['paid_from_unknown'], 0)
        self.assertEqual(stgt['register_total'], 13000)


if __name__ == '__main__':
    unittest.main()
