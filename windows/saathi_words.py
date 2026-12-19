"""Hisaab Saathi: the owner's own words (Roman Urdu / English) turned into simple construction intents.

This is the offline understanding: it always works, with no AI and no internet. The AI layer (saathi_ai.py)
produces the same intent shape when it is set up; the planner (saathi.py) never trusts either blindly.

An intent is a plain dict:
    {'type': 'receive' | 'use' | 'count' | 'labour' | 'purchase',
     'item': 'Cement' | None, 'quantity': Decimal | None, 'unit': 'bag' | None,
     'left_after': Decimal | None,      # "kuch lean pe lagi, 70 bachi": use = what was on site less 70
     'amount': int | None, 'rate': Decimal | None,
     'substage': 'Raft' | None, 'who': 'Mistri' | None, 'date': 'YYYY-MM-DD' | None, 'words': '<the clause>'}
"""
import contextlib
import contextvars
import datetime
import difflib
import re
from decimal import Decimal, InvalidOperation

# --- items: the words people type -> the Plot item name used by Construction stock
# --- the owner's language (2026-12-08): Books Assistant answers in the language the owner last wrote in.
# Roman Urdu stays the default; the owner's saved books are never translated.
LANG = contextvars.ContextVar('saathi_lang', default='ur')
EN_MARK = {'the', 'was', 'were', 'on', 'for', 'of', 'and', 'it', 'my', 'not', 'wrong', 'actually', 'should', 'with',
           'from', 'instead', 'please', 'what', 'how', 'came', 'arrived', 'received', 'paid', 'bought', 'used', 'left',
           'are', 'at', 'has', 'have', 'been', 'we', 'i', 'our', 'into', 'out', 'bags', 'total', 'this', 'that', 'there',
           'which', 'where', 'when', 'did', 'do', 'mistakes', 'errors', 'books', 'remove', 'take', 'be', 'all', 'show',
           'week', 'weekly', 'much', 'many', 'spent', 'cost'}
UR_MARK = {'hai', 'hain', 'hn', 'hy', 'ka', 'ki', 'ke', 'ko', 'ne', 'se', 'pe', 'py', 'par', 'mein', 'mn', 'nahi', 'nahin',
           'nhi', 'ni', 'tha', 'thi', 'thay', 'laga', 'lagi', 'lage', 'aaya', 'aya', 'aai', 'aayi', 'ai', 'aaye', 'aye',
           'diye', 'diya', 'bori', 'bacha', 'bachi', 'karo', 'kro', 'krdo', 'kardo', 'wala', 'wali', 'wale', 'aur', 'orr',
           'asal', 'bajaye', 'kitna', 'kitni', 'kya', 'ye', 'yeh', 'woh', 'wo', 'gaya', 'gai', 'gya', 'agaya', 'hua',
           'huwa', 'meri', 'mera', 'mere', 'sab', 'bhi', 'abhi', 'jo', 'kis', 'kaun', 'theek', 'batao', 'dekho', 'hazar',
           'nikalo', 'jorro', 'joro', 'dalo', 'daalo', 'kal', 'aaj', 'kuch', 'phir', 'fir', 'liye', 'lagao', 'dein'}


def t(ur, en):
    """Books Assistant text in the owner's language: Roman Urdu (default) or English."""
    return en if LANG.get() == 'en' else ur


@contextlib.contextmanager
def speaking(lang):
    token = LANG.set('en' if lang == 'en' else 'ur')
    try:
        yield
    finally:
        LANG.reset(token)


PEOPLE = contextvars.ContextVar('saathi_people', default=())   # one-word names the books already know (Baber, ...)


@contextlib.contextmanager
def knowing(names):
    token = PEOPLE.set(tuple(n for n in names if ' ' not in n.strip()))
    try:
        yield
    finally:
        PEOPLE.reset(token)


def person(word):
    """The known name this word is, allowing one small spelling slip ('babar' -> 'Baber'); else None."""
    if len(word) < 4 or word in NOT_A_NAME or norm_item(word) or word in LABOUR_WORDS:
        return None
    names = PEOPLE.get()
    for n in names:
        if n.casefold() == word:
            return n
    close = [n for n in names if n[:1].casefold() == word[:1]
             and difflib.SequenceMatcher(None, n.casefold(), word).ratio() >= 0.8]
    return close[0] if len(close) == 1 else None


def language_of(text):
    """'en' or 'ur' when the message clearly leans one way, else None (keep the language so far)."""
    words = re.findall(r'[a-z]+', str(text or '').casefold())
    en = sum(w in EN_MARK for w in words)
    ur = sum(w in UR_MARK for w in words)
    return 'en' if en > ur else 'ur' if ur > en else None


