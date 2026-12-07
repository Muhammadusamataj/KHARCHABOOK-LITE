#!/usr/bin/env python3
"""KharchaBook one-command checks: every test, on disposable data, with one PASS/FAIL answer.

    python tools/checks/check_all.py            quick: Python + JS unit tests, Android unit tests
    python tools/checks/check_all.py --full     also every Windows browser test and the Android
                                                integration and screen tests
    python tools/checks/check_all.py --only windows-python test_payables   (one group / name filter)

Nothing here touches real data: every test gets its own new folder under the run folder
(default: <system temp>/kharchabook-checks/<time>), its own port, and its own TEMP.
Exit code 0 only when every selected check passed. The list of checks lives in suites.json;
a check may be skipped only with a written reason there, never silently.

Needs: Python 3.12 with the Windows app's requirements, Node 22+. Browser tests also need
Playwright: set KB_PLAYWRIGHT to the playwright package folder (or have `playwright`
resolvable by Node) and Microsoft Edge installed.
"""
import argparse, fnmatch, json, os, re, shutil, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WIN = ROOT / 'windows'
AND = ROOT / 'android'
CFG = json.loads((Path(__file__).with_name('suites.json')).read_text(encoding='utf-8'))
DEFAULT_PW = r'J:\DevEnv\projects\KharchaBook\DevTools\playwright\package'


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


DEFAULT_E2E_NODE = r'J:\DevEnv\projects\KharchaBook\DevTools\playwright\node.exe'


def node_exe():
    return os.environ.get('KB_NODE') or shutil.which('node') or 'node'


def browser_node():
    # the Windows browser and JS tests were proven with the Node that ships next to Playwright
    p = os.environ.get('KB_E2E_NODE')
    if p:
        return p
    return DEFAULT_E2E_NODE if Path(DEFAULT_E2E_NODE).exists() else node_exe()


def playwright_dir():
    p = os.environ.get('KB_PLAYWRIGHT') or os.environ.get('QP_PLAYWRIGHT')
    if p:
        return p
    if Path(DEFAULT_PW).exists():
        return DEFAULT_PW
    return 'playwright'


class Run:
    def __init__(self, out):
        self.out = out
        self.results = []

    def folder(self, name):
        d = self.out / name
        if d.exists():
            shutil.rmtree(d)
        (d / 'temp').mkdir(parents=True)
        return d

    def env(self, d, **extra):
        e = dict(os.environ)
        for k in ('KHARCHABOOK_HOME', 'KHARCHABOOK_PORT', 'KHARCHABOOK_DOWNLOADS', 'KHARCHABOOK_AI_CATALOG'):
            e.pop(k, None)   # never inherit a real data folder
        e.update(TEMP=str(d / 'temp'), TMP=str(d / 'temp'), PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
        e.update({k: str(v) for k, v in extra.items()})
        return e

    def record(self, group, name, ok, secs, log, note=''):
        self.results.append((group, name, ok, secs, note))
        mark = 'PASS' if ok else ('SKIP' if ok is None else 'FAIL')
        print(f'{mark:4} {group:16} {name:48} {secs:6.1f}s {note}', flush=True)
        if ok is False and log and Path(log).exists():
            tail = Path(log).read_text(encoding='utf-8', errors='replace').splitlines()[-15:]
            print('     ' + '\n     '.join(tail), flush=True)

    def proc(self, group, name, cmd, cwd, env, timeout, log, unittest_module=False):
        t = time.time()
        with open(log, 'w', encoding='utf-8', errors='replace') as f:
            try:
                rc = subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=timeout).returncode
                note = ''
            except subprocess.TimeoutExpired:
                rc, note = -1, f'timed out after {timeout}s'
        # A test file whose tests never ran (e.g. pytest-style functions under unittest) is a failure, not a pass.
        if unittest_module and (rc == 5 or re.search(r'^Ran 0 tests', Path(log).read_text(encoding='utf-8', errors='replace'), re.M)):
            rc, note = rc or 5, 'ran 0 tests'
        self.record(group, name, rc == 0, time.time() - t, log, note)


def selected(names, pattern, skip):
    for n in names:
        if pattern and not any(fnmatch.fnmatch(n, p) or p in n for p in pattern):
            continue
        yield n, skip.get(n)


def windows_python(run, pattern):
    skip = CFG['windows_python'].get('skip', {})
    names = sorted(p.stem for p in (WIN / 'tests').glob('test_*.py'))
    for m, why in selected(names, pattern, skip):
        if why:
            run.record('windows-python', m, None, 0, None, 'skipped: ' + why)
            continue
        d = run.folder('py-' + m)
        run.proc('windows-python', m, [sys.executable, '-B', '-m', 'unittest', m], WIN / 'tests',
                 run.env(d, KHARCHABOOK_PORT=free_port()), CFG['windows_python'].get('timeout', 900), d / 'test.log', unittest_module=True)


def windows_js(run, pattern):
    for t, why in selected(CFG['windows_js']['tests'], pattern, {}):
        d = run.folder('js-' + t)
        run.proc('windows-js', t, [browser_node(), str(WIN / 'tests' / t)], WIN, run.env(d), 300, d / 'test.log')


def wait_health(port, secs=60):
    end = time.time() + secs
    while time.time() < end:
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=1):
                return True
        except Exception:
            time.sleep(0.4)
    return False


