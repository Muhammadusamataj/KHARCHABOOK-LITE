"""AI answers and accounting guide (AI Phase C, owner-approved 2026-11-26).

Rules (from the owner's earlier AI app, which answered twice, slowly, and invented things):
  * ONE question -> ONE answer. Questions the saved entries can answer exactly go to Ask (no model). How-to and
    accounting questions go to the guide. The model never adds a second answer on its own.
  * The guide always works: built-in plain answers for common accounting questions, even with no model downloaded.
    With a downloaded, speed-tested model it gives a fuller answer, streamed word by word, and can be stopped.
  * The model only explains the built-in help note for the question, in simple English (checked on real hardware in
    2.7.23: a small model writes Roman Urdu badly, mixing Urdu and Hindi script, and misused figures it was given).
    It is given no figures; any amount in its answer that the user did not type is removed and replaced by a note.
    An answer in another script, or one that repeats itself, is stopped and the built-in guide is shown instead.
    The model never changes an entry.
  * The engine starts only when needed and stops after a few idle minutes to free memory.
  * The owner's own AI server (Ollama over Tailscale, 2026-12-04, see ai_server.py), when set up and tested, answers
    instead of the PC's model, under the same rules. It is sent the question, the help note and the matching parts of
    KharchaBook's guide and the owner's notes (see Knowledge), plus the app's figures for a spending question.
  * Routine questions (owner-approved 2026-12-04, server only: the owner's qwen2.5:7b handled them on real hardware,
    the PC's small model did not): a question Ask finds no entries for gets a short general answer ("chat"), and a
    "why / explain" question about spending gets the app's exact figures explained ("explain"). Ask's own table stays
    the answer on screen; the AI text sits under it. Every amount in the AI text must be one of the app's FACTS or a
    figure the user typed; anything else is replaced by "[amount not checked]" (on real hardware the model invented a
    mason's daily rate). Rates and prices are never guessed.
  * Feedback for later training (owner 2026-12-04): each AI answer can be marked right or wrong, with the right answer
    written in. It is saved only in this PC's data folder (ai-feedback.jsonl); the owner's corrections are shown to the
    AI server as examples for similar questions, so it improves before any real training.
"""
import json, re, socket, subprocess, threading, time, urllib.request, uuid, os
from collections import OrderedDict
import ai_models, ai_server
from pathlib import Path

IDLE_STOP = 10 * 60
GUIDE_WORDS = {'kaise', 'kese', 'kaisay', 'kyun', 'kyu', 'kiyon', 'how', 'why', 'explain', 'samjhao', 'samjha', 'matlab', 'meaning',
               'should', 'chahiye', 'asset', 'liability', 'journal', 'debit', 'credit', 'depreciation', 'capital', 'equity',
               'double', 'accounting', 'accountant', 'record', 'likhun', 'likhna', 'likhein', 'darj', 'treat', 'difference', 'farq'}
GUIDE_PHRASES = ('kya hai', 'kya hota', 'what is', 'what are', 'kis head', 'konsa head', 'kaunsa head', 'which head', 'cash ya bank',
                 'cash or bank', 'asset ya expense', 'asset or expense', 'kahan likh', 'kaha likh', 'where do i', 'where should',
                 'kya karun', 'kya karu ', 'kya karoon', 'kya karein', 'what do i do', 'what should i do')

