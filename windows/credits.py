"""Windows customer credit notes.

A credit note reduces a customer's receivable without a cash movement: it debits
a reviewed income account and credits Accounts Receivable. It is applied to one
or more explicit customer invoices, is counted once by stable operation ID, and
a correction posts a compensating reversal instead of rewriting posted history.
No revenue, cash or balancing entry is ever inferred from expense-register totals.
"""
from datetime import date
import hashlib
import json
import re
from uuid import uuid4

import accounting
import receivables
import store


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
        raise store.Invalid('Enter valid credit note details.')
    operation_id = identifier(payload.get('op_id'), 'operation ID')
    body = {key: val for key, val in payload.items() if key not in ('op_id', 'reviewed_duplicates')}
    encoded = json.dumps([action, ledger_id, body], sort_keys=True, separators=(',', ':')).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    prior = conn.execute('SELECT digest,result FROM credit_operations WHERE id=?', (operation_id,)).fetchone()
    if prior and prior['digest'] != digest:
        raise store.Invalid('This operation ID was already used with different details.')
    return operation_id, digest, json.loads(prior['result']) if prior else None


def record_operation(conn, operation_id, digest, result):
    conn.execute('INSERT INTO credit_operations(id,credit_id,digest,result) VALUES (?,?,?,?)',
                 (operation_id, result['credit_id'], digest, json.dumps(result)))
    return result


def describe(conn, credit):
    credit = dict(credit)
    allocations = [dict(row) for row in conn.execute(
        'SELECT ca.*,i.reference invoice_reference,i.party invoice_party FROM credit_allocations ca'
        ' JOIN receivable_invoices i ON i.id=ca.invoice_id'
        ' WHERE ca.credit_id=? ORDER BY ca.rowid', (credit['id'],))]
    journal = conn.execute("SELECT needs_review FROM journals WHERE source_kind='credit' AND source_id=?",
                           (credit['id'],)).fetchone()
    needs_review = bool(journal and journal['needs_review'])
    if credit['archived_at']:
        status = 'archived'
    elif credit['reversed_at']:
        status = 'reversed'
    else:
        status = 'active'
    # a reviewed journal reversal cancelled the posting: it no longer reduces what the customer owes
    posting_reversed = status == 'active' and accounting.already_reversed(conn, 'credit', credit['id'])
    return {**credit, 'status': status, 'needs_review': needs_review or posting_reversed,
            'posting_reversed': posting_reversed, 'allocations': allocations,
            # a cancelled posting no longer reduces any invoice, so it is not "applied" either
            'applied': 0 if posting_reversed else sum(row['amount'] for row in allocations if not row['reversed_at'])}


def credits(conn, ledger_id):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    return {'items': [describe(conn, row) for row in conn.execute(
        'SELECT * FROM credit_notes WHERE ledger_id=? ORDER BY credit_date DESC, rowid DESC', (ledger_id,))]}


def clean_credit(conn, ledger_id, data, known=None):
    ledger = store.get_ledger(conn, ledger_id)
    if not ledger:
        raise store.Invalid('Register not found.')
    amount = data.get('amount')
    if type(amount) is not int or not 0 < amount <= store.MAX_AMOUNT:
        raise store.Invalid('Enter a positive credit amount in whole rupees.')
    credit_date = document_date(data.get('credit_date'), 'credit date')
    income_account_id = data.get('income_account_id') or None
    if income_account_id:
        income_account_id = identifier(income_account_id, 'income account')
        account = accounting.get_account(conn, income_account_id)
        if not account or account['grouping'] or not account['active'] or account['account_type'] != 'income':
            raise store.Invalid('Choose an active income posting account.')

    party = text(data.get('party'), 150, 'customer', True)
    raw = data.get('allocations')
    if not isinstance(raw, list) or not raw:
        raise store.Invalid('Apply this credit note to at least one customer invoice.')
    seen = set()
    allocations = []
    total = 0
    for item in raw:
        if not isinstance(item, dict):
            raise store.Invalid('Enter valid invoice allocations.')
        invoice_id = identifier(item.get('invoice_id'), 'customer invoice')
        if invoice_id in seen:
            raise store.Invalid('An invoice can appear only once on a credit note.')
        seen.add(invoice_id)
        value = item.get('amount')
        if type(value) is not int or value <= 0:
            raise store.Invalid('Enter positive allocation amounts in whole rupees.')
        invoice = receivables.get_invoice(conn, ledger_id, invoice_id)
        if str(invoice.get('party') or '').casefold() != party.casefold():
            credit_party, _ = accounting.party_from_text(conn, party, create_proposal=False)
            invoice_party, _ = accounting.party_from_text(conn, invoice.get('party') or '', create_proposal=False)
            if not credit_party or credit_party != invoice_party:
                raise store.Invalid('A credit note must use the same customer as every invoice it pays.')
        available = invoice['outstanding']
        if available is None:
            raise store.Invalid('Review this customer invoice before applying a credit.')
        if known and invoice_id in known:
            available -= known[invoice_id]
        if value > available:
            raise store.Invalid('A credit cannot exceed the outstanding amount of an invoice.')
        allocations.append({'invoice_id': invoice_id, 'amount': value})
        total += value
    if total != amount:
        raise store.Invalid('The invoice allocations must add up to the credit amount.')

    return {
        'party': party,
        'reference': text(data.get('reference', ''), 120, 'credit reference'),
        'description': text(data.get('description'), 500, 'credit description', True),
        'credit_date': credit_date, 'amount': amount, 'income_account_id': income_account_id,
    }, allocations


