// Screen regression: drives every app screen in a real browser engine (Edge, headless) against the real
// Windows server code with disposable data. Any uncaught script error fails the run.
// usage: node test/screens.mjs <python.exe> <windows source> <playwright package dir> [app source root]
// The Android plugins are replaced by test/platform.web.js; everything else is the shipped code.
import { spawn } from 'node:child_process'; import { createInterface } from 'node:readline'; import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path'; import { fileURLToPath } from 'node:url'; import assert from 'node:assert/strict';
import { mkdirSync, readFileSync } from 'node:fs';
import { createHash, randomUUID } from 'node:crypto';
const here = dirname(fileURLToPath(import.meta.url)), [py, win, pwDir, srcRoot] = process.argv.slice(2);
const { chromium } = createRequire(import.meta.url)(resolve(pwDir));
const root = srcRoot ? resolve(srcRoot) : resolve(here, '..'), port = 18993;
const srv = spawn(py, ['-B', join(here, 'server.py'), win, '127.0.0.1'], { stdio: ['pipe', 'pipe', 'inherit'], env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1', NO_PROXY: 'localhost,127.0.0.1' } });
const lines = createInterface({ input: srv.stdout })[Symbol.asyncIterator](), next = async () => JSON.parse((await lines.next()).value);
const { port: pcPort } = await next(), PC = `http://127.0.0.1:${pcPort}`;
const pc = async (m, p, b) => (await fetch(PC + p, { method: m, headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body: b ? JSON.stringify(b) : undefined })).json();
const prev = spawn(process.execPath, ['--no-warnings', join(root, 'test/preview.mjs'), String(port)], { stdio: ['ignore', 'pipe', 'inherit'] });
await new Promise(r => prev.stdout.once('data', r));
const plot = (await pc('POST', '/api/ledgers', { name: 'Sample Plot 883', type: 'plot', opening: 100000 })).id;
const home = (await pc('POST', '/api/ledgers', { name: 'Sample Home', type: 'general', opening: 0 })).id;
for (const [d, a, v] of [['Bricks', 45000, 'V1'], ['Steel', 245000, 'V2'], ['Cement 50 bags', 62500, 'V3']]) await pc('POST', '/api/expenses', { ledger_id: plot, date: '2026-11-10', description: d, amount: a, voucher: v, category: 'Material', rate: d.startsWith('Cement') ? 1250 : null, unit: d.startsWith('Cement') ? 'bag' : '' });
const fixtureEntries = (await pc('GET', '/api/ledger/' + plot)).items;
const recentOrder = ['Steel', 'Bricks', 'Cement 50 bags'].map(name => fixtureEntries.find(row => row.description === name));
srv.stdin.write('creation-times ' + JSON.stringify(recentOrder.map((row, index) => [
  new Date(Date.now() - index * 1000).toISOString().slice(0, 19).replace('T', ' '), row.id,
])) + '\n');
assert.equal((await next()).ok, true);

const browser = await chromium.launch({ channel: 'msedge' }), page = await browser.newPage({ viewport: { width: 392, height: 850 } });
const errors = []; page.on('pageerror', e => errors.push(e.message)); page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push('console: ' + m.text()); });
const text = async (s = '#app') => page.locator(s).innerText(), settle = () => page.waitForTimeout(350);
const upToDate = () => page.waitForFunction(() => /Synced to Windows/.test(document.querySelector('#syncBar')?.innerText || ''), null, { timeout: 20000 });
const offline = on => fetch(`http://127.0.0.1:${port}/offline?on=${on ? 1 : 0}`);
let n = 0, failed = false, captured = false, photoChecked = false;
const photoOnly = process.env.KB_ANDROID_PHOTO_ONLY === '1';
const t = async (name, fn) => { if (failed || photoChecked || (captured && process.env.KB_ANDROID_CAPTURE_ONLY === '1')) return; try { await fn(); assert.deepEqual(errors, [], 'script errors'); n++; console.log('PASS  ' + name); } catch (e) { failed = true; console.log('FAIL  ' + name + '\n      ' + String(e.message || e).split('\n').slice(0, 6).join('\n      ')); } };
const insightDir = process.env.KB_ANDROID_INSIGHT_CAPTURE_DIR ? resolve(process.env.KB_ANDROID_INSIGHT_CAPTURE_DIR) : '';
if (insightDir) mkdirSync(insightDir, { recursive: true });
const shot = async name => { if (insightDir) await page.screenshot({ path: join(insightDir, name + '.png'), animations: 'disabled', fullPage: true }); };
const captureBoth = async name => {
  if (!insightDir) return;
  for (const scheme of ['light', 'dark']) {
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    await page.waitForTimeout(120);
    await shot(name + '-' + scheme);
  }
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'reduce' });
};

