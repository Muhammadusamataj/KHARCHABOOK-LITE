"""Assemble a Windows Sandbox upgrade test folder (old installer -> new installer).

Usage (from the repository's windows folder, after building dist/):
  python packaging/prepare_sandbox.py --old-installer PATH --old-version 2.7.1 --old-schema 12 \
      --out J:/DevEnv/projects/KharchaBook/QA/Windows-2.7.2-Candidate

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
DEFAULT_PLAYWRIGHT = Path('J:/DevEnv/projects/KharchaBook/DevTools/playwright')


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


def _file_version(path):
    try:
        import ctypes
        from ctypes import wintypes
        size = ctypes.windll.version.GetFileVersionInfoSizeW(str(path), None)
        if not size:
            return None
        buf = ctypes.create_string_buffer(size)
        if not ctypes.windll.version.GetFileVersionInfoW(str(path), 0, size, buf):
            return None
        value = ctypes.c_void_p()
        l = wintypes.UINT()
        for key in (r'\StringFileInfo\040904b0\ProductVersion', r'\StringFileInfo\040904b0\FileVersion'):
            if ctypes.windll.version.VerQueryValueW(buf, key, ctypes.byref(value), ctypes.byref(l)) and l.value:
                return ctypes.wstring_at(value.value, l.value - 1).strip()
        return None
    except Exception:
        return None


def _version_tuple(text):
    nums = re.findall(r'\d+', str(text or ''))
    return tuple(int(n) for n in nums[:4]) if nums else ()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--old-installer', required=True, help='installer of the version users have now')
    ap.add_argument('--old-version', required=True)
    ap.add_argument('--old-schema', type=int, required=True, help='SCHEMA_VERSION of the old version')
    ap.add_argument('--out', required=True, help='new, empty QA folder for this candidate')
    ap.add_argument('--playwright', default=str(DEFAULT_PLAYWRIGHT))
    ap.add_argument('--dist', default=str(WIN / 'dist'), help='dist folder containing KharchaBook-Lite-Setup-<version>.exe and KharchaBook/KharchaBook.exe from the same build (default: windows/dist)')
    ap.add_argument('--max-age-minutes', type=int, default=30, help='max allowed modified-time gap between installer and app exe (default: 30)')
    a = ap.parse_args()

    new_version = app_version()
    dist = Path(a.dist)
    new_installer = dist / f'KharchaBook-Lite-Setup-{new_version}.exe'
    app_exe = dist / 'KharchaBook' / 'KharchaBook.exe'
    for need in (Path(a.old_installer), new_installer, app_exe, Path(a.playwright) / 'node.exe'):
        if not need.exists():
            sys.exit(f'Missing: {need}')

    app_file_version = _file_version(app_exe)
    app_ver = _version_tuple(app_file_version)
    expected_ver = _version_tuple(new_version)
    if app_ver[:3] != expected_ver[:3]:
        sys.exit(
            f'Same-build check failed: app exe version {app_file_version!r} does not match app VERSION {new_version!r}.\n'
            f'  installer: {new_installer}\n'
            f'  app exe:   {app_exe}\n'
            f'Use --dist pointing at the QA/candidate dist folder that contains both files from the same build.'
        )
    age_minutes = abs(new_installer.stat().st_mtime - app_exe.stat().st_mtime) / 60.0
    if age_minutes > max(1, int(a.max_age_minutes)):
        sys.exit(
            f'Same-build check failed: installer and app exe modified times differ by {age_minutes:.1f} minutes (limit {a.max_age_minutes}).\n'
            f'  installer: {new_installer} ({new_installer.stat().st_mtime})\n'
            f'  app exe:   {app_exe} ({app_exe.stat().st_mtime})\n'
            f'This usually means a stale/nested dist was picked up. Pass --dist for the exact candidate dist folder.'
        )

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