ITEM_WORDS = {
    'cement': 'Cement', 'siment': 'Cement', 'cemant': 'Cement', 'simint': 'Cement',
    'steel': 'Steel', 'sariya': 'Steel', 'sarya': 'Steel', 'saria': 'Steel', 'sarria': 'Steel', 'rebar': 'Steel',
    'loha': 'Steel', 'saryia': 'Steel',
    'brick': 'Bricks', 'bricks': 'Bricks', 'eent': 'Bricks', 'eenten': 'Bricks', 'ent': 'Bricks', 'inten': 'Bricks',
    'eentain': 'Bricks', 'eentein': 'Bricks',
    'rait': 'Rait', 'ret': 'Rait', 'reet': 'Rait', 'sand': 'Rait', 'raet': 'Rait',
    'crush': 'Crush', 'bajri': 'Crush', 'kankar': 'Crush', 'gravel': 'Crush',
    'gera': 'Gera', 'geera': 'Gera',
    'wire': 'Binding Wire', 'tar': 'Binding Wire', 'taar': 'Binding Wire',
    'polythene': 'Polythene', 'polithene': 'Polythene', 'shopper': 'Polythene',
}
DEFAULT_UNIT = {'Cement': 'bag', 'Steel': 'kg', 'Bricks': 'brick', 'Rait': 'dumper', 'Crush': 'dumper',
                'Gera': 'dumper', 'Binding Wire': 'kg', 'Polythene': 'roll'}
STOCK_ITEMS = tuple(DEFAULT_UNIT)

UNIT_WORDS = {
    'bag': 'bag', 'bags': 'bag', 'bori': 'bag', 'boriyan': 'bag', 'boryan': 'bag', 'boriya': 'bag', 'thaila': 'bag',
    'thele': 'bag', 'thaile': 'bag', 'bora': 'bag', 'borian': 'bag',
    'ton': 'ton', 'tons': 'ton', 'tonne': 'ton', 'tonnes': 'ton', 'tan': 'ton',
    'kg': 'kg', 'kgs': 'kg', 'kilo': 'kg', 'kilos': 'kg',
    'dumper': 'dumper', 'dumpers': 'dumper', 'dampar': 'dumper', 'dumpar': 'dumper',
    'truck': 'truck', 'trucks': 'truck', 'trak': 'truck', 'trolley': 'trolley', 'trolly': 'trolley', 'tralli': 'trolley',
    'brick': 'brick', 'pcs': 'piece', 'piece': 'piece', 'pieces': 'piece', 'nag': 'piece',
    'cft': 'cft', 'sft': 'sft', 'roll': 'roll', 'rolls': 'roll', 'length': 'length', 'lengths': 'length',
}

# --- stages: words -> (stage, substage) from Construction stock's default list
STAGE_WORDS = [
    (('lean', 'leen', 'pcc', 'lean/pcc', 'lin'), ('Foundation', 'Lean / PCC')),
    (('raft', 'raaft', 'rafat', 'raft.'), ('Foundation', 'Raft')),
    (('excavation', 'khudai', 'khodai', 'khudayi'), ('Foundation', 'Excavation')),
    (('footing', 'footings', 'futing'), ('Foundation', 'Footings')),
    (('plinth beam', 'plinth-beam'), ('Foundation', 'Plinth Beam')),
    (('dpc',), ('Foundation', 'DPC')),
    (('backfill', 'backfilling', 'bharai', 'bharayi'), ('Foundation', 'Backfilling')),
    (('termite', 'deemak', 'dimak'), ('Foundation', 'Anti-termite Treatment')),
    (('compaction', 'compection', 'compacton', 'kompaction'), ('Foundation', 'Compaction')),
    (('plinth layout',), ('Foundation', 'Plinth Layout')),
    (('chinai', 'brickwork', 'brick work', 'chunai'), ('Grey Structure', 'Brick Work')),
    (('column', 'columns', 'pillar', 'pillars', 'kalam'), ('Grey Structure', 'Columns')),
    (('beam', 'beams', 'shateer', 'shatir'), ('Grey Structure', 'Beams')),
    (('slab', 'roof', 'chhat', 'chat', 'chhatt', 'lenter', 'linter', 'lintel'), ('Grey Structure', 'Slab / Roof')),
    (('stairs', 'seerhi', 'seerhiyan', 'sirhi', 'stair'), ('Grey Structure', 'Stairs')),
    (('plaster', 'palaster', 'plastar'), ('Finishing', 'Plaster')),
    (('tiles', 'tile', 'floor', 'flooring', 'farsh'), ('Finishing', 'Flooring / Tiles')),
    (('plumbing', 'pipe', 'pipes'), ('Finishing', 'Plumbing')),
    (('wiring', 'electrical', 'bijli'), ('Finishing', 'Electrical')),
    (('paint', 'rang', 'pent'), ('Finishing', 'Paint')),
    (('door', 'doors', 'window', 'windows', 'darwaza', 'khirki'), ('Finishing', 'Doors / Windows')),
]
LABOUR_WORDS = {
    'mistri': 'Mistri', 'mistry': 'Mistri', 'mestri': 'Mistri', 'raj': 'Mistri', 'mason': 'Mistri',
    'mazdoor': 'Mazdoor', 'mazdor': 'Mazdoor', 'mazdur': 'Mazdoor', 'labour': 'Labour', 'labor': 'Labour',
    'lebar': 'Labour', 'dihari': 'Labour', 'dihadi': 'Labour', 'karigar': 'Mistri', 'thekedar': 'Contractor',
    'theekedar': 'Contractor', 'contractor': 'Contractor', 'fixer': 'Steel fixing', 'shuttering': 'Shuttering',
    'shatring': 'Shuttering', 'plumber': 'Plumber', 'electrician': 'Electrician', 'painter': 'Painter',
}
# --- corrections of what is already saved (2026-12-08)
CORRECT = {'asal', 'asl', 'asli', 'galat', 'ghalat', 'glt', 'galti', 'ghalti', 'sahi', 'correct', 'durust', 'badlo',
           'badal', 'badldo', 'change', 'theek', 'thik', 'actually', 'wrong', 'mistake', 'should', 'correction'}
