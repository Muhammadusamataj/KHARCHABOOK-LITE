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


def statement_amount(value, label):
    if type(value) is not int or not 0 < value <= store.MAX_AMOUNT:
        raise store.Invalid(f'Enter a positive “{label}” in whole rupees.')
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


def derived_id(row):
    """Stable 32-hex identity for a derived register line on a GL account."""
    raw = f"derived:{row['source_id']}:{row['date']}:{row['debit']}:{row['credit']}".encode()
    return hashlib.md5(raw).hexdigest()


def derived_book_lines(conn, gl_id, from_date=None, to_date=None):
    """Register entries paid from this reviewed bank account are real book
    movements even though the account ledger shows them as derived rows."""
    if not gl_id:
        return []
    filters = {'account_id': gl_id}
    if from_date:
        filters['from'] = from_date
    if to_date:
        filters['to'] = to_date
    result = []
    for row in accounting.ledger(conn, filters)['rows']:
        if row.get('posted') or row.get('source_kind') != 'expense':
            continue
        line = {
            'journal_id': None, 'source_kind': 'expense', 'source_id': row['source_id'],
            'source_date': row['date'], 'description': row['description'],
            'journal_line_id': derived_id(row),
            'direction': 'money_in' if row['debit'] > 0 else 'money_out',
            'amount': row['debit'] if row['debit'] > 0 else row['credit'],
        }
        match = conn.execute('SELECT id FROM bank_recon_matches'
                             ' WHERE journal_line_id=? AND reversed_at IS NULL',
                             (line['journal_line_id'],)).fetchone()
        line['cleared'] = bool(match)
        line['match_id'] = match['id'] if match else None
        result.append(line)
    return result


def book_lines(conn, gl_id, from_date=None, to_date=None):
    """Reviewed cash/bank postings: journal lines plus derived register movements."""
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
    result.extend(derived_book_lines(conn, gl_id, from_date, to_date))
    result.sort(key=lambda r: (r['source_date'], r['journal_id'] or '', r['journal_line_id']))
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
    # A clearing whose book posting changed or disappeared (for example the linked
    # expense was edited after matching) no longer appears in book_lines. Keep it
    # visible so the owner can reverse it instead of trusting a stale "Cleared".
    matches = [dict(row) for row in conn.execute(
        'SELECT m.* FROM bank_recon_matches m JOIN bank_statement_lines s ON s.id=m.statement_line_id'
        ' WHERE s.cash_account_id=? AND m.reversed_at IS NULL ORDER BY m.created_at', (account['id'],))]
    orphans = []
    if matches:
        current_ids = {row['journal_line_id'] for row in book_lines(conn, gl_id)}
        orphans = [row for row in matches if row['journal_line_id'] not in current_ids]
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
        'orphan_matches': len(orphans),
    }
    return {'account': cashbank.describe_account(conn, account), 'needs_review': needs_review,
            'from': from_date, 'to': to_date, 'book_lines': book, 'statement_lines': statement,
            'orphan_matches': orphans, 'summary': summary}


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
        row = next((r for r in derived_book_lines(conn, gl_id)
                    if r['journal_line_id'] == journal_line_id), None)
    if not row:
        raise store.Invalid('Choose a posting from this cash/bank account.')
    row = dict(row)
    if 'debit' in row:   # journal lines carry debit/credit; derived register rows already carry direction/amount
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
        if not item.get('reversed_at'):   # a merged active match clears its statement line, as a local match does
            current.execute('UPDATE bank_statement_lines SET cleared=1 WHERE id=? AND cleared=0', (item['statement_line_id'],))
        for op in operations:
            record_operation(current, op['id'], op['subject_id'], op['digest'], json.loads(op['result']))
        store.hist(current, 'import', 'bank_recon_match', item['id'], ledger,
                   'Bank reconciliation match restored from backup', after=item, batch=batch, source=source)
        result['bank_recon_matches_added'] += 1
    return result


# --- Bank statement CSV/text import (evidence only, no auto-posting, no auto-match) ---

