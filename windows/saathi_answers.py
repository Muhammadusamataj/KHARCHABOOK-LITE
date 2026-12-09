"""Books Assistant answers questions about a Plot from the books themselves (owner request 2026-12-09).

    "raft pe kitna kharcha hua?"  "cement kitna bacha?"  "Baber ko kitne diye?"  "how much steel was used?"

Rules:
  * Read only. Every figure comes from Construction Stock (the same stage report as the stage search card)
    or from the register / contractor agreements. Nothing is estimated and no AI is asked.
  * The answer says where a figure stops: unpriced lines, no labour recorded yet, nothing found.
  * Roman Urdu or English, the language the owner is writing in (saathi_words.t).
"""
import re
from decimal import Decimal

import construction_stock as cs
import project_file
import saathi_words as W
from saathi_words import t

QUESTION = re.compile(r'\?|\b(?:kitna|kitni|kitne|kitny|kya|kaun|kaunsa|kahan|kab|how|what|which|who|when|batao|btao|bataen|'
                      r'bataein|dikhao|show|tell)\b', re.I)
STOCK_WORDS = {'bacha', 'bachi', 'bache', 'baqi', 'baki', 'left', 'stock', 'remaining', 'remain', 'balance', 'pada', 'para',
               'pari', 'padi', 'store', 'site'}
COST_WORDS = {'kharcha', 'kharch', 'kharchay', 'kharche', 'cost', 'costs', 'spent', 'spend', 'lagat', 'paisa', 'paise',
              'paisay', 'raqam', 'amount', 'total', 'kul', 'rs', 'rupay', 'rupees'}
USE_WORDS = W.USE | {'lagaya', 'istemal', 'used', 'consumed'}
PAID_WORDS = W.PAY | {'diye', 'diya', 'paid', 'payment', 'payments', 'theka', 'contract', 'baaki', 'outstanding', 'due'}
MAIN_STAGES = {'foundation': 'Foundation', 'foundations': 'Foundation', 'bunyad': 'Foundation', 'grey': 'Grey Structure',
               'structure': 'Grey Structure', 'dhancha': 'Grey Structure', 'finishing': 'Finishing', 'finish': 'Finishing'}


def is_question(text):
    return bool(QUESTION.search(str(text or '')))


def _words(text):
    return re.findall(r'[a-z]+', str(text or '').casefold())


def _d(value):
    return Decimal(str(value or 0))


def answer(c, lid, text):
    """The reply for a question about this Plot, or None when the question is not about stock, stages or payments."""
    import saathi as S   # display helpers (qty, rs); imported here because saathi imports this module
    words = _words(text)
    ws = set(words)
    state = cs.state(c, lid)
    pairs = S.stage_pairs(state)
    report = {(r['stage'], r['substage']): r for r in state['report']}
    stages = _stages_named(text, words, pairs)
    mains = [MAIN_STAGES[w] for w in words if w in MAIN_STAGES]
    items = []
    for w in words:
        item = W.norm_item(w)
        if item and item not in items:
            items.append(item)
    asks_stock = bool(ws & STOCK_WORDS) and not stages and not mains
    asks_use = bool(ws & USE_WORDS)
    asks_paid = bool(ws & PAID_WORDS)

    # 1. a person: "Baber ko kitne diye?", "how much is left to pay Baber?"
    person = _person(c, lid, words, pairs) if asks_paid or not (stages or mains or items) else None
    if person:
        return person
    # 2. a stage, or a main stage with its sub-stages
    if stages or mains:
        return _stage_answer(S, report, stages, mains, items)
    # 3. an item: stock left, and where it was used
    if items:
        return '\n'.join(_item_answer(S, state, report, item, asks_stock, asks_use, c, lid) for item in items[:3])
    # 4. the whole Plot
    if ws & COST_WORDS or ws & {'stages', 'stage', 'sab', 'sabhi', 'all', 'overall'}:
        return _plot_answer(S, c, lid, report)
    if ws & STOCK_WORDS:
        return _stock_answer(S, state)
    return None


