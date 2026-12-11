"""Read-only balance sheet over the account-ledger row source.

The balance sheet is a point-in-time snapshot built from the same rows the
account ledger and the P&L use, so every figure reconciles with its account
ledger and retained earnings ties to cumulative P&L net.

It derives no plug, capital, cash or balancing figure from expense-register
totals. Because every posted journal and every derived reviewed row balances
(debit equals credit), the accounting equation holds exactly:

    Assets = Liabilities + Capital - Drawings + (Income - Expenses)

Income less expenses is cumulative retained earnings from reviewed income and
expense rows, not an inferred amount. Register entries with an ambiguous
classification stay in a review asset account and are disclosed, not guessed
as expenses. The report posts nothing and changes nothing.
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


def report(conn, as_of=None):
    """Build a point-in-time balance sheet from the shared ledger row source."""
    as_of = document_date(as_of, 'as of date') if as_of else None
    filters = {'to': as_of} if as_of else {}
    data = accounting.ledger(conn, filters)
    accts = {row['id']: dict(row) for row in conn.execute('SELECT * FROM accounts')}

    review_keys = ('unresolved_source', 'unresolved_classification', 'opening_balance_offset')
    review_ids = {}
    for key in review_keys:
        account = accounting.account_by_key(conn, key)
        if account:
            review_ids[account['id']] = key

    agg = {}
    for row in data['rows']:
        aid = row['account_id']
        item = agg.setdefault(aid, {'debit': 0, 'credit': 0, 'lines': 0,
                                    'needs_review': 0, 'derived': 0})
        item['debit'] += row['debit']
        item['credit'] += row['credit']
        item['lines'] += 1
        item['needs_review'] += 1 if row['needs_review'] else 0
        item['derived'] += 1 if not row['posted'] else 0

    sections = {'asset': [], 'liability': [], 'equity': []}
    income_total = 0
    expense_total = 0
    review_detail = {key: 0 for key in review_keys}

    for aid, item in agg.items():
        account = accts.get(aid)
        if not account:
            continue
        typ = account['account_type']
        sign = -1 if account['normal_balance'] == 'credit' else 1
        presented = (item['debit'] - item['credit']) * sign
        record = {'account_id': aid, 'code': account['code'], 'name': account['name'],
                  'account_type': typ, 'normal_balance': account['normal_balance'],
                  'grouping': bool(account['grouping']), 'active': bool(account['active']),
                  'debit': item['debit'], 'credit': item['credit'], 'balance': presented,
                  'lines': item['lines'], 'needs_review': item['needs_review'],
                  'derived': item['derived'], 'review': aid in review_ids}

        if typ == 'income':
            income_total += presented
        elif typ == 'expense':
            expense_total += presented
        elif typ == 'asset' and review_ids.get(aid) == 'opening_balance_offset':
            # The counterpart of person-reviewed opening balances is the owner's opening
            # equity. Left inside assets it cancels the opening cash/bank and the report
            # shows negative assets with no capital. Present it as Opening Balance Equity.
            review_detail['opening_balance_offset'] = presented
            record.update({'name': 'Opening Balance Equity', 'balance': -presented,
                           'presented_as': 'equity'})
            sections['equity'].append(record)
        elif typ == 'asset':
            sections['asset'].append(record)
            if aid in review_ids:
                review_detail[review_ids[aid]] = presented
        elif typ == 'liability':
            sections['liability'].append(record)
        elif typ == 'equity':
            # A debit-normal equity account (drawings) reduces equity.
            record['balance'] = -presented if account['normal_balance'] == 'debit' else presented
            sections['equity'].append(record)

    def finalise(rows):
        return sorted(rows, key=lambda r: (r['code'], r['name']))

    assets = finalise(sections['asset'])
    liabilities = finalise(sections['liability'])
    equity = finalise(sections['equity'])
    total_assets = sum(r['balance'] for r in assets)
    total_liabilities = sum(r['balance'] for r in liabilities)
    contributed_equity = sum(r['balance'] for r in equity)
    retained_earnings = income_total - expense_total
    total_equity = contributed_equity + retained_earnings
    liabilities_and_equity = total_liabilities + total_equity
    difference = total_assets - liabilities_and_equity

    return {
        'as_of': as_of,
        'assets': assets, 'liabilities': liabilities, 'equity': equity,
        'totals': {'assets': total_assets, 'liabilities': total_liabilities,
                   'contributed_equity': contributed_equity,
                   'retained_earnings': retained_earnings, 'equity': total_equity,
                   'liabilities_and_equity': liabilities_and_equity,
                   'difference': difference},
        'balanced': difference == 0,
        'income': income_total, 'expenses': expense_total,
        'review': {**review_detail,
                   'needs_review': sum(item['needs_review'] for item in agg.values()),
                   'derived_lines': sum(item['derived'] for item in agg.values()),
                   'posted_lines': sum(item['lines'] - item['derived'] for item in agg.values())},
    }
