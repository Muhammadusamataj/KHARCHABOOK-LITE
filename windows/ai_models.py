"""AI model manager (AI Phase B, owner-approved 2026-11-26).

Checks this PC, recommends a model size, and keeps model files in ONE folder that the owner chooses once.
Hard rules from the owner (an earlier AI app kept moving its download folder and downloading again):
  1. One folder, chosen once, saved in settings; updates, reinstalls and restarts never change it.
  2. "Use existing folder" adopts model files already on disk (even copied from another PC) after a SHA-256 check.
  3. "Move" copies, verifies, then removes the old copy. Never downloads again.
  4. Interrupted downloads resume from the partial file (HTTP Range).
  5. A missing folder (drive unplugged) is reported plainly; nothing is downloaded again by itself.
  6. Nothing is ever deleted automatically; only the owner's "Delete" removes a model.
  7. The folder carries kharchabook-models.json, so any KharchaBook install recognises it.
Downloads start only when the owner clicks. Every file is pinned by size and SHA-256 below (the app itself is a
signed update, so the list cannot be changed from outside). Only one job (download / check / move) runs at a time.
"""
import ctypes, datetime, hashlib, json, os, shutil, string, subprocess, threading, time, urllib.request, zipfile
from pathlib import Path
import ai_server

MANIFEST = 'kharchabook-models.json'
FOLDER_NAME = 'KharchaBook AI'
CHUNK = 1 << 20
GB = 1024 ** 3
SPEED_OK = 5.0                 # tokens per second; below this a smaller model (or AI off) is suggested

CATALOG = {
    'engine': {'id': 'llama-b12329', 'name': 'AI engine (llama.cpp b12329, CPU)', 'file': 'llama-b12329-bin-win-cpu-x64.zip',
               'url': 'https://github.com/ggml-org/llama.cpp/releases/download/b12329/llama-b12329-bin-win-cpu-x64.zip',
               'size': 25098940, 'sha256': '0867c46f4116084cb6e25c0951c6330a8cd860c54b4fd7da0353649875d59a65', 'license': 'MIT'},
    'models': [
        {'id': 'small', 'name': 'Small', 'model': 'Qwen2.5 1.5B Instruct (Q4_K_M)', 'file': 'qwen2.5-1.5b-instruct-q4_k_m.gguf',
         'url': 'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf',
         'size': 1117320736, 'sha256': '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e', 'license': 'Apache-2.0',
         'min_ram_gb': 6, 'about': 'Quick answers on most PCs.'},
        {'id': 'medium', 'name': 'Medium', 'model': 'Phi-3.5 mini Instruct (Q4_K_M)', 'file': 'Phi-3.5-mini-instruct-Q4_K_M.gguf',
         'url': 'https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF/resolve/6d70da17e749a471ccb62ade694486011a75cda3/Phi-3.5-mini-instruct-Q4_K_M.gguf',
         'size': 2393232672, 'sha256': 'e4165e3a71af97f1b4820da61079826d8752a2088e313af0c7d346796c38eff5', 'license': 'MIT',
         'min_ram_gb': 12, 'about': 'Better explanations; needs 12 GB memory.'},
        {'id': 'large', 'name': 'Large', 'model': 'Qwen2.5 7B Instruct (Q4_K_M)', 'file': 'Qwen2.5-7B-Instruct-Q4_K_M.gguf',
         'url': 'https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF/resolve/8911e8a47f92bac19d6f5c64a2e2095bd2f7d031/Qwen2.5-7B-Instruct-Q4_K_M.gguf',
         'size': 4683074240, 'sha256': '65b8fcd92af6b4fefa935c625d1ac27ea29dcb6ee14589c55a8f115ceaaa1423', 'license': 'Apache-2.0',
         'min_ram_gb': 24, 'about': 'Best answers; for strong PCs (24 GB memory, 6+ cores).'},
    ],
}


class AIError(Exception):
    pass


# ---------------------------------------------------------------------------- the engine closes with the app
_JOB = None


