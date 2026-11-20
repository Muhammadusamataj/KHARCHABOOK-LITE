"""Recurring expense templates (rent, salary): monthly schedule, explicit confirm only.

State is stored in app_meta (schema unchanged). Posting creates real expense
entries via the existing expense flow and is always recorded in History and
reversible (batch undo). Nothing is ever posted silently.
"""
import hashlib
import json
import uuid
from datetime import date

import store

KEY = 'recurring_entries'
LIMIT = 20
HISTORY_KEEP = 60


def _period(value=None):
    if value is None or value == '':
        value = date.today()
    elif isinstance(value, str):
        try:
            value = date.fromisoformat(value)
        except Exception as e:
            raise store.Invalid('Enter a valid date.') from e
    return value.strftime('%Y-%m')


def _month_label(period):
    try:
        y, m = period.split('-')
        return date(int(y), int(m), 1).strftime('%B %Y')
    except Exception:
        return period


def _text(value, limit, label):
    if not isinstance(value, str) or len(value) > limit:
        raise store.Invalid('Enter a valid ' + label + '.')
    return value.strip()


def _day(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 28:
        raise store.Invalid('Choose a day of the month from 1 to 28.')
    return value


def _posted(value):
    if value is None:
        return []
    if not isinstance(value, list):
        raise store.Invalid('Recurring history is not valid.')
    out = []
    for item in value:
        if not isinstance(item, dict):
            raise store.Invalid('Recurring history is not valid.')
        period = _text(item.get('period', ''), 7, 'month')
        try:
            date.fromisoformat(period + '-01')
        except Exception as e:
            raise store.Invalid('Recurring history is not valid.') from e
        rec = {'period': period}
        batch = item.get('batch')
        if batch is not None:
            rec['batch'] = _text(str(batch), 80, 'posting')
        exp_id = item.get('expense_id')
        if exp_id is not None:
            rec['expense_id'] = _text(str(exp_id), 80, 'entry')
        if item.get('skipped'):
            rec['skipped'] = True
        out.append(rec)
    return out[-HISTORY_KEEP:]


def clean(items):
    if items is None:
        items = []
    if not isinstance(items, list) or len(items) > LIMIT:
        raise store.Invalid('Keep up to 20 recurring entries.')
    out, ids, names = [], set(), set()
    for item in items:
        if not isinstance(item, dict):
            raise store.Invalid('Enter a valid recurring entry.')
        rid = item.get('id') or uuid.uuid4().hex
        rid = _text(str(rid), 40, 'recurring entry')
        if rid in ids:
            raise store.Invalid('Recurring entries must be distinct.')
        ids.add(rid)
        name = _text(item.get('name', ''), 80, 'name')
        if not name or name.casefold() in names:
            raise store.Invalid('Give each recurring entry a different name.')
        names.add(name.casefold())
        ledger_id = _text(item.get('ledger_id', ''), 80, 'register')
        description = _text(item.get('description', ''), 500, 'description')
        if not description:
            raise store.Invalid('Enter what this recurring entry is for.')
        category = _text(item.get('category', 'Other'), 200, 'category') or 'Other'
        amount = item.get('amount')
        if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0 or amount > store.MAX_AMOUNT:
            raise store.Invalid('Enter a valid amount.')
        day = _day(item.get('day', 1))
        active = item.get('active', True)
        if type(active) is not bool:
            raise store.Invalid('Recurring entry status is not valid.')
        start = item.get('start_period')
        if start is not None:
            start = _text(str(start), 7, 'start month')
            try:
                date.fromisoformat(start + '-01')
            except Exception as e:
                raise store.Invalid('Enter a valid start month.') from e
        out.append({
            'id': rid,
            'name': name,
            'ledger_id': ledger_id,
            'description': description,
            'category': category,
            'amount': amount,
            'day': day,
            'active': active,
            **({'start_period': start} if start else {}),
            'posted': _posted(item.get('posted')),
        })
    return out


def read(connection):
    return clean(store.get_meta(connection, KEY, []))


def state(connection):
    items = read(connection)
    encoded = json.dumps(items, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
    return {'items': items, 'revision': hashlib.sha256(encoded).hexdigest()}


def _find(items, rid):
    for item in items:
        if item['id'] == rid:
            return item
    return None


def _posted_periods(connection, item):
    periods = set()
    for p in item.get('posted', []):
        period = p.get('period')
        if not period:
            continue
        batch = p.get('batch')
        # A posted month becomes due again if its posting batch was undone.
        if batch and store.get_meta(connection, 'undone_batch:' + str(batch)):
            continue
        periods.add(period)
    return periods


def due(connection, today=None):
    period = _period(today)
    items = read(connection)
    out = []
    for item in items:
        if not item.get('active', True):
            continue
        if item.get('start_period') and period < item['start_period']:
            continue
        if period in _posted_periods(connection, item):
            continue
        ledger = store.get_ledger(connection, item['ledger_id'])
        if not ledger:
            continue
        out.append({
            'id': item['id'],
            'name': item['name'],
            'ledger_id': item['ledger_id'],
            'ledger_name': ledger['name'],
            'ledger_type': ledger.get('type', 'general'),
            'description': item['description'],
            'category': item['category'],
            'amount': item['amount'],
            'day': item['day'],
            'period': period,
            'period_label': _month_label(period),
        })
    out.sort(key=lambda x: (x.get('day', 1), (x.get('name') or '').casefold()))
    return out


def _record_post(connection, rid, period, batch, expense_id, source):
    items = read(connection)
    item = _find(items, rid)
    if not item:
        raise store.Invalid('This recurring entry no longer exists.')
    if period in _posted_periods(connection, item):
        return None
    posted = [p for p in item.get('posted', []) if not (p.get('period') == period and p.get('batch') == batch)]
    posted.append({'period': period, 'batch': batch, 'expense_id': expense_id})
    item['posted'] = posted[-HISTORY_KEEP:]
    store.set_meta(connection, KEY, items)
    store.hist(connection, 'recurring_post', 'recurring', rid, item['ledger_id'],
               item['name'] + ' posted for ' + _month_label(period),
               after={'period': period, 'batch': batch, 'expense_id': expense_id}, source=source)
    return batch


def post(connection, rid, period=None, source='desktop'):
    period = _period(period + '-01' if period and len(period) == 7 else period)
    items = read(connection)
    item = _find(items, rid)
    if not item:
        raise store.Invalid('This recurring entry no longer exists.')
    if not item.get('active', True):
        raise store.Invalid('This recurring entry is turned off.')
    if item.get('start_period') and period < item['start_period']:
        raise store.Invalid('This month is before the start month.')
    if period in _posted_periods(connection, item):
        raise store.Invalid('This month is already posted for this recurring entry.')
    ledger = store.get_ledger(connection, item['ledger_id'])
    if not ledger:
        raise store.Invalid('Choose a register for this recurring entry.')
    day = min(item.get('day', 1), 28)
    entry_date = period + '-' + str(day).zfill(2)
    batch = 'recur-' + uuid.uuid4().hex[:10]
    data = {
        'ledger_id': item['ledger_id'],
        'date': entry_date,
        'voucher': '',
        'description': item['description'],
        'category': item.get('category') or 'Other',
        'amount': item['amount'],
        'direction': 'expense',
        'qty': 1,
        'unit': '',
    }
    eid = store.add_expense(connection, data, source, batch=batch)
    _record_post(connection, rid, period, batch, eid, source)
    return {'id': eid, 'batch': batch, 'period': period, 'period_label': _month_label(period),
            'ledger_id': item['ledger_id'], 'name': item['name'],
            'ledger_name': ledger['name'], 'amount': item['amount']}


def skip(connection, rid, period=None, source='desktop'):
    period = _period(period + '-01' if period and len(period) == 7 else period)
    items = read(connection)
    item = _find(items, rid)
    if not item:
        raise store.Invalid('This recurring entry no longer exists.')
    if period in _posted_periods(connection, item):
        return {'skipped': True, 'period': period, 'period_label': _month_label(period)}
    item.setdefault('posted', []).append({'period': period, 'skipped': True})
    item['posted'] = item['posted'][-HISTORY_KEEP:]
    store.set_meta(connection, KEY, items)
    store.hist(connection, 'recurring_skip', 'recurring', rid, item['ledger_id'],
               item['name'] + ' skipped for ' + _month_label(period),
               after={'period': period, 'skipped': True}, source=source)
    return {'skipped': True, 'period': period, 'period_label': _month_label(period)}


def merge_plan(current, incoming, ledger_map=None):
    """Plan which recurring entries can be added from an incoming backup.

    When ledger_map (from backup.plan_merge) is provided, incoming ledger ids are
    mapped to this computer's registers. Entries whose register cannot be resolved
    safely are skipped.
    """
    try:
        existing, source = read(current), read(incoming)
    except store.Invalid:
        return {'add': [], 'conflicts': [], 'at_limit': 0, 'unreadable': True}
    local_ids = {t['id'] for t in existing}
    local_names = {t['name'].casefold(): t for t in existing}
    add, conflicts = [], []
    for item in source:
        if item['id'] in local_ids:
            continue
        raw_lid = item.get('ledger_id')
        target_lid = raw_lid
        if ledger_map is not None:
            if raw_lid not in ledger_map:
                continue
            target_lid = ledger_map.get(raw_lid)
            if target_lid is None:
                # Register is new/deleted_here in the backup; it may be created during merge.
                target_lid = raw_lid
            elif target_lid != raw_lid and not store.get_ledger(current, target_lid):
                # Mapped to a different local register that does not exist.
                continue
        candidate = {**item, 'ledger_id': target_lid}
        match = local_names.get(item['name'].casefold())
        if match is None:
            add.append(candidate)
        elif (match.get('ledger_id') == target_lid and match.get('amount') == item.get('amount')
              and match.get('description') == item.get('description')
              and match.get('day') == candidate.get('day')
              and match.get('category') == candidate.get('category')
              and bool(match.get('active', True)) == bool(candidate.get('active', True))):
            continue
        else:
            conflicts.append(item['name'])
    available = LIMIT - len(existing)
    return {'add': add[:available], 'conflicts': conflicts,
            'at_limit': max(0, len(add) - available), 'unreadable': False}


def save(connection, items, source='desktop'):
    """Replace the full recurring list (validated). Records History only for the set as a whole."""
    before = read(connection)
    cleaned = clean(items)
    if cleaned == before:
        return state(connection)
    store.set_meta(connection, KEY, cleaned)
    store.hist(connection, 'recurring_save', 'recurring', KEY, None,
               'Recurring entries updated', before={'count': len(before)}, after={'count': len(cleaned)}, source=source)
    return state(connection)


def checks(connection, today=None):
    items = due(connection, today=today)
    return {'count': len(items), 'items': items}
