"""Ask KharchaBook: plain questions answered from the book itself (no AI model, read-only).

"steel", "cement november", "steel 1 nov se 20 nov", "plot 883 transport", "head wise",
"is mahine total", "ali ko kitna dena hai". The question is reduced to filters (item words,
period, register, intent); the figures always come from the saved entries. One answer per question.
"""
import calendar, datetime, html, json, re
from decimal import Decimal
from collections import defaultdict

import assist, store

MONTHS = {'jan': 1, 'january': 1, 'janwari': 1, 'feb': 2, 'february': 2, 'farwari': 2, 'mar': 3, 'march': 3, 'apr': 4, 'april': 4,
          'may': 5, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7, 'aug': 8, 'august': 8, 'sep': 9, 'sept': 9, 'september': 9,
          'oct': 10, 'october': 10, 'nov': 11, 'november': 11, 'dec': 12, 'december': 12}
# How months are written in Roman Urdu ("steel nawambar"). "mai" is not here: it usually means "in".
MONTHS.update({'janwary': 1, 'janvari': 1, 'farvari': 2, 'farwary': 2, 'farvary': 2, 'maarch': 3, 'aprail': 4, 'aprel': 4,
               'apreel': 4, 'joon': 6, 'joun': 6, 'julai': 7, 'jolai': 7, 'julaai': 7, 'agast': 8, 'agust': 8, 'agasat': 8,
               'sitambar': 9, 'situmber': 9, 'satambar': 9, 'septambar': 9, 'aktubar': 10, 'aktoobar': 10, 'aktobar': 10,
               'nawambar': 11, 'navambar': 11, 'novambar': 11, 'nawumber': 11, 'disambar': 12, 'dasambar': 12,
               'disumber': 12})
FILLER = set('''ka ki ke ko kitna kitni kitne kitnay hua hui huye hue laga lagi lage lagay pe par per mein me main mai ne tak total totals
kharcha kharch kharchay kharche expense expenses spent spend cost costs show dikhao dikha batao bata btao bta how much what is was were
the of on for in all sab saare sare sara saara kul entries entry list report wise hai hain tha thi thay kya kia abhi ab diya diye di
dia dye pay paid payment payments rs rupay rupees rupee please plz mujhe mujhy humne hum ne aur and or with ki-entries bataen bataiye
summary detail details'''.split())
# "Why / explain" words (2026-12-04): "is mahine kharcha itna zyada kyun hai" is the month's total, explained by the AI server.
FILLER |= set('''kyun kyu kiyon kyon why samjhao samjha samjhaen explain explained zyada ziada zyda itna itni itne itnay high spending
compare muqabla mukabla analysis analyse analyze khulasa summarise summarize gaya gayi gya raha rahi rahe mera meri mere my'''.split())
HEAD_WORDS = {'head', 'heads', 'category', 'categories', 'headwise', 'categorywise'}
PEOPLE_WORDS = {'people', 'log', 'logon', 'kis', 'kisko', 'kisne', 'who', 'whom', 'person', 'persons', 'contractor', 'contractors', 'supplier', 'suppliers', 'party', 'parties'}
OWED_WORDS = {'dena', 'dene', 'baqi', 'baki', 'owe', 'owed', 'udhaar', 'udhar', 'payable', 'payables', 'outstanding'}
PERIOD_WORDS = {'aaj', 'today', 'kal', 'yesterday', 'is', 'this', 'current', 'pichle', 'pichla', 'pichhle', 'last', 'previous',
                'mahine', 'mahina', 'month', 'saal', 'year', 'se', 'from', 'to', 'till', 'until', 'tak'}
# Same item, different spellings people actually type. Matching is substring-based like the register search.
SYNONYMS = [{'steel', 'sariya', 'sarya', 'saria', 'sarria'}, {'cement', 'siment'}, {'brick', 'eent', 'eenten'},
            {'labour', 'labor', 'mazdoor', 'mazdori', 'mazduri'}, {'electric', 'bijli'}, {'water', 'pani'},
            {'bowser', 'bouzer', 'bozer', 'tanker'}]
