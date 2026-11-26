"""AI answers and accounting guide (AI Phase C, owner-approved 2026-11-26).

Rules (from the owner's earlier AI app, which answered twice, slowly, and invented things):
  * ONE question -> ONE answer. Questions the saved entries can answer exactly go to Ask (no model). How-to and
    accounting questions go to the guide. The model never adds a second answer on its own.
  * The guide always works: built-in plain answers for common accounting questions, even with no model downloaded.
    With a downloaded, speed-tested model it gives a fuller answer, streamed word by word, and can be stopped.
  * Figures come only from the app. The model sees facts the app computed from the database; any amount in its
    answer that is not one of those facts is removed and replaced by a note. The model never changes an entry.
  * The engine starts only when needed and stops after a few idle minutes to free memory.
"""
import json, re, socket, subprocess, threading, time, urllib.request, uuid, os
from pathlib import Path

IDLE_STOP = 10 * 60
GUIDE_WORDS = {'kaise', 'kese', 'kaisay', 'kyun', 'kyu', 'kiyon', 'how', 'why', 'explain', 'samjhao', 'samjha', 'matlab', 'meaning',
               'should', 'chahiye', 'asset', 'liability', 'journal', 'debit', 'credit', 'depreciation', 'capital', 'equity',
               'double', 'accounting', 'accountant', 'record', 'likhun', 'likhna', 'likhein', 'darj', 'treat', 'difference', 'farq'}
GUIDE_PHRASES = ('kya hai', 'kya hota', 'what is', 'what are', 'kis head', 'konsa head', 'kaunsa head', 'which head', 'cash ya bank',
                 'cash or bank', 'asset ya expense', 'asset or expense', 'kahan likh', 'kaha likh', 'where do i', 'where should')

