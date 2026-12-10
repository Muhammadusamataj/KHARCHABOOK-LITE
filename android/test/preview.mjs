// Desktop preview of the real app screens (developer check only): node test/preview.mjs [port]
import { build } from 'esbuild'; import { createServer } from 'node:http'; import { readFileSync } from 'node:fs'; import { join, dirname, resolve } from 'node:path'; import { fileURLToPath } from 'node:url';
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..'), port = Number(process.argv[2] || 18991);
const out = await build({ entryPoints: [join(root, 'src/main.js')], bundle: true, format: 'iife', target: 'es2020', write: false,
  plugins: [{ name: 'web-platform', setup(b) { b.onResolve({ filter: /\/platform\.js$/ }, () => ({ path: join(root, 'test/platform.web.js') })); } }], external: ['fs', 'path', 'crypto'] });
const js = out.outputFiles[0].text; let offline = false;
createServer(async (q, s) => {
  const u = new URL(q.url, 'http://x');
  if (u.pathname === '/offline') { offline = u.searchParams.get('on') === '1'; s.writeHead(200); return s.end('ok'); }
  if (u.pathname === '/proxy' && offline) { for await (const c of q); s.writeHead(599); return s.end('{}'); }
  if (u.pathname === '/proxy') { let body = ''; for await (const c of q) body += c; try { const r = await fetch(u.searchParams.get('u'), { method: 'POST', headers: { 'X-KB': '1', 'Content-Type': 'application/json' }, body, signal: AbortSignal.timeout(8000) }); s.writeHead(r.status, { 'Content-Type': 'application/json' }); s.end(await r.text()); } catch (e) { s.writeHead(599); s.end('{}'); } return; }
  const map = { '/': ['www/index.html', 'text/html'], '/app.css': ['www/app.css', 'text/css'], '/freshbooks_style.css': ['www/freshbooks_style.css', 'text/css'], '/freshbooks_layout.css': ['www/freshbooks_layout.css', 'text/css'], '/brand-mark.svg': ['www/brand-mark.svg', 'image/svg+xml'], '/sql-wasm.wasm': ['node_modules/sql.js/dist/sql-wasm.wasm', 'application/wasm'] };
  if (u.pathname === '/app.js') { s.writeHead(200, { 'Content-Type': 'application/javascript' }); return s.end(js); }
  const m = map[u.pathname]; if (!m) { s.writeHead(404); return s.end(); }
  let data = readFileSync(join(root, m[0])); if (u.pathname === '/') data = Buffer.from(data.toString().replace(/<meta http-equiv="Content-Security-Policy"[^>]*>/, ''));
  s.writeHead(200, { 'Content-Type': m[1] }); s.end(data);
}).listen(port, '127.0.0.1', () => console.log('preview on http://127.0.0.1:' + port));