# Built-in accounting guide: short, plain, matching how KharchaBook actually records things. (topic, keywords, text)
GUIDE = [
    ('head', ('head', 'category', 'konsa', 'kaunsa', 'which head', 'kis head'),
     'A head is the category of the expense (Material, Labour, Registry, Utilities…). Pick the head by WHAT you paid for, not who you paid: '
     'cement, steel and bricks are Material; mistri and mazdoor wages are Labour; fees and stamp paper are Registry/Fees. '
     'If you are unsure, use Miscellaneous and fix it later in Tidy up — the amount does not change.'),
    ('cash_bank', ('cash', 'bank', 'paid from', 'jazzcash', 'easypaisa', 'cheque'),
     '“Paid from” says where the money came out of: Cash in hand, or a bank/wallet account. The expense head stays the same; only the money side changes. '
     'Diwan-e-Hisaab records the expense under its head and takes the money out of the account you choose. If you do not choose, the register’s default is used, and Needs Attention reminds you.'),
    ('advance', ('advance', 'peshgi', 'pehle'),
     'An advance to a contractor is money paid before the work is done. Record the payment as usual (head = the work, e.g. Labour) and link it to the contractor in Contractor Agreements as an advance; '
     'the agreement then shows paid / remaining. Money you still owe a supplier is a payable: Payables shows what is left to pay.'),
    ('asset_expense', ('asset', 'expense', 'machine', 'furniture', 'generator', 'depreciation'),
     'An expense is used up (cement in the wall, labour, fees). An asset is something you keep using for years (a generator, a mixer, a vehicle). '
     'For a house project, almost everything is project cost (expense into the project). Buy a tool you will reuse or resell? Ask your accountant whether to keep it as an asset; Diwan-e-Hisaab will not change it by itself.'),
    ('plot_price', ('plot', 'registry', 'transfer', 'stamp', 'acquisition'),
     'The plot’s purchase price is the register’s plot price; registry, transfer, stamp paper and dealer fees are acquisition costs. Together with construction they make the total project cost shown in Project picture.'),
    ('double_entry', ('double', 'debit', 'credit', 'journal', 'trial', 'balance sheet'),
     'You do not need to post debits and credits yourself. Every expense you save is posted automatically: the head’s expense account goes up (debit) and Cash/Bank goes down (credit). '
     'Accounts › Trial Balance and Balance Sheet show the result; a wrong posting is fixed with Journal Corrections, which keeps the original.'),
    ('refund', ('refund', 'wapas', 'return', 'adjustment', 'minus'),
     'Money that came back (returned material, a refund) is saved as an Adjustment in the same register: it is subtracted from the total, and the original entry stays as it was.'),
    # 2026-11-26 audit: more topics, written from the app's own screens.
    ('payables', ('payable', 'unpaid', 'udhaar', 'adhaar', 'baqi dena', 'owe', 'credit pe', 'part payment'),
     'Money you still owe a supplier is a payable. In the register open Project Tools › Payables, add the bill (supplier, amount, due date), and use Record payment each time you pay; it shows what is paid and what is left. '
     'A simple unpaid or part-paid expense can also be marked in the expense form.'),
    ('receivables', ('receivable', 'customer', 'client', 'invoice', 'lene hain', 'lena hai', 'wasooli', 'buyer'),
     'Money someone owes you (a buyer or client) is a receivable. Project Tools › Receivables records the invoice and each amount received, and shows what is still due; Credit Notes reduce an invoice.'),
    ('contractor', ('contractor', 'theka', 'thekedar', 'agreement', 'quote', 'quotation'),
     'Project Tools › Contractor Agreements keeps each contractor’s agreed amount or rate and the advances and payments linked to it, so you can see paid and remaining. '
     'Each payment is still saved as a normal expense, with the head for the work (for example Labour).'),
    ('opening', ('opening', 'shuru', 'pehle se', 'starting balance', 'beech mein', 'middle', 'already spent'),
     'If you start Diwan-e-Hisaab in the middle of a project, set the register’s opening amount in Edit Register (for a plot it is the plot price), then add new expenses as usual. '
     'Opening cash, bank and other account balances go in Accounts › Opening Balances, best done with your accountant.'),
    ('voucher', ('voucher', 'bill number', 'bill no', 'parchi', 'slip', 'multi-line', 'multi line'),
     'The voucher number is the number on the bill or your own slip; it helps you find the paper later. For one bill with several items use Project Tools › New Multi-line Voucher, and Print Bills (PDF) prints them.'),
    ('backup', ('backup', 'back up', 'restore', 'new pc', 'naya computer', 'naye computer', 'new computer', 'computer badal', 'format', 'merge', 'data safe'),
     'Diwan-e-Hisaab makes backups by itself; Settings › Backup & Recovery shows where and when, and can add a second folder such as another drive or Google Drive. '
     'On a new PC, install Diwan-e-Hisaab and choose Restore: Replace brings back everything, Merge adds a backup into the book that is already open.'),
    ('phone', ('phone', 'mobile app', 'android', 'sync', 'pair'),
     'Settings › Phone Access pairs the Android app with this PC once. Entries made on the phone are kept on the phone and arrive here when you sync on the same Wi-Fi; this PC keeps the main copy.'),
    ('payroll', ('payroll', 'salary', 'tankhwah', 'employee', 'staff', 'mulazim', 'naukar'),
     'Accounts › Payroll keeps each employee’s monthly salary, payments and advances, and shows what is still due. When you record a payment you can also add it to a register as an expense (ticked by default).'),
    ('stock', ('stock', 'inventory', 'kitna bacha', 'material left', 'store mein'),
     'Accounts › Stock Count tracks material in, used and left for each register (for example cement bags). It does not change any money total; the purchase itself is still saved as an expense.'),
    ('budget', ('budget', 'estimate', 'kitna lagega', 'project picture', 'money received', 'paise aaye', 'funds'),
     'Project Tools › Project Budget and Head Budgets hold what you plan to spend; Project Report and Project picture compare that with what you have spent. Money received records who gave money for the project.'),
    ('undo', ('undo', 'delete', 'galti', 'ghalat', 'galat', 'mistake', 'wrong entry', 'recently deleted'),
     'Every change is kept in History (Project Tools › Change History) and can usually be undone. A deleted entry goes to Recently Deleted on the left, where you can restore it. '
     'A wrong posting in the accounts is fixed with Journal Corrections, which keeps the original.'),
]
GENERAL_GUIDE = ('Diwan-e-Hisaab records each expense under a head, takes the money from the “Paid from” account, and keeps every change in History. '
                 'Ask about heads, cash or bank, advances, money owed, contractors, payroll, stock, budgets, backups, the phone or undoing a mistake — or ask about your spending, like “steel november”.')


