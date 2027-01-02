/* Pair view (window.EDPair): what one cell of the Board's correlation grid is made of.
   Opens a <dialog> for two series, reads their bar files (final closes only), and shows:
   ρ over 60 days with its 95% interval (Fisher z), ρ over 252 days, ρ² (the share of B's daily variance that
   moves with A), the hedge ratio β = ρ·σB/σA, the daily-returns scatter with its fitted line, the rolling
   60-day ρ over two years, and the two-pen recorder figure (figures/pair3d) in the desk's theme.
   Correlation is of daily log returns, never of price levels. Research, not a recommendation. */
(() => {
  if (window.EDPair) return;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const MINUS = '\u2212';
  const sgn = (v, d = 2) => (v == null || !isFinite(v) ? '—' : (v > 0 ? '+' : v < 0 ? MINUS : '') + Math.abs(v).toFixed(d));
  const lab = (k) => String(k).replace(/^S_/, '');
  const cache = new Map();
  async function bars(sym) {
    if (cache.has(sym)) return cache.get(sym);
    const r = await fetch('./data/bars/' + encodeURIComponent(sym) + '.csv', { cache: 'no-cache' });
    if (!r.ok) throw new Error('no bar file for ' + lab(sym));
    const [head, ...rows] = (await r.text()).trim().split(/\r?\n/);
    const h = head.split(','), di = h.indexOf('date'), ci = h.indexOf('close'), fi = h.indexOf('final');
    const m = new Map();
    for (const line of rows) { const c = line.split(','); const v = +c[ci]; if (fi >= 0 && c[fi] === '0') continue; if (v > 0) m.set(c[di].slice(0, 10), v); }
    cache.set(sym, m);
    return m;
  }
  function stats(x, y) {
    const n = x.length;
    if (n < 20) return null;
    const mx = x.reduce((s, v) => s + v, 0) / n, my = y.reduce((s, v) => s + v, 0) / n;
    let sxy = 0, sxx = 0, syy = 0;
    for (let i = 0; i < n; i++) { const a = x[i] - mx, b = y[i] - my; sxy += a * b; sxx += a * a; syy += b * b; }
    if (!(sxx > 0 && syy > 0)) return null;
    const r = sxy / Math.sqrt(sxx * syy), z = Math.atanh(Math.max(-0.999999, Math.min(0.999999, r))), se = 1 / Math.sqrt(n - 3);
    return { n, r, lo: Math.tanh(z - 1.96 * se), hi: Math.tanh(z + 1.96 * se), r2: r * r, beta: sxy / sxx, mx, my };
  }
  function scatter(xa, yb, s, A, B) {
    const W = 300, H = 300, pad = 34, all = xa.concat(yb).map(Math.abs), m = Math.max(0.5, ...all) * 1.08;
    const X = (v) => pad + (v + m) / (2 * m) * (W - 2 * pad), Y = (v) => H - pad - (v + m) / (2 * m) * (H - 2 * pad);
    const dots = xa.map((v, i) => `<circle cx="${X(v).toFixed(1)}" cy="${Y(yb[i]).toFixed(1)}" r="2.6"/>`).join('');
    const fit = (v) => s.my + s.beta * (v - s.mx);
    return `<svg class="pv-sc" viewBox="0 0 ${W} ${H}" role="img" aria-label="Daily log returns, ${esc(lab(A))} across and ${esc(lab(B))} up, last ${xa.length} sessions; fitted slope ${s.beta.toFixed(2)}">
      <line class="pv-ax" x1="${X(-m)}" y1="${Y(0)}" x2="${X(m)}" y2="${Y(0)}"/><line class="pv-ax" x1="${X(0)}" y1="${Y(-m)}" x2="${X(0)}" y2="${Y(m)}"/>
      <g class="pv-dots">${dots}</g><line class="pv-fit" x1="${X(-m)}" y1="${Y(fit(-m))}" x2="${X(m)}" y2="${Y(fit(m))}"/>
      <text class="pv-t" x="${W - pad}" y="${Y(0) - 6}" text-anchor="end">${esc(lab(A))} %</text><text class="pv-t" x="${X(0) + 6}" y="${pad - 8}">${esc(lab(B))} %</text>
      <text class="pv-t" x="${X(m)}" y="${Y(0) + 14}" text-anchor="end">+${m.toFixed(1)}</text><text class="pv-t" x="${X(-m)}" y="${Y(0) + 14}">${MINUS}${m.toFixed(1)}</text></svg>`;
  }
  function rolling(days, roll) {
    const W = 640, H = 150, pad = 26, n = days.length;
    const X = (i) => pad + i / Math.max(1, n - 1) * (W - 2 * pad), Y = (r) => pad / 2 + (1 - (r + 1) / 2) * (H - pad);
    let d = '', on = false;
    roll.forEach((r, i) => { if (r == null) { on = false; return; } d += (on ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(r).toFixed(1); on = true; });
    const last = roll[n - 1], marks = [1, 0.5, 0, -0.5, -1];
    return `<svg class="pv-roll" viewBox="0 0 ${W} ${H}" role="img" aria-label="Rolling 60-session correlation from ${esc(days[0])} to ${esc(days[n - 1])}, now ${sgn(last)}">
      ${marks.map((r) => `<line class="pv-grid${r === 0 ? ' zero' : ''}" x1="${pad}" x2="${W - pad}" y1="${Y(r)}" y2="${Y(r)}"/><text class="pv-t" x="${pad - 4}" y="${Y(r) + 3}" text-anchor="end">${r > 0 ? '+' : r < 0 ? MINUS : ''}${Math.abs(r)}</text>`).join('')}
      <path class="pv-line" d="${d}"/>${last != null ? `<circle class="pv-now" cx="${X(n - 1)}" cy="${Y(last)}" r="3"/>` : ''}
      <text class="pv-t" x="${pad}" y="${H - 2}">${esc(days[0])}</text><text class="pv-t" x="${W - pad}" y="${H - 2}" text-anchor="end">${esc(days[n - 1])}</text></svg>`;
  }
  let dlg = null, opener = null;
  function shell() {
    if (dlg) return dlg;
    dlg = document.createElement('dialog');
    dlg.className = 'pv';
    dlg.setAttribute('aria-labelledby', 'pv-title');
    dlg.innerHTML = '<div class="pv-head"><h2 id="pv-title">Pair</h2><button type="button" class="btn-sm pv-close" aria-label="Close the pair view">Close</button></div><div class="pv-body"></div>';
    document.body.append(dlg);
    dlg.querySelector('.pv-close').addEventListener('click', () => dlg.close());
    dlg.addEventListener('click', (e) => { if (e.target === dlg) dlg.close(); });
    dlg.addEventListener('close', () => { const f = dlg.querySelector('iframe'); if (f) f.src = 'about:blank'; if (opener && opener.focus) opener.focus(); });
    return dlg;
  }
  async function open(A, B) {
    const d = shell(), body = d.querySelector('.pv-body');
    opener = document.activeElement;
    d.querySelector('#pv-title').textContent = `${lab(A)} and ${lab(B)} — what the correlation is made of`;
    body.innerHTML = '<p class="muted">Reading the two bar files…</p>';
    if (!d.open) d.showModal();
    try {
      const [ma, mb] = await Promise.all([bars(A), bars(B)]);
      const dates = [...ma.keys()].filter((x) => mb.has(x)).sort().slice(-(504 + 61));
      if (dates.length < 80) throw new Error(`only ${dates.length} common sessions`);
      const ra = [], rb = [], rd = [];
      for (let i = 1; i < dates.length; i++) { ra.push(Math.log(ma.get(dates[i]) / ma.get(dates[i - 1])) * 100); rb.push(Math.log(mb.get(dates[i]) / mb.get(dates[i - 1])) * 100); rd.push(dates[i]); }
      const s60 = stats(ra.slice(-60), rb.slice(-60)), s252 = stats(ra.slice(-252), rb.slice(-252));
      const from = Math.max(60, rd.length - 504), days = rd.slice(from), roll = days.map((_, i) => { const e = from + i + 1; const s = stats(ra.slice(e - 60, e), rb.slice(e - 60, e)); return s ? s.r : null; });
      const theme = document.documentElement.dataset.theme === 'dark' ? 'index.html' : 'index-light.html';
      const scheme = document.documentElement.dataset.scheme || (theme === 'index.html' ? 'sapphire' : 'petrol');
      body.innerHTML = `
        <div class="kpi-grid pv-kpis">
          <div class="kpi"><span class="k-label">ρ, last 60 sessions</span><span class="k-val">${sgn(s60 && s60.r)}</span><span class="k-sub">95% interval ${sgn(s60 && s60.lo)} to ${sgn(s60 && s60.hi)}</span></div>
          <div class="kpi"><span class="k-label">ρ, last 252 sessions</span><span class="k-val">${sgn(s252 && s252.r)}</span><span class="k-sub">95% interval ${sgn(s252 && s252.lo)} to ${sgn(s252 && s252.hi)}</span></div>
          <div class="kpi"><span class="k-label">Moves with ${esc(lab(A))}</span><span class="k-val">${s60 ? Math.round(s60.r2 * 100) + '%' : '—'}</span><span class="k-sub">of ${esc(lab(B))}'s daily variance (ρ², 60 sessions)</span></div>
          <div class="kpi"><span class="k-label">Hedge ratio β</span><span class="k-val">${s60 ? s60.beta.toFixed(2) : '—'}</span><span class="k-sub">% move in ${esc(lab(B))} per 1% in ${esc(lab(A))} (ρ·σB/σA)</span></div>
        </div>
        <div class="pv-grid">
          <figure class="pv-fig"><figcaption>Daily log returns, last 60 sessions, with the fitted line</figcaption>${s60 ? scatter(ra.slice(-60), rb.slice(-60), s60, A, B) : '<p class="muted">Too few sessions.</p>'}</figure>
          <figure class="pv-fig"><figcaption>Rolling 60-session ρ, last ${days.length} sessions: where the relationship held or broke</figcaption>${rolling(days, roll)}</figure>
        </div>
        <figure class="pv-fig"><figcaption>The same pair as one path in three dimensions (two-pen recorder, last 252 sessions)</figcaption>
          <iframe class="pv-3d" title="Two-pen recorder: ${esc(lab(A))} on the wall, ${esc(lab(B))} on the floor" src="./figures/pair3d/${theme}?a=${encodeURIComponent(A)}&b=${encodeURIComponent(B)}&n=252&scheme=${encodeURIComponent(scheme)}&data=../../data/bars/" loading="lazy"></iframe></figure>
        <p class="muted pv-note">Correlation of daily log returns, not of prices: two price lines can drift together with unrelated daily moves. A 60-session ρ is noisy, so read it with its interval. Bars through ${esc(rd[rd.length - 1])}; sources as in <code>data/bars/</code>. Research, not a recommendation.</p>`;
    } catch (err) {
      body.innerHTML = `<p class="muted">Not available: ${esc(err.message)}.</p>`;
    }
  }
  window.EDPair = { open };
})();
