const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const modules = process.env.QP_ANDROID_MODULES;
const { build } = require(path.join(modules,'esbuild'));

const source = '93eaff01960aaf100a8b33d3d899e3c8eacf5a22';
const sourceDir = path.resolve(process.argv[2]);
const output = process.argv[3];
const closeOnly = process.argv[4] === '--close';
const root = 'http://127.0.0.1:19721';
fs.mkdirSync(output,{recursive:true});

const cases = [
  { id:'matching-image', file:'valid', expected:'Verified receipt', images:1 },
  { id:'same-size-hash-mismatch', file:'hash', expected:'The receipt failed its integrity check.', images:0 },
  { id:'incomplete-response', file:'short', expected:'The downloaded file was incomplete.', images:0 },
  { id:'offline-download', file:'offline', expected:'Synthetic Windows connection unavailable.', images:0 },
  { id:'empty-file-list', file:null, expected:'No files attached.', images:0 },
  { id:'previous-image-after-integrity-failure', file:'hash', first:'valid', expected:'The receipt failed its integrity check.', images:0 },
];

async function boot(page, response, requests) {
  await page.addInitScript(() => localStorage.setItem('kbtest','1'));
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    const asset = url.origin === root && response[url.pathname];
    if (asset && route.request().method() === 'GET') return route.fulfill({contentType:asset[0],body:asset[1]});
    if (url.pathname !== '/favicon.ico') requests.push(url.pathname);
    return route.abort();
  });
  await page.goto(root);
  await page.locator('#hSet').waitFor();
  await page.evaluate(async () => {
    const {store,engine,go} = window.__kbTest;
    await store.db.run('INSERT INTO ledgers(id,name,type,count,expenses,total) VALUES(?,?,?,?,?,?)', ['synth','Synthetic Plot','plot',1,4800,4800]);
    await store.db.run('INSERT INTO rows(id,ledger_id,seq,date,voucher,description,amount,created_at,att) VALUES(?,?,?,?,?,?,?,?,?)',
      ['synth-row','synth',1,'2026-11-24','SYN-701','Synthetic hardware','4800','2026-11-24T09:00:00Z',2]);

    const canvas = Object.assign(document.createElement('canvas'),{width:360,height:185});
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#f5f2e8'; ctx.fillRect(0,0,360,185);
    ctx.fillStyle = '#153e3d'; ctx.fillRect(0,0,360,12);
    ctx.font = 'bold 21px sans-serif'; ctx.fillText('SYNTHETIC RECEIPT',26,57);
    ctx.fillStyle = '#263c40'; ctx.font = '17px sans-serif';
    ctx.fillText('SYN-701  /  Hardware',26,92); ctx.fillText('Total   Rs 4,800',26,123);
    ctx.font = '14px sans-serif'; ctx.fillText('Browser test fixture',26,155);
    const data = canvas.toDataURL('image/png').split(',')[1];
    const raw = Uint8Array.from(atob(data),ch => ch.charCodeAt(0));
    const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),n => n.toString(16).padStart(2,'0')).join('');
    const altered = raw.slice();
    altered[altered.length - 9] ^= 1;
    const metadata = id => ({id,name:`synthetic-${id}.png`,mime:'image/png',size:raw.length,sha256:digest});
    const calls = [];
    window.__receiptFixture = { ids:[], calls, data };
    engine.requestFile = async (method,args) => {
      calls.push({method,args});
      if (method !== 'files_list') throw Error('Unexpected fixture method.');
      return {items:window.__receiptFixture.ids.map(metadata),relayed:false};
    };
    engine.call = async (method,args) => {
      calls.push({method,args});
      if (method !== 'file_chunk') throw Error('Unexpected fixture method.');
      if (args.id === 'offline') throw Error('Synthetic Windows connection unavailable.');
      if (args.id === 'delayed') await new Promise(resolve => { window.__receiptFixture.release = resolve; });
      const payload = args.id === 'hash' ? altered : args.id === 'short' ? raw.slice(0,-1) : raw;
      return {index:0,total:1,size:raw.length,data:btoa(String.fromCharCode(...payload))};
    };
    go('home');
  });
}

