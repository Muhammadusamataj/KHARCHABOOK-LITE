"""Validate and back up the desktop's non-financial expense templates."""
import hashlib
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

import store

KEY = 'expense_templates'
LIMIT = 20
DECIMAL = re.compile(r'(?:\d+(?:\.\d+)?|\.\d+)')


def text(value, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise store.Invalid('Invalid expense template text.')
    return value.strip()


def number(value, whole=False):
    value = text(value, 60)
    if value and (not (value.isascii() and DECIMAL.fullmatch(value)) or
                  (whole and not value.isdecimal()) or Decimal(value) > store.MAX_AMOUNT):
        raise store.Invalid('Invalid amount or rate in an expense template.')
    return value


def clean(items):
    if not isinstance(items, list) or len(items) > LIMIT:
        raise store.Invalid('Keep up to 20 expense templates.')
    out, names = [], set()
    for item in items:
        if not isinstance(item, dict):
            raise store.Invalid('Invalid expense template.')
        name, description = text(item.get('name'), 80), text(item.get('description'), 500)
        if not name or not description or name.casefold() in names:
            raise store.Invalid('Expense templates need distinct names and descriptions.')
        names.add(name.casefold())
        amount, rate = number(item.get('amount', ''), whole=True), number(item.get('rate', ''))
        qty = text(item.get('qty', '1'), 81).split(maxsplit=1)
        quantity = number(qty[0]) if qty else ''
        if not quantity or not 0 < Decimal(quantity) <= 10**12:
            raise store.Invalid('Invalid quantity in an expense template.')
        unit = store.clean_unit(qty[1]) if len(qty) == 2 else ''
        basis = number(item.get('rate_basis', ''), whole=True)
        if basis:
            basis = str(store.clean_rate_basis(int(basis)))
            expected = Fraction(quantity)*Fraction(rate)/int(basis) if rate else None
            if expected is None or not amount or int(expected+Fraction(1,2)) != int(amount):
                raise store.Invalid('Template amount must match quantity, rate and rate basis.')
        direction, plot = item.get('direction', 'expense'), item.get('plot_acquisition', False)
        if direction not in ('expense', 'adjustment') or type(plot) is not bool:
            raise store.Invalid('Invalid entry type in an expense template.')
        discount = item.get('discount', {})
        if not isinstance(discount, dict):
            raise store.Invalid('Invalid expense template discount.')
        mode = discount.get('mode', '')
        value = text(discount.get('value', ''), 18)
        if mode:
            if mode not in ('fixed', 'percent') or not amount or not re.fullmatch(r'[0-9]+(?:\.[0-9]{1,2})?', value):
                raise store.Invalid('Invalid expense template discount.')
            gross = int(amount)
            reduction = Decimal(value) if mode == 'fixed' else Decimal(gross)*Decimal(value)/100
            net = gross-int(reduction.quantize(Decimal('1'), rounding=ROUND_HALF_UP))
            store.clean_discount({'gross':gross,'mode':mode,'value':value}, net)
        supplier = store.clean_supplier(item.get('supplier')) or {}
        out.append({'name':name,'description':description,'category':text(item.get('category',''),200),
                    'amount':amount,'rate':rate,'qty':quantity+(' '+unit if unit else ''),
                    'rate_basis':basis,'direction':direction,'plot_acquisition':plot,
                    'discount':{'mode':mode,'value':value if mode else ''},
                    'supplier':{key:supplier.get(key,'') for key in store.SUPPLIER_FIELDS}})
    return out


def read(connection):
    return clean(store.get_meta(connection, KEY, []))


def state(items):
    encoded = json.dumps(items, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
    return {'items':items,'revision':hashlib.sha256(encoded).hexdigest()}


def merge_plan(current, incoming):
    try:
        existing, source = read(current), read(incoming)
    except store.Invalid:
        return {'add':[],'conflicts':[],'at_limit':0,'unreadable':True}
    local = {t['name'].casefold():t for t in existing}
    add, conflicts = [], []
    for template in source:
        match = local.get(template['name'].casefold())
        if match is None:
            add.append(template)
        elif {**template,'name':match['name']} != match:
            conflicts.append(template['name'])
    available = LIMIT-len(existing)
    return {'add':add[:available],'conflicts':conflicts,
            'at_limit':max(0,len(add)-available),'unreadable':False}
