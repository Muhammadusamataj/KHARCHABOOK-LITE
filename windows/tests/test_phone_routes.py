"""Phone access is deny-by-default (architecture point 2, 2026-12-02).

A signed-in phone browser may use only the routes in app.REMOTE_ROUTES. These tests:
 - read every route the app really serves and fail if the table names one that does not exist
   (so a typo cannot silently open or close something);
 - prove a brand-new route is computer-only until someone adds it on purpose;
 - keep the dangerous actions computer-only;
 - prove a phone can still undo its own voucher, but not a computer import (audit finding H2),
   and that every batch undo first makes a safety copy.
"""
import http.client, json, re, threading, unittest
from pathlib import Path

from test_backend import Env, add   # first: it puts the app folder on sys.path

APP = Path(__file__).resolve().parents[1] / 'app.py'


def served_routes():
    """(method, kind, pattern) for every route test in the four *_routes methods of app.py."""
    src = APP.read_text(encoding='utf-8')
    found = set()
    for m in re.finditer(r'^ def (GET|POST|PUT|DELETE)_routes\(self,p,q\):(.*?)(?=^ ?def )', src, re.S | re.M):
        meth, body = m.groups()
        for x in re.finditer(r"p==\s*'([^']+)'", body):
            found.add((meth, 'exact', x.group(1)))
        for x in re.finditer(r"p in\s*\(([^)]*)\)", body):
            found |= {(meth, 'exact', y) for y in re.findall(r"'([^']+)'", x.group(1))}
        for x in re.finditer(r"p\.startswith\(\(?([^)]*)\)", body):
            found |= {(meth, 'prefix', y) for y in re.findall(r"'([^']+)'", x.group(1))}
        for x in re.finditer(r"re\.(?:fullmatch|match)\(r?'([^']+)',\s*p\)", body):
            found.add((meth, 'regex', x.group(1)))
    return found


class RouteTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pc = Env('phone-routes-table')
        cls.app = cls.pc.app
        cls.routes = served_routes()

    @classmethod
    def tearDownClass(cls):
        cls.pc.close()

    def test_every_allowed_entry_is_a_real_route(self):
        self.assertGreater(len(self.routes), 150, 'route reader found too few routes; app.py layout changed?')
        for meth, (exact, prefixes) in self.app.REMOTE_ROUTES.items():
            real = [(k, p) for m, k, p in self.routes if m == meth]
            for e in exact:
                ok = any(p == e for k, p in real) or any(k in ('prefix', 'regex') and e.startswith(p.split('(')[0]) for k, p in real)
                self.assertTrue(ok, f'{meth} {e} is allowed for phones but the app has no such route')
            for pre in prefixes:
                self.assertTrue(any(p.startswith(pre) or pre.startswith(p.split('(')[0]) for k, p in real),
                                f'{meth} {pre}* is allowed for phones but no route starts with it')

    def test_new_or_dangerous_routes_are_computer_only(self):
        allowed = self.app.remote_allowed
        for meth, path in [('POST', '/api/some-new-feature'), ('GET', '/api/some-new-report'), ('DELETE', '/api/ledger/abc'),
                           ('POST', '/api/backup/now'), ('POST', '/api/restore/apply'), ('POST', '/api/settings'),
                           ('POST', '/api/ai/models/delete'), ('POST', '/api/update/install'), ('POST', '/__quit'),
                           ('PUT', '/api/categories/manage/x'), ('POST', '/api/import/apply'), ('GET', '/api/payables'),
                           ('GET', '/api/construction-stock'), ('POST', '/api/construction-stock'),
                           ('POST', '/api/construction-stock/preview'), ('POST', '/api/construction-stock/quote'),
                           ('POST', '/api/construction-stock/receipts')]:
            self.assertFalse(allowed(meth, path), f'{meth} {path} must stay computer-only')
        for meth, path in [('GET', '/'), ('GET', '/api/ledger/abc'), ('POST', '/api/expenses'), ('PUT', '/api/expense/abc'),
                           ('DELETE', '/api/expense/abc'), ('POST', '/api/sync'), ('HEAD', '/health')]:
            self.assertTrue(allowed(meth, path), f'{meth} {path} is part of phone access')


