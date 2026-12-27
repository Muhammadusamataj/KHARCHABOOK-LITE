"""Windows liabilities and their explicit links to booked ledger expenses."""
from datetime import date
import hashlib
import json
import math
import re
from uuid import uuid4

import accounting
import attachments
import project_file
import store


OWNER = 'bill:'  # unpaid-bill receipts live in attachments.expense_id with this token
AGING_BUCKETS = (('0_30', '0-30 days'), ('31_60', '31-60 days'), ('61_90', '61-90 days'), ('90_plus', 'Over 90 days'))


def identifier(value, label):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{32}', value):
        raise store.Invalid(f'Choose a valid “{label}”.')
    return value


def text(value, limit, label, required=False):
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        raise store.Invalid(f'Enter a valid “{label}”.')
    return value.strip()


def bill_date(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise store.Invalid(f'Enter a valid “{label}”.')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise store.Invalid(f'Enter a valid “{label}”.') from None


def replay(conn, payload, action, ledger_id):
    if not isinstance(payload, dict):
        raise store.Invalid('Enter valid payable details.')
    operation_id = identifier(payload.get('op_id'), 'operation ID')
    body = {key: val for key, val in payload.items() if key not in ('op_id', 'reviewed_duplicates')}
    encoded = json.dumps([action, ledger_id, body], sort_keys=True, separators=(',', ':')).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    prior = conn.execute('SELECT digest,result FROM payable_operations WHERE id=?', (operation_id,)).fetchone()
    if prior and prior['digest'] != digest:
        raise store.Invalid('This operation ID was already used with different details.')
    return operation_id, digest, json.loads(prior['result']) if prior else None


def record_operation(conn, operation_id, digest, result):
    conn.execute('INSERT INTO payable_operations(id,bill_id,digest,result) VALUES (?,?,?,?)',
                 (operation_id, result['bill_id'], digest, json.dumps(result)))
    return result


def describe(conn, bill):
    bill = dict(bill)
    settlements = [dict(row) for row in conn.execute(
        'SELECT s.*, e.id AS current_id, e.ledger_id AS current_ledger, e.amount AS current_amount,'
        ' e.direction AS current_direction, e.created_at AS current_created_at'
        ' FROM payable_settlements s LEFT JOIN expenses e ON e.id=s.expense_id'
        ' WHERE s.bill_id=? ORDER BY s.rowid', (bill['id'],))]
    requires_review = False
    booked_paid = 0
    for item in settlements:
        entry_exists = item['current_id'] is not None
        item['matches'] = (item.pop('current_id'), item.pop('current_ledger'), item.pop('current_amount'),
                           item.pop('current_direction'), item.pop('current_created_at')) == (
            item['expense_id'], bill['ledger_id'], abs(item['amount']),
            'expense' if item['amount'] > 0 else 'adjustment', item['expense_created_at'])
        # a reviewed journal reversal cancelled this payment's posting (2.8.1 design): unlink it to finish
        item['posting_reversed'] = not item['unlinked_at'] and accounting.already_reversed(conn, 'settlement', item['id'])
        if not item['unlinked_at'] and (not item['matches'] or item['posting_reversed']):
            requires_review = True
        if not item['unlinked_at'] and entry_exists and not item['posting_reversed']:
            booked_paid += item['amount']   # a deleted payment entry's posting is compensated
    paid = sum(row['amount'] for row in settlements if not row['unlinked_at'])
    # A reviewed journal reversal of the bill's latest posting cancels it in the books.
    posting_reversed = not bill['archived_at'] and accounting.already_reversed(conn, 'bill', bill['id'], 'bill_repost')
    if bill['archived_at']:
        status, outstanding, booked = 'archived', None, None
    else:
        # What the supplier account still says is owed; unknown when the bill's own
        # posting was cancelled (subtracting kept payments once made it negative).
        booked = None if posting_reversed else bill['amount'] - booked_paid
        if requires_review:
            status, paid, outstanding = 'needs_review', None, None
        elif posting_reversed:
            status, outstanding = 'needs_review', None
        else:
            outstanding = bill['amount'] - paid
            status = 'unpaid' if not paid else ('paid' if not outstanding else 'partial')
    return {**bill, 'status': status, 'paid': paid, 'outstanding': outstanding, 'booked_outstanding': booked,
            'posting_reversed': posting_reversed, 'payment_review': requires_review, 'settlements': settlements,
            'receipt_count': len(attachments.list_for(conn, OWNER + bill['id']))}


def bills(conn, ledger_id):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    return {'items': [describe(conn, row) for row in conn.execute(
        'SELECT * FROM payable_bills WHERE ledger_id=? ORDER BY invoice_date DESC, rowid DESC', (ledger_id,))]}


def _aging_bucket(due_date, as_of):
    days = (as_of - date.fromisoformat(due_date)).days
    if days < 0:
        days = 0
    if days <= 30:
        return '0_30'
    if days <= 60:
        return '31_60'
    if days <= 90:
        return '61_90'
    return '90_plus'


def aging(conn, ledger_id, as_of=None):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    today = as_of or date.today()
    if isinstance(today, str):
        try:
            today = date.fromisoformat(today)
        except ValueError:
            raise store.Invalid('Enter a valid as-of date.') from None
    buckets = {key: {'label': label, 'count': 0, 'amount': 0} for key, label in AGING_BUCKETS}
    no_due = {'label': 'No due date', 'count': 0, 'amount': 0}
    review = {'label': 'Needs review', 'count': 0, 'amount': 0}
    rows = []
    for row in conn.execute('SELECT * FROM payable_bills WHERE ledger_id=? ORDER BY invoice_date DESC, rowid DESC', (ledger_id,)):
        bill = describe(conn, row)
        if bill['archived_at'] or bill['status'] == 'paid':
            continue
        entry = {'id': bill['id'], 'party': bill['party'], 'reference': bill['reference'],
                 'description': bill['description'], 'invoice_date': bill['invoice_date'],
                 'due_date': bill['due_date'], 'amount': bill['amount'], 'outstanding': bill['outstanding'],
                 'status': bill['status'], 'bucket': None}
        if bill['outstanding'] is None or bill['status'] == 'needs_review':
            review['count'] += 1
            # A bill in review still counts what the supplier account says is owed for it
            # (its posting less the payments still posted), so aging agrees with the books.
            # Unknown (None) is never guessed and never subtracted.
            if bill['booked_outstanding'] is not None:
                review['amount'] += bill['booked_outstanding']
            entry['bucket'] = 'needs_review'
        elif not bill['due_date']:
            no_due['count'] += 1
            no_due['amount'] += bill['outstanding']
            entry['bucket'] = 'no_due_date'
        else:
            bucket = _aging_bucket(bill['due_date'], today)
            buckets[bucket]['count'] += 1
            buckets[bucket]['amount'] += bill['outstanding']
            entry['bucket'] = bucket
        rows.append(entry)
    total = sum(b['amount'] for b in buckets.values()) + no_due['amount']
    return {
        'as_of': today.isoformat(),
        'buckets': [*({'key': key, **buckets[key]} for key, _ in AGING_BUCKETS),
                    {'key': 'no_due_date', **no_due},
                    {'key': 'needs_review', **review}],
        'total_outstanding': total,
        # Aged total above leaves out bills still in review; show them so the owner
        # always sees the full amount owed.
        'review_outstanding': review['amount'],
        'grand_total': total + review['amount'],
        'total_count': sum(b['count'] for b in buckets.values()) + no_due['count'] + review['count'],
        'items': rows,
    }


def statement_parties(conn, ledger_id):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    seen = {}
    for row in conn.execute('SELECT party FROM payable_bills WHERE ledger_id=? ORDER BY party', (ledger_id,)):
        name = (row['party'] or '').strip()
        if not name or name in seen:
            continue
        pid, status = accounting.party_from_text(conn, name, create_proposal=False)
        party = accounting.get_party(conn, pid) if pid else None
        seen[name] = {'party': name, 'party_id': pid, 'party_name': party['name'] if party else name,
                      'status': status}
    return {'items': list(seen.values())}


def statement_export(conn, ledger_id, party_name, fmt, fontdir, dfrom=None, dto=None):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    party_name = text(party_name, 150, 'supplier', True)
    if party_name not in {row['party'] for row in conn.execute('SELECT party FROM payable_bills WHERE ledger_id=?', (ledger_id,))}:
        raise store.Invalid('Choose a supplier from this register.')
    pid, _ = accounting.party_from_text(conn, party_name, create_proposal=False)
    if not pid:
        raise store.Invalid('This supplier is not linked to a party record yet. Open Accounts and review the supplier name first.')
    return accounting.export_ledger(conn, {'kind': 'party', 'party_id': pid, 'ledger_id': ledger_id,
                                          'from': dfrom, 'to': dto}, fmt, fontdir)


def clean_bill(conn, ledger_id, data):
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
    return {
        'party': text(data.get('party'), 150, 'supplier or contractor', True),
        'reference': text(data.get('reference', ''), 120, 'bill reference'),
        'description': text(data.get('description'), 500, 'bill description', True),
        'invoice_date': invoice, 'due_date': due, 'amount': amount, 'agreement_id': agreement,
    }


def create(conn, ledger_id, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, 'create bill', ledger_id)
    if prior is not None:
        return prior
    bill = {'id': uuid4().hex, 'ledger_id': ledger_id, 'created_at': store.now(), **clean_bill(conn, ledger_id, data)}
    conn.execute('INSERT INTO payable_bills(id,ledger_id,party,reference,description,invoice_date,due_date,amount,'
                 'agreement_id,created_at) VALUES (:id,:ledger_id,:party,:reference,:description,:invoice_date,'
                 ':due_date,:amount,:agreement_id,:created_at)', bill)
    if data.get('party_id'):
        linked, state = accounting.party_from_text(conn, bill['party'], create_proposal=False)
        if state == 'reviewed' and linked and linked != data['party_id']:   # never move an already-reviewed name's history silently
            raise store.Invalid('This name is already linked to another party. Change the link in Accounts › Party Master first.')
        accounting.link_party(conn, {'source_value': bill['party'], 'party_id': data['party_id']}, source)
    if data.get('account_id'):
        accounting.review_mapping(conn, {'source_kind': 'bill', 'scope': ledger_id,
                                         'source_value': bill['id'], 'account_id': data['account_id']}, source)
    accounting.on_bill(conn, bill, op_id=operation_id, source=source)
    store.hist(conn, 'create', 'payable_bill', bill['id'], ledger_id, 'Payable bill recorded', after=bill, source=source)
    return record_operation(conn, operation_id, digest, {'bill_id': bill['id']})


def entry_status(conn, ledger_id):
    """Status of register entries that pay a supplier bill, for the register's Status pills:
    {expense_id: 'paid' | 'partial' | 'needs_review'}. Entries without a bill are not listed (plain paid expenses)."""
    out = {}
    for row in conn.execute('SELECT * FROM payable_bills WHERE ledger_id=? AND archived_at IS NULL', (ledger_id,)):
        bill = describe(conn, row)
        for s in active_settlements(bill):
            if s['amount'] > 0:
                out[s['expense_id']] = bill['status']
    return out


def get_bill(conn, ledger_id, bill_id):
    bill_id = identifier(bill_id, 'bill')
    row = conn.execute('SELECT * FROM payable_bills WHERE id=? AND ledger_id=?', (bill_id, ledger_id)).fetchone()
    if not row or not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Payable bill not found in this register.')
    if row['archived_at']:
        raise store.Invalid('This payable bill is archived.')
    return describe(conn, row)


def active_settlements(bill):
    return [row for row in bill['settlements'] if not row['unlinked_at']]


def get_bill_any(conn, bill_id):
    """Look up an active bill without a ledger filter (read-only receipt routes)."""
    bill_id = identifier(bill_id, 'bill')
    row = conn.execute('SELECT * FROM payable_bills WHERE id=?', (bill_id,)).fetchone()
    if not row or not store.get_ledger(conn, row['ledger_id']):
        raise store.Invalid('Payable bill not found.')
    if row['archived_at']:
        raise store.Invalid('This payable bill is archived.')
    return describe(conn, row)


def bill_receipts(conn, bill_id):
    """Receipts saved against an unpaid bill. No expense or posting row exists for them."""
    return attachments.list_for(conn, OWNER + identifier(bill_id, 'bill'))


def add_bill_receipt(conn, ledger_id, bill_id, src, name, source='desktop', info=None, aid=None, batch=None):
    """Store a receipt on an unpaid bill using the existing immutable attachment store.

    The owner token is `bill:<id>`; there is deliberately no expense row, payment date,
    payment source or journal for an unpaid bill. The receipt moves to the real payment
    entry when the first settlement is recorded.
    """
    bill = get_bill(conn, ledger_id, bill_id)
    a = attachments.create_reference(conn, OWNER + bill['id'], src, name, source,
                                     info=info, aid=aid, batch=batch)
    store.hist(conn, 'create', 'attachment', a['id'], ledger_id,
               'Bill receipt “' + a['name'] + '” saved for ' + bill['party'] +
               ' (it will attach to the first payment)',
               after={'id': a['id'], 'expense_id': OWNER + bill['id'], 'name': a['name']},
               batch=batch, source=source)
    return a


def remove_bill_receipt(conn, aid, source='desktop', batch=None):
    """Soft-delete one bill-owned receipt, keeping its history id for undo."""
    a = attachments.get(conn, aid, include_deleted=True)
    if not a or not str(a.get('expense_id') or '').startswith(OWNER):
        raise store.Invalid('This receipt is not a bill receipt.')
    bill_id = a['expense_id'][len(OWNER):]
    ledger_id = None
    try:
        ledger_id = get_bill_any(conn, bill_id)['ledger_id']
    except store.Invalid:
        pass
    if not a.get('deleted_at'):
        conn.execute('UPDATE attachments SET deleted_at=? WHERE id=?', (store.now(), aid))
        store.hist(conn, 'delete', 'attachment', aid, ledger_id,
                   'Bill receipt “' + a['name'] + '” removed',
                   before=attachments.public(a), batch=batch, source=source)
    return attachments.public(attachments.get(conn, aid, include_deleted=True))


def restore_bill_receipt(conn, aid, source='desktop'):
    """Restore a removed bill receipt, but only while its bill is still available."""
    a = attachments.get(conn, aid, include_deleted=True)
    if not a or not str(a.get('expense_id') or '').startswith(OWNER):
        raise store.Invalid('This receipt is not a bill receipt.')
    bill = get_bill_any(conn, a['expense_id'][len(OWNER):])
    if not a.get('deleted_at'):
        raise store.Invalid('This receipt is already attached.')
    conn.execute('UPDATE attachments SET deleted_at=NULL WHERE id=?', (aid,))
    store.hist(conn, 'restore', 'attachment', aid, bill['ledger_id'],
               'Bill receipt “' + a['name'] + '” restored',
               after=attachments.public(attachments.get(conn, aid)), source=source)
    return {'ledger_id': bill['ledger_id'], 'id': bill['id']}


def attach_bill_receipts(conn, bill_id, expense_id, ledger_id, source='desktop', batch=None):
    """Move staged bill receipts onto the real payment entry. A no-op after the first payment."""
    owner = OWNER + bill_id
    rows = [dict(r) for r in conn.execute(
        'SELECT id FROM attachments WHERE expense_id=? AND deleted_at IS NULL ORDER BY rowid', (owner,))]
    for r in rows:
        conn.execute('UPDATE attachments SET expense_id=? WHERE id=?', (expense_id, r['id']))
        store.hist(conn, 'update', 'attachment', r['id'], ledger_id,
                   'Bill receipt attached to the first payment',
                   before={'expense_id': owner}, after={'expense_id': expense_id},
                   batch=batch, source=source)
    return len(rows)


def settle(conn, ledger_id, data, duplicate_review, source='desktop'):
    operation_id, digest, prior = replay(conn, data, 'settle bill', ledger_id)
    if prior is not None:
        return prior
    bill = get_bill(conn, ledger_id, data.get('bill_id'))
    bill_id = bill['id']
    if bill['status'] == 'needs_review':
        if not bill['payment_review']:
            raise store.Invalid('This bill was cancelled by a reviewed journal reversal. Edit it to post it again, or archive it.')
        raise store.Invalid('Review the changed or missing linked payments before settling this bill.')

    existing = data.get('expense_id')
    details = data.get('expense')
    if (existing is None) == (details is None):
        raise store.Invalid('Choose one existing entry or enter one new payment.')
    reverses = data.get('reverses') or None
    if reverses:
        identifier(reverses, 'payment to reverse')
    direction = 'adjustment' if reverses else 'expense'
    linked_existing = False
    if existing is not None:
        if not isinstance(existing, str):
            raise store.Invalid('Choose an existing ledger entry.')
        expense = store.get_expense(conn, existing)
        if not expense or expense['ledger_id'] != ledger_id or expense['direction'] != direction:
            raise store.Invalid('Choose an entry of the correct type from this register.')
        linked_existing = True
        import construction_stock
        if construction_stock.protects_expense(conn, ledger_id, existing):
            construction_stock.detach_entry(conn, ledger_id, existing, source, 'Linked as supplier bill payment')
        if conn.execute('SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL', (existing,)).fetchone():
            raise store.Invalid('This ledger entry is already linked to a payable.')
        if conn.execute('SELECT 1 FROM advances WHERE expense_id=? AND reverses_id IS NULL', (existing,)).fetchone():
            raise store.Invalid('This ledger entry is already recorded as a contractor advance. '
                                'One payment cannot be both an advance and a settlement.')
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
        active = active_settlements(bill)
        original = next((item for item in active if item['id'] == reverses and item['amount'] > 0), None)
        refunded = -sum(item['amount'] for item in active if item['reverses_id'] == reverses)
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
    if not reverses:
        # A real payment is now the evidence. Move any receipt that was saved while the
        # bill was unpaid onto this payment entry, in the same transaction. No second
        # posting and no invented payment date/source are created by the move.
        attach_bill_receipts(conn, bill_id, existing, ledger_id, source=source,
                             batch='payable-' + operation_id)
    applied = -amount if reverses else amount
    if linked_existing and store.get_meta(conn, store.UNPAID_PREFIX + existing):
        # The bill now tracks what is owed. Keeping the simple "Unpaid" marker
        # would count this entry in full in the register strip as well.
        conn.execute('DELETE FROM app_meta WHERE key=?', (store.UNPAID_PREFIX + existing,))
    settlement = {
        'id': uuid4().hex, 'bill_id': bill_id, 'expense_id': existing, 'amount': applied,
        'expense_created_at': expense['created_at'], 'reverses_id': reverses, 'created_at': store.now(),
    }
    conn.execute('INSERT INTO payable_settlements(id,bill_id,expense_id,amount,expense_created_at,reverses_id,created_at)'
                 ' VALUES (:id,:bill_id,:expense_id,:amount,:expense_created_at,:reverses_id,:created_at)', settlement)
    accounting.on_settlement(conn, {**settlement, 'expense_date': expense['date'],
                                    'description': expense['description']}, bill,
                             data.get('payment_account_id'), operation_id, source)
    conn.execute('UPDATE payable_bills SET revision=revision+1 WHERE id=?', (bill_id,))
    store.hist(conn, 'create', 'payable_settlement', settlement['id'], ledger_id,
               'Payable reversal linked' if reverses else 'Payable payment linked',
               before={'paid': bill['paid'], 'outstanding': bill['outstanding']},
               after={**settlement, 'paid': bill['paid'] + applied, 'outstanding': bill['outstanding'] - applied},
               batch='payable-' + operation_id, source=source)
    return record_operation(conn, operation_id, digest, {
        'settlement_id': settlement['id'], 'bill_id': bill_id, 'expense_id': existing,
    })


def correct(conn, ledger_id, action, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, action + ' bill', ledger_id)
    if prior is not None:
        return prior
    bill = get_bill(conn, ledger_id, data.get('bill_id'))
    bill_id = bill['id']
    revision = bill['revision'] + 1
    if action in ('edit', 'archive'):
        import construction_stock
        if construction_stock.protects_bill(conn, ledger_id, bill_id):
            construction_stock.detach_bill(conn, ledger_id, bill_id, source, f'Supplier bill {action}d')

    if action == 'edit':
        if type(data.get('revision')) is not int or data['revision'] != bill['revision']:
            raise store.Invalid('This bill changed. Reopen it before saving.')
        if bill['payment_review']:
            raise store.Invalid('Review the changed or missing linked payments before editing this bill.')
        edited = clean_bill(conn, ledger_id, data)
        if edited['amount'] < bill['paid']:
            raise store.Invalid('The bill amount cannot be lower than the applied payments.')
        conn.execute('UPDATE payable_bills SET party=:party,reference=:reference,description=:description,'
                     'invoice_date=:invoice_date,due_date=:due_date,amount=:amount,agreement_id=:agreement_id,'
                     'revision=:revision WHERE id=:id', {**edited, 'revision': revision, 'id': bill_id})
        before = {key: bill[key] for key in edited}
        accounting.correct_bill(conn, {**bill, **before}, {**bill, **edited, 'revision': revision},
                                operation_id, source)
        store.hist(conn, 'update', 'payable_bill', bill_id, ledger_id, 'Payable bill edited',
                   before=before, after=edited, source=source)
    elif action == 'archive':
        if data.get('confirmed') is not True:
            raise store.Invalid('Confirm that you want to archive this bill.')
        if bill['payment_review'] or bill['paid']:
            raise store.Invalid('Review or reverse the applied payments before archiving this bill.')
        archived_at = store.now()
        conn.execute('UPDATE payable_bills SET archived_at=?,revision=? WHERE id=?',
                     (archived_at, revision, bill_id))
        accounting.archive_bill(conn, bill, operation_id, source)
        store.hist(conn, 'archive', 'payable_bill', bill_id, ledger_id, 'Payable bill archived',
                   before={'archived_at': None}, after={'archived_at': archived_at}, source=source)
    elif action == 'unlink':
        settlement_id = identifier(data.get('settlement_id'), 'payment link')
        reason = text(data.get('reason'), 500, 'reason for correcting this link', True)
        active = active_settlements(bill)
        settled = next((row for row in active if row['id'] == settlement_id), None)
        if not settled:
            raise store.Invalid('Choose an active payment link from this bill.')
        if any(row['reverses_id'] == settlement_id for row in active):
            raise store.Invalid('Correct the linked reversals before unlinking this payment.')
        remaining = sum(row['amount'] for row in active) - settled['amount']
        if not 0 <= remaining <= bill['amount']:
            raise store.Invalid('This correction would leave the bill with an invalid paid amount.')
        when = store.now()
        conn.execute('UPDATE payable_settlements SET unlinked_at=?,unlink_reason=? WHERE id=?',
                     (when, reason, settlement_id))
        conn.execute('UPDATE payable_bills SET revision=? WHERE id=?', (revision, bill_id))
        accounting.unlink_settlement(conn, {**settled, 'ledger_id': bill['ledger_id']}, operation_id, source)
        store.hist(conn, 'unlink', 'payable_settlement', settlement_id, ledger_id, 'Payable link corrected',
                   before=settled, after={**settled, 'unlinked_at': when, 'unlink_reason': reason}, source=source)
    else:
        raise store.Invalid('Unknown payable correction.')

    return record_operation(conn, operation_id, digest, {'bill_id': bill_id, 'revision': revision})


def merge_preview(current, incoming):
    """Show incoming bill/link counts; matching is rechecked after ledger restoration."""
    bills = incoming.execute('SELECT COUNT(*) FROM payable_bills').fetchone()[0]
    links = incoming.execute('SELECT COUNT(*) FROM payable_settlements WHERE unlinked_at IS NULL').fetchone()[0]
    existing = {row[0] for row in current.execute('SELECT id FROM payable_bills')}
    shared = sum(row[0] in existing for row in incoming.execute('SELECT id FROM payable_bills'))
    return {'bills': bills, 'links': links, 'shared_ids': shared}


def merge(current, incoming, ledger_map, expense_map, batch, source):
    """Copy complete unseen bills under the surrounding Merge transaction."""
    result = {'payables_added': 0, 'payables_already_here': 0, 'payables_conflicted': 0,
              'payables_unmatched': 0, 'payable_links_added': 0}
    bill_fields = ('id', 'ledger_id', 'party', 'reference', 'description', 'invoice_date', 'due_date',
                   'amount', 'agreement_id', 'created_at', 'revision', 'archived_at')
    link_fields = ('id', 'bill_id', 'expense_id', 'amount', 'expense_created_at', 'reverses_id', 'created_at',
                   'unlinked_at', 'unlink_reason')

    def insert(table, fields, entity):
        values = ','.join('?' for _ in fields)
        current.execute(f'INSERT INTO {table}({",".join(fields)}) VALUES ({values})',
                        tuple(entity[field] for field in fields))

    for original in incoming.execute('SELECT * FROM payable_bills ORDER BY rowid'):
        original_id = original['id']
        ledger = ledger_map.get(original['ledger_id'])
        if not ledger:
            result['payables_unmatched'] += 1
            continue
        bill = {field: original[field] for field in bill_fields}
        bill['ledger_id'] = ledger
        links = [{field: row[field] for field in link_fields} for row in incoming.execute(
            'SELECT * FROM payable_settlements WHERE bill_id=? ORDER BY rowid', (original_id,))]
        source_ids = {}
        for link in links:
            old_expense = link['expense_id']
            link['expense_id'] = expense_map.get(old_expense, old_expense)
            source_ids[old_expense] = link['expense_id']
        local = current.execute('SELECT * FROM payable_bills WHERE id=?', (original_id,)).fetchone()
        if local:
            existing_links = [dict(row) for row in current.execute(
                'SELECT * FROM payable_settlements WHERE bill_id=? ORDER BY rowid', (original_id,))]
            outcome = 'payables_already_here' if dict(local) == bill and existing_links == links else 'payables_conflicted'
            result[outcome] += 1
            continue

        agreement = bill['agreement_id']
        if agreement and agreement not in store.get_meta(current, project_file.COMMITMENT_PREFIX + ledger, {}):
            result['payables_unmatched'] += 1
            continue

        seen_expenses = set()
        active = {link['id']: link for link in links if not link['unlinked_at']}
        refunds = {}
        outcome = None
        for link in links:
            if current.execute('SELECT 1 FROM payable_settlements WHERE id=?', (link['id'],)).fetchone():
                outcome = 'payables_conflicted'
                break
            if link['unlinked_at']:
                continue
            expenditure = current.execute('SELECT ledger_id,amount,direction,created_at FROM expenses WHERE id=?',
                                          (link['expense_id'],)).fetchone()
            direction = 'expense' if link['amount'] > 0 else 'adjustment'
            if not expenditure or tuple(expenditure) != (ledger, abs(link['amount']), direction, link['expense_created_at']):
                outcome = 'payables_unmatched'
                break
            if link['expense_id'] in seen_expenses or current.execute(
                'SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL', (link['expense_id'],)
            ).fetchone():
                outcome = 'payables_conflicted'
                break
            seen_expenses.add(link['expense_id'])
            if link['amount'] < 0:
                original_link = active.get(link['reverses_id'])
                if not original_link or original_link['amount'] <= 0:
                    outcome = 'payables_unmatched'
                    break
                used = refunds.get(original_link['id'], 0) - link['amount']
                if used > original_link['amount']:
                    outcome = 'payables_unmatched'
                    break
                refunds[original_link['id']] = used
            elif link['reverses_id']:
                outcome = 'payables_unmatched'
                break
        paid = sum(link['amount'] for link in active.values())
        if not 0 <= paid <= bill['amount'] or (bill['archived_at'] and paid):
            outcome = 'payables_unmatched'

        operations = list(incoming.execute('SELECT id,digest,result FROM payable_operations WHERE bill_id=?',
                                           (original_id,)))
        if not outcome and any(current.execute('SELECT 1 FROM payable_operations WHERE id=?', (op['id'],)).fetchone()
                               for op in operations):
            outcome = 'payables_conflicted'
        if outcome:
            result[outcome] += 1
            continue

        insert('payable_bills', bill_fields, bill)
        for link in links:
            insert('payable_settlements', link_fields, link)
        for op in operations:
            reply = json.loads(op['result'])
            if 'expense_id' in reply:
                reply['expense_id'] = source_ids.get(reply['expense_id'], reply['expense_id'])
            record_operation(current, op['id'], op['digest'], reply)
        source_entities = {bill['id'], *(link['id'] for link in links)}
        for entry in incoming.execute(
            "SELECT at,action,entity,entity_id,summary,before,after,batch,source FROM history"
            " WHERE ledger_id=? AND entity IN ('payable_bill','payable_settlement') ORDER BY id",
            (original['ledger_id'],),
        ):
            if entry['entity_id'] not in source_entities:
                continue
            current.execute('INSERT INTO history(at,action,entity,entity_id,summary,before,after,batch,source,ledger_id)'
                            ' VALUES (?,?,?,?,?,?,?,?,?,?)', (*tuple(entry), ledger))
        store.hist(current, 'import', 'payable_bill', original_id, ledger, 'Payable restored from backup',
                   after={**bill, 'settlement_ids': [link['id'] for link in links]}, source=source, batch=batch)
        result['payables_added'] += 1
        result['payable_links_added'] += len(active)
    return result


def convert_paid(conn, ledger_id, data, source='desktop'):
    """2.9.2: an entry saved as Paid was not (fully) paid. One step, nothing counted twice:
    unpaid  -> a supplier bill for the full amount; the entry leaves the register (Recently Deleted keeps it)
               and its receipts move to the bill, as for a bill saved unpaid.
    partial -> a supplier bill for the full amount; the entry stays as the part actually paid and is linked to
               the bill as its first payment.
    History records every step; Undo in Change history brings the entry back."""
    operation_id, digest, prior = replay(conn, data, 'convert paid entry', ledger_id)
    if prior is not None:
        return prior
    eid = identifier(data.get('expense_id'), 'entry')
    expense = store.get_expense(conn, eid)
    if not expense or expense['ledger_id'] != ledger_id:
        raise store.Invalid('Choose an entry from this register.')
    if expense['direction'] != 'expense' or expense.get('plot_acquisition'):
        raise store.Invalid('Only a normal expense can become unpaid or part paid.')
    if conn.execute('SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL', (eid,)).fetchone():
        raise store.Invalid('This entry already pays a supplier bill. Change it in Payables.')
    if conn.execute('SELECT 1 FROM advances WHERE expense_id=? AND reverses_id IS NULL', (eid,)).fetchone():
        raise store.Invalid('This entry is a contractor advance. Change it from that screen.')
    import construction_stock
    if construction_stock.protects_expense(conn, ledger_id, eid):
        construction_stock.detach_entry(conn, ledger_id, eid, source, 'Converted to unpaid or part paid')
    mode = data.get('mode')
    if mode not in ('unpaid', 'partial'):
        raise store.Invalid('Choose Unpaid or Part payment.')
    party = str(data.get('party') or (expense.get('supplier') or {}).get('name') or '').strip()
    if not party:
        raise store.Invalid('Write the supplier name: the unpaid amount is owed to them.')
    amount = int(expense['amount'])
    paid = None
    if mode == 'partial':
        try:
            paid_raw = float(data.get('paid_now'))
            if not math.isfinite(paid_raw):
                raise ValueError
            paid = int(round(paid_raw))
        except (TypeError, ValueError, OverflowError):
            raise store.Invalid('Enter how much was paid now.') from None
        if not 0 < paid < amount:
            raise store.Invalid('The amount paid now must be more than zero and less than the bill.')
        if expense.get('discount') or expense.get('rate_basis'):
            raise store.Invalid('This entry has a discount or rate basis. Make the part payment from the full expense form.')
    batch = 'convert-' + operation_id
    bill = create(conn, ledger_id, {'op_id': hashlib.sha256((operation_id + ':bill').encode()).hexdigest()[:32], 'party': party, 'reference': expense.get('voucher') or '',
                                    'description': expense['description'], 'invoice_date': expense['date'], 'amount': amount,
                                    'due_date': data.get('due_date') or None}, source)
    bill_id = bill['bill_id']
    store.hist(conn, 'create', 'payable_convert', bill_id, ledger_id,
               'Converted register entry to supplier bill',
               after={'bill_id': bill_id, 'mode': mode, 'expense_id': eid}, batch=batch, source=source)
    if mode == 'unpaid':
        for r in [dict(x) for x in conn.execute('SELECT id FROM attachments WHERE expense_id=? AND deleted_at IS NULL', (eid,))]:
            conn.execute('UPDATE attachments SET expense_id=? WHERE id=?', (OWNER + bill_id, r['id']))
            store.hist(conn, 'update', 'attachment', r['id'], ledger_id, 'Receipt moved to the unpaid supplier bill',
                       before={'expense_id': eid}, after={'expense_id': OWNER + bill_id}, batch=batch, source=source)
        store.delete_expense(conn, eid, source=source, batch=batch)
        result = {'bill_id': bill_id, 'expense_id': None}
    else:
        # The entry now pays a supplier bill: the bill tracks the rest, so the simple
        # "Unpaid" marker is cleared here (otherwise the register strip would count
        # the whole entry as unpaid while Payables counts the remainder too).
        keep = {k: expense.get(k) for k in ('ledger_id', 'date', 'voucher', 'description', 'category', 'subcategory', 'qty', 'unit', 'note', 'direction')}
        keep['unpaid'] = False
        store.update_expense(conn, eid, {**keep, 'amount': paid, 'rate': None if expense.get('qty') not in (None, 0, 1) else expense.get('rate')},
                             source=source, batch=batch)
        settle(conn, ledger_id, {'op_id': hashlib.sha256((operation_id + ':pay').encode()).hexdigest()[:32], 'bill_id': bill_id, 'expense_id': eid,
                                 'payment_account_id': data.get('payment_account_id')}, lambda d: None, source)
        result = {'bill_id': bill_id, 'expense_id': eid}
    return record_operation(conn, operation_id, digest, result)
