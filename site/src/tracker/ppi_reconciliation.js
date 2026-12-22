/* Energy Desk — Autonomous PPI Reconciliation & Real Earnings Collation
   Reads data/briefs/ppi_reconciliation.json (collated from data/stocks.json,
   data/briefs/quarterly/*.json, data/briefs/deflators/*.json, and macro_deflators.json).
   Follows DESIGN.md tokens, tabular-nums, and chart standard. */
(() => {
  'use strict';
  const HOST_ID = 'ppi-reconciliation';
  const URLS = ['./data/briefs/ppi_reconciliation.json', '../data/briefs/ppi_reconciliation.json'];

  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'class') n.className = v;
      else if (k === 'text') n.textContent = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else if (v !== false && v != null) n.setAttribute(k, v === true ? '' : v);
    }
    kids.flat().forEach((k) => k != null && n.appendChild(typeof k === 'string' ? document.createTextNode(k) : k));
    return n;
  };

  function cssVar(name, fallback) {
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v || fallback;
  }

  async function loadData() {
    for (const u of URLS) {
      try {
        const r = await fetch(u, { cache: 'no-cache' });
        if (r.ok) return await r.json();
      } catch (_) {}
    }
    return null;
  }

  function injectStyle() {
    if (document.getElementById('ppi-rec-style')) return;
    const css = `
#${HOST_ID} .ppi-ctl{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;margin-bottom:12px}
#${HOST_ID} .ppi-ctl label{display:inline-flex;align-items:center;gap:5px;font-size:12px;color:var(--muted)}
#${HOST_ID} .ppi-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:10px;margin-bottom:12px}
#${HOST_ID} .ppi-kpi{border:1px solid var(--line);border-top:2px solid var(--rule);border-radius:var(--radius-sm,2px);padding:8px 10px;background:var(--surface)}
#${HOST_ID} .ppi-kpi b{display:block;font:600 17px/1.25 var(--mono);font-variant-numeric:tabular-nums;color:var(--ink);margin:2px 0}
#${HOST_ID} .ppi-kpi small{display:block;font-size:11px;color:var(--muted)}
#${HOST_ID} .ppi-chart-box{position:relative;height:340px;padding:8px;border:1px solid var(--line);border-radius:var(--radius-sm,2px);background:var(--surface);margin-bottom:10px}
#${HOST_ID} .ppi-chart-title{font:600 14px/1.3 var(--sc);color:var(--ink);margin:0 0 6px}
#${HOST_ID} .ppi-table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:var(--radius-sm,2px);max-height:420px}
#${HOST_ID} table{width:100%;border-collapse:collapse;font-size:12.5px}
#${HOST_ID} th{position:sticky;top:0;background:var(--surface-alt);color:var(--ink);font:600 11px/1.2 var(--sc);letter-spacing:.03em;padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
#${HOST_ID} td{padding:6px 9px;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums;white-space:nowrap}
#${HOST_ID} th.num, #${HOST_ID} td.num{text-align:right;font-family:var(--mono);font-size:12px}
#${HOST_ID} .up{color:var(--data-up,var(--ok))}
#${HOST_ID} .dn{color:var(--data-down,var(--bad))}
#${HOST_ID} .ppi-foot{font-size:11px;color:var(--muted);margin:6px 0 12px}
`;
    document.head.appendChild(el('style', { id: 'ppi-rec-style', text: css }));
  }

  const METRICS = {
    eps: { label: 'Diluted EPS ($/sh)', nomKey: 'eps_nom', unit: '$/sh', dec: 2 },
    rev: { label: 'Revenue ($mm)', nomKey: 'rev_nom', unit: '$mm', dec: 1 },
    ocf: { label: 'Operating Cash Flow ($mm)', nomKey: 'ocf_nom', unit: '$mm', dec: 1 },
    fcf: { label: 'Free Cash Flow ($mm)', nomKey: 'fcf_nom', unit: '$mm', dec: 1 },
  };

  function fmt(v, d = 2) {
    if (v == null || !isFinite(v)) return '—';
    return Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
  }

  function fmtDelta(nom, real) {
    if (nom == null || real == null || !isFinite(nom) || !isFinite(real) || nom === 0) return el('span', { class: 'muted', text: '—' });
    const pct = ((real - nom) / Math.abs(nom)) * 100;
    const sign = pct >= 0 ? '+' : '−';
    return el('span', { class: pct >= 0 ? 'up' : 'dn', text: `${sign}${Math.abs(pct).toFixed(1)}%` });
  }

  function computeRows(rec, metricKey, deflMode, baseMode) {
    const m = METRICS[metricKey];
    const idxKey = deflMode === 'cpi' ? 'cpi_idx' : 'ppi_idx';
    const qs = rec.quarters || [];
    const validIdx = qs.filter((q) => q[idxKey] != null && q[idxKey] > 0);
    let baseQ = null;
    if (baseMode === '2018Q1') {
      baseQ = validIdx.find((q) => q.qkey >= '2018Q1') || validIdx[0] || null;
    } else if (baseMode === 'latest') {
      baseQ = validIdx[validIdx.length - 1] || null;
    } else {
      baseQ = validIdx.find((q) => q.qkey === baseMode) || validIdx[validIdx.length - 1] || null;
    }
    const baseIdx = baseQ ? baseQ[idxKey] : null;
    const rows = qs.map((q) => {
      const nom = q[m.nomKey];
      const ppiF = baseQ && q.ppi_idx && baseQ.ppi_idx ? baseQ.ppi_idx / q.ppi_idx : null;
      const cpiF = baseQ && q.cpi_idx && baseQ.cpi_idx ? baseQ.cpi_idx / q.cpi_idx : null;
      const activeF = deflMode === 'cpi' ? cpiF : ppiF;
      const real = nom != null && activeF != null ? nom * activeF : null;
      const ppiReal = nom != null && ppiF != null ? nom * ppiF : null;
      const cpiReal = nom != null && cpiF != null ? nom * cpiF : null;
      return { ...q, nom, real, ppiReal, cpiReal, factor: activeF };
    });
    return { rows, baseQ, baseIdx, metric: m };
  }

  async function init() {
    const host = document.getElementById(HOST_ID);
    if (!host || host.dataset.ready) return;
    host.dataset.ready = '1';
    injectStyle();
    const doc = await loadData();
    if (!doc || !doc.tickers || !doc.tickers.length) {
      host.replaceChildren(el('p', { class: 'muted', text: 'No collated PPI reconciliation data available. Run pipeline/collate_ppi_recon.py.' }));
      return;
    }

    const S = {
      ticker: doc.records.PSX ? 'PSX' : doc.tickers[0],
      metric: 'eps',
      deflator: 'ppi',
      base: 'latest',
      view: 'single', // 'single' | 'all'
    };
    let chart = null;

    const tkSel = el('select', { 'aria-label': 'Database stock' });
    const covGrp = el('optgroup', { label: 'Coverage' });
    const qGrp = el('optgroup', { label: 'Queue / Other' });
    for (const tk of doc.tickers) {
      const rec = doc.records[tk];
      const opt = el('option', { value: tk, selected: tk === S.ticker, text: `${tk} — ${rec.company_name} (${rec.ppi_series})` });
      if (rec.group === 'Coverage') covGrp.appendChild(opt);
      else qGrp.appendChild(opt);
    }
    if (covGrp.children.length) tkSel.appendChild(covGrp);
    if (qGrp.children.length) tkSel.appendChild(qGrp);
    tkSel.addEventListener('change', () => { S.ticker = tkSel.value; render(); });

    const metSel = el('select', { 'aria-label': 'Financial metric' });
    for (const [k, m] of Object.entries(METRICS)) {
      metSel.appendChild(el('option', { value: k, selected: k === S.metric, text: m.label }));
    }
    metSel.addEventListener('change', () => { S.metric = metSel.value; render(); });

    const defSel = el('select', { 'aria-label': 'Deflator index' },
      el('option', { value: 'ppi', selected: true, text: 'Industry PPI (Matched)' }),
      el('option', { value: 'cpi', text: 'CPI-U (Purchasing Power)' }));
    defSel.addEventListener('change', () => { S.deflator = defSel.value; render(); });

    const baseSel = el('select', { 'aria-label': 'Base quarter' },
      el('option', { value: 'latest', selected: true, text: 'Latest Common Quarter' }),
      el('option', { value: '2018Q1', text: '2018Q1 (Floor Base)' }));
    baseSel.addEventListener('change', () => { S.base = baseSel.value; render(); });

    const viewBtn = el('button', { type: 'button', class: 'btn-ghost', text: 'All Database Stocks (60)', onclick: () => {
      S.view = S.view === 'single' ? 'all' : 'single';
      viewBtn.textContent = S.view === 'single' ? `All Database Stocks (${doc.tickers.length})` : 'Single Stock Detail';
      render();
    } });

    const csvBtn = el('button', { type: 'button', class: 'btn-sm', text: 'Export CSV', onclick: () => exportCSV(doc, S) });

    const ctl = el('div', { class: 'ppi-ctl' },
      el('label', {}, 'Stock ', tkSel),
      el('label', {}, 'Metric ', metSel),
      el('label', {}, 'Deflator ', defSel),
      el('label', {}, 'Base ', baseSel),
      viewBtn,
      csvBtn);

    const kpiBox = el('div', { class: 'ppi-kpis' });
    const titleEl = el('h3', { class: 'ppi-chart-title' });
    const chartBox = el('div', { class: 'ppi-chart-box' }, el('canvas', { 'aria-label': 'Nominal vs Inflation-Adjusted Earnings Chart' }));
    const footEl = el('p', { class: 'ppi-foot' });
    const tableWrap = el('div', { class: 'ppi-table-wrap' });

    host.replaceChildren(ctl, kpiBox, titleEl, chartBox, tableWrap, footEl);

    function exportCSV(d, st) {
      const lines = [];
      if (st.view === 'all') {
        lines.push('ticker,company,group,subsector,ppi_series,window,latest_q,nom_eps,ppi_real_eps,nom_rev_mm,ppi_real_rev_mm');
        for (const tk of d.tickers) {
          const rec = d.records[tk];
          const eRes = computeRows(rec, 'eps', st.deflator, st.base);
          const rRes = computeRows(rec, 'rev', st.deflator, st.base);
          const le = eRes.rows[eRes.rows.length - 1] || {};
          const lr = rRes.rows[rRes.rows.length - 1] || {};
          lines.push([tk, `"${rec.company_name}"`, rec.group, `"${rec.subsector}"`, rec.ppi_series, `${rec.start_q}-${rec.end_q}`, le.qkey || '', le.nom ?? '', le.ppiReal != null ? le.ppiReal.toFixed(4) : '', lr.nom ?? '', lr.ppiReal != null ? lr.ppiReal.toFixed(2) : ''].join(','));
        }
      } else {
        const rec = d.records[st.ticker];
        const res = computeRows(rec, st.metric, st.deflator, st.base);
        lines.push(`# ${rec.ticker} (${rec.company_name}) — ${res.metric.label}; PPI=${rec.ppi_series}; Base=${res.baseQ ? res.baseQ.qkey : ''}`);
        lines.push('quarter,period_end,nominal,ppi_index,ppi_adjusted,cpi_index,cpi_adjusted,source');
        for (const r of res.rows) {
          lines.push([r.qkey, r.end, r.nom ?? '', r.ppi_idx ?? '', r.ppiReal != null ? r.ppiReal.toFixed(4) : '', r.cpi_idx ?? '', r.cpiReal != null ? r.cpiReal.toFixed(4) : '', `"${r.source}"`].join(','));
        }
      }
      const a = el('a', { href: URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' })), download: st.view === 'all' ? 'energy-desk-ppi-database.csv' : `${st.ticker}-ppi-reconciliation.csv` });
      document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
    }

    async function render() {
      const rec = doc.records[S.ticker];
      if (!rec) return;
      if (S.view === 'all') {
        titleEl.hidden = true;
        chartBox.hidden = true;
        kpiBox.replaceChildren(
          el('div', { class: 'ppi-kpi' }, el('small', { text: 'Database Stocks Collated' }), el('b', { text: String(doc.tickers.length) }), el('small', { text: `${doc.missing_quarterly.length} missing quarterly filings` })),
          el('div', { class: 'ppi-kpi' }, el('small', { text: 'Active Deflator' }), el('b', { text: S.deflator === 'cpi' ? 'CPI-U' : 'Industry PPI' }), el('small', { text: `Base: ${S.base === '2018Q1' ? '2018Q1' : 'Latest Quarter'}` }))
        );
        const rows = doc.tickers.map((tk) => {
          const r = doc.records[tk];
          const eRes = computeRows(r, 'eps', S.deflator, S.base);
          const rRes = computeRows(r, 'rev', S.deflator, S.base);
          const le = [...eRes.rows].reverse().find((x) => x.nom != null) || {};
          const lr = [...rRes.rows].reverse().find((x) => x.nom != null) || {};
          const tr = el('tr', {},
            el('td', {}, el('button', { type: 'button', class: 'tk-btn', text: tk, onclick: () => { S.ticker = tk; tkSel.value = tk; S.view = 'single'; viewBtn.textContent = `All Database Stocks (${doc.tickers.length})`; render(); } })),
            el('td', { text: r.company_name }),
            el('td', { text: r.group }),
            el('td', { text: r.ppi_series }),
            el('td', { text: `${r.start_q}–${r.end_q}` }),
            el('td', { class: 'num', text: le.nom != null ? '$' + fmt(le.nom, 2) : '—' }),
            el('td', { class: 'num', text: le.real != null ? '$' + fmt(le.real, 2) : '—' }),
            el('td', { class: 'num', text: lr.nom != null ? '$' + fmt(lr.nom, 1) : '—' }),
            el('td', { class: 'num', text: lr.real != null ? '$' + fmt(lr.real, 1) : '—' })
          );
          return tr;
        });
        tableWrap.replaceChildren(el('table', {},
          el('thead', {}, el('tr', {},
            el('th', { text: 'Ticker' }), el('th', { text: 'Company' }), el('th', { text: 'Group' }), el('th', { text: 'PPI Series' }), el('th', { text: 'Window' }),
            el('th', { class: 'num', text: 'Nom EPS' }), el('th', { class: 'num', text: 'Real EPS' }), el('th', { class: 'num', text: 'Nom Rev ($mm)' }), el('th', { class: 'num', text: 'Real Rev ($mm)' })
          )),
          el('tbody', {}, rows)
        ));
        footEl.textContent = `Sources: data/stocks.json, data/briefs/quarterly/*.json, data/fincept/macro_deflators.json · Collated ${doc.generated_at.slice(0, 10)}.`;
        return;
      }

      titleEl.hidden = false;
      chartBox.hidden = false;
      const { rows, baseQ, metric } = computeRows(rec, S.metric, S.deflator, S.base);
      const valid = rows.filter((r) => r.nom != null);
      const latest = valid[valid.length - 1] || {};
      const first = valid[0] || {};
      const deflLabel = S.deflator === 'cpi' ? 'CPIAUCSL (CPI-U)' : `${rec.ppi_series} (${rec.ppi_name})`;
      const baseTag = baseQ ? baseQ.qkey : 'N/A';

      kpiBox.replaceChildren(
        el('div', { class: 'ppi-kpi' }, el('small', { text: `Latest Nominal (${latest.qkey || '—'})` }), el('b', { text: latest.nom != null ? `${fmt(latest.nom, metric.dec)} ${metric.unit}` : '—' }), el('small', { text: rec.subsector || rec.group })),
        el('div', { class: 'ppi-kpi' }, el('small', { text: `Latest Real (Base ${baseTag})` }), el('b', { text: latest.real != null ? `${fmt(latest.real, metric.dec)} ${metric.unit}` : '—' }), el('small', {}, 'vs Nominal: ', fmtDelta(latest.nom, latest.real))),
        el('div', { class: 'ppi-kpi' }, el('small', { text: 'Matched Deflator' }), el('b', { text: S.deflator === 'cpi' ? 'CPIAUCSL' : rec.ppi_series }), el('small', { text: rec.ppi_name })),
        el('div', { class: 'ppi-kpi' }, el('small', { text: 'Quarterly History' }), el('b', { text: `${valid.length} Qs` }), el('small', { text: `${first.qkey || '—'} → ${latest.qkey || '—'}` }))
      );

      titleEl.textContent = `${rec.ticker} ${metric.label}: Nominal ${fmt(latest.nom, metric.dec)} vs Real ${fmt(latest.real, metric.dec)} (Base ${baseTag})`;

      if (chart) chart.destroy();
      await new Promise((r) => setTimeout(r, 0));
      const mutedCol = cssVar('--muted', '#5A4E3E');
      const accentCol = cssVar('--accent', '#A11A1E');
      chart = new window.Chart(chartBox.querySelector('canvas'), {
        type: 'bar',
        data: {
          labels: valid.map((r) => r.qkey),
          datasets: [
            { label: `Nominal (${metric.unit})`, data: valid.map((r) => r.nom), backgroundColor: mutedCol + '66', borderColor: mutedCol, borderWidth: 1 },
            { label: `Real, ${S.deflator.toUpperCase()}-Adj (Base ${baseTag})`, data: valid.map((r) => r.real), type: 'line', borderColor: accentCol, backgroundColor: accentCol, borderWidth: 2, pointRadius: 2.5, tension: 0.15 },
          ],
        },
        options: {
          animation: false,
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          scales: {
            x: { ticks: { maxTicksLimit: 14, autoSkip: true } },
            y: { title: { display: true, text: metric.unit } },
          },
          plugins: { legend: { labels: { boxWidth: 12 } } },
        },
      });

      const tRows = [...valid].reverse().map((r) => el('tr', {},
        el('td', { text: r.qkey }),
        el('td', { text: r.end }),
        el('td', { class: 'num', text: fmt(r.nom, metric.dec) }),
        el('td', { class: 'num', text: r.ppi_idx != null ? fmt(r.ppi_idx, 1) : '—' }),
        el('td', { class: 'num', text: r.ppiReal != null ? fmt(r.ppiReal, metric.dec) : '—' }),
        el('td', { class: 'num', text: r.cpiReal != null ? fmt(r.cpiReal, metric.dec) : '—' }),
        el('td', { class: 'num' }, fmtDelta(r.nom, r.real)),
        el('td', { text: r.source })
      ));
      tableWrap.replaceChildren(el('table', {},
        el('thead', {}, el('tr', {},
          el('th', { text: 'Quarter' }), el('th', { text: 'Period End' }), el('th', { class: 'num', text: `Nominal (${metric.unit})` }),
          el('th', { class: 'num', text: 'PPI Idx' }), el('th', { class: 'num', text: 'PPI-Adj' }), el('th', { class: 'num', text: 'CPI-Adj' }),
          el('th', { class: 'num', text: 'Real Δ' }), el('th', { text: 'Source' })
        )),
        el('tbody', {}, tRows)
      ));

      footEl.textContent = `Deflator: ${deflLabel} · Base: ${baseTag} · Source: SEC EDGAR XBRL / StockAnalysis · Generated ${doc.generated_at.slice(0, 10)}.`;
    }

    render();
  }

  function watch() {
    const sub = document.getElementById('sub-workbench-ppi');
    if (!sub || !sub.hidden) { init(); return; }
    const mo = new MutationObserver(() => { if (!sub.hidden) { mo.disconnect(); init(); } });
    mo.observe(sub, { attributes: true, attributeFilter: ['hidden'] });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watch); else watch();
})();