def stop_server(p, port):
    try:
        req = urllib.request.Request(f'http://127.0.0.1:{port}/__quit', method='POST', headers={'X-KB': '1'})
        urllib.request.urlopen(req, timeout=3)
    except Exception:
        pass
    try:
        p.wait(timeout=8)
    except subprocess.TimeoutExpired:
        p.kill()   # only the server this script started
        p.wait(timeout=8)


def windows_e2e(run, pattern):
    skip = CFG['windows_e2e'].get('skip', {})
    names = sorted(p.name for p in (WIN / 'tests').glob('e2e_*.cjs'))
    pw = playwright_dir()
    for t, why in selected(names, pattern, skip):
        if why:
            run.record('windows-e2e', t, None, 0, None, 'skipped: ' + why)
            continue
        d = run.folder('e2e-' + t[:-4])
        home = d / 'home'
        home.mkdir()
        port = free_port()
        env = run.env(d, KHARCHABOOK_HOME=home, KHARCHABOOK_PORT=port, KHARCHABOOK_DOWNLOADS=home / 'saved-files',
                      KHARCHABOOK_AI_CATALOG=home / 'ai-catalog.json')
        t0 = time.time()
        with open(d / 'server.log', 'w', encoding='utf-8', errors='replace') as slog:
            srv = subprocess.Popen([sys.executable, '-B', 'app.py', '--server'], cwd=WIN, env=env, stdout=slog, stderr=subprocess.STDOUT)
            try:
                if not wait_health(port):
                    run.record('windows-e2e', t, False, time.time() - t0, d / 'server.log', 'server did not start')
                    continue
                tenv = dict(env, QP_PLAYWRIGHT=pw, QP_URL=f'http://127.0.0.1:{port}', QP_EXPECT_DB=str(home / 'kharchabook.sqlite3'),
                            QP_EVIDENCE_DIR=str(d), QP_IMAGES=str(d), QP_HOME=str(home), QP_DISPOSABLE='1',
                            QP_RECEIPT=str(WIN / 'packaging' / 'sandbox' / 'receipt.png'))
                run.proc('windows-e2e', t, [browser_node(), str(WIN / 'tests' / t)], WIN, tenv, CFG['windows_e2e'].get('timeout', 600), d / 'test.log')
            finally:
                stop_server(srv, port)


def android(run, pattern, full):
    groups = CFG['android_quick'] + (CFG['android_full'] if full else [])
    for item in groups:
        name = item['test']
        if pattern and not any(fnmatch.fnmatch(name, p) or p in name for p in pattern):
            continue
        need = item.get('needs')
        if need == 'zip' and not os.environ.get('KB_ANDROID_UPDATE_ZIP'):
            run.record('android', name, None, 0, None, 'skipped: set KB_ANDROID_UPDATE_ZIP to a signed Android update zip')
            continue
        d = run.folder('and-' + name)
        args = []
        for a in item.get('args', []):
            args.append({'{python}': sys.executable, '{windows}': str(WIN), '{playwright}': playwright_dir(),
                         '{zip}': os.environ.get('KB_ANDROID_UPDATE_ZIP', '')}.get(a, a))
        run.proc('android', name, [node_exe(), '--no-warnings', 'test/' + name] + args, AND, run.env(d),
                 item.get('timeout', 900), d / 'test.log')


def main():
    for stream in (sys.stdout, sys.stderr):   # test logs contain arrows, Urdu, etc.; never crash while reporting
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--full', action='store_true', help='include browser tests and Android integration/screens')
    ap.add_argument('--only', nargs='+', metavar='GROUP_OR_NAME',
                    help='windows-python, windows-js, windows-e2e, android, and/or test-name filters')
    ap.add_argument('--out', help='run folder (default: system temp)')
    a = ap.parse_args()
    groups = {'windows-python', 'windows-js', 'android'} | ({'windows-e2e'} if a.full else set())
    pattern = []
    if a.only:
        chosen = {g for g in a.only if g in ('windows-python', 'windows-js', 'windows-e2e', 'android')}
        pattern = [p for p in a.only if p not in chosen]
        if chosen:
            groups = chosen
    out = Path(a.out) if a.out else Path(tempfile.gettempdir()) / 'kharchabook-checks' / time.strftime('%Y%m%d-%H%M%S')
    out.mkdir(parents=True, exist_ok=True)
    print(f'KharchaBook checks ({"full" if a.full else "quick"}) - run folder {out}', flush=True)
    run = Run(out)
    if 'windows-python' in groups:
        windows_python(run, pattern)
    if 'windows-js' in groups:
        windows_js(run, pattern)
    if 'windows-e2e' in groups:
        windows_e2e(run, pattern)
    if 'android' in groups:
        if not (AND / 'node_modules').exists():
            run.record('android', 'npm ci', False, 0, None, 'run "npm ci" in android/ first')
        else:
            android(run, pattern, a.full)
    failed = [r for r in run.results if r[2] is False]
    skipped = [r for r in run.results if r[2] is None]
    passed = [r for r in run.results if r[2]]
    lines = [f'{len(passed)} passed, {len(failed)} failed, {len(skipped)} skipped'] + \
            [f'FAIL {g} {n} {note}' for g, n, ok, s, note in failed] + [f'SKIP {g} {n} {note}' for g, n, ok, s, note in skipped]
    (out / 'SUMMARY.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n' + '\n'.join(lines))
    print('RESULT: ' + ('PASS' if not failed and run.results else 'FAIL'))
    return 0 if not failed and run.results else 1


if __name__ == '__main__':
    sys.exit(main())
