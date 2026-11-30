"""Plot purchasing and usage. Stock movements never post to the cash ledger."""
import hashlib
import json
import re
import uuid
from collections import defaultdict
from datetime import date as calendar_date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from graphlib import TopologicalSorter

import store


KEY = 'construction_stock:'
STAGES = {
    'Foundation': ['Excavation', 'Lean / PCC', 'Raft', 'DPC', 'Backfilling'],
    'Grey Structure': ['Brick Work', 'Columns', 'Beams', 'Slab / Roof', 'Stairs'],
    'Finishing': ['Plaster', 'Flooring / Tiles', 'Plumbing', 'Electrical', 'Paint', 'Doors / Windows'],
}
ITEMS = ('Cement', 'Steel', 'Bricks', 'Gera', 'Crush', 'Rait')
LABOUR = ('Mistri', 'Mazdoor', 'Steel fixing', 'Shuttering', 'Plumber', 'Electrician', 'Painter')
ALIASES = {'sand': 'rait', 'sariya': 'steel', 'saria': 'steel', 'brick': 'bricks', 'eent': 'bricks'}
UNITS = {'bags': 'bag', 'dumpers': 'dumper', 'tons': 'ton', 'tonne': 'ton',
          'tonnes': 'ton', 'bricks': 'brick', 'lengths': 'length', 'trucks': 'truck'}
RATE_FIELDS = ('grade', 'size', 'delivery_terms')

TABLES = {
    'orders': ('expense_id', 'bill_id'),
    'work': ('expense_id', 'bill_id'),
    'movements': ('order_id', 'destination', 'origin_plot', 'origin_receipt_id', 'transfer_id', 'mix_id', 'count_id'),
    'stages': (),
    'measurements': (),
    'items': (),
    'quotes': (),
}
LINKS = {
    'expense_id': 'expenses', 'bill_id': 'payable_bills', 'order_id': 'construction_orders',
    'destination': 'ledgers', 'origin_plot': 'ledgers', 'origin_receipt_id': 'construction_movements',
    'transfer_id': 'construction_movements', 'mix_id': 'construction_movements', 'count_id': 'construction_movements',
}


def migrate(c):
    """Migrate the development prototype, preserving IDs and same-day insertion order."""
    for name, links in TABLES.items():
        table = 'construction_' + name
        foreign = ''.join(f', {key} TEXT REFERENCES {LINKS[key]}(id) DEFERRABLE INITIALLY DEFERRED'
                          for key in links)
        c.execute(f"""CREATE TABLE IF NOT EXISTS {table} (
            id TEXT PRIMARY KEY NOT NULL, ledger_id TEXT NOT NULL REFERENCES ledgers(id),
            details TEXT NOT NULL {foreign})""")
        c.execute(f'CREATE INDEX IF NOT EXISTS idx_{table}_ledger ON {table}(ledger_id)')
        for key in ('expense_id', 'bill_id'):
            if key in links:
                c.execute(f'CREATE INDEX IF NOT EXISTS idx_{table}_{key} ON {table}({key})')
    c.execute("""CREATE TABLE IF NOT EXISTS construction_parts (
        movement_id TEXT NOT NULL REFERENCES construction_movements(id) ON DELETE CASCADE,
        ordinal INTEGER NOT NULL, receipt_id TEXT NOT NULL REFERENCES construction_movements(id),
        quantity TEXT NOT NULL, cost INTEGER, PRIMARY KEY (movement_id, ordinal))""")
    c.execute("""CREATE TABLE IF NOT EXISTS construction_operations (
        id TEXT PRIMARY KEY NOT NULL, ledger_id TEXT NOT NULL REFERENCES ledgers(id),
        fingerprint TEXT NOT NULL, expense_id TEXT REFERENCES expenses(id), expense_request TEXT)""")
    for table, link, fields in (
        ('expenses', 'expense_id', ('ledger_id', 'amount', 'date', 'qty', 'rate', 'unit', 'direction')),
        ('payable_bills', 'bill_id', ('ledger_id', 'amount', 'invoice_date', 'archived_at')),
    ):
        changed = ' OR '.join(f'OLD.{field} IS NOT NEW.{field}' for field in fields)
        c.execute(f"""CREATE TRIGGER IF NOT EXISTS protect_construction_{table} BEFORE UPDATE OF {','.join(fields)} ON {table}
            WHEN ({changed}) AND (
                EXISTS (SELECT 1 FROM construction_orders WHERE {link}=OLD.id)
                OR EXISTS (SELECT 1 FROM construction_work WHERE {link}=OLD.id))
            BEGIN SELECT RAISE(ABORT, 'This purchase is linked to construction costing'); END""")
    rows = list(c.execute("SELECT key,value FROM app_meta WHERE key GLOB 'construction_stock:*' ORDER BY key"))
    for key, value in rows:
        suffix = key[len(KEY):]
        if ':' not in suffix:
            data = json.loads(value)
            for stage in data.get('stages', []):
                stage['id'] = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps([suffix, stage], sort_keys=True)).hex
            _save(c, suffix, data)
        elif suffix.startswith('op:'):
            fingerprint = json.loads(value)
            lid, _ = json.loads(fingerprint)
            c.execute('INSERT INTO construction_operations VALUES (?,?,?,NULL,NULL)',
                      (suffix[3:], lid, fingerprint))
        elif not suffix.startswith('expense:'):
            raise store.Invalid('Unknown construction record in the upgrade database.')
    for key, value in rows:
        if key.startswith(KEY + 'expense:'):
            replay = json.loads(value)
            save_expense_replay(c, key[len(KEY + 'expense:'):], replay['id'], replay['request'])
    c.executemany('DELETE FROM app_meta WHERE key=?', [(row['key'],) for row in rows])


def _save(c, lid, data):
    for name, links in TABLES.items():
        table = 'construction_' + name
        fields = ('id', 'ledger_id', 'details', *links)
        values = ','.join('?' for _ in fields)
        updates = ','.join(f'{key}=excluded.{key}' for key in fields[2:])
        for row in data.get(name, ()):
            details = {key: val for key, val in row.items() if key not in ('id', 'parts') and key not in links}
            # Explicit nulls are significant to the API and to equality after Restore.
            details.update({key: None for key in links if key in row and row[key] is None})
            args = (row['id'], lid, json.dumps(details, sort_keys=True), *(row.get(key) for key in links))
            old = c.execute(f'SELECT {",".join(fields)} FROM {table} WHERE id=?', (row['id'],)).fetchone()
            if old is not None and old['ledger_id'] != lid:
                raise store.Invalid('A construction record ID already belongs to another Plot.')
            if old is None or tuple(old) != args:
                c.execute(f'INSERT INTO {table} VALUES ({values}) ON CONFLICT(id) DO UPDATE SET {updates}', args)
            if name == 'movements' and 'parts' in row:
                parts = [(part['receipt_id'], part['quantity'], part['cost']) for part in row['parts']]
                saved = c.execute('SELECT receipt_id,quantity,cost FROM construction_parts '
                                  'WHERE movement_id=? ORDER BY ordinal', (row['id'],))
                if [tuple(part) for part in saved] != parts:
                    c.execute('DELETE FROM construction_parts WHERE movement_id=?', (row['id'],))
                    c.executemany('INSERT INTO construction_parts VALUES (?,?,?,?,?)',
                                  [(row['id'], ordinal, *part) for ordinal, part in enumerate(parts)])


