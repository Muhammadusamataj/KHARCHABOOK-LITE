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
        raise store.Invalid(f'Enter a valid {label}.')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise store.Invalid(f'Enter a valid {label}.') from None


def report(conn, from_date=None, to_date=None):
    """Sum posted journal lines by account for a period. Read-only."""
    accounting.ensure_missing_journals(conn)
    from_date = document_date(from_date, 'from date') if from_date else None
    to_date = document_date(to_date, 'to date') if to_date else None
    if from_date and to_date and from_date > to_date:
        raise store.Invalid('From date must be on or before to date.')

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
        account = accounting.get_account(conn, row['account_id'])
        if not account:
            continue
        debit, credit = int(row['debit']), int(row['credit'])
        sign = -1 if account['normal_balance'] == 'credit' else 1
        rows.append({'account_id': account['id'], 'code': account['code'], 'name': account['name'],
                     'account_type': account['account_type'], 'normal_balance': account['normal_balance'],
                     'grouping': bool(account['grouping']), 'active': bool(account['active']),
                     'debit': debit, 'credit': credit, 'balance': (debit - credit) * sign,
                     'lines': int(row['lines']), 'needs_review': int(row['needs_review'] or 0)})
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
            'review_required': sum(r['needs_review'] for r in rows)}
