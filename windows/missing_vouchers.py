"""Entries without a voucher number (2.9.x): list them and give them numbers in one go.

Preview first, then confirm: the numbers shown are the numbers saved, or nothing is saved. Numbers continue the
register's own series, never reuse a number already on an entry and never take a number a paired phone is holding.
By default the entries of one date share one number (the owner's habit: one voucher for a day's bills); "each"
gives every entry its own number. Each change is an ordinary edit with its history line.
"""
import re

import store
import sync

MODES = ('by_date', 'each')


def _series(c, lid):
    used = {r[0].casefold() for r in c.execute("SELECT DISTINCT voucher FROM expenses WHERE ledger_id=? AND voucher<>''", (lid,))}
    best = None   # the same rule as the desktop "next voucher": the highest number in the register, plus one
    for (v,) in c.execute("SELECT DISTINCT voucher FROM expenses WHERE ledger_id=? AND voucher<>''", (lid,)):
        m = re.match(r'^(.*?)(\d+)$', v or '')
        if m and (best is None or int(m.group(2)) > best[1]):
            best = (m.group(1), int(m.group(2)))
    prefix, n = (best[0], best[1] + 1) if best else ('V', 1)
    held = set()
    if sync.has_tables(c):
        held = {r[0] for r in c.execute("SELECT number FROM sync_vouchers WHERE ledger_id=? AND lower(prefix)=lower(?) "
                                        "AND state='reserved'", (lid, prefix))}
    while True:
        if n not in held and f'{prefix}{n}'.casefold() not in used:
            yield f'{prefix}{n}'
        n += 1


def preview(c, lid, mode='by_date'):
    led = store.get_ledger(c, lid)
    if not led:
        raise store.Invalid('Register not found.')
    mode = mode if mode in MODES else 'by_date'
    rows = [dict(r) for r in c.execute(
        "SELECT id,date,description,amount,direction,category FROM expenses WHERE ledger_id=? AND trim(voucher)='' "
        "ORDER BY date,created_at,rowid", (lid,))]
    numbers, by_date = _series(c, lid), {}
    for r in rows:
        if mode == 'by_date':
            if r['date'] not in by_date:
                by_date[r['date']] = next(numbers)
            r['voucher'] = by_date[r['date']]
        else:
            r['voucher'] = next(numbers)
    return {'ledger_id': lid, 'ledger': led['name'], 'mode': mode, 'items': rows,
            'vouchers': len({r['voucher'] for r in rows})}


def assign(c, lid, mode, plan, source='desktop'):
    """Save the numbers of a preview. `plan` is [[id, voucher], ...] exactly as the preview showed it."""
    if not c.in_transaction:
        c.execute('BEGIN IMMEDIATE')
    now = preview(c, lid, mode)
    want = [[r['id'], r['voucher']] for r in now['items']]
    if not isinstance(plan, list) or [list(p) for p in plan if isinstance(p, (list, tuple))] != want:
        raise store.Invalid('The entries changed since the preview. Look at the list again, then confirm.')
    for eid, voucher in want:
        cur = store.get_expense(c, eid)
        store.update_expense(c, eid, {**cur, 'voucher': voucher}, source)
    return {'saved': len(want), 'vouchers': len({v for _, v in want})}
