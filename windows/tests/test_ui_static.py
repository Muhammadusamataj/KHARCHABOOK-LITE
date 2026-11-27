"""Small source checks for mistakes that tests of single screens can miss (2026-11-27 review)."""
import re, unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / 'static'


class UiStatic(unittest.TestCase):
    def test_toast_is_always_given_an_object(self):
        # toast('text') showed an empty message: the function reads o.text.
        bad = []
        for f in STATIC.glob('*.js'):
            for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
                if re.search(r"\btoast\(\s*['\"`]", line):
                    bad.append(f'{f.name}:{n}')
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
