"""Tidy up: heads (categories) suggested for unclear entries, and plain data-health checks.

Read-only except apply_heads(), which changes ONLY the head of entries the owner ticked, in one
history batch that can be undone. Nothing is changed automatically.
"""
import datetime, re, uuid
from collections import Counter, defaultdict

import ask, assist, importer, store

UNCLEAR = ('Miscellaneous', 'Other', '')
# Extra everyday words seen in real Pakistani construction / household books, on top of the import keywords.
EXTRA = [('Farm', ['losan', 'cow feed', 'cows feed', 'cattle feed', 'animal feed', 'cows minerals', 'cow minerals', 'cattle minerals', 'fertilizer',
                   'fertiliser', 'plough', 'hal tractor', 'chara', 'wanda']),   # farm costs kept apart from construction Material
         ('Material', ['rait', 'ret', 'reti', 'matti', 'mitti', 'termite', 'spray', 'hardware', 'nails', 'keel', 'sariya', 'cement', 'sand',
                       'crush', 'bajri', 'gera', 'brick', 'eent', 'tiles', 'marble', 'pipe', 'paint', 'wood', 'lakri', 'sanitary',
                       'site store', 'store items']),
         ('Labour', ['labour', 'labor', 'mazdoor', 'mistri', 'mason', 'plumbing', 'plumber', 'electrician', 'carpenter', 'painter', 'dihari',
                     'maali', 'gardener']),
         ('Water', ['water', 'pani', 'bouzer', 'bowser', 'tanker']),
         ('Security', ['watchman', 'chowkidar', 'guard', 'security']),
         ('Rent', ['rent']),
         ('Salary', ['salary', 'tankhwah', 'tankhwa']),
         ('Refreshment', ['refreshment', 'chai', 'khana', 'lunch', 'dinner']),
         ('Charity', ['sadqa', 'sadqah', 'zakat', 'khairat', 'donation', 'charity']),
         ('Professional Fees', ['architect', 'naqsha', 'engineer', 'soil test', 'compaction', 'lawyer', 'consultant']),
         ('Government Fees', ['rda', 'lda', 'cda', 'possession', 'submission', 'noc', 'mutation'])]
TRANSFER = re.compile(r'\b(transfer(?:red)?\s+to|bank\s*a/?c|bank\s*acc|deposit(?:ed)?\s+(?:in|to)|withdraw(?:al|n)?|atm)\b', re.I)
DISMISS_KEY = re.compile(r'(zero|transfer|future|receipt|duplicate)(:[\w-]+)+')
BIG_NO_RECEIPT = 10000


def _history(c):
    """item -> Counter(head) from entries that already have a clear head."""
    h = defaultdict(Counter)
    for r in c.execute("SELECT description, category FROM expenses WHERE direction='expense'"):
        if (r['category'] or '') in UNCLEAR:
            continue
        key = assist.item_key(r['description'])
        if key:
            h[key][r['category']] += 1
    return h


def _canon(word):
    for group in ask.SYNONYMS:
        if word in group:
            return min(group)
    return word


def _similar_head(description, history):
    """Fallback when no exact item or keyword matched: a word shared with a clear past entry."""
    for word in (assist.item_key(description) or '').split():
        if len(word) < 3:
            continue
        canon = _canon(word)
        found = Counter()
        for key, heads in history.items():
            if any(_canon(part) == canon for part in key.split()):
                found.update(heads)
        if found:
            head, n = found.most_common(1)[0]
            return head, f'similar to past {canon} entries'   # weak: shown unticked
    return None, None


def suggest(description, ledger_type, history):
    """(head, reason) or (None, None). The book's own history wins; then everyday words."""
    if TRANSFER.search(str(description or '')):
        return None, 'looks like money moved between accounts (see Things to check)'
    key = assist.item_key(description)
    if key and history.get(key):
        head, n = history[key].most_common(1)[0]
        return head, f'{n} past entr{"y" if n == 1 else "ies"} for “{key}”'
    text = ' ' + str(description or '').lower() + ' '
    lists = (importer.KEYWORDS_PLOT + importer.KEYWORDS_GENERAL) if ledger_type == 'plot' else (importer.KEYWORDS_GENERAL + importer.KEYWORDS_PLOT)
    for head, words in lists + EXTRA:
        hit = next((w for w in words if re.search(r'(?<![a-z])' + re.escape(w), text)), None)
        if hit:
            return head, f'the word “{hit}”'
    return _similar_head(description, history)


