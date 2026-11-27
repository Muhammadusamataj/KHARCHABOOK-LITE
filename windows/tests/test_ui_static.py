"""Small source checks for mistakes that tests of single screens can miss (2026-11-27 review)."""
import re, unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / 'static'


class UiStatic(unittest.TestCase):
    def test_toast_is_always_given_an_object(self):
        # toast('text') and toast(e.message || '...', true) both showed an empty message: the function reads o.text.
        # (2026-11-28: the first version only caught a literal string, so toast(e.message ...) slipped through.)
        bad = []
        for f in STATIC.glob('*.js'):
            for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
                for m in re.finditer(r"(?<![\w.])(?:K\.)?toast\(\s*([^\s)])", line):
                    if m.group(1) == '{' or 'function toast' in line:
                        continue
                    if re.search(r"\?\s*\{", line[m.end():]):   # a choice between two objects: cond ? {...} : {...}
                        continue
                    bad.append(f'{f.name}:{n}: {line.strip()[:80]}')
        self.assertEqual(bad, [])

    def test_embedded_page_data_is_real_json(self):
        # esc() inside <script type="application/json"> turned " into &quot;; the page could never read its data
        # and Payroll / Stock Count saved over the existing records with only the new one.
        bad = []
        for f in STATIC.glob('*.js'):
            for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
                if re.search(r'type="application/json"[^>]*>\$\{\s*esc\(', line):
                    bad.append(f'{f.name}:{n}')
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
