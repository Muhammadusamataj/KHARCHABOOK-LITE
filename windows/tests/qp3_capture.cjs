// QP3 baseline: capture every reachable Windows screen/sheet and run automated UI checks.
// Env: QP_URL, QP_PLAYWRIGHT, OUT (folder). Disposable server with sample data.
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const fs = require('fs'), path = require('path');
(async () => {
  const base = process.env.QP_URL, out = process.env.OUT;
  const api = async (p, body) => (await fetch(base + '/api/' + p, {method: body ? 'POST' : 'GET', headers: {'X-KB': '1', 'Content-Type': 'application/json'}, body: body && JSON.stringify(body)})).json();
  await api('sample/load', {});
  const L = (await api('summary')).ledgers; const plot = L.find(l => l.type === 'plot').id, gen = L.find(l => l.type === 'general').id;
  const views = [
    ['overview', '/'], ['registers', '/?view=registers'], ['register-plot', `/?view=ledger&id=${plot}`], ['register-general', `/?view=ledger&id=${gen}`],
    ['attention', '/?view=attention'], ['reports', `/?view=report&id=${plot}`], ['deleted', '/?view=deleted'],
    ...['general','categories','backup','phone','branding','data','updates','about'].map(s => ['settings-' + s, `/?view=settings&section=${s}`]),
    ...['summary','accounts','opening','account-ledger','trial-balance','profit-loss','balance-sheet','project-report','journal-correction','inventory','payroll','parties','party-ledger','review','audit-log'].map(s => ['accounts-' + s, `/?view=accounting&section=${s}`]),
  ];
  const sheets = [
    ['sheet-expense-plot', `/?view=ledger&id=${plot}`, async p => { await p.keyboard.press('n'); await p.locator('#exDesc').waitFor(); }],
    ['sheet-expense-general', `/?view=ledger&id=${gen}`, async p => { await p.keyboard.press('n'); await p.locator('#exDesc').waitFor(); }],
    ...[['payables','openPayables'],['receivables','openReceivables'],['credits','openCredits'],['cashbank','openCashBank'],['bankrecon','openBankRecon'],
        ['projectfile','openProjectFile'],['schedule','openConstructionSchedule'],['summary','openSummary'],['voucher','openVoucher'],['import','openImport']]
      .map(([n, fn]) => ['sheet-' + n, `/?view=ledger&id=${plot}`, async p => { await p.evaluate(([fn, id]) => { const K = window.KB || window.K; return K[fn] && K[fn](id); }, [fn, plot]); }]),
    // New read-only/assist screens added after the 2.7.15 baseline: include them in the same
    // overflow / unnamed-control / touch-target checks.
    ['sheet-ask', '/', async p => { await p.evaluate(() => window.KB.openAsk('head wise')); await p.locator('.ask-sheet .ask-big').waitFor(); }],
    ['sheet-tidy', '/', async p => { await p.evaluate(() => window.KB.openTidy()); await p.locator('.tidy-sheet .tidy-sec').first().waitFor(); }],
    ['sheet-project-picture', `/?view=ledger&id=${plot}`, async p => { await p.evaluate(id => window.KB.openProject(id), plot); await p.locator('.mp-sheet .mp-sec').first().waitFor(); }],
    ['sheet-smart-help', `/?view=ledger&id=${plot}`, async p => { await p.keyboard.press('n'); await p.locator('#exDesc').fill('Cement 50 bags @1250'); await p.locator('.kb-assist[data-slot="parse"]').waitFor(); }],
  ];
  const checks = () => {
    const W = document.documentElement.clientWidth;
    const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
    const name = el => (el.getAttribute('aria-label') || el.getAttribute('title') || (el.labels && el.labels[0] && el.labels[0].textContent) || el.textContent || el.getAttribute('placeholder') || el.value || '').trim();
    const inter = [...document.querySelectorAll('button,a[href],input:not([type=hidden]),select,textarea,[role=button],[role=tab]')].filter(vis);
    const unnamed = inter.filter(el => !name(el) && !(el.getAttribute('aria-labelledby'))).map(el => el.tagName + (el.id ? '#' + el.id : '') + (el.className ? '.' + String(el.className).split(' ')[0] : '')).slice(0, 8);
    const small = inter.filter(el => { const r = el.getBoundingClientRect(); return (r.width < 24 || r.height < 24) && el.type !== 'checkbox' && el.type !== 'radio'; }).map(el => (el.id || el.textContent.trim().slice(0, 18) || el.tagName)).slice(0, 8);
    return {overflow: document.documentElement.scrollWidth - W, unnamed, unnamedCount: inter.filter(el => !name(el) && !el.getAttribute('aria-labelledby')).length, small, smallCount: small.length, controls: inter.length};
  };
  const browser = await chromium.launch({channel: 'msedge'});
  const report = [];
  for (const [scheme, w, h] of [['light', 1280, 800], ['dark', 1280, 800], ['light', 480, 900]]) {
    const ctx = await browser.newContext({viewport: {width: w, height: h}, colorScheme: scheme});
    for (const [n, url, act] of [...views.map(v => [v[0], v[1], null]), ...sheets]) {
      const page = await ctx.newPage(); const errs = []; page.on('pageerror', e => errs.push(String(e).slice(0, 120)));
      try {
        await page.goto(base + url, {timeout: 20000}); await page.waitForTimeout(900);
        if (act) { await act(page); await page.waitForTimeout(900); }
        await page.evaluate(() => Promise.all(document.getAnimations().filter(a => a.effect && a.effect.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => {}))));
        const c = await page.evaluate(checks);
        await page.screenshot({path: path.join(out, `${n}-${w}-${scheme}.jpg`), type: 'jpeg', quality: 70, fullPage: false});
        report.push({screen: n, w, scheme, ...c, errors: errs});
      } catch (e) { report.push({screen: n, w, scheme, failed: String(e).slice(0, 140), errors: errs}); }
      await page.close();
    }
    await ctx.close();
  }
  await browser.close();
  fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify(report, null, 1));
  console.log('captured', report.length);
})().catch(e => { console.error(e); process.exit(1); });
