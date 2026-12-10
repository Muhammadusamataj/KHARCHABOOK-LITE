"""Mere Pages / My Pages (owner request 2026-12-10, "Windows + phone ek saath", "app ke qaide + AI agar on ho").

The owner writes what they want to see ("cement ka stage-wise hisaab", "is mahine ka kharcha category wise",
"Baber ko kitne diye har mahine") and gets a read-only page from the books: a total, a table, a bar chart and the
entries behind it. A page can be saved; it then sits under "My Pages" in the sidebar and on the phone, and is worked
out again from the books every time it opens.

Rules:
  * A page is a small description (a "spec"), never code. Every spec, wherever it came from (the built-in rules,
    the AI, a saved file, the phone), passes normalize(): unknown fields and values are dropped.
  * compute() does every sum from the register rows, the same rows the phone holds (sync.ledger_rows). The phone
    runs the same compute (android/src/core/pages.js); android/test/pages.mjs checks both give the same page.
  * "stages" pages (stage cost and material used on each stage) come from Construction Stock on this PC. The phone
    shows the computer's figures for them, as of the last sync.
  * Read only: making, saving or deleting a page never changes an entry.
"""
import datetime
import json
import math
import re
import uuid

import saathi_words as W
from saathi_words import t

VERSION = 1
MAX_PAGES = 60
MAX_ENTRIES = 300
SOURCES = ('register', 'stages')
PERIODS = ('all', 'today', 'yesterday', 'this_week', 'last_week', 'this_month', 'last_month', 'this_year', 'last_year',
           'custom')
GROUPS = ('none', 'category', 'subcategory', 'item', 'stage', 'month', 'week', 'day', 'person', 'register')
MEASURES = ('amount', 'qty', 'count', 'rate')
STAGE_NOTE = re.compile(r'Stage:\s*([^\n]+)', re.I)
MONTH_ABBR = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
BREAKDOWN = ('Stock issued', 'Direct material', 'Labour', 'Transport', 'Services')


# ---------------------------------------------------------------- the spec
def _text(value, limit):
    return ' '.join(str(value or '').split())[:limit]


def _date(value):
    try:
        return datetime.date.fromisoformat(str(value)).isoformat()
    except (TypeError, ValueError):
        return None


def _names(values, limit=12, size=60):
    out = []
    for v in values if isinstance(values, (list, tuple)) else []:
        v = _text(v, size)
        if v and v.casefold() not in (o.casefold() for o in out):
            out.append(v)
    return out[:limit]


def normalize(spec):
    """A clean spec from anything: only known fields, only allowed values."""
    s = spec if isinstance(spec, dict) else {}
    out = {
        'v': VERSION,
        'title': _text(s.get('title'), 80),
        'source': s.get('source') if s.get('source') in SOURCES else 'register',
        'ledgers': _names(s.get('ledgers'), 40, 64),
        'period': s.get('period') if s.get('period') in PERIODS else 'all',
        'from': _date(s.get('from')),
        'to': _date(s.get('to')),
        'categories': _names(s.get('categories')),
        'subcategories': _names(s.get('subcategories')),
        'items': [i for i in (W.norm_item(x) for x in _names(s.get('items'))) if i],
        'words': [w.casefold() for w in _names(s.get('words'), 6, 40)],
        'stages': _names(s.get('stages')),
        'group': s.get('group') if s.get('group') in GROUPS else 'none',
        'measure': s.get('measure') if s.get('measure') in MEASURES else 'amount',
        'chart': bool(s.get('chart')),
        'entries': bool(s.get('entries')),
        'top': max(0, min(50, int(s.get('top') or 0))) if str(s.get('top') or 0).isdigit() else 0,
        'lang': s.get('lang') if s.get('lang') in ('ur', 'en') else W.LANG.get(),
    }
    out['items'] = list(dict.fromkeys(out['items']))
    if out['period'] != 'custom':
        out['from'] = out['to'] = None
    elif not out['from'] and not out['to']:
        out['period'] = 'all'
    elif out['from'] and out['to'] and out['from'] > out['to']:
        out['from'], out['to'] = out['to'], out['from']
    if out['source'] == 'stages':
        if out['group'] not in ('stage', 'none'):
            out['group'] = 'stage'
        if out['measure'] in ('count', 'rate'):
            out['measure'] = 'amount'
        if out['measure'] == 'qty' and not out['items']:
            out['measure'] = 'amount'
    if out['group'] == 'none':
        out['chart'] = False
    if not out['title']:
        with W.speaking(out['lang']):
            out['title'] = title_for(out)
    return out


def title_for(spec):
    """A plain title in the language the owner is writing in: "Cement · stage-wise · this month"."""
    what = ', '.join(spec['items'] or spec['subcategories'] or spec['categories'] or [w.title() for w in spec['words']])
    if not what:
        what = t('Kharcha', 'Spending') if spec['measure'] == 'amount' else t('Entries', 'Entries')
    if spec['measure'] == 'rate':
        what = (what + ' ' if spec['items'] or spec['subcategories'] or spec['categories'] or spec['words'] else '') + t('rate', 'rate')
    parts = [what]
    group = {'category': t('category-wise', 'by category'), 'subcategory': t('sub-category-wise', 'by sub-category'),
             'item': t('item-wise', 'by item'), 'stage': t('stage-wise', 'by stage'), 'month': t('mahine-wise', 'by month'),
             'week': t('hafte-wise', 'by week'), 'day': t('din-wise', 'by day'), 'person': t('shakhs-wise', 'by person'),
             'register': t('register-wise', 'by register')}.get(spec['group'])
    if group:
        parts.append(group)
    if spec['stages']:
        parts.append(', '.join(spec['stages']))
    if spec['period'] != 'all':
        parts.append(period_label(spec))
    return ' · '.join(parts)[:80]


