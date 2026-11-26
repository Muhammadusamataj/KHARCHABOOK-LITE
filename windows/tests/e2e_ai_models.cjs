'use strict';
// Settings > AI assistant (AI Phase B). A temporary catalogue (KHARCHABOOK_AI_CATALOG) points at a small local file
// server, and the AI folder is a temporary folder: no real model, no real drive. Checks: this PC + recommendation,
// download asks first, ONE status line at a time, Stop keeps the partial file, Resume continues, ready file is never
// downloaded again, Delete only after confirmation.
const assert = require('node:assert/strict');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path'), http = require('node:http'), crypto = require('node:crypto');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR, catPath = process.env.KHARCHABOOK_AI_CATALOG;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root && catPath, 'needs the disposable runner with KHARCHABOOK_AI_CATALOG');
assert(process.env.QP_EXPECT_DB);
const api = async (r, b) => { const x = await fetch(base + '/api/' + r, {method: b === undefined ? 'GET' : 'POST', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: b === undefined ? undefined : JSON.stringify(b)}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };

const blob = crypto.randomBytes(12 * 1024 * 1024), hits = [];
const srv = http.createServer((req, res) => {           // slow on purpose so progress and Stop can be seen
  hits.push(req.headers.range || 'full');
  const start = req.headers.range ? Number(/bytes=(\d+)-/.exec(req.headers.range)[1]) : 0;
  res.writeHead(start ? 206 : 200, {'Content-Length': blob.length - start, ...(start ? {'Content-Range': `bytes ${start}-${blob.length - 1}/${blob.length}`} : {})});
  let at = start; const step = () => { if (at >= blob.length) return res.end(); const n = Math.min(256 * 1024, blob.length - at); res.write(blob.subarray(at, at + n)); at += n; setTimeout(step, 40); };
  req.on('close', () => { at = blob.length; }); step();
});

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  await new Promise(r => srv.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${srv.address().port}/small.gguf`, sha = crypto.createHash('sha256').update(blob).digest('hex');
  fs.writeFileSync(catPath, JSON.stringify({engine: {id: 'eng-test', name: 'AI engine', file: 'engine.zip', url: url + '.zip', size: 2000000, sha256: '0'.repeat(64), license: 'MIT'},
    models: [{id: 'small', name: 'Small', model: 'Test model', file: 'small.gguf', url, size: blob.length, sha256: sha, license: 'Apache-2.0', min_ram_gb: 1, about: 'Test file.'},
             {id: 'huge', name: 'Huge', model: 'Too big', file: 'huge.gguf', url: url + '.x', size: 3 * 1024 ** 3, sha256: '1'.repeat(64), license: 'MIT', min_ram_gb: 999}]}));
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'kb-ai-e2e-'));
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1280, height: 900}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    let maxJobs = 0; const watch = setInterval(async () => { try { maxJobs = Math.max(maxJobs, await page.locator('.ai-job').count()); } catch {} }, 100);
    await page.goto(base + '/?view=settings&section=ai');
    await page.getByText('Recommended for this PC').waitFor();
    assert.match(await page.locator('body').innerText(), /Suggested: .*KharchaBook AI/);
    assert.ok(await page.getByRole('button', {name: 'Use suggested'}).isVisible(), 'a suggested folder is offered (not used in this test)');
    await api('ai/folder', {path: folder, mode: 'new'});
    await page.reload(); await page.getByText(folder).waitFor();
    assert.match(await page.locator('body').innerText(), /needs 999 GB memory/);
    page.once('dialog', d => { assert.match(d.message(), /Download Small .* into /); d.accept(); });
    await page.locator('[data-ai-dl="small"]').click();
    await page.waitForFunction(() => /Downloading Small — \d+% \(\d+ MB of 12 MB\)/.test(document.querySelector('#aiStatus')?.innerText || ''));
    await page.screenshot({path: path.join(root, 'ai-downloading-light.png'), animations: 'disabled'});
    await page.waitForFunction(() => { const m = /(\d+)%/.exec(document.querySelector('#aiStatus')?.innerText || ''); return m && +m[1] >= 15; });
    await page.locator('#aiStatus [data-ai-stop]').click();
    await page.waitForFunction(() => /Stopped\. Downloads continue/.test(document.querySelector('#aiStatus')?.innerText || ''));
    assert.match(await page.locator('[data-ai-state="small"]').innerText(), /Paused at \d+ MB of 12 MB/);
    assert.ok(fs.existsSync(path.join(folder, 'small.gguf.part')), 'the partial file is kept');
    await page.getByRole('button', {name: 'Resume'}).click();
    await page.waitForFunction(() => /Ready — checked/.test(document.querySelector('[data-ai-state="small"]')?.innerText || ''), null, {timeout: 60000});
    assert.ok(hits.some(h => /^bytes=\d+-$/.test(h) && h !== 'bytes=0-'), 'Resume continued with a Range request: ' + hits.join(','));
    assert.ok(crypto.createHash('sha256').update(fs.readFileSync(path.join(folder, 'small.gguf'))).digest('hex') === sha);
    assert.equal(await page.locator('[data-ai-dl="small"]').count(), 0, 'a ready model has no Download button');
    for (const scheme of ['light', 'dark']) { await page.emulateMedia({colorScheme: scheme}); await page.waitForTimeout(150); await page.screenshot({path: path.join(root, `ai-ready-${scheme}.png`), animations: 'disabled', fullPage: true}); }
    await page.emulateMedia({colorScheme: 'light'});
    page.once('dialog', d => d.dismiss());
    await page.locator('[data-ai-del="small"]').click(); await page.waitForTimeout(300);
    assert.ok(fs.existsSync(path.join(folder, 'small.gguf')), 'Cancel on the question keeps the model');
    page.once('dialog', d => d.accept());
    await page.locator('[data-ai-del="small"]').click();
    await page.waitForFunction(() => /Not downloaded/.test(document.querySelector('[data-ai-state="small"]')?.innerText || ''));
    clearInterval(watch);
    assert.ok(maxJobs <= 1, 'never more than one status message at a time (saw ' + maxJobs + ')');
    assert.ok(fs.existsSync(path.join(folder, 'kharchabook-models.json')));
    assert.deepEqual(errors, []);
    console.log('PASS AI settings: PC check, ask-first download, one status line, Stop keeps partial, Resume continues, Delete asks');
  } finally { await browser.close(); srv.close(); fs.rmSync(folder, {recursive: true, force: true}); }
}
run().then(() => console.log('PASS ai models settings'), x => { console.error(x); process.exit(1); });
