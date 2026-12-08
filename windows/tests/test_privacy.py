"""PIN lock (privacy.py) and the demo sample book (demo.py)."""
import os, sys, tempfile, unittest, json, datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import privacy, demo, store


class Settings:
    def __init__(self):
        self.s = {}
        self.writes = 0

    def load(self):
        return json.loads(json.dumps(self.s))

    def update(self, fn):
        s = self.load(); fn(s); self.s = s; self.writes += 1
        return s


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


def make():
    st, clock = Settings(), Clock()
    return privacy.Privacy(st.load, st.update, clock=clock), st, clock


class PinTests(unittest.TestCase):
    def test_pin_rules(self):
        p, _, _ = make()
        for bad in ('', '12', 'abcd', '1111', '1234', '9876', '1234567890123'):
            with self.assertRaises(privacy.Invalid, msg=bad):
                p.set_pin(bad)
        code = p.set_pin('4826')
        self.assertRegex(code, r'^[A-HJ-NP-Z2-9]{4}(-[A-HJ-NP-Z2-9]{4}){3}$')

    def test_only_hashes_are_stored(self):
        p, st, _ = make()
        code = p.set_pin('482613')
        raw = json.dumps(st.s)
        self.assertNotIn('482613', raw)
        self.assertNotIn(code.replace('-', ''), raw)
        self.assertNotIn(code, raw)

    def test_lock_needs_a_pin(self):
        p, _, _ = make()
        with self.assertRaises(privacy.Invalid):
            p.lock()
        self.assertFalse(p.locked())

    def test_lock_unlock(self):
        p, _, _ = make()
        p.set_pin('4826')
        p.lock()
        self.assertTrue(p.locked())
        self.assertFalse(p.unlock('0000'))
        self.assertTrue(p.locked())
        self.assertTrue(p.unlock('4826'))
        self.assertFalse(p.locked())

    def test_lock_survives_a_restart(self):
        p, st, clock = make()
        p.set_pin('4826'); p.lock()
        again = privacy.Privacy(st.load, st.update, clock=clock)
        self.assertTrue(again.locked())

    def test_back_off_after_five_wrong_tries(self):
        p, _, clock = make()
        p.set_pin('4826'); p.lock()
        for _ in range(4):
            self.assertFalse(p.unlock('1111'))
        self.assertEqual(p.wait_seconds(), 0)
        self.assertFalse(p.unlock('1111'))
        self.assertEqual(p.wait_seconds(), 30)
        with self.assertRaises(privacy.Invalid):
            p.unlock('4826')           # the right PIN waits too
        clock.t += 31
        self.assertFalse(p.unlock('1111'))
        self.assertEqual(p.wait_seconds(), 60)   # doubles
        clock.t += 61
        self.assertTrue(p.unlock('4826'))
        self.assertEqual(p.status()['wait'], 0)
        p.lock()
        self.assertFalse(p.unlock('1111'))
        self.assertEqual(p.wait_seconds(), 0)    # counter was reset by the right PIN

    def test_wait_is_capped(self):
        p, _, clock = make()
        p.set_pin('4826')
        for _ in range(30):
            clock.t += privacy.MAX_WAIT + 1
            p.verify('1111')
        self.assertLessEqual(p.wait_seconds(), privacy.MAX_WAIT)

    def test_change_pin_needs_the_current_one(self):
        p, _, _ = make()
        p.set_pin('4826')
        with self.assertRaises(privacy.Invalid):
            p.set_pin('583920')
        with self.assertRaises(privacy.Invalid):
            p.set_pin('583920', current='0000')
        p.set_pin('583920', current='4826')
        p.lock()
        self.assertTrue(p.unlock('583920'))

    def test_recovery_code(self):
        p, _, _ = make()
        code = p.set_pin('4826'); p.lock()
        with self.assertRaises(privacy.Invalid):
            p.recover_with_code('AAAA-BBBB-CCCC-DDDD')
        self.assertTrue(p.locked())
        tok = p.recover_with_code(code.lower().replace('-', ' '))
        self.assertFalse(p.locked())
        new_code = p.set_pin('583920', reset_token=tok)
        self.assertNotEqual(new_code, code)
        with self.assertRaises(privacy.Invalid):
            p.set_pin('739104', reset_token=tok)      # one use only
        p.lock()
        with self.assertRaises(privacy.Invalid):
            p.recover_with_code(code)                 # the old code is gone
        self.assertTrue(p.unlock('583920'))

    def test_reset_token_expires(self):
        p, _, clock = make()
        code = p.set_pin('4826')
        tok = p.recover_with_code(code)
        clock.t += privacy.RESET_SECONDS + 1
        with self.assertRaises(privacy.Invalid):
            p.set_pin('583920', reset_token=tok)

    def test_windows_hello(self):
        p, _, _ = make()
        p.set_pin('4826'); p.lock()
        with self.assertRaises(privacy.Invalid):
            p.recover_with_hello(lambda m: (False, 'Windows Hello was cancelled.'))
        self.assertTrue(p.locked())
        tok = p.recover_with_hello(lambda m: (True, None))
        self.assertFalse(p.locked())
        p.set_pin('583920', reset_token=tok)

    def test_remove_pin(self):
        p, st, _ = make()
        p.set_pin('4826')
        with self.assertRaises(privacy.Invalid):
            p.remove_pin('0000')
        p.remove_pin('4826')
        self.assertFalse(p.pin_set())
        self.assertNotIn('privacy', st.s)

    def test_other_settings_are_kept(self):
        p, st, _ = make()
        st.s['lan'] = {'enabled': True}
        p.set_pin('4826'); p.lock(); p.unlock('4826')
        self.assertEqual(st.s['lan'], {'enabled': True})

    def test_demo_flag(self):
        p, _, _ = make()
        p.set_pin('4826')
        p.lock(demo=True)
        self.assertTrue(p.status()['demo'])
        p.unlock('4826')
        p.lock()
        self.assertFalse(p.status()['demo'])


