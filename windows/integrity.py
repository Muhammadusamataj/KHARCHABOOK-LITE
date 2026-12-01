"""Books self-check: one place that knows what the accounts must say (architecture point 1, 2026-12-02).

Every money document (bill, payment link, invoice, receipt, credit note, cash/bank transfer,
advance, opening balance) owns a set of posted journals. Whatever happened to it (edits,
archive, unlink, reversal), the net effect of its journals on each account must equal what the
document says today:
  - an active document: the lines of its latest posting;
  - an archived / reversed / unlinked document: nothing.
Plus: every journal balances; one register entry plays at most one money role (bill payment or
contractor advance); an advance's entry cannot disappear. Two deliberate 2.8.1 rules are respected:
a reviewed journal reversal of a document's latest posting cancels it, and a bill payment whose
register entry was deleted counts as cancelled (its cash is compensated; the bill needs review).

check(c) is read-only and returns {key: detail}. The guard in app.py runs it before and after each
change and refuses a change that makes any document disagree in a new or different way, so old
books with old differences keep working while no change can add a new one.
"""
from collections import defaultdict

ACTIVE_LINE_KINDS = {'bill': 'bill_repost', 'invoice': 'invoice_repost'}


def _journals(c):
    j = {}
    for r in c.execute('SELECT id,source_kind,source_id,reversal_of,rowid FROM journals'):
        j[r['id']] = {'kind': r['source_kind'], 'sid': r['source_id'], 'rev': r['reversal_of'], 'row': r['rowid'], 'lines': []}
    for r in c.execute('SELECT journal_id,account_id,debit,credit FROM journal_lines'):
        if r['journal_id'] in j:
            j[r['journal_id']]['lines'].append((r['account_id'], int(r['debit'] or 0) - int(r['credit'] or 0)))
    return j


def _net(lines):
    out = defaultdict(int)
    for acct, amt in lines:
        out[acct] += amt
    return {a: v for a, v in out.items() if v}


def _has_table(c, name):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())


class _Index:
    def __init__(self, journals):
        self.j = journals
        self.by_kind_sid = {}
        self.by_kind_prefix = defaultdict(list)
        self.reversals = defaultdict(list)
        for jid, x in journals.items():
            self.by_kind_sid[(x['kind'], x['sid'])] = jid
            head = x['sid'].split(':', 1)[0]
            self.by_kind_prefix[(x['kind'], head)].append(jid)
            if x['kind'] == 'journal_reversal' and x['rev']:
                self.reversals[x['rev']].append(jid)

    def exact(self, kind, sid):
        jid = self.by_kind_sid.get((kind, sid))
        return [jid] if jid else []

    def prefixed(self, kind, head):
        """Journals of this kind whose source id is '<head>:...'."""
        return [jid for jid in self.by_kind_prefix.get((kind, head), []) if self.j[jid]['sid'] != head]

    def with_reversals(self, ids):
        out = list(ids)
        for jid in ids:
            out += self.reversals.get(jid, [])
        return out


def _compare(problems, key, label, idx, ids, expected_jid, active, amount=None):
    if expected_jid and idx.reversals.get(expected_jid):
        active = False      # a reviewed journal reversal cancelled the document's latest posting (2.8.1 design)
    ids = idx.with_reversals(ids)
    actual = _net([line for jid in ids for line in idx.j[jid]['lines']])
    expected = _net(idx.j[expected_jid]['lines']) if (active and expected_jid) else {}
    diff = {a: actual.get(a, 0) - expected.get(a, 0) for a in set(actual) | set(expected)}
    diff = {a: v for a, v in diff.items() if v}
    if active and expected_jid and amount is not None:
        posted = sum(v for _, v in idx.j[expected_jid]['lines'] if v > 0)
        if posted != abs(int(amount)):     # the posting itself must carry the document's amount
            diff['posted'] = posted - abs(int(amount))
    if diff:
        problems[key] = {'label': label, 'difference': dict(sorted(diff.items()))}