NOT = {'nahi', 'nahin', 'ni', 'nai', 'nhi', 'na', 'not'}
INSTEAD = {'bajaye', 'bajae', 'bjaye', 'bajay', 'instead', 'jagah', 'rather'}
# Roman Urdu says the wrong thing first ('lean pe nahi', 'lean ki bajaye'); English says it after ('not lean',
# 'instead of lean', 'rather than lean').
WRONG_BEFORE = {'not', 'instead', 'rather'}
WAS = {'tha', 'thi', 'the', 'thy', 'thay', 'hai', 'he', 'hy', 'was', 'were'}
EN_FILLER = {'the', 'a', 'an', 'with', 'for', 'from', 'into', 'to', 'of', 'on', 'at', 'in', 'my', 'our', 'his', 'her',
             'their', 'it', 'its', 'was', 'were', 'is', 'are', 'be', 'been', 'this', 'that', 'we', 'i', 'he', 'she',
             'they', 'all', 'should', 'actually', 'wrong', 'had', 'has', 'have', 'by', 'as', 's', 'more', 'please',
             'some', 'than', 'out', 'up', 'there', 'did', 'do', 'take'}
MOVE = {'daalo', 'dalo', 'dal', 'daal', 'jodo', 'jorro', 'joro', 'jor', 'lagao', 'shift', 'move', 'moved', 'shifted',
        'karo', 'krdo', 'kardo',
        'kro', 'kr', 'liye', 'ka', 'ki', 'ke'}
OUT_OF_STOCK = {'nikalo', 'nikal', 'nikaal', 'nikaalo', 'nikaldo', 'remove'}
DELETE = {'delete', 'mitao', 'mita', 'mitado', 'hatao', 'hata', 'hatado', 'khatam'}
ENTRY = {'entry', 'entri', 'entries', 'entriyan', 'bill', 'voucher'}
CONTRACT = {'theka', 'theeka', 'thekay', 'theke', 'thika', 'theka.', 'contract', 'thaika'}

RECEIVE = {'aya', 'aaya', 'ai', 'aai', 'aayi', 'ayi', 'aye', 'aaye', 'ayee', 'agya', 'agaya', 'aagaya', 'aagya', 'agai',
           'aagai', 'agayi', 'mila', 'mili', 'mile', 'received', 'receive', 'recieve', 'recieved', 'recive', 'pohancha',
           'pohanchi', 'pohanch', 'pahuncha', 'pahunchi', 'delivered', 'utra', 'utri', 'utre', 'arrived', 'came'}
USE = {'laga', 'lagi', 'lage', 'lgi', 'lg', 'lga', 'lgy', 'lgay', 'lagay', 'lagaya', 'lagai', 'lagaye', 'used', 'use',
       'istemal', 'istamal', 'dali', 'dala', 'dale', 'dalay', 'daali', 'daala', 'khapat', 'kharch', 'consumed'}
LEFT = {'bacha', 'bachi', 'bache', 'bach', 'bachay', 'bachy', 'left', 'pari', 'para', 'pare', 'pada', 'padi', 'parri'}
LEFT_MARK = {'baqi', 'baki', 'baqaya', 'remain', 'remaining', 'raminaing', 'remaning', 'balance'}
PAY = {'diye', 'diya', 'di', 'dia', 'dye', 'diay', 'paid', 'pay', 'ada', 'adaigi', 'adayegi', 'payment', 'dey'}
BUY = {'kharida', 'kharidi', 'kharide', 'khareeda', 'khareedi', 'khareede', 'bought', 'purchased', 'purchase',
       'liya', 'liye', 'mangwaya', 'mangwai', 'mangwaye', 'order'}
NONE_WORDS = {'kuch', 'thora', 'thori', 'some'}
SPLIT = {'phir', 'fir', 'then', 'aur', 'or', 'orr', 'and', 'phr', 'uske', 'baad'}
MONTHS = {'jan': 1, 'january': 1, 'feb': 2, 'february': 2, 'mar': 3, 'march': 3, 'apr': 4, 'april': 4, 'may': 5,
          'mai': None, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7, 'aug': 8, 'august': 8, 'sep': 9, 'sept': 9,
          'september': 9, 'oct': 10, 'october': 10, 'nov': 11, 'november': 11, 'nawambar': 11, 'dec': 12,
          'december': 12, 'disambar': 12}