# Questions about amounts go to Ask first (2026-11-27 review: "november total kya hai" and "how much did I spend on
# steel" had started going to the guide). They reach the guide only when they also clearly ask how to do something.
DATA_WORDS = {'total', 'totals', 'kitna', 'kitni', 'kitne', 'kitnay', 'much', 'spent', 'spend', 'kharcha', 'kharch', 'kharchay',
              'kharche', 'kul', 'sum', 'mahine', 'mahina', 'month', 'week', 'hafte', 'year', 'saal', 'aaj', 'today', 'kal',
              'yesterday', 'headwise', 'jan', 'january', 'feb', 'february', 'mar', 'march', 'apr', 'april', 'may', 'jun', 'june',
              'jul', 'july', 'aug', 'august', 'sep', 'sept', 'september', 'oct', 'october', 'nov', 'november', 'dec', 'december'}
HOWTO_WORDS = GUIDE_WORDS - {'how', 'asset', 'liability', 'capital', 'equity', 'double', 'accounting', 'accountant'}


# "Why is spending high / explain my spending": Ask shows the exact figures, and the AI server explains them.
EXPLAIN_WORDS = {'kyun', 'kyu', 'kiyon', 'kyon', 'why', 'samjhao', 'samjha', 'samjhaen', 'explain', 'zyada', 'ziada', 'zyda', 'compare',
                 'muqabla', 'mukabla', 'analysis', 'analyse', 'analyze', 'khulasa', 'summary', 'summarise', 'summarize'}


def route(question):
    """'guide' for how-to / accounting questions, 'explain' for "why / explain" questions about spending (Ask's figures,
    explained by the AI server when there is one), 'data' for everything else Ask can look up."""
    low = ' ' + re.sub(r'\s+', ' ', str(question or '').lower()) + ' '
    words = set(re.findall(r'[a-z]+', low))
    if words & EXPLAIN_WORDS and not (words & (HOWTO_WORDS - EXPLAIN_WORDS)) and not any(
            p in low for p in ('kahan likh', 'kaha likh', 'where do i', 'where should', 'how do i', 'how to ', 'how should')) and (
            words & DATA_WORDS or guide_answer(question)[0] == 'general'):   # "labour itni zyada kyun"; not "why is my balance sheet…"
        return 'explain'
    howto = words & HOWTO_WORDS or any(p in low for p in ('kahan likh', 'kaha likh', 'where do i', 'where should', 'how do i', 'how to ',
                                                         'how should', 'kya karun', 'kya karu ', 'kya karoon', 'kya karein'))
    if words & DATA_WORDS and not howto:
        return 'data'
    if words & GUIDE_WORDS or any(p in low for p in GUIDE_PHRASES) or low.strip().endswith('?') and words & {'kya', 'what', 'kaun', 'which'}:
        return 'guide'
    return 'data'


def guide_answer(question):
    low = str(question or '').lower()
    best, score = None, 0
    for topic, keys, text in GUIDE:
        s = sum(1 for k in keys if k in low)
        if s > score:
            best, score = (topic, text), s
    return best or ('general', GENERAL_GUIDE)


# ---------------------------------------------------------------- facts the model may use (computed by the app)
# A figure, with an optional "Rs" / "PKR" / "rupees" marker. A full stop after it ends the sentence ("Rs 999.");
# only digits after the point make it a decimal.
MONEYISH = re.compile(r'(?<![\w.])((?:rs\.?|pkr|rupees?)\s*)?(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(\s*(?:rupees?|rupay|rupaye|rs)\b)?(?!\w)(?!\.\d)', re.I)


def figures(text):
    """Amounts typed in the text (the user's own figures may come back in the answer)."""
    return {int(m.group(2).replace(',', '')) for m in MONEYISH.finditer(str(text or ''))}


def check_figures(text, allowed):
    """Remove any amount that is not one of the app's facts: every figure marked as rupees, and any other
    figure of 3+ digits except a year. Returns (text, removed_count)."""
    removed = 0
    def fix(m):
        nonlocal removed
        money = bool(m.group(1) or m.group(3))
        digits = m.group(2).replace(',', '')
        v = int(digits)
        if v in allowed or (not money and (len(digits) < 3 or 1900 <= v <= 2100)):   # small counts and years are fine
            return m.group(0)
        removed += 1
        return '[amount not checked]'
    return MONEYISH.sub(fix, text), removed


SYSTEM = ('You explain one help note from Diwan-e-Hisaab, an offline expense app for a house-building project in Pakistan, to a user who is not an accountant.\n'
          'Write ONLY in simple English with English letters, even if the user writes Roman Urdu. Never use Urdu, Arabic or Hindi script.\n'
          "Use 2 or 3 short sentences. Say only what the HELP NOTE (and the KHARCHABOOK GUIDE, when given) says, applied to the user's question, in plainer words. "
          'Do not add rules, numbers or amounts. Do not decide for the user: if the note says to ask the accountant or to choose, say so. '
          'Never say you saved, changed or posted anything.')
# Another script (Urdu/Arabic, Hindi) means the model has lost the thread: stop and show the built-in guide.
OTHER_SCRIPT = re.compile('[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u0900-\u097F\uFB50-\uFDFF\uFE70-\uFEFF]')


