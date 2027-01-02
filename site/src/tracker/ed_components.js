/* Energy Desk components (window.EDC): design patterns from eight UI libraries, rebuilt on DESIGN.md tokens
   with no React, no Tailwind and no new chart library (DESIGN.md §6 allows Tabula, Chart.js, D3 and seecode).
   Original code; only the ideas are borrowed.
     live()         Liveline pattern: one <canvas>, monotone (Fritsch–Carlson) spline, values eased every frame,
                    gradient under the line, pulsing live dot, value shown as text above the chart, momentum arrow.
     categoryBar()  Tremor CategoryBar: fixed bands on one scale, a marker for today, and a legend with counts.
     barList()      Tremor BarList: a ranked list whose bar is the row background, plus a baseline marker.
     tracker()      Tremor Tracker: one block per period, with a sign glyph and a tone whose depth shows size.
     focalArea()    EvilCharts pattern, kept restrained: gradient under the one focal series (Chart.js dataset).
     drawIn()       EvilCharts entry animation (Chart.js progressive line). Off by default: dashboard-design says
                    numbers are final on load; use only where the draw shows where something went.
     arrange()      Gridstack pattern: reorder cards by drag or keyboard, with the order saved in this browser.
     sankey()       Unovis Sankey: two columns of nodes, links as bands, a table for screen readers.
     yearCalendar() React Activity Calendar: a year as 53 week columns by 7 weekday rows, in 5 levels.
   Left out on purpose: deck.gl (3D maps) and COBE (globes). The desk has no coordinates to map, WebGL would
   break the page-weight budget, and a globe would be decoration (DESIGN.md §1, Operate mode).
   Every component: tokens only, tabular figures, reduced motion respected, an accessible name. */
