"""Complete Entry Preview backend: plain accounting, links, same-item facts, printable voucher. Read-only."""
import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_backend import Env, add   # noqa: E402
from test_v23 import jpeg            # noqa: E402


class EntryInsight(unittest.TestCase):
    def test_insight_and_print(self):
        e = Env('entry-insight'); self.addCleanup(e.close)
        lid = e.post('/api/ledgers', {'name': 'Plot 883', 'type': 'plot', 'opening': 0})[1]['id']
        for r in (1250, 1240, 1260):
            add(e, lid, 'Cement 10 bags', r * 10, date='2026-11-02', qty=10, unit='bags', rate=r, category='Material')
        eid = add(e, lid, 'Cement 50 bags', 62500, date='2026-11-22', qty=50, unit='bags', rate=1250, category='Material', voucher='V41',
                  note='Delivered to site\nBalance in store', supplier={'name': 'Ittefaq Steel', 'mobile': '0300-0000000'})
        bills = e.home / 'bills'
        bills.mkdir()
        names = []
        for n in range(6):
            p = bills / f'bill{n}.jpg'
            p.write_bytes(jpeg(seed=40 + n))
            names.append(p.name)
            st, a, _ = e.upload(f'/api/expense/{eid}/attachments', p)
            self.assertEqual(st, 201, a)
        before = e.get('/api/ledger/' + lid)[1]
        st, i, _ = e.get(f'/api/expense/{eid}/insight')
        self.assertEqual(st, 200, i)
        self.assertEqual(i['register']['name'], 'Plot 883')
        acc = i['accounting']
        self.assertTrue(acc['paid_unresolved'], 'no cash/bank chosen yet is said plainly')
        self.assertIn('charged_unresolved', acc)
        self.assertEqual(i['smart']['typical']['samples'], 3)
        self.assertEqual(i['smart']['item']['count'], 4)
        self.assertEqual(i['smart']['quantity'], {'qty': 50.0, 'unit': 'bag', 'unit_price': 1250.0})
        st, page, h = e.get(f'/entry/print?id={eid}')
        self.assertEqual(st, 200); self.assertIn('text/html', h.get('Content-Type'))
        for text in (b'Cement 50 bags', b'Rs 62,500', b'V41', b'22 Nov 2026', b'Ittefaq Steel', b'Delivered to site'):
            self.assertIn(text, page)
        for name in names:
            self.assertIn(name.encode(), page, 'every saved receipt is on the printed voucher')
        self.assertEqual(e.get('/api/ledger/' + lid)[1], before, 'preview and print change nothing')
        self.assertEqual(e.get('/api/expense/nope/insight')[0], 404)


if __name__ == '__main__':
    unittest.main()
