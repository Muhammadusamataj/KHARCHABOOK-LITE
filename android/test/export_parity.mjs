// Android 1.0.18 review fixes (PR #129): offline export content, multi-page PDF, receipt ZIP names,
// discovery past another KharchaBook computer, pairing state (manual_base) and re-pairing with a different computer.
// Synthetic data only: an in-memory database and stubbed network calls.
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { unzipSync, strFromU8 } from 'fflate';
import { offlinePdf, offlineXlsx, exportTotals, exportStatus, receiptZipNames, offlineExportName, exportStamp } from '../src/core/export.js';
import { reportPdf, wrapText, textWidth } from '../src/core/report_pdf.js';
import { SyncEngine, SyncStop, SyncUnavailable } from '../src/core/sync.js';
import { Store } from '../src/core/store.js';
import { seal, unseal } from '../src/core/crypto.js';

const pass = m => console.log('PASS ' + m);
const confirmed = (i, extra = {}) => ({ id: 'r' + i, date: '2026-11-' + String(1 + (i % 28)).padStart(2, '0'), voucher: String(100 + i), description: `Synthetic item ${i} cement bags`, category: 'Material', amount: 1000 + i, direction: 'expense', status: 'synced', confirmed: true, ...extra });

// ---- PDF: 150 rows, several pages, every row and the footer present, valid structure
{
  const rows = Array.from({ length: 150 }, (_, i) => confirmed(i + 1));
  rows.push({ id: 'c1', date: '2026-11-30', voucher: '', description: 'Synthetic conflict row', amount: 5000, direction: 'expense', status: 'conflict', confirmed: false });
  const bytes = offlinePdf(rows, 'Test Register', { generated: '2026-12-03', filter: 'search "cement"' });
  const pdf = Buffer.from(bytes).toString('latin1');
  assert.ok(pdf.startsWith('%PDF-1.4\n') && pdf.endsWith('%%EOF'));
  // xref: every offset points at its own object, startxref points at the table
  const startxref = Number(/startxref\n(\d+)\n%%EOF$/.exec(pdf)[1]);
  assert.equal(pdf.slice(startxref, startxref + 5), 'xref\n');
  const [, first, size] = /^xref\n(\d+) (\d+)\n/.exec(pdf.slice(startxref)).map(Number);
  assert.equal(first, 0);
  const entries = pdf.slice(startxref).split('\n').slice(2, 2 + size);
  assert.equal(entries[0], '0000000000 65535 f ');
  for (let n = 1; n < size; n++) {
    const off = Number(entries[n].slice(0, 10));
    assert.equal(pdf.slice(off, off + `${n} 0 obj`.length), `${n} 0 obj`, `xref offset of object ${n}`);
  }
  assert.match(pdf, new RegExp(`/Size ${size} /Root 1 0 R`));
  const pageObjs = [...pdf.matchAll(/(\d+) 0 obj\n<< \/Type \/Page \/Parent 2 0 R [^\n]* \/Contents (\d+) 0 R >>/g)];
  const kids = /\/Kids \[([^\]]*)\] \/Count (\d+)/.exec(pdf);
  assert.ok(pageObjs.length >= 3, 'more than two pages for 150 rows');
  assert.equal(Number(kids[2]), pageObjs.length, '/Count matches the Page objects');
  assert.deepEqual(kids[1].split(' 0 R').map(s => s.trim()).filter(Boolean).map(Number), pageObjs.map(m => Number(m[1])));
  // each Contents stream: /Length is exact, nothing drawn outside the page
  const streams = pageObjs.map(m => {
    const at = pdf.indexOf(`\n${m[2]} 0 obj\n`) + 1, obj = pdf.slice(at, pdf.indexOf('endobj', at));
    const len = Number(/\/Length (\d+)/.exec(obj)[1]), body = obj.slice(obj.indexOf('stream\n') + 7);
    assert.equal(body.indexOf('\nendstream'), len, `stream ${m[2]} /Length`);
    const text = body.slice(0, len);
    for (const [, x, y] of text.matchAll(/ ([\d.]+) ([\d.]+) Td /g)) assert.ok(Number(x) >= 36 && Number(x) < 559 && Number(y) > 15 && Number(y) < 842, `text at ${x},${y} inside the page`);
    return text;
  });
  const all = streams.join('\n');
  for (let i = 1; i <= 150; i++) assert.ok(all.includes(`Synthetic item ${i} cement bags`), `row ${i} in the PDF`);
  const last = streams.at(-1);
  const net = rows.slice(0, 150).reduce((a, r) => a + r.amount, 0), rs = n => `(Rs ${n.toLocaleString('en-US')}) Tj`;
  assert.ok(last.includes('(Entries) Tj') && last.includes('(151) Tj'), 'totals under the table on the last page');
  assert.ok(last.includes('(Net) Tj') && last.includes(rs(net)), 'Net leaves the conflict row out');
  assert.ok(last.includes(String.raw`(Need review, not in Net \(1 conflict / not on computer\)) Tj`) && last.includes(rs(5000)), 'conflict row shown on its own labelled line');
  assert.ok(streams[0].includes(`(NET) Tj`) && streams[0].includes(rs(net)), 'Net in the summary box on page 1');
  assert.ok(streams[0].includes('Filtered list: search "cement"'), 'active filter in the header');
  assert.ok(streams[0].includes('Urdu text shows as ?'), 'Urdu note in the header');
  assert.ok(streams.slice(1).every(s => s.includes('(DESCRIPTION) Tj')), 'column heads repeated on every page');
  streams.forEach((s, i) => assert.ok(s.includes(`(Page ${i + 1} of ${streams.length}) Tj`), `page number on page ${i + 1}`));
  assert.ok(!/[^\x00-\x7f]/.test(pdf), 'standard-font PDF is plain ASCII');
  pass(`PDF export of 150 rows: ${streams.length} pages, every row, footer on the last page, exact xref and lengths`);
}