(() => {
  if (window.EDC) return;
  const root = document.documentElement;
  const cssv = (n) => getComputedStyle(root).getPropertyValue(n).trim();
  const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const MINUS = '\u2212';
  const sgn = (v, d = 2) => (v > 0 ? '+' : v < 0 ? MINUS : '') + Math.abs(v).toFixed(d);
  const fin = (v) => typeof v === 'number' && isFinite(v);
  let cc = null;
  function alpha(color, a) {   // canvas needs a concrete colour: resolve any CSS colour, then set its alpha
    cc = cc || document.createElement('canvas').getContext('2d');
    cc.fillStyle = '#000'; cc.fillStyle = color || '#888';
    const c = cc.fillStyle;
    if (c.startsWith('#')) { const n = parseInt(c.slice(1), 16); return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`; }
    const p = c.match(/[\d.]+/g) || [128, 128, 128];
    return `rgba(${p[0]},${p[1]},${p[2]},${a})`;
  }

  /* Fritsch–Carlson monotone cubic through pixel points: smooth, never overshoots a high or a low. */
  function monotonePath(ctx, xs, ys) {
    const n = xs.length;
    if (n < 2) return;
    const d = [], m = new Array(n);
    for (let i = 0; i < n - 1; i++) d.push((ys[i + 1] - ys[i]) / ((xs[i + 1] - xs[i]) || 1e-6));
    m[0] = d[0]; m[n - 1] = d[n - 2];
    for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2;
    for (let i = 0; i < n - 1; i++) {
      if (d[i] === 0) { m[i] = 0; m[i + 1] = 0; continue; }
      const a = m[i] / d[i], b = m[i + 1] / d[i], s = a * a + b * b;
      if (s > 9) { const t = 3 / Math.sqrt(s); m[i] = t * a * d[i]; m[i + 1] = t * b * d[i]; }
    }
    ctx.moveTo(xs[0], ys[0]);
    for (let i = 0; i < n - 1; i++) {
      const h = (xs[i + 1] - xs[i]) / 3;
      ctx.bezierCurveTo(xs[i] + h, ys[i] + m[i] * h, xs[i + 1] - h, ys[i + 1] - m[i + 1] * h, xs[i + 1], ys[i + 1]);
    }
  }

  /* ---------------------------------------------------------------- live (Liveline pattern) */
  function live(host, { label = 'Live value', decimals = 2, windowMs = 5 * 60e3, colorVar = '--gilt' } = {}) {
    host.classList.add('ll');
    host.innerHTML = `<div class="ll-val" aria-hidden="true"><b>—</b><span class="ll-mom"></span></div>
      <canvas role="img" aria-label="${esc(label)}: waiting for data"></canvas><p class="ll-empty muted">Waiting for data…</p>`;
    const cv = host.querySelector('canvas'), ctx = cv.getContext('2d');
    const valEl = host.querySelector('.ll-val b'), momEl = host.querySelector('.ll-mom'), empty = host.querySelector('.ll-empty');
    let pts = [], shown = null, lo = null, hi = null, raf = 0, visible = true, lastAria = 0, w = 0, h = 0;
    const size = () => {
      const r = cv.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
      w = r.width; h = r.height; cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); kick();
    };
    const kick = () => { if (!raf) raf = requestAnimationFrame(frame); };
    if ('ResizeObserver' in window) new ResizeObserver(size).observe(cv);
    if ('IntersectionObserver' in window) new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) kick(); }).observe(host);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) kick(); });
    size();

    function frame(now) {
      raf = 0;
      if (!pts.length || !w || !h) return;
      const tNow = Date.now(), t0 = tNow - windowMs;
      while (pts.length > 2 && pts[1].t < t0) pts.shift();
      const last = pts[pts.length - 1].v, vs = pts.map((p) => p.v);
      let tlo = Math.min(...vs), thi = Math.max(...vs);
      const pad = (thi - tlo) * 0.12 || Math.abs(last) * 0.0005 || 1;
      tlo -= pad; thi += pad;
      const k = still() ? 1 : 0.14;                       // ease the scale and the head toward their targets
      lo = lo == null ? tlo : lo + (tlo - lo) * k;
      hi = hi == null ? thi : hi + (thi - hi) * k;
      shown = shown == null ? last : shown + (last - shown) * (still() ? 1 : 0.2);
      const X = (t) => 2 + (t - t0) / windowMs * (w - 16), Y = (v) => 10 + (1 - (v - lo) / ((hi - lo) || 1)) * (h - 20);
      const xs = pts.map((p) => X(Math.max(p.t, t0))), ys = pts.map((p) => Y(p.v));
      xs.push(X(tNow)); ys.push(Y(shown));
      const col = cssv(colorVar) || '#9a7b2f';
      ctx.clearRect(0, 0, w, h);
      const g = ctx.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0, alpha(col, 0.22)); g.addColorStop(1, alpha(col, 0));
      ctx.beginPath(); monotonePath(ctx, xs, ys); ctx.lineTo(xs[xs.length - 1], h); ctx.lineTo(xs[0], h); ctx.closePath();
      ctx.fillStyle = g; ctx.fill();
      ctx.beginPath(); monotonePath(ctx, xs, ys); ctx.strokeStyle = col; ctx.lineWidth = 1.75; ctx.lineJoin = 'round'; ctx.stroke();
      const hx = xs[xs.length - 1], hy = ys[ys.length - 1];
      if (!still()) { const ph = (now % 1600) / 1600; ctx.beginPath(); ctx.arc(hx, hy, 3 + ph * 9, 0, 7); ctx.fillStyle = alpha(col, 0.32 * (1 - ph)); ctx.fill(); }
      ctx.beginPath(); ctx.arc(hx, hy, 3.2, 0, 7); ctx.fillStyle = col; ctx.fill();
      valEl.textContent = shown.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
      const mom = last - pts[0].v, mins = Math.max(1, Math.round((tNow - pts[0].t) / 60e3));
      momEl.textContent = `${mom > 0 ? '▲' : mom < 0 ? '▼' : '◆'} ${sgn(mom, decimals)} in ${mins} min`;
      momEl.className = 'll-mom' + (mom > 0 ? ' up' : mom < 0 ? ' down' : '');
      if (tNow - lastAria > 10e3) { lastAria = tNow; cv.setAttribute('aria-label', `${label}: ${valEl.textContent}, ${momEl.textContent}`); }
      if (visible && !document.hidden && !still()) kick();   // the window slides and the head settles
    }
    return {
      push(v, t = Date.now()) { if (!fin(v)) return; pts.push({ t, v }); empty.hidden = true; kick(); },
      reset() { pts = []; shown = lo = hi = null; empty.hidden = false; ctx.clearRect(0, 0, w, h); valEl.textContent = '—'; momEl.textContent = ''; },
    };
  }

  /* ---------------------------------------------------------------- categoryBar (Tremor) */
  function categoryBar(host, { title = '', caption = '', segments = [], marker = null, markerLabel = '' }) {
    const total = segments.reduce((s, x) => s + x.value, 0) || 1;
    const pos = fin(marker) ? Math.max(0, Math.min(1, marker)) * 100 : null;
    host.innerHTML = `<div class="cb">
      ${title ? `<p class="cb-title">${esc(title)}</p>` : ''}
      <div class="cb-scale" role="img" aria-label="${esc(caption)}${pos != null ? esc('. ' + markerLabel) : ''}">
        ${pos != null ? `<span class="cb-mark" style="left:${pos.toFixed(1)}%"><span class="cb-mark-l">${esc(markerLabel)}</span></span>` : ''}
        <div class="cb-track">${segments.map((s) => `<i class="cb-seg ${esc(s.cls || '')}" style="flex:${s.value} 1 0"></i>`).join('')}</div>
      </div>
      <ul class="cb-legend">${segments.map((s) => `<li><i class="cb-key ${esc(s.cls || '')}"></i>${esc(s.label)}${s.note ? ` <b>${esc(s.note)}</b>` : ''}</li>`).join('')}</ul></div>`;
    return { total };
  }

  /* ---------------------------------------------------------------- barList (Tremor) */
  function barList(host, rows, { fmt = (v) => String(v), caption = '', max = null, marker = null, markerLabel = '' } = {}) {
    const top = max ?? (Math.max(0, ...rows.map((r) => r.value)) || 1);
    const m = fin(marker) ? Math.max(0, Math.min(1, marker / top)) * 100 : null;
    host.innerHTML = `<ul class="bl" aria-label="${esc(caption)}">${rows.map((r) => `
      <li><span class="bl-bar" style="width:${Math.max(0, Math.min(1, r.value / top)) * 100}%"></span>${m != null ? `<span class="bl-m" style="left:${m.toFixed(1)}%" aria-hidden="true"></span>` : ''}
        <span class="bl-label">${esc(r.label)}${r.note ? ` <small>${esc(r.note)}</small>` : ''}</span><span class="bl-val">${esc(fmt(r.value))}</span></li>`).join('')}</ul>
      ${m != null ? `<p class="bl-key muted"><span class="bl-m-key" aria-hidden="true"></span> ${esc(markerLabel)}</p>` : ''}`;
  }

  /* ---------------------------------------------------------------- tracker (Tremor) */
  function tracker(host, items, { caption = '', legend = '' } = {}) {
    host.innerHTML = `<div class="tk" role="img" aria-label="${esc(caption)}">${items.map((it) =>
      `<i class="tk-b ${esc(it.tone)}" style="--s:${(0.2 + 0.8 * Math.min(1, Math.max(0, it.strength || 0))).toFixed(2)}" title="${esc(it.title)}">${it.tone === 'up' ? '▲' : it.tone === 'down' ? '▼' : '◆'}</i>`).join('')}</div>
      ${legend ? `<p class="tk-legend muted">${esc(legend)}</p>` : ''}`;
  }

  /* ---------------------------------------------------------------- focalArea + drawIn (EvilCharts, Chart.js) */
  function focalArea(ds, colorVar = '--gilt') {
    const col = cssv(colorVar) || '#9a7b2f';
    return Object.assign(ds, {
      borderColor: col, borderWidth: 1.75, pointRadius: 0, fill: 'start',
      backgroundColor: (c) => {
        const a = c.chart.chartArea;
        if (!a) return 'transparent';
        const g = c.chart.ctx.createLinearGradient(0, a.top, 0, a.bottom);
        g.addColorStop(0, alpha(col, 0.22)); g.addColorStop(1, alpha(col, 0));
        return g;
      },
    });
  }
  function drawIn(n, duration = 700) {
    if (still()) return {};
    const per = duration / Math.max(1, n);
    const startY = (c) => c.chart.scales.y.getPixelForValue(c.chart.data.datasets[c.datasetIndex].data.find((v) => v != null));
    const prevY = (c) => (c.index === 0 ? startY(c) : c.chart.getDatasetMeta(c.datasetIndex).data[c.index - 1].getProps(['y'], true).y);
    const step = (key) => ({ type: 'number', easing: 'linear', duration: per, from: key === 'x' ? NaN : prevY,
      delay(c) { if (c.type !== 'data' || c[key + 'Started']) return 0; c[key + 'Started'] = true; return c.index * per; } });
    return { x: step('x'), y: step('y') };
  }

  /* ---------------------------------------------------------------- arrange (Gridstack pattern) */
  function arrange(box, { key = 'ed-order', items = ':scope > .card', title = 'h2' } = {}) {
    const all = () => [...box.querySelectorAll(items)];
    all().forEach((el, i) => { if (!el.dataset.arrangeId) el.dataset.arrangeId = el.id || 'item' + i; });
    const say = document.createElement('p');
    say.className = 'sr-only'; say.setAttribute('aria-live', 'polite'); box.after(say);
    const nameOf = (el) => ((el.querySelector(title) || {}).textContent || 'Card').replace(/\s+/g, ' ').trim();
    const save = () => { try { localStorage.setItem(key, JSON.stringify(all().map((e) => e.dataset.arrangeId))); } catch (_) {} };
    try {   // put back a saved order before anything moves
      const order = JSON.parse(localStorage.getItem(key) || '[]');
      order.forEach((id) => { const el = all().find((e) => e.dataset.arrangeId === id); if (el) box.insertBefore(el, box.querySelector(':scope > .ed-arrange-bar')); });
    } catch (_) {}
    function flip(change) {   // First, Last, Invert, Play: moved cards glide from where they were
      const before = new Map(all().map((e) => [e, e.getBoundingClientRect().top]));
      change();
      if (still()) return;
      all().forEach((e) => { const dy = before.get(e) - e.getBoundingClientRect().top; if (dy) e.animate([{ transform: `translateY(${dy}px)` }, { transform: 'none' }], { duration: 180, easing: 'cubic-bezier(0.32, 0.72, 0, 1)' }); });
    }
    function move(el, dir) {
      const list = all(), i = list.indexOf(el), j = i + dir;
      if (j < 0 || j >= list.length) return;
      flip(() => (dir < 0 ? list[j].before(el) : list[j].after(el)));
      save();
      say.textContent = `${nameOf(el)} moved to position ${j + 1} of ${list.length}`;
    }
    function drag(e, el) {
      e.preventDefault();
      const grip = e.currentTarget;
      grip.setPointerCapture(e.pointerId);
      el.classList.add('is-dragging');
      const over = (y) => all().find((o) => { if (o === el) return false; const r = o.getBoundingClientRect(); return y > r.top && y < r.bottom; });
      const onMove = (ev) => { const o = over(ev.clientY); if (!o) return; const r = o.getBoundingClientRect(); flip(() => (ev.clientY < r.top + r.height / 2 ? o.before(el) : o.after(el))); };
      const onUp = () => { el.classList.remove('is-dragging'); grip.removeEventListener('pointermove', onMove); grip.removeEventListener('pointerup', onUp); save(); say.textContent = `${nameOf(el)} moved to position ${all().indexOf(el) + 1}`; };
      grip.addEventListener('pointermove', onMove); grip.addEventListener('pointerup', onUp);
    }
    function set(on) {
      box.classList.toggle('is-arranging', on);
      all().forEach((el) => {
        let h = el.querySelector(':scope > .arr-handle');
        if (on && !h) {
          const n = esc(nameOf(el));
          h = document.createElement('div');
          h.className = 'arr-handle';
          h.innerHTML = `<button type="button" class="btn-sm" data-d="-1" aria-label="Move ${n} up">▲</button><button type="button" class="btn-sm arr-grip" aria-label="Drag ${n}">⠿ Drag</button><button type="button" class="btn-sm" data-d="1" aria-label="Move ${n} down">▼</button>`;
          el.prepend(h);
          h.addEventListener('click', (ev) => { const b = ev.target.closest('[data-d]'); if (b) { move(el, +b.dataset.d); b.focus(); } });
          h.querySelector('.arr-grip').addEventListener('pointerdown', (ev) => drag(ev, el));
        } else if (!on && h) h.remove();
      });
    }
    return { on: () => set(true), off: () => set(false), reset() { try { localStorage.removeItem(key); } catch (_) {} location.reload(); } };
  }

  /* ---------------------------------------------------------------- sankey (Unovis pattern) */
  function sankey(host, { left, right, links, caption = '', fmt = (v) => v.toLocaleString(undefined, { maximumFractionDigits: 1 }) }) {
    const W = 640, nodeW = 10, gap = 14, pad = 10, lx = 190, rx = W - 190 - nodeW, slot = 36;   // slot: room for a two-line label
    const sum = (key, id) => links.filter((l) => l[key] === id).reduce((s, l) => s + l.value, 0);
    const L = left.map((n) => ({ ...n, v: sum('from', n.id) })), R = right.map((n) => ({ ...n, v: sum('to', n.id) }));
    const tot = Math.max(L.reduce((s, n) => s + n.v, 0), R.reduce((s, n) => s + n.v, 0)) || 1;
    const k = 200 / tot;   // the largest column's flows fill 200 px; small nodes still get a label slot
    const place = (col) => { let y = pad; col.forEach((n) => { n.y = y; n.h = Math.max(2, n.v * k); n.off = 0; y += Math.max(n.h, slot) + gap; }); return y; };
    const H = Math.max(place(L), place(R)) - gap + pad;
    const by = Object.fromEntries([...L, ...R].map((n) => [n.id, n]));
    const bands = links.map((l, i) => {
      const a = by[l.from], b = by[l.to], t = Math.max(1, l.value * k), y0 = a.y + a.off, y1 = b.y + b.off;
      a.off += t; b.off += t;
      const x0 = lx + nodeW, x1 = rx, xm = (x0 + x1) / 2;
      return `<path class="sk-link ${esc(l.cls || '')}" data-i="${i}" d="M${x0},${y0}C${xm},${y0} ${xm},${y1} ${x1},${y1}L${x1},${y1 + t}C${xm},${y1 + t} ${xm},${y0 + t} ${x0},${y0 + t}Z"><title>${esc(a.label)} → ${esc(b.label)}: ${esc(fmt(l.value))}</title></path>`;
    }).join('');
    const node = (n, x, side) => `<rect class="sk-node" x="${x}" y="${n.y}" width="${nodeW}" height="${n.h}"/>
      <text class="sk-lab" x="${side === 'l' ? x - 8 : x + nodeW + 8}" y="${n.y + n.h / 2 - 7}" text-anchor="${side === 'l' ? 'end' : 'start'}">${esc(n.label)}</text>
      <text class="sk-v" x="${side === 'l' ? x - 8 : x + nodeW + 8}" y="${n.y + n.h / 2 + 9}" text-anchor="${side === 'l' ? 'end' : 'start'}">${esc(fmt(n.v))}</text>`;
    host.innerHTML = `<svg class="sk" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(caption)}">${bands}${L.map((n) => node(n, lx, 'l')).join('')}${R.map((n) => node(n, rx, 'r')).join('')}</svg>
      <table class="sr-only"><caption>${esc(caption)}</caption><thead><tr><th scope="col">From</th><th scope="col">To</th><th scope="col">Amount</th></tr></thead>
      <tbody>${links.map((l) => `<tr><td>${esc(by[l.from].label)}</td><td>${esc(by[l.to].label)}</td><td>${esc(fmt(l.value))}</td></tr>`).join('')}</tbody></table>`;
    const svg = host.querySelector('svg');
    host.querySelectorAll('.sk-link').forEach((p) => {
      p.addEventListener('pointerenter', () => { svg.classList.add('is-hot'); p.classList.add('hot'); });
      p.addEventListener('pointerleave', () => { svg.classList.remove('is-hot'); p.classList.remove('hot'); });
    });
  }

  /* ---------------------------------------------------------------- yearCalendar (React Activity Calendar) */
  function yearCalendar(host, { days, year, levels = [0.33, 0.5, 0.67, 0.9], fmt = (v) => String(v), caption = '', low = 'Low', high = 'High' }) {
    const map = new Map(days.map((d) => [d.date, d.value]));
    const cell = 11, gap = 2, top = 16, left = 28, step = cell + gap;
    const start = new Date(Date.UTC(year, 0, 1)), lead = (start.getUTCDay() + 6) % 7;   // weeks start on Monday
    let rects = '', months = '', lastM = -1, n = 0, lastCol = 0;
    for (let d = new Date(start); d.getUTCFullYear() === year; d.setUTCDate(d.getUTCDate() + 1)) {
      const i = Math.round((d - start) / 864e5) + lead, col = Math.floor(i / 7), row = i % 7;
      const iso = d.toISOString().slice(0, 10), v = map.get(iso);
      const lvl = v == null ? 'none' : 'l' + levels.filter((t) => v >= t).length;
      if (d.getUTCMonth() !== lastM && row < 4) { lastM = d.getUTCMonth(); months += `<text class="yc-t" x="${left + col * step}" y="10">${d.toLocaleString('en-US', { month: 'short', timeZone: 'UTC' })}</text>`; }
      rects += `<rect class="yc-d ${lvl}" x="${left + col * step}" y="${top + row * step}" width="${cell}" height="${cell}" rx="2"><title>${iso}: ${v == null ? 'no reading' : esc(fmt(v))}</title></rect>`;
      if (v != null) n++;
      lastCol = col;
    }
    const W = left + (lastCol + 1) * step, H = top + 7 * step + 22;
    const wd = ['Mon', '', 'Wed', '', 'Fri', '', ''].map((t, r) => (t ? `<text class="yc-t" x="0" y="${top + r * step + 9}">${t}</text>` : '')).join('');
    const leg = `<g transform="translate(${W - 200},${H - 6})"><text class="yc-t" x="0" y="0" text-anchor="start">${esc(low)}</text>${[0, 1, 2, 3, 4].map((i) => `<rect class="yc-d l${i}" x="${44 + i * 14}" y="-9" width="11" height="11" rx="2"/>`).join('')}<text class="yc-t" x="${44 + 5 * 14 + 4}" y="0">${esc(high)}</text></g>`;
    host.innerHTML = `<div class="yc-wrap" tabindex="0" role="region" aria-label="${esc(caption)}"><svg class="yc" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(caption)}: ${n} days with a reading">${months}${wd}${rects}${leg}</svg></div>`;
  }

  window.EDC = { live, categoryBar, barList, tracker, focalArea, drawIn, arrange, sankey, yearCalendar, monotonePath, alpha };
})();
