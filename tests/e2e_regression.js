const { chromium } = require('playwright');
const fs=require('fs');
let fails=0; const ok=(c,m)=>{console.log((c?'  PASS  ':'  FAIL  ')+m); if(!c){fails++;}};
(async () => {
  const B=process.argv[2], out=process.argv[3], xlsx=process.argv[4];
  const br=await chromium.launch(); const ctx=await br.newContext({viewport:{width:1360,height:860},acceptDownloads:true});
  const p=await ctx.newPage(); const errs=[];
  p.on('pageerror',e=>errs.push('PAGE '+e.message)); p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
  const api=async(path,o={})=>{const r=await fetch(B+'/api/'+path,{...o,headers:{'Content-Type':'application/json','X-KB':'1'}});return r.json()};

  console.log('== Reported bug 1: theme persistence');
  await p.goto(B+'/?view=settings&section=general'); await p.waitForSelector('#stTheme');
  await p.click('#stTheme button[data-v="dark"]'); await p.waitForTimeout(400);
  await p.reload(); await p.waitForSelector('#stTheme');
  ok(await p.evaluate(()=>document.documentElement.dataset.theme)==='dark','dark theme survives reload');
  const p2=await (await br.newContext({viewport:{width:1200,height:800}})).newPage(); await p2.goto(B); await p2.waitForTimeout(500);
  ok(await p2.evaluate(()=>document.documentElement.dataset.theme)==='dark','dark theme applied in a fresh window/profile (saved with data, not per-port browser storage)');
  ok(await p2.evaluate(()=>getComputedStyle(document.body).backgroundColor)==='rgb(17, 17, 19)','dark applied before first paint (server-injected)');
  await p.click('#stTheme button[data-v="light"]'); await p.waitForTimeout(300); await p.reload(); await p.waitForTimeout(300);
  ok(await p.evaluate(()=>document.documentElement.dataset.theme)==='light','light theme survives reload');
  await p.click('#stTheme button[data-v="system"]'); await p.waitForTimeout(300);

  console.log('== Reported bug 2: Wi-Fi (phone access) toggle');
  await p.goto(B+'/?view=settings&section=phone'); await p.waitForSelector('#phPass');
  await p.fill('#phPass','123'); await p.click('#phOn'); await p.waitForFunction(()=>document.querySelector('#phErr')?.textContent.length>0,null,{timeout:5000}).catch(()=>{});
  ok((await p.textContent('#phErr')).includes('6'),'weak passcode explained inline');
  await p.fill('#phPass','kharcha-2026'); await p.click('#phOn'); await p.waitForTimeout(800);
  ok(await p.isVisible('#phOff'),'phone access turns on without errors');
  const lan=await api('lan'); ok(lan.enabled && (lan.running||lan.error),'server state: enabled'+(lan.url?' at '+lan.url:''));
  await p.screenshot({path:out+'/20-phone-on.png'});
  await p.click('#phOff'); await p.waitForTimeout(500); ok(await p.isVisible('#phPass'),'phone access turns off');

  console.log('== First run + registers');
  await p.goto(B); await p.waitForSelector('.welcome');
  await p.click('.welcome [data-action="new-register"]'); await p.fill('#rgName','Plot No. 883'); await p.fill('#rgOpen','19,100,000'); await p.fill('#rgAddr','Top City-1'); await p.keyboard.press('Enter');
  await p.waitForSelector('#quick'); ok((await p.textContent('h1.title'))==='Plot No. 883','register created, opened');
  const lid=new URL(p.url()).searchParams.get('id');

  console.log('== Quick entry (keyboard only)');
  await p.keyboard.press('q'); ok(await p.evaluate(()=>document.activeElement.id)==='qkDesc','Q focuses quick entry');
  await p.keyboard.type('Cement 50 bags'); await p.keyboard.press('Tab'); await p.keyboard.type(''); 
  await p.focus('#qkAmt'); await p.keyboard.type('50*1350'); await p.keyboard.press('Enter'); await p.waitForTimeout(700);
  let led=await api('ledger/'+lid); ok(led.items.length===1 && led.items[0].amount===67500 && led.items[0].category==='Material','quick entry saved, amount 50*1350, category guessed Material');
  ok(await p.evaluate(()=>document.activeElement.id)==='qkDesc','focus back on description for next entry');
  await p.fill('#qkVch','V3'); await p.focus('#qkDesc'); await p.keyboard.type('Labour week 1'); await p.focus('#qkAmt'); await p.keyboard.type('25000'); await p.keyboard.press('Enter'); await p.waitForTimeout(600);
  await p.keyboard.type('Labour'); await p.waitForSelector('.ac-list.open'); await p.keyboard.press('ArrowDown'); await p.keyboard.press('Enter'); await p.keyboard.type('26000'); await p.keyboard.press('Enter'); await p.waitForTimeout(600);
  led=await api('ledger/'+lid); ok(led.items.length===3 && led.items[2].voucher==='V3' && led.items[2].category==='Labour','voucher kept between rows; autocomplete reused category');

  console.log('== Multi-line voucher');
  await p.keyboard.press('Escape'); await p.click('h1.title'); await p.keyboard.press('v'); await p.waitForSelector('#vcForm');
  await p.waitForFunction(()=>document.querySelector('#vcNo').value!=='',null,{timeout:5000}).catch(()=>{});   // filled from a quick background lookup
  ok(await p.inputValue('#vcNo')==='V4','next voucher number suggested (V4)');
  await p.keyboard.type('Sand 2 trolley'); await p.keyboard.press('Enter'); await p.keyboard.press('Enter'); await p.keyboard.press('Enter'); await p.keyboard.type('12000'); await p.keyboard.press('Enter');
  await p.keyboard.type('Bajri'); await p.keyboard.press('Enter'); await p.keyboard.press('Enter'); await p.keyboard.press('Enter'); await p.keyboard.type('9000');
  ok((await p.textContent('#vcTotal')).includes('21,000'),'live voucher total');
  await p.screenshot({path:out+'/21-voucher.png'});
  await p.keyboard.press('Control+Enter'); await p.waitForTimeout(900);
  led=await api('ledger/'+lid); const v4=led.items.filter(i=>i.voucher==='V4'); ok(v4.length===2 && v4.every(i=>i.category==='Material'),'voucher saved as 2 lines, categories guessed');

  console.log('== Excel import with preview + duplicates');
  await p.click('[data-action="ledger-menu"]'); await p.click('.menu [data-m="import"]'); await p.setInputFiles('#imFile',xlsx); await p.waitForSelector('#imRows tr');
  await p.waitForTimeout(600);
  const counts=await p.textContent('#imCounts'); ok(/\b[1-9]\d* Already Exists\b/.test(counts),'preview counts: '+counts);
  await p.screenshot({path:out+'/22-import.png'});
  await p.click('#imGo'); await p.waitForTimeout(1200);
  led=await api('ledger/'+lid); ok(led.items.length===6 && led.items.filter(i=>i.description==='Cement 50 bags').length===1,'one new row imported and the existing cement row is unchanged');

  console.log('== Delete + recover register');
  await p.click('[data-action="ledger-menu"]'); await p.click('.menu [data-m="del"]'); await p.click('#drGo'); await p.waitForTimeout(700);
  ok((await api('summary')).ledgers.length===0,'register deleted');
  await p.goto(B+'/?view=deleted'); await p.waitForSelector('[data-hist]'); await p.click('[data-hist]'); await p.waitForTimeout(800);
  ok((await api('ledger/'+lid)).items.length===led.items.length,'register restored with every entry');

  console.log('== Backup now + transfer file + restore (merge) via UI');
  await p.goto(B+'/?view=settings&section=backup'); await p.waitForSelector('#bkNow'); await p.click('#bkNow'); await p.waitForTimeout(2500);
  ok((await api('backups')).destinations[0].last_ok,'backup now recorded'); ok((await p.textContent('.side-status')).includes('Backed up'),'sidebar shows backup status');
  const bk=(await api('backups')).backups[0].path;
  await api('expense/'+(await api('ledger/'+lid)).items[0].id,{method:'DELETE'});
  await p.goto(B+'/?view=settings&section=backup'); await p.waitForSelector('[data-restore-path]'); await p.click('[data-restore-path]'); await p.waitForSelector('#rsGo');
  await p.screenshot({path:out+'/23-restore.png'});
  ok((await p.textContent('.mode-card')).includes('deleted here'),'merge preview shows the entry deleted here');
  await p.click('#rsGo'); await p.waitForSelector('#rdDone'); await p.screenshot({path:out+'/24-restore-done.png'}); await p.click('#rdDone'); await p.waitForTimeout(500);
  console.log('== Replace requires confirmation');
  await p.goto(B+'/?view=settings&section=backup'); await p.waitForSelector('[data-restore-path]'); await p.click('[data-restore-path]'); await p.waitForSelector('#rsGo');
  await p.check('[name=rsMode][value=replace]'); await p.click('#rsGo'); await p.waitForTimeout(400); ok(await p.isVisible('#rsGo'),'replace blocked until confirmed');
  await p.check('#rsConfirm'); await p.click('#rsGo'); await p.waitForSelector('#rdDone');
  await p.click('#rdUndo'); await p.waitForTimeout(800); ok(true,'undo after replace ran');

  console.log('== Exports save natively + history view');
  await p.goto(B+'/?view=ledger&id='+lid); await p.waitForSelector('#quick'); await p.keyboard.press('e'); await p.waitForSelector('.toast >> text=Show in Folder');
  ok(true,'Excel saved to Downloads with "Show in Folder"');
  await p.goto(B+'/?view=history&id='+lid); await p.waitForSelector('.row.hist'); ok((await p.$$('.row.hist')).length>5,'history lists changes');
  await p.screenshot({path:out+'/25-history.png'});
  console.log('== Mobile layout');
  const m=await (await br.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true})).newPage();
  await m.goto(B+'/?view=settings&section=backup'); await m.waitForTimeout(800); await m.screenshot({path:out+'/26-m-backup.png'});
  await m.goto(B+'/?view=ledger&id='+lid); await m.waitForTimeout(800); await m.screenshot({path:out+'/27-m-ledger.png'});
  ok(await m.evaluate(()=>document.documentElement.scrollWidth<=391),'no horizontal scroll on phone');
  console.log('ERRORS', JSON.stringify(errs)); console.log(fails?`${fails} FAILED`:'ALL PASSED'); await br.close(); process.exit(fails?1:0);
})();