// ---- XLSX: voucher stays text, Status column, no Running column, Net excludes need-review rows
{
  const rows = [confirmed(1, { voucher: '0012', qty: 3, unit: 'bag' }), { id: 'p1', date: '2026-11-02', voucher: '', description: 'سیمنٹ', amount: 200, direction: 'adjustment', status: 'pending', sent: 0, confirmed: false },
    { id: 'm1', date: '2026-11-03', voucher: '77', description: 'Missing row', amount: 900, direction: 'expense', status: 'missing', confirmed: false }];
  const zip = unzipSync(offlineXlsx(rows, 'Test Register', { generated: '2026-12-03' }));
  const sheet = strFromU8(zip['xl/worksheets/sheet1.xml']);
  const rowXml = r => new RegExp(`<row r="${r}">(.*?)</row>`).exec(sheet)?.[1] || '';
  const headerRow = [...sheet.matchAll(/<row r="(\d+)">(.*?)<\/row>/g)].find(m => m[2].includes('>Voucher<'));
  assert.ok(headerRow, 'column header row');
  assert.ok(headerRow[2].includes('>Status<') && !headerRow[2].includes('Running'), 'Status column, no Running column');
  const data = rowXml(Number(headerRow[1]) + 1);
  assert.match(data, /<c r="B\d+" t="inlineStr"><is><t xml:space="preserve">0012<\/t><\/is><\/c>/, "voucher '0012' is a text cell");
  assert.match(data, /<c r="E\d+"><v>3<\/v><\/c>/, 'Qty is a number');
  assert.match(data, /<c r="G\d+"><v>1001<\/v><\/c>/, 'Amount is a number');
  assert.ok(data.includes('Confirmed on the computer'));
  assert.ok(sheet.includes('سیمنٹ'), 'Urdu kept in Excel');
  assert.ok(sheet.includes('Phone only: Saved locally') && sheet.includes('Not on computer (not in totals)'));
  assert.ok(sheet.includes('All entries in this register.'));
  const t = exportTotals(rows);
  assert.deepEqual(t, { entries: 3, net: 801, review: 1, review_net: 900 });
  assert.match(sheet, /<t xml:space="preserve">Net<\/t><\/is><\/c><c r="B\d+"><v>801<\/v>/, 'Net excludes the missing row');
  assert.equal(exportStatus({ status: 'conflict', confirmed: false }), 'Conflict (not in totals)');
  assert.equal(exportStatus({ status: 'pending', sent: 1, confirmed: false }), 'Phone only: Waiting for Windows confirmation');
  pass('XLSX keeps voucher 0012 as text, adds Status, drops Running, Net leaves conflict/missing rows out');
}