UNITS = ('bags', 'bag', 'boriyan', 'bori', 'kgs', 'kg', 'tons', 'ton', 'tonnes', 'tonne', 'cft', 'sft', 'rft', 'ft', 'feet', 'pcs', 'pc',
         'pieces', 'piece', 'nag', 'trolleys', 'trolley', 'trolly', 'trucks', 'truck', 'dumpers', 'dumper', 'loads', 'load', 'ltrs', 'ltr',
         'litres', 'litre', 'liters', 'liter', 'bundles', 'bundle', 'rolls', 'roll', 'coils', 'coil', 'boxes', 'box', 'dozen', 'packets',
         'packet', 'meters', 'meter', 'metres', 'metre', 'gaz', 'maunds', 'maund', 'mann', 'days', 'day', 'din',
         'bowsers', 'bowser', 'bouzers', 'bouzer', 'bozers', 'bozer', 'tankers', 'tanker', 'bricks', 'brick', 'eent')
_QTY = re.compile(r'(\d[\d,]*(?:\.\d+)?)\s*(' + '|'.join(UNITS) + r')\b', re.I)
_AT = re.compile(r'@\s*(?:rs\.?\s*)?(\d[\d,]*(?:\.\d+)?)', re.I)
_ISO_DAY = re.compile(r'(?<![\d/.\-])(20\d{2})-(\d{1,2})-(\d{1,2})(?![\d/\-]|\.\d)')
_DAY = re.compile(r'(?<![\d/.\-])(\d{1,2})([/\-.])(\d{1,2})(?:\2(\d{4}|\d{2}))?(?![\d/\-]|\.\d)')   # "2.5" alone is not a date
_RANGE = re.compile(r'(\d{1,2})[\s/\-.]*([a-z]{3,9}|\d{1,2})?[\s/\-.]*(\d{4})?\s*(?:se|to|till|until|-)\s*(\d{1,2})[\s/\-.]*([a-z]{3,9}|\d{1,2})?[\s/\-.]*(\d{4})?(?:\s*tak)?')

GLOSSARY = {
    'head': 'Head means the category of an expense, such as Material, Labour or Transport.',
}


def _num(s):
    try:
        return float(str(s).replace(',', ''))
    except ValueError:
        return None


def unit_name(u):
    u = str(u or '').strip().lower()
    for long, short in (('tonnes', 'ton'), ('tonne', 'ton'), ('tons', 'ton'), ('boriyan', 'bag'), ('bori', 'bag'), ('bags', 'bag'), ('kgs', 'kg'), ('trolly', 'trolley'),
                        ('litres', 'litre'), ('liters', 'litre'), ('liter', 'litre'), ('ltrs', 'litre'), ('ltr', 'litre'),
                        ('metres', 'meter'), ('metre', 'meter'), ('pieces', 'pc'), ('piece', 'pc'), ('pcs', 'pc'), ('maunds', 'maund'),
                        ('bowsers', 'bowser'), ('bouzers', 'bowser'), ('bouzer', 'bowser'), ('bozers', 'bowser'), ('bozer', 'bowser'),
                        ('tankers', 'bowser'), ('tanker', 'bowser'), ('bricks', 'brick'), ('eent', 'brick')):
        if u == long:
            return short
    if len(u) > 3 and u.endswith('s') and u[:-1] in UNITS:
        return u[:-1]
    return u


def _infer_unit(text):
    low = ' ' + str(text or '').lower() + ' '
    if re.search(r'\b(bouzer|bowser|bozer|tanker)s?\b', low):
        return 'bowser'
    if re.search(r'\b(bricks?|eent|eint)\b', low):
        return 'brick'
    if re.search(r'\b(cement|siment|semint)\b', low):
        return 'bag'
    if re.search(r'\b(rait|sand|crush|bajri|gravel|gera|gaira)\b', low):
        return 'dumper'
    if re.search(r'\b(steel|sariya|saria|sarya|rebar|binding wire|wire|taar)\b', low):
        return 'kg'
    return ''


