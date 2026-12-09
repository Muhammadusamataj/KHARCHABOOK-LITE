"""Undo the last Books Assistant save (owner request 2026-12-09: "abhi wala save wapas karo").

How it stays safe:
  * Before every Assistant save, this Plot's construction rows and contractor agreements are copied (same transaction)
    together with the history position. Only the LAST save of each Plot can be undone.
  * Undo is allowed only while the books are exactly as that save left them (books_mark). After any other change
    the owner is told to use History instead; nothing is guessed.
  * Register entries the save added go to Recently Deleted (they can be brought back). Entries it changed or
    deleted are put back with the app's own history restore. Everything happens in one transaction: all or nothing.
  * The owner sees the list first and confirms; the confirm token is bound to that exact save.
"""
import hashlib
import json

import construction_stock as cs
import project_file
import store
from saathi_words import t

META = 'saathi_undo:'
PARTS = ('movement_id', 'ordinal', 'receipt_id', 'quantity', 'cost')
KEEP = {('category', 'create'),           # a category the save created stays; it is harmless and may be used since
        ('attachment', 'create')}         # the bill photo stays with its entry (in Recently Deleted after undo)


def _tables():
    return ['construction_' + name for name in cs.TABLES]


def snapshot(c, lid):
    """This Plot's construction rows, their parts and its contractor agreements, exactly as stored."""
    rows = {}
    for table in _tables():
        cur = c.execute(f'SELECT * FROM {table} WHERE ledger_id=? ORDER BY id', (lid,))
        cols = [d[0] for d in cur.description]
        rows[table] = {'cols': cols, 'rows': [list(r) for r in cur]}
    parts = [list(r) for r in c.execute(
        f"SELECT {','.join(PARTS)} FROM construction_parts WHERE movement_id IN "
        "(SELECT id FROM construction_movements WHERE ledger_id=?) ORDER BY movement_id,ordinal", (lid,))]
    return {'tables': rows, 'parts': parts,
            'commitments': store.get_meta(c, project_file.COMMITMENT_PREFIX + lid, None)}


def history_mark(c):
    return c.execute('SELECT COALESCE(MAX(id),0) FROM history').fetchone()[0]


def remember(c, lid, before, first_history, mark, titles):
    """Called inside the save transaction, after the save: keep what is needed to undo it."""
    store.set_meta(c, META + lid, {'snapshot': before, 'from': first_history, 'to': history_mark(c), 'mark': mark,
                                   'titles': titles[:20], 'at': store.now()})


def extend(c, lid, before, after):
    """The bill photo attached right after the save belongs to that save: still undoable as one."""
    info = store.get_meta(c, META + lid, None)
    if info and info.get('mark') == before:
        info.update(mark=after, to=history_mark(c))
        store.set_meta(c, META + lid, info)


def pending(c, lid, mark):
    """The last save that can still be undone, or None (nothing saved, or the books changed since)."""
    info = store.get_meta(c, META + lid, None)
    if not info or info.get('mark') != mark:
        return None
    return info


def token(lid, info):
    return hashlib.sha256(json.dumps([lid, info['mark'], info['from'], info['to']]).encode()).hexdigest()[:32]


def undo(c, lid, mark, confirm, source='desktop'):
    """Put the books back as they were before the last Assistant save. Call inside BEGIN IMMEDIATE."""
    info = store.get_meta(c, META + lid, None)
    if not info:
        raise store.Invalid(t('Wapas karne ke liye koi Assistant save nahi.', 'There is no Assistant save to undo.'))
    if info.get('mark') != mark:
        raise store.Invalid(t('Assistant ke save ke baad books mein aur tabdeeli hui hai, is liye ye seedha wapas nahi ho '
                              'sakta. History mein ek ek tabdeeli dekh kar wapas karein.',
                              'The books changed after the Assistant save, so it cannot be undone in one step. '
                              'Use History to undo changes one by one.'))
    if confirm != token(lid, info):
        raise store.Invalid(t('Pehle dekh lein kya wapas hoga, phir pakka karein.', 'Check what will be undone first, then confirm.'))
    changes = [dict(h) for h in c.execute(
        "SELECT * FROM history WHERE id>? AND id<=? ORDER BY id DESC", (info['from'], info['to']))]
    for h in changes:
        key = (h['entity'], h['action'])
        if h['entity'] in ('construction', 'saathi', 'plot_commitment') or key in KEEP:
            continue
        if key not in {('expense', 'create'), ('expense', 'update'), ('expense', 'delete')}:
            raise store.Invalid(t('Is save mein aisi tabdeeli hai jo khud wapas nahi hoti. History se wapas karein.',
                                  'This save has a change that cannot be undone automatically. Use History.'))
    snap = info['snapshot']
    # 1. construction rows and agreements exactly as before (links are checked at commit, so order is free)
    c.execute('DELETE FROM construction_parts WHERE movement_id IN (SELECT id FROM construction_movements WHERE ledger_id=?)',
              (lid,))
    for table in reversed(_tables()):
        c.execute(f'DELETE FROM {table} WHERE ledger_id=?', (lid,))
    for table in _tables():
        got = snap['tables'][table]
        if got['rows']:
            c.executemany(f"INSERT INTO {table} ({','.join(got['cols'])}) VALUES ({','.join('?' * len(got['cols']))})",
                          got['rows'])
    c.executemany(f"INSERT INTO construction_parts ({','.join(PARTS)}) VALUES (?,?,?,?,?)", snap['parts'])
    key = project_file.COMMITMENT_PREFIX + lid
    if snap['commitments'] is None:
        c.execute('DELETE FROM app_meta WHERE key=?', (key,))
    else:
        store.set_meta(c, key, snap['commitments'])
    # 2. register entries, newest change first
    removed = restored = 0
    for h in changes:
        if h['entity'] != 'expense':
            continue
        if h['action'] == 'create':
            if store.get_expense(c, h['entity_id']):
                store.delete_expense(c, h['entity_id'], source)
                removed += 1
        else:
            store.restore_history(c, h['id'], source)
            restored += 1
    store.hist(c, 'saathi.undo', 'saathi', info['mark'][:32], lid, 'Books Assistant: last save undone',
               before={'rows': info['titles']}, source=source)
    c.execute('DELETE FROM app_meta WHERE key=?', (META + lid,))
    return {'titles': info['titles'], 'removed': removed, 'restored': restored}
