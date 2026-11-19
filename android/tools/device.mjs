// Device test driver (debug builds only): evaluates a JS file inside the app's real WebView over USB.
// usage: node tools/device.mjs <adb> <script.js>      The script's last expression (may await) is printed as JSON.
import { execFileSync } from 'node:child_process'; import { readFileSync } from 'node:fs';
const [adb, file] = process.argv.slice(2), pkg = 'com.kharchabook.lite';
const sh = (...a) => execFileSync(adb, a, { encoding: 'utf8' }).trim(), wait = ms => new Promise(r => setTimeout(r, ms));
let pid = ''; for (let i = 0; i < 40 && !pid; i++) { try { pid = sh('shell', 'pidof', pkg); } catch {} if (!pid) await wait(500); }
if (!pid) { console.log(JSON.stringify({ error: 'app not running' })); process.exit(1); }
sh('forward', 'tcp:9334', `localabstract:webview_devtools_remote_${pid}`);
let page; for (let i = 0; i < 40 && !page; i++) { try { page = (await (await fetch('http://127.0.0.1:9334/json')).json()).find(p => p.url.startsWith('https://localhost')); } catch {} if (!page) await wait(500); }
if (!page) { console.log(JSON.stringify({ error: 'webview not reachable' })); process.exit(1); }
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
const expr = `(async()=>{const w=ms=>new Promise(r=>setTimeout(r,ms)),$=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)],set=(s,v)=>{const e=$(s);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));};for(let i=0;i<40&&!$('#app').firstChild;i++)await w(250);const __r=await (async()=>{${readFileSync(file, 'utf8')}})();return JSON.stringify(__r)})()`;
ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: expr, awaitPromise: true, returnByValue: true } }));
const out = await new Promise(res => { ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id === 1) res(d); }; });
console.log(out.result?.exceptionDetails ? JSON.stringify({ exception: out.result.exceptionDetails.exception?.description || out.result.exceptionDetails.text }) : out.result?.result?.value);
ws.close();
