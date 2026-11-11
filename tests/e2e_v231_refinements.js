const { chromium } = require('playwright');
const [B,out]=process.argv.slice(2); let fails=0; const ok=(c,m)=>{console.log((c?'PASS ':'FAIL ')+m); if(!c)fails++;};
(async()=>{const b=await chromium.launch({executablePath:process.env.KB_CHROMIUM || undefined});
const ctx=await b.newContext({viewport:{width:1360,height:860},locale:'en-GB'});const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));
const items=()=>p.evaluate(async()=>(await fetch('/api/ledger/sample-plot').then(r=>r.json())).items);
const cnt=async d=>(await items()).filter(x=>x.description===d).length;
await p.goto(B+'/?view=ledger&id=sample-plot');await p.waitForSelector('#quick');
// 1. double submission
await p.fill('#qkDesc','DBL quick');await p.fill('#qkAmt','100');await p.focus('#qkAmt');await p.keyboard.press('Enter');await p.keyboard.press('Enter');await p.keyboard.press('Enter');await p.waitForTimeout(1500);
ok(await cnt('DBL quick')===1,'quick entry: Enter ×3 saves once');
await p.keyboard.press('Escape');await p.evaluate(()=>KB.openExpense({ledgerId:'sample-plot'}));await p.waitForSelector('#exForm');
await p.fill('#exDesc','DBL sheet');await p.fill('#exAmt','200');await p.keyboard.press('Control+Enter');await p.keyboard.press('Control+Enter');await p.waitForTimeout(1500);
ok(await cnt('DBL sheet')===1,'expense sheet: Ctrl+Enter ×2 saves once');
await p.evaluate(()=>KB.openVoucher({ledgerId:'sample-plot'}));await p.waitForSelector('#vcForm');
await p.fill('.l-desc','DBL voucher');await p.fill('.l-amt','300');await p.keyboard.press('Control+Enter');await p.keyboard.press('Control+Enter');await p.waitForTimeout(1500);
ok(await cnt('DBL voucher')===1,'voucher: Ctrl+Enter ×2 saves once');
// 2. Save & New still fast: two different entries in a row
await p.evaluate(()=>KB.openExpense({ledgerId:'sample-plot'}));await p.waitForSelector('#exForm');
await p.fill('#exDesc','Fast A');await p.fill('#exAmt','10');await p.click('#exAgain');await p.waitForTimeout(900);
await p.fill('#exDesc','Fast B');await p.fill('#exAmt','20');await p.click('#exAgain');await p.waitForTimeout(900);
ok(await cnt('Fast A')===1&&await cnt('Fast B')===1,'Save & New: consecutive entries each saved once');
ok(await p.evaluate(()=>document.activeElement.id)==='exDesc','Save & New: focus back on Description');
// 3. duplicate notice (non-blocking)
await p.fill('#exDesc','Fast A');await p.fill('#exAmt','10');await p.click('#exSave');await p.waitForTimeout(1200);
ok(await cnt('Fast A')===2,'possible duplicate still saved');
const tt=await p.textContent('#toasts');ok(/possible duplicate/i.test(tt)&&/Undo/.test(tt),'possible-duplicate notice with Undo: '+tt.replace(/\s+/g,' ').slice(0,120));
await p.screenshot({path:out+'/r1-duplicate-toast.png'});
// 4. draft recovery
await p.evaluate(()=>KB.openExpense({ledgerId:'sample-plot'}));await p.waitForSelector('#exForm');
await p.fill('#exDesc','Half typed bill');await p.fill('#exAmt','4,500');
await p.mouse.click(30,400);await p.waitForTimeout(400); ok(!(await p.$('#exForm')),'sheet dismissed by clicking outside');
await p.reload();await p.waitForSelector('#quick');   // also survives a restart of the window
await p.evaluate(()=>KB.openExpense({ledgerId:'sample-plot'}));await p.waitForSelector('#exForm');
ok(await p.inputValue('#exDesc')==='Half typed bill'&&await p.inputValue('#exAmt')==='4,500','unsaved entry restored after dismissal + reload');
ok(await p.isVisible('#exDraft'),'restored-draft note shown');await p.screenshot({path:out+'/r2-draft.png'});
await p.click('#exSave');await p.waitForTimeout(1000);
await p.evaluate(()=>KB.openExpense({ledgerId:'sample-plot'}));await p.waitForSelector('#exForm');
ok(await p.inputValue('#exDesc')===''&&!(await p.$('#exDraft')),'draft cleared once saved');
ok(await cnt('Half typed bill')===1,'draft is never saved as a transaction by itself');
await p.keyboard.press('Escape');await p.waitForTimeout(300);
await p.evaluate(()=>KB.openExpense({ledgerId:'sample-plot'}));await p.waitForSelector('#exForm');ok(!(await p.$('#exDraft')),'empty sheet dismissed: no draft');
await p.keyboard.press('Escape');await p.waitForTimeout(300);
// 5. last-used date expires on a new day
await p.evaluate(()=>{KB.setLastDate('2026-03-05');});
let dd=await p.evaluate(()=>KB.defaultDate()); ok(dd==='2026-03-05','same day: last used date kept for batch entry');
await p.evaluate(()=>{KB.S.lastDateOn='2000-01-01';}); dd=await p.evaluate(()=>KB.defaultDate()); ok(dd===new Date().toLocaleDateString('en-CA'),'next day: default date is today again');
// 6. report: earlier months listed
await p.goto(B+'/?view=report&id=sample-plot');await p.waitForSelector('#rpPeriod');
const opts=await p.$$eval('#rpPeriod option',o=>o.map(x=>x.textContent));ok(opts.includes('March 2026')&&opts.includes('July 2026')&&opts[0]==='All Time','report periods include past months: '+opts.join(' | '));
await p.selectOption('#rpPeriod','m:2026-07');await p.waitForTimeout(400);
const fig=await p.textContent('#rpFigs');ok(/Expenses \(5\)/.test(fig)&&/Rs 559,875/.test(fig)&&/Rs 20,319,000/.test(fig)&&/Rs 20,878,875/.test(fig),'July 2026: 5 entries Rs 559,875, b/f 20,319,000, closing 20,878,875 (checked independently) · '+fig.replace(/\s+/g,' '));
const fb=await p.textContent('#rpFigs');ok(/Brought forward/.test(fb),'brought-forward balance shown for a past month');
await p.screenshot({path:out+'/r3-report-month.png'});
// 7. date fields in DD/MM/YYYY with the en-GB app locale
await p.goto(B+'/?view=ledger&id=sample-plot');await p.waitForSelector('#qkDate');await p.screenshot({path:out+'/r4-date-en-GB.png',clip:{x:276,y:380,width:700,height:60}});
// 8. compression off by default on PC
await p.evaluate(()=>KB.openExpense({ledgerId:'sample-plot'}));await p.waitForSelector('#exAtt');
const pk=await p.$$('#exAtt input[data-pick]');await pk[pk.length-1].setInputFiles([out+'/bill_photo.jpg']);await p.waitForTimeout(300);
ok(!(await p.isChecked('#exAtt [data-compress]')),'PC: photos keep original bytes unless Compress is ticked');
await p.keyboard.press('Escape');
ok(errs.length===0,'no page errors '+JSON.stringify(errs));
await b.close();
// phone: toast width + compression default on
const m=await (await b.browserType().launch({executablePath:process.env.KB_CHROMIUM || undefined})).newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2});
const q=await m.newPage();await q.goto(B+'/?view=ledger&id=sample-plot');await q.waitForTimeout(800);
await q.evaluate(()=>KB.toast({text:'Entry saved · 3 attached, 1 not attached',sub:'Only JPG, PNG, WEBP photos and PDF files can be attached.',err:true,duration:0,action:'Open Entry'}));await q.waitForTimeout(500);
const w=await q.$eval('.toast',e=>e.getBoundingClientRect().width);ok(w>300,'phone: toast uses the screen width ('+Math.round(w)+'px of 390)');await q.screenshot({path:out+'/r5-phone-toast.png'});
await q.evaluate(()=>KB.openExpense({ledgerId:'sample-plot'}));await q.waitForSelector('#exAtt');const pk2=await q.$$('#exAtt input[data-pick]');await pk2[pk2.length-1].setInputFiles([out+'/bill_photo.jpg']);await q.waitForTimeout(300);
ok(await q.isChecked('#exAtt [data-compress]'),'phone: Compress photos on by default');
process.exit(fails?1:0);})();
