"""Plot purchasing and usage. Stock movements never post to the cash ledger."""
import hashlib
import json
import re
import threading
import uuid
from collections import defaultdict
from datetime import date as calendar_date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from graphlib import TopologicalSorter

import store
import attachments
import purchase_groups
import receipt_reader


KEY = 'construction_stock:'
STAGES = {
    'Foundation': ['Excavation', 'Lean / PCC', 'Footings', 'Raft', 'Plinth Layout', 'Plinth Brick Work',
                   'Plinth Beam', 'DPC', 'Backfilling', 'Anti-termite Treatment'],
    'Grey Structure': ['Brick Work', 'Columns', 'Beams', 'Slab / Roof', 'Stairs'],
    'Finishing': ['Plaster', 'Flooring / Tiles', 'Plumbing', 'Electrical', 'Paint', 'Doors / Windows'],
}
ITEMS = ('Cement', 'Steel', 'Binding Wire', 'Polythene', 'Bricks', 'Gera', 'Crush', 'Rait')
LABOUR = ('Mistri', 'Mazdoor', 'Steel fixing', 'Shuttering', 'Plumber', 'Electrician', 'Painter')
ALIASES = {'sand': 'rait', 'sariya': 'steel', 'saria': 'steel', 'brick': 'bricks', 'eent': 'bricks',
           'steel binding wire': 'binding wire'}
UNITS = {'bags': 'bag', 'dumpers': 'dumper', 'tons': 'ton', 'tonne': 'ton',
          'tonnes': 'ton', 'bricks': 'brick', 'lengths': 'length', 'trucks': 'truck'}
RATE_FIELDS = ('grade', 'size', 'delivery_terms')
WORK_KINDS = ('direct', 'labour', 'transport', 'service')
BATCH_KINDS = ('labour', 'transport', 'service')
_FIGURE = r'(?:\d{1,3}(?:,\s?\d{3})+|\d{1,12})(?:\.\d{1,3})?'
_RECEIPT_UNIT = r'bags?|dumpers?|kg|tons?|tonnes?|bricks?|trucks?|feet|ft|sheets?|pcs|cft'
_RECEIPT_LINE = re.compile(
    rf'^(.+?)\s+({_FIGURE})\s*({_RECEIPT_UNIT})(?:\s*[×x@]\s*|\s+)(?:Rs\.?\s*)?'
    rf'({_FIGURE})(?:\s*=\s*|\s+)(?:Rs\.?\s*)?({_FIGURE})$', re.I)
_RECEIPT_AMOUNT = re.compile(rf'^(.+?)\s+(?:Rs\.?\s*)?({_FIGURE})$', re.I)
_RECEIPT_WARNING = re.compile(
    r'\b(?:estimate|quotation|pro\s*forma|advance|deposit|part[\s-]+payment|instal[l]?ment|mixed bill)\b', re.I)


def _receipt_evidence_warning(rows):
    text = ' '.join(rows)
    if _RECEIPT_WARNING.search(text):
        return 'Estimate, advance or mixed payment wording. Check the original before linking.'
    if re.search(r'\b(?:transaction successful|transaction type|purpose of transfer|inter bank)\b', text, re.I):
        return 'Payment evidence. It does not establish an item, delivery or use.'
    return ''


def _receipt_lines(rows):
    """Keep printed line arithmetic separate from totals and weak handwritten readings."""
    lines = []
    for row in rows:
        if re.search(r'\b(?:total|balance|discount|tax|change|paid|received|invoice|bill|date)\b', row, re.I):
            continue
        row = row.strip().strip('|').replace('|', ' ').strip()
        match = _RECEIPT_LINE.fullmatch(row)
        if match:
            label, qty, unit, rate, amount = match.groups()
            qty, rate, amount = (_qty(re.sub(r'[,\s]', '', v)) for v in (qty, rate, amount))
            if qty > 0 and rate > 0 and amount > 0:
                unit = {'feet': 'ft'}.get(unit.lower(), UNITS.get(unit.lower(), unit.lower()))
                lines.append(dict(label=label.strip(), quantity=str(qty), unit=unit, rate=str(rate),
                                  amount=str(amount), clear=qty * rate == amount))
            continue
        match = _RECEIPT_AMOUNT.fullmatch(row)
        if match and re.search(r'\b(?:loader|freight|transport|carriage|polythene|polyethylene|polytene)\b',
                               match[1], re.I):
            label, amount = match.groups()
            lines.append(dict(label=label.strip(), amount=re.sub(r'[,\s]', '', amount),
                              clear=bool(re.search(r'\b(?:loader|freight|transport|carriage)\b', label, re.I))))
    return lines


def _receipt_index(c, lid):
    owners = defaultdict(set)
    expenses = {r['id']: (r['date'], (r['voucher'] or '').strip().casefold()) for r in c.execute(
        "SELECT id,date,voucher FROM expenses WHERE ledger_id=?", (lid,))}
    for eid in expenses:
        owners[eid].add(eid)
    shared = purchase_groups.by_register(c, lid)
    active_bills = set()
    for eid, group in shared.items():
        if group['bill_id'] and eid in owners:
            active_bills.add(group['bill_id'])
            owners[purchase_groups.OWNER + group['id']].add(eid)
    files, shared_contexts = {}, defaultdict(set)
    for row in c.execute("""SELECT a.* FROM attachments a LEFT JOIN expenses e ON e.id=a.expense_id
                            WHERE a.deleted_at IS NULL AND (e.ledger_id=? OR a.expense_id LIKE 'group:%')
                            ORDER BY a.created_at,a.id""", (lid,)):
        members = owners.get(row['expense_id'])
        if not members or row['expense_id'].startswith(purchase_groups.OWNER) and row['id'] not in active_bills:
            continue
        file = files.setdefault(row['sha256'], {'file': dict(row), 'members': set()})
        file['members'].update(members)
        if row['id'] in active_bills:
            contexts = {expenses[eid] for eid in members}
            if len(contexts) == 1:
                shared_contexts[next(iter(contexts))].add(row['sha256'])
    explicit = {eid for file in files.values() for eid in file['members']}
    for eid, context in expenses.items():
        candidates = shared_contexts.get(context, ())
        if eid not in explicit and context[1] and len(candidates) == 1:
            file = files[next(iter(candidates))]
            file['members'].add(eid)
            file.setdefault('voucher_only', set()).add(eid)
    return files


def saved_receipts(c, lid, eid):
    ledger = store.get_ledger(c, lid)
    if not ledger or ledger['type'] != 'plot':
        raise store.Invalid('Choose a Plot register.')
    rows = {r['id']: dict(r) for r in c.execute(
        'SELECT id,amount,description,voucher,date FROM expenses WHERE ledger_id=? AND direction=?',
        (lid, 'expense'))}
    if eid not in rows:
        raise store.Invalid('Choose a saved Plot expense.')
    files = [v for v in _receipt_index(c, lid).values() if eid in v['members']]
    if len(files) > 6:
        raise store.Invalid('This entry has more than six saved receipts. Check the originals in Entry & receipts.')
    return files, rows


def read_saved_receipts(files, rows, work, already_read=(), *, selection=None):
    """Read each original once. A line can point to at most one saved expense."""
    area = None
    if selection is not None:
        sha, area = selection
        files = [entry for entry in files if entry['file']['sha256'] == sha]
        if not files or files[0]['file']['ext'] not in receipt_reader.IMAGE_SUFFIXES:
            raise store.Invalid('Choose a saved photo from these receipt results.')
        already_read = ()
    reviews = {}
    for entry in files:
        a = entry['file']
        if a['sha256'] in already_read:
            continue
        members = {eid: rows[eid] for eid in entry['members'] if eid in rows}
        path = attachments.file_path(a['sha256'], a['ext'])
        try:
            verified = attachments.sha256_file(path) == a['sha256']
        except OSError:
            verified = False
        document_warning = ''
        full_unchecked = False
        if not verified:
            result = {'ok': False, 'reason': 'The saved file is missing or damaged.'}
        elif path.suffix == '.pdf':
            # Use the installed PDF library for text PDFs. Scans stay in the existing viewer.
            from pypdf import PdfReader
            try:
                with path.open('rb') as stream:
                    pdf = PdfReader(stream)
                    page_count = len(pdf.pages)
                    text = '\n'.join(page.extract_text() or '' for page in pdf.pages) if page_count <= 3 else ''
                result = {'ok': bool(text.strip()), 'rows': text.splitlines()[:80],
                          'reason': 'PDF text could not be read. Open the original to check it.'}
                if page_count > 3:
                    result = {'ok': False, 'reason': 'Open the original PDF to check all pages.'}
            except Exception:
                result = {'ok': False, 'reason': 'PDF text could not be read. Open the original to check it.'}
        elif path.suffix in receipt_reader.IMAGE_SUFFIXES:
            result = receipt_reader.read(path, work)
            if area:
                # Recheck document type independently of the requested crop.
                # A clear crop can omit the estimate or payment heading.
                full_rows = result.get('rows', [])
                document_warning = _receipt_evidence_warning(full_rows)
                full_unchecked = not result['ok'] or not full_rows
                result = receipt_reader.read(path, work, area=area)
        else:
            result = {'ok': False, 'reason': 'Open the original to check this file type.'}
        rows_read = result.get('rows', [])
        lines = _receipt_lines(rows_read)
        document_warning = document_warning or _receipt_evidence_warning(rows_read)
        if not document_warning and full_unchecked:
            document_warning = 'Could not check the whole receipt. Check the original before linking.'
        warning = ''
        if not result['ok']:
            warning = result.get('reason') or 'Could not read the receipt.'
        elif not document_warning and (not lines or any(not line['clear'] for line in lines)):
            warning = 'Some item lines, handwriting, units or amounts need checking.'
        for line in lines:
            candidates = [eid for eid, row in members.items() if _qty(row['amount']) == _qty(line['amount'])]
            line['expense_id'] = candidates[0] if len(candidates) == 1 else None
            if len(candidates) > 1:
                warning = 'More than one saved line has the same amount. Check which entry this belongs to.'
        for eid in members:
            matched = [line for line in lines if line['expense_id'] == eid]
            if len(matched) > 1:
                warning = 'More than one receipt line matches a saved amount. Check the original.'
                for line in matched:
                    line['expense_id'] = None
            combined_warning = ' '.join(filter(None, (document_warning, warning)))
            reviews.setdefault(eid, []).append(dict(name=a['name'], sha256=a['sha256'], lines=lines, warning=combined_warning,
                                                   evidence_only=bool(document_warning),
                                                   attachment=attachments.public(a), selected_area=area is not None,
                                                   voucher_only=eid in entry.get('voucher_only', ())))
    return reviews

TABLES = {
    'orders': ('expense_id', 'bill_id'),
    'work': ('expense_id', 'bill_id'),
    'movements': ('order_id', 'destination', 'origin_plot', 'origin_receipt_id', 'transfer_id', 'mix_id', 'count_id'),
    'stages': (),
    'measurements': (),
    'items': (),
    'quotes': (),
}
LINKS = {
    'expense_id': 'expenses', 'bill_id': 'payable_bills', 'order_id': 'construction_orders',
    'destination': 'ledgers', 'origin_plot': 'ledgers', 'origin_receipt_id': 'construction_movements',
    'transfer_id': 'construction_movements', 'mix_id': 'construction_movements', 'count_id': 'construction_movements',
}


