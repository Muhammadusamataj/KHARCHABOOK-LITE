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


def typical(c, description, amount=None, qty=None, rate=None, basis=None, unit=None, exclude=None, limit=200):
    """Compare a proposed entry with past expenses for the same item across all registers."""
    import store
    key = item_key(description)
    out = {'key': key, 'samples': 0, 'flag': None}
    if not key:
        return out
    first = key.split()[0]
    import ask as _ask
    new_qty, new_unit = _ask.quantity({'qty': qty, 'unit': unit, 'description': description})
    new_unit = _ask.unit_name(new_unit or unit or '')
    rows = c.execute("SELECT e.id,e.date,e.description,e.amount,e.qty,e.unit,e.rate,l.name ledger FROM expenses e "
                     "JOIN ledgers l ON l.id=e.ledger_id WHERE e.direction='expense' AND lower(e.description) LIKE ? "
                     "AND e.id<>? ORDER BY e.date DESC,e.created_at DESC LIMIT ?",
                     ('%' + first + '%', exclude or '', limit * 3)).fetchall()
    unit_hist, entry_hist, recent = [], [], []
    for raw in rows:
        r = dict(raw)
        if item_key(r['description']) != key:
            continue
        row_qty, row_unit = _ask.quantity(r)
        row_unit = _ask.unit_name(row_unit or r['unit'] or '')
        # A ton and a kilogram are not the same basis. Compare unit prices only when
        # both entries use the same unit; otherwise fall back to entry amounts.
        if new_unit and row_unit and new_unit != row_unit:
            up = None
        else:
            up = unit_price(r['amount'], r['qty'], r['rate'], store.expense_rate_basis(c, r['id']))
        if up:
            unit_hist.append(up)
        entry_hist.append(float(r['amount']))
        if len(recent) < 3:
            recent.append({'date': r['date'], 'description': r['description'], 'amount': r['amount'],
                           'unit_price': round(up, 2) if up else None, 'unit': r['unit'] or '', 'ledger': r['ledger']})
        if len(entry_hist) >= limit:
            break
    new_up = unit_price(amount, qty, rate, basis)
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