def bind_to_app(proc):
    """Windows: put an engine process in a job that Windows closes together with KharchaBook, so the engine never
    stays in memory after the app ends - even when the app quits with os._exit or crashes (atexit does not run then)."""
    global _JOB
    if os.name != 'nt':
        return False
    from ctypes import wintypes
    class BASIC(ctypes.Structure):
        _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64), ('LimitFlags', wintypes.DWORD),
                    ('MinimumWorkingSetSize', ctypes.c_size_t), ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                    ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD), ('SchedulingClass', wintypes.DWORD)]
    class IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ('r', 'w', 'o', 'rb', 'wb', 'ob')]
    class EXTENDED(ctypes.Structure):
        _fields_ = [('Basic', BASIC), ('Io', IO), ('ProcessMemoryLimit', ctypes.c_size_t), ('JobMemoryLimit', ctypes.c_size_t),
                    ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE; k.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    if _JOB is None:
        job = k.CreateJobObjectW(None, None)
        info = EXTENDED(); info.Basic.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not job or not k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            return False
        _JOB = job                                                  # kept open for the app's lifetime on purpose
    return bool(k.AssignProcessToJobObject(_JOB, int(proc._handle)))


def catalog():
    """The pinned list. Tests may point KHARCHABOOK_AI_CATALOG at a JSON file with the same shape;
    like the other test hooks, that only works in a test copy (KHARCHABOOK_HOME is set)."""
    p = os.environ.get('KHARCHABOOK_AI_CATALOG')
    if p and os.environ.get('KHARCHABOOK_HOME') and Path(p).is_file():
        return json.loads(Path(p).read_text(encoding='utf-8'))
    return CATALOG


def items():
    c = catalog()
    return [dict(c['engine'], kind='engine')] + [dict(m, kind='model') for m in c['models']]


def item(item_id):
    for x in items():
        if x['id'] == item_id:
            return x
    raise AIError('Unknown model.')


# ---------------------------------------------------------------------------- this PC
def _memory():
    if os.name == 'nt':
        class MS(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong), ('ullTotalPhys', ctypes.c_ulonglong),
                        ('ullAvailPhys', ctypes.c_ulonglong), ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong), ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        m = MS(); m.dwLength = ctypes.sizeof(MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return m.ullTotalPhys, m.ullAvailPhys
    try:
        pages, size = os.sysconf('SC_PHYS_PAGES'), os.sysconf('SC_PAGE_SIZE')
        return pages * size, os.sysconf('SC_AVPHYS_PAGES') * size
    except (ValueError, OSError, AttributeError):
        return 0, 0


def drives():
    out = []
    letters = string.ascii_uppercase if os.name == 'nt' else []
    for L in letters:
        root = f'{L}:\\'
        if os.name == 'nt' and ctypes.windll.kernel32.GetDriveTypeW(root) not in (2, 3):   # removable or fixed disks only
            continue
        try:
            u = shutil.disk_usage(root)
        except OSError:
            continue
        out.append({'drive': f'{L}:', 'free': u.free, 'total': u.total})
    if not out:
        u = shutil.disk_usage(Path.home())
        out.append({'drive': str(Path.home().anchor or '/'), 'free': u.free, 'total': u.total})
    return out


def hardware():
    total, free = _memory()
    return {'ram_total': total, 'ram_free': free, 'threads': os.cpu_count() or 1, 'drives': drives()}


def recommend(hw, free_space=None):
    """Largest model the PC can run comfortably; 'basic' means no download (the Phase A help still works)."""
    ram = hw['ram_total'] / GB
    threads = hw.get('threads') or 1
    free = free_space if free_space is not None else max((d['free'] for d in hw['drives']), default=0)
    pick = 'basic'
    for m in catalog()['models']:
        if ram + 0.5 >= m['min_ram_gb'] and free >= m['size'] * 1.2 + 512 * 1024 ** 2 and (m['id'] != 'large' or threads >= 6):
            pick = m['id']
    return pick


def suggest_folder(hw):
    best = max(hw['drives'], key=lambda d: d['free'])
    base = best['drive'] + '\\' if len(best['drive']) == 2 else best['drive']
    return str(Path(base) / FOLDER_NAME)


# ---------------------------------------------------------------------------- folder + manifest
def _sha256(path, progress=None, stop=None):
    h = hashlib.sha256(); done = 0
    with open(path, 'rb') as f:
        while True:
            if stop is not None and stop.is_set():
                raise AIError('Stopped.')
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b); done += len(b)
            if progress:
                progress(done)
    return h.hexdigest()


