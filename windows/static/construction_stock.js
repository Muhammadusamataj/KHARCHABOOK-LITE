(() => {
  'use strict';
  const K = window.KB;
  const {api, esc, money, openSheet, toast} = K;
  const endpoint = lid => 'construction-stock?ledger=' + encodeURIComponent(lid);
  const operation = () => crypto.randomUUID().replaceAll('-', '');
  const allocatedActions = ['issue','return','waste','transfer'];
  const date = () => K.defaultDate();
  const input = (id, label, attributes = '') => `<label class="field">${label}<input class="input" name="${id}" ${attributes}></label>`;
  const select = (id, label, choices) => `<label class="field">${label}<select class="input" name="${id}">${choices.map(([v,n])=>`<option value="${esc(v)}">${esc(n)}</option>`).join('')}</select></label>`;
  const groupedSelect = (id, label, groups) => `<label class="field">${label}<select class="input" name="${id}">${groups.map(([group,choices])=>`<optgroup label="${esc(group)}">${choices.map(([v,n])=>`<option value="${esc(v)}">${esc(n)}</option>`).join('')}</optgroup>`).join('')}</select></label>`;
  const stages = `<div data-stock-stage>${input('stage','Stage','list="kbStages"')}${input('substage','Sub-stage','list="kbSubstages"')}
    <datalist id="kbStages"></datalist><datalist id="kbSubstages"></datalist></div>`;
  const rateFields = ['grade','size','delivery_terms'];
  const workTypes = {direct:'Direct material',labour:'Labour',transport:'Transport',service:'Service'};
  const typicalUse = {
    Cement:'Concrete for Lean, Raft or beams; mortar for brickwork.',
    Steel:'Reinforcement in Raft, plinth beams and other structural concrete.',
    'Binding Wire':'Ties rebar in place before a pour, such as Raft or Plinth Beam.',
    Polythene:'May be a separation layer below concrete; confirm where it was laid and its width.',
    Crush:'Concrete aggregate, or a compacted base depending on grade and purpose.',
    Rait:'Sand in concrete or brickwork mortar; it may also be used for bedding.',
    Bricks:'Plinth brickwork or walls above plinth, depending on where laid.',
    Gera:'May be used as fill or base material; confirm the purpose.'
  };
  const stageGuidance = {
    Excavation: 'What is next on your foundation drawing: Lean / PCC, or a different foundation detail?',
    'Lean / PCC': 'Is this bedding concrete below the foundation, or the structural pour? Keep the Lean costs separate.',
    Footings: 'Are these individual or strip footings shown on your drawing? A structural Raft has a separate stage.',
    Raft: 'If wall layout has started after the Raft pour, consider Plinth Layout next. Check timing on site.',
    'Plinth Layout': 'Are you marking wall lines on site, or has the plinth masonry already started?',
    'Plinth Brick Work': 'Is this masonry below plinth level? If so, use Plinth Brick Work. If it is above, use Brick Work.',
    'Plinth Beam': 'Is this reinforcement, shuttering or concrete for the plinth beam? Follow the drawing for the order of beam, backfill and DPC.',
    Backfilling: 'Is the fill going inside the plinth or around the foundation? Confirm what was actually placed.',
    'Anti-termite Treatment': 'Was the treatment applied on site, or is this the material purchase? Confirm where it was applied.',
    DPC: 'Is the expense for the damp-proof layer at plinth level, or for a sheet beneath the foundation?',
    'Brick Work': 'Are these walls above plinth level, or masonry below it?',
    'Slab / Roof': 'Is this for the roof slab or another beam or slab? Record costs against the actual level.'
  };
  const stageAliases = {
    Excavation:['khudai'],
    Footings:['footing'],
    'Plinth Layout':['plinth marking','plinth ki marking'],
    'Plinth Brick Work':['plinth brickwork','plinth ki chunai','plinth ki chunaai'],
    Backfilling:['backfill','bharai'],
    'Brick Work':['brickwork','upar ki chunai','upar ki chunaai']
  };
  const materialDetails = `<div data-material-details>${input('grade','Grade')}${input('size','Size / pack')}
    ${input('delivery_terms','Delivery terms','placeholder="Delivered to site, collection…"')}
    <input type="hidden" name="specification"></div>`;
  const material = `<div data-stock-material>${input('item','Item','list="kbStockItems"')}${input('quantity','Quantity','type="number" min="0" step=".001"')}
    ${input('unit','Unit','placeholder="bag, dumper, ton, brick"')}${materialDetails}
    <datalist id="kbStockItems"></datalist></div>`;
  function lists(panel, data) {
    const map = {...data.default_stages};
    for (const row of data.stages) map[row.stage] = [...(map[row.stage] || []), row.substage];
    const options = values => [...new Set(values)].map(v=>`<option value="${esc(v)}"></option>`).join('');
    panel.querySelector('#kbStages').innerHTML = options(Object.keys(map));
    panel.querySelector('#kbStockItems').innerHTML = options([
      ...data.default_items, ...data.default_labour, ...data.items.map(r=>r.item), ...data.stock.map(r=>r.item)]);
    const stage = panel.querySelector('[name="stage"]');
    const refresh = () => {panel.querySelector('#kbSubstages').innerHTML = options(map[stage.value] || []);};
    stage.oninput = refresh;
    refresh();
  }
  const values = panel => Object.fromEntries([...panel.querySelectorAll('input[name],select[name]')].map(e=>[e.name,e.value]));
  const normalize = text => String(text || '').trim().toLowerCase().replace(/\s+/g,' ');
  function suggestion(text) {
    const materialName = /\b(?:binding|tying)\s+wire\b/i.test(text) ? 'Binding Wire' :
      /\b(?:polythene|polyethylene|polytene)\b/i.test(text) ? 'Polythene' :
      text.match(/\b(cement|steel|rebar|sariya|saria|bricks?|gera|crush|rait|sand)\b/i)?.[0];
    const qty = text.match(/\b(\d[\d,]*(?:\.\d+)?)\s*(bags?|dumpers?|kg|ton(?:ne)?s?|bricks?|lengths?|trucks?|ft|feet|cft|sheets?)\b/i);
    const labour = /\b(labour|labor|mazdoor|mistri|fixer|shuttering|pouring)\b/i.test(text);
    const transport = /\b(?:(?:freight|transport|delivery|unloading|carriage)\s+(?:charges|cost)|loader\s+rent|fuel\s+suzuki)\b/i.test(text);
    const service = labour || transport || /\b(spreading|charges|compaction\s+test|soil\s+test|water\s+bou[sz]er)\b/i.test(text);
    if (/\b(?:anti[\s-]+termite|termite\s+spray)\b/i.test(text)) return {review:true, termite:true};
    const material = materialName?.toLowerCase();
    const item = material && (({sand:'Rait',rebar:'Steel',sariya:'Steel',saria:'Steel',brick:'Bricks','binding wire':'Binding Wire'})[material]
      || material.replace(/^./,ch=>ch.toUpperCase()));
    if (/\b(advance|khata|part[\s-]+payment|(?:first|second|\d+(?:st|nd|rd|th))\s+payment|installment|instalment|mixed bill)\b/i.test(text)) {
      return {review:true,item,service,labour,transport};
    }
    if (!item || service) return {service, labour, transport};
    const unit = qty?.[2].toLowerCase() || '';
    if (item==='Steel' && unit && !/^(kg|tons?|tonnes?)$/.test(unit)) return {item, missingWeight:true};
    if (item==='Bricks' && /^(trucks?)$/.test(unit)) return {item, review:true};
    return {item, quantity:qty?.[1].replaceAll(',','') || '', unit};
  }
  function stageTerms(data) {
    const knownStages = Object.entries(data.default_stages).flatMap(([stage, substages])=>
      substages.map(substage=>({stage,substage}))).concat(data.stages);
    return knownStages.flatMap(row=>[
      ...row.substage.split(/\s*\/\s*/), ...(Object.hasOwn(stageAliases,row.substage) ? stageAliases[row.substage] : [])
    ].map(part=>({
      row, part:normalize(part).replace(/[^a-z0-9]+/g,' ')
    }))).sort((a,b)=>b.part.length-a.part.length);
  }
  function stageInDescription(description, terms) {
    const words = ` ${normalize(description).replace(/[^a-z0-9]+/g,' ')} `;
    const matches = terms.filter(({part})=>words.includes(` ${part} `));
    const best = matches[0];
    if (!best) return null;
    const rest = words.split(` ${best.part} `).join(' ');
    return matches.some(({row,part})=>
      (row.stage!==best.row.stage || row.substage!==best.row.substage) &&
      (part===best.part || rest.includes(` ${part} `))) ? {ambiguous:true} : best.row;
  }
  function recentStage(data) {
    const current = data.current_stage;
    if (current) {
      return data.report.some(r=>r.completed_on && r.stage===current.stage && r.substage===current.substage) ? null : current;
    }
    const open = data.report.filter(row=>!row.completed_on);
    const recent = data.work.filter(row=>open.some(r=>r.stage===row.stage && r.substage===row.substage))
      .sort((a,b)=>b.date.localeCompare(a.date));
    const last = recent[0];
    return last && recent.every(row=>row.date!==last.date || row.stage===last.stage && row.substage===last.substage) ? last : null;
  }
  const unrelatedPlotExpense = row =>
    /\b(?:registry|stamp duty|society\s+(?:fee|dues|charges)|possession\s+fee|stationery|drawing\s+approval)\b/i
      .test(`${row.description} ${row.category || ''} ${row.subcategory || ''}`);
  function reviewSuggestion(row, terms, workByVoucher) {
    const found = suggestion(row.description);
    const category = normalize(row.category);
    if (unrelatedPlotExpense(row)) return null;
    const mayBeConstruction = found.item || found.service || found.termite || found.review && category.includes('construction') ||
      ['material','labour','excavation','transport','machinery','water','steel wire'].includes(category);
    if (!mayBeConstruction) return null;
    let stage = stageInDescription(row.description,terms);
    if (!stage && found.termite) stage = {stage:'Foundation',substage:'Anti-termite Treatment'};
    let stageSource = stage?.stage?'description':'';
    if (!stage && row.voucher) {
      const date = Date.parse(row.date);
      const neighbours = (workByVoucher.get(normalize(row.voucher)) || [])
        .filter(w=>Math.abs(Date.parse(w.date)-date)<=3*86400000);
      if (neighbours.length && neighbours.every(w=>w.stage===neighbours[0].stage && w.substage===neighbours[0].substage)) {
        stage=neighbours[0];stageSource='matching voucher';
      }
    }
    const materialQty = row.unit && row.qty>0 && !found.review && !found.service &&
      (found.item!=='Steel' || /^(kg|tons?|tonnes?)$/i.test(row.unit)) ? {quantity:row.qty,unit:row.unit} :
      !found.quantity && found.item==='Bricks' && !found.review && row.qty>1 ? {quantity:row.qty,unit:'brick',inferredUnit:true} : {};
    return {...found, ...materialQty, stage:stage?.stage, substage:stage?.substage, stageSource, stageConflict:stage?.ambiguous,
      kind:found.labour || category==='labour'?'labour':found.transport || category==='transport'?'transport':
        found.service || category==='water'?'service':found.item?'order':''};
  }
  const receiptUnit = text => ({bags:'bag',dumpers:'dumper',tonnes:'ton',tonne:'ton',tons:'ton',
    bricks:'brick',trucks:'truck',feet:'ft',sheets:'sheet'})[normalize(text)] || normalize(text);
  function steelSize(text) {
    const sutar = text.match(/\b(\d+)\s*[- ]?\s*sutar\b/i);
    if (sutar) return {label:sutar[0],eighths:Number(sutar[1])};
    const inches = text.match(/\b([1-7])\s*\/\s*([248])\b/);
    return inches && {label:inches[0],eighths:8*Number(inches[1])/Number(inches[2])};
  }
  function receiptHint(row, found, docs) {
    if (!row || !docs?.length) return null;
    const exact = docs.flatMap(doc=>doc.lines.filter(line=>line.expense_id===row.id).map(line=>({doc,line})));
    if (exact.length!==1) {
      const openLines = docs.flatMap(doc=>doc.lines.filter(line=>!line.expense_id));
      const split = !exact.length && openLines.length>1 && found?.item &&
        openLines.every(line=>suggestion(line.label).item===found.item) &&
        openLines.reduce((sum,line)=>sum+Math.round(100*Number(line.amount)),0)===100*row.amount;
      return {message:split ? 'These receipt lines add up to the saved amount. Confirm the individual units and specification.' :
        exact.length ? 'Multiple readings match the saved amount. Check which one is the item line.' :
          'No unique line matches the saved amount. Check split slips, handwriting or a payment-only receipt.'};
    }
    const {doc,line} = exact[0];
    const item = suggestion(line.label).item;
    const messages = [];
    if (doc.warning) messages.push(doc.warning);
    if (doc.voucher_only) messages.push('Receipt found on the same date and voucher; confirm that this line belongs here.');
    if (!line.clear) messages.push('Check the printed rate, unit or handwritten amount.');
    if (found?.review) messages.push('Check whether this is a purchase or a payment.');
    if (item && found?.item && item!==found.item) messages.push(`Item conflict: receipt ${item}, saved ${found.item}.`);
    const savedQty = found?.quantity;
    const savedUnit = found?.unit;
    const quantityConflict = savedQty && savedUnit && line.unit &&
      (Number(savedQty)!==Number(line.quantity) || receiptUnit(savedUnit)!==receiptUnit(line.unit));
    if (quantityConflict) messages.push(`Quantity conflict: receipt ${line.quantity} ${line.unit}, saved ${savedQty} ${savedUnit}.`);
    const receiptSize = item==='Steel' && steelSize(line.label);
    const savedSize = item==='Steel' && steelSize(row.description);
    const sizeConflict = receiptSize && savedSize && receiptSize.eighths!==savedSize.eighths;
    if (sizeConflict) messages.push(`Confirm size only: receipt ${receiptSize.label}, saved ${savedSize.label}.`);
    if (item==='Polythene') messages.push('Confirm unit and sheet width / specification.');
    if (line.rate && row.rate && row.unit && receiptUnit(row.unit)===receiptUnit(line.unit) &&
      Number(row.rate)!==Number(line.rate)) messages.push(`Check rate: receipt ${money(Number(line.rate))}, saved ${money(row.rate)}.`);
    const safe = line.clear && item && !doc.evidence_only && !doc.voucher_only && !quantityConflict && (!found?.item || item===found.item) &&
      item!=='Polythene' && (!found?.review);
    return {message:messages.join(' '), item:safe ? item : '', quantity:safe ? line.quantity : '',
      unit:safe ? line.unit : '', size:safe && !sizeConflict ? receiptSize?.label : ''};
  }
  K.bindConstructionExpense = (F, item, parseAmount, discountCalculation) => {
    const panel = F('exConstruction');
    panel.innerHTML = `<p data-existing-construction class="hint" hidden></p><details><summary>Construction: stock or stage?</summary>
      <p data-stock-suggestion class="hint"></p><div data-stock-chips>
        <button type="button" class="btn" data-stock-kind="order">Stock</button>
        <button type="button" class="btn" data-stock-kind="direct">Stage</button>
        <button type="button" class="btn" data-stock-kind="">Baad mein</button></div>
      ${select('kind','What is this for?', [['','Leave unassigned'],['order','Stock purchase / booking'],['direct','Direct material for a stage'],['labour','Labour for a stage'],['transport','Transport for a stage'],['service','Other stage cost']])}
      ${material}
      <div data-stock-freight>${input('freight','Delivery / unloading already included in total (Rs)','type="number" min="0"')}</div>
      <div data-stock-reservation>${select('set_aside','Set received stock aside for a stage?',[['','No'],['yes','Yes']])}</div>
      <div data-stock-delivery>${select('delivery','Delivery status',[['booked','Booked only'],['partial','Partly received'],['full','Fully received']])}
      ${input('received','Received quantity','type="number" min="0" step=".001"')}</div>
      <details data-work-quantity><summary>Work quantity (optional)</summary>
      ${input('work_quantity','Actual labour or service quantity','type="number" min=".001" step=".001"')}${input('work_unit','Work unit','placeholder="day, hour, trip"')}</details>
      ${stages}<p data-stock-rate class="hint" role="status"></p></details>`;
    const field = name => panel.querySelector(`[name="${name}"]`);
    const detail = panel.querySelector('details');
    const existing = panel.querySelector('[data-existing-construction]');
    let id = operation(), data = null, loaded = '', suggestOpen = false, linked = false;
    let autofilled = {};
    const refresh = async () => {
      const lid = F('exLedger').value;
      panel.hidden = K.findLedger(lid)?.type !== 'plot' || F('exPlotCost').checked;
      if (panel.hidden) return;
      if (loaded !== lid) {
        loaded = lid; data = null;
        try {
          const result = await api(endpoint(lid));
          if (loaded !== lid || F('exLedger').value !== lid) return;
          data = result;
          lists(panel, data);
        } catch (_) { /* The rest of the expense form remains usable. */ }
      }
      const prior = data && [...data.orders, ...data.work].find(r=>r.expense_id===item?.id);
      linked = !!prior;
      existing.hidden = !linked;
      detail.hidden = linked;
      if (prior) {
        const booking = prior.kind === 'order';
        existing.innerHTML = `Construction: ${esc(prior.item)} · ${esc(prior.stage ? prior.stage+' / '+prior.substage : prior.kind)}
          <button type="button" class="btn">Correct ${booking?'booking':'stage item'}</button>`;
        existing.querySelector('button').onclick = () => K.openConstructionStock(lid, {
          kind:booking?'correct_order':'correct_work', id:prior.id});
        return;
      }
      const found = suggestion(F('exDesc').value);
      if ((found.item || found.service || found.review) && !suggestOpen) {
        detail.open = true;
        suggestOpen = true;
      }
      panel.querySelector('[data-stock-suggestion]').textContent = found.item
        ? `Suggested: ${found.item}${found.quantity ? ` · ${Number(found.quantity)} ${found.unit.replace(/s$/,'')}` : ''}.`
        : found.service ? 'Kis stage ka kaam tha?'
        : found.review ? 'This looks like a payment or advance. Confirm the original bill before recording stock.' : '';
      const kind = field('kind').value;
      const isMaterial = ['order','direct'].includes(kind);
      panel.querySelector('[data-stock-kind="order"]').hidden = !!found.service || !!found.review;
      panel.querySelector('[data-stock-kind="direct"]').hidden = !!found.review;
      panel.querySelector('[data-stock-material]').hidden = !isMaterial;
      panel.querySelector('[data-stock-freight]').hidden = !isMaterial;
      panel.querySelector('[data-stock-delivery]').hidden = kind !== 'order';
      panel.querySelector('[data-stock-reservation]').hidden = kind !== 'order';
      panel.querySelector('[data-work-quantity]').hidden = !kind || isMaterial || !!K.parseQty(F('exQty').value).unit;
      field('received').parentElement.hidden = field('delivery').value !== 'partial';
      panel.querySelector('[data-stock-stage]').hidden = !kind || kind === 'order' && field('set_aside').value!=='yes';
      if (!panel.querySelector('[data-stock-stage]').hidden && data && !field('stage').value && !field('substage').value) {
        const typed = stageInDescription(F('exDesc').value,stageTerms(data));
        const likely = typed?.ambiguous ? null : typed || (!item && recentStage(data));
        if (likely) {
          field('stage').value=likely.stage;
          field('substage').value=likely.substage;
          field('stage').dispatchEvent(new Event('input'));
          panel.querySelector('[data-stock-suggestion]').textContent += ` Suggested stage: ${likely.stage} / ${likely.substage}.`;
        }
      }
      const structured = K.parseQty(F('exQty').value);
      const proposed = {...found, ...(structured.unit ? {quantity:structured.qty,unit:structured.unit} : {})};
      for (const k of ['item','unit','quantity']) {
        if (!field(k).value || field(k).value === autofilled[k]) {
          field(k).value = proposed[k] ?? '';
          autofilled[k] = field(k).value;
        }
      }
      const label = panel.querySelector('[data-stock-rate]');
      label.textContent = '';
      let amount;
      try { amount = discountCalculation(parseAmount(F('exAmt').value), F('exDiscountMode').value, F('exDiscountValue').value).net; }
      catch (_) { return; }
      let quantity = Number(field('quantity').value);
      let unit = field('unit').value.toLowerCase().replace(/s$/,'');
      if (field('item').value.toLowerCase()==='steel' && ['ton','tonne'].includes(unit)) {
        quantity *= 1000;
        unit = 'kg';
      }
      if (!isMaterial || !quantity || !Number.isFinite(amount) || !unit) return;
      const base = unit==='brick' ? 1000 : 1;
      const rate = amount / quantity * base;
      const completeTerms = rateFields.every(k=>normalize(field(k).value));
      const last = completeTerms && [...(data?.rates || [])].reverse().filter(r=>(!item || r.expense_id!==item.id) && normalize(r.item)===normalize(field('item').value)
          && r.unit===unit && rateFields.every(k=>normalize(r[k]||'')===normalize(field(k).value)) && (r.last_received || r.date)<=F('exDate').value)
        .sort((a,b)=>(b.last_received || b.date).localeCompare(a.last_received || a.date))[0];
      const suffix = `per ${base===1000?'1,000 ':''}${unit}`;
      label.textContent = `${money((amount-Number(field('freight').value))/quantity*base)} base / ${money(rate)} landed ${suffix}.`;
      if (last) {
        const old = Number(last.display_unit_rate), difference = rate-old;
        label.textContent += ` Last: ${money(old)} on ${last.last_received || last.date}${last.supplier?' · '+last.supplier:''}${last.voucher?' · '+last.voucher:''}. `+
          (Math.abs(difference)<.005 ? 'Same rate.' : `${money(Math.abs(difference))} ${difference>0?'higher':'lower'}${old?` (${(Math.abs(difference)/old*100).toFixed(1)}%)`:''}.`);
        if (old && Math.abs(difference)/old>=.25) label.textContent += ' Review the item and terms before saving.';
      }
      if (!completeTerms) label.textContent += ' Fill in grade, size and delivery terms to compare rates. Use “Not applicable” where appropriate.';
    };
    for (const name of ['exLedger','exDesc','exQty','exAmt','exDate','exDiscountMode','exDiscountValue','exPlotCost']) F(name).addEventListener('input', refresh);
    panel.querySelector('[data-stock-chips]').onclick = event => {
      const choice = event.target.dataset.stockKind;
      if (choice === undefined) return;
      const found = suggestion(F('exDesc').value);
      field('kind').value = choice==='direct' && found.service ? found.labour?'labour':found.transport?'transport':'service' : choice;
      if (!choice) detail.open = false;
      refresh();
    };
    panel.addEventListener('input', refresh);
    refresh();
    return {
      collect(body) {
        if (panel.hidden || linked || body.direction !== 'expense' || !field('kind').value) return null;
        const row = values(panel);
        if (row.kind!=='order' && row.kind!=='direct') row.freight='';
        if (row.kind === 'order') {
          row.received = row.delivery==='full' ? row.quantity : row.delivery==='partial' ? row.received : '0';
          if (row.set_aside!=='yes') row.stage = row.substage = '';
        }
        if (!['order','direct'].includes(row.kind)) {
          row.item = body.description.slice(0,120);
          row.quantity = row.work_quantity;
          row.unit = row.work_unit;
        }
        return {...row, operation:id};
      },
      reset() {
        id=operation(); loaded=''; suggestOpen=false; autofilled={};
        for(const el of panel.querySelectorAll('input')) el.value='';
        field('kind').value='';
        refresh();
      }
    };
  };
  K.stockButton = lid => `<button class="btn" type="button" data-construction-stock="${esc(lid)}">Construction Stock &amp; Stage Costs</button>`;
  K.constructionExpense = async (lid, eid) => {
    try {
      const data = await api(endpoint(lid));
      return [...data.orders, ...data.work].filter(r=>r.expense_id===eid);
    } catch (_) { return []; }
  };
  async function copyQuote(draft) {
    if (!draft) return;
    const measured = draft.new_measurement;
    const text = [
      `Quotation draft — ${draft.title}`, `${draft.stage} / ${draft.substage}`,
      `New work: ${measured.item} ${measured.quantity} ${measured.unit}`,
      ...draft.lines.map(r=>`${r.category}: ${r.item} · ${r.quantity} ${r.unit} × ${money(r.rate)} = ${money(r.amount)}`),
      `Wastage ${money(draft.wastage)} · Overhead ${money(draft.overhead)} · Profit ${money(draft.profit)}`,
      `Draft total: ${money(draft.total)}`
    ].join('\n');
    try {
      await navigator.clipboard.writeText(text);
      toast({text:'Quotation draft copied'});
    } catch (_) {
      const fallback = openSheet(`<div class="sheet" role="dialog" aria-label="Share quote">
        <div class="sheet-head"><h2>Copy quotation draft</h2><button class="btn" data-close>Close</button></div>
        <div class="sheet-body"><textarea class="input" rows="12" readonly aria-label="Quotation draft">${esc(text)}</textarea></div></div>`);
      fallback.querySelector('textarea').select();
    }
  }
  function openQuote(lid, data) {
    const line = `<fieldset data-quote-line>${select('category','Category',['Material','Labour','Delivery','Other'].map(v=>[v,v]))}
      ${input('item','Item or work')}${input('unit','Unit')}${input('quantity','New quantity','type="number" min=".001" step=".001"')}
      ${input('rate','Confirmed rate per unit (Rs)','type="number" min="0" step=".001"')}<button type="button" class="btn" data-remove-line>Remove line</button></fieldset>`;
    const sheet = openSheet(`<form class="sheet" role="dialog" aria-label="Construction quote draft">
      <div class="sheet-head"><h2>Construction Quote Draft</h2><button class="btn" type="button" data-close>Close</button></div>
      <div class="sheet-body"><p>Use the new job’s measurements and confirmed rates. This calculation does not post to Accounts.</p>
      ${stages}<datalist id="kbStockItems"></datalist><div data-reference class="hint"></div>
      ${input('title','New job name')}${input('measured_item','What work was measured?')}${input('measured_unit','Unit of new work')}
      ${input('measured_quantity','Confirmed new work measurement','type="number" min=".001" step=".001"')}
      <div data-quote-lines>${line}</div><button type="button" class="btn" data-add-line>Add line</button>
      ${input('wastage','Wastage allowance (Rs)','type="number" min="0"')}${input('overhead','Overhead (Rs)','type="number" min="0"')}${input('profit','Profit (Rs)','type="number" min="0"')}
       <div data-quote-result role="status"></div>
       <label><input type="checkbox" name="confirmed"> I confirm the new measurement, quantities and today’s rates.</label></div>
       <div class="sheet-foot"><button type="button" class="btn" data-close>Close</button><button class="btn primary">Calculate draft</button>
       <button type="button" class="btn" data-save-quote disabled>Save confirmed draft</button></div></form>`);
    const form = sheet.querySelector('form') || sheet;
    lists(form,data);
    const lineBox = form.querySelector('[data-quote-lines]');
    const result = form.querySelector('[data-quote-result]');
    const reference = form.querySelector('[data-reference]');
    const confirmed = form.querySelector('[name="confirmed"]');
    const save = form.querySelector('[data-save-quote]');
    const op = operation();
    let calculation = null;
    const request = () => ({...values(form), lines:[...lineBox.children].map(values)});
    function clear() {
      calculation=null;
      confirmed.checked=false;
      save.disabled=true;
      result.textContent='';
    }
    form.querySelector('[data-add-line]').onclick = () => {lineBox.insertAdjacentHTML('beforeend',line);clear();};
    lineBox.onclick = event => {
      if (event.target.matches('[data-remove-line]') && lineBox.children.length>1) {event.target.closest('fieldset').remove();clear();}
    };
    form.addEventListener('input', event => {
      if (event.target===confirmed) {save.disabled=!calculation || !confirmed.checked;return;}
      clear();
      const formValues = values(form);
      const matches = r => r.stage===formValues.stage && r.substage===formValues.substage;
      const old = data.report.find(matches);
      const measurements = old?.work_unit_costs.map(r=>`${r.item} ${r.quantity} ${r.unit}${r.cost_per_unit===null?'':` — whole-stage cost: ${money(r.cost_per_unit)} per ${r.unit}`}`) || [];
      const quantities = old?.quantities.map(r=>`${r.item} ${r.quantity} ${r.unit}`) || [];
      reference.textContent = old ? `${old.completed_on?'Completed '+old.completed_on:'In progress — provisional actuals'}. Recorded cost: ${money(old.known_cost)}${old.unpriced_lines?' (costs pending)':''}. ${quantities.join(' · ')} ${measurements.join(' · ') || 'No actual measurement recorded.'}` : 'No matching stage history yet.';
    });
    form.onsubmit = async event => {
      event.preventDefault();
      const button = form.querySelector('button.primary');
      button.disabled = true;
      try {
        const submitted = request();
        const draft = await api(endpoint(lid).replace('?','/quote?'), {method:'POST',body:JSON.stringify({
          ...submitted
        })});
        if (JSON.stringify(submitted)!==JSON.stringify(request())) return;
        calculation=draft;
        save.disabled=!confirmed.checked;
        result.innerHTML = `<ul>${draft.lines.map(r=>`<li>${esc(r.category)} · ${esc(r.item)}: ${esc(r.quantity)} ${esc(r.unit)} × ${money(r.rate)} = ${money(r.amount)}</li>`).join('')}</ul>
          <p>Wastage ${money(draft.wastage)} · Overhead ${money(draft.overhead)} · Profit ${money(draft.profit)}</p><strong>Draft total: ${money(draft.total)}</strong>`;
      } catch(err) {result.textContent=err.message;}
      finally {button.disabled=false;}
    };
    save.onclick = async () => {
      save.disabled=true;
      try {
        const saved = await api(endpoint(lid), {method:'POST',body:JSON.stringify({
          ...request(), operation:op, date:date(), kind:'quote_draft', confirmed:confirmed.checked
        })});
        K.closeSheet(true);
        const draft = saved.quotes.find(r=>r.id===op);
        toast({text:`Draft saved: ${draft.title} · ${money(draft.total)}`});
        await K.openConstructionStock(lid);
      } catch (err) {result.textContent=err.message;save.disabled=false;}
    };
  }
  K.openConstructionStock = async (lid, initial={}) => {
    let data;
    try { data = await api(endpoint(lid)); }
    catch(err) {toast({text:err.message,err:true});return;}
    const orderOptions = data.orders.filter(r=>Number(r.pending)>0).map(r=>[r.id,`${r.item} · ${r.date} · ${r.pending} ${r.unit} pending`]);
    const counts = data.movements.filter(r=>r.kind==='count');
    const adjustments = new Set(data.movements.map(r=>r.count_id).filter(Boolean));
    const terms = stageTerms(data);
    const workByVoucher = new Map();
    for (const row of data.work) {
      const voucher = normalize(row.voucher);
      if (!voucher) continue;
      if (!workByVoucher.has(voucher)) workByVoucher.set(voucher,[]);
      workByVoucher.get(voucher).push(row);
    }
    const suggestions = new Map(data.unlinked_expenses.map(row=>[row.id,reviewSuggestion(row,terms,workByVoucher)]));
    const recognized = data.unlinked_expenses.filter(row=>suggestions.get(row.id));
    const otherExpenses = data.unlinked_expenses.filter(row=>!suggestions.get(row.id));
    const receiptReviews = new Map(), cropReviews = new Map();
    const guidanceStage = recentStage(data);
    const guide = guidanceStage && Object.hasOwn(stageGuidance,guidanceStage.substage) && stageGuidance[guidanceStage.substage];
    const suggestLayout = guidanceStage?.substage==='Raft';
    const guideStages = [...new Map(Object.entries(data.default_stages).flatMap(([stage,substages])=>
      substages.map(substage=>({stage,substage}))).concat(data.stages)
      .map(row=>[JSON.stringify([row.stage,row.substage]),row])).values()];
    const docsFor = eid => [...(receiptReviews.get(eid)?.values() || []),
                            ...(cropReviews.get(eid)?.values() || [])];
    const visibleDocsFor = eid => docsFor(eid).filter(doc=>!doc.selected_area ||
      doc.lines.some(line=>line.expense_id===eid));
    const receiptControls = eid => data.receipt_refs?.[eid]?.length ?
      `<button type="button" class="btn" data-read-saved-receipts="${esc(eid)}">Read saved receipts</button>
       <div data-review-receipts="${esc(eid)}" role="status"></div>` : '';
    const originalSource = row => row?.expense_id
      ? `<button type="button" class="btn" data-original-expense="${esc(row.expense_id)}">${data.receipt_refs?.[row.expense_id]?.length?'Entry &amp; receipts':'View original entry'}</button>`
      : row?.bill_id
        ? `<button type="button" class="btn" data-original-bill="${esc(row.bill_id)}">View supplier bill</button>` : '';
    const ordersById = new Map(data.orders.map(row=>[row.id,row]));
    const batchesById = new Map(data.lots.map((row,index)=>[row.id,{row,number:index+1}]));
    const issueBatches = row => row.kind==='issue' && row.parts?.length
      ? `<details><summary>Stock batches (${row.parts.length})</summary><ul>${row.parts.map(part=>{
        const batch = batchesById.get(part.receipt_id);
        if (!batch) return '<li>Original stock batch unavailable.</li>';
        return `<li>Batch ${batch.number} · ${esc(batch.row.date)} · ${esc(part.quantity)} ${esc(row.unit)} used
          · ${part.cost===null?'Cost needs review':money(part.cost)}
          ${originalSource(ordersById.get(batch.row.order_id))}</li>`;
      }).join('')}</ul></details>` : '';
    const canBatch = hint => hint?.stage && !hint.review && ['labour','transport','service'].includes(hint.kind) &&
      !data.report.some(row=>row.completed_on && row.stage===hint.stage && row.substage===hint.substage);
    const reviewRow = row => {
      const hint = suggestions.get(row.id);
      const material = hint?.item ? [hint.item,hint.quantity,hint.unit].filter(Boolean).join(' ') : '';
      const purpose = hint?.kind && workTypes[hint.kind];
      const stage = hint?.stage ? ` · Suggested stage: ${esc(hint.stage)} / ${esc(hint.substage)} (${esc(hint.stageSource)})` : '';
      const missing = hint?.termite ? ' · Confirm product purchase vs. treatment applied' :
        hint?.missingWeight && !hint.unit ? ' · Confirm weight from bill' :
        hint?.review ? ' · Check the original bill or payment' :
        hint?.item && !hint.quantity ? ' · Quantity or unit needs review' : '';
      return `<li>${esc(row.date)} · ${esc(row.voucher||'No voucher')} · ${esc(row.description)} · ${money(row.amount)}
        ${hint?`<p class="hint">${esc(material || purpose || 'Construction details need review')}${stage ||
          (hint.stageConflict ? ' · Multiple stages in the description; confirm the stage' : ' · Confirm stage if linking a stage cost')}${missing}</p>
        ${typicalUse[hint.item]?`<p class="hint">Typical use: ${esc(typicalUse[hint.item])}</p>`:''}`:''}
        ${canBatch(hint)?`<label><input type="checkbox" data-select-stage-cost="${esc(row.id)}"> Select stage cost</label>`:''}
        <button type="button" class="btn" data-review-expense="${esc(row.id)}">Review</button>
        <button type="button" class="btn" data-original-expense="${esc(row.id)}">Entry &amp; receipts</button>
        ${!unrelatedPlotExpense(row) ? receiptControls(row.id) : ''}</li>`;
    };
    const stageLine = x => {
      const found = suggestion(data.linked_descriptions?.[x.expense_id] || '');
      const suggestedItem = ['direct','service'].includes(x.kind) && !found.review ? found.item : '';
      const materialType = suggestedItem && x.kind==='service';
      const better = suggestedItem && (materialType || normalize(suggestedItem)!==normalize(x.item));
      return `<li>${esc(x.date)} · ${esc(x.item)} ${esc(x.quantity||'')} ${esc(x.unit||'')} · ${x.cost===null?'Cost needs review':money(x.cost)} ${esc(x.cost_method||'')}
        ${Object.hasOwn(workTypes,x.kind)?`<button type="button" class="btn" data-correct-work="${esc(x.id)}">Correct stage item</button>`:''}
        ${better?`<button type="button" class="btn" data-correct-work="${esc(x.id)}" data-suggested-item="${esc(suggestedItem)}"
         ${materialType?'data-suggested-kind="direct"':''}>${materialType?'Review as material':'Use suggestion'}: ${esc(suggestedItem)}</button>`:''}
        ${typicalUse[suggestedItem || x.item]?`<p class="hint">Typical use: ${esc(typicalUse[suggestedItem || x.item])}</p>`:''}
         ${originalSource(x)}${receiptControls(x.expense_id)}${issueBatches(x)}</li>`;
    };
    const listsToShow = new Map([
      ['review',{rows:recognized,render:reviewRow,empty:'No likely construction records waiting.'}],
      ['other',{rows:otherExpenses,render:reviewRow,empty:'No other Plot expenses waiting.'}],
      ...data.report.map((row,index)=>[`stage-${index}`,{rows:row.lines,render:stageLine,empty:'No linked costs.'}])
    ]);
    const pageList = key => `<ul data-page-list="${key}"></ul>
      <button type="button" class="btn" data-more-rows="${key}" hidden>Show more</button>`;
    const multiLine = `<fieldset data-purchase-line>
       ${input('item','Bill item','list="kbStockItems"')}${input('unit','Unit')}${materialDetails}
      ${input('quantity','Ordered quantity','type="number" min=".001" step=".001"')}${input('received','Received so far','type="number" min="0" step=".001"')}
      ${input('gross_value','Item gross before discount and freight (Rs)','type="number" min="1"')}
      ${input('verified_kg','Verified shipment weight (kg), if known','type="number" min=".001" step=".001"')}
      <button type="button" class="btn" data-remove-purchase-line>Remove item</button></fieldset>`;
    const sheet = openSheet(`<form class="sheet" role="dialog" aria-label="Construction Stock and Stage Costs">
      <div class="sheet-head"><h2>Construction Stock &amp; Stage Costs</h2><button class="btn" type="button" data-close>Close</button></div>
       <div class="sheet-body">
       <p class="hint">${data.current_stage ?
         `Current stage selected: ${esc(data.current_stage.stage)} / ${esc(data.current_stage.substage)}.` : guidanceStage ?
         `Last recorded stage: ${esc(guidanceStage.stage)} / ${esc(guidanceStage.substage)}.` : 'No current stage selected for this Plot.'}
       <button type="button" class="btn" data-select-current-stage>Set current stage</button>
       <button type="button" class="btn" data-open-stage-guide>Quick stage setup</button>
       <button type="button" class="btn primary" data-open-stock-action>Record stock action</button>
       ${recognized.length?`<button type="button" class="btn" data-open-stock-review>Review saved expenses (${recognized.length})</button>`:''}</p>
       <p class="hint" data-stage-guide-deferred role="status" hidden></p>
       <div data-stage-guide hidden>
         <div data-stage-guide-start>
           <p><b>1 of 2 · Is work already underway, or are you planning the next step?</b></p>
           <button type="button" class="btn" data-stage-guide-mode="active">Work is underway</button>
           <button type="button" class="btn" data-stage-guide-mode="plan">Planning the next step</button>
         </div>
         <div data-stage-guide-choice hidden>
           <label class="field" data-stage-guide-label></label>
           <button type="button" class="btn" data-stage-guide-back>Back</button>
           <button type="button" class="btn" data-stage-guide-next disabled>Next</button>
           <p class="hint" data-stage-guide-answer role="status"></p>
         </div>
         <button type="button" class="btn" data-skip-stage-guide>Skip for now</button>
       </div>
       ${guide?`<p class="hint">${esc(guidanceStage.substage)} · ${esc(guide)}</p>`:''}
      ${(data.problems||[]).length?`<section class="cs-problems" role="alert"><h3>Stock needs a correction</h3>
        <p class="hint">The page still works. Only the line below does not add up; nothing was changed.</p>
        <ul>${data.problems.map(p=>`<li><b>${esc(p.substage||p.kind)} · ${esc(p.date)}</b> “${esc(p.item||'Material')}” used is ${esc(p.missing)} “${esc(p.unit)}” more than the purchase recorded.
          ${p.kind==='short_batch'&&data.movements.some(m=>m.id===p.movement_id&&m.kind==='issue')?`<button type="button" class="btn sm" data-fix-issue="${esc(p.movement_id)}">Correct the used quantity</button>`:''}
          <span class="hint">Or record the missing purchase.</span></li>`).join('')}</ul></section>`:''}
      <h3>Available stock</h3><ul>${data.stock.map(r=>`<li>${esc(r.item)} (${esc(r.unit)} ${esc(r.specification)}): ${esc(r.available)} on site · ${esc(r.reserved)} reserved · ${esc(r.free)} free</li>`).join('') || '<li>No recorded deliveries yet.</li>'}</ul>
       <h3>Bookings</h3><ul>${[...data.orders].reverse().map(r=>`<li>${esc(r.date)} · ${esc(r.item)} · ${esc(r.delivery_status)} (${esc(r.received)} / ${esc(r.quantity)} ${esc(r.unit)}) · ${esc(r.payment)} ${esc(r.supplier)} ${esc(r.voucher)}
       ${Number(r.pending)>0?` <button type="button" class="btn" data-receive-booking="${esc(r.id)}">Receive ${esc(r.pending)} ${esc(r.unit)}</button>`:''}
         <button type="button" class="btn" data-correct-booking="${esc(r.id)}">Review correction</button>
         ${originalSource(r)}
        ${!r.expense_id && !r.bill_id?` <button type="button" class="btn" data-link-booking="${esc(r.id)}">Link full bill or paid purchase</button>`:''}</li>`).join('') || '<li>No bookings yet.</li>'}</ul>
       <h3 id="csRates" tabindex="-1">Rate summary</h3>${(data.rate_summary||[]).length?`<table class="cs-rates" data-rate-summary><thead><tr><th>Item</th><th>Latest</th><th>Change</th><th>Average</th><th>By month</th><th>By supplier (lowest first)</th></tr></thead><tbody>${data.rate_summary.map(r=>`<tr><td>${esc(r.item)}<br><small>per ${esc(r.per)}</small></td><td>${money(r.latest_rate)}<br><small>${esc(r.latest_date)} ${esc(r.latest_supplier)}</small></td><td>${r.change_percent===null?'—':`${Number(r.change_percent)>0?'+':''}${esc(r.change_percent)}%`}</td><td>${money(r.average_rate)}<br><small>${r.buys} purchase(s)</small></td><td>${r.months.map(m=>`${esc(m.month)}: ${money(m.rate)}`).join('<br>')}</td><td>${r.suppliers.map(s=>`${esc(s.supplier||'No supplier name')}: ${money(s.rate)}`).join('<br>')}</td></tr>`).join('')}</tbody></table>`:'<p class="hint">Rates appear after a purchase is received.</p>'}
       <h3>Purchase rate history</h3><ul>${[...data.rates].sort((a,b)=>(b.last_received||b.date).localeCompare(a.last_received||a.date)).map(r=>`<li>${esc(r.last_received||r.date)} · ${esc(r.item)} · ${money(r.display_base_rate)} base / ${money(r.display_unit_rate)} landed per ${r.unit==='brick'?'1,000 ':''}${esc(r.unit)} · ${esc(r.specification)} ${esc(r.supplier)} ${esc(r.voucher)}
       ${r.previous_rate?`<p class="hint">Last comparable: ${money(r.previous_rate.landed_rate)} on ${esc(r.previous_rate.date)} ${esc(r.previous_rate.supplier)} ${esc(r.previous_rate.voucher)} · Difference ${money(r.previous_rate.difference)}${r.previous_rate.percent===null?'':` (${esc(r.previous_rate.percent)}%)`}</p>`:''}</li>`).join('') || '<li>No received purchases yet.</li>'}</ul>
         <h3>Actual stage costs</h3>${data.report.map((r,index)=>`<details data-paged-list="stage-${index}"><summary>${esc(r.stage)} → ${esc(r.substage)}: ${r.lines.length?money(r.known_cost):'No linked costs yet'}${r.completed_on?' · Completed '+esc(r.completed_on):''}${r.unpriced_lines?' · '+r.unpriced_lines+' cost(s) need review':''}</summary>
         <p>${r.completed_on?'Completed '+esc(r.completed_on):'In progress — costs per unit are provisional'}</p>
         <button type="button" class="btn" data-review-stage="${index}">${r.completed_on?'Reopen stage':'Complete stage'}</button>
         <p>${Object.entries(r.breakdown).map(([label,total])=>`${esc(label)} ${money(total)}`).join(' · ')}</p>
         ${pageList(`stage-${index}`)}
        ${r.work_unit_costs.map(x=>`<p>${esc(x.item)}: ${esc(x.quantity)} ${esc(x.unit)} measured${!r.lines.length?'':x.cost_per_unit===null?' · Cost incomplete':' · Whole-stage cost: '+money(x.cost_per_unit)+' per '+esc(x.unit)}</p>`).join('')}</details>`).join('') || '<p>No stage usage, expenses or measurements yet.</p>'}
       <button type="button" class="btn" data-stock-quote>Calculate quotation draft</button>
       ${data.quotes.map(r=>`<p>${esc(r.title)} · ${money(r.total)} <button type="button" class="btn" data-copy-quote="${esc(r.id)}">Copy draft to share</button></p>`).join('')}
       <h3>Stock counts</h3><ul>${[...counts].reverse().map(r=>`<li>${esc(r.date)} · ${esc(r.item)}: ${esc(r.quantity)} ${esc(r.unit)} counted · difference ${esc(r.difference)}
       ${adjustments.has(r.id)?' · Adjusted':Number(r.difference)?` <button type="button" class="btn" data-adjust-count="${esc(r.id)}">Review adjustment</button>`:''}</li>`).join('') || '<li>No physical counts yet.</li>'}</ul>
       ${data.movements.filter(r=>r.kind==='return').map(r=>`<p>${esc(r.date)} · Returned ${esc(r.quantity)} ${esc(r.unit)} ${esc(r.item)} · ${r.credit_difference==null?'Supplier credit or carrying cost needs review':`Carrying cost less credit: ${money(r.credit_difference)}`} <button type="button" class="btn" data-review-return="${esc(r.id)}">Review credit</button></p>`).join('')}
         <details data-stock-review data-paged-list="review"><summary>Unassigned review (${recognized.length})</summary>
         <p class="hint">Likely construction records. Confirm the purpose, delivery or stage only where needed. Suggestions do not create stock.</p>
         ${pageList('review')}
        ${recognized.some(row=>canBatch(suggestions.get(row.id)))?`
        <button type="button" class="btn" data-preview-stage-costs disabled>Preview selected stage costs</button>
        <div data-stage-batch-preview role="status"></div>
        <button type="button" class="btn" data-confirm-stage-costs hidden>Confirm selected stage costs</button>`:''}
         <details data-paged-list="other"><summary>Other Plot spending (${otherExpenses.length})</summary>${pageList('other')}</details></details>
       <details data-stock-action><summary>Record an action</summary>
       ${groupedSelect('kind','Action',[
         ['Stage & site use',[['issue','Actually used in a stage'],['reserve','Set stock aside for a stage'],['release','Release a reservation'],['stage','Add a stage'],['stage_focus','Set current stage for new entries'],['measurement','Record verified stage measurement'],['stage_complete','Complete stage'],['stage_reopen','Reopen stage']]],
         ['Purchases & deliveries',[['order','Book stock / link purchase'],['receive','Receive a pending delivery'],['link_order_purchase','Link a booking to its purchase'],['opening','Verified opening stock']]],
         ['Costs & saved entries',[['direct','Link direct material expense'],['labour','Link labour expense'],['transport','Link transport expense'],['service','Link other stage expense'],['correct_work','Correct a saved stage item']]],
         ['Stock management',[['return','Return to supplier'],['waste','Waste'],['transfer','Transfer to another Plot'],['mix','Combine mixed bulk pile at weighted average'],['count','Record physical count']]],
         ['Corrections & review',[['correct_issue','Correct issued quantity'],['correct_order','Review a booking or delivery correction'],['return_credit','Review supplier credit'],['adjust_count','Review a count adjustment'],['catalogue_item','Add a Plot item']]]
       ])}
       ${select('destination','Destination Plot',[['','Choose a Plot'],...K.S.ledgers.filter(r=>r.type==='plot' && r.id!==lid).map(r=>[r.id,r.name])])}
       <div data-stock-order>${select('order_id','Booking',[['','Choose a booking'],...orderOptions])}${input('receive_quantity','Received quantity','type="number" min=".001" step=".001"')}</div>
       <div data-booking-correction>
        ${select('correction_order','Booking to correct',[['','Choose a booking'],...data.orders.map(r=>[r.id,`${r.date} · ${r.item} · ${r.quantity} ${r.unit} · ${r.voucher||r.supplier||''}`])])}
        ${select('receipt_id','Delivery to correct (optional)',[['','Keep deliveries as recorded']])}
        ${input('received_quantity','Corrected received quantity','type="number" min=".001" step=".001"')}
        <p class="hint">Enter the corrected ordered quantity and, if needed, the corrected quantity for one delivery. The original bill or payment stays unchanged.</p></div>
       <div data-work-correction hidden>
         ${select('work_id','Saved stage item',[['','Choose a stage item']])}
        ${select('work_kind','Correct cost type',Object.entries(workTypes))}
        <p class="hint">This updates the stage report without changing the original expense or bill. Enter a reason below.</p></div>
       ${select('unlinked_booking','Booking to link',[['','Choose a booking'],...data.orders.filter(r=>!r.expense_id && !r.bill_id).map(r=>[r.id,`${r.date} · ${r.item} · ${r.quantity} ${r.unit}`])])}
       ${select('bill_id','Full supplier bill',[['','No supplier bill selected'],...data.unlinked_bills.map(r=>[r.id,`${r.invoice_date} · ${r.party} ${r.reference} · ${money(r.amount)}`])])}
       <div data-count-adjust>${select('count_id','Physical count',[['','Choose a count'],...counts.filter(r=>Number(r.difference) && !adjustments.has(r.id)).map(r=>[r.id,`${r.date} · ${r.item} · difference ${r.difference} ${r.unit}`])])}
       <label><input type="checkbox" name="confirmed_count"> I confirm this adjustment to on-site stock.</label></div>
       <div data-stock-correction>${select('issue_id','Issue',[['','Choose an issue'],...data.movements.filter(r=>r.kind==='issue').map(r=>[r.id,`${r.date} · ${r.substage} · ${r.item} ${r.quantity} ${r.unit}`])])}${input('corrected_quantity','Corrected quantity (in the issued unit)','type="number" min="0" step=".001"')}</div>
        ${select('saved_stock','Use a recorded stock item',[['','Enter item details'],...data.stock.map((r,i)=>[i,`${r.item} · ${r.unit} · ${r.specification}`])])}
        ${material}${stages}${input('date','Date',`type="date" value="${esc(date())}"`)}
        <label data-stage-confirm hidden><input type="checkbox" name="stage_confirmed"> I confirm the stage is complete and its saved measurements are verified.</label>
       ${select('category','New item type',[['Material','Material'],['Labour','Labour']])}
       ${select('return_id','Supplier return',[['','Choose a return'],...data.movements.filter(r=>r.kind==='return').map(r=>[r.id,`${r.date} · ${r.item} · ${r.quantity} ${r.unit}`])])}
       ${input('supplier_credit','Confirmed supplier credit (Rs), if known','type="number" min="0"')}
        ${select('expense_id','Original expense (if already entered)',[['','No linked expense']])}${input('cost','Total booking or opening cost (Rs)','type="number" min="0"')}
       ${input('received','Received so far in the ordered unit (blank = booked only)','type="number" min="0" step=".001"')}
       <label data-multi-option><input name="multi" type="checkbox"> This bill covers several items</label>
       <div data-multi-items><p>Use the original bill values. Delivery is divided by verified weight when all items have a recorded weight, otherwise by item value.</p>
       ${input('bill_discount','Bill discount (leave blank to use the saved discount)','type="number" min="0"')}<div data-purchase-lines>${multiLine}${multiLine}</div>
       <button type="button" class="btn" data-add-purchase-line>Add bill item</button></div>
       <p data-legacy-suggestion class="hint" role="status"></p>
       <label data-stock-mix hidden><input type="checkbox" name="physically_mixed"> I confirm these receipts were combined into one physical pile.</label>
      ${input('freight','Delivery / unloading already included in total (Rs)','type="number" min="0"')}
      ${input('supplier','Supplier')}${input('voucher','Voucher')}
       <div data-stock-batches><details><summary>Choose specific receipts (required for supplier return)</summary>${data.lots.filter(r=>Number(r.left)>0).map(r=>input('lot_'+r.id,esc(`${r.date} · ${r.item} · ${r.left} ${r.unit} available`),'type="number" min="0" step=".001"')).join('')}</details></div>
        ${input('note','Note / correction reason')}<div data-stock-preview class="hint" role="status"></div><p data-stock-error class="hint" role="alert"></p>
        <button type="button" class="btn" data-review-stock-later hidden>Review later</button>
       </details></div><div class="sheet-foot"><button class="btn" type="button" data-close>Cancel</button><button class="btn primary" hidden>Save stock action</button></div>
      </form>`);
    const form = sheet.querySelector('form') || sheet;
    lists(form,data);
    form.querySelector('[data-stock-quote]').onclick=()=>openQuote(lid,data);
    const field = name => form.querySelector(`[name="${name}"]`);
    const deferredOptions = {
      expense_id:{rows:data.unlinked_expenses,label:r=>`${r.date} · ${r.voucher||'No voucher'} · ${r.description} · ${money(r.amount)}`},
      work_id:{rows:data.work,label:r=>`${r.date} · ${r.item} · ${r.substage} · ${money(r.cost)}`}
    };
    for (const [name, options] of Object.entries(deferredOptions)) {
      const picker = field(name);
      picker.addEventListener('focus',()=>{
        const selected = picker.value;
        const all = document.createDocumentFragment();
        for (const row of options.rows) all.append(new Option(options.label(row),row.id));
        picker.options.length=1;
        picker.append(all);
        picker.value=selected;
        options.loaded=true;
      },{once:true});
    }
    const lineBox = form.querySelector('[data-purchase-lines]');
    const notes = form.querySelector('[data-legacy-suggestion]');
    form.querySelector('[data-add-purchase-line]').onclick = () => lineBox.insertAdjacentHTML('beforeend', multiLine);
     const linkedActions = ['order','direct','labour','transport','service','link_order_purchase'];
    function change() {
      const kind = field('kind').value;
      const order = kind === 'order';
      const multi = order && field('multi').checked;
      const allocated = allocatedActions.includes(kind);
      form.querySelector('[data-stock-order]').hidden = kind !== 'receive';
      form.querySelector('[data-stock-correction]').hidden = kind !== 'correct_issue';
      form.querySelector('[data-stock-mix]').hidden = kind !== 'mix';
      form.querySelector('[data-count-adjust]').hidden = kind !== 'adjust_count';
      form.querySelector('[data-multi-option]').hidden = !order;
      form.querySelector('[data-multi-items]').hidden = !multi;
      form.querySelector('[data-booking-correction]').hidden = kind !== 'correct_order';
      form.querySelector('[data-work-correction]').hidden = kind !== 'correct_work';
      form.querySelector('[data-stage-confirm]').hidden = kind !== 'stage_complete';
      field('unlinked_booking').parentElement.hidden = kind !== 'link_order_purchase';
      field('bill_id').parentElement.hidden = !linkedActions.includes(kind);
      field('destination').parentElement.hidden = kind !== 'transfer';
      field('saved_stock').parentElement.hidden = !(allocated || ['count','reserve','release','mix'].includes(kind));
      form.querySelector('[data-stock-material]').hidden = multi || !(['opening','count','direct','order','reserve','release','measurement','stage_complete','mix','correct_order','correct_work','catalogue_item'].includes(kind) || allocated);
      field('quantity').parentElement.hidden = ['mix','catalogue_item'].includes(kind);
      for (const name of ['unit','specification']) field(name).parentElement.hidden = kind==='catalogue_item';
      form.querySelector('[data-material-details]').hidden = ['catalogue_item','measurement','stage_complete'].includes(kind) ||
        kind==='correct_work' && field('work_kind').value!=='direct';
      form.querySelector('[data-stock-stage]').hidden = !['issue','direct','labour','transport','service','stage','reserve','release','measurement','stage_complete','stage_reopen','correct_work','stage_focus'].includes(kind);
      field('expense_id').parentElement.hidden = !linkedActions.includes(kind);
      field('category').parentElement.hidden = kind !== 'catalogue_item';
      field('received').parentElement.hidden = !order || multi;
      field('supplier_credit').parentElement.hidden = !['return','return_credit'].includes(kind);
      field('return_id').parentElement.hidden = kind !== 'return_credit';
      field('cost').parentElement.hidden = !(order && !field('expense_id').value && !field('bill_id').value || kind === 'opening');
      field('freight').parentElement.hidden = !order && kind!=='direct';
      field('supplier').parentElement.hidden = field('voucher').parentElement.hidden = !order || !!(field('expense_id').value || field('bill_id').value);
      form.querySelector('[data-stock-batches]').hidden = !allocated;
      notes.hidden = !linkedActions.includes(kind);
    }
    field('kind').onchange=change; change();
     field('multi').onchange=change;
     field('work_kind').onchange=change;
     field('work_id').onchange = () => {
       const saved = data.work.find(row=>row.id===field('work_id').value);
       if (!saved) return;
       field('work_kind').value=saved.kind;
       for (const k of ['item','quantity','unit','specification','stage','substage',...rateFields]) {
         field(k).value=saved[k] || '';
       }
       field('stage').dispatchEvent(new Event('input'));
       field('note').value='';
       change();
     };
    field('count_id').onchange = () => {
      const count = counts.find(r=>r.id===field('count_id').value);
      if (count) field('date').value=count.date;
      field('confirmed_count').checked=false;
    };
    field('correction_order').onchange = () => {
      const order = data.orders.find(r=>r.id===field('correction_order').value);
      const deliveries = data.movements.filter(r=>r.kind==='receive' && r.order_id===order?.id);
      field('receipt_id').replaceChildren(new Option('Keep deliveries as recorded',''),
        ...deliveries.map(r=>new Option(`${r.date} · ${r.quantity} ${r.unit}`,r.id)));
      field('receipt_id').onchange();
      if (order) for (const k of ['item','quantity','unit','specification',...rateFields]) field(k).value=order[k] || '';
    };
    field('receipt_id').onchange = () => {
      const receipt = data.movements.find(r=>r.id===field('receipt_id').value);
      field('received_quantity').parentElement.hidden = !receipt;
      field('received_quantity').value=receipt?.quantity || '';
    };
    field('receipt_id').onchange();
    field('saved_stock').onchange = () => {
      const stock = data.stock[field('saved_stock').value];
      for (const k of ['item','unit','specification',...rateFields]) field(k).value=stock?.[k] || '';
    };
    field('expense_id').onchange = () => {
      const row = data.unlinked_expenses.find(r=>r.id===field('expense_id').value);
      if (row) field('bill_id').value='';
      notes.textContent='';
      change();
      if (!row) return;
       const found = suggestions.get(row.id) || {};
       const receipt = receiptSuggestion(row.id);
       for (const k of ['item','quantity','unit']) field(k).value=receipt?.[k] || found[k] || '';
       for (const k of ['specification',...rateFields]) field(k).value=k==='size' ? receipt?.size || '' : '';
       for (const k of ['stage','substage']) field(k).value=found[k] || '';
       field('stage').dispatchEvent(new Event('input'));
       if (found.termite) {
         notes.textContent='Was this a product purchase, or treatment that was applied? Confirm before linking.';
       } else if (found.review) {
        notes.textContent='Review the original full bill. An advance or instalment is not the material purchase cost.';
       } else if (found.service) {
         notes.textContent=found.stage ? 'Confirm the suggested stage before linking this cost.' : 'Choose the stage before linking this cost.';
       } else if (receipt?.quantity) {
         notes.textContent='Quantity and unit filled from the receipt line matching this saved amount. Confirm the purchase purpose.';
       } else if (found.missingWeight && !found.unit) {
         notes.textContent='This entry records steel lengths. Confirm actual weight in kg or metric tonnes.';
       } else if (found.inferredUnit) {
         notes.textContent='The saved quantity has no unit. Confirm that it means individual bricks.';
       } else if (field('quantity').value && field('unit').value) {
        notes.textContent='Quantity and unit filled from the saved entry. Confirm the purpose.';
      } else {
        notes.textContent='The saved entry does not verify both quantity and unit. Check the bill before linking.';
       }
       if (found.stage) notes.textContent += ` Suggested stage from ${found.stageSource}: ${found.stage} / ${found.substage}.`;
       if (found.stageConflict) notes.textContent += ' Multiple stages in the description; confirm which applies.';
       if (receipt?.message) notes.textContent += ' ' + receipt.message;
       field('received').value='';
       field('date').value=row.date;
    };
    field('bill_id').onchange = () => {
      const row = data.unlinked_bills.find(r=>r.id===field('bill_id').value);
      if (row) {
        field('expense_id').value='';
        field('date').value=row.invoice_date;
        notes.textContent='The full saved bill supplies the cost. Payments stay on that bill.';
      }
      change();
    };
    const id=operation();
    let confirmed = null;
    const previewBox = form.querySelector('[data-stock-preview]');
    const btn = form.querySelector('.sheet-foot button.primary');
    const actionDetails = form.querySelector('[data-stock-action]');
    actionDetails.addEventListener('toggle',()=>{btn.hidden=!actionDetails.open;});
    form.querySelector('[data-open-stock-action]').onclick = () => {
      actionDetails.open = true;
      actionDetails.scrollIntoView({block:'start'});
      field('kind').focus();
    };
    const guidePanel = form.querySelector('[data-stage-guide]');
    const guideDeferred = form.querySelector('[data-stage-guide-deferred]');
    const guideStart = guidePanel.querySelector('[data-stage-guide-start]');
    const guideChoice = guidePanel.querySelector('[data-stage-guide-choice]');
    const guideLabel = guidePanel.querySelector('[data-stage-guide-label]');
    const guideNext = guidePanel.querySelector('[data-stage-guide-next]');
    const guideAnswer = guidePanel.querySelector('[data-stage-guide-answer]');
    const reviewLater = form.querySelector('[data-review-stock-later]');
    let reviewReturn;
    const reviewPosition = control => ({control, top:control.getBoundingClientRect().top-form.getBoundingClientRect().top});
    let guideMode;
    function chooseGuideMode(mode) {
      guideMode=mode;
      const isPlan = mode==='plan';
      const suggested = isPlan && suggestLayout ? {stage:'Foundation',substage:'Plinth Layout'} : !isPlan && guidanceStage;
      guideLabel.innerHTML = `<b>2 of 2 · ${isPlan?'Which stage are you considering?':'What work is underway now?'}</b>
        <select class="input"><option value="">Choose a stage</option>${guideStages.map((row,index)=>
          `<option value="${index}" ${row.stage===suggested?.stage && row.substage===suggested?.substage?'selected':''}>
            ${esc(row.stage)} / ${esc(row.substage)}</option>`).join('')}</select>`;
      const picker = guideLabel.querySelector('select');
      picker.onchange = () => {
        guideNext.disabled=picker.value==='';
        guideAnswer.textContent='';
      };
      picker.onchange();
      guideAnswer.textContent = suggested ? isPlan ? 'Suggested after the last recorded Raft stage. Check your drawing and site sequence.' :
        'Suggested from the saved stage history. Change it if work has moved on.' : '';
      guideStart.hidden=true;
      guideChoice.hidden=false;
      picker.focus();
    }
    const previewRoute = endpoint(lid).replace('?','/preview?');
    const receiptRoute = endpoint(lid).replace('?','/receipts?');
    const batchPreview = form.querySelector('[data-preview-stage-costs]');
    const batchSave = form.querySelector('[data-confirm-stage-costs]');
    const batchDetails = form.querySelector('[data-stage-batch-preview]');
    const selectedCosts = () => [...form.querySelectorAll('[data-select-stage-cost]:checked')];
    let batch, batchBusy = false, reviewing;
    let receiptQueue = Promise.resolve();
    const rowFor = eid => data.unlinked_expenses.find(row=>row.id===eid) ||
      (data.linked_descriptions?.[eid] && {id:eid,description:data.linked_descriptions[eid]});
    const receiptSuggestion = eid => {
      const row = rowFor(eid);
      const crop = [...(cropReviews.get(eid)?.values() || [])];
      const cropped = crop.some(doc=>doc.lines.some(line=>line.expense_id===eid));
      const docs = cropped ? crop.filter(doc=>doc.lines.some(line=>line.expense_id===eid))
                           : [...(receiptReviews.get(eid)?.values() || [])];
      return receiptHint(row,suggestions.get(eid) || (row && suggestion(row.description)),docs);
    };
    function showListPage(key) {
      const {rows,render,empty} = listsToShow.get(key);
      const list = form.querySelector(`[data-page-list="${key}"]`);
      const more = form.querySelector(`[data-more-rows="${key}"]`);
      const start = list.children.length;
      const page = rows.slice(start,start+40);
      list.insertAdjacentHTML('beforeend',page.map(render).join('') || (!start ? `<li>${esc(empty)}</li>` : ''));
      more.hidden=start+page.length>=rows.length;
    }
    for (const panel of form.querySelectorAll('[data-paged-list]')) {
      panel.addEventListener('toggle',()=>{
        if (panel.open && !panel.querySelector('[data-page-list]').children.length) showListPage(panel.dataset.pagedList);
      });
    }
    async function scanReceipts(eid) {
      const refs = data.receipt_refs?.[eid];
      if (!refs?.length) return;
      const controls = [...form.querySelectorAll('[data-read-saved-receipts]')];
      const alreadyRead = refs.filter(sha=>receiptReviews.get(eid)?.has(sha));
      if (alreadyRead.length!==refs.length) {
        controls.forEach(control=>control.disabled=true);
        try {
          const {reviews} = await api(receiptRoute,{method:'POST',body:JSON.stringify({expense_id:eid,already_read:alreadyRead})});
          for (const [entry,docs] of Object.entries(reviews)) {
            if (!receiptReviews.has(entry)) receiptReviews.set(entry,new Map());
            for (const doc of docs) receiptReviews.get(entry).set(doc.sha256,doc);
          }
        } finally {
          controls.forEach(control=>control.disabled=false);
        }
      }
      for (const panel of form.querySelectorAll('[data-review-receipts]')) {
        const entry = panel.dataset.reviewReceipts;
        const docs = visibleDocsFor(entry);
        if (!docs.length) continue;
        const hint = receiptSuggestion(entry);
        let printed = '';
        if (hint?.message) printed = `<p class="hint">${esc(hint.message)}</p>`;
        if (hint?.item && typicalUse[hint.item] && !suggestions.get(entry)?.item) {
          printed += `<p class="hint">Typical use: ${esc(typicalUse[hint.item])}</p>`;
        }
        panel.innerHTML = `${printed}<ul>${docs.map(doc=>{
          const lines = doc.lines.filter(line=>!line.expense_id || line.expense_id===entry);
          const retry = doc.attachment && !doc.selected_area && /^image\//.test(doc.attachment.mime||'')
            ? `<details data-crop-doc="${esc(doc.sha256)}" data-crop-entry="${esc(entry)}">
                <summary>Try reading one area of the original photo</summary>
                <div data-crop-stage><img src="/api/attachment/${encodeURIComponent(doc.attachment.id)}"
                    alt="${esc(doc.name)}" draggable="false"><div data-crop-box hidden></div></div>
                <p class="hint">Drag over one line. The original photo is unchanged; the reading is only a suggestion.</p>
                <button type="button" class="btn" data-crop-read disabled>Read this area</button>
                <p class="hint" data-crop-status role="status"></p></details>` : '';
          return `<li>${esc(doc.name)}${doc.selected_area?' · Selected area only':''}${doc.voucher_only?' · Same date and voucher; not attached to this entry.':''}${doc.warning?' · '+esc(doc.warning):''}${lines.length?`<ul>${lines.map(line=>
            `<li>${esc(line.label)}${line.quantity?` · ${esc(line.quantity)} ${esc(line.unit)} × ${money(Number(line.rate))}`:''}
            · ${money(Number(line.amount))}${line.expense_id===entry?' · matches saved amount':' · check against saved line'}</li>`).join('')}</ul>`:''}${retry}</li>`;
        }).join('')}</ul><p class="hint">Receipt reading is a suggestion. Confirm delivery or actual use separately.</p>`;
      }
      bindCropRetry();
    }
    function bindCropRetry() {
      for (const block of form.querySelectorAll('[data-crop-doc]')) {
        const stage = block.querySelector('[data-crop-stage]'), image = stage.querySelector('img'),
          box = stage.querySelector('[data-crop-box]'), button = block.querySelector('[data-crop-read]'),
          status = block.querySelector('[data-crop-status]');
        let start = null, end = null;
        const point = event => {
          const rect = image.getBoundingClientRect();
          return {x:Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width)),
                  y:Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height))};
        };
        const draw = () => {
          if (!start || !end) return;
          box.hidden=false;
          box.style.left=(Math.min(start.x,end.x)*100)+'%';
          box.style.top=(Math.min(start.y,end.y)*100)+'%';
          box.style.width=(Math.abs(end.x-start.x)*100)+'%';
          box.style.height=(Math.abs(end.y-start.y)*100)+'%';
        };
        image.addEventListener('pointerdown', event => {
          if (!image.complete || !image.naturalWidth) return;
          event.preventDefault(); start=point(event); end=null; box.hidden=true;
          image.setPointerCapture?.(event.pointerId);
        });
        image.addEventListener('pointermove', event => { if (start){ end=point(event); draw(); } });
        image.addEventListener('pointerup', event => {
          if (!start) return;
          end=point(event); draw(); start=null;
          const valid = box.offsetWidth/image.clientWidth>=.015 && box.offsetHeight/image.clientHeight>=.015;
          button.disabled=!valid;
          status.textContent=valid?'Selected area ready.':'Select a larger area of the photo.';
        });
        button.onclick = async () => {
          if (!end || button.disabled) return;
          button.disabled=true; status.textContent='Reading the selected area…';
          try {
            const left=Math.min(parseFloat(box.style.left)/100,parseFloat(box.style.left)/100+parseFloat(box.style.width)/100);
            const top=Math.min(parseFloat(box.style.top)/100,parseFloat(box.style.top)/100+parseFloat(box.style.height)/100);
            const result = await api(receiptRoute,{method:'POST',body:JSON.stringify({
              expense_id:block.dataset.cropEntry,receipt_sha:block.dataset.cropDoc,
              area:[left,top,left+parseFloat(box.style.width)/100,top+parseFloat(box.style.height)/100]
            })});
            for (const [entry,docs] of Object.entries(result.reviews||{})) {
              if (!cropReviews.has(entry)) cropReviews.set(entry,new Map());
              for (const doc of docs) cropReviews.get(entry).set(doc.sha256,doc);
            }
            paintReceiptPanels();
          } catch (err) { status.textContent=err.message; button.disabled=false; }
        };
      }
    }
    function paintReceiptPanels() {
      for (const panel of form.querySelectorAll('[data-review-receipts]')) {
        const entry = panel.dataset.reviewReceipts;
        const docs = visibleDocsFor(entry);
        if (!docs.length) continue;
        const hint = receiptSuggestion(entry);
        let printed = '';
        if (hint?.message) printed = `<p class="hint">${esc(hint.message)}</p>`;
        if (hint?.item && typicalUse[hint.item] && !suggestions.get(entry)?.item) {
          printed += `<p class="hint">Typical use: ${esc(typicalUse[hint.item])}</p>`;
        }
        panel.innerHTML = `${printed}<ul>${docs.map(doc=>{
          const lines = doc.lines.filter(line=>!line.expense_id || line.expense_id===entry);
          const retry = doc.attachment && !doc.selected_area && /^image\//.test(doc.attachment.mime||'')
            ? `<details data-crop-doc="${esc(doc.sha256)}" data-crop-entry="${esc(entry)}">
                <summary>Try reading one area of the original photo</summary>
                <div data-crop-stage><img src="/api/attachment/${encodeURIComponent(doc.attachment.id)}"
                    alt="${esc(doc.name)}" draggable="false"><div data-crop-box hidden></div></div>
                <p class="hint">Drag over one line. The original photo is unchanged; the reading is only a suggestion.</p>
                <button type="button" class="btn" data-crop-read disabled>Read this area</button>
                <p class="hint" data-crop-status role="status"></p></details>` : '';
          return `<li>${esc(doc.name)}${doc.selected_area?' · Selected area only':''}${doc.voucher_only?' · Same date and voucher; not attached to this entry.':''}${doc.warning?' · '+esc(doc.warning):''}${lines.length?`<ul>${lines.map(line=>
            `<li>${esc(line.label)}${line.quantity?` · ${esc(line.quantity)} ${esc(line.unit)} × ${money(Number(line.rate))}`:''}
            · ${money(Number(line.amount))}${line.expense_id===entry?' · matches saved amount':' · check against saved line'}</li>`).join('')}</ul>`:''}${retry}</li>`;
        }).join('')}</ul><p class="hint">Receipt reading is a suggestion. Confirm delivery or actual use separately.</p>`;
      }
      bindCropRetry();
    }
    function queueReceiptScan(eid) {
      const task = receiptQueue.then(()=>scanReceipts(eid));
      receiptQueue = task.catch(()=>{});
      return task;
    }
    function resetBatch() {
      if (!batchPreview) return;
      batch = null;
      batchDetails.textContent='';
      batchSave.hidden=true;
      batchPreview.disabled=!selectedCosts().length;
    }
    form.addEventListener('change', event => {
      if (event.target.hasAttribute('data-select-stage-cost')) resetBatch();
    });
    async function reviewBatch(save) {
      if (batchBusy || save && !batch) return;
      batchBusy=true;
      batchPreview.disabled=batchSave.disabled=true;
      const selection = selectedCosts();
      selection.forEach(control=>control.disabled=true);
      try {
        if (save) {
          await api(endpoint(lid),{method:'POST',body:JSON.stringify(batch)});
          K.closeSheet(true);
          toast({text:'Selected stage costs saved'});
          await K.openConstructionStock(lid);
          return;
        }
        const rows = selection.map(control=>{
          const expense_id = control.dataset.selectStageCost;
          const {stage,substage,kind} = suggestions.get(expense_id);
          return {expense_id,stage,substage,kind};
        });
        const request = {kind:'link_stage_batch',rows,operation:operation()};
        const result = await api(previewRoute,{method:'POST',body:JSON.stringify(request)});
        batch={...request,confirmed_batch:result.confirmation};
        batchDetails.innerHTML=`<p>Link these existing costs to the shown stages. No new payment or stock.</p><ul>${result.rows.map(row=>
          `<li>${esc(row.date)} · ${esc(row.voucher||'No voucher')} · ${esc(row.description)} · ${money(row.amount)} ·
           ${esc(workTypes[row.kind])} · ${esc(row.stage)} / ${esc(row.substage)}</li>`).join('')}</ul>`;
        batchSave.hidden=false;
      } catch(err) {
        if (!save || err.status===400) resetBatch();
        batchDetails.textContent=err.message;
      } finally {
        selection.forEach(control=>control.disabled=false);
        batchBusy=false;
        batchSave.disabled=false;
        batchPreview.disabled=!selectedCosts().length;
      }
    }
    function focusAction(kind, control, id) {
      actionDetails.open=true;
      btn.hidden=false;
      reviewLater.hidden=true;
      field('kind').value=kind;
      if (control) {
        const options = deferredOptions[control];
        if (options && !options.loaded && ![...field(control).options].some(option=>option.value===id)) {
          const row = options.rows.find(candidate=>candidate.id===id);
          if (row) field(control).add(new Option(options.label(row),row.id));
        }
        field(control).value=id;
        field(control).onchange?.();
      }
      change();
      form.querySelector('[data-stock-preview]').textContent='';
      confirmed=null;
      btn.textContent='Save stock action';
      field('kind').scrollIntoView({block:'center'});
    }
     form.addEventListener('click', async event => {
       const action = event.target.dataset;
       if (action.moreRows) showListPage(action.moreRows);
       if ('reviewStockLater' in action) {
         form.dispatchEvent(new Event('input'));
         actionDetails.open=false;
         btn.hidden=true;
         if (reviewReturn?.control.isConnected) {
           const {control,top} = reviewReturn;
           control.focus({preventScroll:true});
           form.scrollTop += reviewPosition(control).top-top;
         }
         reviewReturn=null;
         toast({text:'You can return to this saved expense when the detail is available.'});
       }
       if ('openStockReview' in action) {
         const review = form.querySelector('[data-stock-review]');
         review.open=true;
         review.querySelector('summary').focus();
         review.scrollIntoView({block:'start'});
       }
       if ('openStageGuide' in action) {
         guidePanel.hidden=!guidePanel.hidden;
         guideDeferred.hidden=true;
         guideStart.hidden=false;
         guideChoice.hidden=true;
       }
       if ('skipStageGuide' in action) {
         guidePanel.hidden=true;
         guideDeferred.textContent='You can keep recording expenses. When you know the last work done on site, use Quick stage setup again.';
         guideDeferred.hidden=false;
         form.querySelector('[data-open-stage-guide]').focus();
       }
       if (action.stageGuideMode) chooseGuideMode(action.stageGuideMode);
       if ('stageGuideBack' in action) {
         guideChoice.hidden=true;
         guideStart.hidden=false;
       }
       if ('stageGuideNext' in action) {
         const selected = guideStages[guideLabel.querySelector('select').value];
         if (guideMode==='plan') {
           const tip = Object.hasOwn(stageGuidance,selected.substage) ? stageGuidance[selected.substage] : 'Check when this stage is due on your project.';
           guideAnswer.textContent=`${tip} When work starts, come back to set the current stage.`;
         } else {
           focusAction('stage_focus');
           field('stage').value=selected.stage;
           field('substage').value=selected.substage;
           field('stage').dispatchEvent(new Event('input'));
           guidePanel.hidden=true;
         }
       }
       if ('previewStageCosts' in action || 'confirmStageCosts' in action) {
         await reviewBatch('confirmStageCosts' in action);
         return;
       }
       if (action.readSavedReceipts) {
         try { await queueReceiptScan(action.readSavedReceipts); }
         catch (err) { toast({text:err.message,err:true}); }
         return;
       }
       if ('selectCurrentStage' in action) {
         focusAction('stage_focus');
         for (const k of ['stage','substage']) field(k).value=data.current_stage?.[k] || '';
         field('stage').dispatchEvent(new Event('input'));
       }
       if (action.originalExpense) {
         try {
           const register = await api('ledger/'+encodeURIComponent(lid));
           const entry = register.items.find(row=>row.id===action.originalExpense);
           if (entry) await K.openEntryPreview(entry);
           else toast({text:'The original entry is no longer in this Plot register.',err:true});
         } catch (err) { toast({text:err.message,err:true}); }
       }
       if (action.originalBill) await K.openPayables(lid,action.originalBill);
      if (action.receiveBooking) focusAction('receive','order_id',action.receiveBooking);
       if (action.correctBooking) focusAction('correct_order','correction_order',action.correctBooking);
        if (action.correctWork) {
          reviewReturn=reviewPosition(event.target);
          focusAction('correct_work','work_id',action.correctWork);
         if (action.suggestedItem) field('item').value=action.suggestedItem;
         if (action.suggestedKind) {
           field('work_kind').value=action.suggestedKind;
           change();
         }
         const saved = data.work.find(row=>row.id===action.correctWork);
         const receipt = receiptSuggestion(saved?.expense_id);
         if (receipt?.quantity && !saved.quantity) {
           field('quantity').value=receipt.quantity;
           field('unit').value=receipt.unit;
         }
         if (receipt?.message || action.suggestedItem==='Polythene') {
           notes.hidden=false;
           notes.textContent=action.suggestedItem==='Polythene' ?
             `Confirm where the sheet was used, its unit and width. ${receipt?.message || ''}` : receipt.message;
         }
          reviewLater.hidden=false;
       }
      if (action.reviewStage !== undefined) {
        const stage = data.report[Number(action.reviewStage)];
        focusAction(stage.completed_on?'stage_reopen':'stage_complete');
        for (const k of ['stage','substage']) field(k).value=stage[k];
        for (const k of ['item','quantity','unit']) field(k).value='';
        field('stage_confirmed').checked=false;
      }
      if (action.linkBooking) focusAction('link_order_purchase','unlinked_booking',action.linkBooking);
      if (action.adjustCount) focusAction('adjust_count','count_id',action.adjustCount);
      if (action.reviewReturn) focusAction('return_credit','return_id',action.reviewReturn);
       if (action.reviewExpense) {
         const row = data.unlinked_expenses.find(r=>r.id===action.reviewExpense);
          const ticket = reviewing = Symbol();
          const control = event.target;
          const returnTo = reviewPosition(control);
         control.disabled=true;
         try {
           if (!unrelatedPlotExpense(row)) await queueReceiptScan(row.id);
         } catch (err) {
           toast({text:err.message,err:true});
         } finally {
           control.disabled=false;
         }
         if (!form.isConnected || reviewing!==ticket) return;
         const found = suggestions.get(row.id);
         focusAction(found?.kind || 'order','expense_id',row.id);
          reviewReturn=returnTo;
         reviewLater.hidden=false;
      }
      if (action.copyQuote) copyQuote(data.quotes.find(r=>r.id===action.copyQuote));
      if ('removePurchaseLine' in action && lineBox.children.length>2) event.target.closest('fieldset').remove();
    });
     if (initial.kind==='correct_order') focusAction('correct_order','correction_order',initial.id);
     if (initial.kind==='correct_work') focusAction('correct_work','work_id',initial.id);
     form.closest('.sheet, .scrim, body')?.querySelectorAll('[data-fix-issue]').forEach(b=>b.addEventListener('click',()=>focusAction('correct_issue','issue_id',b.dataset.fixIssue)));
     if (initial.focus==='rates') { const h = document.getElementById('csRates'); if (h) { h.scrollIntoView({block:'start'}); h.focus({preventScroll:true}); } }   // 2.9.2: Rate summary opens straight at the rates
     form.addEventListener('input', event => {
       if (event.target.hasAttribute('data-select-stage-cost')) return;
       confirmed = null; previewBox.textContent = ''; btn.textContent = 'Save stock action';
      form.querySelector('[data-stock-error]').textContent = '';
    });
     form.onsubmit = async event => {
       event.preventDefault();
       const btn = form.querySelector('.sheet-foot button.primary');
       if (!actionDetails.open || btn.disabled) return;
      const row = Object.fromEntries(Object.entries(values(form)).filter(([k])=>k));
      const top = form.querySelector('[data-stock-material]');
      Object.assign(row,values(top));
      if (row.kind === 'mix') row.physically_mixed = field('physically_mixed').checked;
      if (row.kind!=='order' && row.kind!=='direct') row.freight='';
      if (row.kind === 'receive') row.quantity = row.receive_quantity;
      if (row.kind === 'correct_issue') row.quantity = row.corrected_quantity;
      if (row.kind === 'correct_order') row.order_id = row.correction_order;
      if (row.kind === 'link_order_purchase') row.order_id = row.unlinked_booking;
      if (row.kind === 'adjust_count') row.confirmed=field('confirmed_count').checked;
      if (row.kind === 'stage_complete') row.confirmed=field('stage_confirmed').checked;
      if (row.kind === 'order') {
        row.stage=row.substage='';
        row.received=field('received').value;
        if (field('multi').checked) row.lines=[...lineBox.children].map(values);
      }
      if (['labour','transport','service'].includes(row.kind)) {
        row.item=(data.unlinked_expenses.find(r=>r.id===row.expense_id)?.description || '').slice(0,120);
        row.quantity=row.unit='';
      }
      const allocated = allocatedActions.includes(row.kind);
        const correction = ['correct_order','correct_work','correct_issue'].includes(row.kind);
      if (allocated) row.parts = Object.entries(row).filter(([k,v])=>k.startsWith('lot_') && Number(v)>0)
        .map(([k,v])=>({receipt_id:k.slice(4),quantity:v}));
      btn.disabled = true;
      try {
        if ((allocated || correction) && !confirmed) {
          const preview = await api(endpoint(lid).replace('?','/preview?'),{method:'POST',body:JSON.stringify(row)});
          confirmed = preview;
           if (row.kind === 'correct_work') {
             const describe = x => `${workTypes[x.kind]} · ${x.item}${x.quantity ? ' · '+x.quantity+' '+x.unit : ''} · ${x.stage} / ${x.substage}`;
             previewBox.textContent = `${describe(preview.original)} → ${describe(preview.corrected)}. ${money(preview.corrected.cost)} on the original expense or bill stays unchanged.`;
            } else if (row.kind === 'correct_issue') {
              const {original,corrected,before,after} = preview;
              const stageCost = impact => `${money(impact.stage_cost)}${impact.unpriced_lines?' known (some costs need review)':''}`;
              const completed = before.completed_on ? ` This changes a completed stage (${before.completed_on}).` : '';
              previewBox.textContent = `${original.item}: ${original.quantity} → ${corrected.quantity} ${original.unit} issued. `+
                `On site: ${before.on_site} → ${after.on_site}; reserved: ${before.reserved} → ${after.reserved}. `+
                `${original.stage} / ${original.substage}: ${stageCost(before)} → ${stageCost(after)}.${completed} Original payment unchanged.`;
            } else if (correction) {
            const old = preview.original, next = preview.corrected;
            const lines = preview.changes.map(({plot,before,after})=>{
              const label = after.substage || ({receive:'Delivery',transfer:'Transfer',mix:'Mixed pile',reserve:'Reservation'}[after.kind] || after.kind);
              const place = K.findLedger(plot)?.name || 'Plot';
              const cost = v => v==null?'cost pending':money(v);
              return `<li>${esc(place)} · ${esc(label)} · ${esc(after.date)}: ${esc(before.quantity)} → ${esc(after.quantity)} ${esc(after.unit)}${after.kind==='reserve'?'':` · ${cost(before.cost)} → ${cost(after.cost)}`}</li>`;
            });
            previewBox.innerHTML = `<p>Booking: ${esc(old.quantity)} → ${esc(next.quantity)} ${esc(next.unit)}. Original payment unchanged.</p><ul>${lines.join('')}</ul>`;
          } else {
            previewBox.textContent = `${preview.cost_method}: ${preview.parts.map(p=>`${p.quantity} from ${preview.receipts[p.receipt_id]} (${p.cost===null?'Cost pending':money(p.cost)})`).join(' + ')}. Stock after: ${preview.remaining} on site · ${preview.reserved} reserved · ${preview.free} free.${preview.credit_difference==null?'':` Carrying cost less supplier credit: ${money(preview.credit_difference)}.`}`;
          }
          btn.textContent = 'Confirm and save';
          btn.disabled = false;
          return;
        }
        if (allocated) {
          row.confirmed_parts = confirmed.parts;
          row.confirmed_stock = {remaining:confirmed.remaining,reserved:confirmed.reserved};
        }
        if (correction) row.confirmed_correction=confirmed.confirmation;
        await api(endpoint(lid),{method:'POST',body:JSON.stringify({...row,operation:id})});
        K.closeSheet(true);
        toast({text:'Construction record saved'});
        await K.openConstructionStock(lid);
      } catch(err) {
        confirmed = null; previewBox.textContent = ''; btn.textContent = 'Save stock action';
        form.querySelector('[data-stock-error]').textContent=err.message;
        btn.disabled = false;
      }
    };
  };
  /* Take a register entry back out of Construction Stock (only while none of it is used), so a wrong
     entry can then be deleted. Opened from the register when Delete is refused for a linked entry. */
  K.openUnlinkPurchase = async (lid, eid, entry, done) => {
    const qty = (q, unit) => `${K.nf.format(Number(q))} ${esc(unit || '')}`;
    const sheet = openSheet(`<form class="sheet" role="dialog" aria-label="Remove from stock">
      <div class="sheet-head"><h2>Remove from stock</h2><button class="btn" type="button" data-close>Close</button></div>
      <div class="sheet-body"><p><b>${esc(entry?.description || 'This entry')}</b>${entry ? ` · ${money(entry.amount)}` : ''}</p>
        <div data-unlink-preview role="status"><p class="faint">Checking…</p></div>
        <label class="field">Reason<input class="input" name="note" maxlength="300" required placeholder="For example: entered twice, wrong purchase"></label></div>
      <div class="sheet-foot"><button type="button" class="btn" data-close>Cancel</button><button class="btn primary" disabled>Remove from stock</button></div></form>`);
    const form = sheet.querySelector('form') || sheet;
    const box = form.querySelector('[data-unlink-preview]'), save = form.querySelector('.btn.primary'), note = form.querySelector('[name=note]');
    const payload = () => ({kind: 'unlink_purchase', expense_id: eid, date: K.defaultDate(), note: note.value.trim()});
    let preview = null;
    const check = async () => {
      if (!note.value.trim()){ save.disabled = true; return; }
      try {
        preview = await api('construction-stock/preview?ledger=' + encodeURIComponent(lid), {method: 'POST', body: JSON.stringify(payload())});
        save.disabled = false;
      } catch (e){ preview = null; save.disabled = true; box.innerHTML = `<p class="err">${esc(e.message)}</p>`; }
    };
    try {
      preview = await api('construction-stock/preview?ledger=' + encodeURIComponent(lid), {method: 'POST', body: JSON.stringify({...payload(), note: 'check'})});
      const lines = [...preview.receipts.map(r => `Delivery ${qty(r.quantity, r.unit)} ${esc(r.item)} (${K.fdate(r.date)}) leaves stock`),
                     ...preview.orders.filter(o => !preview.receipts.some(r => r.order_id === o.id)).map(o => `Booking ${qty(o.quantity, o.unit)} ${esc(o.item)} is removed`),
                     ...preview.work.map(w => `Stage cost ${esc(w.item)} · ${esc(w.stage)} › ${esc(w.substage)} · ${money(w.cost)} is removed`)];
      box.innerHTML = `<ul>${lines.map(l => `<li>${l}</li>`).join('')}</ul>` +
        (preview.stock_after.length ? `<p>Stock after: ${preview.stock_after.map(s => `${esc(s.item)} ${qty(s.available, s.unit)}`).join(', ')}</p>` : '') +
        '<p class="faint">The register entry itself stays; delete it afterwards if it is wrong. History keeps what was removed.</p>';
      preview = null;
    } catch (e){ box.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
    note.addEventListener('input', () => { preview = null; save.disabled = !note.value.trim(); });
    form.addEventListener('submit', async e => {
      e.preventDefault();
      save.disabled = true;
      try {
        if (!preview) await check();
        if (!preview) return;
        await api('construction-stock?ledger=' + encodeURIComponent(lid), {method: 'POST',
          body: JSON.stringify({...payload(), operation: operation(), confirmed_removal: preview.confirmation})});
        K.closeSheet(true);
        toast({text: 'Removed from stock', sub: 'You can delete the entry now'});
        done && done();
      } catch (e){ toast({text: e.message, err: true}); save.disabled = false; }
    });
  };
})();
