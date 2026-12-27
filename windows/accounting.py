"""Automatic Chart of Accounts, party master and reviewed accounting ledgers.

The registers remain the record of booked cash outflow. Accounting rows are
derived or posted as balanced journals; no cash, profit, revenue or balancing
entry is invented. Historical categories are only *proposed* mappings until a
person reviews them, and free-text party names never merge on name alone.
"""
from collections import defaultdict
from datetime import date
import hashlib
import json
import re
import sqlite3
from uuid import uuid4

import store


DEFAULT_ACCOUNTS = (
    # key, code, name, parent key, type, normal balance, grouping account
    ('assets', '1000', 'Assets', None, 'asset', 'debit', 1),
    ('cash', '1100', 'Cash & Bank', 'assets', 'asset', 'debit', 0),
    ('cash_in_hand', '1110', 'Cash in Hand', 'assets', 'asset', 'debit', 0),
    ('bank_account', '1120', 'Bank Account', 'assets', 'asset', 'debit', 0),
    ('plot_acquisition', '1200', 'Plot Acquisition', 'assets', 'asset', 'debit', 0),
    ('construction_wip', '1300', 'Construction in Progress', 'assets', 'asset', 'debit', 0),
    ('contractor_advances', '1400', 'Contractor Advances', 'assets', 'asset', 'debit', 0),
    ('receivables', '1500', 'Accounts Receivable', 'assets', 'asset', 'debit', 0),
    ('liabilities', '2000', 'Liabilities', None, 'liability', 'credit', 1),
    ('trade_payables', '2100', 'Supplier Payables', 'liabilities', 'liability', 'credit', 0),
    ('contractor_payables', '2200', 'Contractor Payables', 'liabilities', 'liability', 'credit', 0),
    ('equity', '3000', 'Equity / Owner Capital', None, 'equity', 'credit', 1),
    ('owner_capital', '3100', 'Owner Capital', 'equity', 'equity', 'credit', 0),
    ('owner_drawings', '3200', 'Owner Drawings', 'equity', 'equity', 'debit', 0),
    ('income', '4000', 'Income', None, 'income', 'credit', 1),
    ('other_income', '4100', 'Other Income (reviewed)', 'income', 'income', 'credit', 0),
    ('expenses', '5000', 'Expenses', None, 'expense', 'debit', 1),
    ('construction_material', '5100', 'Construction Material', 'expenses', 'expense', 'debit', 0),
    ('construction_labour', '5110', 'Construction Labour', 'expenses', 'expense', 'debit', 0),
    ('site_work', '5120', 'Excavation & Site Work', 'expenses', 'expense', 'debit', 0),
    ('government_fees', '5130', 'Government & Registry Fees', 'expenses', 'expense', 'debit', 0),
    ('professional_fees', '5140', 'Professional Fees', 'expenses', 'expense', 'debit', 0),
    ('construction_utilities', '5150', 'Construction Utilities', 'expenses', 'expense', 'debit', 0),
    ('construction_other', '5160', 'Construction Other', 'expenses', 'expense', 'debit', 0),
    ('household', '5200', 'Household & Groceries', 'expenses', 'expense', 'debit', 0),
    ('salary_education', '5210', 'Salary & Education', 'expenses', 'expense', 'debit', 0),
    ('medical_personal', '5220', 'Medical & Personal', 'expenses', 'expense', 'debit', 0),
    ('general_utilities', '5230', 'Utilities & Transport', 'expenses', 'expense', 'debit', 0),
    ('general_other', '5240', 'General Miscellaneous', 'expenses', 'expense', 'debit', 0),
    ('review', '9000', 'Reconciliation & Review', None, 'asset', 'debit', 1),
    ('unresolved_source', '9100', 'Unresolved Payment Source', 'review', 'asset', 'debit', 0),
    ('unresolved_classification', '9200', 'Unreviewed Classification', 'review', 'asset', 'debit', 0),
  ('opening_balance_offset', '9300', 'Opening Balance Offset (reviewed)', 'review', 'asset', 'debit', 0),
)

CATEGORY_ACCOUNTS = {
    ('plot', 'Material', ''): 'construction_material',
    ('plot', 'Labour', ''): 'construction_labour',
    ('plot', 'Excavation', ''): 'site_work',
    ('plot', 'Government Fees', ''): 'government_fees',
    ('plot', 'Registry', ''): 'government_fees',
    ('plot', 'Professional Fees', ''): 'professional_fees',
    ('plot', 'Utilities', ''): 'construction_utilities',
    ('plot', 'Water', ''): 'construction_utilities',
    ('plot', 'Security', ''): 'construction_other',
    ('plot', 'Transport', ''): 'construction_other',
    ('plot', 'Machinery', ''): 'construction_other',
    ('plot', 'Office', ''): 'construction_other',
    ('plot', 'Miscellaneous', ''): 'construction_other',
    ('general', 'Household', ''): 'household',
    ('general', 'Groceries', ''): 'household',
    ('general', 'Food', ''): 'household',
    ('general', 'Salary', ''): 'salary_education',
    ('general', 'Education', ''): 'salary_education',
    ('general', 'Hostel', ''): 'salary_education',
    ('general', 'Medical', ''): 'medical_personal',
    ('general', 'Personal', ''): 'medical_personal',
    ('general', 'Utilities', ''): 'general_utilities',
    ('general', 'Transport', ''): 'general_utilities',
    ('general', 'Maintenance', ''): 'general_other',
    ('general', 'Miscellaneous', ''): 'general_other',
}

ACCOUNT_TYPES = ('asset', 'liability', 'equity', 'income', 'expense')
NORMAL_BALANCES = ('debit', 'credit')
PARTY_KINDS = ('supplier', 'contractor', 'customer', 'owner', 'other')


def install(c):
    """Create every accounting table. Safe to call repeatedly and on old books."""
    c.execute("CREATE TABLE IF NOT EXISTS accounts("
              "id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,"
              " parent_id TEXT, account_type TEXT NOT NULL, normal_balance TEXT NOT NULL,"
              " grouping INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,"
              " builtin INTEGER NOT NULL DEFAULT 0, system_key TEXT UNIQUE,"
              " created_at TEXT NOT NULL, updated_at TEXT, sort_order INTEGER NOT NULL DEFAULT 0)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_accounts_parent ON accounts(parent_id,sort_order)")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_accounts_name ON accounts(ifnull(parent_id,''),name COLLATE NOCASE)")
    c.execute("CREATE TABLE IF NOT EXISTS parties("
              "id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,"
              " kind TEXT NOT NULL DEFAULT 'supplier', contact TEXT DEFAULT '', mobile TEXT DEFAULT '',"
              " whatsapp TEXT DEFAULT '', market TEXT DEFAULT '', address TEXT DEFAULT '',"
              " notes TEXT DEFAULT '', active INTEGER NOT NULL DEFAULT 1,"
              " created_at TEXT NOT NULL, updated_at TEXT)")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_party_identity ON parties(kind,name COLLATE NOCASE,contact,mobile)")
    c.execute("CREATE TABLE IF NOT EXISTS party_mappings("
              "id TEXT PRIMARY KEY, source_kind TEXT NOT NULL, source_value TEXT NOT NULL,"
              " party_id TEXT, fingerprint TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'proposed',"
              " created_at TEXT NOT NULL, reviewed_at TEXT,"
              " UNIQUE(source_kind,source_value))")
    c.execute("CREATE INDEX IF NOT EXISTS idx_party_mappings_party ON party_mappings(party_id)")
    c.execute("CREATE TABLE IF NOT EXISTS account_mappings("
              "id TEXT PRIMARY KEY, source_kind TEXT NOT NULL, scope TEXT NOT NULL DEFAULT '',"
              " source_value TEXT NOT NULL, account_id TEXT, fingerprint TEXT NOT NULL DEFAULT '',"
              " status TEXT NOT NULL DEFAULT 'proposed', created_at TEXT NOT NULL, reviewed_at TEXT,"
              " UNIQUE(source_kind,scope,source_value))")
    c.execute("CREATE INDEX IF NOT EXISTS idx_account_mappings_account ON account_mappings(account_id)")
    c.execute("CREATE TABLE IF NOT EXISTS journals("
              "id TEXT PRIMARY KEY, source_kind TEXT NOT NULL, source_id TEXT NOT NULL,"
              " source_date TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',"
              " ledger_id TEXT, party_id TEXT, op_id TEXT UNIQUE, digest TEXT NOT NULL,"
              " needs_review INTEGER NOT NULL DEFAULT 0, backfilled INTEGER NOT NULL DEFAULT 0,"
              " reversal_of TEXT, created_at TEXT NOT NULL,"
              " UNIQUE(source_kind,source_id))")
    c.execute("CREATE INDEX IF NOT EXISTS idx_journals_date ON journals(source_date,ledger_id)")
    c.execute("CREATE TABLE IF NOT EXISTS journal_lines("
              "id TEXT PRIMARY KEY, journal_id TEXT NOT NULL REFERENCES journals(id),"
              " account_id TEXT NOT NULL, debit INTEGER NOT NULL DEFAULT 0,"
              " credit INTEGER NOT NULL DEFAULT 0, narration TEXT DEFAULT '')")
    c.execute("CREATE INDEX IF NOT EXISTS idx_journal_lines_account ON journal_lines(account_id,journal_id)")
    c.execute("CREATE TABLE IF NOT EXISTS accounting_operations("
              "id TEXT PRIMARY KEY, digest TEXT NOT NULL, result TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS advances("
              "id TEXT PRIMARY KEY, expense_id TEXT, party_id TEXT, ledger_id TEXT NOT NULL,"
              " date TEXT NOT NULL, description TEXT NOT NULL, amount INTEGER NOT NULL,"
              " payment_account_id TEXT, reverses_id TEXT, created_at TEXT NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_advances_party ON advances(party_id,date)")
    c.execute("CREATE TABLE IF NOT EXISTS opening_balances("
              "id TEXT PRIMARY KEY, account_id TEXT NOT NULL, effective_date TEXT NOT NULL,"
              " side TEXT NOT NULL, amount INTEGER NOT NULL, note TEXT DEFAULT '',"
              " journal_id TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,"
              " reviewed_at TEXT NOT NULL, reviewed_by TEXT DEFAULT '', created_at TEXT NOT NULL,"
              " UNIQUE(account_id,revision))")
    c.execute("CREATE INDEX IF NOT EXISTS idx_opening_balances_account ON opening_balances(account_id,revision)")


def stable_id(kind, key):
    """Deterministic identity for generated defaults and derived journals."""
    return hashlib.sha256((kind + '\0' + str(key)).encode()).hexdigest()[:32]


def normalize(value):
    return ' '.join(str(value or '').split()).casefold()


def identifier(value, label, pattern=r'[0-9a-f]{32}'):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise store.Invalid(f'Choose a valid “{label}”.')
    return value


def text(value, limit, label, required=False):
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        raise store.Invalid(f'Enter a valid “{label}”.')
    return ' '.join(value.split())


