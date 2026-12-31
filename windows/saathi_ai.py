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
import base64
import datetime
import json
import re
import time
import urllib.error
import urllib.request
from decimal import Decimal

import ai_server
import saathi_words as W

PROVIDERS = {
    'gemini': 'Gemini (Google)',
    'anthropic': 'Claude (Anthropic)',
    'openai': 'ChatGPT (OpenAI)',
    'openrouter': 'OpenRouter (Gemini, Claude, GPT, DeepSeek…)',
    'groq': 'Groq (Fast Llama / Qwen)',
}
DEFAULT_MODEL = {
    'gemini': 'gemini-2.5-flash',
    'anthropic': 'claude-opus-5-5',
    'openai': 'gpt-4.1-mini',
    'openrouter': 'google/gemini-2.5-flash',
    'groq': 'llama-3.3-70b-versatile',
}
OPENAI_COMPAT = {
    'openai': ('https://api.openai.com/v1', 'ChatGPT (OpenAI)', {}),
    'openrouter': ('https://openrouter.ai/api/v1', 'OpenRouter', {'HTTP-Referer': 'https://diwan-e-hisaab.local', 'X-Title': 'Diwan-e-Hisaab'}),
    'groq': ('https://api.groq.com/openai/v1', 'Groq', {}),
}
TIMEOUT = 45
GEMINI = 'https://generativelanguage.googleapis.com/v1beta'
MAX_RULES_CHARS = 4000
MAX_BILL_ROWS = 20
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

