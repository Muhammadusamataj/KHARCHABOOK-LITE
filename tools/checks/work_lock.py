#!/usr/bin/env python3
"""One agent per area: claim an area before changing it, release it when done.

    python tools/checks/work_lock.py status
    python tools/checks/work_lock.py claim backend --agent claude --folder J:\\DevEnv\\projects\\KharchaBook\\source --note "money engine"
    python tools/checks/work_lock.py release backend --agent claude
    python tools/checks/work_lock.py check J:\\some\\worktree     (who else has uncommitted changes there?)

Areas (see docs/WORK_LOCKS.md): backend, screens, android, release, docs.
"release" covers version bumps, building, signing and publishing; only one agent may hold it.
Locks are plain JSON files in KB_LOCK_DIR (default J:\\DevEnv\\projects\\KharchaBook\\DevTools\\WORK_LOCKS), shared by every
clone and worktree on this PC. A claim never expires on its own; the owner may delete a stale lock file.
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path

AREAS = {
    'backend': 'windows/*.py, windows/tests/test_*.py, accounting, sync, AI, updates code',
    'screens': 'windows/static/*, windows/tests/e2e_*.cjs',
    'android': 'android/*',
    'release': 'version bumps, building, signing, publishing, release notes',
    'docs': 'docs/*, CHANGELOG.md, PROGRESS.md',
}
LOCKS = Path(os.environ.get('KB_LOCK_DIR', r'J:\DevEnv\projects\KharchaBook\DevTools\WORK_LOCKS'))


def lock_file(area):
    return LOCKS / f'{area}.json'


def read(area):
    try:
        return json.loads(lock_file(area).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None


def status():
    for area, what in AREAS.items():
        held = read(area)
        if held:
            print(f'{area:8} HELD by {held["agent"]} since {held["since"]} in {held["folder"]} - {held.get("note", "")}')
        else:
            print(f'{area:8} free   ({what})')


def claim(area, agent, folder, note):
    LOCKS.mkdir(parents=True, exist_ok=True)
    held = read(area)
    if held and held['agent'] != agent:
        print(f'REFUSED: {area} is held by {held["agent"]} since {held["since"]} ({held.get("note", "")}).')
        print('Ask the owner before taking it over; never edit another agent\'s folder.')
        return 1
    data = {'agent': agent, 'folder': str(folder), 'note': note, 'since': time.strftime('%Y-%m-%d %H:%M')}
    try:
        fd = os.open(lock_file(area), os.O_WRONLY | os.O_CREAT | (0 if held else os.O_EXCL))
    except FileExistsError:
        print(f'REFUSED: {area} was claimed a moment ago; run status.')
        return 1
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.truncate(0)
        json.dump(data, f, indent=1)
    print(f'{area} claimed by {agent}.')
    return 0


def release(area, agent):
    held = read(area)
    if not held:
        print(f'{area} was not held.')
        return 0
    if held['agent'] != agent:
        print(f'REFUSED: {area} is held by {held["agent"]}, not {agent}.')
        return 1
    lock_file(area).unlink()
    print(f'{area} released.')
    return 0


def check(folder):
    """Warn when a worktree has uncommitted changes, so nobody builds on someone else's half-done work."""
    try:
        out = subprocess.run(['git', '-c', 'safe.directory=*', '-C', str(folder), 'status', '--short'],
                             capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        print('could not read git status:', e)
        return 1
    if not out.strip():
        print('clean: no uncommitted changes.')
        return 0
    owners = [f'{a} ({h["agent"]})' for a in AREAS if (h := read(a)) and Path(h['folder']).resolve() == Path(folder).resolve()]
    print('UNCOMMITTED CHANGES in', folder, '- claimed by: ' + (', '.join(owners) or 'nobody'))
    print(out.rstrip())
    return 2


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('status')
    c = sub.add_parser('claim'); c.add_argument('area', choices=AREAS); c.add_argument('--agent', required=True)
    c.add_argument('--folder', default=os.getcwd()); c.add_argument('--note', default='')
    r = sub.add_parser('release'); r.add_argument('area', choices=AREAS); r.add_argument('--agent', required=True)
    k = sub.add_parser('check'); k.add_argument('folder')
    a = ap.parse_args()
    if a.cmd == 'status':
        return status() or 0
    if a.cmd == 'claim':
        return claim(a.area, a.agent, a.folder, a.note)
    if a.cmd == 'release':
        return release(a.area, a.agent)
    return check(a.folder)


if __name__ == '__main__':
    sys.exit(main())
