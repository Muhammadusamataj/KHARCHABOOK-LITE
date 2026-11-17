"""Windows liabilities and their explicit links to booked ledger expenses."""
from datetime import date
import hashlib
import json
import re
from uuid import uuid4

import project_file
import store


def identifier(value, label):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{32}', value):
        raise store.Invalid(f'Choose a valid {label}.')
    return value


def text(value, limit, label, required=False):
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        raise store.Invalid(f'Enter a valid {label}.')
    return value.strip()


def bill_date(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise store.Invalid(f'Enter a valid {label}.')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise store.Invalid(f'Enter a valid {label}.') from None


def replay(conn, payload, action, ledger_id):
    operation_id = identifier(payload['op_id'], 'operation ID')
    body = {key: val for key, val in payload.items() if key not in ('op_id', 'reviewed_duplicates')}
    encoded = json.dumps([action, ledger_id, body], sort_keys=True, separators=(',', ':')).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    prior = conn.execute('SELECT digest,result FROM payable_operations WHERE id=?', (operation_id,)).fetchone()
    if prior and prior['digest'] != digest:
        raise store.Invalid('This operation ID was already used with different details.')
    return operation_id, digest, json.loads(prior['result']) if prior else None


def record_operation(conn, operation_id, digest, result):
    conn.execute('INSERT INTO payable_operations(id,digest,result) VALUES (?,?,?)',
                 (operation_id, digest, json.dumps(result)))
    return result


def describe(conn, bill):
    bill = dict(bill)
    settlements = [dict(row) for row in conn.execute(
        'SELECT s.*, e.id AS current_id, e.ledger_id AS current_ledger, e.amount AS current_amount,'
        ' e.direction AS current_direction, e.created_at AS current_created_at'
        ' FROM payable_settlements s LEFT JOIN expenses e ON e.id=s.expense_id'
        ' WHERE s.bill_id=? ORDER BY s.rowid', (bill['id'],))]
    requires_review = False
    for item in settlements:
        item['matches'] = (item.pop('current_id'), item.pop('current_ledger'), item.pop('current_amount'),
                           item.pop('current_direction'), item.pop('current_created_at')) == (
            item['expense_id'], bill['ledger_id'], abs(item['amount']),
            'expense' if item['amount'] > 0 else 'adjustment', item['expense_created_at'])
        requires_review |= not item['matches']
    paid = sum(row['amount'] for row in settlements)
    if requires_review:
        status, paid, outstanding = 'needs_review', None, None
    else:
        outstanding = bill['amount'] - paid
        status = 'unpaid' if not paid else ('paid' if not outstanding else 'partial')
    return {**bill, 'status': status, 'paid': paid, 'outstanding': outstanding, 'settlements': settlements}


def bills(conn, ledger_id):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    return {'items': [describe(conn, row) for row in conn.execute(
        'SELECT * FROM payable_bills WHERE ledger_id=? ORDER BY invoice_date DESC, rowid DESC', (ledger_id,))]}


def create(conn, ledger_id, data, source='desktop'):
    if not isinstance(data, dict) or 'op_id' not in data:
        raise store.Invalid('An operation ID is required.')
    operation_id, digest, prior = replay(conn, data, 'create bill', ledger_id)
    if prior is not None:
        return prior
    ledger = store.get_ledger(conn, ledger_id)
    if not ledger:
        raise store.Invalid('Register not found.')
    amount = data.get('amount')
    if type(amount) is not int or not 0 < amount <= store.MAX_AMOUNT:
        raise store.Invalid('Enter a positive payable amount in whole rupees.')
    invoice = bill_date(data.get('invoice_date'), 'invoice date')
    due = bill_date(data['due_date'], 'due date') if data.get('due_date') else None
    if due and due < invoice:
        raise store.Invalid('The due date must be on or after the invoice date.')
    agreement = data.get('agreement_id') or None
    if agreement and (not isinstance(agreement, str) or ledger['type'] != 'plot' or
                      agreement not in store.get_meta(conn, project_file.COMMITMENT_PREFIX + ledger_id, {})):
        raise store.Invalid('Choose an agreement from this register.')
    bill = {
        'id': uuid4().hex, 'ledger_id': ledger_id, 'party': text(data.get('party'), 150, 'supplier or contractor', True),
        'reference': text(data.get('reference', ''), 120, 'bill reference'),
        'description': text(data.get('description'), 500, 'bill description', True),
        'invoice_date': invoice, 'due_date': due, 'amount': amount, 'agreement_id': agreement, 'created_at': store.now(),
    }
    conn.execute('INSERT INTO payable_bills(id,ledger_id,party,reference,description,invoice_date,due_date,amount,'
                 'agreement_id,created_at) VALUES (:id,:ledger_id,:party,:reference,:description,:invoice_date,'
                 ':due_date,:amount,:agreement_id,:created_at)', bill)
    store.hist(conn, 'create', 'payable_bill', bill['id'], ledger_id, 'Payable bill recorded', after=bill, source=source)
    return record_operation(conn, operation_id, digest, {'bill_id': bill['id']})


def settle(conn, ledger_id, data, duplicate_review, source='desktop'):
    if not isinstance(data, dict) or 'op_id' not in data:
        raise store.Invalid('An operation ID is required.')
    operation_id, digest, prior = replay(conn, data, 'settle bill', ledger_id)
    if prior is not None:
        return prior
    bill_id = identifier(data.get('bill_id'), 'bill')
    row = conn.execute('SELECT * FROM payable_bills WHERE id=? AND ledger_id=?', (bill_id, ledger_id)).fetchone()
    if not row or not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Payable bill not found in this register.')
    bill = describe(conn, row)
    if bill['status'] == 'needs_review':
        raise store.Invalid('Review the changed or missing linked payments before settling this bill.')

    existing = data.get('expense_id')
    details = data.get('expense')
    if (existing is None) == (details is None):
        raise store.Invalid('Choose one existing entry or enter one new payment.')
    reverses = data.get('reverses') or None
    if reverses:
        identifier(reverses, 'payment to reverse')
    direction = 'adjustment' if reverses else 'expense'
    if existing is not None:
        if not isinstance(existing, str):
            raise store.Invalid('Choose an existing ledger entry.')
        expense = store.get_expense(conn, existing)
        if not expense or expense['ledger_id'] != ledger_id or expense['direction'] != direction:
            raise store.Invalid('Choose an entry of the correct type from this register.')
        if conn.execute('SELECT 1 FROM payable_settlements WHERE expense_id=?', (existing,)).fetchone():
            raise store.Invalid('This ledger entry is already linked to a payable.')
    else:
        if not isinstance(details, dict):
            raise store.Invalid('Enter the new payment details.')
        if details.get('direction', direction) != direction:
            raise store.Invalid('Use the correct expense or adjustment type for this action.')
        details = {**details, 'ledger_id': ledger_id, 'direction': direction, 'plot_acquisition': False}
        expense = store.clean_expense(details)
    amount = expense['amount']
    if amount <= 0:
        raise store.Invalid('Use a payment amount greater than zero.')
    if reverses:
        original = next((item for item in bill['settlements'] if item['id'] == reverses and item['amount'] > 0), None)
        refunded = -sum(item['amount'] for item in bill['settlements'] if item['reverses_id'] == reverses)
        if not original or amount > original['amount'] - refunded:
            raise store.Invalid('The reversal exceeds the remaining amount of that payment.')
    elif amount > bill['outstanding']:
        raise store.Invalid('The payment exceeds the outstanding bill amount.')

    if existing is None:
        review = duplicate_review(details)
        if review:
            return review
        existing = store.add_expense(conn, details, source=source, batch='payable-' + operation_id)
        expense = store.get_expense(conn, existing)
    applied = -amount if reverses else amount
    settlement = {
        'id': uuid4().hex, 'bill_id': bill_id, 'expense_id': existing, 'amount': applied,
        'expense_created_at': expense['created_at'], 'reverses_id': reverses, 'created_at': store.now(),
    }
    conn.execute('INSERT INTO payable_settlements(id,bill_id,expense_id,amount,expense_created_at,reverses_id,created_at)'
                 ' VALUES (:id,:bill_id,:expense_id,:amount,:expense_created_at,:reverses_id,:created_at)', settlement)
    store.hist(conn, 'create', 'payable_settlement', settlement['id'], ledger_id,
               'Payable reversal linked' if reverses else 'Payable payment linked',
               before={'paid': bill['paid'], 'outstanding': bill['outstanding']},
               after={**settlement, 'paid': bill['paid'] + applied, 'outstanding': bill['outstanding'] - applied},
               batch='payable-' + operation_id, source=source)
    return record_operation(conn, operation_id, digest, {
        'settlement_id': settlement['id'], 'bill_id': bill_id, 'expense_id': existing,
    })