// ---- receipt ZIP names and export file names
{
  const names = receiptZipNames(['3-a.jpg', 'a.jpg', 'a.jpg']);
  assert.equal(new Set(names.map(n => n.toLowerCase())).size, 3, names.join());
  assert.deepEqual(names.slice(0, 2), ['3-a.jpg', 'a.jpg']);
  const odd = receiptZipNames(['..', '...', '', 'A.JPG', 'a.jpg', 'x/y.png']);
  assert.equal(new Set(odd.map(n => n.toLowerCase())).size, odd.length, odd.join());
  assert.ok(odd.every(n => !/^\.+$/.test(n) && !n.includes('/') && n));
  const stamp = exportStamp(new Date(2026, 11, 3, 9, 5, 7));
  assert.equal(stamp, '2026-12-03_090507');
  assert.equal(offlineExportName('Plot: 12/A', 'pdf', stamp), 'Diwan-e-Hisaab/Plot_ 12_A_2026-12-03_090507.pdf');
  pass('receipt ZIP names never repeat (3-a.jpg, a.jpg, a.jpg -> 3 entries); dot-only names replaced; dated export names');
}

// ---- engine helpers: in-memory store, stubbed network
const memStore = async () => {
  const d = new DatabaseSync(':memory:'), fix = p => p.map(v => v === undefined ? null : typeof v === 'boolean' ? Number(v) : v);
  const store = new Store({ async query(sql, p = []) { return d.prepare(sql).all(...fix(p)); }, async run(sql, p = []) { d.prepare(sql).run(...fix(p)); },
    async batch(list) { d.exec('BEGIN'); try { for (const [sql, p] of list) d.prepare(sql).run(...fix(p)); d.exec('COMMIT'); } catch (e) { d.exec('ROLLBACK'); throw e; } } });
  await store.init(); return store;
};

// ---- discovery skips another KharchaBook computer and reaches the paired one
{
  const store = await memStore();
  for (const [k, v] of Object.entries({ device_key: Buffer.alloc(32, 1).toString('base64'), device_id: 'phone1', server_id: 'aaaa1111', base: 'http://10.0.0.5:8765', manual_base: '' })) await store.setMeta(k, v);
  const asked = [];
  let answers;
  const engine = new SyncEngine({ store, http: async () => { throw new Error('no network in this test'); }, files: {}, discover: async () => Object.keys(answers) });
  engine.call = async (route, body, { base }) => {
    asked.push(base);
    if (base === 'http://10.0.0.5:8765') throw new SyncUnavailable('The computer could not be reached.');
    const a = answers[base]; if (a instanceof Error) throw a; return a;
  };
  answers = { 'http://192.168.1.20:8765': new SyncStop('unknown_device'), 'http://192.168.1.21:8765': new SyncStop('bad_reply'), 'http://192.168.1.30:8765': { server_id: 'aaaa1111' } };
  assert.equal((await engine.connect()).server_id, 'aaaa1111');
  assert.equal(engine.activeBase, 'http://192.168.1.30:8765');
  assert.equal(await store.meta('base'), 'http://192.168.1.30:8765');
  assert.deepEqual(asked, ['http://10.0.0.5:8765', 'http://192.168.1.20:8765', 'http://192.168.1.21:8765', 'http://192.168.1.30:8765']);

  await store.setMeta('base', 'http://10.0.0.5:8765'); engine.activeBase = null;
  answers = { 'http://192.168.1.20:8765': new SyncStop('unknown_device') };
  await assert.rejects(engine.connect(), e => e instanceof SyncStop && e.code === 'unknown_device', 'only another computer found: the old message');
  answers = { 'http://192.168.1.20:8765': new SyncStop('revoked'), 'http://192.168.1.30:8765': { server_id: 'aaaa1111' } };
  asked.length = 0;
  await assert.rejects(engine.connect(), e => e.code === 'revoked', 'a refusal from the paired computer still stops at once');
  assert.ok(!asked.includes('http://192.168.1.30:8765'));
  pass('discovery skips unknown_device / bad_reply candidates, reaches the paired computer, and keeps the old message when none is found');
}