SYSTEM = """You help a house owner in Pakistan keep the books of their house construction in the Diwan-e-Hisaab app.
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

reply: one or two short sentences in the language of the owner's latest message: simple Roman Urdu, or simple
English when the owner wrote English (Latin letters only), saying what you understood. Never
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
        raise AIError('The AI gave an answer Diwan-e-Hisaab could not read.')
    allowed = {n.normalize() for n in allowed_numbers(texts)}
    warnings = []
    intents = []
    for raw in result.get('new_intents') or []:
        if not isinstance(raw, dict) or raw.get('type') not in TYPES:
            continue
        bad = [f for f in NUMERIC if raw.get(f) is not None and _num(raw.get(f)) not in allowed]
        if bad:
            said = str(raw.get('words') or '')[:80]
            warnings.append(W.t(f"AI ne ek figure diya jo aap ne nahi likha ({', '.join(bad)}). Woh line chhor di: "
                                f"‘{said}’. Dobara likh dein.",
                                f"The AI gave a figure you did not write ({', '.join(bad)}). That line was left out: "
                                f"‘{said}’. Please write it again."))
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
        if type(row) is not int or not 1 <= row <= draft_len:
            continue
        value = str(ch.get('value') or '')[:120]
        if ch['field'] in NUMERIC and _num(value) not in allowed:
            warnings.append(W.t(f'AI ne row {row} mein ek figure badalna chaha jo aap ne nahi likha. Nahi badla.',
                                f'The AI wanted to change a figure in row {row} that you did not write. Not changed.'))
            continue
        changes.append({'row': row - 1, 'field': ch['field'], 'value': value})
    removes = [r - 1 for r in result.get('remove') or [] if type(r) is int and 1 <= r <= draft_len]
    reply = ' '.join(str(result.get('reply') or '').split())[:400]
    if any(0x0370 <= ord(ch) < 0x2000 or ord(ch) > 0x2BFF for ch in reply):
        reply = ''   # other scripts: the built-in summary is shown instead
    if reply and W.language_of(reply) not in (None, W.LANG.get()):
        reply = ''   # not the language the owner is writing in: the built-in summary is shown instead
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
        raise AIError(W.t('Is Diwan-e-Hisaab mein Claude ka hissa shamil nahi. Gemini ya app ke qaide istemal karein.', 'This Diwan-e-Hisaab does not include the Claude part. Use Gemini or the app rules.')) from None
    return anthropic


def _keys_note(schema):
    return '\nAnswer with one JSON object with the keys ' + ', '.join(schema['required']) + ' exactly as described.'


def _strip_json(body):
    s = str(body or '').strip()
    if s.startswith('```'):
        s = re.sub(r'^```(?:json)?\s*', '', s, flags=re.I)
        s = re.sub(r'\s*```$', '', s)
    return json.loads(s)


def _with_rules(system, rules=''):
    base = system or SYSTEM
    r = str(rules or '').strip()[:MAX_RULES_CHARS]
    if not r:
        return base
    return base + "\n\nOwner's personal rules & accounting style (follow closely):\n" + r


def _anthropic(key, model, text, test=False, system=None, schema=None, image_b64=None, image_mime=None):
    anthropic = _sdk()
    client = anthropic.Anthropic(api_key=key, timeout=TIMEOUT, max_retries=1)
    content = [{'type': 'text', 'text': text}]
    if image_b64 and image_mime:
        content.insert(0, {'type': 'image', 'source': {'type': 'base64', 'media_type': image_mime, 'data': image_b64}})
    try:
        resp = client.beta.messages.create(
            model=model, max_tokens=4000, system=system or SYSTEM,
            messages=[{'role': 'user', 'content': content if (image_b64 and image_mime) else text}],
            output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': schema or SCHEMA}},
            betas=['server-side-fallback-2026-07-01'], fallbacks='default')
    except anthropic.AuthenticationError:
        raise AIError(W.t('Claude ne API key qubool nahi ki. Settings mein key check karein.', 'Claude did not accept the API key. Check the key in Settings.')) from None
    except anthropic.PermissionDeniedError:
        raise AIError(W.t('Is API key ko is model ki ijazat nahi. Koi aur model chunein.', 'This API key may not use this model. Choose another model.')) from None
    except anthropic.NotFoundError:
        raise AIError(W.t(f'Model “{model}” nahi mila. Settings mein “Find models” se chunein.', f'Model “{model}” was not found. Choose one with “Find models” in Settings.')) from None
    except anthropic.RateLimitError:
        raise AIError(W.t('Claude abhi masroof hai (rate limit). Thori der baad koshish karein.', 'Claude is busy right now (rate limit). Try again in a little while.')) from None
    except anthropic.APIConnectionError:
        raise AIError(W.t('Internet se Claude tak nahi pohanch saka.', 'Could not reach Claude over the internet.')) from None
    except anthropic.APIStatusError as e:
        raise AIError(W.t(f'Claude ne error diya ({e.status_code}).', f'Claude gave an error ({e.status_code}).')) from None
    if resp.stop_reason == 'refusal':
        raise AIError(W.t('Claude ne is message ka jawab nahi diya.', 'Claude did not answer this message.'))
    if resp.stop_reason == 'max_tokens':
        raise AIError(W.t('Message bohat lamba tha. Chhote hisson mein likhein.', 'The message was too long. Write it in smaller parts.'))
    body = next((b.text for b in resp.content if getattr(b, 'type', '') == 'text'), '')
    try:
        return _strip_json(body)
    except ValueError:
        raise AIError(W.t('Claude ka jawab parha nahi ja saka.', 'Could not read Claude’s answer.')) from None


def _err_detail(http_err):
    """Extract a short safe provider error message (never leaking keys)."""
    try:
        raw = http_err.read(4096).decode('utf-8', errors='replace')
        msg = ''
        try:
            d = json.loads(raw)
            err = d.get('error')
            msg = err.get('message') if isinstance(err, dict) else (err or d.get('message') or '')
        except ValueError:
            msg = ''
        msg = ' '.join(str(msg or '').split())[:140]
        if any(tok in msg for tok in ('AIza', 'sk-', 'gsk_')):
            return ''
        return f' ({msg})' if msg else ''
    except Exception:
        return ''


_NON_CHAT_RE = re.compile(r'(embedding|imagen|veo|tts|whisper|audio|realtime|transcribe|moderation|aqa|robotics|computer-use|learnlm|bisheng|gemma|dall-e)', re.I)
_PREVIEW_RE = re.compile(r'(preview|exp|experimental|beta|alpha|latest|thinking|lite)', re.I)
_VER_RE = re.compile(r'(\d+)(?:\.(\d+))?')


def _sort_models(provider, names):
    """Rank the newest stable general-purpose chat models first for automatic selection."""
    unique = sorted({str(n) for n in (names or []) if n})
    default = DEFAULT_MODEL.get(provider) or ''

    def rank(m):
        low = m.casefold()
        if _NON_CHAT_RE.search(low):
            return (9, 0, 0, 9, low)
        is_preview = 1 if _PREVIEW_RE.search(low) else 0
        if provider == 'gemini':
            if not low.startswith('gemini-'):
                return (6, is_preview, 0, 9, low)
            mv = _VER_RE.search(low)
            maj, min_ = (int(mv.group(1)), int(mv.group(2) or 0)) if mv else (0, 0)
            tier = 0 if 'flash' in low else (1 if 'pro' in low else 2)
            # Prefer latest stable Gemini Flash/Pro (e.g. 3.x / 2.5 / 2.0), never preview over stable
            return (0 if not is_preview else 2, -maj, -min_, tier, 0 if m == default else 1, low)
        if provider == 'anthropic':
            if not low.startswith('claude-'):
                return (6, is_preview, 0, 9, low)
            mv = _VER_RE.search(low)
            maj, min_ = (int(mv.group(1)), int(mv.group(2) or 0)) if mv else (0, 0)
            tier = 0 if 'sonnet' in low else (1 if 'opus' in low else 2)
            return (0 if not is_preview else 2, -maj, -min_, tier, 0 if m == default else 1, low)
        if provider in ('openai', 'openrouter'):
            if m == default:
                return (0, 0, 0, 0, 0, low)
            if any(k in low for k in ('gpt-5', 'gpt-4.1', 'gpt-4o', 'gemini-2.5', 'gemini-3', 'claude-')):
                mv = _VER_RE.search(low)
                maj, min_ = (int(mv.group(1)), int(mv.group(2) or 0)) if mv else (0, 0)
                return (1 if not is_preview else 2, -maj, -min_, 0 if ('flash' in low or 'mini' in low or 'sonnet' in low) else 1, low)
            return (4, is_preview, 0, 0, low)
        if m == default:
            return (0, 0, 0, 0, low)
        return (1 if not is_preview else 2, 0, 0, 0, low)

    return sorted(unique, key=rank)


def _anthropic_models(key):
    anthropic = _sdk()
    client = anthropic.Anthropic(api_key=key, timeout=20, max_retries=1)
    try:
        return _sort_models('anthropic', [m.id for m in client.models.list()])
    except anthropic.AuthenticationError:
        raise AIError(W.t('Claude ne API key qubool nahi ki.', 'Claude did not accept the API key.')) from None
    except anthropic.APIConnectionError:
        raise AIError(W.t('Internet se Claude tak nahi pohanch saka.', 'Could not reach Claude over the internet.')) from None
    except anthropic.APIStatusError as e:
        raise AIError(W.t(f'Claude ne error diya ({e.status_code}).', f'Claude gave an error ({e.status_code}).')) from None


def _gemini_call(path, key, body=None, timeout=TIMEOUT):
    req = urllib.request.Request(GEMINI + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'x-goog-api-key': key, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(4 << 20))
    except urllib.error.HTTPError as e:
        detail = _err_detail(e)
        if e.code in (400, 401, 403):
            raise AIError(W.t(f'Gemini ne API key ya request qubool nahi ki. Key aur model check karein.{detail}', f'Gemini did not accept the API key or the request. Check the key and model.{detail}')) from None
        if e.code == 404:
            raise AIError(W.t(f'Gemini model nahi mila. “Find models” se chunein.{detail}', f'The Gemini model was not found. Choose one with “Find models”.{detail}')) from None
        if e.code == 429:
            raise AIError(W.t(f'Gemini abhi masroof hai (limit). Thori der baad koshish karein.{detail}', f'Gemini is busy right now (limit). Try again in a little while.{detail}')) from None
        raise AIError(W.t(f'Gemini ne error diya ({e.code}).{detail}', f'Gemini gave an error ({e.code}).{detail}')) from None
    except (urllib.error.URLError, OSError, ValueError):
        raise AIError(W.t('Internet se Gemini tak nahi pohanch saka.', 'Could not reach Gemini over the internet.')) from None


def _gemini(key, model, text, test=False, system=None, schema=None, image_b64=None, image_mime=None):
    name = model if model.startswith('models/') else 'models/' + model
    parts = [{'text': text}]
    if image_b64 and image_mime:
        parts.insert(0, {'inlineData': {'mimeType': image_mime, 'data': image_b64}})
    d = _gemini_call(f'/{name}:generateContent', key, {
        'systemInstruction': {'parts': [{'text': (system or SYSTEM) + _keys_note(schema or SCHEMA)}]},
        'contents': [{'role': 'user', 'parts': parts}],
        'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1, 'maxOutputTokens': 4000}})
    try:
        body = ''.join(p.get('text', '') for p in d['candidates'][0]['content']['parts'])
        return _strip_json(body)
    except (KeyError, IndexError, TypeError, ValueError):
        raise AIError(W.t('Gemini ka jawab parha nahi ja saka.', 'Could not read Gemini’s answer.')) from None


def _gemini_models(key):
    d = _gemini_call('/models?pageSize=200', key, timeout=20)
    return _sort_models('gemini', [m['name'][7:] for m in d.get('models') or []
                                   if 'generateContent' in (m.get('supportedGenerationMethods') or []) and str(m.get('name', '')).startswith('models/')])


def _openai_compat_call(base_url, label, path, key, body=None, extra_headers=None, timeout=TIMEOUT):
    hdrs = {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json', **(extra_headers or {})}
    req = urllib.request.Request(base_url.rstrip('/') + path,
                                 data=json.dumps(body).encode() if body is not None else None, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(4 << 20))
    except urllib.error.HTTPError as e:
        detail = _err_detail(e)
        if e.code in (401, 403):
            raise AIError(W.t(f'{label} ne API key qubool nahi ki. Key check karein.{detail}', f'{label} did not accept the API key. Check the key.{detail}')) from None
        if e.code == 404:
            raise AIError(W.t(f'{label} model nahi mila. “Find models” se chunein.{detail}', f'The {label} model was not found. Choose one with “Find models”.{detail}')) from None
        if e.code == 429:
            raise AIError(W.t(f'{label} abhi masroof hai (limit). Thori der baad koshish karein.{detail}', f'{label} is busy right now (limit). Try again in a little while.{detail}')) from None
        raise AIError(W.t(f'{label} ne error diya ({e.code}).{detail}', f'{label} gave an error ({e.code}).{detail}')) from None
    except (urllib.error.URLError, OSError, ValueError):
        raise AIError(W.t(f'Internet se {label} tak nahi pohanch saka.', f'Could not reach {label} over the internet.')) from None


def _make_openai_caller(provider):
    base_url, label, extra = OPENAI_COMPAT[provider]
    def _call(key, model, text, test=False, system=None, schema=None, image_b64=None, image_mime=None):
        user_content = text
        if image_b64 and image_mime:
            user_content = [
                {'type': 'text', 'text': text},
                {'type': 'image_url', 'image_url': {'url': f'data:{image_mime};base64,{image_b64}'}},
            ]
        d = _openai_compat_call(base_url, label, '/chat/completions', key, {
            'model': model,
            'messages': [
                {'role': 'system', 'content': (system or SYSTEM) + _keys_note(schema or SCHEMA)},
                {'role': 'user', 'content': user_content},
            ],
            'temperature': 0.1,
            'max_tokens': 4000,
            'response_format': {'type': 'json_object'},
        }, extra_headers=extra)
        try:
            body = d['choices'][0]['message']['content']
            return _strip_json(body)
        except (KeyError, IndexError, TypeError, ValueError):
            raise AIError(W.t(f'{label} ka jawab parha nahi ja saka.', f'Could not read {label}’s answer.')) from None
    return _call


def _make_openai_models(provider):
    base_url, label, extra = OPENAI_COMPAT[provider]
    def _models(key):
        d = _openai_compat_call(base_url, label, '/models', key, extra_headers=extra, timeout=20)
        return _sort_models(provider, [str(m['id']) for m in (d.get('data') or []) if isinstance(m, dict) and m.get('id')])
    return _models


def _server(base_url, model, text, system=None, schema=None):
    """The owner's own server (Ollama over Tailscale): private addresses only, checked before every call."""
    try:
        base = ai_server.ready(base_url)
        d = ai_server.complete_json(base, model, [{'role': 'system', 'content': (system or SYSTEM) + _keys_note(schema or SCHEMA)},
                                                  {'role': 'user', 'content': text}])
    except ai_server.ServerError as e:
        raise AIError(str(e)) from None
    return d