def period_label(spec):
    p = spec['period']
    if p == 'custom':
        a, b = spec.get('from'), spec.get('to')
        if a and b:
            return f'{fdate(a)} – {fdate(b)}'
        return t(f'{fdate(a)} se', f'from {fdate(a)}') if a else t(f'{fdate(b)} tak', f'until {fdate(b)}')
    return {'all': t('shuru se ab tak', 'all time'), 'today': t('aaj', 'today'), 'yesterday': t('kal', 'yesterday'),
            'this_week': t('is hafte', 'this week'), 'last_week': t('pichle hafte', 'last week'),
            'this_month': t('is mahine', 'this month'), 'last_month': t('pichle mahine', 'last month'),
            'this_year': t('is saal', 'this year'), 'last_year': t('pichle saal', 'last year')}[p]


def fdate(iso):
    d = datetime.date.fromisoformat(iso)
    return f'{d.day} {MONTH_ABBR[d.month - 1]} {d.year}'


def date_range(spec, today):
    """(from, to) ISO dates, either end None when open."""
    p = spec['period']
    if p == 'custom':
        return spec.get('from'), spec.get('to')
    if p == 'all':
        return None, None
    if p in ('today', 'yesterday'):
        d = today - datetime.timedelta(days=0 if p == 'today' else 1)
        return d.isoformat(), d.isoformat()
    if p in ('this_week', 'last_week'):
        start = today - datetime.timedelta(days=today.weekday() + (7 if p == 'last_week' else 0))
        return start.isoformat(), (start + datetime.timedelta(days=6)).isoformat()
    if p in ('this_month', 'last_month'):
        y, m = today.year, today.month
        if p == 'last_month':
            y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        nxt = datetime.date(y + (m == 12), 1 if m == 12 else m + 1, 1)
        return datetime.date(y, m, 1).isoformat(), (nxt - datetime.timedelta(days=1)).isoformat()
    y = today.year - (p == 'last_year')
    return f'{y}-01-01', f'{y}-12-31'


# ---------------------------------------------------------------- reading a row
def row_stage(row):
    """('Foundation', 'Raft') from the note "Stage: Foundation - Raft", else None."""
    m = STAGE_NOTE.search(str(row.get('note') or ''))
    if not m:
        return None
    first = m.group(1).split('+')[0].strip()
    stage, _, sub = first.partition(' - ')
    stage, sub = stage.strip(), sub.strip()
    return (stage, sub or stage) if stage else None


def row_item(row):
    item = W.norm_item(row.get('subcategory'))
    if item:
        return item
    for w in re.findall(r'[a-z]+', str(row.get('description') or '').casefold()):
        item = W.norm_item(w)
        if item:
            return item
    return None


def row_person(row):
    """The name in a labour line "Baber — Excavation" (the way the Books Assistant writes labour)."""
    desc = str(row.get('description') or '')
    if ' — ' in desc:
        return desc.split(' — ', 1)[0].strip() or None
    return None


def _matches(row, spec, lo, hi):
    if row.get('direction', 'expense') != 'expense':
        return False
    d = str(row.get('date') or '')
    if (lo and d < lo) or (hi and d > hi):
        return False
    if spec['categories'] and str(row.get('category') or '').casefold() not in {c.casefold() for c in spec['categories']}:
        return False
    if spec['subcategories'] and str(row.get('subcategory') or '').casefold() not in {c.casefold() for c in spec['subcategories']}:
        return False
    if spec['items'] and row_item(row) not in spec['items']:
        return False
    if spec['stages']:
        st = row_stage(row)
        names = {s.casefold() for s in spec['stages']}
        if not st or not (st[0].casefold() in names or st[1].casefold() in names):
            return False
    if spec['words']:
        hay = ' '.join(str(row.get(k) or '') for k in ('description', 'subcategory', 'category', 'note', 'voucher')).casefold()
        if not all(w in hay for w in spec['words']):
            return False
    return True


def _key(row, group, register):
    """(sort key, label) of the group this row falls in."""
    if group == 'category':
        v = str(row.get('category') or '') or t('Bina category', 'No category')
        return v.casefold(), v
    if group == 'subcategory':
        v = str(row.get('subcategory') or '') or t('Bina sub-category', 'No sub-category')
        return v.casefold(), v
    if group == 'item':
        v = row_item(row)
        return (v.casefold(), v) if v else ('~', t('Koi aur', 'Other'))
    if group == 'stage':
        st = row_stage(row)
        return (f'{st[0]} - {st[1]}'.casefold(), st[1]) if st else ('~', t('Kisi stage par nahi', 'On no stage'))
    if group == 'person':
        v = row_person(row)
        return (v.casefold(), v) if v else ('~', t('Koi naam nahi', 'No name'))
    if group == 'register':
        return register.casefold(), register
    d = datetime.date.fromisoformat(str(row.get('date'))[:10])
    if group == 'month':
        return d.strftime('%Y-%m'), f'{MONTH_ABBR[d.month - 1]} {d.year}'
    if group == 'week':
        start = d - datetime.timedelta(days=d.weekday())
        return start.isoformat(), t(f'Hafta {fdate(start.isoformat())}', f'Week of {fdate(start.isoformat())}')
    return d.isoformat(), fdate(d.isoformat())


