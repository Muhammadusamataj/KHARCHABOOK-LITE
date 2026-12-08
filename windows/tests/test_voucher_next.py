"""New Plot entries suggest the next voucher number from every voucher in the register."""
import unittest

from test_backend import Env


class NextVoucher(unittest.TestCase):
    def setUp(self):
        self.pc = Env('voucher-next')
        self.addCleanup(self.pc.close)
        self.lid = self.pc.post('/api/ledgers', {'name': 'Test Plot', 'type': 'plot'})[1]['id']

    def add(self, voucher):
        status, result, _ = self.pc.post('/api/expenses', {
            'ledger_id': self.lid, 'date': '2026-11-02', 'voucher': voucher, 'description': 'Item ' + voucher, 'amount': 100})
        self.assertEqual(status, 200, result)

    def next(self):
        return self.pc.get('/api/meta?ledger=' + self.lid)[1]['next_voucher']

    def test_first_voucher(self):
        self.assertEqual(self.next(), 'V1')

    def test_highest_number_wins_even_when_it_was_entered_long_ago(self):
        self.add('V12')                       # the highest, entered first
        for n in range(1, 12):
            self.add(f'v{n}' if n % 2 else f'V{n}')
        self.add('NOT REQUIRED')
        self.assertEqual(self.next(), 'V13')

    def test_shared_voucher_is_allowed(self):
        for _ in range(3):
            self.add('V7')
        items = self.pc.get('/api/ledger/' + self.lid)[1]['items']
        self.assertEqual([x['voucher'] for x in items], ['V7', 'V7', 'V7'])
        self.assertEqual(self.next(), 'V8')


if __name__ == '__main__':
    unittest.main()
