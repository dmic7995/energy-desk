/* Attach Tabula quant summaries—prioritizing Section 01 daily-bar quants—into brief views. */
(() => {
  async function loadQuants() {
    const paths = ['./data/briefs/quants.json', '../exports/breve/quants.json', '../data/briefs/quants.json'];
    for (const p of paths) {
      try {
        const r = await fetch(p, { cache: 'no-cache' });
        if (r.ok) return await r.json();
      } catch (_) {}
    }
    return null;
  }

  function renderSection01(quantData) {
    if (!quantData || !Array.isArray(quantData.tickers)) return;
    const target = document.getElementById('quant-brief-output') || document.querySelector('#briefs .ct-card, .ct-card');
    if (!target) return;

    let box = document.getElementById('tabula-section-01-panel');
    if (!box) {
      box = document.createElement('section');
      box.id = 'tabula-section-01-panel';
      box.className = 'ct-card';
      target.appendChild(box);
    }

    const rowsHtml = quantData.tickers.slice(0, 25).map((t) => {
      const s01 = t.section_01 || {};
      const mom63 = s01.momentum_63d_pct != null ? `${Number(s01.momentum_63d_pct) >= 0 ? '+' : ''}${s01.momentum_63d_pct}%` : '—';
      const sess = (s01.overnight_pct != null && s01.intraday_pct != null)
        ? `${Number(s01.overnight_pct) >= 0 ? '+' : ''}${s01.overnight_pct}% / ${Number(s01.intraday_pct) >= 0 ? '+' : ''}${s01.intraday_pct}%`
        : '—';
      const bullets = Array.isArray(s01.bullets) ? s01.bullets : [];
      return `
        <tr>
          <td><b>${t.symbol}</b></td>
          <td>${s01.as_of || '—'}</td>
          <td>${s01.vol_regime || '—'} (${s01.annualized_vol_pct ?? '—'}%)</td>
          <td>${s01.momentum_regime || '—'} (${mom63})</td>
          <td>${sess}</td>
          <td>${bullets.map((b) => `<div>• ${b}</div>`).join('') || '—'}</td>
        </tr>
      `;
    }).join('');

    box.innerHTML = `
      <h2>Section 1 · Daily-Bar Quant Briefs (Vol Clustering, Regime Momentum, Overnight Effect)</h2>
      <p class="ct-note">Computed from Tabula daily OHLC bars (<code>data/bars/*.csv</code>) for brief insertion; descriptive analytics only, never buy/sell advice.</p>
      <div class="ct-scroll">
        <table>
          <thead>
            <tr>
              <th>Symbol</th>
              <th>As Of</th>
              <th>Vol Clustering</th>
              <th>Regime Momentum</th>
              <th>Overnight / Intraday</th>
              <th>Brief Lines</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    `;
  }

  window.addEventListener('DOMContentLoaded', async () => {
    const q = await loadQuants();
    if (q) renderSection01(q);
  });
})();