def num(x):
    """Quantities to 3 decimals, the same on this PC and the phone."""
    v = math.floor(float(x or 0) * 1000 + 0.5)   # half up, as Math.round on the phone
    return v / 1000 if v % 1000 else v // 1000


# ---------------------------------------------------------------- the page
def compute(spec, ledgers, rows_for, today, stages_for=None):
    """The page. ledgers: [{id, name, type}]; rows_for(lid) -> register rows (sync.ledger_rows shape);
    stages_for(lid) -> Construction Stock report rows, or None where the stage report is not on this device.
    Words on the page are in the language the page was asked in (spec lang)."""
    spec = normalize(spec)
    with W.speaking(spec['lang']):
        return _compute(spec, ledgers, rows_for, today, stages_for)


def _compute(spec, ledgers, rows_for, today, stages_for):
    lo, hi = date_range(spec, today)
    chosen = [l for l in ledgers if not spec['ledgers'] or l['id'] in spec['ledgers']]
    page = {'title': spec['title'], 'spec': spec, 'period': period_label(spec), 'from': lo, 'to': hi,
            'measure': spec['measure'], 'registers': [l['name'] for l in chosen], 'groups': [], 'entries': [],
            'more_entries': 0, 'notes': [], 'total': {'value': 0, 'count': 0, 'unit': ''}}
    if spec['ledgers'] and len(chosen) < len(spec['ledgers']):
        page['notes'].append(t('Is page ka koi register ab nahi raha.', 'A register of this page no longer exists.'))
    if spec['source'] == 'stages':
        return _stages_page(page, spec, chosen, stages_for)
    groups, entries, units = {}, [], set()
    count = total = 0
    paid = 0   # rate pages: the rupees behind the quantity (rate = rupees / quantity)
    for led in chosen:
        for row in rows_for(led['id']):
            if not _matches(row, spec, lo, hi):
                continue
            amount = int(row.get('amount') or 0)
            qty = float(row.get('qty') or 0)
            unit = str(row.get('unit') or '')
            if spec['measure'] == 'rate' and qty <= 0:
                continue   # a rate needs a quantity
            value = amount if spec['measure'] == 'amount' else qty if spec['measure'] in ('qty', 'rate') else 1
            if spec['measure'] in ('qty', 'rate'):
                units.add(unit.casefold())
            count += 1
            total += value
            paid += amount
            if spec['group'] != 'none':
                key, label = _key(row, spec['group'], led['name'])
                if spec['measure'] in ('qty', 'rate'):
                    key, label = (key, unit.casefold()), (label, unit)
                g = groups.setdefault(key, {'label': label if isinstance(label, str) else label[0],
                                            'unit': unit if spec['measure'] in ('qty', 'rate') else '', 'value': 0, 'count': 0,
                                            'sort': key, 'paid': 0})
                g['value'] += value
                g['count'] += 1
                g['paid'] += amount
            entries.append({'date': row.get('date'), 'register': led['name'], 'description': row.get('description') or '',
                            'category': row.get('category') or '', 'subcategory': row.get('subcategory') or '',
                            'qty': num(qty), 'unit': unit, 'amount': amount, 'phone': bool(row.get('origin') == 'phone'
                                                                                         and not row.get('confirmed'))})
    page['total'] = {'value': num(total) if spec['measure'] == 'qty' else total, 'count': count,
                     'unit': next(iter(units)) if len(units) == 1 else ''}
    if spec['measure'] == 'rate':
        page['total'].update(value=rate_of(paid, total), qty=num(total), amount=paid)
    if spec['measure'] in ('qty', 'rate') and len(units) > 1:
        page['total']['value'] = None
        page['notes'].append(t('In entries ki units alag alag hain, is liye kul miqdar nahi jori. Har unit alag dikhayi hai.',
                               'These entries use different units, so no single total is shown. Each unit is shown on its own.'))
    for g in groups.values():
        if spec['measure'] == 'rate':
            g['qty'], g['amount'], g['value'] = num(g['value']), g['paid'], rate_of(g['paid'], g['value'])
        g.pop('paid')
    out = sorted(groups.values(), key=_group_order(spec))
    for g in out:
        g['value'] = num(g['value']) if spec['measure'] == 'qty' else g['value']
        g.pop('sort')
    if spec['top'] and len(out) > spec['top']:
        page['notes'].append(t(f'Sirf upar ke {spec["top"]} dikhaye; kul {len(out)} hain.',
                               f'Showing the top {spec["top"]} of {len(out)}.'))
        out = out[:spec['top']]
    page['groups'] = out
    entries.sort(key=lambda e: (str(e['date']), e['description']), reverse=True)
    if spec['entries'] or spec['group'] == 'none':
        page['entries'] = entries[:MAX_ENTRIES]
        page['more_entries'] = max(0, len(entries) - MAX_ENTRIES)
    if not count:
        page['notes'].append(t('Is page ke liye koi entry nahi mili.', 'No entries match this page.'))
    if spec['group'] == 'stage' and any(g['label'] == t('Kisi stage par nahi', 'On no stage') for g in out):
        page['notes'].append(t('Register mein stage sirf un entries par likha hota hai jo Books Assistant ne ya note mein '
                               '“Stage:” ke saath likhi gayi hon.',
                               'The register knows the stage only for entries the Books Assistant wrote or with '
                               '“Stage:” in the note.'))
    return page


