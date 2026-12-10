"""Privacy lock and demo mode (owner request 2026-12-08).

The owner gives demos of the app and wants the real books and amounts kept off screen.
- A PIN locks this computer's window. While locked, the desktop server answers 423 to
  everything except the lock screen, so a refresh or a second window shows nothing.
  Phones signed in through Phone Access and the paired sync keep working.
- Demo mode locks the real window and opens a separate copy of the app on a disposable
  sample book (its own folder, database and port). The real database is never opened there.
- A forgotten PIN is reset with Windows Hello or with the recovery code shown once when the
  PIN is created. Nothing leaves the computer.

- Hide amounts (owner request 2026-12-08, "app kholte hi hide"): the app stays usable but every
  amount on screen shows as dots; the PIN shows them again. With "Hide amounts when KharchaBook
  opens" on, each start begins hidden. While hidden the server refuses file exports, prints and
  backup downloads, so the figures can't leave through a PDF or Excel file.

What this does NOT do: encrypt the database. Someone who opens the data folder with other
software can still read it. The settings page says so.

The PIN and the recovery code are stored only as salted scrypt hashes in settings.json.
"""
import hashlib, hmac, secrets, subprocess, threading, time, os

PIN_MIN, PIN_MAX = 4, 12
RECOVERY_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'   # no 0/O, 1/I
FREE_TRIES = 5
MAX_WAIT = 15 * 60
RESET_SECONDS = 300


class Invalid(ValueError):
    pass


def _hash(secret, salt):
    return hashlib.scrypt(secret.encode('utf-8'), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32).hex()


def _record(secret):
    salt = secrets.token_hex(16)
    return {'salt': salt, 'hash': _hash(secret, salt)}


def _matches(secret, rec):
    if not isinstance(rec, dict) or not rec.get('salt') or not rec.get('hash'):
        return False
    try:
        return hmac.compare_digest(_hash(secret, rec['salt']), rec['hash'])
    except (ValueError, TypeError):
        return False


def clean_pin(pin):
    pin = str(pin or '').strip()
    if not pin.isdigit() or not PIN_MIN <= len(pin) <= PIN_MAX:
        raise Invalid(f'The PIN must be {PIN_MIN} to {PIN_MAX} digits.')
    if len(set(pin)) == 1 or pin in '0123456789012' or pin in '9876543210':
        raise Invalid('Choose a PIN that is harder to guess (not 1111 or 1234).')
    return pin


def new_recovery_code():
    raw = ''.join(secrets.choice(RECOVERY_ALPHABET) for _ in range(16))
    return '-'.join(raw[i:i + 4] for i in range(0, 16, 4))


def _code_key(code):
    """The code as stored: upper case, without dashes or spaces."""
    return ''.join(ch for ch in str(code or '').upper() if ch.isalnum())


