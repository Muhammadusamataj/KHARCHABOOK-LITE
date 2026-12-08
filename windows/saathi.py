"""Hisaab Saathi (owner-approved 2026-12-07): talk to KharchaBook about a Plot in plain words.

    "130 bori cement ai, kuch lean pe lagi, 70 bachi. phir 350 aur aaye, 376 raft pe lagi"

Rules:
  * The owner's words become intents (saathi_words.py offline, or the AI in saathi_ai.py). Intents are only a
    draft. This module turns them into the SAME Construction stock operations the Stock screen saves
    (construction_stock.record) and the same register entries (store.add_expense). Nothing new is invented.
  * Preview runs every operation for real inside a database transaction that is then rolled back, so the
    preview is exactly what saving does, including every check of the stock engine.
  * Nothing is saved without the owner's confirm. The confirm carries the preview token; if the books changed
    since the preview (another save, a phone sync), the token no longer matches and the owner previews again.
  * Only figures the owner gave are used. A missing figure, unit, stage or source is asked, never guessed.
    Derived figures are shown with their sum ("130 - 70 = 60").
  * Earlier purchases saved as plain register entries (cement, steel, bricks...) are brought into stock only
    as preview lines the owner confirms; a purchase marked pending/balance is booked as not yet delivered.
"""
import datetime
import difflib
import hashlib
import itertools
import json
import re
import threading
import time
import uuid
from decimal import Decimal, ROUND_HALF_UP

import construction_stock as cs
import kb_schedule
import project_file
import store
import saathi_words as W

SOURCE = 'saathi'
PENDING_WORDS = re.compile(r'\b(?:pending|balance|baqi|baki|not received|not yet|demand|new order|abhi nahi)\b', re.I)
RECEIVED_WORDS = re.compile(r'\b(?:received|recieved|recived|aa gaya|agaya|delivered|mil gaya)\b', re.I)
QTY_IN_TEXT = re.compile(r'(\d+(?:\.\d+)?)\s*(bags?|bori|tons?|kgs?|dumpers?|trucks?|trolley|trolly|bricks?|rolls?)\b', re.I)
STEEL_KG_CHECK = Decimal(200)      # "8.5 kg" of steel for a stage is almost always tons: ask
MAX_INTENTS = 30


class Ask(Exception):
    """The row needs one answer from the owner before it can be saved."""
    def __init__(self, field, text, options=(), kind='choice'):
        super().__init__(text)
        self.question = {'field': field, 'text': text, 'kind': kind,
                         'options': [{'label': label, 'value': value} for label, value in options]}


