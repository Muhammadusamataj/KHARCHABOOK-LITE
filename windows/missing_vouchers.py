"""Entries without a voucher number (2.9.x): list them and give them numbers in one go.

Preview first, then confirm: the numbers shown are the numbers saved, or nothing is saved. Numbers continue the
register's own series, never reuse a number already on an entry and never take a number a paired phone is holding.
By default the entries of one date share one number (the owner's habit: one voucher for a day's bills); "each"
gives every entry its own number. Each change is an ordinary edit with its history line.
"""
import datetime
import re
import uuid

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


def _reserved_numbers(c, lid, prefix):
    if not sync.has_tables(c):
        return set()
    return {r[0] for r in c.execute(
        "SELECT number FROM sync_vouchers WHERE ledger_id=? AND lower(prefix)=lower(?) AND state='reserved'",
        (lid, prefix))}


def _reserved_tokens(c, lid):
    if not sync.has_tables(c):
        return set()
    return {f"{r[0]}{r[1]}".casefold() for r in c.execute(
        "SELECT prefix, number FROM sync_vouchers WHERE ledger_id=? AND state='reserved'", (lid,))}


def resequence_preview(c, lid, mode='by_date', keep_before='', prefix='V', start=1):
    """Preview chronological voucher numbering, optionally protecting older physical vouchers before `keep_before`."""
    led = store.get_ledger(c, lid)
    if not led:
        raise store.Invalid('Register not found.')
    mode = mode if mode in MODES else 'by_date'
    prefix = re.sub(r'\s+', '', str(prefix or 'V'))[:10] or 'V'
    try:
        start_num = int(start if start not in (None, '') else 1)
    except (TypeError, ValueError):
        raise store.Invalid('Enter a valid starting number.')
    if not 1 <= start_num <= 999999:
        raise store.Invalid('Starting number must be between 1 and 999,999.')
    keep_before = str(keep_before or '').strip()
    if keep_before:
        try:
            keep_before = datetime.date.fromisoformat(keep_before).isoformat()
        except ValueError:
            raise store.Invalid('Enter a valid date.')
    cols = {r[1] for r in c.execute('PRAGMA table_info(expenses)')}
    alive = ' AND deleted_at IS NULL' if 'deleted_at' in cols else ''
    rows = [dict(r) for r in c.execute(
        f"SELECT id,date,voucher,description,amount,direction,category FROM expenses WHERE ledger_id=?{alive} "
        "ORDER BY date,created_at,rowid", (lid,))]
    locked, movable = [], []
    for r in rows:
        if keep_before and (r.get('date') or '') < keep_before:
            locked.append(r)
        else:
            movable.append(r)
    used_locked = {(r.get('voucher') or '').strip().casefold() for r in locked if (r.get('voucher') or '').strip()}
    highest_locked = 0
    for r in locked:
        v = (r.get('voucher') or '').strip()
        m = re.match(r'^' + re.escape(prefix) + r'(\d+)$', v, re.I)
        if m:
            highest_locked = max(highest_locked, int(m.group(1)))
    held = _reserved_numbers(c, lid, prefix)
    def gen():
        n = max(start_num, highest_locked + 1)
        while True:
            cand = f'{prefix}{n}'
            if n not in held and cand.casefold() not in used_locked:
                yield cand
            n += 1
    numbers, by_date = gen(), {}
    items = []
    for r in movable:
        old_v = (r.get('voucher') or '').strip()
        if mode == 'by_date':
            if r['date'] not in by_date:
                by_date[r['date']] = next(numbers)
            new_v = by_date[r['date']]
        else:
            new_v = next(numbers)
        items.append({**r, 'old_voucher': old_v, 'voucher': new_v, 'changed': old_v != new_v})
    return {
        'ledger_id': lid, 'ledger': led['name'], 'mode': mode, 'keep_before': keep_before,
        'prefix': prefix, 'start': start_num, 'locked_count': len(locked),
        'total_count': len(items), 'changed_count': sum(1 for x in items if x['changed']),
        'vouchers': len({x['voucher'] for x in items if x['voucher']}), 'items': items,
    }


def resequence_apply(c, lid, plan, source='desktop'):
    """Apply voucher numbers from a resequence preview or inline edits in one history batch."""
    led = store.get_ledger(c, lid)
    if not led:
        raise store.Invalid('Register not found.')
    if not isinstance(plan, list) or not plan:
        raise store.Invalid('No voucher changes to save.')
    clean = []
    seen = set()
    for pair in plan:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise store.Invalid('Invalid voucher plan.')
        eid = str(pair[0] or '').strip()
        new_v = str(pair[1] or '').strip()
        if not eid or eid in seen or len(new_v) > 40:
            raise store.Invalid('Voucher numbers must be 40 characters or shorter.')
        seen.add(eid)
        clean.append((eid, new_v))
    reserved = _reserved_tokens(c, lid)
    if not c.in_transaction:
        c.execute('BEGIN IMMEDIATE')
    batch = 'reseq-' + uuid.uuid4().hex[:12]
    saved, unchanged, final_vouchers = 0, 0, []
    for eid, new_v in clean:
        cur = store.get_expense(c, eid)
        if not cur or cur.get('ledger_id') != lid:
            raise store.Invalid('One of the entries is no longer in this register. Refresh and try again.')
        old_v = (cur.get('voucher') or '').strip()
        final_vouchers.append(new_v)
        if old_v == new_v:
            unchanged += 1
            continue
        if new_v and new_v.casefold() in reserved:
            raise store.Invalid(f'Voucher “{new_v}” is reserved by a paired phone. Choose another number.')
        store.update_expense(c, eid, {**cur, 'voucher': new_v}, source, batch=batch)
        saved += 1
    return {'saved': saved, 'unchanged': unchanged, 'vouchers': len({v for v in final_vouchers if v})}
