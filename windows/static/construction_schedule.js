/* Construction planning uses the existing Project File originals. */
(function(){
const K=window.KB, {$,esc,api}=K;
K.openConstructionSchedule=async function(lid){
 try {
  const endpoint='construction-schedule?'+new URLSearchParams({ledger:lid});
  let state=await api(endpoint), selected=null, editing=null, photoIds=[], uploadedFiles=new Map();
  const sh=K.openSheet(`<div class="sheet xwide qp-construction-sheet" role="dialog" aria-modal="true" aria-labelledby="scheduleTitle">
   <div class="sheet-head qp-construction-head"><div><div class="qp-schedule-overline">PROJECT WORKSPACE / PROGRESS</div><h2 id="scheduleTitle">Construction Schedule</h2><p class="muted">Plans and site diary are separate from expenses.</p></div><button type="button" class="icon-btn" data-close aria-label="Close">${K.I.x}</button></div>
   <div class="sheet-body qp-construction-body" tabindex="0" role="region" aria-label="Schedule and site diary"><div class="qp-construction-intro"><div class="qp-schedule-overline">SITE OPERATIONS</div><h3>Milestones & site progress</h3><p>Plan work, record progress and keep photos separate from the financial ledger.</p></div><section class="qp-construction-milestones"><div class="qp-construction-section-head"><div><span>01 / SCHEDULE</span><h3>Project milestones</h3></div><div class="actions"><button type="button" class="btn primary" id="scNew">Add Milestone</button></div></div>
   <div id="scList" class="list"></div></section>
   <form id="scMilestone" class="form-grid qp-schedule-editor" hidden><h3 class="c6">Milestone details</h3>
    <div class="field c3"><label for="scTitle">Title</label><input id="scTitle" class="input" maxlength="150" required></div>
    <div class="field c3"><label for="scTargetKind">Planned target</label><select id="scTargetKind" class="input"><option value="none">Not set</option><option value="date">Full date</option><option value="month">Month and year</option><option value="unknown">Day and month (year unconfirmed)</option></select><input id="scTarget" type="date" class="input" aria-label="Planned date" hidden><input id="scTargetMonth" type="month" class="input" aria-label="Planned month and year" hidden><span id="scUnknownTarget" hidden><label for="scTargetDay">Day</label><input id="scTargetDay" type="number" class="input" min="1" max="31" aria-label="Day of month"><label for="scTargetMonthNumber">Month</label><select id="scTargetMonthNumber" class="input" aria-label="Month">${Array.from({length:12},(_,i)=>`<option value="${String(i+1).padStart(2,'0')}">${new Date(2000,i,1).toLocaleString('en',{month:'long'})}</option>`).join('')}</select></span></div>
    <div class="field c2"><label for="scStart">Actual start</label><input id="scStart" class="input" type="date"></div>
    <div class="field c2"><label for="scFinish">Actual finish</label><input id="scFinish" class="input" type="date"></div>
    <div class="field c2"><label for="scStatus">Status</label><select id="scStatus" class="input"><option>Planned</option><option>In Progress</option><option>Completed</option><option>Delayed</option></select></div>
    <div class="field c2"><label for="scOrder">Order</label><input id="scOrder" class="input" type="number" step="1" value="0"></div>
    <div class="field c6"><label for="scNotes">Notes</label><textarea id="scNotes" class="input" maxlength="4000"></textarea></div>
    <button type="submit" class="btn primary c3">Save milestone</button><button type="button" class="btn c3" id="scCancelMilestone">Cancel</button></form>
   <section id="scDiary" class="qp-construction-diary" hidden><div class="qp-construction-section-head"><div><span>02 / SITE DIARY</span><h3 id="scDiaryTitle"></h3></div></div><div id="scEntries"></div><button class="btn" type="button" id="scAddProgress">Add Progress</button>
    <form id="scProgress" class="form-grid qp-schedule-editor" hidden><h3 class="c6" id="scProgressTitle">Progress entry</h3>
     <div class="field c3"><label for="scDate">Work date</label><input id="scDate" class="input" type="date" required></div>
     <div class="field c3"><label for="scTime">Work time (optional)</label><input id="scTime" class="input" type="time"></div>
     <div class="field c3"><label for="scPercent">Physical progress %</label><input id="scPercent" class="input" type="number" min="0" max="100" step="1" required></div>
     <div class="field c6"><label for="scDescription">Work description</label><input id="scDescription" class="input" maxlength="1000" required></div>
     <div class="field c6"><label for="scProgressNotes">Notes</label><textarea id="scProgressNotes" class="input" maxlength="4000"></textarea></div>
     <div class="field c6"><label for="scPhotos">Add site photos</label><input id="scPhotos" class="input" type="file" multiple accept="image/jpeg,image/png,image/webp"><span id="scPhotosState" class="hint"></span></div>
     <button type="submit" class="btn primary c3" id="scSaveProgress">Save progress</button><button type="button" class="btn c3" id="scCancelProgress">Cancel</button></form></section>
   </div><div class="sheet-foot qp-construction-foot"><button type="button" class="btn" data-close>Close</button></div></div>`);
  const F=id=>$('#'+id,sh);
  const sorted=items=>items.map((row,index)=>({row,index})).sort((a,b)=>b.row.date.localeCompare(a.row.date)||(b.row.time||'').localeCompare(a.row.time||'')||b.row.created_at.localeCompare(a.row.created_at)||b.index-a.index).map(x=>x.row);
  const targetLabel=value=>!value?'No target':value.startsWith('--')?`${value.slice(8,10) || value.slice(5,7)}/${value.slice(2,4)} (year unconfirmed)`:value.length===7?`${value.slice(5,7)}/${value.slice(0,4)} (month)`:value.split('-').reverse().join('/');
  const compare=m=>{
   if(!m.actual_finish || !m.target || m.target.startsWith('--'))return 'Timing unknown';
   const actual=m.target.length===7?m.actual_finish.slice(0,7):m.actual_finish;
   return actual>m.target?'Delayed':actual<m.target?'Early':'On time';
  };
  async function reload(){ state=await api(endpoint); if(selected)selected=state.milestones.find(m=>m.id===selected.id)||null; draw(); }
  function draw(){
   F('scList').innerHTML=[...state.milestones].sort((a,b)=>{const x=a.target&&!a.target.startsWith('--')?a.target:'';const y=b.target&&!b.target.startsWith('--')?b.target:'';return Number(!x)-Number(!y)||(x&&y?x.localeCompare(y):0)||a.order-b.order||a.title.localeCompare(b.title);}).map(m=>{
    const latest=sorted(m.progress)[0];
    return `<div class="settings-row"><div class="main"><b>${esc(m.title)}</b><div class="muted">Planned ${esc(targetLabel(m.target))} · ${esc(m.status)} · ${latest?latest.percent+'%':'No progress yet'} · ${esc(compare(m))}</div>${latest?`<progress value="${latest.percent}" max="100" aria-label="${esc(m.title)} progress"></progress>`:''}</div><button type="button" class="btn sm" data-schedule-view="${esc(m.id)}">View Progress</button><button type="button" class="btn sm" data-schedule-edit="${esc(m.id)}">Edit</button></div>`;
   }).join('')||'<p class="muted">No milestones yet. Add your first planned stage.</p>';
   F('scDiary').hidden=!selected;
   if(!selected)return;
   F('scDiaryTitle').textContent=selected.title+' — Progress History';
   F('scEntries').innerHTML=sorted(selected.progress).map(e=>`<div class="settings-row"><div class="main"><b>${esc(e.date)}${e.time?' '+esc(e.time):''} · ${e.percent}% · ${esc(e.description)}</b><div class="muted">${esc(e.notes)} · Added ${esc(e.created_at)}${e.revision>1?' · Corrected':''}</div></div><button type="button" class="btn sm" data-entry-photos="${esc(e.id)}">View Photos (${e.documents.length})</button><button type="button" class="btn sm" data-entry-edit="${esc(e.id)}">Correct</button><button type="button" class="btn sm" data-entry-history="${esc(e.id)}">History</button></div>`).join('')||'<p class="muted">No progress entries yet.</p>';
  }
  function targetFields(){const kind=F('scTargetKind').value;F('scTarget').hidden=kind!=='date';F('scTargetMonth').hidden=kind!=='month';F('scUnknownTarget').hidden=kind!=='unknown';}
  F('scTargetKind').onchange=targetFields;
  function targetValue(){const kind=F('scTargetKind').value;if(kind==='none')return '';if(kind==='date'){if(!F('scTarget').value)throw Error('Choose the planned date.');return F('scTarget').value;}if(kind==='month'){if(!F('scTargetMonth').value)throw Error('Choose the planned month and year.');return F('scTargetMonth').value;}const day=Number(F('scTargetDay').value),month=Number(F('scTargetMonthNumber').value),d=new Date(Date.UTC(2000,month-1,day));if(!Number.isInteger(day)||day<1||d.getUTCMonth()!==month-1||d.getUTCDate()!==day)throw Error('Choose a valid day and month.');return '--'+String(month).padStart(2,'0')+'-'+String(day).padStart(2,'0');}
  function milestone(m){
   editing=m; F('scMilestone').hidden=false; F('scDiary').hidden=true;
   F('scTitle').value=m?.title||'';const target=m?.target||'';F('scTargetKind').value=!target?'none':target.startsWith('--')?'unknown':target.length===7?'month':'date'; F('scTarget').value=target.length===10&&!target.startsWith('--')?target:'';F('scTargetMonth').value=target.length===7?target:'';F('scTargetDay').value=target.startsWith('--')?Number(target.slice(5,7)):'';F('scTargetMonthNumber').value=target.startsWith('--')?target.slice(2,4):'01';targetFields();F('scStart').value=m?.actual_start||'';F('scFinish').value=m?.actual_finish||'';
   F('scStatus').value=m?.status||'Planned';F('scOrder').value=m?.order??0;F('scNotes').value=m?.notes||'';F('scTitle').focus();
  }
  function progress(e){
   editing=e;photoIds=[...(e?.documents||[])];uploadedFiles=new Map();F('scProgress').hidden=false;F('scProgressTitle').textContent=e?'Correct progress':'Add progress';
   F('scDate').value=e?.date||K.defaultDate();F('scTime').value=e?.time||'';F('scPercent').value=e?.percent??'';F('scDescription').value=e?.description||'';F('scProgressNotes').value=e?.notes||'';F('scPhotos').value='';
   F('scPhotosState').textContent=photoIds.length?`${photoIds.length} existing photos retained`:'';F('scDescription').focus();
  }
  F('scNew').onclick=()=>milestone(null);
  F('scCancelMilestone').onclick=()=>{F('scMilestone').hidden=true;draw();};
  F('scAddProgress').onclick=()=>progress(null);
  F('scPhotos').onchange=()=>{uploadedFiles=new Map();};
  F('scCancelProgress').onclick=()=>{F('scProgress').hidden=true;editing=null;};
  F('scList').onclick=e=>{
   const b=e.target.closest('[data-schedule-view],[data-schedule-edit]');if(!b)return;
   const m=state.milestones.find(x=>x.id===(b.dataset.scheduleView||b.dataset.scheduleEdit));if(!m)return;
   if(b.dataset.scheduleEdit)milestone(m);else{selected=m;F('scMilestone').hidden=true;F('scProgress').hidden=true;draw();}
  };
  F('scEntries').onclick=async e=>{
   const b=e.target.closest('[data-entry-photos],[data-entry-edit],[data-entry-history]');if(!b)return;
   const entry=selected.progress.find(x=>x.id===(b.dataset.entryPhotos||b.dataset.entryEdit||b.dataset.entryHistory));if(!entry)return;
   if(b.dataset.entryEdit)return progress(entry);
   try {
    if(b.dataset.entryHistory){
     const h=await api('construction-progress-history?'+new URLSearchParams({ledger:lid,id:entry.id}));
     const describe=raw=>{if(!raw)return '—'; const v=JSON.parse(raw); return `${v.date}${v.time?' '+v.time:''} · ${v.percent}% · ${v.description}${v.notes?' · '+v.notes:''} · ${v.documents.length} photo(s)`;};
     const lines=h.items.map(x=>`${x.at} · ${x.action} · ${x.source || 'Unknown'}\n${x.before?'Before: '+describe(x.before)+'\n':''}After: ${describe(x.after)}`).join('\n\n');
     return alert(lines||'No history available.');
    }
    const docs=await Promise.all(entry.documents.map(id=>api('construction-photo?'+new URLSearchParams({ledger:lid,id}))));
    if(!docs.length)return K.toast({text:'No photos attached to this entry.'});
    K.viewAttachments(docs.map(d=>d.attachment),0,{readOnly:true});
   }catch(err){K.toast({text:err.message,err:true});}
  };
  F('scMilestone').onsubmit=async e=>{
   e.preventDefault();const b=e.submitter;b.disabled=true;
   try{await api(endpoint,{method:'PUT',body:JSON.stringify({kind:'milestone',id:editing?.id,revision:editing?.revision,title:F('scTitle').value,target:targetValue(),actual_start:F('scStart').value,actual_finish:F('scFinish').value,status:F('scStatus').value,order:Number(F('scOrder').value),notes:F('scNotes').value})});F('scMilestone').hidden=true;editing=null;await reload();K.toast({text:'Milestone saved'});}
   catch(err){K.toast({text:err.message,err:true});}finally{b.disabled=false;}
  };
  F('scProgress').onsubmit=async e=>{
   e.preventDefault();const b=F('scSaveProgress');b.disabled=true;
   try{
    for(const [index,file] of Array.from(F('scPhotos').files).entries()){
     if(!['image/jpeg','image/png','image/webp'].includes(file.type))throw Error('Choose JPG, PNG or WebP site photos.');
     const key=String(index);
     if (uploadedFiles.has(key)) continue;
     const doc=await K.upload('project-file/upload?'+new URLSearchParams({ledger:lid,title:`Site photo · ${selected.title} · ${file.name}`.slice(0,200),kind:'other'}),file);
     photoIds.push(doc.id);uploadedFiles.set(key,doc.id);
    }
    F('scPhotos').value='';F('scPhotosState').textContent=`${photoIds.length} photos retained`;
    await api(endpoint,{method:'PUT',body:JSON.stringify({kind:'progress',milestone_id:selected.id,id:editing?.id,revision:editing?.revision,date:F('scDate').value,time:F('scTime').value,percent:Number(F('scPercent').value),description:F('scDescription').value,notes:F('scProgressNotes').value,documents:photoIds})});
    F('scProgress').hidden=true;editing=null;await reload();K.toast({text:'Progress saved'});
   }catch(err){K.toast({text:err.message+' Uploaded photos remain in Supporting Documents.',err:true});}finally{b.disabled=false;}
  };
  draw();
 }catch(err){K.toast({text:err.message,err:true});}
};
})();
