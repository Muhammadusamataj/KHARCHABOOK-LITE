/* Hisaab Saathi (2026-12-07): talk to KharchaBook about a Plot in plain words.
   The owner writes; the computer works out a draft (saathi.py), shows it row by row with any question,
   and saves only when the owner presses Save. Nothing here does arithmetic: every figure comes from the server. */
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
  const statusLabel = {ok: 'Save hoga', info: 'Sirf maloomat', ask: 'Jawab chahiye', error: 'Masla'};

  function messageHtml(m) {
    const mine = m.role === 'owner';
    const warn = (m.warnings || []).map(w => `<p class="saathi-warn">${esc(w)}</p>`).join('');
    const via = !mine && m.via ? `<span class="saathi-via">${esc(m.via)}</span>` : '';
    return `<div class="saathi-msg ${mine ? 'mine' : 'theirs'}${m.answer ? ' answer' : ''}"><p>${esc(m.text)}</p>${warn}${via}</div>`;
  }

  function questionHtml(row) {
    const q = row.question;
    if (!q) return '';
    const buttons = q.options.map((o, n) => `<button type="button" class="btn sm" data-answer="${row.i}" data-opt="${n}">${esc(o.label)}</button>`).join('');
    const input = q.kind === 'number' ? '<input class="input" type="number" min="0" step="any" inputmode="decimal" aria-label="Jawab">'
      : q.kind === 'date' ? '<input class="input" type="date" aria-label="Tareekh">'
      : q.kind === 'text' ? '<input class="input" type="text" maxlength="60" aria-label="Jawab">' : '';
    const typed = input ? `<form class="saathi-typed" data-typed="${row.i}">${input}<button class="btn sm primary">OK</button></form>` : '';
    return `<div class="saathi-q"><p>${esc(q.text)}</p><div class="saathi-opts">${buttons}</div>${typed}</div>`;
  }

  function rowHtml(row) {
    const lines = (row.lines || []).map(l => `<li>${esc(l)}</li>`).join('');
    const notes = (row.notes || []).map(n => `<p class="saathi-note">${esc(n)}</p>`).join('');
    const err = row.error ? `<p class="saathi-note err">${esc(row.error)}</p>` : '';
    const words = row.words ? `<p class="saathi-words">“${esc(row.words)}”</p>` : '';
    return `<li class="saathi-row ${row.status}" data-row="${row.i}">
      <div class="saathi-row-head"><span class="saathi-badge" title="${esc(statusLabel[row.status] || '')}" aria-label="${esc(statusLabel[row.status] || '')}">${icon[row.status] || ''}</span>
        <strong>${esc(row.title || '')}</strong>
        <button type="button" class="btn sm plain" data-remove="${row.i}" aria-label="Ye line hatao">Hatao</button></div>
      ${words}${lines ? `<ul>${lines}</ul>` : ''}${notes}${err}${questionHtml(row)}</li>`;
  }

  function gapsHtml(g) {
    if (!g) return '<p class="muted">Dekh raha hoon...</p>';
    const stock = g.stock?.length ? `<p class="saathi-stock">Abhi stock: ${g.stock.map(s => esc(s.text)).join(' · ')}</p>` : '';
    if (!g.gaps.length) return stock + '<p class="muted">Is Plot mein koi kami nazar nahi aayi.</p>';
    return stock + `<ul class="saathi-gaps">${g.gaps.map((x, n) => `<li class="${esc(x.kind)}"><span>${esc(x.text)}</span>
      ${x.fix ? `<button type="button" class="btn sm" data-fix="${n}">Theek karo</button>` : ''}
      ${x.ask ? `<button type="button" class="btn sm" data-tell="${n}">Batata hoon</button>` : ''}</li>`).join('')}</ul>`;
  }

  K.openSaathi = async (lid, opener) => {
    const led = K.findLedger?.(lid);
    const sid = sessionFor(lid);
    let view = null, gaps = null, busy = false, cloud = null;
    const sheet = openSheet(`<div class="sheet saathi" role="dialog" aria-label="Hisaab Saathi">
      <div class="sheet-head"><h2>Hisaab Saathi <span class="muted">${esc(led?.name || '')}</span></h2>
        <div class="saathi-head-actions"><button type="button" class="btn sm" data-settings>AI settings</button><button class="btn" data-close>Close</button></div></div>
      <div class="saathi-body">
        <section class="saathi-chat" aria-label="Baat cheet">
          <div class="saathi-msgs" aria-live="polite"></div>
          <form class="saathi-say"><textarea class="input" rows="2" maxlength="2000" placeholder="Jaise: 350 bori cement aayi, 376 raft pe lagi. Lean pe mistri ko 25 hazar diye." aria-label="Apni baat likhein"></textarea>
            <button class="btn primary">Bhejo</button></form>
          <p class="hint">Saathi sirf draft banata hai. Save tab hoga jab aap “Theek hai, save karo” dabayenge.
            Pehle se darj cheez bhi theek karwa sakte hain: “10 kg steel asal mein binding wire thi”, “gera lean ki bajaye compaction pe thi”,
            “2 nov wali bricks entry stock se nikalo”, “Baber ka theka 5 lakh”, ya “meri entries check karo”.</p>
        </section>
        <section class="saathi-side">
          <h3>Draft</h3>
          <ol class="saathi-rows"></ol>
          <p class="saathi-stock" data-stock></p>
          <div class="saathi-actions"><button type="button" class="btn primary" data-save disabled>Theek hai, save karo</button>
            <button type="button" class="btn" data-clear>Sab hatao</button></div>
          <details class="saathi-gapbox" open><summary>Kya missing hai</summary><div data-gaps></div></details>
        </section>
        <section class="saathi-settings" hidden></section>
      </div></div>`, opener);
    const $ = s => sheet.querySelector(s);
    const text = $('.saathi-say textarea');

    function paint() {
      const msgs = view?.messages || [];
      $('.saathi-msgs').innerHTML = msgs.length ? msgs.map(messageHtml).join('')
        : `<div class="saathi-msg theirs"><p>Assalam o alaikum. Bataiye site par kya hua: kya aaya, kya laga, kis ko kitne diye. Main draft bana kar dikhaunga.</p></div>`;
      $('.saathi-msgs').scrollTop = 1e9;
      const rows = view?.rows || [];
      $('.saathi-rows').innerHTML = rows.length ? rows.map(rowHtml).join('') : '<li class="muted">Abhi koi line nahi.</li>';
      const asking = $('.saathi-row.ask, .saathi-row.error');
      if (asking && !busy) {
        const box = $('.saathi-rows');
        box.scrollTop = asking.offsetTop - box.offsetTop - 6;   // the first question is in view
      }
      $('[data-stock]').textContent = view?.stock?.length ? 'Save ke baad stock: ' + view.stock.map(s => s.text).join(' · ') : '';
      $('[data-save]').disabled = busy || !view?.ready;
      $('[data-save]').textContent = view?.ready ? `Theek hai, save karo (${view.changes} tabdeeli)` : 'Theek hai, save karo';
      $('[data-gaps]').innerHTML = gapsHtml(gaps);
      sheet.querySelector('.saathi-say button').disabled = busy;
    }
    async function act(fn) {
      if (busy) return;
      busy = true; paint();
      try {
        view = await fn();
        if (view?.review) {   // "meri entries check karo": the list below is the answer
          await loadGaps();
          const box = $('.saathi-gapbox');
          box.open = true;
          box.scrollIntoView({block: 'nearest'});
        }
      }
      catch (err) { toast({text: err.message, err: true}); }
      finally { busy = false; paint(); }
    }
    async function loadGaps() {
      try { gaps = await api(`saathi/gaps?ledger=${encodeURIComponent(lid)}`); } catch (err) { gaps = {gaps: [], stock: []}; }
      paint();
    }

    $('.saathi-say').addEventListener('submit', e => {
      e.preventDefault();
      const said = text.value.trim();
      if (!said) return;
      text.value = '';
      view = {...(view || {}), messages: [...(view?.messages || []), {role: 'owner', text: said}, {role: 'saathi', text: 'Samajh raha hoon…'}]};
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
          toast({text: `Save ho gaya (${out.saved} tabdeeli).`});
          K.loadLedgers?.(); loadGaps();
          return out;
        });
        return;
      }
      if (e.target.closest('[data-clear]')) { act(() => post(lid, 'clear', {session: sid})); return; }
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
      box.innerHTML = `<h3>Saathi ka AI</h3>
        <p class="hint">Cloud AI aap ki baat behtar samajhta hai. Is ke liye internet aur aap ki apni API key chahiye; har message ka thora kharcha aap ke account se hota hai.
        <strong>Cloud par jata hai:</strong> aap ka likha hua message, stages aur stock items ke naam, aaj ki tareekh, aur draft ki lines. <strong>Nahi jata:</strong> register ki entries, kitaabon ki raqamein, receipts ya database. Jo aap khud message mein likhte hain (naam bhi), woh jata hai.</p>
        <p>${cloud.on ? `Chal raha hai: <strong>${esc(cloud.providers[cloud.provider] || '')}</strong> · ${esc(cloud.model || '')}` : cloud.has_key ? 'Key saved hai, model test nahi hua.' : 'Abhi cloud AI band hai. App ke apne qaide (aur aap ka AI server, agar laga hai) istemal ho rahe hain.'}</p>
        <form data-key class="form-grid"><label class="field c3">Provider<select class="input" name="provider">${providers.map(([v, n]) => `<option value="${esc(v)}" ${cloud.provider === v ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select></label>
          <label class="field c3">API key<input class="input" name="key" type="password" autocomplete="off" placeholder="${cloud.has_key ? 'Saved (nayi likhein to badal jayegi)' : 'Paste karein'}"></label>
          <button class="btn c3">Key save karo</button></form>
        ${cloud.has_key ? `<div class="saathi-model"><button type="button" class="btn" data-models>Find models</button>
          ${models ? `<select class="input" data-model>${models.map(m => `<option ${m === (cloud.model || cloud.default_model[cloud.provider]) ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select>
          <button type="button" class="btn primary" data-use>Test karke chalao</button>` : ''}</div>
          <div class="saathi-model">${cloud.on ? '<button type="button" class="btn" data-off>Band karo</button>' : ''}<button type="button" class="btn plain" data-forget>Key mita do</button></div>` : ''}`;
      box.querySelector('[data-key]').addEventListener('submit', async e => {
        e.preventDefault();
        const f = new FormData(e.target);
        try { cloud = await api('saathi/cloud/key', {method: 'POST', body: JSON.stringify({provider: f.get('provider'), key: f.get('key')})}); toast({text: 'Key mehfooz kar li (sirf is PC par).'}); paintSettings(); }
        catch (err) { toast({text: err.message, err: true}); }
      });
      const call = async (path, body, done) => {
        try { const r = await api(path, {method: 'POST', body: JSON.stringify(body || {})}); done(r); }
        catch (err) { toast({text: err.message, err: true}); }
      };
      box.querySelector('[data-models]')?.addEventListener('click', () => call('saathi/cloud/models', {}, r => paintSettings(r.models)));
      box.querySelector('[data-use]')?.addEventListener('click', e => {
        e.target.disabled = true; e.target.textContent = 'Test ho raha hai…';
        call('saathi/cloud/use', {model: box.querySelector('[data-model]').value}, r => { cloud = r; toast({text: 'Cloud AI chal gaya.'}); paintSettings(); })
          .finally(() => { e.target.disabled = false; });
      });
      box.querySelector('[data-off]')?.addEventListener('click', () => call('saathi/cloud/off', {}, r => { cloud = r; paintSettings(); }));
      box.querySelector('[data-forget]')?.addEventListener('click', () => call('saathi/cloud/forget', {}, r => { cloud = r; paintSettings(); }));
    }

    paint();
    try { view = await api(`saathi?ledger=${encodeURIComponent(lid)}&session=${sid}`); } catch (err) { toast({text: err.message, err: true}); }
    paint();
    loadGaps();
    text.focus();
  };
})();
