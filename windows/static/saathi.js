/* Books Assistant (Hisaab Saathi, 2026-12-07): talk to KharchaBook about a Plot in plain words.
   The owner writes; the computer works out a draft (saathi.py), shows it row by row with any question,
   and saves only when the owner presses Save. Nothing here does arithmetic: every figure comes from the server.
   Language (2026-12-08): the Assistant answers in the language the owner last wrote in, Roman Urdu or English
   (view.lang from the server); the labels below follow it. */
(() => {
  'use strict';
  const K = window.KB;
  const {api, esc, openSheet, toast} = K;
  const sessionFor = lid => {
    const key = 'kb.saathi.' + lid;
    let sid = null;
    try { sid = sessionStorage.getItem(key); } catch (e) {}
    if (!/^[a-f0-9]{32}$/.test(sid || '')) {
      sid = crypto.randomUUID().replaceAll('-', '');
      try { sessionStorage.setItem(key, sid); } catch (e) {}
    }
    return sid;
  };
  const post = (lid, act, body) => api(`saathi/${act}?ledger=${encodeURIComponent(lid)}`, {method: 'POST', body: JSON.stringify(body)});
  const icon = {ok: '✓', info: 'i', ask: '?', error: '!'};
  const TEXT = {   // [Roman Urdu, English]
    ok: ['Save hoga', 'Will be saved'], info: ['Sirf maloomat', 'For your information'], ask: ['Jawab chahiye', 'Needs an answer'],
    error: ['Masla', 'Problem'], answer: ['Jawab', 'Answer'], date: ['Tareekh', 'Date'], remove: ['Hatao', 'Remove'],
    removeLine: ['Ye line hatao', 'Remove this line'], checking: ['Dekh raha hoon...', 'Checking...'],
    stockNow: ['Abhi stock', 'Stock now'], nothing: ['Is Plot mein koi kami nazar nahi aayi.', 'Nothing is missing in this Plot.'],
    fix: ['Theek karo', 'Fix it'], tell: ['Batata hoon', 'Answer'], chat: ['Baat cheet', 'Conversation'],
    placeholder: ['Jaise: 350 bori cement aayi, 376 raft pe lagi. Lean pe mistri ko 25 hazar diye.',
      'For example: 350 bags of cement arrived, 376 used on raft. Paid the mason 25,000 for lean.'],
    write: ['Apni baat likhein', 'Write here'], send: ['Bhejo', 'Send'],
    hint: ['Assistant sirf draft banata hai. Save tab hoga jab aap “Theek hai, save karo” dabayenge. Pehle se darj cheez bhi theek ' +
      'karwa sakte hain: “10 kg steel asal mein binding wire thi”, “gera lean ki bajaye compaction pe thi”, “2 nov wali bricks entry ' +
      'stock se nikalo”, “Baber ka theka 5 lakh”, ya “meri entries check karo”. Sawal bhi poochein: “raft pe kitna kharcha hua?”, ' +
      '“cement kitna bacha?”, “is hafte ka hisaab”. Ghalat save ho jaye to “abhi wala save wapas karo”. ' +
      'Roman Urdu ya English mein likhein; jawab usi zaban mein aayega.',
      'The Assistant only makes a draft. Nothing is saved until you press “Looks right, save”. It can also fix what is already saved: ' +
      '“10 kg steel was actually binding wire”, “gera was on compaction, not lean”, “remove the 2 nov bricks entry from stock”, ' +
      '“Baber contract 5 lakh”, or “check my entries”. Ask too: “how much was spent on raft?”, “how much cement is left?”, ' +
      '“weekly check”. Saved something wrong? “undo the last save”. Write in Roman Urdu or English; the answer comes in the same language.'],
    save: ['Theek hai, save karo', 'Looks right, save'], clear: ['Sab hatao', 'Clear all'], missing: ['Kya missing hai', 'What is missing'],
    noLines: ['Abhi koi line nahi.', 'No lines yet.'], stockAfter: ['Save ke baad stock', 'Stock after saving'],
    hello: ['Assalam o alaikum. Bataiye site par kya hua: kya aaya, kya laga, kis ko kitne diye. Main draft bana kar dikhaunga. ' +
      '(You can also write in English.)',
      'Hello. Tell me what happened on site: what arrived, what was used, who was paid how much. I will make a draft for you to check.'],
    reading: ['Samajh raha hoon…', 'Reading…'],
    bill: ['Bill ki photo', 'Bill photo'], billReading: ['Bill parh raha hoon (is PC par)…', 'Reading the bill (on this PC)…'],
    billAttached: ['Bill ki photo entry ke saath lag gayi.', 'The bill photo is attached to the entry.'],
    undoIt: ['Haan, wapas karo', 'Yes, undo it'], undoLast: ['Ye save wapas karo', 'Undo this save'],
    undone: ['Wapas ho gaya. Nayi entries Recently Deleted mein hain.', 'Undone. New entries are in Recently Deleted.'],
  };

  K.openSaathi = async (lid, opener) => {
    const led = K.findLedger?.(lid);
    const sid = sessionFor(lid);
    let view = null, gaps = null, busy = false, cloud = null;
    const en = () => view?.lang === 'en';
    const L = key => TEXT[key][en() ? 1 : 0];
    const changes = n => en() ? `${n} ${n === 1 ? 'change' : 'changes'}` : `${n} tabdeeli`;

    function messageHtml(m) {
      const mine = m.role === 'owner';
      const warn = (m.warnings || []).map(w => `<p class="saathi-warn">${esc(w)}</p>`).join('');
      const via = !mine && m.via ? `<span class="saathi-via">${esc(m.via)}</span>` : '';
      // the last save can be undone: a link under "Saved: ...", and the confirm button under the undo question
      const undo = m.undo && view?.undo ? `<div class="saathi-opts"><button type="button" class="btn sm danger" data-undo>${L('undoIt')}</button></div>`
        : m.saved && m === lastSaved() ? `<div class="saathi-opts"><button type="button" class="btn sm plain" data-undo-ask>${L('undoLast')}</button></div>` : '';
      return `<div class="saathi-msg ${mine ? 'mine' : 'theirs'}${m.answer ? ' answer' : ''}"><p translate="no">${esc(m.text)}</p>${warn}${undo}${via}</div>`;
    }
    function lastSaved() {
      const msgs = view?.messages || [];
      const n = msgs.map(m => !!m.saved).lastIndexOf(true);
      // only while nothing came after it but plain talk; the server checks again before undoing
      return n >= 0 && !msgs.slice(n + 1).some(m => m.saved || m.undo === false) ? msgs[n] : null;
    }
    function questionHtml(row) {
      const q = row.question;
      if (!q) return '';
      const buttons = q.options.map((o, n) => `<button type="button" class="btn sm" data-answer="${row.i}" data-opt="${n}">${esc(o.label)}</button>`).join('');
      const input = q.kind === 'number' ? `<input class="input" type="number" min="0" step="any" inputmode="decimal" aria-label="${L('answer')}">`
        : q.kind === 'date' ? `<input class="input" type="date" aria-label="${L('date')}">`
        : q.kind === 'text' ? `<input class="input" type="text" maxlength="60" aria-label="${L('answer')}">` : '';
      const typed = input ? `<form class="saathi-typed" data-typed="${row.i}">${input}<button class="btn sm primary">OK</button></form>` : '';
      return `<div class="saathi-q"><p translate="no">${esc(q.text)}</p><div class="saathi-opts">${buttons}</div>${typed}</div>`;
    }
    function rowHtml(row) {
      const lines = (row.lines || []).map(l => `<li>${esc(l)}</li>`).join('');
      const notes = (row.notes || []).map(n => `<p class="saathi-note">${esc(n)}</p>`).join('');
      const err = row.error ? `<p class="saathi-note err">${esc(row.error)}</p>` : '';
      const words = row.words ? `<p class="saathi-words">“${esc(row.words)}”</p>` : '';
      const status = TEXT[row.status] ? L(row.status) : '';
      return `<li class="saathi-row ${row.status}" data-row="${row.i}">
        <div class="saathi-row-head"><span class="saathi-badge" title="${esc(status)}" aria-label="${esc(status)}">${icon[row.status] || ''}</span>
          <strong>${esc(row.title || '')}</strong>
          <button type="button" class="btn sm plain" data-remove="${row.i}" aria-label="${L('removeLine')}">${L('remove')}</button></div>
        ${words}${lines ? `<ul>${lines}</ul>` : ''}${notes}${err}${questionHtml(row)}</li>`;
    }
    function gapsHtml(g) {
      if (!g) return `<p class="muted">${L('checking')}</p>`;
      const stock = g.stock?.length ? `<p class="saathi-stock">${L('stockNow')}: <span translate="no">${g.stock.map(s => esc(s.text)).join(' · ')}</span></p>` : '';
      if (!g.gaps.length) return stock + `<p class="muted">${L('nothing')}</p>`;
      return stock + `<ul class="saathi-gaps">${g.gaps.map((x, n) => `<li class="${esc(x.kind)}"><span translate="no">${esc(x.text)}</span>
        ${x.fix ? `<button type="button" class="btn sm" data-fix="${n}">${L('fix')}</button>` : ''}
        ${x.ask ? `<button type="button" class="btn sm" data-tell="${n}">${L('tell')}</button>` : ''}</li>`).join('')}</ul>`;
    }

    const sheet = openSheet(`<div class="sheet saathi" role="dialog" aria-label="Books Assistant">
      <div class="sheet-head"><h2>Books Assistant <span class="muted">${esc(led?.name || '')}</span></h2>
        <div class="saathi-head-actions"><button type="button" class="btn sm" data-settings>AI settings</button><button class="btn" data-close>Close</button></div></div>
      <div class="saathi-body">
        <section class="saathi-chat" data-l-aria="chat">
          <div class="saathi-msgs" aria-live="polite"></div>
          <form class="saathi-say"><textarea class="input" rows="2" maxlength="2000" data-l-placeholder="placeholder" data-l-aria="write"></textarea>
            <button class="btn primary" data-l="send"></button></form>
          <div class="saathi-tools"><button type="button" class="btn sm" data-bill><span aria-hidden="true">📷</span> <span data-l="bill"></span></button>
            <input type="file" accept="image/jpeg,image/png,image/webp,image/bmp" data-bill-file hidden></div>
          <p class="hint" data-l="hint"></p>
        </section>
        <section class="saathi-side">
          <h3>Draft</h3>
          <ol class="saathi-rows"></ol>
          <p class="saathi-stock" data-stock></p>
          <div class="saathi-actions"><button type="button" class="btn primary" data-save disabled></button>
            <button type="button" class="btn" data-clear data-l="clear"></button></div>
          <details class="saathi-gapbox" open><summary data-l="missing"></summary><div data-gaps></div></details>
        </section>
        <section class="saathi-settings" hidden></section>
      </div></div>`, opener);
    const $ = s => sheet.querySelector(s);
    const text = $('.saathi-say textarea');

    function paint() {
      sheet.querySelectorAll('[data-l]').forEach(el => { el.textContent = L(el.dataset.l); });
      sheet.querySelectorAll('[data-l-aria]').forEach(el => el.setAttribute('aria-label', L(el.dataset.lAria)));
      sheet.querySelectorAll('[data-l-placeholder]').forEach(el => { el.placeholder = L(el.dataset.lPlaceholder); });
      const msgs = view?.messages || [];
      $('.saathi-msgs').innerHTML = msgs.length ? msgs.map(messageHtml).join('')
        : `<div class="saathi-msg theirs"><p>${L('hello')}</p></div>`;
      $('.saathi-msgs').scrollTop = 1e9;
      const rows = view?.rows || [];
      $('.saathi-rows').innerHTML = rows.length ? rows.map(rowHtml).join('') : `<li class="muted">${L('noLines')}</li>`;
      const asking = $('.saathi-row.ask, .saathi-row.error');
      if (asking && !busy) {
        const box = $('.saathi-rows');
        box.scrollTop = asking.offsetTop - box.offsetTop - 6;   // the first question is in view
      }
      $('[data-stock]').textContent = view?.stock?.length ? `${L('stockAfter')}: ` + view.stock.map(s => s.text).join(' · ') : '';
      $('[data-save]').disabled = busy || !view?.ready;
      $('[data-save]').textContent = view?.ready ? `${L('save')} (${changes(view.changes)})` : L('save');
      $('[data-gaps]').innerHTML = gapsHtml(gaps);
      sheet.querySelector('.saathi-say button').disabled = busy;
    }
    async function act(fn) {
      if (busy) return;
      const lang = view?.lang;
      busy = true; paint();
      try {
        view = await fn();
        if (view?.review) {   // "meri entries check karo": the list below is the answer
          await loadGaps();
          const box = $('.saathi-gapbox');
          box.open = true;
          box.scrollIntoView({block: 'nearest'});
        } else if (view?.lang && view.lang !== lang) {
          loadGaps();   // the list in the language the owner now writes in
        }
      }
      catch (err) { toast({text: err.message, err: true}); }
      finally { busy = false; paint(); }
    }
    async function loadGaps() {
      try { gaps = await api(`saathi/gaps?ledger=${encodeURIComponent(lid)}&session=${sid}`); } catch (err) { gaps = {gaps: [], stock: []}; }
      paint();
    }

    let billFile = null;
    $('[data-bill-file]').addEventListener('change', e => {
      const f = e.target.files?.[0];
      e.target.value = '';
      if (!f) return;
      view = {...(view || {}), messages: [...(view?.messages || []), {role: 'saathi', text: L('billReading')}]};
      paint();
      act(async () => {
        if (cloud?.on) {
          try {
            const res = await fetch(`/api/saathi/bill-photo?ledger=${encodeURIComponent(lid)}&session=${sid}`, {
              method: 'POST', body: f,
              headers: {'X-KB': '1', 'X-Filename': encodeURIComponent(f.name), 'Content-Type': 'application/octet-stream'}});
            const out = await res.json();
            if (!res.ok) throw new Error(out.error || 'Could not read photo.');
            billFile = f;
            return out;
          } catch (err) { toast({text: err.message, err: true}); }
        }
        let read;
        try {
          const res = await fetch('/api/receipts/read', {method: 'POST', body: f,
            headers: {'X-KB': '1', 'X-Filename': encodeURIComponent(f.name), 'Content-Type': 'application/octet-stream'}});
          read = await res.json();
          if (!res.ok) read = {ok: false, reason: 'error', message: read.error};
        } catch (err) { read = {ok: false, reason: 'error'}; }
        const out = await post(lid, 'bill', {session: sid, read: {ok: read.ok, reason: read.reason, rows: read.rows, suggestions: read.suggestions}});
        if (read.ok) billFile = f;   // attached after saving, only to entries the server made from this bill
        return out;
      });
    });
    $('.saathi-say').addEventListener('submit', e => {
      e.preventDefault();
      const said = text.value.trim();
      if (!said) return;
      text.value = '';
      view = {...(view || {}), messages: [...(view?.messages || []), {role: 'owner', text: said}, {role: 'saathi', text: L('reading')}]};
      act(() => post(lid, 'say', {session: sid, text: said}));
    });
    text.addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('.saathi-say').requestSubmit(); }
    });
    sheet.addEventListener('click', e => {
      const opt = e.target.closest('[data-answer]');
      if (opt) {
        const row = view.rows.find(r => r.i === Number(opt.dataset.answer));
        const o = row?.question?.options[Number(opt.dataset.opt)];
        if (o) act(() => post(lid, 'answer', {session: sid, row: row.i, field: row.question.field, value: o.value, label: o.label}));
        return;
      }
      const rm = e.target.closest('[data-remove]');
      if (rm) { act(() => post(lid, 'remove', {session: sid, row: Number(rm.dataset.remove)})); return; }
      if (e.target.closest('[data-save]')) {
        const token = view?.token;
        act(async () => {
          const out = await post(lid, 'save', {session: sid, token});
          toast({text: en() ? `Saved (${changes(out.saved)}).` : `Save ho gaya (${changes(out.saved)}).`});
          if (billFile && out.bill_entries?.length) {   // the photo goes with the first entry made from the bill
            const q = `ledger=${encodeURIComponent(lid)}&session=${sid}&entry=${encodeURIComponent(out.bill_entries[0])}`;
            try { await K.upload(`saathi/attach?${q}`, billFile); toast({text: L('billAttached')}); }
            catch (err) { toast({text: err.message, err: true}); }
            billFile = null;
          }
          K.loadLedgers?.(); loadGaps();
          return out;
        });
        return;
      }
      if (e.target.closest('[data-clear]')) { act(() => post(lid, 'clear', {session: sid})); return; }
      if (e.target.closest('[data-bill]')) { $('[data-bill-file]').click(); return; }
      if (e.target.closest('[data-undo-ask]')) {
        const said = en() ? 'undo the last save' : 'abhi wala save wapas karo';
        view = {...view, messages: [...view.messages, {role: 'owner', text: said}]};
        act(() => post(lid, 'say', {session: sid, text: said}));
        return;
      }
      if (e.target.closest('[data-undo]')) {
        act(async () => {
          const out = await post(lid, 'undo', {session: sid, confirm: view.undo});
          toast({text: L('undone')});
          K.loadLedgers?.(); loadGaps();
          return out;
        });
        return;
      }
      const fix = e.target.closest('[data-fix]');
      if (fix) { const g = gaps.gaps[Number(fix.dataset.fix)]; act(() => post(lid, 'add', {session: sid, rows: g.fix})); return; }
      const tell = e.target.closest('[data-tell]');
      if (tell) { const g = gaps.gaps[Number(tell.dataset.tell)]; text.value = g.ask.replace(/\?$/, '') + ': '; text.focus(); return; }
      if (e.target.closest('[data-settings]')) { openSettings(); return; }
    });
    sheet.addEventListener('submit', e => {
      const form = e.target.closest('[data-typed]');
      if (!form) return;
      e.preventDefault();
      const row = view.rows.find(r => r.i === Number(form.dataset.typed));
      const value = form.querySelector('input').value.trim();
      if (!row || !value) return;
      act(() => post(lid, 'answer', {session: sid, row: row.i, field: row.question.field, value, label: value}));
    });

    // ---- AI settings (cloud key, model, test)
    async function openSettings() {
      const box = $('.saathi-settings');
      box.hidden = !box.hidden;
      if (box.hidden) return;
      try { cloud = await api('saathi/cloud'); } catch (err) { toast({text: err.message, err: true}); return; }
      paintSettings();
    }
    function paintSettings(models) {
      const box = $('.saathi-settings');
      const providers = Object.entries(cloud.providers);
      const S = (ur, eng) => en() ? eng : ur;
      box.innerHTML = `<h3>${S('Assistant ka AI', 'The Assistant’s AI')}</h3>
        <p class="hint">${S(`Cloud AI aap ki baat behtar samajhta hai. Is ke liye internet aur aap ki apni API key chahiye; har message ka thora kharcha aap ke account se hota hai.
        <strong>Cloud par jata hai:</strong> aap ka likha hua message, stages aur stock items ke naam, aaj ki tareekh, aur draft ki lines. <strong>Nahi jata:</strong> register ki entries, kitaabon ki raqamein, receipts ya database. Jo aap khud message mein likhte hain (naam bhi), woh jata hai.`,
        `A cloud AI understands you better. It needs the internet and your own API key; each message costs a little on your account.
        <strong>Sent to the cloud:</strong> the message you write, the names of stages and stock items, today’s date and the draft lines. <strong>Not sent:</strong> register entries, amounts in your books, receipts or the database. Whatever you write in a message yourself (names too) is sent.`)}</p>
        <p>${cloud.on ? `${S('Chal raha hai', 'Running')}: <strong>${esc(cloud.providers[cloud.provider] || '')}</strong> · ${esc(cloud.model || '')}`
          : cloud.has_key ? S('Key saved hai, model test nahi hua.', 'The key is saved; no model has been tested.')
          : S('Abhi cloud AI band hai. App ke apne qaide (aur aap ka AI server, agar laga hai) istemal ho rahe hain.',
              'Cloud AI is off. The app’s own rules (and your AI server, if one is set up) are in use.')}</p>
        <form data-key class="form-grid"><label class="field c3">Provider<select class="input" name="provider">${providers.map(([v, n]) => `<option value="${esc(v)}" ${cloud.provider === v ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select></label>
          <label class="field c3">API key<input class="input" name="key" type="password" autocomplete="off" placeholder="${cloud.has_key ? S('Saved (nayi likhein to badal jayegi)', 'Saved (write a new one to replace it)') : S('Paste karein', 'Paste it here')}"></label>
          <button class="btn c3">${S('Key save karo', 'Save key')}</button></form>
        ${cloud.has_key ? `<div class="saathi-model"><button type="button" class="btn${cloud.on ? '' : ' primary'}" data-auto>${S('Latest model auto-connect karo', 'Auto-connect latest model')}</button>${cloud.on ? `<button type="button" class="btn" data-off>${S('Band karo', 'Turn off')}</button>` : ''}<button type="button" class="btn plain" data-forget>${S('Key mita do', 'Delete key')}</button></div>
          <details style="margin-top:8px"><summary class="faint" style="cursor:pointer;font-size:12.5px">${S('Model khud chunein (optional)', 'Choose model manually (optional)')}</summary>
          <div class="saathi-model" style="margin-top:6px"><button type="button" class="btn" data-models>Find models</button>
          ${models ? `<select class="input" data-model>${models.map(m => `<option ${m === (cloud.model || cloud.default_model[cloud.provider]) ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select>`
            : `<input class="input" data-model value="${esc(cloud.model || cloud.default_model[cloud.provider] || '')}" placeholder="model name">`}
          <button type="button" class="btn primary" data-use>${S('Test karke chalao', 'Test and use')}</button></div></details>` : ''}
        <div class="form-grid" style="margin-top:10px"><label class="field c6">${S('Mera Tareeqa / AI Rules (sirf is PC par)', 'My Rules for AI (this PC only)')}
          <textarea class="input" data-rules rows="3" maxlength="4000" placeholder="${S('Jaise: Non-accountant sada entries; ek date = ek voucher; bowser standing 3500, refill 2000.', 'Example: Simple Excel-style entries; one voucher per date; bowser standing 3500, refill 2000.')}">${esc(cloud.rules || '')}</textarea></label>
          <button type="button" class="btn sm c3" data-save-rules>${S('Rules save karo', 'Save rules')}</button></div>`;
      box.querySelector('[data-key]').addEventListener('submit', async e => {
        e.preventDefault();
        const f = new FormData(e.target);
        try {
          cloud = await api('saathi/cloud/key', {method: 'POST', body: JSON.stringify({provider: f.get('provider'), key: f.get('key'), lang: view?.lang})});
          toast({text: S('Key mehfooz kar li — latest model connect ho raha hai…', 'Key saved — connecting latest model…')});
          try {
            const r = await api('saathi/cloud/auto', {method: 'POST', body: JSON.stringify({lang: view?.lang})});
            cloud = r;
            toast({text: S(`Cloud AI chal gaya: ${r.model}`, `Cloud AI connected: ${r.model}`)});
            paintSettings(r.models);
          } catch (mErr) {
            toast({text: mErr.message, err: true});
            paintSettings();
          }
        }
        catch (err) { toast({text: err.message, err: true}); }
      });
      const call = async (path, body, done) => {
        try { const r = await api(path, {method: 'POST', body: JSON.stringify({...(body || {}), lang: view?.lang})}); done(r); }
        catch (err) { toast({text: err.message, err: true}); }
      };
      box.querySelector('[data-auto]')?.addEventListener('click', e => {
        e.target.disabled = true; e.target.textContent = S('Connect ho raha hai…', 'Connecting…');
        call('saathi/cloud/auto', {}, r => { cloud = r; toast({text: S(`Cloud AI chal gaya: ${r.model}`, `Cloud AI connected: ${r.model}`)}); paintSettings(r.models); })
          .finally(() => { e.target.disabled = false; });
      });
      box.querySelector('[data-models]')?.addEventListener('click', () => call('saathi/cloud/models', {}, r => paintSettings(r.models)));
      box.querySelector('[data-use]')?.addEventListener('click', e => {
        e.target.disabled = true; e.target.textContent = S('Test ho raha hai…', 'Testing…');
        call('saathi/cloud/use', {model: box.querySelector('[data-model]').value}, r => { cloud = r; toast({text: S('Cloud AI chal gaya.', 'Cloud AI is on.')}); paintSettings(); })
          .finally(() => { e.target.disabled = false; });
      });
      box.querySelector('[data-off]')?.addEventListener('click', () => call('saathi/cloud/off', {}, r => { cloud = r; paintSettings(); }));
      box.querySelector('[data-forget]')?.addEventListener('click', () => call('saathi/cloud/forget', {}, r => { cloud = r; paintSettings(); }));
      box.querySelector('[data-save-rules]')?.addEventListener('click', () => call('saathi/cloud/rules', {rules: box.querySelector('[data-rules]').value}, r => { cloud = r; toast({text: S('Rules save ho gaye.', 'Rules saved.')}); }));
    }

    paint();
    api('saathi/cloud').then(c => { cloud = c; }).catch(() => {});
    try { view = await api(`saathi?ledger=${encodeURIComponent(lid)}&session=${sid}`); } catch (err) { toast({text: err.message, err: true}); }
    paint();
    loadGaps();
    text.focus();
  };
})();
