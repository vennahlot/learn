// Lesson and quiz player. Load after catalog.js, site.js and plane.js.
//
// A lesson file sets <body data-module="<module slug>" data-item="<item id>"> and calls
//   Lesson.run({ pages: [...], recap: ['...'], quiz: false })
// A page is {title, body: [block, ...]}. Blocks:
//   'html'                                   text
//   {plane: {task, state, draw, handles, sliders, readout, goal, success}}
//                                            interactive plane; with goal, Continue waits for it
//   {choice: {q, options: [{html | plane, correct, why}], why}}
//   {numbers: {q, fields: ['x', 'y'], before, sep, after, answer: [..], tol, mistakes: [{when(vals), say}], hint, why}}
//   {tap: {q, x, y, draw, answer: [x, y], tapSnap, mistakes, why}}
//   {custom(el, done)}                       anything else; call done() to unlock Continue
// Questions: wrong answers explain themselves and can be retried; after two misses "Show answer"
// appears. The first try counts toward the score (shown at the end of a quiz).
'use strict';
const Lesson = (() => {
  const h = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const f = x => { const s = String(Math.round(x * 100) / 100); return s === '-0' ? '0' : s.replace('-', '−'); };
  const vec = v => `(${v.map(f).join(', ')})`;
  const plus = (c, what) => (c < 0 ? ' − ' : ' + ') + f(Math.abs(c)) + '·' + what;   // " + 2·v" or " − 2·v"
  const par = x => x < 0 ? `(${f(x)})` : f(x);                                      // "(−1)" inside products
  // A matrix (list of rows) as HTML. For 2 columns, the columns get the î / ĵ colors.
  const mat = A => `<span class="mat" style="grid-template-columns:repeat(${A[0].length},auto)">` +
    A.map(r => r.map((x, c) => `<span class="${A[0].length === 2 ? (c ? 'cj' : 'ci') : ''}">${typeof x === 'number' ? f(x) : x}</span>`).join('')).join('') + '</span>';
  const eq = (a, b, tol = 1e-9) => a.length === b.length && a.every((x, i) => Math.abs(x - b[i]) <= tol);
  const num = s => {
    s = String(s).trim().replace(/[−–]/g, '-').replace(/\s+/g, '');
    const m = s.match(/^(-?\d*\.?\d+)\/(-?\d*\.?\d+)$/);
    return m ? m[1] / m[2] : s === '' ? NaN : Number(s);
  };

  function run(cfg) {
    const slug = document.body.dataset.module, id = document.body.dataset.item;
    const key = `${slug}/${id}`, item = Site.item(slug, id), label = Site.itemLabel(slug, item);
    const quiz = !!cfg.quiz, pages = cfg.pages, total = pages.length + 1;   // + the end page
    const saved = Site.progress.get(key) || {};
    let reached = saved.done ? total - 1 : saved.reached || 0;
    let page = saved.done ? 0 : Math.min(saved.page || 0, total - 1);
    const firstTry = saved.firstTry || {};      // page index -> true/false, for questions answered

    document.body.classList.add('lz');
    document.title = `${item.title} · Learn`;
    const top = h('header', 'lz-top', `<div class="in"><a class="lz-x" href="./" title="Back to the module">✕</a>
      <span class="lz-title">${label} · ${Site.esc(item.title)}</span><span class="lz-n"></span></div><div class="lz-bar"><i></i></div>`);
    const main = h('main', 'lz-page');
    const foot = h('footer', 'lz-foot', `<div class="in"><button class="btn" data-go="-1">Back</button><button class="btn primary" data-go="1">Continue</button></div>`);
    document.body.append(top, main, foot);
    const [back, next] = foot.querySelectorAll('button');
    back.onclick = () => go(page - 1);
    next.onclick = () => go(page + 1);
    document.addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.target.closest('input,button,a') && !next.disabled && !next.hidden) go(page + 1);
    });

    const save = extra => Site.progress.set(key, { page, pages: total, reached, firstTry, ...extra });

    function go(i) {
      page = Math.max(0, Math.min(total - 1, i));
      reached = Math.max(reached, page);
      top.querySelector('.lz-n').textContent = `${page + 1} / ${total}`;
      top.querySelector('.lz-bar i').style.width = `${100 * (page + 1) / total}%`;
      back.disabled = page === 0;
      main.textContent = '';
      window.scrollTo(0, 0);
      if (page === total - 1) return endPage();
      next.hidden = false;
      const p = pages[page];
      if (p.title) main.append(h('h2', null, p.title));
      let open = 0;
      const unlock = () => { next.disabled = open > 0 && page >= reached; };
      const ctx = {
        gate() { open++; let once = false; return () => { if (once) return; once = true; open--; unlock(); }; },
        record(ok) { if (!(page in firstTry)) firstTry[page] = ok; save(); },
      };
      for (const b of p.body) main.append(block(b, ctx));
      unlock();
      save();
    }

    function endPage() {
      next.hidden = true;
      const asked = Object.keys(firstTry).length, right = Object.values(firstTry).filter(Boolean).length;
      const items = Site.items(slug), i = items.indexOf(item);
      const after = items.slice(i + 1).find(Site.itemReady);
      const nextLink = after ? `<a class="btn primary" href="${after.type === 'lab' ? './' : after.id + '.html'}">Next: ${Site.esc(after.title)}</a>` : '';
      if (quiz) {
        const rows = pages.map((p, j) => `<li>${firstTry[j] ? '✓' : '·'} ${Site.esc(p.title || 'Question ' + (j + 1))}</li>`).join('');
        main.innerHTML = `<h2>Quiz complete</h2><p class="lz-score">${right} of ${pages.length} right on the first try</p>
          <ul class="lz-recap">${rows}</ul><p class="mute small">Questions marked · are worth revisiting: go back and read the explanations.</p>`;
        save({ done: true, score: right, of: pages.length });
      } else {
        main.innerHTML = `<h2>Lesson complete</h2>` + (cfg.recap ? `<p>What you learned:</p><ul class="lz-recap">${cfg.recap.map(r => `<li>${r}</li>`).join('')}</ul>` : '') +
          (asked ? `<p class="mute small">Questions: ${right} of ${asked} right on the first try.</p>` : '');
        save({ done: true });
      }
      main.append(h('div', 'lz-act', `${nextLink}<a class="btn" href="./">Back to the module</a>`));
    }

    go(page);
  }

  // ---------- blocks ----------
  function block(b, ctx) {
    if (typeof b === 'string') return h('div', 'lz-text', b);
    if (b.plane) return planeBlock(b.plane, ctx);
    if (b.choice) return choiceBlock(b.choice, ctx);
    if (b.numbers) return numbersBlock(b.numbers, ctx);
    if (b.tap) return tapBlock(b.tap, ctx);
    if (b.custom) { const el = h('div', 'lz-block'); b.custom(el, ctx.gate()); return el; }
    throw new Error('unknown block ' + JSON.stringify(Object.keys(b)));
  }

  function planeBlock(b, ctx) {
    const el = h('div', 'lz-block');
    if (b.task) el.append(h('p', 'lz-task', b.task));
    const host = h('div', 'lz-plane');
    el.append(host);
    const state = structuredClone(b.state || {});
    const sliders = (b.sliders || []).map(s => {
      const row = h('label', 'lz-slider', `<span>${s.label || s.key}</span><input type="range" min="${s.min}" max="${s.max}" step="${s.step || 1}" value="${state[s.key]}"><output></output>`);
      const input = row.querySelector('input'), out = row.querySelector('output');
      out.textContent = f(state[s.key]);
      input.oninput = () => { state[s.key] = +input.value; out.textContent = f(state[s.key]); plane.redraw(); update(); };
      el.append(row);
      return input;
    });
    const read = b.readout ? h('div', 'lz-read') : null;
    if (read) el.append(read);
    const msg = h('div', 'lz-fb ok');
    msg.hidden = true;
    el.append(msg);
    const done = b.goal ? ctx.gate() : null;
    let hit = false;
    const update = () => {
      if (read) read.innerHTML = b.readout(state);
      if (b.goal && !hit && b.goal(state)) {
        hit = true;
        msg.innerHTML = b.success || 'Done.';
        msg.hidden = false;
        done();
        if (b.lockOnGoal) { plane.lock(); sliders.forEach(s => s.disabled = true); }
      }
    };
    const plane = Plane(host, { ...b, state, onChange: update });
    update();
    return el;
  }

  // Shared flow for questions: check, explain, retry, reveal after two misses.
  function question(el, ctx, { check, reveal, reset, lock }) {
    const done = ctx.gate();
    const act = h('div', 'lz-act', `<button class="btn primary" disabled>Check</button><button class="lz-link" hidden>Show answer</button>`);
    const fb = h('div', 'lz-fb');
    fb.hidden = true;
    el.append(act, fb);
    const [btn, show] = act.querySelectorAll('button');
    let misses = 0, retry = false, over = false;
    const finish = (ok, html) => {
      over = true; lock(); ctx.record(ok); done();
      fb.className = 'lz-fb ok'; fb.innerHTML = html; fb.hidden = false;
      btn.hidden = true; show.hidden = true;
    };
    btn.onclick = () => {
      if (retry) { retry = false; reset(); btn.textContent = 'Check'; btn.disabled = true; fb.hidden = true; return; }
      const r = check();
      if (r.ok) return finish(misses === 0, `<b>${misses ? 'Right.' : 'Correct.'}</b> ${r.why || ''}`);
      misses++;
      fb.className = 'lz-fb bad'; fb.innerHTML = `<b>Not quite.</b> ${r.why || ''}`; fb.hidden = false;
      retry = true; btn.textContent = 'Try again';
      if (misses >= 2) show.hidden = false;
    };
    show.onclick = () => { if (!over) finish(false, reveal()); };
    return { ready: on => { if (!retry && !over) btn.disabled = !on; }, submit: () => !btn.disabled && !btn.hidden && btn.click() };
  }

  function qBox(tag, q) {
    const el = h('div', 'lz-q');
    el.append(h('div', 'tag', tag), h('div', 'lz-qtext', q));
    return el;
  }

  function choiceBlock(b, ctx) {
    const el = qBox(b.tag || 'Question', b.q);
    const thumbs = b.options.some(o => o.plane);
    const box = h('div', 'lz-opts' + (thumbs ? ' thumbs' : ''));
    el.append(box);
    let sel = null;
    const buttons = b.options.map((o, i) => {
      const btn = h('button', 'lz-opt', o.html || '');
      if (o.plane) {
        const host = h('div');
        btn.prepend(host);
        Plane(host, { x: o.x || [-4, 4], y: o.y || [-4, 4], unit: 20, draw: o.plane });
      }
      btn.onclick = () => { if (q.locked) return; buttons.forEach(x => x.classList.remove('sel')); btn.classList.add('sel'); sel = i; q.ready(true); };
      box.append(btn);
      return btn;
    });
    const right = b.options.findIndex(o => o.correct);
    const q = question(el, ctx, {
      check() {
        const o = b.options[sel];
        buttons[sel].classList.add(o.correct ? 'right' : 'wrong');
        return { ok: !!o.correct, why: o.why || (o.correct ? b.why : '') };
      },
      reveal() { buttons[right].classList.add('right'); return `<b>The answer:</b> ${b.options[right].why || b.why || ''}`; },
      reset() { buttons.forEach(x => x.classList.remove('sel', 'wrong')); sel = null; },
      lock() { q.locked = true; buttons.forEach(x => x.disabled = true); },
    });
    return el;
  }

  function numbersBlock(b, ctx) {
    const el = qBox(b.tag || 'Question', b.q);
    const row = h('div', 'lz-nums', (b.before || '') +
      b.fields.map(n => `<label>${n ? n + ' ' : ''}<input inputmode="decimal" autocomplete="off" aria-label="${n || 'answer'}"></label>`).join(b.sep ?? '') + (b.after || ''));
    el.append(row);
    const inputs = [...row.querySelectorAll('input')];
    const vals = () => inputs.map(i => num(i.value));
    inputs.forEach(i => {
      i.oninput = () => q.ready(vals().every(Number.isFinite));
      i.onkeydown = e => { if (e.key === 'Enter') q.submit(); };
    });
    const q = question(el, ctx, {
      check() {
        const v = vals();
        if (eq(v, b.answer, b.tol ?? 1e-6)) return { ok: true, why: b.why };
        const m = (b.mistakes || []).find(m => m.when(v));
        return { ok: false, why: m ? m.say : (b.hint || '') };
      },
      reveal() { inputs.forEach((i, k) => i.value = f(b.answer[k]).replace('−', '-')); return `<b>The answer:</b> ${b.why || ''}`; },
      reset() { inputs.forEach(i => { i.value = ''; i.classList.remove('wrong'); }); inputs[0].focus(); },
      lock() { inputs.forEach(i => i.disabled = true); },
    });
    return el;
  }

  function tapBlock(b, ctx) {
    const el = qBox(b.tag || 'Question', b.q);
    const host = h('div', 'lz-plane');
    el.append(host);
    const state = { guess: null, shown: false };
    const plane = Plane(host, {
      x: b.x, y: b.y, state, tapSnap: b.tapSnap || 1,
      draw(g, s) {
        b.draw(g, s);
        if (s.shown) g.dot(b.answer, { color: g.C.green, r: 6 });
        if (s.guess) g.dot(s.guess, { color: s.shown && eq(s.guess, b.answer) ? g.C.green : g.C.ink, ring: true });
      },
      tap(p) { if (q.locked) return; state.guess = p; plane.redraw(); q.ready(true); },
    });
    el.append(h('p', 'mute small', 'Tap the plane to place your answer. Tap again to move it.'));
    const q = question(el, ctx, {
      check() {
        if (eq(state.guess, b.answer, 1e-6)) { state.shown = true; plane.redraw(); return { ok: true, why: b.why }; }
        const m = (b.mistakes || []).find(m => m.when(state.guess));
        return { ok: false, why: m ? m.say : `You placed ${vec(state.guess)}. ${b.hint || ''}` };
      },
      reveal() { state.shown = true; plane.redraw(); return `<b>The answer:</b> ${b.why || ''}`; },
      reset() { state.guess = null; plane.redraw(); },
      lock() { q.locked = true; plane.lock(); },
    });
    return el;
  }

  return { run, f, vec, eq, mat, plus, par };
})();
