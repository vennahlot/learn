// Shared helpers for pages that use catalog.js. Load catalog.js first, then this file.
'use strict';
const Site = (() => {
  const C = window.CATALOG;
  const ROOT = document.currentScript.src.replace(/assets\/site\.js(\?.*)?$/, '');
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  const mod = slug => C.modules[slug];
  const url = slug => ROOT + (mod(slug).path || `modules/${slug}/`);
  const ready = slug => mod(slug).status === 'ready';

  // A module's items: lessons, a lab, a final quiz. Items are ready unless status: 'planned'.
  const items = slug => mod(slug).items || [];
  const item = (slug, id) => items(slug).find(it => it.id === id);
  const itemUrl = (slug, it) => `${ROOT}modules/${slug}/${it.id}.html`;
  const itemReady = it => it.status !== 'planned';
  function itemLabel(slug, it) {
    if (it.type !== 'lesson') return it.type === 'lab' ? 'Lab' : 'Quiz';
    return 'Lesson ' + (items(slug).filter(x => x.type === 'lesson').indexOf(it) + 1);
  }

  // Progress, kept in this browser: {"<module>/<item>": {page, pages, done, score, of}}
  const progress = {
    all() { try { return JSON.parse(localStorage.getItem('learn-progress')) || {}; } catch { return {}; } },
    get(key) { return this.all()[key] || null; },
    set(key, v) {   // storage can be unavailable (private mode, file:// in some browsers): then just don't save
      try { const a = this.all(); a[key] = { ...a[key], ...v }; localStorage.setItem('learn-progress', JSON.stringify(a)); } catch {}
    },
  };

  // Every place a module appears: [{specId, spec, courseId, course, courseNo, moduleNo}]
  function placements(slug) {
    const out = [];
    for (const [specId, spec] of Object.entries(C.specializations)) {
      let courseNo = 0;
      for (const track of spec.tracks) for (const courseId of track.courses) {
        courseNo++;
        const i = C.courses[courseId].modules.indexOf(slug);
        if (i >= 0) out.push({ specId, spec, courseId, course: C.courses[courseId], courseNo, moduleNo: i + 1 });
      }
    }
    return out;
  }
  const inAnyCourse = slug => Object.values(C.courses).some(c => c.modules.includes(slug));

  function specCounts(specId) {
    const slugs = C.specializations[specId].tracks.flatMap(t => t.courses.flatMap(c => C.courses[c].modules));
    return { ready: slugs.filter(ready).length, total: slugs.length };
  }

  const colab = (slug, f) => `https://colab.research.google.com/github/${C.repo}/blob/main/modules/${slug}/${f}`;
  const notebookLinks = slug =>
    `Homework: <a href="${colab(slug, 'homework.ipynb')}" target="_blank" rel="noopener">Open in Colab</a> · <a href="${ROOT}modules/${slug}/homework.ipynb" download>Download</a>` +
    `<span class="sep"></span>Solution: <a href="${colab(slug, 'solution.ipynb')}" target="_blank" rel="noopener">Open in Colab</a> · <a href="${ROOT}modules/${slug}/solution.ipynb" download>Download</a>`;

  // The module hub: title, summary, and the list of lessons, lab and quiz with progress.
  function renderHub(el, slug) {
    const m = mod(slug);
    document.title = `${m.title} · Learn`;
    const rows = items(slug).map(it => {
      const head = `<span class="n">${itemLabel(slug, it)}</span><span class="t">${esc(it.title)}</span>` +
        (it.summary ? `<div class="d">${esc(it.summary)}</div>` : '');
      if (!itemReady(it)) return `<li class="planned"><div class="row"><span class="meta">Planned</span>${head}</div></li>`;
      if (it.type === 'lab') return `<li><div class="row">${head}<div class="d links">${notebookLinks(slug)}</div></div></li>`;
      const p = progress.get(`${slug}/${it.id}`);
      const meta = !p ? 'Start →' : p.done ? (p.of ? `✓ ${p.score} of ${p.of}` : '✓ Done') : `Page ${p.page + 1} of ${p.pages}`;
      return `<li><a href="${itemUrl(slug, it)}"><span class="meta">${meta}</span>${head}</a></li>`;
    }).join('');
    el.innerHTML = `<h1>${esc(m.title)}</h1><p class="lede">${esc(m.summary)}</p><h2>In this module</h2><ul class="list hub">${rows}</ul>` +
      `<p class="mute small">Progress is saved in this browser.</p>`;
  }

  // Module pages: breadcrumb into #crumbs, hub into [data-hub], notebook links into [data-homework].
  function initModule() {
    const slug = document.body.dataset.module;
    if (!slug) return;
    const crumbs = document.getElementById('crumbs');
    const p = placements(slug)[0];
    if (crumbs && p) {
      crumbs.innerHTML = `<span class="sep">/</span><a href="${ROOT}specialization/?id=${p.specId}">${esc(p.spec.title)}</a>` +
        `<span class="sep">/</span>Course ${p.courseNo} · Module ${p.moduleNo}`;
    }
    const hub = document.querySelector('[data-hub]');
    if (hub) renderHub(hub, slug);
    const hw = document.querySelector('[data-homework]');
    if (hw) hw.innerHTML = `<p class="links">${notebookLinks(slug)}</p>`;
  }

  // Step-through control: Back / Next buttons, a position label, and ← → keys.
  // stepper({prev, next, pos, count: () => n, show: i => void}) returns {go(i), reset()}.
  function stepper({ prev, next, pos, count, show }) {
    let i = 0;
    const go = j => {
      i = Math.max(0, Math.min(count() - 1, j));
      prev.disabled = i === 0;
      next.disabled = i === count() - 1;
      pos.textContent = `Step ${i + 1} of ${count()}`;
      show(i);
    };
    prev.onclick = () => go(i - 1);
    next.onclick = () => go(i + 1);
    document.addEventListener('keydown', e => {
      if (e.target.closest('input,textarea,select') || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === 'ArrowRight') go(i + 1);
      if (e.key === 'ArrowLeft') go(i - 1);
    });
    return { go, reset: () => go(0) };
  }

  document.addEventListener('DOMContentLoaded', initModule);
  return { C, ROOT, esc, mod, url, ready, items, item, itemUrl, itemReady, itemLabel, progress,
    placements, inAnyCourse, specCounts, stepper };
})();