def check(c):
    """Return {key: {'label': plain words, 'difference': {account_id: debit-minus-credit}}}. Read-only."""
    if not _has_table(c, 'journals'):
        return {}
    journals = _journals(c)
    idx = _Index(journals)
    problems = {}

    for jid, x in journals.items():
        total = sum(v for _, v in x['lines'])
        if total:
            problems['unbalanced:' + jid] = {'label': f'Journal {x["kind"]} {x["sid"]} does not balance', 'difference': {'total': total}}

    def latest(kind, repost, doc_id):
        ids = idx.exact(kind, doc_id) + idx.prefixed(repost, doc_id)
        return max(ids, key=lambda i: journals[i]['row']) if ids else None

    for table, kind, corr, label in (('payable_bills', 'bill', 'bill_correction', 'Bill'),
                                     ('receivable_invoices', 'invoice', 'invoice_correction', 'Invoice')):
        if not _has_table(c, table):
            continue
        repost = ACTIVE_LINE_KINDS[kind]
        for d in c.execute(f'SELECT id,reference,party,archived_at,amount FROM {table}'):
            last = latest(kind, repost, d['id'])
            if not last:
                continue        # not posted yet (older books post on the next accounting read)
            ids = idx.exact(kind, d['id']) + idx.prefixed(repost, d['id']) + idx.prefixed(corr, d['id'])
            _compare(problems, f'{kind}:{d["id"]}', f'{label} {d["reference"] or ""} ({d["party"]})'.replace('  ', ' '),
                     idx, ids, last, not d['archived_at'], d['amount'])

    for table, kind, undo, label, active_sql in (
            ('payable_settlements', 'settlement', 'settlement_unlink', 'Bill payment',
             'unlinked_at IS NULL AND EXISTS (SELECT 1 FROM expenses e WHERE e.id=expense_id)'),   # a deleted payment entry is compensated
            ('receivable_receipts', 'receipt', 'receipt_unlink', 'Invoice receipt', 'unlinked_at IS NULL'),
            ('credit_notes', 'credit', 'credit_reversal', 'Credit note', 'reversed_at IS NULL'),
            ('cash_bank_transfers', 'cash_bank_transfer', 'cash_bank_transfer_reversal', 'Cash/bank transfer', 'reversed_at IS NULL')):
        if not _has_table(c, table):
            continue
        for d in c.execute(f'SELECT id,amount,({active_sql}) AS active FROM {table}'):
            own = idx.exact(kind, d['id'])
            if not own:
                continue
            _compare(problems, f'{kind}:{d["id"]}', label, idx, own + idx.prefixed(undo, d['id']), own[0], bool(d['active']), d['amount'])

    if _has_table(c, 'advances'):
        for d in c.execute('SELECT id,description,amount FROM advances'):
            own = idx.exact('advance', d['id'])
            if own:
                _compare(problems, f'advance:{d["id"]}', 'Contractor advance · ' + (d['description'] or ''), idx, own, own[0], True, d['amount'])

    if _has_table(c, 'opening_balances'):
        current = {}
        for d in c.execute('SELECT account_id,journal_id,revision,amount FROM opening_balances ORDER BY revision'):
            current[d['account_id']] = (d['journal_id'], d['amount'])
        for acct, (jid, value) in current.items():
            if jid not in journals:
                continue
            ids = idx.prefixed('opening_balance', acct) + idx.prefixed('opening_balance_reversal', acct)
            _compare(problems, f'opening:{acct}', 'Opening balance', idx, ids, jid, True, value)

    # one register entry, at most one money role; none once the entry is deleted
    roles = defaultdict(list)
    if _has_table(c, 'payable_settlements'):
        for r in c.execute('SELECT s.id,s.expense_id FROM payable_settlements s JOIN expenses e ON e.id=s.expense_id'
                           ' WHERE s.unlinked_at IS NULL AND s.amount>0'):
            roles[r['expense_id']].append('bill payment')   # deleted payment entries: see the settlement check above
    if _has_table(c, 'advances'):
        for r in c.execute('SELECT a.id,a.expense_id FROM advances a WHERE a.reverses_id IS NULL AND a.expense_id IS NOT NULL'
                           ' AND NOT EXISTS (SELECT 1 FROM advances b WHERE b.reverses_id=a.id)'):
            roles[r['expense_id']].append('contractor advance')
    if roles:
        existing = {r[0] for r in c.execute('SELECT id FROM expenses')}
        for eid, what in roles.items():
            if eid not in existing:
                problems['role:' + eid] = {'label': 'A deleted register entry is still counted as ' + ' and '.join(sorted(what)),
                                           'difference': {'roles': len(what)}}
            elif len(what) > 1:
                problems['role:' + eid] = {'label': 'One register entry is counted as ' + ' and '.join(sorted(what)),
                                           'difference': {'roles': len(what)}}
    return problems


def new_problems(before, after):
    """Problems that appear, or change, in `after` compared with `before`."""
    return {k: v for k, v in after.items() if before.get(k, {}).get('difference') != v['difference']}


def describe(problems, limit=3):
    items = list(problems.values())
    text = '; '.join(p['label'] for p in items[:limit])
    if len(items) > limit:
        text += f' and {len(items) - limit} more'
    return text
