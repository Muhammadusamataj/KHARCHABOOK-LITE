"""My Pages: the AI helps understand what page the owner wants, when the owner has turned an AI on
(the same cloud AI / own AI server as the Books Assistant). The built-in rules (pages.from_words) work without it.

What leaves this PC: the owner's request, today's date, the category, sub-category and stage names of the books,
and the stock item names. Never register names, people's names, amounts or entries.

The AI only fills in a page description (pages.normalize checks it); it never sees or computes figures. Words it
asks to search for must be words the owner wrote. Registers named in the request are matched by the rules here.
"""
import json

import pages as P
import saathi_ai as A
import saathi_words as W

SCHEMA = {
    'type': 'object',
    'properties': {
        'title': {'type': 'string'},
        'source': {'type': 'string', 'enum': list(P.SOURCES)},
        'period': {'type': 'string', 'enum': list(P.PERIODS)},
        'from': {'anyOf': [{'type': 'string'}, {'type': 'null'}]},
        'to': {'anyOf': [{'type': 'string'}, {'type': 'null'}]},
        'categories': {'type': 'array', 'items': {'type': 'string'}},
        'subcategories': {'type': 'array', 'items': {'type': 'string'}},
        'items': {'type': 'array', 'items': {'type': 'string'}},
        'stages': {'type': 'array', 'items': {'type': 'string'}},
        'words': {'type': 'array', 'items': {'type': 'string'}},
        'group': {'type': 'string', 'enum': list(P.GROUPS)},
        'measure': {'type': 'string', 'enum': list(P.MEASURES)},
        'chart': {'type': 'boolean'},
        'entries': {'type': 'boolean'},
        'top': {'type': 'integer'},
    },
    'required': ['title', 'source', 'period', 'from', 'to', 'categories', 'subcategories', 'items', 'stages', 'words',
                 'group', 'measure', 'chart', 'entries', 'top'],
    'additionalProperties': False,
}

SYSTEM = """You help a house owner in Pakistan see their books in the Diwan-e-Hisaab app. The owner writes, in Roman Urdu or
English with typing mistakes, what page they want to see ("cement ka stage-wise hisaab", "is mahine ka kharcha category
wise", "Baber ko kitne diye har mahine"). You describe that page as JSON. The app reads the books and does every sum;
you never give figures.

Fields:
- source: "register" (the register entries: purchases, payments, bills) or "stages" (the Construction Stock stage
  report of a Plot: what was used and spent on each construction stage). Use "stages" when the owner asks what went on
  each stage, or how much of a material was used on stages.
- period: all, today, yesterday, this_week, last_week, this_month, last_month, this_year, last_year, or custom with
  from/to as YYYY-MM-DD (null for an open end). Use the date "today" from the request.
- categories, subcategories, stages: only names from the lists in the request, spelled exactly as listed.
- items: only names from stock_items.
- words: words to look for in the entries' descriptions, only words the owner wrote (for example a person's name).
- group: none, category, subcategory, item, stage, month, week, day, person (the payee of labour lines), register.
- measure: amount (rupees), qty (quantity, only with items), rate (average rate per unit, only with items), count (number of entries).
- chart: true for a bar chart of the groups. entries: true to list the entries. top: 0 for all, else how many groups.
- title: a short title in the owner's language (Roman Urdu if they wrote Roman Urdu), at most 60 characters.
If the request is not about seeing the books, return source "register", group "none", entries true and a title that
repeats the request."""


def request_text(text, today, known):
    return json.dumps({
        'today': today.isoformat(),
        'request': str(text or '')[:500],
        'stock_items': list(W.STOCK_ITEMS),
        'categories': known.get('categories', [])[:80],
        'subcategories': known.get('subcategories', [])[:150],
        'stages': sorted({sub for _, sub in known.get('stages', [])})[:60],
    }, ensure_ascii=False)


def check(result, text, known, rules):
    """The AI's page, kept only where it is allowed; registers and the rules' choices fill what it may not know."""
    if not isinstance(result, dict):
        raise A.AIError(W.t('AI ka jawab parha nahi ja saka.', 'Could not read the AI’s answer.'))
    lower = str(text or '').casefold()
    allow = {k: {n.casefold(): n for n in known.get(k, [])} for k in ('categories', 'subcategories')}
    stages = {sub.casefold(): sub for _, sub in known.get('stages', [])}
    spec = dict(result)
    for k in ('categories', 'subcategories'):
        values = result.get(k) if isinstance(result.get(k), list) else []
        spec[k] = [allow[k][n.casefold()] for n in values if isinstance(n, str) and n.casefold() in allow[k]]
    values = result.get('stages') if isinstance(result.get('stages'), list) else []
    spec['stages'] = [stages[n.casefold()] for n in values if isinstance(n, str) and n.casefold() in stages]
    values = result.get('words') if isinstance(result.get('words'), list) else []
    spec['words'] = [w for w in values if isinstance(w, str) and w.strip() and w.casefold().strip() in lower]
    spec['ledgers'] = rules['ledgers']
    if spec.get('source') == 'stages' and not any(l.get('type') == 'plot' and (not rules['ledgers'] or l['id'] in rules['ledgers'])
                                                 for l in known.get('ledgers', [])):
        spec['source'] = 'register'
    return P.normalize(spec)


def understand(cloud, server, text, today, known, rules, caller=None):
    """(spec, via) from the first AI that answers; (None, None) when no AI is set up. Raises AIError when every AI
    that is set up failed."""
    body = request_text(text, today, known)
    errors = []
    use = cloud.ready() if cloud else None
    if use:
        try:
            fn = caller or A.CALL[use[0]]
            return check(fn(cloud.key(), use[1], body, system=SYSTEM, schema=SCHEMA), text, known, rules), A.PROVIDERS[use[0]]
        except A.AIError as e:
            errors.append(str(e))
    if server:
        try:
            return check(A._server(server[0], server[1], body, system=SYSTEM, schema=SCHEMA), text, known, rules), \
                'your AI server'
        except A.AIError as e:
            errors.append(str(e))
    if errors:
        raise A.AIError(' '.join(errors))
    return None, None