def _plain_name(p):
    """A file name directly inside the AI folder, or None. The list travels with the folder and can be edited or
    copied from anywhere, so a path that leaves the folder ('..\\x', 'C:\\x', a sub folder) is never trusted (H5)."""
    if not isinstance(p, str) or not p or p in ('.', '..') or p != Path(p).name or any(ch in p for ch in '/\\:'):
        return None
    return p


def read_manifest(folder):
    try:
        m = json.loads((Path(folder) / MANIFEST).read_text(encoding='utf-8'))
        if isinstance(m, dict) and isinstance(m.get('files'), dict):
            # Unsafe or malformed entries are dropped: the file is then simply not Ready (checked again on adoption).
            m['files'] = {k: e for k, e in m['files'].items() if isinstance(e, dict) and _plain_name(e.get('path'))}
            return m
    except (OSError, ValueError):
        pass
    return {'format': 1, 'files': {}}


def write_manifest(folder, m):
    m = {'format': 1, 'app': 'KharchaBook Lite', 'note': 'KharchaBook AI models. Keep this file with the models; any Diwan-e-Hisaab install can use this folder.',
         'updated': datetime.datetime.now().isoformat(timespec='seconds'), 'files': m.get('files', {})}
    p = Path(folder) / MANIFEST
    tmp = p.with_suffix('.tmp'); tmp.write_text(json.dumps(m, indent=1), encoding='utf-8')
    for i in range(20):                  # antivirus or a reader can hold the file for a moment on Windows
        try:
            os.replace(tmp, p); return
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.1)