def rate_of(paid, qty):
    """Rupees per unit to 2 decimals, half up, the same on this PC and the phone."""
    if not qty:
        return None
    v = math.floor(float(paid) * 100 / float(qty) + 0.5)
    return v / 100 if v % 100 else v // 100


def _group_order(spec):
    if spec['group'] in ('month', 'week', 'day'):
        return lambda g: g['sort']
    if spec['measure'] == 'rate':   # lowest rate first: the cheaper supplier on top
        return lambda g: (g['value'], g['label'].casefold())
    return lambda g: (-g['value'], g['label'].casefold())


KIND_PART = {'issue': 'Stock issued', 'direct': 'Direct material', 'labour': 'Labour', 'transport': 'Transport',
             'service': 'Services'}


def _line_cost(line):
    """The known money of one stage line, the way the stage report counts it (unpriced: the priced parts only)."""
    if line.get('cost') is not None:
        return int(line['cost']), False
    return int(sum(part.get('cost') or 0 for part in line.get('parts') or ())), True


def _stages_page(page, spec, chosen, stages_for):
    plots = [l for l in chosen if l.get('type') == 'plot']
    if not plots:
        page['notes'].append(t('Stage ka hisaab sirf Plot register mein hota hai.', 'Stage figures exist only in Plot registers.'))
        return page
    if stages_for is None:
        page['notes'].append(t('Stage ka hisaab computer par Construction Stock se aata hai.',
                               'Stage figures come from Construction Stock on the computer.'))
        return page
    lo, hi = page['from'], page['to']
    names = {s.casefold() for s in spec['stages']}
    groups, unpriced = {}, 0
    for led in plots:
        for r in stages_for(led['id']) or []:
            if names and r['stage'].casefold() not in names and r['substage'].casefold() not in names:
                continue
            for line in r.get('lines') or []:
                d = str(line.get('date') or '')
                if (lo and d < lo) or (hi and d > hi):
                    continue
                item = W.norm_item(line.get('item')) or line.get('item')
                if spec['items'] and item not in spec['items']:
                    continue
                cost, partial = _line_cost(line)
                unit = str(line.get('unit') or '') if spec['items'] else ''
                key = (r['stage'].casefold(), r['substage'].casefold(), unit.casefold())
                g = groups.setdefault(key, {'label': r['substage'], 'stage': r['stage'], 'unit': unit, 'value': 0,
                                            'qty': 0, 'amount': 0, 'count': 0, 'parts': {b: 0 for b in BREAKDOWN}})
                g['qty'] += float(line.get('quantity') or 0)
                g['amount'] += cost
                g['count'] += 1
                g['parts'][KIND_PART.get(line.get('kind'), 'Services')] += cost
                unpriced += partial
    out = sorted(groups.values(), key=lambda g: (-(g['qty'] if spec['measure'] == 'qty' else g['amount']),
                                                 g['label'].casefold()))
    for g in out:
        g['qty'] = num(g['qty'])
        g['value'] = g['qty'] if spec['measure'] == 'qty' else g['amount']
        if not spec['items']:
            g.pop('qty')
    units = {g['unit'].casefold() for g in out}
    total = sum(g['value'] for g in out)
    page['total'] = {'value': num(total) if spec['measure'] == 'qty' else total, 'count': sum(g['count'] for g in out),
                     'unit': out[0]['unit'] if len(units) == 1 and out else '',
                     'amount': sum(g['amount'] for g in out)}
    if spec['measure'] == 'qty' and len(units) > 1:
        page['total']['value'] = None
    if spec['top'] and len(out) > spec['top']:
        out = out[:spec['top']]
    page['groups'] = out
    page['stage_report'] = True
    if unpriced:
        page['notes'].append(t(f'{unpriced} stage line(s) ki poori qeemat abhi nahi likhi; kul mein sirf likhi hui raqam hai.',
                               f'{unpriced} stage line(s) have no full price yet; only the priced part is in the total.'))
    if not out:
        page['notes'].append(t('Construction Stock mein is ke liye abhi kuch nahi likha.',
                               'Construction Stock has nothing recorded for this yet.'))
    page['notes'].append(t('Ye figures Construction Stock ki stage report se hain: stage par lagaya gaya stock, '
                           'mazdoori aur seedha saman.',
                           'These figures are from the Construction Stock stage report: stock used on the stage, '
                           'labour and direct material.'))
    return page