def looping(text):
    """True when the answer keeps repeating the same few words (seen on real hardware)."""
    w = re.findall(r'\w+', text.lower())
    if len(w) < 24:
        return False
    tail = w[-24:]
    for n in (2, 3, 4):
        grams = [' '.join(tail[i:i + n]) for i in range(len(tail) - n + 1)]
        if max(grams.count(g) for g in set(grams)) * n >= 16:
            return True
    return False


MAX_SENTENCES = 3


def first_sentences(text, n=MAX_SENTENCES):
    """The first n complete sentences, or None while fewer are written (a small model rambles past its brief)."""
    ends = [m.end() for m in re.finditer(r'(?<!\bRs)(?<!\brs)(?<!\be\.g)(?<!\bi\.e)(?<!\betc)(?<!\bNo)[.!?](?=\s)', text)]
    return text[:ends[n - 1]].strip() if len(ends) >= n else None


# ---------------------------------------------------------------- routine questions on the owner's AI server
GLOSSARY = ('Words the user may use (Roman Urdu): bajri = crushed stone (gravel aggregate), ret = sand, sariya = steel bars, '
            'lenter/lintel = roof slab (RCC), mistri = mason, mazdoor = labourer, thekedar = contractor, theka = contract, '
            'dihari = daily wage, naqsha = house plan, plaster, tarai = curing with water, bhrai = filling, kharcha = spending, '
            'mahina = month, lakh = 100,000, crore = 10 million.')
RULES = ('Write ONLY in simple English with English letters, even if the user writes Roman Urdu. Never use Urdu, Arabic or Hindi script. '
         'Use at most 4 short sentences. Never invent amounts, rates, prices, wages, dates or quantities. '
         'If the user asks for a rate or price, or whether a quote or demand is fair, say you do not have local rates and suggest comparing '
         '2-3 quotes from the area; never say a price is fair or correct. For safety of the structure (cracks, columns, slab, foundation) advise '
         'asking a qualified engineer. You cannot see, save or change the user\'s entries; never say you did.')
CHAT_SYSTEM = ('You help the owner of Diwan-e-Hisaab, an offline app that records spending for building a house in Pakistan. '
               'Answer the question with practical, general advice. ' + RULES + '\n' + GLOSSARY)
EXPLAIN_SYSTEM = ('You explain the user\'s own spending, recorded in Diwan-e-Hisaab (building a house in Pakistan). '
                  'FACTS below were computed exactly by the app from the user\'s entries. Explain them in answer to the question: say which '
                  'heads or items make the biggest part or changed most. Copy amounts exactly as written in FACTS (for example Rs 412,500); '
                  'do not add, subtract or round amounts yourself. ' + RULES + '\n' + GLOSSARY)
MAX_CHAT_SENTENCES = 4
FEEDBACK_LOCK = threading.Lock()


def rs(n):
    return 'Rs ' + format(int(round(n)), ',')


