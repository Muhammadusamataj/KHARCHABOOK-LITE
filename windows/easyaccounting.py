"""Plain-language accounting summary and health check for a non-accountant owner.

Read-only. Every figure comes from the same account-ledger rows that the
account ledger, P&L and trial balance use, so nothing new is inferred:

* register entries are counted from the expenses table and compared with the
  derived ledger rows (plus entries linked to bills as payments) so the owner
  can see each entry is counted exactly once;
* "needs a quick check" lists category mappings that are not reviewed yet and
  register entries whose payment source (cash or bank) is not known;
* totals per register, per spending head, plot/asset purchases, money owed to
  suppliers and by customers come from existing modules.
The report posts nothing and changes no entry.
"""
import re
from collections import defaultdict
from datetime import date

import accounting
import payables
import project_file
import receivables
import recurring
import store

PAID_FROM_REVIEW_LIMIT = 50       # bound the read-only per-entry list in the Summary API


def _signed(expense):
    return expense['amount'] if expense['direction'] == 'expense' else -expense['amount']


def _money_words(amount):
    try:
        return f'Rs {int(amount):,}'
    except Exception:
        return 'Rs ' + str(amount)


def _head_budget_items_checks(conn, data, accts, from_date=None, to_date=None):
    """Head-budget items/checks computed from ledger rows (same semantics as project_file.head_budget_report)."""
    unclassified = accounting.account_by_key(conn, 'unresolved_classification')
    unclassified_id = unclassified['id'] if unclassified else None
    # per-ledger spent by expense posting account and review count, respecting period
    spent_by = defaultdict(lambda: defaultdict(lambda: {'spent': 0, 'entries': 0}))
    review = defaultdict(int)
    for row in data['rows']:
        if row.get('ledger_id') is None:
            continue
        if from_date and row['date'] < from_date:
            continue
        if to_date and row['date'] > to_date:
            continue
        lid = row['ledger_id']
        if row.get('needs_review'):
            review[lid] += 1
        account = accts.get(row['account_id'])
        if not account or account.get('grouping') or account.get('account_type') != 'expense':
            continue
        if unclassified_id and row['account_id'] == unclassified_id:
            continue
        amount = row['debit'] - row['credit']
        if not amount:
            continue
        item = spent_by[lid][row['account_id']]
        item['spent'] += amount
        item['entries'] += 1

    checks = []
    items = []
    for led in conn.execute('SELECT id,name,type FROM ledgers ORDER BY rowid'):
        budgets = project_file.head_budgets(conn, led['id'])
        if not budgets:
            continue
        hb_items = []
        led_spent = spent_by.get(led['id'], {})
        for aid, budget in budgets.items():
            account = accts.get(aid)
            if not account or account.get('grouping'):
                continue
            spent_info = led_spent.get(aid, {})
            spent = int(spent_info.get('spent', 0))
            left = budget - spent
            pct = None if not budget else round(spent * 100 / budget, 1)
            hb_item = {'account_id': aid, 'code': account.get('code', ''), 'name': account.get('name', ''),
                       'budget': budget, 'spent': spent, 'left': left, 'percent': pct,
                       'entries': int(spent_info.get('entries', 0)),
                       'over': spent > budget, 'near': bool(budget and spent <= budget and spent * 100 >= budget * 90)}
            hb_items.append(hb_item)
        hb_items.sort(key=lambda r: (str(r['code']), r['name']))
        for item in hb_items:
            entry = {**item, 'ledger_id': led['id'], 'ledger_name': led['name']}
            items.append(entry)
            if item['over']:
                amount = _money_words(item['spent'] - item['budget'])
                checks.append({'key': 'budget_over', 'account_id': item['account_id'], 'ledger_id': led['id'],
                               'title': f'{item["name"]} is over budget by {amount} in {led["name"]}',
                               'detail': f'Spent {_money_words(item["spent"])} of {_money_words(item["budget"])} budget.'})
            elif item['near']:
                pct = int(item['percent']) if item['percent'] is not None else 90
                checks.append({'key': 'budget_near', 'account_id': item['account_id'], 'ledger_id': led['id'],
                               'title': f'{item["name"]} is {pct}% used in {led["name"]}',
                               'detail': f'Spent {_money_words(item["spent"])} of {_money_words(item["budget"])} budget. {_money_words(item["left"])} left.'})
    return items, checks


