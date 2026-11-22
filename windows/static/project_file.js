/* Project File extends the existing register, attachment viewer and PDF workflow. */
(function(){
const K=window.KB, {$,esc,I,api,money}=K;
K.openProjectFile=async function(lid,{supporting=false}={}){
 try{
  const [initial,ledger]=await Promise.all([api('project-file?ledger='+encodeURIComponent(lid)),api('ledger/'+encodeURIComponent(lid))]);
  const sh=K.openSheet(`<div class="sheet xwide project-file-sheet qp-projectfile-sheet" role="dialog" aria-modal="true" aria-labelledby="pfTitle"><div class="sheet-head qp-projectfile-header"><div><div class="qp-projectfile-kicker">PROJECT WORKSPACE / DOCUMENTS</div><h2 id="pfTitle">${supporting ? 'Supporting Documents' : 'Project File'}</h2><p class="muted">${esc(initial.ledger.name)} · voucher-wise bills and supporting documents</p></div><button type="button" class="icon-btn" data-close aria-label="Close">${I.x}</button></div><div class="sheet-body qp-projectfile-body" tabindex="0" role="region" aria-label="Project documents"><div class="qp-projectfile-intro"><span class="qp-projectfile-kicker">ORIGINAL RECORDS</span><h3>Every receipt and file, in its right place.</h3><p>Bills stay linked to transactions. Supporting documents remain independent and never change accounting totals.</p></div>
    <div class="field qp-projectfile-search"><label for="pfSearch">Find by project, voucher, filename, title or document type</label><input type="search" class="input" id="pfSearch" placeholder="e.g. V7, soil test or approval"></div>
    <details id="pfBills" class="qp-projectfile-bills" open><summary id="pfBillCount">Voucher-wise bills</summary><div class="tbl-wrap"><table class="tbl"><thead><tr><th>Voucher</th><th>Date</th><th>Entry / original receipt</th><th class="r">Entry amount</th></tr></thead><tbody id="pfBillRows"></tbody></table></div></details>
    <section class="qp-projectfile-documents"><div class="qp-projectfile-section-title"><span>SUPPORTING RECORDS</span><h3 id="pfDocCount">Other Project Documents</h3></div><p class="muted">These files do not create expenses or change financial totals. Related-expense links are optional. Originals remain independent of expense edits/deletion.</p>
    <label class="check"><input type="checkbox" id="pfAllDocs" checked> Include all supporting documents in Final Handover (uncheck to choose individually)</label><div class="tbl-wrap"><table class="tbl"><thead><tr><th>Include</th><th>Title / original filename</th><th>Type / paper reference</th><th>Related expense</th><th>Actions</th></tr></thead><tbody id="pfDocRows"></tbody></table></div><button type="button" class="btn sm qp-projectfile-more" id="pfMore" hidden>Show more records</button></section>
    <details id="pfForm" class="qp-projectfile-add"><summary id="pfFormTitle">Add a supporting document</summary><div class="form-grid" style="margin-top:12px"><div class="field c6"><label for="pfDocTitle">Title (optional for a new file)</label><input class="input" id="pfDocTitle" maxlength="200" placeholder="e.g. Soil test report"></div><div class="field c3"><label for="pfKind">Document type</label><select class="input" id="pfKind">${Object.entries(initial.kinds).map(([v,label])=>`<option value="${v}">${esc(label)}</option>`).join('')}</select></div><div class="field c3"><label for="pfPaper">Paper-file reference (optional)</label><input class="input" id="pfPaper" maxlength="80"></div>
    <div class="field c6"><label for="pfLink">Related expense (optional)</label><select class="input" id="pfLink"><option value="">No expense link</option>${ledger.items.map(x=>`<option value="${esc(x.id)}">${esc(x.date)} · ${esc(x.voucher||'No voucher')} · ${esc(x.description)} · ${money(K.signed(x))}</option>`).join('')}</select></div>
    <div class="field c6" id="pfSourceField"><label for="pfSource">Original file</label><select class="input" id="pfSource"><option value="upload">Upload a file / camera photo</option><option value="receipt">Reuse an attached receipt (no duplicate file storage)</option></select></div>
    <div class="field c12" id="pfUploadField"><label for="pfUpload">PDF, JPG, PNG, WebP, DOCX, XLSX or PPTX</label><input class="input" type="file" id="pfUpload" accept="image/jpeg,image/png,image/webp,application/pdf,.jpg,.jpeg,.png,.webp,.pdf,.docx,.xlsx,.pptx"><button type="button" class="btn sm" id="pfTakePhoto">Take Photo</button><input type="file" id="pfCamera" accept="image/*" capture="environment" hidden><span class="faint" id="pfChosenFile"></span></div>
    <div class="field c12" id="pfReceiptField" hidden><label for="pfReceipt">Attached receipt (search/load more above to find older bills)</label><select class="input" id="pfReceipt"></select></div></div>
    <div class="actions"><button type="button" class="btn primary" id="pfSave">Add Supporting Document</button><button type="button" class="btn" id="pfCancelEdit" hidden>Cancel edit</button></div><p id="pfError" class="hint" role="alert"></p></details>
    <p class="faint">Removing a supporting document removes it from this list. Its original stays in History/backups for recovery; editing or deleting an expense does not remove it.</p>
    ${K.info.remote?'<p class="muted">Prepare final printable PDFs on the host computer. You can upload, find and view project documents here.</p>':''}</div><div class="sheet-foot qp-projectfile-footer"><span id="pfSelection" class="faint"></span><span class="spacer"></span><button type="button" class="btn" data-close>Close</button>${K.info.remote?'':`<button type="button" class="btn" id="pfPrintBills">Print Bills</button><button type="button" class="btn primary" id="pfHandover">Final Handover PDF</button>`}</div></div>`);
  const T=id=>$('#'+id,sh);let data=initial,bills=initial.bills,docs=initial.documents,total=initial.total_documents,offset=0,allMode=true,excluded=new Set(),included=new Set(),edit=null,chosenFile=null,busy=false,sequence=0;
  T('pfKind').value='other';
  const selected=id=>allMode?!excluded.has(id):included.has(id);
  const updateSelection=()=>{T('pfAllDocs').checked=allMode&&!excluded.size;T('pfAllDocs').indeterminate=(allMode&&!!excluded.size)||(!allMode&&!!included.size);T('pfSelection').textContent=`${allMode?Math.max(0,total-excluded.size):included.size} supporting documents selected`;};
  function draw(){
   T('pfBillCount').textContent=`Bills & Receipts (${data.counts.bills} attachments · ${data.counts.without_receipts} entries without receipts)`;
   T('pfDocCount').textContent=`Other Project Documents (${data.counts.documents})`;
   T('pfBillRows').innerHTML=bills.map(b=>`<tr><td data-label="Voucher">${esc(b.voucher||'No voucher')}</td><td data-label="Date">${K.fdateShort(b.date)}</td><td data-label="Entry / receipt">${esc(b.description)}<br>${b.id?`<button type="button" class="btn plain sm" data-pf-bill="${esc(b.id)}">${esc(b.name)}</button>`:'<span class="faint">No receipt attached</span>'}</td><td class="r" data-label="Entry amount">${money(K.signed(b))}</td></tr>`).join('')||'<tr><td colspan="4">No voucher entries or bills match.</td></tr>';
   T('pfDocRows').innerHTML=docs.map(d=>`<tr><td data-label="Include in Final Handover"><input type="checkbox" data-pf-select="${esc(d.id)}" ${selected(d.id)?'checked':''} aria-label="Include ${esc(d.title)} in Final Handover"></td><td data-label="Title / original filename"><b>${esc(d.title)}</b><br>${esc(d.attachment.name)}<div class="${d.file_state==='available'?'faint':'warnline'}">${esc(d.file_state)} · added ${esc(d.created_at.slice(0,10))}</div></td><td data-label="Type / paper reference">${esc(d.kind_label)}<br>${esc(d.paper_ref||'No paper reference')}</td><td data-label="Related expense">${d.linked_expense?`${esc(d.linked_expense.voucher||'No voucher')} · ${esc(d.linked_expense.description)}`:d.expense_id?'Related entry no longer in this project; document retained':'No expense link'}</td><td data-label="Actions"><div class="actions">${d.attachment.mime.startsWith('application/vnd.openxmlformats-') ? '' : `<button type="button" class="btn sm" data-pf-view="${esc(d.id)}">View</button>`}<button type="button" class="btn sm" data-pf-edit="${esc(d.id)}">Edit details</button><button type="button" class="btn sm danger" data-pf-remove="${esc(d.id)}">Remove</button></div><a href="/api/attachment/${encodeURIComponent(d.attachment.id)}?download=1" download>Download original</a></td></tr>`).join('')||'<tr><td colspan="5">No supporting documents match.</td></tr>';
   const old=T('pfReceipt').value;T('pfReceipt').innerHTML='<option value="">Choose a receipt…</option>'+bills.filter(b=>b.id).map(b=>`<option value="${esc(b.id)}">${esc(b.voucher||'No voucher')} · ${esc(b.description)} · ${esc(b.name)}</option>`).join('');T('pfReceipt').value=old;
   T('pfMore').hidden=!data.has_more;updateSelection();
  }
  async function load(reset=true){
   const mine=++sequence,next=reset?0:offset+100;
   const r=await api('project-file?'+new URLSearchParams({ledger:lid,q:T('pfSearch').value,offset:next}));
   if(mine!==sequence||!document.contains(sh))return;
   data=r;total=r.total_documents;offset=next;bills=reset?r.bills:bills.concat(r.bills);docs=reset?r.documents:docs.concat(r.documents);draw();
  }
  function resetForm(){edit=null;chosenFile=null;T('pfDocTitle').value='';T('pfPaper').value='';T('pfKind').value='other';T('pfLink').value='';T('pfUpload').value='';T('pfChosenFile').textContent='';T('pfFormTitle').textContent='Add a supporting document';T('pfSave').textContent='Add Supporting Document';T('pfCancelEdit').hidden=true;T('pfSourceField').hidden=false;T('pfSource').value='upload';syncSource();T('pfError').textContent='';}
  function syncSource(){T('pfUploadField').hidden=!!edit||T('pfSource').value!=='upload';T('pfReceiptField').hidden=!!edit||T('pfSource').value!=='receipt';}
  T('pfSource').onchange=syncSource;T('pfReceipt').onchange=()=>{const b=bills.find(x=>x.id===T('pfReceipt').value);if(b)T('pfLink').value=b.expense_id;};
  T('pfUpload').onchange=e=>{chosenFile=e.target.files[0]||null;T('pfChosenFile').textContent=chosenFile?.name||'';};
  T('pfTakePhoto').onclick=()=>T('pfCamera').click();T('pfCamera').onchange=e=>{chosenFile=e.target.files[0]||null;T('pfChosenFile').textContent=chosenFile?.name||'';};
  let timer;T('pfSearch').oninput=()=>{clearTimeout(timer);timer=setTimeout(()=>load().catch(e=>K.toast({text:e.message,err:true})),180);};
  T('pfMore').onclick=()=>load(false).catch(e=>K.toast({text:e.message,err:true}));
  T('pfAllDocs').onchange=e=>{allMode=e.target.checked;excluded.clear();included.clear();draw();};
  T('pfDocRows').onchange=e=>{const id=e.target.dataset.pfSelect;if(!id)return;if(allMode)e.target.checked?excluded.delete(id):excluded.add(id);else e.target.checked?included.add(id):included.delete(id);updateSelection();};
  T('pfDocRows').onclick=async e=>{
   const target=e.target.closest('[data-pf-view],[data-pf-edit],[data-pf-remove]');if(!target)return;
   const id=target.dataset.pfView||target.dataset.pfEdit||target.dataset.pfRemove,d=docs.find(x=>x.id===id);if(!d)return;
   if(target.dataset.pfView)return K.viewAttachments([d.attachment],0,{readOnly:true});
   if(target.dataset.pfEdit){edit=d;T('pfDocTitle').value=d.title;T('pfKind').value=d.kind;T('pfPaper').value=d.paper_ref;T('pfLink').value=d.expense_id||'';
    if(d.expense_id&&!T('pfLink').value){const o=document.createElement('option');o.value=d.expense_id;o.textContent='Retained reference to a former related entry';T('pfLink').appendChild(o);T('pfLink').value=d.expense_id;}
    T('pfFormTitle').textContent='Edit supporting document details';T('pfSave').textContent='Save Details';T('pfCancelEdit').hidden=false;T('pfSourceField').hidden=true;syncSource();T('pfForm').open=true;T('pfDocTitle').focus();return;}
   if(!target.dataset.confirmed){target.dataset.confirmed='yes';target.textContent='Confirm Remove';return;}
   target.disabled=true;
   try{await api('project-file/document/'+id,{method:'DELETE'});excluded.delete(id);included.delete(id);await load();K.toast({text:'Removed from Project File; original retained in History/backups'});}catch(err){target.disabled=false;K.toast({text:err.message,err:true});}
  };
  T('pfBillRows').onclick=e=>{const target=e.target.closest('[data-pf-bill]');if(target){const b=bills.find(x=>x.id===target.dataset.pfBill);if(b)K.viewAttachments([b]);}};
  T('pfCancelEdit').onclick=resetForm;
  T('pfSave').onclick=async()=>{
   if(busy)return;busy=true;T('pfSave').disabled=true;T('pfError').textContent='';
   const fields={title:T('pfDocTitle').value,kind:T('pfKind').value,paper_ref:T('pfPaper').value,expense_id:T('pfLink').value};
   try{
    if(edit)await api('project-file/document/'+edit.id,{method:'PUT',body:JSON.stringify(fields)});
    else if(T('pfSource').value==='receipt')await api('project-file/from-receipt',{method:'POST',body:JSON.stringify({ledger_id:lid,attachment_id:T('pfReceipt').value,...fields})});
    else{if(!chosenFile)throw new Error('Choose an original document or take a photo.');await K.upload('project-file/upload?'+new URLSearchParams({ledger:lid,...fields}),chosenFile);}
    resetForm();K.toast({text:'Supporting document saved successfully'});await load();
   }catch(e){T('pfError').textContent=e.message;}finally{busy=false;T('pfSave').disabled=false;}
  };
  if(T('pfPrintBills'))T('pfPrintBills').onclick=()=>window.open('/export.pdf?'+new URLSearchParams({ledger:lid,book:'bills',inline:'1'}),'_blank');
  if(T('pfHandover'))T('pfHandover').onclick=()=>{
   const qs=new URLSearchParams({ledger:lid,book:'handover',inline:'1'});
   if(allMode&&excluded.size)qs.set('exclude_document_ids',[...excluded].join(','));
   if(!allMode)qs.set('document_ids',included.size?[...included].join(','):'none');
   window.open('/export.pdf?'+qs,'_blank');
  };
  draw();
 }catch(e){K.toast({text:e.message,err:true});}
};
})();
