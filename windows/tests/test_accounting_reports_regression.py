import unittest, json, os, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / 'windows') not in sys.path:
    sys.path.insert(0, str(ROOT / 'windows'))

import store, accounting, easyaccounting, trialbalance, profitloss, balancesheet, projectreport

VOLATILE = {'created_at', 'updated_at', 'reviewed_at'}

# Additive provenance/UI metadata added after this fixture was generated. Every
# previously captured field is still compared exactly; these keys are verified
# explicitly below, and any other new key still fails the baseline.
ADDITIVE_SUMMARY_FIELDS = {'paid_from_entries', 'paid_from_entries_shown', 'recurring'}

def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if k not in VOLATILE}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


class TestAccountingReportsRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads((HERE / 'fixtures' / 'accounting_reports_regression.json').read_text(encoding='utf-8'))

    def _seed(self):
        root = Path(tempfile.mkdtemp(prefix='kb24-acctreg-'))
        self.addCleanup(lambda r=root: os.environ.get('KB_KEEP_TEST_HOME')=='1' or __import__('shutil').rmtree(r, ignore_errors=True))
        os.environ['KHARCHABOOK_HOME'] = str(root)
        os.environ.setdefault('KHARCHABOOK_PORT', '18765')
        db = root / 'kharchabook.sqlite3'
        store.migrate(str(db), str(root / 'Safety'), 'reg')
        lids = []
        cats = [('Material', 'Cement'), ('Labour', ''), ('Utilities', 'Electricity'), ('Miscellaneous', '')]
        with store.connect(str(db)) as c:
            for i in range(4):
                lid = f'ledger{i+1:028x}'
                store.add_ledger(c, {'name': f'Register {i+1}', 'type': 'plot' if i % 2 == 0 else 'general',
                                     'address': '', 'opening': 1000 * (i + 1)}, lid=lid)
                lids.append(lid)
            for i in range(500):
                lid = lids[i % 4]
                cat, sub = cats[i % 4]
                store.add_expense(c, {
                    'ledger_id': lid,
                    'date': f'2026-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}',
                    'voucher': f'V{i+1}',
                    'description': f'Expense item {i}',
                    'amount': 100 + (i % 500),
                    'direction': 'expense',
                    'category': cat, 'subcategory': sub,
                    'qty': 1 + (i % 3), 'unit': 'bag' if i % 4 == 0 else '',
                    'rate': None,
                }, eid=f'expense{i+1:025x}')
            paid_opts = accounting.paid_from_state(c)['options']
            if paid_opts:
                accounting.set_register_paid_from(c, lids[0], paid_opts[0]['id'])
                e = c.execute('SELECT id FROM expenses WHERE ledger_id=? ORDER BY date,created_at,rowid LIMIT 1', (lids[1],)).fetchone()[0]
                accounting.set_paid_from(c, [e], paid_opts[-1]['id'])
            c.commit()
        return str(db), lids

    def _canon(self, x):
        return strip(json.loads(json.dumps(x, sort_keys=True, default=str)))

    def _assert_baseline(self, out, expected):
        expected_summary = expected['summary']
        actual_summary = out['summary']
        missing = set(expected_summary) - set(actual_summary)
        self.assertEqual(missing, set(), 'baseline summary fields missing from output')
        extras = set(actual_summary) - set(expected_summary)
        self.assertTrue(extras <= ADDITIVE_SUMMARY_FIELDS,
                        'unexpected additive summary fields: ' + ', '.join(sorted(extras - ADDITIVE_SUMMARY_FIELDS)))
        if 'paid_from_entries' in extras or 'paid_from_entries_shown' in extras:
            self.assertTrue({'paid_from_entries', 'paid_from_entries_shown'} <= set(actual_summary),
                            'paid-from metadata must be added as a pair')
            entries = actual_summary['paid_from_entries']
            self.assertIsInstance(entries, list)
            self.assertEqual(actual_summary['paid_from_entries_shown'], len(entries))
            required = {'id', 'ledger', 'ledger_id', 'date', 'voucher',
                        'description', 'amount', 'choice', 'needs_review'}
            for entry in entries:
                self.assertTrue(required <= set(entry), 'paid-from entry missing keys: ' + repr(entry))
                self.assertIsInstance(entry['choice'], str)
                self.assertIsInstance(entry['needs_review'], bool)
        if 'recurring' in extras:
            rec = actual_summary['recurring']
            self.assertIsInstance(rec, dict)
            self.assertEqual(set(rec), {'count', 'due'})
            self.assertEqual(rec['count'], len(rec['due']))
            # The fixture seeds no recurring templates, so due stays empty on any date.
            self.assertEqual(rec, {'count': 0, 'due': []})
        stable = dict(out)
        stable['summary'] = {k: v for k, v in actual_summary.items() if k in expected_summary}
        self.assertEqual(stable, expected)

    def test_full_outputs_match_baseline(self):
        expected = self.fixture['out']
        db, lids = self._seed()
        self.assertEqual(lids, self.fixture['lids'])
        with store.connect(db) as c:
            out = {}
            out['summary'] = self._canon(easyaccounting.report(c))
            accts = accounting.accounts(c)
            out['ledgers'] = {a['id']: self._canon(accounting.ledger(c, {'account_id': a['id']})) for a in accts}
            out['tb'] = self._canon(trialbalance.report(c))
            out['tb_reg'] = self._canon(trialbalance.report(c, include_register=True))
            out['pl'] = self._canon(profitloss.report(c))
            out['bs'] = self._canon(balancesheet.report(c))
            out['projects'] = {lid: self._canon(projectreport.report(c, lid)) for lid in lids}
            out['party_ledger_all'] = self._canon(accounting.party_ledger(c, {}))
        self._assert_baseline(out, expected)


if __name__ == '__main__':
    unittest.main()