class Manager:
    """One per app. `settings_get()` -> dict (the 'ai' settings), `settings_put(fn)` updates it atomically."""

    def __init__(self, settings_get, settings_put, log=lambda s: None):
        self._get, self._put, self.log = settings_get, settings_put, log
        self.lock = threading.Lock()
        self.job = {'state': 'idle'}
        self._stop = threading.Event()

    # -- settings
    def folder(self):
        return (self._get() or {}).get('folder') or None

    def _set(self, **kw):
        self._put(lambda a: a.update(kw))

    # -- status
    def status(self):
        hw = hardware()
        folder = self.folder()
        exists = bool(folder) and Path(folder).is_dir()
        man = read_manifest(folder) if exists else {'files': {}}
        free = shutil.disk_usage(folder).free if exists else max((d['free'] for d in hw['drives']), default=0)
        rows = []
        for x in items():
            e = man['files'].get(x['id'])
            path = Path(folder) / x['file'] if folder else None
            part = Path(str(path) + '.part') if path else None
            state = 'missing'
            if not folder:
                state = 'no_folder'
            elif not exists:
                state = 'folder_missing'
            elif e and (Path(folder) / e['path']).is_file() and (Path(folder) / e['path']).stat().st_size == x['size'] and e.get('sha256') == x['sha256']:
                state = 'ready'
            elif path.is_file():
                state = 'unchecked'                       # a file is there but has not been verified yet
            elif part.is_file():
                state = 'partial'
            rows.append({'id': x['id'], 'kind': x['kind'], 'name': x['name'], 'model': x.get('model', ''), 'size': x['size'], 'license': x.get('license', ''),
                         'about': x.get('about', ''), 'min_ram_gb': x.get('min_ram_gb'), 'state': state,
                         'partial': part.stat().st_size if state == 'partial' else 0})
        a = self._get() or {}
        return {'hardware': hw, 'recommended': recommend(hw, free if exists else None), 'suggested_folder': suggest_folder(hw),
                'folder': folder, 'folder_exists': exists, 'folder_free': free if exists else None,
                'items': rows, 'job': dict(self.job), 'speed': a.get('speed') or {}, 'active': a.get('active'),
                'server': self.server()}

    # -- the owner's own AI server (Ollama over Tailscale; see ai_server.py)
    def server(self):
        """{'url', 'model', 'on', 'speed'} or {} when none is set up."""
        srv = (self._get() or {}).get('server') or {}
        return {k: srv.get(k) for k in ('url', 'model', 'on', 'speed')} if srv.get('url') else {}

    def server_in_use(self):
        """(base, model) when answers should come from the owner's server, else None."""
        srv = self.server()
        if srv.get('on') and srv.get('model') and (srv.get('speed') or {}).get('ok'):
            return srv['url'], srv['model']
        return None

    def server_models(self, url):
        """Find the models a server offers. Saves nothing."""
        try:
            base = ai_server.ready(url)
            names = ai_server.list_models(base)
        except ai_server.ServerError as e:
            raise AIError(str(e)) from None
        if not names:
            raise AIError('The AI server has no models yet. On that computer run: ollama pull qwen2.5:7b')
        return {'url': base, 'models': names}

    def server_use(self, url, model, streamer=None):
        """Check the server and model, time a short answer, and use it only when it is fast enough."""
        model = str(model or '').strip()
        if not model:
            raise AIError('Choose a model first (click Find models).')
        try:
            base = ai_server.normalize(url)
        except ai_server.ServerError as e:
            raise AIError(str(e)) from None
        return self._run('server', 'server', lambda: self._server_test(base, model, streamer or ai_server.stream_chat))

    def _server_test(self, base, model, streamer):
        try:
            ai_server.check_private(base)
            ai_server.reach(base)
            if model not in ai_server.list_models(base):
                raise AIError(f'The AI server does not have “{model}”. Click Find models and choose one it has.')
            tps, first, _ = ai_server.speed(base, model, self._stop, streamer)
        except ai_server.ServerError as e:
            raise AIError(str(e)) from None
        ok = tps >= SPEED_OK
        result = {'tps': round(tps, 1), 'first_s': round(first, 1), 'ok': ok, 'at': datetime.datetime.now().isoformat(timespec='seconds')}
        self._set(server={'url': base, 'model': model, 'on': ok, 'speed': result})
        self.job.update(result=result)
        self.log(f'ai server: {base} {model} {result}')

    def server_off(self):
        """Stop using the server; the address and model are kept so it can be turned on again with one test."""
        def off(a):
            if a.get('server'):
                a['server']['on'] = False
        self._put(off)

    # -- jobs (one at a time)
    def _run(self, kind, item_id, fn):
        if not self.lock.acquire(blocking=False):
            raise AIError('Please wait: ' + {'download': 'a download', 'check': 'a check', 'move': 'a move', 'speed': 'the speed test', 'server': 'the AI server test'}.get(self.job.get('kind'), 'another task') + ' is running.')
        return self._start(kind, item_id, fn)

    def _start(self, kind, item_id, fn):
        """Start a job; the caller already holds self.lock, which the job releases when it ends."""
        self._stop.clear()
        self.job = {'state': 'running', 'kind': kind, 'id': item_id, 'done': 0, 'total': 0, 'error': None}
        def go():
            try:
                fn()
                self.job.update(state='done')
            except AIError as e:
                self.job.update(state='stopped' if str(e) == 'Stopped.' else 'error', error=None if str(e) == 'Stopped.' else str(e))
            except Exception as e:   # noqa: BLE001 - shown to the owner as a plain message
                self.job.update(state='error', error=str(e)[:200]); self.log(f'ai {kind}: {e!r}')
            finally:
                self.lock.release()
        t = threading.Thread(target=go, daemon=True); t.start()
        return t

    def cancel(self):
        self._stop.set()

    def _need_folder(self):
        folder = self.folder()
        if not folder:
            raise AIError('Choose the AI folder first.')
        if not Path(folder).is_dir():
            raise AIError(f'The AI folder {folder} cannot be found (is the drive connected?). Connect it, or choose the folder again. Nothing will be downloaded again by itself.')
        return Path(folder)

    # -- rule 1/2/3: choosing, adopting, moving
    def choose_folder(self, path, mode='new'):
        """mode 'new' (create/use as the AI folder), 'existing' (adopt models already there), 'move' (bring current models)."""
        # H7: the folder never changes under a running download, check or move. The job lock is taken first and
        # handed straight to the check or move this choice starts, so no other job can start in between.
        if not self.lock.acquire(blocking=False):
            raise AIError('Wait for the current AI task to finish, or stop it first.')
        try:
            p = Path(str(path or '').strip())
            if not str(p) or not p.is_absolute():
                raise AIError('Choose a full folder path.')
            old = self.folder()
            if mode == 'move':
                if not old or not Path(old).is_dir():
                    raise AIError('There is no current AI folder to move from.')
                if p.resolve() == Path(old).resolve():
                    raise AIError('That is already the AI folder.')
                p.mkdir(parents=True, exist_ok=True)
                return self._start('move', None, lambda: self._move(Path(old), p))
            p.mkdir(parents=True, exist_ok=True)
            self._set(folder=str(p))
            if mode == 'existing' or any(p.glob('*.gguf')) or (p / MANIFEST).exists():
                return self._start('check', None, lambda: self._adopt(p))
            if not (p / MANIFEST).exists():
                write_manifest(p, {'files': {}})
        except BaseException:
            self.lock.release()
            raise
        self.lock.release()
        return None

    def _adopt(self, folder):
        """Verify files already in the folder (by size, then SHA-256). Matching files are used as they are."""
        man = read_manifest(folder)
        man['files'] = {}   # adopt only files that verify now; stale manifest entries must not stay Ready
        files = {f.name: f for f in folder.iterdir() if f.is_file()}
        todo = []
        for x in items():
            cand = files.get(x['file'])
            if not cand:      # a renamed copy: same size
                cand = next((f for f in files.values() if f.stat().st_size == x['size'] and not f.name.endswith('.part')), None)
            if cand and cand.stat().st_size == x['size']:
                todo.append((x, cand))
        self.job.update(total=sum(x['size'] for x, _ in todo))
        base = 0
        for x, f in todo:          # always re-check: a copied folder can be damaged even when names and dates look right
            digest = _sha256(f, lambda d, b=base: self.job.update(done=b + d), self._stop)
            if digest == x['sha256']:
                man['files'][x['id']] = {'path': f.name, 'size': x['size'], 'sha256': digest, 'mtime': int(f.stat().st_mtime),
                                         'verified': datetime.datetime.now().isoformat(timespec='seconds')}
                if x['kind'] == 'engine':
                    self._unpack_engine(folder, f, x)
            base += x['size']
        write_manifest(folder, man)

    def _move(self, old, new):
        man = read_manifest(old)
        entries = [(k, e) for k, e in man['files'].items() if (old / e['path']).is_file()]
        need = sum(e['size'] for _, e in entries)
        if shutil.disk_usage(new).free < need + 256 * 1024 ** 2:
            raise AIError('Not enough free space in the new folder.')
        self.job.update(total=need * 2)
        done = 0
        moved = {}
        for k, e in entries:
            src, dst = old / Path(str(e.get('path') or '')).name, new / Path(str(e.get('path') or '')).name
            with open(src, 'rb') as a, open(str(dst) + '.copy', 'wb') as b:
                while True:
                    if self._stop.is_set():
                        b.close(); os.remove(str(dst) + '.copy'); raise AIError('Stopped.')
                    chunk = a.read(CHUNK)
                    if not chunk:
                        break
                    b.write(chunk); done += len(chunk); self.job['done'] = done
            copy_path = Path(str(dst) + '.copy')
            try:
                digest = _sha256(str(copy_path), lambda d, b0=done: self.job.update(done=b0 + d), self._stop)
                if digest != e['sha256']:
                    raise AIError(f'The copy of {e["path"]} did not match. The original was kept.')
            except Exception:
                copy_path.unlink(missing_ok=True)
                raise
            os.replace(str(copy_path), dst)
            done += e['size']
            moved[k] = {**e, 'mtime': int(dst.stat().st_mtime)}
        if (old / 'engine').is_dir():
            shutil.copytree(old / 'engine', new / 'engine', dirs_exist_ok=True)
        new_man = read_manifest(new); new_man['files'].update(moved); write_manifest(new, new_man)
        self._set(folder=str(new))
        shutil.rmtree(old / 'engine', ignore_errors=True)   # the unpacked engine moved too; nothing is left behind
        for k, e in entries:      # only after every copy is verified and the new folder is saved
            try:
                os.remove(old / e['path'])
            except OSError:
                pass
        rest = read_manifest(old); [rest['files'].pop(k, None) for k, _ in entries]
        if rest['files']:
            write_manifest(old, rest)
        else:
            try:
                (old / MANIFEST).unlink()
            except OSError:
                pass

    # -- rule 4: download with resume (only when the owner clicks)
    def download(self, item_id):
        x = item(item_id)
        folder = self._need_folder()
        st = next(r for r in self.status()['items'] if r['id'] == item_id)
        if st['state'] == 'ready':
            raise AIError(f'{x["name"]} is already in the AI folder. It is not downloaded again.')
        if st['state'] == 'unchecked':
            return self._run('check', item_id, lambda: self._adopt(folder))
        e = dict(catalog()['engine'], kind='engine')
        est = next(r for r in self.status()['items'] if r['id'] == e['id'])['state']
        if x['kind'] == 'model' and est in ('missing', 'partial'):
            def both():          # a model is no use without the engine (found when the owner downloaded only the model)
                self.job.update(id=e['id']); self._download(folder, e)
                self.job.update(id=x['id'], done=0); self._download(folder, x)
            return self._run('download', item_id, both)
        return self._run('download', item_id, lambda: self._download(folder, x))

    def _download(self, folder, x):
        dst = folder / x['file']; part = Path(str(dst) + '.part')
        have = part.stat().st_size if part.is_file() else 0
        if have > x['size']:
            raise AIError('The partial download is larger than expected. Delete it from the AI folder and try again.')
        if shutil.disk_usage(folder).free < (x['size'] - have) + 256 * 1024 ** 2:
            raise AIError(f'Not enough free space: {x["name"]} needs {round((x["size"] - have) / GB, 1)} GB more.')
        self.job.update(total=x['size'], done=have)
        h = hashlib.sha256()
        if have:
            with open(part, 'rb') as f:          # continue the fingerprint over what is already on disk
                for b in iter(lambda: f.read(CHUNK), b''):
                    h.update(b)
        if have < x['size']:   # a part that is already complete (stopped just before the check) is only verified
            req = urllib.request.Request(x['url'], headers={'User-Agent': 'KharchaBook-Lite', **({'Range': f'bytes={have}-'} if have else {})})
            with urllib.request.urlopen(req, timeout=60) as r:
                mode = 'ab'
                if have and r.status != 206:
                    # The server ignored the resume and is sending the whole file from the start:
                    # replace the part instead of staying stuck on one it will never continue.
                    have = 0; h = hashlib.sha256(); mode = 'wb'
                with open(part, mode) as f:
                    while True:
                        if self._stop.is_set():
                            raise AIError('Stopped.')
                        b = r.read(CHUNK)
                        if not b:
                            break
                        if have + len(b) > x['size']:
                            raise AIError('The download was larger than expected and was stopped.')
                        f.write(b); h.update(b); have += len(b); self.job['done'] = have
        if have != x['size']:
            raise AIError('The download stopped early. Click Resume to continue from where it stopped.')
        if h.hexdigest() != x['sha256']:
            bad = part.with_suffix('.part.bad'); os.replace(part, bad)
            raise AIError(f'The downloaded file did not match the published fingerprint. It was set aside as {bad.name}; nothing was used.')
        os.replace(part, dst)
        man = read_manifest(folder)
        man['files'][x['id']] = {'path': dst.name, 'size': x['size'], 'sha256': x['sha256'], 'mtime': int(dst.stat().st_mtime),
                                 'verified': datetime.datetime.now().isoformat(timespec='seconds')}
        write_manifest(folder, man)
        if x['kind'] == 'engine':
            self._unpack_engine(folder, dst, x)

    def _unpack_engine(self, folder, z, x):
        target = folder / 'engine' / x['id']
        if (target / 'llama-server.exe').is_file():
            return
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if n.endswith('/') or '..' in Path(n).parts or Path(n).is_absolute():
                    continue
                out = target / Path(n).name
                with zf.open(n) as a, open(out, 'wb') as b:
                    shutil.copyfileobj(a, b)

    # -- rule 6: only the owner deletes
    def delete(self, item_id):
        x = item(item_id)
        folder = self._need_folder()
        # Take the same lock a download/check/move holds: looking at locked() and then
        # deleting would race with a job that starts in between (H7 for delete).
        if not self.lock.acquire(blocking=False):
            raise AIError('Please wait for the current task to finish, or stop it first.')
        try:
            man = read_manifest(folder)
            e = man['files'].pop(x['id'], None)
            removed = []
            for name in {x['file'], (e or {}).get('path')} - {None}:
                safe = Path(str(name)).name
                for f in (folder / safe, folder / (safe + '.part')):
                    if f.is_file():
                        f.unlink(); removed.append(f.name)
            if x['kind'] == 'engine' and (folder / 'engine' / x['id']).is_dir():
                shutil.rmtree(folder / 'engine' / x['id'], ignore_errors=True)
            write_manifest(folder, man)
            if (self._get() or {}).get('active') == item_id:
                self._set(active=None)
            return removed
        finally:
            self.lock.release()

    # -- engine + speed test
    def engine_path(self):
        folder = self.folder()
        x = catalog()['engine']
        exe = Path(folder or '.') / 'engine' / x['id'] / 'llama-server.exe'
        return exe if folder and exe.is_file() else None

    def model_path(self, item_id):
        folder = self.folder()
        if not folder or not Path(folder).is_dir():
            return None
        x = item(item_id)
        e = read_manifest(folder)['files'].get(x['id'])
        if e and e.get('sha256') == x['sha256']:
            p = Path(folder) / Path(str(e.get('path') or '')).name
            return p if p.is_file() and p.stat().st_size == x['size'] else None
        return None

    def speed_test(self, item_id, runner=None):
        if not self.model_path(item_id):
            raise AIError('Download (or check) this model first.')
        if not self.engine_path() and runner is None:
            raise AIError('Download the AI engine first.')
        return self._run('speed', item_id, lambda: self._speed(item_id, runner or run_engine))

    def _speed(self, item_id, runner):
        tps, sample = runner(self.engine_path(), self.model_path(item_id), self._stop)
        ok = tps >= SPEED_OK
        smaller = None
        if not ok:
            ids = [m['id'] for m in catalog()['models']]
            i = ids.index(item_id)
            smaller = ids[i - 1] if i > 0 else 'basic'
        result = {'model': item_id, 'tps': round(tps, 1), 'ok': ok, 'suggest': smaller, 'at': datetime.datetime.now().isoformat(timespec='seconds')}
        self._set(speed=result, **({'active': item_id} if ok else {}))
        self.job.update(result=result)