# ---------------------------------------------------------------- words -> spec (the built-in rules)
GROUP_WORDS = {
    'stage': {'stage', 'stages', 'stagewise', 'marhala', 'marhalay', 'marahil', 'phase'},
    'month': {'mahine', 'mahina', 'mahinay', 'maheene', 'maheena', 'month', 'months', 'monthly', 'mahana'},
    'week': {'hafte', 'hafta', 'haftay', 'week', 'weeks', 'weekly'},
    'day': {'din', 'roz', 'rozana', 'day', 'days', 'daily'},
    'category': {'category', 'categories', 'qisam', 'kisam', 'categorywise'},
    'subcategory': {'subcategory', 'subcategories', 'sub'},
    'item': {'item', 'items', 'cheez', 'cheezein', 'cheezon', 'saman', 'samaan', 'material', 'materials'},
    'person': {'person', 'people', 'shakhs', 'log', 'logon', 'naam', 'contractor', 'contractors', 'theekedar',
               'thekedar', 'who', 'kisko', 'kis', 'supplier', 'suppliers', 'dukan', 'dukandar', 'vendor', 'vendors'},
    'register': {'register', 'registers', 'plots', 'khata', 'khatay'},
}
WISE = {'wise', 'by', 'per', 'har', 'hr', 'har', 'each', 'every', 'mutabiq', 'hisaab', 'hisab'}
THIS = {'is', 'iss', 'this', 'current', 'yeh', 'ye', 'abhi'}
LAST = {'pichle', 'pichla', 'pichli', 'pichlay', 'pichhle', 'pechle', 'last', 'previous', 'guzishta', 'pichly'}
YEAR = {'saal', 'sal', 'year', 'baras'}
QTY_WORDS = {'quantity', 'qty', 'miqdar', 'kitni', 'kitne', 'bori', 'boriyan', 'bags', 'bag', 'kg', 'ton', 'tons',
             'dumper', 'trolley', 'laga', 'lagi', 'lage', 'used', 'istemal', 'consumed', 'lagaya'}
COUNT_WORDS = {'entries', 'entry', 'count', 'dafa', 'martaba', 'times', 'ginti'}
RATE_WORDS = {'rate', 'rates', 'bhao', 'bhaao', 'bhav', 'bhaav', 'ausat', 'average', 'avg'}
CHART_WORDS = {'chart', 'graph', 'grafh', 'graf', 'bar', 'bars', 'diagram'}
LIST_WORDS = {'list', 'entries', 'tafseel', 'detail', 'details', 'sab', 'saari', 'sari', 'all'}
TOP = {'top', 'zyada', 'ziada', 'zyadah', 'biggest', 'largest'}
MONEY_WORDS = {'kharcha', 'kharch', 'kharchay', 'kharche', 'cost', 'rupay', 'rupees', 'rs', 'paisa', 'paise', 'paisay',
               'raqam', 'amount', 'spent', 'spending', 'lagat', 'qeemat', 'price'}
STOP = (MONEY_WORDS | WISE | THIS | LAST | YEAR | QTY_WORDS | COUNT_WORDS | RATE_WORDS | CHART_WORDS | LIST_WORDS | TOP |
        {'ka', 'ki', 'ke', 'ko', 'se', 'pe', 'py', 'par', 'mein', 'mn', 'me', 'aur', 'or', 'and', 'the', 'of', 'for',
         'in', 'on', 'to', 'show', 'dikhao', 'dikhaao', 'batao', 'btao', 'bataen', 'page', 'banao', 'bnao', 'chahiye',
         'kya', 'kitna', 'kitni', 'kitne', 'hai', 'hain', 'tha', 'thi', 'hua', 'hue', 'hui', 'wala', 'wali', 'wale',
         'diye', 'diya', 'paid', 'aaya', 'aayi', 'aaye', 'ayi', 'aya', 'kharida', 'kharidi', 'kharide', 'bought',
         'tak', 'until', 'from', 'since', 'aaj', 'kal', 'today', 'yesterday', 'my', 'mera', 'meri', 'mere', 'all',
         'total', 'kul', 'sab', 'what', 'how', 'much', 'many', 'spend', 'pay', 'payments', 'payment', 'entries'})


def words_of(text):
    return re.findall(r'[a-z]+|\d+', str(text or '').casefold().replace('-', ' '))


