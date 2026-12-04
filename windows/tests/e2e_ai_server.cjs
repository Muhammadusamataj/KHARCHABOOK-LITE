'use strict';
// Settings > AI > "Your own AI server" (Ollama over Tailscale, owner-approved 2026-12-04). A small local server stands in
// for Ollama. Checks: Find models fills the list, Test and use turns it on with one status line, the Ask box answers
// from the server (and says so), an internet address is refused with one message, Stop using, and a server that is
// off gives one plain note with the built-in guide. Light, dark and a 480 px window.
// 2026-12-04: routine questions (a general answer when no entries match, "why" questions explained from Ask's exact
// figures, only after Enter), Right / Wrong with the right answer written in, and the "Teach your AI server" group.
const assert = require('node:assert/strict');
const path = require('node:path'), http = require('node:http');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };

const bodies = [];
const words = ['An advance ', 'is money paid ', 'before the work. ', 'Link it to the contractor ', 'in Contractor Agreements. ', 'It shows what is left. '];
const ollama = http.createServer((req, res) => {
  if (req.method === 'GET' && req.url === '/v1/models') { res.writeHead(200, {'Content-Type': 'application/json'}); return res.end(JSON.stringify({object: 'list', data: [{id: 'qwen2.5:7b'}, {id: 'llama3.2:3b'}]})); }
  if (req.method === 'POST' && req.url === '/v1/chat/completions') {
    let b = ''; req.on('data', c => b += c); req.on('end', () => {
      const body = JSON.parse(b); bodies.push(body);
      res.writeHead(200, {'Content-Type': 'text/event-stream'});
      let i = 0; const n = Math.min(body.max_tokens || 99, words.length);
      const step = () => { if (i >= n) { res.write('data: [DONE]\n\n'); return res.end(); } res.write('data: ' + JSON.stringify({choices: [{index: 0, delta: {content: words[i++]}}]}) + '\n\n'); setTimeout(step, 20); };
      step();
    });
    return;
  }
  res.writeHead(404); res.end();
});

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const plot = (await api('ledgers', {name: 'Plot 883', type: 'plot', opening: 0})).id;
  await api('expenses', {ledger_id: plot, date: '2026-11-01', description: 'Steel 2 ton', amount: 245000, category: 'Material'});
  await new Promise(r => ollama.listen(0, '127.0.0.1', r));
  const addr = `127.0.0.1:${ollama.address().port}`;
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1280, height: 900}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    await page.goto(base + '/?view=settings&section=ai');
    await page.getByText('Your own AI server (optional)').waitFor();
    assert.ok(await page.locator('#aiSrvModel').isDisabled(), 'no model list before Find models');
    assert.ok(await page.locator('#aiSrvUse').isDisabled());

    // An internet address: one plain message, nothing saved.
    await page.locator('#aiSrvUrl').fill('8.8.8.8:11434'); await page.locator('#aiSrvFind').click();
    await page.locator('#toasts .toast').filter({hasText: 'on the internet'}).waitFor();
    assert.equal(await page.locator('#toasts .toast').count(), 1, 'one message');
    assert.deepEqual((await api('ai/status')).server, {});

    await page.locator('#aiSrvUrl').fill(addr); await page.locator('#aiSrvUrl').press('Enter');
    await page.waitForFunction(() => document.querySelectorAll('#aiSrvModel option').length === 2);
    assert.equal(await page.locator('#aiSrvUrl').inputValue(), 'http://' + addr, 'the address is shown in full');
    assert.equal(await page.locator('#aiSrvModel').inputValue(), 'llama3.2:3b');
    await page.locator('#aiSrvModel').selectOption('qwen2.5:7b');
    await page.locator('#aiSrvUse').click();
    await page.locator('#aiSrvState').filter({hasText: 'In use: qwen2.5:7b'}).waitFor();
    assert.equal(await page.locator('.ai-job').count(), 1, 'one status line');
    assert.match(await page.locator('#aiStatus').innerText(), /Ready\. Your AI server \(qwen2\.5:7b\) answers/);
    for (const scheme of ['light', 'dark']) { await page.emulateMedia({colorScheme: scheme}); await page.waitForTimeout(150); await page.screenshot({path: path.join(root, `ai-server-${scheme}.png`), animations: 'disabled', fullPage: true}); }
    await page.emulateMedia({colorScheme: 'light'});
    await page.setViewportSize({width: 480, height: 900}); await page.waitForTimeout(200);
    const over = await page.evaluate(() => [...document.querySelectorAll('#aiSrvUrl, #aiSrvFind, #aiSrvModel, #aiSrvUse')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.id));
    assert.deepEqual(over, [], 'nothing runs off a 480 px window');
    await page.screenshot({path: path.join(root, 'ai-server-480.png'), animations: 'disabled', fullPage: true});
    await page.setViewportSize({width: 1280, height: 900});

    // Ask box: the server answers, says so, and gets only the question and the help note.
    await page.goto(base + '/'); await page.locator('#askHomeQ').waitFor();
    await page.keyboard.press('Control+k'); const q = page.locator('#askQ'); await q.waitFor();
    await q.fill('advance kaise likhun');
    const box = page.locator('.ask-sheet .ask-answer');
    await box.getByText('Press Enter for a fuller answer from your AI server.').waitFor();
    await q.press('Enter');
    await box.getByText('AI guide · your AI server').waitFor();
    await page.waitForFunction(() => /before the work\./.test(document.querySelector('.ask-sheet .ask-ai-text')?.innerText || ''));
    assert.equal(await box.locator('.ask-ai').count(), 1, 'one answer');
    const sent = JSON.stringify(bodies.at(-1));
    assert.equal(bodies.at(-1).model, 'qwen2.5:7b');
    for (const s of ['245000', 'Steel', 'Plot 883']) assert.ok(!sent.includes(s), 'no entries are sent: ' + s);
    await page.screenshot({path: path.join(root, 'ask-ai-server-light.png'), animations: 'disabled'});
    assert.match(bodies.at(-1).messages[0].content, /KHARCHABOOK GUIDE[\s\S]*Advance to a contractor/, 'the server reads the matching part of the guide');

    // Right: saved once, shown once.
    await box.locator('[data-ai-rate="good"]').click();
    await box.getByText('Marked as right. Saved on this PC to teach the AI.').waitFor();
    assert.equal((await api('ai/status')).feedback.good, 1);

    // "Why" about spending: Ask's exact figures stay on top; after Enter the server explains them, and gets them.
    await q.fill('november kharcha zyada kyun');
    await box.getByText('Press Enter to have your AI server explain these figures.').waitFor();
    assert.equal(await box.locator('.ask-total').count(), 1, 'Ask’s total is shown');
    const before = bodies.length;
    await q.press('Enter');
    await box.getByText('AI explains these figures · your AI server').waitFor();
    await page.waitForFunction(() => /before the work\./.test(document.querySelector('.ask-sheet .ask-ai-text')?.innerText || ''));
    assert.equal(bodies.length, before + 1, 'one request');
    assert.match(bodies.at(-1).messages[0].content, /FACTS:[\s\S]*Rs 245,000/, 'the app’s figures go with a "why" question');
    assert.equal(await box.locator('.ask-ai').count(), 1, 'one AI answer');
    assert.equal(await box.locator('.ask-total').count(), 1, 'still one total, above it');
    assert.ok(await page.evaluate(() => { const t = document.querySelector('.ask-sheet .ask-total'), a = document.querySelector('.ask-sheet .ask-ai'); return t.getBoundingClientRect().top < a.getBoundingClientRect().top; }), 'figures first');

    // No entries match: typing shows only a hint; Enter gets one general answer (no "Ask the guide instead" button).
    const n = bodies.length;
    await q.fill('ghar ka rang kaun sa acha hai');
    await box.getByText('Press Enter to ask your AI server.').waitFor();
    await page.waitForTimeout(500); assert.equal(bodies.length, n, 'typing never asks the server');
    await q.press('Enter');
    await box.getByText('AI answer · your AI server').waitFor();
    await page.waitForFunction(() => /before the work\./.test(document.querySelector('.ask-sheet .ask-ai-text')?.innerText || ''));
    assert.equal(await box.locator('[data-ask-ai]').count(), 0);
    assert.match(await box.innerText(), /General advice\. Confirm rates/);
    // Wrong, with the right answer written in.
    await box.locator('[data-ai-rate="wrong"]').click();
    await box.locator('.ask-ai-fix textarea').fill('Light colours keep the house cool.');
    for (const scheme of ['light', 'dark']) { await page.emulateMedia({colorScheme: scheme}); await page.waitForTimeout(150); await page.screenshot({path: path.join(root, `ask-ai-rate-${scheme}.png`), animations: 'disabled'}); }
    await page.emulateMedia({colorScheme: 'light'});
    await box.locator('.ask-ai-fix button[type=submit]').click();
    await box.getByText('Marked as wrong. Saved on this PC to teach the AI.').waitFor();
    assert.equal(await box.locator('.ask-ai-rated').count(), 1, 'one confirmation');
    const fb = (await api('ai/status')).feedback;
    assert.deepEqual([fb.good, fb.wrong, fb.corrections], [1, 1, 1]);
    // The correction is shown to the AI for a similar question.
    const m = bodies.length;
    await q.fill('ghar ka rang kaun sa behtar hai'); await q.press('Enter');
    for (let i = 0; i < 100 && bodies.length === m; i++) await page.waitForTimeout(100);
    await page.waitForFunction(() => !document.querySelector('.ask-sheet .ask-ai-rated') && /before the work\./.test(document.querySelector('.ask-sheet .ask-ai-text')?.innerText || ''));
    assert.equal(bodies.length, m + 1, 'one request');
    assert.ok(bodies.at(-1).messages.some(m => m.role === 'assistant' && m.content === 'Light colours keep the house cool.'), 'the owner’s right answer is used as an example');
    await page.keyboard.press('Escape');

    // Settings shows what the AI has been taught.
    await page.goto(base + '/?view=settings&section=ai');
    await page.getByText('Teach your AI server').waitFor();
    assert.match(await page.locator('.qp-settings-main').innerText(), /1 right, 1 wrong \(1 with the right answer written in\)/);
    assert.equal(await page.locator('#aiNotesOpen').count(), 1);
    await page.screenshot({path: path.join(root, 'ai-teach-light.png'), animations: 'disabled', fullPage: true});
    await page.goto(base + '/'); await page.locator('#askHomeQ').waitFor();
    await page.keyboard.press('Control+k'); await q.waitFor();

    // Server off: one plain note, the built-in guide stays.
    await new Promise(r => { ollama.closeAllConnections(); ollama.close(r); });
    await q.fill('cash ya bank?'); await q.press('Enter');
    await box.getByText(/did not answer/).waitFor();
    assert.match(await box.innerText(), /Paid from[\s\S]*The built-in guide is shown instead/);
    assert.equal(await box.locator('.ask-ai').count(), 1, 'still one answer');
    await page.screenshot({path: path.join(root, 'ask-ai-server-off-light.png'), animations: 'disabled'});
    await page.keyboard.press('Escape');

    // Stop using: the PC goes back to the built-in guide; the address is kept.
    await page.goto(base + '/?view=settings&section=ai'); await page.locator('#aiSrvOff').click();
    await page.locator('#aiSrvState').filter({hasText: 'Off. Click Test and use'}).waitFor();
    assert.equal(await page.locator('#aiSrvUrl').inputValue(), 'http://' + addr);
    assert.equal((await api('ai/ask', {q: 'advance kaise likhun'})).model, null);
    assert.deepEqual(errors, []);
    console.log('PASS own AI server: find models, test and use, one status line, Ask answers from it, internet refused, off server, stop using');
  } finally { await browser.close(); ollama.close(); }
}
run().then(() => console.log('PASS ai server'), x => { console.error(x); process.exit(1); });