def day(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise store.Invalid(f'Enter a valid “{label}”.')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise store.Invalid(f'Enter a valid “{label}”.') from None


def amount(value, label, positive=True):
    if type(value) is not int or (positive and value <= 0) or abs(value) > store.MAX_AMOUNT:
        raise store.Invalid(f'Enter a valid “{label}”.')
    return value


def replay_operation(c, data, action, create):
    """Return a prior result for an identical retry; reject a reused op ID."""
    if not isinstance(data, dict):
        raise store.Invalid('Enter valid details.')
    op_id = identifier(data.get('op_id'), 'operation ID')
    body = {key: value for key, value in data.items() if key != 'op_id'}
    digest = hashlib.sha256(json.dumps([action, body], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    prior = c.execute('SELECT * FROM accounting_operations WHERE id=?', (op_id,)).fetchone()
    if prior:
        if prior['digest'] != digest:
            raise store.Invalid('This operation ID was used for different details.')
        return json.loads(prior['result']), True
    result = create()
    c.execute('INSERT INTO accounting_operations(id,digest,result) VALUES (?,?,?)',
              (op_id, digest, json.dumps(result, ensure_ascii=False)))
    return result, False


def get_account(c, aid):
    cache = getattr(c, '_acct_cache', None)
    if cache is not None:
        return cache['accounts_by_id'].get(aid)
    row = c.execute('SELECT * FROM accounts WHERE id=?', (aid,)).fetchone()
    return dict(row) if row else None


def account_by_key(c, key):
    cache = getattr(c, '_acct_cache', None)
    if cache is not None:
        return cache['accounts_by_key'].get(key)
    row = c.execute('SELECT * FROM accounts WHERE system_key=?', (key,)).fetchone()
    return dict(row) if row else None


def ensure_defaults(c):
    """Idempotent default Chart of Accounts; rename never changes id or code."""
    ids = {}
    for key, code, name, parent, typ, normal, grouping in DEFAULT_ACCOUNTS:
        parent_id = ids.get(parent) if parent else None
        aid = stable_id('account', key)
        ids[key] = aid
        c.execute('INSERT OR IGNORE INTO accounts(id,code,name,parent_id,account_type,normal_balance,grouping,'
                  'active,builtin,system_key,created_at,updated_at,sort_order)'
                  ' VALUES (?,?,?,?,?,?,?,1,1,?,?,?,?)',
                  (aid, code, name, parent_id, typ, normal, grouping, key, store.now(), store.now(),
                   DEFAULT_ACCOUNTS.index((key, code, name, parent, typ, normal, grouping)) * 10))
    return len(ids)


def next_child_code(c, parent):
    """Generate a code from the parent. Never reuse a code already assigned."""
    code = parent['code']
    if re.fullmatch(r'\d{4}', code) and code.endswith('00'):
        base, width, prefix = code[:-2], 2, code[:-2]
    else:
        base, width, prefix = '', 2, code + '.'
    pattern = prefix + ('%' if width == 2 else '%')
    rows = [row[0] for row in c.execute('SELECT code FROM accounts WHERE code LIKE ?', (pattern,))]
    used = set()
    for value in rows:
        suffix = value[len(prefix):]
        if suffix.isdigit() or (width == 2 and len(suffix) == 2 and suffix.isdigit()):
            used.add(int(suffix))
    n = 1
    while n in used or c.execute('SELECT 1 FROM accounts WHERE code=?', (prefix + f'{n:0{width}d}',)).fetchone():
        n += 1
    return prefix + f'{n:0{width}d}'


def accounts(c, include_inactive=True):
    rows = [dict(r) for r in c.execute('SELECT * FROM accounts ORDER BY code,sort_order,name')]
    names = {r['id']: r['name'] for r in rows}
    for row in rows:
        row['parent_name'] = names.get(row['parent_id'], '')
    if not include_inactive:
        rows = [r for r in rows if r['active']]
    return rows


def get_party(c, pid):
    cache = getattr(c, '_acct_cache', None)
    if cache is not None:
        return cache['parties_by_id'].get(pid)
    row = c.execute('SELECT * FROM parties WHERE id=?', (pid,)).fetchone()
    return dict(row) if row else None


def party_from_text(c, value, kind=None, create_proposal=True):
    """Resolve a reviewed mapping only; never merge parties by name alone."""
    key = normalize(value)
    if not key:
        return None, 'unresolved'
    cache = getattr(c, '_acct_cache', None)
    if cache is not None and not create_proposal:
        row = cache['party_mappings'].get(('party_name', key))
        if row and row['status'] == 'reviewed' and cache['parties_by_id'].get(row['party_id']):
            return row['party_id'], 'reviewed'
        return (None, row['status']) if row else (None, 'unresolved')
    row = c.execute("SELECT * FROM party_mappings WHERE source_kind='party_name' AND source_value=?", (key,)).fetchone()
    if row and row['status'] == 'reviewed' and get_party(c, row['party_id']):
        return row['party_id'], 'reviewed'
    if row:
        return None, row['status']
    if create_proposal:
        matches = [dict(r) for r in c.execute(
            'SELECT * FROM parties WHERE lower(name)=? AND active=1' + (' AND kind=?' if kind else ''),
            (key, kind) if kind else (key,))]
        status = 'proposed' if matches and len(matches) == 1 else 'unresolved'
        candidate = matches[0]['id'] if len(matches) == 1 else None
        c.execute('INSERT INTO party_mappings(id,source_kind,source_value,party_id,fingerprint,status,created_at)'
                  ' VALUES (?,?,?,?,?,?,?) ON CONFLICT(source_kind,source_value) DO NOTHING',
                  (uuid4().hex, 'party_name', key, candidate, candidate or '', status, store.now()))
        row = c.execute("SELECT * FROM party_mappings WHERE source_kind='party_name' AND source_value=?", (key,)).fetchone()
        if row and row['status'] == 'reviewed' and get_party(c, row['party_id']):
            return row['party_id'], 'reviewed'
        # A name match is only a proposal. Never attach a party to a financial
        # event until a person explicitly reviews the mapping.
        return None, (row['status'] if row else status)
    return None, 'unresolved'


def parties(c, include_inactive=True):
    rows = [dict(r) for r in c.execute('SELECT * FROM parties ORDER BY code,name')]
    return rows if include_inactive else [r for r in rows if r['active']]


def create_account(c, data, source='desktop'):
    if not isinstance(data, dict):
        raise store.Invalid('Enter valid account details.')
    name = text(data.get('name'), 120, 'account name', True)
    typ = data.get('account_type')
    if typ not in ACCOUNT_TYPES:
        raise store.Invalid('Choose a valid account type.')
    normal = data.get('normal_balance') or ('debit' if typ in ('asset', 'expense') else 'credit')
    if normal not in NORMAL_BALANCES:
        raise store.Invalid('Choose a valid normal balance.')
    parent_id = data.get('parent_id') or None
    parent = get_account(c, parent_id) if parent_id else None
    if parent_id and not parent:
        raise store.Invalid('Choose a valid parent account.')
    if parent and not parent['grouping']:
        raise store.Invalid('Only a grouping account can have child accounts.')
    grouping = data.get('grouping', 0 if parent else 1)
    if not isinstance(grouping, bool) and grouping not in (0, 1):
        raise store.Invalid('Choose a valid account role.')
    grouping = 1 if grouping in (True, 1) else 0
    aid = uuid4().hex
    code = next_child_code(c, parent) if parent else data.get('code') or next_child_code(c, {'code': '5000'})
    if not isinstance(code, str) or not re.fullmatch(r'[A-Za-z0-9.]{1,30}', code):
        raise store.Invalid('That account code is not valid.')
    now = store.now()
    try:
        c.execute('INSERT INTO accounts(id,code,name,parent_id,account_type,normal_balance,grouping,active,'
                  'builtin,system_key,created_at,updated_at,sort_order) VALUES (?,?,?,?,?,?,?,1,0,NULL,?,?,?)',
                  (aid, code, name, parent_id, typ, normal, grouping, now, now,
                   int(data.get('sort_order') or 0)))
    except sqlite3.IntegrityError:
        raise store.Invalid('An account with that name or code already exists.') from None
    store.hist(c, 'create', 'account', aid, None, f'Account “{name}” created ({code})', after=get_account(c, aid), source=source)
    return {'id': aid, 'code': code, 'grouping': grouping}


def update_account(c, aid, data, source='desktop'):
    """Rename or change active state only. Code and identity are immutable."""
    row = get_account(c, aid)
    if not row:
        raise store.Invalid('Account not found.')
    name = text(data.get('name', row['name']), 120, 'account name', True)
    active = data.get('active', row['active'])
    if not isinstance(active, bool) and active not in (0, 1):
        raise store.Invalid('Choose a valid account state.')
    active = 1 if active in (True, 1) else 0
    if row['builtin'] and not row['active'] and active:
        pass  # reactivating a default is allowed
    try:
        c.execute('UPDATE accounts SET name=?,active=?,updated_at=? WHERE id=?', (name, active, store.now(), aid))
    except sqlite3.IntegrityError:
        raise store.Invalid('An account with that name already exists at this level.') from None
    store.hist(c, 'update', 'account', aid, None, f'Account “{name}” updated', before=row,
               after=get_account(c, aid), source=source)
    return get_account(c, aid)


def create_party(c, data, source='desktop'):
    if not isinstance(data, dict):
        raise store.Invalid('Enter valid party details.')
    name = text(data.get('name'), 150, 'party name', True)
    kind = data.get('kind', 'supplier')
    if kind not in PARTY_KINDS:
        raise store.Invalid('Choose a valid party type.')
    details = {field: text(data.get(field) or '', limit, field) for field, limit in
               (('contact', 150), ('mobile', 60), ('whatsapp', 60), ('market', 200), ('address', 500), ('notes', 2000))}
    key = normalize(name)
    exact = c.execute('SELECT 1 FROM parties WHERE kind=? AND lower(name)=? AND contact=? AND mobile=?',
                      (kind, key, details['contact'], details['mobile'])).fetchone()
    if exact:
        raise store.Invalid('This party is already in the party master.')
    next_number = 1
    for value, in c.execute("SELECT code FROM parties WHERE code LIKE 'P%'"):
        if value[1:].isdigit():
            next_number = max(next_number, int(value[1:]) + 1)
    pid = uuid4().hex
    now = store.now()
    try:
        c.execute('INSERT INTO parties(id,code,name,kind,contact,mobile,whatsapp,market,address,notes,active,created_at,updated_at)'
                  ' VALUES (?,?,?,?,?,?,?,?,?,?,1,?,?)',
                  (pid, f'P{next_number:04d}', name, kind, details['contact'], details['mobile'], details['whatsapp'],
                   details['market'], details['address'], details['notes'], now, now))
    except sqlite3.IntegrityError:
        raise store.Invalid('This party could not be created. Check the details and try again.') from None
    possible = bool(c.execute('SELECT 1 FROM parties WHERE kind=? AND lower(name)=? AND id<>?', (kind, key, pid)).fetchone())
    store.hist(c, 'create', 'party', pid, None, f'Party “{name}” created', after=get_party(c, pid), source=source)
    return {'id': pid, 'code': f'P{next_number:04d}', 'possible_duplicate': possible}


def update_party(c, pid, data, source='desktop'):
    row = get_party(c, pid)
    if not row:
        raise store.Invalid('Party not found.')
    name = text(data.get('name', row['name']), 150, 'party name', True)
    kind = data.get('kind', row['kind'])
    if kind not in PARTY_KINDS:
        raise store.Invalid('Choose a valid party type.')
    details = {field: text(data.get(field, row[field]) or '', limit, field) for field, limit in
               (('contact', 150), ('mobile', 60), ('whatsapp', 60), ('market', 200), ('address', 500), ('notes', 2000))}
    active = data.get('active', row['active'])
    if active not in (True, False, 0, 1):
        raise store.Invalid('Choose a valid party state.')
    active = 1 if active in (True, 1) else 0
    try:
        c.execute('UPDATE parties SET name=?,kind=?,contact=?,mobile=?,whatsapp=?,market=?,address=?,notes=?,'
                  'active=?,updated_at=? WHERE id=?',
                  (name, kind, details['contact'], details['mobile'], details['whatsapp'], details['market'],
                   details['address'], details['notes'], active, store.now(), pid))
    except sqlite3.IntegrityError:
        raise store.Invalid('This party already exists with those exact details.') from None
    store.hist(c, 'update', 'party', pid, None, f'Party “{name}” updated', before=row,
               after=get_party(c, pid), source=source)
    return get_party(c, pid)


def link_party(c, data, source='desktop'):
    """Explicit human-reviewed link from a saved free-text name to one party."""
    value = normalize(data.get('source_value'))
    pid = identifier(data.get('party_id'), 'party')
    if not value or not get_party(c, pid):
        raise store.Invalid('Choose a party and a saved name to review.')
    now = store.now()
    c.execute('INSERT INTO party_mappings(id,source_kind,source_value,party_id,fingerprint,status,created_at,reviewed_at)'
              ' VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(source_kind,source_value) DO UPDATE SET'
              ' party_id=excluded.party_id,fingerprint=excluded.fingerprint,status=excluded.status,reviewed_at=excluded.reviewed_at',
              (uuid4().hex, 'party_name', value, pid, pid, 'reviewed', now, now))
    store.hist(c, 'update', 'party_mapping', value, None, 'Free-text party name reviewed', after={'party_id': pid}, source=source)
    return {'source_value': value, 'party_id': pid, 'status': 'reviewed'}


def proposed_account_key(scope, category, subcategory, plot_acquisition=False):
    if scope == 'plot' and plot_acquisition:
        return 'plot_acquisition'
    key = (scope, category or '', '')
    if key in CATEGORY_ACCOUNTS:
        return CATEGORY_ACCOUNTS[key]
    if subcategory:
        sub = (scope, subcategory, '')
        if sub in CATEGORY_ACCOUNTS:
            return CATEGORY_ACCOUNTS[sub]
    return 'construction_other' if scope == 'plot' else 'general_other'


def mapping_key(source_kind, scope, value):
    return hashlib.sha256((source_kind + '\0' + scope + '\0' + str(value)).encode()).hexdigest()[:32]


def mapping_status(c, source_kind, scope, value):
    cache = getattr(c, '_acct_cache', None)
    if cache is not None:
        return cache['account_mappings'].get((source_kind, scope, value))
    row = c.execute('SELECT * FROM account_mappings WHERE source_kind=? AND scope=? AND source_value=?',
                    (source_kind, scope, value)).fetchone()
    return dict(row) if row else None


def ensure_account_mappings(c):
    """Propose mappings from existing heads without changing any stored entry."""
    groups = {}
    for row in c.execute("SELECT l.type scope,e.category,e.subcategory,"
                         " CASE WHEN am.key IS NOT NULL THEN 1 ELSE 0 END flagged,"
                         " count(*) n FROM expenses e JOIN ledgers l ON l.id=e.ledger_id"
                         " LEFT JOIN app_meta am ON am.key='plot_acquisition:'||e.id AND am.value='true'"
                         " GROUP BY l.type,e.category,e.subcategory,flagged"):
        scope, category, subcategory = row['scope'], row['category'] or '', row['subcategory'] or ''
        flagged = bool(row['flagged'])
        value = json.dumps([category, subcategory, flagged], ensure_ascii=False)
        groups[(scope, value)] = (row['n'], category, subcategory, flagged)
    for (scope, value), (count, category, subcategory, acquisition) in groups.items():
        if mapping_status(c, 'category', scope, value):
            continue
        key = proposed_account_key(scope, category, subcategory, acquisition)
        account = account_by_key(c, key)
        c.execute('INSERT INTO account_mappings(id,source_kind,scope,source_value,account_id,fingerprint,status,created_at)'
                  ' VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(source_kind,scope,source_value) DO NOTHING',
                  (mapping_key('category', scope, value), 'category', scope, value, account['id'] if account else None,
                   key, 'proposed', store.now()))
    return len(groups)


def review_mapping(c, data, source='desktop'):
    kind = data.get('source_kind', 'category')
    if kind not in ('category', 'bill', 'invoice', 'credit', 'cash_account'):
        raise store.Invalid('Choose a valid mapping type.')
    scope = str(data.get('scope') or '')
    value = str(data.get('source_value') or '')
    aid = identifier(data.get('account_id'), 'posting account')
    account = get_account(c, aid)
    if not account or account['grouping'] or not account['active']:
        raise store.Invalid('Choose an active posting account.')
    now = store.now()
    c.execute('INSERT INTO account_mappings(id,source_kind,scope,source_value,account_id,fingerprint,status,created_at,reviewed_at)'
              ' VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(source_kind,scope,source_value) DO UPDATE SET'
              ' account_id=excluded.account_id,fingerprint=excluded.fingerprint,status=excluded.status,reviewed_at=excluded.reviewed_at',
              (mapping_key(kind, scope, value), kind, scope, value, aid, account['system_key'] or aid, 'reviewed', now, now))
    store.hist(c, 'update', 'account_mapping', value, None, 'Historical classification reviewed',
               after={'account_id': aid, 'account': account['name']}, source=source)
    return {'source_kind': kind, 'scope': scope, 'source_value': value, 'account_id': aid, 'status': 'reviewed'}


def accept_expense_head(c, expense, account_id, source):
    """Approve a displayed suggestion without replacing an existing review."""
    scope = store.get_ledger(c, expense['ledger_id'])['type']
    category, subcategory = expense['category'], expense['subcategory'] or ''
    acquisition = bool(expense.get('plot_acquisition'))
    value = json.dumps([category, subcategory, acquisition], ensure_ascii=False)
    mapping = mapping_status(c, 'category', scope, value)
    if mapping and mapping['status'] == 'reviewed' and mapping['account_id'] == account_id:
        return
    suggested = (get_account(c, mapping['account_id']) if mapping else
                 account_by_key(c, proposed_account_key(scope, category, subcategory, acquisition)))
    if ((mapping and mapping['status'] == 'reviewed') or not suggested or
            not suggested['active'] or suggested['grouping'] or suggested['id'] != account_id):
        raise store.Invalid('This head suggestion changed. Reopen the entry form to see the current suggestion.')
    review_mapping(c, {'scope': scope, 'source_value': value, 'account_id': account_id}, source)


def mapping_preview(c):
    ensure_account_mappings(c)
    out = []
    for row in c.execute("SELECT * FROM account_mappings WHERE source_kind='category' ORDER BY scope,source_value"):
        mapping = dict(row)
        try:
            category, subcategory, acquisition = json.loads(mapping['source_value'])
        except Exception:
            category, subcategory, acquisition = '', '', False
        count = c.execute("SELECT count(*) FROM expenses e JOIN ledgers l ON l.id=e.ledger_id"
                          " WHERE l.type=? AND ifnull(e.category,'')=? AND ifnull(e.subcategory,'')=?"
                          + (" AND EXISTS(SELECT 1 FROM app_meta WHERE key='plot_acquisition:'||e.id AND value='true')"
                             if acquisition else
                             " AND NOT EXISTS(SELECT 1 FROM app_meta WHERE key='plot_acquisition:'||e.id AND value='true')"),
                          (mapping['scope'], category, subcategory)).fetchone()[0]
        account = get_account(c, mapping['account_id']) if mapping['account_id'] else None
        out.append({**mapping, 'category': category, 'subcategory': subcategory,
                    'plot_acquisition': acquisition, 'count': count,
                    'account_name': account['name'] if account else 'Unreviewed classification'})
    return out


def resolve_expense_account(c, expense):
    cache = getattr(c, '_acct_cache', None)
    led = (cache['ledgers_by_id'].get(expense['ledger_id']) if cache else store.get_ledger(c, expense['ledger_id']))
    scope = led['type'] if led else 'general'
    acquisition = bool(expense.get('plot_acquisition'))
    value = json.dumps([expense.get('category') or '', expense.get('subcategory') or '', acquisition], ensure_ascii=False)
    row = mapping_status(c, 'category', scope, value)
    if row and row['status'] == 'reviewed' and row['account_id'] and get_account(c, row['account_id']):
        return row['account_id'], False
    account = account_by_key(c, 'unresolved_classification')
    return (account['id'] if account else None), True


# --- "Paid from" (cash / bank) for register entries -------------------------
# The owner's explicit choice, per entry or as a register default. It only
# decides which money account the derived ledger row credits; the stored entry
# (amount, voucher, dates, timestamps) never changes. Without a choice the
# entry stays on 9100 Unresolved Payment Source; nothing is inferred.
PAID_FROM_PREFIX = 'expense_paid_from:'
PAID_DEFAULT_PREFIX = 'register_paid_from:'
NOT_MONEY_KEYS = {'assets', 'plot_acquisition', 'construction_wip', 'contractor_advances', 'receivables',
                  'review', 'unresolved_source', 'unresolved_classification', 'opening_balance_offset'}


def paid_from_options(c):
    """Active posting asset accounts that can hold money (cash in hand, bank accounts)."""
    return [a for a in accounts(c, include_inactive=False)
            if a['account_type'] == 'asset' and not a['grouping'] and (a['system_key'] or '') not in NOT_MONEY_KEYS]


def paid_from_choices(c):
    """({expense_id: account_id}, {ledger_id: account_id}) from the owner's saved choices."""
    cache = getattr(c, '_acct_cache', None)
    if cache is not None:
        return cache['paid_explicit'], cache['paid_defaults']
    def load(prefix):
        out = {}
        for key, value in c.execute('SELECT key,value FROM app_meta WHERE key GLOB ?', (prefix + '*',)):
            try:
                out[key[len(prefix):]] = json.loads(value)
            except Exception:
                continue
        return out
    return load(PAID_FROM_PREFIX), load(PAID_DEFAULT_PREFIX)


def _paid_account(c, account_id):
    if not account_id:
        return None
    if account_id not in {a['id'] for a in paid_from_options(c)}:
        raise store.Invalid('Choose a cash or bank account.')
    return get_account(c, account_id)


def set_paid_from(c, expense_ids, account_id, source='desktop'):
    """Set (or clear with an empty account) the money account for specific entries."""
    if not isinstance(expense_ids, list) or not expense_ids or len(expense_ids) > 5000:
        raise store.Invalid('Choose the entries to update.')
    account = _paid_account(c, account_id)
    changed = 0
    for eid in expense_ids:
        expense = store.get_expense(c, str(eid))
        if not expense:
            raise store.Invalid('An entry was not found. Refresh and try again.')
        key = PAID_FROM_PREFIX + expense['id']
        before = store.get_meta(c, key)
        after = account['id'] if account else None
        if before == after:
            continue
        if after:
            store.set_meta(c, key, after)
        else:
            c.execute('DELETE FROM app_meta WHERE key=?', (key,))
        store.hist(c, 'update', 'paid_from', expense['id'], expense['ledger_id'],
                   'Paid from: ' + (account['name'] if account else 'register default'),
                   before={'account_id': before}, after={'account_id': after}, source=source)
        changed += 1
    return {'changed': changed, 'account_id': account['id'] if account else None}


def set_register_paid_from(c, ledger_id, account_id, source='desktop'):
    """Register default: entries without their own choice count as paid from this account."""
    register = store.get_ledger(c, str(ledger_id or ''))
    if not register:
        raise store.Invalid('Register not found.')
    account = _paid_account(c, account_id)
    key = PAID_DEFAULT_PREFIX + register['id']
    before = store.get_meta(c, key)
    if account:
        store.set_meta(c, key, account['id'])
    else:
        c.execute('DELETE FROM app_meta WHERE key=?', (key,))
    store.hist(c, 'update', 'paid_from', register['id'], register['id'],
               'Register paid from: ' + (account['name'] if account else 'not set'),
               before={'account_id': before}, after={'account_id': account['id'] if account else None}, source=source)
    return {'ledger_id': register['id'], 'account_id': account['id'] if account else None}


def create_money_account(c, data, source='desktop'):
    """Add a cash or bank account under Assets so it can be chosen as Paid from."""
    name = text(data.get('name'), 120, 'account name', True)
    parent = account_by_key(c, 'assets')
    return create_account(c, {'name': name, 'account_type': 'asset', 'parent_id': parent['id'] if parent else None,
                              'grouping': 0}, source)


def paid_from_state(c):
    ensure_defaults(c)
    explicit, defaults = paid_from_choices(c)
    return {'options': [{'id': a['id'], 'code': a['code'], 'name': a['name']} for a in paid_from_options(c)],
            'defaults': defaults, 'entries': explicit}


def journal_digest(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def post_journal(c, source_kind, source_id, source_date, description, ledger_id, party_id,
                 lines, op_id=None, needs_review=0, reversal_of=None, backfilled=0, source='desktop'):
    """Insert one balanced, replay-safe journal with stable source identity."""
    if not lines:
        return None
    debit = sum(int(row.get('debit') or 0) for row in lines)
    credit = sum(int(row.get('credit') or 0) for row in lines)
    if debit != credit or debit <= 0:
        raise store.Invalid('A posting must balance before it can be committed.')
    jid = stable_id('journal', source_kind + ':' + source_id)
    digest = journal_digest({'source_kind': source_kind, 'source_id': source_id, 'lines': lines,
                             'date': source_date, 'reversal_of': reversal_of})
    existing = c.execute('SELECT * FROM journals WHERE source_kind=? AND source_id=?', (source_kind, source_id)).fetchone()
    if existing:
        if existing['digest'] != digest:
            raise store.Invalid('This source was already posted with different amounts.')
        return dict(existing)
    try:
        c.execute('INSERT INTO journals(id,source_kind,source_id,source_date,description,ledger_id,party_id,'
                  'op_id,digest,needs_review,backfilled,reversal_of,created_at)'
                  ' VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                  (jid, source_kind, source_id, source_date, description, ledger_id, party_id, op_id,
                   digest, 1 if needs_review else 0, 1 if backfilled else 0, reversal_of, store.now()))
    except sqlite3.IntegrityError:
        row = c.execute('SELECT * FROM journals WHERE source_kind=? AND source_id=?', (source_kind, source_id)).fetchone()
        if row and row['digest'] == digest:
            return dict(row)
        raise store.Invalid('This financial event is already posted.') from None
    for index, line in enumerate(lines):
        c.execute('INSERT INTO journal_lines(id,journal_id,account_id,debit,credit,narration) VALUES (?,?,?,?,?,?)',
                  (stable_id('journal-line', jid + ':' + str(index)), jid, line['account_id'],
                   int(line.get('debit') or 0), int(line.get('credit') or 0), line.get('narration') or ''))
    if op_id:
        try:
            c.execute('INSERT INTO accounting_operations(id,digest,result) VALUES (?,?,?)',
                      (op_id, digest, json.dumps({'journal_id': jid})))
        except sqlite3.IntegrityError:
            prior = c.execute('SELECT * FROM accounting_operations WHERE id=?', (op_id,)).fetchone()
            if not prior or prior['digest'] != digest:
                raise store.Invalid('This operation ID was used for different details.') from None
    store.hist(c, 'create', 'journal', jid, ledger_id, f'Journal posted: {description}',
               after={'lines': lines, 'source': source_kind, 'source_id': source_id},
               batch=op_id, source=source)
    return {'id': jid, 'digest': digest}


def reviewed_bill_account(c, bill):
    row = mapping_status(c, 'bill', bill['ledger_id'], bill['id'])
    if row and row['status'] == 'reviewed' and row['account_id'] and get_account(c, row['account_id']):
        return row['account_id'], False
    led = store.get_ledger(c, bill['ledger_id'])
    key = 'construction_wip' if led and led['type'] == 'plot' else 'general_other'
    account = account_by_key(c, key)
    return (account['id'] if account else None), True


def reviewed_payable_account(c, party_id):
    party = get_party(c, party_id) if party_id else None
    key = 'contractor_payables' if party and party['kind'] == 'contractor' else 'trade_payables'
    account = account_by_key(c, key)
    return account['id'] if account else None, not bool(party)


def on_bill(c, bill, op_id=None, source='desktop', backfilled=False,
            source_kind='bill', source_id=None):
    debit_id, unresolved_account = reviewed_bill_account(c, bill)
    party_id, unresolved_party = party_from_text(c, bill['party'], create_proposal=not backfilled)
    credit_id, unresolved_payable = reviewed_payable_account(c, party_id)
    if not debit_id or not credit_id:
        raise store.Invalid('Posting accounts are not ready for this bill.')
    return post_journal(c, source_kind, source_id or bill['id'], bill['invoice_date'],
                        bill['description'] or bill['reference'], bill['ledger_id'], party_id,
                        [{'account_id': debit_id, 'debit': bill['amount'], 'credit': 0,
                          'narration': 'Invoice liability recognised'},
                         {'account_id': credit_id, 'debit': 0, 'credit': bill['amount'],
                          'narration': 'Payable'}],
                        op_id=op_id, needs_review=unresolved_account or unresolved_party or unresolved_payable,
                        backfilled=backfilled, source=source)


def bill_payable_account(c, bill):
    """The payable account the bill was actually posted to, so a later payment
    debits the same control even if the party was relinked as a contractor."""
    for line in bill_lines(c, bill):
        if not line.get('credit'):
            continue
        row = c.execute('SELECT system_key,active,grouping FROM accounts WHERE id=?',
                        (line['account_id'],)).fetchone()
        if row and row['system_key'] in ('trade_payables', 'contractor_payables') \
                and row['active'] and not row['grouping']:
            return row['system_key'], line['account_id']
    return None, None


def has_reviewed_reversal(c, journal_id):
    """True when a reviewed journal reversal (journal register) cancels this journal."""
    return bool(journal_id and c.execute(
        "SELECT 1 FROM journals WHERE source_kind='journal_reversal' AND reversal_of=? LIMIT 1",
        (journal_id,)).fetchone())


def latest_posting(c, source_kind, source_id, repost_kind=None):
    """The document's own latest posting: the original journal, or the repost from its latest edit."""
    if repost_kind:
        return c.execute('SELECT * FROM journals WHERE (source_kind=? AND source_id=?) OR (source_kind=? AND source_id LIKE ?)'
                         ' ORDER BY rowid DESC LIMIT 1', (source_kind, source_id, repost_kind, source_id + ':%')).fetchone()
    return c.execute('SELECT * FROM journals WHERE source_kind=? AND source_id=? ORDER BY rowid DESC LIMIT 1',
                     (source_kind, source_id)).fetchone()


def already_reversed(c, source_kind, source_id, repost_kind=None):
    """True when a generic reviewed reversal cancels this document's latest posting (2.8.1 design).
    Only the latest posting counts: an older posting reversed before an edit does not cancel the
    edit's repost, and the document's own correction must then reverse that repost as usual."""
    row = latest_posting(c, source_kind, source_id, repost_kind)
    return bool(row) and has_reviewed_reversal(c, row['id'])


def reviewed_reversal_of(c, source_kind, source_id, repost_kind=None):
    """The reviewed journal reversal that cancels this document's latest posting, or None."""
    row = latest_posting(c, source_kind, source_id, repost_kind)
    return row and c.execute("SELECT * FROM journals WHERE source_kind='journal_reversal' AND reversal_of=? ORDER BY rowid LIMIT 1",
                             (row['id'],)).fetchone()


def settlement_posted(c, settlement_id):
    """True when a bill payment's journal still counts in the books: it was posted, no reviewed journal
    reversal cancelled it, and it was not compensated (unlink / deleted entry) more often than re-posted."""
    row = c.execute("SELECT id FROM journals WHERE source_kind='settlement' AND source_id=?", (settlement_id,)).fetchone()
    if not row or has_reviewed_reversal(c, row['id']):
        return False
    unlinks = c.execute("SELECT count(*) FROM journals WHERE source_kind='settlement_unlink' AND source_id LIKE ?",
                        (settlement_id + ':%',)).fetchone()[0]
    relinks = c.execute("SELECT count(*) FROM journals WHERE source_kind='settlement_relink' AND source_id LIKE ?",
                        (settlement_id + ':%',)).fetchone()[0]
    return unlinks <= relinks


def bill_lines(c, bill):
    """The exact lines of the bill's latest posting (the original, or the repost from its latest edit)."""
    row = c.execute(
        "SELECT * FROM journals WHERE (source_kind='bill' AND source_id=?) OR (source_kind='bill_repost' AND source_id LIKE ?)"
        " ORDER BY rowid DESC LIMIT 1", (bill['id'], bill['id'] + ':%')).fetchone()
    if not row:
        ensure_missing_journals(c)
    row = c.execute(
        "SELECT * FROM journals WHERE (source_kind='bill' AND source_id=?) OR (source_kind='bill_repost' AND source_id LIKE ?)"
        " ORDER BY rowid DESC LIMIT 1", (bill['id'], bill['id'] + ':%')).fetchone()
    if not row:
        return []
    return [dict(line) for line in c.execute(
        'SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (row['id'],))]


def correct_bill(c, before, after, op_id=None, source='desktop'):
    """Reverse and repost a bill after an audited edit; old posting stays in history."""
    original = bill_lines(c, before)
    if not original:
        return None
    if already_reversed(c, 'bill', before['id'], 'bill_repost'):
        return on_bill(c, after, source_kind='bill_repost',
                       source_id=after['id'] + ':' + (op_id or store.now()), source=source)
    reverse = [{'account_id': line['account_id'], 'debit': line['credit'], 'credit': line['debit'],
                'narration': 'Correction of ' + (line['narration'] or 'bill')} for line in original]
    post_journal(c, 'bill_correction', before['id'] + ':' + (op_id or store.now()),
                 before['invoice_date'], 'Bill corrected · ' + after['description'], after['ledger_id'],
                 None, reverse, needs_review=1, source=source)
    return on_bill(c, after, source_kind='bill_repost',
                   source_id=after['id'] + ':' + (op_id or store.now()), source=source)


def archive_bill(c, bill, op_id=None, source='desktop'):
    """An unpaid bill that is archived no longer counts as owed: reverse its latest posting (History keeps it)."""
    original = bill_lines(c, bill)
    if not original:
        return None
    if already_reversed(c, 'bill', bill['id'], 'bill_repost'):
        return None    # a reviewed journal reversal already cancelled this posting
    reverse = [{'account_id': line['account_id'], 'debit': line['credit'], 'credit': line['debit'],
                'narration': 'Archived · ' + (line['narration'] or 'bill')} for line in original]
    return post_journal(c, 'bill_correction', bill['id'] + ':archive:' + (op_id or store.now()), bill['invoice_date'],
                        'Bill archived · ' + (bill['description'] or bill['reference'] or ''), bill['ledger_id'],
                        None, reverse, needs_review=1, source=source)


def unlink_settlement(c, settlement, op_id=None, source='desktop'):
    """Compensate a payment journal when its evidence link is corrected."""
    row = c.execute("SELECT * FROM journals WHERE source_kind='settlement' AND source_id=?",
                    (settlement['id'],)).fetchone()
    if not row:
        ensure_missing_journals(c)
        row = c.execute("SELECT * FROM journals WHERE source_kind='settlement' AND source_id=?",
                        (settlement['id'],)).fetchone()
    if not row or not settlement_posted(c, settlement['id']):
        return None     # nothing left to compensate: a journal reversal or an earlier compensation already did
    lines = [dict(line) for line in c.execute(
        'SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (row['id'],))]
    reverse = [{'account_id': line['account_id'], 'debit': line['credit'], 'credit': line['debit'],
                'narration': 'Corrected link · ' + (line['narration'] or 'payment')} for line in lines]
    source_id = settlement['id'] + ':' + (op_id or store.now())
    if not op_id:   # a second compensation in the same second (delete, restore, delete) must not reuse the first one's identity
        n = 1
        while c.execute("SELECT 1 FROM journals WHERE source_kind='settlement_unlink' AND source_id=?", (source_id if n == 1 else source_id + ':' + str(n),)).fetchone():
            n += 1
        source_id = source_id if n == 1 else source_id + ':' + str(n)
    # dated like the payment it cancels (the payment entry's date), not the day the link was made or corrected
    return post_journal(c, 'settlement_unlink', source_id,
                        row['source_date'], 'Payment link corrected', settlement.get('ledger_id'),
                        row['party_id'], reverse, needs_review=1, source=source)


def on_settlement(c, settlement, bill, payment_account_id=None, op_id=None, source='desktop', backfilled=False):
    party_id, unresolved_party = party_from_text(c, bill['party'], create_proposal=not backfilled)
    payable_id, unresolved_payable = reviewed_payable_account(c, party_id)
    # A bill keeps the control account it was posted to. Relinking the party as a
    # contractor after the bill was created must not send its payment to a
    # different control and leave both on the balance sheet.
    _, posted_payable = bill_payable_account(c, bill)
    if posted_payable:
        payable_id, unresolved_payable = posted_payable, False
    source_key = payment_account_id or 'unresolved_source'
    source_account = get_account(c, payment_account_id) if payment_account_id else account_by_key(c, source_key)
    if not payable_id or not source_account or source_account['grouping'] or not source_account['active']:
        raise store.Invalid('Choose an active payment posting account.')
    value = abs(settlement['amount'])
    reversal = settlement['amount'] < 0
    lines = ([{'account_id': source_account['id'], 'debit': value, 'credit': 0, 'narration': 'Payment returned'},
              {'account_id': payable_id, 'debit': 0, 'credit': value, 'narration': 'Payable reinstated'}]
             if reversal else
             [{'account_id': payable_id, 'debit': value, 'credit': 0, 'narration': 'Payable settled'},
              {'account_id': source_account['id'], 'debit': 0, 'credit': value, 'narration': 'Payment source'}])
    return post_journal(c, 'settlement', settlement['id'], settlement.get('expense_date') or settlement['created_at'][:10],
                        settlement.get('description') or bill['description'], bill['ledger_id'], party_id, lines,
                        op_id=op_id, needs_review=not payment_account_id or unresolved_party or unresolved_payable,
                        reversal_of=settlement.get('reverses_id'), backfilled=backfilled, source=source)


def reviewed_invoice_account(c, invoice):
    """Income account reviewed on the invoice document, else needs review."""
    row = mapping_status(c, 'invoice', invoice['ledger_id'], invoice['id'])
    if row and row['status'] == 'reviewed' and row['account_id'] and get_account(c, row['account_id']):
        return row['account_id'], False
    account = account_by_key(c, 'other_income') or account_by_key(c, 'income')
    return (account['id'] if account else None), True


def reviewed_receivable_account(c, party_id):
    account = account_by_key(c, 'receivables')
    return account['id'] if account else None, not bool(party_id)


def on_invoice(c, invoice, op_id=None, source='desktop', backfilled=False,
               source_kind='invoice', source_id=None):
    """Post an explicit customer invoice: receivable debit, income credit."""
    income_id, unresolved_income = reviewed_invoice_account(c, invoice)
    party_id, party_status = party_from_text(c, invoice['party'], create_proposal=not backfilled)
    receivable_id, unresolved_receivable = reviewed_receivable_account(c, party_id)
    if not income_id or not receivable_id:
        raise store.Invalid('Posting accounts are not ready for this invoice.')
    return post_journal(c, source_kind, source_id or invoice['id'], invoice['invoice_date'],
                        invoice['description'] or invoice['reference'], invoice['ledger_id'], party_id,
                        [{'account_id': receivable_id, 'debit': invoice['amount'], 'credit': 0,
                          'narration': 'Receivable recognised'},
                         {'account_id': income_id, 'debit': 0, 'credit': invoice['amount'],
                          'narration': 'Invoice income'}],
                        op_id=op_id, needs_review=unresolved_income or party_status != 'reviewed' or unresolved_receivable,
                        backfilled=backfilled, source=source)


def invoice_lines(c, invoice):
    """The exact lines of the invoice's latest posting (the original, or the repost from its latest edit)."""
    row = c.execute(
        "SELECT * FROM journals WHERE (source_kind='invoice' AND source_id=?) OR (source_kind='invoice_repost' AND source_id LIKE ?)"
        " ORDER BY rowid DESC LIMIT 1", (invoice['id'], invoice['id'] + ':%')).fetchone()
    if not row:
        return []
    return [dict(line) for line in c.execute(
        'SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (row['id'],))]


def correct_invoice(c, before, after, op_id=None, source='desktop'):
    """Reverse and repost an invoice after an audited edit; old posting stays in history."""
    original = invoice_lines(c, before)
    if not original:
        return None
    if already_reversed(c, 'invoice', before['id'], 'invoice_repost'):
        return on_invoice(c, after, source_kind='invoice_repost',
                          source_id=after['id'] + ':' + (op_id or store.now()), source=source)
    reverse = [{'account_id': line['account_id'], 'debit': line['credit'], 'credit': line['debit'],
                'narration': 'Correction of ' + (line['narration'] or 'invoice')} for line in original]
    post_journal(c, 'invoice_correction', before['id'] + ':' + (op_id or store.now()),
                 before['invoice_date'], 'Invoice corrected · ' + after['description'], after['ledger_id'],
                 None, reverse, needs_review=1, source=source)
    return on_invoice(c, after, source_kind='invoice_repost',
                      source_id=after['id'] + ':' + (op_id or store.now()), source=source)


def archive_invoice(c, invoice, op_id=None, source='desktop'):
    """An invoice that is archived with nothing received no longer counts as due: reverse its latest posting."""
    original = invoice_lines(c, invoice)
    if not original:
        return None
    if already_reversed(c, 'invoice', invoice['id'], 'invoice_repost'):
        return None    # a reviewed journal reversal already cancelled this posting
    reverse = [{'account_id': line['account_id'], 'debit': line['credit'], 'credit': line['debit'],
                'narration': 'Archived · ' + (line['narration'] or 'invoice')} for line in original]
    return post_journal(c, 'invoice_correction', invoice['id'] + ':archive:' + (op_id or store.now()), invoice['invoice_date'],
                        'Invoice archived · ' + (invoice['description'] or invoice['reference'] or ''), invoice['ledger_id'],
                        None, reverse, needs_review=1, source=source)


def unlink_receipt(c, receipt, op_id=None, source='desktop'):
    """Compensate a receipt journal when its evidence link is corrected."""
    row = c.execute("SELECT * FROM journals WHERE source_kind='receipt' AND source_id=?",
                    (receipt['id'],)).fetchone()
    if not row or has_reviewed_reversal(c, row['id']):
        return None     # a reviewed journal reversal already cancelled this receipt's posting
    lines = [dict(line) for line in c.execute(
        'SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (row['id'],))]
    reverse = [{'account_id': line['account_id'], 'debit': line['credit'], 'credit': line['debit'],
                'narration': 'Corrected link · ' + (line['narration'] or 'receipt')} for line in lines]
    # dated like the receipt it cancels (its receipt date), not the day the link is corrected
    return post_journal(c, 'receipt_unlink', receipt['id'] + ':' + (op_id or store.now()),
                        row['source_date'], 'Receipt link corrected', receipt.get('ledger_id'),
                        row['party_id'], reverse, needs_review=1, source=source)


def on_receipt(c, receipt, invoice, payment_account_id=None, op_id=None, source='desktop', backfilled=False):
    """Post a customer receipt: deposit debit, receivable credit (or a refund)."""
    party_id, party_status = party_from_text(c, invoice['party'], create_proposal=not backfilled)
    receivable_id, unresolved_receivable = reviewed_receivable_account(c, party_id)
    source_account = get_account(c, payment_account_id) if payment_account_id else account_by_key(c, 'unresolved_source')
    if not receivable_id or not source_account or source_account['grouping'] or not source_account['active']:
        raise store.Invalid('Choose an active deposit posting account.')
    value = abs(receipt['amount'])
    refund = receipt['amount'] < 0
    lines = ([{'account_id': receivable_id, 'debit': value, 'credit': 0, 'narration': 'Receivable reinstated'},
              {'account_id': source_account['id'], 'debit': 0, 'credit': value, 'narration': 'Refund paid'}]
             if refund else
             [{'account_id': source_account['id'], 'debit': value, 'credit': 0, 'narration': 'Cash received'},
              {'account_id': receivable_id, 'debit': 0, 'credit': value, 'narration': 'Receivable settled'}])
    return post_journal(c, 'receipt', receipt['id'], receipt['receipt_date'][:10],
                        receipt.get('reference') or invoice['description'], invoice['ledger_id'], party_id, lines,
                        op_id=op_id, needs_review=not payment_account_id or party_status != 'reviewed' or unresolved_receivable,
                        reversal_of=receipt.get('reverses_id'), backfilled=backfilled, source=source)


def reviewed_credit_account(c, credit):
    """Income account reviewed on the credit note, else needs review."""
    row = mapping_status(c, 'credit', credit['ledger_id'], credit['id'])
    if row and row['status'] == 'reviewed' and row['account_id'] and get_account(c, row['account_id']):
        return row['account_id'], False
    account = account_by_key(c, 'other_income') or account_by_key(c, 'income')
    return (account['id'] if account else None), True


def _credit_posting(credit, income_id, receivable_id, reverse=False):
    """A credit reduces income and the receivable; no cash/bank line is created."""
    if reverse:
        return [{'account_id': receivable_id, 'debit': credit['amount'], 'credit': 0,
                 'narration': 'Receivable reinstated'},
                {'account_id': income_id, 'debit': 0, 'credit': credit['amount'],
                 'narration': 'Credit reversed'}]
    return [{'account_id': income_id, 'debit': credit['amount'], 'credit': 0,
             'narration': 'Income reduced by credit note'},
            {'account_id': receivable_id, 'debit': 0, 'credit': credit['amount'],
             'narration': 'Receivable reduced by credit note'}]


def on_credit_note(c, credit, op_id=None, source='desktop', backfilled=False):
    """Post an explicit credit note: income debit, receivable credit (no cash)."""
    income_id, unresolved_income = reviewed_credit_account(c, credit)
    party_id, party_status = party_from_text(c, credit['party'], create_proposal=not backfilled)
    receivable_id, unresolved_receivable = reviewed_receivable_account(c, party_id)
    if not income_id or not receivable_id:
        raise store.Invalid('Posting accounts are not ready for this credit note.')
    return post_journal(c, 'credit', credit['id'], credit['credit_date'][:10],
                        credit['description'] or credit['reference'], credit['ledger_id'], party_id,
                        _credit_posting(credit, income_id, receivable_id), op_id=op_id,
                        needs_review=unresolved_income or party_status != 'reviewed' or unresolved_receivable,
                        backfilled=backfilled, source=source)


def on_credit_reversal(c, credit, op_id=None, source='desktop'):
    """Compensate a credit note when it is reversed; the original stays in history."""
    orig = c.execute("SELECT * FROM journals WHERE source_kind='credit' AND source_id=? ORDER BY rowid DESC LIMIT 1", (credit['id'],)).fetchone()
    if orig and has_reviewed_reversal(c, orig['id']):
        return None    # a reviewed journal reversal already cancelled this credit note's posting
    if orig:   # undo exactly what was posted, even if the account mapping changed since
        posted = [{'account_id': l['account_id'], 'debit': l['credit'], 'credit': l['debit'],
                   'narration': 'Credit note reversed · ' + (l['narration'] or '')} for l in c.execute(
                   'SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (orig['id'],))]
        party_id = orig['party_id']
    else:
        income_id, _ = reviewed_credit_account(c, credit)
        party_id, _ = party_from_text(c, credit['party'], create_proposal=False)
        receivable_id, _ = reviewed_receivable_account(c, party_id)
        if not income_id or not receivable_id:
            return None
        posted = _credit_posting(credit, income_id, receivable_id, reverse=True)
    return post_journal(c, 'credit_reversal', credit['id'] + ':' + (op_id or store.now()),
                        credit['credit_date'][:10], 'Credit note reversed · ' + (credit['description'] or credit['reference']),
                        credit['ledger_id'], party_id, posted,
                        op_id=op_id, needs_review=1, reversal_of=credit['id'], source=source)


def reviewed_cash_bank_account(c, cb_id):
    """Return (GL account id, needs_review) for a reviewed cash/bank account."""
    row = c.execute('SELECT * FROM cash_bank_accounts WHERE id=?', (cb_id,)).fetchone()
    if not row:
        return None, True
    row = dict(row)
    mapping = mapping_status(c, 'cash_account', row['ledger_id'], row['id'])
    if mapping and mapping['status'] == 'reviewed' and mapping['account_id'] and get_account(c, mapping['account_id']):
        return mapping['account_id'], False
    return (row['account_id'], True) if get_account(c, row['account_id']) else (None, True)


def _transfer_posting(transfer, from_gl, to_gl, reverse=False):
    """Move money between two reviewed GL accounts; no register expense is touched."""
    amount = transfer['amount']
    if reverse:
        return [{'account_id': from_gl, 'debit': amount, 'credit': 0,
                 'narration': 'Transfer reversed · source restored'},
                {'account_id': to_gl, 'debit': 0, 'credit': amount,
                 'narration': 'Transfer reversed · destination reduced'}]
    return [{'account_id': to_gl, 'debit': amount, 'credit': 0,
             'narration': 'Transfer received'},
            {'account_id': from_gl, 'debit': 0, 'credit': amount,
             'narration': 'Transfer sent'}]


def on_cash_bank_transfer(c, transfer, op_id=None, source='desktop', backfilled=False):
    """Post one balanced journal for a reviewed cash/bank transfer."""
    from_gl, from_review = reviewed_cash_bank_account(c, transfer['from_account_id'])
    to_gl, to_review = reviewed_cash_bank_account(c, transfer['to_account_id'])
    if not from_gl or not to_gl or from_gl == to_gl:
        raise store.Invalid('Posting accounts are not ready for this cash/bank transfer.')
    description = transfer['description'] or transfer['reference'] or 'Cash/bank transfer'
    return post_journal(c, 'cash_bank_transfer', transfer['id'], transfer['transfer_date'][:10],
                        description, transfer['ledger_id'], None,
                        _transfer_posting(transfer, from_gl, to_gl), op_id=op_id,
                        needs_review=from_review or to_review, backfilled=backfilled, source=source)


def on_cash_bank_reversal(c, transfer, op_id=None, source='desktop'):
    """Compensate a cash/bank transfer; the original journal stays in history."""
    orig = c.execute("SELECT * FROM journals WHERE source_kind='cash_bank_transfer' AND source_id=? ORDER BY rowid DESC LIMIT 1", (transfer['id'],)).fetchone()
    if orig and has_reviewed_reversal(c, orig['id']):
        return None    # a reviewed journal reversal already cancelled this transfer's posting
    if orig:   # undo exactly what was posted, even if the account mapping changed since
        posted = [{'account_id': l['account_id'], 'debit': l['credit'], 'credit': l['debit'],
                   'narration': 'Transfer reversed · ' + (l['narration'] or '')} for l in c.execute(
                   'SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (orig['id'],))]
    else:
        from_gl, _ = reviewed_cash_bank_account(c, transfer['from_account_id'])
        to_gl, _ = reviewed_cash_bank_account(c, transfer['to_account_id'])
        if not from_gl or not to_gl or from_gl == to_gl:
            return None
        posted = _transfer_posting(transfer, from_gl, to_gl, reverse=True)
    return post_journal(c, 'cash_bank_transfer_reversal', transfer['id'] + ':' + (op_id or store.now()),
                        transfer['transfer_date'][:10],
                        'Transfer reversed · ' + (transfer['description'] or transfer['reference']),
                        transfer['ledger_id'], None, posted,
                        op_id=op_id, needs_review=1, reversal_of=transfer['id'], source=source)

def create_advance(c, data, source='desktop'):
    """Link an already-booked entry as an advance; never create a second expense."""
    if not isinstance(data, dict):
        raise store.Invalid('Enter valid advance details.')
    exp_id = identifier(data.get('expense_id'), 'ledger entry')
    expense = store.get_expense(c, exp_id)
    if not expense or expense['direction'] != 'expense':
        raise store.Invalid('Choose an expense entry from this register.')
    ledger_id = data.get('ledger_id') or expense['ledger_id']
    if ledger_id != expense['ledger_id'] or not store.get_ledger(c, ledger_id):
        raise store.Invalid('Choose an entry from the same register.')
    reverses = data.get('reverses') or None
    if reverses:
        identifier(reverses, 'advance')
        orig = c.execute('SELECT * FROM advances WHERE id=?', (reverses,)).fetchone()
        if not orig or orig['ledger_id'] != ledger_id or orig['reverses_id'] is not None or orig['amount'] != expense['amount']:
            raise store.Invalid('Choose a valid advance from this register to reverse.')
        if already_reversed(c, 'advance', reverses):
            raise store.Invalid('This advance was already cancelled by a reviewed journal reversal. '
                                'Reversing it again would count the money back twice.')
        if c.execute('SELECT 1 FROM advances WHERE reverses_id=? LIMIT 1', (reverses,)).fetchone():
            raise store.Invalid('This advance was already reversed. Reversing it again would count the money back twice.')
    if c.execute('SELECT 1 FROM advances WHERE expense_id=? AND reverses_id IS NULL', (exp_id,)).fetchone():
        raise store.Invalid('This ledger entry is already recorded as an advance.')
    if c.execute('SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL', (exp_id,)).fetchone():
        raise store.Invalid('This ledger entry is already linked to a bill payment. '
                            'One payment cannot be both an advance and a settlement.')
    party_id = identifier(data['party_id'], 'party') if data.get('party_id') else None
    if party_id and not get_party(c, party_id):
        raise store.Invalid('Choose a valid party.')
    payment_account_id = identifier(data['payment_account_id'], 'payment account') if data.get('payment_account_id') else None
    if payment_account_id:
        acct = get_account(c, payment_account_id)
        if not acct or acct['grouping'] or not acct['active']:
            raise store.Invalid('Choose an active payment posting account.')
    aid = uuid4().hex
    value = expense['amount']
    reversal = bool(reverses)
    lines = ([{'account_id': payment_account_id or account_by_key(c, 'unresolved_source')['id'], 'debit': value, 'credit': 0},
              {'account_id': account_by_key(c, 'contractor_advances')['id'], 'debit': 0, 'credit': value}]
             if reversal else
             [{'account_id': account_by_key(c, 'contractor_advances')['id'], 'debit': value, 'credit': 0},
              {'account_id': payment_account_id or account_by_key(c, 'unresolved_source')['id'], 'debit': 0, 'credit': value}])
    c.execute('INSERT INTO advances(id,expense_id,party_id,ledger_id,date,description,amount,payment_account_id,reverses_id,created_at)'
              ' VALUES (?,?,?,?,?,?,?,?,?,?)',
              (aid, exp_id, party_id, ledger_id, expense['date'], expense['description'], value,
               payment_account_id, reverses, store.now()))
    post_journal(c, 'advance', aid, expense['date'], expense['description'], ledger_id, party_id, lines,
                 needs_review=not payment_account_id, reversal_of=reverses, source=source)
    store.hist(c, 'create', 'advance', aid, ledger_id, 'Contractor advance recorded', after={'expense_id': exp_id, 'amount': value}, source=source)
    return {'advance_id': aid, 'expense_id': exp_id, 'amount': value}


def detach_advance(c, aid, source='desktop'):
    """The register entry stays the owner's: cancel this advance's posting and drop its link.

    The advance journal is reversed (debit and credit swapped) and the `advances` row is
    removed, so the entry is counted once as an ordinary expense. A recorded return or an
    already-reviewed journal reversal is not guessed: that needs the advance screen.
    """
    aid = identifier(aid, 'advance')
    row = c.execute('SELECT * FROM advances WHERE id=?', (aid,)).fetchone()
    if not row:
        return None
    row = dict(row)
    if c.execute('SELECT 1 FROM advances WHERE reverses_id=? LIMIT 1', (aid,)).fetchone():
        raise store.Invalid('This advance already has a return recorded. Correct it on the advance screen first.')
    journal = c.execute("SELECT * FROM journals WHERE source_kind='advance' AND source_id=?"
                        ' ORDER BY rowid DESC LIMIT 1', (aid,)).fetchone()
    if journal and not has_reviewed_reversal(c, journal['id']):
        lines = [dict(l) for l in c.execute('SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (journal['id'],))]
        swapped = [{'account_id': l['account_id'], 'debit': l['credit'], 'credit': l['debit'],
                    'narration': 'Advance detached · ' + (l['narration'] or 'advance')} for l in lines]
        post_journal(c, 'advance_detach', aid + ':' + uuid4().hex[:8], journal['source_date'],
                     'Contractor advance detached from its register entry', journal['ledger_id'],
                     journal['party_id'], swapped, source=source)
    c.execute('DELETE FROM advances WHERE id=?', (aid,))
    store.hist(c, 'delete', 'advance', aid, row['ledger_id'],
               'Contractor advance detached from its register entry', before=row, source=source)
    return row


def opening_balances(c):
    """Latest reviewed opening balance for every account that has one."""
    rows = c.execute(
        "SELECT ob.*,a.code account_code,a.name account_name FROM opening_balances ob"
        " JOIN accounts a ON a.id=ob.account_id"
        " WHERE ob.revision=(SELECT MAX(x.revision) FROM opening_balances x WHERE x.account_id=ob.account_id)"
        " ORDER BY a.code").fetchall()
    return [dict(row) for row in rows]


def current_opening_balance(c, account_id):
    row = c.execute('SELECT * FROM opening_balances WHERE account_id=? ORDER BY revision DESC LIMIT 1',
                    (account_id,)).fetchone()
    return dict(row) if row else None


def _opening_lines(account_id, offset_id, side, value):
    if side == 'debit':
        return [{'account_id': account_id, 'debit': value, 'credit': 0, 'narration': 'Reviewed opening balance'},
                {'account_id': offset_id, 'debit': 0, 'credit': value, 'narration': 'Opening balance counterpart'}]
    return [{'account_id': offset_id, 'debit': value, 'credit': 0, 'narration': 'Opening balance counterpart'},
            {'account_id': account_id, 'debit': 0, 'credit': value, 'narration': 'Reviewed opening balance'}]


def _reverse_opening_journal(c, prior, revision, source):
    row = c.execute('SELECT * FROM journals WHERE id=?', (prior['journal_id'],)).fetchone()
    if not row:
        return None
    lines = [dict(line) for line in c.execute(
        'SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (row['id'],))]
    reverse = [{'account_id': line['account_id'], 'debit': line['credit'], 'credit': line['debit'],
                'narration': 'Reversed opening balance review #' + str(prior['revision'])} for line in lines]
    source_id = prior['account_id'] + ':ob:' + str(prior['revision']) + ':reversed:' + str(revision)
    return post_journal(c, 'opening_balance_reversal', source_id, prior['effective_date'],
                        'Opening balance correction · previous review reversed', None, None, reverse,
                        reversal_of=prior['journal_id'], source=source)


def set_opening_balance(c, data, source='desktop'):
    """Record a person-reviewed opening balance with a balanced journal and audit trail."""
    if not isinstance(data, dict):
        raise store.Invalid('Enter valid opening balance details.')
    account_id = identifier(data.get('account_id'), 'account')
    account = get_account(c, account_id)
    if not account or account['grouping'] or not account['active']:
        raise store.Invalid('Choose an active posting account.')
    effective = day(data.get('effective_date'), 'effective date')
    side = data.get('side')
    if side not in ('debit', 'credit'):
        raise store.Invalid('Choose whether the opening balance is a debit or a credit.')
    value = amount(data.get('amount'), 'opening balance')
    note = text(data.get('note') or '', 200, 'review note')
    offset = account_by_key(c, 'opening_balance_offset')
    if not offset or not offset['active']:
        raise store.Invalid('The opening balance counterpart account is not ready.')
    prior = current_opening_balance(c, account_id)
    prior_reversed = bool(prior) and has_reviewed_reversal(c, prior['journal_id'])
    if prior and not prior_reversed and (prior['effective_date'], prior['side'], prior['amount'], prior['note']) == (effective, side, value, note):
        return {'opening_balance_id': prior['id'], 'revision': prior['revision'], 'journal_id': prior['journal_id'],
                'account_id': account_id, 'status': 'already_reviewed'}
    revision = (prior['revision'] if prior else 0) + 1
    if prior and not prior_reversed:     # a reviewed journal reversal already cancelled the previous review
        _reverse_opening_journal(c, prior, revision, source)
    source_id = account_id + ':ob:' + str(revision)
    lines = _opening_lines(account_id, offset['id'], side, value)
    journal = post_journal(c, 'opening_balance', source_id, effective,
                           'Reviewed opening balance' + (' · ' + note if note else ''),
                           None, None, lines, source=source)
    oid = stable_id('opening-balance', source_id)
    c.execute('INSERT INTO opening_balances(id,account_id,effective_date,side,amount,note,journal_id,revision,'
              'reviewed_at,reviewed_by,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
              (oid, account_id, effective, side, value, note, journal['id'], revision,
               store.now(), source or 'desktop', store.now()))
    store.hist(c, 'create', 'opening_balance', oid, None,
               'Opening balance reviewed · revision ' + str(revision),
               after={'account_id': account_id, 'effective_date': effective, 'side': side,
                      'amount': value, 'note': note}, source=source)
    return {'opening_balance_id': oid, 'revision': revision, 'journal_id': journal['id'],
            'account_id': account_id, 'status': 'reviewed'}


def ensure_missing_journals(c):
    """Create deterministic journals for pre-feature bills/settlements, once."""
    made = 0
    for bill in c.execute('SELECT * FROM payable_bills'):
        bill = dict(bill)
        if not c.execute("SELECT 1 FROM journals WHERE source_kind='bill' AND source_id=?", (bill['id'],)).fetchone():
            on_bill(c, bill, backfilled=True)
            if bill.get('archived_at'):      # archived before journals existed: post its archive too, so it is not owed again
                archive_bill(c, bill, op_id='backfill', source='desktop')
            made += 1
    for row in c.execute('SELECT s.*,e.date expense_date,e.description FROM payable_settlements s'
                         ' LEFT JOIN expenses e ON e.id=s.expense_id'):
        settlement = dict(row)
        bill = c.execute('SELECT * FROM payable_bills WHERE id=?', (settlement['bill_id'],)).fetchone()
        if not bill:
            continue
        if not c.execute("SELECT 1 FROM journals WHERE source_kind='settlement' AND source_id=?", (settlement['id'],)).fetchone():
            on_settlement(c, settlement, dict(bill), backfilled=True)
            # unlinked, or its payment entry deleted, before journals existed: compensate at once (as unlink/delete do)
            if settlement.get('unlinked_at') or settlement.get('expense_date') is None:
                unlink_settlement(c, {**settlement, 'ledger_id': bill['ledger_id']}, op_id='backfill')
            made += 1
    return made


def relink_settlements(c, expense_id, source='desktop'):
    """A deleted payment entry came back (History restore / bulk-delete undo): its bill payment link was kept
    (needs review) and only its posting compensated, so post the payment again. Returns how many were re-posted."""
    made = 0
    for s in [dict(r) for r in c.execute('SELECT s.*, b.ledger_id FROM payable_settlements s JOIN payable_bills b ON b.id=s.bill_id'
                                         ' WHERE s.expense_id=? AND s.unlinked_at IS NULL', (expense_id,))]:
        original = c.execute("SELECT * FROM journals WHERE source_kind='settlement' AND source_id=?", (s['id'],)).fetchone()
        if not original:
            continue
        unlinks = c.execute("SELECT count(*) FROM journals WHERE source_kind='settlement_unlink' AND source_id LIKE ?", (s['id'] + ':%',)).fetchone()[0]
        relinks = c.execute("SELECT count(*) FROM journals WHERE source_kind='settlement_relink' AND source_id LIKE ?", (s['id'] + ':%',)).fetchone()[0]
        if unlinks <= relinks or has_reviewed_reversal(c, original['id']):
            continue
        lines = [{'account_id': l['account_id'], 'debit': l['debit'], 'credit': l['credit'],
                  'narration': 'Payment entry restored · ' + (l['narration'] or 'payment')}
                 for l in c.execute('SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (original['id'],))]
        post_journal(c, 'settlement_relink', s['id'] + ':' + str(relinks + 1), original['source_date'],
                     'Payment entry restored', s['ledger_id'], original['party_id'], lines, needs_review=1, source=source)
        made += 1
    return made


def _period(value):
    if not value:
        return None
    return day(value, 'date')


def _load_ledger_cache(c):
    """Bulk-load reference data for read-heavy accounting reports."""
    accounts_rows = [dict(r) for r in c.execute('SELECT * FROM accounts')]
    accounts_by_id = {r['id']: r for r in accounts_rows}
    accounts_by_key = {r['system_key']: r for r in accounts_rows if r.get('system_key')}
    ledgers_by_id = {r['id']: dict(r) for r in c.execute('SELECT * FROM ledgers')}
    parties_by_id = {r['id']: dict(r) for r in c.execute('SELECT * FROM parties')}
    account_mappings = {}
    for r in c.execute('SELECT * FROM account_mappings'):
        m = dict(r)
        account_mappings[(m['source_kind'], m['scope'], m['source_value'])] = m
    party_mappings = {}
    for r in c.execute('SELECT * FROM party_mappings'):
        m = dict(r)
        party_mappings[(m['source_kind'], m['source_value'])] = m
    paid_explicit, paid_defaults = {}, {}
    expense_meta = {}
    for key, value in c.execute('SELECT key,value FROM app_meta'):
        if key.startswith(PAID_FROM_PREFIX):
            try:
                paid_explicit[key[len(PAID_FROM_PREFIX):]] = json.loads(value)
            except Exception:
                pass
        elif key.startswith(PAID_DEFAULT_PREFIX):
            try:
                paid_defaults[key[len(PAID_DEFAULT_PREFIX):]] = json.loads(value)
            except Exception:
                pass
        elif key.startswith(store.PLOT_COST_PREFIX):
            eid = key[len(store.PLOT_COST_PREFIX):]
            try:
                expense_meta.setdefault(eid, {})['plot_acquisition'] = (json.loads(value) is True)
            except Exception:
                pass
        elif key.startswith(store.DISCOUNT_PREFIX):
            eid = key[len(store.DISCOUNT_PREFIX):]
            try:
                expense_meta.setdefault(eid, {})['discount'] = json.loads(value)
            except Exception:
                expense_meta.setdefault(eid, {})['discount'] = None
        elif key.startswith(store.SUPPLIER_PREFIX):
            eid = key[len(store.SUPPLIER_PREFIX):]
            try:
                expense_meta.setdefault(eid, {})['supplier'] = json.loads(value)
            except Exception:
                expense_meta.setdefault(eid, {})['supplier'] = None
        elif key.startswith(store.RATE_BASIS_PREFIX):
            eid = key[len(store.RATE_BASIS_PREFIX):]
            try:
                expense_meta.setdefault(eid, {})['rate_basis'] = json.loads(value)
            except Exception:
                expense_meta.setdefault(eid, {})['rate_basis'] = None
    paid_options = {a['id'] for a in accounts_rows
                    if a['active'] and not a['grouping'] and a['account_type'] == 'asset'
                    and (a['system_key'] or '') not in NOT_MONEY_KEYS}
    source_accounts = {}
    cur = None
    names = []
    for row in c.execute('SELECT j.source_kind,j.source_id,a.name,a.code FROM journal_lines l '
                         'JOIN journals j ON j.id=l.journal_id JOIN accounts a ON a.id=l.account_id '
                         'ORDER BY j.source_kind,j.source_id,a.code,a.name'):
        key = (row['source_kind'], row['source_id'])
        if cur != key:
            if cur is not None:
                source_accounts[cur] = names
            cur, names = key, []
        if row['name'] not in names:
            names.append(row['name'])
    if cur is not None:
        source_accounts[cur] = names
    return {
        'accounts_by_id': accounts_by_id,
        'accounts_by_key': accounts_by_key,
        'ledgers_by_id': ledgers_by_id,
        'parties_by_id': parties_by_id,
        'account_mappings': account_mappings,
        'party_mappings': party_mappings,
        'paid_explicit': paid_explicit,
        'paid_defaults': paid_defaults,
        'paid_options': paid_options,
        'expense_meta': expense_meta,
        'source_accounts': source_accounts,
    }


def _expense_full_row(row, meta):
    d = dict(row)
    m = meta.get(d['id'], {})
    d['plot_acquisition'] = bool(m.get('plot_acquisition', False))
    d['discount'] = m.get('discount')
    d['supplier'] = m.get('supplier')
    d['rate_basis'] = m.get('rate_basis')
    return d



def ledger(c, filters=None):
    """Account-wise ledger with brought-forward, running balance and period totals."""
    ensure_missing_journals(c)
    ensure_account_mappings(c)
    filters = filters or {}
    cache = _load_ledger_cache(c)
    prev = getattr(c, '_acct_cache', None)
    c._acct_cache = cache
    try:
        wanted = filters.get('account_id')
        if wanted and not get_account(c, wanted):
            raise store.Invalid('Account not found.')
        dfrom, dto = _period(filters.get('from')), _period(filters.get('to'))
        if dfrom and dto and dfrom > dto:
            raise store.Invalid('From date must be on or before To date.')
        ledger_id, party_id = filters.get('ledger_id') or None, filters.get('party_id') or None
        rows = []
        journals = [dict(r) for r in c.execute('SELECT * FROM journals')]
        lines_by_journal = defaultdict(list)
        for line in c.execute('SELECT * FROM journal_lines ORDER BY journal_id,rowid'):
            lines_by_journal[line['journal_id']].append(dict(line))
        for journal in journals:
            if ledger_id and journal['ledger_id'] != ledger_id:
                continue
            if party_id and journal['party_id'] != party_id:
                continue
            party = get_party(c, journal['party_id']) if journal['party_id'] else None
            register = cache['ledgers_by_id'].get(journal['ledger_id']) if journal['ledger_id'] else None
            for line in lines_by_journal.get(journal['id'], ()):
                rows.append({'date': journal['source_date'], 'reference': journal['source_kind'] + ':' + journal['source_id'],
                             'description': journal['description'], 'party': party['name'] if party else '',
                             'party_id': journal['party_id'], 'debit': line['debit'], 'credit': line['credit'],
                             'account_id': line['account_id'], 'source_kind': journal['source_kind'],
                             'source_id': journal['source_id'], 'ledger_id': journal['ledger_id'],
                             'ledger': register['name'] if register else '',
                             'posted': 1, 'needs_review': journal['needs_review'], 'reversal_of': journal['reversal_of']})
        linked = {row[0] for row in c.execute('SELECT expense_id FROM payable_settlements WHERE unlinked_at IS NULL')}
        # An entry recorded as a contractor advance is already posted by its advance
        # journal (Dr advances / Cr payment). Deriving it again from the register would
        # count the same money twice. A reversal is recorded on a separate entry (the
        # work done against the advance): its journal clears the advance and that entry
        # stays an ordinary expense, so only original advance entries are skipped here.
        linked |= {row[0] for row in c.execute(
            'SELECT expense_id FROM advances WHERE reverses_id IS NULL')}
        paid, paid_defaults = paid_from_choices(c)
        paid_options = cache['paid_options']
        source = account_by_key(c, 'unresolved_source')
        for raw in c.execute('SELECT * FROM expenses ORDER BY date,created_at,rowid'):
            expense = _expense_full_row(raw, cache['expense_meta'])
            if expense['id'] in linked:
                continue
            if ledger_id and expense['ledger_id'] != ledger_id:
                continue
            account_id, unresolved = resolve_expense_account(c, expense)
            if not account_id or not source:
                continue
            paid_from = paid.get(expense['id']) or paid_defaults.get(expense['ledger_id'])
            source_id = paid_from if paid_from in paid_options else source['id']
            amount = expense['amount']
            debit_account, credit_account = (account_id, source_id) if expense['direction'] == 'expense' else (source_id, account_id)
            supplier = expense.get('supplier') or {}
            party_name = supplier.get('name') or ''
            party_key, _ = party_from_text(c, party_name, create_proposal=False) if party_name else (None, None)
            party = get_party(c, party_key) if party_key else None
            if party_id and (not party or party['id'] != party_id):
                continue
            register = cache['ledgers_by_id'].get(expense['ledger_id'])
            for aid, debit, credit in ((debit_account, amount, 0), (credit_account, 0, amount)):
                rows.append({'date': expense['date'], 'reference': expense['voucher'] or expense['id'],
                             'description': expense['description'], 'party': party['name'] if party else party_name,
                             'party_id': party['id'] if party else None, 'debit': debit, 'credit': credit,
                             'account_id': aid, 'source_kind': 'expense', 'source_id': expense['id'],
                             'ledger_id': expense['ledger_id'], 'ledger': register['name'] if register else '',
                             'posted': 0, 'needs_review': unresolved, 'reversal_of': None,
                             'paying': aid == source_id})
        rows.sort(key=lambda r: (r['date'], r['source_kind'], r['source_id']))
        balances = defaultdict(int)
        for row in rows:
            account = get_account(c, row['account_id'])
            sign = -1 if account and account['normal_balance'] == 'credit' else 1
            balances[row['account_id']] += (row['debit'] - row['credit']) * sign
            row['running'] = balances[row['account_id']]
        selected = [r for r in rows if not wanted or r['account_id'] == wanted]
        visible = [r for r in selected if (not dfrom or r['date'] >= dfrom) and (not dto or r['date'] <= dto)]
        before = [r for r in selected if dfrom and r['date'] < dfrom]
        account = get_account(c, wanted) if wanted else None
        opening = before[-1]['running'] if before and wanted else 0
        totals = {'debit': sum(r['debit'] for r in visible), 'credit': sum(r['credit'] for r in visible)}
        closing = visible[-1]['running'] if account and visible else opening
        return {'account': account, 'opening': opening, 'rows': visible, 'totals': totals, 'closing': closing,
                'balances': dict(balances), 'review_required': sum(1 for r in visible if r['needs_review']),
                'unposted': sum(1 for r in visible if not r['posted'])}
    finally:
        c._acct_cache = prev



def source_context(c, source_kind, source_id, ledger_id):
    """Human-readable register and posting accounts for a party-ledger row."""
    cache = getattr(c, '_acct_cache', None)
    if cache is not None:
        register = cache['ledgers_by_id'].get(ledger_id) if ledger_id else None
        names = cache.get('source_accounts', {}).get((source_kind, source_id))
        if names is None:
            names = [row['name'] for row in c.execute(
                'SELECT DISTINCT a.name FROM journal_lines l JOIN journals j ON j.id=l.journal_id'
                ' JOIN accounts a ON a.id=l.account_id'
                ' WHERE j.source_kind=? AND j.source_id=? ORDER BY a.code', (source_kind, source_id))]
        return {'ledger': register['name'] if register else '', 'accounts': ' · '.join(names)}
    register = store.get_ledger(c, ledger_id) if ledger_id else None
    names = [row['name'] for row in c.execute(
        'SELECT DISTINCT a.name FROM journal_lines l JOIN journals j ON j.id=l.journal_id'
        ' JOIN accounts a ON a.id=l.account_id'
        ' WHERE j.source_kind=? AND j.source_id=? ORDER BY a.code', (source_kind, source_id))]
    return {'ledger': register['name'] if register else '', 'accounts': ' · '.join(names)}


def party_ledger(c, filters=None):
    """Applicable bills, payments, advances and reversals for one or all parties."""
    filters = filters or {}
    party_id = filters.get('party_id') or None
    ledger_id = filters.get('ledger_id') or None
    if ledger_id and not store.get_ledger(c, ledger_id):
        raise store.Invalid('Register not found.')
    if party_id and not get_party(c, party_id):
        raise store.Invalid('Party not found.')
    dfrom, dto = _period(filters.get('from')), _period(filters.get('to'))
    if dfrom and dto and dfrom > dto:
        raise store.Invalid('From date must be on or before To date.')
    rows = []

    def cancelled(row, rev):
        # a reviewed journal reversal cancelled this posting (2.8.1 design): show it, so the party agrees with the books
        if rev:
            rows.append({**row, 'date': rev['source_date'][:10], 'kind': 'journal_reversal', 'balance': -row['balance'],
                         'description': 'Reviewed journal reversal · ' + (row['description'] or ''),
                         'status': 'reviewed', 'posted': 1})
    bill_sql = 'SELECT * FROM payable_bills WHERE archived_at IS NULL'
    bill_args = []
    if ledger_id:
        bill_sql += ' AND ledger_id=?'
        bill_args.append(ledger_id)
    for bill in c.execute(bill_sql, bill_args):
        bill = dict(bill)
        pid, status = party_from_text(c, bill['party'], create_proposal=False)
        if party_id and pid != party_id:
            continue
        party = get_party(c, pid) if pid else None
        context = source_context(c, 'bill', bill['id'], bill['ledger_id'])
        rows.append({'date': bill['invoice_date'], 'reference': bill['reference'] or bill['id'],
                     'description': bill['description'], 'party': party['name'] if party else bill['party'],
                     'party_id': pid, 'kind': 'bill', 'amount': bill['amount'], 'balance': bill['amount'],
                     'ledger_id': bill['ledger_id'], 'ledger': context['ledger'], 'accounts': context['accounts'],
                     'source_id': bill['id'], 'status': status,
                     'posted': 1 if c.execute("SELECT 1 FROM journals WHERE source_kind='bill' AND source_id=?", (bill['id'],)).fetchone() else 0})
        cancelled(rows[-1], reviewed_reversal_of(c, 'bill', bill['id'], 'bill_repost'))
    for row in c.execute('SELECT s.*,e.date expense_date,e.voucher,e.description expense_description FROM payable_settlements s'
                         ' LEFT JOIN expenses e ON e.id=s.expense_id'):
        item = dict(row)
        if item['unlinked_at']:
            continue
        bill = c.execute('SELECT * FROM payable_bills WHERE id=?', (item['bill_id'],)).fetchone()
        if not bill or (ledger_id and bill['ledger_id'] != ledger_id):
            continue
        pid, status = party_from_text(c, bill['party'], create_proposal=False)
        if party_id and pid != party_id:
            continue
        posting = c.execute("SELECT id FROM journals WHERE source_kind='settlement' AND source_id=?", (item['id'],)).fetchone()
        reversed_by = posting and c.execute("SELECT * FROM journals WHERE source_kind='journal_reversal' AND reversal_of=? ORDER BY rowid LIMIT 1",
                                            (posting['id'],)).fetchone()
        if posting and not reversed_by and not settlement_posted(c, item['id']):
            continue    # its payment entry was deleted and the posting compensated; the bill is in review
        party = get_party(c, pid) if pid else None
        context = source_context(c, 'settlement', item['id'], bill['ledger_id'])
        rows.append({'date': item['expense_date'] or item['created_at'][:10],
                     'reference': item['expense_date'] and item['voucher'] or item['id'],
                     'description': item['expense_description'] or ('Reversal · ' + bill['description']),
                     'party': party['name'] if party else bill['party'], 'party_id': pid,
                     'kind': 'refund' if item['amount'] < 0 else 'payment',
                     'amount': item['amount'], 'balance': -item['amount'],
                     'ledger_id': bill['ledger_id'], 'ledger': context['ledger'], 'accounts': context['accounts'],
                     'source_id': item['id'], 'status': status,
                     'posted': 1 if posting else 0})
        cancelled(rows[-1], reversed_by)
    for row in c.execute('SELECT * FROM advances' + (' WHERE ledger_id=?' if ledger_id else ''),
                          (ledger_id,) if ledger_id else ()):
        item = dict(row)
        if party_id and item['party_id'] != party_id:
            continue
        party = get_party(c, item['party_id']) if item['party_id'] else None
        context = source_context(c, 'advance', item['id'], item['ledger_id'])
        rows.append({'date': item['date'], 'reference': item['expense_id'] or item['id'],
                     'description': item['description'], 'party': party['name'] if party else '',
                     'party_id': item['party_id'], 'kind': 'advance_reversal' if item['reverses_id'] else 'advance',
                     'amount': item['amount'],
                     'balance': item['amount'] if item['reverses_id'] else -item['amount'],
                     'ledger_id': item['ledger_id'], 'ledger': context['ledger'], 'accounts': context['accounts'],
                     'source_id': item['id'], 'status': 'reviewed' if item['party_id'] else 'unresolved', 'posted': 1})
        if not item['reverses_id']:
            cancelled(rows[-1], reviewed_reversal_of(c, 'advance', item['id']))
    inv_sql = 'SELECT * FROM receivable_invoices WHERE archived_at IS NULL'
    inv_args = []
    if ledger_id:
        inv_sql += ' AND ledger_id=?'
        inv_args.append(ledger_id)
    for row in c.execute(inv_sql, inv_args):
        invoice = dict(row)
        pid, status = party_from_text(c, invoice['party'], create_proposal=False)
        if party_id and pid != party_id:
            continue
        party = get_party(c, pid) if pid else None
        context = source_context(c, 'invoice', invoice['id'], invoice['ledger_id'])
        rows.append({'date': invoice['invoice_date'], 'reference': invoice['reference'] or invoice['id'],
                     'description': invoice['description'], 'party': party['name'] if party else invoice['party'],
                     'party_id': pid, 'kind': 'invoice', 'amount': invoice['amount'], 'balance': invoice['amount'],
                     'ledger_id': invoice['ledger_id'], 'ledger': context['ledger'], 'accounts': context['accounts'],
                     'source_id': invoice['id'], 'status': status,
                     'posted': 1 if c.execute("SELECT 1 FROM journals WHERE source_kind='invoice' AND source_id=?", (invoice['id'],)).fetchone() else 0})
        cancelled(rows[-1], reviewed_reversal_of(c, 'invoice', invoice['id'], 'invoice_repost'))
    for row in c.execute('SELECT r.*,i.party,i.ledger_id FROM receivable_receipts r'
                         ' JOIN receivable_invoices i ON i.id=r.invoice_id'
                         + (' WHERE i.ledger_id=?' if ledger_id else ''),
                         (ledger_id,) if ledger_id else ()):
        item = dict(row)
        if item['unlinked_at']:
            continue
        pid, status = party_from_text(c, item['party'], create_proposal=False)
        if party_id and pid != party_id:
            continue
        party = get_party(c, pid) if pid else None
        context = source_context(c, 'receipt', item['id'], item['ledger_id'])
        rows.append({'date': item['receipt_date'][:10], 'reference': item['reference'] or item['id'],
                     'description': 'Customer refund' if item['amount'] < 0 else 'Customer receipt',
                     'party': party['name'] if party else item['party'], 'party_id': pid,
                     'kind': 'refund' if item['amount'] < 0 else 'receipt',
                     'amount': item['amount'], 'balance': -item['amount'],
                     'ledger_id': item['ledger_id'], 'ledger': context['ledger'], 'accounts': context['accounts'],
                     'source_id': item['id'], 'status': status,
                     'posted': 1 if c.execute("SELECT 1 FROM journals WHERE source_kind='receipt' AND source_id=?", (item['id'],)).fetchone() else 0})
        cancelled(rows[-1], reviewed_reversal_of(c, 'receipt', item['id']))
    for row in c.execute('SELECT * FROM credit_notes' + (' WHERE ledger_id=?' if ledger_id else ''),
                          (ledger_id,) if ledger_id else ()):
        credit = dict(row)
        if credit['archived_at']:
            continue
        pid, status = party_from_text(c, credit['party'], create_proposal=False)
        if party_id and pid != party_id:
            continue
        party = get_party(c, pid) if pid else None
        context = source_context(c, 'credit', credit['id'], credit['ledger_id'])
        rows.append({'date': credit['credit_date'][:10], 'reference': credit['reference'] or credit['id'],
                     'description': credit['description'], 'party': party['name'] if party else credit['party'],
                     'party_id': pid, 'kind': 'credit', 'amount': credit['amount'], 'balance': -credit['amount'],
                     'ledger_id': credit['ledger_id'], 'ledger': context['ledger'], 'accounts': context['accounts'],
                     'source_id': credit['id'], 'status': status,
                     'posted': 1 if c.execute("SELECT 1 FROM journals WHERE source_kind='credit' AND source_id=?", (credit['id'],)).fetchone() else 0})
        reversed_by = reviewed_reversal_of(c, 'credit', credit['id'])
        cancelled(rows[-1], reversed_by)
        if credit['reversed_at'] and not reversed_by:     # its screen reversal posts nothing after a journal reversal
            rows.append({'date': credit['credit_date'][:10], 'reference': credit['reference'] or credit['id'],
                         'description': 'Credit note reversed', 'party': party['name'] if party else credit['party'],
                         'party_id': pid, 'kind': 'credit_reversal', 'amount': credit['amount'], 'balance': credit['amount'],
                         'ledger_id': credit['ledger_id'], 'ledger': context['ledger'], 'accounts': context['accounts'],
                         'source_id': credit['id'], 'status': 'reviewed',
                         'posted': 1 if c.execute("SELECT 1 FROM journals WHERE source_kind='credit_reversal' AND source_id LIKE ?", (credit['id'] + ':%',)).fetchone() else 0})
    rows.sort(key=lambda r: (r['date'], r['kind'], r['source_id']))
    balances = defaultdict(int)
    for row in rows:
        balances[row['party_id'] or row['party']] += row['balance']
        row['running'] = balances[row['party_id'] or row['party']]
    selected = [r for r in rows if (not dfrom or r['date'] >= dfrom) and (not dto or r['date'] <= dto)]
    before = [r for r in rows if dfrom and r['date'] < dfrom]
    openings = {}
    for row in before:
        openings[row['party_id'] or row['party']] = row['running']
    key = party_id or (selected[-1]['party_id'] or selected[-1]['party'] if selected else None)
    opening = (openings.get(key) if key in openings else 0) if party_id else 0
    return {'party': get_party(c, party_id) if party_id else None, 'opening': opening, 'rows': selected,
            'closing': (selected[-1]['running'] if selected else openings.get(key, 0)) if party_id else 0,
            'openings': openings, 'balances': dict(balances),
            'unresolved': sum(1 for row in selected if row['status'] != 'reviewed')}


def _export_items(rows):
    items = []
    for row in rows:
        delta = int(row.get('debit') or 0) - int(row.get('credit') or 0)
        if row.get('balance') is not None:
            delta = int(row['balance'])
        label = row.get('description') or ''
        if row.get('party'):
            label += ' - ' + row['party']
        if row.get('debit') is not None:
            label += f" - Dr {row['debit']:,} / Cr {row['credit']:,}"
        source_kind = str(row.get('source_kind') or 'journal').replace('_', ' ')
        items.append({'date': row['date'], 'voucher': str(row.get('reference') or '')[:60],
                      'description': label[:500], 'qty': 1, 'amount': abs(delta),
                      'category': source_kind.title(), 'subcategory': '',
                      'direction': 'expense' if delta >= 0 else 'adjustment'})
    return items


def export_ledger(c, filters, fmt, fontdir):
    """Reuse the existing PDF/Excel report builders for ledger evidence exports."""
    kind = filters.get('kind', 'account')
    data = party_ledger(c, filters) if kind == 'party' else ledger(c, filters)
    title = ((data.get('party') or {}).get('name') if kind == 'party' and data.get('party')
             else (data.get('account') or {}).get('name') if data.get('account') else 'Accounting ledger')
    if not title:
        raise store.Invalid('Choose an account or party to export.')
    ledger_stub = {'type': 'plot', 'name': str(title), 'address': '',
                   'opening': int(data.get('opening') or 0)}
    items = _export_items(data['rows'])
    note = (f"Accounting {kind} - {filters.get('from') or 'all dates'} to {filters.get('to') or 'all dates'}"
            f" - closing {int(data.get('closing') or 0):,}")
    if fmt == 'xlsx':
        import ledger_excel
        payload = ledger_excel.filtered_sheet_bytes(
            ledger_stub, items, carry=ledger_stub['opening'] if filters.get('from') else None,
            carry_date=filters.get('from'), note=note)
        return payload, 'accounting-ledger.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    if fmt == 'pdf':
        import report_pdf
        payload = report_pdf.build(ledger_stub, items, filters.get('from'), filters.get('to'),
                                   fontdir=str(fontdir),
                                   options={'mode': 'full', 'vouchers': True, 'signatures': False,
                                            'receipts': False, 'notes': note})
        return payload, 'accounting-ledger.pdf', 'application/pdf'
    raise store.Invalid('Choose PDF or Excel for this export.')


def state(c):
    """All master data the UI needs, in one read-only response."""
    ensure_defaults(c)
    ensure_account_mappings(c)
    return {'accounts': accounts(c), 'parties': parties(c), 'mappings': mapping_preview(c),
            'category_accounts': [{'scope': scope, 'category': category, 'key': key}
                                  for (scope, category, _), key in CATEGORY_ACCOUNTS.items()],
            'party_mappings': [dict(r) for r in c.execute('SELECT * FROM party_mappings ORDER BY source_value')],
            'opening_balances': opening_balances(c)}


def merge_preview(current, incoming):
    """Read-only counts shown in Backup Verify before the owner opts into Merge."""
    def count(conn, table):
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
            return 0
        return conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
    return {'accounts': count(incoming, 'accounts'), 'parties': count(incoming, 'parties'),
            'mappings': count(incoming, 'account_mappings') + count(incoming, 'party_mappings'),
            'journals': count(incoming, 'journals'), 'advances': count(incoming, 'advances'),
            'opening_balances': count(incoming, 'opening_balances')}


def merge(current, incoming, batch=None, source='restore', ledger_map=None, expense_map=None):
    """Copy unseen stable accounting records. Repeated restores add no duplicates."""
    lmap = ledger_map or {}
    emap = expense_map or {}
    result = {'accounts_added': 0, 'accounts_already_here': 0, 'accounts_conflicted': 0,
              'parties_added': 0, 'parties_already_here': 0, 'parties_conflicted': 0,
              'mappings_added': 0, 'mappings_already_here': 0, 'mappings_conflicted': 0,
              'journals_added': 0, 'journals_already_here': 0, 'journals_conflicted': 0,
              'advances_added': 0, 'advances_already_here': 0, 'advances_conflicted': 0,
              'opening_balances_added': 0, 'opening_balances_already_here': 0,
              'opening_balances_conflicted': 0, 'operations_conflicted': 0}
    install(current)
    ensure_defaults(current)
    install(incoming)

    def copy(table, fields, counter, conflict, already, check=None, remap=None):
        added_ids = set()
        for row in incoming.execute(f'SELECT * FROM {table} ORDER BY rowid'):
            entity = dict(row)
            if remap:
                remap(entity)
            values = {field: entity.get(field) for field in fields}
            local = current.execute(f'SELECT * FROM {table} WHERE id=?', (entity['id'],)).fetchone()
            if local:
                mine = dict(local)
                same = mine == entity
                if table == 'accounts' and mine['builtin'] and entity['builtin']:
                    # Default accounts have stable IDs but each book seeds its own timestamps.
                    timestamps = ('created_at', 'updated_at')
                    same = ({k: v for k, v in mine.items() if k not in timestamps}
                            == {k: v for k, v in entity.items() if k not in timestamps})
                if same:
                    result[already] += 1
                else:
                    result[conflict] += 1
                continue
            if check and not check(entity):
                result[conflict] += 1
                continue
            try:
                current.execute(f'INSERT INTO {table}({",".join(fields)}) VALUES ({",".join("?" for _ in fields)})',
                                tuple(values[field] for field in fields))
                result[counter] += 1
                added_ids.add(entity['id'])
            except sqlite3.IntegrityError:
                result[conflict] += 1
        return added_ids

    account_fields = ('id', 'code', 'name', 'parent_id', 'account_type', 'normal_balance', 'grouping',
                      'active', 'builtin', 'system_key', 'created_at', 'updated_at', 'sort_order')
    copy('accounts', account_fields, 'accounts_added', 'accounts_conflicted', 'accounts_already_here',
         lambda e: not current.execute('SELECT 1 FROM accounts WHERE code=?', (e['code'],)).fetchone())
    party_fields = ('id', 'code', 'name', 'kind', 'contact', 'mobile', 'whatsapp', 'market', 'address',
                    'notes', 'active', 'created_at', 'updated_at')
    copy('parties', party_fields, 'parties_added', 'parties_conflicted', 'parties_already_here',
         lambda e: not current.execute('SELECT 1 FROM parties WHERE code=?', (e['code'],)).fetchone())
    account_mapping_fields = ('id', 'source_kind', 'scope', 'source_value', 'account_id', 'fingerprint', 'status',
                              'created_at', 'reviewed_at')
    party_mapping_fields = ('id', 'source_kind', 'source_value', 'party_id', 'fingerprint', 'status',
                            'created_at', 'reviewed_at')
    for table, fields, match_keys in (('account_mappings', account_mapping_fields,
                                       ('source_kind', 'scope', 'source_value')),
                                      ('party_mappings', party_mapping_fields,
                                       ('source_kind', 'source_value'))):
        for row in incoming.execute(f'SELECT * FROM {table}'):
            entity = dict(row)
            if table == 'account_mappings' and entity.get('source_kind') in ('bill', 'invoice', 'credit', 'cash_account') and entity.get('scope') in lmap:
                target_scope = lmap[entity['scope']]
                if target_scope:
                    entity['scope'] = target_scope
            local = current.execute('SELECT * FROM ' + table + ' WHERE ' + ' AND '.join(
                f'{key}=?' for key in match_keys), tuple(entity[key] for key in match_keys)).fetchone()
            if local:
                result['mappings_already_here' if dict(local) == entity else 'mappings_conflicted'] += 1
                continue
            try:
                current.execute(f'INSERT INTO {table}({",".join(fields)}) VALUES ({",".join("?" for _ in fields)})',
                                tuple(entity.get(field) for field in fields))
                result['mappings_added'] += 1
            except sqlite3.IntegrityError:
                result['mappings_conflicted'] += 1
    journal_fields = ('id', 'source_kind', 'source_id', 'source_date', 'description', 'ledger_id', 'party_id',
                      'op_id', 'digest', 'needs_review', 'backfilled', 'reversal_of', 'created_at')
    def journal_remap(entity):
        if entity.get('ledger_id') in lmap and lmap[entity['ledger_id']]:
            entity['ledger_id'] = lmap[entity['ledger_id']]
    def journal_ok(entity):
        local = current.execute('SELECT * FROM journals WHERE source_kind=? AND source_id=?',
                                (entity['source_kind'], entity['source_id'])).fetchone()
        if local:
            return local['digest'] == entity['digest']
        # Every account of this journal must be here. Otherwise a line would point at an
        # account that could not be merged (journal_lines has no account foreign key),
        # leaving a journal that looks posted but is silently unbalanced in the ledger.
        return all(current.execute('SELECT 1 FROM accounts WHERE id=?', (row[0],)).fetchone()
                   for row in incoming.execute('SELECT DISTINCT account_id FROM journal_lines WHERE journal_id=?',
                                               (entity['id'],)))
    added_journal_ids = copy('journals', journal_fields, 'journals_added', 'journals_conflicted', 'journals_already_here', journal_ok, journal_remap)
    for row in incoming.execute('SELECT * FROM journal_lines'):
        entity = dict(row)
        if entity['journal_id'] not in added_journal_ids:
            continue
        try:
            current.execute('INSERT INTO journal_lines(id,journal_id,account_id,debit,credit,narration)'
                            ' VALUES (?,?,?,?,?,?)',
                            (entity['id'], entity['journal_id'], entity['account_id'], entity['debit'],
                             entity['credit'], entity['narration']))
        except sqlite3.IntegrityError:
            pass
    for row in incoming.execute('SELECT * FROM accounting_operations'):
        entity = dict(row)
        local = current.execute('SELECT * FROM accounting_operations WHERE id=?', (entity['id'],)).fetchone()
        if local:
            if dict(local) != entity:
                result['operations_conflicted'] += 1
            continue
        try:
            current.execute('INSERT INTO accounting_operations(id,digest,result) VALUES (?,?,?)',
                            (entity['id'], entity['digest'], entity['result']))
        except sqlite3.IntegrityError:
            result['operations_conflicted'] += 1
    advance_fields = ('id', 'expense_id', 'party_id', 'ledger_id', 'date', 'description', 'amount',
                      'payment_account_id', 'reverses_id', 'created_at')
    def advance_remap(entity):
        if entity.get('ledger_id') in lmap and lmap[entity['ledger_id']]:
            entity['ledger_id'] = lmap[entity['ledger_id']]
        if entity.get('expense_id') in emap:
            entity['expense_id'] = emap[entity['expense_id']]
    def advance_ok(entity):
        exp = store.get_expense(current, entity['expense_id'])
        if not exp or exp['ledger_id'] != entity['ledger_id']:
            return False
        if current.execute('SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL', (entity['expense_id'],)).fetchone():
            return False
        if entity.get('reverses_id') is None and current.execute('SELECT 1 FROM advances WHERE expense_id=? AND reverses_id IS NULL', (entity['expense_id'],)).fetchone():
            return False
        return True
    copy('advances', advance_fields, 'advances_added', 'advances_conflicted', 'advances_already_here', advance_ok, advance_remap)
    opening_fields = ('id', 'account_id', 'effective_date', 'side', 'amount', 'note', 'journal_id',
                      'revision', 'reviewed_at', 'reviewed_by', 'created_at')
    def opening_ok(entity):
        local = current.execute('SELECT 1 FROM opening_balances WHERE account_id=? AND revision=?',
                                (entity['account_id'], entity['revision'])).fetchone()
        return not local
    copy('opening_balances', opening_fields, 'opening_balances_added', 'opening_balances_conflicted',
         'opening_balances_already_here', opening_ok)
    ensure_missing_journals(current)
    store.hist(current, 'import', 'accounts', batch or 'accounting-merge', None,
               'Chart of Accounts and party master reviewed during Merge',
               after=result, batch=batch, source=source)
    return result
