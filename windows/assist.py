"""Smart entry help: how a new amount compares with this book's own history for the same item.

Read-only. It never changes an entry; the expense form shows one inline note when an amount or
rate is far outside what was paid before (an extra or missing zero is the usual cause).
"""
import re, statistics

FILLER = {'rs', 'pkr', 'per', 'each', 'x', 'no', 'nos', 'qty', 'rate', 'for', 'of', 'and', 'the', 'ka', 'ki', 'ke',
          'bag', 'bags', 'bori', 'boriyan', 'kg', 'kgs', 'ton', 'tons', 'tonne', 'cft', 'sft', 'sqft', 'ft', 'feet', 'rft',
          'pcs', 'pc', 'piece', 'pieces', 'nag', 'trolley', 'trolly', 'truck', 'dumper', 'load', 'litre', 'liter', 'ltr',
          'meter', 'metre', 'm', 'mm', 'inch', 'dozen', 'packet', 'pack', 'box', 'roll', 'coil', 'gaz', 'maund', 'mann'}
MIN_SAMPLES = 3
HIGH, LOW = 4.0, 0.25          # an extra zero is 10x, a missing zero 0.1x; normal price movement stays inside


def item_key(description):
    """'Cement 50 bags @1250' -> 'cement'; 'Steel bar 2 ton' -> 'steel bar'. First two meaningful words."""
    words = re.findall(r'[a-z؀-ۿ]+', str(description or '').lower())
    words = [w for w in words if w not in FILLER and not (w.endswith('s') and w[:-1] in FILLER) and len(w) > 1]   # trucks, dumpers
    return ' '.join(words[:2])


def unit_price(amount, qty, rate, basis):
    """Price for ONE unit when it can be known, else None."""
    try:
        if rate not in (None, '') and float(rate) > 0:
            b = float(basis) if basis not in (None, '') and float(basis) > 0 else 1.0
            return float(rate) / b
        if qty not in (None, '') and float(qty) > 1 and amount not in (None, ''):
            return float(amount) / float(qty)
    except (TypeError, ValueError):
        return None
    return None


def _quantity(qty, unit, description):
    """(qty, unit) from the quantity fields, else as written in the description ("Cement 100 bags")."""
    import ask
    try:
        q, u = ask.quantity({'qty': qty, 'unit': unit, 'description': description})
    except (TypeError, ValueError):
        return None, ''
    if not u:                                   # a bare number in the quantity box: the unit may be in the description
        m = ask._QTY.search(description or '')
        u = ask.unit_name(m.group(2)) if m else ''
    return q, u


def _per_unit(amount, qty, unit, rate, basis):
    up = unit_price(amount, qty, rate, basis)
    if up is None and unit and qty and amount not in (None, ''):
        try:
            up = float(amount) / float(qty)     # "Steel 1 ton" states its quantity, so its amount is the price per ton
        except (TypeError, ValueError, ZeroDivisionError):
            up = None
    return up


def typical(c, description, amount=None, qty=None, rate=None, basis=None, unit=None, exclude=None, limit=200):
    """Compare a proposed entry with past expenses for the same item across all registers.
    Prices are compared per unit when the quantity is known (from the quantity fields or the
    description), and only between entries of the same unit: a ton is not a kilogram."""
    import store
    key = item_key(description)
    out = {'key': key, 'samples': 0, 'flag': None}
    if not key:
        return out
    first = key.split()[0]
    new_qty, new_unit = _quantity(qty, unit, description)
    rows = c.execute("SELECT e.id,e.date,e.description,e.amount,e.qty,e.unit,e.rate,l.name ledger FROM expenses e "
                     "JOIN ledgers l ON l.id=e.ledger_id WHERE e.direction='expense' AND lower(e.description) LIKE ? "
                     "AND e.id<>? ORDER BY e.date DESC,e.created_at DESC LIMIT ?",
                     ('%' + first + '%', exclude or '', limit * 3)).fetchall()
    unit_hist, entry_hist, recent = [], [], []
    for raw in rows:
        r = dict(raw)
        if item_key(r['description']) != key:
            continue
        row_qty, row_unit = _quantity(r['qty'], r['unit'], r['description'])
        if new_unit and row_unit and new_unit != row_unit:
            up = None                           # different units: no price comparison with this entry
        else:
            up = _per_unit(r['amount'], row_qty, row_unit, r['rate'], store.expense_rate_basis(c, r['id']))
        if up:
            unit_hist.append(up)
        entry_hist.append(float(r['amount']))
        if len(recent) < 3:
            recent.append({'date': r['date'], 'description': r['description'], 'amount': r['amount'],
                           'unit_price': round(up, 2) if up else None, 'unit': r['unit'] or row_unit or '', 'ledger': r['ledger']})
        if len(entry_hist) >= limit:
            break
    new_up = _per_unit(amount, new_qty, new_unit, rate, basis)
    if new_up and len(unit_hist) >= MIN_SAMPLES:
        base, value, basis_kind = statistics.median(unit_hist), new_up, 'unit'
        samples = len(unit_hist)
    elif amount not in (None, '') and len(entry_hist) >= MIN_SAMPLES and not new_up:
        base, value, basis_kind = statistics.median(entry_hist), float(amount), 'entry'
        samples = len(entry_hist)
    else:
        out.update(samples=len(entry_hist), recent=recent)
        return out
    ratio = value / base if base else None
    flag = None
    if ratio is not None:
        if ratio >= HIGH:
            flag = 'high'
        elif ratio <= LOW:
            flag = 'low'
    out.update(samples=samples, typical=round(base, 2), value=round(value, 2), basis=basis_kind,
               ratio=round(ratio, 2) if ratio else None, flag=flag, recent=recent)
    return out