def expense_replay(c, operation):
    row = c.execute('SELECT expense_id,expense_request FROM construction_operations WHERE id=?',
                    (operation,)).fetchone()
    if row and row['expense_request'] is not None:
        return {'id': row['expense_id'], 'request': json.loads(row['expense_request'])}


def save_expense_replay(c, operation, eid, request):
    result = c.execute('UPDATE construction_operations SET expense_id=?, expense_request=? WHERE id=?',
                       (eid, json.dumps(request, sort_keys=True), operation))
    if result.rowcount != 1:
        raise store.Invalid('Construction expense is missing its operation record.')


def has_records(c, lid):
    return any(c.execute(f'SELECT 1 FROM construction_{name} WHERE ledger_id=? LIMIT 1', (lid,)).fetchone()
               for name in (*TABLES, 'operations'))


def _plot_ids(c):
    return [row[0] for row in c.execute(' UNION '.join(
        f'SELECT ledger_id FROM construction_{name}' for name in (*TABLES, 'operations')))]


def verify(c):
    for name in (*TABLES, 'operations', 'parts'):
        if c.execute(f'PRAGMA foreign_key_check(construction_{name})').fetchone():
            raise store.Invalid('The backup is missing a linked construction record.')
    for lid in _plot_ids(c):
        data = _project(c, lid)
        _availability(data)
        _lots(data)
        _verify_transfers(c, lid, data)


def backup_summary(c):
    return {'plots': len(_plot_ids(c)),
            'linked_bills': c.execute(
                'SELECT COUNT(*) FROM (SELECT bill_id FROM construction_orders WHERE bill_id IS NOT NULL '
                'UNION SELECT bill_id FROM construction_work WHERE bill_id IS NOT NULL)').fetchone()[0]}


def _verify_transfers(c, lid, data):
    for movement in data['movements']:
        if movement['kind'] != 'transfer':
            continue
        receipts = _project(c, movement['destination'])['movements']
        actual = sorted((r['origin_receipt_id'], r['quantity'], r['cost']) for r in receipts
                        if r.get('transfer_id') == movement['id'] and r.get('origin_plot') == lid)
        expected = sorted((p['receipt_id'], p['quantity'], p['cost']) for p in movement['parts'])
        if actual != expected:
            raise store.Invalid('A Plot transfer is missing its matching quantities or carrying cost.')


def merge(c, incoming, ledger_map, batch, source):
    """Bring in an intact timeline or its continuation; reject diverged stock histories."""
    if not store.cols(incoming, 'construction_operations'):
        return 0
    additions = 0
    plots = _plot_ids(incoming)
    for lid in plots:
        if ledger_map.get(lid) != lid:
            raise store.Invalid('Linked construction stock needs the original Plot ID. A name match is not safe.')
        remote, local = _project(incoming, lid), _project(c, lid)
        for name, rows in remote.items():
            overlap = min(len(rows), len(local[name]))
            if rows[:overlap] != local[name][:overlap]:
                raise store.Invalid('Construction histories differ for this Plot. Merge stopped without changing either timeline.')
        for name in ('orders', 'work'):
            for row in remote[name]:
                _verify_purchase_links(c, incoming, lid, row)
        additions += sum(max(0, len(rows) - len(local[name])) for name, rows in remote.items())
        _save(c, lid, remote)
        _availability(_project(c, lid))
        _lots(_project(c, lid))

    for row in incoming.execute('SELECT * FROM construction_operations ORDER BY rowid'):
        existing = c.execute('SELECT * FROM construction_operations WHERE id=?', (row['id'],)).fetchone()
        if existing is not None and tuple(existing) != tuple(row):
            raise store.Invalid('A construction retry ID has different details in this backup.')
        if existing is None:
            c.execute('INSERT INTO construction_operations VALUES (?,?,?,?,?)', tuple(row))
            additions += 1

    if additions:
        verify(c)
        for row in incoming.execute("""SELECT entity_id, ledger_id, action, summary, before, after, at, source
                                       FROM history WHERE entity='construction' ORDER BY id"""):
            if not c.execute("""SELECT 1 FROM history WHERE entity='construction' AND entity_id IS ?
                                AND ledger_id IS ? AND action=? AND before IS ? AND after IS ?""",
                             (row['entity_id'], row['ledger_id'], row['action'], row['before'], row['after'])).fetchone():
                c.execute("""INSERT INTO history(entity,entity_id,ledger_id,action,summary,before,after,at,source)
                             VALUES ('construction',?,?,?,?,?,?,?,?)""", tuple(row))
        store.hist(c, 'import', 'construction', batch, None, 'Linked construction stock merged',
                   after={'linked_rows_and_operations_added': additions}, batch=batch, source=source)
    return additions


def _verify_purchase_links(c, incoming, lid, row):
    if row.get('expense_id'):
        original = store.get_expense(incoming, row['expense_id'])
        target = store.get_expense(c, row['expense_id'])
        fields = ('ledger_id', 'amount', 'date', 'direction', 'qty', 'rate', 'unit', 'rate_basis', 'discount')
        if not original or not target or target['ledger_id'] != lid or any(target[k] != original[k] for k in fields):
            raise store.Invalid('A linked construction expense could not be matched exactly. Merge stopped without changes.')
    if row.get('bill_id'):
        bill = (lid, row['bill_id'])
        sql = 'SELECT amount,revision,archived_at FROM payable_bills WHERE ledger_id=? AND id=?'
        original, target = incoming.execute(sql, bill).fetchone(), c.execute(sql, bill).fetchone()
        links = 'SELECT * FROM payable_settlements WHERE bill_id=? ORDER BY id'
        if (not original or not target or tuple(original) != tuple(target)
                or list(incoming.execute(links, (bill[1],))) != list(c.execute(links, (bill[1],)))):
            raise store.Invalid('A linked supplier bill or settlement could not be matched. Include the bills and their payments in Merge.')


def _text(data, name, limit=120):
    value = data.get(name, '')
    if not isinstance(value, str) or len(value.strip()) > limit:
        raise store.Invalid('Invalid ' + name + '.')
    return ' '.join(value.split())


def _number(data, name, minimum=Decimal('0.001')):
    try:
        value = Decimal(str(data.get(name)))
        if not value.is_finite() or not minimum <= value <= 10**12 or value != value.quantize(Decimal('.001')):
            raise ValueError()
    except (InvalidOperation, ValueError):
        raise store.Invalid(f'Enter a valid {name} (up to three decimal places).') from None
    return value


