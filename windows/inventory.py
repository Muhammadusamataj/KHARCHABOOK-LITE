"""Simple stock count (inventory) - material in/used/left per register.

Additive, schema unchanged (stored in app_meta). No avg/FIFO costing, no
accounting posting. Movements can optionally link to existing expense entries.
"""
import hashlib, json, uuid
from datetime import date

import store

KEY = 'inventory_stock_v1'
LIMIT_ITEMS = 200
LIMIT_MOVES = 500


def _text(value, limit, label, required=False):
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise store.Invalid('Enter a valid ' + label + '.')
    return value.strip()


def _qty(value, label, allow_zero=False):
    try:
        if isinstance(value, bool) or value in (None, ''):
            raise ValueError()
        q = float(value)
    except Exception as e:
        raise store.Invalid('Enter a valid ' + label + '.') from e
    if not (q >= 0 if allow_zero else q > 0) or q > 999999999:
        raise store.Invalid('Enter a valid ' + label + '.')
    # store as number with up to 3 decimals, trim noise
    return round(q + 1e-12, 3)


def _move_date(value):
    if value in (None, ''):
        return date.today().isoformat()
    try:
        return date.fromisoformat(str(value)).isoformat()
    except Exception as e:
        raise store.Invalid('Enter a valid date.') from e


def _clean(conn, ledger_id, raw, stored=False):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    raw = raw if isinstance(raw, dict) else {}
    items_in = raw.get('items') or []
    if not isinstance(items_in, list) or len(items_in) > LIMIT_ITEMS:
        raise store.Invalid('Too many stock items.')
    seen = set()
    items = []
    for it in items_in:
        if not isinstance(it, dict):
            raise store.Invalid('Invalid stock item.')
        iid = _text(it.get('id') or uuid.uuid4().hex, 40, 'item id', required=True)
        if iid in seen:
            raise store.Invalid('Duplicate stock item.')
        seen.add(iid)
        name = _text(it.get('name'), 120, 'item name', required=True)
        unit = _text(it.get('unit'), 30, 'unit')
        moves_in = it.get('moves') or []
        if not isinstance(moves_in, list) or len(moves_in) > LIMIT_MOVES:
            raise store.Invalid('Too many stock movements for ' + name + '.')
        moves = []
        for mv in moves_in:
            if not isinstance(mv, dict):
                raise store.Invalid('Invalid stock movement.')
            mid = _text(mv.get('id') or uuid.uuid4().hex, 40, 'movement id', required=True)
            kind = _text(mv.get('kind'), 10, 'movement type', required=True).lower()
            if kind not in ('in', 'used', 'adjust'):
                raise store.Invalid('Movement type must be In, Used, or Adjust.')
            qty = _qty(mv.get('qty'), 'quantity')
            mdate = _move_date(mv.get('date'))
            note = _text(mv.get('note'), 200, 'note')
            expense_id = _text(mv.get('expense_id'), 40, 'linked entry')
            link_missing = _text(mv.get('link_missing') or '', 40, 'missing linked entry')
            if expense_id:
                row = conn.execute('SELECT id, ledger_id FROM expenses WHERE id=?', (expense_id,)).fetchone()
                if row and row['ledger_id'] != ledger_id and not stored:
                    raise store.Invalid('Linked entry was not found in this register.')
                if not row or row['ledger_id'] != ledger_id:
                    # The linked entry was deleted or moved after the movement was saved.
                    # Keep the stock movement and remember the old link; never drop data.
                    link_missing, expense_id = expense_id, ''
            move = {'id': mid, 'kind': kind, 'qty': qty, 'date': mdate, 'note': note, 'expense_id': expense_id}
            if link_missing and not expense_id:
                move['link_missing'] = link_missing
            moves.append(move)
        items.append({'id': iid, 'name': name, 'unit': unit, 'moves': moves})
    return {'ledger_id': ledger_id, 'items': items}


def _load(conn, ledger_id):
    raw = store.get_meta(conn, KEY, {})
    data = raw.get(ledger_id) if isinstance(raw, dict) else None
    if not isinstance(data, dict):
        data = {'items': []}
    # A deleted linked entry no longer makes the whole register look empty (see _clean).
    # If stored data still cannot be read, report it instead of showing an empty list:
    # saving over an unreadable record would erase the owner's stock history.
    try:
        return _clean(conn, ledger_id, data, stored=True)
    except Exception:
        return {'ledger_id': ledger_id, 'items': [], 'load_error': True}


def _revision(data):
    enc = json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(enc).hexdigest()[:16]


def state(conn, ledger_id):
    ledger_id = _text(ledger_id, 40, 'register', required=True)
    data = _load(conn, ledger_id)
    items = []
    for it in data['items']:
        in_qty = sum(m['qty'] for m in it['moves'] if m['kind'] == 'in')
        used_qty = sum(m['qty'] for m in it['moves'] if m['kind'] == 'used')
        adjust_qty = sum(m['qty'] for m in it['moves'] if m['kind'] == 'adjust')
        left_qty = round(in_qty - used_qty + adjust_qty + 1e-12, 3)
        items.append({**it, 'in_qty': in_qty, 'used_qty': used_qty, 'adjust_qty': adjust_qty, 'left_qty': left_qty})
    out = {'ledger_id': ledger_id, 'items': items, 'revision': _revision(data)}
    if data.get('load_error'):
        out['load_error'] = True
    return out


def save(conn, ledger_id, payload, source='desktop'):
    ledger_id = _text(ledger_id, 40, 'register', required=True)
    if not isinstance(payload, dict):
        raise store.Invalid('Invalid stock data.')
    if _load(conn, ledger_id).get('load_error'):
        raise store.Invalid('Saved stock data for this register could not be read, so it was not changed. '
                            'Restore a backup or ask for help before editing stock here.')
    cur = state(conn, ledger_id)
    if cur['items'] or payload.get('revision') not in (None, ''):   # existing records: a save must say which version it replaces
        if str(payload.get('revision') or '') != cur['revision']:
            raise store.Invalid('Stock data changed or this page is out of date. Reload and try again.')
    data = _clean(conn, ledger_id, payload)
    raw = store.get_meta(conn, KEY, {})
    if not isinstance(raw, dict):
        raw = {}
    before = raw.get(ledger_id)
    raw[ledger_id] = {'items': data['items']}
    store.set_meta(conn, KEY, raw)
    after_state = state(conn, ledger_id)
    store.hist(conn, 'inventory.save', 'inventory', ledger_id, ledger_id,
              f"Stock updated ({len(after_state['items'])} items)", before=before, after={'items': data['items']}, source=source)
    return after_state
