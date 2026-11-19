"""Windows bank reconciliation over reviewed cash/bank postings.

A bank statement line is external evidence: it is recorded from a statement and
never posts to the books. Clearing is an explicit, replay-protected match between
one statement line and one journal line on the reviewed GL account of an active
cash/bank account. The amount and direction must agree exactly. A matched line is
cleared; reversing a match restores the uncleared state and keeps history. No
register expense, voucher, timestamp, balance, attachment byte or journal is
created or changed by reconciliation, and cash movements are never inferred from
expense-register totals. A transfer is never silently marked as reconciled.
"""
from datetime import date
import hashlib
import json
import re
import sqlite3
from uuid import uuid4

import accounting
import cashbank
import store


DIRECTIONS = ('money_in', 'money_out')


def identifier(value, label):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{32}', value):
        raise store.Invalid(f'Choose a valid {label}.')
    return value


def text(value, limit, label, required=False):
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        raise store.Invalid(f'Enter a valid {label}.')
    return value.strip()


def document_date(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise store.Invalid(f'Enter a valid {label}.')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise store.Invalid(f'Enter a valid {label}.') from None


def statement_amount(value, label):
    if type(value) is not int or not 0 < value <= store.MAX_AMOUNT:
        raise store.Invalid(f'Enter a positive {label} in whole rupees.')
    return value


def direction(value):
    if value not in DIRECTIONS:
        raise store.Invalid('Choose whether the statement line is money in or money out.')
    return value


def replay(conn, payload, action, ledger_id):
    if not isinstance(payload, dict):
        raise store.Invalid('Enter valid reconciliation details.')
    operation_id = identifier(payload.get('op_id'), 'operation ID')
    body = {key: val for key, val in payload.items() if key != 'op_id'}
    encoded = json.dumps([action, ledger_id, body], sort_keys=True, separators=(',', ':')).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    prior = conn.execute('SELECT digest,result FROM bank_recon_operations WHERE id=?', (operation_id,)).fetchone()
    if prior and prior['digest'] != digest:
        raise store.Invalid('This operation ID was already used with different details.')
    return operation_id, digest, json.loads(prior['result']) if prior else None


def record_operation(conn, operation_id, subject_id, digest, result):
    conn.execute('INSERT INTO bank_recon_operations(id,subject_id,digest,result) VALUES (?,?,?,?)',
                 (operation_id, subject_id, digest, json.dumps(result)))
    return result


def cash_account(conn, ledger_id, account_id):
    account_id = identifier(account_id, 'cash/bank account')
    row = conn.execute('SELECT * FROM cash_bank_accounts WHERE id=? AND ledger_id=? AND archived_at IS NULL',
                       (account_id, ledger_id)).fetchone()
    if not row or not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Choose an active cash/bank account from this register.')
    return row


def describe_line(conn, line):
    line = dict(line)
    match = conn.execute('SELECT id,journal_line_id,direction,amount FROM bank_recon_matches'
                         ' WHERE statement_line_id=? AND reversed_at IS NULL', (line['id'],)).fetchone()
    account = conn.execute('SELECT name,reference FROM cash_bank_accounts WHERE id=?',
                           (line['cash_account_id'],)).fetchone()
    _, needs_review = accounting.reviewed_cash_bank_account(conn, line['cash_account_id'])
    return {**line, 'cleared': bool(match), 'match_id': match['id'] if match else None,
            'matched_journal_line_id': match['journal_line_id'] if match else None,
            'account_name': account['name'] if account else '',
            'account_reference': account['reference'] if account else '',
            'needs_review': needs_review}


def lines(conn, ledger_id, account_id=None, from_date=None, to_date=None):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    sql = 'SELECT * FROM bank_statement_lines WHERE ledger_id=? AND archived_at IS NULL'
    params = [ledger_id]
    if account_id:
        sql += ' AND cash_account_id=?'
        params.append(account_id)
    if from_date:
        sql += ' AND statement_date>=?'
        params.append(from_date)
    if to_date:
        sql += ' AND statement_date<=?'
        params.append(to_date)
    sql += ' ORDER BY statement_date,rowid'
    return {'items': [describe_line(conn, row) for row in conn.execute(sql, params)]}


def book_lines(conn, gl_id, from_date=None, to_date=None):
    """Reviewed cash/bank postings: journal lines on the account's reviewed GL."""
    if not gl_id:
        return []
    sql = ('SELECT j.id journal_id,j.source_kind,j.source_id,j.source_date,j.description,'
           'l.id journal_line_id,l.debit,l.credit FROM journal_lines l'
           ' JOIN journals j ON j.id=l.journal_id WHERE l.account_id=?')
    params = [gl_id]
    if from_date:
        sql += ' AND j.source_date>=?'
        params.append(from_date)
    if to_date:
        sql += ' AND j.source_date<=?'
        params.append(to_date)
    sql += ' ORDER BY j.source_date,j.id,l.id'
    result = []
    for row in conn.execute(sql, params):
        line = dict(row)
        if line['debit'] > 0:
            line['direction'], line['amount'] = 'money_in', line['debit']
        else:
            line['direction'], line['amount'] = 'money_out', line['credit']
        match = conn.execute('SELECT id FROM bank_recon_matches'
                             ' WHERE journal_line_id=? AND reversed_at IS NULL',
                             (line['journal_line_id'],)).fetchone()
        line['cleared'] = bool(match)
        line['match_id'] = match['id'] if match else None
        result.append(line)
    return result


def report(conn, ledger_id, account_id, from_date=None, to_date=None):
    account = cash_account(conn, ledger_id, account_id)
    gl_id, needs_review = accounting.reviewed_cash_bank_account(conn, account['id'])
    from_date = document_date(from_date, 'from date') if from_date else None
    to_date = document_date(to_date, 'to date') if to_date else None
    book = book_lines(conn, gl_id, from_date, to_date)
    statement = lines(conn, ledger_id, account['id'], from_date, to_date)['items']

    def net(rows):
        inside = sum(row['amount'] for row in rows if row['direction'] == 'money_in')
        outside = sum(row['amount'] for row in rows if row['direction'] == 'money_out')
        return inside, outside

    book_in, book_out = net(book)
    statement_in, statement_out = net(statement)
    matched_book_in, matched_book_out = net([row for row in book if row['cleared']])
    matched_statement_in, matched_statement_out = net([row for row in statement if row['cleared']])
    summary = {
        'book_money_in': book_in, 'book_money_out': book_out,
        'statement_money_in': statement_in, 'statement_money_out': statement_out,
        'matched_book_in': matched_book_in, 'matched_book_out': matched_book_out,
        'matched_statement_in': matched_statement_in, 'matched_statement_out': matched_statement_out,
        'unmatched_book_lines': sum(not row['cleared'] for row in book),
        'uncleared_statement_lines': sum(not row['cleared'] for row in statement),
        'book_net_movement': book_in - book_out,
        'statement_net_movement': statement_in - statement_out,
        'unexplained_difference': (statement_in - statement_out) - (book_in - book_out),
    }
    return {'account': cashbank.describe_account(conn, account), 'needs_review': needs_review,
            'from': from_date, 'to': to_date, 'book_lines': book, 'statement_lines': statement,
            'summary': summary}


def create(conn, ledger_id, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, 'record bank statement lines', ledger_id)
    if prior is not None:
        return prior
    account = cash_account(conn, ledger_id, data.get('account_id'))
    _, needs_review = accounting.reviewed_cash_bank_account(conn, account['id'])
    raw = data.get('lines')
    if not isinstance(raw, list) or not 0 < len(raw) <= 500:
        raise store.Invalid('Provide between 1 and 500 bank statement lines.')
    prepared = []
    for row in raw:
        if not isinstance(row, dict):
            raise store.Invalid('Enter valid bank statement lines.')
        prepared.append({
            'statement_date': document_date(row.get('statement_date'), 'statement date'),
            'description': text(row.get('description'), 300, 'statement description', True),
            'reference': text(row.get('reference') or '', 120, 'statement reference'),
            'amount': statement_amount(row.get('amount'), 'statement amount'),
            'direction': direction(row.get('direction')),
        })
    line_ids = []
    for item in prepared:
        line = {'id': uuid4().hex, 'ledger_id': ledger_id, 'cash_account_id': account['id'],
                'statement_ref': text(data.get('statement_ref') or '', 120, 'statement reference'),
                'created_at': store.now(), **item}
        conn.execute('INSERT INTO bank_statement_lines(id,ledger_id,cash_account_id,statement_date,description,'
                     'reference,amount,direction,statement_ref,cleared,created_at)'
                     ' VALUES (:id,:ledger_id,:cash_account_id,:statement_date,:description,:reference,'
                     ':amount,:direction,:statement_ref,0,:created_at)', line)
        line_ids.append(line['id'])
    store.hist(conn, 'create', 'bank_statement_lines', account['id'], ledger_id,
               f'Bank statement imported · {len(line_ids)} line(s)',
               after={'account_id': account['id'], 'lines': prepared}, batch=operation_id, source=source)
    return record_operation(conn, operation_id, account['id'], digest,
                            {'line_ids': line_ids, 'needs_review': needs_review})


def get_line(conn, ledger_id, line_id):
    line_id = identifier(line_id, 'bank statement line')
    row = conn.execute('SELECT * FROM bank_statement_lines WHERE id=? AND ledger_id=?',
                       (line_id, ledger_id)).fetchone()
    if not row or not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Bank statement line not found in this register.')
    return describe_line(conn, row)


def _book_line(conn, gl_id, journal_line_id):
    journal_line_id = identifier(journal_line_id, 'cash/bank posting')
    if not gl_id:
        raise store.Invalid('Review this cash/bank account before matching.')
    row = conn.execute('SELECT j.id journal_id,j.source_kind,j.source_id,j.source_date,j.description,'
                       'l.id journal_line_id,l.debit,l.credit FROM journal_lines l'
                       ' JOIN journals j ON j.id=l.journal_id WHERE l.account_id=? AND l.id=?',
                       (gl_id, journal_line_id)).fetchone()
    if not row:
        raise store.Invalid('Choose a posting from this cash/bank account.')
    row = dict(row)
    if row['debit'] > 0:
        row['direction'], row['amount'] = 'money_in', row['debit']
    else:
        row['direction'], row['amount'] = 'money_out', row['credit']
    return row


def match(conn, ledger_id, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, 'match bank statement line', ledger_id)
    if prior is not None:
        return prior
    account = cash_account(conn, ledger_id, data.get('account_id'))
    gl_id, needs_review = accounting.reviewed_cash_bank_account(conn, account['id'])
    if needs_review:
        raise store.Invalid('Review this cash/bank account before matching statement lines.')
    line = get_line(conn, ledger_id, data.get('statement_line_id'))
    if line['archived_at']:
        raise store.Invalid('Choose an active bank statement line.')
    if line['cleared']:
        raise store.Invalid('This statement line is already cleared.')
    posting = _book_line(conn, gl_id, data.get('journal_line_id'))
    if line['amount'] != posting['amount'] or line['direction'] != posting['direction']:
        raise store.Invalid('The statement line and the posting must agree on amount and direction.')
    if conn.execute('SELECT 1 FROM bank_recon_matches WHERE journal_line_id=? AND reversed_at IS NULL',
                    (posting['journal_line_id'],)).fetchone():
        raise store.Invalid('This posting is already matched to a statement line.')
    match_id = uuid4().hex
    conn.execute('INSERT INTO bank_recon_matches(id,ledger_id,statement_line_id,journal_line_id,amount,'
                 'direction,created_at) VALUES (?,?,?,?,?,?,?)',
                 (match_id, ledger_id, line['id'], posting['journal_line_id'], line['amount'],
                  line['direction'], store.now()))
    conn.execute('UPDATE bank_statement_lines SET cleared=1,revision=revision+1 WHERE id=?', (line['id'],))
    store.hist(conn, 'match', 'bank_recon_match', match_id, ledger_id,
               'Bank statement line cleared against reviewed posting',
               after={'statement_line_id': line['id'], 'journal_line_id': posting['journal_line_id'],
                      'amount': line['amount'], 'direction': line['direction']},
               batch=operation_id, source=source)
    return record_operation(conn, operation_id, match_id, digest,
                            {'match_id': match_id, 'statement_line_id': line['id']})


def correct(conn, ledger_id, action, data, source='desktop'):
    operation_id, digest, prior = replay(conn, data, action + ' bank reconciliation', ledger_id)
    if prior is not None:
        return prior
    if action == 'reverse':
        match_id = identifier(data.get('match_id'), 'reconciliation match')
        row = conn.execute('SELECT * FROM bank_recon_matches WHERE id=? AND ledger_id=?',
                           (match_id, ledger_id)).fetchone()
        if not row or not store.get_ledger(conn, ledger_id):
            raise store.Invalid('Reconciliation match not found in this register.')
        if row['reversed_at']:
            raise store.Invalid('This reconciliation match is already reversed.')
        when = store.now()
        conn.execute('UPDATE bank_recon_matches SET reversed_at=? WHERE id=?', (when, match_id))
        conn.execute('UPDATE bank_statement_lines SET cleared=0,revision=revision+1'
                     ' WHERE id=? AND cleared=1', (row['statement_line_id'],))
        store.hist(conn, 'reverse', 'bank_recon_match', match_id, ledger_id,
                   'Bank statement line returned to uncleared',
                   before={'reversed_at': None}, after={'reversed_at': when},
                   batch=operation_id, source=source)
    elif action == 'archive':
        if data.get('confirmed') is not True:
            raise store.Invalid('Confirm that you want to archive this bank statement line.')
        line = get_line(conn, ledger_id, data.get('statement_line_id'))
        if line['cleared']:
            raise store.Invalid('Reverse this match before archiving the statement line.')
        when = store.now()
        conn.execute('UPDATE bank_statement_lines SET archived_at=?,revision=revision+1 WHERE id=?',
                     (when, line['id']))
        store.hist(conn, 'archive', 'bank_statement_line', line['id'], ledger_id,
                   'Bank statement line archived', before={'archived_at': None},
                   after={'archived_at': when}, batch=operation_id, source=source)
    else:
        raise store.Invalid('Unknown bank reconciliation correction.')
    return record_operation(conn, operation_id, match_id if action == 'reverse' else data.get('statement_line_id'),
                            digest, {'match_id': data.get('match_id'),
                                     'statement_line_id': data.get('statement_line_id')})


def merge_preview(current, incoming):
    """Show incoming statement counts; matching is rechecked after restoration."""
    stmt = incoming.execute('SELECT COUNT(*) FROM bank_statement_lines').fetchone()[0]
    matches = incoming.execute('SELECT COUNT(*) FROM bank_recon_matches').fetchone()[0]
    existing = {row[0] for row in current.execute('SELECT id FROM bank_statement_lines')}
    shared = sum(row[0] in existing for row in incoming.execute('SELECT id FROM bank_statement_lines'))
    return {'bank_statement_lines': stmt, 'bank_recon_matches': matches, 'shared_ids': shared}


def merge(current, incoming, ledger_map, batch, source):
    """Copy unseen statement lines and matches under the Merge transaction."""
    result = {'bank_statement_lines_added': 0, 'bank_statement_lines_already_here': 0,
              'bank_statement_lines_conflicted': 0, 'bank_statement_lines_unmatched': 0,
              'bank_recon_matches_added': 0, 'bank_recon_matches_already_here': 0,
              'bank_recon_matches_conflicted': 0, 'bank_recon_matches_unmatched': 0}
    line_fields = ('id', 'ledger_id', 'cash_account_id', 'statement_date', 'description', 'reference',
                   'amount', 'direction', 'statement_ref', 'cleared', 'created_at', 'revision', 'archived_at')
    match_fields = ('id', 'ledger_id', 'statement_line_id', 'journal_line_id', 'amount', 'direction',
                    'created_at', 'reversed_at')

    def insert(table, fields, entity):
        values = ','.join('?' for _ in fields)
        current.execute(f'INSERT INTO {table}({",".join(fields)}) VALUES ({values})',
                        tuple(entity[field] for field in fields))

    for original in incoming.execute('SELECT * FROM bank_statement_lines ORDER BY rowid'):
        ledger = ledger_map.get(original['ledger_id'])
        if not ledger:
            result['bank_statement_lines_unmatched'] += 1
            continue
        line = {field: original[field] for field in line_fields}
        line['ledger_id'] = ledger
        local = current.execute('SELECT * FROM bank_statement_lines WHERE id=?', (line['id'],)).fetchone()
        if local:
            outcome = 'bank_statement_lines_already_here' if dict(local) == line else 'bank_statement_lines_conflicted'
            result[outcome] += 1
            continue
        if not current.execute('SELECT 1 FROM cash_bank_accounts WHERE id=? AND ledger_id=?',
                               (line['cash_account_id'], ledger)).fetchone():
            result['bank_statement_lines_unmatched'] += 1
            continue
        insert('bank_statement_lines', line_fields, line)
        store.hist(current, 'import', 'bank_statement_line', line['id'], ledger,
                   'Bank statement line restored from backup', after=line, batch=batch, source=source)
        result['bank_statement_lines_added'] += 1

    for original in incoming.execute('SELECT * FROM bank_recon_matches ORDER BY rowid'):
        ledger = ledger_map.get(original['ledger_id'])
        if not ledger:
            result['bank_recon_matches_unmatched'] += 1
            continue
        item = {field: original[field] for field in match_fields}
        item['ledger_id'] = ledger
        local = current.execute('SELECT * FROM bank_recon_matches WHERE id=?', (item['id'],)).fetchone()
        if local:
            outcome = 'bank_recon_matches_already_here' if dict(local) == item else 'bank_recon_matches_conflicted'
            result[outcome] += 1
            continue
        if (not current.execute('SELECT 1 FROM bank_statement_lines WHERE id=? AND ledger_id=?',
                                (item['statement_line_id'], ledger)).fetchone()
                or not current.execute('SELECT 1 FROM journal_lines WHERE id=?',
                                       (item['journal_line_id'],)).fetchone()):
            result['bank_recon_matches_unmatched'] += 1
            continue
        operations = list(incoming.execute('SELECT id,subject_id,digest,result FROM bank_recon_operations'
                                           ' WHERE subject_id=?', (original['id'],)))
        if any(current.execute('SELECT 1 FROM bank_recon_operations WHERE id=?', (op['id'],)).fetchone()
               for op in operations):
            result['bank_recon_matches_conflicted'] += 1
            continue
        insert('bank_recon_matches', match_fields, item)
        for op in operations:
            record_operation(current, op['id'], op['subject_id'], op['digest'], json.loads(op['result']))
        store.hist(current, 'import', 'bank_recon_match', item['id'], ledger,
                   'Bank reconciliation match restored from backup', after=item, batch=batch, source=source)
        result['bank_recon_matches_added'] += 1
    return result
