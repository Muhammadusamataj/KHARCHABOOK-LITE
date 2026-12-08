"""Hisaab Saathi's AI: understands the owner's message better than the built-in rules (owner-approved 2026-12-07:
cloud AI first, the owner's own AI server as backup, the built-in rules when neither answers).

What leaves this PC (shown to the owner in Settings before a key is saved):
  * the owner's messages in this conversation and the answers they clicked,
  * the names of construction stages and stock items, today's date,
  * the draft rows understood so far (item, quantity, unit, stage, amount the owner typed).
Never the register, amounts from the books, names of people or suppliers from the books, receipts or the database.

The AI only proposes draft rows. Every figure in its answer must be a figure the owner typed; anything else is
dropped with a note. The planner (saathi.py) does all arithmetic, checks and saving.
"""
import datetime
import json
import time
import urllib.error
import urllib.request
from decimal import Decimal

import ai_server
import saathi_words as W

PROVIDERS = {'anthropic': 'Claude (Anthropic)', 'gemini': 'Gemini (Google)'}
DEFAULT_MODEL = {'anthropic': 'claude-opus-5-5'}
TIMEOUT = 45
GEMINI = 'https://generativelanguage.googleapis.com/v1beta'
FIELDS = ('item', 'quantity', 'unit', 'left_after', 'amount', 'rate', 'substage', 'who', 'date',
          'new_item', 'to_substage', 'old_quantity', 'phase')
NUMERIC = ('quantity', 'left_after', 'amount', 'rate', 'old_quantity')
TYPES = ('receive', 'use', 'count', 'labour', 'purchase', 'rename', 'move', 'fix_qty', 'unstock', 'contract')


class AIError(Exception):
    """A plain message for the owner."""


def _nullable(kind):
    return {'anyOf': [{'type': kind}, {'type': 'null'}]}


INTENT = {
    'type': 'object',
    'properties': {
        'type': {'type': 'string', 'enum': list(TYPES)},
        'item': _nullable('string'), 'quantity': _nullable('number'), 'unit': _nullable('string'),
        'left_after': _nullable('number'), 'amount': _nullable('number'), 'rate': _nullable('number'),
        'substage': _nullable('string'), 'who': _nullable('string'), 'date': _nullable('string'),
        'new_item': _nullable('string'), 'to_substage': _nullable('string'), 'old_quantity': _nullable('number'),
        'phase': _nullable('string'), 'delete': {'type': 'boolean'},
        'words': {'type': 'string'},
    },
    'required': ['type', 'item', 'quantity', 'unit', 'left_after', 'amount', 'rate', 'substage', 'who', 'date',
                 'new_item', 'to_substage', 'old_quantity', 'phase', 'delete', 'words'],
    'additionalProperties': False,
}
SCHEMA = {
    'type': 'object',
    'properties': {
        'reply': {'type': 'string'},
        'new_intents': {'type': 'array', 'items': INTENT},
        'changes': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'row': {'type': 'integer'}, 'field': {'type': 'string', 'enum': list(FIELDS)},
                           'value': {'type': 'string'}},
            'required': ['row', 'field', 'value'], 'additionalProperties': False}},
        'remove': {'type': 'array', 'items': {'type': 'integer'}},
    },
    'required': ['reply', 'new_intents', 'changes', 'remove'],
    'additionalProperties': False,
}

