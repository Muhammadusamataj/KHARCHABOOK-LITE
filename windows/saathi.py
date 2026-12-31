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
import difflib
from decimal import Decimal, ROUND_HALF_UP

import construction_stock as cs
import kb_schedule
import project_file
import store
import saathi_answers as SA
import saathi_bill
import saathi_undo
import saathi_words as W
from saathi_words import t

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
    label = t({'bag': 'bori', 'brick': 'eenten'}.get(unit, unit),
              unit if value == 1 else {'bag': 'bags', 'brick': 'bricks'}.get(unit, unit))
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


def known_names(c, lid):
    """People the books already know on this Plot: contractors, and who was paid for labour."""
    names = {x['vendor'].strip() for x in project_file.commitments(c, lid)['items'] if x['vendor'].strip()}
    for (desc,) in c.execute("SELECT description FROM expenses WHERE ledger_id=? AND category='Labour' AND description LIKE '% — %'",
                             (lid,)):
        names.add(desc.split(' — ')[0].strip())
    return sorted(n for n in names if 2 < len(n) <= 60)


def same_person(c, lid, who):
    """(spelling in the books, True when it differs from what was written). 'babar' -> ('Baber', True)."""
    who = (who or '').strip()
    if not who:
        return who, False
    names = known_names(c, lid)
    for n in names:
        if n.casefold() == who.casefold():
            return n, n != who and n.casefold() != who.casefold()
    close = [n for n in names if n[:1].casefold() == who[:1].casefold()
             and difflib.SequenceMatcher(None, n.casefold(), who.casefold()).ratio() >= 0.8]
    return (close[0], True) if len(close) == 1 else (who, False)


def _respelled(written, who, respelled):
    return [t(f'‘{written}’ ko ‘{who}’ samjha (kitaabon mein yahi naam hai).',
              f'Read ‘{written}’ as ‘{who}’ (the name already in your books).')] if respelled else []


def last_rate(c, lid, item, unit):
    """The newest register price of this item in this unit: this Plot first, then any other book.

    {'rate': Decimal, 'date', 'description', 'supplier'} or None. Only entries whose own quantity and amount
    give the price per unit; nothing is guessed from a different unit."""
    unit = W.norm_unit(unit)
    for where, args in (('ledger_id=?', (lid,)), ('ledger_id<>?', (lid,))):
        for r in c.execute(f"""SELECT id,date,description,amount,qty,unit,rate,subcategory FROM expenses
                               WHERE {where} AND direction='expense' AND amount>0 ORDER BY date DESC,rowid DESC""", args):
            e = dict(r)
            if item_of(f"{e['description']} {e['subcategory'] or ''}") != item:
                continue
            got = expense_quantity(e)
            if not got or got[1] != unit or not got[0]:
                continue
            rate = (Decimal(e['amount']) / got[0]).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP).normalize()
            supplier = (store.get_meta(c, store.SUPPLIER_PREFIX + e['id']) or {}).get('name') or ''
            return {'rate': rate, 'date': e['date'], 'description': e['description'], 'supplier': supplier}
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
        self.bill_entries = []   # register entries drafted from a bill photo (the photo is attached to them after saving)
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
            return t(f'{where} stock mein shamil: {qty(q, unit)} aaya.', f'{where} added to stock: {qty(q, unit)} arrived.')
        if got:
            return t(f'{where} stock mein shamil: {qty(got, unit)} aaya, {qty(q - got, unit)} abhi aana hai.',
                     f'{where} added to stock: {qty(got, unit)} arrived, {qty(q - got, unit)} still to come.')
        return t(f'{where} stock mein booking: {qty(q, unit)}, abhi nahi aaya.',
                 f'{where} booked in stock: {qty(q, unit)}, not arrived yet.')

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
        raise Ask('unit', t('Steel kg mein tha ya ton mein?', 'Was the steel in kg or tons?'), [('ton', 'ton'), ('kg', 'kg')])
    if not unit:
        raise Ask('unit', t(f'{item} kis unit mein? (bori, dumper, truck...)', f'What unit is the {item} in? (bags, dumpers, trucks...)'), kind='text')
    return unit


def _date(intent, today):
    d = intent.get('date')
    try:
        d = datetime.date.fromisoformat(d) if d else today
    except ValueError:
        d = today
    if d > today:
        raise Ask('date', t(f'{day(d.isoformat())} abhi aaya nahi. Sahi tareekh batayein.',
                             f'{day(d.isoformat())} has not come yet. Please give the right date.'), kind='date')
    return d.isoformat()


def _steel_check(intent, unit, quantity):
    if intent['item'] == 'Steel' and unit == 'kg' and quantity < STEEL_KG_CHECK and not intent.get('unit_ok'):
        n = format(quantity.normalize(), 'f')
        raise Ask('unit', t(f'{n} kg steel bohat kam lagta hai. {n} ton tha ya {n} kg?',
                            f'{n} kg of steel looks very low. Was it {n} tons or {n} kg?'),
                  [(f'{n} ton', 'ton'), (t(f'{n} kg (theek hai)', f'{n} kg (correct)'), 'kg!')])