CALL = {
    'anthropic': _anthropic,
    'gemini': _gemini,
    'openai': _make_openai_caller('openai'),
    'openrouter': _make_openai_caller('openrouter'),
    'groq': _make_openai_caller('groq'),
}
MODELS = {
    'anthropic': _anthropic_models,
    'gemini': _gemini_models,
    'openai': _make_openai_models('openai'),
    'openrouter': _make_openai_models('openrouter'),
    'groq': _make_openai_models('groq'),
}


BILL_SCHEMA = {
    'type': 'object',
    'properties': {
        'reply': {'type': 'string'},
        'date': _nullable('string'),
        'supplier': _nullable('string'),
        'voucher': _nullable('string'),
        'items': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'type': {'type': 'string', 'enum': ['purchase', 'labour']},
                    'item': _nullable('string'),
                    'quantity': _nullable('number'),
                    'unit': _nullable('string'),
                    'rate': _nullable('number'),
                    'amount': _nullable('number'),
                    'substage': _nullable('string'),
                    'who': _nullable('string'),
                    'date': _nullable('string'),
                    'words': {'type': 'string'},
                },
                'required': ['type', 'item', 'quantity', 'unit', 'rate', 'amount', 'substage', 'who', 'date', 'words'],
                'additionalProperties': False,
            },
        },
    },
    'required': ['reply', 'date', 'supplier', 'voucher', 'items'],
    'additionalProperties': False,
}

