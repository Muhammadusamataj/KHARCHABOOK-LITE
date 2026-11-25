"""Everything about one entry for the complete Entry Preview (read-only).

Accounting is explained in plain words from the same rules the reports use: the head's mapped
account is charged and the chosen cash/bank account pays. Unresolved choices are said plainly.
"""
import json

import accounting, ask, assist, store


def _acct(c, account_id):
    a = accounting.get_account(c, account_id) if account_id else None
    return {'id': a['id'], 'code': a['code'], 'name': a['name']} if a else None


def insight(c, eid):
    e = store.get_expense(c, eid)
    if not e:
        raise KeyError('This entry no longer exists.')
    led = store.get_ledger(c, e['ledger_id'])
    out = {'register': {'id': led['id'], 'name': led['name'], 'type': led['type']} if led else None}

    # --- accounting in plain words (derived, never stored separately) ---
    acc = {'adjustment': e['direction'] == 'adjustment', 'amount': e['amount']}
    try:
        accounting.ensure_defaults(c)
        charge_id, unresolved_head = accounting.resolve_expense_account(c, e)
        explicit, defaults = accounting.paid_from_choices(c)
        pay_id = explicit.get(eid) or defaults.get(e['ledger_id'])
        acc['charged'] = _acct(c, charge_id)
        acc['charged_unresolved'] = bool(unresolved_head)
        acc['paid_from'] = _acct(c, pay_id)
        acc['paid_from_source'] = 'this entry' if explicit.get(eid) else 'register default' if pay_id else None
        acc['paid_unresolved'] = not pay_id
    except Exception as exc:                                  # accounting tables missing in an old book: say nothing wrong
        acc['error'] = str(exc)[:200]
    out['accounting'] = acc

    # --- linked items ---
    links = []
    try:
        for s in c.execute("SELECT s.bill_id, s.amount, b.party, b.reference, b.amount bill_amount FROM payable_settlements s "
                           "JOIN payable_bills b ON b.id=s.bill_id WHERE s.expense_id=? AND s.unlinked_at IS NULL", (eid,)):
            links.append({'kind': 'payable', 'label': f'Payment on {s["party"]}’s bill {s["reference"]}', 'amount': s['amount']})
    except Exception:
        pass
    try:
        if led and led['type'] == 'plot':
            import project_file
            for cid, item in (store.get_meta(c, project_file.COMMITMENT_PREFIX + led['id'], {}) or {}).items():
                kind = (item.get('payments') or {}).get(eid)
                if kind:
                    links.append({'kind': 'agreement', 'label': f'{"Advance" if kind == "advance" else "Payment"} under the agreement with {item.get("vendor") or "contractor"}',
                                  'agreed': item.get('agreed')})
    except Exception:
        pass
    try:
        import recurring
        for r in recurring.read(c):
            if any(p.get('expense_id') == eid for p in r.get('posted') or []):
                links.append({'kind': 'recurring', 'label': f'Posted from the monthly entry “{r["name"]}”'})
    except Exception:
        pass
    out['links'] = links

    # --- smart line: same item elsewhere in the book ---
    key = assist.item_key(e['description'])
    smart = {'key': key}
    if key:
        t = assist.typical(c, e['description'], e['amount'], e.get('qty'), e.get('rate'), e.get('rate_basis'), exclude=eid)
        if t.get('typical') and t.get('samples', 0) >= assist.MIN_SAMPLES:
            smart['typical'] = {'value': t['typical'], 'basis': t['basis'], 'samples': t['samples'], 'flag': t['flag']}
        rows = [r for r in c.execute("SELECT description, amount, direction FROM expenses WHERE lower(description) LIKE ?", ('%' + key.split()[0] + '%',))
                if assist.item_key(r['description']) == key]
        if len(rows) > 1:
            smart['item'] = {'count': len(rows), 'amount': sum(r['amount'] if r['direction'] == 'expense' else -r['amount'] for r in rows),
                             'question': key}
    q, u = ask.quantity(e)
    if q and u:
        smart['quantity'] = {'qty': q, 'unit': u, 'unit_price': ask.unit_price(e)}
    out['smart'] = smart
    return out
