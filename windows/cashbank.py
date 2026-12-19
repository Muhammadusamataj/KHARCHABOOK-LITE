"""Windows reviewed cash/bank accounts and transfers.

A cash/bank account is an explicit register holding that maps to one reviewed
asset account in the Chart of Accounts. A transfer moves money between two such
accounts through a single balanced journal, is counted once by stable operation
ID and replay digest, and never changes a register expense, voucher, timestamp
or balance. A correction posts a compensating reversal instead of rewriting
posted history. No cash movement is ever inferred from expense-register totals.
"""
from datetime import date
import hashlib
import json
import re
import sqlite3
from uuid import uuid4

import accounting
import store


ACCOUNT_TYPES = ('cash', 'bank')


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
        raise store.Invalid('Enter valid transfer details.')
    operation_id = identifier(payload.get('op_id'), 'operation ID')
    body = {key: val for key, val in payload.items() if key not in ('op_id', 'reviewed_duplicates')}
    encoded = json.dumps([action, ledger_id, body], sort_keys=True, separators=(',', ':')).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    prior = conn.execute('SELECT digest,result FROM cash_bank_operations WHERE id=?', (operation_id,)).fetchone()
    if prior and prior['digest'] != digest:
        raise store.Invalid('This operation ID was already used with different details.')
    return operation_id, digest, json.loads(prior['result']) if prior else None


def record_operation(conn, operation_id, digest, result):
    conn.execute('INSERT INTO cash_bank_operations(id,transfer_id,digest,result) VALUES (?,?,?,?)',
                 (operation_id, result['transfer_id'], digest, json.dumps(result)))
    return result


def mapping_status(conn, account):
    return conn.execute("SELECT status,account_id FROM account_mappings WHERE source_kind='cash_account'"
                        ' AND scope=? AND source_value=?', (account['ledger_id'], account['id'])).fetchone()


def ledger_balances(conn):
    """Balance of every account from the full account ledger, the same source as the
    trial balance: posted journals (transfers, receipts, payments, opening balances)
    plus every register entry paid from the account."""
    return accounting.ledger(conn)['balances']


def account_balance(conn, ledger_id, gl_account_id, balances=None):
    # A posting account is shared by every register that pays from it, so the money
    # actually held is its full ledger balance. Counting only this register's posted
    # journals left out the opening balance and every ordinary entry paid from it.
    if balances is None:
        balances = ledger_balances(conn)
    return int(balances.get(gl_account_id, 0))


def describe_account(conn, account, balances=None):
    account = dict(account)
    mapping = mapping_status(conn, account)
    gl = accounting.get_account(conn, account['account_id'])
    return {**account,
            'needs_review': not bool(mapping and mapping['status'] == 'reviewed'),
            'gl_name': gl['name'] if gl else '',
            'balance': account_balance(conn, account['ledger_id'], account['account_id'], balances),
            'balance_scope': 'all_registers'}


def accounts(conn, ledger_id):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    rows = conn.execute('SELECT * FROM cash_bank_accounts WHERE ledger_id=? AND archived_at IS NULL'
                        ' ORDER BY account_type,reference', (ledger_id,)).fetchall()
    balances = ledger_balances(conn) if rows else {}
    return {'items': [describe_account(conn, row, balances) for row in rows]}


def describe(conn, transfer):
    transfer = dict(transfer)
    journal = conn.execute("SELECT needs_review FROM journals WHERE source_kind='cash_bank_transfer'"
                           ' AND source_id=?', (transfer['id'],)).fetchone()
    needs_review = bool(journal and journal['needs_review'])
    names = {}
    for row in conn.execute('SELECT id,name FROM cash_bank_accounts WHERE id IN (?,?)',
                            (transfer['from_account_id'], transfer['to_account_id'])):
        names[row['id']] = row['name']
    if transfer['archived_at']:
        status = 'archived'
    elif transfer['reversed_at']:
        status = 'reversed'
    else:
        status = 'active'
    # a reviewed journal reversal cancelled the posting: the books no longer move this money
    posting_reversed = status == 'active' and accounting.already_reversed(conn, 'cash_bank_transfer', transfer['id'])
    return {**transfer, 'status': status, 'needs_review': needs_review or posting_reversed,
            'posting_reversed': posting_reversed,
            'from_name': names.get(transfer['from_account_id'], ''),
            'to_name': names.get(transfer['to_account_id'], '')}


