"""Hafte ki report (2.9.x): one read-only page for a week (Monday to Sunday).

For each register: what was spent and on what, the stock used on each stage, stages where stock was used but no
labour was recorded, what is still owed on contractor agreements, and the week's entries that are not complete yet
(no voucher number, no category). The computer and the phone show the same report; nothing is written.
"""
import datetime
from decimal import Decimal


def week_of(today, back=0):
    """Monday and Sunday of the week holding `today`, or `back` weeks before it."""
    monday = today - datetime.timedelta(days=today.weekday()) - datetime.timedelta(weeks=back)
    return monday, monday + datetime.timedelta(days=6)


def build(c, today=None, back=0):
    import construction_stock as cs
    import project_file

    today = today or datetime.date.today()
    back = max(0, min(52, int(back or 0)))
    monday, sunday = week_of(today, back)
    lo, hi = monday.isoformat(), min(sunday, today).isoformat()
    prev_lo, prev_hi = (monday - datetime.timedelta(days=7)).isoformat(), (monday - datetime.timedelta(days=1)).isoformat()
    registers, total, previous, count = [], 0, 0, 0
    for led in c.execute('SELECT id,name,type,is_sample FROM ledgers ORDER BY rowid'):
        led = dict(led)
        if led.get('is_sample'):
            continue
        rows = [dict(r) for r in c.execute(
            "SELECT id,date,description,voucher,category,amount,direction FROM expenses "
            "WHERE ledger_id=? AND date BETWEEN ? AND ? ORDER BY date,rowid", (led['id'], lo, hi))]
        spent = sum(r['amount'] if r['direction'] == 'expense' else -r['amount'] for r in rows)
        before = c.execute("SELECT COALESCE(SUM(CASE WHEN direction='expense' THEN amount ELSE -amount END),0) "
                           "FROM expenses WHERE ledger_id=? AND date BETWEEN ? AND ?", (led['id'], prev_lo, prev_hi)).fetchone()[0]
        by = {}
        for r in rows:
            if r['direction'] == 'expense':
                key = r['category'] or 'Uncategorised'
                by[key] = by.get(key, 0) + r['amount']
        incomplete = [{'id': r['id'], 'date': r['date'], 'description': r['description'], 'amount': r['amount'],
                       'missing': [m for m, gone in (('voucher', not (r['voucher'] or '').strip()),
                                                      ('category', not (r['category'] or '').strip())) if gone]}
                      for r in rows]
        incomplete = [r for r in incomplete if r['missing']]
        stock_used, no_labour, owed = [], [], []
        if led['type'] == 'plot':
            state = cs.state(c, led['id'])
            used = {}
            for m in state['movements']:
                if m['kind'] == 'issue' and lo <= m['date'] <= hi:
                    key = (m['stage'], m['substage'], m['item'], m['unit'])
                    used[key] = used.get(key, Decimal(0)) + Decimal(str(m['quantity']))
            stock_used = [{'stage': s, 'substage': sub, 'item': item, 'unit': unit, 'quantity': str(q.normalize())}
                          for (s, sub, item, unit), q in used.items()]
            paid = {w['substage'] for w in state['work'] if w['kind'] == 'labour' and lo <= w['date'] <= hi}
            no_labour = sorted({sub for _, sub, _, _ in used} - paid)
            owed = [{'vendor': x['vendor'], 'phase': x['phase'], 'outstanding': x['outstanding']}
                    for x in project_file.commitments(c, led['id'])['items'] if x['outstanding'] > 0]
        if not rows and not stock_used and not owed and not before:
            continue
        registers.append({'id': led['id'], 'name': led['name'], 'type': led['type'], 'spent': spent,
                          'previous': before, 'entries': len(rows),
                          'top': [{'name': k, 'amount': v} for k, v in sorted(by.items(), key=lambda kv: -kv[1])[:5]],
                          'stock_used': stock_used, 'no_labour': no_labour, 'owed': owed,
                          'incomplete': incomplete[:20], 'incomplete_count': len(incomplete)})
        total += spent
        previous += before
        count += len(rows)
    registers.sort(key=lambda r: -r['spent'])
    return {'from': lo, 'to': sunday.isoformat(), 'through': hi, 'back': back, 'complete': sunday <= today,
            'total': total, 'previous': previous, 'entries': count, 'registers': registers,
            'incomplete_count': sum(r['incomplete_count'] for r in registers)}