def create(conn, ledger_id, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, 'create credit note', ledger_id)
    if prior is not None:
        return prior
    clean, allocations = clean_credit(conn, ledger_id, data)
    credit = {'id': uuid4().hex, 'ledger_id': ledger_id, 'created_at': store.now(), **clean}
    conn.execute('INSERT INTO credit_notes(id,ledger_id,party,reference,description,credit_date,amount,'
                 'income_account_id,created_at) VALUES (:id,:ledger_id,:party,:reference,:description,'
                 ':credit_date,:amount,:income_account_id,:created_at)', credit)
    if data.get('party_id'):
        linked, state = accounting.party_from_text(conn, credit['party'], create_proposal=False)
        if state == 'reviewed' and linked and linked != data['party_id']:   # never move an already-reviewed name's history silently
            raise store.Invalid('This name is already linked to another party. Change the link in Accounts › Party Master first.')
        accounting.link_party(conn, {'source_value': credit['party'], 'party_id': data['party_id']}, source)
    if credit['income_account_id']:
        accounting.review_mapping(conn, {'source_kind': 'credit', 'scope': ledger_id,
                                         'source_value': credit['id'],
                                         'account_id': credit['income_account_id']}, source)
    allocations = [{**row, 'id': uuid4().hex, 'credit_id': credit['id'], 'created_at': store.now()}
                   for row in allocations]
    for row in allocations:
        conn.execute('INSERT INTO credit_allocations(id,credit_id,invoice_id,amount,created_at)'
                     ' VALUES (:id,:credit_id,:invoice_id,:amount,:created_at)', row)
    accounting.on_credit_note(conn, credit, op_id=operation_id, source=source)
    store.hist(conn, 'create', 'credit_note', credit['id'], ledger_id, 'Customer credit note recorded',
               after={**credit, 'allocation_ids': [row['id'] for row in allocations]}, source=source)
    return record_operation(conn, operation_id, digest, {
        'credit_id': credit['id'], 'allocation_ids': [row['id'] for row in allocations],
    })


def get_credit(conn, ledger_id, credit_id):
    credit_id = identifier(credit_id, 'credit note')
    row = conn.execute('SELECT * FROM credit_notes WHERE id=? AND ledger_id=?',
                       (credit_id, ledger_id)).fetchone()
    if not row or not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Credit note not found in this register.')
    return describe(conn, row)


def correct(conn, ledger_id, action, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, action + ' credit note', ledger_id)
    if prior is not None:
        return prior
    credit = get_credit(conn, ledger_id, data.get('credit_id'))
    if action == 'reverse':
        if credit['status'] != 'active':
            raise store.Invalid('Only an active credit note can be reversed.')
        when = store.now()
        conn.execute('UPDATE credit_notes SET reversed_at=?,revision=revision+1 WHERE id=?',
                     (when, credit['id']))
        conn.execute('UPDATE credit_allocations SET reversed_at=? WHERE credit_id=? AND reversed_at IS NULL',
                     (when, credit['id']))
        accounting.on_credit_reversal(conn, credit, op_id=operation_id, source=source)
        store.hist(conn, 'reverse', 'credit_note', credit['id'], ledger_id, 'Customer credit note reversed',
                   before={'reversed_at': None}, after={'reversed_at': when}, source=source)
    elif action == 'archive':
        if data.get('confirmed') is not True:
            raise store.Invalid('Confirm that you want to archive this credit note.')
        if credit['status'] == 'archived':
            raise store.Invalid('This credit note is already archived.')
        if credit['status'] == 'active':
            raise store.Invalid('Reverse this credit note before archiving it.')
        when = store.now()
        conn.execute('UPDATE credit_notes SET archived_at=?,revision=revision+1 WHERE id=?',
                     (when, credit['id']))
        store.hist(conn, 'archive', 'credit_note', credit['id'], ledger_id, 'Customer credit note archived',
                   before={'archived_at': None}, after={'archived_at': when}, source=source)
    else:
        raise store.Invalid('Unknown credit note correction.')
    return record_operation(conn, operation_id, digest, {'credit_id': credit['id']})