def protect_linked_expenses(c):
    """Database guard for register entries that supply construction costs (data v14).

    A stock booking keeps all its purchase facts. A stage cost follows its entry's amount, date and
    quantity (follow_expense_edit), so only moving the entry to another register or changing it to
    income is refused there. Data v13 refused every purchase-fact edit of both.
    """
    c.execute('DROP TRIGGER IF EXISTS protect_construction_expenses')
    booked = ('ledger_id', 'amount', 'date', 'qty', 'rate', 'unit', 'direction')
    c.execute(f"""CREATE TRIGGER IF NOT EXISTS protect_construction_booked_expenses
        BEFORE UPDATE OF {','.join(booked)} ON expenses
        WHEN ({' OR '.join(f'OLD.{f} IS NOT NEW.{f}' for f in booked)})
            AND EXISTS (SELECT 1 FROM construction_orders WHERE expense_id=OLD.id)
        BEGIN SELECT RAISE(ABORT, 'This purchase is linked to construction costing'); END""")
    c.execute("""CREATE TRIGGER IF NOT EXISTS protect_construction_stage_expenses
        BEFORE UPDATE OF ledger_id,direction ON expenses
        WHEN (OLD.ledger_id IS NOT NEW.ledger_id OR OLD.direction IS NOT NEW.direction)
            AND EXISTS (SELECT 1 FROM construction_work WHERE expense_id=OLD.id)
        BEGIN SELECT RAISE(ABORT, 'This purchase is linked to construction costing'); END""")


def booked_expense(c, lid, eid):
    return bool(c.execute('SELECT 1 FROM construction_orders WHERE expense_id=? AND ledger_id=?', (eid, lid)).fetchone())


def migrate(c):
    """Migrate the development prototype, preserving IDs and same-day insertion order."""
    for name, links in TABLES.items():
        table = 'construction_' + name
        foreign = ''.join(f', {key} TEXT REFERENCES {LINKS[key]}(id) DEFERRABLE INITIALLY DEFERRED'
                          for key in links)
        c.execute(f"""CREATE TABLE IF NOT EXISTS {table} (
            id TEXT PRIMARY KEY NOT NULL, ledger_id TEXT NOT NULL REFERENCES ledgers(id),
            details TEXT NOT NULL {foreign})""")
        c.execute(f'CREATE INDEX IF NOT EXISTS idx_{table}_ledger ON {table}(ledger_id)')
        for key in ('expense_id', 'bill_id'):
            if key in links:
                c.execute(f'CREATE INDEX IF NOT EXISTS idx_{table}_{key} ON {table}({key})')
    c.execute("""CREATE TABLE IF NOT EXISTS construction_parts (
        movement_id TEXT NOT NULL REFERENCES construction_movements(id) ON DELETE CASCADE,
        ordinal INTEGER NOT NULL, receipt_id TEXT NOT NULL REFERENCES construction_movements(id),
        quantity TEXT NOT NULL, cost INTEGER, PRIMARY KEY (movement_id, ordinal))""")
    c.execute("""CREATE TABLE IF NOT EXISTS construction_operations (
        id TEXT PRIMARY KEY NOT NULL, ledger_id TEXT NOT NULL REFERENCES ledgers(id),
        fingerprint TEXT NOT NULL, expense_id TEXT REFERENCES expenses(id), expense_request TEXT)""")
    protect_linked_expenses(c)
    for table, link, fields in (
        ('payable_bills', 'bill_id', ('ledger_id', 'amount', 'invoice_date', 'archived_at')),
    ):
        changed = ' OR '.join(f'OLD.{field} IS NOT NEW.{field}' for field in fields)
        c.execute(f"""CREATE TRIGGER IF NOT EXISTS protect_construction_{table} BEFORE UPDATE OF {','.join(fields)} ON {table}
            WHEN ({changed}) AND (
                EXISTS (SELECT 1 FROM construction_orders WHERE {link}=OLD.id)
                OR EXISTS (SELECT 1 FROM construction_work WHERE {link}=OLD.id))
            BEGIN SELECT RAISE(ABORT, 'This purchase is linked to construction costing'); END""")
    rows = list(c.execute("SELECT key,value FROM app_meta WHERE key GLOB 'construction_stock:*' ORDER BY key"))
    for key, value in rows:
        suffix = key[len(KEY):]
        if ':' not in suffix:
            data = json.loads(value)
            for stage in data.get('stages', []):
                stage['id'] = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps([suffix, stage], sort_keys=True)).hex
            _save(c, suffix, data)
        elif suffix.startswith('op:'):
            fingerprint = json.loads(value)
            lid, _ = json.loads(fingerprint)
            c.execute('INSERT INTO construction_operations VALUES (?,?,?,NULL,NULL)',
                      (suffix[3:], lid, fingerprint))
        elif not suffix.startswith('expense:'):
            raise store.Invalid('Unknown construction record in the upgrade database.')
    for key, value in rows:
        if key.startswith(KEY + 'expense:'):
            replay = json.loads(value)
            save_expense_replay(c, key[len(KEY + 'expense:'):], replay['id'], replay['request'])
    c.executemany('DELETE FROM app_meta WHERE key=?', [(row['key'],) for row in rows])


def detach_entry(c, lid, eid, source='desktop', reason=''):
    """The register entry stays the owner's: its construction links never block an edit or delete.

    Nothing from it was used: remove the booking and deliveries (the same checked removal as
    "Remove from stock"). Something was used: keep that stock history and drop only the
    ownership links, so the entry can change while stock keeps its own record.
    """
    if not _has_link(c, lid, 'expense_id', eid):
        return None
    data = _project(c, lid)
    day = calendar_date.today().isoformat()
    note = ('Hisaab: register entry changed; ' + (reason or 'detached from construction'))[:300]
    removal = None
    if any(r.get('expense_id') == eid for r in data['orders']):
        try:
            removal = _unlink_purchase(data, {'expense_id': eid, 'note': note, 'date': day})
        except store.Invalid:
            removal = None          # stock was used: keep its history, only the links go
    if removal is not None:
        record(c, lid, {'operation': uuid.uuid4().hex, 'kind': 'unlink_purchase', 'expense_id': eid,
                        'note': note, 'date': day, 'confirmed_removal': removal['confirmation']}, source)
        return 'removed'
    orders = [r['id'] for r in data['orders'] if r.get('expense_id') == eid]
    work = [r['id'] for r in data['work'] if r.get('expense_id') == eid]
    for table, ids in (('orders', orders), ('work', work)):
        if ids:
            c.execute(f'UPDATE construction_{table} SET expense_id=NULL WHERE ledger_id=? AND id IN (SELECT value FROM json_each(?))',
                      (lid, json.dumps(ids)))
    c.execute('UPDATE construction_operations SET expense_id=NULL WHERE expense_id=?', (eid,))
    store.hist(c, 'construction.detach', 'construction', eid, lid,
               'Register entry detached from construction; the stock history was kept',
               before={'orders': orders, 'work': work}, source=source)
    return 'detached'


def detach_bill(c, lid, bill_id, source='desktop', reason=''):
    """A supplier bill stays the owner's: its construction links never block editing or archiving.

    Keep all stock/stage records and history intact, and clear only the bill_id ownership links.
    """
    if not _has_link(c, lid, 'bill_id', bill_id):
        return None
    data = _project(c, lid)
    orders = [r['id'] for r in data['orders'] if r.get('bill_id') == bill_id]
    work = [r['id'] for r in data['work'] if r.get('bill_id') == bill_id]
    for table, ids in (('orders', orders), ('work', work)):
        if ids:
            c.execute(f'UPDATE construction_{table} SET bill_id=NULL WHERE ledger_id=? AND id IN (SELECT value FROM json_each(?))',
                      (lid, json.dumps(ids)))
    store.hist(c, 'construction.detach_bill', 'construction', bill_id, lid,
               'Supplier bill detached from construction; the stock history was kept',
               before={'orders': orders, 'work': work}, source=source)
    return 'detached'


def _save(c, lid, data):
    for name, links in TABLES.items():
        rows = data.get(name)
        if not rows:
            continue
        table = 'construction_' + name
        fields = ('id', 'ledger_id', 'details', *links)
        values = ','.join('?' for _ in fields)
        updates = ','.join(f'{key}=excluded.{key}' for key in fields[2:])
        # Lookup globally by ID so a collision on another Plot is still rejected.
        existing = {old['id']: tuple(old) for old in c.execute(
            f'SELECT {",".join(fields)} FROM {table} WHERE id IN (SELECT value FROM json_each(?))',
            (json.dumps([row['id'] for row in rows]),))}
        saved_parts = defaultdict(list)
        if name == 'movements':
            movement_ids = [row['id'] for row in rows if 'parts' in row]
            if movement_ids:
                for part in c.execute("""SELECT movement_id,receipt_id,quantity,cost FROM construction_parts
                                         WHERE movement_id IN (SELECT value FROM json_each(?))
                                         ORDER BY movement_id,ordinal""", (json.dumps(movement_ids),)):
                    saved_parts[part['movement_id']].append((part['receipt_id'], part['quantity'], part['cost']))
        for row in rows:
            details = {key: val for key, val in row.items() if key not in ('id', 'parts') and key not in links}
            # Explicit nulls are significant to the API and to equality after Restore.
            details.update({key: None for key in links if key in row and row[key] is None})
            args = (row['id'], lid, json.dumps(details, sort_keys=True), *(row.get(key) for key in links))
            old = existing.get(row['id'])
            if old is not None and old[1] != lid:
                raise store.Invalid('A construction record ID already belongs to another Plot.')
            if old != args:
                c.execute(f'INSERT INTO {table} VALUES ({values}) ON CONFLICT(id) DO UPDATE SET {updates}', args)
                existing[row['id']] = args
            if name == 'movements' and 'parts' in row:
                parts = [(part['receipt_id'], part['quantity'], part['cost']) for part in row['parts']]
                if saved_parts[row['id']] != parts:
                    c.execute('DELETE FROM construction_parts WHERE movement_id=?', (row['id'],))
                    c.executemany('INSERT INTO construction_parts VALUES (?,?,?,?,?)',
                                  [(row['id'], ordinal, *part) for ordinal, part in enumerate(parts)])
                    saved_parts[row['id']] = parts


def expense_replay(c, operation):
    row = c.execute('SELECT expense_id,expense_request FROM construction_operations WHERE id=?',
                    (operation,)).fetchone()
    if row and row['expense_request'] is not None:
        if row['expense_id'] is None:
            # The entry was detached/deleted on purpose. Re-running would add it twice.
            raise store.Invalid('This construction expense was removed from the register, so the same operation cannot be saved again.')
        return {'id': row['expense_id'], 'request': json.loads(row['expense_request'])}


def save_expense_replay(c, operation, eid, request):
    result = c.execute('UPDATE construction_operations SET expense_id=?, expense_request=? WHERE id=?',
                       (eid, json.dumps(request, sort_keys=True), operation))
    if result.rowcount != 1:
        raise store.Invalid('Construction expense is missing its operation record.')


def has_records(c, lid):
    return any(c.execute(f'SELECT 1 FROM construction_{name} WHERE ledger_id=? LIMIT 1', (lid,)).fetchone()
               for name in (*TABLES, 'operations'))


def _plot_ids(c):
    return [row[0] for row in c.execute(' UNION '.join(
        f'SELECT ledger_id FROM construction_{name}' for name in (*TABLES, 'operations')))]


def verify(c):
    for name in (*TABLES, 'operations', 'parts'):
        if c.execute(f'PRAGMA foreign_key_check(construction_{name})').fetchone():
            raise store.Invalid('The backup is missing a linked construction record.')
    for lid in _plot_ids(c):
        data = _project(c, lid)
        _availability(data)
        _lots(data)
        _verify_transfers(c, lid, data)


def backup_summary(c):
    return {'plots': len(_plot_ids(c)),
            'linked_bills': c.execute(
                'SELECT COUNT(*) FROM (SELECT bill_id FROM construction_orders WHERE bill_id IS NOT NULL '
                'UNION SELECT bill_id FROM construction_work WHERE bill_id IS NOT NULL)').fetchone()[0]}


def _verify_transfers(c, lid, data):
    for movement in data['movements']:
        if movement['kind'] != 'transfer':
            continue
        receipts = _project(c, movement['destination'])['movements']
        actual = sorted((r['origin_receipt_id'], r['quantity'], r['cost']) for r in receipts
                        if r.get('transfer_id') == movement['id'] and r.get('origin_plot') == lid)
        expected = sorted((p['receipt_id'], p['quantity'], p['cost']) for p in movement['parts'])
        if actual != expected:
            raise store.Invalid('A Plot transfer is missing its matching quantities or carrying cost.')


