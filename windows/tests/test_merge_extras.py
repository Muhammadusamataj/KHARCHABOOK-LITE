"""Backup Merge carries stock, payroll, money received, project estimates and customer estimates (gap found in the
2026-11-26 audit: Merge silently left all five out). Add-only: nothing on this computer is changed or removed."""
import os, shutil, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import store, backup, inventory, payroll, estimates, money, merge_extras   # noqa: E402


class MergeExtras(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb-merge-extras-')); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.A, self.B = str(self.tmp / 'a.sqlite3'), str(self.tmp / 'b.sqlite3')
        for d in (self.A, self.B):
            store.migrate(d, str(self.tmp / 'safety'), 'test')
        with store.connect(self.A) as a:         # the backup: two registers, one also exists on B by name
            self.pa = store.add_ledger(a, {'name': 'Plot 14', 'type': 'plot', 'opening': 0})
            self.ga = store.add_ledger(a, {'name': 'Farm House', 'type': 'general', 'opening': 0})
            self.ea = store.add_expense(a, {'ledger_id': self.pa, 'date': '2026-11-01', 'description': 'Cement 10 bags', 'category': 'Material',
                                            'qty': 10, 'rate': 1250, 'amount': 12500, 'direction': 'expense'}, 'test')
            self.wa = store.add_expense(a, {'ledger_id': self.ga, 'date': '2026-11-02', 'description': 'Salary Aslam', 'category': 'Salary',
                                            'qty': 1, 'rate': 30000, 'amount': 30000, 'direction': 'expense'}, 'test')
            store.set_meta(a, inventory.KEY, {self.pa: {'items': [
                {'id': 'cem', 'name': 'Cement', 'unit': 'bag', 'moves': [{'id': 'm1', 'kind': 'in', 'qty': 10, 'date': '2026-11-01', 'note': '', 'expense_id': self.ea},
                                                                       {'id': 'm2', 'kind': 'used', 'qty': 4, 'date': '2026-11-03', 'note': '', 'expense_id': ''}]},
                {'id': 'snd', 'name': 'Sand', 'unit': 'trolley', 'moves': [{'id': 'm3', 'kind': 'in', 'qty': 2, 'date': '2026-11-02', 'note': '', 'expense_id': ''}]}]}})
            store.set_meta(a, payroll.KEY, {'employees': [{'id': 'aslam', 'name': 'Aslam', 'role': 'Mistri', 'monthly_salary': 30000, 'active': True}],
                                            'entries': [{'id': 'pay1', 'employee_id': 'aslam', 'kind': 'payment', 'month': '2026-11', 'date': '2026-11-02',
                                                         'amount': 30000, 'note': '', 'expense_id': self.wa, 'ledger_id': self.ga}]})
            store.set_meta(a, money.FUNDS + self.pa, [{'id': 'f1', 'date': '2026-11-01', 'amount': 200000, 'source': 'Brother', 'note': ''}])
            store.set_meta(a, money.ESTIMATE + self.pa, 9000000)
            store.set_meta(a, money.ESTIMATE + self.ga, 500000)
            store.set_meta(a, estimates.KEY, [{'id': 'est1', 'ledger_id': self.pa, 'party': 'Client', 'party_id': None, 'reference': 'Q-1',
                                               'description': 'Grey structure', 'estimate_date': '2026-11-01', 'valid_until': None, 'amount': 4000000,
                                               'income_account_id': 'no-such-account', 'status': 'draft', 'converted_invoice_id': None,
                                               'created_at': '2026-11-01T10:00:00', 'updated_at': '2026-11-01T10:00:00'}])
        with store.connect(self.B) as b:         # this computer: same register by name (another id), its own data
            self.pb = store.add_ledger(b, {'name': 'Plot 14', 'type': 'plot', 'opening': 0})
            store.set_meta(b, inventory.KEY, {self.pb: {'items': [
                {'id': 'cem', 'name': 'Cement', 'unit': 'bag', 'moves': [{'id': 'm1', 'kind': 'in', 'qty': 10, 'date': '2026-11-01', 'note': 'mine', 'expense_id': ''}]},
                {'id': 'mine', 'name': 'Steel', 'unit': 'ton', 'moves': [{'id': 'm9', 'kind': 'in', 'qty': 1, 'date': '2026-11-05', 'note': '', 'expense_id': ''}]}]}})
            store.set_meta(b, money.ESTIMATE + self.pb, 8500000)
            store.set_meta(b, money.FUNDS + self.pb, [{'id': 'local', 'date': '2026-10-01', 'amount': 50000, 'source': 'Self', 'note': ''}])

    def merge(self, include_extras=True):
        inc, cur = store.connect(self.A), store.connect(self.B)
        try:
            cur.execute('BEGIN IMMEDIATE')
            plan = backup.plan_merge(cur, inc)
            preview = merge_extras.plan(cur, inc, plan['_lmap'], plan['_expense_map'])
            r = backup.apply_merge(cur, inc, plan, include_extras=include_extras)
            cur.commit()
            return preview, r
        finally:
            cur.close(); inc.close()

    def test_an_ambiguous_register_name_is_not_merged_into_the_wrong_register(self):
        with store.connect(self.B) as b:
            store.add_ledger(b, {'name': 'Plot 14', 'type': 'plot', 'opening': 0})
        inc, cur = store.connect(self.A), store.connect(self.B)
        try:
            plan = backup.plan_merge(cur, inc)
            row = next(r for r in plan['registers'] if r['id'] == self.pa)
            self.assertEqual(row['match'], 'new', 'an ambiguous name is not a safe match')
            self.assertIsNone(row['target'])
        finally:
            inc.close(); cur.close()

    def test_estimate_preview_matches_apply_when_its_invoice_is_absent(self):
        with store.connect(self.A) as a:
            items = store.get_meta(a, estimates.KEY, [])
            items.append({**items[0], 'id': 'est2', 'converted_invoice_id': 'f' * 32})
            store.set_meta(a, estimates.KEY, items)
        preview, r = self.merge()
        self.assertEqual((preview['estimates']['new'], preview['estimates']['skipped']), (1, 1),
                         'the preview says exactly what the merge will do')
        self.assertEqual(r['extras']['estimates']['new'], 1)

    def test_unreadable_local_funds_are_reported_and_never_overwritten(self):
        with store.connect(self.B) as b:
            store.set_meta(b, money.FUNDS + self.pb, 'not a list')
        preview, r = self.merge()
        self.assertTrue(preview['funds']['unreadable'])
        with store.connect(self.B) as b:
            self.assertEqual(store.get_meta(b, money.FUNDS + self.pb), 'not a list')

    def test_damaged_fund_row_is_kept_while_a_valid_one_is_added(self):
        with store.connect(self.B) as b:
            store.set_meta(b, money.FUNDS + self.pb, ['junk'])
        preview, r = self.merge()
        self.assertTrue(preview['funds']['unreadable'])
        with store.connect(self.B) as b:
            rows = store.get_meta(b, money.FUNDS + self.pb)
        self.assertEqual(rows[0], 'junk', 'nothing unreadable is removed')
        self.assertEqual(len(rows), 2, 'the valid incoming row is added after it')

    def test_a_different_unpaid_marker_is_a_reviewable_conflict(self):
        entry = {'date': '2026-11-04', 'description': 'Marker merge', 'amount': 700, 'direction': 'expense'}
        with store.connect(self.A) as a:
            eid = store.add_expense(a, {**entry, 'ledger_id': self.pa}, 'test')
            store.toggle_unpaid(a, eid)
        with store.connect(self.B) as b:
            store.add_expense(b, {**entry, 'ledger_id': self.pb}, 'test', eid=eid)
        cur, inc = store.connect(self.B), store.connect(self.A)
        try:
            cur.execute('BEGIN IMMEDIATE')
            plan = backup.plan_merge(cur, inc)
            conflict = next(cf for cf in plan['_full']['conflict'] if cf['id'] == eid)
            self.assertIn('unpaid', conflict['fields'], 'a saved status difference is shown, not silently dropped')
            backup.apply_merge(cur, inc, plan, conflicts='theirs')
            cur.commit()
        finally:
            cur.close()
            inc.close()
        with store.connect(self.B) as b:
            self.assertTrue(store.get_expense(b, eid)['unpaid'], 'the owner can choose the backup version')

    def test_all_five_kinds_are_added_without_changing_this_computer(self):
        preview, r = self.merge()
        self.assertEqual({k: preview[k]['new'] for k in merge_extras.KINDS},
                         {'stock': 2, 'payroll': 2, 'funds': 1, 'project_estimate': 1, 'estimates': 1})
        self.assertEqual(preview['project_estimate']['kept'], 1, 'a different amount here is reported')
        self.assertEqual(r['extras']['total'], 7)
        with store.connect(self.B) as b:
            gb = next(l['id'] for l in b.execute("SELECT id FROM ledgers WHERE name='Farm House'"))
            stock = inventory.state(b, self.pb)
            items = {i['id']: i for i in stock['items']}
            self.assertEqual(set(items), {'cem', 'mine', 'snd'}, 'new item added, local items kept')
            self.assertEqual([m['id'] for m in items['cem']['moves']], ['m1', 'm2'], 'only the missing movement is added to an item here')
            self.assertEqual(items['cem']['moves'][0]['note'], 'mine', 'this computer’s movement is not overwritten')
            self.assertEqual(items['mine']['moves'][0]['qty'], 1)
            p = payroll.state(b)
            self.assertEqual([e['name'] for e in p['employees']], ['Aslam'])
            entry = store.get_meta(b, payroll.KEY)['entries'][0]
            self.assertEqual((entry['ledger_id'], entry['expense_id']), (gb, self.wa), 'payroll links follow the merged register and entry')
            self.assertEqual(sorted(x['id'] for x in money.funds(b, self.pb)['items']), ['f1', 'local'])
            self.assertEqual(store.get_meta(b, money.ESTIMATE + self.pb), 8500000, 'this computer’s project estimate is kept')
            self.assertEqual(store.get_meta(b, money.ESTIMATE + gb), 500000, 'set where this computer had none')
            est = estimates.state(b, self.pb)['items']
            self.assertEqual([(e['id'], e['ledger_id'], e['income_account_id']) for e in est], [('est1', self.pb, None)],
                             'mapped to this computer’s register; an account that is not here is cleared')
            self.assertTrue(b.execute("SELECT 1 FROM history WHERE summary LIKE 'Merged backup:%stock%'").fetchone(), 'History records what was added')

    def test_merging_again_adds_nothing(self):
        self.merge()
        with store.connect(self.B) as b:
            before = {k: store.get_meta(b, k) for (k,) in b.execute('SELECT key FROM app_meta')}
        preview, r = self.merge()
        self.assertEqual(preview['total'], 0)
        self.assertEqual(r['extras']['total'], 0)
        with store.connect(self.B) as b:
            after = {k: store.get_meta(b, k) for (k,) in b.execute('SELECT key FROM app_meta')}
        for k in (inventory.KEY, payroll.KEY, estimates.KEY):
            self.assertEqual(before[k], after[k], k)

    def test_unticked_keeps_the_old_behaviour(self):
        _, r = self.merge(include_extras=False)
        self.assertNotIn('extras', r)
        with store.connect(self.B) as b:
            self.assertEqual({i['id'] for i in inventory.state(b, self.pb)['items']}, {'cem', 'mine'})
            self.assertIsNone(store.get_meta(b, payroll.KEY, None))

    def test_preview_route_offers_the_option(self):
        # The restore screen gets plan['extras'] from the same function (see app.py restore inspect).
        inc, cur = store.connect(self.A), store.connect(self.B)
        try:
            plan = backup.plan_merge(cur, inc)
            p = merge_extras.plan(cur, inc, plan['_lmap'], plan['_expense_map'])
        finally:
            cur.close(); inc.close()
        self.assertGreater(p['total'], 0)
        with store.connect(self.B) as b:
            self.assertIsNone(store.get_meta(b, payroll.KEY, None), 'the preview writes nothing')


if __name__ == '__main__':
    unittest.main()