STMT_FIELDS = ('date', 'description', 'reference', 'money_in', 'money_out', 'amount')
STMT_SYNONYMS = {
    'date': ('date', 'dated', 'dt', 'transaction date', 'value date', 'posting date', 'post date', 'txn date'),
    'description': ('description', 'details', 'detail', 'particulars', 'particular', 'narration', 'memo',
                    'remarks', 'transaction description', 'payee', 'name'),
    'reference': ('reference', 'ref', 'ref no', 'ref no.', 'reference no', 'reference number', 'cheque',
                  'cheque no', 'cheque number', 'check no', 'transaction id', 'utr', 'voucher', 'serial'),
    'money_in': ('money in', 'credit', 'cr', 'deposit', 'deposits', 'amount in', 'in', 'received', 'paid in'),
    'money_out': ('money out', 'debit', 'dr', 'withdrawal', 'withdrawals', 'amount out', 'out', 'paid out', 'spent'),
    'amount': ('amount', 'transaction amount', 'value', 'amt'),
}


def _norm_head(value):
    return re.sub(r'[^a-z0-9. ]', '', re.sub(r'\s+', ' ', str(value or '').strip().lower())).strip()


def detect_statement_mapping(rows):
    best = (0, None, {})
    for i, row in enumerate(rows[:25]):
        mapping = {}
        for j, value in enumerate(row):
            head = _norm_head(value)
            if not head:
                continue
            for field, names in STMT_SYNONYMS.items():
                if head in names or any(head.startswith(name + ' ') for name in names):
                    if field not in mapping:
                        mapping[field] = j
                    break
        score = len(mapping) + (2 if 'date' in mapping else 0) + (2 if ('amount' in mapping or {'money_in', 'money_out'} & set(mapping)) else 0)
        if score > best[0] and len(mapping) >= 2:
            best = (score, i, mapping)
    _, header_row, mapping = best
    if header_row is None:
        header_row = -1
    headers = [str(value) if value is not None else '' for value in (rows[header_row] if header_row >= 0 else [])]
    return {'header_row': header_row, 'mapping': mapping, 'headers': headers}


def _cell(row, mapping, field):
    if field not in mapping:
        return None
    idx = mapping[field]
    return row[idx] if idx < len(row) else None


def _parse_money(value):
    try:
        import importer as _imp
        return _imp.parse_amount(value)
    except Exception:
        return None


def _parse_statement_date(value, date_order, epoch):
    try:
        import importer as _imp
        return _imp.parse_date(value, date_order, epoch)
    except Exception:
        return None, 'Invalid date'


def _norm_text(value):
    return re.sub(r'\s+', ' ', str(value or '').strip()).casefold()