def row_receive(run, intent, state):
    item = intent.get('item') or None
    if not item:
        raise _ask_item(t('Kaunsa maal aaya?', 'What material arrived?'))
    q = _d(intent.get('quantity'))
    if not q or q <= 0:
        raise Ask('quantity', t(f'Kitna {item} aaya?', f'How much {item} arrived?'), kind='number')
    unit = _unit(intent)
    _steel_check(intent, unit, q)
    date = _date(intent, run.today)
    sq, sunit = _stock_qty(item, q, unit)
    title = t(f'{item} {qty(sq, sunit)} aaya ({day(date)})', f'{item} {qty(sq, sunit)} arrived ({day(date)})')
    lines, notes = [], []
    source = intent.get('source')
    if source == 'later':
        run._op({'kind': 'opening', 'item': item, 'unit': unit, 'quantity': str(q), 'date': date,
                 'note': 'Hisaab Saathi: owner said this arrived; payment entry to be linked later'})
        lines.append(t(f'Stock mein {qty(sq, sunit)} {item}. Kharidari (payment) ki entry baad mein jor dein.',
                       f'{qty(sq, sunit)} {item} into stock. Link the purchase (payment) entry later.'))
        return title, lines, notes
    if source and source.startswith('mix:'):
        ids = source[4:].split(',')
        found = {x['id']: x for x in candidates(run.c, run.lid, item)}
        if not all(i in found and found[i]['stock'][1] == sunit for i in ids):
            raise Ask('source', t('Chuni hui kharidari ab nahi mili. Dobara chunein.', 'The chosen purchase is no longer there. Choose again.'), _source_options(run, item, date))
        left = sq
        for o in sorted((o for o in state['orders'] if o['item'] == item and o['unit'] == sunit
                         and Decimal(o['pending']) > 0 and o['date'] <= date), key=lambda o: o['date']):
            take = min(left, Decimal(o['pending']))
            if take > 0:
                run.receive_order(o, take, date)
                lines.append(t(f"Booking ({day(o['date'])}) se {qty(take, sunit)} aaya.",
                               f"{qty(take, sunit)} arrived from the booking of {day(o['date'])}."))
                left -= take
        for i in ids:
            e = found[i]
            take = min(left, e['stock'][0])
            if take <= 0:
                break
            lines.append(run.import_purchase(e, item, received=Decimal(0)))
            order = next(o for o in _state(run.c, run.lid)['orders'] if o.get('expense_id') == e['id'])
            run.receive_order(order, take, date)
            lines.append(t(f'Is mein se {qty(take, sunit)} {day(date)} ko aaya.', f'{qty(take, sunit)} of it arrived on {day(date)}.'))
            left -= take
        if left > 0:
            notes.append(t(f'Baqi {qty(left, sunit)} ka source nahi mila.', f'No purchase found for the other {qty(left, sunit)}.'))
        return title, lines, notes
    if source and source.startswith('expense:'):
        e = next((x for x in candidates(run.c, run.lid, item) if x['id'] == source[8:]), None)
        if not e:
            raise Ask('source', t('Chuni hui kharidari ab nahi mili. Dobara chunein.', 'The chosen purchase is no longer there. Choose again.'), _source_options(run, item, date))
        got = min(sq, e['stock'][0]) if e['stock'][1] == sunit else None
        if got is None:
            raise Ask('source', t('Is kharidari ki unit alag hai. Koi aur chunein.', 'This purchase is in a different unit. Choose another.'),
                      _source_options(run, item, date))
        lines.append(run.import_purchase(e, item, received=Decimal(0)))
        state = _state(run.c, run.lid)
        order = next(o for o in state['orders'] if o.get('expense_id') == e['id'])
        run.receive_order(order, got, date)
        lines.append(t(f'Is booking se {qty(got, sunit)} aaj ki tareekh par aaya.', f'{qty(got, sunit)} arrived from this booking on this date.'))
        if got < sq:
            notes.append(t(f'Baqi {qty(sq - got, sunit)} ka source nahi mila.', f'No purchase found for the other {qty(sq - got, sunit)}.'))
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
                lines.append(t(f"Booking ({day(o['date'])}, {o.get('voucher') or 'bina voucher'}) se {qty(take, sunit)} aaya.",
                               f"{qty(take, sunit)} arrived from the booking of {day(o['date'])} ({o.get('voucher') or 'no voucher'})."))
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
            lines.append(t(f'Woh {qty(sq, sunit)} {day(date)} ko aaya.', f'Those {qty(sq, sunit)} arrived on {day(date)}.'))
        else:
            lines.append(run.import_purchase(e, item))
        if len(exact) > 1:
            notes.append(t('Isi miqdar ki aur kharidari bhi hai; sab se purani chuni.',
                           'There is another purchase of the same quantity; the oldest was chosen.'))
        return title, lines, notes
    # 3. purchases marked pending / balance that add up to it ("7 ton balance + 5 ton new order = 12 ton")
    waiting_buys = [e for e in found if e['pending'] and e['stock'][1] == sunit]
    if waiting_buys and sum((e['stock'][0] for e in waiting_buys), Decimal(0)) + waiting >= sq:
        left = sq
        for o in sorted(pending, key=lambda o: o['date']):
            take = min(left, Decimal(o['pending']))
            if take > 0:
                run.receive_order(o, take, date)
                lines.append(t(f"Booking ({day(o['date'])}) se {qty(take, sunit)} aaya.",
                               f"{qty(take, sunit)} arrived from the booking of {day(o['date'])}."))
                left -= take
        for e in waiting_buys:
            if left <= 0:
                break
            lines.append(run.import_purchase(e, item, received=Decimal(0)))
            order = next(o for o in _state(run.c, run.lid)['orders'] if o.get('expense_id') == e['id'])
            take = min(left, e['stock'][0])
            run.receive_order(order, take, date)
            lines.append(t(f'Is mein se {qty(take, sunit)} {day(date)} ko aaya.', f'{qty(take, sunit)} of it arrived on {day(date)}.'))
            left -= take
        return title, lines, notes
    # 4. already recorded straight to a stage with the same quantity
    direct = [w for w in state['work'] if w.get('kind') == 'direct' and w.get('item') == item and w.get('unit') == sunit
              and w.get('quantity') not in (None, '') and Decimal(str(w['quantity'])) == sq]
    if direct:
        w = direct[0]
        notes.append(t(f"Ye {qty(sq, sunit)} pehle se {day(w['date'])} ko seedha {w['substage']} par darj hai "
                       f"(stock mein nahi aata). Kuch naya save nahi hoga.",
                       f"These {qty(sq, sunit)} are already recorded straight on {w['substage']} on {day(w['date'])} "
                       f"(they do not go through stock). Nothing new will be saved."))
        return title, lines, notes
    text = t(f'{qty(sq, sunit)} {item} kis kharidari ka hai? Booking mein sirf {qty(waiting, sunit)} baqi hai.' if waiting
             else f'{qty(sq, sunit)} {item} kis kharidari ka hai?' if found
             else f'{qty(sq, sunit)} {item} kis kharidari ka hai? Iski payment ki entry nahi mili.',
             f'Which purchase are these {qty(sq, sunit)} {item} from? Only {qty(waiting, sunit)} is left on the booking.' if waiting
             else f'Which purchase are these {qty(sq, sunit)} {item} from?' if found
             else f'Which purchase are these {qty(sq, sunit)} {item} from? No payment entry for it was found.')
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
            parts += [f"{qty(e['stock'][0], sunit)} {t('kharidari', 'purchase')} {day(e['date'])}" for e in combo]
            if len(parts) > 1:
                opts.append((' + '.join(parts) + f' = {qty(sq, sunit)}', 'mix:' + ','.join(e['id'] for e in combo)))
    opts += [(f"{day(e['date'])} · {e['description']} · {rs(e['amount'])}", 'expense:' + e['id']) for e in found][:6]
    opts.append((t('Nayi kharidari hai (raqam bataunga)', 'A new purchase (I will give the amount)'), 'new'))
    opts.append((t('Sirf stock mein daalo, payment baad mein', 'Only add to stock, payment later'), 'later'))
    return opts


def row_use(run, intent, state, pairs):
    item = intent.get('item') or None
    if not item:
        raise _ask_item(t('Kaunsa maal laga?', 'What material was used?'))
    unit = _unit(intent)
    pair = _stage_of(intent, pairs)
    if not pair:
        raise _ask_stage(pairs, t(f'{item} kis stage par laga?', f'Which stage was the {item} used on?'))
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
            raise Ask('quantity', t(f'Stock mein {qty(have, sunit)} hai aur aap ne {qty(left, sunit)} bacha bataya. '
                                    f'{substage} par kitna laga?',
                                    f'There are {qty(have, sunit)} in stock and you said {qty(left, sunit)} is left. '
                                    f'How much was used on {substage}?'), kind='number')
        lines.append(t(f'{qty(have, sunit)} mein se {qty(left, sunit)} bacha, to {substage} par {qty(want, sunit)} laga.',
                       f'{qty(left, sunit)} of {qty(have, sunit)} is left, so {qty(want, sunit)} was used on {substage}.'))
    if want is None or want <= 0:
        raise Ask('quantity', t(f'{substage} par kitna {item} laga?', f'How much {item} was used on {substage}?'), kind='number')
    title = t(f'{item} {qty(want, sunit)} {substage} par laga ({day(date)})', f'{item} {qty(want, sunit)} used on {substage} ({day(date)})')
    already = at_stage(state, item, sunit, stage, substage)
    if already and q is not None:
        mode = intent.get('mode')
        if mode not in ('total', 'more'):
            raise Ask('mode', t(f'{substage} par {qty(already, sunit)} {item} pehle se darj hai. '
                                f'Aap ka {qty(want, sunit)} kul hai ya is ke ilawa?',
                                f'{qty(already, sunit)} {item} is already recorded on {substage}. '
                                f'Is your {qty(want, sunit)} the total or extra?'),
                      [(t(f'Kul {qty(want, sunit)} (pehle wala shamil)', f'Total {qty(want, sunit)} (includes the earlier)'), 'total'),
                       (t(f'Is ke ilawa {qty(want, sunit)} (kul {qty(already + want, sunit)})',
                          f'{qty(want, sunit)} extra (total {qty(already + want, sunit)})'), 'more')])
        if mode == 'total':
            if want <= already:
                notes.append(t(f'{substage} par pehle se {qty(already, sunit)} darj hai. Kuch naya save nahi hoga.',
                               f'{qty(already, sunit)} is already recorded on {substage}. Nothing new will be saved.'))
                return title, lines, notes
            lines.append(t(f'Kul {qty(want, sunit)} − pehle se {qty(already, sunit)} = {qty(want - already, sunit)} stock se.',
                           f'Total {qty(want, sunit)} − already {qty(already, sunit)} = {qty(want - already, sunit)} from stock.'))
            want -= already
    have = sum(on_site(state, item, sunit).values(), Decimal(0))
    if have < want:
        if intent.get('source') == 'opening':
            run._op({'kind': 'opening', 'item': item, 'unit': sunit, 'quantity': str(want - have), 'date': date,
                     'note': 'Hisaab Saathi: owner said this stock was already on site'})
            lines.append(t(f'Pehle se mojood stock: {qty(want - have, sunit)} shamil.', f'Stock already on site: {qty(want - have, sunit)} added.'))
            state = _state(run.c, run.lid)
        else:
            raise Ask('source', t(f'Stock mein sirf {qty(have, sunit)} {item} hai, {qty(want - have, sunit)} kam hai. '
                                  'Ye kahan se aaya?',
                                  f'Only {qty(have, sunit)} {item} in stock, {qty(want - have, sunit)} short. '
                                  'Where did it come from?'),
                      [(t('Pehle se site par tha (purana stock)', 'Already on site (old stock)'), 'opening')])
    specs = {s: v for s, v in on_site(state, item, sunit).items() if v > 0}
    spec = intent.get('spec')
    if spec is None:
        if len(specs) > 1:
            raise Ask('spec', t(f'{item} ki kaunsi qisam?', f'Which kind of {item}?'), [(s or t('Aam', 'Plain'), s) for s in specs])
        spec = next(iter(specs), '')
    run.issue(item, want, sunit, spec, stage, substage, date)
    after = sum(on_site(_state(run.c, run.lid), item, sunit).values(), Decimal(0))
    lines.append(t(f'{substage} par {qty(want, sunit)} istemal. Ab stock mein {qty(after, sunit)} bacha.',
                   f'{qty(want, sunit)} used on {substage}. {qty(after, sunit)} left in stock.'))
    return title, lines, notes


