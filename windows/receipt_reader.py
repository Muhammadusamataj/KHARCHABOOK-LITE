"""Smart entry help: read a receipt photo with the OCR engine built into Windows.

Nothing here saves or changes data. The result is a list of *suggestions* (amount, date,
shop name, bill number) that the owner must apply in the expense form. No AI model, no
download and no network: Windows.Media.Ocr runs on this PC.
"""
import base64, datetime, json, os, re, subprocess, tempfile, threading, uuid, warnings
from pathlib import Path

# PowerShell 5.1 + WinRT. Reads the image path from KB_OCR_PATH (never from the command line,
# so no user text is ever spliced into the script) and prints one JSON object.
_PS = r'''
$ErrorActionPreference = 'Stop'
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
  function Await($op, [Type]$type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
  $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
  $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
  $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
  if ($null -eq $engine) { @{ ok = $false; reason = 'no_ocr' } | ConvertTo-Json -Compress; exit 0 }
  $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:KB_OCR_PATH)) ([Windows.Storage.StorageFile])
  $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
  $words = @()
  foreach ($line in $result.Lines) { foreach ($w in $line.Words) {
    $r = $w.BoundingRect
    $words += @{ t = $w.Text; x = [double]$r.X; y = [double]$r.Y; w = [double]$r.Width; h = [double]$r.Height }
  } }
  $stream.Dispose()
  @{ ok = $true; lang = $engine.RecognizerLanguage.LanguageTag; words = $words } | ConvertTo-Json -Compress -Depth 4
} catch { @{ ok = $false; reason = 'error'; message = $_.Exception.Message } | ConvertTo-Json -Compress }
'''
_ENCODED = base64.b64encode(_PS.encode('utf-16-le')).decode()
_LOCK = threading.Lock()          # one OCR at a time; a second request waits instead of piling up
IMAGE_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp', '.bmp')
MAX_SIDE = 9000                   # Windows OCR limit is 10000 px per side
MIN_SIDE = 1400                   # small photos are enlarged first: small digits are misread
MAX_PIXELS = 60_000_000           # same limit as attachments
TOO_LARGE = 'This picture is too large to read (more than 60 megapixels). Use a smaller photo of the receipt.'


class ReceiptError(ValueError):
    pass


def _prepare(src, work, area=None, short_side=None):
    """Upright, grayscale, contrast-stretched copy at a size Windows OCR reads well.

    short_side shrinks the picture so its short side is that many pixels: Windows OCR misses very large
    digits (the big amount on a bank transfer screenshot) and reads them once they are smaller."""
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    # A huge image is refused, not decoded. Pillow itself only warns between 1x and 2x its limit,
    # so the warning is an error here and the size is checked again (same rule as attachments).
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            im = Image.open(src)            # reads the header only: the size is known before any decoding
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ReceiptError(TOO_LARGE)
    except Exception:
        raise ReceiptError('This picture could not be opened. Use a JPG or PNG photo of the receipt.')
    if im.width * im.height > MAX_PIXELS:
        im.close()
        raise ReceiptError(TOO_LARGE)
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:
        raise ReceiptError('This picture could not be opened. Use a JPG or PNG photo of the receipt.')
    if area is not None:
        left, top, right, bottom = area
        im = im.crop((int(left * im.width), int(top * im.height),
                      min(im.width, int(right * im.width) + 1), min(im.height, int(bottom * im.height) + 1)))
    im = ImageOps.autocontrast(im.convert('L'))
    w, h = im.size
    scale = 1.0
    if short_side:
        scale = short_side / max(1, min(w, h))
    elif min(w, h) < MIN_SIDE:
        scale = min(3.0, MIN_SIDE / max(1, min(w, h)))
    if max(w, h) * scale > MAX_SIDE:
        scale = MAX_SIDE / max(w, h)
    if abs(scale - 1.0) > 0.01:
        im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
    out = Path(work) / ('ocr-' + uuid.uuid4().hex + '.png')
    im.save(out)
    return out


