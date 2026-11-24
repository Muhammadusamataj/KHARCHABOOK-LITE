const { readFileSync } = require('node:fs');
const { chromium } = require(process.env.QP_PLAYWRIGHT);
const html=readFileSync(process.argv[2],'utf8'), url='http://127.0.0.1:19703/';
const views={
  accounts:['Accounts','Account balances'], report:['Trial balance','Trial balance'],
  payables:['Supplier bill'], receipt:['Receipt viewer'], projects:['Plot 08 · Foundation'],
  search:['Search entries','Matching entries'], settings:['Settings'], pair:['Pair this phone'],
  offline:['Saved on this phone'], conflict:['Entry needs review'], hisab:['Mera Hisaab'],
  udhaar:['Udhaar'], party:['Party ledger'], mobileproject:['Project summary']
};
async function main(){
  const browser=await chromium.launch();
  let cases=0, failures=0;
  try{
    for(const [index,[screen,[heading,tableName]]] of Object.entries(views).entries()) for(const theme of ['light','dark']){
      const page=await browser.newPage({viewport:{width:index<7?1440:392,height:850},colorScheme:theme});
      await page.route('**/*',r=>r.request().url().startsWith(url)?r.fulfill({contentType:'text/html',body:html}):r.abort());
      await page.goto(url+'?screen='+screen+'&theme='+theme);
      await page.locator('h1').waitFor();
      const checks={
        oneMain:await page.getByRole('main').count()===1,
        oneExactHeading:await page.getByRole('heading',{level:1}).count()===1&&await page.getByRole('heading',{name:heading,level:1,exact:true}).count()===1,
        workflowSelector:await page.getByRole('combobox',{name:'Choose a workflow concept',exact:true}).count()===1,
        themeLink:await page.getByRole('link',{name:'Switch theme',exact:true}).count()===1
      };
      const excerpts=[];
      if(tableName){
        const table=page.getByRole('table',{name:tableName,exact:true});
        checks.namedTable=await table.count()===1;
        const headers=page.getByRole('columnheader');
        checks.explicitColumnScopes=await headers.count()>0&&await headers.evaluateAll(x=>x.every(e=>e.getAttribute('scope')==='col'));
        excerpts.push(...(await page.getByRole('table').ariaSnapshot()).split('\n').filter(l=>/table|columnheader/.test(l)).slice(0,5));
      }
      if(screen==='search'||screen==='pair'){
        const field=screen==='search'?page.getByRole('searchbox',{name:'Description, voucher, date or amount',exact:true}):page.getByRole('textbox',{name:'Six-digit PIN',exact:true});
        checks.namedInput=await field.count()===1;
        if(checks.namedInput)excerpts.push(await field.ariaSnapshot());
      }
      const failed=Object.entries(checks).filter(([,ok])=>!ok).map(([key])=>key);
      cases++;if(failed.length)failures++;
      console.log(JSON.stringify({screen,theme,checks,failed,excerpts,status:failed.length?'FAIL':'PASS'}));
      await page.close();
    }
  } finally { await browser.close(); }
  console.log(JSON.stringify({cases,pass:cases-failures,fail:failures}));
  if(failures)process.exitCode=1;
}
main().catch(e=>{console.error(e);process.exitCode=1});
