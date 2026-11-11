// Drives the installed KharchaBook 2.2.0 UI: Settings › Software Updates › Check for Updates › Download › Install & Restart
const { chromium } = require('playwright');
(async()=>{const [B,out]=process.argv.slice(2);const b=await chromium.launch();const p=await (await b.newContext({viewport:{width:1360,height:860}})).newPage();
const log=m=>console.log(m);
await p.goto(B+'/?view=settings&section=updates'); await p.waitForSelector('#upCheck'); await p.waitForTimeout(500);
await p.screenshot({path:out+'/u1-before.png'});
await p.click('#upCheck'); await p.waitForSelector('#upDl',{timeout:30000}); await p.waitForTimeout(400);
log('AVAILABLE: '+(await p.textContent('.settings-group, main')).match(/KharchaBook [\d.]+ is available/)?.[0]);
await p.screenshot({path:out+'/u2-available.png'});
await p.click('#upDl'); await p.waitForSelector('#upInstall',{timeout:60000}); await p.waitForTimeout(400);
log('READY: '+((await p.textContent('main')).includes('Verified: publisher signature')));
await p.screenshot({path:out+'/u3-ready.png'});
await p.click('#upInstall'); await p.waitForSelector('#inGo'); await p.screenshot({path:out+'/u4-confirm.png'});
await p.click('#inGo'); await p.waitForTimeout(1500); await p.screenshot({path:out+'/u5-installing.png'}); log('INSTALL CLICKED');
await b.close();})();