def row_count(run, intent, state):
    item = intent.get('item') or None
    if not item:
        raise _ask_item(t('Kis cheez ka bacha hua stock?', 'Stock left of what?'))
    q = _d(intent.get('quantity'))
    if q is None:
        raise Ask('quantity', t(f'Kitna {item} bacha hai?', f'How much {item} is left?'), kind='number')
    unit = _unit(intent)
    date = _date(intent, run.today)
    sq, sunit = _stock_qty(item, q, unit)
    lines, notes = list(run.bring_in(item, sunit, date)), []
    have = sum(on_site(_state(run.c, run.lid), item, sunit).values(), Decimal(0))
    run._op({'kind': 'count', 'item': item, 'unit': unit, 'quantity': str(q), 'date': date})
    title = t(f'{item} ginti: {qty(sq, sunit)} bacha ({day(date)})', f'{item} count: {qty(sq, sunit)} left ({day(date)})')
    diff = sq - have
    if diff == 0:
        lines.append(t(f'Ginti darj. App ke hisaab se bhi {qty(have, sunit)}. Farq nahi.',
                       f'Count recorded. The app also has {qty(have, sunit)}. No difference.'))
    elif diff < 0:
        lines.append(t(f'Ginti darj. App ke hisaab se {qty(have, sunit)} hona chahiye; {qty(-diff, sunit)} kam hai.',
                       f'Count recorded. The app expected {qty(have, sunit)}; {qty(-diff, sunit)} short.'))
        notes.append(t(f'{qty(-diff, sunit)} kis stage par laga? Bata dein to woh bhi darj kar doon.',
                       f'Which stage were the {qty(-diff, sunit)} used on? Tell me and I will record it too.'))
    else:
        lines.append(t(f'Ginti darj. App ke hisaab se {qty(have, sunit)} tha; {qty(diff, sunit)} zyada hai.',
                       f'Count recorded. The app had {qty(have, sunit)}; {qty(diff, sunit)} more.'))
        notes.append(t('Shayad koi aamad (delivery) darj nahi hui. Bata dein kab aur kitna aaya.',
                       'Maybe a delivery was not recorded. Tell me when and how much arrived.'))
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
    written = (intent.get('who') or 'Labour').strip()[:60] or 'Labour'
    who, respelled = same_person(run.c, run.lid, written)
    pair = _stage_of(intent, pairs)
    if not pair:
        raise _ask_stage(pairs, t(f'{who} ka kaam kis stage par tha?', f'Which stage was {who} working on?'))
    stage, substage = pair
    amount = intent.get('amount')
    if not amount or amount <= 0:
        raise Ask('amount', t(f'{substage} par {who} ko kitne paise diye?', f'How much was paid to {who} for {substage}?'), kind='number')
    date = _date(intent, run.today)
    dup = _duplicate(run.c, run.lid, amount, date, 'Labour', {who.casefold()})
    if dup and not intent.get('duplicate_ok'):
        raise Ask('duplicate_ok', t(f"Ye pehle se darj lagta hai: ‘{dup['description']}’ {rs(dup['amount'])} ({day(dup['date'])}). "
                                    'Phir bhi naya darj karun?',
                                    f"This looks recorded already: ‘{dup['description']}’ {rs(dup['amount'])} ({day(dup['date'])}). "
                                    'Record it again anyway?'),
                  [(t('Haan, ye alag payment hai', 'Yes, this is a separate payment'), 'yes')])
    eid = run._expense({'date': date, 'description': f'{who} — {substage}', 'category': 'Labour', 'amount': amount,
                        'note': f'Hisaab Saathi: {intent.get("words") or ""}'.strip()[:300]})
    run._op({'kind': 'labour', 'expense_id': eid, 'date': date, 'stage': stage, 'substage': substage, 'item': who})
    title = f'{who}: {rs(amount)} — {substage} ({day(date)})'
    return title, [t(f'Register mein nayi entry (Labour) {rs(amount)}, aur {substage} ke kharche mein shamil.',
                      f'New register entry (Labour) {rs(amount)}, added to the cost of {substage}.')], _respelled(written, who, respelled)


