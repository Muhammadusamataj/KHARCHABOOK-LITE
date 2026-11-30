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
  const stages = `<div data-stock-stage>${input('stage','Stage','list="kbStages"')}${input('substage','Sub-stage','list="kbSubstages"')}
    <datalist id="kbStages"></datalist><datalist id="kbSubstages"></datalist></div>`;
  const rateFields = ['grade','size','delivery_terms'];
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
  const values = panel => Object.fromEntries([...panel.querySelectorAll('input,select')].map(e=>[e.name,e.value]));
  function suggestion(text) {
    const name = text.match(/\b(cement|steel|sariya|saria|bricks?|gera|crush|rait|sand)\b/i)?.[0];
    const qty = text.match(/\b(\d[\d,]*(?:\.\d+)?)\s*(bags?|dumpers?|kg|ton(?:ne)?s?|bricks?|lengths?|trucks?)\b/i);
    const labour = /\b(labour|labor|mazdoor|mistri|fixer|shuttering|pouring)\b/i.test(text);
    const transport = /\b(freight|transport|delivery|unloading|carriage)\s+(charges|cost)\b/i.test(text);
    const service = labour || transport || /\b(spreading|charges)\b/i.test(text);
    if (/\b(advance|khata|part[\s-]+payment|installment|instalment|mixed bill)\b/i.test(text)) return {review:true};
    if (!name || service) return {service, labour, transport};
    return {item:({sand:'Rait',sariya:'Steel',saria:'Steel',brick:'Bricks'})[name.toLowerCase()] || name.toLowerCase().replace(/^./,ch=>ch.toUpperCase()),
      quantity:qty?.[1].replaceAll(',','') || '', unit:qty?.[2].toLowerCase() || ''};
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
        existing.innerHTML = `Construction: ${esc(prior.item)} · ${esc(prior.stage ? prior.stage+' / '+prior.substage : prior.kind)} ${K.stockButton(lid)}`;
        existing.querySelector('button').onclick = () => K.openConstructionStock(lid, prior.kind === 'order' ? {kind:'correct_order',order:prior.id} : {});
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
      const normalize = text => text.trim().toLowerCase().replace(/\s+/g,' ');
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
      const measurements = old?.work_unit_costs.map(r=>`${r.item} ${r.quantity} ${r.unit}${r.cost_per_unit===null?'':` at ${money(r.cost_per_unit)} per ${r.unit}`}`) || [];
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
    const multiLine = `<fieldset data-purchase-line>
       ${input('item','Bill item','list="kbStockItems"')}${input('unit','Unit')}${materialDetails}
      ${input('quantity','Ordered quantity','type="number" min=".001" step=".001"')}${input('received','Received so far','type="number" min="0" step=".001"')}
      ${input('gross_value','Item gross before discount and freight (Rs)','type="number" min="1"')}
      ${input('verified_kg','Verified shipment weight (kg), if known','type="number" min=".001" step=".001"')}
      <button type="button" class="btn" data-remove-purchase-line>Remove item</button></fieldset>`;
    const sheet = openSheet(`<form class="sheet" role="dialog" aria-label="Construction Stock and Stage Costs">
      <div class="sheet-head"><h2>Construction Stock &amp; Stage Costs</h2><button class="btn" type="button" data-close>Close</button></div>
      <div class="sheet-body">
      <h3>Available stock</h3><ul>${data.stock.map(r=>`<li>${esc(r.item)} (${esc(r.unit)} ${esc(r.specification)}): ${esc(r.available)} on site · ${esc(r.reserved)} reserved · ${esc(r.free)} free</li>`).join('') || '<li>No recorded deliveries yet.</li>'}</ul>
       <h3>Bookings</h3><ul>${[...data.orders].reverse().map(r=>`<li>${esc(r.date)} · ${esc(r.item)} · ${esc(r.delivery_status)} (${esc(r.received)} / ${esc(r.quantity)} ${esc(r.unit)}) · ${esc(r.payment)} ${esc(r.supplier)} ${esc(r.voucher)}
       ${Number(r.pending)>0?` <button type="button" class="btn" data-receive-booking="${esc(r.id)}">Receive ${esc(r.pending)} ${esc(r.unit)}</button>`:''}
        <button type="button" class="btn" data-correct-booking="${esc(r.id)}">Review correction</button>
        ${!r.expense_id && !r.bill_id?` <button type="button" class="btn" data-link-booking="${esc(r.id)}">Link full bill or paid purchase</button>`:''}</li>`).join('') || '<li>No bookings yet.</li>'}</ul>
       <h3>Purchase rate history</h3><ul>${[...data.rates].sort((a,b)=>(b.last_received||b.date).localeCompare(a.last_received||a.date)).map(r=>`<li>${esc(r.last_received||r.date)} · ${esc(r.item)} · ${money(r.display_base_rate)} base / ${money(r.display_unit_rate)} landed per ${r.unit==='brick'?'1,000 ':''}${esc(r.unit)} · ${esc(r.specification)} ${esc(r.supplier)} ${esc(r.voucher)}
       ${r.previous_rate?`<p class="hint">Last comparable: ${money(r.previous_rate.landed_rate)} on ${esc(r.previous_rate.date)} ${esc(r.previous_rate.supplier)} ${esc(r.previous_rate.voucher)} · Difference ${money(r.previous_rate.difference)}${r.previous_rate.percent===null?'':` (${esc(r.previous_rate.percent)}%)`}</p>`:''}</li>`).join('') || '<li>No received purchases yet.</li>'}</ul>
       <h3>Actual stage costs</h3>${data.report.map(r=>`<details><summary>${esc(r.stage)} → ${esc(r.substage)}: ${money(r.known_cost)}${r.completed_on?' · Completed '+esc(r.completed_on):''}${r.unpriced_lines?' · '+r.unpriced_lines+' cost(s) need review':''}</summary>
        <p>${r.completed_on?'Completed '+esc(r.completed_on):'In progress — costs per unit are provisional'}</p>
        <button type="button" class="btn" data-review-stage="${data.report.indexOf(r)}">${r.completed_on?'Reopen stage':'Complete stage'}</button>
        <p>${Object.entries(r.breakdown).map(([label,total])=>`${esc(label)} ${money(total)}`).join(' · ')}</p>
       <ul>${r.lines.map(x=>`<li>${esc(x.date)} · ${esc(x.item)} ${esc(x.quantity||'')} ${esc(x.unit||'')} · ${x.cost===null?'Cost needs review':money(x.cost)} ${esc(x.cost_method||'')}</li>`).join('')}</ul>
       ${r.work_unit_costs.map(x=>`<p>${esc(x.item)}: ${esc(x.quantity)} ${esc(x.unit)} measured · ${x.cost_per_unit===null?'Cost incomplete':money(x.cost_per_unit)+' per '+esc(x.unit)}</p>`).join('')}</details>`).join('') || '<p>No stage usage or expenses yet.</p>'}
       <button type="button" class="btn" data-stock-quote>Calculate quotation draft</button>
       ${data.quotes.map(r=>`<p>${esc(r.title)} · ${money(r.total)} <button type="button" class="btn" data-copy-quote="${esc(r.id)}">Copy draft to share</button></p>`).join('')}
       <h3>Stock counts</h3><ul>${[...counts].reverse().map(r=>`<li>${esc(r.date)} · ${esc(r.item)}: ${esc(r.quantity)} ${esc(r.unit)} counted · difference ${esc(r.difference)}
       ${adjustments.has(r.id)?' · Adjusted':Number(r.difference)?` <button type="button" class="btn" data-adjust-count="${esc(r.id)}">Review adjustment</button>`:''}</li>`).join('') || '<li>No physical counts yet.</li>'}</ul>
       ${data.movements.filter(r=>r.kind==='return').map(r=>`<p>${esc(r.date)} · Returned ${esc(r.quantity)} ${esc(r.unit)} ${esc(r.item)} · ${r.credit_difference==null?'Supplier credit or carrying cost needs review':`Carrying cost less credit: ${money(r.credit_difference)}`} <button type="button" class="btn" data-review-return="${esc(r.id)}">Review credit</button></p>`).join('')}
       <details><summary>Unassigned review (${esc(data.unlinked_expenses.length)})</summary><ul>${data.unlinked_expenses.map(r=>`<li>${esc(r.date)} · ${esc(r.voucher||'No voucher')} · ${esc(r.description)} · ${money(r.amount)} <button type="button" class="btn" data-review-expense="${esc(r.id)}">Review</button></li>`).join('')}</ul></details>
       <h3>Record an action</h3>
       ${select('kind','Action',[['issue','Actually used in a stage'],['order','Book stock / link purchase'],['receive','Receive a pending delivery'],['link_order_purchase','Link a booking to its purchase'],['reserve','Set stock aside for a stage'],['release','Release a reservation'],['correct_issue','Correct issued quantity'],['correct_order','Review a booking or delivery correction'],['opening','Verified opening stock'],['return','Return to supplier'],['return_credit','Review supplier credit'],['waste','Waste'],['transfer','Transfer to another Plot'],['mix','Combine mixed bulk pile at weighted average'],['count','Record physical count'],['adjust_count','Review a count adjustment'],['direct','Link direct material expense'],['labour','Link labour expense'],['transport','Link transport expense'],['service','Link other stage expense'],['stage','Add a stage'],['catalogue_item','Add a Plot item'],['measurement','Record verified stage measurement'],['stage_complete','Complete stage'],['stage_reopen','Reopen stage']])}
       ${select('destination','Destination Plot',[['','Choose a Plot'],...K.S.ledgers.filter(r=>r.type==='plot' && r.id!==lid).map(r=>[r.id,r.name])])}
       <div data-stock-order>${select('order_id','Booking',[['','Choose a booking'],...orderOptions])}${input('receive_quantity','Received quantity','type="number" min=".001" step=".001"')}</div>
        <div data-booking-correction>
        ${select('correction_order','Booking to correct',[['','Choose a booking'],...data.orders.map(r=>[r.id,`${r.date} · ${r.item} · ${r.quantity} ${r.unit} · ${r.voucher||r.supplier||''}`])])}
        ${select('receipt_id','Delivery to correct (optional)',[['','Keep deliveries as recorded']])}
        ${input('received_quantity','Corrected received quantity','type="number" min=".001" step=".001"')}
        <p class="hint">Enter the corrected ordered quantity and, if needed, the corrected quantity for one delivery. The original bill or payment stays unchanged.</p></div>
       ${select('unlinked_booking','Booking to link',[['','Choose a booking'],...data.orders.filter(r=>!r.expense_id && !r.bill_id).map(r=>[r.id,`${r.date} · ${r.item} · ${r.quantity} ${r.unit}`])])}
       ${select('bill_id','Full supplier bill',[['','No supplier bill selected'],...data.unlinked_bills.map(r=>[r.id,`${r.invoice_date} · ${r.party} ${r.reference} · ${money(r.amount)}`])])}
       <div data-count-adjust>${select('count_id','Physical count',[['','Choose a count'],...counts.filter(r=>Number(r.difference) && !adjustments.has(r.id)).map(r=>[r.id,`${r.date} · ${r.item} · difference ${r.difference} ${r.unit}`])])}
       <label><input type="checkbox" name="confirmed_count"> I confirm this adjustment to on-site stock.</label></div>
       <div data-stock-correction>${select('issue_id','Issue',[['','Choose an issue'],...data.movements.filter(r=>r.kind==='issue').map(r=>[r.id,`${r.date} · ${r.substage} · ${r.item} ${r.quantity} ${r.unit}`])])}${input('corrected_quantity','Corrected quantity (in the issued unit)','type="number" min=".001" step=".001"')}</div>
        ${select('saved_stock','Use a recorded stock item',[['','Enter item details'],...data.stock.map((r,i)=>[i,`${r.item} · ${r.unit} · ${r.specification}`])])}
        ${material}${stages}${input('date','Date',`type="date" value="${esc(date())}"`)}
        <label data-stage-confirm hidden><input type="checkbox" name="stage_confirmed"> I confirm the stage is complete and its saved measurements are verified.</label>
       ${select('category','New item type',[['Material','Material'],['Labour','Labour']])}
       ${select('return_id','Supplier return',[['','Choose a return'],...data.movements.filter(r=>r.kind==='return').map(r=>[r.id,`${r.date} · ${r.item} · ${r.quantity} ${r.unit}`])])}
       ${input('supplier_credit','Confirmed supplier credit (Rs), if known','type="number" min="0"')}
       ${select('expense_id','Original expense (if already entered)',[['','No linked expense'],...data.unlinked_expenses.map(r=>[r.id,`${r.date} · ${r.voucher||'No voucher'} · ${r.description} · ${money(r.amount)}`])])}${input('cost','Total booking or opening cost (Rs)','type="number" min="0"')}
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
      </div><div class="sheet-foot"><button class="btn" type="button" data-close>Cancel</button><button class="btn primary">Save stock action</button></div>
      </form>`);
    const form = sheet.querySelector('form') || sheet;
    lists(form,data);
    form.querySelector('[data-stock-quote]').onclick=()=>openQuote(lid,data);
    const field = name => form.querySelector(`[name="${name}"]`);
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
      form.querySelector('[data-stage-confirm]').hidden = kind !== 'stage_complete';
      field('unlinked_booking').parentElement.hidden = kind !== 'link_order_purchase';
      field('bill_id').parentElement.hidden = !linkedActions.includes(kind);
      field('destination').parentElement.hidden = kind !== 'transfer';
      field('saved_stock').parentElement.hidden = !(allocated || ['count','reserve','release','mix'].includes(kind));
      form.querySelector('[data-stock-material]').hidden = multi || !(['opening','count','direct','order','reserve','release','measurement','stage_complete','mix','correct_order','catalogue_item'].includes(kind) || allocated);
      field('quantity').parentElement.hidden = ['mix','catalogue_item'].includes(kind);
      for (const name of ['unit','specification']) field(name).parentElement.hidden = kind==='catalogue_item';
      form.querySelector('[data-material-details]').hidden = ['catalogue_item','measurement','stage_complete'].includes(kind);
      form.querySelector('[data-stock-stage]').hidden = !['issue','direct','labour','transport','service','stage','reserve','release','measurement','stage_complete','stage_reopen'].includes(kind);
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
      const found = suggestion(row.description);
      for (const k of ['item','quantity','unit']) field(k).value=found[k] || '';
      if (row.unit && row.qty > 0 && !found.review && !found.service) {
        field('quantity').value=row.qty;
        field('unit').value=row.unit;
      }
      if (found.review) {
        notes.textContent='Review the original full bill. An advance or instalment is not the material purchase cost.';
      } else if (found.service) {
        notes.textContent='Kis stage ka kaam tha? Choose the stage before linking.';
      } else if (field('quantity').value && field('unit').value) {
        notes.textContent='Quantity and unit filled from the saved entry. Confirm the purpose.';
      } else {
        notes.textContent='The saved entry does not verify both quantity and unit. Check the bill before linking.';
      }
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
    const btn = form.querySelector('button.primary');
    function focusAction(kind, control, id) {
      field('kind').value=kind;
      if (control) {
        field(control).value=id;
        field(control).onchange?.();
      }
      change();
      form.querySelector('[data-stock-preview]').textContent='';
      confirmed=null;
      btn.textContent='Save stock action';
      field('kind').scrollIntoView({block:'center'});
    }
    form.addEventListener('click', event => {
      const action = event.target.dataset;
      if (action.receiveBooking) focusAction('receive','order_id',action.receiveBooking);
      if (action.correctBooking) focusAction('correct_order','correction_order',action.correctBooking);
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
        const found = suggestion(row.description);
        focusAction(found.labour?'labour':found.transport?'transport':found.service?'service':'order','expense_id',row.id);
      }
      if (action.copyQuote) copyQuote(data.quotes.find(r=>r.id===action.copyQuote));
      if ('removePurchaseLine' in action && lineBox.children.length>2) event.target.closest('fieldset').remove();
    });
    if (initial.kind==='correct_order') focusAction('correct_order','correction_order',initial.order);
    form.addEventListener('input', () => {
      confirmed = null; previewBox.textContent = ''; btn.textContent = 'Save stock action';
      form.querySelector('[data-stock-error]').textContent = '';
    });
    form.onsubmit = async event => {
      event.preventDefault();
      const btn = form.querySelector('button.primary');
      if (btn.disabled) return;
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
      const correction = row.kind === 'correct_order';
      if (allocated) row.parts = Object.entries(row).filter(([k,v])=>k.startsWith('lot_') && Number(v)>0)
        .map(([k,v])=>({receipt_id:k.slice(4),quantity:v}));
      btn.disabled = true;
      try {
        if ((allocated || correction) && !confirmed) {
          const preview = await api(endpoint(lid).replace('?','/preview?'),{method:'POST',body:JSON.stringify(row)});
          confirmed = preview;
          if (correction) {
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
})();
