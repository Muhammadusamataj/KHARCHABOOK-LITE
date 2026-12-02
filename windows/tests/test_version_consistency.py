"""Version consistency (2.8.2): app.py, installer metadata and CHANGELOG must never drift apart."""
import importlib.util
import re
import unittest
from pathlib import Path

WIN = Path(__file__).resolve().parents[1]


def checker():
    spec = importlib.util.spec_from_file_location('check_build_version', WIN / 'packaging' / 'check_build_version.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class VersionConsistency(unittest.TestCase):
    def test_build_metadata_matches_app_version(self):
        self.assertRegex(checker().check(), r'^\d+\.\d+\.\d+$')

    def test_changelog_opens_with_the_current_version(self):
        version = checker().check()
        top = next(l.strip() for l in (WIN / 'CHANGELOG.md').read_text(encoding='utf-8').splitlines() if l.strip())
        self.assertRegex(top, '^## ' + re.escape(version) + r'\b')

    def test_a_mismatched_installer_version_is_refused(self):
        with self.assertRaises(ValueError):
            checker().check('9.9.9')


if __name__ == '__main__':
    unittest.main()
