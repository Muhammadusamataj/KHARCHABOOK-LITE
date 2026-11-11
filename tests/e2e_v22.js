const { chromium } = require('playwright');
const B=process.argv[2]; let fails=0; const ok=(c,m)=>{console.log((c?'PASS ':'FAIL ')+m); if(!c)fails++;};
(async()=>{ const b=await chromium.launch({executablePath:process.env.KB_CHROMIUM || undefined}); const p=await (await b.newContext({viewport:{width:1360,height:860}, acceptDownloads:true})).newPage();
 const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 const api=(path,opt={})=>p.evaluate(async([path,opt])=>{const r=await fetch(path,{method:opt.method||'GET',headers:{'X-KB':'1','Content-Type':'application/json'},body:opt.body?JSON.stringify(opt.body):undefined});return r.json();},[path,opt]);
 await p.goto(B+'/?view=ledger&id=sample-plot'); await p.waitForSelector('#quick');
 // quick entry qty x rate
 await p.fill('#qkDesc','E2E cement bags'); await p.keyboard.press('Escape');
 await p.click('#qkCat'); await p.keyboard.type('Cement'); await p.waitForTimeout(200); await p.keyboard.press('ArrowDown'); await p.keyboard.press('Enter');
 await p.fill('#qkQty','50'); await p.fill('#qkRate','1450'); await p.waitForTimeout(150);
 const amt=await p.inputValue('#qkAmt'); ok(amt.replace(/,/g,'')==='72500','qty × rate fills amount ('+amt+')');
 await p.keyboard.press('Enter'); await p.waitForTimeout(700);
 const ex=(await api('/api/ledger/sample-plot')).items||[]; const e=ex.find(x=>x.description==='E2E cement bags');
 ok(e && e.amount==72500 && e.category==='Material' && e.subcategory==='Cement' && e.rate==1450, 'quick entry saved with category › sub and rate '+JSON.stringify(e&&{a:e.amount,c:e.category,s:e.subcategory,r:e.rate}));
 // settings: add category via UI
 await p.goto(B+'/?view=settings&section=categories'); await p.waitForTimeout(500);
 const btn=await p.$('#ctName'); ok(!!btn,'Add category field present');
 if(btn){ await p.fill('#ctName','E2E Scaffolding'); await p.keyboard.press('Enter'); await p.waitForTimeout(600);
  const cats=await api('/api/categories?scope=plot'); const list=JSON.stringify(cats); ok(list.includes('E2E Scaffolding'),'custom category created through Settings'); }
 // duplicate blocked
 const dup=await api('/api/categories/manage/add',{method:'POST',body:{scope:'plot',name:'e2e scaffolding'}}); ok(dup.error || dup.ok===false,'duplicate category (case-insensitive) refused: '+JSON.stringify(dup).slice(0,90));
 // prefs persist
 await api('/api/prefs/set',{method:'POST',body:{table:{density:'compact'}}}); await p.reload(); await p.waitForTimeout(500);
 ok(await p.evaluate(()=>document.documentElement.classList.contains('compact')||document.body.classList.contains('compact')),'compact density pref applied after reload');
 await api('/api/prefs/set',{method:'POST',body:{table:{density:'comfortable'}}});
 // one-page summary download
 await p.goto(B+'/?view=report&id=sample-plot'); await p.waitForTimeout(600);
 await p.click('text=One-page summary'); await p.fill('textarea','Checked by E2E');
 // Desktop exports use the existing native Downloads save route. Verify actual saved bytes.
 const [saved]=await Promise.all([p.waitForResponse(r=>r.url().endsWith('/api/export/save')&&r.request().method()==='POST'), p.click('text=Download PDF')]);
 const result=await saved.json(); ok(saved.ok() && result.path,'desktop summary save succeeded');
 const fs=require('fs'); const buf=fs.readFileSync(result.path); const pages=(buf.toString('latin1').match(/\/Type\s*\/Page[^s]/g)||[]).length;
 ok(buf.slice(0,4).toString()==='%PDF' && pages===1,'one-page summary PDF downloaded, pages='+pages);
 ok(errs.length===0,'no page errors '+JSON.stringify(errs));
 await b.close(); process.exit(fails?1:0); })();
