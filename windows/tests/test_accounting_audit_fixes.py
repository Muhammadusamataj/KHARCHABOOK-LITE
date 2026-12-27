"""Regression tests for the 2026-11-24 independent accounting audit findings.

Each test reproduces one confirmed defect on a disposable book and asserts the
corrected behaviour: no stock/payroll data loss, no double-counted advances,
Cash/Bank balance equal to the trial balance, opening balance shown as equity,
full receivable totals and refund-aware unclassified figures.
"""
import os, shutil, sys, tempfile, unittest, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import store, accounting, payables, receivables, cashbank, payroll, inventory
import trialbalance, profitloss, balancesheet, projectreport

H = lambda: uuid.uuid4().hex


class Book(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix='kb-auditfix-'))
        self.addCleanup(lambda: os.environ.get('KB_KEEP_TEST_HOME') == '1' or shutil.rmtree(self.home, ignore_errors=True))
        os.environ['KHARCHABOOK_HOME'] = str(self.home)
        db = str(self.home / 'kharchabook.sqlite3')
        store.migrate(db, str(self.home / 'Safety'), 'audit-fix')
        self.c = store.connect(db)
        self.addCleanup(self.c.close)
        accounting.ensure_defaults(self.c)
        self.acct = {a['code']: a for a in accounting.accounts(self.c)}
        self.cash = self.acct['1110']['id']
        self.A = store.add_ledger(self.c, {'name': 'Plot 12', 'type': 'plot', 'address': '', 'opening': 0})
        self.B = store.add_ledger(self.c, {'name': 'Ghar', 'type': 'general', 'address': '', 'opening': 0})
        self.c.commit()

    def exp(self, lid, desc, amount, cat='Material', sub='', direction='expense', day='2026-11-02'):
        eid = store.add_expense(self.c, {'ledger_id': lid, 'date': day, 'description': desc, 'amount': amount,
                                         'category': cat, 'subcategory': sub, 'direction': direction})
        self.c.commit()
        return eid

    def review_all(self):
        for m in accounting.mapping_preview(self.c):
            target = m['account_id'] or self.acct['5160' if m['scope'] == 'plot' else '5240']['id']
            accounting.review_mapping(self.c, {'source_kind': 'category', 'scope': m['scope'],
                                               'source_value': m['source_value'], 'account_id': target})
        accounting.set_register_paid_from(self.c, self.A, self.cash)
        accounting.set_register_paid_from(self.c, self.B, self.cash)
        self.c.commit()

    def tb(self):
        report = trialbalance.report(self.c, include_register=True)
        self.assertTrue(report['balanced'])
        return {r['code']: r['balance'] for r in report['rows']}