def from_words(text, today, known=None, context_ledger=None):
    """The built-in rules: a spec from the owner's words. known: {'ledgers': [{id,name,type}], 'categories': [...],
    'subcategories': [...], 'stages': [(stage, substage)], 'people': [...]} from the books on this device."""
    known = known or {}
    raw = str(text or '')
    words = words_of(raw)
    ws = set(words)
    spec = {'source': 'register', 'period': 'all', 'group': 'none', 'measure': 'amount', 'items': [], 'categories': [],
            'subcategories': [], 'stages': [], 'words': [], 'ledgers': []}
    # quoted words: "cement wala" -> look for these words in the entries
    spec['words'] = [q.strip().casefold() for q in re.findall(r'["“”]([^"“”]{2,40})["“”]', raw) if q.strip()]
    # period
    spec.update(_period(words, today))
    used = set()
    # group: "stage-wise", "har mahine", "category wise", "by month"
    for i, w in enumerate(words):
        for group, vocab in GROUP_WORDS.items():
            if w not in vocab:
                continue
            prev = words[i - 1] if i else ''
            nxt = words[i + 1] if i + 1 < len(words) else ''
            if group in ('month', 'week', 'day') and (prev in THIS or prev in LAST):
                continue   # "is mahine" is the period, not "by month"
            if group == 'person' and w in ('kis', 'kisko', 'who') and nxt not in WISE and prev not in WISE:
                if w == 'kis' and nxt not in ('ko', 'kisko'):
                    continue
            if group in ('month', 'week', 'day', 'subcategory') and prev not in WISE and nxt not in WISE and \
                    w not in ('monthly', 'weekly', 'daily', 'mahana', 'rozana'):
                continue
            if spec['group'] == 'none' or (prev in WISE or nxt in WISE):
                spec['group'] = group
                used.add(i)
    # registers named in the words, else the register the page was started from
    lowered = ' ' + ' '.join(words) + ' '
    taken = set()
    for led in known.get('ledgers') or []:
        name = ' '.join(words_of(led['name']))
        if name and ' ' + name + ' ' in lowered:
            spec['ledgers'].append(led['id'])
            taken.update(name.split())
    if not spec['ledgers'] and context_ledger:
        spec['ledgers'] = [context_ledger]
    plots = [l for l in known.get('ledgers') or [] if l.get('type') == 'plot' and
             (not spec['ledgers'] or l['id'] in spec['ledgers'])]
    # items, categories, sub-categories, stages and people the books know
    for w in words:
        item = W.norm_item(w)
        if item:
            taken.add(w)
            if item not in spec['items']:
                spec['items'].append(item)
    for name in known.get('categories') or []:
        if ' ' + ' '.join(words_of(name)) + ' ' in lowered and name not in spec['categories'] and not W.norm_item(name):
            spec['categories'].append(name)
            taken.update(words_of(name))
    for name in known.get('subcategories') or []:
        if W.norm_item(name):
            continue   # items are matched above, whatever the sub-category is called
        if ' ' + ' '.join(words_of(name)) + ' ' in lowered and name not in spec['subcategories'] and \
                name not in spec['categories']:
            spec['subcategories'].append(name)
            taken.update(words_of(name))
    if plots:   # stage names mean something only in a Plot ("bijli" is also the Electrical stage)
        pairs = [tuple(p) for p in known.get('stages') or []]
        for w in words:
            if w in GROUP_WORDS['stage']:
                continue
            pair = W.stage_for(w, pairs)
            if pair and pair in pairs:   # only stages this Plot has ("bijli" is not a stage until Electrical work is recorded)
                taken.add(w)
                if pair[1] not in spec['stages']:
                    spec['stages'].append(pair[1])
    for person in known.get('people') or []:
        p = person.casefold()
        if p in ws and p not in spec['words']:
            spec['words'].append(p)
            taken.add(p)
    # other words that are in the entries' descriptions: "bijli bill" finds the "Bijli bill" entries
    vocab = set(known.get('words') or ())
    for w in words:
        if w in vocab and w not in taken and w not in STOP and not w.isdigit() and w not in spec['words'] and \
                not any(w in v for v in GROUP_WORDS.values()):
            spec['words'].append(w)
    # what to measure
    if ws & COUNT_WORDS and not ws & {'list', 'tafseel', 'detail', 'details'} and ({'kitni', 'kitne', 'how', 'count'} & ws):
        spec['measure'] = 'count'
    elif spec['items'] and ws & RATE_WORDS:
        spec['measure'] = 'rate'   # "cement ka rate mahine-wise": rupees per bag in each month
    elif spec['items'] and ws & QTY_WORDS and not ws & MONEY_WORDS:
        spec['measure'] = 'qty'
    # stage pages on the computer come from Construction Stock (stage cost, material used on each stage)
    if (spec['group'] == 'stage' or spec['stages']) and plots and not spec['categories'] and spec['measure'] != 'rate' and \
            not spec['subcategories'] and not spec['words'] and spec['group'] in ('stage', 'none'):
        spec['source'] = 'stages'
        spec['group'] = 'stage'
        if spec['items'] and spec['measure'] == 'amount' and not ws & MONEY_WORDS:
            spec['measure'] = 'qty'   # "cement ka stage-wise hisaab": how much went on each stage (with its cost)
    # top 5
    for i, w in enumerate(words):
        if w in TOP:
            n = next((int(x) for x in words[max(0, i - 2):i + 3] if x.isdigit() and 0 < int(x) <= 50), 0)
            if n:
                spec['top'] = n
    spec['chart'] = spec['group'] != 'none'
    spec['entries'] = spec['group'] == 'none' or bool(ws & {'list', 'tafseel', 'detail', 'details'})
    return normalize(spec)