def quantity(row):
    """(qty, unit) from the quantity field, else from the description ("GERA 3 DUMPER"); (None, '') if unknown."""
    q, u = row.get('qty'), (row.get('unit') or '').strip()
    if u:
        return float(q or 1), unit_name(u)
    desc = row.get('description') or ''
    m = _QTY.search(desc)
    if m:
        if q not in (None, '') and float(q) > 1:
            return float(q), unit_name(m.group(2))
        v = _num(m.group(1))
        if v:
            return v, unit_name(m.group(2))
    if q not in (None, '') and float(q) > 1:
        inferred = _infer_unit(f"{desc} {row.get('subcategory') or ''}")
        return float(q), inferred
    if re.search(r'\b(bouzer|bowser|bozer|tanker)s?\b', desc, re.I):
        return float(q or 1) if q not in (None, '') and float(q) > 0 else 1.0, 'bowser'
    return None, ''


def unit_price(row):
    """Price for one unit from the rate field or an "@1250" in the description."""
    if row.get('rate') not in (None, '') and float(row['rate']) > 0:
        basis = row.get('rate_basis')
        try:
            b = float(basis) if basis not in (None, '') and float(basis) > 0 else 1.0
        except (TypeError, ValueError):
            b = 1.0
        return float(row['rate']) / b
    m = _AT.search(row.get('description') or '')
    return _num(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# understanding the question
# ---------------------------------------------------------------------------
def _month_day(token):
    token = (token or '').lower()
    if token.isdigit():
        return int(token)
    return MONTHS.get(token) or MONTHS.get(token[:3])


def _date(y, m, d):
    try:
        return datetime.date(y, m, d)
    except (ValueError, TypeError):
        return None


def parse_period(q, today):
    """(from, to, label, consumed words) or None. Pakistan writes day/month/year."""
    s = q.lower()
    if re.search(r'\b(aaj|today)\b', s):
        return today, today, 'Today', {'aaj', 'today'}
    if re.search(r'\b(kal|yesterday)\b', s):
        d = today - datetime.timedelta(days=1)
        return d, d, 'Yesterday', {'kal', 'yesterday'}
    if re.search(r'\b(is|this|current)\s+(mahine|mahina|month)\b', s):
        return today.replace(day=1), today, 'This month', {'is', 'this', 'current', 'mahine', 'mahina', 'month'}
    if re.search(r'\b(pichle|pichla|pichhle|last|previous)\s+(mahine|mahina|month)\b', s):
        end = today.replace(day=1) - datetime.timedelta(days=1)
        return end.replace(day=1), end, end.strftime('%B %Y'), {'pichle', 'pichla', 'pichhle', 'last', 'previous', 'mahine', 'mahina', 'month'}
    if re.search(r'\b(is|this)\s+(saal|year)\b', s):
        return datetime.date(today.year, 1, 1), today, str(today.year), {'is', 'this', 'saal', 'year'}
    if re.search(r'\b(pichle|pichla|last|previous)\s+(saal|year)\b', s):
        y = today.year - 1
        return datetime.date(y, 1, 1), datetime.date(y, 12, 31), str(y), {'pichle', 'pichla', 'last', 'previous', 'saal', 'year'}
    m = _RANGE.search(s)
    if m and (m.group(2) or m.group(5)):
        d1, m1, y1, d2, m2, y2 = m.groups()
        mon2 = _month_day(m2) or _month_day(m1)
        mon1 = _month_day(m1) or mon2
        yr2 = int(y2) if y2 else (int(y1) if y1 else today.year)
        yr1 = int(y1) if y1 else yr2
        a, b = _date(yr1, mon1, int(d1)), _date(yr2, mon2, int(d2))
        if a and b and a <= b:
            words = set(re.findall(r'[a-z]+|\d+', m.group(0)))
            return a, b, f'{a.day} {a:%b %Y} – {b.day} {b:%b %Y}', words
    # One full date: "2026-11-12", "12-11-2026", "12.11.26", "12/11" (day first).
    one = _ISO_DAY.search(s)
    if one:
        d = _date(int(one.group(1)), int(one.group(2)), int(one.group(3)))
    else:
        one = _DAY.search(s)
        y = one and one.group(4) and int(one.group(4))
        d = one and (y or one.group(2) != '.') and _date((2000 + y if y < 100 else y) if y else today.year, int(one.group(3)), int(one.group(1)))
    if one and d:
        return d, d, f'{d.day} {d:%b %Y}', set(re.findall(r'\d+', one.group(0)))
    for w in re.findall(r'[a-z]+', s):
        mon = MONTHS.get(w)
        if mon:
            ym = re.search(r'\b' + w + r'\s*(\d{4})\b', s)
            y = int(ym.group(1)) if ym else (today.year if mon <= today.month else today.year - 1)
            last = calendar.monthrange(y, mon)[1]
            used = {w} | ({ym.group(1)} if ym else set())
            return datetime.date(y, mon, 1), datetime.date(y, mon, last), f'{calendar.month_name[mon]} {y}', used
    ym = re.search(r'\b(20\d{2})\b', s)
    if ym:
        y = int(ym.group(1))
        return datetime.date(y, 1, 1), datetime.date(y, 12, 31), str(y), {ym.group(1)}
    return None


def _date_numbers(words, period):
    """Numbers that belong to the date ("1 nov se 12 nov", "12 nov", "12/11", "2026-11-12") or are a
    quantity ("12 bags"), so they cannot pick a register such as "Plot 12". A number right after
    "plot" / "no" stays a register number."""
    used = {w for w in (period[3] if period else ()) if w.isdigit()}
    out = set()
    for i, w in enumerate(words):
        if not w.isdigit():
            continue
        before, after = words[i - 1] if i else '', words[i + 1] if i + 1 < len(words) else ''
        if before in ('plot', 'no', 'number', 'register'):
            continue
        if w in used or after in UNITS or (int(w) <= 31 and (before in MONTHS or after in MONTHS)):
            out.add(w)
    keep = {w for i, w in enumerate(words) if i and words[i - 1] in ('plot', 'no', 'number', 'register')}
    return out - keep


def _ledger_match(words, ledgers):
    """A register named in the question ("plot 883", "home"); only when it is unambiguous."""
    asked = set(words)
    best = []
    for l in ledgers:
        toks = [t for t in re.findall(r'[a-z]+|\d+', l['name'].lower()) if len(t) >= 3 or t.isdigit()]
        distinctive = [t for t in toks if t not in ('plot', 'register', 'sample', 'synthetic', 'the')]
        names = [t for t in distinctive if not t.isdigit()]
        nums = [t for t in distinctive if t.isdigit()]
        hit = [t for t in distinctive if t in asked]
        if (names and all(t in asked for t in names)) or any(t in asked for t in nums):
            best.append((len(hit), l, set(toks)))
    if not best:
        return None, set()
    best.sort(key=lambda x: -x[0])
    if len(best) > 1 and best[0][0] == best[1][0]:
        return None, set()
    return best[0][1], best[0][2]


def _stem(w):
    return w[:-1] if len(w) > 4 and w.endswith('s') and not w.endswith('ss') else w


def _alternatives(words):
    """Item words -> register-search string with synonyms as comma alternatives."""
    options = []
    for w in words:
        group = next((g for g in SYNONYMS if w in g or _stem(w) in g), None)
        options.append(sorted(group) if group else [_stem(w)])
    combos = [[]]
    for opts in options:
        combos = [c + [o] for c in combos for o in opts][:24]
    return ', '.join(' '.join(c) for c in combos)


def _ask_matcher(q):
    """Word-boundary matcher for Ask. The register search is intentionally substring-based,
    but Ask totals must not match "sand" inside "thousand" or "ali" inside another name."""
    q = re.sub(r'\s+', ' ', str(q or '').strip()).casefold()
    alts = [m.group(1).strip() for m in store.SEARCH_ALTERNATIVE.finditer(q) if m.group(1).strip()]
    if not alts:
        return lambda x: True

    def one(a):
        if re.fullmatch(store.AMOUNT_QUERY, a):
            amount = Decimal(re.sub(r'^rs\.?\s*', '', a).replace(',', ''))
            return lambda x, t: x.get('amount') is not None and Decimal(str(x['amount'])) == amount
        if a.startswith('voucher:'):
            voucher = a.removeprefix('voucher:').strip()
            return lambda x, t: str(x.get('voucher') or '').strip().casefold() == voucher
        words = a.split()
        return lambda x, t: all(re.search(r'(?<!\w)' + re.escape(w) + r's?(?!\w)', t) for w in words)

    tests = [one(a) for a in alts]

    def matches(x):
        text = ' '.join(str(x.get(k) or '') for k in ('description', 'category', 'subcategory', 'voucher', 'note'))
        text += ' ' + str((x.get('supplier') or {}).get('name') or '')
        return any(test(x, text.casefold()) for test in tests)

    return matches


def understand(question, ledgers, today=None):
    today = today or datetime.date.today()
    q = re.sub(r'\s+', ' ', str(question or '').strip())
    low = re.sub(r'\b(\d{1,2})(?:st|nd|rd|th)\b', r'\1', q.lower())    # "12th nov" is "12 nov"
    period = parse_period(low, today)
    words = re.findall(r'[a-z؀-ۿ]+|\d+', low)
    used = set(period[3]) if period else set()
    ledger, ledger_words = _ledger_match(set(words) - _date_numbers(words, period), ledgers)
    used |= ledger_words
    head = bool(set(words) & HEAD_WORDS) or 'head wise' in low or 'category wise' in low
    owed = bool(set(words) & OWED_WORDS)
    people = bool(set(words) & PEOPLE_WORDS) or 'paid to' in low
    item = [w for w in words if w not in used and w not in FILLER and w not in HEAD_WORDS and w not in OWED_WORDS and w not in PEOPLE_WORDS
            and w not in PERIOD_WORDS and not w.isdigit() and len(w) > 1]
    if ledger:
        item = [w for w in item if w not in ledger_words]
    return {'question': q, 'item_words': item, 'search': _alternatives(item) if item else '',
            'period': {'from': period[0].isoformat(), 'to': period[1].isoformat(), 'label': period[2]} if period else None,
            'ledger': {'id': ledger['id'], 'name': ledger['name']} if ledger else None,
            'kind': 'owed' if owed else 'people' if people and not item else 'heads' if head and not item else 'item' if item else 'total'}


# ---------------------------------------------------------------------------
# answering
# ---------------------------------------------------------------------------
def _rows(c, ledger_id=None, period=None):
    sql = ("SELECT e.*, l.name ledger, l.type ledger_type FROM expenses e JOIN ledgers l ON l.id=e.ledger_id WHERE 1=1")
    args = []
    if ledger_id:
        sql += ' AND e.ledger_id=?'; args.append(ledger_id)
    if period:
        sql += ' AND e.date>=? AND e.date<=?'; args += [period['from'], period['to']]
    rows = [dict(r) for r in c.execute(sql + ' ORDER BY e.date, e.created_at, e.rowid', args)]
    meta = {}
    for key, value in c.execute("SELECT key,value FROM app_meta WHERE key LIKE 'expense_note:%' OR key LIKE 'expense_supplier:%' OR key LIKE 'expense_rate_basis:%'"):
        meta[key] = value
    for r in rows:
        r['note'] = (json.loads(meta['expense_note:' + r['id']]) if 'expense_note:' + r['id'] in meta else '') or ''
        sup = meta.get('expense_supplier:' + r['id'])
        r['supplier'] = json.loads(sup) if sup else None
        rb = meta.get(store.RATE_BASIS_PREFIX + r['id'])
        r['rate_basis'] = json.loads(rb) if rb else None
    return rows


def _signed(r):
    return -r['amount'] if r.get('direction') == 'adjustment' else r['amount']


def _summary(rows):
    by_ledger, by_head, by_month = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0, defaultdict(int)]), defaultdict(int)
    qty_by_unit, rates = defaultdict(float), []
    for r in rows:
        a = _signed(r)
        by_ledger[(r['ledger_id'], r['ledger'])][0] += a; by_ledger[(r['ledger_id'], r['ledger'])][1] += 1
        h = by_head[r['category'] or 'Other']; h[0] += a; h[1] += 1
        h[2][assist.item_key(r['description']) or r['description'][:30].lower()] += a
        by_month[r['date'][:7]] += a
        q, u = quantity(r)
        if q and u and r.get('direction') != 'adjustment':
            qty_by_unit[u] += q
        p = unit_price(r)
        if p:
            rates.append({'date': r['date'], 'price': round(p, 2), 'unit': unit_name(quantity(r)[1] or r.get('unit')) or '',
                          'description': r['description'], 'ledger': r['ledger']})
    total = sum(_signed(r) for r in rows)
    heads = [{'head': k, 'amount': v[0], 'count': v[1], 'share': round(100 * v[0] / total, 1) if total else 0,
              'items': [{'item': i, 'amount': a} for i, a in sorted(v[2].items(), key=lambda kv: -kv[1])[:3]]}
             for k, v in sorted(by_head.items(), key=lambda kv: -kv[1][0])]
    return {
        'count': len(rows), 'amount': total,
        'first': rows[0]['date'] if rows else None, 'last': rows[-1]['date'] if rows else None,
        'by_ledger': [{'id': k[0], 'name': k[1], 'amount': v[0], 'count': v[1]} for k, v in sorted(by_ledger.items(), key=lambda kv: -kv[1][0])],
        'by_head': heads,
        'by_month': [{'month': k, 'amount': v} for k, v in sorted(by_month.items())],
        'quantities': [{'unit': u, 'qty': round(q, 3)} for u, q in sorted(qty_by_unit.items(), key=lambda kv: -kv[1])],
        'rates': rates[-12:],
    }


