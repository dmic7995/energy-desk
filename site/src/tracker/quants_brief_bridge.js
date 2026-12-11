/* Attach Tabula quant summaries into website brief views and Breve handoff. */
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

  function renderQuantPanel(quantData) {
    if (!quantData || !Array.isArray(quantData.tickers)) return;
    const target = document.getElementById('quant-brief-output') || document.querySelector('#briefs .ct-card, .ct-card');
    if (!target) return;

    let box = document.getElementById('tabula-quants-panel');
    if (!box) {
      box = document.createElement('section');
      box.id = 'tabula-quants-panel';
      box.className = 'ct-card';
      target.appendChild(box);
    }

    const ic = quantData.cross_sectional_ic || {};
    const rowsHtml = quantData.tickers.slice(0, 25).map((t) => (
      `<tr>
        <td>${t.symbol}</td>
        <td>${t.vol_regime || '—'}</td>
        <td>${t.half_life_days ?? '—'}</td>
        <td>${t.neutrality || '—'}</td>
        <td>${t.momentum_regime || '—'}</td>
        <td>${t.overnight_pct != null ? t.overnight_pct + '%' : '—'} / ${t.intraday_pct != null ? t.intraday_pct + '%' : '—'}</td>
        <td>${t.upper_barrier_pct != null ? t.upper_barrier_pct + '%' : '—'}</td>
      </tr>`
    )).join('');

    box.innerHTML = `
      <h2>Tabula Quant Briefs (10 Modules)</h2>
      <p class="ct-note">Cross-sectional IC (${ic.signal || 'mom_20d'} → ${ic.forward_horizon_days ?? 5}d across ${ic.universe_size ?? 0} symbols): <b>${ic.spearman_ic ?? '—'}</b></p>
      <div class="ct-scroll">
        <table>
          <thead>
            <tr>
              <th>Symbol</th>
              <th>Vol Cluster</th>
              <th>Half-Life (d)</th>
              <th>Factor Check</th>
              <th>Regime Mom</th>
              <th>Overnight / Intraday</th>
              <th>Triple-Barrier Upper</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    `;
  }

  window.addEventListener('DOMContentLoaded', async () => {
    const q = await loadQuants();
    if (q) renderQuantPanel(q);
  });
})();