def transfers(conn, ledger_id):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    return {'items': [describe(conn, row) for row in conn.execute(
        'SELECT * FROM cash_bank_transfers WHERE ledger_id=? ORDER BY transfer_date DESC, rowid DESC',
        (ledger_id,))]}


def clean_account(conn, ledger_id, data):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    account_type = data.get('account_type')
    if account_type not in ACCOUNT_TYPES:
        raise store.Invalid('Choose a cash or bank account type.')
    gl_id = identifier(data.get('account_id'), 'posting account')
    gl = accounting.get_account(conn, gl_id)
    if not gl or gl['grouping'] or not gl['active'] or gl['account_type'] != 'asset' or (gl.get('system_key') or '') in accounting.NOT_MONEY_KEYS:
        raise store.Invalid('Choose an active asset posting account.')
    return {'reference': text(data.get('reference'), 60, 'account reference', True),
            'name': text(data.get('name'), 120, 'account name', True),
            'account_type': account_type, 'account_id': gl_id}


def create_account(conn, ledger_id, data, source='desktop'):
    clean = clean_account(conn, ledger_id, data)
    account = {'id': uuid4().hex, 'ledger_id': ledger_id, 'created_at': store.now(), **clean}
    try:
        conn.execute('INSERT INTO cash_bank_accounts(id,ledger_id,reference,name,account_type,account_id,created_at)'
                     ' VALUES (:id,:ledger_id,:reference,:name,:account_type,:account_id,:created_at)', account)
    except sqlite3.IntegrityError:
        raise store.Invalid('An account with this reference already exists in this register.') from None
    accounting.review_mapping(conn, {'source_kind': 'cash_account', 'scope': ledger_id,
                                     'source_value': account['id'], 'account_id': account['account_id']}, source)
    store.hist(conn, 'create', 'cash_bank_account', account['id'], ledger_id,
               'Cash/bank account reviewed', after=account, source=source)
    return describe_account(conn, account)


def reviewed_account(conn, ledger_id, account_id):
    account_id = identifier(account_id, 'cash/bank account')
    row = conn.execute('SELECT * FROM cash_bank_accounts WHERE id=? AND ledger_id=?',
                       (account_id, ledger_id)).fetchone()
    if not row or not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Cash/bank account not found in this register.')
    account = describe_account(conn, row)
    if account['archived_at']:
        raise store.Invalid('Choose an active cash/bank account.')
    if account['needs_review']:
        raise store.Invalid('Review this cash/bank account before transferring from it.')
    return account


def clean_transfer(conn, ledger_id, data):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    amount = data.get('amount')
    if type(amount) is not int or not 0 < amount <= store.MAX_AMOUNT:
        raise store.Invalid('Enter a positive transfer amount in whole rupees.')
    transfer_date = document_date(data.get('transfer_date'), 'transfer date')
    from_account = reviewed_account(conn, ledger_id, data.get('from_account_id'))
    to_account = reviewed_account(conn, ledger_id, data.get('to_account_id'))
    if from_account['id'] == to_account['id']:
        raise store.Invalid('Choose two different cash/bank accounts.')
    if from_account['account_id'] == to_account['account_id']:
        raise store.Invalid('Choose accounts that post to different accounts; a transfer between one account moves nothing.')
    return {'from_account_id': from_account['id'], 'to_account_id': to_account['id'],
            'amount': amount, 'transfer_date': transfer_date,
            'reference': text(data.get('reference', ''), 120, 'transfer reference'),
            'description': text(data.get('description'), 500, 'transfer description', True)}