await page.addInitScript(() => localStorage.setItem('kbtest', '1'));   // exposes window.__kbTest (e.g. Android Back)
const moreUpdates = async () => { if (!(await page.$eval('#uMore', d => d.open))) await page.click('#uMore summary'); };
await page.goto(`http://127.0.0.1:${port}/`); await page.waitForSelector('#hSet');
await t('start screen when not paired', async () => { assert.match(await text(), /Not paired with a computer/); assert.match(await text(), /No registers yet/); });
await t('settings: scanner fallback guidance, invalid QR feedback, and successful QR pairing', async () => {
  await page.click('#hSet'); await page.waitForSelector('#uOnline'); const s = (await text()).toLowerCase(); for (const k of ['computer', 'on this phone', 'software updates', 'diwan-e-hisaab 1.']) assert.ok(s.includes(k), k);
  assert.equal(await page.locator('#uPc').isDisabled(), true, 'computer update check is off until paired');
  for (const w of [360, 392]) { // pairing buttons share the full card row on phones
    await page.setViewportSize({ width: w, height: 850 }); await settle();
    const b = await page.evaluate(() => { const r = e => e.getBoundingClientRect(), row = document.querySelector('#sScan').parentElement, item = row.parentElement, pad = parseFloat(getComputedStyle(item).paddingLeft) + parseFloat(getComputedStyle(item).paddingRight);
      return { row: r(row).width, room: r(item).width - pad, buttons: r(document.querySelector('#sScan')).width + r(document.querySelector('#sPin')).width + 8 }; });
    assert.ok(b.row >= b.room - 1 && b.buttons >= b.room - 2, `pairing buttons not full width at ${w}px: ${JSON.stringify(b)}`);
  }
  await page.setViewportSize({ width: 392, height: 850 }); await settle();
  srv.stdin.write('pair\n'); const { text: code } = await next();
  await page.click('#sScan'); await page.waitForSelector('#sAltScan'); assert.match(await text('#layer'), /QR code was not scanned/);
  await page.evaluate(() => { window.__pairText = 'not a code'; });
  await page.click('#sAltScan'); await page.waitForSelector('#toast div.bad'); assert.match(await text('#toast'), /not a Diwan-e-Hisaab pairing code/);
  await page.evaluate(code => { window.__pairText = code; }, code);
  await page.click('#sScan'); await upToDate();
  assert.match(await text(), /Test PC/); assert.equal(await page.locator('#uPc').isDisabled(), false);
});
await t('Ask the guide: one answer from the computer, amount questions point to Hisab, works at 320 px (1.0.19)', async () => {
  await page.click('#sBack'); await page.waitForSelector('#hAsk');
  await page.click('#hAsk'); await page.waitForSelector('#agQ');
  await page.fill('#agQ', 'advance kaise likhun'); await page.press('#agQ', 'Enter');
  await page.waitForSelector('.ag-answer'); const a = await text('#layer');
  assert.match(a, /Accounting guide[\s\S]*Contractor Agreements[\s\S]*nothing in your books was changed/);
  assert.equal(await page.locator('.ag-answer').count(), 1, 'one answer');
  await captureBoth('ask-guide');
  await page.fill('#agQ', 'steel november'); await page.click('#agForm button[type=submit]');
  await page.waitForFunction(() => /Open Hisab on the home screen/.test(document.querySelector('#agOut')?.innerText || ''));
  assert.equal(await page.locator('.ag-answer').count(), 0, 'the guide does not answer amount questions');
  await page.setViewportSize({ width: 320, height: 700 }); await settle();
  const over = await page.evaluate(() => [...document.querySelectorAll('#agQ, #agForm button, #hAsk, #hSet')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.id || e.textContent));
  assert.deepEqual(over, [], 'nothing runs off a 320 px screen');
  await page.setViewportSize({ width: 392, height: 850 });
  await page.click('#layer [data-close]'); await page.waitForFunction(() => !document.querySelector('#layer').firstChild);
  await page.click('#hSet'); await page.waitForSelector('#sBack');
});
await t('Ask the guide: an everyday question answered by the computer’s AI server, marked Wrong with the right answer, at 320 px (1.0.20)', async () => {
  const { createServer } = await import('node:http');
  const ollama = createServer((req, res) => {
    if (req.method === 'GET' && req.url === '/v1/models') { res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify({ object: 'list', data: [{ id: 'qwen2.5:7b' }] })); }
    let b = ''; req.on('data', c => b += c); req.on('end', () => {
      res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      const words = ['Use ', 'light colours ', 'outside. ', 'They keep the house cool. ']; let i = 0;
      const step = () => { if (i >= words.length) return res.end('data: [DONE]\n\n'); res.write('data: ' + JSON.stringify({ choices: [{ index: 0, delta: { content: words[i++] } }] }) + '\n\n'); setTimeout(step, 20); };
      step();
    });
  });
  await new Promise(r => ollama.listen(0, '127.0.0.1', r));
  try {
    await pc('POST', '/api/ai/server-use', { url: '127.0.0.1:' + ollama.address().port, model: 'qwen2.5:7b' });
    for (let i = 0; i < 100 && !(await pc('GET', '/api/ai/status')).server.on; i++) await new Promise(r => setTimeout(r, 100));
    await page.click('#sBack'); await page.waitForSelector('#hAsk');
    await page.click('#hAsk'); await page.waitForSelector('#agQ');
    await page.fill('#agQ', 'ghar ka rang kaun sa acha hai'); await page.press('#agQ', 'Enter');
    await page.waitForSelector('#agBad');
    assert.match(await text('#layer'), /AI answer · your AI server[\s\S]*They keep the house cool\.[\s\S]*General advice/);
    await page.click('#agBad'); await page.fill('#agFixText', 'Light colours keep the house cool.');
    await page.setViewportSize({ width: 320, height: 700 }); await settle();
    const over = await page.evaluate(() => [...document.querySelectorAll('#agGood, #agBad, #agFixText, #agFix button')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.id || e.textContent));
    assert.deepEqual(over, [], 'nothing runs off a 320 px screen');
    await page.setViewportSize({ width: 392, height: 850 }); await settle();
    await captureBoth('ask-guide-rate');
    await page.click('#agFix button[type=submit]');
    await page.waitForSelector('.ag-rated');
    assert.equal(await page.locator('.ag-rated').count(), 1, 'one confirmation');
    assert.match(await text('.ag-rated'), /Marked as wrong\. Saved on the computer/);
    assert.equal((await pc('GET', '/api/ai/status')).feedback.corrections, 1, 'saved on the computer');
    await page.click('#layer [data-close]'); await page.waitForFunction(() => !document.querySelector('#layer').firstChild);
    await page.click('#hSet'); await page.waitForSelector('#sBack');
  } finally { await pc('POST', '/api/ai/server-off', {}); ollama.close(); }
});
if (photoOnly) await t('Photo first ignores a late capture, queues offline and syncs the same original bytes once', async () => {
  const openPlot = async () => {
    await page.locator('[data-l]').filter({ hasText: 'Sample Plot 883' }).click();
    await page.waitForSelector('#lReceipt');
  };
  const before = await pc('GET', '/api/ledger/' + plot);
  await page.click('#sBack'); await page.waitForSelector('#hSet'); await openPlot();
  await page.evaluate(() => { window.__kbTestPhotoGate = new Promise(resolve => { window.__kbTestPhotoReady = resolve; }); });
  await page.click('#lReceipt');
  await page.click('#lBack'); await page.waitForSelector('#hSet'); await openPlot();
  await page.evaluate(() => { window.__kbTestPhotoReady(); });
  await settle();
  assert.equal(await page.locator('#eSave').count(), 0, 'late camera result belongs to the original register visit');

  await offline(true);
  await page.click('#lReceipt'); await page.waitForSelector('#eThumbs img');
  const capturedHash = await page.locator('#eThumbs img').evaluate(async image => {
    const bytes = await (await fetch(image.src)).arrayBuffer();
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
    return [...digest].map(byte => byte.toString(16).padStart(2, '0')).join('');
  });
  await page.fill('#d0', 'Photo-first synthetic receipt');
  await page.fill('#a0', '125');
  await page.click('#eSave'); await page.waitForSelector('#lReceipt');
  const pending = page.locator('#lList [data-e]').filter({ hasText: 'Photo-first synthetic receipt' });
  assert.match(await pending.innerText(), /Saved locally|Waiting for Windows confirmation/);
  assert.deepEqual(await pc('GET', '/api/ledger/' + plot), before);
  await offline(false);
  await page.click('#syncBtn'); await upToDate();
  const locate = async () => (await pc('GET', '/api/ledger/' + plot)).items.filter(row => row.description === 'Photo-first synthetic receipt');
  const rows = await locate();
  assert.equal(rows.length, 1); assert.equal(rows[0].amount, 125);
  const receipts = (await pc('GET', '/api/expense/' + rows[0].id + '/attachments')).items;
  assert.equal(receipts.length, 1);
  const response = await fetch(PC + '/api/attachment/' + receipts[0].id, { headers: { 'X-KB': '1' } });
  assert.ok(response.ok);
  assert.equal(createHash('sha256').update(Buffer.from(await response.arrayBuffer())).digest('hex'), capturedHash);
  await page.click('#syncBtn'); await upToDate();
  assert.equal((await locate()).length, 1);
  assert.equal((await pc('GET', '/api/expense/' + rows[0].id + '/attachments')).items.length, 1);
  photoChecked = true;
});
if (process.env.KB_ANDROID_CAPTURE_DIR) await t('capture paired screens with matching synthetic data', async () => {
  const output = resolve(process.env.KB_ANDROID_CAPTURE_DIR);
  mkdirSync(output, { recursive: true });
  await page.waitForSelector('#toast > div', { state: 'hidden' });
  for (const scheme of ['light', 'dark']) {
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    const capture = screen => page.screenshot({ path: join(output, scheme + '-' + screen + '.png'), animations: 'disabled' });
    await capture('settings');
    await page.click('#sBack'); await page.waitForSelector('#hSet');
    await capture('home');
    await page.locator('[data-l]').filter({ hasText: 'Sample Plot 883' }).click(); await page.waitForSelector('#lAdd'); await upToDate();
    await capture('register');
    await page.locator('#lList [data-e]').filter({ hasText: 'Steel' }).click(); await page.waitForSelector('#layer h2');
    await capture('detail');
    await page.click('#layer [data-close]');
    await page.click('#lAdd'); await page.waitForSelector('#eSave');
    await capture('entry');
    await page.click('#eBack'); await page.waitForSelector('#lBack');
    await page.click('#lBack'); await page.waitForSelector('#hSet');
    await page.click('#hSet'); await page.waitForSelector('#uOnline');
  }
  captured = true;
});
await t('a mistyped PIN displays a different confirmation number and cannot register', async () => {
  const session = await pc('POST', '/api/lan/sync/pair');
  const { code } = await pc('POST', '/api/lan/sync/pin', {id:session.id});
  const before = (await pc('GET', '/api/lan')).sync_devices.length;
  await page.evaluate(base => { window.__pairComputers = [base]; }, PC);
  await page.click('#sPin'); await page.fill('#pT', (Number(code[0]) + 1) % 10 + code.slice(1)); await page.click('#pOk');
  await page.waitForSelector('#pConfirm');
  const r = await pc('POST', '/api/lan/sync/pin-status', { id: session.id });
  assert.notEqual((await text('#layer .pair-match')).replace(/\s/g, ''), r.match);
  await pc('POST', '/api/lan/sync/pin-decide', { id: r.id, approve: false });
  await page.click('#pConfirm');
  await page.waitForFunction(() => document.querySelector('#pWait')?.textContent?.length > 0);
  assert.equal((await pc('GET', '/api/lan')).sync_devices.length, before);
  await page.click('#layer [data-close]');
  await pc('POST', '/api/lan/sync/cancel', {id:session.id});
});
await t('PIN pairs only after matching codes and desktop approval', async () => {
  const session = await pc('POST', '/api/lan/sync/pair');
  assert.match(session.qr, /^data:image\/png;base64,iVBOR/);
  const { code } = await pc('POST', '/api/lan/sync/pin', {id:session.id});
  await page.evaluate(base => { window.__pairComputers = [base]; }, PC);
  await page.click('#sPin'); await page.fill('#pT', code); await page.click('#pOk');
  await page.waitForSelector('#pConfirm');
  const confirmation = await pc('POST', '/api/lan/sync/pin-status', { id: session.id });
  assert.equal(confirmation.state, 'confirm');
  assert.equal((await text('#layer .pair-match')).replace(/\s/g, ''), confirmation.match);
  await page.click('#pConfirm');
  await page.waitForFunction(() => /Waiting for approval/.test(document.querySelector('#pWait')?.textContent));
  await pc('POST', '/api/lan/sync/pin-decide', { id: confirmation.id, approve: true });
  await page.click('#pConfirm'); await page.waitForSelector('#pConfirm', {state:'hidden'}); await upToDate();
  assert.equal((await pc('POST', '/api/lan/sync/pin-status', { id: session.id })).state, 'connected');
});
await t('settings: computer has no update files -> clear message, no error', async () => { await moreUpdates(); await page.click('#uPc'); await page.waitForFunction(() => /no Android update files/.test(document.querySelector('#uState').textContent)); });
await t('registers: grouped Plot / General with computer totals', async () => {
  await page.click('#sBack'); await page.waitForSelector('#hSet'); const s = await text(); assert.match(s, /plot registers[\s\S]*Sample Plot 883[\s\S]*3 entries on computer[\s\S]*Rs 452,500/i); assert.match(s, /general registers[\s\S]*Sample Home/i);
});
await t('home: recent entries route to the original register; global Add lets you choose and cancel', async () => {
  const before = await pc('GET', '/api/ledger/' + plot);
  const recent = page.locator('#hRecentList [data-e]');
  assert.deepEqual(await recent.evaluateAll(rows => rows.map(row => row.dataset.e)), recentOrder.map(row => row.id));
  await recent.first().click();
  assert.equal(await page.locator('#layer h2').innerText(), 'Steel');
  assert.match(await text('#layer'), /V2/);
  await page.click('#layer [data-close]');
  const add = page.locator('[data-qp-nav="add"]');
  await add.click();
  assert.equal(await page.locator('#layer h2').innerText(), 'Choose a register');
  await page.click('#layer [data-close]');
  await add.click();
  await page.locator('#layer [data-add-register]').filter({ hasText: 'Sample Home' }).click();
  await page.waitForSelector('#eSave');
  assert.match(await text(), /Sample Home/);
  assert.equal(await page.locator('#eV').count(), 0);
  await page.click('#eBack'); await page.waitForSelector('#lBack'); await page.click('#lBack'); await page.waitForSelector('#hSet');
  assert.deepEqual(await pc('GET', '/api/ledger/' + plot), before);
});
await t('register: list, totals, search by word / amount / either-or', async () => {
  await page.click('[data-l] >> nth=0'); await page.waitForSelector('#lAdd'); await upToDate(); assert.match(await text(), /On the computer \(confirmed\)\s*Rs 452,500/);
  for (const w of [360, 392]) { // the search hint must be readable in full on phones
    await page.setViewportSize({ width: w, height: 850 }); await settle();
    const h = await page.evaluate(() => { const i = document.querySelector('#lQ'), cs = getComputedStyle(i), c = document.createElement('canvas').getContext('2d'); c.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
      return { text: Math.ceil(c.measureText(i.placeholder).width), room: Math.floor(i.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)) }; });
    assert.ok(h.text <= h.room, `register search hint cut off at ${w}px: ${JSON.stringify(h)}`);
  }
  await page.setViewportSize({ width: 392, height: 850 }); await settle();
  const beforeSort = (await pc('GET', '/api/ledger/' + plot)).items;
  const beforeIdentity = beforeSort.map(r => [r.id,r.voucher,r.created_at,r.amount]);
  const beforeTotal = beforeSort.reduce((sum,r) => sum + (r.direction === 'adjustment' ? -r.amount : r.amount),0);
  for (const [q, want] of [['steel', 1], ['62500', 1], ['bricks, steel', 2], ['zzz', 0]]) { await page.fill('#lQ', q); await page.waitForTimeout(500); assert.equal(await page.locator('#lList [data-e]').count(), want, q); }
  await page.fill('#lQ', ''); await page.waitForTimeout(500);
  await page.selectOption('#lAdded','week');
  await page.selectOption('#lOrder', 'amount');
  let descriptions = await page.locator('#lList [data-e] .m b').allTextContents();
  assert.deepEqual(descriptions.slice(0, 3), ['Steel', 'Cement 50 bags', 'Bricks']);
  await page.fill('#lQ', 'bricks, steel'); await page.waitForTimeout(500);
  descriptions = await page.locator('#lList [data-e] .m b').allTextContents();
  assert.deepEqual(descriptions, ['Steel', 'Bricks']);
  const afterSort = (await pc('GET', '/api/ledger/' + plot)).items;
  assert.deepEqual(afterSort.map(r => [r.id,r.voucher,r.created_at,r.amount]),beforeIdentity);
  assert.equal(afterSort.reduce((sum,r) => sum + (r.direction === 'adjustment' ? -r.amount : r.amount),0),beforeTotal);
  await page.fill('#lQ', ''); await page.waitForTimeout(500); await page.selectOption('#lAdded',''); await page.selectOption('#lOrder', 'date');
});
await t('register: compact sort and creation-date controls remain reachable on narrow screens', async () => {
  for (const width of [360, 392, 412]) {
    await page.setViewportSize({ width, height: 850 }); await settle();
    const layout = await page.evaluate(() => {
      const group = document.querySelector('.register-controls'), rect = el => { const r=el.getBoundingClientRect(); return {left:r.left,right:r.right,width:r.width}; };
      return {scrollWidth:document.documentElement.scrollWidth, clientWidth:document.documentElement.clientWidth,
        group:rect(group), controls:[...group.querySelectorAll('.register-control')].map(el=>({label:rect(el.querySelector('span')),select:rect(el.querySelector('select'))}))};
    });
    assert.equal(layout.controls.length, 2, 'both controls remain present');
    assert.ok(layout.scrollWidth <= layout.clientWidth + 1, `${width}px register has no horizontal overflow`);
    for (const row of layout.controls) {
      assert.ok(row.label.left >= 0 && row.select.right <= width, `${width}px label and selector stay onscreen`);
      assert.ok(row.select.width >= 140, `${width}px selector remains usable`);
    }
  }
  await page.setViewportSize({ width: 392, height: 850 });
  await page.selectOption('#lOrder','recent'); await page.selectOption('#lAdded','week'); await settle();
  assert.equal(await page.locator('#lList [data-e]').count(),3,'Last 7 days still filters register entries');
  assert.match(await text(),/3 matching · net Rs 352,500/);
  await page.selectOption('#lOrder','date'); await page.selectOption('#lAdded',''); await settle();
  assert.equal(await page.locator('#lList [data-e]').count(),3,'All entries restores the full register');
});
await t('NEW ENTRY OPENS (regression for "Cannot access \'neutral\' before initialization")', async () => {
  await page.click('#lAdd');
  await page.waitForSelector('#eSave, #app .notice.bad', { timeout: 4000 });
  assert.ok(await page.locator('#eSave').isVisible(), 'New Entry failed: ' + await text('#app'));
  await settle();
  assert.equal(errors.length, 0, errors.join(' | ')); assert.match(await text(), /New entry · Sample Plot 883/);
});
await t('categories: neutral default, sub-categories follow the category, suggestion fills fields', async () => {
  const cats = await page.locator('#c0 option').allInnerTexts(); assert.ok(cats.length > 3, 'category list from the computer');
  const def = await page.inputValue('#c0'); assert.ok(/^(other|others|misc|miscellaneous|general)$/i.test(def) || !cats.some(c => /^(other|others|misc|miscellaneous|general)$/i.test(c)), 'default is neutral when one exists: ' + def);
  const withSubs = (await pc('GET', '/api/meta?ledger=' + plot)).tree.find(c => c.subs.length);
  await page.selectOption('#c0', withSubs.name); await settle(); assert.deepEqual((await page.locator('#s0 option').allInnerTexts()).slice(1), withSubs.subs);
  await page.fill('#d0', 'Cement 50 bags'); await settle(); assert.equal(await page.inputValue('#c0'), 'Material'); assert.equal(await page.inputValue('#u0'), 'bag'); assert.equal(await page.inputValue('#r0'), '1250');
});
await t('entry form: reserved voucher chips, qty x rate, multi-line, adjustment, receipt, validation, save', async () => {
  const chips = await page.locator('[data-v]:not([data-v=""])').evaluateAll(buttons => buttons.map(button => button.dataset.v));
  const chosen = await page.inputValue('#eV');
  assert.equal(chips.length, 5); assert.ok(chips.every(voucher => /^V\d+$/.test(voucher)));
  assert.equal(chosen, chips[0]);
  await page.fill('#q0', '50'); assert.equal(await page.inputValue('#a0'), '62500');
  await page.click('#eAddLine'); await settle(); await page.fill('#d1', ''); await page.fill('#a1', '1500'); await page.click('#eSave'); await settle(); assert.match(await text('#eErr'), /Line 2: Please enter a description/);
  await page.fill('#d1', 'Cartage'); await page.click('#eAddLine'); await settle(); await page.fill('#d2', 'Return of bags'); await page.fill('#a2', '400'); await page.click('.line >> nth=2 >> [data-dir=adjustment]'); await settle();
  assert.match(await text('#eSave'), /Save 3 lines[\s\S]*Rs 63,600/);
  await page.click('#eCam'); await page.waitForSelector('#eThumbs .thumb'); await page.waitForFunction(() => !document.querySelector('#eSave').disabled);
  await page.click('#eSave'); await page.waitForSelector('#lAdd'); await upToDate(); await page.waitForFunction(() => !/sending/.test(document.querySelector('#app').innerText));
  const s = await text(); assert.match(s, /Rs 516,100/); assert.match(s, /1 receipt/); assert.match(s, /From this phone/);
  const rows = (await pc('GET', '/api/ledger/' + plot)).items; assert.equal(rows.filter(r => r.voucher === chosen).length, 3); assert.equal(rows.length, 6);
});
await t('entry detail sheet for a confirmed entry is read-only', async () => {
  await page.locator('#lList [data-e]').filter({hasText:'Bricks'}).first().click(); await page.waitForSelector('#layer .sheet'); const s = await text('#layer'); assert.match(s, /On the computer/); assert.equal(await page.locator('#dCommittedEdit, #dDel').count(),0);
  await page.click('#layer [data-close]'); await settle();
});
await t('computer offline: save without a number, edit, give a voucher number, delete; nothing is lost', async () => {
  await offline(true); await page.click('#lAdd'); await page.waitForSelector('#eSave'); await page.click('[data-v=""]'); await page.fill('#d0', 'Offline typo'); await page.fill('#a0', '10'); await page.click('#eSave'); await page.waitForSelector('#lAdd'); await settle();
  let s = await text(); assert.match(s, /Voucher number pending/); assert.match(s, /Saved locally|Waiting for Windows confirmation/); assert.match(s, /Expected total after sync \(1 phone entry\)\s*Rs 516,110/);
  await page.click('#lList [data-e] >> nth=0'); await page.click('#dEdit'); await page.waitForSelector('#eSave'); assert.match(await text(), /Edit entry/); assert.equal(await page.inputValue('#d0'), 'Offline typo');
  await page.fill('#d0', 'Offline fixed'); await page.fill('#a0', '25'); await page.click('#eSave'); await page.waitForSelector('#lAdd'); await settle(); assert.match(await text(), /Offline fixed[\s\S]*Rs 25/);
  await page.click('#lList [data-e] >> nth=0'); await page.click('#dV'); await page.click('#layer [data-v] >> nth=0'); const v = await page.inputValue('#vIn'); await page.click('#vOk'); await settle(); assert.ok((await text()).includes(v));
  await page.click('#lAdd'); await page.waitForSelector('#eSave'); await page.fill('#d0', 'Delete me'); await page.fill('#a0', '5'); await page.click('#eSave'); await page.waitForSelector('#lAdd'); await settle();
  await page.click('#lList [data-e] >> nth=0'); await page.click('#dDel'); await page.click('#cfYes'); await settle(); assert.ok(!(await text()).includes('Delete me'));
  await offline(false); await page.click('#syncBtn'); await upToDate(); const rows = (await pc('GET', '/api/ledger/' + plot)).items;
  assert.equal(rows.filter(r => r.description === 'Offline fixed' && r.amount === 25 && r.voucher === v).length, 1); assert.ok(!rows.some(r => r.description === 'Delete me' || r.description === 'Offline typo'));
});
await t('General register: no voucher field, new entry opens and saves', async () => {
  await page.click('#lBack'); await settle(); await page.click('[data-l] >> nth=1'); await page.waitForSelector('#lAdd'); await page.click('#lAdd'); await page.waitForSelector('#eSave');
  assert.equal(await page.locator('#eV').count(), 0); assert.ok((await page.locator('#c0 option').count()) > 3);
  await page.fill('#d0', 'Groceries'); await page.fill('#a0', '4321'); await page.click('#eSave'); await page.waitForSelector('#lAdd'); await upToDate();
  assert.equal((await pc('GET', '/api/ledger/' + home)).items.length, 1);
});
await t('discard prompt and back navigation', async () => {
  await page.click('#lAdd'); await page.waitForSelector('#eSave'); await page.fill('#d0', 'abandon'); await page.click('#eCancel');
  await page.click('#layer [data-close]'); assert.equal(await page.inputValue('#d0'), 'abandon');
  await page.click('#eBack'); await page.click('#cfYes'); await page.waitForSelector('#lAdd');
  await page.click('#lBack'); await page.waitForSelector('#hSet'); assert.match(await text(), /plot registers/i); assert.equal((await pc('GET', '/api/ledger/' + home)).items.length, 1);
});
await t('1.0.17: changes to an entry are not lost without asking; quantity 0 is said at once', async () => {
  await offline(true); await page.click('[data-l] >> nth=0'); await page.waitForSelector('#lAdd');
  await page.click('#lAdd'); await page.waitForSelector('#eSave'); await page.click('[data-v=""]'); await page.fill('#d0', 'Edit check'); await page.fill('#a0', '100'); await page.click('#eSave'); await page.waitForSelector('#lAdd'); await settle();
  const openEdit = async () => { await page.click('#lList [data-e]:has-text("Edit check")'); await page.click('#dEdit'); await page.waitForSelector('#eSave'); };
  await openEdit(); await page.click('#eBack'); await page.waitForSelector('#lAdd');   // nothing changed: leaves without a question
  await openEdit(); await page.fill('#a0', '150'); await page.click('#eBack');
  await page.waitForSelector('#cfYes'); assert.match(await text('#layer'), /Discard unsaved changes\?/, 'a changed amount asks first (it used to be lost silently)');
  await page.evaluate(() => window.__kbTest.back()); await settle();                 // Android Back on the question = keep editing
  assert.equal(await page.inputValue('#a0'), '150');
  await page.click('#eBack'); await page.click('#cfYes'); await page.waitForSelector('#lAdd'); await settle();
  assert.match(await text(), /Edit check[\s\S]*Rs 100/, 'discarding keeps the saved amount');
  await page.click('#lAdd'); await page.waitForSelector('#eSave'); await page.fill('#d0', 'Bags'); await page.fill('#r0', '100'); await page.fill('#q0', '0'); await settle();
  assert.match(await text('#eErr'), /Quantity must be more than zero/); assert.equal(await page.inputValue('#a0'), '', 'no amount for quantity 0');
  await page.fill('#q0', '3'); await settle(); assert.equal(await page.inputValue('#a0'), '300'); assert.equal(await text('#eErr'), '');
  await page.click('#eBack'); await page.click('#cfYes'); await page.waitForSelector('#lAdd');
  await offline(false); await page.click('#syncBtn'); await upToDate(); await page.click('#lBack'); await page.waitForSelector('#hSet');
});
await t('1.0.17: Android Back on a question answers "no", so Check for updates never stays stuck', async () => {
  const fx = join(here, 'fixtures', 'live-feed-seq14'), b64f = n => readFileSync(join(fx, n)).toString('base64');
  await page.evaluate(files => { window.__kbTestFeedFiles = files; }, { 'kharchabook-android-updates.json': b64f('kharchabook-android-updates.json'), 'kharchabook-android-updates.json.sig': b64f('kharchabook-android-updates.json.sig') });
  await page.click('#hSet'); await page.waitForSelector('#uOnline');
  // Owner 2026-12-08: only "Check for updates" shows; the official address is used without setting anything, and GitHub is not named.
  assert.equal(await page.locator('#uFeed').isVisible(), false, 'the address stays inside More update options');
  assert.doesNotMatch(await text(), /github/i);
  await shot('12-settings-updates'); await moreUpdates(); await shot('13-settings-updates-more'); await page.click('#uMore summary');
  await page.click('#uOnline'); await page.waitForSelector('#layer .sheet'); assert.match(await text('#layer'), /Download Diwan-e-Hisaab 1\.0\.13\?/);
  await page.evaluate(() => window.__kbTest.back()); await settle();
  await page.waitForFunction(() => document.querySelector('#uOnline') && !document.querySelector('#uOnline').disabled);
  assert.match(await text('#uState'), /Version 1\.0\.13 is available/);
  await page.evaluate(() => { delete window.__kbTestFeedFiles; }); await page.click('#sBack'); await page.waitForSelector('#hSet');
});
await t('1.0.14 smart entry help + Paid to: description understood, Fill, unusual amount once, switch off, Paid to reaches Windows', async () => {
  const shown = () => page.locator('.kb-assist:not([hidden])');
  await page.locator('[data-l]').filter({ hasText: 'Sample Home' }).click(); await page.waitForSelector('#lAdd');
  const addDiesel = async (d, payee) => {
    await page.click('#lAdd'); await page.waitForSelector('#eSave'); await page.fill('#d0', d);
    await page.waitForSelector('#ap0:not([hidden])'); assert.match(await text('#ap0'), /Understood: \d+ ltr × Rs \d+ = Rs [\d,]+/);
    assert.equal(await shown().count(), 1, 'one message only');
    await page.click('[data-assist-fill="0"]'); await page.waitForSelector('#ap0[hidden]', { state: 'attached' });
    if (payee) await page.fill('#ePaidTo', payee);
    await page.click('#eSave'); await page.waitForSelector('#lAdd');
  };
  await addDiesel('Diesel 20 ltr @280', 'Ali Fuel Station');
  await addDiesel('Diesel 10 ltr @285');
  await addDiesel('Diesel 15 ltr @290');
  await page.click('#lAdd'); await page.waitForSelector('#eSave');
  assert.ok((await page.locator('#paidToList option').evaluateAll(o => o.map(x => x.value))).includes('Ali Fuel Station'), 'Paid to remembers names typed on this phone');
  await page.fill('#d0', 'Diesel'); await page.fill('#q0', '10'); await page.fill('#r0', '2850');
  assert.equal(await page.inputValue('#a0'), '28500');
  await page.waitForSelector('#aa0:not([hidden])');
  assert.match(await text('#aa0'), /Unusual amount\. Past “diesel” entries are about Rs 285 per ltr \(3 entries\); this one is Rs 2,850 per ltr — an extra zero\?/);
  await page.fill('#r0', '2851'); await page.waitForTimeout(700);
  assert.equal(await shown().count(), 1, 'a newer check replaces the older message: never two');
  await captureBoth('10-entry-unusual-amount');
  await page.fill('#r0', '286'); await page.waitForSelector('#aa0[hidden]', { state: 'attached' });
  assert.equal(await shown().count(), 0);
  await page.click('#eBack'); await page.click('#cfYes'); await page.waitForSelector('#lAdd');
  await page.click('#lBack'); await page.waitForSelector('#hSet'); await page.click('#hSet'); await page.waitForSelector('#sAssist');
  assert.equal(await page.isChecked('#sAssist'), true); await page.uncheck('#sAssist'); await settle();
  await page.click('#sBack'); await page.waitForSelector('#hSet');
  await page.locator('[data-l]').filter({ hasText: 'Sample Home' }).click(); await page.click('#lAdd'); await page.waitForSelector('#eSave');
  await page.fill('#d0', 'Diesel 10 ltr @2850'); await page.fill('#q0', '10'); await page.fill('#r0', '2850'); await page.waitForTimeout(800);
  assert.equal(await shown().count(), 0, 'switched off: no help at all');
  await page.click('#eBack'); await page.click('#cfYes'); await page.waitForSelector('#lAdd');
  await page.click('#lBack'); await page.waitForSelector('#hSet'); await page.click('#hSet'); await page.waitForSelector('#sAssist'); await page.check('#sAssist'); await settle();
  await page.click('#sBack'); await page.waitForSelector('#hSet');
  await page.click('#syncBtn'); await upToDate();
  const items = (await pc('GET', '/api/ledger/' + home)).items.filter(r => /^Diesel/.test(r.description));
  assert.deepEqual(items.map(r => [r.qty, r.rate, r.amount]).sort((a, b) => a[2] - b[2]), [[10, 285, 2850], [15, 290, 4350], [20, 280, 5600]]);
  const paid = items.find(r => r.amount === 5600), other = items.find(r => r.amount === 2850);
  const voucherPage = async id => (await fetch(`${PC}/entry/print?id=${id}`, { headers: { 'X-KB': '1' } })).text();   // Windows' own printable voucher
  assert.match(await voucherPage(paid.id), /Paid to[\s\S]{0,80}Ali Fuel Station/, 'Paid to reached Windows on that entry');
  assert.doesNotMatch(await voucherPage(other.id), /Paid to/, 'no Paid to -> no supplier');
  assert.ok((await pc('GET', '/api/people/names')).names.includes('Ali Fuel Station'), 'Windows lists the name under Paid to');
});
await t('1.0.14 automatic update check: real signed list only, Home notice, tampered list ignored, nothing downloads by itself', async () => {
  const fx = join(here, 'fixtures', 'live-feed-seq14'), b64f = n => readFileSync(join(fx, n)).toString('base64');
  const real = { 'kharchabook-android-updates.json': b64f('kharchabook-android-updates.json'), 'kharchabook-android-updates.json.sig': b64f('kharchabook-android-updates.json.sig') };
  const json = readFileSync(join(fx, 'kharchabook-android-updates.json'), 'utf8');
  const tampered = { ...real, 'kharchabook-android-updates.json': Buffer.from(json.replace('"1.0.13"', '"1.0.99"')).toString('base64') };
  const setFeed = async address => { await moreUpdates(); await page.click('#uFeed'); await page.fill('#uAddress', address); await page.click('#uSaveFeed'); await page.waitForSelector('#uOnline'); await settle(); };
  await page.evaluate(files => { window.__kbTestFeedFiles = files; }, tampered);
  await page.click('#hSet'); await page.waitForSelector('#uOnline'); await moreUpdates();
  assert.equal(await page.isChecked('#uAuto'), true, 'the official address is used without setting one');
  await setFeed('https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES');
  assert.equal(await page.isChecked('#uAuto'), true);
  await page.click('#sBack'); await page.waitForSelector('#hSet'); await settle();
  assert.equal(await page.locator('#hUpdate').count(), 0, 'a list that fails the signature check is ignored');
  await page.evaluate(files => { window.__kbTestFeedFiles = files; }, real);
  await page.click('#hSet'); await page.waitForSelector('#uOnline'); await moreUpdates(); await page.uncheck('#uAuto'); await page.check('#uAuto'); await settle();
  await page.click('#sBack'); await page.waitForSelector('#hUpdate');
  assert.match(await text('#hUpdate'), /Diwan-e-Hisaab 1\.0\.13 is available[\s\S]*42\.1 MiB[\s\S]*Android asks before installing/);
  await captureBoth('11-home-update-available');
  await page.click('#hUpdate'); await page.waitForSelector('#layer .sheet');
  assert.match(await text('#layer'), /Download Diwan-e-Hisaab 1\.0\.13\?[\s\S]*42\.1 MiB/, 'the download still asks first');
  await page.click('#layer [data-close]'); await settle();
  assert.match(await text('#uState'), /Version 1\.0\.13 is available/);
  await page.evaluate(() => { delete window.__kbTestFeedFiles; });
  await setFeed('');
  await page.click('#sBack'); await page.waitForSelector('#hSet'); await settle();
  assert.equal(await page.locator('#hUpdate').count(), 0, 'changing the address clears the notice');
});
await t('1.0.15 receipt reading: one message, Use these fills amount/date/Paid to/bill no, read once, unreadable photo is said plainly', async () => {
  const d = new Date(Date.now() - 2 * 86400000), dd = String(d.getDate()).padStart(2, '0'), mm = String(d.getMonth() + 1).padStart(2, '0'), yyyy = String(d.getFullYear());
  const rows = ['ITTEFAQ STEEL & CEMENT', 'Main Bazar, Lahore', 'Bill No: 4521', `Date: ${dd}/${mm}/${yyyy}`, 'Cement 50 bags @1250 62, 500', 'Sub Total 67,000', 'Discount 500', 'GRAND T0TAL Rs 66,500', 'Thank you'];
  await page.evaluate(words => { window.__kbTestOcrWords = words; window.__kbTestOcrCalls = 0; window.__kbTestOcrGate = new Promise(r => { window.__kbTestOcrGo = r; }); },
    rows.map((row, i) => ({ t: row, x: 10, y: 20 + i * 40, w: 300, h: 22 })));
  await page.locator('[data-l]').filter({ hasText: 'Sample Home' }).click(); await page.click('#lAdd'); await page.waitForSelector('#eSave');
  await page.fill('#d0', 'Steel and cement'); await page.fill('#a0', '60000');
  await page.click('#eCam'); await page.waitForSelector('#eThumbs .thumb');
  await page.waitForFunction(() => /Reading the receipt/.test(document.querySelector('#eOcr')?.innerText || ''));
  await page.evaluate(() => window.__kbTestOcrGo());
  await page.waitForFunction(() => /From the receipt/.test(document.querySelector('#eOcr')?.innerText || ''));
  const msg = await text('#eOcr');
  assert.match(msg, new RegExp(`From the receipt: Rs 66,500 · ${d.getDate()} ${'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[d.getMonth()]} ${yyyy} · ITTEFAQ STEEL & CEMENT · Bill 4521 \\(form has Rs 60,000\\)`));
  assert.equal(await page.locator('#eOcr .kb-assist').count(), 1, 'one message only');
  await captureBoth('12-entry-receipt-read');
  await page.click('[data-ocr="use"]'); await page.waitForFunction(() => /filled in/.test(document.querySelector('#eOcr')?.innerText || ''));
  assert.equal(await page.inputValue('#a0'), '66500'); assert.equal(await page.inputValue('#eDate'), `${yyyy}-${mm}-${dd}`);
  assert.equal(await page.inputValue('#ePaidTo'), 'ITTEFAQ STEEL & CEMENT'); assert.match(await page.inputValue('#n0'), /Bill no 4521/);
  await page.click('#eAddLine'); await settle(); await page.click('[data-rm="1"]'); await settle();
  assert.equal(await page.evaluate(() => window.__kbTestOcrCalls), 1, 'the same photo is read once, however often the form redraws');
  await page.click('[data-rf="0"]'); await settle();
  assert.equal((await text('#eOcr')).trim(), '', 'removing the photo removes its message');
  await page.evaluate(() => { delete window.__kbTestOcrWords; window.__kbTestOcrGate = null; });
  await page.click('#eCam'); await page.waitForFunction(() => /could not be read/.test(document.querySelector('#eOcr')?.innerText || ''));
  assert.match(await text('#eOcr'), /The receipt will still be attached/);
  await page.click('[data-ocr="x"]'); await settle(); assert.equal((await text('#eOcr')).trim(), '');
  await page.click('#eBack'); await page.click('#cfYes'); await page.waitForSelector('#lAdd');
  await page.click('#lBack'); await page.waitForSelector('#hSet');
});
await t('1.0.22 Books Assistant on the phone: words and a bill photo become phone entries, undo while offline, answers, the computer picks them up', async () => {
  const send = async words => { await page.fill('#aText', words); await page.click('#aForm button[type=submit]'); await settle(); };
  await page.click('#hAssistant'); await page.waitForSelector('#aText');
  assert.match(await text(), /Books Assistant · Sample Plot 883/);
  await offline(true);
  await send('mistri ko 23750 diye');
  await page.waitForSelector('[data-opt][data-value="Foundation|Raft"]');
  assert.equal(await page.locator('#aSave').isDisabled(), true, 'nothing can be saved while a question is open');
  await page.click('[data-opt][data-value="Foundation|Raft"]'); await page.waitForSelector('#aSave:not([disabled])');
  assert.match(await text(), /Mistri: Rs 23,750 — Raft/);
  await captureBoth('assistant-draft');
  await page.click('#aSave'); await page.waitForSelector('#aUndo');
  await send('abhi wala save wapas karo');
  await page.waitForSelector('#cfYes'); assert.match(await text('#layer'), /Mistri: Rs 23,750 — Raft/);
  await page.click('#cfYes'); await page.waitForFunction(() => /Wapas ho gaya/.test(document.querySelector('#aChat')?.innerText || ''));
  assert.equal(await page.locator('#aUndo').count(), 0);
  await offline(false);
  await send('raft pe mistri ko 23750 diye'); await page.waitForSelector('#aSave:not([disabled])'); await page.click('#aSave'); await settle();
  await page.evaluate(rows => { window.__kbTestOcrWords = rows; window.__kbTestOcrGate = null; },
    ['ABC Cement Traders', 'Bill No 4471', 'Cement 40 bags 1460 58400', 'Total 58400'].map((t, i) => ({ t, x: 10, y: 20 + i * 40, w: 300, h: 22 })));
  await page.click('#aBill'); await page.waitForFunction(() => /Cement 40 bori — Rs 58,400/.test(document.querySelector('#app')?.innerText || ''));
  assert.match(await text('#aChat'), /Bill parha: ABC Cement Traders, bill 4471/);
  await page.click('#aSave'); await settle(); await page.evaluate(() => { delete window.__kbTestOcrWords; });
  await send('kul kharcha kitna hua?'); assert.match(await text('#aChat'), /Kul kharcha Rs [\d,]+ \(\d+ entries\)/);
  await send('bought 10 bags cement at 1450'); assert.match(await text(), /Purchase: Cement 10 bags — Rs 14,500[\s\S]*Looks right, save/);
  await page.setViewportSize({ width: 320, height: 700 }); await settle();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, 'nothing runs off a 320 px screen');
  await page.setViewportSize({ width: 392, height: 850 });
  await page.click('#aClear'); await settle();
  await page.click('#aBack'); await page.waitForSelector('#lAdd'); await page.click('#syncBtn'); await upToDate();
  const rows = (await pc('GET', '/api/ledger/' + plot)).items;
  assert.equal(rows.filter(r => r.description === 'Mistri — Raft').length, 1, 'the undone entry never reached the computer');
  const bill = rows.filter(r => r.description === 'Cement 40 bag @1460' && r.amount === 58400);
  assert.equal(bill.length, 1); assert.equal((await pc('GET', '/api/expense/' + bill[0].id + '/attachments')).items.length, 1, 'the bill photo is attached');
  const gaps = (await pc('GET', '/api/saathi/gaps?ledger=' + plot)).gaps;
  const link = gaps.find(g => g.kind === 'link');
  assert.ok(link && link.fix[0].rows.some(r => r.substage === 'Raft'), 'the computer’s Assistant reads the stage from the phone entry');
  assert.ok(gaps.some(g => g.kind === 'stock' && /Cement/.test(g.text)), 'and offers to bring the cement into stock');
  await page.click('#lBack'); await page.waitForSelector('#hSet');
});
await t('1.0.24 My Pages: the computer’s pages arrive with sync, the phone makes and keeps its own pages offline, no entry changes', async () => {
  const save = async (words, ledger) => { const r = await pc('POST', '/api/pages/preview', { text: words, ledger }); return pc('POST', '/api/pages/save', { spec: r.spec }); };
  const stage = await save('cement ka stage-wise hisaab', plot), month = await save('har mahine ka kharcha', plot);
  assert.ok(stage.id && month.id, 'the computer saved both pages');
  const before = JSON.stringify((await pc('GET', '/api/ledger/' + plot)).items);
  await page.click('#syncBtn'); await upToDate();
  await page.click('#hPages'); await page.waitForSelector('#pgText');
  await page.waitForFunction(t => (document.querySelector('#app')?.innerText || '').includes(t), month.title, { timeout: 20000 });
  assert.match(await text(), /From the computer/i);
  await page.click(`[data-page="${month.id}"]`); await page.waitForSelector('.mp-page');
  assert.match(await text(), /worked out on this phone/);
  assert.ok(await page.locator('.mp-bar-row').count() >= 1, 'a bar for each month');
  await page.click('#pgBack'); await page.waitForSelector('#pgText');
  await page.click(`[data-page="${stage.id}"]`); await page.waitForSelector('.mp-page');
  assert.match(await text(), /computer figures from/);
  assert.match(await text(), /Change or remove this page in My Pages on the computer/);
  await page.click('#pgBack'); await page.waitForSelector('#pgText');
  await offline(true);
  await page.fill('#pgText', 'is mahine ka kharcha category wise'); await page.click('#pgForm button[type=submit]');
  await page.waitForSelector('.mp-page'); assert.match(await text('.mp-page'), /Kharcha · category-wise · is mahine[\s\S]*Total/);
  await captureBoth('my-pages-draft');
  await page.setViewportSize({ width: 320, height: 700 }); await settle();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, 'nothing runs off a 320 px screen');
  await page.setViewportSize({ width: 392, height: 850 });
  await page.click('#pgSave'); await page.waitForSelector('#pgRemove');
  await page.click('#pgBack'); await page.waitForSelector('#pgText'); assert.match(await text(), /On this phone[\s\S]*Kharcha · category-wise · is mahine/i);
  await page.click('[data-from="phone"]'); await page.waitForSelector('#pgRemove'); await page.click('#pgRemove');
  await page.waitForSelector('#cfYes'); await page.click('#cfYes'); await page.waitForSelector('#pgText');
  assert.doesNotMatch(await text(), /On this phone/i);
  await offline(false);
  await page.click('#pgBack'); await page.waitForSelector('#hSet');
  assert.equal(JSON.stringify((await pc('GET', '/api/ledger/' + plot)).items), before, 'pages never change an entry');
  for (const id of [stage.id, month.id]) await pc('POST', '/api/pages/remove', { id });
});
await t('1.0.25 receipts on a computer entry are sent; Needs attention shows each refused receipt with its reason, Send again works', async () => {
  const id = (await pc('POST', '/api/expenses', { ledger_id: plot, date: '2026-11-20', description: 'Desk possession fee', amount: 75000 })).id;
  await page.click('#syncBtn'); await upToDate();
  await page.locator('[data-l]').filter({ hasText: 'Sample Plot 883' }).click(); await page.waitForSelector('#lList');
  await page.click(`#lList [data-e="${id}"]`); await page.waitForSelector('#dAddPhoto');
  await page.evaluate(() => { window.__kbTestPhotoGate = null; });
  await page.click('#dAddPhoto'); await page.waitForFunction(() => !document.querySelector('#layer').firstChild);
  const filesSynced = async (want) => { for (let i = 0; i < 80; i++) { const st = await page.evaluate(async id => (await window.__kbTest.store.filesFor(id)).map(f => f.status), id);
    if (st.length >= want && st.every(x => x === 'synced')) return; await page.waitForTimeout(250); } throw new Error('receipts not synced'); };
  await filesSynced(1);
  const att = async () => (await pc('GET', '/api/expense/' + id + '/attachments')).items.length;
  assert.equal(await att(), 1, 'the computer took the phone receipt on its own entry');
  // A receipt an older computer refused: the bar offers Review, the screen says why, Send again sends it.
  await offline(true);
  await page.click(`#lList [data-e="${id}"]`); await page.waitForSelector('#dAddPhoto'); await page.click('#dAddPhoto');
  await page.waitForFunction(() => !document.querySelector('#layer').firstChild);
  await page.evaluate(async id => { const f = (await window.__kbTest.store.filesFor(id)).find(x => x.status !== 'synced');
    await window.__kbTest.store.db.run("UPDATE files SET status='failed', error='Test refusal reason' WHERE id=?", [f.id]); }, id);
  await page.click(`#lList [data-e="${id}"]`); await page.waitForSelector('[data-file-retry]');
  assert.match(await text('#layer'), /was not taken by the computer:[\s\S]*Test refusal reason/);
  await page.click('#layer [data-close]'); await page.waitForFunction(() => !document.querySelector('#layer').firstChild);
  await page.click('#lBack'); await page.waitForSelector('#hSet'); await page.evaluate(() => window.__kbTest.render()); await page.waitForSelector('#attBtn');
  await page.click('#attBtn'); await page.waitForSelector('[data-att-retry]');
  assert.match(await text(), /Needs attention[\s\S]*Receipts[\s\S]*Desk possession fee[\s\S]*Test refusal reason/i);
  await captureBoth('needs-attention');
  await page.setViewportSize({ width: 320, height: 700 }); await settle();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, 'nothing runs off a 320 px screen');
  await page.setViewportSize({ width: 392, height: 850 });
  await offline(false);
  await page.click('[data-att-retry]');
  await page.waitForFunction(() => /Nothing needs attention/.test(document.querySelector('#app')?.innerText || ''), null, { timeout: 20000 });
  await filesSynced(2);
  assert.equal(await att(), 2, 'sent again and taken');
  await page.click('#atBack'); await page.waitForSelector('#hSet');
});
await t('Stage Hisaab: each stage cost, material on site and budget from the computer, opened from Home and from the Plot register', async () => {
  const route = '/api/construction-stock?ledger=' + plot;
  const op = () => crypto.randomUUID().replace(/-/g, '');
  const cement = { item: 'Cement', unit: 'bags' };
  const ordered = await pc('POST', route, { operation: op(), kind: 'order', date: '2026-11-01', ...cement, quantity: 50, received: 50, cost: 70000 });
  assert.ok(ordered.stock, JSON.stringify(ordered).slice(0, 200));
  const issue = { ...cement, kind: 'issue', date: '2026-11-05', quantity: 20, stage: 'Foundation', substage: 'Raft' };
  const preview = await pc('POST', route.replace('?', '/preview?'), issue);
  assert.ok(preview.parts, JSON.stringify(preview).slice(0, 200));
  await pc('POST', route, { ...issue, operation: op(), confirmed_parts: preview.parts });
  const set = await pc('PUT', '/api/plot-budget?ledger=' + plot, { scope: 'project', target: 10000000 });
  assert.ok(set.target === 10000000, JSON.stringify(set).slice(0, 200));
  await pc('PUT', '/api/plot-budget?ledger=' + plot, { phase: 'Material', budget: 1000 });
  await page.click('#syncBtn'); await upToDate();
  await page.click('#hStages'); await page.waitForSelector('#iRefresh'); await page.click('#iRefresh');
  await page.waitForFunction(() => /Raft/.test(document.querySelector('#app')?.innerText || ''), null, { timeout: 20000 }); await settle();
  const body = await text();
  assert.match(body, /Stage Hisaab[\s\S]*Sample Plot 883[\s\S]*FOUNDATION[\s\S]*Raft[\s\S]*Stock issued[\s\S]*Cement 20 bags/i);
  assert.match(await text('#sgBudget'), /Plot budget[\s\S]*% used[\s\S]*left/);
  assert.match(await text('#sgHeads'), /Material[\s\S]*Over/);
  assert.match(await text('#sgStock'), /Cement[\s\S]*30 bags/);
  await captureBoth('stage-hisaab');
  await page.setViewportSize({ width: 320, height: 700 }); await settle();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, 'nothing runs off a 320 px screen');
  await page.setViewportSize({ width: 392, height: 850 });
  // Offline: the saved copy still shows, marked as possibly outdated.
  await offline(true);
  await page.click('#iRefresh'); await page.waitForSelector('#iStale'); assert.match(await text(), /Raft/);
  await offline(false);
  await page.click('#iBack'); await page.waitForSelector('#hSet');
  await page.locator('[data-l]').filter({ hasText: 'Sample Plot 883' }).click(); await page.waitForSelector('#lStages');
  await page.click('#lStages'); await page.waitForSelector('#iRefresh'); assert.match(await text(), /Raft/);
  await page.click('#iBack'); await page.waitForSelector('#hSet');
});
await t('2.9.x: weekly report from the computer, budget alert on Home, and Send (WhatsApp) makes a PDF', async () => {
  const monday = (() => { const d = new Date(); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; })();   // local date, not UTC
  await pc('POST', '/api/expenses', { ledger_id: plot, date: monday, description: 'Weekly test bricks', amount: 12345, category: 'Material' });
  const set = await pc('PUT', '/api/plot-budget?ledger=' + plot, { phase: 'Material', budget: 1000 });
  assert.ok(set.items, JSON.stringify(set).slice(0, 200));
  await page.click('#syncBtn'); await upToDate();
  // the snapshots refresh after a sync; open each once so the saved copy is current
  await page.click('#hWeekly'); await page.waitForSelector('#iRefresh'); await page.click('#iRefresh');
  await page.waitForFunction(() => /12,345/.test(document.querySelector('#app')?.innerText || ''), null, { timeout: 20000 });   // Plot entries get a voucher by themselves, so the spend is what shows await settle();
  assert.match(await text(), /Weekly report[\s\S]*Sample Plot 883[\s\S]*Weekly test bricks[\s\S]*12,345/i);
  await captureBoth('weekly-report');
  await page.setViewportSize({ width: 320, height: 700 }); await settle();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, 'nothing runs off a 320 px screen');
  await page.setViewportSize({ width: 392, height: 850 });
  await page.click('#wkPrev'); await page.waitForSelector('#wkNext'); await page.click('#wkNext'); await page.waitForSelector('#wkPrev');
  await page.click('#iBack'); await page.waitForSelector('#hSet');
  await page.click('#hStages'); await page.waitForSelector('#iRefresh'); await page.click('#iRefresh'); await settle();
  await page.click('#iBack'); await page.waitForSelector('#hAlerts');
  assert.match(await text('#hAlerts'), /Budget alert[\s\S]*Over \d+%[\s\S]*Material · Sample Plot 883/);
  await page.click('#hAlerts'); await page.waitForSelector('#sgHeads');
  await page.click('#iBack'); await page.waitForSelector('#hSet');
  // Send (WhatsApp): the register list as a PDF through the share menu
  await page.evaluate(() => { window.__kbShared = []; });
  await page.locator('[data-l]').filter({ hasText: 'Sample Plot 883' }).click(); await page.waitForSelector('#lShare');
  await page.click('#lShare');
  await page.waitForFunction(() => (window.__kbShared || []).length === 1);
  const shared = await page.evaluate(() => window.__kbShared[0]);
  assert.equal(shared.mime, 'application/pdf');
  assert.equal(shared.head, '%PDF-1.4');
  assert.match(shared.name, /^Sample Plot 883 \d{4}-\d{2}-\d{2}\.pdf$/);
  assert.ok(shared.size > 500);
  await page.click('#lBack'); await page.waitForSelector('#hSet');
  // a rate page from the computer: monthly average rate per unit, and it goes out as a PDF the same way
  const prev = await pc('POST', '/api/pages/preview', { text: 'cement ka rate mahine-wise', ledger: plot });
  assert.equal(prev.spec.measure, 'rate');
  const rate = await pc('POST', '/api/pages/save', { spec: prev.spec });
  await page.click('#syncBtn'); await upToDate();
  await page.click('#hPages'); await page.waitForSelector('#pgText');
  await page.waitForSelector(`[data-page="${rate.id}"]`, { timeout: 20000 }); await page.click(`[data-page="${rate.id}"]`); await page.waitForSelector('.mp-page');
  assert.match(await text(), /Average rate[\s\S]*Rs [\d,.]+ per bag/i);
  await page.click('#pgShare');
  await page.waitForFunction(() => (window.__kbShared || []).length === 2);
  const pdf = await page.evaluate(() => window.__kbShared[1]);
  assert.equal(pdf.head, '%PDF-1.4'); assert.match(pdf.text, /per bag/);
  await page.click('#pgBack'); await page.waitForSelector('#pgText');
  await page.evaluate(() => window.__kbTest.go('home')); await page.waitForSelector('#hSet');
});
await t('no horizontal overflow on any main screen at phone width', async () => {
  for (const go of [null, '[data-l] >> nth=0', '#lAdd']) { if (go) { await page.click(go); await settle(); } assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false); }
});
await t('register search: exact amounts, formatted OR alternatives, dates and exact vouchers', async () => {
  const fixtures = [
    { description: 'Exact amount fixture', amount: 25000, voucher: 'V90', date: '2026-01-20' },
    { description: 'Reference 25000', amount: 2500, voucher: 'V900', date: '2026-01-21' },
    { description: 'Larger amount fixture', amount: 250000, voucher: 'V901', date: '2026-01-21' },
  ];
  for (const row of fixtures) assert.ok((await pc('POST', '/api/expenses', { ...row, ledger_id: plot })).id);
  const before = await pc('GET', '/api/ledger/' + plot);
  await page.click('#eBack');
  await page.waitForSelector('#lQ');
  await page.click('#syncBtn');
  await page.waitForFunction(() => document.querySelector('#lList')?.textContent.includes('Exact amount fixture'));
  await page.selectOption('#lOrder', 'amount');
  await page.selectOption('#lAdded', 'week');
  for (const [query, expected] of [
    ['25000', ['Exact amount fixture']],
    ['Rs. 25,000.00', ['Exact amount fixture']],
    ['25000.01', []],
    ['Reference 25000', ['Reference 25000']],
    ['25,000, larger amount fixture', ['Larger amount fixture', 'Exact amount fixture']],
    ['voucher:V90', ['Exact amount fixture']],
    ['voucher:V900', ['Reference 25000']],
    ['20/01/2026', ['Exact amount fixture']],
    ['2026-01-21', ['Larger amount fixture', 'Reference 25000']],
  ]) {
    await page.fill('#lQ', query);
    await page.waitForFunction(results => {
      const names = [...document.querySelectorAll('#lList [data-e] .m b')].map(el => el.textContent);
      return JSON.stringify(names) === JSON.stringify(results);
    }, expected, { timeout: 4000 }).catch(error => { throw new Error(`Search "${query}": ${error.message}`); });
  }
  assert.deepEqual(await pc('GET', '/api/ledger/' + plot), before);
});
await t('register search: leaving during typing keeps the next screen intact', async () => {
  await page.evaluate(() => {
    const search = document.querySelector('#lQ');
    search.value = 'unapplied register search';
    search.dispatchEvent(new Event('input', { bubbles: true }));
    document.querySelector('#lBack').click();
  });
  await page.waitForSelector('#hSet');
  await settle();
  assert.ok(await page.locator('#hSet').isVisible());
  await page.locator('[data-l]').filter({ hasText: 'Sample Home' }).click();
  await page.waitForSelector('#lQ');
  assert.equal(await page.inputValue('#lQ'), '');
});
await t('Add to Shared Bill from phone: picker, exact preview, no double count', async () => {
  const ids = [];
  for (const [d, a, v] of [['SB phone A', 15000, 'SBA'], ['SB phone B', 8500, 'SBB'], ['SB phone forgotten', 2750, 'SBC']])
    ids.push((await pc('POST', '/api/expenses', { ledger_id: plot, date: '2026-11-21', description: d, amount: a, voucher: v, category: 'Material', qty: 2 })).id);
  const gid = 'e'.repeat(32);
  const made = await pc('POST', '/api/purchase-group/from-existing', { id: gid, ledger_id: plot, expense_ids: ids.slice(0, 2), voucher: 'PHONE-SB' });
  assert.equal(made.group.id, gid, JSON.stringify(made));
  const fields = ['id', 'date', 'voucher', 'description', 'category', 'subcategory', 'qty', 'unit', 'rate', 'amount', 'direction', 'created_at', 'updated_at', 'rate_basis'];
  const shape = x => Object.fromEntries(fields.map(k => [k, x[k] ?? null]));
  const counts = async () => Object.fromEntries(await Promise.all(ids.map(async id => [id, (await pc('GET', `/api/expense/${id}/attachments`)).items.length])));
  const before = (await pc('GET', '/api/ledger/' + plot)).items.map(shape);
  const beforeCounts = await counts();
  await page.click('#lBack'); await page.waitForSelector('#hSet');
  await page.locator('[data-l]').filter({ hasText: 'Sample Plot 883' }).click(); await page.waitForSelector('#lAdd');
  await page.click('#syncBtn'); await upToDate();
  await page.locator('#lList [data-e]').filter({ hasText: 'SB phone forgotten' }).first().click();
  await page.waitForSelector('#dAddShared');
  await page.click('#dAddShared'); await page.waitForSelector('[data-g]');
  assert.match(await text('#layer'), /PHONE-SB/);
  await page.click('[data-g]'); await page.waitForSelector('#sbConfirm');
  const preview = await text('#layer');
  assert.match(preview, /Items after this change\s*3/);
  assert.match(preview, /Rs 26,250/);
  assert.match(preview, /no receipt yet/);
  assert.equal(await page.locator('.sb-item').count(), 3);
  await page.click('#sbConfirm');
  await page.waitForFunction(() => /Added to the shared bill/.test(document.querySelector('#toast')?.innerText || ''), null, { timeout: 20000 });
  const group = await pc('GET', '/api/purchase-group/' + gid);
  assert.equal(group.item_count, 3); assert.equal(group.total, 26250);
  assert.deepEqual(group.expense_ids, [...ids.slice(0, 2), ids[2]], 'original ids stay in order and only the new id is appended');
  assert.deepEqual((await pc('GET', '/api/ledger/' + plot)).items.map(shape), before, 'every recorded field is unchanged');
  assert.deepEqual(await counts(), beforeCounts, 'no receipt moved between entries');
});
await t('issue #79: read-only Mera Hisaab, Udhaar, Party Ledger and Project Summary from Windows facts', async () => {
  const rs = n => 'Rs ' + Math.round(Number(n) || 0).toLocaleString('en-PK');
  const op = () => randomUUID().replaceAll('-', '');
  if (await page.locator('#lBack').count()) { await page.click('#lBack'); await page.waitForSelector('#hSet'); }

  // Disposable books: one new plot, one expense, one supplier bill with a part payment.
  const insightLedger = (await pc('POST', '/api/ledgers', { name: 'Insights Demo Plot', type: 'plot', opening: 0 })).id;
  assert.ok((await pc('POST', '/api/expenses', { ledger_id: insightLedger, date: '2026-11-10', description: 'Demo timber', amount: 45000, voucher: 'V-INS-1', category: 'Material' })).id);
  const bill = await pc('POST', '/api/payables?ledger=' + insightLedger, {
    op_id: op(), party: 'Alam Timber', reference: 'BILL-79', description: 'Seasonal timber',
    invoice_date: '2026-11-11', amount: 30000,
  });
  assert.equal(bill.error, undefined, JSON.stringify(bill));
  const paid = await pc('POST', '/api/payables/settle?ledger=' + insightLedger, {
    op_id: op(), bill_id: bill.bill_id,
    expense: { date: '2026-11-12', description: 'Part payment to Alam Timber', amount: 12000, voucher: 'V-INS-2', category: 'Material' },
  });
  assert.equal(paid.error, undefined, JSON.stringify(paid));

  const before = await pc('GET', '/api/ledger/' + insightLedger);
  const summary = await pc('GET', '/api/accounting/summary');
  const bills = (await pc('GET', '/api/payables?ledger=' + insightLedger)).items;
  const project = await pc('GET', '/api/accounting/project-report?ledger=' + insightLedger + '&from=2026-11-01&to=2026-11-30');
  const outstanding = bills.filter(b => b.status === 'partial' || b.status === 'unpaid').reduce((sum, b) => sum + (b.outstanding || 0), 0);
  assert.equal(outstanding, 18000);

  await page.click('#syncBtn'); await upToDate();
  await page.waitForSelector('#qbInsightMenu');
  assert.deepEqual(await page.locator('#qbInsightMenu [data-go]').evaluateAll(els => els.map(e => e.dataset.go)), ['hisab', 'udhaar', 'party', 'projects', 'stages', 'weekly']);
  assert.match(await text('#qbInsightMenu'), /Mera Hisaab[\s\S]*Udhaar[\s\S]*Party Ledger[\s\S]*Project Summary/);
  await captureBoth('01-home-financial-views');

  const refreshCurrent = async expected => {
    await page.waitForSelector('#iRefresh'); await page.click('#iRefresh');
    if (expected) await page.waitForFunction(x => (document.querySelector('#app')?.innerText || '').includes(x), expected, { timeout: 20000 });
    await settle();
  };
  const open = async (name, expected) => {
    await page.click(`[data-go="${name}"]`);
    await page.waitForSelector('#iRefresh');
    await refreshCurrent(expected);
  };
  const noPostingControls = async () => {
    const labels = await page.locator('#app button:not([disabled])').evaluateAll(els => els.map(e => e.textContent.trim()));
    assert.ok(!labels.some(l => /\b(save|settle|post|pay now|edit|delete)\b/i.test(l)), 'read-only screens expose no posting controls: ' + labels.join(' | '));
  };

  await open('hisab', rs(summary.register_total));
  const hisabText = await text();
  assert.match(hisabText, /Mera Hisaab/);
  assert.match(hisabText, /Read-only Windows snapshot/);
  assert.match(hisabText, /Last synced/);
  assert.match(hisabText, /Windows data/);
  assert.match(hisabText, /cash \/ bank/i);
  assert.equal(await page.locator('#iFresh').count(), 1);
  await noPostingControls();
  await captureBoth('02-mera-hisab');
  await page.fill('#hFrom', '2026-11-01'); await page.fill('#hTo', '2026-11-30'); await page.click('#hApply');
  // The filter itself must fetch the period snapshot from Windows; no manual Refresh here.
  await page.waitForFunction(() => document.querySelector('#hFrom')?.value === '2026-11-01'
    && /Windows period report/.test(document.querySelector('#app')?.innerText || ''), null, { timeout: 20000 });
  assert.ok((await text()).includes(rs(project.totals.expenses)));
  await captureBoth('03-mera-hisab-period');
  await page.click('#iBack'); await page.waitForSelector('#hSet');

  await open('udhaar', rs(outstanding));
  const udhaarText = await text();
  for (const part of ['Alam Timber', 'BILL-79', rs(30000), rs(12000), rs(18000)]) assert.ok(udhaarText.includes(part), part);
  assert.match(udhaarText, /partial/i);
  await noPostingControls();
  await captureBoth('04-udhaar');
  await page.click('#iBack'); await page.waitForSelector('#hSet');

  await page.click('[data-go="party"]');
  await refreshCurrent('Alam Timber');
  await page.fill('#pSearch', 'Alam'); await settle();
  assert.equal(await page.locator('#pList [data-party]').count(), 1, 'supplier search filters the list');
  await page.fill('#pSearch', ''); await settle();
  await captureBoth('05-party-ledger-list');
  await page.locator('#pList [data-party]').first().click();
  await page.waitForSelector('#pQ');
  await page.waitForFunction(() => /BILL-79/.test(document.querySelector('#app')?.innerText || ''), null, { timeout: 20000 });
  const ledgerText = await text();
  for (const part of ['Alam Timber', 'BILL-79', 'running']) assert.ok(ledgerText.toLowerCase().includes(part.toLowerCase()), part);
  assert.ok((await page.locator('#pRows .item').count()) >= 2, 'bill and payment rows are both present');
  await page.fill('#pQ', 'BILL-79'); await settle();
  assert.equal(await page.locator('#pRows .item').count(), 1, 'voucher search narrows the history');
  await page.fill('#pQ', ''); await settle();
  await page.selectOption('#pKind', 'bill'); await settle();
  assert.equal(await page.locator('#pRows .item').count(), 1, 'type filter narrows the history');
  await page.selectOption('#pKind', ''); await settle();
  await noPostingControls();
  await captureBoth('06-party-ledger-detail');
  await page.click('#iBack'); await page.waitForSelector('#hSet');

  await open('projects', rs(project.totals.expenses));
  const projectsText = await text();
  assert.match(projectsText, /Project Summary/);
  assert.match(projectsText, /insights demo plot/i);
  assert.match(projectsText, /Expenses/);
  await noPostingControls();
  await captureBoth('07-project-summary');
  await page.fill('#jFrom', '2026-11-01'); await page.fill('#jTo', '2026-11-30'); await page.click('#jApply');
  await page.waitForFunction(() => document.querySelector('#jFrom')?.value === '2026-11-01'
    && /insights demo plot/i.test(document.querySelector('#app')?.innerText || ''), null, { timeout: 20000 });
  assert.ok((await text()).includes(rs(project.totals.expenses)));
  await captureBoth('08-project-summary-period');

  await offline(true);
  await page.click('#iRefresh');
  await page.waitForSelector('#iStale');
  assert.match(await text('#iStale'), /Offline/);
  // UX review 2026-12-05: a render started by the sync bar used to paint the older cached copy over the
  // Refresh result and hide this notice. A failed sync while offline must leave it in place.
  await page.click('#syncBtn');
  await page.waitForFunction(() => /Computer unavailable/.test(document.querySelector('#syncBar')?.innerText || ''), null, { timeout: 90000 });
  await settle();
  assert.match(await text('#iStale'), /Offline/, 'the Offline notice stays after the sync bar changes');
  assert.ok((await text()).includes(rs(project.totals.expenses)), 'last verified Windows figures stay visible offline');
  await captureBoth('09-projects-offline-stale');
  await offline(false);
  await page.click('#iRefresh');
  await page.waitForSelector('#iFresh', { timeout: 20000 });
  await page.click('#syncBtn'); await upToDate();   // leave the phone synced for the next test

  assert.deepEqual(await pc('GET', '/api/ledger/' + insightLedger), before, 'read-only views never changed Windows records');
});