def ocr_words(path, work, timeout=40, *, area=None, short_side=None):
    """Run Windows OCR on an image file. Returns {'ok', 'words': [{t,x,y,w,h}], 'reason'?}."""
    if os.name != 'nt':
        return {'ok': False, 'reason': 'no_ocr'}
    prepared = _prepare(path, work, area, short_side)
    try:
        with _LOCK:
            env = {**os.environ, 'KB_OCR_PATH': str(prepared.resolve())}
            r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-STA', '-ExecutionPolicy', 'Bypass',
                                '-EncodedCommand', _ENCODED], capture_output=True, text=True, timeout=timeout,
                               env=env, creationflags=0x08000000)
        out = (r.stdout or '').strip().splitlines()
        if not out:
            return {'ok': False, 'reason': 'error', 'message': (r.stderr or '').strip()[:300]}
        data = json.loads(out[-1], strict=False)   # OCR text can hold control characters
        if data.get('ok') and isinstance(data.get('words'), dict):   # PowerShell collapses a one-item array
            data['words'] = [data['words']]
        return data
    except subprocess.TimeoutExpired:
        return {'ok': False, 'reason': 'timeout'}
    except (ValueError, OSError) as e:
        return {'ok': False, 'reason': 'error', 'message': str(e)[:300]}
    finally:
        try:
            prepared.unlink()
        except OSError:
            pass


def rows_from_words(words):
    """Group words into visual rows (same line on the paper), left to right."""
    items = [w for w in words or [] if str(w.get('t') or '').strip()]
    items.sort(key=lambda w: (w['y'] + w['h'] / 2, w['x']))
    rows = []
    for w in items:
        cy = w['y'] + w['h'] / 2
        for row in rows:
            if abs(row['cy'] - cy) <= max(row['h'], w['h']) * 0.55:
                row['words'].append(w)
                row['cy'] = (row['cy'] * (len(row['words']) - 1) + cy) / len(row['words'])
                row['h'] = max(row['h'], w['h'])
                break
        else:
            rows.append({'cy': cy, 'h': w['h'], 'words': [w]})
    rows.sort(key=lambda r: r['cy'])
    return [' '.join(x['t'] for x in sorted(r['words'], key=lambda w: w['x'])) for r in rows]


# ---------------------------------------------------------------------------
# Extraction (pure functions; unit-tested with fixed text)
# ---------------------------------------------------------------------------
# A figure: 66500, 66,500, "66, 500" (OCR often adds a space), optional paisa. A figure cut off by the
# OCR ("66," followed by nothing usable) is rejected: no total is better than a wrong total.
# Numbers split only by a space ("Total 3 750") are separate figures: often a quantity next to the amount.
_MONEY = re.compile(r'(?<![\d/.:-])(\d{1,3}(?:,\s?\d{3})+|\d+)(?:\.(\d{1,2}))?(?![\d/:])(?![,.]\s?(?!\d))')
_JOINED = re.compile(r'(?<![\d/.:,-])(\d{1,3}(?:\s\d{3})+)(?:\.(\d{1,2}))?(?![\d/:])(?![,.]\s?(?!\d))')
_TOTAL_STRONG = re.compile(r'\b(grand\s*total|net\s*(?:total|amount|payable)|total\s*(?:amount|payable|bill)|amount\s*(?:due|payable)|balance\s*due|bill\s*amount|payable)\b', re.I)
_TOTAL_WEAK = re.compile(r'\btotal\b', re.I)
_NOT_TOTAL = re.compile(r'\b(sub\s*-?\s*total|total\s*(?:qty|quantity|items?)|discount|tax|gst|change|cash\s*tendered|paid|received)\b', re.I)
_PHONE = re.compile(r'(\+?92|0)3\d{2}[-\s]?\d{7}|\bph(?:one)?\b|\btel\b|\bmob(?:ile)?\b|\bcell\b|\bwhats\s*app\b|\bntn\b|\bstrn\b'
                    r'|(?<![\d,.])(?:\+92[\s-]?|\(?0)\d{2,4}\)?[\s-]?\d{3,4}[\s-]?\d{4}(?!\d)', re.I)   # landline: 042 35761234