SYSTEM = """You help a house owner in Pakistan keep the books of their house construction in the KharchaBook app.
The owner writes as they talk: Roman Urdu, English, sometimes Urdu script, with typing mistakes. You turn the owner's LATEST
message into draft rows. The app, not you, does every sum, checks the stock and saves only after the owner confirms.

Row types:
- receive: material arrived on site. "350 bags aur aaye", "12 ton steel aa gaya".
- use: material used in a construction stage. "376 bags raft pe lagi". If the owner says some was used and tells what is
  LEFT ("kuch lean pe lagi, 70 bachi"), set quantity null and left_after to the left figure (70).
- count: the owner counted what is left, with no use mentioned. "44 bori cement bachi hai".
- labour: the owner paid workers for a stage. "lean pe mistri ko 25 hazar diye" -> who "Mistri", amount 25000.
- purchase: the owner bought material and says the money (rate or total). "50 bori 1380 rate se kharidi".

Corrections of what is ALREADY SAVED in the books (not new events):
- rename: a stage line saved under the wrong item. "10 kg steel asal mein binding wire thi" -> item "Steel" (the wrong
  name), new_item "Binding Wire", quantity 10, unit kg.
- move: a cost on the wrong stage, or on no stage yet. "gera lean ki bajaye compaction pe thi" -> item "Gera",
  substage "Lean / PCC" (where it is now; null if not said), to_substage "Compaction". "2 nov wala water bowser
  compaction ka tha" -> item null, date 2 Nov, to_substage "Compaction", words "water bowser" (the entry's name).
- fix_qty: the quantity saved on a stage is wrong. "raft pe steel 8372 kg laga tha, 8382 nahi" -> item "Steel",
  substage "Raft", quantity 8372 (the right figure), old_quantity 8382 (the wrong one, null if not said), unit kg.
- unstock: take a wrong purchase out of stock. "2 nov wali bricks ki entry stock se nikalo" -> item "Bricks", date.
  delete true only if the owner also asks to delete the entry ("delete karo", "mita do"). amount: the entry's
  money if said.
- contract: a contractor's agreed total. "Baber ka theka excavation aur backfilling 5 lakh" -> who "Baber",
  amount 500000, phase "Excavation + Backfilling".
For every other row type leave new_item, to_substage, old_quantity and phase null and delete false.

Fields:
- item: one of the stock items listed in the request when it matches (sariya/saria = Steel, eent = Bricks,
  rait/sand = Rait, bajri = Crush). Otherwise the owner's own word. null if not said and it is not clear from the
  earlier rows of the same message.
- quantity, left_after, amount, rate: ONLY figures the owner typed. "25 hazar" = 25000, "1 lakh 20 hazar" = 120000,
  "8.5kg" = 8.5. Never compute, add, subtract or guess a figure. Unknown = null.
- unit: bag (bori, bags), ton, kg, dumper, truck, trolley, brick, or the owner's word. Keep exactly the unit typed even
  if it looks wrong ("8.5 kg" of steel stays kg; the app will ask). null if not said.
- substage: one of the stage names listed in the request (lean = "Lean / PCC", chhat/slab/lenter = "Slab / Roof").
  null if not said.
- who: for labour, the worker word (Mistri, Mazdoor, Steel fixing, Shuttering, Contractor...).
- date: YYYY-MM-DD only if the owner said a date or aaj/kal/parson (today is given). Otherwise null.
- words: the few words of the owner's message this row came from.

Earlier rows: the request lists the current draft rows with their numbers. If the latest message corrects one
("nahi, 8.5 ton tha", "woh raft nahi lean thi"), put the correction in changes (row number, field, new value as
text) instead of a new row. If the owner asks to drop a row, put its number in remove. Do not repeat earlier rows.

reply: one or two short sentences in simple Roman Urdu (Latin letters only) saying what you understood. Never
state totals, stock left or money sums: the app shows those. If the message is only a question or chit-chat, give
no rows and a short reply.
"""


def allowed_numbers(texts):
    out = set()
    for t in texts:
        out |= W.numbers_in(t)
    return out


def _num(value):
    if value is None or isinstance(value, bool):
        return None
    d = W.dec(value)
    return d.normalize() if d is not None else None


