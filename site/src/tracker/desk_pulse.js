/* I. Today → Desk Pulse (data/desk/pulse.json, pipeline/desk_pulse.py).
   One question: what is unusual right now, and compared to what? Each tile is its value, its baseline, a tone
   word (never colour alone), its as-of date and the tab that holds the detail; the whole tile opens that tab.
   Problems carry the warm hue where they appear (dashboard-design: attention lives on the data). Also fills
   the Move-in-σ and 5-year percentile columns of the Today coverage table from data/markets/stats.json. */
(() => {
  if (window.DeskPulse) return;
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const A = () => window.EDApp;
  const GROUPS = [   // rows of four, so a row is never half empty
    ['Money & rates', ['funding', 'buffer', 'drain', 'curve']],
    ['Risk & cross-asset', ['ovx', 'vix', 'unusual', 'lead']],
    ['Energy', ['crude_commercial', 'natural_gas_working', 'crack', 'breadth']],
  ];
  const TONE = { alert: 'Outside its band', watch: 'Near a band', calm: 'Inside its band', none: '' };

  function jump(path) {
    const [t, s, s2] = String(path || '').split('/');
    if (A() && A().showTab) A().showTab(t, s, s2);
    const w = $('.workspace');
    if (w) scrollTo({ top: Math.max(0, w.offsetTop - 60), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }

  function tile(t) {
    const bar = t.pctl != null ? `<span class="pl-bar" role="img" aria-label="${Math.round(t.pctl * 100)}th percentile"><i style="left:${(t.pctl * 100).toFixed(1)}%"></i></span>` : '';
    const stale = t.stale ? '<span class="pl-stale">stale</span>' : '';
    const tone = TONE[t.tone] ? `<span class="pl-tone">${TONE[t.tone]}</span>` : '';
    return `<button type="button" class="pulse-tile tone-${esc(t.tone)}${t.missing ? ' is-missing' : ''}" data-jump-path="${esc(t.jump)}" aria-label="${esc(t.label)}: ${esc(t.value)}. ${esc(t.sub)}. ${TONE[t.tone] || ''}. Opens ${esc(t.jump)}">
      <span class="pl-head"><span class="pl-label">${esc(t.label)}</span>${tone}</span>
      <span class="pl-val${/\d/.test(String(t.value)) ? '' : ' is-word'}">${esc(t.value)}</span>
      <span class="pl-sub">${esc(t.sub)}</span>
      ${bar}
      <span class="pl-foot"><span>${t.as_of ? 'as of ' + esc(String(t.as_of).slice(0, 10)) : 'no date'}</span>${stale}</span>
    </button>`;
  }

  function unusualList(t) {
    const items = (t && t.items) || [];
    if (!items.length) return '';
    return `<div class="pl-unusual"><h3>Unusual moves on the last bar</h3><ul>${items.map((x) => `
      <li><button type="button" class="tk-btn" data-open-tabula="${esc(x.key)}">${esc(x.key.replace(/^S_/, ''))}</button>
        <span class="mb-z hot">${x.z > 0 ? '▲' : '▼'}${Math.abs(x.z).toFixed(1)}σ</span>
        <span class="num">${x.move > 0 ? '+' : x.move < 0 ? '\u2212' : ''}${Math.abs(x.move).toFixed(x.unit === 'bp' ? 1 : 2)}${x.unit === 'bp' ? ' bp' : '%'}</span></li>`).join('')}</ul>
      <button type="button" class="btn-link" data-jump-path="markets/board">All series on the Board →</button></div>`;
  }

  async function render() {
    const host = $('#pulse');
    if (!host || !A()) return;
    const d = await A().getJSON('./data/desk/pulse.json');
    if (!d || !Array.isArray(d.tiles)) { host.innerHTML = '<p class="muted">The desk pulse is not built yet (<code>pipeline/desk_pulse.py</code>).</p>'; return; }
    const by = Object.fromEntries(d.tiles.map((t) => [t.id, t]));
    const c = d.counts || {};
    $('#pulse-meta').innerHTML = `<span class="pl-count tone-alert">${c.alert || 0} outside band</span><span class="pl-count tone-watch">${c.watch || 0} near a band</span><span class="muted">built ${esc(String(d.generated_at).slice(0, 16).replace('T', ' '))} UTC</span>`;
    host.innerHTML = GROUPS.map(([name, ids]) => {
      const ts = ids.map((i) => by[i]).filter(Boolean);
      return ts.length ? `<section class="pl-group" aria-label="${esc(name)}"><h3 class="pl-gname">${esc(name)}</h3><div class="pl-grid">${ts.map(tile).join('')}</div></section>` : '';
    }).join('') + unusualList(by.unusual);
    host.querySelectorAll('[data-jump-path]').forEach((b) => b.addEventListener('click', () => jump(b.dataset.jumpPath)));
    host.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => A().openInTabula(b.dataset.openTabula, false)));
    fillCoverage();
  }

  async function fillCoverage() {
    const rows = document.querySelectorAll('#ov-stocks-table tbody tr');
    if (!rows.length) return;
    const st = window.MarketBoard ? await window.MarketBoard.load() : await A().getJSON('./data/markets/stats.json');
    if (!st || !st.series) return;
    rows.forEach((tr) => {
      const k = (tr.querySelector('[data-open-tabula]') || {}).dataset?.openTabula;
      const s = k && st.series[k];
      const z = tr.querySelector('.ov-z'), p = tr.querySelector('.ov-p');
      if (!s) return;
      if (z && s.z_1d != null) { const a = Math.abs(s.z_1d); z.innerHTML = `<span class="mb-z${a >= (st.unusual_z || 2.5) ? ' hot' : a >= 1.5 ? ' warm' : ''}">${s.z_1d > 0 ? '▲' : s.z_1d < 0 ? '▼' : ''}${a.toFixed(1)}σ</span>`; }
      if (p && s.pctl_5y != null) p.textContent = Math.round(s.pctl_5y * 100) + '%';
    });
  }

  window.DeskPulse = { render, fillCoverage };
  render();
})();