def merge_preview(current, incoming):
    """Show incoming credit counts; matching is rechecked after ledger restoration."""
    notes = incoming.execute('SELECT COUNT(*) FROM credit_notes').fetchone()[0]
    allocations = incoming.execute('SELECT COUNT(*) FROM credit_allocations WHERE reversed_at IS NULL').fetchone()[0]
    existing = {row[0] for row in current.execute('SELECT id FROM credit_notes')}
    shared = sum(row[0] in existing for row in incoming.execute('SELECT id FROM credit_notes'))
    return {'credit_notes': notes, 'credit_allocations': allocations, 'shared_ids': shared}


def merge(current, incoming, ledger_map, batch, source):
    """Copy complete unseen credit notes under the surrounding Merge transaction."""
    result = {'credits_added': 0, 'credits_already_here': 0, 'credits_conflicted': 0,
              'credits_unmatched': 0, 'credit_allocations_added': 0}
    note_fields = ('id', 'ledger_id', 'party', 'reference', 'description', 'credit_date', 'amount',
                   'income_account_id', 'created_at', 'revision', 'reversed_at', 'archived_at')
    allocation_fields = ('id', 'credit_id', 'invoice_id', 'amount', 'created_at', 'reversed_at')

    def insert(table, fields, entity):
        values = ','.join('?' for _ in fields)
        current.execute(f'INSERT INTO {table}({",".join(fields)}) VALUES ({values})',
                        tuple(entity[field] for field in fields))

    for original in incoming.execute('SELECT * FROM credit_notes ORDER BY rowid'):
        original_id = original['id']
        ledger = ledger_map.get(original['ledger_id'])
        if not ledger:
            result['credits_unmatched'] += 1
            continue
        note = {field: original[field] for field in note_fields}
        note['ledger_id'] = ledger
        allocations = [{field: row[field] for field in allocation_fields} for row in incoming.execute(
            'SELECT * FROM credit_allocations WHERE credit_id=? ORDER BY rowid', (original_id,))]
        local = current.execute('SELECT * FROM credit_notes WHERE id=?', (original_id,)).fetchone()
        if local:
            existing = [dict(row) for row in current.execute(
                'SELECT * FROM credit_allocations WHERE credit_id=? ORDER BY rowid', (original_id,))]
            outcome = 'credits_already_here' if dict(local) == note and existing == allocations else 'credits_conflicted'
            result[outcome] += 1
            continue

        active = [row for row in allocations if not row['reversed_at']]
        outcome = None
        if any(current.execute('SELECT 1 FROM credit_allocations WHERE id=?', (row['id'],)).fetchone()
               for row in allocations):
            outcome = 'credits_conflicted'
        if not outcome and note['archived_at'] and active:
            outcome = 'credits_unmatched'
        if not outcome and not note['reversed_at'] and not note['archived_at']:
            if sum(row['amount'] for row in active) != note['amount']:
                outcome = 'credits_unmatched'
            seen = set()
            known = {}
            for row in active:
                if row['invoice_id'] in seen:
                    outcome = 'credits_unmatched'
                    break
                seen.add(row['invoice_id'])
                invoice = current.execute('SELECT * FROM receivable_invoices WHERE id=? AND ledger_id=?',
                                          (row['invoice_id'], ledger)).fetchone()
                if not invoice or invoice['archived_at']:
                    outcome = 'credits_unmatched'
                    break
                known[row['invoice_id']] = known.get(row['invoice_id'], 0) + row['amount']
            if not outcome:
                for invoice_id in known:
                    invoice = receivables.get_invoice(current, ledger, invoice_id)
                    if known[invoice_id] > invoice['outstanding']:
                        outcome = 'credits_unmatched'
                        break
        operations = list(incoming.execute('SELECT id,digest,result FROM credit_operations WHERE credit_id=?',
                                           (original_id,)))
        if not outcome and any(current.execute('SELECT 1 FROM credit_operations WHERE id=?', (op['id'],)).fetchone()
                               for op in operations):
            outcome = 'credits_conflicted'
        if outcome:
            result[outcome] += 1
            continue

        insert('credit_notes', note_fields, note)
        for row in allocations:
            insert('credit_allocations', allocation_fields, row)
        for op in operations:
            record_operation(current, op['id'], op['digest'], json.loads(op['result']))
        entities = {note['id'], *(row['id'] for row in allocations)}
        for entry in incoming.execute(
            "SELECT at,action,entity,entity_id,summary,before,after,batch,source FROM history"
            " WHERE ledger_id=? AND entity IN ('credit_note','credit_allocation') ORDER BY id",
            (original['ledger_id'],),
        ):
            if entry['entity_id'] not in entities:
                continue
            current.execute('INSERT INTO history(at,action,entity,entity_id,summary,before,after,batch,source,ledger_id)'
                            ' VALUES (?,?,?,?,?,?,?,?,?,?)', (*tuple(entry), ledger))
        store.hist(current, 'import', 'credit_note', original_id, ledger,
                   'Customer credit note restored from backup',
                   after={**note, 'allocation_ids': [row['id'] for row in allocations]}, source=source, batch=batch)
        result['credits_added'] += 1
        result['credit_allocations_added'] += len(active)
    return result