def create(conn, ledger_id, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, 'create cash/bank transfer', ledger_id)
    if prior is not None:
        return prior
    clean = clean_transfer(conn, ledger_id, data)
    transfer = {'id': uuid4().hex, 'ledger_id': ledger_id, 'created_at': store.now(), **clean}
    conn.execute('INSERT INTO cash_bank_transfers(id,ledger_id,from_account_id,to_account_id,amount,'
                 'transfer_date,reference,description,created_at) VALUES (:id,:ledger_id,:from_account_id,'
                 ':to_account_id,:amount,:transfer_date,:reference,:description,:created_at)', transfer)
    accounting.on_cash_bank_transfer(conn, transfer, op_id=operation_id, source=source)
    store.hist(conn, 'create', 'cash_bank_transfer', transfer['id'], ledger_id,
               'Cash/bank transfer recorded', after=transfer, source=source)
    return record_operation(conn, operation_id, digest, {'transfer_id': transfer['id']})


def get_transfer(conn, ledger_id, transfer_id):
    transfer_id = identifier(transfer_id, 'cash/bank transfer')
    row = conn.execute('SELECT * FROM cash_bank_transfers WHERE id=? AND ledger_id=?',
                       (transfer_id, ledger_id)).fetchone()
    if not row or not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Cash/bank transfer not found in this register.')
    return describe(conn, row)


def correct(conn, ledger_id, action, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, action + ' cash/bank transfer', ledger_id)
    if prior is not None:
        return prior
    transfer = get_transfer(conn, ledger_id, data.get('transfer_id'))
    if action == 'reverse':
        if transfer['status'] != 'active':
            raise store.Invalid('Only an active cash/bank transfer can be reversed.')
        # If a reviewed journal reversal already cancelled the posting, this only marks the transfer
        # reversed so the screen agrees with the books; no second reversal is posted.
        when = store.now()
        conn.execute('UPDATE cash_bank_transfers SET reversed_at=?,revision=revision+1 WHERE id=?',
                     (when, transfer['id']))
        accounting.on_cash_bank_reversal(conn, transfer, op_id=operation_id, source=source)
        store.hist(conn, 'reverse', 'cash_bank_transfer', transfer['id'], ledger_id,
                   'Cash/bank transfer reversed', before={'reversed_at': None},
                   after={'reversed_at': when}, source=source)
    elif action == 'archive':
        if data.get('confirmed') is not True:
            raise store.Invalid('Confirm that you want to archive this cash/bank transfer.')
        if transfer['status'] == 'archived':
            raise store.Invalid('This cash/bank transfer is already archived.')
        if transfer['status'] == 'active':
            raise store.Invalid('Reverse this cash/bank transfer before archiving it.')
        when = store.now()
        conn.execute('UPDATE cash_bank_transfers SET archived_at=?,revision=revision+1 WHERE id=?',
                     (when, transfer['id']))
        store.hist(conn, 'archive', 'cash_bank_transfer', transfer['id'], ledger_id,
                   'Cash/bank transfer archived', before={'archived_at': None},
                   after={'archived_at': when}, source=source)
    else:
        raise store.Invalid('Unknown cash/bank transfer correction.')
    return record_operation(conn, operation_id, digest, {'transfer_id': transfer['id']})


def merge_preview(current, incoming):
    """Show incoming cash/bank counts; matching is rechecked after restoration."""
    accts = incoming.execute('SELECT COUNT(*) FROM cash_bank_accounts').fetchone()[0]
    trans = incoming.execute('SELECT COUNT(*) FROM cash_bank_transfers').fetchone()[0]
    existing = {row[0] for row in current.execute('SELECT id FROM cash_bank_transfers')}
    shared = sum(row[0] in existing for row in incoming.execute('SELECT id FROM cash_bank_transfers'))
    return {'cash_bank_accounts': accts, 'cash_bank_transfers': trans, 'shared_ids': shared}


