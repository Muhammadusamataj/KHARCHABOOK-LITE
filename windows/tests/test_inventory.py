import unittest, tempfile, os, shutil
from pathlib import Path
import sys; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the app folder, when run on its own
import store, inventory

class T(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb-inv-'))
        os.environ['KHARCHABOOK_HOME'] = str(self.tmp)
        self.db = self.tmp/'k.sqlite3'
        store.migrate(self.db, self.tmp/'bak', 'test')
        with store.connect(self.db) as c:
            self.lid = store.add_ledger(c, {'name':'Plot','type':'plot'})
            self.eid = store.add_expense(c, {'ledger_id':self.lid,'date':'2026-11-21','description':'Cement','amount':1000,'category':'Material'}, record=False)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_save_and_totals(self):
        with store.connect(self.db) as c:
            st = inventory.save(c, self.lid, {'items':[{'id':'i1','name':'Cement','unit':'bags','moves':[{'id':'m1','kind':'in','qty':10,'date':'2026-11-01','note':'bought','expense_id':self.eid},{'id':'m2','kind':'used','qty':3,'date':'2026-11-02','note':'slab','expense_id':''}]}]})
        self.assertEqual(st['items'][0]['left_qty'], 7)
        with store.connect(self.db) as c:
            st2 = inventory.state(c, self.lid)
        self.assertEqual(st2['items'][0]['in_qty'], 10)
        self.assertEqual(st2['revision'], st['revision'])

    def test_revision_conflict(self):
        with store.connect(self.db) as c:
            inventory.save(c, self.lid, {'items':[]})
        with self.assertRaises(store.Invalid):
            with store.connect(self.db) as c:
                inventory.save(c, self.lid, {'revision':'bad','items':[]})

    def test_linked_expense_must_belong_to_register(self):
        with store.connect(self.db) as c:
            lid2 = store.add_ledger(c, {'name':'Other','type':'plot'})
        with self.assertRaises(store.Invalid):
            with store.connect(self.db) as c:
                inventory.save(c, lid2, {'items':[{'id':'i1','name':'Cement','unit':'bags','moves':[{'id':'m1','kind':'in','qty':1,'date':'2026-11-01','note':'','expense_id':self.eid}]}]})

if __name__=='__main__':
    unittest.main()