def _previous(period, today=None):
    """The period of the same length just before this one (a whole month, or this month so far, compares with
    the whole month before it)."""
    import datetime as dt
    f, t = dt.date.fromisoformat(period['from']), dt.date.fromisoformat(period['to'])
    n = (t - f).days + 1
    today = today or dt.date.today()
    month_end = (f.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
    if f.day == 1 and (t == month_end or t == today):   # a month (also "this month" so far)
        pt = f - dt.timedelta(days=1); pf = pt.replace(day=1)
    else:
        pt = f - dt.timedelta(days=1); pf = pt - dt.timedelta(days=n - 1)
    return {'from': pf.isoformat(), 'to': pt.isoformat(), 'label': f'{pf.isoformat()} to {pt.isoformat()}'}


def facts(c, question):
    """(text, kind) of exact figures for the question, computed by Ask from the saved entries; (None, kind) when
    there are none. The text lists every amount the AI may use."""
    import ask
    a = ask.answer(c, question)
    if a['kind'] in ('empty', 'nothing'):
        return None, a['kind']
    u = a['understood']
    out = ['Understood as: ' + ', '.join(x for x in [
        ('item ' + ' '.join(u['item_words'])) if u.get('item_words') else '',
        ('period ' + u['period']['label'] + f" ({u['period']['from']} to {u['period']['to']})") if u.get('period') else 'all dates',
        ('register ' + u['ledger']['name']) if u.get('ledger') else 'all registers'] if x) + '.']
    if a['kind'] == 'owed':
        out.append(f"Still to pay: {rs(a['amount'])} in {a['count']} unpaid bills.")
        out += [f"- {o['party']}: {rs(o['outstanding'])} ({o['bills']} bills)" for o in a['owed'][:8]]
        return '\n'.join(out), a['kind']
    if a['kind'] == 'people':
        out.append(f"Paid to people: {rs(a['amount'])} in {a['count']} entries.")
        out += [f"- {p['name']}: {rs(p['amount'])} ({p['count']} entries)" for p in a['people'][:8]]
        return '\n'.join(out), a['kind']
    out.append(f"Total spent: {rs(a['amount'])} in {a['count']} entries" + (f" from {a['first']} to {a['last']}." if a.get('first') else '.'))
    if a.get('by_head'):
        out.append('By head (largest first):')
        out += [f"- {h['head']}: {rs(h['amount'])} ({h['share']}%)" + (f"; main items: {', '.join(i['item'] for i in h['items'])}" if h.get('items') else '')
                for h in a['by_head'][:6]]
    if a.get('quantities'):
        out.append('Quantity: ' + ', '.join(f"{q['qty']:g} {q['unit']}" for q in a['quantities']))
    if a.get('rates'):
        out.append('Rates paid (latest): ' + '; '.join(f"{r['date']} {rs(r['price'])}{(' per ' + r['unit']) if r['unit'] else ''}" for r in a['rates'][-4:]))
    if len(a.get('by_month') or []) > 1:
        out.append('By month: ' + '; '.join(f"{m['month']} {rs(m['amount'])}" for m in a['by_month'][-6:]))
    if u.get('period'):
        try:
            prev = _previous(u['period'])
            rows = ask._rows(c, u['ledger']['id'] if u.get('ledger') else None, prev)
            if u.get('item_words'):
                match = ask._ask_matcher(u['search'])
                rows = [r for r in rows if match(r)]
            p = ask._summary(rows)
            diff = a['amount'] - p['amount']
            out.append(f"Period before ({prev['from']} to {prev['to']}): {rs(p['amount'])} in {p['count']} entries. "
                       f"Difference: {rs(abs(diff))} {'more' if diff >= 0 else 'less'} this period.")
            out += [f"- before, {h['head']}: {rs(h['amount'])}" for h in p['by_head'][:4]]
        except Exception:   # noqa: BLE001 - the comparison is extra; the main figures stand alone
            pass
    return '\n'.join(out), a['kind']


def _words(text):
    return {w for w in re.findall(r'[a-z]+', str(text or '').lower()) if len(w) > 2}


# ---------------------------------------------------------------- the guide the AI reads (owner 2026-12-04)
GUIDE_FILE = Path(__file__).resolve().parent / 'static' / 'ai' / 'kharchabook-guide.md'
NOTES_TEMPLATE = ('Your notes for the KharchaBook AI\n'
                  '================================\n'
                  'Write anything the AI should know, in English or Roman Urdu. Leave an empty line between notes.\n'
                  'The AI reads the notes that match each question. Keep money figures out: amounts here are not checked\n'
                  'against your entries and are removed from answers. Lines starting with # are ignored.\n'
                  '\n'
                  '# Example (remove the # to use it):\n'
                  '# Hamara mistri Akram hai, us ki dihari Labour head mein likhte hain.\n')
STOP = {'the', 'and', 'for', 'you', 'your', 'are', 'with', 'this', 'that', 'kya', 'hai', 'hain', 'mein', 'main', 'aur', 'how',
        'what', 'kar', 'karo', 'karun', 'kaise', 'kese', 'kahan', 'from', 'into', 'can', 'not', 'one'}
NOTES_INTRO = ('Your notes for the KharchaBook AI', 'Write anything the AI', 'The AI reads the notes', 'against your entries')


def _sections(text, source):
    """Split a guide into sections: '## ' headings with a 'Keywords:' line, or blank-line paragraphs (the owner's notes)."""
    out = []
    if source == 'guide':
        for part in re.split(r'(?m)^## ', text)[1:]:
            title, _, body = part.partition('\n')
            m = re.match(r'\s*Keywords:\s*(.*)', body)
            keys = [k.strip().lower() for k in m.group(1).split(',') if k.strip()] if m else []
            body = body[m.end():] if m else body
            out.append({'title': title.strip(), 'keys': keys, 'body': body.strip(), 'source': source})
        return out
    lines = [l for l in text.splitlines() if not l.lstrip().startswith('#') and not (l.strip() and set(l.strip()) <= set('=-'))]
    for para in re.split(r'\n\s*\n', '\n'.join(lines)):
        para = '\n'.join(l for l in para.strip().splitlines() if not l.startswith(NOTES_INTRO)).strip()
        if para:
            out.append({'title': '', 'keys': [], 'body': para[:800], 'source': source})
    return out


class Knowledge:
    """KharchaBook's guide (shipped with the app) and the owner's own notes (data folder), searched by word match.
    The closest sections go to the AI server with each question, so it answers from the guide, not from memory."""
    def __init__(self, guide=GUIDE_FILE, notes=None):
        self.guide, self.notes = Path(guide), (Path(notes) if notes else None)
        self._cache = {}

    def _load(self, path, source):
        try:
            st = path.stat()
        except (OSError, AttributeError):
            return []
        key = (st.st_mtime_ns, st.st_size)
        hit = self._cache.get(path)
        if hit and hit[0] == key:
            return hit[1]
        secs = _sections(path.read_text(encoding='utf-8', errors='replace')[:200_000], source)
        self._cache[path] = (key, secs)
        return secs

    def ensure_notes(self):
        """The owner's notes file, made from the template the first time."""
        if not self.notes:
            raise ValueError('Notes cannot be kept here.')
        if not self.notes.exists():
            self.notes.parent.mkdir(parents=True, exist_ok=True)
            self.notes.write_text(NOTES_TEMPLATE, encoding='utf-8')
        return self.notes

    def counts(self):
        return {'guide': len(self._load(self.guide, 'guide')), 'notes': len(self._load(self.notes, 'notes')) if self.notes else 0,
                'notes_path': str(self.notes) if self.notes else None}

    def search(self, question, n=3):
        """Up to n guide sections and 2 of the owner's notes that match the question, best first."""
        low = ' ' + re.sub(r'\s+', ' ', str(question or '').lower()) + ' '
        words = _words(low) - STOP
        def score(sec):
            s = 0.0
            for k in sec['keys']:
                if (' ' + k + ' ' in low) if ' ' in k else (k in words):
                    s += 3 if ' ' in k else 2
            s += len(words & (_words(sec['title']) - STOP)) * 1.5
            s += min(3, len(words & (_words(sec['body']) - STOP)) * 0.5)
            return s
        res = []
        sources = ((self._load(self.guide, 'guide'), n, 2), (self._load(self.notes, 'notes') if self.notes else [], 2, 0.5))
        for secs, limit, floor in sources:
            ranked = sorted(((score(x), i, x) for i, x in enumerate(secs)), key=lambda t: (-t[0], t[1]))
            res += [x for sc, _, x in ranked[:limit] if sc >= floor]
        return res


class Feedback:
    """The owner's ratings and corrections, one JSON line each, in this PC's data folder only."""
    def __init__(self, path=None):
        self.path, self._cache = (Path(path) if path else None), (None, [])

    def add(self, rec):
        if not self.path:
            raise ValueError('Feedback cannot be saved here.')
        with FEEDBACK_LOCK:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')

    def all(self):
        """Latest rating per answer (a second rating of the same answer replaces the first)."""
        if not self.path or not self.path.exists():
            return []
        st = self.path.stat()
        key = (st.st_mtime_ns, st.st_size)
        if self._cache[0] == key:
            return self._cache[1]
        by = OrderedDict()
        with FEEDBACK_LOCK, open(self.path, encoding='utf-8') as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and r.get('id'):
                    by.pop(r['id'], None); by[r['id']] = r
        recs = list(by.values())
        self._cache = (key, recs)
        return recs

    def counts(self):
        recs = self.all()
        return {'good': sum(1 for r in recs if r.get('good')), 'wrong': sum(1 for r in recs if not r.get('good')),
                'corrections': sum(1 for r in recs if r.get('better')), 'path': str(self.path) if self.path else None,
                'exists': bool(self.path and self.path.exists())}

    def examples(self, question, mode, n=2):
        """Up to n of the owner's own corrections (or answers marked right) for similar questions, closest first.
        Corrections for spending questions are not used: their figures belong to another day's entries."""
        q = _words(question)
        best = []
        for r in self.all():
            text = (r.get('better') or '').strip() or (r.get('answer') if r.get('good') else '')
            if not text or r.get('mode') == 'explain' or mode == 'explain':
                continue
            shared = len(q & _words(r.get('question')))
            if shared >= 2 or (shared and len(q) <= 2):
                best.append((shared + (0.5 if r.get('better') else 0), r.get('question'), text.strip()[:600]))
        best.sort(key=lambda x: -x[0])
        return [(qq, tt) for _, qq, tt in best[:n]]


class _Either:
    """Stop flag for the stream: the owner pressed Stop, or the answer was judged unclear."""
    def __init__(self, *events): self.events = events
    def is_set(self): return any(e.is_set() for e in self.events)


class Engine:
    """llama-server started on demand on a free local port; stopped after IDLE_STOP seconds without use."""
    def __init__(self):
        self.proc, self.base, self.model, self.last = None, None, None, 0
        self.lock = threading.Lock()
        threading.Thread(target=self._idle, daemon=True).start()

    def _idle(self):
        while True:
            time.sleep(30)
            with self.lock:
                if self.proc and time.time() - self.last > IDLE_STOP:
                    self._stop()

    def _stop(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except Exception:
                self.proc.kill()
        self.proc, self.base, self.model = None, None, None

    def stop(self):
        with self.lock:
            self._stop()

    def ensure(self, exe, model):
        with self.lock:
            self.last = time.time()
            if self.proc and self.proc.poll() is None and self.model == str(model):
                return self.base
            self._stop()
            s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
            flags = 0x08000000 if os.name == 'nt' else 0
            self.proc = subprocess.Popen([str(exe), '-m', str(model), '--host', '127.0.0.1', '--port', str(port), '-c', '4096', '--no-webui'],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
            ai_models.bind_to_app(self.proc)                 # closes with the app, even after os._exit or a crash
            self.base, self.model = f'http://127.0.0.1:{port}', str(model)
            proc, base = self.proc, self.base
        return self._wait(proc, base)

    def _wait(self, proc, base):
        """Wait for this engine to be healthy. If another answer started or stopped the engine meanwhile,
        its address is not this caller's answer: say so instead of reporting the wrong model as ready."""
        for _ in range(240):
            if self.proc is not proc:
                raise RuntimeError('The AI engine changed while starting. Try again.')
            if proc.poll() is not None:
                raise RuntimeError('The AI engine could not start on this PC.')
            try:
                with urllib.request.urlopen(base + '/health', timeout=2) as r:
                    if r.status == 200:
                        return base
            except Exception:
                time.sleep(0.5)
        raise RuntimeError('The AI engine took too long to start.')


def stream_chat(base, messages, stop, on_text, max_tokens=220):
    """OpenAI-style streaming from llama-server; calls on_text(piece). Returns when done or stopped."""
    body = json.dumps({'messages': messages, 'stream': True, 'max_tokens': max_tokens, 'temperature': 0.2, 'repeat_penalty': 1.15}).encode()
    req = urllib.request.Request(base + '/v1/chat/completions', data=body, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=300) as r:
        for raw in r:
            if stop.is_set():
                return
            line = raw.decode('utf-8', 'replace').strip()
            if not line.startswith('data:'):
                continue
            data = line[5:].strip()
            if data == '[DONE]':
                return
            try:
                piece = json.loads(data)['choices'][0].get('delta', {}).get('content') or ''
            except (ValueError, KeyError, IndexError):
                continue
            if piece:
                on_text(piece)


class Chat:
    """One answer at a time: a new question stops the previous one, so the screen never shows two answers."""
    def __init__(self, manager, engine=None, streamer=None, server_streamer=None, feedback=None, where='pc', knowledge=None):
        self.m, self.engine, self.streamer = manager, engine or Engine(), streamer or stream_chat
        self.server_streamer = server_streamer or ai_server.stream_chat
        self.fb, self.where, self.kb = feedback or Feedback(), where, knowledge or Knowledge()
        self.cur = None
        self.recent = OrderedDict()                           # finished answers that can still be rated
        self.lock = threading.Lock()

    def model_ready(self):
        """('server', base, model) for the owner's tested AI server, (exe, model, id) for the PC's model, or None."""
        srv = self.m.server_in_use()
        if srv:
            return ('server',) + tuple(srv)
        a = self.m._get() or {}
        active = a.get('active')
        if not active or not (a.get('speed') or {}).get('ok'):
            return None
        exe, model = self.m.engine_path(), self.m.model_path(active)
        return (exe, model, active) if exe and model else None

    def ask(self, c, question, force=False, use_model=True, mode=None):
        q = re.sub(r'\s+', ' ', str(question or '')).strip()[:500]
        if not q:
            raise ValueError('Type a question.')
        if mode in ('chat', 'explain', 'auto'):
            return self._routine(c, q, mode, use_model)
        r = route(q)
        if r == 'guide' and use_model and guide_answer(q)[0] == 'general' and self.m.server_in_use():
            return self._routine(c, q, 'chat', use_model)     # no help note fits ("bajri aur ret mein farq"): the server answers
        if r in ('data', 'explain') and not force:
            # Ask answers this exactly; the model stays silent. `chat` / `explain` tell the screen that after Enter the
            # owner's AI server can add a general answer (nothing found) or explain Ask's figures.
            chat = bool(self.m.server_in_use())
            return {'route': 'data', 'chat': chat, 'explain': chat and r == 'explain'}
        topic, text = guide_answer(q)
        ready = self.model_ready() if use_model else None
        probe = ready if use_model else self.model_ready()
        available = bool(probe)
        kind = lambda x: ('server' if x[0] == 'server' else 'pc') if x else None
        with self.lock:
            if self.cur:
                self.cur['stop'].set()                        # the newer question replaces the older answer
            ans = {'id': uuid.uuid4().hex, 'route': 'guide', 'question': q, 'topic': topic, 'guide': text, 'state': 'done' if not ready else 'starting',
                   'text': '', 'removed': 0, 'model': ready[2] if ready else None, 'ai_available': available,
                   'source': kind(ready), 'ai_source': kind(probe), 'stop': threading.Event(), 'started': time.time()}
            self.cur = ans
        return self._start(ans, ready)

    def _start(self, ans, ready):
        out = self.public(ans)                                # the first answer the screen sees, taken before work starts
        if ready:
            threading.Thread(target=self._run, args=(ans, ready), daemon=True).start()
        return out

    def _routine(self, c, q, mode, use_model):
        """A routine question on the owner's AI server: 'chat' (general advice), 'explain' (Ask's exact figures,
        explained) or 'auto' (the phone: how-to questions get the guide, the rest explain or chat)."""
        ready = self.model_ready() if use_model else None
        if not ready or ready[0] != 'server':
            return {'route': 'data', 'chat': False, 'explain': False}
        if mode == 'auto':
            if route(q) == 'guide':
                return self.ask(c, q, force=True)
            mode = 'explain'
        text = None
        if mode == 'explain' and c is not None:
            text, _ = facts(c, q)
        if not text:
            mode = 'chat'                                     # no entries match: a general answer, with no figures
        with self.lock:
            if self.cur:
                self.cur['stop'].set()
            ans = {'id': uuid.uuid4().hex, 'route': mode, 'question': q, 'topic': None, 'guide': '', 'facts': text, 'state': 'starting',
                   'text': '', 'removed': 0, 'model': ready[2], 'ai_available': True, 'source': 'server', 'ai_source': 'server',
                   'stop': threading.Event(), 'started': time.time()}
            self.cur = ans
        return self._start(ans, ready)

    def messages(self, ans, server):
        """What the model is sent: the rules, the help note or the app's figures, the owner's own corrections for
        similar questions (server only), and the question."""
        mode = ans['route']
        if mode == 'chat':
            system = CHAT_SYSTEM
        elif mode == 'explain':
            system = EXPLAIN_SYSTEM + '\nFACTS:\n' + ans['facts']
        else:
            system = SYSTEM + '\nHELP NOTE: ' + ans['guide']
        if server:   # the server reads the matching parts of KharchaBook's guide and the owner's notes (the PC's small model does not)
            secs = self.kb.search(ans['question'])
            guide = [x for x in secs if x['source'] == 'guide']
            notes = [x for x in secs if x['source'] == 'notes']
            if guide:
                system += '\nKHARCHABOOK GUIDE (how the app works; use it when it answers the question, never contradict it):\n' + \
                    '\n\n'.join(f"{x['title']}: {x['body']}" for x in guide)
            if notes:
                system += "\nTHE OWNER'S OWN NOTES (follow them):\n" + '\n\n'.join(x['body'] for x in notes)
        msgs = [{'role': 'system', 'content': system}]
        if server:
            for q, a in self.fb.examples(ans['question'], mode):
                msgs += [{'role': 'user', 'content': q}, {'role': 'assistant', 'content': a}]
        return msgs + [{'role': 'user', 'content': ans['question']}]

    def _run(self, ans, ready):
        exe, model, name = ready
        server = exe == 'server'
        allowed = figures(ans['question']) | figures(ans.get('facts'))   # amounts the user typed, and the app's figures
        limit = MAX_SENTENCES if ans['route'] == 'guide' else MAX_CHAT_SENTENCES
        unclear, enough = threading.Event(), threading.Event()
        try:
            # For the server, `model` holds its address and `name` the model. The address is checked again before
            # every answer (still private, still reachable).
            base = ai_server.ready(model) if server else self.engine.ensure(exe, model)
            if ans['stop'].is_set():
                ans['state'] = 'stopped'; return
            ans['state'] = 'writing'
            msgs = self.messages(ans, server)
            raw = []
            def on(piece):
                if unclear.is_set() or enough.is_set():
                    return
                raw.append(piece); joined = ''.join(raw)
                if OTHER_SCRIPT.search(joined) or looping(joined):
                    unclear.set(); ans['text'], ans['removed'] = '', 0
                    return
                short = first_sentences(joined, limit)
                if short:
                    enough.set(); joined = short
                ans['text'], ans['removed'] = check_figures(joined, allowed)
                self.engine.last = time.time()
            if server:
                self.server_streamer(base, msgs, _Either(ans['stop'], unclear, enough), on, max_tokens=220 if ans['route'] == 'guide' else 300, model=name)
            else:
                self.streamer(base, msgs, _Either(ans['stop'], unclear, enough), on)
            if unclear.is_set():
                ans['state'], ans['error'], ans['text'] = 'error', 'its answer was not clear', ''
            else:
                final = 'stopped' if ans['stop'].is_set() and not enough.is_set() else 'done'
                if final == 'done' and not ans['text'].strip():
                    ans['error'], final = 'it gave an empty answer', 'error'
                if final == 'done':
                    with self.lock:                           # can be rated as soon as the screen sees "done"
                        self.recent[ans['id']] = ans
                        while len(self.recent) > 30:
                            self.recent.popitem(last=False)
                ans['state'] = final
        except Exception as e:   # noqa: BLE001 - shown plainly; the built-in guide answer stays visible
            ans['state'], ans['error'] = 'error', str(e)[:200]

    def rate(self, answer_id, good, better=''):
        """Save the owner's verdict on one AI answer (and the right answer, if written) on this PC only."""
        a = self.recent.get(str(answer_id or ''))
        if not a:
            raise ValueError('This answer can no longer be rated. Ask again and rate the new answer.')
        better = re.sub(r'[ \t]+', ' ', str(better or '')).strip()[:1000]
        if good and better:
            better = ''                                       # a right answer needs no correction
        self.fb.add({'id': a['id'], 'at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'where': self.where, 'mode': a['route'],
                     'question': a['question'], 'facts': a.get('facts'), 'help_note': a.get('guide') or None, 'answer': a['text'],
                     'good': bool(good), 'better': better, 'model': a.get('model'), 'source': a.get('source')})
        a['rated'] = 'good' if good else 'wrong'
        return {'ok': True, 'rated': a['rated']}

    def get(self, answer_id):
        a = self.cur
        if not a or a['id'] != answer_id:
            return {'id': answer_id, 'state': 'replaced'}
        return self.public(a)

    def stop(self, answer_id=None):
        a = self.cur
        if a and (answer_id in (None, a['id'])):
            a['stop'].set()
            if a['state'] in ('starting', 'writing'):
                a['state'] = 'stopped'

    @staticmethod
    def public(a):
        return {k: a.get(k) for k in ('id', 'route', 'question', 'topic', 'guide', 'state', 'text', 'removed', 'model', 'error', 'ai_available', 'source', 'ai_source', 'rated')} | {'ms': int((time.time() - a['started']) * 1000)}
