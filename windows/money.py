"""People and money (2.7.19): money received per register, the project picture, monthly reminders.

Money received is a simple list per register (who gave how much, when). It is NOT an accounting
posting: entries, journals and reports are unchanged; it only answers "how much came in, how much
was spent, how much is left". Every change is written to History.
"""
import calendar, datetime, re, statistics, uuid
from collections import defaultdict

import assist, store

FUNDS = 'register_funds:'
ESTIMATE = 'project_estimate:'


# ---------------------------------------------------------------------------
# money received
# ---------------------------------------------------------------------------
def _text(v, limit, label):
    v = re.sub(r'\s+', ' ', str(v or '')).strip()
    if len(v) > limit:
        raise store.Invalid(label + ' is too long.')
    return v


def clean_fund(item):
    if not isinstance(item, dict):
        raise store.Invalid('Enter the money received.')
    try:
        day = datetime.date.fromisoformat(str(item.get('date') or '')).isoformat()
    except ValueError:
        raise store.Invalid('Enter a valid date.')
    amount = item.get('amount')
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0 or amount > store.MAX_AMOUNT:
        raise store.Invalid('Enter the amount received in whole rupees.')
    source = _text(item.get('source'), 120, 'From')
    if not source:
        raise store.Invalid('Enter who the money came from.')
    return {'id': _text(item.get('id') or uuid.uuid4().hex, 40, 'id'), 'date': day, 'amount': amount, 'source': source,
            'note': _text(item.get('note'), 300, 'Note')}


def funds(c, lid):
    led = store.get_ledger(c, lid)
    if not led:
        raise store.Invalid('Register not found.')
    items = sorted(store.get_meta(c, FUNDS + lid, []) or [], key=lambda x: (x['date'], x['id']))
    spent = c.execute("SELECT coalesce(sum(CASE WHEN direction='expense' THEN amount ELSE -amount END),0) FROM expenses WHERE ledger_id=?", (lid,)).fetchone()[0]
    received = sum(x['amount'] for x in items)
    by_source = defaultdict(int)
    for x in items:
        by_source[x['source']] += x['amount']
    return {'items': items, 'received': received, 'spent': spent, 'balance': received - spent,
            'by_source': [{'source': k, 'amount': v} for k, v in sorted(by_source.items(), key=lambda kv: -kv[1])]}


def save_fund(c, lid, op, item, source='desktop'):
    """op: add | update | remove. One history record per change (remove keeps the old values in History)."""
    if not store.get_ledger(c, lid):
        raise store.Invalid('Register not found.')
    items = list(store.get_meta(c, FUNDS + lid, []) or [])
    if op == 'add':
        new = clean_fund({**(item or {}), 'id': None})
        items.append(new)
        store.hist(c, 'create', 'funds', new['id'], lid, f'Money received from {new["source"]}: Rs {new["amount"]:,}', after=new, source=source)
    elif op in ('update', 'remove'):
        fid = str((item or {}).get('id') or '')
        old = next((x for x in items if x['id'] == fid), None)
        if not old:
            raise store.Invalid('That money-received line no longer exists.')
        if op == 'update':
            new = clean_fund({**item, 'id': fid})
            items = [new if x['id'] == fid else x for x in items]
            store.hist(c, 'update', 'funds', fid, lid, f'Money received from {new["source"]} changed', before=old, after=new, source=source)
        else:
            items = [x for x in items if x['id'] != fid]
            store.hist(c, 'delete', 'funds', fid, lid, f'Money received from {old["source"]} removed (Rs {old["amount"]:,})', before=old, source=source)
    else:
        raise store.Invalid('Unknown change.')
    store.set_meta(c, FUNDS + lid, items)
    return funds(c, lid)


# ---------------------------------------------------------------------------
# project picture (plot registers)
# ---------------------------------------------------------------------------
def picture(c, lid):
    led = store.get_ledger(c, lid)
    if not led:
        raise store.Invalid('Register not found.')
    rows = [dict(r) for r in c.execute("SELECT id,date,description,amount,direction,category FROM expenses WHERE ledger_id=? ORDER BY date", (lid,))]
    acq = store.acquisition_ids(c) if hasattr(store, 'acquisition_ids') else set()
    signed = lambda r: r['amount'] if r['direction'] == 'expense' else -r['amount']
    acquisition = sum(signed(r) for r in rows if r['id'] in acq)
    other = sum(signed(r) for r in rows if r['id'] not in acq)
    plot_price = (led['opening'] or 0) if led['type'] == 'plot' else 0
    heads = defaultdict(int)
    months = defaultdict(int)
    for r in rows:
        if r['id'] in acq:
            continue
        heads[r['category'] or 'Other'] += signed(r)
        months[r['date'][:7]] += signed(r)
    total = plot_price + acquisition + other
    est = store.get_meta(c, ESTIMATE + lid, None)
    f = funds(c, lid)
    out = {'register': {'id': led['id'], 'name': led['name'], 'type': led['type']},
           'plot_price': plot_price, 'acquisition': acquisition, 'construction': other, 'total': total,
           'heads': [{'head': k, 'amount': v} for k, v in sorted(heads.items(), key=lambda kv: -kv[1])],
           'months': [{'month': k, 'amount': v} for k, v in sorted(months.items())],
           'estimate': est, 'received': f['received'], 'balance': f['received'] - f['spent'], 'has_funds': bool(f['items'])}
    if est:
        out['estimate_used'] = round(100 * other / est, 1) if est else None
    return out


