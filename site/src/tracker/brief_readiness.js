/* V. Research → Briefs: how far each coverage name is from a publishable brief (a funnel, dashboard-design).
   Stages come from data/universe/coverage_scorecard.json (pipeline/coverage_scorecard.py): the Q1 2018 history
   floor (CONTRACTS.md §E.1), a deflator on file, a summary, a published brief, and one published in the last
   90 days. Each stage lists the names still short of it, in an accordion that opens to its natural height. */
(() => {
  if (window.BriefReadiness) return;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  async function show() {
    const host = document.getElementById('brief-readiness');
    if (!host || host.dataset.done) return;
    const d = window.EDApp && await window.EDApp.getJSON('./data/universe/coverage_scorecard.json');
    if (!d || !Array.isArray(d.rows) || !d.rows.length) { host.hidden = true; return; }
    host.dataset.done = '1';
    const rows = d.rows.filter((r) => r.group === 'Coverage' || r.group === 'Queue');
    const built = new Date(String(d.generated_at || '').slice(0, 10) || Date.now());
    const fresh = (r) => r.brief && r.brief.published && (built - new Date(r.brief.published)) / 864e5 <= 90;
    const stages = [
      ['History from Q1 2018 complete', (r) => r.history && r.history.state === 'complete', 'Revenue, EPS, OCF and FCF, nominal and adjusted, every quarter since Q1 2018 (or the earliest public quarter, with evidence).'],
      ['Deflator on file', (r) => r.deflator && r.deflator.method && r.deflator.method !== 'none', 'An industry-matched PPI or CPI series, tested for circularity (brief-reconciliation).'],
      ['Summary built', (r) => r.brief && r.brief.summary, 'The per-ticker summary the article may cite (brief-dossier chain).'],
      ['Brief published', (r) => r.brief && r.brief.published, 'A Mensura brief in data/briefs/html/.'],
      ['Published in the last 90 days', fresh, 'Counted from the scorecard build date.'],
    ];
    const n = rows.length;
    host.innerHTML = `<article class="card br-card"><div class="card-head"><h2>✠ Brief Readiness — ${n} Coverage and Queue Names</h2>
        <button type="button" class="btn-link" data-go="scorecard">Open the Research Scorecard →</button></div>
      <p class="muted">How many names have cleared each stage before a brief can cite real figures. Select a stage to see the names still short of it. Source: <code>data/universe/coverage_scorecard.json</code>, built ${esc(String(d.generated_at || '').slice(0, 10))}.</p>
      <div class="br-stages">${stages.map(([label, ok, why], i) => {
        const pass = rows.filter(ok), short = rows.filter((r) => !ok(r)), share = n ? pass.length / n : 0;
        return `<details class="br-stage"${i === 0 && short.length ? ' open' : ''}><summary>
            <span class="br-label">${esc(label)}</span><span class="br-n">${pass.length} of ${n}</span>
            <span class="br-bar" role="img" aria-label="${Math.round(share * 100)}% of names"><i style="width:${(share * 100).toFixed(1)}%"></i></span></summary>
          <p class="muted">${esc(why)}</p>
          <p class="br-short">${short.length ? 'Still short: ' + short.map((r) => `<button type="button" class="tk-btn" data-tk="${esc(r.ticker)}">${esc(r.ticker)}</button>`).join(' ') : 'Every name has cleared this stage.'}</p></details>`;
      }).join('')}</div></article>`;
    host.querySelector('[data-go="scorecard"]').addEventListener('click', () => window.EDApp.showTab('coverage', 'scorecard'));
    host.querySelectorAll('[data-tk]').forEach((b) => b.addEventListener('click', () => {
      const i = document.getElementById('briefs-search');
      if (i) { i.value = b.dataset.tk; i.dispatchEvent(new Event('input')); i.focus(); }
    }));
  }
  window.BriefReadiness = { show };
})();
