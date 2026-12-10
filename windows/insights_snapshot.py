"""Read-only financial snapshots for the Android companion (issue #79).

This module does not implement accounting. It only composes the existing Windows 2.7.10
report functions (easyaccounting, payables, projectreport, accounting, cashbank) into a small
sealed response for a paired phone. Nothing here creates, edits or settles a register entry,
bill, payment or journal. Derived journal/mapping maintenance performed by the existing report
functions is Windows-authoritative and identical to opening the report on the desktop.

Imports are deliberately local: the test harness creates a fresh set of Windows modules for
every disposable database, so a snapshot must always use the current modules, not cached ones.
"""
import datetime

FORMAT = 1
VIEWS = ('hisab', 'udhaar', 'parties', 'party_detail', 'projects', 'stages', 'weekly')


def plain(value):
    """Make SQLite rows and nested report objects JSON-safe without changing values."""
    if hasattr(value, 'keys') and not isinstance(value, str):
        return {str(k): plain(v) for k, v in dict(value).items()}
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def ledgers(conn):
    return [dict(r) for r in conn.execute('SELECT id,name,type FROM ledgers ORDER BY rowid')]


def _flags(report):
    out = []
    for check in report.get('checks') or []:
        item = {k: check.get(k) for k in ('key', 'title', 'detail', 'count') if k in check}
        item['count'] = int(item.get('count') or 0)
        out.append(item)
    if not report.get('reconciles'):
        out.insert(0, {'key': 'reconciliation', 'count': 1,
                       'title': 'Windows totals do not yet reconcile',
                       'detail': 'The register and accounting totals differ. Figures are shown, but not marked verified.'})
    return out


def hisab(conn, body=None):
    import cashbank
    import easyaccounting
    import projectreport
    import store

    body = body or {}
    dfrom, dto = body.get('from') or None, body.get('to') or None
    report = easyaccounting.report(conn, dfrom, dto)
    accounts = []
    for account in report.get('money_accounts') or []:
        accounts.append({k: account.get(k) for k in ('id', 'code', 'name', 'balance')})
    for register in ledgers(conn):
        for account in (cashbank.accounts(conn, register['id']).get('items') or []):
            accounts.append({'id': account['id'], 'code': account.get('reference') or '',
                             'name': account.get('name') or account.get('account_type') or 'Cash/Bank',
                             'balance': account.get('balance'),
                             'register_id': register['id'], 'register': register['name'],
                             'needs_review': bool(account.get('needs_review'))})
    period_totals = {'expenses': 0, 'income': 0, 'advances': 0, 'net': 0, 'registers': []}
    if dfrom or dto:
        for register in ledgers(conn):
            part = projectreport.report(conn, register['id'], dfrom, dto)
            totals = part['totals']
            period_totals['expenses'] += totals['expenses']
            period_totals['income'] += totals['income']
            period_totals['advances'] += totals['advances']
            period_totals['net'] += totals['net']
            period_totals['registers'].append({'id': register['id'], 'name': register['name'],
                                               'expenses': totals['expenses'],
                                               'income': totals['income']})
    return {
        'period_totals': period_totals,
        'register_total': report.get('register_total'),
        'counted_total': report.get('counted_total'),
        'difference': report.get('difference'),
        'reconciles': bool(report.get('reconciles')),
        'entries': report.get('entries'),
        'spending_total': report.get('spending_total'),
        'asset_total': report.get('asset_total'),
        'income_total': report.get('income_total'),
        'unchecked_total': report.get('unchecked_total'),
        'unchecked_entries': report.get('unchecked_entries'),
        'paid_from_unknown': report.get('paid_from_unknown'),
        'owed_to_suppliers': report.get('owed_to_suppliers'),
        'open_bills': report.get('open_bills'),
        'money_accounts': accounts,
        'spending_heads': (report.get('spending_heads') or [])[:8],
        'registers': report.get('registers') or [],
        'period': report.get('period') or {},
        'flags': _flags(report),
    }


