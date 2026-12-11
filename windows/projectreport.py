"""Read-only project report over the account-ledger row source.

A "project" is one register (plot or general). This report scopes the same
account-ledger rows the P&L and balance sheet use to a single register, so
every income, expense and advance figure reconciles line for line with that
project's account ledger.

Income comes only from posted invoice journals (credit notes and refunds
reverse it). Expenses come from expense-account rows: posted bill journals plus
reviewed register-expense classifications. Outstanding contractor advances come
from the reviewed advances account's posted rows. No cash, capital, revenue or
balancing figure is inferred from expense-register totals. Register entries with
an ambiguous classification stay in a review account and are disclosed as
unclassified, never guessed as expenses. The report posts nothing and changes
nothing.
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


def report(conn, ledger_id, from_date=None, to_date=None):
    """Build a period report for one register from the shared ledger source."""
    if not ledger_id or not isinstance(ledger_id, str):
        raise store.Invalid('Choose a project register.')
    register = store.get_ledger(conn, ledger_id)
    if not register:
        raise store.Invalid('Project register not found.')
    from_date = document_date(from_date, 'from date') if from_date else None
    to_date = document_date(to_date, 'to date') if to_date else None
    if from_date and to_date and from_date > to_date:
        raise store.Invalid('From date must be on or before to date.')

    filters = {'ledger_id': ledger_id}
    if from_date:
        filters['from'] = from_date
    if to_date:
        filters['to'] = to_date
    data = accounting.ledger(conn, filters)
    accts = {row['id']: dict(row) for row in conn.execute('SELECT * FROM accounts')}

    advance_key = accounting.account_by_key(conn, 'contractor_advances')
    unclassified_key = accounting.account_by_key(conn, 'unresolved_classification')
    advance_id = advance_key['id'] if advance_key else None
    unclassified_id = unclassified_key['id'] if unclassified_key else None

    income, expenses, advances = {}, {}, {}
    review_required = 0
    unclassified = 0
    unclassified_lines = 0

    for row in data['rows']:
        account = accts.get(row['account_id'])
        if not account:
            continue
        typ = account['account_type']
        if row['needs_review']:
            review_required += 1
        # Ambiguous register classifications stay in a review asset account;
        # disclose them rather than guessing them as an expense.
        if unclassified_id and row['account_id'] == unclassified_id and (row['debit'] or row['credit']):
            unclassified += row['debit'] - row['credit']
            unclassified_lines += 1

        if typ == 'income':
            amount = row['credit'] - row['debit']
            bucket = income
        elif typ == 'expense':
            amount = row['debit'] - row['credit']
            bucket = expenses
        elif advance_id and row['account_id'] == advance_id:
            # Contractor advances are an asset (debit-normal): an advance given
            # is disclosed as outstanding, a reversal reduces it.
            amount = row['debit'] - row['credit']
            bucket = advances
        else:
            continue
        item = bucket.setdefault(account['id'], {
            'account_id': account['id'], 'code': account['code'], 'name': account['name'],
            'amount': 0, 'lines': 0, 'needs_review': 0})
        item['amount'] += amount
        item['lines'] += 1
        item['needs_review'] += 1 if row['needs_review'] else 0

    def finalise(bucket):
        rows = sorted(bucket.values(), key=lambda r: (r['code'], r['name']))
        return rows, sum(r['amount'] for r in rows)

    income_rows, total_income = finalise(income)
    expense_rows, total_expenses = finalise(expenses)
    advance_rows, total_advances = finalise(advances)

    try:
        import project_file
        head_budgets = project_file.head_budget_report(
            conn, ledger_id, from_date, to_date,
            _ledger=register, _rows=data['rows'], _accts=accts,
            _review_required=data.get('review_required', 0))
    except Exception:
        head_budgets = {'items': [], 'totals': {'budget': 0, 'spent': 0, 'left': 0}, 'set_count': 0}

    return {
        'project': {'id': register['id'], 'name': register['name'], 'type': register['type']},
        'from': from_date, 'to': to_date,
        'income': income_rows, 'expenses': expense_rows, 'advances': advance_rows,
        'totals': {'income': total_income, 'expenses': total_expenses,
                   'net': total_income - total_expenses, 'advances': total_advances},
        'review_required': review_required, 'unclassified': unclassified,
        'unclassified_lines': unclassified_lines,
        'posted_lines': sum(1 for r in data['rows'] if r['posted']),
        'derived_lines': sum(1 for r in data['rows'] if not r['posted']),
        'head_budgets': head_budgets,
    }