def set_estimate(c, lid, amount, source='desktop'):
    if not store.get_ledger(c, lid):
        raise store.Invalid('Register not found.')
    if amount in (None, '', 0):
        old = store.get_meta(c, ESTIMATE + lid, None)
        c.execute('DELETE FROM app_meta WHERE key=?', (ESTIMATE + lid,))
        store.hist(c, 'update', 'project_estimate', lid, lid, 'Construction estimate removed', before={'estimate': old}, source=source)
        return picture(c, lid)
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0 or amount > store.MAX_AMOUNT:
        raise store.Invalid('Enter the estimate in whole rupees.')
    old = store.get_meta(c, ESTIMATE + lid, None)
    store.set_meta(c, ESTIMATE + lid, amount)
    store.hist(c, 'update', 'project_estimate', lid, lid, f'Construction estimate set to Rs {amount:,}', before={'estimate': old}, after={'estimate': amount}, source=source)
    return picture(c, lid)


# ---------------------------------------------------------------------------
# monthly payments that could get a reminder (existing Recurring entries feature)
# ---------------------------------------------------------------------------
def monthly_candidates(c, today=None):
    """Same item in the same register, paid in 2+ different months with similar amounts, and no
    recurring entry yet. Offered as a reminder; recurring entries never post by themselves."""
    import recurring
    today = today or datetime.date.today()
    have = {(r['ledger_id'], assist.item_key(r['description'])) for r in recurring.read(c)}
    groups = defaultdict(list)
    for r in c.execute("SELECT e.id,e.ledger_id,l.name ledger,e.date,e.description,e.amount,e.category FROM expenses e JOIN ledgers l ON l.id=e.ledger_id "
                       "WHERE e.direction='expense' ORDER BY e.date"):
        key = assist.item_key(r['description'])
        if key:
            groups[(r['ledger_id'], key)].append(dict(r))
    out = []
    for (lid, key), rows in groups.items():
        if (lid, key) in have:
            continue
        months = {}
        for r in rows:
            months[r['date'][:7]] = r                     # the last payment in each month
        if len(months) < 2:
            continue
        amounts = [r['amount'] for r in months.values()]
        mid = statistics.median(amounts)
        if not mid or any(abs(a - mid) > 0.25 * mid for a in amounts):
            continue                                      # amounts vary too much: not a fixed monthly payment
        last = rows[-1]
        day = round(statistics.median(int(r['date'][8:10]) for r in months.values()))
        out.append({'ledger_id': lid, 'ledger': last['ledger'], 'key': key, 'description': last['description'], 'category': last['category'],
                    'amount': last['amount'], 'day': max(1, min(28, day)), 'months': sorted(months)[-6:]})
    out.sort(key=lambda x: (-len(x['months']), -x['amount']))
    return out[:20]


def add_reminder(c, cand, source='desktop'):
    """Create a monthly entry in the existing Recurring feature (posts only when the owner confirms)."""
    import recurring
    if not isinstance(cand, dict):
        raise store.Invalid('Choose a payment.')
    lid = str(cand.get('ledger_id') or '')
    if not store.get_ledger(c, lid):
        raise store.Invalid('Register not found.')
    items = recurring.read(c)
    name = _text(cand.get('description'), 80, 'Name') or 'Monthly payment'
    base, n = name, 2
    while any(i['name'].casefold() == name.casefold() for i in items):
        name = f'{base} ({n})'; n += 1
    today = datetime.date.today()
    nxt = (today.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
    items.append({'name': name, 'ledger_id': lid, 'description': _text(cand.get('description'), 500, 'Description'),
                  'category': _text(cand.get('category') or 'Other', 200, 'Head') or 'Other', 'amount': int(cand.get('amount') or 0),
                  'day': int(cand.get('day') or 1), 'active': True, 'start_period': nxt.strftime('%Y-%m')})
    return recurring.save(c, items, source)
