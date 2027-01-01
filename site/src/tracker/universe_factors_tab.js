/* Universe → Factor Research (data/universe/factors.json, pipeline/universe_factors.py): rank IC by horizon with
   non-overlapping t-statistics and Benjamini–Hochberg q-values, quintile returns, IC by year, and the absorption
   ratio. Every figure carries its detail on demand (EDPop). SVG only, drawn in DESIGN.md tokens. */
(() => {
  let DOC = null;
  const NS = 'http://www.w3.org/2000/svg';
  const sv = (tag, a, t) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(a || {})) if (v != null) n.setAttribute(k, v); if (t != null) n.textContent = t; return n; };
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const f3 = (v) => (v == null ? '—' : (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(3));
  const H = ['h1', 'h4', 'h13'], HL = { h1: '1 week', h4: '4 weeks', h13: '13 weeks' };

  async function load() {
    for (const u of ['./data/universe/factors.json', '../data/universe/factors.json']) {
      try { const r = await fetch(u, { cache: 'no-store' }); if (r.ok) return await r.json(); } catch (_) { /* next */ }
    }
    return null;
  }

  function icCard() {
    const host = document.querySelector('#uf-ic .uf-ic-body');
    if (!host) return;
    const s = DOC.sample || {};
    const rows = Object.entries(DOC.factors);
    host.innerHTML = `<p class="muted">${s.stocks} stocks, ${s.weeks} weeks (${esc(s.start)} to ${esc(s.end)}); ${s.excluded_stale_or_erratic} stale or erratic series left out. Bold = q below 0.10.</p>
      <div class="table-wrap"><table class="uf-table"><thead><tr><th scope="col">Signal</th>${H.map((h) => `<th scope="col"><span class="pop-t" data-pop="rank-ic">IC ${HL[h]}</span></th>`).join('')}<th scope="col">Sector-neutral, 4w</th><th scope="col"><span class="pop-t" data-pop="q-bh">Best q</span></th></tr></thead>
      <tbody>${rows.map(([k, f]) => {
        const qs = H.map((h) => f.ic[h] && f.ic[h].q_bh).filter((q) => q != null);
        return `<tr><th scope="row"><span class="pop-t uf-f" data-f="${k}">${esc(f.label)}</span></th>${H.map((h) => {
          const c = f.ic[h] || {};
          return `<td><span class="uf-ic uf-cell${c.q_bh != null && c.q_bh < 0.1 ? ' uf-sig' : ''}" data-f="${k}" data-h="${h}">${f3(c.mean)}</span></td>`;
        }).join('')}<td class="uf-ic">${f3(f.ic_sector_neutral_h4 && f.ic_sector_neutral_h4.mean)}</td><td class="uf-ic">${qs.length ? Math.min(...qs).toFixed(3) : '—'}</td></tr>`;
      }).join('')}</tbody></table></div>`;
    host.querySelectorAll('.uf-cell').forEach((el) => {
      const f = DOC.factors[el.dataset.f], c = f.ic[el.dataset.h] || {};
      window.EDPop && EDPop.attach(el, () => ({
        title: `${f.label} → next ${HL[el.dataset.h]}`,
        text: c.q_bh != null && c.q_bh < 0.1 ? 'Significant after correcting for all 18 tests.' : 'Not significant after correcting for all 18 tests: it could be chance.',
        rows: [['Mean rank IC', f3(c.mean)], ['t-statistic (non-overlapping)', c.t], ['Independent dates', c.n_independent], ['All dates', c.n_dates], ['IC information ratio', c.ir],
          ['Share of weeks with IC > 0', c.hit != null ? `${Math.round(c.hit * 100)}%` : null], ['q-value (BH)', c.q_bh], ['Median stocks per date', c.median_stocks]],
        method: 'Spearman correlation of the signal with the following return across stocks, each week. t uses every ' + el.dataset.h.slice(1) + '-th date so overlapping returns do not inflate it.',
        source: 'data/universe/factors.json',
      }));
    });
    host.querySelectorAll('.uf-f').forEach((el) => {
      const f = DOC.factors[el.dataset.f];
      window.EDPop && EDPop.attach(el, () => ({ title: f.label, text: f.definition,
        rows: [['Expected sign', { '+': 'positive', '-': 'negative', '?': 'no prior' }[f.expected_sign]], ['Top − bottom quintile, 4 weeks', f.spread_h4 ? `${f.spread_h4.mean_pct >= 0 ? '+' : ''}${f.spread_h4.mean_pct}% (t ${f.spread_h4.t})` : null]],
        method: DOC.caveats.join(' '), source: 'data/universe/factors.json' }));
    });
    host.append(Object.assign(document.createElement('p'), { className: 'muted', textContent: DOC.caveats.join(' ') }));
  }

  function quintCard() {
    const host = document.querySelector('#uf-quint .uf-quint-body');
    if (!host) return;
    host.textContent = '';
    const keys = Object.keys(DOC.factors).filter((k) => (DOC.factors[k].quintiles_h4 || []).length === 5);
    const W = 760, cw = W / Math.min(3, keys.length), rowH = 176;
    const rowsN = Math.ceil(keys.length / 3);
    const s = sv('svg', { viewBox: `0 0 ${W} ${rowsN * rowH + 10}`, role: 'img', class: 'uf-svg', 'aria-label': 'Average 4-week return by signal quintile, lowest (1) to highest (5): ' + keys.map((k) => `${DOC.factors[k].label} ${DOC.factors[k].quintiles_h4.join(', ')}%`).join('; ') });
    const all = keys.flatMap((k) => DOC.factors[k].quintiles_h4);
    const mx = Math.max(0.5, ...all.map(Math.abs));
    keys.forEach((k, i) => {
      const f = DOC.factors[k], x0 = (i % 3) * cw + 10, y0 = Math.floor(i / 3) * rowH + 10, zero = y0 + 70;
      const g = sv('g');
      g.append(sv('text', { x: x0, y: y0 + 10, class: 'uf-lab-ink' }, f.label));
      g.append(sv('line', { x1: x0, x2: x0 + cw - 30, y1: zero, y2: zero, class: 'uf-grid' }));
      f.quintiles_h4.forEach((v, q) => {
        const h = Math.abs(v) / mx * 50, bw = (cw - 50) / 5;
        const rect = sv('rect', { x: x0 + q * bw + 4, y: v >= 0 ? zero - h : zero, width: bw - 8, height: Math.max(1, h), class: v >= 0 ? 'uf-bar-pos' : 'uf-bar-neg' });
        rect.append(sv('title', {}, `${f.label}, quintile ${q + 1}: ${v >= 0 ? '+' : ''}${v}% average 4-week return`));
        g.append(rect);
        g.append(sv('text', { x: x0 + q * bw + bw / 2, y: zero + 66, 'text-anchor': 'middle', class: 'uf-lab' }, `Q${q + 1}`));
      });
      if (f.spread_h4) g.append(sv('text', { x: x0, y: y0 + 158, class: 'uf-lab' }, `Q5−Q1 ${f.spread_h4.mean_pct >= 0 ? '+' : ''}${f.spread_h4.mean_pct}% per 4 weeks (t ${f.spread_h4.t})`));
      s.append(g);
    });
    host.append(s);
    // IC by year, one row per signal
    const years = [...new Set(keys.flatMap((k) => Object.keys(DOC.factors[k].ic_by_year_h4 || {})))].sort();
    const tbl = document.createElement('div');
    tbl.className = 'table-wrap';
    tbl.innerHTML = `<table class="uf-table"><caption class="muted">Mean 4-week rank IC by calendar year</caption><thead><tr><th scope="col">Signal</th>${years.map((y) => `<th scope="col">${y}</th>`).join('')}</tr></thead><tbody>${keys.map((k) => {
      const by = DOC.factors[k].ic_by_year_h4 || {};
      return `<tr><th scope="row">${esc(DOC.factors[k].label)}</th>${years.map((y) => `<td class="uf-ic uf-yr">${by[y] ? f3(by[y].ic) : '—'}</td>`).join('')}</tr>`;
    }).join('')}</tbody></table>`;
    host.append(tbl, Object.assign(document.createElement('p'), { className: 'muted', textContent: 'Equal-weight average return over the following 4 weeks for each fifth of the universe, ranked by the signal (Q1 lowest), with each week\u2019s returns clipped at its 1st and 99th percentiles. A signal worth following rises or falls steadily from Q1 to Q5 and does so most years. Rank IC and these means can disagree: the IC counts how often a signal orders stocks correctly, the mean how much they moved, so a few large winners among volatile or beaten-down stocks can lift Q1\u2019s mean while most of them lag.' }));
  }

  function absorbCard() {
    const host = document.querySelector('#uf-absorb .uf-absorb-body');
    if (!host) return;
    host.textContent = '';
    const a = DOC.absorption || [];
    if (a.length < 3) { host.append(Object.assign(document.createElement('p'), { className: 'muted', textContent: 'Not enough full two-year windows yet.' })); return; }
    const W = 760, Hh = 220, L = 44, R = 12, T = 12, B = 28;
    const t0 = Date.parse(a[0].date), t1 = Date.parse(a[a.length - 1].date);
    const x = (d) => L + (Date.parse(d) - t0) / (t1 - t0 || 1) * (W - L - R);
    const y = (v) => T + (1 - v) * (Hh - T - B);
    const s = sv('svg', { viewBox: `0 0 ${W} ${Hh}`, role: 'img', class: 'uf-svg', 'aria-label': `Absorption ratio from ${a[0].date} to ${a[a.length - 1].date}: first component ${Math.round(a[a.length - 1].pc1 * 100)}%, first three ${Math.round(a[a.length - 1].pc3 * 100)}% now` });
    [0, 0.25, 0.5, 0.75, 1].forEach((v) => { s.append(sv('line', { x1: L, x2: W - R, y1: y(v), y2: y(v), class: 'uf-grid' })); s.append(sv('text', { x: 0, y: y(v) + 4, class: 'uf-lab' }, `${v * 100}%`)); });
    for (let yr = new Date(t0).getUTCFullYear() + 1; yr <= new Date(t1).getUTCFullYear(); yr++) s.append(sv('text', { x: x(`${yr}-01-01`), y: Hh - 8, 'text-anchor': 'middle', class: 'uf-lab' }, String(yr)));
    s.append(sv('path', { d: a.map((p, i) => `${i ? 'L' : 'M'}${x(p.date).toFixed(1)},${y(p.pc3).toFixed(1)}`).join(''), class: 'uf-line2' }));
    s.append(sv('path', { d: a.map((p, i) => `${i ? 'L' : 'M'}${x(p.date).toFixed(1)},${y(p.pc1).toFixed(1)}`).join(''), class: 'uf-line' }));
    host.append(s);
    const last = a[a.length - 1];
    const p = document.createElement('p');
    p.className = 'muted';
    p.innerHTML = `Solid: first component; dashed: first three. Latest window to ${esc(last.date)}: <span class="pop-t uf-abs-now">${Math.round(last.pc1 * 100)}% and ${Math.round(last.pc3 * 100)}%</span> of the variation across ${last.n} stocks with full data.`;
    host.append(p);
    window.EDPop && EDPop.attach(p.querySelector('.uf-abs-now'), () => ({ title: 'Absorption ratio', text: 'When one component explains most of the movement, the stocks trade as a block (usually on oil or the market), and what separates them matters less.',
      rows: [['First component, now', `${Math.round(last.pc1 * 100)}%`], ['First three, now', `${Math.round(last.pc3 * 100)}%`], ['Range of the first, all windows', `${Math.round(Math.min(...a.map((q) => q.pc1)) * 100)}–${Math.round(Math.max(...a.map((q) => q.pc1)) * 100)}%`], ['Stocks in the latest window', last.n]],
      method: 'Eigenvalues of the correlation matrix of weekly returns over 104 weeks, stocks with no missing week, recomputed every 4 weeks. Share = eigenvalue ÷ sum of eigenvalues.', source: 'data/universe/factors.json' }));
  }

  window.UniverseFactors = {
    async show() {
      if (!DOC) DOC = await load();
      if (!DOC || !DOC.factors) {
        const h = document.querySelector('#uf-ic .uf-ic-body');
        if (h) h.innerHTML = '<p class="muted">The factor study is built with the universe metrics (the energy-universe workflow).</p>';
        return;
      }
      icCard();
      await new Promise((r) => setTimeout(r, 0));
      quintCard();
      await new Promise((r) => setTimeout(r, 0));
      absorbCard();
    },
  };
})();
