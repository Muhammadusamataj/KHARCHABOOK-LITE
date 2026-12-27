import { b64, unb64, seal, unseal, sha256Hex } from './crypto.js';

const encode = new TextEncoder();
const decode = new TextDecoder();

export class RelayClient {
  constructor(store, transport, device, windows, key) {
    Object.assign(this, { store, transport, device, windows, key });
  }

  async enqueue(op) {
    if (!/^[0-9a-f]{32}$/.test(op.op_id)) throw new Error('Invalid operation ID.');
    const id = op.op_id;
    const [known] = await this.store.db.query('SELECT id FROM relay_outbox WHERE id=?',[id]);
    if (!known) {
      const [{count, bytes}] = await this.store.db.query("SELECT count(*) AS count, coalesce(sum(length(wire)+coalesce(length(result),0)),0) AS bytes FROM relay_outbox",[]);
      if (count >= 100000 || bytes >= 64*1024*1024) throw new Error('Relay storage is full. Existing requests were retained.');
    }
    const wire = await seal(this.key, op, 'kbrelay1|operation|' + this.device + '|' + id);
    await this.store.db.run(
      "INSERT OR IGNORE INTO relay_outbox(id,wire,status) VALUES(?,?,'pending')",
      [id, JSON.stringify(wire)]);
    const [saved] = await this.store.db.query('SELECT wire,status FROM relay_outbox WHERE id=?', [id]);
    if (saved.status === 'committed' || saved.status === 'review') return saved.status;
    const bytes = encode.encode(saved.wire);
    const reply = await this.transport('/enqueue', { recipient: this.windows, operation: id,
      ciphertext: b64(bytes), digest: await sha256Hex(bytes) });
    if (!['queued','delivered'].includes(reply.delivery)) throw new Error('Relay did not accept the operation.');
    await this.store.db.run("UPDATE relay_outbox SET status='delivered' WHERE id=? AND status='pending'", [id]);
    return 'delivered';
  }

  async claimResult(apply = async () => {}) {
    const [saved] = await this.store.db.query("SELECT id,result FROM relay_outbox WHERE wire<>'' AND status IN ('committed','review') AND result IS NOT NULL LIMIT 1", []);
    if (saved) {
      const pending = JSON.parse(saved.result);
      if (pending.ack) {
        await apply(pending.value);
        try {
          await this.finishAck(saved.id, pending.ack, pending.value);
          return true;
        } catch (err) {
          // If the lease expired before the first ack, clear the stale ack so the row never loops forever.
          if (err.status !== 400) throw err;
          await this.store.db.run("UPDATE relay_outbox SET wire='',result=? WHERE id=?",
            [pending.value && pending.value.data ? JSON.stringify(pending.value) : null, saved.id]);
        }
      }
    }
    const {envelope} = await this.transport('/claim', {});
    if (!envelope) return false;
    const rows = await this.store.db.query('SELECT id FROM relay_outbox', []);
    for (const {id} of rows) {
      const expected = (await sha256Hex(encode.encode('result|' + this.windows + '|' + this.device + '|' + id))).slice(0,32);
      if (expected === envelope.operation) {
        await this.accept(envelope,id,apply);
        return true;
      }
    }
    // Unrecognized result envelope: acknowledge/discard it so it cannot stall the relay queue forever.
    try {
      await this.transport('/ack', { sender: envelope.sender, operation: envelope.operation, lease: envelope.lease });
    } catch {}
    return true;
  }

  async accept(envelope, operationId, apply = async () => {}) {
    if (envelope.sender !== this.windows) throw new Error('Unexpected relay sender.');
    const expected = (await sha256Hex(encode.encode('result|' + this.windows + '|' + this.device + '|' + operationId))).slice(0,32);
    if (expected !== envelope.operation) throw new Error('Unexpected relay result ID.');
    const bytes = unb64(envelope.ciphertext);
    if (await sha256Hex(bytes) !== envelope.digest) throw new Error('Relay result fingerprint differs.');
    const result = await unseal(this.key, JSON.parse(decode.decode(bytes)), 'kbrelay1|result|' + this.device + '|' + operationId);
    if (result.op_id !== operationId || !['ok','partial','conflict','failed'].includes(result.status)) throw new Error('Unexpected Windows result.');
    const status = ['ok','partial'].includes(result.status) ? 'committed' : 'review';
    const [pending] = await this.store.db.query('SELECT id FROM relay_outbox WHERE id=?',[operationId]);
    if (!pending) throw new Error('Unknown local operation.');
    const ack = { sender: envelope.sender, operation: envelope.operation, lease: envelope.lease };
    await this.store.db.run('UPDATE relay_outbox SET status=?,result=? WHERE id=?',
      [status, JSON.stringify({ack,value:result}), operationId]);
    await apply(result);
    await this.finishAck(operationId, ack, result);
    return result;
  }

  async finishAck(operationId, ack, result) {
    const reply = await this.transport('/ack', ack);
    if (reply.delivery !== 'delivered') throw new Error('Relay acknowledgement was not confirmed.');
    // Keep a compact acknowledgement row for replay matching. File requests keep
    // their response until the requesting viewer has consumed it.
    await this.store.db.run("UPDATE relay_outbox SET wire='',result=? WHERE id=?",
      [result.data ? JSON.stringify(result) : null, operationId]);
    return result;
  }
}