# ---------------------------------------------------------------- display helpers
def day(iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return str(iso or '')
    return f'{d.day} {d.strftime("%b")} {d.year}'


def qty(value, unit):
    """Decimal + unit as the owner says it: steel kg shown in tons from 1,000 kg."""
    value = Decimal(str(value))
    if unit == 'kg' and abs(value) >= 1000:
        value, unit = value / 1000, 'ton'
    text = format(value.normalize(), 'f') if value != value.to_integral_value() else f'{int(value):,}'
    label = {'bag': 'bori', 'brick': 'eenten'}.get(unit, unit)
    return f'{text} {label}'


def rs(n):
    return f'Rs {int(n):,}'


def _d(value):
    return W.dec(value) if value not in (None, '') else None


def _stock_qty(item, quantity, unit):
    """(quantity, unit) as Construction stock keeps it: steel always kg."""
    if item == 'Steel' and unit == 'ton':
        return quantity * 1000, 'kg'
    return quantity, unit


# ---------------------------------------------------------------- what the books already hold
def _linked_ids(c, lid):
    ids = set()
    for table in ('construction_orders', 'construction_work'):
        ids |= {r[0] for r in c.execute(f'SELECT expense_id FROM {table} WHERE ledger_id=? AND expense_id IS NOT NULL', (lid,))}
    return ids


def item_of(text):
    """The stock item a register entry is about: 'Steel binding Wire' -> Binding Wire, 'STEEL 8 TON' -> Steel."""
    words = re.findall(r'[a-z]+', str(text or '').casefold())
    if any(w in ('wire', 'taar') for w in words):
        return 'Binding Wire'
    for w in words:
        item = W.norm_item(w)
        if item and item != 'Binding Wire':
            return item
    return None


def expense_quantity(e):
    """(Decimal, unit) of a register entry, from its own quantity and unit or from its description; else None."""
    unit = W.norm_unit(e.get('unit'))
    q = _d(e.get('qty'))
    item = item_of(f"{e.get('description', '')} {e.get('subcategory') or ''}")
    if q and q > 1:
        if not unit:
            m = QTY_IN_TEXT.search(e.get('description') or '')
            unit = W.norm_unit(m.group(2)) if m and _d(m.group(1)) == q else W.DEFAULT_UNIT.get(item)
        return (q, unit) if unit else None
    m = QTY_IN_TEXT.search(e.get('description') or '')
    if m:
        return _d(m.group(1)), W.norm_unit(m.group(2))
    return None


def candidates(c, lid, item, before=None):
    """Register purchases of this item not yet in Construction stock, oldest first."""
    linked = _linked_ids(c, lid)
    acquisitions = store.acquisition_ids(c)
    out = []
    for r in c.execute("""SELECT id,date,description,voucher,amount,qty,unit,rate,category,subcategory FROM expenses e
                          WHERE ledger_id=? AND direction='expense' AND amount>0 AND NOT EXISTS (
                              SELECT 1 FROM payable_settlements s WHERE s.expense_id=e.id AND s.unlinked_at IS NULL)
                          ORDER BY date,rowid""", (lid,)):
        e = dict(r)
        if e['id'] in linked or e['id'] in acquisitions:
            continue
        if item_of(f"{e['description']} {e['subcategory'] or ''}") != item:
            continue
        if before and e['date'] > before:
            continue
        amount = expense_quantity(e)
        if not amount or not amount[1]:
            continue
        note = store.get_meta(c, store.NOTE_PREFIX + e['id']) or ''
        received = bool(RECEIVED_WORDS.search(e['description']))
        if received:
            pending = False
        else:
            pending = bool(PENDING_WORDS.search(e['description']) or PENDING_WORDS.search(note.split('Stage:')[0]))
        out.append({**e, 'quantity': amount[0], 'q_unit': amount[1], 'pending': pending, 'received': received,
                    'stock': _stock_qty(item, amount[0], amount[1])})
    return out


def _state(c, lid):
    return cs.state(c, lid)


def on_site(state, item, unit, spec=None):
    """{specification: available} for this item/unit."""
    out = {}
    for r in state['stock']:
        if r['item'] == item and r['unit'] == unit and (spec is None or r['specification'] == spec):
            out[r['specification']] = out.get(r['specification'], Decimal(0)) + Decimal(r['available'])
    return out


def at_stage(state, item, unit, stage, substage):
    """What is already recorded for this item at this stage (direct purchases and stock issued)."""
    total = Decimal(0)
    for r in state['work'] + [m for m in state['movements'] if m['kind'] == 'issue']:
        if (r.get('item') == item and r.get('unit') == unit and r.get('stage') == stage and r.get('substage') == substage
                and r.get('quantity') not in (None, '')):
            total += Decimal(str(r['quantity']))
    return total


def stage_pairs(state):
    pairs = [(s, sub) for s, subs in cs.STAGES.items() for sub in subs]
    for r in state['stages'] + state['work'] + state['movements']:
        if r.get('stage') and r.get('substage') and (r['stage'], r['substage']) not in pairs:
            pairs.append((r['stage'], r['substage']))
    return pairs


# ---------------------------------------------------------------- one plan run (preview or save)
class Run:
    """Runs a draft against the books inside the caller's transaction. Each row gets its own savepoint."""

    def __init__(self, c, lid, today, source='desktop'):
        self.c, self.lid, self.today, self.source = c, lid, today, source
        self.steps = []        # what is saved, in order (for the count; the token covers what the owner saw)
        self.touched = set()
        self.claimed = set()   # purchases a "... aaya" row of this draft will bring in itself

    def claim(self, intents):
        """A delivery the owner mentions ("350 aur aaye") is that purchase: it must not count as on site before
        the owner's own order of events reaches it."""
        for intent in intents:
            if intent.get('removed') or intent['type'] != 'receive' or not intent.get('item'):
                continue
            src = intent.get('source') or ''
            if src.startswith(('expense:', 'mix:')):
                self.claimed.update(src.split(':', 1)[1].split(','))
                continue
            q, unit = _d(intent.get('quantity')), W.norm_unit(intent.get('unit')) or W.DEFAULT_UNIT.get(intent['item'])
            if not q or not unit:
                continue
            want = _stock_qty(intent['item'], q, unit)
            found = [e for e in candidates(self.c, self.lid, intent['item']) if e['id'] not in self.claimed]
            exact = next((e for e in found if e['stock'] == want), None)
            if exact:
                self.claimed.add(exact['id'])
                continue
            # "12 ton aaya" made of a 7 ton balance and a 5 ton order: those purchases wait for this row
            waiting = sum((Decimal(o['pending']) for o in _state(self.c, self.lid)['orders']
                           if o['item'] == intent['item'] and o['unit'] == want[1] and Decimal(o['pending']) > 0), Decimal(0))
            mixes = _mixes(found, waiting, want[0], want[1])
            if mixes:
                self.claimed.update(e['id'] for e in mixes[0])

    def bring_in(self, item, unit, date):
        """Every delivered (not pending) purchase of this item, saved only in the register and dated on or before
        this row, comes into stock. Returns the preview lines."""
        lines = []
        for e in candidates(self.c, self.lid, item, before=date):
            if not e['pending'] and e['stock'][1] == unit and e['id'] not in self.claimed:
                lines.append(self.import_purchase(e, item))
        return lines

    # -- engine calls
    def _op(self, payload):
        payload = {**payload, 'operation': uuid.uuid4().hex}
        if payload['kind'] in ('issue',):
            parts = cs.preview(self.c, self.lid, payload)['parts']
            payload['confirmed_parts'] = parts
        cs.record(self.c, self.lid, payload, self.source)
        clean = {k: v for k, v in payload.items() if k != 'operation'}
        self.steps.append(['stock', clean])
        if payload.get('item'):
            self.touched.add(payload['item'])

    def _expense(self, data):
        eid = store.add_expense(self.c, {**data, 'ledger_id': self.lid}, self.source)
        self.steps.append(['entry', data])
        return eid

    # -- bring a register purchase into stock
    def import_purchase(self, e, item, received=None):
        """Book a saved purchase into stock. received: None = as the entry says (pending -> 0, else all)."""
        q, unit = e['quantity'], e['q_unit']
        got = (Decimal(0) if e['pending'] else q) if received is None else received
        self._op({'kind': 'order', 'date': e['date'], 'expense_id': e['id'], 'item': item, 'unit': unit,
                  'quantity': str(q), 'received': str(got)})
        where = f"‘{e['description']}’ ({day(e['date'])}, {rs(e['amount'])})"
        if got == q:
            return f'{where} stock mein shamil: {qty(q, unit)} aaya.'
        if got:
            return f'{where} stock mein shamil: {qty(got, unit)} aaya, {qty(q - got, unit)} abhi aana hai.'
        return f'{where} stock mein booking: {qty(q, unit)}, abhi nahi aaya.'

    def receive_order(self, order, quantity, date):
        self._op({'kind': 'receive', 'order_id': order['id'], 'quantity': str(quantity), 'date': date})

    def issue(self, item, quantity, unit, spec, stage, substage, date):
        self._op({'kind': 'issue', 'item': item, 'unit': unit, 'specification': spec, 'quantity': str(quantity),
                  'stage': stage, 'substage': substage, 'date': date})


def _stage_of(intent, pairs):
    if intent.get('substage'):
        for s, sub in pairs:
            if sub == intent['substage'] and (not intent.get('stage') or s == intent['stage']):
                return s, sub
        pair = W.stage_for(intent['substage'], pairs)
        if pair:
            return pair
    return None


def _ask_stage(pairs, text, field='substage'):
    common = [p for p in pairs if p[0] in ('Foundation', 'Grey Structure', 'Finishing')]
    return Ask(field, text, [(sub, f'{s}|{sub}') for s, sub in common[:24]])


def _ask_item(text):
    return Ask('item', text, [(name, name) for name in W.STOCK_ITEMS])


def _unit(intent):
    item = intent['item']
    unit = W.norm_unit(intent.get('unit')) or W.DEFAULT_UNIT.get(item)
    if item == 'Steel' and unit not in ('kg', 'ton'):
        raise Ask('unit', 'Steel kg mein tha ya ton mein?', [('ton', 'ton'), ('kg', 'kg')])
    if not unit:
        raise Ask('unit', f'{item} kis unit mein? (bori, dumper, truck...)', kind='text')
    return unit


def _date(intent, today):
    d = intent.get('date')
    try:
        d = datetime.date.fromisoformat(d) if d else today
    except ValueError:
        d = today
    if d > today:
        raise Ask('date', f'{day(d.isoformat())} abhi aaya nahi. Sahi tareekh batayein.', kind='date')
    return d.isoformat()


def _steel_check(intent, unit, quantity):
    if intent['item'] == 'Steel' and unit == 'kg' and quantity < STEEL_KG_CHECK and not intent.get('unit_ok'):
        n = format(quantity.normalize(), 'f')
        raise Ask('unit', f'{n} kg steel bohat kam lagta hai. {n} ton tha ya {n} kg?',
                  [(f'{n} ton', 'ton'), (f'{n} kg (theek hai)', 'kg!')])


def row_receive(run, intent, state):
    item = intent.get('item') or None
    if not item:
        raise _ask_item('Kaunsa maal aaya?')
    q = _d(intent.get('quantity'))
    if not q or q <= 0:
        raise Ask('quantity', f'Kitna {item} aaya?', kind='number')
    unit = _unit(intent)
    _steel_check(intent, unit, q)
    date = _date(intent, run.today)
    sq, sunit = _stock_qty(item, q, unit)
    title = f'{item} {qty(sq, sunit)} aaya ({day(date)})'
    lines, notes = [], []
    source = intent.get('source')
    if source == 'later':
        run._op({'kind': 'opening', 'item': item, 'unit': unit, 'quantity': str(q), 'date': date,
                 'note': 'Hisaab Saathi: owner said this arrived; payment entry to be linked later'})
        lines.append(f'Stock mein {qty(sq, sunit)} {item}. Kharidari (payment) ki entry baad mein jor dein.')
        return title, lines, notes
    if source and source.startswith('mix:'):
        ids = source[4:].split(',')
        found = {x['id']: x for x in candidates(run.c, run.lid, item)}
        if not all(i in found and found[i]['stock'][1] == sunit for i in ids):
            raise Ask('source', 'Chuni hui kharidari ab nahi mili. Dobara chunein.', _source_options(run, item, date))
        left = sq
        for o in sorted((o for o in state['orders'] if o['item'] == item and o['unit'] == sunit
                         and Decimal(o['pending']) > 0 and o['date'] <= date), key=lambda o: o['date']):
            take = min(left, Decimal(o['pending']))
            if take > 0:
                run.receive_order(o, take, date)
                lines.append(f"Booking ({day(o['date'])}) se {qty(take, sunit)} aaya.")
                left -= take
        for i in ids:
            e = found[i]
            take = min(left, e['stock'][0])
            if take <= 0:
                break
            lines.append(run.import_purchase(e, item, received=Decimal(0)))
            order = next(o for o in _state(run.c, run.lid)['orders'] if o.get('expense_id') == e['id'])
            run.receive_order(order, take, date)
            lines.append(f'Is mein se {qty(take, sunit)} {day(date)} ko aaya.')
            left -= take
        if left > 0:
            notes.append(f'Baqi {qty(left, sunit)} ka source nahi mila.')
        return title, lines, notes
    if source and source.startswith('expense:'):
        e = next((x for x in candidates(run.c, run.lid, item) if x['id'] == source[8:]), None)
        if not e:
            raise Ask('source', 'Chuni hui kharidari ab nahi mili. Dobara chunein.', _source_options(run, item, date))
        got = min(sq, e['stock'][0]) if e['stock'][1] == sunit else None
        if got is None:
            raise Ask('source', 'Is kharidari ki unit alag hai. Koi aur chunein.', _source_options(run, item, date))
        lines.append(run.import_purchase(e, item, received=Decimal(0)))
        state = _state(run.c, run.lid)
        order = next(o for o in state['orders'] if o.get('expense_id') == e['id'])
        run.receive_order(order, got, date)
        lines.append(f'Is booking se {qty(got, sunit)} aaj ki tareekh par aaya.')
        if got < sq:
            notes.append(f'Baqi {qty(sq - got, sunit)} ka source nahi mila.')
        return title, lines, notes
    # 1. bookings already waiting for delivery
    pending = [o for o in state['orders'] if o['item'] == item and o['unit'] == sunit and Decimal(o['pending']) > 0
               and o['date'] <= date]
    waiting = sum((Decimal(o['pending']) for o in pending), Decimal(0))
    if pending and waiting >= sq:
        left = sq
        for o in sorted(pending, key=lambda o: o['date']):
            take = min(left, Decimal(o['pending']))
            if take > 0:
                run.receive_order(o, take, date)
                lines.append(f"Booking ({day(o['date'])}, {o.get('voucher') or 'bina voucher'}) se {qty(take, sunit)} aaya.")
                left -= take
        return title, lines, notes
    found = candidates(run.c, run.lid, item, before=date)
    # 2. a saved purchase of exactly this quantity
    exact = [e for e in found if e['stock'] == (sq, sunit)]
    if len(exact) == 1 or (exact and not intent.get('source')):
        e = exact[0]
        if e['pending']:
            lines.append(run.import_purchase(e, item, received=Decimal(0)))
            order = next(o for o in _state(run.c, run.lid)['orders'] if o.get('expense_id') == e['id'])
            run.receive_order(order, sq, date)
            lines.append(f'Woh {qty(sq, sunit)} {day(date)} ko aaya.')
        else:
            lines.append(run.import_purchase(e, item))
        if len(exact) > 1:
            notes.append('Isi miqdar ki aur kharidari bhi hai; sab se purani chuni.')
        return title, lines, notes
    # 3. purchases marked pending / balance that add up to it ("7 ton balance + 5 ton new order = 12 ton")
    waiting_buys = [e for e in found if e['pending'] and e['stock'][1] == sunit]
    if waiting_buys and sum((e['stock'][0] for e in waiting_buys), Decimal(0)) + waiting >= sq:
        left = sq
        for o in sorted(pending, key=lambda o: o['date']):
            take = min(left, Decimal(o['pending']))
            if take > 0:
                run.receive_order(o, take, date)
                lines.append(f"Booking ({day(o['date'])}) se {qty(take, sunit)} aaya.")
                left -= take
        for e in waiting_buys:
            if left <= 0:
                break
            lines.append(run.import_purchase(e, item, received=Decimal(0)))
            order = next(o for o in _state(run.c, run.lid)['orders'] if o.get('expense_id') == e['id'])
            take = min(left, e['stock'][0])
            run.receive_order(order, take, date)
            lines.append(f'Is mein se {qty(take, sunit)} {day(date)} ko aaya.')
            left -= take
        return title, lines, notes
    # 4. already recorded straight to a stage with the same quantity
    direct = [w for w in state['work'] if w.get('kind') == 'direct' and w.get('item') == item and w.get('unit') == sunit
              and w.get('quantity') not in (None, '') and Decimal(str(w['quantity'])) == sq]
    if direct:
        w = direct[0]
        notes.append(f"Ye {qty(sq, sunit)} pehle se {day(w['date'])} ko seedha {w['substage']} par darj hai "
                     f"(stock mein nahi aata). Kuch naya save nahi hoga.")
        return title, lines, notes
    text = (f'{qty(sq, sunit)} {item} kis kharidari ka hai? Booking mein sirf {qty(waiting, sunit)} baqi hai.' if waiting
            else f'{qty(sq, sunit)} {item} kis kharidari ka hai?' if found
            else f'{qty(sq, sunit)} {item} kis kharidari ka hai? Iski payment ki entry nahi mili.')
    raise Ask('source', text, _source_options(run, item, date, sq, sunit, pending))


def _mixes(found, waiting, sq, sunit):
    """Purchases (at most three, oldest first) that with the bookings already waiting make exactly sq."""
    pool = [e for e in found if e['stock'][1] == sunit and not e['received']][:8]   # never "arrives today" twice
    out = []
    for size in (1, 2, 3):
        for combo in itertools.combinations(pool, size):
            if waiting + sum((e['stock'][0] for e in combo), Decimal(0)) == sq:
                out.append(list(combo))
        if out:
            break
    out.sort(key=lambda combo: -sum(e['pending'] for e in combo))   # purchases marked pending/balance first
    return out[:2]


def _source_options(run, item, date, sq=None, sunit=None, pending=()):
    found = candidates(run.c, run.lid, item, before=date)
    opts = []
    if sq is not None:
        waiting = sum((Decimal(o['pending']) for o in pending), Decimal(0))
        for combo in _mixes(found, waiting, sq, sunit):
            parts = [f"{qty(Decimal(o['pending']), sunit)} booking {day(o['date'])}" for o in pending]
            parts += [f"{qty(e['stock'][0], sunit)} kharidari {day(e['date'])}" for e in combo]
            if len(parts) > 1:
                opts.append((' + '.join(parts) + f' = {qty(sq, sunit)}', 'mix:' + ','.join(e['id'] for e in combo)))
    opts += [(f"{day(e['date'])} · {e['description']} · {rs(e['amount'])}", 'expense:' + e['id']) for e in found][:6]
    opts.append(('Nayi kharidari hai (raqam bataunga)', 'new'))
    opts.append(('Sirf stock mein daalo, payment baad mein', 'later'))
    return opts


def row_use(run, intent, state, pairs):
    item = intent.get('item') or None
    if not item:
        raise _ask_item('Kaunsa maal laga?')
    unit = _unit(intent)
    pair = _stage_of(intent, pairs)
    if not pair:
        raise _ask_stage(pairs, f'{item} kis stage par laga?')
    stage, substage = pair
    date = _date(intent, run.today)
    q, left_after = _d(intent.get('quantity')), _d(intent.get('left_after'))
    if q is not None:
        _steel_check(intent, unit, q)
    lines, notes = [], []
    sunit = _stock_qty(item, Decimal(1), unit)[1]
    # delivered purchases saved only in the register come into stock first, so "on site" is true
    lines.extend(run.bring_in(item, sunit, date))
    state = _state(run.c, run.lid)
    have = sum(on_site(state, item, sunit).values(), Decimal(0))
    want = None
    if q is not None:
        want = _stock_qty(item, q, unit)[0]
    if left_after is not None and q is None:
        left = _stock_qty(item, left_after, unit)[0]
        want = have - left
        if want <= 0:
            raise Ask('quantity', f'Stock mein {qty(have, sunit)} hai aur aap ne {qty(left, sunit)} bacha bataya. '
                                   f'{substage} par kitna laga?', kind='number')
        lines.append(f'{qty(have, sunit)} mein se {qty(left, sunit)} bacha, to {substage} par {qty(want, sunit)} laga.')
    if want is None or want <= 0:
        raise Ask('quantity', f'{substage} par kitna {item} laga?', kind='number')
    title = f'{item} {qty(want, sunit)} {substage} par laga ({day(date)})'
    already = at_stage(state, item, sunit, stage, substage)
    if already and q is not None:
        mode = intent.get('mode')
        if mode not in ('total', 'more'):
            raise Ask('mode', f'{substage} par {qty(already, sunit)} {item} pehle se darj hai. '
                              f'Aap ka {qty(want, sunit)} kul hai ya is ke ilawa?',
                      [(f'Kul {qty(want, sunit)} (pehle wala shamil)', 'total'),
                       (f'Is ke ilawa {qty(want, sunit)} (kul {qty(already + want, sunit)})', 'more')])
        if mode == 'total':
            if want <= already:
                notes.append(f'{substage} par pehle se {qty(already, sunit)} darj hai. Kuch naya save nahi hoga.')
                return title, lines, notes
            lines.append(f'Kul {qty(want, sunit)} − pehle se {qty(already, sunit)} = {qty(want - already, sunit)} stock se.')
            want -= already
    have = sum(on_site(state, item, sunit).values(), Decimal(0))
    if have < want:
        if intent.get('source') == 'opening':
            run._op({'kind': 'opening', 'item': item, 'unit': sunit, 'quantity': str(want - have), 'date': date,
                     'note': 'Hisaab Saathi: owner said this stock was already on site'})
            lines.append(f'Pehle se mojood stock: {qty(want - have, sunit)} shamil.')
            state = _state(run.c, run.lid)
        else:
            raise Ask('source', f'Stock mein sirf {qty(have, sunit)} {item} hai, {qty(want - have, sunit)} kam hai. '
                                'Ye kahan se aaya?',
                      [('Pehle se site par tha (purana stock)', 'opening')])
    specs = {s: v for s, v in on_site(state, item, sunit).items() if v > 0}
    spec = intent.get('spec')
    if spec is None:
        if len(specs) > 1:
            raise Ask('spec', f'{item} ki kaunsi qisam?', [(s or 'Aam', s) for s in specs])
        spec = next(iter(specs), '')
    run.issue(item, want, sunit, spec, stage, substage, date)
    after = sum(on_site(_state(run.c, run.lid), item, sunit).values(), Decimal(0))
    lines.append(f'{substage} par {qty(want, sunit)} istemal. Ab stock mein {qty(after, sunit)} bacha.')
    return title, lines, notes


def row_count(run, intent, state):
    item = intent.get('item') or None
    if not item:
        raise _ask_item('Kis cheez ka bacha hua stock?')
    q = _d(intent.get('quantity'))
    if q is None:
        raise Ask('quantity', f'Kitna {item} bacha hai?', kind='number')
    unit = _unit(intent)
    date = _date(intent, run.today)
    sq, sunit = _stock_qty(item, q, unit)
    lines, notes = list(run.bring_in(item, sunit, date)), []
    have = sum(on_site(_state(run.c, run.lid), item, sunit).values(), Decimal(0))
    run._op({'kind': 'count', 'item': item, 'unit': unit, 'quantity': str(q), 'date': date})
    title = f'{item} ginti: {qty(sq, sunit)} bacha ({day(date)})'
    diff = sq - have
    if diff == 0:
        lines.append(f'Ginti darj. App ke hisaab se bhi {qty(have, sunit)}. Farq nahi.')
    elif diff < 0:
        lines.append(f'Ginti darj. App ke hisaab se {qty(have, sunit)} hona chahiye; {qty(-diff, sunit)} kam hai.')
        notes.append(f'{qty(-diff, sunit)} kis stage par laga? Bata dein to woh bhi darj kar doon.')
    else:
        lines.append(f'Ginti darj. App ke hisaab se {qty(have, sunit)} tha; {qty(diff, sunit)} zyada hai.')
        notes.append('Shayad koi aamad (delivery) darj nahi hui. Bata dein kab aur kitna aaya.')
    return title, lines, notes


def _duplicate(c, lid, amount, date, category, words):
    d = datetime.date.fromisoformat(date)
    lo, hi = (d - datetime.timedelta(days=3)).isoformat(), (d + datetime.timedelta(days=3)).isoformat()
    for r in c.execute("SELECT date,description,amount,category FROM expenses WHERE ledger_id=? AND amount=? AND date BETWEEN ? AND ?",
                       (lid, amount, lo, hi)):
        if category is None or (r['category'] or '').casefold() == category.casefold() or words & set(re.findall(r'[a-z]+', r['description'].casefold())):
            return r
    return None


def row_labour(run, intent, state, pairs):
    who = (intent.get('who') or 'Labour').strip()[:60] or 'Labour'
    pair = _stage_of(intent, pairs)
    if not pair:
        raise _ask_stage(pairs, f'{who} ka kaam kis stage par tha?')
    stage, substage = pair
    amount = intent.get('amount')
    if not amount or amount <= 0:
        raise Ask('amount', f'{substage} par {who} ko kitne paise diye?', kind='number')
    date = _date(intent, run.today)
    dup = _duplicate(run.c, run.lid, amount, date, 'Labour', {who.casefold()})
    if dup and not intent.get('duplicate_ok'):
        raise Ask('duplicate_ok', f"Ye pehle se darj lagta hai: ‘{dup['description']}’ {rs(dup['amount'])} ({day(dup['date'])}). "
                                  'Phir bhi naya darj karun?', [('Haan, ye alag payment hai', 'yes')])
    eid = run._expense({'date': date, 'description': f'{who} — {substage}', 'category': 'Labour', 'amount': amount,
                        'note': f'Hisaab Saathi: {intent.get("words") or ""}'.strip()[:300]})
    run._op({'kind': 'labour', 'expense_id': eid, 'date': date, 'stage': stage, 'substage': substage, 'item': who})
    title = f'{who}: {rs(amount)} — {substage} ({day(date)})'
    return title, [f'Register mein nayi entry (Labour) {rs(amount)}, aur {substage} ke kharche mein shamil.'], []


def row_purchase(run, intent, state, pairs):
    item = intent.get('item') or None
    if not item:
        raise _ask_item('Kya kharida?')
    q = _d(intent.get('quantity'))
    if not q or q <= 0:
        raise Ask('quantity', f'Kitna {item} kharida?', kind='number')
    unit = _unit(intent)
    _steel_check(intent, unit, q)
    rate = _d(intent.get('rate'))
    amount = intent.get('amount')
    worked = None
    if rate is not None:
        worked = int((q * rate).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if amount is None and worked is None:
        raise Ask('amount', f'{qty(q, unit)} {item} ki kul raqam kitni thi?', kind='number')
    if amount is not None and worked is not None and amount != worked:
        raise Ask('amount', f'{qty(q, unit)} × {rate.normalize()} = {rs(worked)}, magar aap ne {rs(amount)} likha. '
                            'Sahi kul raqam?', [(rs(worked), str(worked)), (rs(amount), str(amount))])
    amount = amount if amount is not None else worked
    date = _date(intent, run.today)
    dup = _duplicate(run.c, run.lid, amount, date, None, {item.casefold()})
    if dup and not intent.get('duplicate_ok'):
        raise Ask('duplicate_ok', f"Ye kharidari pehle se darj lagti hai: ‘{dup['description']}’ {rs(dup['amount'])} "
                                  f"({day(dup['date'])}). Phir bhi naya darj karun?", [('Haan, ye alag kharidari hai', 'yes')])
    label = f'{item} {format(q.normalize(), "f")} {unit}' + (f' @{format(rate.normalize(), "f")}' if rate else '')
    entry = {'date': date, 'description': label, 'category': 'Material', 'subcategory': item, 'qty': str(q),
             'unit': unit, 'amount': amount, 'note': f'Hisaab Saathi: {intent.get("words") or ""}'.strip()[:300]}
    if rate is not None:
        entry['rate'] = str(rate)
    if intent.get('supplier'):
        entry['supplier'] = {'name': str(intent['supplier'])[:120]}
    eid = run._expense(entry)
    received = Decimal(0) if intent.get('pending') else q
    run._op({'kind': 'order', 'date': date, 'expense_id': eid, 'item': item, 'unit': unit, 'quantity': str(q),
             'received': str(received)})
    sq, sunit = _stock_qty(item, q, unit)
    title = f'Kharidari: {item} {qty(sq, sunit)} — {rs(amount)} ({day(date)})'
    lines = [f'Register mein nayi entry (Material › {item}) {rs(amount)}.',
             f'Stock mein {qty(sq, sunit)}' + (' booking, abhi nahi aaya.' if intent.get('pending') else ' aaya.')]
    return title, lines, []


def row_import(run, intent, state):
    """A saved purchase the owner asked to bring into stock (from the gaps list)."""
    eid = intent.get('expense_id')
    item = intent.get('item')
    e = next((x for x in candidates(run.c, run.lid, item) if x['id'] == eid), None) if item else None
    if not e:
        raise Ask('remove', 'Ye kharidari ab stock mein aa chuki hai ya mil nahi rahi. Ye line hata dein.', [])
    title = f"Stock mein shamil: {e['description']} ({day(e['date'])})"
    return title, [run.import_purchase(e, item)], []


def row_link(run, intent, state):
    """Saved entries whose note already names a stage ('Stage: Foundation - Raft'): add them to that stage's cost."""
    rows = intent.get('rows') or []
    labour = [r for r in rows if r['kind'] in cs.BATCH_KINDS]
    title = f"{len(rows)} entries ko unki stage se jorna"
    lines = []
    if labour:
        preview = cs.preview(run.c, run.lid, {'kind': 'link_stage_batch', 'rows': labour})
        run._op({'kind': 'link_stage_batch', 'date': run.today.isoformat(), 'rows': labour,
                 'confirmed_batch': preview['confirmation']})
        for r in preview['rows']:
            lines.append(f"{r['description']} ({rs(r['amount'])}) → {r['substage']}")
    for r in rows:
        if r['kind'] == 'direct':
            run._op({'kind': 'direct', 'expense_id': r['expense_id'], 'date': r['date'], 'item': r['item'],
                     'unit': r['unit'], 'quantity': r['quantity'], 'stage': r['stage'], 'substage': r['substage']})
            lines.append(f"{r['description']} ({rs(r['amount'])}) → {r['substage']}")
    return title, lines, []


# ---------------------------------------------------------------- corrections of what is already saved (2026-12-08)
# The owner says what is wrong in plain words ("10 kg steel asal mein binding wire thi", "gera lean ki bajaye
# compaction pe thi", "raft pe steel 8372 kg laga tha"). Saathi finds the saved line, asks when more than one fits,
# and uses the same engine corrections as the Stock screen (correct_work, correct_issue, unlink_purchase): each one
# keeps the original in History with the owner's words as the reason.
REF = re.compile(r'(?:work|issue|expense):[A-Za-z0-9-]{1,40}')
STOP = (W.NOT_A_NAME | W.WAS | W.NOT | W.CORRECT | W.INSTEAD | W.MOVE |
        {'for', 'the', 'of', 'and', 'kharcha', 'kharchay', 'stage', 'line', 'nov', 'dec', 'oct'})


def _keywords(text, stages=()):
    out = []
    for w in re.findall(r'[a-z]+', str(text or '').casefold()):
        if len(w) < 3 or w in STOP or W.stage_for(w, stages) or w in W.MONTHS or w in W.UNIT_WORDS:
            continue
        if any(w in words for words, _ in W.STAGE_WORDS):
            continue
        out.append(w)
    return out


def _like(keywords, text):
    """How many of the owner's words appear in a saved description ('bowser' ~ 'BOUZER')."""
    words = re.findall(r'[a-z]+', str(text or '').casefold())
    hits = 0
    for k in keywords:
        if any(k == w or (len(k) >= 4 and (w.startswith(k) or k.startswith(w) and len(w) >= 4))
               or (len(k) >= 5 and difflib.SequenceMatcher(None, k, w).ratio() >= 0.65) for w in words):
            hits += 1
    return hits


def _expenses(c, lid):
    return {r['id']: dict(r) for r in c.execute(
        "SELECT id,date,voucher,description,amount,qty,unit,category,subcategory FROM expenses "
        "WHERE ledger_id=? AND direction='expense'", (lid,))}


def saved_lines(c, lid, state):
    """Every stage line (direct, labour, service, transport and stock issued) and every register entry not yet in
    Construction stock, in one list Saathi can choose from."""
    entries = _expenses(c, lid)
    out = []
    for w in state['work']:
        e = entries.get(w.get('expense_id')) or {}
        out.append({'ref': 'work:' + w['id'], 'source': 'work', 'row': w, 'kind': w['kind'], 'item': w.get('item'),
                    'unit': w.get('unit'), 'quantity': w.get('quantity'), 'stage': w.get('stage'),
                    'substage': w.get('substage'), 'date': w['date'], 'cost': w.get('cost'),
                    'text': e.get('description') or w.get('item') or '', 'entry': e})
    for m in state['movements']:
        if m['kind'] == 'issue':
            out.append({'ref': 'issue:' + m['id'], 'source': 'issue', 'row': m, 'kind': 'issue', 'item': m.get('item'),
                        'unit': m.get('unit'), 'quantity': m.get('quantity'), 'stage': m.get('stage'),
                        'substage': m.get('substage'), 'date': m['date'], 'cost': m.get('cost'),
                        'text': m.get('item') or '', 'entry': {}})
    linked = _linked_ids(c, lid)
    acquisitions = store.acquisition_ids(c)
    for e in entries.values():
        if e['id'] in linked or e['id'] in acquisitions or not e['amount']:
            continue
        out.append({'ref': 'expense:' + e['id'], 'source': 'expense', 'row': e, 'kind': None,
                    'item': item_of(f"{e['description']} {e['subcategory'] or ''}"), 'unit': None, 'quantity': None,
                    'stage': None, 'substage': None, 'date': e['date'], 'cost': e['amount'], 'text': e['description'],
                    'entry': e})
    return out


def _line_label(line):
    q = ''
    if line['quantity'] not in (None, '') and line['unit']:
        q = ' ' + qty(_d(line['quantity']), line['unit'])
    where = f" — {line['substage']}" if line['substage'] else ' — kisi stage par nahi'
    what = line['item'] or line['text']
    text = f", ‘{line['text']}’" if line['text'] and line['text'] != line['item'] else ''
    money = f", {rs(line['cost'])}" if line['cost'] is not None else ''
    return f"{what}{q}{where} ({day(line['date'])}{text}{money})"[:160]


def _pick(intent, lines, question):
    """The one saved line this row is about: the owner's earlier choice, the only match, or a question."""
    chosen = intent.get('target')
    if chosen:
        line = next((l for l in lines if l['ref'] == chosen), None)
        if line:
            return line
        intent.pop('target', None)
    if len(lines) == 1:
        return lines[0]
    if not lines:
        return None
    raise Ask('target', question, [(_line_label(l), l['ref']) for l in lines[:8]])


def _same_qty(line, q):
    return q is None or (line['quantity'] not in (None, '') and _d(line['quantity']) == q)


def _reason(run, intent):
    return f"Hisaab Saathi: {intent.get('words') or ''}".strip()[:300]


def _filters(intent, lines, *, item=None, substage=None):
    """Narrow by what the owner said: item, stage, quantity, date. A filter that would leave nothing is skipped."""
    item = item if item is not None else intent.get('item')
    steps = []
    if item:
        steps.append(lambda l: l['item'] == item)
    if substage:
        steps.append(lambda l: l['substage'] == substage)
    q = _d(intent.get('quantity'))
    if q:
        unit = W.norm_unit(intent.get('unit')) or W.DEFAULT_UNIT.get(item or '')
        want = _stock_qty(item, q, unit)[0] if item and unit else q
        steps.append(lambda l: _same_qty(l, want) or _same_qty(l, q))
    if intent.get('date'):
        steps.append(lambda l: l['date'] == intent['date'] or (l['entry'] or {}).get('date') == intent['date'])
    for keep in steps:
        narrower = [l for l in lines if keep(l)]
        if narrower:
            lines = narrower
    return lines


def _correct_work(run, line, reason, **change):
    w = line['row']
    payload = {'kind': 'correct_work', 'work_id': w['id'], 'work_kind': change.get('kind', w['kind']),
               'stage': change.get('stage', w.get('stage')), 'substage': change.get('substage', w.get('substage')),
               'item': change.get('item', w.get('item')), 'date': run.today.isoformat(), 'note': reason}
    if w.get('quantity') not in (None, ''):
        payload.update(quantity=str(change.get('quantity', w['quantity'])), unit=w.get('unit'))
        if w.get('specification'):
            payload['specification'] = w['specification']
    preview = cs.preview(run.c, run.lid, payload)
    run._op({**payload, 'confirmed_correction': preview['confirmation']})


def _correct_issue(run, line, quantity, reason):
    payload = {'kind': 'correct_issue', 'issue_id': line['row']['id'], 'quantity': str(quantity),
               'date': run.today.isoformat(), 'note': reason}
    preview = cs.preview(run.c, run.lid, payload)
    run._op({**payload, 'confirmed_correction': preview['confirmation']})
    return preview


def row_rename(run, intent, state, pairs):
    """'10 kg steel asal mein binding wire thi': a stage line saved under the wrong item."""
    new = W.norm_item(intent.get('new_item')) or (str(intent.get('new_item') or '').strip()[:60] or None)
    old = intent.get('item')
    if not new:
        raise Ask('new_item', 'Sahi item kya hai?', [(n, n) for n in W.STOCK_ITEMS], kind='text')
    lines = [l for l in saved_lines(run.c, run.lid, state) if l['source'] in ('work', 'issue')]
    chosen = [l for l in lines if l['ref'] == intent.get('target')]
    if chosen:
        old = chosen[0]['item']
    found = chosen or ([l for l in lines if l['item'] == old] if old else [])
    if old and not found and any(l['item'] == new for l in lines):
        old, new = new, old    # "binding wire ko steel likha tha"
        found = [l for l in lines if l['item'] == old]
    if not old or not found:
        raise Ask('item', f'Kis cheez ko {new} hona chahiye tha? (Jo galat naam se darj hai.)', kind='text')
    if not chosen:
        found = _filters(intent, found, item=old, substage=intent.get('substage'))
    line = _pick(intent, found, f'{old} ki kaunsi line asal mein {new} thi?')
    if line['source'] == 'issue':
        raise store.Invalid(f'{old} {line["substage"]} par stock se laga tha. Stock wali cheez ka naam yahan se nahi '
                            'badalta: pehle yeh istemal theek karein (miqdaar 0), phir sahi item stock mein laayein.')
    _correct_work(run, line, _reason(run, intent), item=new)
    title = f'{old} → {new}: {line["substage"]}' + (f' {qty(_d(line["quantity"]), line["unit"])}' if line['quantity'] else '')
    lines_out = [f'{line["substage"]} par yeh line ab {new} ke naam se darj hogi.'
                 + (f' Kharcha wahi rahega ({rs(line["cost"])}).' if line['cost'] is not None else ''),
                 'Purani line History mein mehfooz rahegi.']
    return title, lines_out, []


def _move_kind(e):
    cat = (e.get('category') or '').casefold()
    return 'labour' if cat in ('labour', 'salary') else 'transport' if cat == 'transport' else 'service'


def _moveable(intent, lines, pairs):
    """The saved lines the owner's words point at. An entry's own name counts most ('spreading charges'); words
    that are also stage names break ties ('Compaction Test' over 'Soil test' for 'compaction test')."""
    if intent.get('substage'):
        lines = [l for l in lines if l['substage'] == intent['substage']]
    lines = [l for l in lines if not (l['source'] == 'issue' and not _d(l['quantity']))]   # corrected to 0 earlier
    if intent.get('item'):
        lines = [l for l in lines if l['item'] == intent['item']]
    words = _keywords(intent.get('words'), pairs)
    every = [w for w in re.findall(r'[a-z]+', str(intent.get('words') or '').casefold()) if len(w) >= 4 and w not in STOP]
    if words or not intent.get('item'):
        scored = [(_like(words, l['text']) * 10 + _like(every, l['text']), l) for l in lines]
        best = max((s for s, _ in scored), default=0)
        if best or not intent.get('item'):
            lines = [l for s, l in scored if s and s == best]
    return _filters(intent, lines, item=intent.get('item') or '', substage=intent.get('substage'))


def row_move(run, intent, state, pairs):
    """'gera lean ki bajaye compaction pe thi' / 'water bowser compaction ka tha': a cost on the wrong stage, or not
    on any stage yet."""
    to = (intent.get('to_stage'), intent.get('to_substage'))
    if not to[1]:
        raise _ask_stage(pairs, 'Kis stage par honi chahiye?', field='to_substage')
    if not to[0]:
        to = W.stage_for(to[1], pairs) or (None, to[1])
        if not to[0]:
            raise _ask_stage(pairs, f'“{to[1]}” kaunsi stage hai?', field='to_substage')
    every = saved_lines(run.c, run.lid, state)
    # the line the owner already chose (a ready fix from the gaps list, or an answer), else a search
    lines = ([l for l in every if l['ref'] == intent.get('target') and l['substage'] != to[1]]
             or _moveable(intent, [l for l in every if l['substage'] != to[1]], pairs))
    if not lines:
        what = intent.get('item') or 'Ye cheez'
        raise store.Invalid(f'{what} ki koi line nahi mili' + (f' ({intent["substage"]} par)' if intent.get('substage') else '')
                            + '. Entry ka naam ya tareekh bhi likh dein.')
    line = _pick(intent, lines, f'Kaunsi line {to[1]} par jani hai?')
    reason = _reason(run, intent)
    q = _d(intent.get('quantity'))
    if line['source'] == 'work':
        if q and not _same_qty(line, _stock_qty(line['item'], q, W.norm_unit(intent.get('unit')) or line['unit'])[0]):
            raise store.Invalid('Seedhi stage wali line poori hi doosri stage par jati hai. Miqdaar ke baghair likhein.')
        _correct_work(run, line, reason, stage=to[0], substage=to[1])
        moved = f"{_line_label(line).split(' — ')[0]} {line['substage']} se {to[1]} par."
    elif line['source'] == 'issue':
        have = _d(line['quantity'])
        unit = line['unit']
        q = _stock_qty(line['item'], q, W.norm_unit(intent.get('unit')) or unit)[0] if q else have
        if q > have:
            raise store.Invalid(f'{line["substage"]} par sirf {qty(have, unit)} {line["item"]} laga hai.')
        _correct_issue(run, line, have - q, reason)
        m = line['row']
        run.issue(m['item'], q, unit, m.get('specification', ''), to[0], to[1], m['date'])
        moved = f'{line["item"]} {qty(q, unit)} {line["substage"]} se {to[1]} par (usi tareekh {day(m["date"])}).'
    else:
        e = line['entry']
        amount = expense_quantity(e) if line['item'] else None
        if line['item'] and amount and amount[1] and (e.get('category') or '').casefold() == 'material':
            sq, sunit = _stock_qty(line['item'], *amount)
            run._op({'kind': 'direct', 'expense_id': e['id'], 'date': e['date'], 'item': line['item'], 'unit': sunit,
                     'quantity': str(sq), 'stage': to[0], 'substage': to[1]})
        else:
            rows = [{'kind': _move_kind(e), 'expense_id': e['id'], 'stage': to[0], 'substage': to[1]}]
            preview = cs.preview(run.c, run.lid, {'kind': 'link_stage_batch', 'rows': rows})
            run._op({'kind': 'link_stage_batch', 'date': run.today.isoformat(), 'rows': rows,
                     'confirmed_batch': preview['confirmation']})
        moved = f"‘{e['description']}’ ({rs(e['amount'])}) ab {to[1]} ke kharche mein."
    name = line['text'] if line['source'] == 'expense' else (line['item'] or line['text'])
    title = f'{name}: {line["substage"] or "koi stage nahi"} → {to[1]}'
    return title, [moved, 'Stage ki cost isi hisaab se badlegi. Purani line History mein rahegi.'], []


def row_fix_qty(run, intent, state, pairs):
    """'raft pe steel 8372 kg laga tha': the quantity saved on a stage is wrong."""
    item = intent.get('item')
    if not item:
        raise _ask_item('Kis cheez ki miqdaar theek karni hai?')
    q = _d(intent.get('quantity'))
    if not q or q < 0:
        raise Ask('quantity', f'Sahi miqdaar kitni hai?', kind='number')
    unit = _unit(intent)
    lines = [l for l in saved_lines(run.c, run.lid, state) if l['source'] in ('work', 'issue') and l['item'] == item
             and l['quantity'] not in (None, '')]
    if intent.get('substage'):
        lines = [l for l in lines if l['substage'] == intent['substage']]
    if not lines:
        raise store.Invalid(f'{item} ki koi line nahi mili' + (f' {intent["substage"]} par' if intent.get('substage') else '') + '.')
    old = _d(intent.get('old_quantity'))
    if old:
        same = [l for l in lines if _same_qty(l, _stock_qty(item, old, unit)[0])]
        lines = same or lines
    if not intent.get('substage') and len({l['substage'] for l in lines}) > 1:
        raise _ask_stage([(l['stage'], l['substage']) for l in lines], f'{item} kis stage par?')
    line = _pick(intent, lines, f'{item} ki kaunsi line theek karni hai?')
    want, sunit = _stock_qty(item, q, unit)
    if sunit != line['unit']:
        raise Ask('unit', f'{line["substage"]} par {item} {line["unit"]} mein darj hai. Sahi miqdaar {line["unit"]} mein likhein.',
                  [(line['unit'], line['unit'] + '!')])
    have = _d(line['quantity'])
    if want == have:
        return f'{item} {line["substage"]}: {qty(have, sunit)}', [f'Pehle se {qty(have, sunit)} darj hai. Kuch nahi badla.'], []
    reason = _reason(run, intent)
    if line['source'] == 'issue':
        _correct_issue(run, line, want, reason)
        note = 'Stock mein farq wapas ya kam hoga; cost FIFO se dobara.'
    else:
        _correct_work(run, line, reason, quantity=format(want.normalize(), 'f'))
        note = 'Kharcha wahi rahega (register ki entry nahi badalti).'
    title = f'{item} {line["substage"]}: {qty(have, sunit)} → {qty(want, sunit)}'
    return title, [f'{line["substage"]} par {item} ab {qty(want, sunit)} darj hoga.', note], []


def row_unstock(run, intent, state, pairs):
    """'2 nov wali bricks entry stock se nikalo (aur delete karo)': a wrong purchase out of stock."""
    entries = _expenses(run.c, run.lid)
    linked = {}
    for o in state['orders']:
        if o.get('expense_id') in entries:
            linked.setdefault(o['expense_id'], o)
    for w in state['work']:
        if w.get('expense_id') in entries and w['kind'] == 'direct':
            linked.setdefault(w['expense_id'], w)
    lines = []
    for eid, r in linked.items():
        e = entries[eid]
        lines.append({'ref': 'expense:' + eid, 'source': 'expense', 'row': e, 'entry': e, 'item': r.get('item'),
                      'unit': r.get('unit'), 'quantity': r.get('quantity'), 'stage': r.get('stage'),
                      'substage': r.get('substage'), 'date': e['date'], 'cost': e['amount'], 'text': e['description']})
    if intent.get('amount'):
        lines = [l for l in lines if l['cost'] == intent['amount']] or lines
    lines = _filters(intent, lines)
    if intent.get('item'):
        lines = [l for l in lines if l['item'] == intent['item']]
    if not lines:
        raise store.Invalid('Stock mein aisi koi kharidari nahi mili. Item, tareekh ya raqam likh dein.')
    line = _pick(intent, sorted(lines, key=lambda l: l['date']), 'Kaunsi kharidari stock se nikalni hai?')
    e = line['entry']
    reason = _reason(run, intent)
    preview = cs.preview(run.c, run.lid, {'kind': 'unlink_purchase', 'expense_id': e['id'], 'note': reason,
                                          'date': run.today.isoformat()})
    run._op({'kind': 'unlink_purchase', 'expense_id': e['id'], 'note': reason, 'date': run.today.isoformat(),
             'confirmed_removal': preview['confirmation']})
    out = [f"‘{e['description']}’ ({day(e['date'])}, {rs(e['amount'])}) stock se nikal jayegi."]
    for s in preview['stock_after']:
        out.append(f"Is ke baad stock: {s['item']} {qty(_d(s['available']), s['unit'])}.")
    if intent.get('delete'):
        store.delete_expense(run.c, e['id'], run.source)
        run.steps.append(['delete', {'expense_id': e['id']}])
        out.append('Register se bhi delete hogi (Recently Deleted mein wapas mil sakti hai).')
    title = f"Stock se nikalo{' aur delete' if intent.get('delete') else ''}: {e['description']}"
    return title, out, []


PAYMENT_WORDS = re.compile(r'\b(?:payment|paymnt|qist|kist|installment|advance|1st|2nd|3rd|first|second|theka|theke|contract)\b', re.I)


def row_contract(run, intent, state, pairs):
    """'Baber ka theka excavation aur backfilling 5 lakh': a contractor agreement, with the payments already made."""
    who = (intent.get('who') or '').strip()[:120]
    if not who:
        raise Ask('who', 'Theka kis ka hai? (Thekedar ka naam)', kind='text')
    amount = intent.get('amount')
    if not amount or amount <= 0:
        raise Ask('amount', f'{who} ka theka kul kitne ka hai?', kind='number')
    phase = (intent.get('phase') or intent.get('substage') or 'Construction').strip()[:120]
    current = project_file.commitments(run.c, run.lid)
    mine = next((x for x in current['items'] if x['vendor'].casefold() == who.casefold()
                 and x['phase'].casefold() == phase.casefold()), None)
    taken = {eid for x in current['items'] if x is not mine for eid in x['payments']}
    name = who.casefold()
    paid = {eid: 'payment' for eid in (mine or {}).get('payments', {})}
    for e in current['expenses']:
        if e['id'] in taken or e['direction'] != 'expense':
            continue
        if re.search(rf'\b{re.escape(name)}\b', (e['description'] or '').casefold()):
            paid.setdefault(e['id'], 'advance' if 'advance' in e['description'].casefold() else 'payment')
    data = {'vendor': who, 'phase': phase, 'agreed': int(amount), 'certified': mine['certified'] if mine else None,
            'adjustment': mine['adjustment'] if mine else 0, 'payments': paid}
    if mine:
        data['id'] = mine['id']
    after = project_file.save_commitment(run.c, run.lid, data, run.source)
    run.steps.append(['contract', {'vendor': who, 'phase': phase, 'agreed': int(amount)}])
    item = next(x for x in after['items'] if x['vendor'] == who and x['phase'] == phase)
    names = {e['id']: e for e in after['expenses']}
    out = [f'Theka: {who} — {phase}, kul {rs(int(amount))}.']
    for eid in item['payments']:
        e = names.get(eid)
        if e:
            out.append(f"Payment: ‘{e['description']}’ {rs(e['amount'])} ({day(e['date'])}).")
    out.append(f"Diye: {rs(item['paid'])}. Baaki: {rs(item['outstanding'])}.")
    notes = [] if item['payments'] else [f'{who} ke naam ki koi payment register mein nahi mili. Baad mein jor sakte hain.']
    return f'Theka: {who} ({phase})', out, notes


ROWS = {'receive': row_receive, 'count': row_count, 'import': row_import, 'link': row_link}
STAGED = {'use': row_use, 'labour': row_labour, 'purchase': row_purchase, 'rename': row_rename, 'move': row_move,
          'fix_qty': row_fix_qty, 'unstock': row_unstock, 'contract': row_contract}


def run_draft(c, lid, intents, today, source='desktop'):
    """Run every row in order inside the caller's transaction. Returns (rows, steps, run)."""
    run = Run(c, lid, today, source)
    rows = {}
    order = [i for i, intent in enumerate(intents[:MAX_INTENTS]) if not intent.get('removed')]
    run.claim([intents[i] for i in order])
    # "8.5 ton steel raft pe laga ... 12 ton steel aa gaya": a use that is short of stock waits for the
    # deliveries later in the same message, then runs once more.
    queue, retried = list(order), set()
    while queue:
        i = queue.pop(0)
        intent = intents[i]
        state = _state(c, lid)
        pairs = stage_pairs(state)
        sp = f'saathi_{i}'
        c.execute(f'SAVEPOINT {sp}')
        mark = len(run.steps)
        row = {'i': i, 'type': intent['type'], 'words': intent.get('words') or '', 'lines': [], 'notes': []}
        try:
            fn = STAGED.get(intent['type'])
            if fn:
                title, lines, notes = fn(run, intent, state, pairs)
            else:
                title, lines, notes = ROWS[intent['type']](run, intent, state)
            row.update(status='ok' if run.steps[mark:] else 'info', title=title, lines=lines, notes=notes)
            c.execute(f'RELEASE {sp}')
        except Ask as a:
            c.execute(f'ROLLBACK TO {sp}')
            c.execute(f'RELEASE {sp}')
            del run.steps[mark:]
            if (a.question['field'] == 'source' and intent['type'] == 'use' and i not in retried
                    and any(intents[j]['type'] in ('receive', 'purchase', 'import') and intents[j].get('item') == intent.get('item')
                            for j in queue)):
                retried.add(i)
                queue.append(i)
                continue
            row.update(status='ask', title=_title(intent), question=a.question)
            waiting_on = [j for j in order if j in rows and rows[j]['status'] == 'ask' and i in retried
                          and intents[j]['type'] in ('receive', 'purchase') and intents[j].get('item') == intent.get('item')]
            if waiting_on:   # the shortage is probably that delivery: answer it first instead of guessing here
                row.update(status='info', question=None,
                           notes=[f"Pehle “{rows[waiting_on[0]]['title']}” wali line ka jawab dein; "
                                  'phir ye line khud theek ho jayegi.'])
        except (store.Invalid, ValueError, KeyError) as e:
            c.execute(f'ROLLBACK TO {sp}')
            c.execute(f'RELEASE {sp}')
            del run.steps[mark:]
            row.update(status='error', title=_title(intent), error=str(e))
        rows[i] = row
    return [rows[i] for i in order], run


def _title(intent):
    t = intent['type']
    item = intent.get('item') or 'maal'
    q = intent.get('quantity')
    unit = W.norm_unit(intent.get('unit')) or W.DEFAULT_UNIT.get(item)
    try:
        q = qty(*_stock_qty(item, Decimal(str(q)), unit)) if q not in (None, '') and unit else             format(Decimal(str(q)).normalize(), 'f') if q not in (None, '') else ''
    except (ArithmeticError, ValueError, TypeError):
        q = str(q)
    sub = intent.get('substage') or ''
    return {'receive': f'{item} {q} aaya', 'use': f'{item} {q} {sub} par laga', 'count': f'{item} {q} bacha',
            'labour': f"{intent.get('who') or 'Labour'} — {sub}", 'purchase': f'Kharidari: {item} {q}',
            'import': 'Purani kharidari stock mein', 'link': 'Entries ko stage se jorna',
            'rename': f"{item} → {intent.get('new_item') or '?'}",
            'move': f"{intent.get('item') or 'Line'}: {sub or ''} → {intent.get('to_substage') or '?'}",
            'fix_qty': f'{item} {sub}: sahi miqdaar {q}', 'unstock': f'{item}: stock se nikalo',
            'contract': f"Theka: {intent.get('who') or '?'}"}.get(t, t).replace('  ', ' ').strip()


def books_mark(c):
    """Changes whenever anything in the books changes (history is append-only)."""
    h = c.execute('SELECT COALESCE(MAX(id),0) FROM history').fetchone()[0]
    o = c.execute('SELECT COUNT(*) FROM construction_operations').fetchone()[0]
    return f'{h}:{o}'


def token_for(lid, mark, rows, stock):
    """What the owner saw: every row's title, lines and notes, and the stock after. Saving recomputes it and must
    get the same value from the same books, so the save is exactly the preview."""
    seen = [[r.get('status'), r.get('title'), r.get('lines'), r.get('notes')] for r in rows]
    return hashlib.sha256(json.dumps([lid, mark, seen, stock], sort_keys=True, default=str).encode()).hexdigest()


def stock_summary(c, lid, items):
    out = []
    for r in _state(c, lid)['stock']:
        if r['item'] in items:
            out.append({'item': r['item'], 'text': f"{r['item']}: {qty(Decimal(r['available']), r['unit'])}"})
    return sorted(out, key=lambda r: r['text'])   # same order every time (the save token includes it)


def preview(c, lid, intents, today):
    """Rows + token. Rolls everything back."""
    c.execute('BEGIN IMMEDIATE')
    try:
        mark = books_mark(c)
        rows, run = run_draft(c, lid, intents, today)
        stock = stock_summary(c, lid, run.touched)
    finally:
        c.rollback()
    ready = bool(run.steps) and all(r['status'] in ('ok', 'info') for r in rows)
    return {'rows': rows, 'stock': stock, 'ready': ready, 'token': token_for(lid, mark, rows, stock) if ready else None,
            'changes': len(run.steps)}


def save(c, lid, intents, today, token, source='desktop'):
    """Save exactly what was previewed, all or nothing."""
    c.execute('BEGIN IMMEDIATE')
    try:
        mark = books_mark(c)
        rows, run = run_draft(c, lid, intents, today, source)
        stock = stock_summary(c, lid, run.touched)
        if not run.steps or any(r['status'] not in ('ok', 'info') for r in rows) or token_for(lid, mark, rows, stock) != token:
            raise store.Invalid('Books badal gayi hain ya preview purana hai. Dobara preview dekh kar save karein.')
        store.hist(c, 'saathi.save', 'saathi', token[:32], lid, f'Hisaab Saathi: {len(run.steps)} changes saved',
                   after={'rows': [r.get('title') for r in rows]}, source=source)
        c.commit()
    except BaseException:
        if c.in_transaction:
            c.rollback()
        raise
    return {'rows': rows, 'stock': stock, 'saved': len(run.steps)}


# ---------------------------------------------------------------- what is missing (no AI, plain rules)
def stage_in(text, pairs):
    """The one stage a description names ('Compaction Test' -> Compaction); None when none or several."""
    words = re.findall(r'[a-z]+', str(text or '').casefold())
    found = {W.stage_for(w, pairs) for w in words} - {None}
    joined = ' '.join(words)
    for names, pair in W.STAGE_WORDS:
        if any(' ' in n and f' {n} ' in f' {joined} ' for n in names):
            found.add(pair)
    return found.pop() if len(found) == 1 else None


STAGE_NOTE = re.compile(r'Stage:\s*([^\n]+)', re.I)


def gaps(c, lid, today=None):
    """Plain checks of one Plot: purchases not in stock, stages without labour, deliveries still due, and so on.
    Each gap has text and, when Saathi can do it, a ready draft row ('fix') the owner can preview."""
    today = today or datetime.date.today()
    state = _state(c, lid)
    pairs = stage_pairs(state)
    out = []
    # 1. stock purchases saved only as register entries
    for item in W.STOCK_ITEMS:
        found = candidates(c, lid, item)
        if not found:
            continue
        got = [e for e in found if not e['pending']]
        due = [e for e in found if e['pending']]
        text = f'{item}: {len(found)} kharidari stock mein nahi'
        parts = []
        if got:
            parts.append(f"{qty(sum((e['stock'][0] for e in got), Decimal(0)), got[0]['stock'][1])} aaya hua")
        if due:
            parts.append(f"{qty(sum((e['stock'][0] for e in due), Decimal(0)), due[0]['stock'][1])} booking (pending)")
        out.append({'kind': 'stock', 'text': f"{text} ({', '.join(parts)}).",
                    'fix': [{'type': 'import', 'item': item, 'expense_id': e['id'],
                             'words': f"{e['description']} ({day(e['date'])})"} for e in found]})
    # 2. deliveries still due on bookings
    for o in state['orders']:
        if Decimal(o['pending']) > 0:
            out.append({'kind': 'due', 'text': f"{o['item']}: {qty(Decimal(o['pending']), o['unit'])} abhi aana hai "
                                               f"(booking {day(o['date'])}). Aa gaya ho to bata dein."})
    # 3. stages with cost but no labour, and completed milestones with nothing recorded
    report = {(r['stage'], r['substage']): r for r in state['report']}
    milestones = kb_schedule.get(c, lid).get('milestones', [])
    done_words = {m['title'].strip().casefold(): m for m in milestones if m.get('status') == 'Completed'}
    named = {}
    for title, m in done_words.items():
        pair = W.stage_for(title, pairs)
        if pair:
            named[pair] = m
    for pair in set(report) | set(named):
        r = report.get(pair)
        if r and r['breakdown']['Labour']:
            continue
        what = 'Labour (mistri/mazdoor) ka kharcha darj nahi.'
        if pair in named and not r:
            what = 'Milestone mukammal hai magar koi material ya labour is stage par darj nahi.'
        out.append({'kind': 'labour', 'text': f'{pair[1]}: {what}', 'ask': f'{pair[1]} par labour ko kitne diye?'})
    # 4. entries whose note or own name says the stage ('Compaction Test'), not yet in that stage's cost
    linked = _linked_ids(c, lid)
    acquisitions = store.acquisition_ids(c)
    rows, loose = [], []
    for r in c.execute("SELECT id,date,description,amount,qty,unit,category,subcategory FROM expenses WHERE ledger_id=? AND direction='expense' AND amount>0", (lid,)):
        if r['id'] in linked or r['id'] in acquisitions:
            continue
        note = store.get_meta(c, store.NOTE_PREFIX + r['id']) or ''
        m = STAGE_NOTE.search(note)
        cat = (r['category'] or '').casefold()
        item = item_of(f"{r['description']} {r['subcategory'] or ''}")
        pair = None
        if m:
            first = m.group(1).split('+')[0].strip()
            stage_name, _, sub = first.partition(' - ')
            pair = next((p for p in pairs if p[0].casefold() == stage_name.strip().casefold()
                         and p[1].casefold() == sub.strip().casefold()), None) or W.stage_for(sub.strip(), pairs)
        if not pair:
            pair = stage_in(r['description'], pairs)
        if not pair:
            if cat in ('labour', 'salary'):
                loose.append(r)
            continue
        if item and cat == 'material':
            continue   # stock items go through "stock" above
        if cat in ('labour', 'salary'):
            kind = 'labour'
        elif cat == 'transport':
            kind = 'transport'
        else:
            kind = 'service'
        rows.append({'kind': kind, 'expense_id': r['id'], 'stage': pair[0], 'substage': pair[1],
                     'date': r['date'], 'description': r['description'], 'amount': r['amount']})
    if rows:
        out.append({'kind': 'link', 'text': f'{len(rows)} {"entry" if len(rows) == 1 else "entries"} ke note ya naam mein stage likhi hai magar stage ke kharche '
                                            'mein shamil nahi (paani, loader, test wagaira).',
                    'fix': [{'type': 'link', 'rows': [{k: r[k] for k in ('kind', 'expense_id', 'stage', 'substage')}
                                                      for r in rows[:20]],
                             'words': f'{min(len(rows), 20)} entries stage se jorna'}]})
    # 5. a stage line whose item does not match its entry ('Binding Wire' saved as Steel)
    for w in state['work']:
        if w.get('kind') == 'direct' and w.get('expense_id'):
            desc = state['linked_descriptions'].get(w['expense_id'], '')
            item = item_of(desc)
            if item and item != w.get('item'):
                out.append({'kind': 'check', 'fix': [{'type': 'rename', 'target': 'work:' + w['id'], 'item': w['item'],
                                                      'new_item': item, 'words': desc}],
                            'text': f"{w['substage']}: ‘{desc}’ stock mein {w['item']} ke naam se darj "
                                                     f"hai, shayad {item} hona chahiye."})
    # 5b. labour paid but on no stage
    for r in loose:
        out.append({'kind': 'labour', 'fix': [{'type': 'move', 'target': 'expense:' + r['id'], 'to_substage': '',
                                               'words': r['description']}],
                    'text': f"‘{r['description']}’ ({rs(r['amount'])}, {day(r['date'])}) mazdoori hai magar kisi stage par "
                            'nahi. Site ka aam kharcha ho to rehne dein.'})
    # 5c. a payment that looks like a contract instalment, with no contractor agreement
    agreed = {eid for x in project_file.commitments(c, lid)['items'] for eid in x['payments']}
    for r in c.execute("SELECT id,date,description,amount FROM expenses WHERE ledger_id=? AND direction='expense' AND amount>0", (lid,)):
        if r['id'] in agreed or r['id'] in acquisitions or not PAYMENT_WORDS.search(r['description']):
            continue
        name = next((w.title() for w in re.findall(r'[a-z]+', r['description'].casefold())
                     if len(w) >= 3 and w not in W.NOT_A_NAME and not W.stage_for(w, pairs) and not W.norm_item(w)
                     and not PAYMENT_WORDS.fullmatch(w) and w not in W.LABOUR_WORDS), None)
        where = stage_in(r['description'], pairs)
        out.append({'kind': 'contract', 'text': f"‘{r['description']}’ ({rs(r['amount'])}) kisi theke ki qist lagti hai. "
                                                'Theka kul kitne ka hai? Bata dein to baaki raqam bhi dikhegi.',
                    'ask': f"{name or 'Thekedar'} ka theka{' ' + where[1] if where else ''} kul"})
    # 6. zero-amount entries and milestones without a year
    zero = c.execute("SELECT COUNT(*) FROM expenses WHERE ledger_id=? AND amount=0 AND direction='expense'", (lid,)).fetchone()[0]
    if zero:
        out.append({'kind': 'check', 'text': f'{zero} entry Rs 0 ki hai. Raqam bhoolni to nahi?'})
    for m in milestones:
        target = str(m.get('target') or '')
        if target.startswith('--'):
            out.append({'kind': 'check', 'text': f"Milestone ‘{m['title']}’ ki target tareekh mein saal nahi."})
    return out


# ---------------------------------------------------------------- conversations
class Sessions:
    """One draft conversation per open Saathi window. In memory only: closing the app forgets unsaved drafts."""

    def __init__(self, ttl=6 * 3600):
        self.lock = threading.Lock()
        self.items = {}
        self.ttl = ttl

    def get(self, sid, lid):
        now = time.time()
        with self.lock:
            for k in [k for k, v in self.items.items() if now - v['at'] > self.ttl]:
                del self.items[k]
            s = self.items.get(sid)
            if not s or s['lid'] != lid:
                if not re.fullmatch(r'[a-f0-9]{32}', str(sid or '')):
                    raise store.Invalid('Invalid conversation.')
                s = self.items[sid] = {'lid': lid, 'messages': [], 'intents': [], 'at': now, 'lock': threading.Lock()}
            s['at'] = now
            return s

    def drop(self, sid):
        with self.lock:
            self.items.pop(sid, None)


def apply_answer(intent, field, value):
    """A button or a typed answer to the row's question."""
    value = '' if value is None else str(value).strip()
    if field == 'item':
        intent['item'] = W.norm_item(value) or value[:60]
    elif field == 'unit':
        if value.endswith('!'):
            intent['unit'], intent['unit_ok'] = value[:-1], True
        else:
            intent['unit'] = W.norm_unit(value) or value[:20]
            intent['unit_ok'] = True
    elif field in ('quantity', 'left_after', 'old_quantity'):
        n = W.dec(value)
        if n is None or n <= 0:
            raise store.Invalid('Number likhein.')
        intent[field] = n
        if field == 'quantity':
            intent['left_after'] = None
    elif field == 'amount':
        n = W.dec(value)
        if n is None or n <= 0:
            raise store.Invalid('Raqam likhein.')
        intent['amount'] = int(n.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    elif field in ('substage', 'to_substage'):
        key = 'stage' if field == 'substage' else 'to_stage'
        stage, _, sub = value.partition('|')
        if sub:
            intent[key], intent[field] = stage, sub
        else:
            pair = W.stage_for(value)
            intent[key], intent[field] = pair if pair else (None, value[:60])
    elif field == 'target':
        if not REF.fullmatch(value):
            raise store.Invalid('Ye jawab samajh nahi aaya. Dobara chunein.')
        intent['target'] = value
    elif field == 'new_item':
        intent['new_item'] = W.norm_item(value) or value[:60]
    elif field in ('who', 'phase'):
        if not value:
            raise store.Invalid('Naam likhein.')
        intent[field] = value[:120]
    elif field == 'date':
        datetime.date.fromisoformat(value)
        intent['date'] = value
    elif field == 'source':
        if value == 'new':
            intent['type'] = 'purchase'
            intent.pop('source', None)
        elif value in ('later', 'opening') or re.fullmatch(r'(?:expense:[a-f0-9]{32}|mix:[a-f0-9]{32}(?:,[a-f0-9]{32}){0,2})', value):
            intent['source'] = value
        else:
            raise store.Invalid('Ye jawab samajh nahi aaya. Dobara chunein.')
    elif field in ('mode', 'spec'):
        intent[field] = value[:120]
    elif field == 'duplicate_ok':
        intent['duplicate_ok'] = True
    elif field == 'remove':
        intent['removed'] = True
    else:
        raise store.Invalid('Unknown answer.')


def answer_text(field, value):
    """The answer as a line in the conversation, so the AI keeps it."""
    return f'({field}: {value})'


def public_intent(intent):
    return {k: (format(v.normalize(), 'f') if isinstance(v, Decimal) else v) for k, v in intent.items()}


# ---------------------------------------------------------------- the conversation, as the screens use it
REVIEW_WORDS = re.compile(r'\b(?:check|chek|chk|review|jaanch|janch|jaanchen|parakh|parkho|dekho|dekhlo|dekhain|galtiyan|ghaltiyan|ghalti|galti)\b', re.I)
REVIEW_WHAT = re.compile(r'\b(?:entr\w*|hisab|hisaab|kharch\w*|sab|sabhi|data|kitab\w*|register)\b', re.I)
QUESTION_WORDS = re.compile(r'\b(?:kitna|kitni|kitne|kya|kaun|kaunsa|kahan|kab|how|what|which|bataen|batao|btao|dikhao)\b|\?', re.I)


class Saathi:
    """Glue for app.py: sessions + understanding + preview + save. connection() opens a books connection."""

    def __init__(self, connection, cloud=None, server=lambda: None, today=lambda: datetime.date.today(), ai_call=None):
        self.connection, self.cloud, self.server, self.today = connection, cloud, server, today
        self.sessions = Sessions()
        self.ai_call = ai_call     # tests: a fake AI

    def _view(self, s, extra=None):
        today = self.today()
        with self.connection() as c:
            res = preview(c, s['lid'], s['intents'], today) if any(not i.get('removed') for i in s['intents']) else \
                {'rows': [], 'stock': [], 'ready': False, 'token': None, 'changes': 0}
        return {'messages': s['messages'][-40:], **res, **(extra or {})}

    def _stages(self, lid):
        with self.connection() as c:
            return stage_pairs(_state(c, lid))

    def state(self, lid, sid):
        s = self.sessions.get(sid, lid)
        with s['lock']:
            return self._view(s)

    def say(self, lid, sid, text):
        import saathi_ai
        text = ' '.join(str(text or '').split())
        if not text:
            raise store.Invalid('Kuch likhein.')
        if len(text) > 2000:
            raise store.Invalid('Message bohat lamba hai (2000 harf tak).')
        s = self.sessions.get(sid, lid)
        with s['lock']:
            today = self.today()
            stages = self._stages(lid)
            s['messages'].append({'role': 'owner', 'text': text, 'at': datetime.datetime.now().isoformat(timespec='seconds')})
            if REVIEW_WORDS.search(text) and REVIEW_WHAT.search(text) and not W.parse(text, today, stages):
                return self._review(s, lid, today)
            warnings, reply, via, new = [], '', None, []
            owner_texts = [m['text'] for m in s['messages'] if m['role'] == 'owner' and not m.get('answer')]   # typed, not a button
            try:
                result, via = saathi_ai.understand(self.cloud, self.server(), s['messages'], s['intents'], stages, today,
                                                   caller=self.ai_call)
            except saathi_ai.AIError as e:
                result = None
                warnings.append(f'AI se jawab nahi mila ({e}). App ke apne qaidon se samjha.')
            if result is not None:
                new, changes, removes, reply, more = saathi_ai.check(result, owner_texts, today, len(s['intents']), stages)
                warnings += more
                for ch in changes:
                    try:
                        apply_answer(s['intents'][ch['row']], ch['field'], ch['value'])
                    except (store.Invalid, ValueError):
                        warnings.append(f"Row {ch['row'] + 1} ki tabdeeli samajh nahi aayi.")
                for r in removes:
                    s['intents'][r]['removed'] = True
            else:
                last = next((i.get('item') for i in reversed(s['intents']) if i.get('item')), None)
                new = W.parse(text, today, stages, last_item=last)
                via = via or 'app ke qaide'
            room = MAX_INTENTS - len(s['intents'])
            if len(new) > room:
                warnings.append(f'Ek dafa mein {MAX_INTENTS} lines tak. Pehle ye save kar dein.')
                new = new[:max(room, 0)]
            s['intents'].extend(new)
            view = self._view(s)
            if not reply:
                if new:
                    reply = f'{len(new)} baat samajh aayi. Neeche check karein.'
                elif QUESTION_WORDS.search(text):
                    reply = 'Abhi ka stock aur kami ki list dekhein. Kharche ke sawal ke liye “Ask KharchaBook” behtar hai.'
                else:
                    reply = 'Is mein koi aamad, istemal ya payment samajh nahi aayi. Misaal: “376 bori raft pe lagi”.'
            asks = [r for r in view['rows'] if r['status'] == 'ask']
            if asks and new:
                reply += f' {len(asks)} sawal ka jawab chahiye.'
            s['messages'].append({'role': 'saathi', 'text': reply, 'via': via, 'warnings': warnings,
                                  'at': datetime.datetime.now().isoformat(timespec='seconds')})
            view['messages'] = s['messages'][-40:]
            return view

    def _review(self, s, lid, today):
        """'Meri entries check karo': the plain checks of this Plot, as a reply and in the list with ready fixes."""
        with self.connection() as c:
            found = gaps(c, lid, today)
        fixes = sum(1 for g in found if g.get('fix'))
        if found:
            reply = (f'Maine entries dekhi: {len(found)} baatein “Kya missing hai” mein hain. '
                     + (f'{fixes} ko “Theek karo” se draft mein la sakte hain; save aap ki marzi se hoga. ' if fixes else '')
                     + 'Jahan sawal hai wahan “Batata hoon” dabayein.')
        else:
            reply = 'Maine entries dekhi: koi kami ya galti nazar nahi aayi.'
        s['messages'].append({'role': 'saathi', 'text': reply, 'via': 'app ke qaide',
                              'at': datetime.datetime.now().isoformat(timespec='seconds')})
        return self._view(s, {'review': True})

    def answer(self, lid, sid, row, field, value, label=''):
        s = self.sessions.get(sid, lid)
        with s['lock']:
            if not isinstance(row, int) or not 0 <= row < len(s['intents']):
                raise store.Invalid('Ye line ab maujood nahi.')
            apply_answer(s['intents'][row], field, value)
            s['messages'].append({'role': 'owner', 'text': str(label or value)[:120], 'answer': True,
                                  'at': datetime.datetime.now().isoformat(timespec='seconds')})
            return self._view(s)

    def add(self, lid, sid, rows):
        """Ready draft rows from the gaps list (bring purchases into stock, link entries to their stage)."""
        s = self.sessions.get(sid, lid)
        with s['lock']:
            if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_INTENTS - len(s['intents']):
                raise store.Invalid('Itni lines ek saath nahi.')
            for r in rows:
                if not isinstance(r, dict) or r.get('type') not in ('import', 'link', 'rename', 'move'):
                    raise store.Invalid('Invalid line.')
                if r['type'] in ('rename', 'move'):
                    target = str(r.get('target') or '')
                    if not REF.fullmatch(target):
                        raise store.Invalid('Invalid line.')
                    clean = {'type': r['type'], 'target': target, 'words': str(r.get('words') or '')[:200],
                             'item': W.norm_item(r.get('item')), 'date': None, 'quantity': None, 'unit': None}
                    if r['type'] == 'rename':
                        clean['new_item'] = W.norm_item(r.get('new_item')) or str(r.get('new_item') or '')[:60]
                    else:
                        wanted = str(r.get('to_substage') or '')
                        pair = W.stage_for(wanted, self._stages(lid)) if wanted else (None, None)
                        if not pair:
                            raise store.Invalid('Invalid line.')
                        clean['to_stage'], clean['to_substage'] = pair   # none yet: the row asks which stage
                    s['intents'].append(clean)
                    continue
                if r['type'] == 'import':
                    item = W.norm_item(r.get('item'))
                    if not item or not re.fullmatch(r'[A-Za-z0-9-]{1,40}', str(r.get('expense_id') or '')):
                        raise store.Invalid('Invalid line.')
                    s['intents'].append({'type': 'import', 'item': item, 'expense_id': r['expense_id'],
                                         'words': str(r.get('words') or '')[:200]})
                else:
                    links = r.get('rows')
                    if not isinstance(links, list) or not 1 <= len(links) <= 20:
                        raise store.Invalid('Invalid line.')
                    clean = [{k: str(x.get(k) or '')[:120] for k in ('kind', 'expense_id', 'stage', 'substage')} for x in links
                             if isinstance(x, dict) and x.get('kind') in cs.BATCH_KINDS]
                    s['intents'].append({'type': 'link', 'rows': clean, 'words': str(r.get('words') or '')[:200]})
            return self._view(s)

    def remove(self, lid, sid, row):
        s = self.sessions.get(sid, lid)
        with s['lock']:
            if not isinstance(row, int) or not 0 <= row < len(s['intents']):
                raise store.Invalid('Ye line ab maujood nahi.')
            s['intents'][row]['removed'] = True
            return self._view(s)

    def save(self, lid, sid, token, source='desktop'):
        s = self.sessions.get(sid, lid)
        with s['lock']:
            today = self.today()
            with self.connection() as c:
                out = save(c, lid, s['intents'], today, str(token or ''), source)
            s['intents'] = []
            done = [r['title'] for r in out['rows'] if r['status'] == 'ok']
            s['messages'].append({'role': 'saathi', 'text': 'Save ho gaya: ' + '; '.join(done)[:600] + '.',
                                  'saved': out['saved'], 'at': datetime.datetime.now().isoformat(timespec='seconds')})
            return self._view(s, {'saved': out['saved'], 'stock_after': out['stock']})

    def clear(self, lid, sid):
        s = self.sessions.get(sid, lid)
        with s['lock']:
            s['intents'] = []
            s['messages'] = []
            return self._view(s)

    def gaps(self, lid):
        with self.connection() as c:
            return {'gaps': gaps(c, lid, self.today()), 'stock': stock_summary(c, lid, set(W.STOCK_ITEMS))}