def keyword_lists(scope):
    """Word lists for the entry form's head suggestion: this register's kind first, then the rest."""
    first, second = (importer.KEYWORDS_GENERAL, importer.KEYWORDS_PLOT) if scope == 'general' else (importer.KEYWORDS_PLOT, importer.KEYWORDS_GENERAL)
    return [[h, list(w)] for h, w in first + second + EXTRA]


def _attachments(c):
    try:
        return {r[0] for r in c.execute("SELECT DISTINCT expense_id FROM attachments WHERE deleted_at IS NULL")}
    except Exception:
        return set()


def _dismissed(c):
    return set(store.get_meta(c, 'tidy_dismissed', []) or [])


def review(c, today=None):
    """Everything the Tidy up sheet shows. Read-only."""
    today = today or datetime.date.today()
    rows = [dict(r) for r in c.execute(
        "SELECT e.id, e.ledger_id, l.name ledger, l.type ledger_type, e.date, e.description, e.amount, e.direction, e.category "
        "FROM expenses e JOIN ledgers l ON l.id=e.ledger_id ORDER BY e.date DESC, e.created_at DESC")]
    history = _history(c)
    dismissed = _dismissed(c)
    heads = []
    for r in rows:
        if (r['category'] or '') not in UNCLEAR or r['direction'] != 'expense':
            continue
        head, why = suggest(r['description'], r['ledger_type'], history)
        heads.append({**_pub(r), 'scope': r['ledger_type'], 'suggested': head, 'reason': why, 'weak': bool(why and why.startswith('similar to past'))})
    checks = []
    with_receipt = _attachments(c)
    import project_file
    not_required = {k[len(project_file.RECEIPT_OPTIONAL_PREFIX):] for k, v in c.execute("SELECT key,value FROM app_meta WHERE key LIKE ?", (project_file.RECEIPT_OPTIONAL_PREFIX + '%',)) if v == 'true'}
    try:
        import purchase_groups
        shared = set()
        for lid in {r['ledger_id'] for r in rows}:
            shared |= set(purchase_groups.by_register(c, lid))
    except Exception:
        shared = set()
    seen = defaultdict(list)
    for r in rows:
        k = (r['ledger_id'], r['date'], r['amount'])
        if r['amount'] > 0:
            seen[k].append(r)
        add = lambda kind, text, **extra: None if f'{kind}:{r["id"]}' in dismissed else checks.append(
            {'kind': kind, 'key': f'{kind}:{r["id"]}', 'text': text, 'entries': [_pub(r)], **extra})
        if r['amount'] == 0:
            add('zero', 'This entry has an amount of Rs 0. Enter the real amount, or delete it if it was a mistake.')
        if r['direction'] == 'expense' and TRANSFER.search(r['description'] or ''):
            add('transfer', 'This looks like money moved between your own accounts, not money spent. As an expense it makes your total look higher than it is.')
        if r['date'] > today.isoformat():
            add('future', 'This entry is dated in the future. Check the date.')
        if r['direction'] == 'expense' and r['amount'] >= BIG_NO_RECEIPT and r['id'] not in with_receipt and r['id'] not in shared and r['id'] not in not_required:
            add('receipt', 'A large entry with no bill or receipt attached. Adding one helps if anyone asks later.')
    for k, group in seen.items():
        if len(group) < 2:
            continue
        norm = lambda s: re.sub(r'[^a-z0-9]+', ' ', str(s or '').lower()).strip()
        def alike(a, b):
            x, y = norm(a['description']), norm(b['description'])
            return x == y or x in y or y in x
        # Compare every entry, not only the first two: A, B, A must still find the two A's.
        left = list(group)
        while left:
            a = left.pop(0)
            found = [b for b in left if alike(a, b)]
            if not found:
                continue
            for b in found:
                left.remove(b)
            cluster = [a, *found]
            key = 'duplicate:' + ':'.join(sorted(x['id'] for x in cluster))
            if key not in dismissed:
                checks.append({'kind': 'duplicate', 'key': key, 'text': 'Two entries in the same register have the same date, amount and description. If one was entered twice, delete it (you can undo).',
                               'entries': [_pub(x) for x in cluster]})
    order = {'zero': 0, 'transfer': 1, 'duplicate': 2, 'future': 3, 'receipt': 4}
    checks.sort(key=lambda x: (order[x['kind']], -max(e['amount'] for e in x['entries'])))
    receipts = [x for x in checks if x['kind'] == 'receipt']
    checks = [x for x in checks if x['kind'] != 'receipt'] + receipts[:30]
    known = {}
    for scope in ('plot', 'general'):
        names = [x['name'] for x in store.list_categories(c, scope, include_inactive=False) if x['name'] not in UNCLEAR]
        for h, _ in keyword_lists(scope):
            if h not in names:
                names.append(h)
        known[scope] = names
    return {'heads': heads, 'checks': checks, 'known_heads': known, 'counts': {'heads': len(heads), 'checks': len(checks), 'receipts': len(receipts)}}


