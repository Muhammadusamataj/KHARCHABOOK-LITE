"""Integration checks for portable expense templates. Disposable data only."""
import unittest

from test_backend import Env, add


class TemplateDurability(unittest.TestCase):
    def setUp(self):
        self.pc = Env('template-durability')
        self.addCleanup(self.pc.close)

    def state(self):
        status, result, _ = self.pc.get('/api/expense-templates')
        self.assertEqual(status, 200, result)
        return result

    def save(self, items, revision=None):
        return self.pc.post('/api/expense-templates',
                            {'items': items, 'revision': self.state()['revision'] if revision is None else revision})

    @staticmethod
    def template(name, description=None):
        return {'name':name,'description':description or name,'amount':'1000','rate':'500',
                'qty':'20 bags','rate_basis':'10','direction':'adjustment',
                'discount':{'mode':'percent','value':'10'},'supplier':{'name':'Synthetic Depot'}}

    def test_reject_stale_invalid_and_unauthenticated_writes(self):
        first = self.state()
        self.assertEqual(first['items'], [])
        self.assertEqual(self.save([self.template('Series')],first['revision'])[0],200)
        stored = self.state()
        self.assertEqual(self.save([],first['revision'])[0],409)
        self.assertEqual(self.save([{**self.template('Invalid'),'amount':'3'}])[0],400)
        self.assertEqual(self.save([self.template('Series'),self.template('series')])[0],400)
        self.assertEqual(self.save([self.template(str(i)) for i in range(21)])[0],400)
        self.assertEqual(self.pc.req('POST','/api/expense-templates',{'revision':stored['revision'],'items':[]},
                                     headers={'X-KB':'0'})[0],403)
        self.assertEqual(self.state(),stored)
        self.assertEqual(self.pc.get('/api/summary')[1]['entries'],0)

    def test_encrypted_backup_replace_merge_and_ledger_integrity(self):
        ledger = self.pc.post('/api/ledgers',{'name':'Synthetic Plot','type':'plot','opening':1000})[1]['id']
        add(self.pc,ledger,'Original invoice',850,voucher='V6')
        before = self.pc.get('/api/ledger/'+ledger)[1]
        incoming = [self.template('Shared'),self.template('New')]
        self.assertEqual(self.save(incoming)[0],200)
        source = self.state()
        status, saved, _ = self.pc.post('/api/backup/save',
            {'folder':str(self.pc.home/'saved-files'),'password':'synthetic-Test-Passphrase'})
        self.assertEqual(status,200,saved)
        self.assertTrue(saved['encrypted'])
        status, verified, _ = self.pc.post('/api/backup/verify',
            {'path':saved['path'],'password':'synthetic-Test-Passphrase'})
        self.assertEqual(status,200,verified)
        self.assertTrue(verified['ok'])
        self.assertEqual(verified['counts']['expenses'],1)
        current = [self.template('Shared','Local description'),self.template('Local only')]
        self.assertEqual(self.save(current)[0],200)
        before_merge = self.state()

        def inspect():
            status, locked, _ = self.pc.post('/api/restore/inspect-path',{'path':saved['path']})
            self.assertEqual(status,200,locked)
            self.assertTrue(locked['needs_password'])
            status, unlocked, _ = self.pc.post('/api/restore/unlock',
                {'token':locked['token'],'password':'synthetic-Test-Passphrase'})
            self.assertEqual(status,200,unlocked)
            self.assertFalse(unlocked.get('needs_password'))
            return unlocked

        plan = inspect()
        self.assertEqual(plan['plan']['expense_templates'],
                         {'new':1,'conflicts':['Shared'],'at_limit':0,'unreadable':False})
        status,result,_ = self.pc.post('/api/restore/apply',{'token':plan['token'],'mode':'merge'})
        self.assertEqual(status,200,result)
        self.assertEqual(self.state(),before_merge)
        plan = inspect()
        status,result,_ = self.pc.post('/api/restore/apply',
            {'token':plan['token'],'mode':'merge','include_expense_templates':True})
        self.assertEqual(status,200,result)
        self.assertEqual(result['templates_added'],1)
        self.assertEqual(result['templates_conflicts'],1)
        items = self.state()['items']
        self.assertEqual([item['name'] for item in items],['Shared','Local only','New'])
        self.assertEqual(items[0]['description'],'Local description')
        self.assertEqual(self.pc.get('/api/ledger/'+ledger)[1],before)
        plan = inspect()
        status,result,_ = self.pc.post('/api/restore/apply',{'token':plan['token'],'mode':'replace'})
        self.assertEqual(status,200,result)
        self.assertEqual(self.state(),source)
        self.assertEqual(self.pc.get('/api/ledger/'+ledger)[1],before)

    def test_merge_capacity_and_unreadable_optional_metadata(self):
        self.assertEqual(self.save([self.template(str(i)) for i in range(20)])[0],200)
        store, templates = self.pc.app.store,self.pc.app.expense_templates
        with store.connect(self.pc.app.DB) as local, store.connect(self.pc.home/'incoming.sqlite3') as incoming:
            incoming.execute('CREATE TABLE app_meta (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
            store.set_meta(incoming,templates.KEY,[self.template('Other')])
            self.assertEqual(templates.merge_plan(local,incoming),
                             {'add':[],'conflicts':[],'at_limit':1,'unreadable':False})
            store.set_meta(incoming,templates.KEY,{'broken':True})
            self.assertTrue(templates.merge_plan(local,incoming)['unreadable'])
        self.assertEqual(len(self.state()['items']),20)