BILL_VISION_SYSTEM = """You read a photo of a printed bill OR a handwritten construction parchi/note for a house owner in Pakistan.
Extract each separate purchase, water bowser delivery, or labour/pouring line that is clearly readable in the photo.
Rules:
- Read only what is visibly written on the photo; never invent prices or items.
- For Water Bowsers / tankers (bouzer, bozer, bowser, tanker), set item "Water Bowser" and unit "bowser", with quantity as written (standing + refill combined or separate lines as clearest).
- For material lines (Cement, Steel/Sariya, Bricks/Eent, Rait/Sand, Crush/Bajri, Gera, Binding Wire, Polythene), set type "purchase" and use the matching stock item name when clear.
- For pouring/labour/machine/diesel/lum-sum work lines, set type "labour", keep the stage in substage when clear, put the brief breakdown inside words.
- Use YYYY-MM-DD for dates when year/month/day are readable; otherwise null.
- In reply (1-3 short plain sentences in Roman Urdu or English), summarize the grand total, any partial payment and remaining balance written on the photo, and flag any arithmetic mismatch or unclear date/digit so the owner checks before saving.
"""


def _pos_num(v):
    if v is None or isinstance(v, bool):
        return None
    d = W.dec(v)
    if d is None or not d.is_finite() or d <= 0 or d > Decimal('1000000000000'):
        return None
    return d.normalize()