MULTIPLIER = {'hazar': 1000, 'hazaar': 1000, 'hzar': 1000, 'hajar': 1000, 'thousand': 1000, 'k': 1000,
              'lakh': 100000, 'lac': 100000, 'lak': 100000, 'lakh.': 100000, 'crore': 10000000, 'karor': 10000000}
MONEY_MARK = {'rs', 'rs.', 'rupay', 'rupees', 'rupee', 'rupaye', 'pkr'}
RATE_MARK = {'rate', '@', 'per', 'fi', 'at'}

_NUM = r'\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?'
_TOKEN = re.compile(rf'({_NUM})([a-z]+)?|@|[a-z؀-ۿ]+(?:[./][a-z]+)?', re.I)


def dec(value):
    try:
        d = Decimal(str(value).replace(',', ''))
        return d if d.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def norm_item(text):
    """'sariya' -> 'Steel'; a known item name in any case -> its proper name; else None."""
    t = str(text or '').strip().casefold()
    if not t:
        return None
    if t in ITEM_WORDS:
        return ITEM_WORDS[t]
    for name in STOCK_ITEMS:
        if t == name.casefold():
            return name
    return None


def norm_unit(text):
    t = str(text or '').strip().casefold().rstrip('.')
    return UNIT_WORDS.get(t) or (t if t in UNIT_WORDS.values() else None)


def stage_for(text, extra=()):
    """'raft' -> ('Foundation', 'Raft'). extra: (stage, substage) pairs this Plot already uses."""
    t = ' '.join(str(text or '').casefold().split())
    if not t:
        return None
    for stage, sub in extra:
        if t == sub.casefold() or t == f'{stage} {sub}'.casefold():
            return stage, sub
    for words, pair in STAGE_WORDS:
        if t in words or t == pair[1].casefold():
            return pair
    return None


def all_stages(extra=()):
    seen, out = set(), []
    for _, pair in STAGE_WORDS:
        if pair not in seen:
            seen.add(pair)
            out.append(pair)
    for pair in extra:
        if tuple(pair) not in seen:
            seen.add(tuple(pair))
            out.append(tuple(pair))
    return out


def numbers_in(text):
    """Every figure the owner typed, with Roman Urdu multipliers: '25 hazar' -> 25000, '1 lakh 20 hazar' -> 120000.
    Used to check that an AI answer carries no figure the owner did not give."""
    found = set()
    words = _tokens(text)
    i = 0
    while i < len(words):
        kind, value = words[i]
        if kind == 'num':
            found.add(value)
            total, j = None, i
            # "1 lakh 20 hazar"
            while j < len(words) and words[j][0] == 'num':
                if j + 1 < len(words) and words[j + 1][0] == 'mult':
                    part = words[j][1] * words[j + 1][1]
                    total = (total or 0) + part
                    found.add(part)
                    found.add(total)
                    j += 2
                else:
                    break
            i = max(j, i + 1)
            continue
        i += 1
    return found


def _tokens(text):
    """[(kind, value)]: kind is num, mult, word, unit-glued numbers split into num + word."""
    out = []
    for m in _TOKEN.finditer(str(text or '').casefold()):
        if m.group(1):
            n = dec(m.group(1))
            out.append(('num', n))
            tail = m.group(2)
            if tail:
                if tail in MULTIPLIER:
                    out.append(('mult', Decimal(MULTIPLIER[tail])))
                else:
                    out.append(('word', tail))
        else:
            w = m.group(0)
            if w in MULTIPLIER and out and out[-1][0] == 'num':
                out.append(('mult', Decimal(MULTIPLIER[w])))
            else:
                out.append(('word', w))
    return out


def _date_from(words, today):
    """Find a date in a clause: aaj, kal, parson, '30 nov', '30/11', '2026-11-30'. Returns (iso, used word indexes)."""
    for i, (kind, value) in enumerate(words):
        if kind != 'word':
            continue
        if value in ('aaj', 'aj', 'today'):
            return today.isoformat(), {i}
        if value in ('kal', 'yesterday'):
            return (today - datetime.timedelta(days=1)).isoformat(), {i}
        if value in ('parson', 'parso'):
            return (today - datetime.timedelta(days=2)).isoformat(), {i}
        month = MONTHS.get(value)
        if month:
            day = None
            used = set()
            if i > 0 and words[i - 1][0] == 'num':
                day, used = words[i - 1][1], {i - 1, i}
            elif i + 1 < len(words) and words[i + 1][0] == 'num':
                day, used = words[i + 1][1], {i, i + 1}
            if day is not None and day == day.to_integral_value() and 1 <= day <= 31:
                # An explicit year beside the month wins (ISO dates arrive as "30 nov 2026").
                explicit = None
                for j in range(max(0, i - 1), min(len(words), i + 3)):
                    if j in used or words[j][0] != 'num':
                        continue
                    y = words[j][1]
                    if y == y.to_integral_value() and 1900 <= y <= 2100:
                        explicit = int(y)
                        used.add(j)
                        break
                year = explicit or today.year
                try:
                    d = datetime.date(year, month, int(day))
                    if explicit is None and d > today:
                        d = datetime.date(year - 1, month, int(day))
                    return d.isoformat(), used
                except ValueError:
                    pass
    return None, set()


