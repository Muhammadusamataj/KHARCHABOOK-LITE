"""Backup Merge for the data kept in app_meta that the original Merge did not carry (found in the 2026-11-26 audit):
stock (inventory), payroll, money received, project estimates and customer estimates.

Rules, same as the rest of Merge:
  * Add only. Nothing on this computer is overwritten or removed. Items are matched by their stable id.
  * Registers and entries are mapped the way Merge mapped them (same id, same name, or newly added). Data for a
    register that is not on this computer after the merge is skipped and counted.
  * Each result passes the feature's own checks before it is saved; a feature that cannot be read is skipped.
  * A project estimate is only set where this computer has none; a different amount here is kept and reported.
"""
import store, inventory, payroll, estimates, money

KINDS = ('stock', 'payroll', 'funds', 'project_estimate', 'estimates')


def _target(cur, lmap, lid):
    """This computer's register for an incoming register id, or None when it is not here."""
    if lid not in lmap:
        return None
    t = lmap.get(lid) or lid               # None in the plan means "added with the same id by this merge"
    return t if store.get_ledger(cur, t) else None


def _entry(cur, expense_map, eid):
    """This computer's entry id for an incoming entry id, or '' when that entry is not here."""
    if not eid:
        return ''
    t = (expense_map or {}).get(eid, eid)
    return t if cur.execute('SELECT 1 FROM expenses WHERE id=?', (t,)).fetchone() else ''


def _meta(c, key, default):
    try:
        return store.get_meta(c, key, default)
    except Exception:      # noqa: BLE001 - unreadable saved data is reported, never overwritten
        return None