def _period(words, today):
    ws = set(words)
    for i, w in enumerate(words):
        prev = words[i - 1] if i else ''
        if w in ('aaj', 'today'):
            return {'period': 'today'}
        if w in ('yesterday',) or (w == 'kal' and not ws & {'se', 'tak'}):
            return {'period': 'yesterday'}
        if w in GROUP_WORDS['week'] and (prev in THIS or prev in LAST):
            return {'period': 'last_week' if prev in LAST else 'this_week'}
        if w in GROUP_WORDS['month'] and (prev in THIS or prev in LAST):
            return {'period': 'last_month' if prev in LAST else 'this_month'}
        if w in YEAR and (prev in THIS or prev in LAST):
            return {'period': 'last_year' if prev in LAST else 'this_year'}
    # a month by name: "november ka", "nov 2026"
    for i, w in enumerate(words):
        m = W.MONTHS.get(w)
        if not m:
            continue
        nxt = words[i + 1] if i + 1 < len(words) else ''
        if i and words[i - 1].isdigit() and int(words[i - 1]) <= 31:
            continue   # "2 nov" is a day; handled by the range below when there is one
        year = int(nxt) if nxt.isdigit() and 2000 <= int(nxt) <= 2100 else today.year - (m > today.month)
        last = (datetime.date(year + (m == 12), 1 if m == 12 else m + 1, 1) - datetime.timedelta(days=1)).isoformat()
        return {'period': 'custom', 'from': f'{year}-{m:02d}-01', 'to': last}
    # "1 nov se 15 nov tak", "from 1 nov to 15 nov", "5 nov se"
    days = []
    for i, w in enumerate(words[:-1]):
        m = W.MONTHS.get(words[i + 1])
        if w.isdigit() and m and 1 <= int(w) <= 31:
            year = today.year - (m > today.month)
            try:
                days.append((i, datetime.date(year, m, int(w)).isoformat()))
            except ValueError:
                pass
    if days:
        first_i, first = days[0]
        after = set(words[first_i + 2:first_i + 4])
        if len(days) > 1:
            return {'period': 'custom', 'from': min(first, days[1][1]), 'to': max(first, days[1][1])}
        if after & {'tak', 'until', 'till'} or (first_i and words[first_i - 1] in ('until', 'till')):
            return {'period': 'custom', 'to': first}
        if after & {'se', 'since'} or (first_i and words[first_i - 1] in ('from', 'since')):
            return {'period': 'custom', 'from': first}
        return {'period': 'custom', 'from': first, 'to': first}
    return {'period': 'all'}


def known_from(ledgers, rows_for, stages=()):
    """What the rules may match against: names that are already in the books on this device."""
    cats, subs, people, vocab = {}, {}, {}, set()
    pairs = [tuple(p) for p in stages]
    for led in ledgers:
        for r in rows_for(led['id']):
            st = row_stage(r) if led.get('type') == 'plot' else None
            if st and st not in pairs:
                pairs.append(st)
            vocab.update(w for w in words_of(r.get('description')) if len(w) >= 3 and not w.isdigit())
            for bag, value in ((cats, r.get('category')), (subs, r.get('subcategory')), (people, row_person(r))):
                v = str(value or '').strip()
                if v and len(v) <= 60:
                    bag.setdefault(v.casefold(), v)
    single = [p for p in people.values() if ' ' not in p and len(p) >= 3]
    return {'ledgers': [{'id': l['id'], 'name': l['name'], 'type': l.get('type')} for l in ledgers],
            'categories': sorted(cats.values(), key=str.casefold), 'subcategories': sorted(subs.values(), key=str.casefold),
            'stages': pairs, 'people': sorted(single, key=str.casefold), 'words': sorted(vocab)}


# ---------------------------------------------------------------- saved pages (this PC's books, app_meta)
META_KEY = 'my_pages'


def saved(c):
    row = c.execute('SELECT value FROM app_meta WHERE key=?', (META_KEY,)).fetchone()
    try:
        items = json.loads(row[0]) if row and row[0] else []
    except ValueError:
        items = []
    out = []
    for p in items if isinstance(items, list) else []:
        if isinstance(p, dict) and re.fullmatch(r'[0-9a-f]{32}', str(p.get('id') or '')):
            out.append({'id': p['id'], 'spec': normalize(p.get('spec')), 'created_at': p.get('created_at'),
                        'updated_at': p.get('updated_at')})
    return out


def _write(c, items):
    c.execute('INSERT INTO app_meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
              (META_KEY, json.dumps(items, ensure_ascii=False)))


def save(c, spec, page_id=None, now=None):
    """Save a new page, or replace a saved one (page_id). Returns the saved page."""
    spec = normalize(spec)
    now = now or datetime.datetime.now().isoformat(timespec='seconds')
    items = saved(c)
    if page_id:
        hit = next((p for p in items if p['id'] == page_id), None)
        if not hit:
            raise LookupError(t('Ye page nahi mila.', 'That page was not found.'))
        hit.update(spec=spec, updated_at=now)
    else:
        if len(items) >= MAX_PAGES:
            raise ValueError(t(f'Zyada se zyada {MAX_PAGES} pages save ho sakte hain. Koi purana page hatayein.',
                               f'At most {MAX_PAGES} pages can be saved. Remove an old page first.'))
        hit = {'id': uuid.uuid4().hex, 'spec': spec, 'created_at': now, 'updated_at': now}
        items.append(hit)
    _write(c, items)
    return hit


def remove(c, page_id):
    items = saved(c)
    left = [p for p in items if p['id'] != page_id]
    if len(left) == len(items):
        raise LookupError(t('Ye page nahi mila.', 'That page was not found.'))
    _write(c, left)
    return left


def move(c, page_id, step):
    items = saved(c)
    i = next((n for n, p in enumerate(items) if p['id'] == page_id), None)
    if i is None:
        raise LookupError(t('Ye page nahi mila.', 'That page was not found.'))
    j = max(0, min(len(items) - 1, i + (1 if step > 0 else -1)))
    items[i], items[j] = items[j], items[i]
    _write(c, items)
    return items