def _entry(r):
    q, u = quantity(r)
    return {'id': r['id'], 'ledger_id': r['ledger_id'], 'ledger': r['ledger'], 'date': r['date'], 'description': r['description'],
            'amount': _signed(r), 'category': r['category'], 'voucher': r.get('voucher') or '', 'qty': q, 'unit': u,
            'unit_price': unit_price(r)}


def answer(c, question, today=None):
    ledgers = [dict(r) for r in c.execute('SELECT id,name,type,opening FROM ledgers ORDER BY name')]
    u = understand(question, ledgers, today)
    out = {'understood': u, 'kind': u['kind'], 'explain': []}
    if not u['question']:
        return {**out, 'kind': 'empty', 'examples': EXAMPLES}
    if 'head' in u['question'].lower() or u['kind'] == 'heads':
        out['explain'].append(GLOSSARY['head'])
    rows = _rows(c, u['ledger']['id'] if u['ledger'] else None, u['period'])
    if u['kind'] == 'owed':
        return {**out, **_owed(c, u)}
    if u['kind'] == 'people':
        return {**out, **people(c, rows, u['ledger']['id'] if u['ledger'] else None)}
    if u['kind'] == 'item':
        match = _ask_matcher(u['search'])
        rows = [r for r in rows if match(r)]
    s = _summary(rows)
    out.update(s)
    out['entries'] = [_entry(r) for r in rows][-300:]
    out['truncated'] = max(0, len(rows) - 300)
    if not rows:
        out['kind'] = 'nothing'
        out['examples'] = EXAMPLES
    if u['ledger'] and not u['item_words'] and not u['period']:
        L = next(l for l in ledgers if l['id'] == u['ledger']['id'])
        if L['type'] == 'plot' and L['opening']:
            out['plot_price'] = L['opening']
    return out


