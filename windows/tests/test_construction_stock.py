"""Exercise the construction workflow through the ordinary Windows API."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from test_backend import Env


class ConstructionStock(unittest.TestCase):
    def setUp(self):
        self.pc = Env('construction-stock')
        self.addCleanup(self.pc.close)
        status, plot, _ = self.pc.post('/api/ledgers', {'name': 'Test Plot', 'type': 'plot'})
        self.assertEqual(status, 201)
        self.lid = plot['id']
        self.route = '/api/construction-stock?ledger=' + self.lid
        self.cement = {'item': 'Cement', 'unit': 'bags'}

    def record(self, kind, date, status=200, **data):
        code, result, _ = self.pc.post(self.route, {
            'operation': uuid4().hex, 'kind': kind, 'date': date, **data})
        self.assertEqual(code, status, result)
        return result

    def add_expense(self, description, amount, *, ledger=None, date='2026-11-25'):
        status, result, _ = self.pc.post('/api/expenses', {
            'ledger_id': ledger or self.lid, 'date': date, 'voucher': 'V10',
            'description': description, 'amount': amount})
        self.assertEqual(status, 200, result)
        return result['id']

    def test_old_short_batch_never_locks_the_page_and_only_new_mismatches_are_refused(self):
        # 2.9.2: a saved stage use 0.5 kg larger than its batch (as found in a real book) used to make the whole
        # stock page and the Books Assistant refuse to open. Now the page opens and lists it with a fix.
        wire = {'item': 'Binding wire', 'unit': 'kg'}
        self.record('order', '2026-12-01', **wire, quantity=10, received=10, cost=3000)
        payload = {**wire, 'kind': 'issue', 'date': '2026-12-08', 'quantity': 10, 'stage': 'Foundation', 'substage': 'Raft'}
        code, preview, _ = self.pc.post(self.route.replace('?', '/preview?'), payload); self.assertEqual(code, 200, preview)
        code, saved, _ = self.pc.post(self.route, {**payload, 'operation': uuid4().hex, 'confirmed_parts': preview['parts']}); self.assertEqual(code, 200, saved)
        with self.pc.app.connection() as c:   # what an older version left behind: the use part is 0.5 kg larger
            c.execute("UPDATE construction_parts SET quantity='10.5' WHERE movement_id IN (SELECT id FROM construction_movements WHERE ledger_id=? AND json_extract(details,'$.kind')='issue')", (self.lid,))
        code, state, _ = self.pc.get(self.route)
        self.assertEqual(code, 200, state)
        self.assertEqual([(p['kind'], p['substage'], p['missing'], p['unit']) for p in state['problems']], [('short_batch', 'Raft', '0.5', 'kg')])
        self.assertIn('Raft on 2026-12-08: 0.5 kg short in the recorded batch.', state['problems'][0]['message'])
        # unrelated new stock is recorded as usual
        self.record('order', '2026-12-10', **self.cement, quantity=5, received=5, cost=7000)
        # a new use larger than what is on site is still refused
        bad = {**self.cement, 'kind': 'issue', 'date': '2026-12-11', 'quantity': 9, 'stage': 'Foundation', 'substage': 'Raft'}
        self.assertEqual(self.pc.post(self.route.replace('?', '/preview?'), bad)[0], 400)
        # the Books Assistant reads the same stock and opens too
        code, gaps, _ = self.pc.get('/api/saathi/gaps?ledger=' + self.lid)
        self.assertNotEqual(code, 400, gaps)

    def test_saved_shared_receipt_reads_once_and_matches_original_lines(self):
        first = self.add_expense('Steel 3-sutar', 49248)
        second = self.add_expense('Steel 6-sutar', 35143)
        wire = self.add_expense('Steel binding Wire', 3800)
        loader = self.add_expense('Loader rent', 2000)
        self.add_expense('Same voucher different date', 2000, date='2026-11-26')
        group = uuid4().hex
        self.assertEqual(self.pc.post('/api/purchase-group/from-existing', {
            'id': group, 'ledger_id': self.lid, 'expense_ids': [first,second,wire], 'voucher': 'V10'})[0], 200)
        photo = Path(__file__).resolve().parents[1] / 'packaging' / 'sandbox' / 'receipt.png'
        self.assertEqual(self.pc.upload('/api/purchase-group/' + group + '/bill', photo)[0], 201)
        route = self.route.replace('?', '/receipts?')
        register = '/api/ledger/' + self.lid
        before = self.pc.get(register)[1]
        lines = ['Estimate Bill #225', 'Rebar 3/8 216 kg x Rs 228 = Rs 49,248',
                 'Rebar 1/2 155.5 kg x Rs 226 = Rs 35,143',
                 'Binding Wire 10 kg x 380 = 3,800', 'Loader rent Rs 2,000', 'Total Amount Rs 90,191']
        with patch('receipt_reader.read', return_value={'ok': True, 'rows': lines}) as read:
            status, response, _ = self.pc.post(route, {'expense_id': wire})
            self.assertEqual(status, 200, response)
            docs = response['reviews']
            self.assertEqual(set(docs), {first, second, wire, loader})
            self.assertEqual(len(docs[wire]), 1)
            document = docs[wire][0]
            self.assertIn('Estimate', document['warning'])
            self.assertTrue(document['evidence_only'])
            self.assertEqual([(r['expense_id'], r.get('quantity'), r.get('rate'), r['amount'])
                              for r in document['lines']], [
                (first,'216','228','49248'), (second,'155.5','226','35143'),
                (wire,'10','380','3800'), (loader,None,None,'2000')])
            self.assertFalse(document['voucher_only'])
            self.assertTrue(docs[loader][0]['voucher_only'])
            self.assertEqual(self.pc.post(route, {'expense_id':loader, 'already_read':[document['sha256']]})[1],
                             {'reviews':{}})
            read.assert_called_once()
        self.assertEqual(self.pc.get(register)[1], before)

    def test_two_slips_stay_separate_and_general_cannot_scan(self):
        from PIL import Image
        polythene = self.add_expense('Polythene shopper', 3050)
        for color in ('white','gray'):
            image = self.pc.home / (color + '.png')
            Image.new('RGB', (32,32), color).save(image)
            self.assertEqual(self.pc.upload('/api/expense/' + polythene + '/attachments', image)[0], 201)
        route = self.route.replace('?', '/receipts?')
        readings = [{'ok':True,'rows':[line]} for line in ('Polythene 25 ft Rs 1750','Polythene 12 ft Rs 1300')]
        with patch('receipt_reader.read', side_effect=readings) as read:
            status, response, _ = self.pc.post(route, {'expense_id':polythene})
            self.assertEqual(status, 200, response)
            docs = response['reviews'][polythene]
            self.assertEqual(len({doc['sha256'] for doc in docs}), 2)
            lines = [doc['lines'][0] for doc in docs]
            self.assertEqual({line['amount'] for line in lines}, {'1750','1300'})
            self.assertTrue(all(not line['clear'] and line['expense_id'] is None for line in lines))
            self.assertEqual(read.call_count, 2)
        general = self.pc.post('/api/ledgers', {'name':'Home','type':'general'})[1]['id']
        home = self.add_expense('Binding Wire', 3800, ledger=general)
        self.assertEqual(self.pc.post(route.replace(self.lid,general), {'expense_id':home})[0], 400)

    def test_saved_crop_without_clear_document_context_stays_evidence_only(self):
        expense = self.add_expense('Binding Wire', 3800)
        photo = Path(__file__).resolve().parents[1] / 'packaging' / 'sandbox' / 'receipt.png'
        status, saved, _ = self.pc.upload('/api/expense/' + expense + '/attachments', photo)
        self.assertEqual(status, 201, saved)
        route = self.route.replace('?', '/receipts?')
        area = [0, .3, 1, .6]
        payload = {'expense_id': expense, 'receipt_sha': saved['sha256'], 'area': area}
        cropped = {'ok': True, 'rows': ['Binding Wire 10 kg x 380 = 3800']}
        cases = [
            ({'ok': True, 'rows': ['Estimate Bill 225', *cropped['rows']]}, 'Estimate, advance'),
            ({'ok': False, 'reason': 'The picture could not be read'}, 'Could not check the whole receipt'),
        ]
        for full, warning in cases:
            with self.subTest(warning=warning), patch('receipt_reader.read', side_effect=[full, cropped]) as read:
                status, response, _ = self.pc.post(route, payload)
                self.assertEqual(status, 200, response)
                document, = response['reviews'][expense]
                self.assertTrue(document['evidence_only'])
                self.assertTrue(document['selected_area'])
                self.assertIn(warning, document['warning'])
                line, = document['lines']
                self.assertEqual((line['expense_id'], line['quantity']), (expense, '10'))
                self.assertEqual([call.kwargs for call in read.call_args_list], [{}, {'area': area}])

    def test_selected_batch_preview_is_stale_safe_atomic_and_non_posting(self):
        first = self.add_expense('Loader rent for Raft', 2000)
        second = self.add_expense('Water bouzer for Lean', 1500)
        rows = [{'expense_id':first,'kind':'transport','stage':'Foundation','substage':'Raft'},
                {'expense_id':second,'kind':'service','stage':'Foundation','substage':'Lean / PCC'}]
        request = {'kind':'link_stage_batch','rows':rows,'operation':uuid4().hex}
        route = self.route.replace('?', '/preview?')
        register = '/api/ledger/' + self.lid
        snapshot = self.pc.get(register)[1]['items']
        with self.pc.app.connection() as c:
            journals = c.execute('SELECT COUNT(*) FROM journals').fetchone()[0]
        self.assertEqual(self.pc.post(self.route, request)[0], 400)
        status, preview, _ = self.pc.post(route, request)
        self.assertEqual(status, 200, preview)
        self.assertEqual([row['substage'] for row in preview['rows']], ['Raft','Lean / PCC'])
        request['confirmed_batch'] = preview['confirmation']
        changed = {**request, 'rows':[rows[0], {**rows[1], 'substage':'Plinth Layout'}]}
        self.assertEqual(self.pc.post(self.route, changed)[0], 400)
        save_history = self.pc.app.store.hist
        def fail_second(c, action, *args, **kwargs):
            if action == 'construction.service':
                raise RuntimeError('simulate failure after the first batch item is written')
            return save_history(c, action, *args, **kwargs)
        with patch.object(self.pc.app.store, 'hist', side_effect=fail_second):
            self.assertEqual(self.pc.post(self.route, request)[0], 500)
        self.assertEqual(self.pc.get(self.route)[1]['work'], [])
        with self.pc.app.connection() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM construction_operations').fetchone()[0], 0)
        self.assertEqual(self.pc.post(self.route, request)[0], 200)
        self.assertEqual(self.pc.post(self.route, request)[0], 200)
        self.assertEqual(self.pc.post(self.route, {**request,'operation':uuid4().hex})[0], 400)
        saved = self.pc.get(self.route)[1]
        self.assertEqual(len(saved['work']), 2)
        self.assertEqual(saved['stock'], [])
        self.assertEqual(self.pc.get(register)[1]['items'], snapshot)
        with self.pc.app.connection() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM journals').fetchone()[0], journals)
        status, backup, _ = self.pc.post('/api/backup/save', {'folder':str(self.pc.home / 'backup')})
        self.assertEqual(status, 200, backup)
        restored = Env('stage-batch-restore')
        self.addCleanup(restored.close)
        for mode in ('merge', 'merge', 'replace'):
            status, inspected, _ = restored.upload('/api/restore/inspect', backup['path'])
            self.assertEqual(status, 200, inspected)
            status, applied, _ = restored.post('/api/restore/apply', {'token':inspected['token'], 'mode':mode})
            self.assertEqual(status, 200, applied)
            self.assertEqual(restored.get(self.route)[1], saved)
            self.assertEqual(restored.post(self.route, request)[1], saved)

    def issue(self, quantity, date, stage):
        payload = {**self.cement, 'kind': 'issue', 'date': date, 'quantity': quantity,
                   'stage': 'Foundation', 'substage': stage}
        code, preview, _ = self.pc.post(self.route.replace('?', '/preview?'), payload)
        self.assertEqual(code, 200, preview)
        code, saved, _ = self.pc.post(self.route, {**payload, 'operation': uuid4().hex,
                                                 'confirmed_parts': preview['parts']})
        self.assertEqual(code, 200, saved)
        return preview, saved

    def test_partial_delivery_reserve_issue_and_backdated_shortage(self):
        self.record('order', '2026-11-01', **self.cement, quantity=130, received=130, cost=175500)
        _, after_lean = self.issue(104, '2026-11-02', 'Lean / PCC')
        lean = next(r for r in after_lean['movements'] if r['kind'] == 'issue')
        ordered = self.record('order', '2026-11-03', **self.cement, quantity=350, received=200, cost=483000)
        order = ordered['orders'][-1]
        self.assertEqual((order['pending'], order['unit_rate']), ('150', '1380.00'))
        self.assertEqual(ordered['stock'][0]['available'], '226')
        self.record('receive', '2026-11-04', order_id=order['id'], quantity=150)
        reserved = self.record('reserve', '2026-11-04', **self.cement, quantity=350,
                               stage='Foundation', substage='Raft')
        self.assertEqual(tuple(reserved['stock'][0][k] for k in ('available', 'reserved', 'free')), ('376', '350', '26'))
        self.assertEqual(len(reserved['report']), 1, 'reservation does not charge Raft')
        preview, saved = self.issue(376, '2026-11-05', 'Raft')
        self.assertEqual([p['quantity'] for p in preview['parts']], ['26', '200', '150'])
        self.assertEqual(preview['cost'], 518100)
        self.assertEqual(saved['stock'][0]['available'], '0')
        result = self.record('correct_issue', '2026-11-06', status=400, issue_id=lean['id'],
                             quantity=110, note='Recount at site')
        self.assertIn('6 bag', result['error'])
        self.assertIn('Raft', result['error'])
        self.assertEqual(self.pc.get(self.route)[1], saved)
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1]['items'], [])

    def test_issue_correction_requires_current_preview_and_can_restore_all_stock(self):
        self.record('order', '2026-11-01', **self.cement, quantity=10, received=10, cost=1000)
        _, used = self.issue(2, '2026-11-02', 'Raft')
        issue = next(row for row in used['movements'] if row['kind'] == 'issue')
        self.record('stage_complete', '2026-11-03', stage='Foundation', substage='Raft',
                    confirmed=True, item='Concrete', unit='m3', quantity=1)
        preview_route = self.route.replace('?', '/preview?')
        request = {'kind': 'correct_issue', 'operation': uuid4().hex, 'date': '2026-11-04',
                   'issue_id': issue['id'], 'quantity': 0, 'note': 'Issue entered by mistake'}
        self.assertEqual(self.pc.post(preview_route, {**request, 'date': '2026-11-01'})[0], 400)
        self.assertEqual(self.pc.post(self.route, request)[0], 400)
        code, preview, _ = self.pc.post(preview_route, request)
        self.assertEqual(code, 200, preview)
        self.assertEqual((preview['before']['on_site'], preview['after']['on_site']), ('8', '10'))
        self.assertEqual((preview['before']['stage_cost'], preview['after']['stage_cost']), (200, 0))
        self.assertEqual(preview['before']['completed_on'], '2026-11-03')
        changed = self.record('order', '2026-11-04', **self.cement, quantity=1, received=1, cost=100)
        confirmed = {**request, 'confirmed_correction': preview['confirmation']}
        self.assertEqual(self.pc.post(self.route, confirmed)[0], 400)
        self.assertEqual(self.pc.get(self.route)[1], changed)
        code, preview, _ = self.pc.post(preview_route, request)
        self.assertEqual(code, 200, preview)
        confirmed['confirmed_correction'] = preview['confirmation']
        code, applied, _ = self.pc.post(self.route, confirmed)
        self.assertEqual(code, 200, applied)
        self.assertEqual(applied['stock'][0]['available'], '11')
        self.assertEqual(applied['report'][0]['known_cost'], 0)
        self.assertEqual(self.pc.post(self.route, confirmed)[1], applied)
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1]['items'], [])

    def test_expense_and_stock_are_saved_atomically_retried_and_protected(self):
        stock = {**self.cement, 'kind': 'order', 'quantity': 350, 'received': 351,
                 'operation': uuid4().hex}
        body = {'ledger_id': self.lid, 'date': '2026-11-01', 'description': 'Cement 350 bags',
                'amount': 483000, 'construction': stock}
        self.assertEqual(self.pc.post('/api/expenses', body)[0], 400)
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1]['items'], [])
        stock['received'] = 350
        status, result, _ = self.pc.post('/api/expenses', body)
        self.assertEqual(status, 200, result)
        eid = result['id']
        self.assertEqual(self.pc.post('/api/expenses', body)[1]['id'], eid)
        self.assertEqual(self.pc.get(self.route)[1]['stock'][0]['available'], '350')
        self.assertEqual(self.pc.put('/api/expense/' + eid, {**body, 'amount': 400000})[0], 400)
        self.assertEqual(self.pc.delete('/api/expense/' + eid)[0], 400)
        self.assertEqual(self.pc.post('/api/expenses/delete-preview', {'ledger_id': self.lid, 'ids': [eid]})[0], 400)
        with self.pc.app.connection() as c:
            history = c.execute("SELECT id FROM history WHERE entity_id=? AND action='create'", (eid,)).fetchone()[0]
        self.assertEqual(self.pc.post(f'/api/history/{history}/restore')[0], 400)
        self.assertEqual(self.pc.delete('/api/ledger/' + self.lid)[0], 400)

    def test_transfer_carries_cost_and_quote_does_not_post(self):
        self.record('order', '2026-11-01', **self.cement, quantity=130, received=130, cost=175500)
        destination = self.pc.post('/api/ledgers', {'name':'Next Plot', 'type':'plot'})[1]['id']
        payload = {**self.cement,'kind':'transfer','date':'2026-11-02','quantity':10,'destination':destination}
        status, preview, _ = self.pc.post(self.route.replace('?', '/preview?'), payload)
        self.assertEqual(status, 200, preview)
        payload.update(operation=uuid4().hex,confirmed_parts=preview['parts'])
        self.assertEqual(self.pc.post(self.route,payload)[0],200)
        self.assertEqual(self.pc.post(self.route,payload)[0],200)
        incoming = self.pc.get(self.route.replace(self.lid,destination))[1]
        self.assertEqual((incoming['stock'][0]['available'],incoming['lots'][0]['cost']),('10',13500))
        _, source = self.issue(20,'2026-11-03','Raft')
        self.assertEqual(source['stock'][0]['available'],'100')
        self.record('measurement','2026-11-04',stage='Foundation',substage='Raft',
                    item='Concrete',unit='m3',quantity=10)
        status, quote, _ = self.pc.post(self.route.replace('?','/quote?'), {
            'stage':'Foundation','substage':'Raft','profit':1000,
            'lines':[{'item':'Cement','category':'Material','unit':'bag','quantity':20,'rate':1380}]})
        self.assertEqual(status,200,quote)
        self.assertEqual(quote['total'],28600)
        self.assertEqual(quote['historical']['known_cost'],27000)
        self.assertEqual(quote['measurements'][0]['quantity'],'10')
        self.assertEqual(self.pc.get('/api/ledger/' + destination)[1]['items'],[])
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1]['items'],[])

    def test_unpaid_booking_uses_full_bill_and_reserves_only_delivered_stock(self):
        bill = {'op_id':uuid4().hex,'party':'Test supplier','description':'Cement',
                'invoice_date':'2026-11-01','amount':483000,
                'construction':{**self.cement,'kind':'order','quantity':350,'received':200,
                                'stage':'Foundation','substage':'Raft','operation':uuid4().hex}}
        route = '/api/payables?ledger='+self.lid
        status, saved, _ = self.pc.post(route,bill)
        self.assertEqual(status,200,saved)
        self.assertEqual(self.pc.post(route,bill)[1],saved)
        data = self.pc.get(self.route)[1]
        self.assertEqual(data['orders'][0]['unit_rate'],'1380.00')
        self.assertEqual(data['orders'][0]['pending'],'150')
        self.assertEqual(data['stock'][0]['reserved'],'200')
        self.assertEqual(data['report'],[])
        self.assertEqual(self.pc.get('/api/ledger/'+self.lid)[1]['items'],[])

    def test_mixed_pile_preserves_same_day_stock_and_reservations(self):
        material = {'item': 'Gera', 'unit': 'dumper'}
        stage = {'stage': 'Foundation', 'substage': 'Raft'}
        day = '2026-11-01'
        self.record('order', day, **material, quantity=2, received=2, cost=94000)
        self.record('order', day, **material, quantity=1, received=1, cost=56000)
        before = self.record('reserve', day, **material, **stage, quantity=2)
        self.record('mix', day, status=400, **material)
        mixed = self.record('mix', day, **material, physically_mixed=True)
        self.assertEqual(mixed['stock'], before['stock'])
        payload = {**material, **stage, 'kind': 'issue', 'date': day, 'quantity': 2}
        status, preview, _ = self.pc.post(self.route.replace('?', '/preview?'), payload)
        self.assertEqual(status, 200, preview)
        self.assertEqual((preview['cost'], preview['cost_method']), (100000, 'Weighted Average (Mixed)'))
        after = self.record('issue', day, **material, **stage, quantity=2,
                            confirmed_parts=preview['parts'])
        self.assertEqual(tuple(after['stock'][0][key] for key in ('available', 'reserved', 'free')),
                         ('1', '0', '1'))
        self.assertEqual(after['report'][0]['known_cost'], 100000)

    def test_construction_backup_replace_and_merge_preserve_links_and_retry_ids(self):
        body = {'ledger_id': self.lid, 'date': '2026-11-01', 'description': 'Cement 350 bags',
                'amount': 483000, 'voucher': 'V7',
                'construction': {**self.cement, 'kind': 'order', 'quantity': 350,
                                 'received': 200, 'operation': uuid4().hex}}
        status, purchase, _ = self.pc.post('/api/expenses', body)
        self.assertEqual(status, 200, purchase)
        self.issue(150, '2026-11-02', 'Raft')
        next_plot = self.pc.post('/api/ledgers', {'name': 'Receiving Plot', 'type': 'plot'})[1]['id']
        transfer = {**self.cement, 'kind': 'transfer', 'date': '2026-11-03',
                    'quantity': 12, 'destination': next_plot}
        status, preview, _ = self.pc.post(self.route.replace('?', '/preview?'), transfer)
        self.assertEqual(status, 200, preview)
        transfer.update(operation=uuid4().hex, confirmed_parts=preview['parts'])
        status, expected, _ = self.pc.post(self.route, transfer)
        self.assertEqual(status, 200, expected)
        destination_route = self.route.replace(self.lid, next_plot)
        expected_destination = self.pc.get(destination_route)[1]
        status, saved, _ = self.pc.post('/api/backup/save', {'folder': str(self.pc.home / 'backup')})
        self.assertEqual(status, 200, saved)
        destination = Env('construction-stock-restore')
        self.addCleanup(destination.close)
        status, inspected, _ = destination.upload('/api/restore/inspect', saved['path'])
        self.assertEqual(status, 200, inspected)
        status, merged, _ = destination.post('/api/restore/apply', {'token': inspected['token'], 'mode': 'merge'})
        self.assertEqual(status, 200, merged)
        self.assertGreater(merged['construction_added'], 0)
        self.assertEqual(destination.get(self.route)[1], expected)
        self.assertEqual(destination.get(destination_route)[1], expected_destination)
        self.assertEqual(destination.post(self.route, transfer)[0], 200)
        self.assertEqual(destination.post('/api/batch/' + merged['batch'] + '/undo')[0], 400)
        status, inspected, _ = destination.upload('/api/restore/inspect', saved['path'])
        self.assertEqual(status, 200, inspected)
        status, repeated, _ = destination.post('/api/restore/apply', {'token': inspected['token'], 'mode': 'merge'})
        self.assertEqual(status, 200, repeated)
        self.assertEqual(repeated['construction_added'], 0)
        status, inspected, _ = destination.upload('/api/restore/inspect', saved['path'])
        self.assertEqual(status, 200, inspected)
        status, replaced, _ = destination.post('/api/restore/apply', {'token': inspected['token'], 'mode': 'replace'})
        self.assertEqual(status, 200, replaced)
        self.assertEqual(destination.get(self.route)[1], expected)
        self.assertEqual(destination.get(destination_route)[1], expected_destination)
        self.assertEqual(destination.post('/api/expenses', body)[1]['id'], purchase['id'])
        self.assertEqual(len(destination.get('/api/ledger/' + self.lid)[1]['items']), 1)

    def test_merge_refuses_missing_linked_bill_without_partial_import(self):
        bill = {'op_id': uuid4().hex, 'party': 'Supplier', 'description': 'Cement',
                'invoice_date': '2026-11-01', 'amount': 483000,
                'construction': {**self.cement, 'kind': 'order', 'quantity': 350,
                                 'received': 200, 'operation': uuid4().hex}}
        self.assertEqual(self.pc.post('/api/payables?ledger=' + self.lid, bill)[0], 200)
        status, saved, _ = self.pc.post('/api/backup/save', {'folder': str(self.pc.home / 'backup')})
        self.assertEqual(status, 200, saved)
        destination = Env('construction-stock-merge-bill')
        self.addCleanup(destination.close)
        status, inspected, _ = destination.upload('/api/restore/inspect', saved['path'])
        self.assertEqual(status, 200, inspected)
        request = {'token': inspected['token'], 'mode': 'merge'}
        status, refused, _ = destination.post('/api/restore/apply', request)
        self.assertEqual(status, 400, refused)
        self.assertIn('linked supplier bill', refused['error'])
        self.assertEqual(destination.get(self.route)[0], 400)
        status, merged, _ = destination.post('/api/restore/apply', {**request, 'include_payables': True})
        self.assertEqual(status, 200, merged)
        self.assertEqual(destination.get(self.route)[1], self.pc.get(self.route)[1])

    def test_schema_12_prototype_migration_preserves_rows_and_safety_copy(self):
        store = self.pc.app.store
        legacy = self.pc.home / 'legacy.sqlite3'
        with patch.object(store, 'SCHEMA_VERSION', 12), patch.object(self.pc.app.construction_stock, 'migrate'):
            store.migrate(legacy)
        operation = uuid4().hex
        with store.connect(legacy) as c:
            lid = store.add_ledger(c, {'name': 'Legacy Plot', 'type': 'plot'})
            expense = {'ledger_id': lid, 'date': '2026-11-01', 'description': 'Cement',
                       'voucher': 'V20', 'amount': 13800}
            eid = store.add_expense(c, expense)
            event = {'id': operation, 'expense_id': eid, 'kind': 'order', 'date': expense['date'],
                     'item': 'Cement', 'unit': 'bag', 'specification': '', 'quantity': '10',
                     'cost': 13800}
            store.set_meta(c, 'construction_stock:' + lid, {'orders': [event]})
            fingerprint = json.dumps([lid, {'operation': operation, 'expense_id': eid}], sort_keys=True)
            store.set_meta(c, 'construction_stock:op:' + operation, fingerprint)
            store.set_meta(c, 'construction_stock:expense:' + operation, {'id': eid, 'request': expense})
            original = store.get_expense(c, eid)
        upgraded = store.migrate(legacy, self.pc.home / 'safety')
        self.assertEqual((upgraded['from'], upgraded['to']), (12, store.SCHEMA_VERSION))
        with store.connect(upgraded['backup']) as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0], 12)
            self.assertEqual(store.get_expense(c, eid), original)
            self.assertEqual(store.get_meta(c, 'construction_stock:' + lid), {'orders': [event]})
        with store.connect(legacy) as c:
            stock = self.pc.app.construction_stock
            self.assertEqual(store.get_expense(c, eid), original)
            self.assertEqual(stock.state(c, lid)['orders'][0]['unit_rate'], '1380.00')
            self.assertEqual(stock.expense_replay(c, operation), {'id': eid, 'request': expense})
            self.assertFalse(c.execute("SELECT 1 FROM app_meta WHERE key GLOB 'construction_stock:*'").fetchone())
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            stock.verify(c)
        self.assertIsNone(store.migrate(legacy, self.pc.home / 'safety')['backup'])

    def test_multi_item_landed_cost_returns_and_counts(self):
        lines = [
            {**self.cement, 'quantity': 10, 'received': 10, 'gross_value': 10000, 'verified_kg': 500},
            {'item': 'Steel', 'unit': 'ton', 'quantity': 1, 'received': 1, 'gross_value': 20000, 'verified_kg': 1000},
        ]
        body = {'ledger_id': self.lid, 'date': '2026-11-01', 'description': 'Mixed material bill',
                'amount': 30300, 'discount': {'mode': 'fixed', 'gross': 30600, 'value': '300'},
                'construction': {'kind': 'order', 'operation': uuid4().hex, 'freight': 600, 'lines': lines}}
        status, response, _ = self.pc.post('/api/expenses', body)
        self.assertEqual(status, 200, response)
        saved = self.pc.get(self.route)[1]
        cement, steel = saved['orders']
        self.assertEqual([(r['base_cost'], r['freight'], r['cost']) for r in (cement, steel)],
                         [(9900, 200, 10100), (19800, 400, 20200)])
        self.assertEqual((steel['unit'], steel['quantity'], steel['received']), ('kg', '1000', '1000'))
        receipt = saved['lots'][0]['id']
        payload = {**self.cement, 'kind': 'return', 'date': '2026-11-02',
                   'quantity': 2, 'supplier_credit': 1900}
        self.assertEqual(self.pc.post(self.route.replace('?', '/preview?'), payload)[0], 400)
        payload['parts'] = [{'receipt_id': receipt, 'quantity': 2}]
        status, preview, _ = self.pc.post(self.route.replace('?', '/preview?'), payload)
        self.assertEqual(status, 200, preview)
        self.assertEqual((preview['cost'], preview['credit_difference']), (2020, 120))
        status, response, _ = self.pc.post(self.route, {**payload, 'operation': uuid4().hex,
                                                        'confirmed_parts': preview['parts']})
        self.assertEqual(status, 200, response)
        day = '2026-11-03'
        reviewed = self.record('return_credit', day, return_id=response['movements'][-1]['id'],
                               supplier_credit=2000, note='Supplier credit note V8')
        self.assertEqual(reviewed['movements'][-1]['credit_difference'], 20)
        observed = self.record('count', day, **self.cement, quantity=7)
        self.assertEqual(observed['stock'][0]['available'], '8')
        count = observed['movements'][-1]
        self.assertEqual(count['difference'], '-1')
        self.record('adjust_count', day, status=400, count_id=count['id'], note='Recounted')
        adjusted = self.record('adjust_count', day, count_id=count['id'], confirmed=True, note='Recounted')
        self.assertEqual(adjusted['stock'][0]['available'], '7')
        self.assertEqual(adjusted['movements'][-1]['cost'], 1010)
        self.assertEqual(len(self.pc.get('/api/ledger/' + self.lid)[1]['items']), 1)

    def test_verified_measurement_is_visible_before_linking_a_cost(self):
        stage = {'stage': 'Foundation', 'substage': 'Raft'}
        measured = self.record('measurement', '2026-11-03', **stage, item='Concrete', unit='m3', quantity=10)
        report, = measured['report']
        self.assertEqual(report['lines'], [])
        self.assertEqual(report['work_unit_costs'], [
            {'item': 'concrete', 'unit': 'm3', 'quantity': '10', 'cost_per_unit': None}])
        expense = self.add_expense('Raft labour', 27000)
        before = self.pc.get('/api/ledger/' + self.lid)[1]['items']
        costed = self.record('labour', '2026-11-25', **stage, expense_id=expense)
        report, = costed['report']
        self.assertEqual(report['known_cost'], 27000)
        self.assertEqual(report['work_unit_costs'][0]['cost_per_unit'], '2700.00')
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1]['items'], before)

    def test_confirmed_quote_saves_measurement_and_does_not_post(self):
        self.record('order', '2026-11-01', **self.cement, quantity=130, received=130, cost=175500)
        self.issue(20, '2026-11-02', 'Raft')
        stage = {'stage': 'Foundation', 'substage': 'Raft'}
        self.record('measurement', '2026-11-03', **stage, item='Concrete', unit='m3', quantity=10)
        self.record('measurement', '2026-11-03', **stage, item='Surface', unit='m2', quantity=20)
        payload = {**stage, 'title': 'New Plot', 'measured_item': 'Concrete', 'measured_unit': 'm3',
                   'measured_quantity': 12, 'profit': 1000, 'overhead': 200, 'wastage': 130,
                   'lines': [{'item': 'Cement', 'category': 'Material', 'unit': 'bag', 'quantity': 20, 'rate': 1380},
                             {'item': 'Mistri', 'category': 'Labour', 'unit': 'day', 'quantity': 2, 'rate': 1500}]}
        self.record('quote_draft', '2026-11-04', status=400, **payload)
        saved = self.record('quote_draft', '2026-11-04', **payload, confirmed=True)
        quote = saved['quotes'][0]
        self.assertEqual(quote['total'], 31930)
        self.assertEqual(quote['new_measurement']['quantity'], '12')
        self.assertEqual([(r['unit'], r['cost_per_unit']) for r in quote['historical']['work_unit_costs']],
                         [('m3', '2700.00'), ('m2', '1350.00')])
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1]['items'], [])

    def test_open_booking_can_link_full_bill_without_reposting_or_changing_usage(self):
        booking = self.record('order', '2026-11-01', **self.cement, quantity=10, received=10, cost=13800)
        order = booking['orders'][0]
        _, used = self.issue(5, '2026-11-02', 'Raft')
        bill_route = '/api/payables?ledger=' + self.lid
        bill = {'op_id': uuid4().hex, 'party': 'Supplier', 'description': 'Cement',
                'invoice_date': '2026-11-03', 'amount': 13800}
        status, saved, _ = self.pc.post(bill_route, bill)
        self.assertEqual(status, 200, saved)
        payment = {'ledger_id': self.lid, 'date': '2026-11-03', 'description': 'Cement advance', 'amount': 2000}
        status, advance, _ = self.pc.post('/api/expenses', payment)
        self.assertEqual(status, 200, advance)
        self.record('link_order_purchase', '2026-11-03', status=400, order_id=order['id'], expense_id=advance['id'])
        linked = self.record('link_order_purchase', '2026-11-03', order_id=order['id'], bill_id=saved['bill_id'])
        self.assertEqual(linked['orders'][0]['payment_status'], 'unpaid')
        self.assertEqual(linked['orders'][0]['unit_rate'], '1380.00')
        self.assertEqual(linked['report'], used['report'])
        self.assertEqual(linked['stock'], used['stock'])
        self.assertEqual(len(self.pc.get('/api/ledger/' + self.lid)[1]['items']), 1)

    def test_labour_uses_existing_work_quantity(self):
        body = {'ledger_id': self.lid, 'date': '2026-11-01', 'description': 'Mistri', 'amount': 6000,
                'qty': 3, 'unit': 'day',
                'construction': {'operation': uuid4().hex, 'kind': 'labour', 'item': 'Mistri',
                                 'stage': 'Foundation', 'substage': 'Raft'}}
        status, saved, _ = self.pc.post('/api/expenses', body)
        self.assertEqual(status, 200, saved)
        report = self.pc.get(self.route)[1]['report'][0]
        self.assertEqual(report['breakdown']['Labour'], 6000)
        self.assertEqual(report['quantities'][0]['quantity'], '3')
        self.assertEqual(report['quantities'][0]['unit'], 'day')

    def test_correct_stage_item_without_changing_original_expense_or_stock(self):
        stage = {'stage': 'Foundation', 'substage': 'Raft'}
        body = {'ledger_id': self.lid, 'date': '2026-11-25', 'description': 'Steel binding Wire',
                'amount': 3800, 'voucher': 'V10', 'category': 'Steel wire',
                'construction': {'operation': uuid4().hex, 'kind': 'direct', 'item': 'Steel',
                                 'quantity': 10, 'unit': 'kg', **stage}}
        status, result, _ = self.pc.post('/api/expenses', body)
        self.assertEqual(status, 200, result)
        register = '/api/ledger/' + self.lid
        original = self.pc.get(register)[1]['items']
        saved = self.pc.get(self.route)[1]
        correction = {'kind':'correct_work', 'date':'2026-11-26', 'work_kind':'direct',
                      'work_id':saved['work'][0]['id'], 'item':'Binding Wire', 'quantity':10,
                      'unit':'kg', 'note':'Binding wire is separate from reinforcing steel', **stage}
        status, preview, _ = self.pc.post(self.route.replace('?', '/preview?'), correction)
        self.assertEqual(status, 200, preview)
        self.assertEqual(preview['original']['item'], 'Steel')
        self.assertEqual(preview['corrected']['item'], 'Binding Wire')
        request = {**correction, 'operation':uuid4().hex}
        self.assertEqual(self.pc.post(self.route, request)[0], 400)
        self.assertEqual(self.pc.get(self.route)[1], saved)
        request['confirmed_correction'] = preview['confirmation']
        status, fixed, _ = self.pc.post(self.route, request)
        self.assertEqual(status, 200, fixed)
        self.assertEqual(self.pc.post(self.route, request)[1], fixed)
        self.assertEqual(fixed['report'][0]['known_cost'], 3800)
        self.assertEqual(fixed['report'][0]['quantities'][0]['item'], 'binding wire')
        self.assertEqual(fixed['stock'], [])
        self.assertEqual(self.pc.get(register)[1]['items'], original)
        with self.pc.app.connection() as c:
            history = c.execute("SELECT after FROM history WHERE action='construction.correct_work'").fetchall()
        self.assertEqual(len(history), 1)
        self.assertEqual(json.loads(history[0]['after'])['original']['item'], 'Steel')

    def test_rate_comparison_uses_grade_size_and_delivery_separately(self):
        for day, size, terms, cost in [
            ('01', '50 kg', 'Delivered', 13500), ('02', '25 kg', 'Delivered', 8000),
            ('03', '50 kg', 'Collection', 13000), ('04', '50 kg', '', 19000),
            ('05', '50 kg', ' delivered ', 13800),
        ]:
            saved = self.record('order', f'2026-11-{day}', **self.cement, grade='OPC',
                                size=size, delivery_terms=terms, quantity=10, received=10, cost=cost)
        self.assertTrue(all('previous_rate' not in row for row in saved['rates'][:-1]))
        last = saved['rates'][-1]['previous_rate']
        self.assertEqual((last['date'], last['difference'], last['percent']), ('2026-11-01', '30.00', '2.22'))

    def test_stage_completion_verifies_measurement_and_reopen_preserves_history(self):
        self.record('order', '2026-11-01', **self.cement, quantity=10, received=10, cost=13800)
        self.issue(5, '2026-11-02', 'Raft')
        stage = {'stage': 'Foundation', 'substage': 'Raft'}
        day = '2026-11-03'
        self.record('stage_complete', day, status=400, **stage, confirmed=True)
        complete = self.record('stage_complete', day, **stage, confirmed=True, item='Concrete', unit='m3', quantity=3)
        report = complete['report'][0]
        self.assertEqual(report['completed_on'], day)
        self.assertEqual(report['work_unit_costs'][0]['cost_per_unit'], '2300.00')
        self.record('measurement', day, status=400, **stage, item='Concrete', unit='m3', quantity=2)
        self.record('stage_reopen', day, status=400, **stage)
        self.record('stage_reopen', day, **stage, note='Remaining surface measurement')
        saved = self.record('measurement', day, **stage, item='Surface', unit='m2', quantity=10)
        self.assertIsNone(saved['report'][0]['completed_on'])
        self.assertEqual([row['cost_per_unit'] for row in saved['report'][0]['work_unit_costs']], ['2300.00', '690.00'])

    def test_used_booking_correction_reprices_origin_and_transfer_atomically(self):
        booked = self.record('order', '2026-11-01', **self.cement, quantity=10, received=10, cost=13800)
        order = booked['orders'][0]['id']
        receipt = booked['lots'][0]['id']
        self.issue(4, '2026-11-02', 'Raft')
        destination = self.pc.post('/api/ledgers', {'name':'Second Plot','type':'plot'})[1]['id']
        transfer = {**self.cement, 'quantity':3, 'destination':destination}
        transfer_day = '2026-11-03'
        code, split, _ = self.pc.post(self.route.replace('?', '/preview?'),
                                      {**transfer, 'kind':'transfer', 'date':transfer_day})
        self.assertEqual(code, 200, split)
        self.record('transfer', transfer_day, **transfer, confirmed_parts=split['parts'])
        source, self.route = self.route, self.route.replace(self.lid, destination)
        self.issue(3, '2026-11-04', 'Lean / PCC')
        destination_route, self.route = self.route, source
        base = {**self.cement, 'kind':'correct_order','date':'2026-11-05','order_id':order,'quantity':12,
                'note':'Verified ordered quantity on original bill'}
        preview_route = self.route.replace('?', '/preview?')
        code, result, _ = self.pc.post(preview_route, {**base,'receipt_id':receipt,'received_quantity':6})
        self.assertEqual(code, 400, result)
        self.assertIn('transfer on 2026-11-03: 1 bag short', result['error'])
        code, review, _ = self.pc.post(preview_route, base)
        self.assertEqual(code, 200, review)
        self.assertEqual(self.pc.get(destination_route)[1]['report'][0]['known_cost'], 4140)
        payload = {**base, 'operation':uuid4().hex}
        self.assertEqual(self.pc.post(self.route, payload)[0], 400)
        status, result, _ = self.pc.post(self.route, {**payload, 'confirmed_correction': review['confirmation']})
        self.assertEqual(status, 200, result)
        self.assertEqual(result['report'][0]['known_cost'], 4600)
        self.assertEqual(self.pc.get(destination_route)[1]['report'][0]['known_cost'], 3450)
        self.assertEqual(self.pc.get('/api/ledger/' + self.lid)[1]['items'], [])
        setup = self.pc.app
        with setup.connection() as c:
            setup.construction_stock.verify(c)

    def test_mixed_pile_is_repriced_and_stale_booking_preview_refused(self):
        material = {'item':'Gera','unit':'dumper'}
        first = self.record('order', '2026-11-01', **material, quantity=4, received=4, cost=40000)
        self.record('order', '2026-11-01', **material, quantity=2, received=2, cost=40000)
        self.record('mix', '2026-11-02', **material, physically_mixed=True)
        preview_route = self.route.replace('?', '/preview?')
        correction = {**material, 'kind':'correct_order','date':'2026-11-04','quantity':8,
                      'order_id':first['orders'][0]['id'],'note':'Verified quantity on invoice'}
        code, first_preview, _ = self.pc.post(preview_route, correction)
        self.assertEqual(code, 200, first_preview)
        issue = {**material, 'kind':'issue','date':'2026-11-03','quantity':3,'stage':'Foundation','substage':'Raft'}
        code, split, _ = self.pc.post(preview_route, issue)
        self.assertEqual(code, 200, split)
        self.assertEqual(split['cost'], 40000)
        self.assertEqual(self.pc.post(self.route, {**issue, 'operation':uuid4().hex, 'confirmed_parts':split['parts']})[0], 200)
        request = {**correction, 'operation':uuid4().hex, 'confirmed_correction':first_preview['confirmation']}
        self.assertEqual(self.pc.post(self.route, request)[0], 400)
        code, review, _ = self.pc.post(preview_route, correction)
        self.assertEqual(code, 200, review)
        status, corrected, _ = self.pc.post(self.route, {**request,'confirmed_correction':review['confirmation']})
        self.assertEqual(status, 200, corrected)
        self.assertEqual(corrected['report'][0]['known_cost'], 30000)
        self.assertEqual(corrected['report'][0]['lines'][0]['cost_method'], 'Weighted Average (Mixed)')
        self.assertEqual(corrected['stock'][0]['available'], '3')