def check(result, texts, today, draft_len, stages):
    """The AI's JSON -> (new intents, changes, removes, reply, warnings). Drops any figure the owner did not type."""
    if not isinstance(result, dict):
        raise AIError('The AI gave an answer KharchaBook could not read.')
    allowed = {n.normalize() for n in allowed_numbers(texts)}
    warnings = []
    intents = []
    for raw in result.get('new_intents') or []:
        if not isinstance(raw, dict) or raw.get('type') not in TYPES:
            continue
        bad = [f for f in NUMERIC if raw.get(f) is not None and _num(raw.get(f)) not in allowed]
        if bad:
            warnings.append(f"AI ne ek figure diya jo aap ne nahi likha ({', '.join(bad)}). Woh line chhor di: "
                            f"‘{str(raw.get('words') or '')[:80]}’. Dobara likh dein.")
            continue
        intent = {'type': raw['type'], 'item': W.norm_item(raw.get('item')) or (str(raw['item'])[:60] if raw.get('item') else None),
                  'quantity': _num(raw.get('quantity')), 'unit': (W.norm_unit(raw.get('unit')) or (str(raw['unit'])[:20] if raw.get('unit') else None)),
                  'left_after': _num(raw.get('left_after')), 'rate': _num(raw.get('rate')),
                  'amount': int(_num(raw['amount'])) if raw.get('amount') is not None else None,
                  'stage': None, 'substage': None, 'who': (str(raw['who'])[:60] if raw.get('who') else None),
                  'date': _date(raw.get('date'), today), 'words': str(raw.get('words') or '')[:200]}
        if raw.get('substage'):
            pair = W.stage_for(raw['substage'], stages)
            intent['stage'], intent['substage'] = pair if pair else (None, str(raw['substage'])[:60])
        if raw['type'] == 'rename':
            intent['new_item'] = W.norm_item(raw.get('new_item')) or (str(raw['new_item'])[:60] if raw.get('new_item') else None)
        if raw['type'] == 'move':
            pair = W.stage_for(raw.get('to_substage'), stages) if raw.get('to_substage') else None
            intent['to_stage'], intent['to_substage'] = pair if pair else (None, str(raw.get('to_substage') or '')[:60] or None)
        if raw['type'] == 'fix_qty':
            intent['old_quantity'] = _num(raw.get('old_quantity'))
        if raw['type'] == 'unstock':
            intent['delete'] = raw.get('delete') is True
        if raw['type'] == 'contract':
            intent['phase'] = str(raw.get('phase') or '')[:120] or None
        intents.append(intent)
    changes = []
    for ch in result.get('changes') or []:
        if not isinstance(ch, dict) or ch.get('field') not in FIELDS:
            continue
        row = ch.get('row')
        if not isinstance(row, int) or not 1 <= row <= draft_len:
            continue
        value = str(ch.get('value') or '')[:120]
        if ch['field'] in NUMERIC and _num(value) not in allowed:
            warnings.append(f'AI ne row {row} mein ek figure badalna chaha jo aap ne nahi likha. Nahi badla.')
            continue
        changes.append({'row': row - 1, 'field': ch['field'], 'value': value})
    removes = [r - 1 for r in result.get('remove') or [] if isinstance(r, int) and 1 <= r <= draft_len]
    reply = ' '.join(str(result.get('reply') or '').split())[:400]
    if any(0x0370 <= ord(ch) < 0x2000 or ord(ch) > 0x2BFF for ch in reply):
        reply = ''   # other scripts: the built-in summary is shown instead
    return intents, changes, removes, reply, warnings


def _date(value, today):
    try:
        d = datetime.date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return d.isoformat() if today - datetime.timedelta(days=730) <= d <= today else None


def request_text(messages, draft, stages, today):
    """The one user message sent to the AI: everything it may know, as JSON."""
    rows = []
    for n, i in enumerate(draft, 1):
        if i.get('removed'):
            continue
        rows.append({'row': n, **{k: (format(v, 'f') if isinstance(v, Decimal) else v) for k, v in i.items()
                                   if k in ('type', *FIELDS) and v not in (None, '')}})
    return json.dumps({
        'today': today.isoformat(),
        'stock_items': list(W.STOCK_ITEMS),
        'stages': [sub for _, sub in stages],
        'current_draft_rows': rows,
        # Button answers can quote register entries (description, amount): they stay on this PC.
        'conversation': [{'from': 'owner' if m['role'] == 'owner' else 'app', 'text': m['text']}
                         for m in messages[-16:] if not m.get('answer')],
        'latest_owner_message': next((m['text'] for m in reversed(messages) if m['role'] == 'owner' and not m.get('answer')), ''),
    }, ensure_ascii=False)


# ---------------------------------------------------------------- providers
def _sdk():
    try:
        import anthropic
    except ImportError:   # a build without the package still works: Gemini, the AI server and the built-in rules remain
        raise AIError('Is KharchaBook mein Claude ka hissa shamil nahi. Gemini ya app ke qaide istemal karein.') from None
    return anthropic