def people(c, rows, ledger_id=None):
    """Who was paid how much ("Paid to" / supplier name), with agreed / paid / remaining where a
    contractor agreement exists for that name (only the register asked, when one is named)."""
    by = {}
    unnamed = 0
    for r in rows:
        name = ((r.get('supplier') or {}).get('name') or '').strip()
        if not name:
            unnamed += 1
            continue
        k = name.casefold()
        p = by.setdefault(k, {'name': name, 'amount': 0, 'count': 0, 'first': r['date'], 'last': r['date'], 'registers': set()})
        p['amount'] += _signed(r); p['count'] += 1; p['last'] = r['date']; p['registers'].add(r['ledger'])
    agreements = {}
    try:
        import project_file
        for l in c.execute("SELECT id FROM ledgers WHERE type='plot'" + (' AND id=?' if ledger_id else ''),
                           ((ledger_id,) if ledger_id else ())):
            for a in project_file.commitments(c, l['id'])['items']:
                v = (a.get('vendor') or '').strip().casefold()
                if v:
                    g = agreements.setdefault(v, {'agreed': 0, 'paid': 0})
                    g['agreed'] += int(a.get('agreed') or 0); g['paid'] += int(a.get('paid') or 0)
    except Exception:
        agreements = {}
    out = []
    for k, p in by.items():
        row = {**p, 'registers': sorted(p['registers'])}
        if k in agreements:
            row.update(agreed=agreements[k]['agreed'], paid_under_agreement=agreements[k]['paid'], remaining=agreements[k]['agreed'] - agreements[k]['paid'])
        out.append(row)
    out.sort(key=lambda x: -x['amount'])
    explain = []
    if unnamed:
        explain.append(f'{unnamed} entr{"y has" if unnamed == 1 else "ies have"} no “Paid to” yet. Fill “Paid to” in the entry form to see who received the money.')
    return {'kind': 'people', 'people': out, 'count': sum(p['count'] for p in out), 'amount': sum(p['amount'] for p in out), 'unnamed': unnamed, 'explain': explain}