def parse_statement_rows(rows, header_row, mapping, date_order='auto'):
    if not isinstance(header_row, int) or header_row < -1 or header_row >= len(rows):
        raise store.Invalid('Choose a valid header row.')
    if any(k not in STMT_FIELDS or not isinstance(v, int) or v < 0 or v > 255 for k, v in mapping.items()):
        raise store.Invalid('Invalid column mapping.')
    if len(set(mapping.values())) != len(mapping):
        raise store.Invalid('Each column can have only one meaning.')
    if 'date' not in mapping or 'description' not in mapping:
        raise store.Invalid('Map Date and Description columns.')
    if 'amount' not in mapping and not ({'money_in', 'money_out'} & set(mapping)):
        raise store.Invalid('Map an Amount column, or Money in / Money out columns.')
    if date_order not in ('auto', 'dmy', 'mdy'):
        raise store.Invalid('Choose a supported date format.')
    epoch = getattr(rows, 'epoch', None)
    items = []
    for i in range(header_row + 1, len(rows)):
        row = rows[i]
        if all(value in (None, '') for value in row):
            continue
        raw_date = _cell(row, mapping, 'date')
        raw_desc = _cell(row, mapping, 'description')
        raw_ref = _cell(row, mapping, 'reference')
        desc = re.sub(r'\s+', ' ', str(raw_desc or '').strip())
        ref = re.sub(r'\s+', ' ', str(raw_ref or '').strip())
        errors = []
        warnings = []
        parsed_date, date_error = _parse_statement_date(raw_date, date_order, epoch)
        if not parsed_date:
            errors.append(date_error or 'Date missing or not recognised')
        if not desc and not ref:
            errors.append('Description or reference missing')
        if len(desc) > 300:
            errors.append('Description exceeds 300 characters')
        if len(ref) > 120:
            errors.append('Reference exceeds 120 characters')
        money_in = _parse_money(_cell(row, mapping, 'money_in')) if 'money_in' in mapping else None
        money_out = _parse_money(_cell(row, mapping, 'money_out')) if 'money_out' in mapping else None
        amt = _parse_money(_cell(row, mapping, 'amount')) if 'amount' in mapping else None
        parsed_direction = None
        value = None
        if 'money_in' in mapping or 'money_out' in mapping:
            if money_in not in (None, 0) and money_out not in (None, 0):
                errors.append('Choose either Money in or Money out for each row, not both')
            elif money_in not in (None, 0):
                value = money_in
                parsed_direction = 'money_in'
            elif money_out not in (None, 0):
                value = money_out
                parsed_direction = 'money_out'
            elif money_in == 0 or money_out == 0:
                errors.append('Amount must be greater than zero')
            else:
                errors.append('Amount missing or not a number')
            if 'amount' in mapping and amt is not None and value is not None and abs(amt) not in (value, 0):
                warnings.append('Amount column differs from Money in/out; Money in/out was used')
        else:
            if amt is None:
                errors.append('Amount missing or not a number')
            elif amt == 0:
                errors.append('Amount must be greater than zero')
            else:
                if amt < 0:
                    value = -amt
                    parsed_direction = 'money_out'
                    warnings.append('Negative amount treated as Money out')
                else:
                    value = amt
                    parsed_direction = 'money_in'
        if value is not None:
            if value <= 0:
                errors.append('Amount must be greater than zero')
            elif value > store.MAX_AMOUNT:
                errors.append('Amount is out of range')
            elif value != round(value):
                warnings.append('Amount rounded to whole rupees: verify the value')
        items.append({
            'row': i + 1,
            'statement_date': parsed_date,
            'raw_date': str(raw_date) if raw_date is not None else '',
            'description': desc or ref,
            'reference': ref,
            'amount': int(round(value)) if value is not None and value == round(value) and 0 < value <= store.MAX_AMOUNT else None,
            'direction': parsed_direction,
            'errors': errors,
            'warnings': warnings,
            'requires_review': bool(warnings),
            'candidates': [],
            'status': 'error' if errors else 'new',
        })
    return items


def existing_statement_lines(conn, ledger_id, account_id):
    rows = conn.execute(
        'SELECT id,statement_date,description,reference,amount,direction,statement_ref,cleared,archived_at,created_at'
        ' FROM bank_statement_lines WHERE ledger_id=? AND cash_account_id=?',
        (ledger_id, account_id)
    ).fetchall()
    return [dict(r) for r in rows]


def _stmt_key(item):
    return (
        item.get('statement_date'),
        int(item.get('amount') or 0),
        item.get('direction'),
        _norm_text(item.get('description')),
        _norm_text(item.get('reference')),
    )


def mark_statement_duplicates(items, existing):
    existing = [e for e in existing if not e.get('archived_at')]
    by_sig = {}
    by_core = {}
    for ex in existing:
        sig = (ex['statement_date'], int(ex['amount']), ex['direction'], _norm_text(ex.get('description')), _norm_text(ex.get('reference')))
        core = (ex['statement_date'], int(ex['amount']), ex['direction'])
        by_sig.setdefault(sig, []).append(ex)
        by_core.setdefault(core, []).append(ex)
    seen = set()
    for it in items:
        if it.get('errors'):
            it['status'] = 'error'
            continue
        sig = _stmt_key(it)
        core = (it.get('statement_date'), int(it.get('amount') or 0), it.get('direction'))
        candidates = list(by_sig.get(sig, []))
        # close matches: same date+amount+direction but different text/ref
        for ex in by_core.get(core, []):
            if ex not in candidates:
                if _norm_text(ex.get('description')) and _norm_text(ex.get('description')) == _norm_text(it.get('description')):
                    candidates.append(ex)
                elif _norm_text(ex.get('reference')) and _norm_text(ex.get('reference')) == _norm_text(it.get('reference')):
                    candidates.append(ex)
        if sig in seen:
            # duplicate within import file - require review, never auto-deduplicate silently
            candidates = candidates + []
            it['status'] = 'possible'
            it['requires_review'] = True
            it['warnings'] = list(it.get('warnings') or []) + ['Repeated row in this file: review before importing another copy.']
        elif candidates:
            it['status'] = 'possible'
            it['requires_review'] = True
            exact = by_sig.get(sig, [])
            it['warnings'] = list(it.get('warnings') or []) + ([
                'Possible duplicate of an existing statement line: review before importing.'
            ] if exact else [
                'Similar existing statement line (same date, amount and direction): review before importing.'
            ])
        else:
            it['status'] = 'new'
        # unique candidates
        uniq = {}
        for ex in candidates[:20]:
            uniq[ex['id']] = {
                'id': ex['id'], 'statement_date': ex['statement_date'], 'description': ex.get('description'),
                'reference': ex.get('reference'), 'amount': int(ex['amount']), 'direction': ex['direction'],
                'cleared': bool(ex.get('cleared')), 'statement_ref': ex.get('statement_ref'),
            }
        it['candidates'] = list(uniq.values())[:20]
        seen.add(sig)
    return items


