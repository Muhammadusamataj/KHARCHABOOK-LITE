"""Assemble a Windows Sandbox upgrade test folder (old installer -> new installer).

Usage (from the repository's windows folder, after building dist/):
  python packaging/prepare_sandbox.py --old-installer PATH --old-version 2.7.1 --old-schema 12 \
      --out J:/KharchaBook_Dev/QA/Windows-2.7.2-Candidate

It copies the harness in packaging/sandbox, the old and new installers, the
built KharchaBook.exe hash and Playwright, writes versions.json and a .wsb file.
Run the .wsb with Windows Sandbox; it writes sandbox-evidence/result.txt (PASS/FAIL)
and test.log, then shuts down. Network is disabled; only disposable data is used.
Nothing is signed or published.
"""
import argparse
import ast
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

WIN = Path(__file__).resolve().parent.parent
HARNESS = WIN / 'packaging' / 'sandbox'
DEFAULT_PLAYWRIGHT = Path('J:/KharchaBook_Dev/QA/sandbox-tools/playwright')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def app_version():
    tree = ast.parse((WIN / 'app.py').read_text(encoding='utf-8'))
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == 'VERSION' for t in n.targets))


def schema_version():
    m = re.search(r'^SCHEMA_VERSION=(\d+)', (WIN / 'store.py').read_text(encoding='utf-8'), re.M)
    return int(m.group(1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--old-installer', required=True, help='installer of the version users have now')
    ap.add_argument('--old-version', required=True)
    ap.add_argument('--old-schema', type=int, required=True, help='SCHEMA_VERSION of the old version')
    ap.add_argument('--out', required=True, help='new, empty QA folder for this candidate')
    ap.add_argument('--playwright', default=str(DEFAULT_PLAYWRIGHT))
    a = ap.parse_args()

    new_version = app_version()
    new_installer = WIN / 'dist' / f'KharchaBook-Lite-Setup-{new_version}.exe'
    app_exe = WIN / 'dist' / 'KharchaBook' / 'KharchaBook.exe'
    for need in (Path(a.old_installer), new_installer, app_exe, Path(a.playwright) / 'node.exe'):
        if not need.exists():
            sys.exit(f'Missing: {need}')
    out = Path(a.out)
    inp, ev = out / 'sandbox-input', out / 'sandbox-evidence'
    if ev.exists() and any(ev.iterdir()):
        sys.exit(f'{ev} is not empty. Use a new --out folder for every run.')
    inp.mkdir(parents=True, exist_ok=True)
    ev.mkdir(parents=True, exist_ok=True)

    for name in ('verify.cjs', 'verify.ps1', 'scroll.cjs', 'receipt.png', 'support.png'):
        shutil.copy2(HARNESS / name, inp / name)
    if not (inp / 'playwright').exists():
        shutil.copytree(a.playwright, inp / 'playwright')
    shutil.copy2(a.old_installer, inp / 'old.exe')
    shutil.copy2(new_installer, inp / 'candidate.exe')
    shutil.copy2(new_installer, out / f'KharchaBook-Lite-Setup-{new_version}-unsigned.exe')
    (inp / f'{a.old_version}.sha256').write_text(sha256(inp / 'old.exe') + '\n')
    (inp / f'{new_version}.sha256').write_text(sha256(new_installer) + '\n')
    (inp / 'candidate-app.sha256').write_text(sha256(app_exe) + '\n')
    (inp / 'versions.json').write_text(json.dumps({'old': a.old_version, 'new': new_version,
                                                   'old_schema': a.old_schema, 'schema': schema_version()}))
    wsb = out / 'upgrade-test.wsb'
    wsb.write_text(
        '<Configuration><Networking>Disable</Networking><MappedFolders>'
        f'<MappedFolder><HostFolder>{inp.resolve()}</HostFolder><SandboxFolder>C:\\KB-Test-Input</SandboxFolder><ReadOnly>true</ReadOnly></MappedFolder>'
        f'<MappedFolder><HostFolder>{ev.resolve()}</HostFolder><SandboxFolder>C:\\KB-Test-Output</SandboxFolder><ReadOnly>false</ReadOnly></MappedFolder>'
        '</MappedFolders><LogonCommand><Command>powershell.exe -NoProfile -ExecutionPolicy Bypass -File '
        'C:\\KB-Test-Input\\verify.ps1</Command></LogonCommand></Configuration>', encoding='utf-8')
    print(f'Prepared {a.old_version} -> {new_version} (data format {a.old_schema} -> {schema_version()})')
    print(f'Installer SHA-256: {sha256(new_installer)}')
    print(f'Start:  WindowsSandbox.exe "{wsb.resolve()}"')
    print(f'Result: {ev.resolve()}\\result.txt (PASS/FAIL) and test.log')


if __name__ == '__main__':
    main()