# ---------------------------------------------------------------- glue for app.py and the phone sync
class Service:
    """connection() opens the books; cloud/server: the AI the owner turned on (Books Assistant settings)."""

    def __init__(self, connection, cloud=None, server=lambda: None, today=lambda: datetime.date.today(), ai_call=None):
        self.connection, self.cloud, self.server, self.today, self.ai_call = connection, cloud, server, today, ai_call

    @staticmethod
    def _books(c):
        import construction_stock as cs
        import sync
        ledgers = [{'id': r['id'], 'name': r['name'], 'type': r['type']}
                   for r in c.execute('SELECT id,name,type FROM ledgers ORDER BY created_at,id')]
        rows, stock = {}, {}

        def rows_for(lid):
            if lid not in rows:
                rows[lid] = sync.ledger_rows(c, lid, {})
            return rows[lid]

        def stages_for(lid):
            if lid not in stock:
                stock[lid] = cs.state(c, lid)['report']
            return stock[lid]
        return ledgers, rows_for, stages_for

    def _known(self, c, ledgers, rows_for, stages_for):
        pairs = []
        for led in ledgers:
            if led['type'] == 'plot':
                for r in stages_for(led['id']):
                    if (r['stage'], r['substage']) not in pairs:
                        pairs.append((r['stage'], r['substage']))
        return known_from(ledgers, rows_for, pairs)

    def preview(self, text, ledger=None, lang=None):
        text = str(text or '').strip()[:500]
        if not text:
            raise ValueError(t('Likhein ke kya dekhna hai.', 'Write what you want to see.'))
        lang = lang if lang in ('ur', 'en') else (W.language_of(text) or W.LANG.get())
        today = self.today()
        with W.speaking(lang), self.connection() as c:
            ledgers, rows_for, stages_for = self._books(c)
            if ledger and ledger not in {l['id'] for l in ledgers}:
                ledger = None
            known = self._known(c, ledgers, rows_for, stages_for)
            spec = from_words(text, today, known, ledger)
            via, note, via_ai = t('app ke qaide', 'the app rules'), None, None
            server = self.server() if self.server else None
            try:
                import pages_ai
                ai_spec, ai_via = pages_ai.understand(self.cloud, server, text, today, known, spec, self.ai_call)
                if ai_spec:
                    spec, via, via_ai = ai_spec, ai_via, ai_via
            except Exception as e:   # any AI trouble: the rules' page stands, and the owner is told why
                note = t(f'AI se jawab nahi mila ({e}). Ye page app ke qaidon se bana.',
                         f'The AI did not answer ({e}). This page was made by the app rules.')
            spec['lang'] = lang
            spec = normalize({**spec, 'title': spec.get('title')})
            page = compute(spec, ledgers, rows_for, today, stages_for)
        if note:
            page['notes'].insert(0, note)
        return {'spec': spec, 'page': page, 'via': via, 'by': 'ai' if via_ai else 'rules', 'ai_name': via_ai, 'request': text}

    def compute(self, spec, page_id=None):
        with self.connection() as c:
            ledgers, rows_for, stages_for = self._books(c)
            page = compute(spec, ledgers, rows_for, self.today(), stages_for)
        page['id'] = page_id
        return page

    def options(self):
        """Names the page editor offers (categories, stages, registers) from the books on this PC."""
        with self.connection() as c:
            ledgers, rows_for, stages_for = self._books(c)
            known = self._known(c, ledgers, rows_for, stages_for)
        return {'ledgers': known['ledgers'], 'categories': known['categories'], 'subcategories': known['subcategories'],
                'stages': sorted({sub for _, sub in known['stages']}, key=str.casefold), 'items': list(W.STOCK_ITEMS),
                'groups': list(GROUPS), 'periods': list(PERIODS), 'measures': list(MEASURES)}

    def list(self):
        with self.connection() as c:
            return [{'id': p['id'], 'title': p['spec']['title'], 'spec': p['spec'], 'updated_at': p['updated_at']}
                    for p in saved(c)]

    def open(self, page_id):
        with self.connection() as c:
            hit = next((p for p in saved(c) if p['id'] == page_id), None)
        if not hit:
            raise LookupError(t('Ye page nahi mila.', 'That page was not found.'))
        return self.compute(hit['spec'], page_id)

    def save(self, spec, page_id=None):
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            hit = save(c, spec, page_id)
        return {'id': hit['id'], 'title': hit['spec']['title'], 'spec': hit['spec'], 'pages': self.list()}

    def remove(self, page_id):
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            remove(c, page_id)
        return {'pages': self.list()}

    def move(self, page_id, step):
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            move(c, page_id, int(step or 0))
        return {'pages': self.list()}


def for_phone(c, today=None):
    """The saved pages for the phone (sync route pages_list). Register pages are worked out on the phone from its own
    copy; stage pages carry this PC's figures (the phone has no Construction Stock)."""
    today = today or datetime.date.today()
    items = saved(c)
    out, books = [], None
    for p in items:
        snap = None
        if p['spec']['source'] == 'stages':
            books = books or Service._books(c)
            snap = compute(p['spec'], *books[:2], today, books[2])
            snap['computed_at'] = datetime.datetime.now().isoformat(timespec='seconds')
        out.append({'id': p['id'], 'spec': p['spec'], 'updated_at': p['updated_at'], 'snapshot': snap})
    return {'pages': out}