def _stages_named(text, words, pairs):
    found = []
    for w in words:
        pair = W.stage_for(w, pairs)
        if pair and pair not in found and w not in MAIN_STAGES:
            found.append(pair)
    joined = ' ' + ' '.join(words) + ' '
    for names, pair in W.STAGE_WORDS:
        if any(' ' in n and f' {n} ' in joined for n in names) and pair not in found:
            found.append(pair)
    return found


def _cost_parts(S, r):
    labels = {'Stock issued': t('stock se', 'from stock'), 'Direct material': t('seedha material', 'direct material'),
              'Labour': t('mazdoori', 'labour'), 'Transport': t('transport', 'transport'), 'Services': t('services', 'services')}
    return ', '.join(f'{labels[k]} {S.rs(v)}' for k, v in r['breakdown'].items() if v)


def _materials(S, r, items=()):
    out = []
    for q in r.get('quantities') or []:
        if _d(q['quantity']) and (not items or q['item'].casefold() in {i.casefold() for i in items}):
            out.append(f"{_name(q['item'])} {S.qty(_d(q['quantity']), q['unit'])}")
    return ', '.join(out)


def _name(item):
    return W.norm_item(item) or item[:1].upper() + item[1:]


def _stage_answer(S, report, stages, mains, items):
    lines = []
    for main in dict.fromkeys(mains):
        subs = [r for (s, _), r in report.items() if s == main]
        if not subs:
            lines.append(t(f'{main} par abhi koi kharcha darj nahi.', f'Nothing is recorded on {main} yet.'))
            continue
        total = sum(r['known_cost'] for r in subs)
        lines.append(t(f'{main} kul: {S.rs(total)}.', f'{main} total: {S.rs(total)}.'))
        for r in sorted(subs, key=lambda r: -r['known_cost']):
            lines.append(f"• {r['substage']}: {S.rs(r['known_cost'])}")
        labour = [r['substage'] for r in subs if not r['breakdown']['Labour']]
        if labour:
            lines.append(t(f"Mazdoori darj nahi: {', '.join(labour)}.", f"No labour recorded on: {', '.join(labour)}."))
    for pair in stages:
        r = report.get(pair)
        if not r:
            lines.append(t(f'{pair[1]} par abhi kuch darj nahi.', f'Nothing is recorded on {pair[1]} yet.'))
            continue
        parts = _cost_parts(S, r)
        lines.append(t(f"{pair[1]}: kul {S.rs(r['known_cost'])}", f"{pair[1]}: total {S.rs(r['known_cost'])}")
                     + (f' ({parts}).' if parts else '.'))
        materials = _materials(S, r, items)
        if materials:
            lines.append(t(f'Material: {materials}.', f'Material: {materials}.'))
        elif items:
            lines.append(t(f"{', '.join(items)} is stage par darj nahi.", f"No {', '.join(items)} recorded on this stage."))
        if not r['breakdown']['Labour']:
            lines.append(t('Mazdoori abhi darj nahi.', 'No labour recorded yet.'))
        if r['unpriced_lines']:
            lines.append(t(f"{r['unpriced_lines']} line ki qeemat maloom nahi, woh kul mein shamil nahi.",
                           f"{r['unpriced_lines']} line(s) have no price yet and are not in the total."))
        if r.get('completed_on'):
            lines.append(t(f"Mukammal: {S.day(r['completed_on'])}.", f"Completed: {S.day(r['completed_on'])}."))
    return '\n'.join(lines)


