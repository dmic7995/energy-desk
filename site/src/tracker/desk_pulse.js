/* I. Today → Desk Pulse. One question: what is unusual right now, and compared to what?
   The tiles are written into the page at build time (pipeline/desk_pulse.py render_html, site/build.py
   inject_desk_pulse), so they paint with the page and push nothing down. This file only makes them work: a
   row opens the tab that holds its detail; a ticker opens Tabula. It also fills the Move-in-σ and 5-year
   percentile columns of the Today and Energy coverage tables from data/markets/stats.json. */
(() => {
  if (window.DeskPulse) return;
  const $ = (s, r = document) => r.querySelector(s);
  const A = () => window.EDApp;

  function jump(path) {
    const [t, s, s2] = String(path || '').split('/');
    if (A() && A().showTab) A().showTab(t, s, s2);
    const w = $('.workspace');
    if (w) scrollTo({ top: Math.max(0, w.offsetTop - 60), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }

  function bind() {
    const host = $('#pulse');
    if (!host || host.dataset.bound) return;
    if (!host.dataset.built) {
      host.innerHTML = '<p class="muted">The desk pulse is written into the page when the site is built (<code>python3 site/build.py</code>).</p>';
      return;
    }
    host.dataset.bound = '1';
    host.querySelectorAll('[data-jump-path]').forEach((b) => b.addEventListener('click', () => jump(b.dataset.jumpPath)));
    host.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => A().openInTabula(b.dataset.openTabula, false)));
  }

  async function fillCoverage() {
    const rows = document.querySelectorAll('#ov-stocks-table tbody tr, #cov-table tbody tr');
    if (!rows.length || !A()) return;
    const st = window.MarketBoard ? await window.MarketBoard.load() : await A().getJSON('./data/markets/stats.json');
    if (!st || !st.series) return;
    const hot = st.unusual_z || 2.5;
    rows.forEach((tr) => {
      const k = (tr.querySelector('[data-open-tabula]') || {}).dataset?.openTabula;
      const s = k && st.series[k];
      const z = tr.querySelector('.ov-z'), p = tr.querySelector('.ov-p');
      if (!s) return;
      if (z && s.z_1d != null) {
        const a = Math.abs(s.z_1d);
        z.innerHTML = `<span class="mb-z${a >= hot ? ' hot' : a >= 1.5 ? ' warm' : ''}">${s.z_1d > 0 ? '▲' : s.z_1d < 0 ? '▼' : ''}${a.toFixed(1)}σ</span>`;
      }
      if (p && s.pctl_5y != null) p.textContent = Math.round(s.pctl_5y * 100) + '%';
    });
  }

  window.DeskPulse = { bind, fillCoverage };
  bind();
})();
