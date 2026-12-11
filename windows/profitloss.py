"""Read-only profit and loss over the account-ledger row source.

The P&L aggregates the same rows the account ledger screen shows, so every
revenue and expense figure reconciles with its account ledger line for line.

Revenue comes only from posted income journal lines (invoices credit income,
credit notes and refunds reverse it). Expenses come from expense-account ledger
rows: posted bill journals plus reviewed register-expense classifications. No
cash, capital, revenue or balancing figure is inferred from expense-register
totals. Register entries with an ambiguous classification stay in a review
account and are disclosed as "unclassified", never guessed as an expense.
The report posts nothing and changes nothing.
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


def report(conn, from_date=None, to_date=None):
    """Build a period P&L from the shared account-ledger row source. Read-only."""
    from_date = document_date(from_date, 'from date') if from_date else None
    to_date = document_date(to_date, 'to date') if to_date else None
    if from_date and to_date and from_date > to_date:
        raise store.Invalid('From date must be on or before to date.')

    filters = {}
    if from_date:
        filters['from'] = from_date
    if to_date:
        filters['to'] = to_date
    data = accounting.ledger(conn, filters)
    accts = {row['id']: dict(row) for row in conn.execute('SELECT * FROM accounts')}

    revenue, expenses = {}, {}
    review_required = 0
    unclassified = 0
    unclassified_lines = 0
    unclassified_key = accounting.account_by_key(conn, 'unresolved_classification')

    for row in data['rows']:
        account = accts.get(row['account_id'])
        if not account:
            continue
        typ = account['account_type']
        # Ambiguous register classifications stay in a review asset account;
        # disclose them rather than guessing them as an expense.
        # Net of refunds/adjustments (credit lines), so it agrees with the balance
        # sheet's unresolved-classification figure.
        if unclassified_key and row['account_id'] == unclassified_key['id'] and (row['debit'] or row['credit']):
            unclassified += row['debit'] - row['credit']
            unclassified_lines += 1
        if typ not in ('income', 'expense'):
            continue
        if row['needs_review']:
            review_required += 1
        # Income is credit-normal, expense is debit-normal: positive means
        # revenue earned or cost incurred in the period.
        amount = (row['credit'] - row['debit']) if typ == 'income' else (row['debit'] - row['credit'])
        bucket = revenue if typ == 'income' else expenses
        item = bucket.setdefault(account['id'], {
            'account_id': account['id'], 'code': account['code'], 'name': account['name'],
            'amount': 0, 'lines': 0, 'needs_review': 0})
        item['amount'] += amount
        item['lines'] += 1
        item['needs_review'] += 1 if row['needs_review'] else 0

    def finalise(bucket):
        rows = sorted(bucket.values(), key=lambda r: (r['code'], r['name']))
        return rows, sum(r['amount'] for r in rows)

    revenue_rows, total_revenue = finalise(revenue)
    expense_rows, total_expenses = finalise(expenses)

    return {'from': from_date, 'to': to_date,
            'revenue': revenue_rows, 'expenses': expense_rows,
            'totals': {'revenue': total_revenue, 'expenses': total_expenses,
                       'net': total_revenue - total_expenses},
            'review_required': review_required, 'unclassified': unclassified,
            'unclassified_lines': unclassified_lines,
            'posted_lines': sum(1 for r in data['rows'] if r['posted']),
            'derived_lines': sum(1 for r in data['rows'] if not r['posted'])}
