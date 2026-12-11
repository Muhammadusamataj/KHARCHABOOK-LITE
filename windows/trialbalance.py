"""Read-only trial balance over the reviewed journal source.

A trial balance sums debit and credit by account for a period from the balanced
journal lines only. It never reads expense-register totals, never infers a
balancing figure, and never posts or changes a journal. Each account's movement
comes from the same journal lines that feed its account ledger, so the totals
reconcile with the journal source. Historical bills and settlements are
backfilled into journals first, exactly as the account ledger does, so both
views see the same reviewed postings.
"""
from datetime import date
import re

import accounting
import store


def document_date(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise store.Invalid(f'Enter a valid “{label}”.')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise store.Invalid(f'Enter a valid “{label}”.') from None


def report(conn, from_date=None, to_date=None, include_register=False):
    """Sum posted journal lines by account for a period. Read-only.

    With include_register, register entries that are not posted journals are
    added from the same derived rows the account ledger shows (each entry is
    one balanced debit/credit pair), so the owner sees every entry counted once.
    They are reported separately in register_lines and never become journals.
    """
    accounting.ensure_missing_journals(conn)
    from_date = document_date(from_date, 'from date') if from_date else None
    to_date = document_date(to_date, 'to date') if to_date else None
    if from_date and to_date and from_date > to_date:
        raise store.Invalid('From date must be on or before to date.')
    accts = {row['id']: dict(row) for row in conn.execute('SELECT * FROM accounts')}

    sql = ('SELECT l.account_id, SUM(l.debit) debit, SUM(l.credit) credit, '
           'COUNT(*) lines, SUM(j.needs_review) needs_review '
           'FROM journal_lines l JOIN journals j ON j.id=l.journal_id WHERE 1=1')
    params = []
    if from_date:
        sql += ' AND j.source_date>=?'
        params.append(from_date)
    if to_date:
        sql += ' AND j.source_date<=?'
        params.append(to_date)
    sql += ' GROUP BY l.account_id ORDER BY l.account_id'

    rows = []
    for row in conn.execute(sql, params):
        account = accts.get(row['account_id'])
        if not account:
            continue
        debit, credit = int(row['debit']), int(row['credit'])
        sign = -1 if account['normal_balance'] == 'credit' else 1
        rows.append({'account_id': account['id'], 'code': account['code'], 'name': account['name'],
                     'account_type': account['account_type'], 'normal_balance': account['normal_balance'],
                     'grouping': bool(account['grouping']), 'active': bool(account['active']),
                     'debit': debit, 'credit': credit, 'balance': (debit - credit) * sign,
                     'lines': int(row['lines']), 'needs_review': int(row['needs_review'] or 0),
                     'register_lines': 0})

    register_lines = 0
    if include_register:
        filters = {k: v for k, v in (('from', from_date), ('to', to_date)) if v}
        by_id = {r['account_id']: r for r in rows}
        for line in accounting.ledger(conn, filters)['rows']:
            if line['posted']:
                continue  # already summed from the journal source above
            account = accts.get(line['account_id'])
            if not account:
                continue
            row = by_id.get(account['id'])
            if row is None:
                row = by_id[account['id']] = {
                    'account_id': account['id'], 'code': account['code'], 'name': account['name'],
                    'account_type': account['account_type'], 'normal_balance': account['normal_balance'],
                    'grouping': bool(account['grouping']), 'active': bool(account['active']),
                    'debit': 0, 'credit': 0, 'balance': 0, 'lines': 0, 'needs_review': 0, 'register_lines': 0}
                rows.append(row)
            row['debit'] += line['debit']
            row['credit'] += line['credit']
            row['lines'] += 1
            row['register_lines'] += 1
            row['needs_review'] += 1 if line['needs_review'] else 0
            register_lines += 1
        for row in rows:
            sign = -1 if row['normal_balance'] == 'credit' else 1
            row['balance'] = (row['debit'] - row['credit']) * sign
    rows.sort(key=lambda r: (r['code'], r['name']))

    journal_sql = 'SELECT COUNT(*) FROM journals j WHERE 1=1'
    journal_params = []
    if from_date:
        journal_sql += ' AND j.source_date>=?'
        journal_params.append(from_date)
    if to_date:
        journal_sql += ' AND j.source_date<=?'
        journal_params.append(to_date)
    postings = conn.execute(journal_sql, journal_params).fetchone()[0]

    total_debit = sum(r['debit'] for r in rows)
    total_credit = sum(r['credit'] for r in rows)
    return {'from': from_date, 'to': to_date, 'rows': rows,
            'totals': {'debit': total_debit, 'credit': total_credit, 'difference': total_debit - total_credit},
            'balanced': total_debit == total_credit, 'postings': postings,
            'review_required': sum(r['needs_review'] for r in rows),
            'include_register': bool(include_register), 'register_lines': register_lines}