def udhaar(conn):
    import payables

    bills = []
    outstanding = 0
    unknown = 0
    for register in ledgers(conn):
        for bill in payables.bills(conn, register['id'])['items']:
            verified = bill['status'] in ('unpaid', 'partial', 'paid')
            if verified and bill['outstanding'] is not None:
                outstanding += bill['outstanding']
            else:
                unknown += 1
            bills.append({
                'id': bill['id'], 'register_id': register['id'], 'register': register['name'],
                'party': bill['party'], 'reference': bill['reference'],
                'description': bill['description'], 'invoice_date': bill['invoice_date'],
                'due_date': bill['due_date'], 'amount': bill['amount'],
                'paid': bill['paid'] if verified else None,
                'remaining': bill['outstanding'] if verified else None,
                'status': bill['status'], 'verified': verified,
                'archived': bool(bill['archived_at']),
            })
    bills.sort(key=lambda b: (b['invoice_date'], b['party'], b['id']), reverse=True)
    return {'bills': bills, 'total_outstanding': outstanding,
            'unknown_count': unknown, 'verified': unknown == 0}


def _row_key(row):
    return row.get('party_id') or row.get('party') or ''


def parties(conn):
    import accounting

    ledger = accounting.party_ledger(conn, {})
    known = {p['id']: p for p in accounting.parties(conn)}
    grouped = {}
    for row in ledger['rows']:
        key = _row_key(row)
        if not key:
            continue
        item = grouped.setdefault(key, {'id': key, 'name': row.get('party') or 'Unnamed party',
                                        'unresolved': 0, 'entries': 0})
        item['entries'] += 1
        if row.get('status') != 'reviewed':
            item['unresolved'] += 1
    for key, party in known.items():
        item = grouped.setdefault(key, {'id': key, 'name': party.get('name') or 'Unnamed party',
                                        'unresolved': 0, 'entries': 0})
        item['name'] = party.get('name') or item['name']
    items = []
    for key, item in grouped.items():
        items.append({**item, 'balance': ledger['balances'].get(key, 0),
                      'verified': item['unresolved'] == 0,
                      'registered': key in known})
    items.sort(key=lambda p: (p['name'], str(p['id'])))
    return {'parties': items, 'total_balance': sum(int(p['balance']) for p in items),
            'unknown_count': sum(1 for p in items if not p['verified'])}


def party_detail(conn, body):
    import accounting
    import store

    key = str(body.get('party_id') or body.get('party_key') or '')
    if not key:
        raise store.Invalid('Choose a party first.')
    registered = accounting.get_party(conn, key) if len(key) == 32 else None
    if registered:
        result = accounting.party_ledger(conn, {'party_id': key})
        name = registered.get('name') or 'Unnamed party'
    else:
        result = accounting.party_ledger(conn, {})
        rows = [r for r in result['rows'] if _row_key(r) == key]
        name = rows[-1].get('party') if rows else key
        result = {'party': None, 'opening': 0, 'closing': rows[-1]['running'] if rows else 0,
                  'rows': rows, 'balances': {key: rows[-1]['running'] if rows else 0},
                  'unresolved': sum(1 for r in rows if r.get('status') != 'reviewed')}
    rows = [{k: r.get(k) for k in ('date', 'reference', 'description', 'party', 'kind', 'amount',
                                   'balance', 'running', 'ledger', 'status', 'posted', 'source_id')}
            for r in result['rows']]
    return {'id': key, 'party': name, 'registered': bool(registered), 'opening': result['opening'],
            'closing': result['closing'], 'rows': rows,
            'unresolved': result['unresolved'], 'verified': result['unresolved'] == 0}


