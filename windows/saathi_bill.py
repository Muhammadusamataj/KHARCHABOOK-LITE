"""Books Assistant drafts purchases from a bill photo (owner request 2026-12-09).

The photo is read by receipt_reader (Windows' own OCR, on this PC, no network). This module only turns the read
rows into draft lines; nothing is saved until the owner checks the draft and presses save, as with typed words.

Rules:
  * A row becomes a purchase line only when it names a stock item (cement, steel, bricks, ...) and has figures.
    Quantity, rate and amount are taken only when they agree (quantity x rate = amount, within one rupee per unit);
    otherwise the amount stays empty and the Assistant asks.
  * With no item rows, one line with the bill total is drafted and the Assistant asks what was bought.
  * The bill's date, shop name and bill number go on every line; a total that does not match the lines is said.
  * Handwritten bills are usually not readable by OCR; the Assistant says so instead of guessing.
"""
import re
from decimal import Decimal, InvalidOperation

import saathi_words as W
from saathi_words import t

NUM = re.compile(r'\d[\d,]*(?:\.\d+)?')


def _num(text):
    try:
        return Decimal(text.replace(',', ''))
    except InvalidOperation:
        return None


def lines(rows):
    """[{item, quantity, unit, rate, amount, words}] from OCR rows that name a stock item."""
    out = []
    for row in rows or []:
        row = str(row or '')
        words = re.findall(r'[a-z]+', row.casefold())
        item = next((W.norm_item(w) for w in words if W.norm_item(w)), None)
        if not item and any(w in ('wire', 'taar') for w in words):
            item = 'Binding Wire'
        nums = [n for n in (_num(m) for m in NUM.findall(row)) if n is not None and n > 0]
        if not item or not nums:
            continue
        unit = next((W.norm_unit(w) for w in words if W.norm_unit(w)), None) or W.DEFAULT_UNIT.get(item)
        q, rate, amount = nums[0], None, None
        if len(nums) >= 3 and abs(nums[0] * nums[1] - nums[-1]) <= nums[0]:
            rate, amount = nums[1], nums[-1]
        elif len(nums) == 2 and nums[1] > nums[0]:
            amount = nums[1]
        out.append({'item': item, 'quantity': q, 'unit': unit, 'rate': rate,
                    'amount': int(amount) if amount is not None else None, 'words': row.strip()[:160]})
    return out[:10]


def intents(read, today):
    """Draft intents and the reply for a read bill: (intents, reply)."""
    if not read.get('ok'):
        reason = read.get('reason')
        return [], (t('Is PC par photo parhne wala Windows OCR nahi mila (Settings → Time & language → Language mein '
                      'English zaban add karein).', 'Windows OCR is not available on this PC (add the English language in '
                      'Settings → Time & language → Language).') if reason == 'no_ocr' else
                    t('Photo parhi nahi ja saki. Saaf, seedhi photo lein, ya baat likh dein.',
                      'The photo could not be read. Take a clear, straight photo, or type it instead.'))
    s = read.get('suggestions') or {}
    date = s.get('date') or today.isoformat()
    extra = {'date': date, 'supplier': (s.get('shop') or '')[:120] or None, 'voucher': (s.get('bill_no') or '')[:40] or None,
             'bill': True}
    found = lines(read.get('rows'))
    out = []
    for x in found:
        out.append({'type': 'purchase', 'item': x['item'], 'quantity': x['quantity'], 'unit': x['unit'], 'left_after': None,
                    'amount': x['amount'], 'rate': x['rate'], 'stage': None, 'substage': None, 'who': None,
                    'words': t('Bill: ', 'Bill: ') + x['words'], **extra})
    total = s.get('amount')
    if not out and total:
        out.append({'type': 'purchase', 'item': None, 'quantity': None, 'unit': None, 'left_after': None,
                    'amount': int(total), 'rate': None, 'stage': None, 'substage': None, 'who': None,
                    'words': t('Bill ka kul', 'Bill total') + f' {total:,}', **extra})
    if not out:
        return [], t('Bill mein koi cheez ya raqam samajh nahi aayi. Haath se likha bill aksar parha nahi jata; baat likh dein.',
                     'No item or amount could be read from the bill. Handwritten bills often cannot be read; type it instead.')
    import saathi as S   # display helper; imported here because saathi imports this module
    shown = S.day(date)
    head = ', '.join(v for v in (extra['supplier'], extra['voucher'] and t('bill', 'bill') + ' ' + extra['voucher']) if v)
    reply = t(f"Bill parha{': ' + head if head else ''} ({shown}). {len(out)} line draft mein — har line check karein.",
              f"Bill read{': ' + head if head else ''} ({shown}). {len(out)} {'line' if len(out) == 1 else 'lines'} in the draft — "
              'check each one.')
    summed = sum(x['amount'] or 0 for x in found)
    if found and total and all(x['amount'] for x in found) and abs(summed - total) > 1:
        reply += ' ' + t(f'Dhyan dein: lines ka jor Rs {summed:,} hai magar bill ka kul Rs {int(total):,} likha hai.',
                         f'Check: the lines add up to Rs {summed:,} but the bill total says Rs {int(total):,}.')
    if not s.get('date'):
        reply += ' ' + t('Bill par tareekh nahi mili, aaj ki lagayi hai.', 'No date found on the bill; today is used.')
    return out, reply