class PhoneListener(unittest.TestCase):
    def setUp(self):
        self.pc = Env('phone-routes')
        self.addCleanup(self.pc.close)
        app = self.pc.app
        self.rs = app.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        self.rs.remote = True; self.rs.lan_ip = '127.0.0.1'; self.rs.daemon_threads = True
        self.rport = self.rs.server_address[1]
        threading.Thread(target=self.rs.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (self.rs.shutdown(), self.rs.server_close()))
        self.assertIsNone(app.GUARD.set_passcode('kb-test-pass-9'))
        st, b, ck = self.phone('POST', '/api/login', {'passcode': 'kb-test-pass-9', 'device': 'test phone'})
        self.assertEqual(st, 200, b)
        self.cookie = ck.split(';')[0]
        self.lid = self.pc.post('/api/ledgers', {'name': 'Plot', 'type': 'plot', 'opening': 0})[1]['id']

    def phone(self, method, path, data=None, cookie=None):
        h = {'X-KB': '1', 'Content-Type': 'application/json', 'Host': f'127.0.0.1:{self.rport}'}
        if cookie or getattr(self, 'cookie', None):
            h['Cookie'] = cookie or self.cookie
        cl = http.client.HTTPConnection('127.0.0.1', self.rport, timeout=20)
        cl.request(method, path, body=json.dumps(data).encode() if data is not None else b'', headers=h)
        r = cl.getresponse(); b = r.read(); ck = r.getheader('Set-Cookie'); cl.close()
        try:
            b = json.loads(b)
        except Exception:
            pass
        return r.status, b, ck

    def safety_copies(self):
        return len(list(self.pc.app.SAFETY.glob('*.kbackup')))

    def test_unknown_route_refused_for_phone_but_reaches_router_on_computer(self):
        st, b, _ = self.phone('GET', '/api/not-a-route')
        self.assertEqual(st, 403, b)
        self.assertEqual(self.pc.get('/api/not-a-route')[0], 404)

    def test_phone_reads_and_adds_entries_as_before(self):
        st, b, _ = self.phone('POST', '/api/expenses', {'ledger_id': self.lid, 'date': '2026-11-01', 'description': 'Cement', 'amount': 1000})
        self.assertEqual(st, 200, b)
        st, b, _ = self.phone('GET', '/api/ledger/' + self.lid)
        self.assertEqual(st, 200, b)
        self.assertEqual([x['description'] for x in b['items']], ['Cement'])
        self.assertEqual(self.phone('DELETE', '/api/ledger/' + self.lid)[0], 403)

    def test_phone_undoes_its_own_voucher_but_not_a_computer_import(self):
        lines = [{'description': d, 'amount': a} for d, a in (('Sand', 500), ('Bricks', 700))]
        st, b, _ = self.phone('POST', '/api/expenses/batch', {'ledger_id': self.lid, 'date': '2026-11-02', 'voucher': 'V9', 'lines': lines})
        self.assertEqual(st, 200, b)
        self.pc.app.PROTECT_CHANGES = True   # as in the running app (main() turns it on)
        self.addCleanup(setattr, self.pc.app, 'PROTECT_CHANGES', False)
        before = self.safety_copies()
        st, r, _ = self.phone('POST', f'/api/batch/{b["batch"]}/undo', {})
        self.assertEqual((st, r.get('removed')), (200, 2), r)
        self.assertGreater(self.safety_copies(), before, 'batch undo must make a safety copy first')
        # the phone's own bulk delete can be undone from the phone (review 2026-12-02)
        eid = self.phone('POST', '/api/expenses', {'ledger_id': self.lid, 'date': '2026-11-03', 'description': 'Tiles', 'amount': 900})[1]['id']
        st, pv, _ = self.phone('POST', '/api/expenses/delete-preview', {'ledger_id': self.lid, 'ids': [eid]})
        self.assertEqual(st, 200, pv)
        st, dr, _ = self.phone('POST', '/api/expenses/delete-selected', {'token': pv['token'], 'count': pv['count'], 'confirmation': 'delete-selected'})
        self.assertEqual(st, 200, dr)
        st, r, _ = self.phone('POST', f'/api/batch/{dr["batch"]}/undo', {})
        self.assertEqual((st, r.get('removed')), (200, 1), r)
        # a computer import into a NEW register: the phone must not be able to undo it (it would delete the register)
        csv = self.pc.home / 'in.csv'
        csv.write_text('Date,Description,Amount\n2026-11-01,Cement,1000\n2026-11-02,Sand,2000\n', encoding='utf-8')
        st, ins, _ = self.pc.upload('/api/import/inspect', csv, 'in.csv'); self.assertEqual(st, 200, ins)
        d = {'token': ins['token'], 'header_row': ins['detected']['header_row'], 'mapping': ins['detected']['mapping'], 'scope': 'plot'}
        st, pv, _ = self.pc.post('/api/import/preview', d); self.assertEqual(st, 200, pv)
        st, res, _ = self.pc.post('/api/import/apply', {**d, 'preview_id': pv['preview_id'], 'rows': [i['row'] for i in pv['items']],
                                                        'new_ledger': {'name': 'Imported Plot', 'type': 'plot'}})
        self.assertEqual(st, 200, res)
        st, r, _ = self.phone('POST', f'/api/batch/{res["batch"]}/undo', {})
        self.assertEqual(st, 400, r)
        self.assertEqual(self.pc.get('/api/ledger/' + res['ledger_id'])[0], 200, 'register must still exist')


if __name__ == '__main__':
    unittest.main()
