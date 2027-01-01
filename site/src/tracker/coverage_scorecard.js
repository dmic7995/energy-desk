/* Coverage → Research Scorecard: one line per coverage ticker, every cell with its detail on demand (EDPop).
   Data: data/universe/coverage_scorecard.json, built at publish time by pipeline/coverage_scorecard.py. */
(() => {
  let DOC = null, sortKey = 'priority', sortDir = 1, filt = '';
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const pct = (v, d = 1) => (v == null ? '—' : `${v >= 0 ? '+' : '−'}${Math.abs(v * 100).toFixed(d)}%`);
  const num = (v, d = 2) => (v == null ? '—' : Number(v).toLocaleString('en-US', { maximumFractionDigits: d }));
  const FIELD = { revenue: 'Revenue', eps_diluted: 'Diluted EPS', operating_cash_flow: 'Operating cash flow', fcf: 'Free cash flow' };
  const FACT = { mom_12_1: '12-1 momentum', rev_1m: '1-month reversal', low_vol: 'Low volatility', oil_beta: 'Oil beta', near_high: 'Near 52-week high', liquidity: 'Traded value' };

  async function load() {
    for (const u of ['./data/universe/coverage_scorecard.json', '../data/universe/coverage_scorecard.json']) {
      try { const r = await fetch(u, { cache: 'no-store' }); if (r.ok) return await r.json(); } catch (_) { /* next */ }
    }
    return null;
  }

  function histChip(h) {
    const cls = h.state === 'complete' ? 'sc-ok' : h.state === 'gaps' ? 'sc-warn' : 'sc-bad';
    const txt = h.state === 'complete' ? 'full' : h.state === 'gaps' ? `${h.missing_total} gaps` : h.state === 'none' ? 'none' : 'no file';
    return `<span class="sc-chip ${cls}">${esc(txt)}</span>`;
  }
  function bar(p) { return p == null ? '<span class="muted">—</span>' : `<span class="sc-pct" aria-hidden="true"><i style="left:calc(${p}% - 1px)"></i></span> <span class="sc-num">${p}</span>`; }
  function winChip(b) {
    if (!b || !b.status) return '<span class="muted">—</span>';
    const s = String(b.status);
    const cls = /blackout/.test(s) ? 'sc-warn' : /open/.test(s) ? 'sc-ok' : '';
    return `<span class="sc-chip ${cls}">${esc(s.replace(' (estimated)', '*'))}</span>`;
  }

  const COLS = [
    ['ticker', 'Ticker', (r) => r.ticker, (r) => `<strong>${esc(r.ticker)}</strong>`],
    ['sector', 'Sector', (r) => r.sector || '', (r) => esc(r.sector || '—')],
    ['history', 'History', (r) => r.history.missing_total ?? 999, (r) => histChip(r.history)],
    ['deflator', 'Deflator', (r) => r.deflator.r2 ?? -1, (r) => esc(r.deflator.series ? r.deflator.series.replace('CUSTOM_FIT_', 'fit·') : 'default')],
    ['window', 'Buyback window', (r) => (r.buyback && r.buyback.blackout_end) || 'z', (r) => winChip(r.buyback)],
    ['ret_12m', '12M', (r) => r.market?.ret_12m?.value ?? -9, (r) => `<span class="sc-num">${pct(r.market?.ret_12m?.value, 0)}</span>`],
    ['mom', 'Momentum pct', (r) => r.market?.mom_12_1?.pct ?? -1, (r) => bar(r.market?.mom_12_1?.pct)],
    ['vol', 'Volatility pct', (r) => r.market?.vol_60?.pct ?? -1, (r) => bar(r.market?.vol_60?.pct)],
    ['beta', 'Oil beta', (r) => r.market?.beta_wti?.value ?? -9, (r) => `<span class="sc-num">${num(r.market?.beta_wti?.value)}</span>`],
    ['dd', 'From 52w high', (r) => r.market?.dd_52w?.value ?? -9, (r) => `<span class="sc-num">${pct(r.market?.dd_52w?.value, 0)}</span>`],
    ['brief', 'Brief', (r) => (r.brief.published || ''), (r) => (r.brief.published ? `<span class="sc-chip sc-ok">${esc(r.brief.published)}</span>` : r.brief.summary ? '<span class="sc-chip">dossier</span>' : '<span class="muted">—</span>')],
  ];

  // the detail behind each cell
  function detail(r, key) {
    const h = r.history, d = r.deflator, b = r.buyback, m = r.market || {};
    const src = (DOC && DOC.sources) || {};
    switch (key) {
      case 'ticker': return { title: `${r.ticker} — ${r.name || ''}`, rows: [['Group', r.group], ['Sector', r.sector], ['Priority', r.priority], ['Universe data as of', r.market_as_of]], text: r.market_note };
      case 'history': return { title: `${r.ticker}: history from ${h.floor || 'Q1 2018'}`,
        text: h.state === 'complete' ? 'Revenue, diluted EPS, operating cash flow and FCF are present for every quarter from the floor.' : h.state === 'no file' ? 'No quarterly history file yet.' : 'Quarters still missing, by field:',
        rows: [...Object.entries(h.missing || {}).map(([f, n]) => [FIELD[f] || f, n === 'all' ? 'all quarters' : `${n} quarters`]), ['Latest quarter', h.end], ['Floor evidence', h.floor_basis],
          ...Object.entries(h.workbook_missing || {}).map(([f, n]) => [`Workbook: ${FIELD[f] || f}`, `${n} quarters`])],
        method: 'check_history_2018.py compares every quarter from Q1 2018 (or the first public quarter, with evidence) with the history file and the reconciliation workbook.', source: src.history };
      case 'deflator': return { title: `${r.ticker}: deflator`, text: d.why || (d.series ? null : 'No fitted choice: the workbook uses the subsector index.'),
        rows: [['Method', d.method], ['Series', d.series], ['R² (revenue on price changes)', d.r2], ['Quarters fitted', d.n_obs],
          ...(d.holdout ? [['Out-of-sample R², fitted', d.holdout.fit], ['Out-of-sample R², generic', d.holdout.generic]] : []), ...(d.flags || []).map((f) => ['Flag', f])],
        method: 'deflator_fit.py scores the company\u2019s own output-price indices; a fitted mix must beat the generic index by 0.10 R² and win out of sample.', source: src.deflator };
      case 'window': return b ? { title: `${r.ticker}: buyback window`, text: `Today: ${b.status}.`,
        rows: [['Quarter end', b.period_end], ['Blackout', b.blackout_start && `${b.blackout_start} to ${b.blackout_end}`], ['Next release', b.release && `${b.release} (${b.release_label})`],
          ['Trailing 12-month buybacks', b.trailing_bn != null ? `$${num(b.trailing_bn)} bn to ${b.trailing_through}` : null], ['Buyback yield', b.yield_pct != null ? `${num(b.yield_pct)}%` : null], ['Market cap', b.market_cap_bn != null ? `$${num(b.market_cap_bn, 1)} bn` : null]],
        method: b.release_rule ? `Release estimated as ${b.release_rule}. Blackout assumed from 14 days before quarter end until it reopens two business days after the release (the rule in pipeline/liquidity/buybacks.py); an estimate, labelled so.` : null, source: src.buyback }
        : { title: `${r.ticker}: buyback window`, text: 'Not in the buyback list (it covers US filers of 10-Qs).' };
      default: {
        const mk = (c, label, f) => (m[c] ? [label, `${f(m[c].value)} (${m[c].pct ?? '—'} pct)`] : null);
        return { title: `${r.ticker}: market and factors`, text: r.market_note,
          rows: [mk('ret_1m', '1-month return', (v) => pct(v)), mk('ret_3m', '3-month return', (v) => pct(v)), mk('ret_12m', '12-month return', (v) => pct(v)), mk('mom_12_1', '12-1 momentum', (v) => pct(v)),
            mk('vol_60', '60-day volatility', (v) => pct(v, 0)), mk('dd_52w', 'From 52-week high', (v) => pct(v)), mk('beta_wti', 'Beta to WTI', (v) => num(v)), mk('beta_xle', 'Beta to XLE', (v) => num(v)),
            mk('adv_20', 'Traded value / day', (v) => `$${num(v / 1e6, 1)} mn`), ...Object.entries(r.factors || {}).map(([f, p]) => [`Factor rank: ${FACT[f] || f}`, p != null ? `${p} pct` : null])].filter(Boolean),
          method: 'Percentiles rank the stock within the US-listed energy universe (0 lowest, 100 highest). Factor ranks are this week\u2019s signal percentiles from the factor study; see Universe → Factor Research for whether each signal has predicted returns.',
          source: `${src.market}; ${src.factors}` };
      }
    }
  }

  function render() {
    const host = document.querySelector('#cov-scorecard .cov-sc-body');
    if (!host) return;
    if (!DOC) { host.innerHTML = '<p class="muted">The scorecard is built when the site is published.</p>'; return; }
    const rows = DOC.rows.filter((r) => !filt || (r.ticker + ' ' + (r.name || '') + ' ' + (r.sector || '')).toLowerCase().includes(filt))
      .sort((a, b) => {
        const f = sortKey === 'priority' ? (r) => r.priority ?? 999 : (COLS.find((c) => c[0] === sortKey) || COLS[0])[2];
        const x = f(a), y = f(b);
        return (x > y ? 1 : x < y ? -1 : 0) * sortDir;
      });
    const counts = DOC.rows.reduce((o, r) => { o[r.history.state] = (o[r.history.state] || 0) + 1; return o; }, {});
    host.innerHTML = `<div class="cov-sc-tools"><input type="search" class="cov-sc-q" placeholder="Filter ticker, company or sector…" aria-label="Filter the scorecard" value="${esc(filt)}">
      <span class="muted">${DOC.n} tickers · history complete ${counts.complete || 0}, with gaps ${counts.gaps || 0}, none ${(counts.none || 0) + (counts['no file'] || 0)} · universe as of ${esc(DOC.universe_as_of || '—')}${DOC.factors_as_of ? ` · factors as of ${esc(DOC.factors_as_of)}` : ''} · * estimated</span></div>
      <div class="table-wrap"><table class="cov-sc"><thead><tr>${COLS.map(([k, label]) => `<th scope="col" class="sortable" data-k="${k}" tabindex="0" aria-sort="${sortKey === k ? (sortDir > 0 ? 'ascending' : 'descending') : 'none'}">${label}</th>`).join('')}</tr></thead>
      <tbody>${rows.map((r, i) => `<tr data-i="${i}">${COLS.map(([k, , , cell]) => `<td data-k="${k}"><span class="sc-cell">${cell(r)}</span></td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    host.querySelectorAll('tbody tr').forEach((tr) => {
      const r = rows[+tr.dataset.i];
      tr.querySelectorAll('td').forEach((td) => {
        const k = td.dataset.k;
        const target = td.firstElementChild;
        if (window.EDPop) window.EDPop.attach(target, () => detail(r, k));
      });
    });
    host.querySelectorAll('th.sortable').forEach((th) => {
      const go = () => { const k = th.dataset.k; if (sortKey === k) sortDir = -sortDir; else { sortKey = k; sortDir = 1; } render(); };
      th.addEventListener('click', go);
      th.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
    });
    const q = host.querySelector('.cov-sc-q');
    q.addEventListener('input', () => { filt = q.value.trim().toLowerCase(); const pos = q.selectionStart; render(); const nq = host.querySelector('.cov-sc-q'); nq.focus(); nq.setSelectionRange(pos, pos); });
  }

  window.CoverageScorecard = {
    async show() { if (!DOC) DOC = await load(); render(); },
  };
})();