def row_purchase(run, intent, state, pairs):
    item = intent.get('item') or None
    if not item:
        raise _ask_item(t('Kya kharida?', 'What was bought?'))
    q = _d(intent.get('quantity'))
    if not q or q <= 0:
        raise Ask('quantity', t(f'Kitna {item} kharida?', f'How much {item} was bought?'), kind='number')
    unit = _unit(intent)
    _steel_check(intent, unit, q)
    rate = _d(intent.get('rate'))
    amount = intent.get('amount')
    worked = None
    if rate is not None:
        worked = int((q * rate).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if amount is None and worked is None:
        last = last_rate(run.c, run.lid, item, unit)
        if last:   # the Assistant remembers the last price; the owner still chooses or types the total
            total = int((q * last['rate']).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            rate_txt = f"{format(last['rate'], 'f')}/{unit}"
            raise Ask('amount', t(f"{qty(q, unit)} {item} ki kul raqam? Pichla rate {rate_txt} tha ({day(last['date'])}"
                                  + (f", {last['supplier']}" if last['supplier'] else '') + ').',
                                  f"Total amount for {qty(q, unit)} {item}? The last rate was {rate_txt} ({day(last['date'])}"
                                  + (f", {last['supplier']}" if last['supplier'] else '') + ').'),
                      [(t(f'Wahi rate: {rs(total)}', f'Same rate: {rs(total)}'), str(total))], kind='number')
        raise Ask('amount', t(f'{qty(q, unit)} {item} ki kul raqam kitni thi?', f'What was the total amount for {qty(q, unit)} {item}?'), kind='number')
    if amount is not None and worked is not None and amount != worked and intent.get('amount_conflict') != (amount, worked):
        # Ask once for this pair of figures: answering with either total must end the question,
        # otherwise choosing the written amount asks again forever (it does not change either figure).
        intent['amount_conflict'] = (amount, worked)
        raise Ask('amount', t(f'{qty(q, unit)} × {rate.normalize()} = {rs(worked)}, magar aap ne {rs(amount)} likha. '
                              'Sahi kul raqam?',
                              f'{qty(q, unit)} × {rate.normalize()} = {rs(worked)}, but you wrote {rs(amount)}. '
                              'Which total is right?'), [(rs(worked), str(worked)), (rs(amount), str(amount))])
    amount = amount if amount is not None else worked
    date = _date(intent, run.today)
    dup = _duplicate(run.c, run.lid, amount, date, None, {item.casefold()})
    if dup and not intent.get('duplicate_ok'):
        raise Ask('duplicate_ok', t(f"Ye kharidari pehle se darj lagti hai: ‘{dup['description']}’ {rs(dup['amount'])} "
                                    f"({day(dup['date'])}). Phir bhi naya darj karun?",
                                    f"This purchase looks recorded already: ‘{dup['description']}’ {rs(dup['amount'])} "
                                    f"({day(dup['date'])}). Record it again anyway?"),
                  [(t('Haan, ye alag kharidari hai', 'Yes, this is a separate purchase'), 'yes')])
    label = f'{item} {format(q.normalize(), "f")} {unit}' + (f' @{format(rate.normalize(), "f")}' if rate else '')
    notes = []
    if rate is not None:   # a price far from the last one is worth a second look before saving
        last = last_rate(run.c, run.lid, item, unit)
        if last and last['rate'] and abs(rate - last['rate']) / last['rate'] > Decimal('0.25'):
            notes.append(t(f"Dhyan dein: pichla rate {format(last['rate'], 'f')}/{unit} tha ({day(last['date'])}), "
                           f"ab {format(rate.normalize(), 'f')}.",
                           f"Check: the last rate was {format(last['rate'], 'f')}/{unit} ({day(last['date'])}), "
                           f"now {format(rate.normalize(), 'f')}."))
    entry = {'date': date, 'description': label, 'category': 'Material', 'subcategory': item, 'qty': str(q),
             'unit': unit, 'amount': amount, 'note': f'Hisaab Saathi: {intent.get("words") or ""}'.strip()[:300]}
    if rate is not None:
        entry['rate'] = str(rate)
    if intent.get('supplier'):
        entry['supplier'] = {'name': str(intent['supplier'])[:120]}
    if intent.get('voucher'):
        entry['voucher'] = str(intent['voucher'])[:40]
    eid = run._expense(entry)
    if intent.get('bill'):
        run.bill_entries.append(eid)
    received = Decimal(0) if intent.get('pending') else q
    run._op({'kind': 'order', 'date': date, 'expense_id': eid, 'item': item, 'unit': unit, 'quantity': str(q),
             'received': str(received)})
    sq, sunit = _stock_qty(item, q, unit)
    title = t('Kharidari', 'Purchase') + f': {item} {qty(sq, sunit)} — {rs(amount)} ({day(date)})'
    lines = [t(f'Register mein nayi entry (Material › {item}) {rs(amount)}.', f'New register entry (Material › {item}) {rs(amount)}.'),
             t(f'Stock mein {qty(sq, sunit)}' + (' booking, abhi nahi aaya.' if intent.get('pending') else ' aaya.'),
               f'{qty(sq, sunit)} into stock' + (' as a booking, not arrived yet.' if intent.get('pending') else ', arrived.'))]
    return title, lines, notes


def row_import(run, intent, state):
    """A saved purchase the owner asked to bring into stock (from the gaps list)."""
    eid = intent.get('expense_id')
    item = intent.get('item')
    e = next((x for x in candidates(run.c, run.lid, item) if x['id'] == eid), None) if item else None
    if not e:
        raise Ask('remove', t('Ye kharidari ab stock mein aa chuki hai ya mil nahi rahi. Ye line hata dein.',
                               'This purchase is already in stock or cannot be found. Remove this line.'), [])
    title = t('Stock mein shamil', 'Into stock') + f": {e['description']} ({day(e['date'])})"
    return title, [run.import_purchase(e, item)], []


def row_link(run, intent, state):
    """Saved entries whose note already names a stage ('Stage: Foundation - Raft'): add them to that stage's cost."""
    rows = intent.get('rows') or []
    labour = [r for r in rows if r['kind'] in cs.BATCH_KINDS]
    title = t(f"{len(rows)} entries ko unki stage se jorna", f"Link {len(rows)} entry to its stage" if len(rows) == 1 else f"Link {len(rows)} entries to their stage")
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
    where = f" — {line['substage']}" if line['substage'] else t(' — kisi stage par nahi', ' — on no stage')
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
        raise Ask('new_item', t('Sahi item kya hai?', 'What is the right item?'), [(n, n) for n in W.STOCK_ITEMS], kind='text')
    lines = [l for l in saved_lines(run.c, run.lid, state) if l['source'] in ('work', 'issue')]
    chosen = [l for l in lines if l['ref'] == intent.get('target')]
    if chosen:
        old = chosen[0]['item']
    found = chosen or ([l for l in lines if l['item'] == old] if old else [])
    if old and not found and any(l['item'] == new for l in lines):
        old, new = new, old    # "binding wire ko steel likha tha"
        found = [l for l in lines if l['item'] == old]
    if not old or not found:
        raise Ask('item', t(f'Kis cheez ko {new} hona chahiye tha? (Jo galat naam se darj hai.)',
                             f'Which item should have been {new}? (The one saved under the wrong name.)'), kind='text')
    if not chosen:
        found = _filters(intent, found, item=old, substage=intent.get('substage'))
    line = _pick(intent, found, t(f'{old} ki kaunsi line asal mein {new} thi?', f'Which {old} line was actually {new}?'))
    if line['source'] == 'issue':
        raise store.Invalid(t(f'{old} {line["substage"]} par stock se laga tha. Stock wali cheez ka naam yahan se nahi '
                              'badalta: pehle yeh istemal theek karein (miqdaar 0), phir sahi item stock mein laayein.',
                              f'{old} on {line["substage"]} was used from stock. A stock item cannot be renamed here: '
                              'first correct this use (quantity 0), then bring the right item into stock.'))
    _correct_work(run, line, _reason(run, intent), item=new)
    title = f'{old} → {new}: {line["substage"]}' + (f' {qty(_d(line["quantity"]), line["unit"])}' if line['quantity'] else '')
    cost = rs(line['cost']) if line['cost'] is not None else None
    lines_out = [t(f'{line["substage"]} par yeh line ab {new} ke naam se darj hogi.' + (f' Kharcha wahi rahega ({cost}).' if cost else ''),
                   f'This line on {line["substage"]} will now be saved as {new}.' + (f' The cost stays the same ({cost}).' if cost else '')),
                 t('Purani line History mein mehfooz rahegi.', 'The old line stays in History.')]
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
        raise _ask_stage(pairs, t('Kis stage par honi chahiye?', 'Which stage should it be on?'), field='to_substage')
    if not to[0]:
        to = W.stage_for(to[1], pairs) or (None, to[1])
        if not to[0]:
            raise _ask_stage(pairs, t(f'“{to[1]}” kaunsi stage hai?', f'Which stage is “{to[1]}”?'), field='to_substage')
    every = saved_lines(run.c, run.lid, state)
    # the line the owner already chose (a ready fix from the gaps list, or an answer), else a search
    lines = ([l for l in every if l['ref'] == intent.get('target') and l['substage'] != to[1]]
             or _moveable(intent, [l for l in every if l['substage'] != to[1]], pairs))
    if not lines:
        sub = intent.get('substage')
        raise store.Invalid(t(f"{intent.get('item') or 'Ye cheez'} ki koi line nahi mili" + (f' ({sub} par)' if sub else '')
                              + '. Entry ka naam ya tareekh bhi likh dein.',
                              f"No line found for {intent.get('item') or 'this'}" + (f' (on {sub})' if sub else '')
                              + '. Add the entry name or date too.'))
    line = _pick(intent, lines, t(f'Kaunsi line {to[1]} par jani hai?', f'Which line should go to {to[1]}?'))
    reason = _reason(run, intent)
    q = _d(intent.get('quantity'))
    if line['source'] == 'work':
        if q and not _same_qty(line, _stock_qty(line['item'], q, W.norm_unit(intent.get('unit')) or line['unit'])[0]):
            raise store.Invalid(t('Seedhi stage wali line poori hi doosri stage par jati hai. Miqdaar ke baghair likhein.',
                                  'A line saved straight on a stage moves as a whole. Write it without a quantity.'))
        _correct_work(run, line, reason, stage=to[0], substage=to[1])
        label = _line_label(line).split(' — ')[0]
        moved = t(f"{label} {line['substage']} se {to[1]} par.", f"{label} from {line['substage']} to {to[1]}.")
    elif line['source'] == 'issue':
        have = _d(line['quantity'])
        unit = line['unit']
        q = _stock_qty(line['item'], q, W.norm_unit(intent.get('unit')) or unit)[0] if q else have
        if q > have:
            raise store.Invalid(t(f'{line["substage"]} par sirf {qty(have, unit)} {line["item"]} laga hai.',
                                  f'Only {qty(have, unit)} {line["item"]} was used on {line["substage"]}.'))
        _correct_issue(run, line, have - q, reason)
        m = line['row']
        run.issue(m['item'], q, unit, m.get('specification', ''), to[0], to[1], m['date'])
        moved = t(f'{line["item"]} {qty(q, unit)} {line["substage"]} se {to[1]} par (usi tareekh {day(m["date"])}).',
                  f'{line["item"]} {qty(q, unit)} from {line["substage"]} to {to[1]} (same date {day(m["date"])}).')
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
        moved = t(f"‘{e['description']}’ ({rs(e['amount'])}) ab {to[1]} ke kharche mein.",
                  f"‘{e['description']}’ ({rs(e['amount'])}) now in the cost of {to[1]}.")
    name = line['text'] if line['source'] == 'expense' else (line['item'] or line['text'])
    title = f'{name}: {line["substage"] or t("koi stage nahi", "no stage")} → {to[1]}'
    return title, [moved, t('Stage ki cost isi hisaab se badlegi. Purani line History mein rahegi.',
                            'The stage costs change to match. The old line stays in History.')], []


def row_fix_qty(run, intent, state, pairs):
    """'raft pe steel 8372 kg laga tha': the quantity saved on a stage is wrong."""
    item = intent.get('item')
    if not item:
        raise _ask_item(t('Kis cheez ki miqdaar theek karni hai?', 'Which item has the wrong quantity?'))
    q = _d(intent.get('quantity'))
    if not q or q < 0:
        raise Ask('quantity', t('Sahi miqdaar kitni hai?', 'What is the right quantity?'), kind='number')
    unit = _unit(intent)
    lines = [l for l in saved_lines(run.c, run.lid, state) if l['source'] in ('work', 'issue') and l['item'] == item
             and l['quantity'] not in (None, '')]
    if intent.get('substage'):
        lines = [l for l in lines if l['substage'] == intent['substage']]
    if not lines:
        sub = intent.get('substage')
        raise store.Invalid(t(f'{item} ki koi line nahi mili' + (f' {sub} par' if sub else '') + '.',
                              f'No {item} line found' + (f' on {sub}' if sub else '') + '.'))
    old = _d(intent.get('old_quantity'))
    if old:
        same = [l for l in lines if _same_qty(l, _stock_qty(item, old, unit)[0])]
        lines = same or lines
    if not intent.get('substage') and len({l['substage'] for l in lines}) > 1:
        raise _ask_stage([(l['stage'], l['substage']) for l in lines], t(f'{item} kis stage par?', f'{item} on which stage?'))
    line = _pick(intent, lines, t(f'{item} ki kaunsi line theek karni hai?', f'Which {item} line should be corrected?'))
    want, sunit = _stock_qty(item, q, unit)
    if sunit != line['unit']:
        raise Ask('unit', t(f'{line["substage"]} par {item} {line["unit"]} mein darj hai. Sahi miqdaar {line["unit"]} mein likhein.',
                            f'{item} on {line["substage"]} is saved in {line["unit"]}. Write the right quantity in {line["unit"]}.'),
                  [(line['unit'], line['unit'] + '!')])
    have = _d(line['quantity'])
    if want == have:
        return f'{item} {line["substage"]}: {qty(have, sunit)}', [t(f'Pehle se {qty(have, sunit)} darj hai. Kuch nahi badla.',
                                                                     f'{qty(have, sunit)} is already recorded. Nothing changed.')], []
    reason = _reason(run, intent)
    if line['source'] == 'issue':
        _correct_issue(run, line, want, reason)
        note = t('Stock mein farq wapas ya kam hoga; cost FIFO se dobara.',
                 'The difference goes back to or comes out of stock; the cost is worked out again (FIFO).')
    else:
        _correct_work(run, line, reason, quantity=format(want.normalize(), 'f'))
        note = t('Kharcha wahi rahega (register ki entry nahi badalti).', 'The cost stays the same (the register entry does not change).')
    title = f'{item} {line["substage"]}: {qty(have, sunit)} → {qty(want, sunit)}'
    return title, [t(f'{line["substage"]} par {item} ab {qty(want, sunit)} darj hoga.',
                      f'{item} on {line["substage"]} will now be {qty(want, sunit)}.'), note], []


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
        raise store.Invalid(t('Stock mein aisi koi kharidari nahi mili. Item, tareekh ya raqam likh dein.',
                              'No such purchase found in stock. Add the item, date or amount.'))
    line = _pick(intent, sorted(lines, key=lambda l: l['date']),
                 t('Kaunsi kharidari stock se nikalni hai?', 'Which purchase should come out of stock?'))
    e = line['entry']
    reason = _reason(run, intent)
    preview = cs.preview(run.c, run.lid, {'kind': 'unlink_purchase', 'expense_id': e['id'], 'note': reason,
                                          'date': run.today.isoformat()})
    run._op({'kind': 'unlink_purchase', 'expense_id': e['id'], 'note': reason, 'date': run.today.isoformat(),
             'confirmed_removal': preview['confirmation']})
    what = f"‘{e['description']}’ ({day(e['date'])}, {rs(e['amount'])})"
    out = [t(f'{what} stock se nikal jayegi.', f'{what} will come out of stock.')]
    for s in preview['stock_after']:
        out.append(t('Is ke baad stock', 'Stock after this') + f": {s['item']} {qty(_d(s['available']), s['unit'])}.")
    if intent.get('delete'):
        store.delete_expense(run.c, e['id'], run.source)
        run.steps.append(['delete', {'expense_id': e['id']}])
        out.append(t('Register se bhi delete hogi (Recently Deleted mein wapas mil sakti hai).',
                     'It will also be deleted from the register (you can get it back from Recently Deleted).'))
    title = (t('Stock se nikalo aur delete', 'Out of stock and delete') if intent.get('delete')
             else t('Stock se nikalo', 'Out of stock')) + f": {e['description']}"
    return title, out, []


PAYMENT_WORDS = re.compile(r'\b(?:payment|paymnt|qist|kist|installment|advance|1st|2nd|3rd|first|second|theka|theke|contract)\b', re.I)


def row_contract(run, intent, state, pairs):
    """'Baber ka theka excavation aur backfilling 5 lakh': a contractor agreement, with the payments already made."""
    who = (intent.get('who') or '').strip()[:120]
    if not who:
        raise Ask('who', t('Theka kis ka hai? (Thekedar ka naam)', "Whose contract is it? (The contractor's name)"), kind='text')
    written = who
    who, respelled = same_person(run.c, run.lid, who)
    amount = intent.get('amount')
    if not amount or amount <= 0:
        raise Ask('amount', t(f'{who} ka theka kul kitne ka hai?', f'What is the total of the contract with {who}?'), kind='number')
    phase = (intent.get('phase') or intent.get('substage') or 'Construction').strip()[:120]
    current = project_file.commitments(run.c, run.lid)
    mine = next((x for x in current['items'] if x['vendor'].casefold() == who.casefold()
                 and x['phase'].casefold() == phase.casefold()), None)
    taken = {eid for x in current['items'] if x is not mine for eid in x['payments']}
    name = who.casefold()
    paid = dict((mine or {}).get('payments', {}))   # keep each link's saved kind (advance stays an advance)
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
    out = [t(f'Theka: {who} — {phase}, kul {rs(int(amount))}.', f'Contract: {who} — {phase}, total {rs(int(amount))}.')]
    for eid in item['payments']:
        e = names.get(eid)
        if e:
            out.append(f"Payment: ‘{e['description']}’ {rs(e['amount'])} ({day(e['date'])}).")
    out.append(t(f"Diye: {rs(item['paid'])}. Baaki: {rs(item['outstanding'])}.",
                 f"Paid: {rs(item['paid'])}. Left to pay: {rs(item['outstanding'])}."))
    notes = [] if item['payments'] else [t(f'{who} ke naam ki koi payment register mein nahi mili. Baad mein jor sakte hain.',
                                           f'No payment in the register names {who}. You can link payments later.')]
    return t('Theka', 'Contract') + f': {who} ({phase})', out, _respelled(written, who, respelled) + notes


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
                           notes=[t(f"Pehle “{rows[waiting_on[0]]['title']}” wali line ka jawab dein; "
                                    'phir ye line khud theek ho jayegi.',
                                    f"First answer the line “{rows[waiting_on[0]]['title']}”; "
                                    'then this line will sort itself out.')])
        except (store.Invalid, ValueError, KeyError) as e:
            c.execute(f'ROLLBACK TO {sp}')
            c.execute(f'RELEASE {sp}')
            del run.steps[mark:]
            row.update(status='error', title=_title(intent), error=str(e))
        rows[i] = row
    return [rows[i] for i in order], run


def _title(intent):
    kind = intent['type']
    item = intent.get('item') or t('maal', 'material')
    q = intent.get('quantity')
    unit = W.norm_unit(intent.get('unit')) or W.DEFAULT_UNIT.get(item)
    try:
        q = qty(*_stock_qty(item, Decimal(str(q)), unit)) if q not in (None, '') and unit else             format(Decimal(str(q)).normalize(), 'f') if q not in (None, '') else ''
    except (ArithmeticError, ValueError, TypeError):
        q = str(q)
    sub = intent.get('substage') or ''
    en = W.LANG.get() == 'en'
    titles = {'receive': f'{item} {q} arrived', 'use': f'{item} {q} used on {sub}', 'count': f'{item} {q} left',
              'purchase': f'Purchase: {item} {q}', 'import': 'Old purchase into stock', 'link': 'Link entries to their stage',
              'fix_qty': f'{item} {sub}: right quantity {q}', 'unstock': f'{item}: out of stock',
              'contract': f"Contract: {intent.get('who') or '?'}"} if en else \
        {'receive': f'{item} {q} aaya', 'use': f'{item} {q} {sub} par laga', 'count': f'{item} {q} bacha',
         'purchase': f'Kharidari: {item} {q}', 'import': 'Purani kharidari stock mein', 'link': 'Entries ko stage se jorna',
         'fix_qty': f'{item} {sub}: sahi miqdaar {q}', 'unstock': f'{item}: stock se nikalo',
         'contract': f"Theka: {intent.get('who') or '?'}"}
    titles.update({'labour': f"{intent.get('who') or 'Labour'} — {sub}", 'rename': f"{item} → {intent.get('new_item') or '?'}",
                   'move': f"{intent.get('item') or 'Line'}: {sub or ''} → {intent.get('to_substage') or '?'}"})
    return titles.get(kind, kind).replace('  ', ' ').strip()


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
        before, first = saathi_undo.snapshot(c, lid), saathi_undo.history_mark(c)
        rows, run = run_draft(c, lid, intents, today, source)
        stock = stock_summary(c, lid, run.touched)
        if not run.steps or any(r['status'] not in ('ok', 'info') for r in rows) or token_for(lid, mark, rows, stock) != token:
            raise store.Invalid(t('Books badal gayi hain ya preview purana hai. Dobara preview dekh kar save karein.',
                                  'The books have changed or the preview is old. Check the preview again, then save.'))
        store.hist(c, 'saathi.save', 'saathi', token[:32], lid, f'Hisaab Saathi: {len(run.steps)} changes saved',
                   after={'rows': [r.get('title') for r in rows]}, source=source)
        saathi_undo.remember(c, lid, before, first, books_mark(c), [r.get('title') for r in rows if r['status'] == 'ok'])
        c.commit()
    except BaseException:
        if c.in_transaction:
            c.rollback()
        raise
    return {'rows': rows, 'stock': stock, 'saved': len(run.steps), 'bill_entries': run.bill_entries}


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
        text = t(f'{item}: {len(found)} kharidari stock mein nahi',
                 f'{item}: {len(found)} {"purchase" if len(found) == 1 else "purchases"} not in stock')
        parts = []
        if got:
            parts.append(f"{qty(sum((e['stock'][0] for e in got), Decimal(0)), got[0]['stock'][1])} " + t('aaya hua', 'arrived'))
        if due:
            parts.append(f"{qty(sum((e['stock'][0] for e in due), Decimal(0)), due[0]['stock'][1])} booking (pending)")
        out.append({'kind': 'stock', 'text': f"{text} ({', '.join(parts)}).",
                    'fix': [{'type': 'import', 'item': item, 'expense_id': e['id'],
                             'words': f"{e['description']} ({day(e['date'])})"} for e in found]})
    # 2. deliveries still due on bookings
    for o in state['orders']:
        if Decimal(o['pending']) > 0:
            left = qty(Decimal(o['pending']), o['unit'])
            out.append({'kind': 'due', 'text': t(f"{o['item']}: {left} abhi aana hai (booking {day(o['date'])}). Aa gaya ho to bata dein.",
                                                 f"{o['item']}: {left} still to come (booking {day(o['date'])}). Tell me if it has arrived.")})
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
        what = t('Labour (mistri/mazdoor) ka kharcha darj nahi.', 'No labour (mason/worker) cost recorded.')
        if pair in named and not r:
            what = t('Milestone mukammal hai magar koi material ya labour is stage par darj nahi.',
                     'The milestone is complete but no material or labour is recorded on this stage.')
        out.append({'kind': 'labour', 'text': f'{pair[1]}: {what}',
                     'ask': t(f'{pair[1]} par labour ko kitne diye?', f'paid labour for {pair[1]}')})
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
        n = f'{len(rows)} {"entry" if len(rows) == 1 else "entries"}'
        out.append({'kind': 'link', 'text': t(f'{n} ke note ya naam mein stage likhi hai magar stage ke kharche '
                                              'mein shamil nahi (paani, loader, test wagaira).',
                                              f'{n} names a stage in its note or name but is not in that stage’s cost '
                                              '(water, loader, tests and so on).' if len(rows) == 1 else
                                              f'{n} name a stage in their note or name but are not in that stage’s cost '
                                              '(water, loader, tests and so on).'),
                    'fix': [{'type': 'link', 'rows': [{k: r[k] for k in ('kind', 'expense_id', 'stage', 'substage')}
                                                      for r in rows[:20]],
                             'words': t(f'{min(len(rows), 20)} entries stage se jorna',
                                        f'link {min(len(rows), 20)} entries to their stage')}]})
    # 5. a stage line whose item does not match its entry ('Binding Wire' saved as Steel)
    for w in state['work']:
        if w.get('kind') == 'direct' and w.get('expense_id'):
            desc = state['linked_descriptions'].get(w['expense_id'], '')
            item = item_of(desc)
            if item and item != w.get('item'):
                out.append({'kind': 'check', 'fix': [{'type': 'rename', 'target': 'work:' + w['id'], 'item': w['item'],
                                                      'new_item': item, 'words': desc}],
                            'text': t(f"{w['substage']}: ‘{desc}’ stock mein {w['item']} ke naam se darj "
                                      f"hai, shayad {item} hona chahiye.",
                                      f"{w['substage']}: ‘{desc}’ is saved in stock as {w['item']}; "
                                      f"it should probably be {item}.")})
    # 5b. labour paid but on no stage
    for r in loose:
        out.append({'kind': 'labour', 'fix': [{'type': 'move', 'target': 'expense:' + r['id'], 'to_substage': '',
                                               'words': r['description']}],
                    'text': t(f"‘{r['description']}’ ({rs(r['amount'])}, {day(r['date'])}) mazdoori hai magar kisi stage par "
                              'nahi. Site ka aam kharcha ho to rehne dein.',
                              f"‘{r['description']}’ ({rs(r['amount'])}, {day(r['date'])}) is labour but on no stage. "
                              'Leave it if it is a general site cost.')})
    # 5c. a payment that looks like a contract instalment, with no contractor agreement
    agreed = {eid for x in project_file.commitments(c, lid)['items'] for eid in x['payments']}
    for r in c.execute("SELECT id,date,description,amount FROM expenses WHERE ledger_id=? AND direction='expense' AND amount>0", (lid,)):
        if r['id'] in agreed or r['id'] in acquisitions or not PAYMENT_WORDS.search(r['description']):
            continue
        name = next((w.title() for w in re.findall(r'[a-z]+', r['description'].casefold())
                     if len(w) >= 3 and w not in W.NOT_A_NAME and not W.stage_for(w, pairs) and not W.norm_item(w)
                     and not PAYMENT_WORDS.fullmatch(w) and w not in W.LABOUR_WORDS), None)
        where = stage_in(r['description'], pairs)
        paid = f"‘{r['description']}’ ({rs(r['amount'])})"
        out.append({'kind': 'contract', 'text': t(f'{paid} kisi theke ki qist lagti hai. '
                                                  'Theka kul kitne ka hai? Bata dein to baaki raqam bhi dikhegi.',
                                                  f'{paid} looks like a contract instalment. What is the whole contract? '
                                                  'Tell me and the amount left to pay will show too.'),
                    'ask': t(f"{name or 'Thekedar'} ka theka{' ' + where[1] if where else ''} kul",
                             f"{name or 'Contractor'} contract{' for ' + where[1] if where else ''} total")})
    # 6. zero-amount entries and milestones without a year
    zero = c.execute("SELECT COUNT(*) FROM expenses WHERE ledger_id=? AND amount=0 AND direction='expense'", (lid,)).fetchone()[0]
    if zero:
        out.append({'kind': 'check', 'text': t(f'{zero} entry Rs 0 ki hai. Raqam bhoolni to nahi?',
                                               f'{zero} {"entry is" if zero == 1 else "entries are"} Rs 0. Was an amount forgotten?')})
    for m in milestones:
        target = str(m.get('target') or '')
        if target.startswith('--'):
            out.append({'kind': 'check', 'text': t(f"Milestone ‘{m['title']}’ ki target tareekh mein saal nahi.",
                                                   f"Milestone ‘{m['title']}’ has no year in its target date.")})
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
                s = self.items[sid] = {'lid': lid, 'messages': [], 'intents': [], 'at': now, 'lock': threading.Lock(),
                                       'lang': 'ur'}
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
            raise store.Invalid(t('Number likhein.', 'Write a number.'))
        intent[field] = n
        if field == 'quantity':
            intent['left_after'] = None
    elif field == 'rate':
        n = W.dec(value)
        if n is None or n <= 0:
            raise store.Invalid(t('Rate likhein.', 'Write a rate.'))
        intent['rate'] = n
        if intent.get('quantity') is not None:
            intent['amount'] = int((intent['quantity'] * n).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    elif field == 'amount':
        n = W.dec(value)
        if n is None or n <= 0:
            raise store.Invalid(t('Raqam likhein.', 'Write an amount.'))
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
            raise store.Invalid(t('Ye jawab samajh nahi aaya. Dobara chunein.', 'I did not understand that answer. Choose again.'))
        intent['target'] = value
    elif field == 'new_item':
        intent['new_item'] = W.norm_item(value) or value[:60]
    elif field in ('who', 'phase'):
        if not value:
            raise store.Invalid(t('Naam likhein.', 'Write a name.'))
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
            raise store.Invalid(t('Ye jawab samajh nahi aaya. Dobara chunein.', 'I did not understand that answer. Choose again.'))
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
REVIEW_WORDS = re.compile(r'\b(?:check|chek|chk|review|jaanch|janch|jaanchen|parakh|parkho|dekho|dekhlo|dekhain|galtiyan|ghaltiyan|ghalti|galti|find)\b', re.I)
REVIEW_WHAT = re.compile(r'\b(?:entr\w*|hisab|hisaab|kharch\w*|sab|sabhi|data|kitab\w*|register|books|records|mistakes?|errors?)\b', re.I)
UNDO_WORDS = re.compile(r'\bundo\b|\b(?:wapas|wapis|vapas)\b(?=.*\b(?:save|saved|entry|entries|akhri|aakhri|abhi|last)\b)'
                        r'|\b(?:save|entry|entries|akhri|aakhri|abhi|last)\b.*\b(?:wapas|wapis|vapas)\b', re.I)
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
        return {'messages': s['messages'][-40:], **res, 'lang': s['lang'], 'undo': s.get('undo'), **(extra or {})}

    def _stages(self, lid):
        with self.connection() as c:
            return stage_pairs(_state(c, lid))

    def state(self, lid, sid):
        s = self.sessions.get(sid, lid)
        with W.speaking(s['lang']), s['lock']:
            return self._view(s)

    def say(self, lid, sid, text):
        import saathi_ai
        text = ' '.join(str(text or '').split())
        s = self.sessions.get(sid, lid)
        s['lang'] = W.language_of(text) or s.get('lang', 'ur')
        with self.connection() as c:
            people = known_names(c, lid)
        with W.speaking(s['lang']), W.knowing(people), s['lock']:
            if not text:
                raise store.Invalid(t('Kuch likhein.', 'Write something.'))
            if len(text) > 2000:
                raise store.Invalid(t('Message bohat lamba hai (2000 harf tak).', 'The message is too long (up to 2,000 letters).'))
            today = self.today()
            stages = self._stages(lid)
            s['messages'].append({'role': 'owner', 'text': text, 'at': datetime.datetime.now().isoformat(timespec='seconds')})
            if REVIEW_WORDS.search(text) and REVIEW_WHAT.search(text) and not W.parse(text, today, stages):
                return self._review(s, lid, today)
            if UNDO_WORDS.search(text):   # "abhi wala save wapas karo": show what would go back; the owner confirms
                return self._undo_preview(s, lid)
            if SA.WEEK.search(text) and not W.parse(text, today, stages):   # "is hafte ka hisaab", "weekly check"
                with self.connection() as c:
                    found = SA.weekly(c, lid, today, gaps(c, lid, today))
                s['messages'].append({'role': 'saathi', 'text': found, 'via': t('aap ki kitaabon se', 'from your books'),
                                      'at': datetime.datetime.now().isoformat(timespec='seconds')})
                return self._view(s, {'review': True})
            if SA.is_question(text):   # "raft pe kitna kharcha hua?": answered from the books, nothing is drafted
                with self.connection() as c:
                    found = SA.answer(c, lid, text)
                if found:
                    s['messages'].append({'role': 'saathi', 'text': found, 'via': t('aap ki kitaabon se', 'from your books'),
                                          'at': datetime.datetime.now().isoformat(timespec='seconds')})
                    return self._view(s, {'answered': True})
            warnings, reply, via, new = [], '', None, []
            owner_texts = [m['text'] for m in s['messages'] if m['role'] == 'owner' and not m.get('answer')]   # typed, not a button
            try:
                result, via = saathi_ai.understand(self.cloud, self.server(), s['messages'], s['intents'], stages, today,
                                                   caller=self.ai_call)
            except saathi_ai.AIError as e:
                result = None
                warnings.append(t(f'AI se jawab nahi mila ({e}). App ke apne qaidon se samjha.',
                                   f'No answer from the AI ({e}). Understood with the app’s own rules.'))
            if result is not None:
                new, changes, removes, reply, more = saathi_ai.check(result, owner_texts, today, len(s['intents']), stages)
                warnings += more
                for ch in changes:
                    try:
                        apply_answer(s['intents'][ch['row']], ch['field'], ch['value'])
                    except (store.Invalid, ValueError):
                        warnings.append(t(f"Row {ch['row'] + 1} ki tabdeeli samajh nahi aayi.", f"Could not understand the change to row {ch['row'] + 1}."))
                for r in removes:
                    s['intents'][r]['removed'] = True
            else:
                last = next((i.get('item') for i in reversed(s['intents']) if i.get('item')), None)
                new = W.parse(text, today, stages, last_item=last)
                via = via or t('app ke qaide', 'app rules')
            room = MAX_INTENTS - len(s['intents'])
            if len(new) > room:
                warnings.append(t(f'Ek dafa mein {MAX_INTENTS} lines tak. Pehle ye save kar dein.', f'Up to {MAX_INTENTS} lines at a time. Save these first.'))
                new = new[:max(room, 0)]
            s['intents'].extend(new)
            view = self._view(s)
            if not reply:
                if new:
                    reply = t(f'{len(new)} baat samajh aayi. Neeche check karein.',
                              f'I understood {len(new)} {"thing" if len(new) == 1 else "things"}. Please check below.')
                elif QUESTION_WORDS.search(text):
                    reply = t('Abhi ka stock aur kami ki list dekhein. Kharche ke sawal ke liye “Ask Diwan-e-Hisaab” behtar hai.',
                              'See the stock now and the list of what is missing. For questions about spending, '
                              '“Ask Diwan-e-Hisaab” is better.')
                else:
                    reply = t('Is mein koi aamad, istemal ya payment samajh nahi aayi. Misaal: “376 bori raft pe lagi”.',
                              'I found no delivery, use or payment in this. Example: “376 bags of cement used on raft”.')
            asks = [r for r in view['rows'] if r['status'] == 'ask']
            if asks and new:
                reply += t(f' {len(asks)} sawal ka jawab chahiye.',
                           f' {len(asks)} {"question needs" if len(asks) == 1 else "questions need"} an answer.')
            s['messages'].append({'role': 'saathi', 'text': reply, 'via': via, 'warnings': warnings,
                                  'at': datetime.datetime.now().isoformat(timespec='seconds')})
            view['messages'] = s['messages'][-40:]
            return view

    def _review(self, s, lid, today):
        """'Meri entries check karo': the plain checks of this Plot, as a reply and in the list with ready fixes."""
        with self.connection() as c:
            found = gaps(c, lid, today)
        fixes = sum(1 for g in found if g.get('fix'))
        asks = any(g.get('ask') for g in found)
        if found:
            reply = t(f'Maine entries dekhi: {len(found)} baatein “Kya missing hai” mein hain. '
                      + (f'{fixes} ko “Theek karo” se draft mein la sakte hain; save aap ki marzi se hoga. ' if fixes else '')
                      + ('Jahan sawal hai wahan “Batata hoon” dabayein.' if asks else ''),
                      f'I checked the entries: {len(found)} {"thing is" if len(found) == 1 else "things are"} in “What is missing”. '
                      + (f'{fixes} can go into the draft with “Fix it”; saving is up to you. ' if fixes else '')
                      + ('Where there is a question, press “Answer”.' if asks else ''))
            reply = reply.strip()
        else:
            reply = t('Maine entries dekhi: koi kami ya galti nazar nahi aayi.', 'I checked the entries: nothing is missing or wrong.')
        s['messages'].append({'role': 'saathi', 'text': reply, 'via': t('app ke qaide', 'app rules'),
                              'at': datetime.datetime.now().isoformat(timespec='seconds')})
        return self._view(s, {'review': True})

    def bill(self, lid, sid, read):
        """A bill photo read by receipt_reader on this PC: its lines go into the draft like typed words."""
        s = self.sessions.get(sid, lid)
        if not isinstance(read, dict):
            raise store.Invalid('Invalid bill.')
        with W.speaking(s['lang']), s['lock']:
            new, reply = saathi_bill.intents(read, self.today())
            room = MAX_INTENTS - len(s['intents'])
            s['intents'].extend(new[:max(room, 0)])
            s['messages'].append({'role': 'owner', 'text': t('📷 Bill ki photo', '📷 Bill photo'),
                                  'at': datetime.datetime.now().isoformat(timespec='seconds')})
            s['messages'].append({'role': 'saathi', 'text': reply, 'via': t('bill ki photo se (is PC par)', 'from the bill photo (on this PC)'),
                                  'at': datetime.datetime.now().isoformat(timespec='seconds')})
            return self._view(s)

    def bill_photo(self, lid, sid, image_bytes, mime, fallback_read=None):
        """Read a printed or handwritten bill/parchi photo with Cloud Vision AI when on, else Windows OCR."""
        s = self.sessions.get(sid, lid)
        with W.speaking(s['lang']), s['lock']:
            stages = self._stages(lid)
            today = self.today()
            warnings, via, new, reply = [], '', [], ''
            if self.cloud and self.cloud.ready():
                try:
                    new, reply, provider = saathi_ai.read_bill_image(
                        self.cloud, image_bytes, mime, stages, today, caller=self.ai_call)
                    via = t(f'{provider} (photo se)', f'{provider} (from photo)')
                except saathi_ai.AIError as e:
                    warnings.append(t(f'Cloud AI photo nahi parh saka ({e}). PC ke OCR se try kiya.',
                                      f'Cloud AI could not read the photo ({e}). Tried this PC’s OCR instead.'))
            if not via:
                new, reply = saathi_bill.intents(fallback_read or {'ok': False, 'reason': 'error'}, today)
                via = t('bill ki photo se (is PC par)', 'from the bill photo (on this PC)')
            room = MAX_INTENTS - len(s['intents'])
            if len(new) > room:
                warnings.append(t(f'Ek dafa mein {MAX_INTENTS} lines tak. Pehle ye save kar dein.',
                                  f'Up to {MAX_INTENTS} lines at a time. Save these first.'))
                new = new[:max(room, 0)]
            s['intents'].extend(new)
            s['messages'].append({'role': 'owner', 'text': t('📷 Bill / parchi photo', '📷 Bill / note photo'),
                                  'at': datetime.datetime.now().isoformat(timespec='seconds')})
            s['messages'].append({'role': 'saathi', 'text': reply, 'via': via, 'warnings': warnings,
                                  'at': datetime.datetime.now().isoformat(timespec='seconds')})
            return self._view(s)

    def attach(self, lid, sid, eid, path, name, info, source='desktop'):
        """Attach the bill photo to an entry the last Assistant save made from it. It counts as part of that save,
        so 'undo the last save' still works (the photo stays with the entry in Recently Deleted)."""
        import attachments
        s = self.sessions.get(sid, lid)
        with W.speaking(s['lang']), s['lock']:
            if eid not in (s.get('bill_entries') or []):
                raise store.Invalid(t('Ye entry is bill se nahi bani.', 'This entry was not made from this bill.'))
            with self.connection() as c:
                c.execute('BEGIN IMMEDIATE')
                try:
                    mark = books_mark(c)
                    a = attachments.add(c, eid, path, name, source, info=info)
                    saathi_undo.extend(c, lid, mark, books_mark(c))
                    c.commit()
                except BaseException:
                    if c.in_transaction:
                        c.rollback()
                    raise
            return a

    def _undo_preview(self, s, lid):
        with self.connection() as c:
            info = saathi_undo.pending(c, lid, books_mark(c))
            had = store.get_meta(c, saathi_undo.META + lid, None)
        if info:
            text = t('Ye wapas hoga (aakhri Assistant save): ', 'This will be undone (the last Assistant save): ') + \
                '; '.join(info['titles'])[:600] + '. ' + \
                t('Nayi entries Recently Deleted mein jayengi. Pakka?', 'New entries go to Recently Deleted. Sure?')
            s['undo'] = saathi_undo.token(lid, info)
        else:
            s['undo'] = None
            text = (t('Assistant ke save ke baad books mein aur tabdeeli hui hai, is liye ye seedha wapas nahi ho sakta. '
                      'History mein ek ek tabdeeli wapas karein.',
                      'The books changed after the Assistant save, so it cannot be undone in one step. '
                      'Use History to undo changes one by one.') if had else
                    t('Wapas karne ke liye koi Assistant save nahi.', 'There is no Assistant save to undo.'))
        s['messages'].append({'role': 'saathi', 'text': text, 'undo': bool(s['undo']),
                              'at': datetime.datetime.now().isoformat(timespec='seconds')})
        return self._view(s)

    def undo(self, lid, sid, confirm, source='desktop'):
        s = self.sessions.get(sid, lid)
        with W.speaking(s['lang']), s['lock']:
            with self.connection() as c:
                c.execute('BEGIN IMMEDIATE')
                try:
                    out = saathi_undo.undo(c, lid, books_mark(c), str(confirm or ''), source)
                    c.commit()
                except BaseException:
                    if c.in_transaction:
                        c.rollback()
                    raise
            s['undo'] = None
            for m in s['messages']:
                m.pop('undo', None)
                m.pop('saved', None)   # nothing left to undo: no "Undo this save" link on the old message
            s['messages'].append({'role': 'saathi', 'text': t('Wapas ho gaya: ', 'Undone: ') + '; '.join(out['titles'])[:600] + '.',
                                  'at': datetime.datetime.now().isoformat(timespec='seconds')})
            return self._view(s, {'undone': True})

    def answer(self, lid, sid, row, field, value, label=''):
        s = self.sessions.get(sid, lid)
        with W.speaking(s['lang']), s['lock']:
            if not isinstance(row, int) or not 0 <= row < len(s['intents']):
                raise store.Invalid(t('Ye line ab maujood nahi.', 'This line is no longer there.'))
            apply_answer(s['intents'][row], field, value)
            s['messages'].append({'role': 'owner', 'text': str(label or value)[:120], 'answer': True,
                                  'at': datetime.datetime.now().isoformat(timespec='seconds')})
            return self._view(s)

    def add(self, lid, sid, rows):
        """Ready draft rows from the gaps list (bring purchases into stock, link entries to their stage)."""
        s = self.sessions.get(sid, lid)
        with W.speaking(s['lang']), s['lock']:
            if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_INTENTS - len(s['intents']):
                raise store.Invalid(t('Itni lines ek saath nahi.', 'Too many lines at once.'))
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
                        clean['to_stage'], clean['to_substage'] = pair if pair else (None, wanted[:60])   # none yet: the row asks which stage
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
        with W.speaking(s['lang']), s['lock']:
            if not isinstance(row, int) or not 0 <= row < len(s['intents']):
                raise store.Invalid(t('Ye line ab maujood nahi.', 'This line is no longer there.'))
            s['intents'][row]['removed'] = True
            return self._view(s)

    def save(self, lid, sid, token, source='desktop'):
        s = self.sessions.get(sid, lid)
        with W.speaking(s['lang']), s['lock']:
            today = self.today()
            with self.connection() as c:
                out = save(c, lid, s['intents'], today, str(token or ''), source)
            s['intents'] = []
            s['bill_entries'] = out['bill_entries']   # the bill photo may be attached to these, and to nothing else
            done = [r['title'] for r in out['rows'] if r['status'] == 'ok']
            s['messages'].append({'role': 'saathi', 'text': t('Save ho gaya: ', 'Saved: ') + '; '.join(done)[:600] + '.',
                                  'saved': out['saved'], 'at': datetime.datetime.now().isoformat(timespec='seconds')})
            return self._view(s, {'saved': out['saved'], 'stock_after': out['stock'], 'bill_entries': out['bill_entries']})

    def clear(self, lid, sid):
        s = self.sessions.get(sid, lid)
        with W.speaking(s['lang']), s['lock']:
            s['intents'] = []
            s['messages'] = []
            return self._view(s)

    def language(self, lid, sid):
        """'ur' or 'en': the language this conversation answers in (Roman Urdu until the owner writes English)."""
        return self.sessions.get(sid, lid)['lang'] if sid else 'ur'

    def gaps(self, lid, sid=None):
        with W.speaking(self.language(lid, sid)), self.connection() as c:
            return {'gaps': gaps(c, lid, self.today()), 'stock': stock_summary(c, lid, set(W.STOCK_ITEMS))}
