"""Check a published release the way an installed app will see it. Read-only.

Usage (from the repository's windows folder):
  python packaging/verify_public_release.py --expect-version 2.7.2 --expect-sequence 29 \
      --from-version 2.7.1 --from-schema 12 --out J:/DevEnv/projects/KharchaBook/QA/Windows-2.7.2-Candidate/release/anonymous-download

Downloads the latest release assets anonymously, verifies the manifest signature
with the app's trusted key, checks the version an existing app would be offered,
and checks the installer's size and SHA-256. Also confirms that the Android files
are present. Exits non-zero on any problem.
"""
import argparse
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import updates  # noqa: E402

BASE = 'https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/latest/download/'
ANDROID = ('kharchabook-android-updates.json', 'kharchabook-android-updates.json.sig')


def fetch(name, out):
    target = out / name
    with urllib.request.urlopen(BASE + name, timeout=120) as r, open(target, 'wb') as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--expect-version', required=True)
    ap.add_argument('--expect-sequence', type=int, required=True)
    ap.add_argument('--from-version', required=True, help='a version users have now')
    ap.add_argument('--from-schema', type=int, required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    man_path, sig_path = fetch(updates.MANIFEST, out), fetch(updates.SIGNATURE, out)
    man = updates.verify_manifest(man_path.read_bytes(), sig_path.read_bytes())
    problems = []
    if man['sequence'] != a.expect_sequence:
        problems.append(f"sequence is {man['sequence']}, expected {a.expect_sequence}")
    rel = updates.select_release(man, 'stable', a.from_version, a.from_schema, a.expect_sequence - 1)
    if not rel or rel['version'] != a.expect_version:
        problems.append(f"{a.from_version} is offered {rel and rel['version']}, expected {a.expect_version}")
    else:
        installer = fetch(rel['installer'], out)
        if installer.stat().st_size != rel['size'] or updates.sha256_file(installer) != rel['sha256']:
            problems.append('installer size or SHA-256 does not match the signed manifest')
    for name in ANDROID:
        try:
            fetch(name, out)
        except Exception as e:  # noqa: BLE001
            problems.append(f'Android file missing from the latest release: {name} ({e})')
    if problems:
        print('FAIL:\n  ' + '\n  '.join(problems))
        sys.exit(1)
    print(f"PASS: signature OK, sequence {man['sequence']}, {a.from_version} is offered {rel['version']}, "
          f"installer SHA-256 {rel['sha256']}, Android files present")


if __name__ == '__main__':
    main()