def names(c):
    """Distinct "Paid to" names used in the book, most used first (for typing suggestions)."""
    from collections import Counter
    n = Counter()
    for (value,) in c.execute("SELECT value FROM app_meta WHERE key LIKE 'expense_supplier:%'"):
        try:
            name = (json.loads(value) or {}).get('name', '').strip()
        except Exception:
            name = ''
        if name:
            n[name] += 1
    return [k for k, _ in n.most_common(300)]


def _owed(c, u):
    """Unpaid supplier bills (Payables), optionally for one name or one register."""
    import payables
    names = [w for w in u['item_words']]
    owed = defaultdict(lambda: {'outstanding': 0, 'bills': 0, 'registers': set()})
    for lid, lname in c.execute('SELECT id,name FROM ledgers ORDER BY name').fetchall():
        if u['ledger'] and u['ledger']['id'] != lid:
            continue
        for b in payables.bills(c, lid)['items']:
            out = b.get('outstanding') or 0
            if out <= 0 or b.get('archived_at'):
                continue
            party = b.get('party') or 'Unnamed supplier'
            if names and not all(re.search(r'(?<!\w)' + re.escape(n) + r's?(?!\w)', party.lower()) for n in names):
                continue
            o = owed[party]; o['outstanding'] += out; o['bills'] += 1; o['registers'].add(lname)
    rows = [{'party': k, 'outstanding': v['outstanding'], 'bills': v['bills'], 'registers': sorted(v['registers'])}
            for k, v in sorted(owed.items(), key=lambda kv: -kv[1]['outstanding'])]
    explain = []
    if not rows:
        explain.append('No unpaid bills are recorded' + (' for that name' if names else '') + '. When you buy on credit, choose '
                       '"Unpaid (udhaar)" in the entry form and Diwan-e-Hisaab keeps the balance for that supplier.')
    return {'kind': 'owed', 'owed': rows, 'count': sum(r['bills'] for r in rows), 'amount': sum(r['outstanding'] for r in rows), 'explain': explain}