def _clauses(text):
    """Split at each action word (aya / laga / bacha / diye / kharida), keeping the words before it."""
    # ISO dates first: the day/month rule below would read "2026-11-30" as 26 Nov.
    raw = re.sub(r'(\d{4})-(\d{2})-(\d{2})', lambda m: f' {int(m.group(3))} {_month_name(m.group(2))} {m.group(1)} ', str(text or ''))
    raw = re.sub(r'(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?', lambda m: f' {m.group(1)} {_month_name(m.group(2))}' + (f' {m.group(3)}' if m.group(3) else '') + ' ', raw)
    # two-word action words: "aa gaya" -> agaya, "lag gai" -> laga
    raw = re.sub(r'\b(?:aa|a)\s+(?:gaya|gya|gai|gayi|gyi|gye|gaye|gy|gae)\b', ' agaya ', raw, flags=re.I)
    raw = re.sub(r'\b(?:lag|lg)\s+(?:gaya|gya|gai|gayi|gyi|gye|gaye|gy|gae)\b', ' laga ', raw, flags=re.I)
    # "raft ke liye" means "for raft", not "liye" = bought
    raw = re.sub(r'\b(?:ke|ki|k|kay)\s+(?:liye|liay|lie|liya)\b', ' pe ', raw, flags=re.I)
    clauses = []
    for piece in re.split(r',(?!\d)|;', raw):   # a comma ends a clause ('60 bags on lean, 44 left'), not '25,000'
        current = []
        for kind, value in _tokens(piece):
            current.append((kind, value))
            if kind == 'word' and _is_verb(value):
                clauses.append(current)
                current = []
        if current:
            clauses.append(current)
    return _merge_lone_verbs(clauses)


def _is_verb(w):
    return w in RECEIVE or w in USE or w in LEFT or w in PAY or w in BUY


def _price_only(clause):
    """A figure marked as a rate or total, and no item: '1450 rate', '@1450', 'total 725000'."""
    words = {v for k, v in clause if k == 'word'}
    return (any(k == 'num' for k, _ in clause) and not any(norm_item(w) for w in words)
            and bool(words & (RATE_MARK | MONEY_MARK | {'rate', 'total', 'kul'})))


def _merge_lone_verbs(clauses):
    """Join the pieces of one action.
    '12 ton steel bacha tha woh aa gaya': a clause that is only an action word (no figure, item or stage) at the end
    belongs to the clause before it, and its action word wins.
    English puts the action word first: 'bought | 500 bags cement at 1450', 'we used | 60 bags on lean': an action
    word alone joins the clause after it when that clause has none. '376 bori, raft pe lagi': figures with no action
    word join the action after them. '376 bags used | on raft': a place with no figure joins the action before it."""
    out, carry = [], []
    for n, clause in enumerate(clauses):
        clause = carry + clause
        carry = []
        nxt = clauses[n + 1] if n + 1 < len(clauses) else None
        figures = any(k == 'num' or (k == 'word' and norm_item(v)) for k, v in clause)
        place = any(k == 'word' and stage_for(v) for k, v in clause)
        verb = any(k == 'word' and _is_verb(v) for k, v in clause)
        next_verb = nxt is not None and any(k == 'word' and _is_verb(v) for k, v in nxt)
        acts = any(k == 'word' and (v in RECEIVE or v in USE or v in PAY or v in BUY) for k, v in clause)
        if nxt is not None and verb and not figures and not place and not next_verb:
            carry = clause
        elif nxt is not None and not verb and figures and next_verb:
            carry = clause
        elif out and not verb and not figures and place:
            out[-1] = out[-1] + clause
        elif out and not verb and not place and _price_only(clause):   # 'cement 500 bori liye | 1450 rate'
            out[-1] = out[-1] + clause
        elif out and acts and not figures and not place:
            out[-1] = [t for t in out[-1] if not (t[0] == 'word' and t[1] in LEFT)] + clause
        else:
            out.append(clause)
    if carry:
        out.append(carry)
    return out


def _month_name(m):
    try:
        n = int(m)
    except ValueError:
        return m
    return next((k for k, v in MONTHS.items() if v == n and len(k) == 3), m)