class Privacy:
    """State lives in settings.json under 'privacy': {pin, recovery, locked, fails, wait_until}."""

    def __init__(self, load_settings, update_settings, log=lambda m: None, clock=time.time):
        self.load, self.update, self.log, self.clock = load_settings, update_settings, log, clock
        self.lock_ = threading.Lock()
        self.reset_tokens = {}          # one-time tokens after Windows Hello / recovery: token -> expiry
        self._cache = None              # only this class writes settings['privacy'], so a copy in memory stays true
        self._hidden = None             # amounts hidden in this run; None = not decided yet (follows hide_on_open)

    # ------------------------------------------------------------------ state
    def _cfg(self):
        if self._cache is None:
            p = self.load().get('privacy')
            self._cache = dict(p) if isinstance(p, dict) else {}
        return self._cache

    def _save(self, fn):
        def apply(s):
            if not isinstance(s.get('privacy'), dict):
                s['privacy'] = {}
            fn(s['privacy'])
        saved = self.update(apply)
        p = (saved or {}).get('privacy') if isinstance(saved, dict) else None
        self._cache = dict(p) if isinstance(p, dict) else None

    def pin_set(self):
        return bool((self._cfg().get('pin') or {}).get('hash'))

    def locked(self):
        p = self._cfg()
        return bool(p.get('locked')) and bool((p.get('pin') or {}).get('hash'))

    def wait_seconds(self):
        return max(0, int(round(float(self._cfg().get('wait_until') or 0) - self.clock())))

    def status(self):
        p = self._cfg()
        return {'pin_set': self.pin_set(), 'locked': self.locked(), 'wait': self.wait_seconds(),
                'demo': p.get('demo_started') if self.locked() else None, 'set_at': p.get('set_at'),
                'amounts_hidden': self.amounts_hidden(), 'hide_on_open': self.hide_on_open()}

    # ------------------------------------------------------------------ hide amounts
    def hide_on_open(self):
        return bool(self._cfg().get('hide_on_open')) and self.pin_set()

    def amounts_hidden(self):
        if not self.pin_set():
            return False
        if self._hidden is None:
            self._hidden = self.hide_on_open()
        return self._hidden

    def hide_amounts(self):
        if not self.pin_set():
            raise Invalid('Set a PIN first (Settings › Privacy & Demo).')
        self._hidden = True
        self.log('privacy: amounts hidden')

    def show_amounts(self, pin):
        with self.lock_:
            if not self.pin_set():
                return True
            if not self._check(pin):
                return False
            self._hidden = False
        self.log('privacy: amounts shown')
        return True

    def set_hide_on_open(self, on):
        """Changing it needs the amounts on screen (shown with the PIN), so a visitor can't switch it off."""
        if not self.pin_set():
            raise Invalid('Set a PIN first (Settings › Privacy & Demo).')
        if self.amounts_hidden() or self.locked():
            raise Invalid('Show the amounts with your PIN first.')
        self._save(lambda p: p.update(hide_on_open=bool(on)))
        self.log('privacy: hide amounts when the app opens ' + ('on' if on else 'off'))

    # ------------------------------------------------------------------ PIN
    def set_pin(self, pin, current=None, reset_token=None):
        """First PIN, or a change (needs the current PIN or a fresh reset token). Returns a new recovery code."""
        pin = clean_pin(pin)
        with self.lock_:
            if self.pin_set():
                if reset_token is not None:
                    if not self._take_reset(reset_token):
                        raise Invalid('The reset has expired. Start again from “Forgot PIN”.')
                elif not str(current or '').strip():
                    raise Invalid('Enter the current PIN.')
                elif not self._check(current):
                    raise Invalid('The current PIN is not right.')
            code = new_recovery_code()
            now = time.strftime('%Y-%m-%d %H:%M')

            def apply(p):
                p.update(pin=_record(pin), recovery=_record(_code_key(code)), set_at=now, fails=0, wait_until=0, locked=False)
                p.pop('demo_started', None)
            self._save(apply)
        self.log('privacy: PIN set')
        return code

    def remove_pin(self, pin):
        with self.lock_:
            if not self.pin_set():
                return
            if not self._check(pin):
                raise Invalid('The PIN is not right.')
            self.update(lambda s: s.pop('privacy', None))
            self._cache = None
            self._hidden = False
        self.log('privacy: PIN removed')

    def _check(self, pin):
        """Compare under the back-off rules. Caller holds self.lock_. True/False; raises Invalid while waiting."""
        wait = self.wait_seconds()
        if wait:
            raise Invalid(f'Too many wrong tries. Try again in {wait} seconds.')
        ok = _matches(str(pin or '').strip(), self._cfg().get('pin'))
        if ok:
            self._save(lambda p: p.update(fails=0, wait_until=0))
            return True
        fails = int(self._cfg().get('fails') or 0) + 1
        wait = 0 if fails < FREE_TRIES else min(MAX_WAIT, 30 * 2 ** (fails - FREE_TRIES))
        self._save(lambda p: p.update(fails=fails, wait_until=self.clock() + wait if wait else 0))
        self.log(f'privacy: wrong PIN ({fails})')
        return False

    def verify(self, pin):
        with self.lock_:
            if not self.pin_set():
                raise Invalid('Set a PIN first.')
            return self._check(pin)

    # ------------------------------------------------------------------ lock
    def lock(self, demo=False):
        if not self.pin_set():
            raise Invalid('Set a PIN first (Settings › Privacy & Demo).')
        stamp = time.strftime('%Y-%m-%d %H:%M')
        self._save(lambda p: (p.update(locked=True), p.update(demo_started=stamp) if demo else p.pop('demo_started', None)))
        self.log('privacy: locked' + (' for a demo' if demo else ''))

    def unlock(self, pin):
        with self.lock_:
            if not self.pin_set():
                return True
            if not self._check(pin):
                return False
            self._save(lambda p: (p.update(locked=False), p.pop('demo_started', None)))
            self._hidden = False
        self.log('privacy: unlocked')
        return True

    # ------------------------------------------------------------------ forgot PIN
    def _new_reset(self):
        now = self.clock()
        self.reset_tokens = {t: e for t, e in self.reset_tokens.items() if e > now}
        tok = secrets.token_urlsafe(18)
        self.reset_tokens[tok] = now + RESET_SECONDS
        return tok

    def _take_reset(self, tok):
        exp = self.reset_tokens.pop(str(tok or ''), 0)
        return exp > self.clock()

    def recover_with_code(self, code):
        """A right recovery code unlocks and returns a reset token for choosing a new PIN."""
        with self.lock_:
            wait = self.wait_seconds()
            if wait:
                raise Invalid(f'Too many wrong tries. Try again in {wait} seconds.')
            if not _matches(_code_key(code), self._cfg().get('recovery')):
                fails = int(self._cfg().get('fails') or 0) + 1
                wait = 0 if fails < FREE_TRIES else min(MAX_WAIT, 30 * 2 ** (fails - FREE_TRIES))
                self._save(lambda p: p.update(fails=fails, wait_until=self.clock() + wait if wait else 0))
                self.log('privacy: wrong recovery code')
                raise Invalid('That recovery code is not right.')
            self._save(lambda p: (p.update(locked=False, fails=0, wait_until=0), p.pop('demo_started', None)))
            self._hidden = False
            self.log('privacy: unlocked with the recovery code')
            return self._new_reset()

    def recover_with_hello(self, verify=None):
        """Windows Hello (the PC's own PIN, fingerprint or face). Returns a reset token."""
        ok, why = (verify or hello_verify)('Unlock Diwan-e-Hisaab and choose a new PIN')
        if not ok:
            raise Invalid(why or 'Windows did not confirm it was you.')
        with self.lock_:
            self._save(lambda p: (p.update(locked=False, fails=0, wait_until=0), p.pop('demo_started', None)))
            self._hidden = False
        self.log('privacy: unlocked with Windows Hello')
        return self._new_reset()