class AuditFixes(Book):
    # 1. Stock: deleting a linked entry must not hide or erase stock.
    def test_stock_survives_deleted_linked_entry_and_next_save(self):
        cement, sand = self.exp(self.A, 'Cement', 70000, sub='Cement'), self.exp(self.A, 'Sand', 5000, sub='Sand')
        inventory.save(self.c, self.A, {'items': [
            {'id': 'cem', 'name': 'Cement', 'unit': 'bag', 'moves': [
                {'id': 'm1', 'kind': 'in', 'qty': 50, 'date': '2026-11-01', 'note': '', 'expense_id': cement},
                {'id': 'm2', 'kind': 'used', 'qty': 20, 'date': '2026-11-05', 'note': '', 'expense_id': ''}]},
            {'id': 'snd', 'name': 'Sand', 'unit': 'trolley', 'moves': [
                {'id': 'm3', 'kind': 'in', 'qty': 1, 'date': '2026-11-03', 'note': '', 'expense_id': sand}]}]})
        self.c.commit()
        store.delete_expense(self.c, sand)
        self.c.commit()
        state = inventory.state(self.c, self.A)
        self.assertNotIn('load_error', state)
        self.assertEqual([i['id'] for i in state['items']], ['cem', 'snd'])
        move = state['items'][1]['moves'][0]
        self.assertEqual((move['expense_id'], move['link_missing'], move['qty']), ('', sand, 1))
        self.assertEqual(state['items'][0]['left_qty'], 30)
        # Save from the screen (same shape the UI sends back), adding an item.
        items = [{'id': i['id'], 'name': i['name'], 'unit': i['unit'],
                  'moves': [{k: m.get(k, '') for k in ('id', 'kind', 'qty', 'date', 'note', 'expense_id', 'link_missing')}
                            for m in i['moves']]} for i in state['items']]
        items.append({'id': 'brk', 'name': 'Bricks', 'unit': 'pcs', 'moves': []})
        inventory.save(self.c, self.A, {'revision': state['revision'], 'items': items})
        self.c.commit()
        after = inventory.state(self.c, self.A)
        self.assertEqual([i['id'] for i in after['items']], ['cem', 'snd', 'brk'])
        self.assertEqual(after['items'][1]['moves'][0]['link_missing'], sand)

    def test_unreadable_stock_is_reported_and_never_overwritten(self):
        bad = {self.A: {'items': [{'id': 'x', 'name': '', 'moves': []}]}}  # empty name is invalid
        store.set_meta(self.c, inventory.KEY, bad)
        self.c.commit()
        state = inventory.state(self.c, self.A)
        self.assertTrue(state['load_error'])
        with self.assertRaises(store.Invalid):
            inventory.save(self.c, self.A, {'revision': state['revision'], 'items': []})
        self.assertEqual(store.get_meta(self.c, inventory.KEY, {}), bad)

    def test_unreadable_payroll_is_reported_and_never_overwritten(self):
        bad = {'employees': [{'id': 'e1', 'name': ''}], 'entries': []}
        store.set_meta(self.c, payroll.KEY, bad)
        self.c.commit()
        state = payroll.state(self.c)
        self.assertTrue(state['load_error'])
        with self.assertRaises(store.Invalid):
            payroll.save(self.c, {'revision': state['revision'], 'employees': [], 'entries': []})
        self.assertEqual(store.get_meta(self.c, payroll.KEY, {}), bad)

    # 2. A contractor advance is posted once, not also as a register expense.
    def test_advance_counted_once_and_reversal_restores_expense(self):
        self.exp(self.A, 'Mistri labour', 25000, cat='Labour')
        adv = self.exp(self.A, 'Advance to contractor', 20000, cat='Labour', day='2026-11-06')
        self.review_all()
        accounting.set_opening_balance(self.c, {'account_id': self.cash, 'effective_date': '2026-10-31',
                                                'side': 'debit', 'amount': 100000})
        result = accounting.create_advance(self.c, {'expense_id': adv, 'payment_account_id': self.cash})
        self.c.commit()
        bal = self.tb()
        self.assertEqual(bal['1110'], 100000 - 25000 - 20000)
        self.assertEqual(bal['1400'], 20000)
        self.assertEqual(bal['5110'], 25000)
        report = projectreport.report(self.c, self.A)
        self.assertEqual((report['totals']['expenses'], report['totals']['advances']), (25000, 20000))
        # Clearing the advance against work done (a separate entry) moves it to expense;
        # the cash was paid once, by the original advance.
        work = self.exp(self.A, 'Work done against advance', 20000, cat='Labour', day='2026-11-20')
        accounting.create_advance(self.c, {'expense_id': work, 'payment_account_id': self.cash,
                                           'reverses': result['advance_id']})
        self.c.commit()
        bal = self.tb()
        self.assertEqual((bal['1110'], bal.get('1400', 0), bal['5110']), (55000, 0, 45000))

    # 3. Cash/Bank balance equals the trial balance.
    def test_cash_bank_balance_matches_trial_balance(self):
        self.exp(self.A, 'Cement', 70000, sub='Cement')
        self.exp(self.B, 'Bijli', 8000, cat='Utilities', sub='Electricity')
        self.review_all()
        accounting.set_opening_balance(self.c, {'account_id': self.cash, 'effective_date': '2026-10-31',
                                                'side': 'debit', 'amount': 500000})
        cb = cashbank.create_account(self.c, self.A, {'reference': 'CASH', 'name': 'Cash box', 'account_type': 'cash',
                                                      'account_id': self.cash, 'op_id': H()})
        self.c.commit()
        balance = next(r['balance'] for r in cashbank.accounts(self.c, self.A)['items'] if r['id'] == cb['id'])
        self.assertEqual(balance, self.tb()['1110'])
        self.assertEqual(balance, 500000 - 70000 - 8000)

    # 4. Opening balance appears as equity; assets are real.
    def test_balance_sheet_assets_are_not_negative_after_opening_balance(self):
        self.exp(self.A, 'Cement', 70000, sub='Cement')
        self.review_all()
        accounting.set_opening_balance(self.c, {'account_id': self.cash, 'effective_date': '2026-10-31',
                                                'side': 'debit', 'amount': 500000})
        self.c.commit()
        bs = balancesheet.report(self.c)
        self.assertTrue(bs['balanced'])
        self.assertEqual(bs['totals']['assets'], 430000)
        self.assertEqual(bs['totals']['contributed_equity'], 500000)
        self.assertEqual(bs['totals']['retained_earnings'], -70000)

    # 5. Receivable aging shows the full amount, including a new unreviewed customer.
    def test_receivable_aging_grand_total_includes_review(self):
        inv = receivables.create(self.c, self.A, {'party': 'Brand new customer', 'description': 'Booking',
                                                  'invoice_date': '2026-11-10', 'amount': 200000,
                                                  'income_account_id': self.acct['4100']['id'], 'op_id': H()})
        receivables.settle(self.c, self.A, {'invoice_id': inv['invoice_id'], 'amount': 160000,
                                            'receipt_date': '2026-11-11', 'payment_account_id': self.cash, 'op_id': H()})
        self.c.commit()
        aging = receivables.aging(self.c, self.A, '2026-11-24')
        self.assertEqual(aging['grand_total'], 40000)
        self.assertEqual(aging['grand_total'], self.tb()['1500'])
        self.assertEqual(aging['grand_total'], aging['total_outstanding'] + aging['review_outstanding'])

    # 6. Unclassified figure is net of refunds and agrees with the balance sheet.
    def test_unclassified_is_net_of_refunds(self):
        self.exp(self.B, 'Bijli', 8000, cat='Utilities')
        self.exp(self.B, 'Refund', 3000, cat='Miscellaneous', direction='adjustment')
        pl = profitloss.report(self.c)
        bs = balancesheet.report(self.c)
        self.assertEqual(pl['unclassified'], 5000)
        self.assertEqual(pl['unclassified'], bs['review']['unresolved_classification'])