def parse(text, today=None, stages=(), last_item=None):
    """The owner's message -> intents. stages: (stage, substage) pairs this Plot uses.
    Unknown figures stay None so the planner asks; nothing is guessed.
    A sentence that corrects something already saved, takes a purchase out of stock or states a contract becomes
    one such intent (_special); the other sentences are read as before."""
    today = today or datetime.date.today()
    out, plain = [], []

    def flush():
        nonlocal last_item
        if plain:
            got = _parse_plain(' . '.join(plain), today, stages, last_item)
            out.extend(got)
            last_item = next((i['item'] for i in reversed(got) if i.get('item')), last_item)
            plain.clear()

    for sentence in re.split(r'[;\n]+|\.(?!\d)', str(text or '')):
        if not sentence.strip():
            continue
        special = _special(sentence, today, stages)
        if special:
            flush()
            out.append(special)
        else:
            plain.append(sentence)
    flush()
    return out


QUESTION = {'kitna', 'kitni', 'kitne', 'kya', 'kaun', 'kaunsa', 'kab', 'kahan', 'how', 'what', 'which'}
NOT_A_NAME = (RECEIVE | USE | LEFT | LEFT_MARK | PAY | BUY | SPLIT | CORRECT | NOT | INSTEAD | WAS | MOVE | OUT_OF_STOCK
              | DELETE | ENTRY | CONTRACT | QUESTION | set(MULTIPLIER) | MONEY_MARK |
              {'ko', 'ne', 'se', 'pe', 'py', 'par', 'mein', 'mn', 'wala', 'wali', 'wale', 'aur', 'or', 'orr', 'ye', 'yeh',
               'woh', 'wo', 'is', 'us', 'ab', 'abhi', 'kul', 'total', 'tak', 'hua', 'huwa', 'diya', 'stock', 'payment',
               'advance', 'qist', 'baqi', 'baki', 'excavator', 'machine', 'sab', 'bhi', 'kaam', 'kam', 'shuru',
               'mukammal', 'start', 'hogaya', 'hogya', 'gaya', 'gya', 'hua', 'tha', 'thi'} | EN_FILLER)


def _figures(words, used):
    """(amount or None, [(quantity, said_wrong)], unit) of one sentence. said_wrong: 'nahi' or 'galat' right after."""
    amount, quantities, unit = None, [], None
    for i, (kind, value) in enumerate(words):
        if i in used or kind != 'num':
            continue
        nxt = words[i + 1] if i + 1 < len(words) else None
        prev = words[i - 1] if i else None
        if nxt and nxt[0] == 'mult':
            amount = (amount or 0) + value * nxt[1] if amount is not None and prev and prev[0] == 'mult' else value * nxt[1]
            continue
        if (prev and prev[0] == 'word' and prev[1] in MONEY_MARK) or (nxt and nxt[0] == 'word' and nxt[1] in MONEY_MARK):
            amount = value
            continue
        after = [v for k, v in words[i + 1:i + 4] if k == 'word']
        if after and norm_unit(after[0]):
            unit = unit or norm_unit(after[0])
        before = [v for k, v in words[max(0, i - 2):i] if k == 'word']
        quantities.append((value, any((w in NOT and w not in WRONG_BEFORE) or w in ('galat', 'ghalat', 'glt', 'wrong')
                                      for w in after) or any(w in WRONG_BEFORE for w in before)))
    return (_whole(amount) if amount is not None else None), quantities, unit


