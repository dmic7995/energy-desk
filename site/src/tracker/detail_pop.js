/* Details on demand: one shared popover that glides between the things it explains (ui-motion-catalog C10),
   on a raised surface tone with no shadow (D7), with longer method notes in an accordion that opens to its
   natural height (S9). Chosen by Daniel, saved in .agents/ui-motion.yml.

   Use:  EDPop.attach(el, () => ({ title, rows: [[label, value], …], text, source, method }))
         EDPop.register('key', {…}) and <span data-pop="key">…</span> for fixed notes.
   Hover (fine pointers) or focus opens it, a tap or click pins it, Esc closes and returns focus. Moving to
   another trigger while it is open morphs the same surface there; under reduced motion it jumps. */
(() => {
  const REG = new Map();
  const CONTENT = new WeakMap();
  let pop = null, inner = null, cur = null, pinned = false, openT = null, closeT = null, quiet = null;
  const fine = () => matchMedia('(hover: hover) and (pointer: fine)').matches;
  const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function surface() {
    if (pop) return pop;
    pop = document.createElement('div');
    pop.id = 'ed-pop';
    pop.className = 'ed-pop';
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-modal', 'false');
    pop.setAttribute('aria-labelledby', 'ed-pop-title');
    pop.hidden = true;
    inner = document.createElement('div');
    inner.className = 'ed-pop-in';
    pop.append(inner);
    document.body.append(pop);
    pop.addEventListener('pointerenter', () => clearTimeout(closeT));
    pop.addEventListener('pointerleave', () => { if (!pinned) schedClose(); });
    pop.addEventListener('focusout', (e) => { if (!pop.contains(e.relatedTarget) && e.relatedTarget !== cur) close(); });
    return pop;
  }

  function html(c) {
    const rows = (c.rows || []).filter((r) => r && r[1] != null && r[1] !== '');
    return `<div class="ed-pop-title" id="ed-pop-title">${esc(c.title)}</div>`
      + (c.text ? `<p class="ed-pop-text">${esc(c.text)}</p>` : '')
      + (rows.length ? `<dl class="ed-pop-rows">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>` : '')
      + (c.method ? `<details class="ed-more"><summary>How it is computed</summary><div class="ed-more-body">${esc(c.method)}</div></details>` : '')
      + (c.source ? `<p class="ed-pop-src">Source: ${esc(c.source)}</p>` : '');
  }

  function content(el) {
    const f = CONTENT.get(el);
    if (f) return typeof f === 'function' ? f() : f;
    const k = el.getAttribute('data-pop');
    return k ? REG.get(k) : null;
  }

  function place(el) {
    const r = el.getBoundingClientRect();
    const vw = document.documentElement.clientWidth, vh = window.innerHeight;
    const w = Math.min(360, vw - 24);
    pop.style.width = w + 'px';
    const h = pop.offsetHeight;
    let left = Math.min(Math.max(12, r.left + r.width / 2 - w / 2), vw - w - 12);
    let top = r.bottom + 8;
    if (top + h > vh - 12 && r.top - 8 - h > 12) top = r.top - 8 - h;   // above when there is no room below
    top = Math.max(12, Math.min(top, vh - h - 12));
    return { left, top };
  }

  function open(el, how) {
    const c = content(el);
    if (!c) return;
    surface();
    clearTimeout(closeT);
    const was = !pop.hidden && cur && cur !== el ? cur.getBoundingClientRect() : null;
    const before = !pop.hidden ? { h: pop.offsetHeight } : null;
    if (cur && cur !== el) cur.setAttribute('aria-expanded', 'false');
    cur = el;
    el.setAttribute('aria-expanded', 'true');
    el.setAttribute('aria-controls', 'ed-pop');
    const next = document.createElement('div');
    next.className = 'ed-pop-in';
    next.innerHTML = html(c);
    if (was && !still()) next.classList.add(el.getBoundingClientRect().left >= was.left ? 'from-right' : 'from-left');
    inner.replaceWith(next);
    inner = next;
    const firstOpen = pop.hidden;
    pop.hidden = false;
    pop.classList.toggle('no-move', firstOpen || still());
    pop.style.height = 'auto';
    const { left, top } = place(el);
    if (before && !still()) {   // C10: the same surface morphs to the new size and place
      const h = pop.offsetHeight;
      pop.style.height = before.h + 'px';
      void pop.offsetHeight;
      pop.style.height = h + 'px';
      pop.addEventListener('transitionend', function te(e) { if (e.propertyName === 'height') { pop.style.height = 'auto'; pop.removeEventListener('transitionend', te); } });
    }
    pop.style.left = left + 'px';
    pop.style.top = top + 'px';
    if (firstOpen && !still()) { pop.classList.remove('is-in'); void pop.offsetWidth; pop.classList.add('is-in'); }
    pinned = how === 'click';
  }

  function close(returnFocus) {
    clearTimeout(openT); clearTimeout(closeT);
    if (!pop || pop.hidden) return;
    pop.hidden = true;
    pinned = false;
    if (cur) {
      cur.setAttribute('aria-expanded', 'false');
      if (returnFocus) { quiet = cur; cur.focus({ preventScroll: true }); }   // back on the trigger without reopening
    }
    cur = null;
  }
  function schedClose() { clearTimeout(closeT); closeT = setTimeout(() => close(false), 260); }

  function wire(el) {
    if (el.dataset.popWired) return;
    el.dataset.popWired = '1';
    const native = /^(BUTTON|A|SUMMARY)$/.test(el.tagName);
    if (!native) {
      if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '0');
      if (!el.hasAttribute('role')) el.setAttribute('role', 'button');
    }
    el.setAttribute('aria-haspopup', 'dialog');
    el.setAttribute('aria-expanded', 'false');
    el.classList.add('has-pop');
    el.addEventListener('pointerenter', () => {
      if (!fine()) return;
      clearTimeout(closeT);
      if (pop && !pop.hidden && !pinned) { open(el, 'hover'); return; }   // already open: glide straight across
      clearTimeout(openT);
      openT = setTimeout(() => open(el, 'hover'), 140);
    });
    el.addEventListener('pointerleave', () => { clearTimeout(openT); if (!pinned) schedClose(); });
    el.addEventListener('focus', () => { if (quiet === el) { quiet = null; return; } if (!pinned || cur !== el) open(el, 'focus'); });
    el.addEventListener('blur', (e) => { if (!pinned && !(pop && pop.contains(e.relatedTarget))) schedClose(); });
    el.addEventListener('click', (e) => {
      if (el.tagName === 'A') return;
      e.stopPropagation();
      if (cur === el && pinned) close(false); else open(el, 'click');
    });
    el.addEventListener('keydown', (e) => {
      if (native) return;
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (cur === el && pinned) close(false); else open(el, 'click'); }
    });
  }

  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && pop && !pop.hidden) close(true); });
  document.addEventListener('click', (e) => { if (pop && !pop.hidden && !pop.contains(e.target) && e.target !== cur) close(false); });
  addEventListener('scroll', () => { if (pop && !pop.hidden && cur) { const p = place(cur); pop.style.left = p.left + 'px'; pop.style.top = p.top + 'px'; } }, { passive: true, capture: true });
  addEventListener('resize', () => close(false));

  function scan(root) {
    (root || document).querySelectorAll('[data-pop]').forEach(wire);
  }
  const mo = new MutationObserver((muts) => {
    for (const m of muts) for (const n of m.addedNodes) if (n.nodeType === 1) { if (n.matches && n.matches('[data-pop]')) wire(n); if (n.querySelectorAll) scan(n); }
  });
  function start() { scan(); mo.observe(document.body, { childList: true, subtree: true }); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();

  window.EDPop = {
    attach(el, get) { if (!el) return el; CONTENT.set(el, get); wire(el); return el; },
    register(key, c) { REG.set(key, c); },
    close,
  };

  // fixed notes used on several tabs
  const N = (k, c) => REG.set(k, c);
  N('lab-known', { title: 'Known', text: 'The amount is already fixed: a settlement from an auction that has closed, or a published statement.', source: 'TreasuryDirect, NY Fed, Daily Treasury Statement' });
  N('lab-announced', { title: 'Announced', text: 'The offering is announced with its size, but the auction has not happened yet. The amount can still change with non-competitive awards.', source: 'TreasuryDirect auction announcements' });
  N('lab-est', { title: 'Estimated', text: 'Not yet announced. The amount is estimated from the same auction cycle in earlier weeks, and is labelled so wherever it appears.', method: 'For a bill not yet announced: the average size of the last comparable auctions. Estimates never enter the study or the regime.' });
  N('pct-5y', { title: 'Percentile of the last 5 years', text: 'Where the latest value sits among every weekly value of the last five years: 0 is the lowest, 100 the highest. It is not seasonal; the band and the 5-year average are.', method: 'All weekly observations in the five years to the latest week, ranked; the latest value\u2019s share at or below it.' });
  N('vs-5y', { title: 'Against the 5-year average', text: 'The latest value minus the average for the same ISO week over the last five years, in the series\u2019 own units.' });
  N('band-pct', { title: 'Position in the 5-year band', text: 'Where the latest value sits between the lowest (0%) and highest (100%) value for the same ISO week over the last five years.', method: '(latest − that week\u2019s 5-year low) ÷ (5-year high − low) × 100. Below 0 or above 100 means outside the range.' });
  N('yoy', { title: 'Year over year', text: 'The latest value minus the value 52 weeks earlier, and the same as a percentage.' });
  N('minmax', { title: '5-year low and high', text: 'The lowest and highest weekly value over the last five years, any week of the year (not seasonal).' });
  N('wow', { title: 'Week over week', text: 'This week\u2019s value minus last week\u2019s. For stocks, a positive change is a build and a negative one a draw.' });
  N('rank-ic', { title: 'Rank IC', text: 'The Spearman correlation between a signal and the return that followed, across every stock on one date. 0.05 is a useful signal for a cross-section this size; most published signals sit between 0.02 and 0.06.', method: 'Each week: rank the signal and the forward return across stocks, correlate the ranks. The mean over dates is the IC; its t-statistic uses non-overlapping dates only, so a 13-week horizon counts one date in thirteen.' });
  N('q-bh', { title: 'q-value (Benjamini–Hochberg)', text: 'The false-discovery-adjusted p-value across all 18 signal × horizon tests. Below 0.10 is reported as significant; above it, the result could be chance given how many were tried.' });
})();