def _item_answer(S, state, report, item, asks_stock, asks_use, c, lid):
    have = [r for r in state['stock'] if r['item'].casefold() == item.casefold() and _d(r['available'])]
    stock = ', '.join(S.qty(_d(r['available']), r['unit']) for r in have)
    used = []
    for (stage, sub), r in report.items():
        for q in r.get('quantities') or []:
            if q['item'].casefold() == item.casefold() and _d(q['quantity']):
                used.append((sub, _d(q['quantity']), q['unit']))
    lines = []
    if asks_stock or not asks_use:
        lines.append(t(f'{item}: stock mein {stock}.', f'{item}: {stock} in stock.') if stock else
                     t(f'{item}: stock mein kuch nahi.', f'{item}: none in stock.'))
    if used and (asks_use or not asks_stock):
        each = ', '.join(f'{sub} {S.qty(q, unit)}' for sub, q, unit in used)
        units = {unit for _, _, unit in used}
        total = f' ({t("kul", "total")} {S.qty(sum(q for _, q, _ in used), units.pop())})' if len(units) == 1 and len(used) > 1 else ''
        lines.append(t(f'Laga: {each}{total}.', f'Used: {each}{total}.'))
    elif asks_use:
        lines.append(t(f'{item} abhi kisi stage par darj nahi.', f'No {item} is recorded on any stage yet.'))
    waiting = S.candidates(c, lid, item)
    if waiting:   # bought in the register but never booked into stock: the stock figure above is short by that much
        lines.append(t(f'Register mein {len(waiting)} kharidari stock mein nahi aayi — “Kya missing hai” mein “Theek karo”.',
                       f"{len(waiting)} register {'purchase is' if len(waiting) == 1 else 'purchases are'} not in stock yet — "
                       '“Fix it” in “What is missing”.'))
    return ' '.join(lines)


def _plot_answer(S, c, lid, report):
    total = c.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE ledger_id=? AND direction='expense'", (lid,)).fetchone()[0]
    staged = sum(r['known_cost'] for r in report.values())
    lines = [t(f'Is Plot ka kul kharcha (register): {S.rs(total)}.', f'Total spent on this Plot (register): {S.rs(total)}.')]
    if report:
        lines.append(t(f'Stages par: {S.rs(staged)}. Baqi {S.rs(max(total - staged, 0))} kisi stage par nahi '
                       '(zameen, fees, ya stock jo abhi laga nahi).',
                       f'On stages: {S.rs(staged)}. The other {S.rs(max(total - staged, 0))} is on no stage '
                       '(land, fees, or stock not used yet).'))
        for r in sorted(report.values(), key=lambda r: -r['known_cost'])[:8]:
            lines.append(f"• {r['substage']}: {S.rs(r['known_cost'])}")
    return '\n'.join(lines)


def _stock_answer(S, state):
    have = [f"{_name(r['item'])} {S.qty(_d(r['available']), r['unit'])}" for r in state['stock'] if _d(r['available'])]
    return t('Abhi stock: ', 'Stock now: ') + ', '.join(have) + '.' if have else t('Stock mein abhi kuch nahi.', 'Nothing in stock now.')


def _person(c, lid, words, pairs):
    """A contractor or payee the owner names: the agreement if there is one, else the register payments."""
    import saathi as S
    names = [w for w in words if len(w) >= 3 and w not in W.NOT_A_NAME and not W.stage_for(w, pairs) and not W.norm_item(w)
             and w not in COST_WORDS and w not in STOCK_WORDS and w not in PAID_WORDS and w not in MAIN_STAGES
             and w not in W.LABOUR_WORDS and w not in {'kitna', 'kitni', 'kitne', 'kitny', 'kis', 'kisko', 'kisne', 'abhi',
                                                         'tak', 'hain', 'baki', 'pay', 'left', 'much', 'many', 'how'}]
    if not names:
        return None
    deals = project_file.commitments(c, lid)['items']
    for written in names:
        name, _ = S.same_person(c, lid, written)
        name = name.casefold()
        mine = [x for x in deals if re.search(rf'\b{re.escape(name)}\b', x['vendor'].casefold())]
        if mine:
            out = []
            for x in mine:
                out.append(t(f"{x['vendor']} — {x['phase']}: theka {S.rs(x['agreed'] + x['adjustment'])}, diye {S.rs(x['paid'])}, "
                             f"baaki {S.rs(x['outstanding'])}.",
                             f"{x['vendor']} — {x['phase']}: contract {S.rs(x['agreed'] + x['adjustment'])}, paid {S.rs(x['paid'])}, "
                             f"left to pay {S.rs(x['outstanding'])}."))
            return '\n'.join(out)
        rows = [r for r in c.execute("SELECT date,description,amount FROM expenses WHERE ledger_id=? AND direction='expense' "
                                     "AND lower(description) LIKE ? ORDER BY date", (lid, f'%{name}%'))
                if re.search(rf'\b{re.escape(name)}\b', r['description'].casefold())]
        if rows:
            total = sum(r['amount'] for r in rows)
            last = rows[-1]
            return t(f"{name.title()} ke naam register mein {len(rows)} payment, kul {S.rs(total)}. Aakhri: ‘{last['description']}’ "
                     f"{S.rs(last['amount'])} ({S.day(last['date'])}). Theka darj nahi, is liye baaki raqam maloom nahi.",
                     f"{len(rows)} {'payment' if len(rows) == 1 else 'payments'} name {name.title()} in the register, total {S.rs(total)}. "
                     f"Last: ‘{last['description']}’ {S.rs(last['amount'])} ({S.day(last['date'])}). No contract is recorded, "
                     "so the amount left to pay is not known.")
    return None