def _special(text, today, stages):
    """One sentence that corrects, removes or states a contract -> its intent; otherwise None."""
    words = _tokens(text)
    date, used = _date_from(words, today)
    plain = [v for k, v in words if k == 'word']
    ws = set(plain)
    if ws & QUESTION or '?' in str(text):
        return None
    joined = ' '.join(plain)
    items = []
    for w in plain:
        item = norm_item(w)
        if item and item not in items:
            items.append(item)
    found = []   # (position, (stage, substage))
    for i, w in enumerate(plain):
        pair = stage_for(w, stages)
        if pair and pair not in [p for _, p in found]:
            found.append((i, pair))
    for words_list, pair in STAGE_WORDS:
        for s in words_list:
            if ' ' in s and f' {s} ' in f' {joined} ' and pair not in [p for _, p in found]:
                found.append((len(joined[:f' {joined} '.index(f' {s} ')].split()), pair))
    found.sort()
    amount, quantities, unit = _figures(words, used)
    verbs = ws & (RECEIVE | USE | LEFT | PAY | BUY)
    said = _words(words)
    base = {'type': None, 'item': None, 'quantity': None, 'unit': unit, 'left_after': None, 'amount': None,
            'rate': None, 'stage': None, 'substage': None, 'who': None, 'date': date, 'words': said}

    def wrong_after(position):
        """'lean pe nahi', 'steel nahi', 'lean ki bajaye': a no right after this word, before the next item or stage."""
        for w in plain[position + 1:position + 4]:
            if norm_item(w) or stage_for(w, stages):
                return False
            if (w in NOT or w in INSTEAD) and w not in WRONG_BEFORE:
                return True
        return False

    def wrong_before(position):
        """English: 'not lean', 'instead of lean', 'rather than steel'."""
        for w in reversed(plain[max(0, position - 3):position]):
            if norm_item(w) or stage_for(w, stages):
                return False
            if w in WRONG_BEFORE:
                return True
        return False


    if ws & CONTRACT:
        who = None
        for i, w in enumerate(plain):
            if w in CONTRACT:
                skip = {'ka', 'ki', 'ke', 'ko', 'ne', 'wala', 'wale'} | EN_FILLER
                before = [x for x in plain[:i] if x not in skip]
                after = [x for x in plain[i + 1:] if x not in skip]
                for x in (before[-1:] + after[:1]):
                    if x.isalpha() and len(x) >= 3 and x not in NOT_A_NAME and not norm_item(x) and not stage_for(x, stages) \
                            and x not in LABOUR_WORDS:
                        who = x.title()
                        break
                break
        figure = amount if amount is not None else next((_whole(q) for q, _ in quantities if q >= 1000), None)
        return {**base, 'type': 'contract', 'who': who, 'amount': figure, 'unit': None,
                'phase': ' + '.join(p[1] for _, p in found) or None}
    if (ws & OUT_OF_STOCK and 'stock' in ws) or (ws & DELETE and ws & ENTRY):
        quantity = next((q for q, _ in quantities if q < 1000 or unit), None)
        figure = amount if amount is not None else next((_whole(q) for q, _ in quantities if q >= 1000 and not unit), None)
        return {**base, 'type': 'unstock', 'item': items[0] if items else None, 'quantity': quantity, 'amount': figure,
                'delete': bool(ws & DELETE and ws & ENTRY)}
    corrected = ws & (CORRECT | INSTEAD) or any(flag for _, flag in quantities)
    if len(found) >= 2 and (corrected or ws & NOT or ws & {'move', 'moved', 'shift', 'shifted'}):
        source = next(((i, p) for i, p in found if wrong_after(i)), None) or \
            next(((i, p) for i, p in found if wrong_before(i)), found[0])
        target = next(p for i, p in found if p != source[1])
        return {**base, 'type': 'move', 'item': items[0] if items else None,
                'quantity': quantities[0][0] if quantities else None, 'stage': source[1][0], 'substage': source[1][1],
                'to_stage': target[0], 'to_substage': target[1]}
    if len(items) >= 2 and not (verbs - USE) and (corrected or ws & NOT or (ws & WAS and not verbs)):
        positions = {item: max(i for i, w in enumerate(plain) if norm_item(w) == item) for item in items[:2]}
        old = next((item for item in items[:2] if wrong_after(positions[item])), None) or \
            next((item for item in items[:2] if wrong_before(positions[item])), items[0])
        new = next(item for item in items[:2] if item != old)
        return {**base, 'type': 'rename', 'item': old, 'new_item': new,
                'quantity': quantities[0][0] if quantities else None,
                'stage': found[0][1][0] if found else None, 'substage': found[0][1][1] if found else None}
    if items and found and quantities and corrected:
        right = [q for q, wrong in quantities if not wrong]
        wrong = [q for q, flag in quantities if flag]
        if right:
            return {**base, 'type': 'fix_qty', 'item': items[0], 'quantity': right[0],
                    'old_quantity': wrong[0] if wrong else None, 'stage': found[0][1][0], 'substage': found[0][1][1]}
    subject = items or [w for w in plain if len(w) >= 3 and w not in NOT_A_NAME and not stage_for(w, stages)
                        and not any(w in s for s, _ in STAGE_WORDS) and w not in MONTHS]
    if len(found) == 1 and not verbs and not quantities and amount is None and not ws & set(LABOUR_WORDS) \
            and subject and ws & (CORRECT | MOVE | WAS):
        return {**base, 'type': 'move', 'item': items[0] if items else None, 'to_stage': found[0][1][0],
                'to_substage': found[0][1][1]}
    return None


