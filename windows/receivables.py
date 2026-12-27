"""Windows customer invoices and receipts.

A customer invoice recognises income and a receivable (never inferred from
expense-register totals). A receipt settles that receivable against an explicit
deposit account, or stays unresolved for review. Refunds and link corrections
post compensating journals instead of overwriting history.
"""
from datetime import date
import hashlib
import json
import re
from uuid import uuid4

import accounting
import store


AGING_BUCKETS = (('0_30', '0-30 days'), ('31_60', '31-60 days'), ('61_90', '61-90 days'), ('90_plus', 'Over 90 days'))


def identifier(value, label):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{32}', value):
        raise store.Invalid(f'Choose a valid “{label}”.')
    return value


def text(value, limit, label, required=False):
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        raise store.Invalid(f'Enter a valid “{label}”.')
    return value.strip()


def document_date(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise store.Invalid(f'Enter a valid “{label}”.')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise store.Invalid(f'Enter a valid “{label}”.') from None


def replay(conn, payload, action, ledger_id):
    if not isinstance(payload, dict):
        raise store.Invalid('Enter valid receivable details.')
    operation_id = identifier(payload.get('op_id'), 'operation ID')
    body = {key: val for key, val in payload.items() if key not in ('op_id', 'reviewed_duplicates')}
    encoded = json.dumps([action, ledger_id, body], sort_keys=True, separators=(',', ':')).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    prior = conn.execute('SELECT digest,result FROM receivable_operations WHERE id=?', (operation_id,)).fetchone()
    if prior and prior['digest'] != digest:
        raise store.Invalid('This operation ID was already used with different details.')
    return operation_id, digest, json.loads(prior['result']) if prior else None


def record_operation(conn, operation_id, digest, result):
    conn.execute('INSERT INTO receivable_operations(id,invoice_id,digest,result) VALUES (?,?,?,?)',
                 (operation_id, result['invoice_id'], digest, json.dumps(result)))
    return result


def active_credits(conn):
    """Credited amount per invoice from credits that are neither reversed nor archived."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='credit_allocations'").fetchone():
        return {}
    # A credit whose posting a reviewed journal reversal cancelled no longer reduces the receivable.
    cancelled = (" AND NOT EXISTS (SELECT 1 FROM journals j JOIN journals r ON r.reversal_of=j.id"
                 " AND r.source_kind='journal_reversal' WHERE j.source_kind='credit' AND j.source_id=cn.id)"
                 if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='journals'").fetchone() else '')
    rows = conn.execute(
        'SELECT ca.invoice_id, COALESCE(SUM(ca.amount),0) total FROM credit_allocations ca'
        ' JOIN credit_notes cn ON cn.id=ca.credit_id'
        ' WHERE ca.reversed_at IS NULL AND cn.reversed_at IS NULL AND cn.archived_at IS NULL' + cancelled +
        ' GROUP BY ca.invoice_id')
    return {row['invoice_id']: row['total'] for row in rows}


def describe(conn, invoice):
    invoice = dict(invoice)
    receipts = [dict(row) for row in conn.execute(
        'SELECT * FROM receivable_receipts WHERE invoice_id=? ORDER BY rowid', (invoice['id'],))]
    # A reviewed journal reversal (journal register) cancels a receipt's or the invoice's latest posting
    # (2.8.1 design). Count only what the books still count, so aging and the summary agree with the
    # receivable account, and mark the invoice for review until its own screen is used.
    for row in receipts:
        row['posting_reversed'] = not row['unlinked_at'] and accounting.already_reversed(conn, 'receipt', row['id'])
    received = sum(row['amount'] for row in receipts if not row['unlinked_at'] and not row['posting_reversed'])
    journal = conn.execute("SELECT needs_review FROM journals WHERE source_kind='invoice' AND source_id=?",
                           (invoice['id'],)).fetchone()
    needs_review = bool(journal and journal['needs_review'])
    credited = active_credits(conn).get(invoice['id'], 0)
    posting_reversed = not invoice['archived_at'] and accounting.already_reversed(conn, 'invoice', invoice['id'], 'invoice_repost')
    if invoice['archived_at']:
        status, outstanding = 'archived', None
    elif posting_reversed:
        # The invoice's own posting was cancelled in the journal register. Its
        # economic balance cannot be shown as a verified figure (and subtracting
        # receipts from a cancelled posting once produced a negative amount), so
        # it stays unknown until the invoice is fixed. Aging reports it under review.
        needs_review = True
        status, outstanding = 'needs_review', None
    elif any(row['posting_reversed'] for row in receipts):
        needs_review = True
        outstanding = invoice['amount'] - received - credited
        status = 'needs_review'
    else:
        outstanding = invoice['amount'] - received - credited
        status = ('unpaid' if not received and not credited
                  else 'paid' if outstanding == 0 else 'partial')
    return {**invoice, 'status': status, 'needs_review': needs_review, 'posting_reversed': posting_reversed,
            'received': received,
            'credited': credited, 'outstanding': outstanding, 'receipts': receipts}


def invoices(conn, ledger_id):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    return {'items': [describe(conn, row) for row in conn.execute(
        'SELECT * FROM receivable_invoices WHERE ledger_id=? ORDER BY invoice_date DESC, rowid DESC', (ledger_id,))]}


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
    for row in conn.execute('SELECT * FROM receivable_invoices WHERE ledger_id=? ORDER BY invoice_date DESC, rowid DESC', (ledger_id,)):
        invoice = describe(conn, row)
        if invoice['archived_at'] or invoice['status'] == 'paid':
            continue
        entry = {'id': invoice['id'], 'party': invoice['party'], 'reference': invoice['reference'],
                 'description': invoice['description'], 'invoice_date': invoice['invoice_date'],
                 'due_date': invoice['due_date'], 'amount': invoice['amount'], 'outstanding': invoice['outstanding'],
                 'status': invoice['status'], 'needs_review': invoice.get('needs_review', False), 'bucket': None}
        if invoice['outstanding'] is None or invoice.get('needs_review') or invoice['status'] == 'needs_review':
            review['count'] += 1
            if invoice['outstanding'] is not None:
                review['amount'] += invoice['outstanding']
            entry['bucket'] = 'needs_review'
        elif not invoice['due_date']:
            no_due['count'] += 1
            no_due['amount'] += invoice['outstanding']
            entry['bucket'] = 'no_due_date'
        else:
            bucket = _aging_bucket(invoice['due_date'], today)
            buckets[bucket]['count'] += 1
            buckets[bucket]['amount'] += invoice['outstanding']
            entry['bucket'] = bucket
        rows.append(entry)
    total = sum(b['amount'] for b in buckets.values()) + no_due['amount']
    return {
        'as_of': today.isoformat(),
        'buckets': [*({'key': key, **buckets[key]} for key, _ in AGING_BUCKETS),
                    {'key': 'no_due_date', **no_due},
                    {'key': 'needs_review', **review}],
        'total_outstanding': total,
        # Aged total above leaves out invoices still in review (for example a new,
        # unreviewed customer); show them so the full amount receivable is visible.
        'review_outstanding': review['amount'],
        'grand_total': total + review['amount'],
        'total_count': sum(b['count'] for b in buckets.values()) + no_due['count'] + review['count'],
        'items': rows,
    }


def statement_parties(conn, ledger_id):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    seen = {}
    for row in conn.execute('SELECT party FROM receivable_invoices WHERE ledger_id=? ORDER BY party', (ledger_id,)):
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
    party_name = text(party_name, 150, 'customer', True)
    if party_name not in {row['party'] for row in conn.execute('SELECT party FROM receivable_invoices WHERE ledger_id=?', (ledger_id,))}:
        raise store.Invalid('Choose a customer from this register.')
    pid, _ = accounting.party_from_text(conn, party_name, create_proposal=False)
    if not pid:
        raise store.Invalid('This customer is not linked to a party record yet. Open Accounts and review the customer name first.')
    return accounting.export_ledger(conn, {'kind': 'party', 'party_id': pid, 'ledger_id': ledger_id,
                                          'from': dfrom, 'to': dto}, fmt, fontdir)


def clean_invoice(conn, ledger_id, data):
    ledger = store.get_ledger(conn, ledger_id)
    if not ledger:
        raise store.Invalid('Register not found.')
    amount = data.get('amount')
    if type(amount) is not int or not 0 < amount <= store.MAX_AMOUNT:
        raise store.Invalid('Enter a positive invoice amount in whole rupees.')
    invoice_date = document_date(data.get('invoice_date'), 'invoice date')
    due = document_date(data['due_date'], 'due date') if data.get('due_date') else None
    if due and due < invoice_date:
        raise store.Invalid('The due date must be on or after the invoice date.')
    income_account_id = data.get('income_account_id') or None
    if income_account_id:
        income_account_id = identifier(income_account_id, 'income account')
        account = accounting.get_account(conn, income_account_id)
        if not account or account['grouping'] or not account['active'] or account['account_type'] != 'income':
            raise store.Invalid('Choose an active income posting account.')
    return {
        'party': text(data.get('party'), 150, 'customer', True),
        'reference': text(data.get('reference', ''), 120, 'invoice reference'),
        'description': text(data.get('description'), 500, 'invoice description', True),
        'invoice_date': invoice_date, 'due_date': due, 'amount': amount,
        'income_account_id': income_account_id,
    }


def create(conn, ledger_id, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, 'create invoice', ledger_id)
    if prior is not None:
        return prior
    clean = clean_invoice(conn, ledger_id, data)
    invoice = {'id': uuid4().hex, 'ledger_id': ledger_id, 'created_at': store.now(), **clean}
    conn.execute('INSERT INTO receivable_invoices(id,ledger_id,party,reference,description,invoice_date,due_date,amount,'
                 'income_account_id,created_at) VALUES (:id,:ledger_id,:party,:reference,:description,:invoice_date,'
                 ':due_date,:amount,:income_account_id,:created_at)', invoice)
    if data.get('party_id'):
        linked, state = accounting.party_from_text(conn, invoice['party'], create_proposal=False)
        if state == 'reviewed' and linked and linked != data['party_id']:   # never move an already-reviewed name's history silently
            raise store.Invalid('This name is already linked to another party. Change the link in Accounts › Party Master first.')
        accounting.link_party(conn, {'source_value': invoice['party'], 'party_id': data['party_id']}, source)
    if invoice['income_account_id']:
        accounting.review_mapping(conn, {'source_kind': 'invoice', 'scope': ledger_id,
                                         'source_value': invoice['id'],
                                         'account_id': invoice['income_account_id']}, source)
    accounting.on_invoice(conn, invoice, op_id=operation_id, source=source)
    store.hist(conn, 'create', 'receivable_invoice', invoice['id'], ledger_id,
               'Customer invoice recorded', after=invoice, source=source)
    return record_operation(conn, operation_id, digest, {'invoice_id': invoice['id']})


def get_invoice(conn, ledger_id, invoice_id):
    invoice_id = identifier(invoice_id, 'invoice')
    row = conn.execute('SELECT * FROM receivable_invoices WHERE id=? AND ledger_id=?',
                       (invoice_id, ledger_id)).fetchone()
    if not row or not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Customer invoice not found in this register.')
    if row['archived_at']:
        raise store.Invalid('This customer invoice is archived.')
    return describe(conn, row)


def active_receipts(invoice):
    return [row for row in invoice['receipts'] if not row['unlinked_at']]


def settle(conn, ledger_id, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, 'record receipt', ledger_id)
    if prior is not None:
        return prior
    invoice = get_invoice(conn, ledger_id, data.get('invoice_id'))
    invoice_id = invoice['id']
    amount = data.get('amount')
    if type(amount) is not int or amount == 0 or abs(amount) > store.MAX_AMOUNT:
        raise store.Invalid('Enter a receipt amount in whole rupees.')
    receipt_date = document_date(data.get('receipt_date'), 'receipt date')
    reference = text(data.get('reference', ''), 120, 'receipt reference')
    reverses = data.get('reverses') or None
    if reverses:
        identifier(reverses, 'receipt to reverse')
    payment_account_id = data.get('payment_account_id') or None
    if payment_account_id:
        payment_account_id = identifier(payment_account_id, 'deposit account')
        account = accounting.get_account(conn, payment_account_id)
        if not account or account['grouping'] or not account['active']:
            raise store.Invalid('Choose an active deposit posting account.')
    applied = -abs(amount) if reverses else abs(amount)
    active = active_receipts(invoice)
    if reverses:
        original = next((item for item in active if item['id'] == reverses and item['amount'] > 0
                         and not item['posting_reversed']), None)
        refunded = -sum(item['amount'] for item in active if item['reverses_id'] == reverses)
        if refunded:   # the database keeps one refund per receipt; say so instead of failing
            raise store.Invalid('This receipt already has a refund. Record any further refund against another receipt.')
        if not original or abs(amount) > original['amount'] - refunded:
            raise store.Invalid('The refund exceeds the remaining amount of that receipt.')
    elif invoice['outstanding'] is None:
        raise store.Invalid('Review this invoice before recording a receipt.')
    elif applied > invoice['outstanding']:
        raise store.Invalid('The receipt exceeds the outstanding invoice amount.')
    receipt = {
        'id': uuid4().hex, 'invoice_id': invoice_id, 'amount': applied,
        'receipt_date': receipt_date, 'reference': reference,
        'payment_account_id': payment_account_id, 'reverses_id': reverses, 'created_at': store.now(),
    }
    conn.execute('INSERT INTO receivable_receipts(id,invoice_id,amount,receipt_date,reference,payment_account_id,'
                 'reverses_id,created_at) VALUES (:id,:invoice_id,:amount,:receipt_date,:reference,'
                 ':payment_account_id,:reverses_id,:created_at)', receipt)
    accounting.on_receipt(conn, receipt, invoice, payment_account_id, operation_id, source)
    conn.execute('UPDATE receivable_invoices SET revision=revision+1 WHERE id=?', (invoice_id,))
    store.hist(conn, 'create', 'receivable_receipt', receipt['id'], ledger_id,
               'Customer refund recorded' if reverses else 'Customer receipt recorded',
               before={'received': invoice['received'], 'outstanding': invoice['outstanding']},
               after={**receipt, 'received': invoice['received'] + applied,
                      'outstanding': None if invoice['outstanding'] is None else invoice['outstanding'] - applied},
               source=source)
    return record_operation(conn, operation_id, digest, {
        'receipt_id': receipt['id'], 'invoice_id': invoice_id,
    })


def correct(conn, ledger_id, action, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, action + ' invoice', ledger_id)
    if prior is not None:
        return prior
    invoice = get_invoice(conn, ledger_id, data.get('invoice_id'))
    invoice_id = invoice['id']
    revision = invoice['revision'] + 1

    if action == 'edit':
        if type(data.get('revision')) is not int or data['revision'] != invoice['revision']:
            raise store.Invalid('This invoice changed. Reopen it before saving.')
        edited = clean_invoice(conn, ledger_id, data)
        if edited['amount'] < invoice['received'] + invoice.get('credited', 0):
            raise store.Invalid('The invoice amount cannot be lower than the receipts and credits already recorded.')
        conn.execute('UPDATE receivable_invoices SET party=:party,reference=:reference,description=:description,'
                     'invoice_date=:invoice_date,due_date=:due_date,amount=:amount,income_account_id=:income_account_id,'
                     'revision=:revision WHERE id=:id', {**edited, 'revision': revision, 'id': invoice_id})
        before = {key: invoice[key] for key in edited}
        accounting.correct_invoice(conn, {**invoice, **before},
                                   {**invoice, **edited, 'revision': revision}, operation_id, source)
        store.hist(conn, 'update', 'receivable_invoice', invoice_id, ledger_id, 'Customer invoice edited',
                   before=before, after=edited, source=source)
    elif action == 'archive':
        if data.get('confirmed') is not True:
            raise store.Invalid('Confirm that you want to archive this invoice.')
        if invoice['received'] or invoice.get('credited') or any(r['posting_reversed'] for r in active_receipts(invoice)):
            raise store.Invalid('Reverse the recorded receipts and credits before archiving this invoice.')
        archived_at = store.now()
        conn.execute('UPDATE receivable_invoices SET archived_at=?,revision=? WHERE id=?',
                     (archived_at, revision, invoice_id))
        accounting.archive_invoice(conn, invoice, operation_id, source)
        store.hist(conn, 'archive', 'receivable_invoice', invoice_id, ledger_id, 'Customer invoice archived',
                   before={'archived_at': None}, after={'archived_at': archived_at}, source=source)
    elif action == 'unlink':
        receipt_id = identifier(data.get('receipt_id'), 'receipt link')
        reason = text(data.get('reason'), 500, 'reason for correcting this link', True)
        active = active_receipts(invoice)
        receipt = next((row for row in active if row['id'] == receipt_id), None)
        if not receipt:
            raise store.Invalid('Choose an active receipt link from this invoice.')
        if any(row['reverses_id'] == receipt_id for row in active):
            raise store.Invalid('Correct the linked refunds before unlinking this receipt.')
        remaining = sum(row['amount'] for row in active) - receipt['amount']
        if not 0 <= remaining <= invoice['amount'] - invoice.get('credited', 0):
            raise store.Invalid('This correction would leave the invoice with an invalid received amount.')
        when = store.now()
        conn.execute('UPDATE receivable_receipts SET unlinked_at=?,unlink_reason=? WHERE id=?',
                     (when, reason, receipt_id))
        conn.execute('UPDATE receivable_invoices SET revision=? WHERE id=?', (revision, invoice_id))
        accounting.unlink_receipt(conn, {**receipt, 'ledger_id': ledger_id}, operation_id, source)
        store.hist(conn, 'unlink', 'receivable_receipt', receipt_id, ledger_id, 'Customer link corrected',
                   before=receipt, after={**receipt, 'unlinked_at': when, 'unlink_reason': reason}, source=source)
    else:
        raise store.Invalid('Unknown receivable correction.')

    return record_operation(conn, operation_id, digest, {'invoice_id': invoice_id, 'revision': revision})


def merge_preview(current, incoming):
    """Show incoming invoice/receipt counts; matching is rechecked after ledger restoration."""
    invoices = incoming.execute('SELECT COUNT(*) FROM receivable_invoices').fetchone()[0]
    receipts = incoming.execute('SELECT COUNT(*) FROM receivable_receipts WHERE unlinked_at IS NULL').fetchone()[0]
    existing = {row[0] for row in current.execute('SELECT id FROM receivable_invoices')}
    shared = sum(row[0] in existing for row in incoming.execute('SELECT id FROM receivable_invoices'))
    return {'invoices': invoices, 'receipts': receipts, 'shared_ids': shared}


def merge(current, incoming, ledger_map, batch, source):
    """Copy complete unseen invoices under the surrounding Merge transaction."""
    result = {'receivables_added': 0, 'receivables_already_here': 0, 'receivables_conflicted': 0,
              'receivables_unmatched': 0, 'receivable_receipts_added': 0}
    invoice_fields = ('id', 'ledger_id', 'party', 'reference', 'description', 'invoice_date', 'due_date',
                      'amount', 'income_account_id', 'created_at', 'revision', 'archived_at')
    receipt_fields = ('id', 'invoice_id', 'amount', 'receipt_date', 'reference', 'payment_account_id',
                      'reverses_id', 'created_at', 'unlinked_at', 'unlink_reason')

    def insert(table, fields, entity):
        values = ','.join('?' for _ in fields)
        current.execute(f'INSERT INTO {table}({",".join(fields)}) VALUES ({values})',
                        tuple(entity[field] for field in fields))

    for original in incoming.execute('SELECT * FROM receivable_invoices ORDER BY rowid'):
        original_id = original['id']
        ledger = ledger_map.get(original['ledger_id'])
        if not ledger:
            result['receivables_unmatched'] += 1
            continue
        invoice = {field: original[field] for field in invoice_fields}
        invoice['ledger_id'] = ledger
        receipts = [{field: row[field] for field in receipt_fields} for row in incoming.execute(
            'SELECT * FROM receivable_receipts WHERE invoice_id=? ORDER BY rowid', (original_id,))]
        local = current.execute('SELECT * FROM receivable_invoices WHERE id=?', (original_id,)).fetchone()
        if local:
            existing = [dict(row) for row in current.execute(
                'SELECT * FROM receivable_receipts WHERE invoice_id=? ORDER BY rowid', (original_id,))]
            outcome = 'receivables_already_here' if dict(local) == invoice and existing == receipts else 'receivables_conflicted'
            result[outcome] += 1
            continue

        seen = set()
        active = {row['id']: row for row in receipts if not row['unlinked_at']}
        refunds = {}
        outcome = None
        for row in receipts:
            if current.execute('SELECT 1 FROM receivable_receipts WHERE id=?', (row['id'],)).fetchone():
                outcome = 'receivables_conflicted'
                break
            if row['unlinked_at']:
                continue
            if row['id'] in seen:
                outcome = 'receivables_conflicted'
                break
            seen.add(row['id'])
            if row['amount'] < 0:
                original_receipt = active.get(row['reverses_id'])
                if not original_receipt or original_receipt['amount'] <= 0:
                    outcome = 'receivables_unmatched'
                    break
                used = refunds.get(original_receipt['id'], 0) - row['amount']
                if used > original_receipt['amount']:
                    outcome = 'receivables_unmatched'
                    break
                refunds[original_receipt['id']] = used
            elif row['reverses_id']:
                outcome = 'receivables_unmatched'
                break
        received = sum(row['amount'] for row in active.values())
        if not 0 <= received <= invoice['amount'] or (invoice['archived_at'] and received):
            outcome = 'receivables_unmatched'

        operations = list(incoming.execute('SELECT id,digest,result FROM receivable_operations WHERE invoice_id=?',
                                           (original_id,)))
        if not outcome and any(current.execute('SELECT 1 FROM receivable_operations WHERE id=?', (op['id'],)).fetchone()
                               for op in operations):
            outcome = 'receivables_conflicted'
        if outcome:
            result[outcome] += 1
            continue

        insert('receivable_invoices', invoice_fields, invoice)
        for row in receipts:
            insert('receivable_receipts', receipt_fields, row)
        for op in operations:
            record_operation(current, op['id'], op['digest'], json.loads(op['result']))
        entities = {invoice['id'], *(row['id'] for row in receipts)}
        for entry in incoming.execute(
            "SELECT at,action,entity,entity_id,summary,before,after,batch,source FROM history"
            " WHERE ledger_id=? AND entity IN ('receivable_invoice','receivable_receipt') ORDER BY id",
            (original['ledger_id'],),
        ):
            if entry['entity_id'] not in entities:
                continue
            current.execute('INSERT INTO history(at,action,entity,entity_id,summary,before,after,batch,source,ledger_id)'
                            ' VALUES (?,?,?,?,?,?,?,?,?,?)', (*tuple(entry), ledger))
        store.hist(current, 'import', 'receivable_invoice', original_id, ledger,
                   'Customer invoice restored from backup',
                   after={**invoice, 'receipt_ids': [row['id'] for row in receipts]}, source=source, batch=batch)
        result['receivables_added'] += 1
        result['receivable_receipts_added'] += len(active)
    return result