async function closeDuringDownload(page, viewport, theme) {
  const status = page.locator('#pcFileStatus');
  const previews = page.locator('#pcPreview img');
  const sheet = page.locator('#layer .sheet');
  const openFiles = async () => {
    await page.locator('#lList [data-e="synth-row"]').click();
    await page.locator('#dPcFiles').click();
    await page.getByRole('heading',{name:'Receipts on Windows'}).waitFor();
  };
  const find = id => page.locator('[data-file-index]').filter({hasText:`synthetic-${id}.png`});
  const statusContains = text => page.waitForFunction(value => document.querySelector('#pcFileStatus')?.textContent.includes(value),text);
  const capture = async step => {
    if (viewport.width !== 392) return null;
    const file = `${step}-${viewport.width}-${theme}.jpg`;
    await page.screenshot({path:path.join(output,file),type:'jpeg',quality:85,animations:'disabled'});
    return file;
  };
  const result = (id, selector, expected, actual, pass, screenshot = null) => ({id,source,theme,viewport,selector,expected,actual,screenshot,status:pass ? 'PASS' : 'FAIL'});
  const data = [];
  await page.evaluate(() => {
    const fixture = window.__receiptFixture;
    fixture.ids = ['delayed','valid'];
    const create = URL.createObjectURL.bind(URL);
    const revoke = URL.revokeObjectURL.bind(URL);
    fixture.liveURLs = new Set();
    URL.createObjectURL = blob => { const url = create(blob); fixture.liveURLs.add(url); return url; };
    URL.revokeObjectURL = url => { fixture.liveURLs.delete(url); revoke(url); };
  });
  await page.locator('[data-l="synth"]').click();
  await openFiles();
  await find('delayed').click();
  await statusContains('Downloading 1 of 1');
  await page.waitForFunction(() => typeof window.__receiptFixture.release === 'function');
  await sheet.evaluate(node => { window.__receiptFixture.closedSheet = node; });
  assert.equal(await find('valid').isDisabled(),true);
  await page.getByRole('button',{name:'Close',exact:true}).click();
  const dismissed = await sheet.count() === 0;
  data.push(result('close-hides-pending-sheet','#layer .sheet',{dismissed:true},{dismissed},dismissed));
  await openFiles();
  await find('valid').click();
  await statusContains('already downloading');
  const reopen = {statusText:await status.innerText(),newChunkRequests:await page.evaluate(() => window.__receiptFixture.calls.filter(call=>call.method==='file_chunk' && call.args.id==='valid').length),visibleImages:await previews.count()};
  data.push(result('reopen-can-select-another-file','#pcFileStatus, #pcPreview img',{newChunkRequests:1},reopen,reopen.newChunkRequests===1,await capture('reopen-while-first-pending')));

  await page.evaluate(() => window.__receiptFixture.release());
  await page.waitForFunction(() => window.__receiptFixture.closedSheet.querySelector('#pcFileStatus').textContent !== 'Downloading 1 of 1…');
  const late = await page.evaluate(() => {
    const fixture = window.__receiptFixture;
    return {detachedStatus:fixture.closedSheet.querySelector('#pcFileStatus').textContent,detachedImages:fixture.closedSheet.querySelectorAll('#pcPreview img').length,
      currentImages:document.querySelectorAll('#layer #pcPreview img').length,activeObjectURLs:fixture.liveURLs.size};
  });
  data.push(result('late-completion-stays-out-of-open-viewer','#layer #pcPreview img',{currentImages:0},late,late.currentImages===0));
  data.push(result('closed-viewer-does-not-create-preview','#pcPreview img (detached sheet)',{detachedImages:0,activeObjectURLs:0},late,late.detachedImages===0&&late.activeObjectURLs===0));

  await find('valid').click();
  await statusContains('Verified receipt');
  const alt = await previews.first().getAttribute('alt');
  const liveCount = await page.evaluate(() => window.__receiptFixture.liveURLs.size);
  const retry = {statusText:await status.innerText(),previewAlt:alt,activeObjectURLs:liveCount};
  data.push(result('retry-after-old-download-finishes','#pcFileStatus, #pcPreview img',{previewAlt:'synthetic-valid.png',activeObjectURLs:1},retry,alt==='synthetic-valid.png'&&liveCount===1,await capture('second-file-after-retry')));
  await page.getByRole('button',{name:'Close',exact:true}).click();
  assert.equal(await page.evaluate(() => window.__receiptFixture.liveURLs.size),0);
  return data;
}