def merge(c, incoming, ledger_map, batch, source, taken=()):
    """Bring in an intact timeline or its continuation; reject diverged stock histories.

    A stage line follows its register entry when that entry is edited (follow_expense_edit), so the
    same line can differ between two computers in exactly those followed facts. When Merge took the
    backup's version of that entry (`taken`: entry IDs), the backup's line comes along with it;
    otherwise this computer's entry was kept, and so is its line.
    """
    if not store.cols(incoming, 'construction_operations'):
        return 0
    additions = 0
    changes = 0
    kept = set()
    plots = _plot_ids(incoming)
    for lid in plots:
        if ledger_map.get(lid) != lid:
            raise store.Invalid('Linked construction stock needs the original Plot ID. A name match is not safe.')
        remote, local = _project(incoming, lid), _project(c, lid)
        for name, rows in remote.items():
            overlap = min(len(rows), len(local[name]))
            for index, (theirs, mine) in enumerate(zip(rows[:overlap], local[name][:overlap])):
                if theirs == mine:
                    continue
                chosen = _followed_line(c, incoming, lid, theirs, mine, taken) if name == 'work' else None
                if chosen is None:
                    raise store.Invalid('Construction histories differ for this Plot. Merge stopped without changing either timeline.')
                rows[index] = chosen
                if chosen is mine:
                    kept.add(mine['id'])
                else:
                    changes += 1
        for name in ('orders', 'work'):
            for row in remote[name]:
                if row['id'] not in kept:   # a kept line was matched to this computer's entry above
                    _verify_purchase_links(c, incoming, lid, row)
        additions += sum(max(0, len(rows) - len(local[name])) for name, rows in remote.items())
        _save(c, lid, remote)
        _availability(_project(c, lid))
        _lots(_project(c, lid))

    for row in incoming.execute('SELECT * FROM construction_operations ORDER BY rowid'):
        existing = c.execute('SELECT * FROM construction_operations WHERE id=?', (row['id'],)).fetchone()
        if existing is not None and tuple(existing) != tuple(row):
            raise store.Invalid('A construction retry ID has different details in this backup.')
        if existing is None:
            c.execute('INSERT INTO construction_operations VALUES (?,?,?,?,?)', tuple(row))
            additions += 1

    total = additions + changes
    if total:
        verify(c)
        for row in incoming.execute("""SELECT entity_id, ledger_id, action, summary, before, after, at, source
                                       FROM history WHERE entity='construction' ORDER BY id"""):
            if row['action'] == 'construction.follow_expense' and kept & {
                    line['id'] for line in json.loads(row['after'] or '{}').get('work', ())}:
                continue   # that stage follow-up belongs to the other computer's edit, which was not taken
            if not c.execute("""SELECT 1 FROM history WHERE entity='construction' AND entity_id IS ?
                                AND ledger_id IS ? AND action=? AND before IS ? AND after IS ?""",
                             (row['entity_id'], row['ledger_id'], row['action'], row['before'], row['after'])).fetchone():
                c.execute("""INSERT INTO history(entity,entity_id,ledger_id,action,summary,before,after,at,source)
                             VALUES ('construction',?,?,?,?,?,?,?,?)""", tuple(row))
        store.hist(c, 'import', 'construction', batch, None, 'Linked construction stock merged',
                   after={'linked_rows_and_operations_added': additions, 'linked_rows_corrected': changes}, batch=batch, source=source)
    return total


FOLLOWED = ('cost', 'base_cost', 'date', 'quantity', 'unit')


def _followed_line(c, incoming, lid, theirs, mine, taken):
    """The stage line to keep when two copies differ only in what follows its register entry, else None."""
    eid = mine.get('expense_id')
    if not eid or theirs['id'] != mine['id'] or theirs.get('expense_id') != eid or any(
            theirs.get(key) != mine.get(key) for key in theirs.keys() | mine.keys() if key not in FOLLOWED):
        return None
    original, target = store.get_expense(incoming, eid), store.get_expense(c, eid)
    if (not original or not target or original['ledger_id'] != lid or target['ledger_id'] != lid
            or original['direction'] != target['direction']):
        return None
    chosen = theirs if eid in taken else mine
    return chosen if chosen.get('cost') == target['amount'] else None


def _verify_purchase_links(c, incoming, lid, row):
    if row.get('expense_id'):
        original = store.get_expense(incoming, row['expense_id'])
        target = store.get_expense(c, row['expense_id'])
        fields = ('ledger_id', 'amount', 'date', 'direction', 'qty', 'rate', 'unit', 'rate_basis', 'discount')
        if not original or not target or target['ledger_id'] != lid or any(target[k] != original[k] for k in fields):
            raise store.Invalid('A linked construction expense could not be matched exactly. Merge stopped without changes.')
    if row.get('bill_id'):
        bill = (lid, row['bill_id'])
        sql = 'SELECT amount,revision,archived_at FROM payable_bills WHERE ledger_id=? AND id=?'
        original, target = incoming.execute(sql, bill).fetchone(), c.execute(sql, bill).fetchone()
        links = 'SELECT * FROM payable_settlements WHERE bill_id=? ORDER BY id'
        if (not original or not target or tuple(original) != tuple(target)
                or list(incoming.execute(links, (bill[1],))) != list(c.execute(links, (bill[1],)))):
            raise store.Invalid('A linked supplier bill or settlement could not be matched. Include the bills and their payments in Merge.')


def _text(data, name, limit=120):
    value = data.get(name, '')
    if not isinstance(value, str) or len(value.strip()) > limit:
        raise store.Invalid('Invalid ' + name + '.')
    return ' '.join(value.split())


def _number(data, name, minimum=Decimal('0.001')):
    try:
        value = Decimal(str(data.get(name)))
        if not value.is_finite() or not minimum <= value <= 10**12 or value != value.quantize(Decimal('.001')):
            raise ValueError()
    except (InvalidOperation, ValueError):
        raise store.Invalid(f'Enter a valid {name} (up to three decimal places).') from None
    return value