WEEK = re.compile(r'\b(?:hafte|hafta|haftay|hafty|week|weekly|weeks)\b', re.I)


def weekly(c, lid, today, found_gaps):
    """'Is hafte ka hisaab' / 'weekly check': the last 7 days of this Plot, and what still looks unrecorded."""
    import datetime
    import saathi as S
    start = today - datetime.timedelta(days=6)
    lo, hi = start.isoformat(), today.isoformat()
    rows = c.execute("SELECT date,description,category,amount FROM expenses WHERE ledger_id=? AND direction='expense' "
                     "AND date BETWEEN ? AND ? ORDER BY date", (lid, lo, hi)).fetchall()
    span = f'{S.day(lo)} – {S.day(hi)}'
    lines = []
    if rows:
        total = sum(r['amount'] for r in rows)
        by = {}
        for r in rows:
            by[r['category'] or t('Baqi', 'Other')] = by.get(r['category'] or t('Baqi', 'Other'), 0) + r['amount']
        top = ', '.join(f'{k} {S.rs(v)}' for k, v in sorted(by.items(), key=lambda kv: -kv[1])[:4])
        lines.append(t(f'Is hafte ({span}): {len(rows)} entries, kul {S.rs(total)} — {top}.',
                       f"This week ({span}): {len(rows)} {'entry' if len(rows) == 1 else 'entries'}, total {S.rs(total)} — {top}."))
    else:
        last = c.execute("SELECT MAX(date) FROM expenses WHERE ledger_id=? AND direction='expense'", (lid,)).fetchone()[0]
        lines.append(t(f'Is hafte ({span}) koi entry nahi.' + (f' Aakhri entry: {S.day(last)}.' if last else ''),
                       f'No entries this week ({span}).' + (f' Last entry: {S.day(last)}.' if last else '')))
    state = cs.state(c, lid)
    used = {}
    for m in state['movements']:
        if m['kind'] == 'issue' and lo <= m['date'] <= hi:
            key = (m['substage'], _name(m['item']), m['unit'])
            used[key] = used.get(key, Decimal(0)) + _d(m['quantity'])
    if used:
        lines.append(t('Stock laga: ', 'Stock used: ') + ', '.join(f'{sub} {item} {S.qty(q, unit)}' for (sub, item, unit), q in used.items()) + '.')
    used_stages = {sub for sub, _, _ in used}
    paid_stages = {w['substage'] for w in state['work'] if w['kind'] == 'labour' and lo <= w['date'] <= hi}
    idle = sorted(used_stages - paid_stages)
    if idle:
        lines.append(t(f"Kaam hua magar is hafte mazdoori darj nahi: {', '.join(idle)}.",
                       f"Work happened but no labour was recorded this week: {', '.join(idle)}."))
    for x in project_file.commitments(c, lid)['items']:
        if x['outstanding'] > 0:
            lines.append(t(f"{x['vendor']} ({x['phase']}): baaki {S.rs(x['outstanding'])}.",
                           f"{x['vendor']} ({x['phase']}): {S.rs(x['outstanding'])} left to pay."))
    if found_gaps:
        fixes = sum(1 for g in found_gaps if g.get('fix'))
        lines.append(t(f'“Kya missing hai” mein {len(found_gaps)} baatein' + (f', {fixes} ka “Theek karo” tayyar' if fixes else '') + '.',
                       f"{len(found_gaps)} {'thing' if len(found_gaps) == 1 else 'things'} in “What is missing”"
                       + (f', {fixes} with “Fix it” ready' if fixes else '') + '.'))
    return '\n'.join(lines)
