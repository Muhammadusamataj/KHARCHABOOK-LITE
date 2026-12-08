// Render SVGs to transparent PNGs with Edge, then screenshot the preview page.
// usage: node render.cjs <playwright package> <final dir>
const {chromium} = require(process.argv[2]);
const fs = require('fs');
const path = require('path');
const out = process.argv[3];
const jobs = JSON.parse(fs.readFileSync(path.join(out, 'render-jobs.json'), 'utf8'));
(async () => {
  const b = await chromium.launch({channel: 'msedge', headless: true});
  const p = await b.newPage({deviceScaleFactor: 1});
  for (const [svg, png, w, h] of jobs) {
    const src = fs.readFileSync(path.join(out, 'svg', svg), 'utf8');
    await p.setViewportSize({width: w, height: h});
    await p.setContent(`<!DOCTYPE html><html><body style="margin:0;background:transparent">
      <img id="i" style="display:block;width:${w}px;height:${h}px" src="data:image/svg+xml;base64,${Buffer.from(src).toString('base64')}">
      </body></html>`);
    await p.waitForFunction(() => document.getElementById('i').complete);
    const file = path.join(out, png);
    fs.mkdirSync(path.dirname(file), {recursive: true});
    await p.screenshot({path: file, omitBackground: true, clip: {x: 0, y: 0, width: w, height: h}});
  }
  await p.setViewportSize({width: 1200, height: 900});
  await p.goto('file:///' + path.join(out, 'preview.html').replace(/\\/g, '/'));
  await p.waitForTimeout(500);
  await p.screenshot({path: path.join(out, 'preview.png'), fullPage: true});
  await b.close();
  console.log('rendered', jobs.length);
})();
