import unittest, tempfile, os, shutil
from pathlib import Path
import sys; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the app folder, when run on its own
import store, payroll

class PayrollTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb-payroll-'))
        os.environ['KHARCHABOOK_HOME'] = str(self.tmp)
        self.db = self.tmp/'k.sqlite3'
        store.migrate(self.db, self.tmp/'bak', 'test')
    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
    def test_add_employee_and_entries_balance(self):
        with store.connect(self.db) as c:
            st = payroll.state(c)
            self.assertEqual(st['employees'], [])
            st = payroll.save(c, {'revision': st['revision'], 'employees':[{'id':'e1','name':'Ali','role':'Mason','monthly_salary':50000,'active':True}], 'entries':[]}, source='test')
            self.assertEqual(st['employees'][0]['balance'], 0)
            emp = {k:v for k,v in st['employees'][0].items() if k in ('id','name','role','monthly_salary','active')}
            st = payroll.save(c, {'revision': st['revision'], 'employees':[emp], 'entries':[
                {'id':'r1','employee_id':'e1','kind':'salary','month':'2026-11','date':'2026-11-01','amount':50000,'note':''},
                {'id':'r2','employee_id':'e1','kind':'advance','month':'2026-11','date':'2026-11-10','amount':5000,'note':'loan'},
                {'id':'r3','employee_id':'e1','kind':'payment','month':'2026-11','date':'2026-11-30','amount':45000,'note':''},
            ]}, source='test')
            e=st['employees'][0]
            self.assertEqual(e['salary_due'], 50000)
            self.assertEqual(e['advance'], 5000)
            self.assertEqual(e['paid'], 45000)
            self.assertEqual(e['balance'], 0)
    def test_revision_conflict(self):
        with store.connect(self.db) as c:
            st = payroll.state(c)
            payroll.save(c, {'revision': st['revision'], 'employees':[{'id':'e1','name':'A','role':'','monthly_salary':1,'active':True}], 'entries':[]}, source='test')
            with self.assertRaises(store.Invalid):
                payroll.save(c, {'revision':'bad', 'employees':[], 'entries':[]}, source='test')
    def test_invalid_employee_ref(self):
        with store.connect(self.db) as c:
            st = payroll.state(c)
            with self.assertRaises(store.Invalid):
                payroll.save(c, {'revision': st['revision'], 'employees':[], 'entries':[{'id':'r1','employee_id':'missing','kind':'salary','month':'2026-11','date':'2026-11-01','amount':1,'note':''}]}, source='test')

if __name__=='__main__':
    unittest.main()