def read_bill_image(cloud, image_bytes, mime, stages, today, caller=None):
    """Read a printed or handwritten bill/parchi photo with the configured Cloud AI vision model.
    Returns (intents, reply, provider_label). Raises AIError if Cloud AI is not ready or fails."""
    use = cloud.ready() if cloud else None
    if not use:
        raise AIError(W.t('Cloud AI band hai.', 'Cloud AI is off.'))
    provider, model = use
    if not image_bytes or not str(mime or '').startswith('image/'):
        raise AIError(W.t('Saaf image file chunein.', 'Choose a clear image file.'))
    b64 = base64.b64encode(image_bytes).decode('ascii')
    meta = json.dumps({
        'today': today.isoformat(),
        'stock_items': [*W.STOCK_ITEMS, 'Water Bowser'],
        'stages': [sub for _, sub in stages],
    }, ensure_ascii=False)
    fn = caller or CALL[provider]
    rules = cloud.rules() if cloud and hasattr(cloud, 'rules') else ''
    result = fn(cloud.key(), model, meta, system=_with_rules(BILL_VISION_SYSTEM, rules),
                schema=BILL_SCHEMA, image_b64=b64, image_mime=mime)
    if not isinstance(result, dict):
        raise AIError(W.t('AI ka jawab parha nahi ja saka.', 'Could not read the AI answer.'))
    bill_date = _date(result.get('date'), today) or today.isoformat()
    supplier = str(result.get('supplier') or '').strip()[:120] or None
    voucher = str(result.get('voucher') or '').strip()[:40] or None
    intents = []
    for raw in (result.get('items') or [])[:MAX_BILL_ROWS]:
        if not isinstance(raw, dict):
            continue
        kind = 'labour' if raw.get('type') == 'labour' else 'purchase'
        item_raw = raw.get('item')
        item = W.norm_item(item_raw) or (str(item_raw).strip()[:60] if item_raw else None)
        qty = _pos_num(raw.get('quantity'))
        unit = W.norm_unit(raw.get('unit')) or (str(raw.get('unit')).strip()[:20] if raw.get('unit') else None)
        rate = _pos_num(raw.get('rate'))
        amt_d = _pos_num(raw.get('amount'))
        amount = int(amt_d) if amt_d is not None else None
        if amount is None and qty is None:
            continue
        stage, substage = None, None
        if raw.get('substage'):
            pair = W.stage_for(raw['substage'], stages)
            stage, substage = pair if pair else (None, str(raw['substage']).strip()[:60])
        intents.append({
            'type': kind, 'item': item, 'quantity': qty, 'unit': unit, 'left_after': None,
            'rate': rate, 'amount': amount, 'stage': stage, 'substage': substage,
            'who': (str(raw.get('who')).strip()[:60] if raw.get('who') else None),
            'date': _date(raw.get('date'), today) or bill_date,
            'supplier': supplier, 'voucher': voucher, 'bill': True,
            'words': str(raw.get('words') or '')[:200],
        })
    reply = ' '.join(str(result.get('reply') or '').split())[:500]
    if not reply:
        reply = W.t(f'Photo parhi: {len(intents)} lines draft mein — save se pehle check karein.',
                    f'Photo read: {len(intents)} lines in the draft — check before saving.')
    return intents, reply, PROVIDERS[provider]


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

    def rules(self):
        return str((self._get() or {}).get('rules') or '').strip()[:MAX_RULES_CHARS]

    def set_rules(self, text):
        cleaned = str(text or '').strip()[:MAX_RULES_CHARS]
        self._put(lambda a: a.__setitem__('rules', cleaned))
        return self.status()

    def status(self):
        cfg = self._cfg()
        return {'provider': cfg.get('provider'), 'model': cfg.get('model'), 'on': bool(cfg.get('on')),
                'has_key': bool(cfg.get('key')), 'tested_at': cfg.get('tested_at'), 'providers': PROVIDERS,
                'default_model': DEFAULT_MODEL, 'rules': self.rules()}

    def key(self):
        cfg = self._cfg()
        return self.unprotect(cfg.get('key')) if cfg.get('key') else None

    def set_key(self, provider, key):
        if provider not in PROVIDERS:
            raise AIError(W.t('Provider chunein.', 'Choose a provider.'))
        key = str(key or '').strip().strip('"\'').strip()
        if not 20 <= len(key) <= 300 or any(ch.isspace() for ch in key):
            raise AIError(W.t('Ye API key sahi nahi lagti. Poori key paste karein.', 'This API key does not look right. Paste the whole key.'))
        self._save(provider=provider, key=self.protect(key), on=False, model=None, tested_at=None)
        return self.status()

    def forget(self):
        self._put(lambda a: a.pop('cloud', None))
        return self.status()

    def models(self):
        cfg = self._cfg()
        key = self.key()
        if not key or cfg.get('provider') not in MODELS:
            raise AIError(W.t('Pehle provider aur API key save karein.', 'Save the provider and API key first.'))
        return MODELS[cfg['provider']](key)

    def use(self, model):
        """Test one tiny request with this model, and use it only when it answers correctly."""
        cfg = self._cfg()
        key = self.key()
        model = str(model or '').strip()
        if not key or cfg.get('provider') not in CALL:
            raise AIError(W.t('Pehle provider aur API key save karein.', 'Save the provider and API key first.'))
        if not model:
            raise AIError(W.t('Model chunein.', 'Choose a model.'))
        today = datetime.date.today()
        sample = [{'role': 'owner', 'text': 'aaj 20 bori cement aayi'}]
        t0 = time.time()
        result = CALL[cfg['provider']](key, model, request_text(sample, [], [('Foundation', 'Raft')], today), test=True)
        intents, *_ = check(result, ['aaj 20 bori cement aayi'], today, 0, [])
        if not intents or intents[0]['type'] != 'receive' or intents[0]['quantity'] != Decimal(20):
            raise AIError(W.t('Model ne test sahi nahi samjha. Koi aur model chunein.', 'The model did not understand the test. Choose another model.'))
        self._save(model=model, on=True, tested_at=datetime.datetime.now().isoformat(timespec='seconds'),
                   seconds=round(time.time() - t0, 1))
        self.log(f'saathi cloud: {cfg["provider"]} {model} tested in {time.time() - t0:.1f}s')
        return self.status()

    def auto_use(self, models_fn=None, use_fn=None):
        """Automatically pick the latest ranked available model, test it (trying up to 3), and turn Cloud AI ON."""
        models = (models_fn or self.models)()
        if not models:
            raise AIError(W.t('Is API key ke liye koi model nahi mila.', 'No models were found for this API key.'))
        use_call = use_fn or self.use
        last_err = None
        for candidate in models[:3]:
            try:
                st = use_call(candidate)
                return {**st, 'models': models, 'auto_model': candidate}
            except AIError as e:
                last_err = e
        raise last_err or AIError(W.t('Koi model connect nahi ho saka.', 'Could not connect to an available model.'))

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
    rules = cloud.rules() if cloud and hasattr(cloud, 'rules') else ''
    sys_prompt = _with_rules(SYSTEM, rules) if rules else None
    errors = []
    use = cloud.ready() if cloud else None
    if use:
        try:
            fn = caller or CALL[use[0]]
            res = fn(cloud.key(), use[1], text, system=sys_prompt) if sys_prompt else fn(cloud.key(), use[1], text)
            return res, PROVIDERS[use[0]]
        except AIError as e:
            errors.append(str(e))
    if server:
        try:
            res = _server(server[0], server[1], text, system=sys_prompt) if sys_prompt else _server(server[0], server[1], text)
            return res, W.t('aapka AI server', 'your AI server')
        except AIError as e:
            errors.append(str(e))
    if errors:
        raise AIError(' '.join(errors))
    return None, None
