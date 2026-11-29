"""Simple payroll: monthly salary, payment, advance/loan deduction.

Additive, schema unchanged (stored in app_meta). No attendance/overtime/tax.
Salary due stays inside payroll (no money moves). A new payment or advance can
also be added to a register (owner decision 2026-11-24): exactly one ordinary
register entry is created and linked to the payroll entry, so cash and expenses
in every report include it once. Linked payroll entries cannot be silently
changed or removed; the register entry is the money record.
"""
import hashlib, json, uuid
from datetime import date

import store

KEY = 'payroll_v1'
LIMIT_EMP = 200
LIMIT_ENTRIES = 1000
POSTABLE = ('payment', 'advance')
LINKED_FIELDS = ('employee_id', 'kind', 'month', 'date', 'amount', 'expense_id', 'ledger_id')


def _text(value, limit, label, required=False):
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise store.Invalid('Enter a valid ' + label + '.')
    return value.strip()


def _money(value, label, allow_zero=False):
    try:
        if isinstance(value, bool) or value in (None, ''):
            raise ValueError()
        n = float(value)
    except Exception as e:
        raise store.Invalid('Enter a valid ' + label + '.') from e
    if not (n >= 0 if allow_zero else n > 0) or n > 9999999999:
        raise store.Invalid('Enter a valid ' + label + '.')
    return round(n + 1e-12, 2)


def _d(value):
    if value in (None, ''):
        return date.today().isoformat()
    try:
        return date.fromisoformat(str(value)).isoformat()
    except Exception as e:
        raise store.Invalid('Enter a valid date.') from e


def _month(value):
    v = _text(value or date.today().strftime('%Y-%m'), 7, 'month', required=True)
    try:
        date.fromisoformat(v + '-01')
    except Exception as e:
        raise store.Invalid('Enter a valid month.') from e
    return v


def _clean(raw, requests=None):
    raw = raw if isinstance(raw, dict) else {}
    emps = raw.get('employees') or []
    entries = raw.get('entries') or []
    if not isinstance(emps, list) or len(emps) > LIMIT_EMP:
        raise store.Invalid('Too many employees.')
    if not isinstance(entries, list) or len(entries) > LIMIT_ENTRIES:
        raise store.Invalid('Too many payroll entries.')
    seen = set(); out_emps = []
    for e in emps:
        if not isinstance(e, dict): raise store.Invalid('Invalid employee.')
        eid = _text(e.get('id') or uuid.uuid4().hex, 40, 'employee id', required=True)
        if eid in seen: raise store.Invalid('Duplicate employee.')
        seen.add(eid)
        name = _text(e.get('name'), 120, 'employee name', required=True)
        role = _text(e.get('role'), 80, 'role')
        salary = _money(e.get('monthly_salary', 0), 'monthly salary', allow_zero=True)
        active = bool(e.get('active', True))
        out_emps.append({'id': eid, 'name': name, 'role': role, 'monthly_salary': salary, 'active': active})
    emp_ids = {e['id'] for e in out_emps}
    seen_e = set(); out_entries = []
    for r in entries:
        if not isinstance(r, dict): raise store.Invalid('Invalid payroll entry.')
        rid = _text(r.get('id') or uuid.uuid4().hex, 40, 'entry id', required=True)
        if rid in seen_e: raise store.Invalid('Duplicate payroll entry.')
        seen_e.add(rid)
        emp_id = _text(r.get('employee_id'), 40, 'employee', required=True)
        if emp_id not in emp_ids:
            raise store.Invalid('Employee not found.')
        kind = _text(r.get('kind'), 20, 'entry type', required=True).lower()
        if kind not in ('salary', 'payment', 'advance'):
            raise store.Invalid('Entry type must be salary, payment, or advance.')
        month = _month(r.get('month'))
        d = _d(r.get('date'))
        amount = _money(r.get('amount'), 'amount')
        note = _text(r.get('note'), 200, 'note')
        entry = {'id': rid, 'employee_id': emp_id, 'kind': kind, 'month': month, 'date': d, 'amount': amount, 'note': note}
        for key in ('expense_id', 'ledger_id'):
            value = _text(r.get(key) or '', 40, 'linked register entry')
            if value:
                entry[key] = value
        if requests is not None and r.get('post_register') and kind in POSTABLE:
            requests[rid] = _text(r.get('register_id') or '', 40, 'register', required=True)
        out_entries.append(entry)
    return {'employees': out_emps, 'entries': out_entries}


def _load(conn):
    raw = store.get_meta(conn, KEY, {})
    try:
        return _clean(raw)
    except Exception:
        # Never present unreadable saved payroll as empty: a save would erase it.
        return {'employees': [], 'entries': [], 'load_error': True}


def _revision(data):
    enc = json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(enc).hexdigest()[:16]


