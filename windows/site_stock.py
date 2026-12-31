"""2.9.2 Stock, the simple way (owner's own method, as he kept it in Excel).

  Came  = read from the register's own entries ("Cement 150 bags @1370", "RAIT 01 DUMPER", "Crush 02 Dumper").
          No separate "material arrived" step. When an entry is unclear (no unit, "06 DUMPER" but quantity 1,
          "delivery pending"), it is listed to confirm once; the confirmation is kept.
  Used  = what the owner says went into a piece of work ("Retaining wall: cement 126 bags, crush 1.5 dumper"),
          with the labour for that work if he wants.
  Left  = came - used - returned/wasted, corrected by a site count when he counts.

Also counted, once each: the older Construction Stock records (a delivery linked to an entry counts as that entry's
real received quantity; a stage use counts as used; a count counts as a count). Cost of a piece of work = each
material's quantity at its average purchase rate, plus its labour.

Stored in app_meta like the simple inventory (additive, schema unchanged). Nothing here changes an entry or money.
"""
import datetime, json, re, uuid
from decimal import Decimal, ROUND_HALF_UP

import store

KEY = 'site_stock_v1'
MAX_USES = 2000
MAX_LINES = 20

# material: words in the entry (lower case), base unit, other units in base units
MATERIALS = [
    ('Binding Wire', ('binding wire', 'binding', 'bandhai taar', 'taar'), 'kg', {'kg': 1}),
    ('Cement', ('cement', 'siment', 'semint'), 'bag', {'bag': 1}),
    ('Steel', ('steel', 'sariya', 'saria', 'sarya', 'rebar'), 'kg', {'kg': 1, 'ton': 1000}),
    ('Rait', ('rait', 'ret ', 'sand', 'reti'), 'dumper', {'dumper': 1}),
    ('Crush', ('crush', 'bajri', 'gravel'), 'dumper', {'dumper': 1}),
    ('Gera', ('gera', 'gaira'), 'dumper', {'dumper': 1}),
    ('Bricks', ('brick', 'eent', 'eint'), 'brick', {'brick': 1, 'thousand': 1000}),
    ('Polythene', ('polythene', 'polithene', 'plastic sheet'), 'kg', {'kg': 1}),
]
NOT_MATERIAL = re.compile(r'\b(nail|keel|kil|rent|kiraya|spreading|charges|labou?r|mistri|mazdoor|transport|loader|fuel|test|bouzer|bowser|shopper)\b', re.I)
UNIT_WORDS = {'bag': 'bag', 'bags': 'bag', 'bori': 'bag', 'boriyan': 'bag', 'dumper': 'dumper', 'dumpers': 'dumper', 'dumpar': 'dumper',
              'ton': 'ton', 'tons': 'ton', 'tonne': 'ton', 'kg': 'kg', 'kgs': 'kg', 'brick': 'brick', 'bricks': 'brick', 'eent': 'brick',
              'trolley': 'trolley', 'truck': 'truck', 'trucks': 'truck'}
PENDING = re.compile(r'\b(pending|booked|booking|advance|not received|baqi hai|aana hai)\b', re.I)
QTY_UNIT = re.compile(r'(\d+(?:\.\d+)?)\s*(bags?|bori(?:yan)?|dumpers?|dumpar|tons?|tonne|kgs?|bricks?|trolley|trucks?)\b', re.I)
WATER_BOWSER_RE = re.compile(r'\b(bouzer|bowser|bozer|water\s*tanker|tanker)s?\b', re.I)
BOWSER_QTY_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(?:water\s*)?(?:bouzer|bowser|bozer|tanker)s?\b', re.I)
MATERIAL_SEARCH = {
    'Bricks': 'brick', 'Cement': 'cement', 'Steel': 'steel', 'Rait': 'rait',
    'Crush': 'crush', 'Gera': 'gera', 'Binding Wire': 'binding wire', 'Polythene': 'polythene',
    'Water Bowser': 'bouzer, bowser, bozer, tanker',
}