def _anthropic(key, model, text, test=False):
    anthropic = _sdk()
    client = anthropic.Anthropic(api_key=key, timeout=TIMEOUT, max_retries=1)
    try:
        resp = client.beta.messages.create(
            model=model, max_tokens=4000, system=SYSTEM,
            messages=[{'role': 'user', 'content': text}],
            output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': SCHEMA}},
            betas=['server-side-fallback-2026-07-01'], fallbacks='default')
    except anthropic.AuthenticationError:
        raise AIError('Claude ne API key qubool nahi ki. Settings mein key check karein.') from None
    except anthropic.PermissionDeniedError:
        raise AIError('Is API key ko is model ki ijazat nahi. Koi aur model chunein.') from None
    except anthropic.NotFoundError:
        raise AIError(f'Model “{model}” nahi mila. Settings mein “Find models” se chunein.') from None
    except anthropic.RateLimitError:
        raise AIError('Claude abhi masroof hai (rate limit). Thori der baad koshish karein.') from None
    except anthropic.APIConnectionError:
        raise AIError('Internet se Claude tak nahi pohanch saka.') from None
    except anthropic.APIStatusError as e:
        raise AIError(f'Claude ne error diya ({e.status_code}).') from None
    if resp.stop_reason == 'refusal':
        raise AIError('Claude ne is message ka jawab nahi diya.')
    if resp.stop_reason == 'max_tokens':
        raise AIError('Message bohat lamba tha. Chhote hisson mein likhein.')
    body = next((b.text for b in resp.content if getattr(b, 'type', '') == 'text'), '')
    try:
        return json.loads(body)
    except ValueError:
        raise AIError('Claude ka jawab parha nahi ja saka.') from None


def _anthropic_models(key):
    anthropic = _sdk()
    client = anthropic.Anthropic(api_key=key, timeout=20, max_retries=1)
    try:
        return sorted({m.id for m in client.models.list()})
    except anthropic.AuthenticationError:
        raise AIError('Claude ne API key qubool nahi ki.') from None
    except anthropic.APIConnectionError:
        raise AIError('Internet se Claude tak nahi pohanch saka.') from None
    except anthropic.APIStatusError as e:
        raise AIError(f'Claude ne error diya ({e.status_code}).') from None


def _gemini_call(path, key, body=None, timeout=TIMEOUT):
    req = urllib.request.Request(GEMINI + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'x-goog-api-key': key, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(4 << 20))
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            raise AIError('Gemini ne API key ya request qubool nahi ki. Key aur model check karein.') from None
        if e.code == 404:
            raise AIError('Gemini model nahi mila. “Find models” se chunein.') from None
        if e.code == 429:
            raise AIError('Gemini abhi masroof hai (limit). Thori der baad koshish karein.') from None
        raise AIError(f'Gemini ne error diya ({e.code}).') from None
    except (urllib.error.URLError, OSError, ValueError):
        raise AIError('Internet se Gemini tak nahi pohanch saka.') from None