def projects(conn, body=None):
    import projectreport

    body = body or {}
    dfrom, dto = body.get('from') or None, body.get('to') or None
    items = []
    for register in ledgers(conn):
        report = projectreport.report(conn, register['id'], dfrom, dto)
        totals = report['totals']
        items.append({
            'id': register['id'], 'name': register['name'], 'type': register['type'],
            'expenses': totals['expenses'], 'income': totals['income'], 'net': totals['net'],
            'advances': totals['advances'], 'review_required': report['review_required'],
            'unclassified': report['unclassified'], 'unclassified_lines': report['unclassified_lines'],
            'expense_heads': (report.get('expenses') or [])[:8],
            'budget': (report.get('head_budgets') or {}).get('totals') or {},
            'verified': not report['review_required'] and not report['unclassified'],
            'from': report.get('from'), 'to': report.get('to'),
        })
    items.sort(key=lambda p: p['name'])
    return {'projects': items, 'total_expenses': sum(p['expenses'] for p in items),
            'total_income': sum(p['income'] for p in items),
            'unknown_count': sum(1 for p in items if not p['verified'])}


def stages(conn):
    """Stage Hisaab for the phone (2.9.x): each Plot's Construction Stock stage report, stock on hand and budget.
    The same figures the computer's Construction Stock and Plot budget show; nothing is written."""
    import construction_stock as cs
    import project_file

    order = [(s, sub) for s, subs in cs.STAGES.items() for sub in subs]
    rank = lambda r: (order.index((r['stage'], r['substage'])) if (r['stage'], r['substage']) in order else len(order),
                      r['stage'].casefold(), r['substage'].casefold())
    plots = []
    for register in ledgers(conn):
        if register['type'] != 'plot':
            continue
        st = cs.state(conn, register['id'])
        rows = sorted(st['report'], key=rank)
        report = [{'stage': r['stage'], 'substage': r['substage'], 'cost': r['known_cost'],
                   'unpriced_lines': r['unpriced_lines'], 'lines': len(r['lines']),
                   'breakdown': {k: v for k, v in r['breakdown'].items() if v},
                   'completed_on': r.get('completed_on'), 'quantities': r.get('quantities') or [],
                   'work_unit_costs': r.get('work_unit_costs') or []} for r in rows]
        stock = [{k: s.get(k) for k in ('item', 'unit', 'specification', 'available', 'reserved', 'free')}
                 for s in st['stock'] if str(s.get('available')) not in ('0', '0.000', '')]
        cur = st.get('current_stage') or {}
        budget = project_file.budget(conn, register['id'], heads=False)
        plots.append({
            'id': register['id'], 'name': register['name'],
            'current_stage': {'stage': cur.get('stage'), 'substage': cur.get('substage')} if cur.get('stage') else None,
            'stages': report, 'stage_cost': sum(r['cost'] for r in report),
            'rates': st['rate_summary'],
            'unpriced_lines': sum(r['unpriced_lines'] for r in report), 'stock': stock,
            'budget': {'target': budget['target'], 'actual': budget['actual'], 'remaining': budget['remaining'],
                       'used_percent': budget['used_percent'],
                       'items': [{k: i[k] for k in ('phase', 'budget', 'actual', 'committed')} for i in budget['items']
                                 if i['budget'] is not None or i['committed']]},
        })
    plots.sort(key=lambda p: p['name'].casefold())
    import budget_alerts
    return {'plots': plots, 'alerts': budget_alerts.alerts(conn)}


def build(conn, view, body, app_version, server_id, epoch, protocol):
    import store

    if view not in VIEWS:
        raise store.Invalid('Unknown insights view.')
    if view == 'hisab':
        data = hisab(conn, body)
    elif view == 'udhaar':
        data = udhaar(conn)
    elif view == 'parties':
        data = parties(conn)
    elif view == 'party_detail':
        data = party_detail(conn, body)
    elif view == 'stages':
        data = stages(conn)
    elif view == 'weekly':
        import weekly_report
        data = weekly_report.build(conn, back=(body or {}).get('back') or 0)
    else:
        data = projects(conn, body)
    return plain({
        'format': FORMAT, 'view': view, 'generated_at': store.now(),
        'as_of': datetime.date.today().isoformat(),
        'source': {'app_version': app_version, 'server_id': server_id,
                   'epoch': epoch, 'protocol': protocol},
        'data': data,
    })
