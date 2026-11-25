const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {chromium}=require(process.env.QP_PLAYWRIGHT);
const html=readFileSync(process.argv[2],'utf8'),root='http://127.0.0.1:19708/';
async function main(){
 const browser=await chromium.launch();
 let cases=0,passes=0;
 try{
  for(const width of [360,392,412])for(const theme of ['light','dark']){
   const page=await browser.newPage({viewport:{width,height:850},colorScheme:theme,reducedMotion:'reduce'});
   const errors=[],requests=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.route('**/*',r=>{
    if(r.request().url().startsWith(root)&&r.request().method()==='GET')return r.fulfill({contentType:'text/html',body:html});
    requests.push(r.request().method());return r.abort();
   });
   await page.goto(root+'?theme='+theme+'&state=stale');
   const refresh=page.getByRole('button',{name:'Refresh snapshot'});
   await refresh.waitFor();
   const ax=await page.context().newCDPSession(page);
   await ax.send('Accessibility.enable');
   const {root:dom}=await ax.send('DOM.getDocument');
   const {nodeId}=await ax.send('DOM.querySelector',{nodeId:dom.nodeId,selector:'#live'});
   const {node}=await ax.send('DOM.describeNode',{nodeId});
   const status=async()=>{
    const {nodes}=await ax.send('Accessibility.getPartialAXTree',{backendNodeId:node.backendNodeId,fetchRelatives:true});
    const target=nodes.find(n=>n.backendDOMNodeId===node.backendNodeId);
    const props=Object.fromEntries((target?.properties||[]).map(p=>[p.name,p.value.value]));
    const text=nodes.filter(n=>n.role?.value==='StaticText').map(n=>n.name?.value).filter(Boolean);
    return {exposed:target?.ignored===false,role:target?.role?.value||null,live:props.live||null,atomic:props.atomic??null,text};
   };
   const initial=await status();
   await refresh.click();
   await page.getByRole('status').getByText('Checking for a Windows snapshot…',{exact:true}).waitFor();
   const busy=await status();
   await page.getByRole('status').getByText('Preview only. Snapshot and phone entries are unchanged.',{exact:true}).waitFor();
   const done=await status();
   assert.ok(await refresh.evaluate(e=>document.activeElement===e));
   assert.deepEqual(requests,[]);assert.deepEqual(errors,[]);
   const valid=n=>n.exposed&&n.role==='status'&&n.live==='polite'&&n.atomic===true;
   const ok=valid(initial)&&valid(busy)&&valid(done)&&busy.text.includes('Checking for a Windows snapshot…')&&done.text.includes('Preview only. Snapshot and phone entries are unchanged.');
   console.log(JSON.stringify({width,theme,initial,busy,done,focusReturned:true,requests:0,status:ok?'PASS':'FAIL'}));
   cases++;if(ok)passes++;
   await page.close();
  }
 }finally{await browser.close()}
 console.log(JSON.stringify({cases,passes,failures:cases-passes}));
 if(cases!==passes)process.exitCode=1;
}
main().catch(e=>{console.error(e);process.exitCode=1});