// ---- the subnet scan also skips another KharchaBook computer and reaches the paired one
{
  const store = await memStore();
  for (const [k, v] of Object.entries({ device_key: Buffer.alloc(32, 1).toString('base64'), device_id: 'phone1', server_id: 'aaaa1111', base: 'http://10.0.0.5:8765', manual_base: '' })) await store.setMeta(k, v);
  const engine = new SyncEngine({ store, http: async () => { throw new Error('no network in this test'); }, files: {} });
  engine.call = async () => { throw new SyncUnavailable('The computer could not be reached.'); };
  let answers;
  engine._send = async (route, body, { base }) => { const a = answers[base]; if (a instanceof Error) throw a; if (a) return a; throw new SyncUnavailable('no answer'); };
  answers = { 'http://10.0.0.7:8765': new SyncStop('unknown_device'), 'http://10.0.0.8:8765': { server_id: 'bbbb2222' }, 'http://10.0.0.200:8765': { server_id: 'aaaa1111' } };
  assert.equal((await engine.connect()).server_id, 'aaaa1111');
  assert.equal(await store.meta('base'), 'http://10.0.0.200:8765');
  answers = { 'http://10.0.0.7:8765': new SyncStop('unknown_device') };
  await store.setMeta('base', 'http://10.0.0.5:8765');
  await assert.rejects(engine.connect(), e => e instanceof SyncStop && e.code === 'unknown_device', 'only another computer on the subnet: the old message');
  answers = {};
  await assert.rejects(engine.connect(), e => e instanceof SyncStop && e.code === 'unreachable', 'nobody answers: unreachable');
  answers = { 'http://10.0.0.7:8765': new SyncStop('revoked'), 'http://10.0.0.200:8765': { server_id: 'aaaa1111' } };
  await assert.rejects(engine.connect(), e => e.code === 'revoked', 'a refusal from the paired computer still stops the scan');
  pass('subnet scan skips another computer (unknown_device / wrong_computer), reaches the paired one, keeps old messages otherwise');
}

