const { chromium } = require('playwright');
const [B,dir,out,mobile]=process.argv.slice(2); let fails=0; const ok=(c,m)=>{console.log((c?'PASS ':'FAIL ')+m); if(!c)fails++;};
(async()=>{const b=await chromium.launch({executablePath:process.env.KB_CHROMIUM || undefined});
const ctx=await b.newContext(mobile?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1360,height:860}});const p=await ctx.newPage();const errs=[];
p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error'&&!/40[04]/.test(m.text()))errs.push(m.text())});
const api=(path,o={})=>p.evaluate(async([path,o])=>{const r=await fetch('/api/'+path,{method:o.method||'GET',headers:{'X-KB':'1','Content-Type':'application/json'},body:o.body?JSON.stringify(o.body):undefined});return r.json()},[path,o]);
const shot=async n=>{await p.waitForTimeout(350);await p.screenshot({path:`${out}/${mobile?'m-':''}${n}.png`})};
await p.goto(B+'/?view=ledger&id=sample-plot'); await p.waitForSelector(mobile?'.m-row':'#quick');
// new expense with 2 photos + PDF
if(mobile) await p.evaluate(()=>KB.openExpense({ledgerId:'sample-plot'})); else await p.keyboard.press('n'); await p.waitForSelector('#exForm');
await p.fill('#exDesc','Cement 50 bags Ali Traders'); await p.fill('#exAmt','72500');
const picks=await p.$$('#exAtt input[data-pick]'); ok(picks.length===(mobile?2:1), (mobile?'Take Photo + Choose File':'Add Bill or Receipt')+' offered');
if(mobile){ ok(await picks[0].getAttribute('capture')==='environment','Take Photo uses the camera (capture=environment)'); }
await picks[picks.length-1].setInputFiles([dir+'/bill_photo.jpg',dir+'/receipt2.png',dir+'/invoice.pdf']);
await p.waitForTimeout(400);
ok((await p.$$('#exAtt .att-tile.pending')).length===3,'3 files previewed before upload'); ok(await p.isVisible('#exAtt [data-compress]'),'optional photo compression offered');
await shot('01-new-expense-pending');
await picks[picks.length-1].setInputFiles([dir+'/virus.jpg']); await p.waitForTimeout(200);
await p.click('#exSave'); await p.waitForSelector('#exForm',{state:'detached',timeout:20000}).catch(()=>{});
await p.waitForTimeout(1200);
const led=(await api('ledger/sample-plot')).items; const e=led.find(x=>x.description==='Cement 50 bags Ali Traders');
ok(e && e.att===3,'expense saved with 3 attachments (malicious file refused) att='+(e&&e.att));
const at=await api('expense/'+e.id+'/attachments'); ok(at.items.map(a=>a.mime).join()==='image/jpeg,image/png,application/pdf','types stored: '+at.items.map(a=>a.name).join(', '));
await shot('02-register-clip');
const clip=p.locator(`[data-att="${e.id}"]:visible`).first(); ok(await clip.count()>0,'paperclip shown in the register');
await clip.click(); await p.waitForSelector('.viewer .vw-img'); await shot('03-viewer-photo');
ok((await p.textContent('.vw-sub')).includes('1 of 3'),'viewer shows 1 of 3');
await p.keyboard.press('ArrowRight'); await p.waitForTimeout(200); await p.keyboard.press('ArrowRight'); await p.waitForTimeout(500);
ok(await p.$(mobile?'.vw-pdfcard':'.vw-pdf'),'PDF shown in the viewer'); await shot('04-viewer-pdf');
await p.keyboard.press('ArrowLeft'); await p.waitForTimeout(200);
await p.click('.vw-btn[data-zoom]'); await p.waitForTimeout(200); ok(await p.$('.vw-stage.zoom'),'View original size'); await shot('05-viewer-original');
await p.keyboard.press('Escape'); await p.waitForTimeout(250); ok(!(await p.$('.viewer')),'Esc closes viewer');
// edit entry: attachment section, remove with confirmation, undo
await p.evaluate(id=>KB.openExpense({item:KB.S.items.find(x=>x.id===id)}),e.id); await p.waitForSelector('#exAtt .att-tile:not(.pending)');
await p.waitForTimeout(400); await shot('06-edit-attachments');
ok((await p.textContent('#exAtt .att-count')).trim()==='3','attachment count 3');
await p.click('#exAtt [data-rm="1"]'); await p.waitForSelector('#exAtt .att-tile.confirm'); await shot('07-remove-confirm');
await p.click('#exAtt [data-rm-yes]'); await p.waitForTimeout(800);
ok((await api('expense/'+e.id+'/attachments')).items.length===2,'removed after confirmation');
await p.click('.toast button:has-text("Undo")').catch(()=>{}); await p.waitForTimeout(800);
ok((await api('expense/'+e.id+'/attachments')).items.length===3,'Undo restores it');
// add one more to existing via edit
const pk=await p.$$('#exAtt input[data-pick]'); await pk[pk.length-1].setInputFiles([dir+'/receipt2.png']); await p.waitForTimeout(200);
await p.click('#exSave'); await p.waitForTimeout(1500);
ok((await api('expense/'+e.id+'/attachments')).items.length===4,'attachment added while editing');
// recover from Recently Deleted
const a0=(await api('expense/'+e.id+'/attachments')).items[3]; await api('attachment/'+a0.id,{method:'DELETE'});
await p.goto(B+'/?view=deleted'); await p.waitForTimeout(800); await shot('08-recently-deleted');
const del=(await api('deleted')).items.find(x=>x.entity==='attachment'); ok(!!del,'removed receipt listed in Recently Deleted');
ok(errs.length===0,'no page errors '+JSON.stringify(errs));
await b.close(); process.exit(fails?1:0);})();