def _round(value):
    return int(value.quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def _qty(value):
    return Decimal(str(value))


def _stock_key(row):
    return tuple(row[field].casefold() for field in ('item', 'unit', 'specification'))


def _project(c, lid):
    ledger = store.get_ledger(c, lid)
    if not ledger or ledger['type'] != 'plot':
        raise store.Invalid('Choose a Plot register.')
    data = {}
    for name, links in TABLES.items():
        data[name] = [
            {'id': row['id'], **json.loads(row['details']),
             **{key: row[key] for key in links if row[key] is not None}}
            for row in c.execute(f'SELECT * FROM construction_{name} WHERE ledger_id=? ORDER BY rowid', (lid,))
        ]
    movements = {row['id']: row for row in data['movements']}
    for row in c.execute("""SELECT p.movement_id,p.receipt_id,p.quantity,p.cost
                           FROM construction_parts p JOIN construction_movements m ON m.id=p.movement_id
                           WHERE m.ledger_id=? ORDER BY p.movement_id,p.ordinal""", (lid,)):
        movements[row['movement_id']].setdefault('parts', []).append(
            {key: row[key] for key in ('receipt_id', 'quantity', 'cost')})
    # mismatches already in the saved stock are known: a new action is refused only for a new mismatch (2.9.2)
    found = []
    try:
        _availability(data, problems=found); _lots(data, found)
    except store.Invalid:
        pass
    _KNOWN.messages = getattr(_KNOWN, 'messages', set()) | {p['message'] for p in found}
    return data


_KNOWN = threading.local()


def forget_known():
    """Each request starts with no tolerated mismatches; loading a plot learns its own."""
    _KNOWN.messages = set()


def _refuse(message, problems, record):
    """Reading lists the mismatch; saving refuses it unless it was already in the saved stock."""
    if problems is None:
        if message in getattr(_KNOWN, 'messages', set()):
            return False
        raise store.Invalid(message)
    problems.append(record)
    return True


def _stage(data):
    stage, substage = _text(data, 'stage'), _text(data, 'substage')
    if not stage or not substage:
        raise store.Invalid('Choose a stage and sub-stage.')
    return {'stage': stage, 'substage': substage}


def _stage_key(row):
    return (row.get('stage') or '').casefold(), (row.get('substage') or '').casefold()


def _completion(data):
    return {_stage_key(row): row for row in data['stages'] if row.get('kind') in ('stage_complete', 'stage_reopen')}


def _measurement(payload, event):
    row = {**event, **_stage(payload), 'item': _text(payload, 'item'),
           'unit': _text(payload, 'unit', 30), 'quantity': str(_number(payload, 'quantity'))}
    if not row['item'] or not row['unit']:
        raise store.Invalid('Enter what was measured and its unit.')
    return row

def _material(data):
    item = _text(data, 'item')
    unit = _text(data, 'unit', 30).casefold()
    if not item or not unit:
        raise store.Invalid('Enter the item and unit.')
    material = {'item': ALIASES.get(item.casefold(), item).title(), 'unit': UNITS.get(unit, unit),
                'specification': _text(data, 'specification', 300)}
    details = {field: _text(data, field, 90) for field in RATE_FIELDS}
    if any(details.values()):
        material.update(details)
        material['specification'] = ' · '.join(f'{label}: {details[key]}' for key, label in
                                               zip(RATE_FIELDS, ('Grade', 'Size', 'Delivery'))
                                               if details[key])
    return material


def _material_fields(row):
    return {key: row[key] for key in ('item', 'unit', 'specification', *RATE_FIELDS) if key in row}


def _material_quantity(data, minimum=Decimal('0.001')):
    material = _material(data)
    quantity = _number(data, 'quantity', minimum)
    if material['item'] == 'Steel':
        if material['unit'] == 'ton':
            quantity *= 1000
            material['unit'] = 'kg'
        if material['unit'] != 'kg':
            raise store.Invalid('Enter the actual steel weight in kg or metric tons.')
    return material, quantity


def _linked_expense(c, lid, eid):
    expense = store.get_expense(c, eid) if eid else None
    if not expense or expense['ledger_id'] != lid or expense['direction'] != 'expense' or expense.get('plot_acquisition'):
        raise store.Invalid('Choose an expense from this Plot register.')
    if c.execute('SELECT 1 FROM payable_settlements WHERE expense_id=? AND unlinked_at IS NULL', (eid,)).fetchone():
        raise store.Invalid('This is a supplier bill payment. Link the full bill to construction instead.')
    if c.execute('SELECT 1 FROM advances WHERE expense_id=? AND reverses_id IS NULL', (eid,)).fetchone():
        raise store.Invalid('This is a contractor advance. Link the actual work cost when confirmed.')
    return expense


def protects_expense(c, lid, eid):
    return _has_link(c, lid, 'expense_id', eid)


def follow_expense_edit(c, lid, eid, before, after, source='desktop'):
    """A register entry that supplies a stage cost was edited: keep that stage cost in step.

    The stage line takes the entry's new amount (less any freight recorded inside it), its new
    date when it carried the entry's date, and its new quantity when it carried the entry's
    quantity. A stock booking or a completed stage cannot follow silently, so those refuse.
    """
    if all(before.get(k) == after.get(k) for k in ('amount', 'date', 'qty', 'unit')):
        return
    data = _project(c, lid)
    if any(row.get('expense_id') == eid for row in data['orders']):
        raise store.Invalid('This purchase is booked into construction stock. Correct the booking in Construction '
                            'stock; its amount, date and quantity cannot be changed from the register. Or remove it from stock '
                            'first (allowed while none of it is used), edit it, and add it to stock again.')
    rows = [row for row in data['work'] if row.get('expense_id') == eid]
    closed = _completion(data)
    changed = []
    for row in rows:
        if closed.get(_stage_key(row), {}).get('kind') == 'stage_complete':
            detach_entry(c, lid, eid, source, 'Register entry changed (stage marked complete)')
            return
        freight = row.get('freight') or 0
        if after['amount'] < freight:
            detach_entry(c, lid, eid, source, 'Register entry amount below recorded freight')
            return
        new = {**row, 'cost': after['amount'], 'base_cost': after['amount'] - freight}
        if row.get('date') == before['date'] and after['date'] != before['date']:
            new['date'] = after['date']
        try:
            new.update(_followed_quantity(row, before, after))
        except store.Invalid:
            detach_entry(c, lid, eid, source, 'Register entry unit changed')
            return
        if new != row:
            changed.append((row, new))
    if not changed:
        return
    for row, new in changed:
        data['work'][data['work'].index(row)] = new
    _save(c, lid, {'work': [new for _, new in changed]})
    store.hist(c, 'construction.follow_expense', 'construction', eid, lid,
               'Stage cost updated with its edited expense', before={'work': [row for row, _ in changed]},
               after={'work': [new for _, new in changed]}, source=source)


def _direct_quantity(row, entry):
    """A register entry's quantity in a direct stage line's own unit, converted the way
    _material_quantity stored it (steel tons -> kg), or None when it cannot be."""
    if entry.get('qty') in (None, '', 0):
        return None
    try:
        material, quantity = _material_quantity(
            {'item': row['item'], 'unit': entry.get('unit') or row.get('unit') or '', 'quantity': entry['qty']})
    except store.Invalid:
        return None
    return quantity if material['unit'].casefold() == (row.get('unit') or '').casefold() else None


def _followed_quantity(row, before, after):
    """The quantity (and unit) a stage line takes when it carried its entry's quantity, else {}."""
    if row.get('quantity') in (None, '') or not before.get('qty'):
        return {}
    if row['kind'] == 'direct':
        old = _direct_quantity(row, before)
        if old is None or old != _qty(row['quantity']) or not after.get('qty'):
            return {}   # the stage quantity was entered separately (or the entry no longer has one)
        new = _direct_quantity(row, after)
        if new is None:
            raise store.Invalid(f'{row["item"]} in {row["stage"]} › {row["substage"]} counts this expense’s quantity in '
                                f'{row["unit"]}. Enter the quantity in {row["unit"]}'
                                f'{" or tons" if row["item"] == "Steel" else ""} (up to three decimals), or correct the '
                                'stage line in Construction stock first.')
        return {'quantity': format(new.normalize(), 'f')} if new != old else {}
    if (row.get('unit') or '') != (before.get('unit') or '') or _qty(row['quantity']) != _qty(before['qty']):
        return {}   # the work quantity was entered separately
    if not after.get('qty') or not after.get('unit'):
        return {}
    if _qty(after['qty']) == _qty(before['qty']) and after['unit'] == before['unit']:
        return {}
    return {'quantity': format(_qty(after['qty']).normalize(), 'f'), 'unit': after['unit']}


def protects_bill(c, lid, bill_id):
    return _has_link(c, lid, 'bill_id', bill_id)


def _has_link(c, lid, column, value):
    return any(c.execute(f'SELECT 1 FROM construction_{name} WHERE {column}=? AND ledger_id=?',
                         (value, lid)).fetchone() for name in ('orders', 'work'))


def _lots(data, problems=None):
    """Receipt batches and what is left of each. When saving, a use larger than its batch is refused. When only
    reading (problems is a list), it is listed there and the page still opens: one old mismatch must never lock the
    owner out of the stock page and the Books Assistant (2.9.2)."""
    lots = {}
    for movement in sorted(data['movements'], key=lambda row: row['date']):
        if movement['kind'] == 'receive':
            lots[movement['id']] = {**movement, 'left': _qty(movement['quantity']), 'allocated': 0}
        for part in movement.get('parts', ()):
            lot = lots.get(part['receipt_id'])
            take = _qty(part['quantity'])
            if lot is None or take > lot['left']:
                missing = take - (lot['left'] if lot is not None else 0)
                label = movement.get('substage') or movement['kind']
                message = f'{label} on {movement["date"]}: {missing} {movement["unit"]} short in the recorded batch.'
                _refuse(message, problems, {'kind': 'short_batch', 'date': movement['date'], 'stage': movement.get('stage') or '',
                                            'substage': movement.get('substage') or '', 'item': movement.get('item') or '',
                                            'unit': movement['unit'], 'missing': str(missing), 'movement_id': movement['id'], 'message': message})
                if lot is None:
                    continue
                take = lot['left']
            lot['left'] -= take
            lot['allocated'] += part['cost'] or 0
    return lots


def _availability(data, corrected_receipt=None, problems=None):
    """Validate the timeline, including reservations and fixed receipt allocations. Reading (problems is a list)
    lists a shortfall there instead of refusing."""
    balances, reservations = {}, {}
    adjusted = {row['count_id'] for row in data['movements'] if row.get('count_id')} if corrected_receipt else set()
    corrected_material = None
    for row in sorted(data['movements'], key=lambda r: r['date']):
        key = _stock_key(row)
        on_site = balances.get(key, Decimal(0))
        qty = _qty(row['quantity'])
        stage = _stage_key(row)
        book = reservations.setdefault(key, {})
        kind = row['kind']
        if corrected_receipt and row['id'] == corrected_receipt:
            corrected_material = key
        if kind == 'receive' and not row.get('mix_id'):
            on_site += qty
        elif kind == 'reserve':
            book[stage] = book.get(stage, Decimal(0)) + qty
        elif kind == 'release':
            held = book.get(stage, Decimal(0))
            if qty > held:
                message = f'{row["substage"]} has only {held} {row["unit"]} reserved on {row["date"]}.'
                _refuse(message, problems, {'kind': 'release', 'date': row['date'], 'substage': row.get('substage') or '', 'item': row.get('item') or '',
                                            'unit': row['unit'], 'missing': str(qty - held), 'movement_id': row['id'], 'message': message})
                qty = held
            book[stage] = held - qty
        elif kind in ('issue', 'return', 'waste', 'transfer', 'count_loss'):
            on_site -= qty
            if kind == 'issue':
                book[stage] = max(Decimal(0), book.get(stage, Decimal(0)) - qty)
        elif kind == 'count' and key == corrected_material and qty - on_site != _qty(row['difference']):
            if row['id'] in adjusted:
                raise store.Invalid(f'This changes the basis of the confirmed {row["item"]} stock adjustment on {row["date"]}. Review the original delivery and count together.')
            row.update(expected=str(on_site), difference=str(qty - on_site))
        reserved = sum(book.values(), Decimal(0))
        if reserved > on_site:
            message = f'{row.get("substage") or kind} on {row["date"]}: {reserved - on_site} {row["unit"]} short after existing reservations.'
            if problems is None or not any(p['message'] == message for p in problems):
                _refuse(message, problems, {'kind': 'reserved', 'date': row['date'], 'substage': row.get('substage') or '', 'item': row.get('item') or '',
                                 'unit': row['unit'], 'missing': str(reserved - on_site), 'movement_id': row['id'], 'message': message})
        balances[key] = on_site
    return balances, reservations


def _report(data):
    totals = {}
    measured = defaultdict(dict)
    completion = _completion(data)
    for row in [*data['work'], *(m for m in data['movements'] if m['kind'] == 'issue'),
                *completion.values(), *data['measurements']]:
        key = _stage_key(row)
        if not all(key):
            continue
        group = totals.setdefault(key, {'stage': row['stage'], 'substage': row['substage'], 'known_cost': 0,
                                        'unpriced_lines': 0, 'lines': [], 'breakdown': {
                                            label: 0 for label in ('Stock issued', 'Direct material', 'Labour', 'Transport', 'Services')}})
        if row['kind'] == 'measurement':
            item_unit = row['item'].casefold(), row['unit'].casefold()
            measurements = measured[key]
            measurements[item_unit] = measurements.get(item_unit, Decimal(0)) + _qty(row['quantity'])
            continue
        if row['kind'] in ('stage_complete', 'stage_reopen'):
            continue
        category = {'issue': 'Stock issued', 'direct': 'Direct material', 'labour': 'Labour',
                    'transport': 'Transport', 'service': 'Services'}[row['kind']]
        known = row.get('cost')
        if row.get('cost') is None:
            group['unpriced_lines'] += 1
            known = sum(part['cost'] or 0 for part in row.get('parts', ()))
        group['known_cost'] += known
        group['breakdown'][category] += known
        group['lines'].append(row)
    for key, group in totals.items():
        closed = completion.get(key, {})
        group['completed_on'] = closed['date'] if closed.get('kind') == 'stage_complete' else None
        quantities = {}
        for row in group['lines']:
            if 'quantity' in row:
                material_key = _stock_key(row)
                quantities[material_key] = quantities.get(material_key, Decimal(0)) + _qty(row['quantity'])
        group['quantities'] = [{'item': item, 'unit': unit, 'specification': spec, 'quantity': str(qty)}
                                for (item, unit, spec), qty in quantities.items()]
        group['work_unit_costs'] = [
            {'item': item, 'unit': unit, 'quantity': str(qty),
             'cost_per_unit': None if group['unpriced_lines'] or not group['lines'] else _rate(group['known_cost'], qty)}
            for (item, unit), qty in measured.get(key, {}).items()]
    return list(totals.values())


def _rate(value, quantity):
    return str((Decimal(value) / _qty(quantity)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP))


def rate_summary(rates):
    """Rate ka hisaab (2.9.x): for each material, the latest landed rate, the change since the purchase before it,
    the average rate in each month and per supplier. Averages are weighted by quantity (total cost / total quantity),
    from the same received purchases the Purchase rate history lists. Bricks are priced per 1,000 as elsewhere."""
    groups = {}
    for r in rates:
        key = (r['item'].casefold(), r['unit'].casefold())
        g = groups.setdefault(key, {'item': r['item'], 'unit': r['unit'], 'per': '1000 ' + r['unit'] if r['unit'] == 'brick' else r['unit'],
                                    'buys': []})
        qty = _qty(r['quantity'])
        if r['kind'] != 'direct':
            qty = min(qty, _qty(r.get('received') or r['quantity']))
            cost = _round(Decimal(r['cost']) * qty / _qty(r['quantity']))
        else:
            cost = Decimal(r['cost'])
        if qty <= 0:
            continue
        g['buys'].append({'date': r.get('last_received') or r['date'], 'supplier': r.get('supplier') or '',
                          'quantity': qty, 'cost': cost, 'specification': r.get('specification') or ''})
    scale = lambda g: Decimal(1000) if g['unit'] == 'brick' else Decimal(1)

    def avg(rows, g):
        q = sum((b['quantity'] for b in rows), Decimal(0))
        return _rate(sum((b['cost'] for b in rows), Decimal(0)), q / scale(g)), str(q)

    out = []
    for g in groups.values():
        buys = sorted(g['buys'], key=lambda b: b['date'])
        if not buys:
            continue
        last = buys[-1]
        latest = _rate(last['cost'], last['quantity'] / scale(g))
        before = _rate(buys[-2]['cost'], buys[-2]['quantity'] / scale(g)) if len(buys) > 1 else None
        months, suppliers = {}, {}
        for b in buys:
            months.setdefault(b['date'][:7], []).append(b)
            suppliers.setdefault(b['supplier'] or '', []).append(b)
        month_rows = [{'month': m, 'rate': avg(rows, g)[0], 'quantity': avg(rows, g)[1], 'buys': len(rows)} for m, rows in sorted(months.items())]
        supplier_rows = sorted(({'supplier': s, 'rate': avg(rows, g)[0], 'quantity': avg(rows, g)[1], 'buys': len(rows),
                                 'last_date': rows[-1]['date']} for s, rows in suppliers.items()), key=lambda s: Decimal(s['rate']))
        out.append({'item': g['item'], 'unit': g['unit'], 'per': g['per'], 'latest_rate': latest, 'latest_date': last['date'],
                    'latest_supplier': last['supplier'], 'previous_rate': before,
                    'change_percent': _rate((Decimal(latest) - Decimal(before)) * 100, before) if before and Decimal(before) else None,
                    'average_rate': avg(buys, g)[0], 'quantity': avg(buys, g)[1], 'buys': len(buys),
                    'months': month_rows, 'suppliers': supplier_rows})
    return sorted(out, key=lambda r: r['item'].casefold())


def _rate_history(rates):
    previous = {}
    for row in sorted(rates, key=lambda r: r.get('last_received') or r['date']):
        details = tuple(row.get(field, '').casefold() for field in RATE_FIELDS)
        if any(details) and not all(details):
            continue
        key = (*_stock_key(row)[:2], details) if all(details) else _stock_key(row)
        latest, prior_purchase = previous.get(key, (None, None))
        same_purchase = latest and latest.get('purchase_id', latest['id']) == row.get('purchase_id', row['id'])
        prior = prior_purchase if same_purchase else latest
        if key[2] and prior:
            old = Decimal(prior['display_unit_rate'])
            delta = Decimal(row['display_unit_rate']) - old
            row['previous_rate'] = {'date': prior.get('last_received') or prior['date'],
                                    'landed_rate': str(old), 'base_rate': prior['display_base_rate'],
                                    'supplier': prior.get('supplier', ''), 'voucher': prior.get('voucher', ''),
                                    'difference': str(delta), 'percent': _rate(delta * 100, old) if old else None}
        previous[key] = row, prior
    return rates


def state(c, lid):
    data = _project(c, lid)
    orders = []
    balances = {}
    problems = []   # old mismatches in the saved stock: shown on the page with a way to fix them, never a locked page
    lots = _lots(data, problems)
    _, reservations = _availability(data, problems=problems)
    for lot in lots.values():
        key = _stock_key(lot)
        row = balances.setdefault(key, {**_material_fields(lot), 'available': Decimal(0)})
        row['available'] += lot['left']
    for key, row in balances.items():
        row['reserved'] = sum(reservations.get(key, {}).values(), Decimal(0))
        row['free'] = row['available'] - row['reserved']
    for order in data['orders']:
        deliveries = [m for m in data['movements'] if m.get('order_id') == order['id']]
        received = sum((_qty(m['quantity']) for m in deliveries), Decimal(0))
        pending = _qty(order['quantity']) - received
        payment = 'No payment recorded here'
        payment_status = 'unrecorded'
        if order.get('expense_id'):
            payment = 'Paid expense'
            payment_status = 'paid'
        elif order.get('bill_id'):
            import payables
            bill = payables.get_bill(c, lid, order['bill_id'])
            payment_status = bill['status']
            if payment_status == 'partial' and not received:
                payment_status = 'advance'
            labels = {'advance': 'Advance', 'partial': 'Part-paid', 'paid': 'Paid', 'unpaid': 'Unpaid'}
            payment = (f'{labels[payment_status]} · paid Rs {bill["paid"]:,} · outstanding Rs {bill["outstanding"]:,}'
                       if payment_status in labels else 'Payment needs review')
        orders.append({**order, 'received': str(received), 'pending': str(pending), 'payment': payment,
                        'payment_status': payment_status,
                        'delivery_status': 'Booked only' if not received else 'Partly received' if pending else 'Fully received',
                        'last_received': max((r['date'] for r in deliveries), default=None),
                        'unit_rate': _rate(order['cost'], order['quantity']) if order['cost'] is not None else None})
    linked = {r.get('expense_id') for r in data['orders'] + data['work']}
    expenses = []
    linked_descriptions = {}
    acquisitions = store.acquisition_ids(c)
    for row in c.execute("""SELECT id,date,description,voucher,amount,qty,unit,rate,direction,category,subcategory
                           FROM expenses e WHERE ledger_id=? AND NOT EXISTS (
                               SELECT 1 FROM payable_settlements s WHERE s.expense_id=e.id AND s.unlinked_at IS NULL)
                           ORDER BY date DESC,rowid DESC""", (lid,)):
        if row['id'] in linked:
            linked_descriptions[row['id']] = row['description']
        elif row['direction'] == 'expense' and row['id'] not in acquisitions:
            expenses.append(dict(row))
    rates = [{**r, 'unit_rate': _rate(r['cost'], r['quantity']), 'base_rate': _rate(r.get('base_cost', r['cost']), r['quantity']),
              'display_unit_rate': _rate(r['cost'], _qty(r['quantity']) / (1000 if r['unit'] == 'brick' else 1)),
              'display_base_rate': _rate(r.get('base_cost', r['cost']), _qty(r['quantity']) / (1000 if r['unit'] == 'brick' else 1))}
             for r in orders + data['work'] if 'quantity' in r and r.get('cost') is not None
             and (r['kind'] == 'direct' or Decimal(r.get('received', '0')) > 0)]
    bills = [dict(r) for r in c.execute("""SELECT id,party,reference,invoice_date,amount FROM payable_bills
                                         WHERE ledger_id=? AND archived_at IS NULL
                                         ORDER BY invoice_date DESC,rowid DESC""", (lid,))
             if not protects_bill(c, lid, r['id'])]
    current_stage = next((row for row in reversed(data['stages']) if row.get('kind') == 'stage_focus'), None)
    receipt_refs = defaultdict(list)
    for sha, file in _receipt_index(c, lid).items():
        for eid in file['members']:
            receipt_refs[eid].append(sha)
    return {**data, 'orders': orders, 'rates': _rate_history(rates), 'rate_summary': rate_summary(rates), 'unlinked_expenses': expenses,
             'unlinked_bills': bills, 'linked_descriptions': linked_descriptions,
             'current_stage': current_stage, 'receipt_refs': dict(receipt_refs),
            'lots': [{**lot, 'left': str(lot['left'])} for lot in lots.values()],
            'stock': [{**r, **{k: str(r[k]) for k in ('available', 'reserved', 'free')}} for r in balances.values()],
             'report': _report(data), 'problems': problems, 'default_stages': STAGES, 'default_items': ITEMS, 'default_labour': LABOUR}


def _receive(data, event, order, quantity):
    if event['date'] < order['date']:
        raise store.Invalid('A delivery cannot be dated before its booking.')
    previous = sum((_qty(m['quantity']) for m in data['movements'] if m.get('order_id') == order['id']), Decimal(0))
    ordered = _qty(order['quantity'])
    if previous + quantity > ordered:
        raise store.Invalid(f'Only {ordered - previous} {order["unit"]} remain on this booking.')
    cost = _round(order['cost'] * (previous + quantity) / ordered) - _round(order['cost'] * previous / ordered)
    receipt = {**event, **_material_fields(order), 'kind': 'receive',
               'order_id': order['id'], 'quantity': str(quantity), 'cost': cost}
    data['movements'].append(receipt)
    if order.get('stage'):
        data['movements'].append({**receipt, **_stage(order), 'kind': 'reserve', 'id': uuid.uuid4().hex,
                                  'order_id': None, 'reserved_receipt': receipt['id'], 'cost': None})


def _prorate(total, weights):
    """Cumulative rounding allocates the exact total, including the last rupee."""
    denominator = sum(weights)
    allocated = 0
    through = 0
    for weight in weights:
        through += weight
        next_total = _round(Decimal(total) * through / denominator)
        yield next_total - allocated
        allocated = next_total


def _receive_order(data, event, payload):
    data['orders'].append(event)
    received = _number(payload, 'received', Decimal(0)) if payload.get('received') not in (None, '') else Decimal(0)
    if received and event['item'] == 'Steel' and _material(payload)['unit'] == 'ton':
        received *= 1000
    if received:
        _receive(data, {**event, 'id': uuid.uuid4().hex}, event, received)


def _multi_item_order(data, event, payload, saved_discount):
    lines = payload['lines']
    if not isinstance(lines, list) or not 2 <= len(lines) <= 50 or any(not isinstance(r, dict) for r in lines):
        raise store.Invalid('Enter 2 to 50 item lines from this bill.')
    values = [_round(_number(row, 'gross_value', Decimal(1))) for row in lines]
    weights = [_number(row, 'verified_kg') if row.get('verified_kg') not in (None, '') else None for row in lines]
    freight = event['freight']
    discount = saved_discount
    if payload.get('bill_discount') not in (None, ''):
        discount = _round(_number(payload, 'bill_discount', Decimal(0)))
        if saved_discount is not None and discount != saved_discount:
            raise store.Invalid('Use the discount already confirmed on the original expense.')
    discount = discount or 0
    if discount > sum(values) or sum(values) + freight - discount != event['cost']:
        raise store.Invalid('Item values plus freight less the bill discount must match the saved net bill total.')
    freight_basis = 'Verified kg' if all(weights) else 'Item value'
    for index, (row, value, discount_share, freight_share) in enumerate(zip(
            lines, values, _prorate(discount, values), _prorate(freight, weights if all(weights) else values))):
        material, quantity = _material_quantity(row)
        eid = event['id'] if index == 0 else uuid.uuid5(uuid.UUID(event['id']), str(index)).hex
        line = {**event, **material, 'id': eid, 'purchase_id': event['id'], 'quantity': str(quantity),
                'gross_value': value, 'discount': discount_share, 'freight': freight_share,
                'freight_basis': freight_basis, 'base_cost': value - discount_share,
                'cost': value - discount_share + freight_share}
        if row.get('stage') or row.get('substage'):
            line.update(_stage(row))
        _receive_order(data, line, row)


def _allocate(data, material, quantity, chosen, date):
    lots = [lot for lot in _lots(data).values()
            if _stock_key(lot) == _stock_key(material) and lot['left'] > 0 and lot['date'] <= date]
    available = sum((lot['left'] for lot in lots), Decimal(0))
    if available < quantity:
        raise store.Invalid(f'Only {available} {material["unit"]} available. Source for {quantity-available} {material["unit"]} is missing.')
    if chosen:
        if not isinstance(chosen, list) or any(not isinstance(p, dict) for p in chosen):
            raise store.Invalid('Choose valid receipt quantities.')
        picks = {str(part.get('receipt_id')): _number(part, 'quantity') for part in chosen}
        if len(picks) != len(chosen) or sum(picks.values()) != quantity:
            raise store.Invalid('Selected receipt quantities must add up to the movement quantity.')
        if not set(picks) <= {lot['id'] for lot in lots}:
            raise store.Invalid('A selected receipt is no longer available.')
    else:
        picks = {}
        remaining = quantity
        for lot in sorted(lots, key=lambda r: r['date']):
            if remaining <= 0:
                break
            picks[lot['id']] = min(remaining, lot['left'])
            remaining -= picks[lot['id']]
    parts = []
    for lot in lots:
        if lot['id'] not in picks:
            continue
        take = picks[lot['id']]
        if take > lot['left']:
            raise store.Invalid('A selected receipt does not have enough stock.')
        cost = None
        if lot['cost'] is not None:
            remaining_cost = lot['cost'] - lot['allocated']
            cost = _round(remaining_cost * take / lot['left'])
        parts.append({'receipt_id': lot['id'], 'quantity': str(take), 'cost': cost})
    return parts


def _date(payload):
    try:
        return calendar_date.fromisoformat(_text(payload, 'date', 10)).isoformat()
    except ValueError:
        raise store.Invalid('Enter a valid date.') from None


def _issue(data, payload, event):
    kind = event['kind']
    if kind not in ('issue', 'return', 'waste', 'transfer'):
        raise store.Invalid('Choose an issue, return, waste or transfer action.')
    material, quantity = _material_quantity(payload)
    stage = _stage(payload) if kind == 'issue' else {}
    if kind == 'issue' and _completion(data).get(_stage_key(stage), {}).get('kind') == 'stage_complete':
        raise store.Invalid('This stage is complete. Reopen it with a reason before adding work.')
    if kind == 'return' and not payload.get('parts'):
        raise store.Invalid('Select the original receipt batch for this supplier return.')
    parts = _allocate(data, material, quantity, payload.get('parts'), event['date'])
    row = {**event, **material, **stage, 'quantity': str(quantity), 'parts': parts,
             'cost_method': _cost_method(data, payload, parts),
             'cost': None if any(p['cost'] is None for p in parts) else sum(p['cost'] for p in parts)}
    if kind == 'return':
        credit = payload.get('supplier_credit')
        row['supplier_credit'] = None if credit in (None, '') else _round(_number(payload, 'supplier_credit', Decimal(0)))
        row['credit_difference'] = (row['cost'] - row['supplier_credit']
                                    if row['cost'] is not None and row['supplier_credit'] is not None else None)
    return row


def _cost_method(data, payload, parts):
    if any(p['cost'] is None for p in parts):
        return 'Cost Pending'
    lots = _lots(data)
    if all(lots[p['receipt_id']].get('mixed') for p in parts):
        return 'Weighted Average (Mixed)'
    return 'Selected Batch' if payload.get('parts') else 'FIFO allocation'


def preview(c, lid, payload):
    if payload.get('kind') == 'link_stage_batch':
        return _stage_batch_preview(c, lid, payload)[0]
    data = _project(c, lid)
    if payload.get('kind') == 'correct_order':
        return _booking_correction(c, lid, data, payload)[0]
    if payload.get('kind') == 'correct_work':
        return _work_correction(data, payload)
    if payload.get('kind') == 'correct_issue':
        return _issue_correction(data, payload)
    if payload.get('kind') == 'unlink_purchase':
        return _unlink_purchase(data, payload)
    if payload.get('kind') == 'transfer':
        _destination(c, lid, payload)
    row = _issue(data, payload, {'id': '', 'kind': payload.get('kind'), 'date': _date(payload)})
    data['movements'].append(row)
    balances, reservations = _availability(data)
    lots = _lots(data)
    key = _stock_key(row)
    reserved = sum(reservations[key].values(), Decimal(0))
    return {'parts': row['parts'], 'cost': row['cost'], 'cost_method': row['cost_method'],
             'credit_difference': row.get('credit_difference'),
             'remaining': str(balances[key]), 'reserved': str(reserved), 'free': str(balances[key] - reserved),
             'receipts': {p['receipt_id']: lots[p['receipt_id']]['date'] for p in row['parts']}}


def _confirmed_allocation(data, row):
    data['movements'].append(row)
    balances, reservations = _availability(data)
    key = _stock_key(row)
    return {'remaining': str(balances[key]), 'reserved': str(sum(reservations[key].values(), Decimal(0)))}


def _destination(c, lid, payload):
    destination = _text(payload, 'destination', 40)
    if destination == lid:
        raise store.Invalid('Choose a different destination Plot.')
    return destination, _project(c, destination)


def quote(c, lid, payload):
    data = _project(c, lid)
    stage = _stage(payload)
    rows = payload.get('lines')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise store.Invalid('Enter at least one quote line (up to 100).')
    lines = []
    for row in rows:
        if not isinstance(row, dict):
            raise store.Invalid('Invalid quote line.')
        item, unit, category = (_text(row, key) for key in ('item', 'unit', 'category'))
        if not item or not unit or category not in ('Material', 'Labour', 'Delivery', 'Other'):
            raise store.Invalid('Choose the category, item and unit for each quote line.')
        quantity, rate = _number(row, 'quantity'), _number(row, 'rate', Decimal(0))
        lines.append({'item': item, 'unit': unit, 'category': category, 'quantity': str(quantity), 'rate': str(rate),
                      'amount': _round(quantity * rate)})
    extras = {key: _round(_number(payload, key, Decimal(0))) if payload.get(key) not in (None, '') else 0
              for key in ('wastage', 'overhead', 'profit')}
    reference = next((row for row in _report(data) if _stage_key(row) == _stage_key(stage)), None)
    basis = [row for row in data['measurements'] if _stage_key(row) == _stage_key(stage)]
    return {**stage, 'lines': lines, **extras, 'total': sum(x['amount'] for x in lines) + sum(extras.values()),
             'historical': reference, 'measurements': basis}


def _source_purchase(c, lid, payload):
    eid = _text(payload, 'expense_id', 40)
    bill_id = _text(payload, 'bill_id', 40)
    if eid and bill_id:
        raise store.Invalid('Link either an expense or a supplier bill.')
    if eid:
        expense = _linked_expense(c, lid, eid)
        if protects_expense(c, lid, eid):
            raise store.Invalid('This expense is already linked to a construction record.')
        details = {'expense_id': eid, 'voucher': expense['voucher'], 'supplier': (expense.get('supplier') or {}).get('name', '')}
        return expense, details
    if bill_id:
        import payables
        bill = payables.get_bill(c, lid, bill_id)
        if bill['archived_at'] or protects_bill(c, lid, bill_id):
            raise store.Invalid('Choose a current supplier bill without a construction link.')
        return bill, {'bill_id': bill_id, 'voucher': bill['reference'], 'supplier': bill['party']}
    return None, {'voucher': _text(payload, 'voucher', 60), 'supplier': _text(payload, 'supplier')}


def _reprice_receipts(projects, initial):
    """Carry corrected receipt costs through the original batch split, mixes and transfers."""
    receipts, movements, consumers, downstream, parents = {}, {}, defaultdict(list), defaultdict(set), {}
    for project in projects.values():
        for row in sorted(project['movements'], key=lambda row: row['date']):
            movements[row['id']] = row
            if row['kind'] == 'receive':
                receipts[row['id']] = row
            for part in row.get('parts', ()):
                consumers[part['receipt_id']].append((row, part))
    for rid, receipt in receipts.items():
        if receipt.get('transfer_id'):
            parents[rid] = {receipt['origin_receipt_id']}
        if receipt.get('mix_id'):
            parents[rid] = {part['receipt_id'] for part in movements[receipt['mix_id']]['parts']}
        for parent in parents.get(rid, ()):
            downstream[parent].add(rid)
    affected = set(initial)
    queue = list(initial)
    for rid in queue:
        new = downstream[rid] - affected
        affected.update(new)
        queue.extend(new)
    touched = {}
    for rid in TopologicalSorter({rid: parents.get(rid, set()) & affected for rid in affected}).static_order():
        receipt = receipts[rid]
        if receipt.get('mix_id'):
            receipt['cost'] = _parts_cost(movements[receipt['mix_id']]['parts'])
        if receipt.get('transfer_id'):
            transfer = movements[receipt['transfer_id']]
            receipt['cost'] = next(p['cost'] for p in transfer['parts'] if p['receipt_id'] == receipt['origin_receipt_id'])
        left, balance = _qty(receipt['quantity']), receipt['cost']
        for row, part in consumers[rid]:
            quantity = _qty(part['quantity'])
            if quantity > left:
                label = row.get('substage') or row['kind']
                raise store.Invalid(f'{label} on {row["date"]}: {quantity-left} {row["unit"]} short in the original batch.')
            part['cost'] = None if balance is None else _round(balance * quantity / left)
            if balance is not None:
                balance -= part['cost']
            left -= quantity
            touched[row['id']] = row
    for row in touched.values():
        row['cost'] = _parts_cost(row['parts'])
        if row.get('supplier_credit') is not None:
            row['credit_difference'] = None if row['cost'] is None else row['cost'] - row['supplier_credit']


def _parts_cost(parts):
    return None if any(p['cost'] is None for p in parts) else sum(p['cost'] for p in parts)


def _work_correction(data, payload):
    original = next((row for row in data['work'] if row['id'] == payload.get('work_id')), None)
    reason = _text(payload, 'note', 300)
    kind = _text(payload, 'work_kind', 20)
    if not original or not reason or kind not in WORK_KINDS:
        raise store.Invalid('Choose a saved stage entry, its correct type and a reason.')
    date = _date(payload)
    if date < original['date']:
        raise store.Invalid('Use a correction date on or after the original entry.')
    stage = _stage(payload)
    source_stage, destination_stage = _stage_key(original), _stage_key(stage)
    if source_stage != destination_stage:
        completion = _completion(data)
        if any(completion.get(key, {}).get('kind') == 'stage_complete' for key in (source_stage, destination_stage)):
            raise store.Invalid('Reopen the completed stage before moving this cost to a different stage.')
    item = _text(payload, 'item')
    if not item:
        raise store.Invalid('Enter the corrected item or work name.')
    corrected = {key: value for key, value in original.items()
                 if key not in ('quantity', 'unit', 'specification', *RATE_FIELDS)}
    corrected.update(stage, kind=kind, item=item)
    if kind == 'direct':
        material, quantity = _material_quantity(payload)
        corrected.update(material, quantity=format(quantity.normalize(), 'f'))
    elif payload.get('quantity') not in (None, ''):
        unit = _text(payload, 'unit', 30)
        if not unit:
            raise store.Invalid('Enter the unit for this work quantity.')
        corrected.update(unit=unit, specification='', quantity=format(_number(payload, 'quantity').normalize(), 'f'))
    if corrected == original:
        raise store.Invalid('Change the item, quantity, type or stage before saving a correction.')
    details = {'original': original, 'corrected': corrected}
    token = hashlib.sha256(json.dumps([date, reason, details], sort_keys=True).encode()).hexdigest()
    return {**details, 'confirmation': token}


def _unlink_purchase(data, payload):
    """Take a register entry back out of Construction Stock, so a wrong entry can then be deleted.

    Only while nothing it brought in has been used: no issue, waste, return, transfer, count loss or
    reservation takes from its deliveries. Its booking, deliveries and stage lines are removed; the
    History row keeps every removed row."""
    eid = _text(payload, 'expense_id', 40)
    reason = _text(payload, 'note', 300)
    if not eid or not reason:
        raise store.Invalid('Choose the register entry and enter the reason.')
    orders = [row for row in data['orders'] if row.get('expense_id') == eid]
    work = [row for row in data['work'] if row.get('expense_id') == eid]
    if not orders and not work:
        raise store.Invalid('This register entry is not in Construction Stock.')
    order_ids = {row['id'] for row in orders}
    receipts = [row for row in data['movements'] if row['kind'] == 'receive'
                and (row.get('order_id') in order_ids or (row.get('expense_id') == eid and not row.get('order_id')))]
    receipt_ids = {row['id'] for row in receipts}
    for row in data['movements']:
        if row['id'] in receipt_ids:
            continue
        if (any(part['receipt_id'] in receipt_ids for part in row.get('parts', ()))
                or row.get('reserved_receipt') in receipt_ids or row.get('origin_receipt_id') in receipt_ids
                or row.get('order_id') in order_ids):
            where = ' › '.join(filter(None, (row.get('stage'), row.get('substage')))) or row['kind']
            raise store.Invalid(f'{row.get("item") or "Stock"} from this purchase is already used ({where}, '
                                f'{row.get("quantity", "")} {row.get("unit", "")} on {row["date"]}). '
                                'Correct or remove that use first.')
    after = {**data, 'orders': [r for r in data['orders'] if r['id'] not in order_ids],
             'work': [r for r in data['work'] if r.get('expense_id') != eid],
             'movements': [r for r in data['movements'] if r['id'] not in receipt_ids]}
    balances, _ = _availability(after)
    _lots(after)
    completion = _completion(data)
    if any(completion.get(_stage_key(row), {}).get('kind') == 'stage_complete' for row in work):
        raise store.Invalid('Reopen the completed stage before removing its cost.')
    stock = {_stock_key(r): _material_fields(r) for r in orders + receipts if r.get('item') and r.get('unit')}
    details = {'expense_id': eid, 'orders': orders, 'receipts': receipts, 'work': work,
               'stock_after': [{**fields, 'available': str(balances.get(key, Decimal(0)))}
                               for key, fields in sorted(stock.items())]}
    token = hashlib.sha256(json.dumps([_date(payload), reason, details], sort_keys=True).encode()).hexdigest()
    return {**details, 'confirmation': token}


def _issue_correction(data, payload):
    movements = data['movements']
    original = next((row for row in movements if row['id'] == payload.get('issue_id') and row['kind'] == 'issue'), None)
    reason = _text(payload, 'note', 300)
    if not original or not reason:
        raise store.Invalid('Choose an issue and enter the correction reason.')
    date = _date(payload)
    if date < original['date']:
        raise store.Invalid('Use a correction date on or after the original issue.')
    quantity = _number(payload, 'quantity', Decimal(0))
    old_quantity = _qty(original['quantity'])
    if quantity == old_quantity:
        raise store.Invalid('Enter a different issued quantity.')
    index = movements.index(original)
    old_parts = original.get('parts', ())
    if quantity > old_quantity:
        try:
            parts = [*old_parts, *_allocate(data, original, quantity - old_quantity, None, original['date'])]
        except store.Invalid as exc:
            receipt_ids = {part['receipt_id'] for part in old_parts}
            dependent = next((row for row in movements[index+1:]
                              if any(part['receipt_id'] in receipt_ids for part in row.get('parts', ()))), None)
            if dependent:
                raise store.Invalid(f'{exc} Later usage affected: {dependent.get("substage") or dependent["kind"]} on {dependent["date"]}.') from None
            raise
    else:
        remaining = quantity
        parts = []
        for part in old_parts:
            if remaining == 0:
                break
            old_part_qty = _qty(part['quantity'])
            kept = min(remaining, old_part_qty)
            cost = None if part['cost'] is None else _round(part['cost'] * kept / old_part_qty)
            parts.append({**part, 'quantity': str(kept), 'cost': cost})
            remaining -= kept
    corrected = {**original, 'quantity': str(quantity), 'parts': parts, 'cost': _parts_cost(parts)}
    material_key, stage_key = _stock_key(original), _stage_key(original)

    def impact(project):
        balances, reservations = _availability(project)
        report = next(row for row in _report(project) if _stage_key(row) == stage_key)
        return {
            'on_site': str(balances[material_key]),
            'reserved': str(sum(reservations[material_key].values(), Decimal(0))),
            'stage_cost': report['known_cost'], 'unpriced_lines': report['unpriced_lines'],
            'completed_on': report['completed_on'],
        }

    changes = {**data, 'movements': movements[:index] + [corrected] + movements[index+1:]}
    _lots(changes)
    details = {'original': original, 'corrected': corrected, 'before': impact(data), 'after': impact(changes)}
    token = hashlib.sha256(json.dumps([date, reason, details], sort_keys=True).encode()).hexdigest()
    return {**details, 'confirmation': token}


def _booking_correction(c, lid, data, payload):
    target = next((r for r in data['orders'] if r['id'] == payload.get('order_id')), None)
    reason = _text(payload, 'note', 300)
    if not target or not reason:
        raise store.Invalid('Choose a booking and enter the correction reason.')
    effective = _date(payload)
    if effective < target['date']:
        raise store.Invalid('A correction cannot be recorded before the original booking.')
    material, quantity = _material_quantity({**_material_fields(target), **payload})
    receipts = [r for r in data['movements'] if r.get('order_id') == target['id']]
    if receipts and _stock_key(material) != _stock_key(target):
        raise store.Invalid('A received batch keeps its original item, unit and grade. Correct its quantities here.')
    projects = {lid: data, **{other: _project(c, other) for other in _plot_ids(c) if other != lid}}
    original = {plot: {r['id']: json.dumps(r, sort_keys=True) for r in project['movements']}
                for plot, project in projects.items()}
    corrected_receipt = None
    if payload.get('receipt_id'):
        receipt = next((r for r in receipts if r['id'] == payload['receipt_id']), None)
        if not receipt or effective < receipt['date']:
            raise store.Invalid('Choose a delivery from this booking and a correction date on or after delivery.')
        corrected_qty = str(_number(payload, 'received_quantity'))
        if _qty(corrected_qty) != _qty(receipt['quantity']):
            corrected_receipt = receipt['id']
        reserved = next((r for r in data['movements'] if r.get('reserved_receipt') == receipt['id']), None)
        if target.get('stage') and not reserved and _qty(corrected_qty) != _qty(receipt['quantity']):
            index = data['movements'].index(receipt)
            following = data['movements'][index + 1:index + 2]
            # The prototype wrote each automatic reservation immediately after its receipt.
            archived = {**receipt, **_stage(target), 'kind': 'reserve', 'order_id': None, 'cost': None}
            if not following or any(following[0].get(key) != value for key, value in archived.items() if key != 'id'):
                raise store.Invalid('The older delivery reservation could not be matched safely. Check the receipt in History.')
            reserved = following[0]
            reserved['reserved_receipt'] = receipt['id']
        receipt['quantity'] = corrected_qty
        if reserved:
            reserved['quantity'] = corrected_qty
    corrected = {**target, **material, 'quantity': str(quantity)}
    delivered = sum((_qty(r['quantity']) for r in receipts), Decimal(0))
    if delivered > quantity:
        raise store.Invalid(f'The deliveries total {delivered} {target["unit"]}; the booking cannot be smaller.')
    cumulative = Decimal(0)
    for receipt in receipts:
        previous_cost = _round(target['cost'] * cumulative / quantity)
        cumulative += _qty(receipt['quantity'])
        receipt['cost'] = _round(target['cost'] * cumulative / quantity) - previous_cost
    _reprice_receipts(projects, {r['id'] for r in receipts if json.dumps(r, sort_keys=True) != original[lid][r['id']]})
    changes = []
    for plot, project in projects.items():
        _availability(project, corrected_receipt=corrected_receipt if plot == lid else None)
        _lots(project)
        for row in project['movements']:
            before = original[plot][row['id']]
            if json.dumps(row, sort_keys=True) != before:
                changes.append({'plot': plot, 'before': json.loads(before), 'after': row})
    if corrected == target and not changes:
        raise store.Invalid('Enter a corrected booking or delivery quantity first.')
    data['orders'][data['orders'].index(target)] = corrected
    audit = {'original': target, 'corrected': corrected, 'changes': changes}
    token = hashlib.sha256(json.dumps([effective, reason, audit], sort_keys=True).encode()).hexdigest()
    return {**audit, 'confirmation': token}, projects


def _stage_work(payload, event, purchase):
    kind = event['kind']
    if kind != 'direct':
        if purchase.get('unit') and _qty(purchase.get('qty') or 0) > 0:
            event.update(quantity=str(_qty(purchase['qty']).normalize()), unit=purchase['unit'], specification='')
        if payload.get('quantity') not in (None, ''):
            unit = _text(payload, 'unit', 30)
            if not unit:
                raise store.Invalid('Enter the unit for this work quantity.')
            event.update(quantity=str(_number(payload, 'quantity')), unit=unit, specification='')
        if event.get('quantity'):
            event['quantity'] = format(_qty(event['quantity']), 'f')
    return {**event, **_stage(payload), 'item': event.get('item') or _text(payload, 'item') or kind.title()}


def _stage_batch_preview(c, lid, payload, data=None):
    if data is None:
        data = _project(c, lid)
    selection = payload.get('rows')
    if not isinstance(selection, list) or not 1 <= len(selection) <= 20:
        raise store.Invalid('Select between 1 and 20 saved stage expenses.')
    rows, actions, seen = [], [], set()
    closed = _completion(data)
    for selected in selection:
        if not isinstance(selected, dict):
            raise store.Invalid('Choose a saved stage expense.')
        kind = _text(selected, 'kind', 20)
        eid = _text(selected, 'expense_id', 40)
        if kind not in BATCH_KINDS or not eid or eid in seen:
            raise store.Invalid('Choose distinct saved labour, transport or service entries.')
        seen.add(eid)
        stage = _stage(selected)
        if closed.get(_stage_key(stage), {}).get('kind') == 'stage_complete':
            raise store.Invalid('Reopen the completed stage before linking another cost.')
        expense, links = _source_purchase(c, lid, {'expense_id': eid})
        item = ' '.join(expense['description'].split())[:120] or kind.title()
        action = {**stage, 'kind': kind, 'date': expense['date'], 'expense_id': eid, 'item': item}
        actions.append((action, expense, links))
        rows.append({**action, **links, 'description': expense['description'], 'amount': expense['amount'],
                     'quantity': expense['qty'] if expense['unit'] else None, 'unit': expense['unit'],
                     'category': expense['category'], 'subcategory': expense['subcategory']})
    token = hashlib.sha256(json.dumps([lid, rows], sort_keys=True).encode()).hexdigest()
    return {'rows': rows, 'confirmation': token}, actions


def _save_operation(c, lid, operation, fingerprint, event, source):
    c.execute('INSERT INTO construction_operations VALUES (?,?,?,NULL,NULL)', (operation, lid, fingerprint))
    kind = event['kind']
    store.hist(c, 'construction.' + kind, 'construction', operation, lid, 'Construction: ' + kind, after=event, source=source)


def record(c, lid, payload, source='desktop'):
    if not isinstance(payload, dict):
        raise store.Invalid('Invalid construction entry.')
    operation = _text(payload, 'operation', 32)
    if not re.fullmatch(r'[a-f0-9]{32}', operation):
        raise store.Invalid('Missing construction operation ID.')
    fingerprint = json.dumps([lid, payload], sort_keys=True)
    previous = c.execute('SELECT fingerprint FROM construction_operations WHERE id=?', (operation,)).fetchone()
    if previous is not None:
        if previous['fingerprint'] != fingerprint:
            raise store.Invalid('This operation was already saved with different details.')
        return state(c, lid)
    data = _project(c, lid)
    kind = _text(payload, 'kind', 20)
    if kind == 'link_stage_batch':
        previewed, actions = _stage_batch_preview(c, lid, payload, data)
        if payload.get('confirmed_batch') != previewed['confirmation']:
            raise store.Invalid('Preview and confirm the current selection before saving.')
        pending_work, child_operations = [], []
        for action, expense, links in actions:
            child = hashlib.sha256(f"{operation}:{action['expense_id']}".encode()).hexdigest()[:32]
            child_fingerprint = json.dumps([lid, {**action, 'operation': child}], sort_keys=True)
            if c.execute('SELECT 1 FROM construction_operations WHERE id=?', (child,)).fetchone():
                raise store.Invalid('This operation was already saved with different details.')
            event = {**links, 'id': child, 'kind': action['kind'], 'date': _date(action), 'note': '',
                     'cost': expense['amount'], 'base_cost': expense['amount'], 'freight': 0}
            pending_work.append(_stage_work(action, event, expense))
            child_operations.append((child, child_fingerprint, event))
        _availability(data)
        _lots(data)
        _save(c, lid, {'work': pending_work})
        for child, child_fingerprint, event in child_operations:
            _save_operation(c, lid, child, child_fingerprint, event, source)
        c.execute('INSERT INTO construction_operations VALUES (?,?,?,NULL,NULL)', (operation, lid, fingerprint))
        return state(c, lid)
    date = _date(payload)
    event = {'id': operation, 'kind': kind, 'date': date, 'note': _text(payload, 'note', 300)}
    if kind in ('order', 'direct', 'labour', 'transport', 'service'):
        purchase, links = _source_purchase(c, lid, payload)
        saved_discount = None
        if purchase:
            cost = purchase['amount']
            if purchase.get('discount'):
                saved_discount = purchase['discount']['gross'] - cost
        elif kind == 'order':
            cost = _round(_number(payload, 'cost', Decimal(0)))
        else:
            raise store.Invalid('Link the original expense so the payment is not entered twice.')
        event.update(links, cost=cost)
        freight = _round(_number(payload, 'freight', Decimal(0))) if payload.get('freight') not in (None, '') else 0
        if freight > cost or freight and kind not in ('order', 'direct'):
            raise store.Invalid('Included freight must be part of the material purchase total.')
        event['base_cost'] = cost - freight
        event['freight'] = freight
        if kind == 'order' and payload.get('lines') is not None:
            _multi_item_order(data, event, payload, saved_discount)
        elif kind in ('order', 'direct'):
            material, quantity = _material_quantity(payload)
            event.update(material, quantity=str(quantity))
            if kind == 'order':
                if payload.get('stage') or payload.get('substage'):
                    event.update(_stage(payload))
                _receive_order(data, event, payload)
        if kind != 'order':
            data['work'].append(_stage_work(payload, event, purchase))
    elif kind == 'receive':
        order = next((r for r in data['orders'] if r['id'] == payload.get('order_id')), None)
        if not order:
            raise store.Invalid('Booking not found.')
        _receive(data, event, order, _number(payload, 'quantity'))
    elif kind == 'correct_order':
        correction, projects = _booking_correction(c, lid, data, payload)
        if payload.get('confirmed_correction') != correction.pop('confirmation'):
            raise store.Invalid('Preview and confirm the current booking correction before saving.')
        correction['corrected']['correction_id'] = operation
        event.update(correction)
        for plot in {change['plot'] for change in correction['changes']} - {lid}:
            _save(c, plot, projects[plot])
            store.hist(c, 'construction.correct_order', 'construction', operation, plot,
                       'Carrying cost corrected at source', after=event, source=source)
    elif kind == 'correct_work':
        correction = _work_correction(data, payload)
        if payload.get('confirmed_correction') != correction.pop('confirmation'):
            raise store.Invalid('Preview and confirm the current stage entry correction before saving.')
        original, corrected = correction['original'], correction['corrected']
        corrected['correction_id'] = operation
        data['work'][data['work'].index(original)] = corrected
        event.update(correction)
    elif kind == 'unlink_purchase':
        removal = _unlink_purchase(data, payload)
        if payload.get('confirmed_removal') != removal.pop('confirmation'):
            raise store.Invalid('Preview and confirm the removal before saving.')
        ids = {'orders': [r['id'] for r in removal['orders']], 'movements': [r['id'] for r in removal['receipts']],
               'work': [r['id'] for r in removal['work']]}
        for name in ('movements', 'work', 'orders'):     # deliveries first: they point at their booking
            if ids[name]:
                c.execute(f'DELETE FROM construction_{name} WHERE ledger_id=? AND id IN (SELECT value FROM json_each(?))',
                          (lid, json.dumps(ids[name])))
        # The save's replay record must not keep the entry alive (foreign key); a retry is refused above.
        c.execute('UPDATE construction_operations SET expense_id=NULL WHERE expense_id=?', (removal['expense_id'],))
        data = _project(c, lid)
        event.update(removal)
    elif kind == 'link_order_purchase':
        order = next((r for r in data['orders'] if r['id'] == payload.get('order_id')), None)
        purchase, links = _source_purchase(c, lid, payload)
        if not order or order.get('expense_id') or order.get('bill_id') or not purchase:
            raise store.Invalid('Choose an unlinked booking and its saved full bill or paid purchase.')
        group = order.get('purchase_id') or order['id']
        bookings = [r for r in data['orders'] if (r.get('purchase_id') or r['id']) == group]
        cost = sum(r['cost'] for r in bookings)
        if purchase['amount'] != cost:
            raise store.Invalid(f'The saved purchase must match the full booking cost (Rs {cost:,}). Do not link an advance or a part payment.')
        for booking in bookings:
            booking.update(links)
        event.update(links, order_id=order['id'])
    elif kind == 'return_credit':
        returned = next((r for r in data['movements'] if r['id'] == payload.get('return_id') and r['kind'] == 'return'), None)
        if not returned or not event['note'] or date < returned['date']:
            raise store.Invalid('Choose a return and enter the supplier credit reference or review reason.')
        credit = _round(_number(payload, 'supplier_credit', Decimal(0)))
        event.update(return_id=returned['id'], previous_credit=returned['supplier_credit'], supplier_credit=credit)
        returned['supplier_credit'] = credit
        returned['credit_difference'] = returned['cost'] - credit if returned['cost'] is not None else None
    elif kind == 'opening':
        cost = payload.get('cost')
        if not event['note']:
            raise store.Invalid('Enter the physical count or verified record used for this opening stock.')
        material, quantity = _material_quantity(payload)
        data['movements'].append({**event, **material, 'kind': 'receive', 'opening': True,
                                  'quantity': str(quantity),
                                  'cost': None if cost in (None, '') else _round(_number(payload, 'cost', Decimal(0)))})
    elif kind in ('issue', 'return', 'waste', 'transfer'):
        row = _issue(data, payload, event)
        if payload.get('confirmed_parts') != row['parts']:
            raise store.Invalid('Preview and confirm the current batch split before saving.')
        expected = payload.get('confirmed_stock')
        actual = _confirmed_allocation(data, row)
        if expected is not None and expected != actual:
            raise store.Invalid('Stock or reservations changed. Preview the remaining stock again before saving.')
        if kind == 'transfer':
            destination, incoming = _destination(c, lid, payload)
            row['destination'] = destination
            event.update(destination=destination, quantity=row['quantity'], cost=row['cost'])
            for part in row['parts']:
                incoming['movements'].append({
                     **_material_fields(row), 'date': row['date'], 'note': row['note'],
                    'id': uuid.uuid4().hex, 'kind': 'receive', 'quantity': part['quantity'], 'cost': part['cost'],
                    'transfer_id': operation, 'origin_plot': lid, 'origin_receipt_id': part['receipt_id'],
                })
            _availability(incoming)
            _lots(incoming)
            _save(c, destination, incoming)
            store.hist(c, 'construction.transfer-in', 'construction', operation, destination,
                       'Construction: transfer received', after=event, source=source)
    elif kind in ('reserve', 'release'):
        material, quantity = _material_quantity(payload)
        data['movements'].append({**event, **material, **_stage(payload), 'quantity': str(quantity)})
    elif kind == 'mix':
        material = _material(payload)
        if material['item'] not in ('Rait', 'Crush', 'Gera'):
            raise store.Invalid('Only physically mixed bulk piles (rait, crush or gera) can be averaged.')
        if payload.get('physically_mixed') is not True:
            raise store.Invalid('Confirm that these receipts were combined into one physical pile.')
        lots = [r for r in _lots(data).values() if _stock_key(r) == _stock_key(material) and r['left'] > 0]
        if len(lots) < 2 or any(r['date'] > date for r in lots):
            raise store.Invalid('Choose a date when at least two on-site receipts were available to mix.')
        if any(r['cost'] is None for r in lots):
            raise store.Invalid('Confirm the cost of every receipt before averaging.')
        quantity = sum((r['left'] for r in lots), Decimal(0))
        parts = _allocate(data, material, quantity, None, date)
        total = sum(p['cost'] for p in parts)
        event.update(material, quantity=str(quantity), parts=parts, cost=total)
        data['movements'].append(event)
        data['movements'].append({**material, 'id': uuid.uuid4().hex, 'kind': 'receive', 'date': date,
                                  'quantity': str(quantity), 'cost': total, 'mixed': True, 'mix_id': operation})
    elif kind == 'correct_issue':
        correction = _issue_correction(data, payload)
        if payload.get('confirmed_correction') != correction.pop('confirmation'):
            raise store.Invalid('Review the current issue correction before confirming.')
        original = correction['original']
        corrected = {**correction['corrected'], 'correction_id': operation}
        data['movements'][data['movements'].index(original)] = corrected
        event.update(original=original, corrected=corrected)
    elif kind == 'count':
        material, actual = _material_quantity(payload, Decimal(0))
        dated = {**data, 'movements': [r for r in data['movements'] if r['date'] <= date]}
        balances, _ = _availability(dated)
        available = balances.get(_stock_key(material), Decimal(0))
        data['movements'].append({**event, **material, 'quantity': str(actual),
                                  'expected': str(available), 'difference': str(actual - available)})
    elif kind == 'adjust_count':
        count = next((r for r in data['movements'] if r['kind'] == 'count' and r['id'] == payload.get('count_id')), None)
        if not count or not event['note'] or payload.get('confirmed') is not True:
            raise store.Invalid('Choose the count, confirm the difference and enter the reason.')
        index = data['movements'].index(count)
        if (date != count['date']
                or any(_stock_key(r) == _stock_key(count) and r['kind'] != 'count' for r in data['movements'][index+1:])):
            raise store.Invalid('Stock moved since this count or the date changed. Record a fresh count before adjusting.')
        balances, _ = _availability(data)
        difference = _qty(count['quantity']) - balances.get(_stock_key(count), Decimal(0))
        if not difference or difference != _qty(count['difference']):
            raise store.Invalid('There is no confirmed difference to adjust. Record a fresh count if stock changed.')
        material = _material_fields(count)
        adjustment = {**event, **material, 'count_id': count['id'], 'quantity': str(abs(difference))}
        if difference > 0:
            adjustment.update(kind='receive', cost=None)
        else:
            parts = _allocate(data, material, -difference, None, date)
            adjustment.update(kind='count_loss', parts=parts,
                              cost=None if any(p['cost'] is None for p in parts) else sum(p['cost'] for p in parts))
        data['movements'].append(adjustment)
        event['adjustment'] = adjustment
    elif kind == 'stage':
        stage = _stage(payload)
        if not any(all(row[key] == value for key, value in stage.items()) for row in data['stages']):
            data['stages'].append({**stage, 'id': operation})
    elif kind == 'stage_focus':
        event.update(_stage(payload))
        latest = next((row for row in reversed(data['stages']) if row.get('kind') == 'stage_focus'), None)
        if latest and date < latest['date']:
            raise store.Invalid('The current stage cannot be set before the last confirmed stage change.')
        if _completion(data).get(_stage_key(event), {}).get('kind') == 'stage_complete':
            raise store.Invalid('Choose an active stage or reopen the completed stage first.')
        data['stages'].append(event)
    elif kind == 'catalogue_item':
        name = _text(payload, 'item')
        category = _text(payload, 'category')
        if not name or category not in ('Material', 'Labour'):
            raise store.Invalid('Enter an item name and choose Material or Labour.')
        if any(r['item'].casefold() == name.casefold() and r['category'] == category for r in data['items']):
            raise store.Invalid('This item is already in this Plot list.')
        data['items'].append({**event, 'item': name, 'category': category})
    elif kind == 'measurement':
        data['measurements'].append(_measurement(payload, event))
    elif kind in ('stage_complete', 'stage_reopen'):
        event.update(_stage(payload))
        key = _stage_key(event)
        prior = _completion(data).get(key, {})
        closed = prior.get('kind') == 'stage_complete'
        if closed == (kind == 'stage_complete') or date < prior.get('date', date):
            raise store.Invalid('Review this stage’s current status and action date.')
        if kind == 'stage_reopen' and not event['note']:
            raise store.Invalid('Enter why this stage is being reopened.')
        if kind == 'stage_complete':
            if payload.get('confirmed') is not True:
                raise store.Invalid('Confirm the verified measurement and completion date.')
            if payload.get('quantity') not in ('', None):
                data['measurements'].append(_measurement(payload, {**event, 'kind': 'measurement'}))
            if not any(_stage_key(row) == key and row['date'] <= date for row in data['measurements']):
                raise store.Invalid('Record a verified measurement before completing the stage.')
            stage_rows = data['work'] + data['measurements'] + [m for m in data['movements'] if m['kind'] == 'issue']
            if any(_stage_key(row) == key and row['date'] > date for row in stage_rows):
                raise store.Invalid('Use a completion date on or after all saved work and measurements for this stage.')
            _, reservations = _availability(data)
            if any(book.get(key, 0) for book in reservations.values()):
                raise store.Invalid('Record what was actually used and release leftover reservations before completing this stage.')
        data['stages'].append(event)
    elif kind == 'quote_draft':
        if payload.get('confirmed') is not True:
            raise store.Invalid('Confirm the new quantities and today’s rates before saving a quote.')
        title = _text(payload, 'title')
        measured_item, measured_unit = _text(payload, 'measured_item'), _text(payload, 'measured_unit', 30)
        if not title or not measured_item or not measured_unit:
            raise store.Invalid('Enter a job name and the confirmed measurement for the new work.')
        measured_quantity = _number(payload, 'measured_quantity')
        draft = quote(c, lid, payload)
        event.update(title=title, new_measurement={'item': measured_item, 'unit': measured_unit,
                                                   'quantity': str(measured_quantity)}, **draft)
        data['quotes'].append(event)
    else:
        raise store.Invalid('Choose a construction action.')
    if kind in ('issue', 'direct', 'transport', 'service', 'labour', 'measurement', 'reserve'):
        closed = _completion(data).get(_stage_key(payload), {})
        if closed.get('kind') == 'stage_complete':
            raise store.Invalid('This stage is complete. Reopen it with a reason before adding work or measurements.')
    _availability(data)
    _lots(data)
    _save(c, lid, data)
    _save_operation(c, lid, operation, fingerprint, event, source)
    return state(c, lid)
