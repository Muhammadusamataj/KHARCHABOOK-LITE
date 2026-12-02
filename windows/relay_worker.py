"""Consume sealed relay operations using the same ledger commit path as direct sync."""
import hashlib
import json
import re
import sqlite3
from urllib.error import HTTPError
from contextlib import closing, nullcontext

import sync


class ResultOutbox:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS relay_results(id TEXT PRIMARY KEY, body BLOB NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS relay_acks(id TEXT PRIMARY KEY, sender TEXT NOT NULL, operation TEXT NOT NULL, lease TEXT NOT NULL)')

    def get_or_create(self, operation, factory):
        with closing(sqlite3.connect(self.path, timeout=20)) as db, db:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT body FROM relay_results WHERE id=?', (operation,)).fetchone()
            if row is not None:
                return row[0]
            count, used = db.execute('SELECT count(*),coalesce(sum(length(body)),0) FROM relay_results').fetchone()
            if count >= 4096 or used >= 64*1024*1024:
                raise RuntimeError('Relay result capacity reached. Unacknowledged results were retained.')
            body = factory()
            db.execute('INSERT INTO relay_results VALUES(?,?)', (operation, body))
            return body

    def remember_ack(self, result_id, sender, operation, lease):
        with closing(sqlite3.connect(self.path, timeout=20)) as db, db:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('INSERT OR REPLACE INTO relay_acks VALUES(?,?,?,?)',
                       (result_id, sender, operation, lease))

    def pending_acks(self):
        with closing(sqlite3.connect(self.path, timeout=20)) as db:
            return db.execute('SELECT id,sender,operation,lease FROM relay_acks ORDER BY rowid LIMIT 16').fetchall()

    def forget_ack(self, operation):
        with closing(sqlite3.connect(self.path, timeout=20)) as db, db:
            db.execute('DELETE FROM relay_acks WHERE id=?', (operation,))

    def forget_acknowledged(self, operation):
        with closing(sqlite3.connect(self.path, timeout=20)) as db, db:
            db.execute('DELETE FROM relay_results WHERE id=?', (operation,))
            db.execute('DELETE FROM relay_acks WHERE id=?', (operation,))


def consume_operation(engine, sender, operation, ciphertext):
    """Return a sealed Windows result only after the ledger operation has committed."""
    if not re.fullmatch(r'[0-9a-f]{32}', operation):
        raise sync.SyncError('bad_request')
    with engine.lock:
        device = engine.device(sender)
        if not device or device.get('revoked_at') or not device.get('key'):
            raise sync.SyncError('revoked', 403)
        key = sync.b64d(engine.unprotect(device['key']))
        context = (sender + '|' + operation).encode('ascii')
        message = sync.unseal(key, json.loads(ciphertext), b'kbrelay1|operation|' + context)
        if not isinstance(message, dict) or message.get('op_id') != operation:
            raise sync.SyncError('bad_request')
        if message.get('kind')=='receipt_chunk':
            blob=message.get('blob')
            if not isinstance(blob,dict):raise sync.SyncError('bad_request')
            with engine.connect() as db:
                sync.ensure(db)   # a restored or never-synced database has no sync tables yet
                owner=db.execute("SELECT 1 FROM sync_ops WHERE device_id=? AND entity_id=? AND kind='create' AND json_extract(result,'$.status')='ok' AND coalesce(json_extract(result,'$.already'),0)=0",
                                 (sender,blob.get('expense_id'))).fetchone()
            if owner:
                result=engine._blob(device,blob,spool=engine.work.parent/'Relay Receipt Staging')
            else:
                result={'status':'conflict','error':'The receipt entry does not belong to this phone.'}
            result={**result,'op_id':operation,'receipt':blob.get('att_id'),'index':blob.get('index')}
        elif message.get('kind') in ('files_list','file_chunk'):
            try:
                body=message.get('body') or {}
                data=engine._files_list(body) if message['kind']=='files_list' else engine._file_chunk(body,384*1024)
                result={'op_id':operation,'status':'ok','data':data}
            except sync.SyncError as exc:
                result={'op_id':operation,'status':'failed','error':exc.code}
        else:
            result = engine._apply(device, message)
        return json.dumps(sync.seal(key, result, b'kbrelay1|result|' + context),
                          separators=(',', ':')).encode('ascii')


def deliver_one(engine, transport, windows_id, result_outbox, mutation_lock=None):
    """Store the exact sealed result durably before publishing and acknowledging delivery.

    The outbox adapter must provide get_or_create(operation, factory). Its key includes
    both the authenticated sender and operation ID, and it must survive restarts.
    """
    for result_id, sender, operation, lease in result_outbox.pending_acks():
        try:
            transport.ack(sender, operation, lease)
        except HTTPError as error:
            if error.code != 400:
                raise
            # The lease expired. Drop it (it would be retried for ever and block newer ones);
            # if the relay delivers the operation again, the stored result is acknowledged with the new lease.
            result_outbox.forget_ack(result_id)
            continue
        result_outbox.forget_acknowledged(result_id)
    envelope = transport.claim()
    if envelope is None:
        return False
    sender, operation = envelope['sender'], envelope['operation']
    ciphertext = sync.b64d(envelope['ciphertext'])
    digest = hashlib.sha256(ciphertext).hexdigest()
    if digest != envelope['digest']:
        raise sync.SyncError('bad_request')
    result_id = hashlib.sha256(('result|' + windows_id + '|' + sender + '|' + operation).encode()).hexdigest()[:32]
    with mutation_lock or nullcontext():
        device=engine.device(sender)
        active=bool(device and not device.get('revoked_at') and device.get('key'))
        if active:
            result = result_outbox.get_or_create(result_id, lambda: consume_operation(engine, sender, operation, ciphertext))
    if active:
        transport.enqueue(sender, result_id, result)
        result_outbox.remember_ack(result_id, sender, operation, envelope['lease'])
    transport.ack(sender, operation, envelope['lease'])
    if active:
        result_outbox.forget_acknowledged(result_id)
    return True
