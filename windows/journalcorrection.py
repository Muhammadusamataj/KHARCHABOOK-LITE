"""Read-only journal register and audit-safe reversal of arbitrary posted journals.

Bills, invoices, receipts, credits, cash/bank transfers and opening balances each
have their own correction screen. A generic journal can still be wrong, so this
module exposes the exact posted journals and their lines and lets a reviewer
post one compensating reversal: every original line is copied with its
debit and credit swapped. The original journal and its lines are never rewritten;
both versions stay visible in the account and party ledgers and cancel exactly.
Nothing here infers revenue, cash, capital or a balancing figure, and a journal
can carry at most one reviewed reversal.
"""
from datetime import date
import re

import accounting
import store


def identifier(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{32}', value):
        raise store.Invalid(f'Choose a valid “{label}”.')
    return value


def text(value, limit, label, required=False):
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        raise store.Invalid(f'Enter a valid “{label}”.')
    return value.strip()


def document_date(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise store.Invalid(f'Enter a valid “{label}”.')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise store.Invalid(f'Enter a valid “{label}”.') from None


def journal_lines(c, journal_id):
    return [dict(line) for line in c.execute(
        'SELECT * FROM journal_lines WHERE journal_id=? ORDER BY rowid', (journal_id,))]


def journals(c, filters=None):
    """Read-only register of posted journals with their exact lines."""
    filters = filters or {}
    from_date = document_date(filters['from'], 'from date') if filters.get('from') else None
    to_date = document_date(filters['to'], 'to date') if filters.get('to') else None
    if from_date and to_date and from_date > to_date:
        raise store.Invalid('From date must be on or before to date.')
    ledger_id = filters.get('ledger_id') or filters.get('ledger') or None
    kind = filters.get('kind') or None
    review_only = bool(filters.get('review'))

    corrected = {row[0] for row in c.execute(
        "SELECT reversal_of FROM journals WHERE source_kind='journal_reversal' AND reversal_of IS NOT NULL")}
    rows = []
    for journal in c.execute('SELECT * FROM journals ORDER BY source_date, created_at, rowid'):
        journal = dict(journal)
        if ledger_id and journal['ledger_id'] != ledger_id:
            continue
        if kind and journal['source_kind'] != kind:
            continue
        if from_date and journal['source_date'] < from_date:
            continue
        if to_date and journal['source_date'] > to_date:
            continue
        if review_only and not journal['needs_review']:
            continue
        party = accounting.get_party(c, journal['party_id']) if journal['party_id'] else None
        register = store.get_ledger(c, journal['ledger_id']) if journal['ledger_id'] else None
        lines = []
        for line in journal_lines(c, journal['id']):
            account = accounting.get_account(c, line['account_id'])
            lines.append({'account_id': line['account_id'],
                          'code': account['code'] if account else '',
                          'name': account['name'] if account else 'Unknown account',
                          'debit': line['debit'], 'credit': line['credit'],
                          'narration': line['narration'] or ''})
        debit = sum(line['debit'] for line in lines)
        credit = sum(line['credit'] for line in lines)
        rows.append({'id': journal['id'], 'source_kind': journal['source_kind'],
                     'source_id': journal['source_id'], 'date': journal['source_date'],
                     'description': journal['description'], 'ledger_id': journal['ledger_id'],
                     'ledger': register['name'] if register else '',
                     'party_id': journal['party_id'], 'party': party['name'] if party else '',
                     'needs_review': bool(journal['needs_review']),
                     'reversal_of': journal['reversal_of'],
                     'is_reversal': journal['source_kind'] == 'journal_reversal',
                     'corrected': journal['id'] in corrected,
                     'lines': lines, 'debit': debit, 'credit': credit,
                     'balanced': debit == credit and debit > 0,
                     'created_at': journal['created_at']})
    return {'journals': rows, 'count': len(rows),
            'review_required': sum(1 for row in rows if row['needs_review']),
            'unbalanced': sum(1 for row in rows if not row['balanced']),
            'from': from_date, 'to': to_date}


# These journals are produced by a document's own correction/archive screens.
# A generic reversal would leave the sub-ledger open and let the document's
# screen post the same reversal a second time, so it is not offered here.
DOCUMENT_CORRECTION_KINDS = {
    'bill_correction', 'bill_repost', 'invoice_correction', 'invoice_repost',
    'settlement_unlink', 'settlement_relink', 'receipt_unlink', 'credit_reversal',
    'cash_bank_transfer_reversal', 'opening_balance_reversal', 'journal_reversal',
}


def reverse(c, data, source='desktop'):
    """Post one balanced compensating reversal; the original stays in history."""
    journal_id = identifier(data.get('journal_id'), 'journal')
    reason = text(data.get('reason') or '', 200, 'reason', required=True)
    journal = c.execute('SELECT * FROM journals WHERE id=?', (journal_id,)).fetchone()
    if not journal:
        raise store.Invalid('Journal not found.')
    journal = dict(journal)
    if journal['reversal_of'] or journal['source_kind'] == 'journal_reversal' \
            or journal['source_kind'] in DOCUMENT_CORRECTION_KINDS:
        raise store.Invalid('This correction belongs to a bill, invoice or other document. '
                            'Open that document and use its own correction or archive action.')
    if c.execute("SELECT 1 FROM journals WHERE source_kind='journal_reversal' AND reversal_of=?",
                 (journal_id,)).fetchone():
        raise store.Invalid('This journal already has a reviewed reversal.')
    if journal['source_kind'] == 'advance' and c.execute(
            'SELECT 1 FROM advances WHERE reverses_id=? LIMIT 1', (journal['source_id'],)).fetchone():
        # the advance screen already reversed it; a second reversal would count the money back twice
        raise store.Invalid('This advance was already reversed on the advance screen. '
                            'Reversing it again would count the money back twice.')
    lines = journal_lines(c, journal_id)
    if not lines:
        raise store.Invalid('This journal has no lines to reverse.')
    debit = sum(line['debit'] for line in lines)
    credit = sum(line['credit'] for line in lines)
    if debit != credit or debit <= 0:
        raise store.Invalid('This journal is not balanced and cannot be reversed.')
    for line in lines:
        if not accounting.get_account(c, line['account_id']):
            raise store.Invalid('A posting account on this journal no longer exists.')
    reverse_lines = [{'account_id': line['account_id'], 'debit': line['credit'],
                      'credit': line['debit'], 'narration': 'Reviewed reversal · ' + (line['narration'] or 'journal line')}
                     for line in lines]
    op_id = identifier(data.get('op_id'), 'operation ID')
    description = 'Reviewed journal reversal' + (' · ' + reason if reason else '')
    # The route records the caller's op_id in accounting_operations for replay;
    # use a derived id for the journal itself so the two records do not collide.
    journal_op = accounting.stable_id('journal-reversal', op_id)
    result = accounting.post_journal(
        c, 'journal_reversal', journal_id + ':' + op_id, journal['source_date'],
        description, journal['ledger_id'], journal['party_id'], reverse_lines,
        op_id=journal_op, needs_review=1, reversal_of=journal_id, source=source)
    store.hist(c, 'reverse', 'journal', journal_id, journal['ledger_id'],
               'Journal reversal reviewed' + (' · ' + reason if reason else ''),
               before={'debit': debit, 'credit': credit},
               after={'reversal_id': result['id'], 'lines': len(lines), 'reason': reason},
               batch=op_id, source=source)
    return {'journal_id': journal_id, 'reversal_id': result['id'],
            'lines': len(lines), 'amount': debit}