def _gemini(key, model, text, test=False):
    name = model if model.startswith('models/') else 'models/' + model
    d = _gemini_call(f'/{name}:generateContent', key, {
        'systemInstruction': {'parts': [{'text': SYSTEM + '\nAnswer with one JSON object with the keys reply, new_intents, '
                                                          'changes, remove exactly as described.'}]},
        'contents': [{'role': 'user', 'parts': [{'text': text}]}],
        'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1, 'maxOutputTokens': 4000}})
    try:
        body = ''.join(p.get('text', '') for p in d['candidates'][0]['content']['parts'])
        return json.loads(body)
    except (KeyError, IndexError, TypeError, ValueError):
        raise AIError('Gemini ka jawab parha nahi ja saka.') from None


def _gemini_models(key):
    d = _gemini_call('/models?pageSize=200', key, timeout=20)
    return sorted(m['name'][7:] for m in d.get('models') or []
                  if 'generateContent' in (m.get('supportedGenerationMethods') or []) and str(m.get('name', '')).startswith('models/'))


def _server(base_url, model, text):
    """The owner's own server (Ollama over Tailscale): private addresses only, checked before every call."""
    try:
        base = ai_server.ready(base_url)
        d = ai_server.complete_json(base, model, [{'role': 'system', 'content': SYSTEM + '\nAnswer with one JSON object '
                                                   'with the keys reply, new_intents, changes, remove.'},
                                                  {'role': 'user', 'content': text}])
    except ai_server.ServerError as e:
        raise AIError(str(e)) from None
    return d


CALL = {'anthropic': _anthropic, 'gemini': _gemini}
MODELS = {'anthropic': _anthropic_models, 'gemini': _gemini_models}


class Cloud:
    """The owner's cloud AI settings (settings.json › ai › cloud). The key is kept with Windows DPAPI."""

    def __init__(self, get, put, protect, unprotect, log=lambda m: None):
        self._get, self._put, self.protect, self.unprotect, self.log = get, put, protect, unprotect, log

    def _cfg(self):
        return dict((self._get() or {}).get('cloud') or {})

    def _save(self, **kw):
        def fn(a):
            cfg = dict(a.get('cloud') or {})
            cfg.update(kw)
            a['cloud'] = cfg
        self._put(fn)

    def status(self):
        cfg = self._cfg()
        return {'provider': cfg.get('provider'), 'model': cfg.get('model'), 'on': bool(cfg.get('on')),
                'has_key': bool(cfg.get('key')), 'tested_at': cfg.get('tested_at'), 'providers': PROVIDERS,
                'default_model': DEFAULT_MODEL}

    def key(self):
        cfg = self._cfg()
        return self.unprotect(cfg.get('key')) if cfg.get('key') else None

    def set_key(self, provider, key):
        if provider not in PROVIDERS:
            raise AIError('Provider chunein.')
        key = str(key or '').strip()
        if not 20 <= len(key) <= 300 or any(ch.isspace() for ch in key):
            raise AIError('Ye API key sahi nahi lagti. Poori key paste karein.')
        self._save(provider=provider, key=self.protect(key), on=False, model=None, tested_at=None)
        return self.status()

    def forget(self):
        self._put(lambda a: a.pop('cloud', None))
        return self.status()

    def models(self):
        cfg = self._cfg()
        key = self.key()
        if not key or cfg.get('provider') not in MODELS:
            raise AIError('Pehle provider aur API key save karein.')
        return MODELS[cfg['provider']](key)

    def use(self, model):
        """Test one tiny request with this model, and use it only when it answers correctly."""
        cfg = self._cfg()
        key = self.key()
        model = str(model or '').strip()
        if not key or cfg.get('provider') not in CALL:
            raise AIError('Pehle provider aur API key save karein.')
        if not model:
            raise AIError('Model chunein.')
        today = datetime.date.today()
        sample = [{'role': 'owner', 'text': 'aaj 20 bori cement aayi'}]
        t0 = time.time()
        result = CALL[cfg['provider']](key, model, request_text(sample, [], [('Foundation', 'Raft')], today), test=True)
        intents, *_ = check(result, ['aaj 20 bori cement aayi'], today, 0, [])
        if not intents or intents[0]['type'] != 'receive' or intents[0]['quantity'] != Decimal(20):
            raise AIError('Model ne test sahi nahi samjha. Koi aur model chunein.')
        self._save(model=model, on=True, tested_at=datetime.datetime.now().isoformat(timespec='seconds'),
                   seconds=round(time.time() - t0, 1))
        self.log(f'saathi cloud: {cfg["provider"]} {model} tested in {time.time() - t0:.1f}s')
        return self.status()

    def off(self):
        self._save(on=False)
        return self.status()

    def ready(self):
        cfg = self._cfg()
        if cfg.get('on') and cfg.get('model') and cfg.get('provider') in CALL and cfg.get('key'):
            return cfg['provider'], cfg['model']
        return None


def understand(cloud, server, messages, draft, stages, today, caller=None):
    """(result JSON, via) from the first AI that answers: cloud, then the owner's server. None when neither is set
    up. Raises AIError only when every set-up AI failed (the message says which)."""
    text = request_text(messages, draft, stages, today)
    errors = []
    use = cloud.ready() if cloud else None
    if use:
        try:
            return (caller or CALL[use[0]])(cloud.key(), use[1], text), PROVIDERS[use[0]]
        except AIError as e:
            errors.append(str(e))
    if server:
        try:
            return _server(server[0], server[1], text), 'aapka AI server'
        except AIError as e:
            errors.append(str(e))
    if errors:
        raise AIError(' '.join(errors))
    return None, None