def merge(current, incoming, ledger_map, batch, source):
    """Copy unseen reviewed accounts and transfers under the Merge transaction."""
    result = {'cash_bank_accounts_added': 0, 'cash_bank_accounts_already_here': 0,
              'cash_bank_accounts_conflicted': 0, 'cash_bank_accounts_unmatched': 0,
              'cash_bank_transfers_added': 0, 'cash_bank_transfers_already_here': 0,
              'cash_bank_transfers_conflicted': 0, 'cash_bank_transfers_unmatched': 0}
    account_fields = ('id', 'ledger_id', 'reference', 'name', 'account_type', 'account_id',
                      'created_at', 'revision', 'archived_at')
    transfer_fields = ('id', 'ledger_id', 'from_account_id', 'to_account_id', 'amount',
                       'transfer_date', 'reference', 'description', 'created_at', 'revision',
                       'reversed_at', 'archived_at')

    def insert(table, fields, entity):
        values = ','.join('?' for _ in fields)
        current.execute(f'INSERT INTO {table}({",".join(fields)}) VALUES ({values})',
                        tuple(entity[field] for field in fields))

    for original in incoming.execute('SELECT * FROM cash_bank_accounts ORDER BY rowid'):
        ledger = ledger_map.get(original['ledger_id'])
        if not ledger:
            result['cash_bank_accounts_unmatched'] += 1
            continue
        account = {field: original[field] for field in account_fields}
        account['ledger_id'] = ledger
        local = current.execute('SELECT * FROM cash_bank_accounts WHERE id=?', (account['id'],)).fetchone()
        if local:
            outcome = 'cash_bank_accounts_already_here' if dict(local) == account else 'cash_bank_accounts_conflicted'
            result[outcome] += 1
            continue
        if not accounting.get_account(current, account['account_id']):
            result['cash_bank_accounts_unmatched'] += 1
            continue
        if current.execute('SELECT 1 FROM cash_bank_accounts WHERE ledger_id=? AND reference=?',
                           (ledger, account['reference'])).fetchone():
            result['cash_bank_accounts_conflicted'] += 1
            continue
        mapping = incoming.execute("SELECT status FROM account_mappings WHERE source_kind='cash_account'"
                                   ' AND scope=? AND source_value=?',
                                   (original['ledger_id'], account['id'])).fetchone()
        insert('cash_bank_accounts', account_fields, account)
        if mapping and mapping['status'] == 'reviewed':
            accounting.review_mapping(current, {'source_kind': 'cash_account', 'scope': ledger,
                                                'source_value': account['id'],
                                                'account_id': account['account_id']}, source)
        store.hist(current, 'import', 'cash_bank_account', account['id'], ledger,
                   'Cash/bank account restored from backup', after=account, batch=batch, source=source)
        result['cash_bank_accounts_added'] += 1

    for original in incoming.execute('SELECT * FROM cash_bank_transfers ORDER BY rowid'):
        ledger = ledger_map.get(original['ledger_id'])
        if not ledger:
            result['cash_bank_transfers_unmatched'] += 1
            continue
        transfer = {field: original[field] for field in transfer_fields}
        transfer['ledger_id'] = ledger
        local = current.execute('SELECT * FROM cash_bank_transfers WHERE id=?', (transfer['id'],)).fetchone()
        if local:
            outcome = 'cash_bank_transfers_already_here' if dict(local) == transfer else 'cash_bank_transfers_conflicted'
            result[outcome] += 1
            continue
        accounts_ok = all(current.execute('SELECT 1 FROM cash_bank_accounts WHERE id=? AND ledger_id=?',
                                          (transfer[key], ledger)).fetchone()
                          for key in ('from_account_id', 'to_account_id'))
        if (not accounts_ok or transfer['from_account_id'] == transfer['to_account_id']
                or transfer['amount'] <= 0):
            result['cash_bank_transfers_unmatched'] += 1
            continue
        operations = list(incoming.execute('SELECT id,digest,result FROM cash_bank_operations WHERE transfer_id=?',
                                           (original['id'],)))
        if any(current.execute('SELECT 1 FROM cash_bank_operations WHERE id=?', (op['id'],)).fetchone()
               for op in operations):
            result['cash_bank_transfers_conflicted'] += 1
            continue
        insert('cash_bank_transfers', transfer_fields, transfer)
        for op in operations:
            record_operation(current, op['id'], op['digest'], json.loads(op['result']))
        store.hist(current, 'import', 'cash_bank_transfer', transfer['id'], ledger,
                   'Cash/bank transfer restored from backup', after=transfer, batch=batch, source=source)
        result['cash_bank_transfers_added'] += 1
    return result
