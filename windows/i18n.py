"""2.9.2: Roman Urdu for the PDFs the computer makes (statements, bill book, project report, schedules...).

The same dictionary as the screens (static/i18n_ur.json) and the same rules as static/i18n.js:
exact text first, then the text with its numbers, amounts, dates and quoted names taken out, then label
marks and sentence by sentence. Text that is not in the dictionary (the owner's descriptions, names,
categories) is never changed.

While a request runs with the language set to Roman Urdu (set_language), ReportLab's Paragraph and the
canvas drawString calls pass their text through tr(), so every PDF module is covered without each one
having to remember a call.
"""
import json, re, threading
from pathlib import Path

_DICT_PATH = Path(__file__).resolve().parent / 'static' / 'i18n_ur.json'
_D = None
_LOCK = threading.Lock()
_STATE = threading.local()
_MISSING = set()   # English text a PDF asked for that has no Roman Urdu yet (tests fail on any)

VALUE = re.compile('|'.join([
    r'[“"][^”"]{1,80}[”"]', r'(?:-?Rs\.?\s?|PKR\s?)-?\d[\d,]*(?:\.\d+)?', r'\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?',
    r'\d{1,2}/\d{1,2}/\d{2,4}', r'\d{1,2}:\d{2}(?:\s?[AaPp][Mm])?', r'\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*(?: \d{4})?',
    r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}', r'\d+(?:[.,]\d+)*%?']))
WEEKDAY = {'Monday': 'Peer', 'Tuesday': 'Mangal', 'Wednesday': 'Budh', 'Thursday': 'Jumeraat', 'Friday': 'Jumma', 'Saturday': 'Hafta', 'Sunday': 'Itwaar'}
_WD = re.compile(r'\b(' + '|'.join(WEEKDAY) + r')\b')
_QUOTED = re.compile(r'^([“"])(.*)([”"])$')
_NAMES_ONLY = re.compile(r'^([“"][^”"]*[”"][,.\s]*)+$')


def _dict():
    global _D
    if _D is None:
        with _LOCK:
            if _D is None:
                try:
                    _D = json.loads(_DICT_PATH.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    _D = {}
    return _D


def use_dictionary(path):
    """The installed app keeps static/ next to the program (PyInstaller): app.py says where."""
    global _DICT_PATH, _D
    _DICT_PATH, _D = Path(path), None


def set_language(lang):
    """For this thread (one request): 'ur' turns Roman Urdu on for PDFs, anything else is English."""
    _STATE.lang = 'ur' if lang == 'ur' else 'en'


def language():
    return getattr(_STATE, 'lang', 'en')


def _lookup(core, D):
    if core in D:
        return D[core]
    vals = []
    def take(m):
        vals.append(m.group(0)); return '{%d}' % (len(vals) - 1)
    def day(m):
        vals.append(WEEKDAY[m.group(1)]); return '{%d}' % (len(vals) - 1)
    key = _WD.sub(day, VALUE.sub(take, core))
    if vals and key in D:
        def inner(v):
            m = _QUOTED.match(v)
            return m.group(1) + D[m.group(2)] + m.group(3) if m and m.group(2) in D else v
        return re.sub(r'\{(\d+)\}', lambda m: inner(vals[int(m.group(1))]) if int(m.group(1)) < len(vals) else '', D[key])
    return None


def _piece(core, D):
    out = _lookup(core, D)
    if out is None and re.search('[A-Z]{2}', core) and core == core.upper():
        # "STATEMENT PERIOD": reports print some labels in capitals; look up the words, print the answer in capitals
        for form in (core.capitalize(), core.title(), core.lower()):
            t = _lookup(form, D)
            if t is not None:
                out = t.upper(); break
    if out is None:
        m = re.match(r'^(.*?[A-Za-z].*?)\s*([:…›»]|\.\.\.|\s\*)$', core)
        if m:
            t = _lookup(m.group(1), D)
            if t is not None:
                out = t + m.group(2)
    if out is None:
        parts = re.split(r'(?<=[.!?:])\s+', core)
        if len(parts) > 1:
            t = [p if _NAMES_ONLY.match(p) else _lookup(p, D) for p in parts]
            if all(x is not None for x in t):
                out = ' '.join(t)
    return out


def tr(s, lang=None):
    """Roman Urdu for one piece of English screen or report text; anything unknown is returned unchanged."""
    if (lang or language()) != 'ur' or not isinstance(s, str) or not re.search('[A-Za-z]{2}', s):
        return s
    D = _dict()
    lead, trail = s[:len(s) - len(s.lstrip())], s[len(s.rstrip()):]
    core = ' '.join(s.split())
    out = _piece(core, D)
    if out is None and ' · ' in core:
        parts = core.split(' · ')
        t = [_piece(p, D) if re.search('[A-Za-z]{2}', p) else p for p in parts]
        if any(x is not None for x in t):
            out = ' · '.join(x if x is not None else p for x, p in zip(t, parts))
    if out is None:
        if not (core in _DONE() or core.upper() in _DONE_UP()):
            _MISSING.add(core)
        return s
    return lead + out + trail


_DONE_CACHE = {}
def _DONE():
    D = _dict()
    if _DONE_CACHE.get('id') is not D:
        _DONE_CACHE.update(id=D, v=set(D.values()), up={x.upper() for x in D.values()})
    return _DONE_CACHE['v']
def _DONE_UP():
    _DONE(); return _DONE_CACHE['up']


def missing():
    return sorted(_MISSING)


def clear_missing():
    _MISSING.clear()


def tr_markup(s, lang=None):
    """ReportLab paragraph markup: translate the text between the tags, keep the tags."""
    if (lang or language()) != 'ur' or not isinstance(s, str):
        return s
    if '<' not in s:
        return tr(s, lang)
    return ''.join(p if p.startswith('<') else tr(p, lang) for p in re.split(r'(<[^>]+>)', s))


_PATCHED = False


def install_pdf_hooks():
    """Route ReportLab's text through tr() while Roman Urdu is on for the request. Safe to call twice."""
    global _PATCHED
    if _PATCHED:
        return
    try:
        from reportlab.platypus import paragraph as _para
        from reportlab.pdfgen import canvas as _canvas
    except Exception:
        return
    orig_init = _para.Paragraph.__init__
    def para_init(self, text, *a, **k):
        if language() == 'ur':
            text = tr_markup(text)
        return orig_init(self, text, *a, **k)
    _para.Paragraph.__init__ = para_init
    for name in ('drawString', 'drawRightString', 'drawCentredString'):
        orig = getattr(_canvas.Canvas, name)
        def draw(self, x, y, text, *a, _orig=orig, **k):
            if language() == 'ur':
                text = tr(text)
            return _orig(self, x, y, text, *a, **k)
        setattr(_canvas.Canvas, name, draw)
    _PATCHED = True
