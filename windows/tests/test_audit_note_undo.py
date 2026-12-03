"""Regressions for deep-audit C1/C2: undo must never erase Notes or other saved metadata."""
import unittest

from test_backend import Env, add


class NoteUndo(unittest.TestCase):
    def setUp(self):
        self.env = Env('note-undo')
        self.addCleanup(self.env.close)

    def get_item(self, lid, eid):
        status, result, _ = self.env.get('/api/ledger/' + lid)
        self.assertEqual(status, 200, result)
        return next(row for row in result['items'] if row['id'] == eid)

    def history_id(self, action, entity, entity_id):
        status, result, _ = self.env.get('/api/history')
        self.assertEqual(status, 200, result)
        rows = [h for h in result['items']
                if h['action'] == action and h['entity'] == entity and h['entity_id'] == entity_id]
        self.assertTrue(rows)
        return max(int(h['id']) for h in rows)

    def test_register_delete_restore_preserves_note_and_metadata(self):
        lid = self.env.post('/api/ledgers', {'name': 'Plot note undo', 'type': 'plot'})[1]['id']
        eid = add(self.env, lid, 'Cement', 3500, note='Paid in cash at site\nline 2',
                  supplier={'name': 'Ram Traders', 'mobile': '999'},
                  category='Material', subcategory='Cement', qty=10, unit='bag',
                  rate=350, plot_acquisition=True)
        before = self.get_item(lid, eid)
        self.assertEqual(before['note'], 'Paid in cash at site\nline 2')
        self.assertEqual(self.env.delete('/api/ledger/' + lid)[0], 200)
        hid = self.history_id('delete', 'ledger', lid)
        status, restored, _ = self.env.post(f'/api/history/{hid}/restore')
        self.assertEqual(status, 200, restored)
        after = self.get_item(lid, eid)
        for key in ('amount', 'date', 'voucher', 'description', 'category', 'subcategory',
                    'qty', 'unit', 'rate', 'note', 'supplier', 'plot_acquisition'):
            self.assertEqual(after.get(key), before.get(key), key)

    def test_category_rename_undo_preserves_entry_note(self):
        lid = self.env.post('/api/ledgers', {'name': 'Plot category undo', 'type': 'plot'})[1]['id']
        eid = add(self.env, lid, 'Bricks', 5000, category='Material', note='Owner note B')
        status, categories, _ = self.env.get('/api/categories?scope=plot')
        self.assertEqual(status, 200, categories)
        category = next(c for c in categories['categories'] if c['name'] == 'Material')
        status, renamed, _ = self.env.put('/api/categories/manage/' + category['id'],
                                          {'name': 'Materials', 'update_entries': True})
        self.assertEqual(status, 200, renamed)
        self.assertTrue(renamed['batch'])
        self.assertEqual(self.get_item(lid, eid)['category'], 'Materials')
        status, result, _ = self.env.post('/api/batch/' + renamed['batch'] + '/undo')
        self.assertEqual(status, 200, result)
        after = self.get_item(lid, eid)
        self.assertEqual(after['category'], 'Material')
        self.assertEqual(after['note'], 'Owner note B')
        status, categories, _ = self.env.get('/api/categories?scope=plot')
        names = [c['name'] for c in categories['categories']]
        self.assertEqual(names.count('Material'), 1, names)
        self.assertNotIn('Materials', names)


if __name__ == '__main__':
    unittest.main()