def _document_date(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise store.Invalid(f'Enter a valid {label}.')
    try:
        return date.fromisoformat(value).isoformat()
    except Exception:
        raise store.Invalid(f'Enter a valid {label}.') from None


def report(conn, from_date=None, to_date=None):
    from_date = _document_date(from_date, 'from date') if from_date else None
    to_date = _document_date(to_date, 'to date') if to_date else None
    if from_date and to_date and from_date > to_date:
        raise store.Invalid('From date must be on or before to date.')
    # Base reconciliation and global figures stay over all register entries (unchanged behavior).
    data = accounting.ledger(conn, {})          # also proposes mappings for new categories
    accts = {a['id']: a for a in accounting.accounts(conn, include_inactive=True)}
    unresolved_source = accounting.account_by_key(conn, 'unresolved_source')
    unresolved_class = accounting.account_by_key(conn, 'unresolved_classification')
    source_id = unresolved_source['id'] if unresolved_source else None
    class_id = unresolved_class['id'] if unresolved_class else None

    # --- register entries, counted directly from the registers
    registers = {}
    register_total = 0
    for led in conn.execute('SELECT id,name,type FROM ledgers ORDER BY rowid'):
        registers[led['id']] = {'id': led['id'], 'name': led['name'], 'type': led['type'],
                                'entries': 0, 'spent': 0}
    for row in conn.execute('SELECT ledger_id,amount,direction FROM expenses'):
        reg = registers.get(row['ledger_id'])
        if reg is None:
            continue
        reg['entries'] += 1
        reg['spent'] += _signed(row)
        register_total += _signed(row)

    # --- the same entries as the account ledger sees them (derived rows)
    heads = {}
    assets = {}
    unchecked_amount = 0
    unchecked_entries = set()
    no_source_entries = set()
    no_source_details = {}          # entry id -> plain facts for the per-entry review sheet
    counted_entries = set()
    counted_total = 0
    money_used = set()
    for row in data['rows']:
        if row['source_kind'] != 'expense' or row['posted']:
            # still track money-account usage from all rows below
            if row['account_id']:
                money_used.add(row['account_id'])
            continue
        account = accts.get(row['account_id'])
        if not account:
            continue
        if row.get('paying'):
            money_used.add(row['account_id'])
            if row['account_id'] == source_id:
                no_source_entries.add(row['source_id'])
                # Same ledger row, no new lookup: dates/amounts stay exactly as the books see them.
                no_source_details[row['source_id']] = {
                    'id': row['source_id'], 'date': row['date'],
                    'description': row['description'], 'voucher': row.get('reference') or '',
                    'amount': abs(row['debit'] - row['credit']),
                    'ledger_id': row['ledger_id'], 'ledger': row['ledger'],
                    'needs_review': bool(row.get('needs_review')),
                }
            continue                                # the paying side of the same entry
        amount = row['debit'] - row['credit']
        counted_entries.add(row['source_id'])
        counted_total += amount
        if row['account_id'] == class_id:
            unchecked_amount += amount
            unchecked_entries.add(row['source_id'])
            continue
        bucket = heads if account['account_type'] == 'expense' else assets
        item = bucket.setdefault(account['id'], {'account_id': account['id'], 'code': account['code'],
                                                 'name': account['name'], 'amount': 0, 'entries': 0})
        item['amount'] += amount
        item['entries'] += 1

    linked_total = 0
    linked_entries = 0
    for row in conn.execute('SELECT e.amount,e.direction FROM payable_settlements s'
                            ' JOIN expenses e ON e.id=s.expense_id WHERE s.unlinked_at IS NULL'):
        linked_total += _signed(row)
        linked_entries += 1

    # The account ledger deliberately omits original advance entries from its
    # derived register rows (their money is posted by the advance journal).
    # Count them here so the quick check does not report a false difference.
    for row in conn.execute('SELECT e.amount,e.direction FROM advances a'
                            ' JOIN expenses e ON e.id=a.expense_id WHERE a.reverses_id IS NULL'):
        linked_total += _signed(row)
        linked_entries += 1

    # --- category mappings still waiting for a quick check
    pending = []
    for m in accounting.mapping_preview(conn):
        if m['status'] == 'reviewed' or not m['count']:
            continue
        account = accts.get(m['account_id']) if m['account_id'] else None
        pending.append({'scope': m['scope'], 'source_value': m['source_value'], 'source_kind': m['source_kind'],
                        'category': m['category'], 'subcategory': m['subcategory'],
                        'plot_purchase': m['plot_acquisition'], 'entries': m['count'],
                        'suggested_account_id': account['id'] if account and not account['grouping'] else None,
                        'suggested_account': account['name'] if account else None})

    # --- money owed (outstanding bills and invoices)
    owed_to_suppliers = owed_by_customers = 0
    open_bills = open_invoices = 0
    for led_id in registers:
        for bill in payables.bills(conn, led_id)['items']:
            if bill['status'] == 'needs_review':
                if bill['booked_outstanding'] is not None:   # unknown is never guessed
                    owed_to_suppliers += bill['booked_outstanding']   # what the supplier account still says
                open_bills += 1
            elif bill['outstanding']:
                owed_to_suppliers += bill['outstanding']
                open_bills += 1
        for inv in receivables.invoices(conn, led_id)['items']:
            if inv['outstanding']:
                owed_by_customers += inv['outstanding']
                open_invoices += 1

    income = 0
    for row in data['rows']:
        account = accts.get(row['account_id'])
        if account and account['account_type'] == 'income':
            income += row['credit'] - row['debit']

    expense_total = sum(h['amount'] for h in heads.values())
    asset_total = sum(a['amount'] for a in assets.values())
    counted = counted_total + linked_total
    reconciles = counted == register_total and len(counted_entries) + linked_entries == sum(
        r['entries'] for r in registers.values())

    checks = []
    if pending:
        checks.append({'key': 'categories', 'count': len(pending),
                       'entries': sum(p['entries'] for p in pending),
                       'title': f'{len(pending)} categor{"y needs" if len(pending) == 1 else "ies need"} a quick check',
                       'detail': 'Choose which account each category belongs to. Until then these entries are not in Profit & Loss.'})
    # --- money accounts (cash in hand, banks): balance from the same ledger rows
    paid_state = accounting.paid_from_state(conn)
    money = []
    for option in paid_state['options']:
        balance = data['balances'].get(option['id'], 0)
        if option['id'] in money_used or balance:
            money.append({**option, 'balance': balance})
    unset_registers = [r for r in registers.values()
                       if r['entries'] and not paid_state['defaults'].get(r['id'])]

    # Bounded, read-only detail so the owner can check entries one by one.
    # Current saved choice (if any) comes from the same paid_state the books use.
    choices = paid_state['entries']
    paid_from_entries = []
    for entry in sorted(no_source_details.values(), key=lambda e: (e['date'], e['description'], e['id']))[:PAID_FROM_REVIEW_LIMIT]:
        paid_from_entries.append({**entry, 'choice': choices.get(entry['id']) or ''})

    if no_source_entries:
        checks.append({'key': 'paid_from', 'count': len(no_source_entries),
                       'registers': [{'id': r['id'], 'name': r['name']} for r in unset_registers],
                       'title': f'{len(no_source_entries)} entr{"y does" if len(no_source_entries) == 1 else "ies do"} not say if paid by cash or bank',
                       'detail': 'Choose once per register (for example Cash in Hand). New entries, including phone entries, then follow it automatically.'})
    for m in money:
        if m['balance'] < 0:
            checks.append({'key': 'money_negative', 'account_id': m['id'], 'count': 1,
                           'title': f'{m["name"]} shows minus Rs {abs(m["balance"]):,}',
                           'detail': 'More was paid from it than the app knows came in. Enter how much money it had at the start (opening balance).'})

    head_budget_items, head_budget_checks = _head_budget_items_checks(conn, data, accts, from_date, to_date)
    checks.extend(head_budget_checks)

    rec = recurring.checks(conn)
    for item in rec.get('items', []):
        checks.append({'key': 'recurring_due', 'recurring_id': item['id'], 'period': item['period'],
                       'count': 1, 'amount': item['amount'], 'ledger_id': item.get('ledger_id'),
                       'title': f'Post {item["name"]} for {item["period_label"]}?',
                       'detail': f'{_money_words(item["amount"])} in {item.get("ledger_name", "a register")} on day {item.get("day", 1)}. It posts only if you confirm.'})

    return {
        'reconciles': reconciles,
        'register_total': register_total,
        'counted_total': counted,
        'difference': register_total - counted,
        'entries': sum(r['entries'] for r in registers.values()),
        'registers': list(registers.values()),
        'spending_heads': sorted(heads.values(), key=lambda h: -h['amount']),
        'asset_purchases': sorted(assets.values(), key=lambda a: -a['amount']),
        'spending_total': expense_total,
        'asset_total': asset_total,
        'unchecked_total': unchecked_amount,
        'unchecked_entries': len(unchecked_entries),
        'bill_payments_total': linked_total,
        'bill_payments_entries': linked_entries,
        'income_total': income,
        'owed_to_suppliers': owed_to_suppliers, 'open_bills': open_bills,
        'owed_by_customers': owed_by_customers, 'open_invoices': open_invoices,
        'pending_categories': pending,
        'paid_from_unknown': len(no_source_entries),
        'paid_from_entries': paid_from_entries,
        'paid_from_entries_shown': len(paid_from_entries),
        'money_accounts': money,
        'paid_from_options': paid_state['options'],
        'paid_from_defaults': paid_state['defaults'],
        'head_budgets': head_budget_items,
        'period': {'from': from_date, 'to': to_date},
        'recurring': {'due': rec.get('items', []), 'count': rec.get('count', 0)},
        'checks': checks,
    }


def quick_checks(conn):
    """Counts for the Overview reminder."""
    pending = sum(1 for m in accounting.mapping_preview(conn) if m['status'] != 'reviewed' and m['count'])
    defaults = accounting.paid_from_choices(conn)[1]
    unset = [row['name'] for row in conn.execute(
        'SELECT l.id,l.name FROM ledgers l WHERE EXISTS(SELECT 1 FROM expenses e WHERE e.ledger_id=l.id) ORDER BY l.rowid')
        if not defaults.get(row['id'])]
    data = accounting.ledger(conn, {})
    accts = {a['id']: a for a in accounting.accounts(conn, include_inactive=True)}
    _, budget_checks = _head_budget_items_checks(conn, data, accts)
    over = [c for c in budget_checks if c.get('key') == 'budget_over']
    near = [c for c in budget_checks if c.get('key') == 'budget_near']
    titles = [c['title'] for c in over[:2] + near[:2]]
    rec = recurring.checks(conn)
    rec_items = rec.get('items', [])
    rec_titles = ['Post ' + i['name'] + ' for ' + i['period_label'] + '?' for i in rec_items[:2]]
    return {'categories': pending, 'unset_registers': unset,
            'budget_over': len(over), 'budget_near': len(near), 'budget_messages': titles,
            'recurring_due': rec.get('count', 0), 'recurring_items': rec_items,
            'recurring_messages': rec_titles}