_BILL = re.compile(r'(?<!total\s)\b(?:bill|invoice|inv|receipt|memo|slip|challan)\s*(?:no\.?|number|num|#)?\s*[:#.\-]?\s*([A-Z0-9][A-Z0-9\-/]{0,19})', re.I)
_MONTHS = {m: i + 1 for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}
_DATE_NUM = re.compile(r'(?<!\d)(\d{1,4})[/.\-](\d{1,2})[/.\-](\d{2,4})(?!\d)')
_DATE_TXT = re.compile(r'(?<!\d)(\d{1,2})(?:st|nd|rd|th)?[\s\-.,]*([A-Za-z]{3,9})[\s\-.,]*(\d{2,4})(?!\d)')
_DATE_TXT2 = re.compile(r'\b([A-Za-z]{3,9})[\s\-.]*(\d{1,2})(?:st|nd|rd|th)?,?[\s\-.]*(\d{2,4})(?!\d)')
# A figure tagged with the currency: "PKR 483,000", "Rs. 1,000,000.00", "Rs: 2,750/-". Bank transfer
# screenshots carry the amount this way, with no "Total" label.
_CURRENCY = re.compile(r'\b(?:pkr|rs|rupees)\b\.?\s*:?\s*', re.I)
_RETRY_MARK = re.compile(r'\b(?:pkr|rs|rupees|amount|total|transaction|transfer(?:red)?|raast|ibft|sent)\b', re.I)
_WHOLE_FIGURE = re.compile(r'\d{1,3}(?:,\s?\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?')
_TAGGED_FIGURE = re.compile(r'(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?(?=$|\s|/|[^\w,.])')
RETRY_SHORT_SIDES = (480, 320, 240)   # re-read sizes, tried in turn when no amount was found
_SHOP_SKIP = re.compile(r'\b(bill|invoice|receipt|memo|date|time|ntn|strn|gst|address|cash|customer|order|table|counter|cashier|tel|ph|mob|phone|www|http|email|thank)\b|@', re.I)


def _money_values(text, pattern=_MONEY):
    out = []
    if _PHONE.search(text):
        return out
    for m in pattern.finditer(text):
        whole = re.sub(r'[,\s]', '', m.group(1))
        if len(whole) > 9:
            continue
        try:
            v = float(whole + ('.' + m.group(2) if m.group(2) else ''))
        except ValueError:
            continue
        if v > 0:
            out.append(v)
    return out


def _label(row):
    # OCR reads the letter O as zero inside words ("T0TAL"): fix that for keyword matching only.
    return re.sub(r'(?<=[A-Za-z])0|0(?=[A-Za-z])', 'o', row)


def _amount(rows):
    # Bill / invoice numbers and dates are not amounts: they must not make the real total look like a misread.
    largest = max((v for r in rows if not _DATE_NUM.search(r) and not _BILL.search(_label(r)) for v in _money_values(r)), default=0)
    spaced = sum(1 for r in rows if _money_values(r, _JOINED)) >= 2
    for pattern in (_TOTAL_STRONG, _TOTAL_WEAK):
        best, sure = None, pattern is _TOTAL_STRONG
        for i, row in enumerate(rows):
            label = _label(row)
            if not pattern.search(label) or (pattern is _TOTAL_WEAK and _NOT_TOTAL.search(label)):
                continue
            src, vals = row, _money_values(row)
            if not vals and i + 1 < len(rows):              # label on one line, figure on the next
                src, vals = rows[i + 1], _money_values(rows[i + 1])
            if vals:
                candidate = max(vals)
                joined = _money_values(src, _JOINED)
                # A total far below the other figures on the receipt is a misread,
                # unless its joined reading ("18 500" -> 18,500) is plausible: skip only then,
                # so a bad total cannot erase an earlier good one.
                if largest and candidate < largest * 0.5 and not any(v >= largest * 0.5 for v in joined):
                    continue
                best, sure = candidate, pattern is _TOTAL_STRONG   # the last strong total wins (grand total below subtotal)
                if joined:
                    # "3 750" is a quantity and an amount, or "3,750" with the comma lost: the reading is never sure.
                    # It is one figure when other rows also write figures that way, or when the split reading is a
                    # misread next to the other figures and the joined one fits them.
                    sure = False
                    if spaced or (best < largest * 0.5 <= max(joined)):
                        best = max(joined)
        # A total far below the other figures on the same receipt is a misread, not a total.
        if best and best >= largest * 0.5:
            return {'value': round(best), 'sure': sure}
    return _currency_amount(rows)