def _round(value):
    return int(value.quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def _qty(value):
    return Decimal(str(value))


def _stock_key(row):
    return tuple(row[field].casefold() for field in ('item', 'unit', 'specification'))


def _project(c, lid):
    ledger = store.get_ledger(c, lid)
    if not ledger or ledger['type'] != 'plot':
        raise store.Invalid('Choose a Plot register.')
    data = {}
    for name, links in TABLES.items():
        data[name] = [
            {'id': row['id'], **json.loads(row['details']),
             **{key: row[key] for key in links if row[key] is not None}}
            for row in c.execute(f'SELECT * FROM construction_{name} WHERE ledger_id=? ORDER BY rowid', (lid,))
        ]
    movements = {row['id']: row for row in data['movements']}
    for row in c.execute("""SELECT p.movement_id,p.receipt_id,p.quantity,p.cost
                           FROM construction_parts p JOIN construction_movements m ON m.id=p.movement_id
                           WHERE m.ledger_id=? ORDER BY p.movement_id,p.ordinal""", (lid,)):
        movements[row['movement_id']].setdefault('parts', []).append(
            {key: row[key] for key in ('receipt_id', 'quantity', 'cost')})
    return data


def _stage(data):
    stage, substage = _text(data, 'stage'), _text(data, 'substage')
    if not stage or not substage:
        raise store.Invalid('Choose a stage and sub-stage.')
    return {'stage': stage, 'substage': substage}


def _stage_key(row):
    return (row.get('stage') or '').casefold(), (row.get('substage') or '').casefold()


def _completion(data):
    return {_stage_key(row): row for row in data['stages'] if row.get('kind') in ('stage_complete', 'stage_reopen')}


def _measurement(payload, event):
    row = {**event, **_stage(payload), 'item': _text(payload, 'item'),
           'unit': _text(payload, 'unit', 30), 'quantity': str(_number(payload, 'quantity'))}
    if not row['item'] or not row['unit']:
        raise store.Invalid('Enter what was measured and its unit.')
    return row

def _material(data):
    item = _text(data, 'item')
    unit = _text(data, 'unit', 30).casefold()
    if not item or not unit:
        raise store.Invalid('Enter the item and unit.')
    material = {'item': ALIASES.get(item.casefold(), item).title(), 'unit': UNITS.get(unit, unit),
                'specification': _text(data, 'specification', 300)}
    details = {field: _text(data, field, 90) for field in RATE_FIELDS}
    if any(details.values()):
        material.update(details)
        material['specification'] = ' · '.join(f'{label}: {details[key]}' for key, label in
                                               zip(RATE_FIELDS, ('Grade', 'Size', 'Delivery'))
                                               if details[key])
    return material


def _material_fields(row):
    return {key: row[key] for key in ('item', 'unit', 'specification', *RATE_FIELDS) if key in row}


def _material_quantity(data, minimum=Decimal('0.001')):
    material = _material(data)
    quantity = _number(data, 'quantity', minimum)
    if material['item'] == 'Steel':
        if material['unit'] == 'ton':
            quantity *= 1000
            material['unit'] = 'kg'
        if material['unit'] != 'kg':
            raise store.Invalid('Enter the actual steel weight in kg or metric tons.')
    return material, quantity


def _linked_expense(c, lid, eid):
    expense = store.get_expense(c, eid) if eid else None
    if not expense or expense['ledger_id'] != lid or expense['direction'] != 'expense' or expense.get('plot_acquisition'):
        raise store.Invalid('Choose an expense from this Plot register.')
    if c.execute('SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL', (eid,)).fetchone():
        raise store.Invalid('This is a supplier bill payment. Link the full bill to construction instead.')
    if c.execute('SELECT 1 FROM advances WHERE expense_id=? AND reverses_id IS NULL', (eid,)).fetchone():
        raise store.Invalid('This is a contractor advance. Link the actual work cost when confirmed.')
    return expense


def protects_expense(c, lid, eid):
    return _has_link(c, lid, 'expense_id', eid)


def protects_bill(c, lid, bill_id):
    return _has_link(c, lid, 'bill_id', bill_id)


def _has_link(c, lid, column, value):
    return any(c.execute(f'SELECT 1 FROM construction_{name} WHERE {column}=? AND ledger_id=?',
                         (value, lid)).fetchone() for name in ('orders', 'work'))


def _lots(data):
    lots = {}
    for movement in sorted(data['movements'], key=lambda row: row['date']):
        if movement['kind'] == 'receive':
            lots[movement['id']] = {**movement, 'left': _qty(movement['quantity']), 'allocated': 0}
        for part in movement.get('parts', ()):
            lot = lots.get(part['receipt_id'])
            take = _qty(part['quantity'])
            if lot is None or take > lot['left']:
                missing = take - (lot['left'] if lot is not None else 0)
                label = movement.get('substage') or movement['kind']
                raise store.Invalid(f'{label} on {movement["date"]}: {missing} {movement["unit"]} short in the recorded batch.')
            lot['left'] -= take
            lot['allocated'] += part['cost'] or 0
    return lots


def _availability(data, corrected_receipt=None):
    """Validate the timeline, including reservations and fixed receipt allocations."""
    balances, reservations = {}, {}
    adjusted = {row['count_id'] for row in data['movements'] if row.get('count_id')} if corrected_receipt else set()
    corrected_material = None
    for row in sorted(data['movements'], key=lambda r: r['date']):
        key = _stock_key(row)
        on_site = balances.get(key, Decimal(0))
        qty = _qty(row['quantity'])
        stage = _stage_key(row)
        book = reservations.setdefault(key, {})
        kind = row['kind']
        if corrected_receipt and row['id'] == corrected_receipt:
            corrected_material = key
        if kind == 'receive' and not row.get('mix_id'):
            on_site += qty
        elif kind == 'reserve':
            book[stage] = book.get(stage, Decimal(0)) + qty
        elif kind == 'release':
            held = book.get(stage, Decimal(0))
            if qty > held:
                raise store.Invalid(f'{row["substage"]} has only {held} {row["unit"]} reserved on {row["date"]}.')
            book[stage] = held - qty
        elif kind in ('issue', 'return', 'waste', 'transfer', 'count_loss'):
            on_site -= qty
            if kind == 'issue':
                book[stage] = max(Decimal(0), book.get(stage, Decimal(0)) - qty)
        elif kind == 'count' and key == corrected_material and qty - on_site != _qty(row['difference']):
            if row['id'] in adjusted:
                raise store.Invalid(f'This changes the basis of the confirmed {row["item"]} stock adjustment on {row["date"]}. Review the original delivery and count together.')
            row.update(expected=str(on_site), difference=str(qty - on_site))
        reserved = sum(book.values(), Decimal(0))
        if reserved > on_site:
            raise store.Invalid(f'{row.get("substage") or kind} on {row["date"]}: {reserved - on_site} {row["unit"]} short after existing reservations.')
        balances[key] = on_site
    return balances, reservations


def _report(data):
    totals = {}
    completion = _completion(data)
    for row in [*data['work'], *(m for m in data['movements'] if m['kind'] == 'issue'), *completion.values()]:
        key = _stage_key(row)
        if not all(key):
            continue
        group = totals.setdefault(key, {'stage': row['stage'], 'substage': row['substage'], 'known_cost': 0,
                                        'unpriced_lines': 0, 'lines': [], 'breakdown': {
                                            label: 0 for label in ('Stock issued', 'Direct material', 'Labour', 'Transport', 'Services')}})
        if row['kind'] in ('stage_complete', 'stage_reopen'):
            continue
        category = {'issue': 'Stock issued', 'direct': 'Direct material', 'labour': 'Labour',
                    'transport': 'Transport', 'service': 'Services'}[row['kind']]
        known = row.get('cost')
        if row.get('cost') is None:
            group['unpriced_lines'] += 1
            known = sum(part['cost'] or 0 for part in row.get('parts', ()))
        group['known_cost'] += known
        group['breakdown'][category] += known
        group['lines'].append(row)
    for key, group in totals.items():
        closed = completion.get(key, {})
        group['completed_on'] = closed['date'] if closed.get('kind') == 'stage_complete' else None
        quantities = {}
        for row in group['lines']:
            if 'quantity' in row:
                material_key = _stock_key(row)
                quantities[material_key] = quantities.get(material_key, Decimal(0)) + _qty(row['quantity'])
        group['quantities'] = [{'item': item, 'unit': unit, 'specification': spec, 'quantity': str(qty)}
                                for (item, unit, spec), qty in quantities.items()]
        measurements = {}
        for row in data['measurements']:
            if _stage_key(row) == key:
                measurement_key = row['item'].casefold(), row['unit'].casefold()
                measurements[measurement_key] = measurements.get(measurement_key, Decimal(0)) + _qty(row['quantity'])
        group['work_unit_costs'] = [
            {'item': item, 'unit': unit, 'quantity': str(qty),
             'cost_per_unit': None if group['unpriced_lines'] else _rate(group['known_cost'], qty)}
            for (item, unit), qty in measurements.items()]
    return list(totals.values())


def _rate(value, quantity):
    return str((Decimal(value) / _qty(quantity)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP))


def _rate_history(rates):
    previous = {}
    for row in sorted(rates, key=lambda r: r.get('last_received') or r['date']):
        details = tuple(row.get(field, '').casefold() for field in RATE_FIELDS)
        if any(details) and not all(details):
            continue
        key = (*_stock_key(row)[:2], details) if all(details) else _stock_key(row)
        latest, prior_purchase = previous.get(key, (None, None))
        same_purchase = latest and latest.get('purchase_id', latest['id']) == row.get('purchase_id', row['id'])
        prior = prior_purchase if same_purchase else latest
        if key[2] and prior:
            old = Decimal(prior['display_unit_rate'])
            delta = Decimal(row['display_unit_rate']) - old
            row['previous_rate'] = {'date': prior.get('last_received') or prior['date'],
                                    'landed_rate': str(old), 'base_rate': prior['display_base_rate'],
                                    'supplier': prior.get('supplier', ''), 'voucher': prior.get('voucher', ''),
                                    'difference': str(delta), 'percent': _rate(delta * 100, old) if old else None}
        previous[key] = row, prior
    return rates


def state(c, lid):
    data = _project(c, lid)
    orders = []
    balances = {}
    lots = _lots(data)
    _, reservations = _availability(data)
    for lot in lots.values():
        key = _stock_key(lot)
        row = balances.setdefault(key, {**_material_fields(lot), 'available': Decimal(0)})
        row['available'] += lot['left']
    for key, row in balances.items():
        row['reserved'] = sum(reservations.get(key, {}).values(), Decimal(0))
        row['free'] = row['available'] - row['reserved']
    for order in data['orders']:
        deliveries = [m for m in data['movements'] if m.get('order_id') == order['id']]
        received = sum((_qty(m['quantity']) for m in deliveries), Decimal(0))
        pending = _qty(order['quantity']) - received
        payment = 'No payment recorded here'
        payment_status = 'unrecorded'
        if order.get('expense_id'):
            payment = 'Paid expense'
            payment_status = 'paid'
        elif order.get('bill_id'):
            import payables
            bill = payables.get_bill(c, lid, order['bill_id'])
            payment_status = bill['status']
            if payment_status == 'partial' and not received:
                payment_status = 'advance'
            labels = {'advance': 'Advance', 'partial': 'Part-paid', 'paid': 'Paid', 'unpaid': 'Unpaid'}
            payment = (f'{labels[payment_status]} · paid Rs {bill["paid"]:,} · outstanding Rs {bill["outstanding"]:,}'
                       if payment_status in labels else 'Payment needs review')
        orders.append({**order, 'received': str(received), 'pending': str(pending), 'payment': payment,
                        'payment_status': payment_status,
                        'delivery_status': 'Booked only' if not received else 'Partly received' if pending else 'Fully received',
                        'last_received': max((r['date'] for r in deliveries), default=None),
                        'unit_rate': _rate(order['cost'], order['quantity']) if order['cost'] is not None else None})
    linked = {r.get('expense_id') for r in data['orders'] + data['work']}
    expenses = []
    acquisitions = store.acquisition_ids(c)
    for row in c.execute("""SELECT id,date,description,voucher,amount,qty,unit,rate,direction
                           FROM expenses e WHERE ledger_id=? AND NOT EXISTS (
                               SELECT 1 FROM payable_settlements s WHERE s.expense_id=e.id AND s.unlinked_at IS NULL)
                           ORDER BY date DESC,rowid DESC""", (lid,)):
        if row['id'] not in linked and row['direction'] == 'expense' and row['id'] not in acquisitions:
            expenses.append(dict(row))
    rates = [{**r, 'unit_rate': _rate(r['cost'], r['quantity']), 'base_rate': _rate(r.get('base_cost', r['cost']), r['quantity']),
              'display_unit_rate': _rate(r['cost'], _qty(r['quantity']) / (1000 if r['unit'] == 'brick' else 1)),
              'display_base_rate': _rate(r.get('base_cost', r['cost']), _qty(r['quantity']) / (1000 if r['unit'] == 'brick' else 1))}
             for r in orders + data['work'] if 'quantity' in r and r.get('cost') is not None
             and (r['kind'] == 'direct' or Decimal(r.get('received', '0')) > 0)]
    bills = [dict(r) for r in c.execute("""SELECT id,party,reference,invoice_date,amount FROM payable_bills
                                         WHERE ledger_id=? AND archived_at IS NULL
                                         ORDER BY invoice_date DESC,rowid DESC""", (lid,))
             if not protects_bill(c, lid, r['id'])]
    return {**data, 'orders': orders, 'rates': _rate_history(rates), 'unlinked_expenses': expenses,
             'unlinked_bills': bills,
            'lots': [{**lot, 'left': str(lot['left'])} for lot in lots.values()],
            'stock': [{**r, **{k: str(r[k]) for k in ('available', 'reserved', 'free')}} for r in balances.values()],
             'report': _report(data), 'default_stages': STAGES, 'default_items': ITEMS, 'default_labour': LABOUR}


def _receive(data, event, order, quantity):
    if event['date'] < order['date']:
        raise store.Invalid('A delivery cannot be dated before its booking.')
    previous = sum((_qty(m['quantity']) for m in data['movements'] if m.get('order_id') == order['id']), Decimal(0))
    ordered = _qty(order['quantity'])
    if previous + quantity > ordered:
        raise store.Invalid(f'Only {ordered - previous} {order["unit"]} remain on this booking.')
    cost = _round(order['cost'] * (previous + quantity) / ordered) - _round(order['cost'] * previous / ordered)
    receipt = {**event, **_material_fields(order), 'kind': 'receive',
               'order_id': order['id'], 'quantity': str(quantity), 'cost': cost}
    data['movements'].append(receipt)
    if order.get('stage'):
        data['movements'].append({**receipt, **_stage(order), 'kind': 'reserve', 'id': uuid.uuid4().hex,
                                  'order_id': None, 'reserved_receipt': receipt['id'], 'cost': None})


def _prorate(total, weights):
    """Cumulative rounding allocates the exact total, including the last rupee."""
    denominator = sum(weights)
    allocated = 0
    through = 0
    for weight in weights:
        through += weight
        next_total = _round(Decimal(total) * through / denominator)
        yield next_total - allocated
        allocated = next_total


def _receive_order(data, event, payload):
    data['orders'].append(event)
    received = _number(payload, 'received', Decimal(0)) if payload.get('received') not in (None, '') else Decimal(0)
    if received and event['item'] == 'Steel' and _material(payload)['unit'] == 'ton':
        received *= 1000
    if received:
        _receive(data, {**event, 'id': uuid.uuid4().hex}, event, received)


def _multi_item_order(data, event, payload, saved_discount):
    lines = payload['lines']
    if not isinstance(lines, list) or not 2 <= len(lines) <= 50 or any(not isinstance(r, dict) for r in lines):
        raise store.Invalid('Enter 2 to 50 item lines from this bill.')
    values = [_round(_number(row, 'gross_value', Decimal(1))) for row in lines]
    weights = [_number(row, 'verified_kg') if row.get('verified_kg') not in (None, '') else None for row in lines]
    freight = event['freight']
    discount = saved_discount
    if payload.get('bill_discount') not in (None, ''):
        discount = _round(_number(payload, 'bill_discount', Decimal(0)))
        if saved_discount is not None and discount != saved_discount:
            raise store.Invalid('Use the discount already confirmed on the original expense.')
    discount = discount or 0
    if discount > sum(values) or sum(values) + freight - discount != event['cost']:
        raise store.Invalid('Item values plus freight less the bill discount must match the saved net bill total.')
    freight_basis = 'Verified kg' if all(weights) else 'Item value'
    for index, (row, value, discount_share, freight_share) in enumerate(zip(
            lines, values, _prorate(discount, values), _prorate(freight, weights if all(weights) else values))):
        material, quantity = _material_quantity(row)
        eid = event['id'] if index == 0 else uuid.uuid5(uuid.UUID(event['id']), str(index)).hex
        line = {**event, **material, 'id': eid, 'purchase_id': event['id'], 'quantity': str(quantity),
                'gross_value': value, 'discount': discount_share, 'freight': freight_share,
                'freight_basis': freight_basis, 'base_cost': value - discount_share,
                'cost': value - discount_share + freight_share}
        if row.get('stage') or row.get('substage'):
            line.update(_stage(row))
        _receive_order(data, line, row)


def _allocate(data, material, quantity, chosen, date):
    lots = [lot for lot in _lots(data).values()
            if _stock_key(lot) == _stock_key(material) and lot['left'] > 0 and lot['date'] <= date]
    available = sum((lot['left'] for lot in lots), Decimal(0))
    if available < quantity:
        raise store.Invalid(f'Only {available} {material["unit"]} available. Source for {quantity-available} {material["unit"]} is missing.')
    if chosen:
        if not isinstance(chosen, list) or any(not isinstance(p, dict) for p in chosen):
            raise store.Invalid('Choose valid receipt quantities.')
        picks = {str(part.get('receipt_id')): _number(part, 'quantity') for part in chosen}
        if len(picks) != len(chosen) or sum(picks.values()) != quantity:
            raise store.Invalid('Selected receipt quantities must add up to the movement quantity.')
        if not set(picks) <= {lot['id'] for lot in lots}:
            raise store.Invalid('A selected receipt is no longer available.')
    else:
        picks = {}
        remaining = quantity
        for lot in sorted(lots, key=lambda r: r['date']):
            if remaining <= 0:
                break
            picks[lot['id']] = min(remaining, lot['left'])
            remaining -= picks[lot['id']]
    parts = []
    for lot in lots:
        if lot['id'] not in picks:
            continue
        take = picks[lot['id']]
        if take > lot['left']:
            raise store.Invalid('A selected receipt does not have enough stock.')
        cost = None
        if lot['cost'] is not None:
            remaining_cost = lot['cost'] - lot['allocated']
            cost = _round(remaining_cost * take / lot['left'])
        parts.append({'receipt_id': lot['id'], 'quantity': str(take), 'cost': cost})
    return parts


def _date(payload):
    try:
        return calendar_date.fromisoformat(_text(payload, 'date', 10)).isoformat()
    except ValueError:
        raise store.Invalid('Enter a valid date.') from None


def _issue(data, payload, event):
    kind = event['kind']
    if kind not in ('issue', 'return', 'waste', 'transfer'):
        raise store.Invalid('Choose an issue, return, waste or transfer action.')
    material, quantity = _material_quantity(payload)
    stage = _stage(payload) if kind == 'issue' else {}
    if kind == 'issue' and _completion(data).get(_stage_key(stage), {}).get('kind') == 'stage_complete':
        raise store.Invalid('This stage is complete. Reopen it with a reason before adding work.')
    if kind == 'return' and not payload.get('parts'):
        raise store.Invalid('Select the original receipt batch for this supplier return.')
    parts = _allocate(data, material, quantity, payload.get('parts'), event['date'])
    row = {**event, **material, **stage, 'quantity': str(quantity), 'parts': parts,
             'cost_method': _cost_method(data, payload, parts),
             'cost': None if any(p['cost'] is None for p in parts) else sum(p['cost'] for p in parts)}
    if kind == 'return':
        credit = payload.get('supplier_credit')
        row['supplier_credit'] = None if credit in (None, '') else _round(_number(payload, 'supplier_credit', Decimal(0)))
        row['credit_difference'] = (row['cost'] - row['supplier_credit']
                                    if row['cost'] is not None and row['supplier_credit'] is not None else None)
    return row


def _cost_method(data, payload, parts):
    if any(p['cost'] is None for p in parts):
        return 'Cost Pending'
    lots = _lots(data)
    if all(lots[p['receipt_id']].get('mixed') for p in parts):
        return 'Weighted Average (Mixed)'
    return 'Selected Batch' if payload.get('parts') else 'FIFO allocation'


def preview(c, lid, payload):
    data = _project(c, lid)
    if payload.get('kind') == 'correct_order':
        return _booking_correction(c, lid, data, payload)[0]
    if payload.get('kind') == 'transfer':
        _destination(c, lid, payload)
    row = _issue(data, payload, {'id': '', 'kind': payload.get('kind'), 'date': _date(payload)})
    data['movements'].append(row)
    balances, reservations = _availability(data)
    lots = _lots(data)
    key = _stock_key(row)
    reserved = sum(reservations[key].values(), Decimal(0))
    return {'parts': row['parts'], 'cost': row['cost'], 'cost_method': row['cost_method'],
             'credit_difference': row.get('credit_difference'),
             'remaining': str(balances[key]), 'reserved': str(reserved), 'free': str(balances[key] - reserved),
             'receipts': {p['receipt_id']: lots[p['receipt_id']]['date'] for p in row['parts']}}


def _confirmed_allocation(data, row):
    data['movements'].append(row)
    balances, reservations = _availability(data)
    key = _stock_key(row)
    return {'remaining': str(balances[key]), 'reserved': str(sum(reservations[key].values(), Decimal(0)))}


def _destination(c, lid, payload):
    destination = _text(payload, 'destination', 40)
    if destination == lid:
        raise store.Invalid('Choose a different destination Plot.')
    return destination, _project(c, destination)


def quote(c, lid, payload):
    data = _project(c, lid)
    stage = _stage(payload)
    rows = payload.get('lines')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise store.Invalid('Enter at least one quote line (up to 100).')
    lines = []
    for row in rows:
        if not isinstance(row, dict):
            raise store.Invalid('Invalid quote line.')
        item, unit, category = (_text(row, key) for key in ('item', 'unit', 'category'))
        if not item or not unit or category not in ('Material', 'Labour', 'Delivery', 'Other'):
            raise store.Invalid('Choose the category, item and unit for each quote line.')
        quantity, rate = _number(row, 'quantity'), _number(row, 'rate', Decimal(0))
        lines.append({'item': item, 'unit': unit, 'category': category, 'quantity': str(quantity), 'rate': str(rate),
                      'amount': _round(quantity * rate)})
    extras = {key: _round(_number(payload, key, Decimal(0))) if payload.get(key) not in (None, '') else 0
              for key in ('wastage', 'overhead', 'profit')}
    reference = next((row for row in _report(data) if _stage_key(row) == _stage_key(stage)), None)
    basis = [row for row in data['measurements'] if _stage_key(row) == _stage_key(stage)]
    return {**stage, 'lines': lines, **extras, 'total': sum(x['amount'] for x in lines) + sum(extras.values()),
             'historical': reference, 'measurements': basis}


def _source_purchase(c, lid, payload):
    eid = _text(payload, 'expense_id', 40)
    bill_id = _text(payload, 'bill_id', 40)
    if eid and bill_id:
        raise store.Invalid('Link either an expense or a supplier bill.')
    if eid:
        expense = _linked_expense(c, lid, eid)
        if protects_expense(c, lid, eid):
            raise store.Invalid('This expense is already linked to a construction record.')
        details = {'expense_id': eid, 'voucher': expense['voucher'], 'supplier': (expense.get('supplier') or {}).get('name', '')}
        return expense, details
    if bill_id:
        import payables
        bill = payables.get_bill(c, lid, bill_id)
        if bill['archived_at'] or protects_bill(c, lid, bill_id):
            raise store.Invalid('Choose a current supplier bill without a construction link.')
        return bill, {'bill_id': bill_id, 'voucher': bill['reference'], 'supplier': bill['party']}
    return None, {'voucher': _text(payload, 'voucher', 60), 'supplier': _text(payload, 'supplier')}


def _reprice_receipts(projects, initial):
    """Carry corrected receipt costs through the original batch split, mixes and transfers."""
    receipts, movements, consumers, downstream, parents = {}, {}, defaultdict(list), defaultdict(set), {}
    for project in projects.values():
        for row in sorted(project['movements'], key=lambda row: row['date']):
            movements[row['id']] = row
            if row['kind'] == 'receive':
                receipts[row['id']] = row
            for part in row.get('parts', ()):
                consumers[part['receipt_id']].append((row, part))
    for rid, receipt in receipts.items():
        if receipt.get('transfer_id'):
            parents[rid] = {receipt['origin_receipt_id']}
        if receipt.get('mix_id'):
            parents[rid] = {part['receipt_id'] for part in movements[receipt['mix_id']]['parts']}
        for parent in parents.get(rid, ()):
            downstream[parent].add(rid)
    affected = set(initial)
    queue = list(initial)
    for rid in queue:
        new = downstream[rid] - affected
        affected.update(new)
        queue.extend(new)
    touched = {}
    for rid in TopologicalSorter({rid: parents.get(rid, set()) & affected for rid in affected}).static_order():
        receipt = receipts[rid]
        if receipt.get('mix_id'):
            receipt['cost'] = _parts_cost(movements[receipt['mix_id']]['parts'])
        if receipt.get('transfer_id'):
            transfer = movements[receipt['transfer_id']]
            receipt['cost'] = next(p['cost'] for p in transfer['parts'] if p['receipt_id'] == receipt['origin_receipt_id'])
        left, balance = _qty(receipt['quantity']), receipt['cost']
        for row, part in consumers[rid]:
            quantity = _qty(part['quantity'])
            if quantity > left:
                label = row.get('substage') or row['kind']
                raise store.Invalid(f'{label} on {row["date"]}: {quantity-left} {row["unit"]} short in the original batch.')
            part['cost'] = None if balance is None else _round(balance * quantity / left)
            if balance is not None:
                balance -= part['cost']
            left -= quantity
            touched[row['id']] = row
    for row in touched.values():
        row['cost'] = _parts_cost(row['parts'])
        if row.get('supplier_credit') is not None:
            row['credit_difference'] = None if row['cost'] is None else row['cost'] - row['supplier_credit']


def _parts_cost(parts):
    return None if any(p['cost'] is None for p in parts) else sum(p['cost'] for p in parts)


def _booking_correction(c, lid, data, payload):
    target = next((r for r in data['orders'] if r['id'] == payload.get('order_id')), None)
    reason = _text(payload, 'note', 300)
    if not target or not reason:
        raise store.Invalid('Choose a booking and enter the correction reason.')
    effective = _date(payload)
    if effective < target['date']:
        raise store.Invalid('A correction cannot be recorded before the original booking.')
    material, quantity = _material_quantity({**_material_fields(target), **payload})
    receipts = [r for r in data['movements'] if r.get('order_id') == target['id']]
    if receipts and _stock_key(material) != _stock_key(target):
        raise store.Invalid('A received batch keeps its original item, unit and grade. Correct its quantities here.')
    projects = {lid: data, **{other: _project(c, other) for other in _plot_ids(c) if other != lid}}
    original = {plot: {r['id']: json.dumps(r, sort_keys=True) for r in project['movements']}
                for plot, project in projects.items()}
    corrected_receipt = None
    if payload.get('receipt_id'):
        receipt = next((r for r in receipts if r['id'] == payload['receipt_id']), None)
        if not receipt or effective < receipt['date']:
            raise store.Invalid('Choose a delivery from this booking and a correction date on or after delivery.')
        corrected_qty = str(_number(payload, 'received_quantity'))
        if _qty(corrected_qty) != _qty(receipt['quantity']):
            corrected_receipt = receipt['id']
        reserved = next((r for r in data['movements'] if r.get('reserved_receipt') == receipt['id']), None)
        if target.get('stage') and not reserved and _qty(corrected_qty) != _qty(receipt['quantity']):
            index = data['movements'].index(receipt)
            following = data['movements'][index + 1:index + 2]
            # The prototype wrote each automatic reservation immediately after its receipt.
            archived = {**receipt, **_stage(target), 'kind': 'reserve', 'order_id': None, 'cost': None}
            if not following or any(following[0].get(key) != value for key, value in archived.items() if key != 'id'):
                raise store.Invalid('The older delivery reservation could not be matched safely. Check the receipt in History.')
            reserved = following[0]
            reserved['reserved_receipt'] = receipt['id']
        receipt['quantity'] = corrected_qty
        if reserved:
            reserved['quantity'] = corrected_qty
    corrected = {**target, **material, 'quantity': str(quantity)}
    delivered = sum((_qty(r['quantity']) for r in receipts), Decimal(0))
    if delivered > quantity:
        raise store.Invalid(f'The deliveries total {delivered} {target["unit"]}; the booking cannot be smaller.')
    cumulative = Decimal(0)
    for receipt in receipts:
        previous_cost = _round(target['cost'] * cumulative / quantity)
        cumulative += _qty(receipt['quantity'])
        receipt['cost'] = _round(target['cost'] * cumulative / quantity) - previous_cost
    _reprice_receipts(projects, {r['id'] for r in receipts if json.dumps(r, sort_keys=True) != original[lid][r['id']]})
    changes = []
    for plot, project in projects.items():
        _availability(project, corrected_receipt=corrected_receipt if plot == lid else None)
        _lots(project)
        for row in project['movements']:
            before = original[plot][row['id']]
            if json.dumps(row, sort_keys=True) != before:
                changes.append({'plot': plot, 'before': json.loads(before), 'after': row})
    if corrected == target and not changes:
        raise store.Invalid('Enter a corrected booking or delivery quantity first.')
    data['orders'][data['orders'].index(target)] = corrected
    audit = {'original': target, 'corrected': corrected, 'changes': changes}
    token = hashlib.sha256(json.dumps([effective, reason, audit], sort_keys=True).encode()).hexdigest()
    return {**audit, 'confirmation': token}, projects


def record(c, lid, payload, source='desktop'):
    if not isinstance(payload, dict):
        raise store.Invalid('Invalid construction entry.')
    data = _project(c, lid)
    operation = _text(payload, 'operation', 32)
    if not re.fullmatch(r'[a-f0-9]{32}', operation):
        raise store.Invalid('Missing construction operation ID.')
    fingerprint = json.dumps([lid, payload], sort_keys=True)
    previous = c.execute('SELECT fingerprint FROM construction_operations WHERE id=?', (operation,)).fetchone()
    if previous is not None:
        if previous['fingerprint'] != fingerprint:
            raise store.Invalid('This operation was already saved with different details.')
        return state(c, lid)
    kind = _text(payload, 'kind', 20)
    date = _date(payload)
    event = {'id': operation, 'kind': kind, 'date': date, 'note': _text(payload, 'note', 300)}
    if kind in ('order', 'direct', 'labour', 'transport', 'service'):
        purchase, links = _source_purchase(c, lid, payload)
        saved_discount = None
        if purchase:
            cost = purchase['amount']
            if purchase.get('discount'):
                saved_discount = purchase['discount']['gross'] - cost
        elif kind == 'order':
            cost = _round(_number(payload, 'cost', Decimal(0)))
        else:
            raise store.Invalid('Link the original expense so the payment is not entered twice.')
        event.update(links, cost=cost)
        freight = _round(_number(payload, 'freight', Decimal(0))) if payload.get('freight') not in (None, '') else 0
        if freight > cost or freight and kind not in ('order', 'direct'):
            raise store.Invalid('Included freight must be part of the material purchase total.')
        event['base_cost'] = cost - freight
        event['freight'] = freight
        if kind == 'order' and payload.get('lines') is not None:
            _multi_item_order(data, event, payload, saved_discount)
        elif kind in ('order', 'direct'):
            material, quantity = _material_quantity(payload)
            event.update(material, quantity=str(quantity))
            if kind == 'order':
                if payload.get('stage') or payload.get('substage'):
                    event.update(_stage(payload))
                _receive_order(data, event, payload)
        if kind != 'order':
            if kind != 'direct' and purchase.get('unit') and _qty(purchase.get('qty') or 0) > 0:
                event.update(quantity=str(_qty(purchase['qty']).normalize()), unit=purchase['unit'], specification='')
            if kind != 'direct' and payload.get('quantity') not in (None, ''):
                unit = _text(payload, 'unit', 30)
                if not unit:
                    raise store.Invalid('Enter the unit for this work quantity.')
                event.update(quantity=str(_number(payload, 'quantity')), unit=unit, specification='')
            if event.get('quantity') and kind != 'direct':
                event['quantity'] = format(_qty(event['quantity']), 'f')
            data['work'].append({**event, **_stage(payload), 'item': event.get('item') or _text(payload, 'item') or kind.title()})
    elif kind == 'receive':
        order = next((r for r in data['orders'] if r['id'] == payload.get('order_id')), None)
        if not order:
            raise store.Invalid('Booking not found.')
        _receive(data, event, order, _number(payload, 'quantity'))
    elif kind == 'correct_order':
        correction, projects = _booking_correction(c, lid, data, payload)
        if payload.get('confirmed_correction') != correction.pop('confirmation'):
            raise store.Invalid('Preview and confirm the current booking correction before saving.')
        correction['corrected']['correction_id'] = operation
        event.update(correction)
        for plot in {change['plot'] for change in correction['changes']} - {lid}:
            _save(c, plot, projects[plot])
            store.hist(c, 'construction.correct_order', 'construction', operation, plot,
                       'Carrying cost corrected at source', after=event, source=source)
    elif kind == 'link_order_purchase':
        order = next((r for r in data['orders'] if r['id'] == payload.get('order_id')), None)
        purchase, links = _source_purchase(c, lid, payload)
        if not order or order.get('expense_id') or order.get('bill_id') or not purchase:
            raise store.Invalid('Choose an unlinked booking and its saved full bill or paid purchase.')
        group = order.get('purchase_id') or order['id']
        bookings = [r for r in data['orders'] if (r.get('purchase_id') or r['id']) == group]
        cost = sum(r['cost'] for r in bookings)
        if purchase['amount'] != cost:
            raise store.Invalid(f'The saved purchase must match the full booking cost (Rs {cost:,}). Do not link an advance or a part payment.')
        for booking in bookings:
            booking.update(links)
        event.update(links, order_id=order['id'])
    elif kind == 'return_credit':
        returned = next((r for r in data['movements'] if r['id'] == payload.get('return_id') and r['kind'] == 'return'), None)
        if not returned or not event['note'] or date < returned['date']:
            raise store.Invalid('Choose a return and enter the supplier credit reference or review reason.')
        credit = _round(_number(payload, 'supplier_credit', Decimal(0)))
        event.update(return_id=returned['id'], previous_credit=returned['supplier_credit'], supplier_credit=credit)
        returned['supplier_credit'] = credit
        returned['credit_difference'] = returned['cost'] - credit if returned['cost'] is not None else None
    elif kind == 'opening':
        cost = payload.get('cost')
        if not event['note']:
            raise store.Invalid('Enter the physical count or verified record used for this opening stock.')
        material, quantity = _material_quantity(payload)
        data['movements'].append({**event, **material, 'kind': 'receive', 'opening': True,
                                  'quantity': str(quantity),
                                  'cost': None if cost in (None, '') else _round(_number(payload, 'cost', Decimal(0)))})
    elif kind in ('issue', 'return', 'waste', 'transfer'):
        row = _issue(data, payload, event)
        if payload.get('confirmed_parts') != row['parts']:
            raise store.Invalid('Preview and confirm the current batch split before saving.')
        expected = payload.get('confirmed_stock')
        actual = _confirmed_allocation(data, row)
        if expected is not None and expected != actual:
            raise store.Invalid('Stock or reservations changed. Preview the remaining stock again before saving.')
        if kind == 'transfer':
            destination, incoming = _destination(c, lid, payload)
            row['destination'] = destination
            event.update(destination=destination, quantity=row['quantity'], cost=row['cost'])
            for part in row['parts']:
                incoming['movements'].append({
                     **_material_fields(row), 'date': row['date'], 'note': row['note'],
                    'id': uuid.uuid4().hex, 'kind': 'receive', 'quantity': part['quantity'], 'cost': part['cost'],
                    'transfer_id': operation, 'origin_plot': lid, 'origin_receipt_id': part['receipt_id'],
                })
            _availability(incoming)
            _lots(incoming)
            _save(c, destination, incoming)
            store.hist(c, 'construction.transfer-in', 'construction', operation, destination,
                       'Construction: transfer received', after=event, source=source)
    elif kind in ('reserve', 'release'):
        material, quantity = _material_quantity(payload)
        data['movements'].append({**event, **material, **_stage(payload), 'quantity': str(quantity)})
    elif kind == 'mix':
        material = _material(payload)
        if material['item'] not in ('Rait', 'Crush', 'Gera'):
            raise store.Invalid('Only physically mixed bulk piles (rait, crush or gera) can be averaged.')
        if payload.get('physically_mixed') is not True:
            raise store.Invalid('Confirm that these receipts were combined into one physical pile.')
        lots = [r for r in _lots(data).values() if _stock_key(r) == _stock_key(material) and r['left'] > 0]
        if len(lots) < 2 or any(r['date'] > date for r in lots):
            raise store.Invalid('Choose a date when at least two on-site receipts were available to mix.')
        if any(r['cost'] is None for r in lots):
            raise store.Invalid('Confirm the cost of every receipt before averaging.')
        quantity = sum((r['left'] for r in lots), Decimal(0))
        parts = _allocate(data, material, quantity, None, date)
        total = sum(p['cost'] for p in parts)
        event.update(material, quantity=str(quantity), parts=parts, cost=total)
        data['movements'].append(event)
        data['movements'].append({**material, 'id': uuid.uuid4().hex, 'kind': 'receive', 'date': date,
                                  'quantity': str(quantity), 'cost': total, 'mixed': True, 'mix_id': operation})
    elif kind == 'correct_issue':
        target = next((r for r in data['movements'] if r['id'] == payload.get('issue_id') and r['kind'] == 'issue'), None)
        if not target or not event['note']:
            raise store.Invalid('Choose an issue and enter the correction reason.')
        quantity = _number(payload, 'quantity', Decimal(0))
        original = _qty(target['quantity'])
        idx = data['movements'].index(target)
        parts = list(target.get('parts', ()))
        if quantity > original:
            try:
                parts += _allocate(data, target, quantity - original, None, target['date'])
            except store.Invalid as exc:
                lot_ids = {p['receipt_id'] for p in target.get('parts', ())}
                dependent = next((r for r in data['movements'][idx+1:] if any(p['receipt_id'] in lot_ids for p in r.get('parts', ()))), None)
                if dependent:
                    raise store.Invalid(f'{exc} Later usage affected: {dependent.get("substage") or dependent["kind"]} on {dependent["date"]}.') from None
                raise
        else:
            remaining = quantity
            parts = []
            for part in target.get('parts', ()):
                if remaining == 0:
                    break
                old_qty = _qty(part['quantity'])
                kept = min(remaining, old_qty)
                cost = None if part['cost'] is None else _round(part['cost'] * kept / old_qty)
                parts.append({**part, 'quantity': str(kept), 'cost': cost})
                remaining -= kept
        corrected = {**target, 'quantity': str(quantity), 'parts': parts, 'correction_id': operation,
                     'cost': None if any(p['cost'] is None for p in parts) else sum(p['cost'] for p in parts)}
        data['movements'][idx] = corrected
        event.update(original=target, corrected=corrected)
    elif kind == 'count':
        material, actual = _material_quantity(payload, Decimal(0))
        dated = {**data, 'movements': [r for r in data['movements'] if r['date'] <= date]}
        balances, _ = _availability(dated)
        available = balances.get(_stock_key(material), Decimal(0))
        data['movements'].append({**event, **material, 'quantity': str(actual),
                                  'expected': str(available), 'difference': str(actual - available)})
    elif kind == 'adjust_count':
        count = next((r for r in data['movements'] if r['kind'] == 'count' and r['id'] == payload.get('count_id')), None)
        if not count or not event['note'] or payload.get('confirmed') is not True:
            raise store.Invalid('Choose the count, confirm the difference and enter the reason.')
        index = data['movements'].index(count)
        if (date != count['date']
                or any(_stock_key(r) == _stock_key(count) and r['kind'] != 'count' for r in data['movements'][index+1:])):
            raise store.Invalid('Stock moved since this count or the date changed. Record a fresh count before adjusting.')
        balances, _ = _availability(data)
        difference = _qty(count['quantity']) - balances.get(_stock_key(count), Decimal(0))
        if not difference or difference != _qty(count['difference']):
            raise store.Invalid('There is no confirmed difference to adjust. Record a fresh count if stock changed.')
        material = _material_fields(count)
        adjustment = {**event, **material, 'count_id': count['id'], 'quantity': str(abs(difference))}
        if difference > 0:
            adjustment.update(kind='receive', cost=None)
        else:
            parts = _allocate(data, material, -difference, None, date)
            adjustment.update(kind='count_loss', parts=parts,
                              cost=None if any(p['cost'] is None for p in parts) else sum(p['cost'] for p in parts))
        data['movements'].append(adjustment)
        event['adjustment'] = adjustment
    elif kind == 'stage':
        stage = _stage(payload)
        if not any(all(row[key] == value for key, value in stage.items()) for row in data['stages']):
            data['stages'].append({**stage, 'id': operation})
    elif kind == 'catalogue_item':
        name = _text(payload, 'item')
        category = _text(payload, 'category')
        if not name or category not in ('Material', 'Labour'):
            raise store.Invalid('Enter an item name and choose Material or Labour.')
        if any(r['item'].casefold() == name.casefold() and r['category'] == category for r in data['items']):
            raise store.Invalid('This item is already in this Plot list.')
        data['items'].append({**event, 'item': name, 'category': category})
    elif kind == 'measurement':
        data['measurements'].append(_measurement(payload, event))
    elif kind in ('stage_complete', 'stage_reopen'):
        event.update(_stage(payload))
        key = _stage_key(event)
        prior = _completion(data).get(key, {})
        closed = prior.get('kind') == 'stage_complete'
        if closed == (kind == 'stage_complete') or date < prior.get('date', date):
            raise store.Invalid('Review this stage’s current status and action date.')
        if kind == 'stage_reopen' and not event['note']:
            raise store.Invalid('Enter why this stage is being reopened.')
        if kind == 'stage_complete':
            if payload.get('confirmed') is not True:
                raise store.Invalid('Confirm the verified measurement and completion date.')
            if payload.get('quantity') not in ('', None):
                data['measurements'].append(_measurement(payload, {**event, 'kind': 'measurement'}))
            if not any(_stage_key(row) == key and row['date'] <= date for row in data['measurements']):
                raise store.Invalid('Record a verified measurement before completing the stage.')
            stage_rows = data['work'] + data['measurements'] + [m for m in data['movements'] if m['kind'] == 'issue']
            if any(_stage_key(row) == key and row['date'] > date for row in stage_rows):
                raise store.Invalid('Use a completion date on or after all saved work and measurements for this stage.')
            _, reservations = _availability(data)
            if any(book.get(key, 0) for book in reservations.values()):
                raise store.Invalid('Record what was actually used and release leftover reservations before completing this stage.')
        data['stages'].append(event)
    elif kind == 'quote_draft':
        if payload.get('confirmed') is not True:
            raise store.Invalid('Confirm the new quantities and today’s rates before saving a quote.')
        title = _text(payload, 'title')
        measured_item, measured_unit = _text(payload, 'measured_item'), _text(payload, 'measured_unit', 30)
        if not title or not measured_item or not measured_unit:
            raise store.Invalid('Enter a job name and the confirmed measurement for the new work.')
        measured_quantity = _number(payload, 'measured_quantity')
        draft = quote(c, lid, payload)
        event.update(title=title, new_measurement={'item': measured_item, 'unit': measured_unit,
                                                   'quantity': str(measured_quantity)}, **draft)
        data['quotes'].append(event)
    else:
        raise store.Invalid('Choose a construction action.')
    if kind in ('issue', 'direct', 'transport', 'service', 'labour', 'measurement', 'reserve'):
        closed = _completion(data).get(_stage_key(payload), {})
        if closed.get('kind') == 'stage_complete':
            raise store.Invalid('This stage is complete. Reopen it with a reason before adding work or measurements.')
    _availability(data)
    _lots(data)
    _save(c, lid, data)
    c.execute('INSERT INTO construction_operations VALUES (?,?,?,NULL,NULL)', (operation, lid, fingerprint))
    store.hist(c, 'construction.' + kind, 'construction', operation, lid, 'Construction: ' + kind, after=event, source=source)
    return state(c, lid)
