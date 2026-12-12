'use strict';
// Settings > Updates (2.7.20): "Download automatically" is on by default, can be turned off, and waits for
// "Check automatically". Disposable server + fresh Edge profile; no update source is contacted.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const base = process.env.QP_URL, root = process.env.QP_EVIDENCE_DIR;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(base || '') && root);
assert(process.env.QP_EXPECT_DB);
const api = async r => { const x = await fetch(base + '/api/' + r, {headers: {'X-KB': '1'}}); const t = await x.text(); if (!x.ok) throw new Error(r + ' ' + x.status + ' ' + t); return JSON.parse(t); };

async function run() {
  assert.equal((await api('info')).db, process.env.QP_EXPECT_DB);
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await (await browser.newContext({viewport: {width: 1280, height: 900}, reducedMotion: 'reduce'})).newPage();
    page.setDefaultTimeout(30000);
    const errors = []; page.on('pageerror', x => errors.push(String(x)));
    await page.goto(base + '/?view=settings&section=updates');
    const dl = page.getByRole('switch', {name: 'Download automatically'}), check = page.getByRole('switch', {name: 'Check automatically'});
    await dl.waitFor();
    assert.equal(await dl.getAttribute('aria-checked'), 'true', 'on by default');
    assert.equal(await page.locator('#upInterval').inputValue(), '60', 'every minute by default (owner decision 2026-12-11)');
    assert.equal(await page.locator('#upMode button[data-v="auto"]').getAttribute('aria-pressed'), 'true', 'auto install by default');
    assert.match(await page.locator('#app, body').first().innerText(), /then installed by itself/);
    await page.screenshot({path: path.join(root, 'updates-auto-download-light-1280.png'), animations: 'disabled'});
    await dl.click();
    await page.waitForFunction(() => document.querySelector('#upAutoDl')?.getAttribute('aria-checked') === 'false');
    assert.equal((await api('updates')).config.auto_download, false);
    await page.getByRole('switch', {name: 'Download automatically'}).click();
    await page.waitForFunction(() => document.querySelector('#upAutoDl')?.getAttribute('aria-checked') === 'true');
    await check.click();
    await page.waitForFunction(() => document.querySelector('#upAutoDl')?.disabled === true);
    assert.match(await page.locator('body').innerText(), /Turn on “Check automatically” first/);
    assert.equal((await api('updates')).config.auto_check, false);
    await page.getByRole('switch', {name: 'Check automatically'}).click();
    await page.waitForFunction(() => document.querySelector('#upAutoDl')?.disabled === false);
    await page.locator('#upInterval').selectOption('3600');
    await page.waitForFunction(() => document.querySelector('#upInterval')?.value === '3600');
    assert.equal((await api('updates')).config.check_interval, 3600);
    await page.locator('#upMode button[data-v="prompt"]').click();
    await page.waitForFunction(() => document.querySelector('#upMode button[data-v="prompt"]')?.getAttribute('aria-pressed') === 'true');
    assert.equal((await api('updates')).config.install_mode, 'prompt');
    assert.match(await page.locator('body').innerText(), /Installing still waits for you/);
    await page.locator('#upMode button[data-v="off"]').click();
    await page.waitForFunction(() => document.querySelector('#upMode button[data-v="off"]')?.getAttribute('aria-pressed') === 'true');
    assert.equal((await api('updates')).config.install_mode, 'off');
    await page.screenshot({path: path.join(root, 'updates-interval-mode-light-1280.png'), animations: 'disabled'});
    assert.deepEqual(errors, []);
    console.log('PASS Download automatically, check interval (every minute default, hourly) and install mode (auto default, ask, off)');
  } finally { await browser.close(); }
}
run().then(() => console.log('PASS auto update settings'), x => { console.error(x); process.exit(1); });
