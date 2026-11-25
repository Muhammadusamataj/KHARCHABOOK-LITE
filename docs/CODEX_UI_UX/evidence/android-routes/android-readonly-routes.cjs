const assert = require('node:assert/strict');
const { readFileSync, mkdirSync } = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const modules = process.env.QP_ANDROID_MODULES;
const { build } = require(path.join(modules, 'esbuild'));
const src = process.argv[2];
const dest = process.argv[3];
const source = '93eaff01960aaf100a8b33d3d899e3c8eacf5a22';
const url = 'http://127.0.0.1:18991';
mkdirSync(dest, { recursive: true });

async function main() {
  const bundle = await build({
    entryPoints: [path.join(src, 'src', 'main.js')],
    bundle: true, format: 'iife', write: false, target: 'es2020',
    nodePaths: [modules], external: ['fs', 'path', 'crypto'],
    plugins: [{ name: 'browser-adapter', setup(builder) {
      builder.onResolve({ filter: /\/platform\.js$/ }, () => ({ path: path.join(src, 'test', 'platform.web.js') }));
    } }],
  });
  const response = {
    '/': ['text/html', readFileSync(path.join(src, 'www', 'index.html'), 'utf8').replace(/<meta http-equiv="Content-Security-Policy"[^>]*>/, '')],
    '/app.css': ['text/css', readFileSync(path.join(src, 'www', 'app.css'))],
    '/fonts/InterVariable.woff2': ['font/woff2', readFileSync(path.join(src, 'www', 'fonts', 'InterVariable.woff2'))],
    '/app.js': ['text/javascript', Buffer.from(bundle.outputFiles[0].contents)],
    '/sql-wasm.wasm': ['application/wasm', readFileSync(path.join(modules, 'sql.js', 'dist', 'sql-wasm.wasm'))],
  };
  const browser = await chromium.launch();
  let checks = 0;
  let failures = 0;
  try {
    for (const width of [360, 392, 412]) {
      for (const theme of ['light', 'dark']) {
        const page = await browser.newPage({ viewport: { width, height: 850 }, colorScheme: theme, isMobile: true, hasTouch: true, deviceScaleFactor: 1 });
        const pageErrors = [];
        const unexpectedRequests = [];
        page.on('pageerror', error => pageErrors.push(error.message));
        page.setDefaultTimeout(6500);
        await page.addInitScript(() => localStorage.setItem('kbtest', '1'));
        await page.route('**/*', async route => {
          const endpoint = new URL(route.request().url());
          const asset = endpoint.origin === url && response[endpoint.pathname];
          if (!asset) {
            if (endpoint.pathname !== '/favicon.ico') unexpectedRequests.push(endpoint.origin + endpoint.pathname);
            await route.fulfill({ status: 599, body: '{}' });
            return;
          }
          await route.fulfill({ contentType: asset[0], body: asset[1] });
        });
        await page.goto(url);
        try { await page.locator('#hSet').waitFor(); }
        catch (error) {
          console.error(JSON.stringify({ bootText: await page.locator('body').innerText(), pageErrors, unexpectedRequests }));
          throw error;
        }
        const record = async (test, screen, selector, run) => {
          const testId = 'ANDROID-' + test + '-' + width + '-' + theme;
          const file = testId + '.png';
          let error = null, actual = null;
          try {
            await run();
            await page.locator(selector).first().waitFor();
            actual = await page.evaluate(() => ({
              viewport: innerWidth, documentWidth: document.documentElement.scrollWidth,
              prefersDark: matchMedia('(prefers-color-scheme: dark)').matches,
              background: getComputedStyle(document.body).backgroundColor,
            }));
            assert.equal(actual.viewport, width);
            assert.equal(actual.prefersDark, theme === 'dark');
            assert.ok(actual.documentWidth <= width, 'Document exceeds viewport');
            assert.deepEqual(pageErrors, []);
          } catch (problem) { error = problem.message.split('\n')[0]; }
          await page.screenshot({ path: path.join(dest, file), animations: 'disabled' });
          checks++;
          if (error) failures++;
          console.log(JSON.stringify({ testId, screen, selector, width, height: 850, theme, source, file, status: error ? 'FAIL' : 'PASS', actual, error }));
        };
        const goHome = () => page.evaluate(() => window.__kbTest.go('home'));
        await record('HOME', 'Unpaired home', '#hSet', async () => {});
        for (const [key, title] of [
          ['hisab', 'Mera Hisaab'], ['udhaar', 'Udhaar'], ['party', 'Party Ledger'], ['projects', 'Project Summary'],
        ]) {
          await goHome();
          await record(key.toUpperCase(), title + ' without a cached snapshot', '#iBack',
            async () => { await page.locator('[data-go="' + key + '"]').click(); await page.getByRole('heading', { name: title, exact: true }).waitFor(); });
        }
        await goHome();
        await record('SETTINGS', 'Settings unpaired', '#sBack', () => page.locator('#hSet').click());
        await record('QR-FALLBACK', 'QR scan fallback', '#sAltScan', () => page.locator('#sScan').click());
        await page.locator('#layer [data-close]').first().click();
        await goHome();
        await page.evaluate(async () => {
          const { store } = window.__kbTest;
          for (const [id, name, type, amount] of [['plot', 'Synthetic Plot', 'plot', 1000], ['general', 'Synthetic General', 'general', 450]]) {
            await store.db.run('INSERT INTO ledgers(id,name,type,count,expenses,total) VALUES(?,?,?,?,?,?)', [id,name,type,1,amount,amount]);
            await store.db.run('INSERT INTO rows(id,ledger_id,seq,date,voucher,description,amount,created_at) VALUES(?,?,?,?,?,?,?,?)',
              [id + '-row',id,1,'2026-11-24',type === 'plot' ? 'SYN-001' : '',name + ' entry',amount,'2026-11-24T09:00:00Z']);
          }
          window.__kbTest.go('home');
        });
        for (const type of ['plot', 'general']) {
          await goHome();
          await record('LEDGER-' + type, type + ' register', '#lBack', () => page.locator('[data-l="' + type + '"]').click());
          await record('DETAIL-' + type, type + ' confirmed detail', '#dPcFiles', async () => {
            await page.locator('[data-e="' + type + '-row"]').first().click();
            await page.getByText('On the computer', { exact: true }).waitFor();
          });
          await page.locator('#layer [data-close]').first().click();
          await record('ENTRY-' + type, type + ' new entry', '#eBack', () => page.locator('#lAdd').click());
          await page.locator('#eBack').click();
        }
        assert.deepEqual(unexpectedRequests, [], 'Unexpected calls outside the static preview assets');
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
  console.log(JSON.stringify({ summary: { checks, pass: checks - failures, fail: failures, engine: 'Chromium ' + browser.version(), adapter: 'platform.web.js' } }));
  if (failures) process.exitCode = 1;
}
main().catch(error => { console.error(error); process.exitCode = 1; });