def _rate_display(item, unit, qty, rate):
    """Pakistan-standard display metadata for material average rates (additive; leaves average_rate untouched)."""
    if rate is None:
        return {}
    iname, u = (item or '').strip().casefold(), (unit or '').strip().casefold()
    q = _d(qty)
    if iname == 'bricks' and u == 'brick':
        return {
            'display_rate': _fmt((rate * Decimal(1000)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)),
            'rate_unit': '1,000',
            'alt_rate': _fmt(rate.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'alt_unit': 'brick',
        }
    if iname == 'steel' and u == 'kg' and q >= Decimal(1000):
        return {
            'display_qty': _fmt((q / Decimal(1000)).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)),
            'display_unit': 'ton',
            'display_rate': _fmt((rate * Decimal(1000)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)),
            'rate_unit': 'ton',
            'alt_rate': _fmt(rate.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'alt_unit': 'kg',
        }
    return {
        'display_rate': _fmt(rate.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
        'rate_unit': unit,
    }


def _d(x):
    try:
        return Decimal(str(x))
    except Exception:
        return Decimal(0)


def _fmt(x):
    q = _d(x).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP).normalize()
    return format(q, 'f')


def material_of(text, sub=''):
    """The material an entry is about, or None. The subcategory wins (Material > Cement)."""
    for name, words, base, units in MATERIALS:
        if sub and sub.strip().casefold() == name.casefold():
            return name, base, units
    low = ' ' + (text or '').casefold() + ' '
    if NOT_MATERIAL.search(low):
        return None
    for name, words, base, units in MATERIALS:
        if any(w in low for w in words):
            return name, base, units
    return None


def read_entry(e):
    """What came in by this entry: {item, unit (base), qty (base), sure, why} or None (not a material)."""
    if e.get('direction') == 'adjustment':
        return None
    found = material_of(e.get('description') or '', e.get('subcategory') or '')
    if not found:
        return None
    name, base, units = found
    desc = e.get('description') or ''
    qty, unit = _d(e.get('qty') or 0), UNIT_WORDS.get((e.get('unit') or '').strip().casefold(), '')
    m = QTY_UNIT.search(desc)
    said = (_d(m.group(1)), UNIT_WORDS[m.group(2).casefold()]) if m else None
    why = []
    if unit and qty > 0:
        pass                                                       # "Cement 150 bags": quantity and unit on the entry
    elif qty > 1:
        unit = base; why.append('unit_assumed')                     # "BRICKS" 9000: the default unit for the material
    elif said:
        if said[0] != qty: why.append('from_description')          # "GERA 06 DUMPER" with quantity 1: confirm once
        qty, unit = said
    else:
        unit = base; why.append('quantity_unclear')
    if unit not in units:                                           # a unit the base cannot hold (truck of bricks)
        why.append('unit_unknown')
        units = {**units, unit: 1}
    if PENDING.search(desc):
        why.append('maybe_not_arrived')
    return {'item': name, 'unit': base, 'qty': qty * units[unit], 'typed_unit': unit, 'typed_qty': qty,
            'sure': not ({'quantity_unclear', 'unit_unknown', 'maybe_not_arrived', 'from_description'} & set(why)) , 'why': why}


def _book(c):
    raw = store.get_meta(c, KEY, {}) or {}
    return raw if isinstance(raw, dict) else {}


def _plot(c, lid):
    L = store.get_ledger(c, lid)
    if not L or L.get('type') != 'plot':
        raise store.Invalid('Choose a Plot register.')
    return L


def _entries(c, lid):
    cols = {r[1] for r in c.execute('PRAGMA table_info(expenses)')}
    alive = ' AND deleted_at IS NULL' if 'deleted_at' in cols else ''
    return [dict(r) for r in c.execute(f"""SELECT id,date,voucher,description,category,subcategory,qty,unit,rate,amount,direction
                                           FROM expenses WHERE ledger_id=?{alive} ORDER BY date,rowid""", (lid,))]


def _base(item, unit, qty):
    for name, words, base, units in MATERIALS:
        if name.casefold() == (item or '').casefold():
            u = UNIT_WORDS.get((unit or '').casefold(), (unit or '').casefold())
            return name, base, _d(qty) * units.get(u, 1)
    return (item or '').strip().title(), (unit or '').strip().casefold(), _d(qty)


def _formal(c, lid):
    """Older Construction Stock records: deliveries per linked entry, unlinked deliveries, stage uses, counts."""
    try:
        import construction_stock as cs
        st = cs.state(c, lid)
    except Exception:
        return {}, [], [], [], [], []
    received_by_order = {o['id']: _d(o.get('received') or 0) for o in st.get('orders', [])}
    by_entry = {}
    for o in st.get('orders', []):
        if o.get('expense_id'):
            name, base, q = _base(o['item'], o['unit'], received_by_order[o['id']])
            by_entry.setdefault(o['expense_id'], []).append({
                'item': name, 'unit': base, 'qty': q,
                'cost': _d(o.get('cost') or 0),
                'ordered': _d(o.get('quantity') or 0),
                'received': _d(received_by_order[o['id']]),
            })
    came, used, outs, counts = [], [], [], []
    for m in st.get('movements', []):
        kind = m.get('kind')
        name, base, q = _base(m.get('item'), m.get('unit'), m.get('quantity'))
        if kind == 'receive' and not m.get('mix_id'):
            order = next((o for o in st.get('orders', []) if o['id'] == m.get('order_id')), None)
            if not (order and order.get('expense_id')) and not m.get('expense_id'):
                came.append({'id': 'cs:' + m['id'], 'date': m['date'], 'item': name, 'unit': base, 'qty': q, 'source': 'stock record', 'cost': m.get('cost')})
        elif kind == 'issue' and q > 0:
            used.append({'id': 'cs:' + m['id'], 'date': m['date'], 'work': m.get('substage') or m.get('stage') or 'Stage',
                         'stage': m.get('stage') or '', 'lines': [{'item': name, 'unit': base, 'qty': q}], 'labour': 0, 'source': 'stock record'})
        elif kind in ('return', 'waste', 'transfer', 'count_loss'):
            outs.append({'date': m['date'], 'item': name, 'unit': base, 'qty': q, 'kind': kind})
        elif kind == 'count':
            counts.append({'id': 'cs:' + m['id'], 'date': m['date'], 'item': name, 'unit': base, 'qty': q, 'source': 'stock record'})
    labour = []
    for w in st.get('work', []):
        if w.get('kind') in ('labour', 'service', 'transport') and w.get('cost') is not None:
            labour.append({'work': w.get('substage') or w.get('stage') or '', 'cost': int(w.get('cost') or 0), 'kind': w['kind'], 'item': w.get('item') or ''})
    return by_entry, came, used, outs, counts, labour


def _delivery_rows(rows):
    """One came row per material for all Construction Stock orders of one expense.

    Each order keeps its own cost share (received / ordered), so one material's rate is
    never mixed with another's, and cumulative rounding cannot invent rupees. Before this,
    only the last order of a multi-item bill was counted.
    """
    rows = [r for r in rows if r['qty'] > 0]
    if not rows:
        return []
    if all(r['ordered'] and r['received'] == r['ordered'] for r in rows):
        shares = [r['cost'] for r in rows]
    else:
        shares, through, given = [], Decimal(0), 0
        for r in rows:
            through += r['cost'] * r['received'] / r['ordered'] if r['ordered'] else Decimal(0)
            now = int(through.quantize(Decimal(1), rounding=ROUND_HALF_UP))
            shares.append(Decimal(now - given))
            given = now
    combined = {}
    for r, share in zip(rows, shares):
        g = combined.setdefault((r['item'], r['unit']),
                                {'item': r['item'], 'unit': r['unit'], 'qty': Decimal(0), 'amount': Decimal(0)})
        g['qty'] += r['qty']
        g['amount'] += share
    return list(combined.values())


def state(c, lid):
    L = _plot(c, lid)
    book = _book(c).get(lid, {})
    confirm = book.get('confirm', {})
    formal = _formal(c, lid)
    by_entry, f_came, f_used, f_out, f_counts, f_labour = formal
    entries = _entries(c, lid)
    came, check = [], []
    for e in entries:
        got = read_entry(e)
        fixed = confirm.get(e['id'])
        if fixed is not None:
            if fixed.get('skip'):
                continue
            name, base, q = _base(fixed['item'], fixed['unit'], fixed['qty'])
            got = {'item': name, 'unit': base, 'qty': q, 'sure': True, 'why': ['confirmed']}
        elif e['id'] in by_entry:                                  # received quantity from the delivery records
            for f in _delivery_rows(by_entry[e['id']]):
                came.append({'expense_id': e['id'], 'date': e['date'], 'voucher': e.get('voucher') or '',
                             'description': e['description'], 'amount': int(f['amount']),
                             'item': f['item'], 'unit': f['unit'], 'qty': f['qty'], 'why': ['delivery_record']})
            continue
        if not got:
            continue
        row = {'expense_id': e['id'], 'date': e['date'], 'voucher': e.get('voucher') or '', 'description': e['description'],
               'amount': int(e.get('amount') or 0), **{k: (_fmt(v) if isinstance(v, Decimal) and k != 'qty' else v) for k, v in got.items() if k != 'sure'}}
        if 'maybe_not_arrived' in got['why'] and fixed is None:
            check.append({**row, 'qty': _fmt(row['qty'])}); continue    # not counted until the owner says it arrived
        if not got['sure'] and fixed is None:
            check.append({**row, 'qty': _fmt(row['qty'])})
        came.append(row)
    # 2.9.4 (owner): what came is read from the entries only. An older Construction Stock delivery is listed but not
    # counted, unless the owner counts it (keep), so nothing counts twice. Older stage uses and counts still count and
    # can be turned off or edited on the Stock page.
    ignore, keep = set(book.get('ignore', [])), set(book.get('keep', []))
    not_counted = []
    for r in f_came:
        row = {**r, 'expense_id': None, 'description': 'Earlier stock record', 'amount': int(r.get('cost') or 0), 'why': ['stock_record']}
        if r['id'] in keep and r['id'] not in ignore:
            came.append(row)
        else:
            not_counted.append({**row, 'qty': _fmt(row['qty'])})
    off = [u for u in f_used if u['id'] in ignore]
    f_used = [u for u in f_used if u['id'] not in ignore]
    f_counts = [k for k in f_counts if k['id'] not in ignore]
    uses = sorted([*book.get('uses', []), *f_used], key=lambda u: (u['date'], u.get('created_at', '')))
    counts = sorted([*book.get('counts', []), *f_counts], key=lambda x: x['date'])
    # materials
    mats = {}
    def mat(item, unit):
        k = (item.casefold(), unit.casefold())
        return mats.setdefault(k, {'item': item, 'unit': unit, 'came': Decimal(0), 'used': Decimal(0), 'out': Decimal(0), 'count_diff': Decimal(0),
                                   'cost': Decimal(0), 'priced_qty': Decimal(0), 'events': []})
    for r in came:
        g = mat(r['item'], r['unit']); q = _d(r['qty']); g['came'] += q
        if r.get('amount') and q > 0:
            g['cost'] += _d(r['amount']); g['priced_qty'] += q
        g['events'].append((r['date'], 'came', q, r.get('description', '')))
    for u in uses:
        for line in u['lines']:
            name, base, q = _base(line['item'], line['unit'], line['qty'])
            g = mat(name, base); g['used'] += q; g['events'].append((u['date'], 'used', q, u.get('work', '')))
    for o in f_out:
        g = mat(o['item'], o['unit']); g['out'] += _d(o['qty']); g['events'].append((o['date'], 'out', _d(o['qty']), o['kind']))
    for k in counts:
        name, base, q = _base(k['item'], k['unit'], k['qty'])
        g = mat(name, base); g['events'].append((k['date'], 'count', q, k.get('note', '')))
    materials = []
    for g in mats.values():
        left = Decimal(0)
        for date, kind, q, _ in sorted(g['events'], key=lambda ev: (ev[0], {'came': 0, 'count': 3}.get(ev[1], 1))):
            if kind == 'came': left += q
            elif kind in ('used', 'out'): left -= q
            elif kind == 'count': g['count_diff'] += q - left; left = q
        rate = (g['cost'] / g['priced_qty']) if g['priced_qty'] else None
        materials.append({'item': g['item'], 'unit': g['unit'], 'came': _fmt(g['came']), 'used': _fmt(g['used']), 'out': _fmt(g['out']),
                          'count_difference': _fmt(g['count_diff']), 'left': _fmt(left), 'total_amount': int(g['cost']),
                          'average_rate': None if rate is None else _fmt(rate.quantize(Decimal('0.01'))),
                          **_rate_display(g['item'], g['unit'], g['came'], rate)})
    materials.sort(key=lambda m: m['item'].casefold())
    rates = {(m['item'].casefold(), m['unit'].casefold()): _d(m['average_rate']) for m in materials if m['average_rate']}
    # pieces of work
    works = {}
    for u in uses:
        w = works.setdefault(u['work'].strip().casefold(), {'work': u['work'].strip(), 'stage': u.get('stage') or '', 'materials': {}, 'labour': 0,
                                                              'first': u['date'], 'last': u['date'], 'uses': 0})
        w['first'], w['last'] = min(w['first'], u['date']), max(w['last'], u['date']); w['uses'] += 1
        w['labour'] += int(u.get('labour') or 0)
        for line in u['lines']:
            name, base, q = _base(line['item'], line['unit'], line['qty'])
            m = w['materials'].setdefault((name, base), Decimal(0)); w['materials'][(name, base)] = m + q
    for lab in f_labour:
        if lab['work']:
            w = works.setdefault(lab['work'].strip().casefold(), {'work': lab['work'].strip(), 'stage': '', 'materials': {}, 'labour': 0, 'first': '', 'last': '', 'uses': 0})
            w['labour'] += lab['cost']
    work_rows = []
    for w in works.values():
        lines, mcost, unpriced = [], Decimal(0), 0
        for (name, base), q in sorted(w['materials'].items()):
            r = rates.get((name.casefold(), base.casefold()))
            cost = (q * r).quantize(Decimal('1'), rounding=ROUND_HALF_UP) if r else None
            if cost is None: unpriced += 1
            else: mcost += cost
            lines.append({'item': name, 'unit': base, 'qty': _fmt(q), 'rate': None if r is None else _fmt(r), 'cost': None if cost is None else int(cost)})
        work_rows.append({'work': w['work'], 'stage': w['stage'], 'first': w['first'], 'last': w['last'], 'uses': w['uses'], 'materials': lines,
                          'material_cost': int(mcost), 'labour': w['labour'], 'total': int(mcost) + w['labour'], 'unpriced': unpriced})
    work_rows.sort(key=lambda w: (w['last'] or ''), reverse=True)
    known_works = sorted({w['work'] for w in work_rows} | {s for subs in _stages().values() for s in subs}, key=str.casefold)
    totals_from_entries = _totals_from_entries(entries, came)
    return {'ledger': {'id': L['id'], 'name': L['name']}, 'materials': materials, 'totals_from_entries': totals_from_entries,
            'works': work_rows,
            'uses': [{**u, 'lines': [{**l, 'qty': _fmt(l['qty'])} for l in u['lines']]} for u in uses],
            'counts': [{**k, 'qty': _fmt(k['qty'])} for k in counts], 'check': check, 'not_counted': not_counted,
            'uses_off': [{**u, 'lines': [{**l, 'qty': _fmt(l['qty'])} for l in u['lines']]} for u in off],
            'came': [{**r, 'qty': _fmt(r['qty'])} for r in came], 'known_works': known_works,
            'items': sorted({m['item'] for m in materials} | {m[0] for m in MATERIALS}, key=str.casefold),
            'units': {name: [base, *[u for u in units if u != base]] for name, _, base, units in MATERIALS}}


def _stages():
    try:
        import construction_stock as cs
        return cs.STAGES
    except Exception:
        return {}


def _lines(raw, allow_zero=False):
    if not isinstance(raw, list) or not raw or len(raw) > MAX_LINES:
        raise store.Invalid('Add at least one line.')
    out = []
    for line in raw:
        item = str((line or {}).get('item') or '').strip()[:60]
        unit = str((line or {}).get('unit') or '').strip()[:20]
        given = str((line or {}).get('qty') if (line or {}).get('qty') is not None else '').strip()
        try:
            q = Decimal(given.replace(',', '')) if given else Decimal(-1)
        except Exception:
            q = Decimal(-1)
        if not q.is_finite():
            q = Decimal(-1)
        if not item or q < 0 or (q == 0 and not allow_zero) or q > Decimal('100000000'):
            if allow_zero:
                raise store.Invalid('Enter the material and what is there now (0 if nothing is left).')
            raise store.Invalid('Enter the material and a quantity above zero on every line.')
        out.append({'item': item, 'unit': unit, 'qty': _fmt(q)})
    return out


def _date(v):
    try:
        return datetime.date.fromisoformat(str(v)).isoformat()
    except Exception:
        raise store.Invalid('Enter a valid date.')


def _totals_from_entries(entries, came):
    """Total quantity and rupees bought per item directly from register entries (independent of site use).
    Includes Water Bowsers even though they are not leftover physical site stock."""
    groups = {}
    def add_row(item, unit, qty, amount, eid):
        key = (item.casefold(), unit.casefold())
        g = groups.setdefault(key, {'item': item, 'unit': unit, 'qty': Decimal(0), 'amount': Decimal(0),
                                    'entries': set(), 'priced_qty': Decimal(0)})
        q = _d(qty)
        g['qty'] += q
        amt = _d(amount or 0)
        g['amount'] += amt
        if amt > 0 and q > 0:
            g['priced_qty'] += q
        if eid:
            g['entries'].add(eid)
    for r in came:
        if r.get('expense_id'):
            add_row(r['item'], r['unit'], r['qty'], r.get('amount') or 0, r['expense_id'])
    for e in entries:
        if e.get('direction') == 'adjustment':
            continue
        desc = e.get('description') or ''
        if not WATER_BOWSER_RE.search(desc):
            continue
        qty = _d(e.get('qty') or 0)
        if qty <= 1:
            m = BOWSER_QTY_RE.search(desc)
            qty = _d(m.group(1)) if m else (qty if qty > 0 else Decimal(1))
        add_row('Water Bowser', 'bowser', qty, e.get('amount') or 0, e['id'])
    out = []
    for g in groups.values():
        rate = (g['amount'] / g['priced_qty']) if g['priced_qty'] else None
        out.append({'item': g['item'], 'unit': g['unit'], 'qty': _fmt(g['qty']),
                    'entries': len(g['entries']), 'amount': int(g['amount']),
                    'average_rate': None if rate is None else _fmt(rate.quantize(Decimal('0.01'))),
                    **_rate_display(g['item'], g['unit'], g['qty'], rate),
                    'search': MATERIAL_SEARCH.get(g['item'], g['item'].casefold())})
    out.sort(key=lambda r: (-r['amount'], r['item'].casefold()))
    return out


def save_use(c, lid, data, source='desktop'):
    """Add or change one 'used on a piece of work' record. Returns the new state."""
    _plot(c, lid)
    raw = _book(c); book = raw.setdefault(lid, {}); uses = book.setdefault('uses', [])
    work = str(data.get('work') or '').strip()[:80]
    if not work:
        raise store.Invalid('Write the work, for example Retaining wall.')
    labour_d = _d(data.get('labour') or 0)
    if not labour_d.is_finite():
        raise store.Invalid('Enter a valid labour amount.')
    labour = int(labour_d)
    if labour < 0 or labour > 10**12:
        raise store.Invalid('Enter a valid labour amount.')
    row = {'id': data.get('id') or uuid.uuid4().hex, 'date': _date(data.get('date')), 'work': work, 'stage': str(data.get('stage') or '')[:60],
           'lines': _lines(data.get('lines')), 'labour': labour, 'note': str(data.get('note') or '')[:300], 'created_at': store.now()}
    before = next((u for u in uses if u['id'] == row['id']), None)
    if before:
        row['created_at'] = before.get('created_at', row['created_at']); uses[uses.index(before)] = row
    else:
        if len(uses) >= MAX_USES:
            raise store.Invalid('Too many stock records in this register.')
        uses.append(row)
    old = str(data.get('replaces') or '')
    if old.startswith('cs:') and old not in book.setdefault('ignore', []):
        book['ignore'].append(old)                       # an edited older record: the new one counts instead
    store.set_meta(c, KEY, raw)
    summary = f"Used on {work}: " + ', '.join(f"{l['item']} {l['qty']} {l['unit']}".strip() for l in row['lines'])
    store.hist(c, 'edit' if before else 'add', 'site_stock', row['id'], lid, summary, before=before, after=row, source=source)
    return state(c, lid)


def delete_use(c, lid, use_id, source='desktop'):
    _plot(c, lid)
    raw = _book(c); book = raw.setdefault(lid, {}); uses = book.setdefault('uses', [])
    row = next((u for u in uses if u['id'] == use_id), None)
    if not row:
        raise store.Invalid('This stock record no longer exists.')
    uses.remove(row); store.set_meta(c, KEY, raw)
    store.hist(c, 'delete', 'site_stock', use_id, lid, f"Removed: used on {row['work']}", before=row, source=source)
    return state(c, lid)


def set_counted(c, lid, data, source='desktop'):
    """2.9.4: count or stop counting one older Construction Stock record (delivery 'cs:...', stage use or count) on
    the Stock page. The older record itself is never changed; undo from Change history."""
    _plot(c, lid)
    rid = str(data.get('id') or '')
    if not rid.startswith('cs:') or len(rid) > 80:
        raise store.Invalid('Only an earlier stock record can be turned off here.')
    raw = _book(c); book = raw.setdefault(lid, {})
    before = {'ignore': list(book.get('ignore', [])), 'keep': list(book.get('keep', []))}
    ign, keep = book.setdefault('ignore', []), book.setdefault('keep', [])
    if data.get('count'):
        if rid in ign: ign.remove(rid)
        if rid not in keep: keep.append(rid)
    else:
        if rid not in ign: ign.append(rid)
        if rid in keep: keep.remove(rid)
    store.set_meta(c, KEY, raw)
    store.hist(c, 'edit', 'site_stock', rid, lid, ('Stock: earlier record counted' if data.get('count') else 'Stock: earlier record not counted'),
               before=before, after={'ignore': list(ign), 'keep': list(keep)}, source=source)
    return state(c, lid)


def save_count(c, lid, data, source='desktop'):
    """A site count: what is really there on that date. Left follows the count from then on."""
    _plot(c, lid)
    raw = _book(c); book = raw.setdefault(lid, {}); counts = book.setdefault('counts', [])
    line = _lines([data], allow_zero=True)[0]   # 2.9.4: a count of 0 (nothing left) is a real count
    row = {'id': uuid.uuid4().hex, 'date': _date(data.get('date')), **line, 'note': str(data.get('note') or '')[:300]}
    counts.append(row); store.set_meta(c, KEY, raw)
    store.hist(c, 'add', 'site_stock', row['id'], lid, f"Site count: {line['item']} {line['qty']} {line['unit']}".strip(), after=row, source=source)
    return state(c, lid)


def confirm_entry(c, lid, data, source='desktop'):
    """The owner says what an unclear entry brought (or that it is not stock / has not arrived)."""
    _plot(c, lid)
    eid = str(data.get('expense_id') or '')
    if not any(e['id'] == eid for e in _entries(c, lid)):
        raise store.Invalid('Entry not found.')
    raw = _book(c); book = raw.setdefault(lid, {}); confirm = book.setdefault('confirm', {})
    before = confirm.get(eid)
    if data.get('skip'):
        confirm[eid] = {'skip': True}
    else:
        line = _lines([data])[0]
        confirm[eid] = {'item': line['item'], 'unit': line['unit'], 'qty': line['qty']}
    store.set_meta(c, KEY, raw)
    store.hist(c, 'edit', 'site_stock', eid, lid, 'Stock: entry confirmed', before=before, after=confirm[eid], source=source)
    return state(c, lid)


def merge(cur, inc, lmap, expense_map=None, batch=None, source='restore'):
    """Backup merge: bring in 'used on work' records and site counts this computer does not have (by id), for the
    registers that came across; a confirmation follows its entry when the entry is here. Never removes anything."""
    try:
        incoming = store.get_meta(inc, KEY, {}) or {}
    except Exception:
        return 0
    if not isinstance(incoming, dict) or not incoming:
        return 0
    mine, added = _book(cur), 0
    for lid_in, book in incoming.items():
        lid = (lmap or {}).get(lid_in, lid_in)
        if not isinstance(book, dict) or not store.get_ledger(cur, lid):
            continue
        target = mine.setdefault(lid, {})
        for key in ('uses', 'counts'):
            have = {r.get('id') for r in target.get(key, [])}
            for r in book.get(key, []) or []:
                if isinstance(r, dict) and r.get('id') and r['id'] not in have:
                    target.setdefault(key, []).append(r); added += 1
        for key in ('ignore', 'keep'):
            for rid in book.get(key, []) or []:
                if isinstance(rid, str) and rid not in target.get(key, []):
                    target.setdefault(key, []).append(rid); added += 1
        for eid, v in (book.get('confirm') or {}).items():
            here = (expense_map or {}).get(eid, eid)
            if store.get_expense(cur, here) and here not in target.get('confirm', {}):
                target.setdefault('confirm', {})[here] = v; added += 1
    if added:
        store.set_meta(cur, KEY, mine)
        store.hist(cur, 'import', 'site_stock', batch, None, f'Stock records brought in from backup: {added}', batch=batch, source=source)
    return added
