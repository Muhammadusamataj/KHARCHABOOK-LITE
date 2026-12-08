// PIN lock and demo mode (privacy.py, demo.py, static/privacy.js).
// Needs a disposable server started with --server (QP_URL) and KB_TEST_HELLO=no|yes in its environment.
// Checks: set PIN + recovery code; lock hides every screen and the API answers 423; wrong PINs back off;
// unlock; recovery code unlock + new PIN; demo starts a separate sample-book server, its banner and
// blocked routes; unlocking ends the demo and removes its folder; the real book is untouched.
const path = require('path');
const fs = require('fs');
const {chromium} = require(process.env.QP_PLAYWRIGHT || 'playwright');
const URL = process.env.QP_URL || 'http://127.0.0.1:18795';
const HOME = process.env.QP_HOME;
const EVID = process.env.QP_EVIDENCE_DIR;
if (process.env.QP_DISPOSABLE !== '1' || !HOME) { console.error('Refusing: set QP_DISPOSABLE=1 and QP_HOME to a disposable folder.'); process.exit(2); }
let failed = 0;
const ok = (cond, msg) => { console.log((cond ? 'PASS ' : 'FAIL ') + msg); if (!cond) failed++; };
const shot = async (p, name) => { if (EVID) { fs.mkdirSync(EVID, {recursive: true}); await p.screenshot({path: path.join(EVID, name + '.png')}); } };
const sleep = ms => new Promise(r => setTimeout(r, ms));
// If the test stops half way, never leave the demo copy running.
async function endDemo(){
  try {
    const inst = JSON.parse(fs.readFileSync(path.join(HOME, 'Demo', '.instance.json'), 'utf8'));
    await fetch(`http://127.0.0.1:${inst.port}/api/demo/end`, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-KB': '1'}, body: '{}'});
  } catch (e) {}
}

(async () => {
  const b = await chromium.launch({channel: 'msedge', headless: true});
  const ctx = await b.newContext({viewport: {width: 1280, height: 820}, colorScheme: process.env.QP_SCHEME === 'dark' ? 'dark' : 'light'});
  const p = await ctx.newPage();
  const errors = [];
  p.on('pageerror', e => errors.push(String(e)));
  const call = (path, body, method) => p.evaluate(async ([path, body, method]) => {
    const r = await fetch('/api/' + path, {method: method || (body ? 'POST' : 'GET'), headers: {'Content-Type': 'application/json', 'X-KB': '1'}, body: body ? JSON.stringify(body) : undefined});
    let d = {}; try { d = await r.json(); } catch (e) {}
    return {status: r.status, d};
  }, [path, body, method]);

  await p.goto(URL + '/?view=dashboard');
  await p.waitForSelector('#sideNav .side-item');
  // A real register with one entry, to prove the demo never shows it and it is unchanged afterwards.
  const led = await call('ledgers', {name: 'My Real Plot', type: 'plot', opening: 0});
  const lid = led.d.id || (led.d.ledger && led.d.ledger.id);
  await call('expenses', {ledger_id: lid, date: '2026-12-01', description: 'Real cement', category: 'Material', amount: 777777});

  // 1. First "Show demo" asks for a PIN, then shows the recovery code once.
  await p.reload(); await p.waitForSelector('[data-privacy="demo"]');
  ok(await p.locator('[data-privacy="lock"]').count() === 1, 'sidebar shows Lock and Show demo');
  await p.click('[data-privacy="lock"]');
  await p.waitForSelector('.kb-pin-sheet');
  await p.fill('#kbNew1', '1234'); await p.fill('#kbNew2', '1234'); await p.click('#kbNewSave');
  await p.waitForFunction(() => document.querySelector('#kbNewErr').textContent.length > 0);
  ok((await p.textContent('#kbNewErr')).includes('harder to guess'), 'an easy PIN (1234) is refused');
  await p.fill('#kbNew1', '4826'); await p.fill('#kbNew2', '4862'); await p.click('#kbNewSave');
  ok((await p.textContent('#kbNewErr')).includes('not the same'), 'two different PINs are refused');
  await p.fill('#kbNew2', '4826'); await p.click('#kbNewSave');
  await p.waitForSelector('#kbCodeText');
  const code = (await p.textContent('#kbCodeText')).trim();
  ok(/^[A-Z2-9]{4}(-[A-Z2-9]{4}){3}$/.test(code), 'recovery code shown: ' + code.replace(/\w/g, '•'));
  ok(await p.isDisabled('#kbCodeDone'), 'Done stays off until the code is kept');
  await shot(p, 'recovery-code');
  await p.check('#kbCodeKept'); await p.click('#kbCodeDone');

  // 2. Locked: the lock screen only, and the server refuses data.
  await p.waitForSelector('#kbLock');
  ok(await p.locator('.app').isHidden(), 'the app is hidden behind the lock screen');
  ok(!(await p.content()).includes('My Real Plot'), 'no register name anywhere in the locked page');
  for (const path of ['summary', 'dashboard', 'info', 'ledger/' + lid]) {
    const r = await call(path);
    ok(r.status === 423 && r.d.locked === true, `GET /api/${path} answers 423 while locked`);
  }
  const html = await p.evaluate(async () => (await fetch('/entry/print?id=x')).status);
  ok(html === 423, '/entry/print answers 423 while locked');
  await shot(p, 'locked');
  await p.reload(); await p.waitForSelector('#kbLock');
  ok(true, 'a reload still shows the lock screen');

  // 3. Wrong PINs: the 5th starts a wait.
  for (let i = 0; i < 5; i++) { await p.fill('#kbPin', '9999'); await p.click('#kbUnlockBtn'); await sleep(150); }
  await sleep(300);
  const st = await call('privacy/status');
  ok(st.d.wait > 0, 'after 5 wrong PINs there is a wait (' + st.d.wait + ' s)');
  const early = await call('privacy/unlock', {pin: '4826'});
  ok(early.status === 400 && /Try again in/.test(early.d.error), 'even the right PIN waits during the back-off');

  // 4. Forgot PIN: recovery code (the back-off applies to codes too, so clear it the honest way: wait is short at 5 tries).
  await sleep((st.d.wait + 1) * 1000);
  await p.reload(); await p.waitForSelector('#kbLock');
  await p.click('#kbForgot');
  await p.fill('#kbCode', code.toLowerCase().replace(/-/g, ' '));
  await p.click('#kbRecover button');
  await p.waitForSelector('#kbNew1');
  ok(true, 'the recovery code (typed in lower case with spaces) unlocks and asks for a new PIN');
  await p.fill('#kbNew1', '583920'); await p.fill('#kbNew2', '583920'); await p.click('#kbNewSave');
  await p.waitForSelector('#kbCodeText');
  const code2 = (await p.textContent('#kbCodeText')).trim();
  ok(code2 !== code, 'a new recovery code is made');
  await p.check('#kbCodeKept'); await p.click('#kbCodeDone');
  await p.waitForSelector('#sideNav .side-item');
  ok((await p.content()).includes('My Real Plot'), 'the books open again after the reset');
  const old = await call('privacy/recover', {code});
  ok(old.status === 400, 'the old recovery code no longer works');

  // 5. Windows Hello path (simulated by KB_TEST_HELLO).
  const hello = await call('privacy/hello');
  console.log('INFO Windows Hello available =', hello.d.available);
  if (process.env.KB_TEST_HELLO === 'yes') {
    await call('privacy/lock', {});
    const h = await call('privacy/hello', {});
    ok(h.status === 200 && h.d.reset && h.d.locked === false, 'Windows Hello (simulated) unlocks and gives a reset token');
    const np = await call('privacy/pin', {pin: '583920', reset: h.d.reset});
    ok(np.status === 200 && np.d.recovery, 'the reset token sets a new PIN without the old one');
    const again = await call('privacy/pin', {pin: '583921', reset: h.d.reset});
    ok(again.status === 400, 'a reset token works only once');
  }

  // 6. Demo: the real window locks, a separate copy starts on a sample book.
  await p.reload(); await p.waitForSelector('[data-privacy="demo"]');
  await p.click('[data-privacy="demo"]');
  await p.waitForSelector('#kbLock');
  ok((await p.textContent('.kb-lock-sub')).includes('demo is open'), 'the real window says a demo is open');
  let inst = null;
  for (let i = 0; i < 60 && !inst; i++) { await sleep(500); try { inst = JSON.parse(fs.readFileSync(path.join(HOME, 'Demo', '.instance.json'), 'utf8')); } catch (e) {} }
  ok(!!inst, 'the demo copy started with its own folder');
  const dp = await ctx.newPage();
  dp.on('pageerror', e => errors.push('demo: ' + e));
  let up = false;
  for (let i = 0; i < 40 && !up; i++) { try { await dp.goto(`http://127.0.0.1:${inst.port}/?view=dashboard`); up = true; } catch (e) { await sleep(500); } }
  await dp.waitForSelector('.kb-demo-bar');
  await dp.waitForSelector('#sideRegisters .side-reg, #sideRegisters button');
  const demoHtml = await dp.content();
  ok(demoHtml.includes('Plot 7, Sunrise Avenue') && !demoHtml.includes('My Real Plot'), 'the demo shows the sample book, not the real one');
  ok(await dp.locator('[data-privacy="demo"]').count() === 0, 'no Show demo / Lock buttons inside the demo');
  await shot(dp, 'demo-dashboard');
  const dcall = (path, body) => dp.evaluate(async ([path, body]) => { const r = await fetch('/api/' + path, {method: body ? 'POST' : 'GET', headers: {'Content-Type': 'application/json', 'X-KB': '1'}, body: body ? JSON.stringify(body) : undefined}); return r.status; }, [path, body]);
  ok(await dcall('restore/inspect-path', {path: path.join(HOME, 'kharchabook.sqlite3')}) === 403, 'demo refuses opening another database file');
  ok(await dcall('reveal', {path: HOME}) === 403, 'demo refuses opening folders');
  ok(await dcall('updates/check', {}) === 403, 'demo refuses software updates');
  ok(await dcall('privacy/unlock', {pin: '583920'}) === 403, 'demo cannot unlock the real window');
  await dp.goto(`http://127.0.0.1:${inst.port}/?view=settings`);
  await dp.waitForSelector('.settings-nav');
  const secs = await dp.$$eval('.settings-nav [data-sec]', xs => xs.map(x => x.dataset.sec));
  ok(!secs.includes('backup') && !secs.includes('privacy') && !secs.includes('updates') && !secs.includes('phone'), 'demo settings hide Backup, Phone, Updates and Privacy');

  // 7. Unlock the real window: the demo copy closes and its folder is removed.
  // (In the app the demo window is closed by the demo copy itself; here it is a test page, so close it first.)
  await dp.close();
  await p.fill('#kbPin', '583920'); await p.click('#kbUnlockBtn');
  await p.waitForSelector('#sideNav .side-item');
  let gone = false;
  for (let i = 0; i < 40 && !gone; i++) { await sleep(500); gone = !fs.existsSync(path.join(HOME, 'Demo')); }
  ok(gone, 'unlocking closed the demo and deleted its sample folder');
  const real = await call('ledger/' + lid);
  ok(real.status === 200 && real.d.items.length === 1 && real.d.items[0].amount === 777777, 'the real register is unchanged');

  // 8. Lock with Ctrl+L, then turn the PIN off.
  await p.keyboard.press('Control+l');
  await p.waitForSelector('#kbLock');
  ok(true, 'Ctrl+L locks');
  await p.fill('#kbPin', '583920'); await p.click('#kbUnlockBtn');
  await p.waitForSelector('#sideNav .side-item');
  await p.goto(URL + '/?view=settings&section=privacy');
  await p.waitForSelector('#kbRemove');
  await shot(p, 'settings-privacy');
  await p.click('#kbRemove'); await p.fill('#kbRmPin', '583920'); await p.click('#kbRmGo');
  await p.waitForSelector('#kbSetPin');
  ok((await call('privacy/status')).d.pin_set === false, 'the PIN can be turned off');

  ok(errors.length === 0, 'no page errors' + (errors.length ? ': ' + errors.join(' | ') : ''));
  await b.close();
  await endDemo();
  console.log(failed ? `RESULT: FAIL (${failed})` : 'RESULT: PASS');
  process.exit(failed ? 1 : 0);
})().catch(async e => { console.error(e); await endDemo(); console.log('RESULT: FAIL'); process.exit(1); });