// ---- pairing: manual_base always rewritten, cleared by unpair; re-pairing elsewhere asks before dropping edits
{
  const store = await memStore();
  const servers = {};   // base -> { key, server_id } of the pairing code shown last on that computer
  const http = async (url, body) => {
    const entry = Object.entries(servers).find(([base]) => url.startsWith(base))?.[1];
    if (!entry) throw new Error('unreachable');
    await unseal(entry.key, body, 'kbsync1|pair');   // the phone's request is sealed with the QR key
    return { status: 200, data: await seal(entry.key, { server_id: entry.server_id, epoch: 1 }, 'kbsync1|pairres|' + body.n) };
  };
  const engine = new SyncEngine({ store, http, files: {} });
  const qr = (server_id, ip, fill, tail = '') => { const key = Buffer.alloc(32, fill).toString('base64'); servers[`http://${ip}:8765`] = { key: new Uint8Array(32).fill(fill), server_id }; return `kbpair1|${server_id}|${ip}:8765|${key}|PC ${server_id}${tail ? '|' + tail : ''}`; };
  await engine.pair(qr('aaaa1111', '10.0.0.5', 1, '100.64.0.9:8765'));
  assert.equal(await store.meta('manual_base'), 'http://100.64.0.9:8765');
  engine.activeBase = 'http://100.64.0.9:8765';
  await engine.pair(qr('aaaa1111', '10.0.0.5', 2));
  assert.equal(await store.meta('manual_base'), '', 'a pairing without a tailnet address clears the old one');
  assert.equal(engine.activeBase, null);
  await store.setMeta('manual_base', 'http://100.64.0.9:8765'); engine.activeBase = 'http://100.64.0.9:8765';
  await engine.unpair();
  assert.equal(await store.meta('manual_base'), null, 'unpair clears manual_base');
  assert.equal(engine.activeBase, null);
  assert.equal((await engine.state()).paired, false);

  // a proposed edit made for computer aaaa1111
  await store.db.run("INSERT INTO committed_edits(id,op_id,ledger_id,baseline,patch) VALUES('e1','op1','L1','{}','{\"amount\":5}')", []);
  assert.equal(await engine.editsLostOnRepair('aaaa1111'), 0, 'same computer: nothing is lost');
  assert.equal(await engine.editsLostOnRepair('bbbb2222'), 1);
  const asked = [];
  await assert.rejects(engine.pair(qr('bbbb2222', '10.0.0.6', 3), async n => { asked.push(n); return false; }), e => e.code === 'pair_cancelled');
  assert.deepEqual(asked, [1]);
  assert.equal(await store.meta('server_id'), 'aaaa1111', 'cancelled: still the old computer');
  assert.equal((await store.db.query('SELECT count(*) n FROM committed_edits', []))[0].n, 1, 'cancelled: the edit is kept');
  const r = await engine.pair(qr('bbbb2222', '10.0.0.6', 4), async n => { asked.push(n); return true; });
  assert.deepEqual(asked, [1, 1]);
  assert.equal(r.discarded, 1, 'the success message can report the discarded edit');
  assert.equal(await store.meta('server_id'), 'bbbb2222');
  assert.equal((await store.db.query('SELECT count(*) n FROM committed_edits', []))[0].n, 0);
  const again = await engine.pair(qr('bbbb2222', '10.0.0.6', 5), async () => { throw new Error('must not ask for the same computer'); });
  assert.equal(again.discarded, 0);
  pass('pairing rewrites manual_base and resets activeBase; unpair clears both; a different computer asks before discarding proposed edits');
}

// ---- 2.9.2 table PDF: long text wraps inside its column, amounts right-aligned, nothing runs past the page
{
  const w = 120, lines = wrapText('A very long description of cement and steel bought for the second floor slab of the house', w, 8.5);
  assert.ok(lines.length > 1 && lines.length <= 3 && lines.every(l => textWidth(l, 8.5) <= w), 'wrapped lines fit the column');
  assert.ok(wrapText('x'.repeat(400), 50, 8.5).at(-1).endsWith('...'), 'text past three lines ends with ...');
  const pdf = Buffer.from(reportPdf({ title: 'Synthetic Steel Supplier hisaab', subtitle: ['From the computer'], summary: [['Balance', 'Rs 1,234,567']],
    sections: [{ columns: [{ label: 'Date', w: 15 }, { label: 'Detail', w: 60 }, { label: 'Amount', w: 25, align: 'right' }],
      rows: [['01/12/2026', 'Steel bars 12mm, 40 pieces, delivered to site by truck number 4412', 'Rs 250,000'], ['02/12/2026', 'Payment', 'Rs 1,000']],
      totals: [['Balance', 'Rs 1,234,567']] }] })).toString('latin1');
  assert.ok(pdf.includes('/BaseFont /Helvetica-Bold'), 'bold font for heads');
  const right = [...pdf.matchAll(/ ([\d.]+) ([\d.]+) Td \(Rs 250,000\) Tj/g)][0];
  assert.ok(Math.abs(Number(right[1]) + textWidth('Rs 250,000', 8.5) - (559 - 4)) < 0.2, 'amount ends at the right edge of its column');
  assert.ok(!pdf.includes('|'), 'no | separators: real columns');
  pass('table PDF: wrapping, right-aligned amounts, bold heads, no | separators');
}