def run_engine(exe, model, stop, prompt='Write one short sentence about keeping expense receipts.', tokens=48):
    """Start llama-server on a free local port, time one short answer, stop it. Returns (tokens/sec, text)."""
    import socket
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    flags = 0x08000000 if os.name == 'nt' else 0            # CREATE_NO_WINDOW
    p = subprocess.Popen([str(exe), '-m', str(model), '--host', '127.0.0.1', '--port', str(port), '-c', '2048', '--no-webui'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    bind_to_app(p)
    try:
        base = f'http://127.0.0.1:{port}'
        for _ in range(240):                                   # loading a model can take a while on a slow disk
            if stop.is_set():
                raise AIError('Stopped.')
            if p.poll() is not None:
                raise AIError('The AI engine could not start on this PC.')
            try:
                with urllib.request.urlopen(base + '/health', timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(0.5)
        else:
            raise AIError('The AI engine took too long to start.')
        body = json.dumps({'prompt': prompt, 'n_predict': tokens, 'temperature': 0.2}).encode()
        req = urllib.request.Request(base + '/completion', data=body, headers={'Content-Type': 'application/json'})
        done_req = threading.Event()
        def _watch_stop():
            while not done_req.wait(0.2):
                if stop.is_set():
                    try:
                        p.terminate()
                    except Exception:
                        pass
                    return
        watcher = threading.Thread(target=_watch_stop, daemon=True); watcher.start()
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read())
        except Exception:
            if stop.is_set():
                raise AIError('Stopped.')
            raise
        finally:
            done_req.set()
        t = d.get('timings') or {}
        return float(t.get('predicted_per_second') or 0), str(d.get('content') or '')
    finally:
        p.terminate()
        try:
            p.wait(10)
        except Exception:
            p.kill()
