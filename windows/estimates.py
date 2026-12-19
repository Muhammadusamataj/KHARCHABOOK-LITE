"""Customer estimates/quotations (quotes) that can be converted to invoices.

Stored additively in app_meta (schema unchanged). An estimate is a non-posting
draft: no revenue, receivable, journal or cash is recorded until it is explicitly
converted to a real customer invoice. Conversion creates the invoice through the
existing receivable flow and links it back to the estimate. Nothing is posted or
converted silently.
"""
import hashlib
import json
import uuid
from datetime import date

import accounting
import receivables
import store

KEY = 'receivable_estimates'
LIMIT = 200
STATUSES = ('draft', 'converted', 'archived')


def _text(value, limit, label, required=False):
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise store.Invalid('Enter a valid ' + label + '.')
    return value.strip()


def _doc_date(value, label, required=True):
    if value in (None, ''):
        if required:
            raise store.Invalid('Enter a valid ' + label + '.')
        return None
    try:
        d = date.fromisoformat(value)
    except Exception as e:
        raise store.Invalid('Enter a valid ' + label + '.') from e
    return d.isoformat()


def _status(value):
    value = _text(value or 'draft', 20, 'estimate status') or 'draft'
    if value not in STATUSES:
        raise store.Invalid('Choose a valid estimate status.')
    return value


def clean(conn, ledger_id, data, existing=None):
    ledger = store.get_ledger(conn, ledger_id)
    if not ledger:
        raise store.Invalid('Register not found.')
    amount = data.get('amount')
    if type(amount) is not int or not 0 < amount <= store.MAX_AMOUNT:
        raise store.Invalid('Enter a positive estimate amount in whole rupees.')
    estimate_date = _doc_date(data.get('estimate_date') or data.get('date'), 'estimate date')
    valid_until = _doc_date(data.get('valid_until'), 'valid-until date', required=False)
    if valid_until and valid_until < estimate_date:
        raise store.Invalid('The valid-until date must be on or after the estimate date.')
    income_account_id = data.get('income_account_id') or None
    if income_account_id:
        income_account_id = receivables.identifier(income_account_id, 'income account')
        account = accounting.get_account(conn, income_account_id)
        if not account or account['grouping'] or not account['active'] or account['account_type'] != 'income':
            raise store.Invalid('Choose an active income posting account.')
    status = existing['status'] if existing else _status(data.get('status', 'draft'))
    if existing and existing.get('converted_invoice_id'):
        status = 'converted'
    party = _text(data.get('party'), 150, 'customer', True)
    if data.get('party_id'):
        # the party must exist; linking is still reviewed explicitly
        if not accounting.get_party(conn, receivables.identifier(data.get('party_id'), 'party')):
            raise store.Invalid('Choose a party from the party master.')
    return {
        'party': party,
        'party_id': _text(data.get('party_id') or '', 40, 'party') or None,
        'reference': _text(data.get('reference', ''), 120, 'estimate reference'),
        'description': _text(data.get('description'), 500, 'estimate description', True),
        'estimate_date': estimate_date,
        'valid_until': valid_until,
        'amount': amount,
        'income_account_id': income_account_id,
        'status': status,
    }


def _items(conn):
    raw = store.get_meta(conn, KEY, [])
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise store.Invalid('Saved estimates are not valid.')
    return list(raw)