def statement_import_preview(conn, ledger_id, account_id, rows, header_row, mapping, date_order='auto'):
    if not store.get_ledger(conn, ledger_id):
        raise store.Invalid('Register not found.')
    cash_account(conn, ledger_id, account_id)
    items = parse_statement_rows(rows, header_row, mapping, date_order)
    existing = existing_statement_lines(conn, ledger_id, account_id)
    mark_statement_duplicates(items, existing)
    counts = {s: sum(1 for i in items if i['status'] == s) for s in ('new', 'possible', 'error')}
    return {'items': items, 'counts': counts}


def statement_import_apply(conn, ledger_id, data, items, selected_rows, reviewed_rows, source='desktop'):
    operation_id, digest, prior = replay(conn, data, 'import bank statement lines', ledger_id)
    if prior is not None:
        return prior
    account = cash_account(conn, ledger_id, data.get('account_id'))
    _, needs_review = accounting.reviewed_cash_bank_account(conn, account['id'])
    if not selected_rows:
        raise store.Invalid('Select at least one statement line to import.')
    item_by_row = {i['row']: i for i in items}
    chosen = []
    for row_no in selected_rows:
        if row_no not in item_by_row:
            raise store.Invalid('Select valid statement lines from the current preview.')
        it = item_by_row[row_no]
        if it.get('errors') or it.get('status') == 'error':
            raise store.Invalid('Selected rows contain invalid data. Correct the file or mapping and preview again.')
        if it.get('requires_review') and row_no not in reviewed_rows:
            raise store.Invalid('Review each flagged statement line before importing.')
        chosen.append(it)
    existing = existing_statement_lines(conn, ledger_id, account['id'])
    fresh = [dict(i) for i in items]
    mark_statement_duplicates(fresh, existing)   # the marks are kept now (they were set on throw-away copies)
    # revalidate chosen against fresh duplicate state
    refreshed = {i['row']: i for i in fresh}
    for row_no in selected_rows:
        it = refreshed.get(row_no)
        if not it or it.get('errors'):
            raise store.Invalid('The register changed since preview. Refresh the preview and review again.')
        if it.get('requires_review') and row_no not in reviewed_rows:
            raise store.Invalid('Review each flagged statement line before importing.')
    statement_ref = text(data.get('statement_ref') or '', 120, 'statement reference')
    line_ids = []
    for it in chosen:
        line = {
            'id': uuid4().hex, 'ledger_id': ledger_id, 'cash_account_id': account['id'],
            'statement_date': it['statement_date'], 'description': it['description'],
            'reference': it.get('reference') or '', 'amount': int(it['amount']),
            'direction': it['direction'], 'statement_ref': statement_ref,
            'created_at': store.now(),
        }
        conn.execute(
            'INSERT INTO bank_statement_lines(id,ledger_id,cash_account_id,statement_date,description,'
            'reference,amount,direction,statement_ref,cleared,created_at)'
            ' VALUES (:id,:ledger_id,:cash_account_id,:statement_date,:description,:reference,'
            ':amount,:direction,:statement_ref,0,:created_at)', line)
        line_ids.append(line['id'])
    store.hist(conn, 'create', 'bank_statement_lines', account['id'], ledger_id,
               f'Bank statement imported from file - {len(line_ids)} line(s)',
               after={'account_id': account['id'], 'count': len(line_ids), 'statement_ref': statement_ref},
               batch=operation_id, source=source)
    return record_operation(conn, operation_id, account['id'], digest,
                            {'line_ids': line_ids, 'needs_review': needs_review, 'imported': len(line_ids)})