def _summary(conn, data):
    by_emp = {}
    for e in data['employees']:
        by_emp[e['id']] = {**e, 'salary_due': 0.0, 'paid': 0.0, 'advance': 0.0, 'balance': 0.0}
    for r in data['entries']:
        s = by_emp.get(r['employee_id'])
        if not s:
            continue
        amount = r['amount']
        # A posted payment/advance is backed by an ordinary register entry. If
        # that entry was edited there, the register is the source of truth; if
        # it was deleted, nothing was paid from this payroll entry.
        if r['kind'] in ('payment', 'advance') and r.get('expense_id'):
            posted = store.get_expense(conn, r['expense_id'])
            amount = posted['amount'] if posted else 0
        if r['kind'] == 'salary':
            s['salary_due'] += r['amount']
        elif r['kind'] == 'payment':
            s['paid'] += amount
        elif r['kind'] == 'advance':
            s['advance'] += amount
    for s in by_emp.values():
        s['balance'] = round(s['salary_due'] - s['paid'] - s['advance'] + 1e-12, 2)
        for k in ('salary_due', 'paid', 'advance'):
            s[k] = round(s[k] + 1e-12, 2)
    return list(by_emp.values())


def state(conn):
    data = _load(conn)
    entries = []
    for entry in data['entries']:
        if entry.get('expense_id') and not store.get_expense(conn, entry['expense_id']):
            entry = {**entry, 'register_entry_missing': True}
        entries.append(entry)
    out = {'employees': _summary(conn, data), 'entries': entries, 'revision': _revision(data)}
    if data.get('load_error'):
        out['load_error'] = True
    return out


def _post_to_register(conn, entry, employee, ledger_id, source):
    """Create the one ordinary register entry for a new payroll payment/advance."""
    ledger = store.get_ledger(conn, ledger_id)
    if not ledger:
        raise store.Invalid('Choose a register for this payroll payment.')
    amount = int(round(entry['amount']))
    if amount <= 0:
        raise store.Invalid('Enter a payroll amount of at least Rs 1 to add it to a register.')
    label = 'salary payment' if entry['kind'] == 'payment' else 'salary advance'
    description = f"{employee['name']} - {label} {entry['month']}"
    if entry.get('note'):
        description += ' - ' + entry['note']
    expense_id = store.add_expense(conn, {
        'ledger_id': ledger_id, 'date': entry['date'], 'description': description[:500], 'amount': amount,
        'category': 'Labour' if ledger['type'] == 'plot' else 'Salary', 'direction': 'expense',
    }, source=source, batch='payroll-' + entry['id'])
    return {**entry, 'amount': amount, 'expense_id': expense_id, 'ledger_id': ledger_id}


def save(conn, payload, source='desktop'):
    if not isinstance(payload, dict):
        raise store.Invalid('Invalid payroll data.')
    if _load(conn).get('load_error'):
        raise store.Invalid('Saved payroll data could not be read, so it was not changed. '
                            'Restore a backup or ask for help before editing payroll.')
    cur = state(conn)
    if cur['employees'] or cur['entries'] or payload.get('revision') not in (None, ''):   # existing records: a save must say which version it replaces
        if str(payload.get('revision') or '') != cur['revision']:
            raise store.Invalid('Payroll data changed or this page is out of date. Reload and try again.')
    requests = {}
    data = _clean(payload, requests)
    previous = {entry['id']: entry for entry in _load(conn)['entries']}
    incoming = {entry['id'] for entry in data['entries']}
    for rid, old in previous.items():
        if old.get('expense_id') and rid not in incoming:
            raise store.Invalid('A payroll entry that is in a register cannot be removed here. '
                                'Change or delete it in the register instead.')
    employees = {e['id']: e for e in data['employees']}
    posted = []
    for index, entry in enumerate(data['entries']):
        old = previous.get(entry['id'])
        if old and old.get('expense_id'):
            if any(entry.get(k) != old.get(k) for k in LINKED_FIELDS):
                raise store.Invalid('A payroll entry that is in a register cannot be changed here. '
                                    'Change or delete it in the register instead.')
            continue
        if old is None and (entry.get('expense_id') or entry.get('ledger_id')):
            raise store.Invalid('A new payroll entry cannot carry a register link.')
        if old is not None and (entry.get('expense_id') or entry.get('ledger_id')):
            raise store.Invalid('Payroll data changed. Reload and try again.')
        if old is None and entry['id'] in requests:
            data['entries'][index] = _post_to_register(conn, entry, employees[entry['employee_id']],
                                                       requests[entry['id']], source)
            posted.append(data['entries'][index])
    before = store.get_meta(conn, KEY, {})
    store.set_meta(conn, KEY, data)
    after_state = state(conn)
    store.hist(conn, 'payroll.save', 'payroll', 'payroll', 'payroll',
               f"Payroll updated ({len(after_state['employees'])} employees)", before=before, after=data, source=source)
    return after_state