class HideAmountsTests(unittest.TestCase):
    def test_needs_a_pin(self):
        p, _, _ = make()
        self.assertFalse(p.amounts_hidden())
        with self.assertRaises(privacy.Invalid):
            p.hide_amounts()
        with self.assertRaises(privacy.Invalid):
            p.set_hide_on_open(True)

    def test_hide_and_show_with_the_pin(self):
        p, _, _ = make()
        p.set_pin('4826')
        self.assertFalse(p.amounts_hidden())
        p.hide_amounts()
        self.assertTrue(p.amounts_hidden() and p.status()['amounts_hidden'])
        self.assertFalse(p.show_amounts('0000'))
        self.assertTrue(p.amounts_hidden())
        self.assertTrue(p.show_amounts('4826'))
        self.assertFalse(p.amounts_hidden())

    def test_wrong_pins_count_toward_the_wait(self):
        p, _, _ = make()
        p.set_pin('4826'); p.hide_amounts()
        for _ in range(privacy.FREE_TRIES):
            p.show_amounts('0000')
        with self.assertRaises(privacy.Invalid):
            p.show_amounts('4826')
        self.assertTrue(p.amounts_hidden())

    def test_hidden_when_the_app_opens(self):
        p, st, clock = make()
        p.set_pin('4826')
        p.set_hide_on_open(True)
        self.assertFalse(p.amounts_hidden())         # this run: unchanged until hidden
        again = privacy.Privacy(st.load, st.update, clock=clock)   # next start
        self.assertTrue(again.amounts_hidden())
        self.assertTrue(again.status()['hide_on_open'])
        with self.assertRaises(privacy.Invalid):     # a visitor can't switch it off while hidden
            again.set_hide_on_open(False)
        self.assertTrue(again.show_amounts('4826'))
        again.set_hide_on_open(False)
        self.assertFalse(privacy.Privacy(st.load, st.update, clock=clock).amounts_hidden())

    def test_unlock_shows_amounts_and_remove_pin_clears(self):
        p, st, clock = make()
        p.set_pin('4826'); p.hide_amounts(); p.lock()
        self.assertTrue(p.unlock('4826'))
        self.assertFalse(p.amounts_hidden())
        p.set_hide_on_open(True); p.hide_amounts()
        p.remove_pin('4826')
        self.assertFalse(p.amounts_hidden())
        self.assertFalse(privacy.Privacy(st.load, st.update, clock=clock).amounts_hidden())


class DemoSeedTests(unittest.TestCase):
    def test_seed(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / 't.sqlite3'
            store.migrate(db, None, 'test')
            c = store.connect(db)
            try:
                n = demo.seed(c, today=datetime.date(2026, 12, 8))
                self.assertEqual(n, len(demo.ENTRIES))
                self.assertEqual(demo.seed(c), 0)      # never twice
                self.assertEqual(c.execute('SELECT count(*) FROM ledgers').fetchone()[0], 3)
                last = c.execute('SELECT max(date) FROM expenses').fetchone()[0]
                self.assertLessEqual(last, '2026-12-08')
                kinds = {r[0] for r in c.execute('SELECT type FROM ledgers')}
                self.assertEqual(kinds, {'plot', 'general'})
            finally:
                c.close()

    def test_seed_skips_a_book_with_registers(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / 't.sqlite3'
            store.migrate(db, None, 'test')
            c = store.connect(db)
            try:
                store.add_ledger(c, {'name': 'Mine', 'type': 'general', 'opening': 0})
                c.commit()
                self.assertEqual(demo.seed(c), 0)
                self.assertEqual(c.execute('SELECT count(*) FROM expenses').fetchone()[0], 0)
            finally:
                c.close()


if __name__ == '__main__':
    unittest.main()
