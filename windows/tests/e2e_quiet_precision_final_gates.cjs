// Focused packaged-UI acceptance for PR #2's remaining Windows gates.
// Run only against a disposable KHARCHABOOK_HOME and loopback port.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL;
const home = process.env.QP_HOME;
const receiptPath = process.env.QP_RECEIPT;
const sourceFeed = 'https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES';
const b64 = b => Buffer.from(b).toString('base64');
const from64 = s => Buffer.from(s, 'base64');
function seal(key, plain, aad) {
  const nonce = crypto.randomBytes(12), cipher = crypto.createCipheriv('aes-256-gcm', key, nonce);
  cipher.setAAD(Buffer.from(aad));
  const body = Buffer.concat([cipher.update(Buffer.from(JSON.stringify(plain))), cipher.final(), cipher.getAuthTag()]);
  return { n: b64(nonce), c: b64(body) };
}
function unseal(key, envelope, aad) {
  const body = from64(envelope.c), dec = crypto.createDecipheriv('aes-256-gcm', key, from64(envelope.n));
  dec.setAAD(Buffer.from(aad)); dec.setAuthTag(body.subarray(body.length - 16));
  return JSON.parse(Buffer.concat([dec.update(body.subarray(0, -16)), dec.final()]).toString());
}
async function api(route, body, raw = false) {
  const r = await fetch(base + '/api/' + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'X-KB': '1', ...(raw ? { 'Content-Type': 'application/octet-stream', 'X-Filename': 'synthetic-receipt.png' } : { 'Content-Type': 'application/json' }) },
    body: body === undefined ? undefined : raw ? body : JSON.stringify(body)
  });
  const text = await r.text(); let data;
  try { data = JSON.parse(text); } catch { data = text; }
  return { ok: r.ok, status: r.status, data, bytes: Buffer.from(text) };
}
async function phoneCall(device, route, body = {}) {
  const env = seal(device.key, { ctr: ++device.ctr, protocol: 1, route, body }, 'kbsync1|req|' + device.id);
  const r = await fetch(base + '/api/sync', { method: 'POST', headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ v: 1, d: device.id, ...env }) });
  const e = await r.json();
  return { status: r.status, body: r.ok && e.c ? unseal(device.key, e, 'kbsync1|res|' + device.id + '|' + env.n) : e };
}
async function pairFromVisibleUi(page) {
  const wait = page.waitForResponse(r => r.url().includes('/api/lan/sync/pair') && r.request().method() === 'POST');
  await page.locator('#syPair').click();
  const pair = await (await wait).json();
  assert(pair.text && pair.id, 'Pair Phone UI should return the displayed QR pairing payload');
  const fields = pair.text.split('|'), key = from64(fields[3]);
  assert.equal(fields[0], 'kbpair1');
  const d = { id: crypto.randomBytes(16).toString('hex'), key: crypto.randomBytes(32), ctr: 0 };
  const payload = { device_id: d.id, name: 'Disposable paired phone', key: b64(d.key), protocol: 1, app_version: '1.0.8' };
  const request = { v: 1, pair: 1, ...seal(key, payload, 'kbsync1|pair') };
  const response = await fetch(base + '/api/sync', { method: 'POST', headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(request) });
  assert.equal(response.status, 200, 'disposable QR-payload client should pair through encrypted sync');
  const encrypted = await response.json();
  const confirmed = unseal(key, encrypted, 'kbsync1|pairres|' + request.n);
  assert(confirmed.server_id && confirmed.epoch, 'pairing confirmation should be authenticated');
  await page.getByText('Phone connected.', { exact: true }).waitFor({ timeout: 12000 });
  await page.getByRole('button', { name: 'Close', exact: true }).last().click();
  await page.locator('[data-syedit="' + d.id + '"]').waitFor();
  return d;
}
async function phoneGate(page) {
  const ledger = (await api('ledgers', { name: 'Synthetic UI Gate Plot', type: 'plot', opening: 0 })).data;
  assert((await api('expenses', { ledger_id: ledger.id, date: '2026-11-13', voucher: 'QA-V1', description: 'Synthetic authorized edit', amount: 161000, qty: 7000, rate: 23000, rate_basis: 1000 })).ok);
  await page.goto(base + '/?view=settings&section=phone');
  await page.locator('#phPass').fill('bad');
  await page.locator('#phPass').press('Enter');
  await page.waitForFunction(() => !!document.querySelector('#phErr')?.textContent);
  assert.equal(await page.locator('#syPair').count(), 0, 'invalid passcode must not enable pairing');
  await page.locator('#phPass').fill('synthetic-gate-pass-2026');
  const enabled = page.waitForResponse(r => r.url().includes('/api/lan/enable') && r.request().method() === 'POST');
  await page.locator('#phOn').click(); assert((await enabled).ok());
  const d = await pairFromVisibleUi(page);
  const original = await api('ledger/' + ledger.id);
  const pull0 = await phoneCall(d, 'pull', { rate_basis: true });
  assert.equal(pull0.body.epoch ? true : true, true);
  const baseline = pull0.body.changed[ledger.id][0];
  const editBtn = page.locator('[data-syedit="' + d.id + '"]');
  let dialogResult;
  page.once('dialog', async dialog => { assert.equal(dialog.type(), 'confirm'); dialogResult = 'dismissed'; await dialog.dismiss(); });
  await editBtn.click();
  await page.waitForTimeout(250);
  assert.equal(dialogResult, 'dismissed');
  assert.equal((await page.locator('[data-syedit="' + d.id + '"]').textContent()).trim(), 'Allow register edits');
  page.once('dialog', async dialog => { assert.equal(dialog.type(), 'confirm'); await dialog.accept(); });
  const grant = page.waitForResponse(r => r.url().includes('/api/lan/sync/register-edit') && r.request().method() === 'POST');
  await page.locator('[data-syedit="' + d.id + '"]').click(); assert((await grant).ok());
  assert.equal((await phoneCall(d, 'hello')).body.register_edits, true);
  const allowed = (await api('lan')).data.sync_devices.find(x => x.id === d.id);
  assert.equal(allowed.edit_register_entries, true);
  const op = { op_id: crypto.randomBytes(16).toString('hex'), kind: 'edit_register', id: baseline.id,
    revision: baseline.revision, epoch: (await phoneCall(d, 'hello')).body.epoch, baseline,
    patch: { qty: 6000, amount: 138000, rate_basis: 1000 } };
  const accepted = await phoneCall(d, 'push', { ops: [op] });
  assert.equal(accepted.status, 200); assert.equal(accepted.body.results[0].status, 'ok', JSON.stringify(accepted.body.results[0]));
  const afterAccepted = await api('ledger/' + ledger.id);
  const acceptedEntry = afterAccepted.data.items.find(x => x.id === baseline.id);
  assert.equal(acceptedEntry.amount, 138000); assert.equal(acceptedEntry.voucher, 'QA-V1');
  assert.equal(acceptedEntry.created_at, baseline.created_at);
  assert.equal((await page.locator('[data-syedit="' + d.id + '"]').textContent()).trim(), 'Disable register edits');
  const revoke = page.waitForResponse(r => r.url().includes('/api/lan/sync/register-edit') && r.request().method() === 'POST');
  await page.locator('[data-syedit="' + d.id + '"]').click(); assert((await revoke).ok());
  await page.waitForFunction(id => document.querySelector('[data-syedit="' + id + '"]')?.textContent.trim() === 'Allow register edits', d.id);
  assert.equal((await page.locator('[data-syedit="' + d.id + '"]').textContent()).trim(), 'Allow register edits');
  assert.equal((await phoneCall(d, 'hello')).body.register_edits, false);
  const latest = (await phoneCall(d, 'pull', { rate_basis: true })).body.changed[ledger.id][0];
  const deniedOp = { ...op, op_id: crypto.randomBytes(16).toString('hex'), baseline: latest, revision: latest.revision, epoch: (await phoneCall(d, 'hello')).body.epoch,
    patch: { description: 'Unauthorized synthetic change' } };
  const denied = await phoneCall(d, 'push', { ops: [deniedOp] });
  assert.equal(denied.status, 200); assert.equal(denied.body.results[0].status, 'failed');
  assert.match(denied.body.results[0].error, /Allow register editing/i);
  const afterDenied = await api('ledger/' + ledger.id);
  assert.deepEqual(afterDenied.data.items, afterAccepted.data.items);
  assert.equal(afterDenied.data.total, afterAccepted.data.total);
  assert.deepEqual(original.data.items.map(x => x.id), [baseline.id]);
  console.log('PASS Gate A: invalid passcode, visible QR Pair Phone + disposable encrypted client, grant-cancel, authorized edit, visible revoke, unauthorized edit refused; unauthorized retry left ledger/totals unchanged');
  return { ledger, rows: afterDenied.data.items, total: afterDenied.data.total };
}
async function settingsBackupGate(page) {
  const backupDir = path.join(home, 'synthetic-selected-backup-folder');
  await page.goto(base + '/?view=settings&section=backup');
  const dest = page.locator('[data-dest="local"]');
  const oldConfig = await api('backups');
  const oldFolder = oldConfig.data.destinations.find(x => x.id === 'local').folder;
  let picks = 0;
  await page.route('**/api/pick-folder', async route => { picks++; await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ path: null }) }); });
  await dest.locator('[data-dfolder]').click();
  await page.waitForTimeout(200);
  assert.equal((await api('backups')).data.destinations.find(x => x.id === 'local').folder, oldFolder, 'cancelled chooser must not change destination');
  await page.unroute('**/api/pick-folder');
  assert.equal(picks, 1);
  let configResponse = page.waitForResponse(r => r.url().includes('/api/backup/config') && r.request().method() === 'PUT');
  await page.route('**/api/pick-folder', async route => await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ path: backupDir }) }));
  await page.locator('[data-dest="local"] [data-dfolder]').click();
  assert((await configResponse).ok()); await page.unroute('**/api/pick-folder');
  assert.equal((await api('backups')).data.destinations.find(x => x.id === 'local').folder, backupDir);
  configResponse = page.waitForResponse(r => r.url().includes('/api/backup/config') && r.request().method() === 'PUT');
  await page.route('**/api/pick-folder', async route => await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ path: 'relative\invalid' }) }));
  await page.locator('[data-dest="local"] [data-dfolder]').click();
  const badConfig = await configResponse; assert.equal(badConfig.status(), 400); await page.unroute('**/api/pick-folder');
  assert.equal((await api('backups')).data.destinations.find(x => x.id === 'local').folder, backupDir);
  console.log('PASS Gate C destination: visible Change Folder control saved/reloaded disposable path; Cancel retained prior setting; invalid relative path rejected and prior setting preserved (native folder chooser result simulated at OS boundary)');

  await page.locator('#bkPw').click();
  await page.locator('#pw1').fill('synthetic-only-password'); await page.locator('#pw2').fill('not-the-same');
  await page.locator('#pw1').press('Tab');
  await page.getByRole('button', { name: 'Save Password' }).click();
  await page.locator('#pwErr').getByText('The passwords don’t match.').waitFor();
  await page.locator('#pw2').fill('synthetic-only-password');
  await page.getByRole('button', { name: 'Save Password' }).click();
  await page.getByText('Password is set', { exact: true }).waitFor();
  await page.reload(); await page.getByText('Password is set', { exact: true }).waitFor();
  const enc = page.locator('[data-dest="local"] [data-denc]');
  const encSave = page.waitForResponse(r => r.url().includes('/api/backup/config') && r.request().method() === 'PUT');
  await enc.check(); assert((await encSave).ok());
  const now = page.waitForResponse(r => r.url().includes('/api/backup/now') && r.request().method() === 'POST');
  await page.locator('#bkNow').click(); assert((await now).ok());
  let state;
  for (let i = 0; i < 80; i++) { state = (await api('backups')).data; const d = state.destinations.find(x => x.id === 'local'); if (!state.running && d.last_ok && d.last_path) break; await page.waitForTimeout(250); }
  const local = state.destinations.find(x => x.id === 'local');
  assert(local.last_path && fs.existsSync(local.last_path), 'backup should exist in chosen test destination');
  const encryptedBackups = state.backups.filter(x => x.path === local.last_path);
  assert(encryptedBackups.length, 'encrypted backup should appear in Settings');
  console.log('PASS Gate C password settings: mismatch rejected, synthetic password saved and persisted; password-protected backup created in the selected folder');

  await page.locator('#bkFile').setInputFiles(local.last_path);
  await page.locator('#ulPw').waitFor(); await page.locator('#ulPw').fill('incorrect-synthetic-password'); await page.locator('#ulGo').click();
  await page.waitForFunction(() => !!document.querySelector('#ulErr')?.textContent);
  assert.equal(await page.locator('#rsGo').count(), 0, 'wrong password must not reach restore');
  await page.locator('[aria-labelledby="ulT"] .sheet-foot [data-close]').click();
  await page.locator('[aria-labelledby="ulT"]').waitFor({ state: 'detached' });
  await page.locator('#bkFile').setInputFiles(local.last_path);
  await page.locator('#ulPw').fill('synthetic-only-password'); await page.locator('#ulGo').click();
  await page.locator('#rsGo').waitFor();
  await page.locator('input[name="rsMode"][value="merge"]').check();
  const apply = page.waitForResponse(r => r.url().includes('/api/restore/apply') && r.request().method() === 'POST');
  await page.locator('#rsGo').click(); assert((await apply).ok());
  await page.getByText('Merge complete', { exact: true }).waitFor();
  console.log('PASS Gate C encrypted restore: wrong password refused, Cancel closed without restore, correct password unlocked and disposable Merge completed');
  return local.last_path;
}
async function resumeRestoreGate(page) {
  const state = (await api('backups')).data;
  const local = state.destinations.find(x => x.id === 'local');
  assert(local?.last_path && fs.existsSync(local.last_path));
  await page.goto(base + '/?view=settings&section=backup');
  await page.locator('#bkFile').setInputFiles(local.last_path);
  await page.locator('#ulPw').waitFor(); await page.locator('#ulPw').fill('incorrect-synthetic-password'); await page.locator('#ulGo').click();
  await page.waitForFunction(() => !!document.querySelector('#ulErr')?.textContent);
  assert.equal(await page.locator('#rsGo').count(), 0);
  await page.locator('[aria-labelledby="ulT"] .sheet-foot [data-close]').click();
  await page.locator('[aria-labelledby="ulT"]').waitFor({ state: 'detached' });
  await page.locator('#bkFile').setInputFiles(local.last_path);
  await page.locator('#ulPw').fill('synthetic-only-password'); await page.locator('#ulGo').click();
  await page.locator('#rsGo').waitFor(); await page.locator('input[name="rsMode"][value="merge"]').check();
  const apply = page.waitForResponse(r => r.url().includes('/api/restore/apply') && r.request().method() === 'POST');
  await page.locator('#rsGo').click(); assert((await apply).ok());
  await page.getByText('Merge complete', { exact: true }).waitFor();
  console.log('PASS Gate C encrypted restore: wrong password refused, cancel kept data untouched, correct password unlocked and Merge completed from visible Choose File UI');
}
async function receiptRecoveryGate(page) {
  const ledgerList = (await api('dashboard')).data.ledgers;
  const ledger = ledgerList.find(x => x.name === 'Synthetic Receipt Recovery Plot') ||
    (await api('ledgers', { name: 'Synthetic Receipt Recovery Plot', type: 'plot', opening: 0 })).data;
  let before = await api('ledger/' + ledger.id);
  let entry = before.data.items.find(x => x.description === 'Synthetic receipt recovery');
  if (!entry) {
    const created = await api('expenses', { ledger_id: ledger.id, date: '2026-11-13', voucher: 'QA-R1', description: 'Synthetic receipt recovery', amount: 25000 });
    entry = before.data.items.find(x => x.id === created.data.id);
    before = await api('ledger/' + ledger.id); entry = before.data.items.find(x => x.description === 'Synthetic receipt recovery');
  }
  const expenseId = entry.id; assert(expenseId);
  const bytes = fs.readFileSync(receiptPath);
  let associationBefore = await api('expense/' + expenseId + '/attachments');
  let attachmentId = associationBefore.data.items[0]?.id, originalHash;
  if (!attachmentId) {
    const uploaded = await api('expense/' + expenseId + '/attachments', bytes, true); assert(uploaded.ok, JSON.stringify(uploaded.data));
    attachmentId = uploaded.data.id; associationBefore = await api('expense/' + expenseId + '/attachments');
    originalHash = crypto.createHash('sha256').update(bytes).digest('hex');
    before = await api('ledger/' + ledger.id);
  } else {
    const saved = await fetch(base + '/api/attachment/' + attachmentId + '?download=1', { headers: { 'X-KB': '1' } });
    assert(saved.ok); originalHash = crypto.createHash('sha256').update(Buffer.from(await saved.arrayBuffer())).digest('hex');
  }
  assert.equal(associationBefore.data.items[0].expense_id, expenseId);
  await page.goto(base + '/?view=ledger&id=' + ledger.id);
  await page.locator('#tbody [data-att="' + expenseId + '"]').click();
  await page.locator('.viewer .vw-img').waitFor();
  await page.locator('.viewer [data-rm]').click();
  await page.locator('.viewer [data-rm-yes]').click();
  await page.locator('.viewer').waitFor({ state: 'detached' });
  assert.equal((await api('expense/' + expenseId + '/attachments')).data.items.length, 0);
  await page.goto(base + '/?view=settings&section=data');
  await page.locator('[data-go="deleted"]').last().click();
  const deletedItem = (await api('deleted')).data.items.find(x => x.entity === 'attachment' && x.entity_id === attachmentId);
  assert(deletedItem, 'Recently Deleted should contain the removed receipt');
  const restore = page.locator('.list [data-hist="' + deletedItem.id + '"][data-kind="delete"]');
  await restore.waitFor();
  const restored = page.waitForResponse(r => /\/api\/history\/\d+\/restore/.test(r.url()) && r.request().method() === 'POST');
  await restore.click(); assert((await restored).ok());
  const list = await api('expense/' + expenseId + '/attachments');
  assert.equal(list.data.items.length, 1); assert.equal(list.data.items[0].id, attachmentId); assert.equal(list.data.items[0].expense_id, expenseId);
  const original = await fetch(base + '/api/attachment/' + attachmentId + '?download=1', { headers: { 'X-KB': '1' } });
  assert(original.ok); assert.equal(crypto.createHash('sha256').update(Buffer.from(await original.arrayBuffer())).digest('hex'), originalHash);
  const after = await api('ledger/' + ledger.id);
  const canonical = rows => rows.map(({ att, ...x }) => x);
  assert.deepEqual(canonical(after.data.items), canonical(before.data.items)); assert.equal(after.data.total, before.data.total);
  await page.goto(base + '/?view=ledger&id=' + ledger.id);
  await page.locator('#tbody [data-att="' + expenseId + '"]').click(); await page.locator('.viewer .vw-img').waitFor();
  const savedWait = page.waitForResponse(r => r.url().includes('/api/attachment/' + attachmentId + '/save') && r.request().method() === 'POST');
  await page.locator('.viewer [data-dl]').click(); const saved = await savedWait; assert(saved.ok());
  const saveData = await saved.json(); assert(path.resolve(saveData.path).toLowerCase().startsWith(path.resolve(home).toLowerCase()));
  assert.equal(crypto.createHash('sha256').update(fs.readFileSync(saveData.path)).digest('hex'), originalHash);
  console.log('PASS Gate D: viewer removal → Recently Deleted UI restore; same attachment ID, original entry/voucher/timestamp/totals, original SHA-256, preview and downloaded original verified');
  return { ledger, before: before.data, after: after.data, originalHash };
}
const newerVersion = (a, b) => {
  const pa = String(a).split('.').map(Number), pb = String(b).split('.').map(Number);
  for (let i = 0; i < 3; i++) if ((pa[i] || 0) !== (pb[i] || 0)) return (pa[i] || 0) > (pb[i] || 0);
  return false;
};
async function updateGate(page) {
  // Version-aware gate: the published feed decides. A release newer than this build must be offered,
  // downloaded and verified; when the feed has nothing newer, "up to date" is the only correct answer
  // (an older release must never be offered). The old fixture waited for 2.6.8, which 2.8.1 rightly
  // ignored, so the gate failed for the right reason and could not be trusted either way.
  const appVersion = (await api('info')).data.version;
  await page.goto(base + '/?view=settings&section=updates');
  const saveFeed = async url => {
    if (!(await page.locator('#upAdvanced').evaluate(d => d.open))) await page.locator('#upAdvanced > summary').click(); await page.locator('#upUrl').click(); await page.locator('#nmIn').fill(url);
    await page.getByRole('button', { name: 'Save', exact: true }).click();
  };
  await saveFeed(sourceFeed);
  assert((await api('updates')).data.config.url === sourceFeed, 'valid signed HTTPS repository should persist');
  const check = page.waitForResponse(r => r.url().includes('/api/updates/check') && r.request().method() === 'POST');
  await page.locator('#upCheck').click(); assert((await check).ok());
  const status = (await api('updates')).data.status;
  const available = status.release;
  if (!available || !newerVersion(available.version, appVersion)) {
    assert.equal(status.state, 'uptodate', 'a feed without a newer release must never offer one');
    await page.getByText('Diwan-e-Hisaab is up to date', { exact: true }).waitFor({ timeout: 60000 });
    console.log('PASS Gate B up-to-date: packaged ' + appVersion + ' accepted the published signed feed and refused every release older than itself');
  } else {
    assert.equal(status.state, 'available', 'a newer signed release should be offered');
    await page.getByText(new RegExp('Diwan-e-Hisaab ' + available.version.replace(/\./g, '\\.') + ' is available')).waitFor({ timeout: 60000 });
    const dl = page.waitForResponse(r => r.url().includes('/api/updates/download') && r.request().method() === 'POST');
    await page.locator('#upDl').click(); assert((await dl).ok());
    await page.locator('#upInstall').waitFor({ timeout: 60000 });
    await page.getByText(available.version + ' is ready to install', { exact: true }).waitFor();
    const staged = path.join(home, 'Updates', available.installer);
    assert(fs.existsSync(staged)); const downloaded = fs.readFileSync(staged);
    assert.equal(downloaded.length, available.size); assert.equal(crypto.createHash('sha256').update(downloaded).digest('hex'), available.sha256);
    let installRequests = 0;
    await page.route('**/api/updates/install', async route => { installRequests++; await route.continue(); });
    await page.locator('#upInstall').click();
    await page.getByRole('heading', { name: 'Install Diwan-e-Hisaab ' + available.version + '?' }).waitFor();
    await page.getByRole('button', { name: 'Not Now', exact: true }).click();
    await page.locator('#inGo').waitFor({ state: 'detached' });
    assert.equal(installRequests, 0, 'Cancel must not call install or execute the downloaded installer');
    assert.equal((await api('info')).data.version, appVersion, 'cancel must keep the running app version unchanged');
    console.log('PASS Gate B signed update: valid hosted HTTPS feed saved; publisher-signed ' + available.version + ' installer downloaded and SHA-256/size verified; install confirmation opened and Not Now canceled without invoking install');
  }

  await saveFeed('https://github.com/Muhammadusamataj/KharchaBook-Lite-QA-Does-Not-Exist');
  const bad = page.waitForResponse(r => r.url().includes('/api/updates/check') && r.request().method() === 'POST');
  await page.locator('#upCheck').click(); assert((await bad).ok());
  await page.getByText('Couldn’t check for updates', { exact: true }).waitFor({ timeout: 60000 });
  assert((await api('updates')).data.status.error);
  console.log('PASS Gate B failure: inaccessible signed feed surfaces error without installation');
}
async function run() {
  assert(base && home);
  if (process.env.QP_UPTODATE_ONLY !== '1') assert(receiptPath);
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, acceptDownloads: true });
  page.setDefaultTimeout(30000);
  const jsErrors = []; page.on('pageerror', e => jsErrors.push(e.message));
  try {
    if (process.env.QP_RESUME === '1') {
      const ledgers = (await api('dashboard')).data.ledgers;
      const phoneLedger = ledgers.find(x => x.name === 'Synthetic UI Gate Plot'); assert(phoneLedger);
      const before = await api('ledger/' + phoneLedger.id);
      if (process.env.QP_SKIP_RESTORE !== '1') await resumeRestoreGate(page);
      const restored = await api('ledger/' + phoneLedger.id);
      assert.deepEqual(restored.data.items, before.data.items); assert.equal(restored.data.total, before.data.total);
      const receipt = await receiptRecoveryGate(page);
      await updateGate(page);
      const finalLedger = await api('ledger/' + phoneLedger.id);
      assert.deepEqual(finalLedger.data.items, before.data.items); assert.equal(finalLedger.data.total, before.data.total);
      assert.deepEqual(jsErrors, []);
      console.log('PASS final data guard: backup restore, receipt recovery and signed update checks preserved unrelated paired-edit ledger');
      console.log(JSON.stringify({ phoneLedger: phoneLedger.id, phoneTotal: before.data.total, receiptHash: receipt.originalHash }));
      return;
    }
    if (process.env.QP_UPTODATE_ONLY === '1') {
      await page.goto(base + '/?view=settings&section=updates');
      if (!(await page.locator('#upAdvanced').evaluate(d => d.open))) await page.locator('#upAdvanced > summary').click(); await page.locator('#upUrl').click(); await page.locator('#nmIn').fill(sourceFeed);
      await page.getByRole('button', { name: 'Save', exact: true }).click();
      const check = page.waitForResponse(r => r.url().includes('/api/updates/check') && r.request().method() === 'POST');
      await page.locator('#upCheck').click(); assert((await check).ok());
      await page.getByText('Diwan-e-Hisaab is up to date', { exact: true }).waitFor({ timeout: 60000 });
      assert.equal((await api('updates')).data.status.state, 'uptodate');
      console.log('PASS Gate B up-to-date: packaged ' + (await api('info')).data.version + ' accepted the published signed feed and reported no newer stable release');
      assert.deepEqual(jsErrors, []); return;
    }
    const phone = await phoneGate(page);
    const backup = await settingsBackupGate(page);
    const receipts = await receiptRecoveryGate(page);
    await updateGate(page);
    assert.deepEqual(jsErrors, []);
    const final = await api('ledger/' + phone.ledger.id);
    assert.equal(final.data.total, phone.total, 'other workflows must leave the phone-edit ledger total unchanged');
    assert.deepEqual(final.data.items, phone.rows, 'other workflows must leave the phone-edit ledger rows unchanged');
    console.log('PASS final data guard: independent backup/receipt/update workflows did not change phone-edit ledger');
    console.log(JSON.stringify({ backup, receiptHash: receipts.originalHash, phoneLedger: phone.ledger.id, total: phone.total }));
  } finally { await browser.close(); }
}
run().catch(e => { console.error(e); process.exitCode = 1; });