def state(conn, ledger_id):
    ledger = store.get_ledger(conn, ledger_id)
    if not ledger:
        raise store.Invalid('Register not found.')
    items = [item for item in _items(conn) if item.get('ledger_id') == ledger_id]
    # The per-estimate revision is what an edit must echo back; old saved items start at 1.
    items = [{**item, 'revision': int(item.get('revision') or 1)} for item in items]
    items.sort(key=lambda x: (x.get('estimate_date') or '', x.get('created_at') or '', x.get('id') or ''), reverse=True)
    encoded = json.dumps(items, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
    return {'items': items, 'revision': hashlib.sha256(encoded).hexdigest(), 'ledger': {'id': ledger['id'], 'name': ledger['name']}}


def _save_all(conn, items):
    store.set_meta(conn, KEY, items)


def _find(items, ledger_id, estimate_id):
    for idx, item in enumerate(items):
        if item.get('id') == estimate_id and item.get('ledger_id') == ledger_id:
            return idx, item
    return -1, None


def create(conn, ledger_id, data, source='desktop'):
    items = _items(conn)
    ledger_items = [i for i in items if i.get('ledger_id') == ledger_id]
    if len(ledger_items) >= LIMIT:
        raise store.Invalid('This register already has the maximum number of estimates.')
    clean_data = clean(conn, ledger_id, data)
    now = store.now()
    estimate = {
        'id': uuid.uuid4().hex,
        'ledger_id': ledger_id,
        'created_at': now,
        'updated_at': now,
        **clean_data,
        'converted_invoice_id': None,
        'revision': 1,
    }
    items.append(estimate)
    _save_all(conn, items)
    store.hist(conn, 'create', 'receivable_estimate', estimate['id'], ledger_id,
               'Estimate recorded for ' + estimate['party'],
               after={k: estimate[k] for k in ('id', 'party', 'reference', 'description', 'estimate_date', 'valid_until', 'amount', 'status')},
               source=source)
    return {'estimate_id': estimate['id']}


def update(conn, ledger_id, data, source='desktop'):
    estimate_id = receivables.identifier(data.get('estimate_id'), 'estimate')
    items = _items(conn)
    idx, existing = _find(items, ledger_id, estimate_id)
    if existing is None:
        raise store.Invalid('Estimate not found in this register.')
    if existing.get('converted_invoice_id'):
        raise store.Invalid('A converted estimate cannot be edited. Open the linked invoice instead.')
    if existing.get('status') == 'archived':
        raise store.Invalid('This estimate is archived.')
    revision = data.get('revision')
    if type(revision) is not int or revision != int(existing.get('revision') or 1):
        raise store.Invalid('This estimate changed. Reload it before saving.')
    clean_data = clean(conn, ledger_id, data, existing=existing)
    before = {k: existing.get(k) for k in ('party', 'reference', 'description', 'estimate_date', 'valid_until', 'amount', 'income_account_id', 'status')}
    existing.update({**clean_data, 'updated_at': store.now(), 'revision': revision + 1})
    items[idx] = existing
    _save_all(conn, items)
    after = {k: existing.get(k) for k in before}
    store.hist(conn, 'update', 'receivable_estimate', estimate_id, ledger_id,
               'Estimate updated', before=before, after=after, source=source)
    return {'estimate_id': estimate_id}


def archive(conn, ledger_id, data, source='desktop'):
    estimate_id = receivables.identifier(data.get('estimate_id'), 'estimate')
    if data.get('confirmed') is not True:
        raise store.Invalid('Confirm that you want to archive this estimate.')
    items = _items(conn)
    idx, existing = _find(items, ledger_id, estimate_id)
    if existing is None:
        raise store.Invalid('Estimate not found in this register.')
    if existing.get('converted_invoice_id'):
        raise store.Invalid('A converted estimate cannot be archived separately.')
    if existing.get('status') == 'archived':
        return {'estimate_id': estimate_id, 'archived': True}
    existing['status'] = 'archived'
    existing['archived_at'] = store.now()
    existing['updated_at'] = store.now()
    existing['revision'] = int(existing.get('revision') or 1) + 1
    items[idx] = existing
    _save_all(conn, items)
    store.hist(conn, 'archive', 'receivable_estimate', estimate_id, ledger_id,
               'Estimate archived', before={'status': 'draft'}, after={'status': 'archived'}, source=source)
    return {'estimate_id': estimate_id}


def convert(conn, ledger_id, data, source='desktop'):
    estimate_id = receivables.identifier(data.get('estimate_id'), 'estimate')
    items = _items(conn)
    idx, existing = _find(items, ledger_id, estimate_id)
    if existing is None:
        raise store.Invalid('Estimate not found in this register.')
    if existing.get('converted_invoice_id'):
        return {'estimate_id': estimate_id, 'invoice_id': existing['converted_invoice_id'], 'already_converted': True}
    if existing.get('status') == 'archived':
        raise store.Invalid('An archived estimate cannot be converted.')
    # Build invoice payload from estimate; dates default sensibly but user can supply overrides.
    invoice_date = _doc_date(data.get('invoice_date') or existing.get('estimate_date'), 'invoice date')
    due_date = data.get('due_date') if data.get('due_date') not in (None, '') else existing.get('valid_until')
    due_date = _doc_date(due_date, 'due date', required=False)
    payload = {
        'op_id': hashlib.sha256(('estimate-convert:' + estimate_id).encode()).hexdigest()[:32],
        'party': existing['party'],
        'reference': existing.get('reference') or '',
        'description': existing.get('description') or '',
        'invoice_date': invoice_date,
        'amount': existing['amount'],
    }
    if due_date:
        payload['due_date'] = due_date
    if existing.get('income_account_id'):
        payload['income_account_id'] = existing['income_account_id']
    if existing.get('party_id'):
        payload['party_id'] = existing['party_id']
    result = receivables.create(conn, ledger_id, payload, source)
    invoice_id = result.get('invoice_id') if isinstance(result, dict) else None
    if not invoice_id:
        raise store.Invalid('The invoice could not be created from this estimate.')
    existing['status'] = 'converted'
    existing['converted_invoice_id'] = invoice_id
    existing['converted_at'] = store.now()
    existing['updated_at'] = store.now()
    existing['revision'] = int(existing.get('revision') or 1) + 1
    items[idx] = existing
    _save_all(conn, items)
    store.hist(conn, 'convert', 'receivable_estimate', estimate_id, ledger_id,
               'Estimate converted to invoice for ' + existing['party'],
               before={'status': 'draft', 'converted_invoice_id': None},
               after={'status': 'converted', 'converted_invoice_id': invoice_id}, source=source)
    return {'estimate_id': estimate_id, 'invoice_id': invoice_id}