EXAMPLES = ['steel', 'cement november', 'steel 1 nov se 20 nov', 'head wise', 'is mahine total', 'kis ko kitna diya']


# ---------------------------------------------------------------------------
# printable answer (Print / Save as PDF from the window)
# ---------------------------------------------------------------------------
def printable(a, brand='Diwan-e-Hisaab'):
    e = html.escape
    money = lambda n: 'Rs ' + f'{round(n or 0):,}'
    u = a['understood']
    title = ' · '.join(x for x in [', '.join(u['item_words']).title() or ('Head-wise' if a['kind'] == 'heads' else 'All expenses'),
                                     u['period']['label'] if u['period'] else 'All dates', u['ledger']['name'] if u['ledger'] else 'All registers'] if x)
    parts = [f'<h1>{e(title)}</h1><p class="sub">Question: “{e(u["question"])}” · {a.get("count", 0)} entries · <b>{money(a.get("amount", 0))}</b>'
             + (f' · {e(a["first"])} to {e(a["last"])}' if a.get('first') else '') + '</p>']
    if a.get('quantities'):
        parts.append('<p><b>Quantity:</b> ' + ' · '.join(f'{q["qty"]:g} {e(q["unit"])}' for q in a['quantities']) + '</p>')
    if a.get('rates'):
        parts.append('<h2>Rates paid</h2><table><tr><th>Date</th><th>Rate</th><th>Entry</th></tr>' + ''.join(
            f'<tr><td>{e(r["date"])}</td><td class="r">{money(r["price"])}{(" / " + e(r["unit"])) if r["unit"] else ""}</td><td>{e(r["description"])}</td></tr>' for r in a['rates']) + '</table>')
    if a.get('by_head') and (a['kind'] in ('heads', 'total')):
        parts.append('<h2>By head</h2><table><tr><th>Head</th><th>Entries</th><th class="r">Amount</th><th class="r">Share</th></tr>' + ''.join(
            f'<tr><td>{e(h["head"])}</td><td>{h["count"]}</td><td class="r">{money(h["amount"])}</td><td class="r">{h["share"]}%</td></tr>' for h in a['by_head']) + '</table>')
    if a.get('entries'):
        parts.append('<h2>Entries</h2><table><tr><th>Date</th><th>Register</th><th>Description</th><th class="r">Amount</th></tr>' + ''.join(
            f'<tr><td>{e(x["date"])}</td><td>{e(x["ledger"])}</td><td>{e(x["description"])}</td><td class="r">{money(x["amount"])}</td></tr>' for x in a['entries'])
            + f'<tr class="t"><td colspan="3">Total</td><td class="r">{money(a.get("amount", 0))}</td></tr></table>')
    style = ('body{font:13px/1.5 Segoe UI,Arial,sans-serif;color:#111;margin:28px}h1{font-size:20px;margin:0 0 4px}h2{font-size:14px;margin:18px 0 6px}'
             '.sub{color:#555;margin:0 0 10px}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #ddd;padding:5px 6px;text-align:left}'
             '.r{text-align:right;white-space:nowrap}tr.t td{font-weight:700;border-top:2px solid #111}.foot{color:#777;font-size:11px;margin-top:16px}'
             '@media print{body{margin:12mm}}')
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(title)}</title><style>{style}</style></head><body>'
            + ''.join(parts) + f'<p class="foot">{e(brand)} · generated {datetime.date.today():%d %b %Y} · figures from saved entries</p>'
            '<script>window.addEventListener("load",()=>setTimeout(()=>window.print(),300))</script></body></html>')