class PayrollToRegister(Book):
    """Owner decision 2026-11-24: payroll payments/advances can also go to a register."""

    def save(self, entries, employees=None):
        st = payroll.state(self.c)
        emps = employees or [{'id': 'e1', 'name': 'Chowkidar', 'role': '', 'monthly_salary': 30000}]
        out = payroll.save(self.c, {'revision': st['revision'], 'employees': emps,
                                    'entries': [{k: v for k, v in e.items() if k != 'register_entry_missing'}
                                                for e in st['entries']] + entries})
        self.c.commit()
        return out

    def entry(self, rid, kind, amount, **extra):
        return {'id': rid, 'employee_id': 'e1', 'kind': kind, 'month': '2026-11', 'date': '2026-11-30',
                'amount': amount, 'note': '', **extra}

    def test_payment_and_advance_reach_cash_and_expense_once(self):
        self.review_all()
        accounting.set_opening_balance(self.c, {'account_id': self.cash, 'effective_date': '2026-10-31',
                                                'side': 'debit', 'amount': 100000})
        self.c.commit()
        st = self.save([self.entry('s1', 'salary', 30000),
                        self.entry('p1', 'payment', 25000, post_register=True, register_id=self.B),
                        self.entry('a1', 'advance', 5000, post_register=True, register_id=self.B)])
        linked = {e['id']: e for e in st['entries']}
        self.assertNotIn('expense_id', linked['s1'], 'salary due moves no money')
        for rid in ('p1', 'a1'):
            self.assertEqual(linked[rid]['ledger_id'], self.B)
            exp = store.get_expense(self.c, linked[rid]['expense_id'])
            self.assertEqual((exp['category'], exp['ledger_id']), ('Salary', self.B))
        self.assertEqual(st['employees'][0]['balance'], 0)
        rows = self.c.execute('SELECT count(*) FROM expenses WHERE ledger_id=?', (self.B,)).fetchone()[0]
        self.assertEqual(rows, 2)
        # Saving again (adding an unrelated unposted entry) never creates a second register entry.
        self.save([self.entry('s2', 'salary', 30000)])
        self.assertEqual(self.c.execute('SELECT count(*) FROM expenses WHERE ledger_id=?', (self.B,)).fetchone()[0], 2)
        self.assertEqual(self.tb()['1110'], 100000 - 30000)

    def test_plot_register_uses_labour_and_unticked_stays_payroll_only(self):
        st = self.save([self.entry('p1', 'payment', 12000, post_register=True, register_id=self.A),
                        self.entry('p2', 'payment', 8000)])
        by_id = {e['id']: e for e in st['entries']}
        self.assertEqual(store.get_expense(self.c, by_id['p1']['expense_id'])['category'], 'Labour')
        self.assertNotIn('expense_id', by_id['p2'])

    def test_linked_entry_can_be_changed_or_removed_independently_in_payroll(self):
        st = self.save([self.entry('p1', 'payment', 12000, post_register=True, register_id=self.A)])
        eid = st['entries'][0]['expense_id']
        changed = dict(st['entries'][0], amount=15000)
        st1 = payroll.save(self.c, {'revision': st['revision'], 'employees': [{'id': 'e1', 'name': 'Chowkidar', 'role': '', 'monthly_salary': 30000}],
                                    'entries': [changed]})
        self.assertEqual(st1['entries'][0]['amount'], 15000)
        self.assertNotIn('expense_id', st1['entries'][0])
        self.assertEqual(store.get_expense(self.c, eid)['amount'], 12000)
        st2 = payroll.save(self.c, {'revision': st1['revision'], 'employees': [{'id': 'e1', 'name': 'Chowkidar', 'role': '', 'monthly_salary': 30000}],
                                    'entries': []})
        self.assertEqual(st2['entries'], [])
        self.assertEqual(store.get_expense(self.c, eid)['amount'], 12000)
        forged = self.entry('p9', 'payment', 100, expense_id=eid)
        with self.assertRaises(store.Invalid):
            self.save([forged])

    def test_deleted_register_entry_is_flagged(self):
        st = self.save([self.entry('p1', 'payment', 12000, post_register=True, register_id=self.A)])
        store.delete_expense(self.c, st['entries'][0]['expense_id'])
        self.c.commit()
        self.assertTrue(payroll.state(self.c)['entries'][0]['register_entry_missing'])


if __name__ == '__main__':
    unittest.main()
