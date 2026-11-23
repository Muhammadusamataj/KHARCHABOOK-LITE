// Device test driver (debug builds only): evaluates a JS file inside the app's real WebView over USB.
// usage: node tools/device.mjs <adb> <script.js>      The script's last expression (may await) is printed as JSON.
// Set KB_DEVICE_PKG to target an isolated package (for example com.kharchabook.lite.pairingtest).
import { execFileSync } from 'node:child_process'; import { readFileSync } from 'node:fs';
const [adb, file] = process.argv.slice(2), pkg = process.env.KB_DEVICE_PKG || 'com.kharchabook.lite';
const adbArgs = [];
if (process.env.KB_ADB_PORT) adbArgs.push('-L', 'tcp:' + process.env.KB_ADB_PORT);
if (process.env.KB_ADB_SERIAL) adbArgs.push('-s', process.env.KB_ADB_SERIAL);
const sh = (...a) => execFileSync(adb, [...adbArgs, ...a], { encoding: 'utf8' }).trim(), wait = ms => new Promise(r => setTimeout(r, ms));
let pid = ''; for (let i = 0; i < 40 && !pid; i++) { try { pid = sh('shell', 'pidof', pkg); } catch {} if (!pid) await wait(500); }
if (!pid) { console.log(JSON.stringify({ error: 'app not running' })); process.exit(1); }
sh('forward', 'tcp:9334', `localabstract:webview_devtools_remote_${pid}`);
let page; for (let i = 0; i < 40 && !page; i++) { try { page = (await (await fetch('http://127.0.0.1:9334/json')).json()).find(p => /^(https?|capacitor):\/\/localhost/.test(p.url)); } catch {} if (!page) await wait(500); }
if (!page) { console.log(JSON.stringify({ error: 'webview not reachable' })); process.exit(1); }
let ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
const send = (id, expression) => new Promise(res => { const h = m => { const d = JSON.parse(m.data); if (d.id === id) { ws.removeEventListener('message', h); res(d); } }; ws.addEventListener('message', h); ws.send(JSON.stringify({ id, method: 'Runtime.evaluate', params: { expression, awaitPromise: true, returnByValue: true } })); });
if (process.env.KB_TEST_RELOAD === '1') {
  await send(101, `localStorage.setItem('kbtest','1'); location.reload(); true`);
  await wait(2500);
  ws.close();
  page = null;
  for (let i = 0; i < 40 && !page; i++) { try { page = (await (await fetch('http://127.0.0.1:9334/json')).json()).find(p => /^(https?|capacitor):\/\/localhost/.test(p.url)); } catch {} if (!page) await wait(250); }
  if (!page) { console.log(JSON.stringify({ error: 'webview not reachable after reload' })); process.exit(1); }
  ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  await send(102, `new Promise(r=>{const t=setInterval(()=>{if(window.__kbTest){clearInterval(t);r(true)}},100);setTimeout(()=>{clearInterval(t);r(false)},20000)})`);
}
const expr = `(async()=>{const w=ms=>new Promise(r=>setTimeout(r,ms)),$=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)],set=(s,v)=>{const e=$(s);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));};for(let i=0;i<40&&!$('#app').firstChild;i++)await w(250);const __r=await (async()=>{${readFileSync(file, 'utf8')}})();return JSON.stringify(__r)})()`;
const out = await send(1, expr);
console.log(out.result?.exceptionDetails ? JSON.stringify({ exception: out.result.exceptionDetails.exception?.description || out.result.exceptionDetails.text }) : out.result?.result?.value);
ws.close();
