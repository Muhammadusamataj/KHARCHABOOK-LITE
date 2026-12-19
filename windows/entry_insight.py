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
        t = assist.typical(c, e['description'], e['amount'], e.get('qty'), e.get('rate'), e.get('rate_basis'),
                           unit=e.get('unit'), exclude=eid)       # a kg entry is never compared with ton entries
        if t.get('typical') and t.get('samples', 0) >= assist.MIN_SAMPLES:
            smart['typical'] = {'value': t['typical'], 'basis': t['basis'], 'samples': t['samples'], 'flag': t['flag']}
        # The figures ARE the Ask answer for the question "See all" opens, so both always agree. Words Ask
        # reads as a date, register or intent ("Cement May delivery" -> "may") are left out of that question.
        ledgers = [dict(r) for r in c.execute('SELECT id,name,type,opening FROM ledgers')]
        question = ' '.join(ask.understand(key, ledgers)['item_words'])
        a = ask.answer(c, question) if question else {}
        if a.get('kind') == 'item' and not a['understood']['period'] and not a['understood']['ledger'] and a.get('count', 0) > 1:
            smart['item'] = {'count': a['count'], 'amount': a['amount'], 'question': question}
    q, u = ask.quantity(e)
    if q and u:
        smart['quantity'] = {'qty': q, 'unit': u, 'unit_price': ask.unit_price(e)}
    out['smart'] = smart
    return out


def printable(c, eid, brand='Diwan-e-Hisaab'):
    """Voucher-style page for one entry, with its receipt images (Print / Save as PDF)."""
    import datetime, html
    import attachments
    e = store.get_expense(c, eid)
    if not e:
        raise KeyError('This entry no longer exists.')
    info = insight(c, eid)
    esc = html.escape
    money = lambda n: 'Rs ' + f'{round(n or 0):,}'
    rows = [('Register', (info['register'] or {}).get('name', '')), ('Date', datetime.date.fromisoformat(e['date']).strftime('%d %b %Y').lstrip('0')), ('Voucher', e.get('voucher') or '—'),
            ('Head', e['category'] + (' › ' + e['subcategory'] if e.get('subcategory') else '')),
            ('Type', 'Adjustment (subtract)' if e['direction'] == 'adjustment' else 'Expense')]
    if e.get('rate') not in (None, ''):
        rows.append(('Quantity × rate', f"{e['qty']:g} {e.get('unit') or ''} × {money(e['rate'])}"))
    if e.get('discount'):
        rows += [('Gross', money(e['discount'].get('gross'))), ('Discount', money(e['discount'].get('discount')))]
    sup = e.get('supplier') or {}
    for k, label in (('name', 'Paid to'), ('mobile', 'Mobile'), ('market', 'Market'), ('address', 'Address')):
        if sup.get(k):
            rows.append((label, sup[k]))
    acc = info['accounting']
    if not acc.get('error'):
        rows.append(('Charged to', 'not linked yet' if acc.get('charged_unresolved') else f"{acc['charged']['code']} {acc['charged']['name']}" if acc.get('charged') else '—'))
        rows.append(('Paid from', 'not chosen yet' if acc.get('paid_unresolved') else f"{acc['paid_from']['code']} {acc['paid_from']['name']}" if acc.get('paid_from') else '—'))
    for l in info['links']:
        rows.append(('Linked', l['label']))
    all_atts = attachments.list_for(c, eid)
    images = [a for a in all_atts if str(a.get('mime') or '').startswith('image/')]
    imgs = images[:4]
    # More than four photos: the rest are still named under "Attached files",
    # so nothing that is saved is silently left out of the printed voucher.
    others = [a for a in all_atts if not str(a.get('mime') or '').startswith('image/')] + images[4:]
    style = ('body{font:13px/1.5 Segoe UI,Arial,sans-serif;color:#111;margin:28px}h1{font-size:19px;margin:0}.sub{color:#555;margin:2px 0 14px}'
             '.amt{font-size:26px;font-weight:700;margin:6px 0 12px}table{border-collapse:collapse;width:100%}td{border-bottom:1px solid #ddd;padding:6px}'
             'td:first-child{color:#555;width:28%}.note{white-space:pre-line;border:1px solid #ddd;border-radius:6px;padding:8px 10px;margin:12px 0}'
             '.imgs img{max-width:100%;max-height:520px;display:block;margin:12px 0;border:1px solid #ddd}.foot{color:#777;font-size:11px;margin-top:16px}'
             '@media print{body{margin:12mm}.imgs img{page-break-inside:avoid}}')
    body = (f'<h1>{esc(e["description"])}</h1><div class="sub">{esc(brand)} · entry voucher</div>'
            f'<div class="amt">{"− " if e["direction"] == "adjustment" else ""}{money(e["amount"])}</div>'
            '<table>' + ''.join(f'<tr><td>{esc(k)}</td><td>{esc(str(v))}</td></tr>' for k, v in rows) + '</table>'
            + (f'<div class="note"><b>Note</b><br>{esc(e["note"])}</div>' if e.get('note') else '')
            + (f'<p><b>Attached files:</b> {esc(", ".join(a["name"] for a in others))}</p>' if others else '')
            + ('<div class="imgs">' + ''.join(f'<img src="/api/attachment/{esc(a["id"])}" alt="{esc(a["name"])}">' for a in imgs) + '</div>' if imgs else '')
            + f'<p class="foot">Printed {datetime.date.today():%d %b %Y} · figures from the saved entry</p>')
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(e["description"])}</title><style>{style}</style></head><body>{body}'
            '<script>window.addEventListener("load",()=>setTimeout(()=>window.print(),400))</script></body></html>')