# ---------------------------------------------------------------------- Windows Hello
_PS_PRELUDE = r'''
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Security.Credentials.UI.UserConsentVerifier,Windows.Security.Credentials.UI,ContentType=WindowsRuntime]
$asTask=[System.WindowsRuntimeSystemExtensions].GetMethods()|Where-Object{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'}|Select-Object -First 1
function Wait-Op($op,$type){$t=$asTask.MakeGenericMethod($type).Invoke($null,@($op));$null=$t.Wait(120000);$t.Result}
'''
_PS_AVAILABLE = _PS_PRELUDE + r'''
Wait-Op ([Windows.Security.Credentials.UI.UserConsentVerifier]::CheckAvailabilityAsync()) ([Windows.Security.Credentials.UI.UserConsentVerifierAvailability])
'''
_PS_VERIFY = _PS_PRELUDE + r'''
Wait-Op ([Windows.Security.Credentials.UI.UserConsentVerifier]::RequestVerificationAsync($env:KB_HELLO_MSG)) ([Windows.Security.Credentials.UI.UserConsentVerificationResult])
'''


def _powershell(script, env_extra=None, timeout=130):
    if os.name != 'nt':
        return None
    env = {**os.environ, **(env_extra or {})}
    try:
        r = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', script],
                           capture_output=True, text=True, timeout=timeout, env=env, creationflags=0x08000000)
    except (OSError, subprocess.SubprocessError):
        return None
    return (r.stdout or '').strip().splitlines()[-1:] or ['']


_HELLO = {'checked': 0, 'available': None}


def hello_available():
    """Cached for 10 minutes: the check starts PowerShell (about a second)."""
    if os.environ.get('KHARCHABOOK_HOME') and os.environ.get('KB_TEST_HELLO') in ('yes', 'no'):
        return os.environ['KB_TEST_HELLO'] == 'yes'
    if time.time() - _HELLO['checked'] < 600 and _HELLO['available'] is not None:
        return _HELLO['available']
    out = _powershell(_PS_AVAILABLE, timeout=20)
    _HELLO.update(checked=time.time(), available=bool(out) and out[0] == 'Available')
    return _HELLO['available']


def hello_verify(message):
    if os.environ.get('KHARCHABOOK_HOME') and os.environ.get('KB_TEST_HELLO') in ('yes', 'no'):
        return (True, None) if os.environ['KB_TEST_HELLO'] == 'yes' else (False, 'Windows Hello is not set up on this PC.')
    if not hello_available():
        return False, 'Windows Hello is not set up on this PC. Use the recovery code.'
    out = _powershell(_PS_VERIFY, {'KB_HELLO_MSG': message})
    result = out[0] if out else ''
    if result == 'Verified':
        return True, None
    return False, {'Canceled': 'Windows Hello was cancelled.', 'RetriesExhausted': 'Too many tries in Windows Hello.',
                   'DeviceBusy': 'Windows Hello is busy. Try again.', 'NotConfiguredForUser': 'Windows Hello is not set up for this user.',
                   'DisabledByPolicy': 'Windows Hello is turned off on this PC.'}.get(result, 'Windows did not confirm it was you.')