def plan(cur, inc, lmap, expense_map=None, apply=False, batch=None, source='restore'):
    """Counts of what would be added (apply=False) or what was added (apply=True)."""
    out = {k: {'new': 0, 'skipped': 0, 'kept': 0, 'unreadable': False} for k in KINDS}
    inc_lids = [r[0] for r in inc.execute('SELECT id FROM ledgers')]

    # -- stock: per register; add missing items, and missing movements to items already here
    raw_in, raw_cur = _meta(inc, inventory.KEY, {}), _meta(cur, inventory.KEY, {})
    if not isinstance(raw_in, dict) or not isinstance(raw_cur, dict):
        out['stock']['unreadable'] = bool(raw_in)
    else:
        changed = dict(raw_cur)
        for lid, data in raw_in.items():
            items = (data or {}).get('items') if isinstance(data, dict) else None
            if not items:
                continue
            t = _target(cur, lmap, lid) if apply else (lmap.get(lid) or lid if lid in lmap else None)
            if not t:
                out['stock']['skipped'] += len(items); continue
            local = changed.get(t) if isinstance(changed.get(t), dict) else {'items': []}
            local_items = {it.get('id'): it for it in local.get('items') or []}
            merged = [dict(it, moves=list(it.get('moves') or [])) for it in local.get('items') or []]
            by_id = {it['id']: it for it in merged}
            n = 0
            for it in items:
                moves = [dict(mv, expense_id=_entry(cur, expense_map, mv.get('expense_id'))) if apply else dict(mv) for mv in it.get('moves') or []]
                if it.get('id') not in local_items:
                    merged.append({**it, 'moves': moves}); n += 1
                else:
                    have = {mv.get('id') for mv in by_id[it['id']]['moves']}
                    extra = [mv for mv in moves if mv.get('id') not in have]
                    by_id[it['id']]['moves'] += extra; n += len(extra)
            if n and apply:
                clean = inventory._clean(cur, t, {'items': merged}, stored=True)
                changed[t] = {'items': clean['items']}
            out['stock']['new'] += n
        if apply and changed != raw_cur:
            store.set_meta(cur, inventory.KEY, changed)

    # -- payroll: one book-wide list; add missing employees and entries
    p_in, p_cur = _meta(inc, payroll.KEY, {}), _meta(cur, payroll.KEY, {})
    if p_in and (not isinstance(p_in, dict) or not isinstance(p_cur, dict)):
        out['payroll']['unreadable'] = True
    elif p_in:
        p_cur = p_cur or {}
        emps = list(p_cur.get('employees') or []); entries = list(p_cur.get('entries') or [])
        have_e, have_r = {e.get('id') for e in emps}, {r.get('id') for r in entries}
        add_e = [e for e in p_in.get('employees') or [] if e.get('id') not in have_e]
        add_r = []
        for r in p_in.get('entries') or []:
            if r.get('id') in have_r:
                continue
            r = dict(r)
            if apply:
                for k, fn in (('ledger_id', lambda v: _target(cur, lmap, v) or ''), ('expense_id', lambda v: _entry(cur, expense_map, v))):
                    if r.get(k):
                        v = fn(r[k])
                        if v: r[k] = v
                        else: r.pop(k)
            add_r.append(r)
        out['payroll']['new'] = len(add_e) + len(add_r)
        if apply and (add_e or add_r):
            data = payroll._clean({'employees': emps + add_e, 'entries': entries + add_r})
            store.set_meta(cur, payroll.KEY, data)

    # -- money received and project estimate: per register
    for lid in inc_lids:
        t = _target(cur, lmap, lid) if apply else (lmap.get(lid) or lid if lid in lmap else None)
        f_in = _meta(inc, money.FUNDS + lid, [])
        if f_in is None or not isinstance(f_in, list):
            out['funds']['unreadable'] = True; f_in = []
        if f_in:
            if not t:
                out['funds']['skipped'] += len(f_in)
            else:
                f_cur_raw = _meta(cur, money.FUNDS + t, [])
                if f_cur_raw is None:
                    f_cur_raw = []
                if not isinstance(f_cur_raw, list):
                    # Never overwrite a value that cannot be read; say so in the plan.
                    out['funds']['unreadable'] = True
                    continue
                if any(not isinstance(x, dict) for x in f_cur_raw):
                    out['funds']['unreadable'] = True      # kept as it is, valid rows may still be added after it
                f_cur = list(f_cur_raw)
                have = {x.get('id') for x in f_cur if isinstance(x, dict)}
                add = []
                for x in f_in:
                    if isinstance(x, dict) and x.get('id') in have:
                        continue
                    try:
                        new = money.clean_fund(x)
                    except store.Invalid:   # one damaged row: report it, keep the others
                        out['funds']['unreadable'] = True
                        continue
                    if new['id'] in have:
                        continue
                    have.add(new['id'])
                    add.append(new)
                out['funds']['new'] += len(add)
                if apply and add:
                    store.set_meta(cur, money.FUNDS + t, f_cur + add)
        e_in = _meta(inc, money.ESTIMATE + lid, None)
        if e_in is not None and (isinstance(e_in, bool) or not isinstance(e_in, int)):
            out['project_estimate']['unreadable'] = True; e_in = None
        if e_in:
            if not t:
                out['project_estimate']['skipped'] += 1
            else:
                e_cur = _meta(cur, money.ESTIMATE + t, None)
                if not e_cur:
                    out['project_estimate']['new'] += 1
                    if apply:
                        store.set_meta(cur, money.ESTIMATE + t, e_in)
                elif e_cur != e_in:
                    out['project_estimate']['kept'] += 1

    # -- customer estimates: one list, each tied to a register
    s_in, s_cur = _meta(inc, estimates.KEY, []), _meta(cur, estimates.KEY, [])
    if s_in and (not isinstance(s_in, list) or not isinstance(s_cur, list)):
        out['estimates']['unreadable'] = True
    elif s_in:
        s_cur = s_cur or []
        have = {x.get('id') for x in s_cur}
        add = []
        for x in s_in:
            if not isinstance(x, dict) or x.get('id') in have:
                continue
            t = _target(cur, lmap, x.get('ledger_id')) if apply else (lmap.get(x.get('ledger_id')) or x.get('ledger_id') if x.get('ledger_id') in lmap else None)
            per = sum(1 for y in s_cur + add if y.get('ledger_id') == t)
            if not t or per >= estimates.LIMIT:
                out['estimates']['skipped'] += 1; continue
            x = dict(x, ledger_id=t)
            # These checks are reads, so they run in the preview too: the counts
            # shown before a merge must be exactly what the merge then does.
            if x.get('converted_invoice_id') and not cur.execute('SELECT 1 FROM receivable_invoices WHERE id=?', (x['converted_invoice_id'],)).fetchone():
                out['estimates']['skipped'] += 1; continue        # its invoice is not on this computer
            if x.get('income_account_id') and not cur.execute('SELECT 1 FROM accounts WHERE id=?', (x['income_account_id'],)).fetchone():
                x['income_account_id'] = None
            add.append(x)
        out['estimates']['new'] = len(add)
        if apply and add:
            store.set_meta(cur, estimates.KEY, s_cur + add)

    total = sum(v['new'] for v in out.values())
    if apply and total:
        store.hist(cur, 'import', 'backup', batch, None,
                   'Merged backup: ' + ', '.join(f"{v['new']} {k.replace('_', ' ')}" for k, v in out.items() if v['new']) + ' added',
                   after=out, batch=batch, source=source)
    return {**out, 'total': total}
