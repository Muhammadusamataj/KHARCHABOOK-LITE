import assert from 'node:assert/strict';
import { SyncEngine } from '../src/core/sync.js';
import { sha256Hex } from '../src/core/crypto.js';
const bytes=new Uint8Array(800000).fill(7);
const file={id:'a'.repeat(32),expense_id:'b'.repeat(32),path:'fixture',name:'receipt.jpg',size:bytes.length,sha256:await sha256Hex(bytes)};
const entries=new Map(), sent=[];
const db={
 async query(sql,args=[]){
  if(sql.startsWith('SELECT l.*')||sql.startsWith('SELECT e.*')||sql.startsWith('SELECT l.id'))return [];
  if(sql.startsWith('SELECT f.*'))return [file];
  if(sql.startsWith('SELECT status FROM relay_outbox'))return entries.has(args[0])?[{status:entries.get(args[0])}]:[];
  if(sql.startsWith('SELECT count(*)'))return [{n:0}];
  throw new Error('Unexpected query '+sql);
 },
 async run(){},
};
const engine=new SyncEngine({store:{db},files:{async read(){return bytes;}}});
engine.relayResults=async()=>{};
engine.relayClient=async()=>({async enqueue(op){sent.push(op);entries.set(op.op_id,'delivered');}});
await engine.relayFallback();
assert.equal(sent.length,1);
assert.equal(sent[0].blob.index,0);
await engine.relayFallback();
assert.equal(sent.length,1);
entries.set(sent[0].op_id,'committed');
await engine.relayFallback();
assert.equal(sent.length,2);
assert.equal(sent[1].blob.index,1);
console.log('PASS Android queues receipt chunks in confirmed order');