async function exercise(page, item, captures, runId) {
  const fixtureIds = [item.first,item.file].filter(Boolean);
  await page.evaluate(ids => { window.__receiptFixture.ids = ids; window.__receiptFixture.calls.length = 0; },fixtureIds);
  await page.locator('[data-l="synth"]').click();
  await page.locator('#lList [data-e="synth-row"]').click();
  await page.locator('#dPcFiles').click();
  await page.getByRole('heading',{name:'Receipts on Windows'}).waitFor();
  const status = page.locator('#pcFileStatus');
  const previews = page.locator('#pcPreview img');
  const select = index => page.locator(`[data-file-index="${index}"]`).click();
  const awaitStatus = text => page.waitForFunction(value => document.querySelector('#pcFileStatus')?.textContent === value,text);
  if (item.first) {
    await select(0);
    await awaitStatus('Verified receipt');
    await previews.first().waitFor();
  }
  if (item.file) {
    await select(item.first ? 1 : 0);
    await awaitStatus(item.expected);
    assert.equal(await status.getAttribute('role'),'status');
    assert.equal(await page.locator('[data-file-index]').first().isEnabled(),true);
  } else await page.getByText(item.expected,{exact:true}).waitFor();

  const images = await previews.count();
  const currentAlt = images === 1 ? await previews.first().getAttribute('alt') : null;
  let exactBytes = null;
  if (item.id === 'matching-image') {
    await page.waitForFunction(() => document.querySelector('#pcPreview img')?.naturalWidth === 360);
    exactBytes = await previews.first().evaluate(async img => {
      const loaded = new Uint8Array(await (await fetch(img.src)).arrayBuffer());
      return btoa(String.fromCharCode(...loaded)) === window.__receiptFixture.data;
    });
    assert.equal(exactBytes,true);
  }
  const calls = await page.evaluate(() => window.__receiptFixture.calls);
  assert.deepEqual(calls,[{method:'files_list',args:{ledger_id:'synth',expense_id:'synth-row'}},...fixtureIds.map(id =>
    ({method:'file_chunk',args:{ledger_id:'synth',id,index:0}}))]);
  let screenshot = null;
  if (captures && ['matching-image','previous-image-after-integrity-failure'].includes(item.id)) {
    screenshot = `${runId}.jpg`;
    await page.screenshot({path:path.join(output,screenshot),type:'jpeg',quality:85,animations:'disabled'});
  }
  const observed = item.file ? await status.innerText() : item.expected;
  await page.getByRole('button',{name:'Close',exact:true}).click();
  assert.equal(await page.locator('#layer .sheet').count(),0);
  await page.locator('#lBack').click();
  const findings = {statusText:observed,previewCount:images,previewAlt:currentAlt,exactBytes,methods:calls.map(a=>a.method)};
  return {expected:{statusText:item.expected,previewCount:item.images},actual:findings,screenshot,status:images === item.images ? 'PASS' : 'FAIL'};
}

(async () => {
  const bundle = await build({entryPoints:[path.join(sourceDir,'src','main.js')],bundle:true,format:'iife',write:false,target:'es2020',
    nodePaths:[modules],external:['fs','path','crypto'],plugins:[{name:'browser-adapter',setup(builder) {
      builder.onResolve({filter:/\/platform\.js$/},() => ({path:path.join(sourceDir,'test','platform.web.js')}));
    }}]});
  const read = file => fs.readFileSync(path.join(sourceDir,file));
  const response = {
    '/':['text/html',String(read('www/index.html')).replace(/<meta http-equiv="Content-Security-Policy"[^>]*>/,'')],
    '/app.css':['text/css',read('www/app.css')],
    '/fonts/InterVariable.woff2':['font/woff2',read('www/fonts/InterVariable.woff2')],
    '/app.js':['text/javascript',Buffer.from(bundle.outputFiles[0].contents)],
    '/sql-wasm.wasm':['application/wasm',fs.readFileSync(path.join(modules,'sql.js','dist','sql-wasm.wasm'))],
  };
  const browser = await chromium.launch();
  const results = [];
  try {
    for (const width of [360,392,412]) for (const theme of ['light','dark']) {
      const viewport = {width,height:850};
      const page = await browser.newPage({viewport,colorScheme:theme,isMobile:true,hasTouch:true,deviceScaleFactor:1});
      page.setDefaultTimeout(5500);
      const errors = [], requests = [];
      page.on('pageerror',error=>errors.push(error.message));
      await boot(page,response,requests);
      const runs = closeOnly ? await closeDuringDownload(page,viewport,theme) : [];
      if (!closeOnly) {
        for (const item of cases) {
          const id = `${item.id}-${width}-${theme}`;
          runs.push({id,source,theme,viewport,selector:item.file ? '#pcFileStatus, #pcPreview img' : '#layer .list',
            ...await exercise(page,item,width === 392,id)});
        }
      }
      results.push(...runs);
      runs.forEach(result => console.log(JSON.stringify(result)));
      assert.deepEqual(errors,[]);
      assert.deepEqual(requests,[]);
      await page.close();
    }
    const pass = results.filter(item=>item.status === 'PASS').length;
    const summary = {pass,fail:results.length-pass,checks:results.length,engine:`Chromium ${browser.version()}`,adapter:'platform.web.js',externalRequests:0};
    console.log(JSON.stringify({summary}));
    fs.writeFileSync(path.join(output,'results.json'),JSON.stringify({summary,results},null,2)+'\n');
    if (summary.fail) process.exitCode = 1;
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=2;});