await t('2.9.2 Roman Urdu: every screen without English, the owner data untouched', async () => {
  // the preview keeps its books in memory, so the switch is made live here; on the phone Settings saves it and reloads
  await page.evaluate(() => { window.__kbTest.lang.start('ur'); window.__kbTest.go('home'); }); await page.waitForSelector('#hSet');
  assert.equal(await page.evaluate(() => window.__kbTest.lang.language()), 'ur');
  const plotId = await page.evaluate(async () => (await window.__kbTest.store.ledgers()).find(l => l.type === 'plot')?.id);
  for (const [name, p] of [['home', {}], ['ledger', { id: plotId }], ['entry', { ledger: plotId }], ['settings', {}], ['hisab', {}], ['udhaar', {}], ['party', {}],
                           ['projects', {}], ['stages', { plot: plotId }], ['weekly', {}], ['assistant', { id: plotId }], ['pages', {}], ['attention', {}]]) {
    await page.evaluate(([n, q]) => window.__kbTest.go(n, q), [name, p]); await page.waitForTimeout(700);
  }
  await page.evaluate(() => window.__kbTest.go('home')); await page.waitForSelector('#hSet');
  assert.match(await text(), /Sample Plot 883/, 'register names stay as typed');
  // fixture names made by earlier tests and seeded categories are data, like the owner's own words
  const DATA = /Sample [A-Z][\w ]*|Alam Timber|Demo timber|Seasonal timber|Insights Demo Plot|SB phone \w+|\bSB[ABC]\b|Usama-Taj|\w+ amount fixture|Offline fixed|Weekly test bricks|Return of bags|Desk possession fee|Cartage|Mistri — Raft|Diesel \d+ ltr @\d+|Stage: .*|Hisaab Saathi:.*|Bill no|BILL-\d+|V-INS-\d+|Part payment to|Government Fees|Professional Fees|Excavation|Groceries|Machinery|Registry|Commission|Security|Utilities|Office|Water|Home|Bricks|Steel|Cement[\w ]*|Material|Labour|Transport|Miscellaneous|Rs [\d,]+|\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*( \d{4})?|(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}/g;
  const left = (await page.evaluate(() => window.__kbTest.lang.missing())).filter(s => /[A-Za-z]{2}/.test(s.replace(DATA, '')));
  if (process.env.KB_I18N_HARVEST) { (await import('node:fs')).writeFileSync(process.env.KB_I18N_HARVEST, JSON.stringify(left, null, 1)); console.log('HARVEST ' + left.length); }
  else assert.deepEqual(left, [], 'English left on Roman Urdu phone screens');
  // Settings shows the switch, the PDF a phone sends carries Roman Urdu labels
  await page.evaluate(() => window.__kbTest.go('settings')); await page.waitForSelector('[data-ui-lang="en"]');
  assert.equal(await page.locator('[data-ui-lang="ur"]').isDisabled(), false);
});

console.log(failed ? '\nSTOPPED AT FIRST FAILURE' + (errors.length ? '\n  script errors: ' + errors.join(' | ') : '') : `\nALL ${n} PASSED`);
await browser.close(); srv.stdin.write('quit\n'); srv.stdin.end(); prev.kill(); setTimeout(() => { try { srv.kill(); } catch (e) {} process.exit(failed ? 1 : 0); }, 400);