def _pub(r):
    return {'id': r['id'], 'ledger_id': r['ledger_id'], 'ledger': r['ledger'], 'date': r['date'], 'description': r['description'],
            'amount': r['amount'], 'category': r['category']}


def apply_heads(c, changes, source='desktop'):
    """Change only the head of the ticked entries, in one undoable batch."""
    if not isinstance(changes, list) or not changes or len(changes) > 2000:
        raise store.Invalid('Choose at least one entry.')
    batch = 'tidy-heads-' + uuid.uuid4().hex[:10]
    done, failed = 0, []
    for ch in changes:
        if not isinstance(ch, dict):
            raise store.Invalid('Invalid change.')
        eid, head = str(ch.get('id') or ''), re.sub(r'\s+', ' ', str(ch.get('category') or '')).strip()
        if not eid or not head or len(head) > 80:
            raise store.Invalid('Each change needs an entry and a head.')
        before = store.get_expense(c, eid)
        if not before:
            failed.append({'id': eid, 'error': 'Entry not found.'}); continue
        if before['category'] == head and not (before.get('subcategory') or ''):
            continue
        payload = {k: before[k] for k in ('ledger_id', 'date', 'voucher', 'description', 'qty', 'unit', 'rate', 'amount', 'direction')}
        payload.update(category=head, subcategory='')
        try:
            store.update_expense(c, eid, payload, source, batch=batch)
            done += 1
        except store.Invalid as e:
            failed.append({'id': eid, 'error': str(e)})
    return {'updated': done, 'failed': failed, 'batch': batch if done else None}


def dismiss(c, key):
    key = str(key or '')
    if not DISMISS_KEY.fullmatch(key):
        raise store.Invalid('Unknown check.')
    items = list(_dismissed(c))
    if key not in items:
        items.append(key)
        store.set_meta(c, 'tidy_dismissed', items[-2000:])
    return {'dismissed': key}


def dismiss_many(c, keys):
    """Dismiss several checks in one meta write; nothing about the entries changes."""
    if not isinstance(keys, list) or not keys:
        raise store.Invalid('Choose at least one check.')
    if len(keys) > 500:
        raise store.Invalid('Choose at most 500 checks at a time.')
    items = list(_dismissed(c))
    added = []
    for key in keys:
        key = str(key or '')
        if not DISMISS_KEY.fullmatch(key):
            raise store.Invalid('Unknown check.')
        if key not in items:
            items.append(key)
            added.append(key)
    if added:
        store.set_meta(c, 'tidy_dismissed', items[-2000:])
    return {'dismissed': added, 'count': len(added)}