# Built-in accounting guide: short, plain, matching how KharchaBook actually records things. (topic, keywords, text)
GUIDE = [
    ('head', ('head', 'category', 'konsa', 'kaunsa', 'which head', 'kis head'),
     'A head is the category of the expense (Material, Labour, Registry, Utilities…). Pick the head by WHAT you paid for, not who you paid: '
     'cement, steel and bricks are Material; mistri and mazdoor wages are Labour; fees and stamp paper are Registry/Fees. '
     'If you are unsure, use Miscellaneous and fix it later in Tidy up — the amount does not change.'),
    ('cash_bank', ('cash', 'bank', 'paid from', 'jazzcash', 'easypaisa', 'cheque'),
     '“Paid from” says where the money came out of: Cash in hand, or a bank/wallet account. The expense head stays the same; only the money side changes. '
     'KharchaBook records the expense under its head and takes the money out of the account you choose. If you do not choose, the register’s default is used, and Needs Attention reminds you.'),
    ('advance', ('advance', 'peshgi', 'pehle', 'adhaar', 'udhaar'),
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
]
GENERAL_GUIDE = ('KharchaBook records each expense under a head, takes the money from the “Paid from” account, and keeps every change in History. '
                 'Ask about heads, cash or bank, advances, assets, refunds or the plot price — or ask about your spending, like “steel november”.')


def route(question):
    """'guide' for how-to / accounting questions, 'data' for everything Ask can look up."""
    low = ' ' + re.sub(r'\s+', ' ', str(question or '').lower()) + ' '
    words = set(re.findall(r'[a-z]+', low))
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
def facts(c):
    regs = []
    for r in c.execute("SELECT l.id,l.name,l.type,l.opening, count(e.id) n, coalesce(sum(CASE WHEN e.direction='adjustment' THEN -e.amount ELSE e.amount END),0) total "
                       "FROM ledgers l LEFT JOIN expenses e ON e.ledger_id=l.id GROUP BY l.id ORDER BY l.name"):
        heads = [dict(h) for h in c.execute("SELECT category head, count(*) n, sum(CASE WHEN direction='adjustment' THEN -amount ELSE amount END) amount FROM expenses "
                                            "WHERE ledger_id=? GROUP BY category ORDER BY amount DESC LIMIT 6", (r['id'],))]
        regs.append({'register': r['name'], 'type': r['type'], 'entries': r['n'], 'total_spent': r['total'],
                     **({'plot_price': r['opening']} if r['type'] == 'plot' and r['opening'] else {}), 'top_heads': heads})
    return {'registers': regs}


def _numbers(obj, out):
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        out.add(int(round(obj)))
    elif isinstance(obj, dict):
        for v in obj.values():
            _numbers(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _numbers(v, out)
    return out


MONEYISH = re.compile(r'(?<![\w.])(?:rs\.?\s*)?(\d{1,3}(?:,\d{2,3})+|\d{3,})(?![\w.])', re.I)


def check_figures(text, allowed):
    """Remove any amount (3+ digits) that is not one of the app's facts. Returns (text, removed_count)."""
    removed = 0
    def fix(m):
        nonlocal removed
        v = int(m.group(1).replace(',', ''))
        if v in allowed or 1900 <= v <= 2100:          # years are fine
            return m.group(0)
        removed += 1
        return '[amount not checked]'
    return MONEYISH.sub(fix, text), removed


SYSTEM = ('You are the help assistant inside KharchaBook Lite, an offline expense and accounting app used by a non-accountant in Pakistan. '
          'Answer in the same language as the question (Roman Urdu or English), in at most 6 short sentences, plainly. '
          'RULES: never state an amount, total or count unless it appears exactly in FACTS; never invent entries; never say you changed, saved or posted anything; '
          'if the user must decide something (cash or bank, which head, asset or expense), ask ONE short question; '
          'for exact totals suggest typing the item in the Ask box (for example “steel november”). '
          'How KharchaBook works: every saved expense is posted automatically (expense head up, Paid-from account down); refunds are Adjustments; '
          'contractor quotes and advances live in Contractor Agreements; unpaid bills in Payables; wrong postings are fixed with Journal Corrections; History keeps every change.')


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


def stream_chat(base, messages, stop, on_text, max_tokens=320):
    """OpenAI-style streaming from llama-server; calls on_text(piece). Returns when done or stopped."""
    body = json.dumps({'messages': messages, 'stream': True, 'max_tokens': max_tokens, 'temperature': 0.3}).encode()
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
    def __init__(self, manager, engine=None, streamer=None):
        self.m, self.engine, self.streamer = manager, engine or Engine(), streamer or stream_chat
        self.cur = None
        self.lock = threading.Lock()

    def model_ready(self):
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
        available = bool(self.model_ready()) if not use_model else bool(ready)
        with self.lock:
            if self.cur:
                self.cur['stop'].set()                        # the newer question replaces the older answer
            ans = {'id': uuid.uuid4().hex, 'route': 'guide', 'question': q, 'topic': topic, 'guide': text, 'state': 'done' if not ready else 'starting',
                   'text': '', 'removed': 0, 'model': ready[2] if ready else None, 'ai_available': available, 'stop': threading.Event(), 'started': time.time()}
            self.cur = ans
        out = self.public(ans)                                # the first answer the screen sees, taken before work starts
        if ready:
            f = facts(c)
            threading.Thread(target=self._run, args=(ans, ready, f), daemon=True).start()
        return out

    def _run(self, ans, ready, f):
        exe, model, _ = ready
        allowed = _numbers(f, set())
        try:
            base = self.engine.ensure(exe, model)
            if ans['stop'].is_set():
                ans['state'] = 'stopped'; return
            ans['state'] = 'writing'
            msgs = [{'role': 'system', 'content': SYSTEM + '\nGUIDE NOTE: ' + ans['guide'] + '\nFACTS: ' + json.dumps(f, ensure_ascii=False)},
                    {'role': 'user', 'content': ans['question']}]
            raw = []
            def on(piece):
                raw.append(piece)
                ans['text'], ans['removed'] = check_figures(''.join(raw), allowed)
                self.engine.last = time.time()
            self.streamer(base, msgs, ans['stop'], on)
            ans['state'] = 'stopped' if ans['stop'].is_set() else 'done'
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
        return {k: a.get(k) for k in ('id', 'route', 'question', 'topic', 'guide', 'state', 'text', 'removed', 'model', 'error', 'ai_available')} | {'ms': int((time.time() - a['started']) * 1000)}