def _parse_plain(text, today, stages, last_item):
    intents = []
    item_before = last_item
    for words in _clauses(text):
        date, used = _date_from(words, today)
        item = unit = verb = stage = who = None
        rate = amount = None
        quantities = []
        has_left = has_none = has_money = has_rate = False
        pending_mult = None
        for i, (kind, value) in enumerate(words):
            if i in used:
                continue
            if kind == 'num':
                nxt = words[i + 1] if i + 1 < len(words) else None
                if nxt and nxt[0] == 'mult':
                    money = value * nxt[1]
                    # "1 lakh 20 hazar"
                    if amount is not None and pending_mult and pending_mult > nxt[1]:
                        amount += money
                    else:
                        amount = money
                    pending_mult = nxt[1]
                    continue
                prev = words[i - 1] if i else None
                if prev and prev[0] == 'word' and prev[1] in RATE_MARK:
                    rate = value
                    continue
                if prev and prev[0] == 'word' and prev[1] in MONEY_MARK:
                    amount = value
                    continue
                if nxt and nxt[0] == 'word' and (nxt[1] in MONEY_MARK):
                    amount = value
                    continue
                if nxt and nxt[0] == 'word' and (nxt[1] == 'rate' or (
                        nxt[1] in ('ka', 'ke', 'ki') and i + 2 < len(words) and words[i + 2] == ('word', 'rate'))):
                    rate = value
                    continue
                quantities.append(value)
                continue
            if kind != 'word':
                continue
            w = value
            if w in ITEM_WORDS or norm_item(w):
                item = norm_item(w)
            elif norm_unit(w) and quantities:
                unit = unit or norm_unit(w)
            elif w in LABOUR_WORDS:
                who = who or LABOUR_WORDS[w]
            elif person(w):
                who = who or w.title()   # as written; the planner shows the books' spelling and says so
            elif w in LEFT_MARK:
                has_left = True
            elif w in NONE_WORDS:
                has_none = True
            elif w in MONEY_MARK:
                has_money = True
            elif w in RATE_MARK:
                has_rate = True
            if w in RECEIVE:
                verb = 'receive'
            elif w in USE:
                verb = 'use'
            elif w in LEFT:
                verb = 'left'
            elif w in PAY:
                verb = 'pay'
            elif w in BUY:
                verb = 'buy'
            pair = stage_for(w, stages)
            if pair and not (w in ('chat',) and verb):
                stage = pair
        # two-word stage names ("plinth beam", "brick work")
        joined = ' '.join(v for k, v in words if k == 'word')
        for words_list, pair in STAGE_WORDS:
            if any(' ' in s and s in joined for s in words_list):
                stage = pair
        if verb is None and not (quantities or amount):
            if date and intents and not intents[-1]['date']:
                intents[-1]['date'] = date   # "... kharidi 30 nov": a date after the action word
            continue
        if has_left and verb is None and quantities and not has_none:
            verb = 'left'
        # money for labour: "mistri ko 25 hazar diye", "raft ki labour 120000"
        if who and verb in ('pay', None):
            if amount is None and quantities and not unit:
                amount = quantities.pop(0)
            intents.append(_intent('labour', None, None, None, amount=_whole(amount), substage=stage, who=who or 'Labour',
                                   date=date, words=_words(words)))
            continue
        if item is None and unit is None and not quantities and verb in ('receive', 'use', 'left') and item_before is None:
            continue
        item = item or (item_before if (unit is None or unit == DEFAULT_UNIT.get(item_before) or
                                          (item_before == 'Steel' and unit in ('kg', 'ton'))) else None)
        if item is None and unit == 'ton':
            item = None   # a ton of what? the planner asks
        quantity = quantities[0] if quantities else None
        if verb == 'buy' or (rate is not None and verb in (None, 'receive', 'buy')) or (amount is not None and verb in ('receive', 'buy')):
            intents.append(_intent('purchase', item, quantity, unit, amount=_whole(amount), rate=rate, substage=stage,
                                   date=date, words=_words(words)))
        elif verb == 'receive':
            intents.append(_intent('receive', item, quantity, unit, date=date, words=_words(words)))
        elif verb == 'use':
            intents.append(_intent('use', item, None if has_none else quantity, unit, substage=stage, date=date,
                                   words=_words(words)))
        elif verb == 'left':
            prev = intents[-1] if intents else None
            if prev and prev['type'] == 'use' and prev['quantity'] is None and prev['left_after'] is None \
                    and (item is None or prev['item'] in (None, item)):
                prev['left_after'] = quantity
                prev['item'] = prev['item'] or item
                prev['unit'] = prev['unit'] or unit
                prev['words'] += ' · ' + _words(words)
            else:
                intents.append(_intent('count', item, quantity, unit, date=date, words=_words(words)))
        elif verb is None and quantity is not None and stage:
            intents.append(_intent('use', item, quantity, unit, substage=stage, date=date, words=_words(words)))
        else:
            continue
        if item:
            item_before = item
    return intents


def _whole(value):
    if value is None:
        return None
    return int(value) if value == value.to_integral_value() else int(value.quantize(Decimal(1)))


LEAD_FILLER = {'gai', 'gaya', 'gya', 'gy', 'gayi', 'gye', 'hai', 'he', 'hy', 'tha', 'thi', 'phir', 'fir', 'or', 'orr',
               'aur', 'and', 'then', 'hogya', 'hogaya', 'ho', 'gae'}


def _words(words):
    while words and words[0][0] == 'word' and words[0][1] in LEAD_FILLER:
        words = words[1:]
    out = []
    for kind, value in words:
        if kind == 'mult':
            out.append({1000: 'hazar', 100000: 'lakh', 10000000: 'crore'}.get(int(value), format(value, 'f')))
        else:
            out.append(format(value.normalize(), 'f') if kind == 'num' else value)
    return ' '.join(out)


def _intent(kind, item, quantity, unit, *, left_after=None, amount=None, rate=None, substage=None, who=None,
            date=None, words=''):
    stage, sub = (substage if isinstance(substage, tuple) else (None, None))
    return {'type': kind, 'item': item, 'quantity': quantity, 'unit': unit, 'left_after': left_after,
            'amount': amount, 'rate': rate, 'stage': stage, 'substage': sub, 'who': who, 'date': date, 'words': words}