def _currency_amount(rows):
    """No total label: one figure tagged PKR / Rs is the amount (a bank transfer). Several different
    tagged figures (a price list) give nothing: no amount is better than a wrong one."""
    found = set()
    for i, row in enumerate(rows):
        for m in _CURRENCY.finditer(row):
            rest = row[m.end():]
            # only a whole figure right after the tag: "Rs: 2,7So/-" is a misread, not Rs 2
            whole = _TAGGED_FIGURE.match(rest)
            vals = _money_values(whole.group(0)) if whole else []
            if not vals and not rest.strip() and i + 1 < len(rows):   # "PKR" alone, figure below
                nxt = rows[i + 1].strip()
                vals = _money_values(nxt) if _WHOLE_FIGURE.fullmatch(nxt) else []
            vals = [v for v in vals if v >= 10]
            if vals:
                found.add(round(vals[0]))
    return {'value': found.pop(), 'sure': False} if len(found) == 1 else None


def _valid_date(y, m, d, today):
    if y < 100:
        y += 2000
    try:
        day = datetime.date(y, m, d)
    except ValueError:
        return None
    if day > today + datetime.timedelta(days=1) or day < today - datetime.timedelta(days=3 * 366):
        return None
    return day


def _date(rows, today):
    text = '\n'.join(rows)
    for m in _DATE_NUM.finditer(text):
        a, b, c = (int(x) for x in m.groups())
        if len(m.group(1)) == 4:                           # 2026-11-20
            day = _valid_date(a, b, c, today)
        else:                                              # Pakistan writes day/month/year
            day = _valid_date(c, b, a, today)
        if day:
            return day.isoformat()
    for rx, order in ((_DATE_TXT, 'dmy'), (_DATE_TXT2, 'mdy')):
        for m in rx.finditer(text):
            g = m.groups()
            dd, mon, yy = (g[0], g[1], g[2]) if order == 'dmy' else (g[1], g[0], g[2])
            mm = _MONTHS.get(mon[:3].lower())
            if not mm:
                continue
            day = _valid_date(int(yy), mm, int(dd), today)
            if day:
                return day.isoformat()
    return None


def _shop(rows):
    for row in rows[:5]:
        letters = sum(ch.isalpha() for ch in row)
        if letters < 3 or _SHOP_SKIP.search(_label(row)) or _PHONE.search(row):
            continue
        if _money_values(row) and letters < len(row) / 2:
            continue
        return re.sub(r'\s+', ' ', row).strip(' -:|')[:150]
    return None


def _bill_no(rows):
    for row in rows:
        m = _BILL.search(_label(row))
        if m and any(ch.isdigit() for ch in m.group(1)):
            return m.group(1).strip('-/')
    return None


def extract(rows, today=None):
    """Suggestions from OCR rows. Every value is optional; nothing is guessed when unsure."""
    today = today or datetime.date.today()
    rows = [str(r or '').strip() for r in rows if str(r or '').strip()]
    amount = _amount(rows)
    return {'amount': amount['value'] if amount else None, 'amount_sure': bool(amount and amount['sure']),
            'date': _date(rows, today), 'shop': _shop(rows), 'bill_no': _bill_no(rows)}


def read(path, work, today=None, *, area=None):
    """Full pipeline for one picked receipt image."""
    if Path(path).suffix.lower() not in IMAGE_SUFFIXES:
        raise ReceiptError('Only photos (JPG, PNG, WebP) can be read. PDF receipts are attached as usual.')
    started = datetime.datetime.now()
    data = ocr_words(path, work, area=area)
    if not data.get('ok'):
        return {'ok': False, 'reason': data.get('reason') or 'error'}
    rows = rows_from_words(data.get('words'))
    suggestions = extract(rows, today)
    if suggestions['amount'] is None and any(_RETRY_MARK.search(_label(r)) for r in rows):
        # The amount is there but was not read: very large digits (bank screenshots) are read at a smaller size.
        for side in RETRY_SHORT_SIDES:
            again = ocr_words(path, work, area=area, short_side=side)
            if not again.get('ok'):
                continue
            more = extract(rows_from_words(again.get('words')), today)
            if more['amount'] is not None:
                suggestions['amount'], suggestions['amount_sure'] = more['amount'], more['amount_sure']
                for key in ('date', 'shop', 'bill_no'):
                    suggestions[key] = suggestions[key] or more[key]
                break
    ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
    return {'ok': True, 'rows': rows[:80], 'suggestions': suggestions, 'ms': ms}
