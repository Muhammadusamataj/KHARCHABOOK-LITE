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
    instead of the PC's model, under the same rules; only the question and the help note are sent to it.
"""
import json, re, socket, subprocess, threading, time, urllib.request, uuid, os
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
     'KharchaBook records the expense under its head and takes the money out of the account you choose. If you do not choose, the register’s default is used, and Needs Attention reminds you.'),
    ('advance', ('advance', 'peshgi', 'pehle'),
     'An advance to a contractor is money paid before the work is done. Record the payment as usual (head = the work, e.g. Labour) and link it to the contractor in Contractor Agreements as an advance; '
     'the agreement then shows paid / remaining. Money you still owe a supplier is a payable: Payables shows what is left to pay.'),
    ('asset_expense', ('asset', 'expense', 'machine', 'furniture', 'generator', 'depreciation'),
     'An expense is used up (cement in the wall, labour, fees). An asset is something you keep using for years (a generator, a mixer, a vehicle). '
     'For a house project, almost everything is project cost (expense into the project). Buy a tool you will reuse or resell? Ask your accountant whether to keep it as an asset; KharchaBook will not change it by itself.'),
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
     'If you start KharchaBook in the middle of a project, set the register’s opening amount in Edit Register (for a plot it is the plot price), then add new expenses as usual. '
     'Opening cash, bank and other account balances go in Accounts › Opening Balances, best done with your accountant.'),
    ('voucher', ('voucher', 'bill number', 'bill no', 'parchi', 'slip', 'multi-line', 'multi line'),
     'The voucher number is the number on the bill or your own slip; it helps you find the paper later. For one bill with several items use Project Tools › New Multi-line Voucher, and Print Bills (PDF) prints them.'),
    ('backup', ('backup', 'back up', 'restore', 'new pc', 'naya computer', 'naye computer', 'new computer', 'computer badal', 'format', 'merge', 'data safe'),
     'KharchaBook makes backups by itself; Settings › Backup & Recovery shows where and when, and can add a second folder such as another drive or Google Drive. '
     'On a new PC, install KharchaBook and choose Restore: Replace brings back everything, Merge adds a backup into the book that is already open.'),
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
GENERAL_GUIDE = ('KharchaBook records each expense under a head, takes the money from the “Paid from” account, and keeps every change in History. '
                 'Ask about heads, cash or bank, advances, money owed, contractors, payroll, stock, budgets, backups, the phone or undoing a mistake — or ask about your spending, like “steel november”.')


# Questions about amounts go to Ask first (2026-11-27 review: "november total kya hai" and "how much did I spend on
# steel" had started going to the guide). They reach the guide only when they also clearly ask how to do something.
DATA_WORDS = {'total', 'totals', 'kitna', 'kitni', 'kitne', 'kitnay', 'much', 'spent', 'spend', 'kharcha', 'kharch', 'kharchay',
              'kharche', 'kul', 'sum', 'mahine', 'mahina', 'month', 'week', 'hafte', 'year', 'saal', 'aaj', 'today', 'kal',
              'yesterday', 'headwise', 'jan', 'january', 'feb', 'february', 'mar', 'march', 'apr', 'april', 'may', 'jun', 'june',
              'jul', 'july', 'aug', 'august', 'sep', 'sept', 'september', 'oct', 'october', 'nov', 'november', 'dec', 'december'}
HOWTO_WORDS = GUIDE_WORDS - {'how', 'asset', 'liability', 'capital', 'equity', 'double', 'accounting', 'accountant'}


def route(question):
    """'guide' for how-to / accounting questions, 'data' for everything Ask can look up."""
    low = ' ' + re.sub(r'\s+', ' ', str(question or '').lower()) + ' '
    words = set(re.findall(r'[a-z]+', low))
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


SYSTEM = ('You explain one help note from KharchaBook Lite, an offline expense app for a house-building project in Pakistan, to a user who is not an accountant.\n'
          'Write ONLY in simple English with English letters, even if the user writes Roman Urdu. Never use Urdu, Arabic or Hindi script.\n'
          "Use 2 or 3 short sentences. Say only what the HELP NOTE says, applied to the user's question, in plainer words. "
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
        for _ in range(240):
            if self.proc is None or self.proc.poll() is not None:
                raise RuntimeError('The AI engine could not start on this PC.')
            try:
                with urllib.request.urlopen(self.base + '/health', timeout=2) as r:
                    if r.status == 200:
                        return self.base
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
    def __init__(self, manager, engine=None, streamer=None, server_streamer=None):
        self.m, self.engine, self.streamer = manager, engine or Engine(), streamer or stream_chat
        self.server_streamer = server_streamer or ai_server.stream_chat
        self.cur = None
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

    def ask(self, c, question, force=False, use_model=True):
        q = re.sub(r'\s+', ' ', str(question or '')).strip()[:500]
        if not q:
            raise ValueError('Type a question.')
        r = route(q)
        if r == 'data' and not force:
            return {'route': 'data'}                         # Ask answers this exactly; the model stays silent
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
        out = self.public(ans)                                # the first answer the screen sees, taken before work starts
        if ready:
            threading.Thread(target=self._run, args=(ans, ready), daemon=True).start()
        return out

    def _run(self, ans, ready):
        exe, model, name = ready
        server = exe == 'server'
        allowed = figures(ans['question'])   # amounts the user typed
        unclear, enough = threading.Event(), threading.Event()
        try:
            # For the server, `model` holds its address and `name` the model. The address is checked again before
            # every answer (still private, still reachable).
            base = ai_server.ready(model) if server else self.engine.ensure(exe, model)
            if ans['stop'].is_set():
                ans['state'] = 'stopped'; return
            ans['state'] = 'writing'
            msgs = [{'role': 'system', 'content': SYSTEM + '\nHELP NOTE: ' + ans['guide']}, {'role': 'user', 'content': ans['question']}]
            raw = []
            def on(piece):
                if unclear.is_set() or enough.is_set():
                    return
                raw.append(piece); joined = ''.join(raw)
                if OTHER_SCRIPT.search(joined) or looping(joined):
                    unclear.set(); ans['text'], ans['removed'] = '', 0
                    return
                short = first_sentences(joined)
                if short:
                    enough.set(); joined = short
                ans['text'], ans['removed'] = check_figures(joined, allowed)
                self.engine.last = time.time()
            if server:
                self.server_streamer(base, msgs, _Either(ans['stop'], unclear, enough), on, model=name)
            else:
                self.streamer(base, msgs, _Either(ans['stop'], unclear, enough), on)
            if unclear.is_set():
                ans['state'], ans['error'], ans['text'] = 'error', 'its answer was not clear', ''
            else:
                ans['state'] = 'stopped' if ans['stop'].is_set() and not enough.is_set() else 'done'
        except Exception as e:   # noqa: BLE001 - shown plainly; the built-in guide answer stays visible
            ans['state'], ans['error'] = 'error', str(e)[:200]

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
        return {k: a.get(k) for k in ('id', 'route', 'question', 'topic', 'guide', 'state', 'text', 'removed', 'model', 'error', 'ai_available', 'source', 'ai_source')} | {'ms': int((time.time() - a['started']) * 1000)}
