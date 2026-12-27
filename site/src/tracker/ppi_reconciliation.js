/* Energy Desk — Structural Value-Chain & Comparative Real-Earnings Dashboard
   Reads data/briefs/ppi_reconciliation.json (collated from data/stocks.json,
   data/briefs/quarterly/*.json, data/briefs/deflators/*.json, and macro_deflators.json).
   Follows DESIGN.md tokens, tabular-nums, seecode value-chain SVG, and chart standard. */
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

  const svgEl = (tag, attrs = {}, ...kids) => {
    const n = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v !== false && v != null) n.setAttribute(k, String(v));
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
#${HOST_ID} .ppi-modebar{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px;border-bottom:1px solid var(--line);padding-bottom:8px}
#${HOST_ID} .ppi-mbtn{border:1px solid var(--line);background:var(--surface);color:var(--muted);padding:6px 12px;border-radius:var(--radius-sm,2px);cursor:pointer;font:600 12px/1.2 var(--sc);letter-spacing:.03em}
#${HOST_ID} .ppi-mbtn[aria-pressed="true"]{background:var(--sub-active-bg,var(--accent));color:var(--sub-active-fg,#fff);border-color:var(--sub-active-border,var(--accent))}
#${HOST_ID} .ppi-ctl{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;margin-bottom:12px}
#${HOST_ID} .ppi-ctl label{display:inline-flex;align-items:center;gap:5px;font-size:12px;color:var(--muted)}
#${HOST_ID} .ppi-vc-wrap{border:1px solid var(--line);border-top:2px solid var(--rule);border-radius:var(--radius-sm,2px);background:var(--surface);padding:12px;margin-bottom:12px}
#${HOST_ID} .ppi-vc-head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:8px;margin-bottom:8px}
#${HOST_ID} .ppi-vc-title{font:600 14px/1.3 var(--sc);color:var(--ink);margin:0}
#${HOST_ID} .ppi-vc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:8px;margin-top:8px}
#${HOST_ID} .ppi-tier-card{text-align:left;border:1px solid var(--line);border-radius:var(--radius-sm,2px);background:var(--surface-alt);padding:8px 10px;cursor:pointer;color:var(--ink);transition:border-color .15s var(--ease-glide)}
#${HOST_ID} .ppi-tier-card[aria-pressed="true"]{border-color:var(--accent);box-shadow:inset 0 2px 0 var(--accent);background:var(--surface)}
#${HOST_ID} .ppi-tier-card .t-name{display:block;font:600 12px/1.25 var(--sc);color:var(--ink)}
#${HOST_ID} .ppi-tier-card .t-meta{display:block;font:500 11px/1.3 var(--mono);color:var(--muted);margin-top:3px;font-variant-numeric:tabular-nums}
#${HOST_ID} .ppi-chips{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}
#${HOST_ID} .ppi-chip{border:1px solid var(--line);background:var(--surface);color:var(--ink);padding:3px 8px;border-radius:var(--radius-sm,2px);font:600 11.5px/1.2 var(--mono);cursor:pointer}
#${HOST_ID} .ppi-chip[aria-pressed="true"]{background:var(--accent);color:var(--sub-active-fg,#fff);border-color:var(--accent)}
#${HOST_ID} .ppi-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:10px;margin-bottom:12px}
#${HOST_ID} .ppi-kpi{border:1px solid var(--line);border-top:2px solid var(--rule);border-radius:var(--radius-sm,2px);padding:8px 10px;background:var(--surface)}
#${HOST_ID} .ppi-kpi b{display:block;font:600 16px/1.25 var(--mono);font-variant-numeric:tabular-nums;color:var(--ink);margin:2px 0}
#${HOST_ID} .ppi-kpi small{display:block;font-size:11px;color:var(--muted)}
#${HOST_ID} .ppi-charts-2col{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px;margin-bottom:12px}
#${HOST_ID} .ppi-chart-panel{border:1px solid var(--line);border-radius:var(--radius-sm,2px);background:var(--surface);padding:10px}
#${HOST_ID} .ppi-chart-box{position:relative;height:310px}
#${HOST_ID} .ppi-chart-title{font:600 13.5px/1.3 var(--sc);color:var(--ink);margin:0 0 6px}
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

  const TIERS = [
    { id: 1, short: '1. Oilfield & Rigs', full: '1. Oilfield & Drilling Services', ppi: 'PCU213112 / 213111', role: 'CapEx & Rig Input Cycle' },
    { id: 2, short: '2. Upstream & Integrated', full: '2. Upstream & Integrated O&G', ppi: 'WPU0561 / PCU211211', role: 'Wellhead Extraction & Reserves' },
    { id: 3, short: '3. Midstream & Marine', full: '3. Midstream, LNG & Marine', ppi: 'PCU486210 / 483111', role: 'Fee-Based Transport & Tankers' },
    { id: 4, short: '4. Refining & Marketing', full: '4. Refining & Marketing', ppi: 'PCU324110324110', role: 'Crack Spread & Product Sales' },
    { id: 5, short: '5. Power & Adjacent', full: '5. Power, Coal & Adjacent', ppi: 'PCU212121 / CPI', role: 'Baseload & Industrial End-Use' },
  ];

  const PALETTE = ['#A11A1E', '#1F4E79', '#166534', '#9A6700', '#6B3FA0', '#2C7A7B', '#C05621', '#4A5568'];

  function fmt(v, d = 2) {
    if (v == null || !isFinite(v)) return '—';
    return Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
  }

  function fmtSignedPct(v) {
    if (v == null || !isFinite(v)) return el('span', { class: 'muted', text: '—' });
    const sign = v >= 0 ? '+' : '−';
    return el('span', { class: v >= 0 ? 'up' : 'dn', text: `${sign}${Math.abs(v).toFixed(1)}%` });
  }

  function median(arr) {
    const a = arr.filter((x) => x != null && isFinite(x)).sort((x, y) => x - y);
    if (!a.length) return null;
    const m = Math.floor(a.length / 2);
    return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
  }

  function computeSeries(rec, metricKey, deflMode, baseKey, freq) {
    const m = METRICS[metricKey];
    const idxKey = deflMode === 'cpi' ? 'cpi_idx' : 'ppi_idx';
    const raw = freq === 'annual' ? (rec.annual || []) : (rec.quarters || []);
    const keyField = freq === 'annual' ? 'year' : 'qkey';
    const validIdx = raw.filter((r) => r[idxKey] != null && r[idxKey] > 0);
    let baseRow = null;
    if (baseKey === 'start') {
      baseRow = validIdx[0] || null;
    } else if (baseKey === 'latest') {
      baseRow = validIdx[validIdx.length - 1] || null;
    } else {
      baseRow = validIdx.find((r) => String(r[keyField]).startsWith(baseKey)) || validIdx[validIdx.length - 1] || null;
    }
    const rows = raw.map((r) => {
      const nom = r[m.nomKey];
      const ppiF = baseRow && r.ppi_idx && baseRow.ppi_idx ? baseRow.ppi_idx / r.ppi_idx : null;
      const cpiF = baseRow && r.cpi_idx && baseRow.cpi_idx ? baseRow.cpi_idx / r.cpi_idx : null;
      const f = deflMode === 'cpi' ? cpiF : ppiF;
      const real = nom != null && f != null ? nom * f : null;
      const ppiReal = nom != null && ppiF != null ? nom * ppiF : null;
      const cpiReal = nom != null && cpiF != null ? nom * cpiF : null;
      return { ...r, period: r[keyField], nom, real, ppiReal, cpiReal, factor: f };
    });
    return { rows, baseRow, metric: m };
  }

  function pctChange(first, last) {
    if (first == null || last == null || !isFinite(first) || !isFinite(last) || first === 0) return null;
    return ((last - first) / Math.abs(first)) * 100;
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

    const allYears = [...new Set(doc.tickers.flatMap((tk) => (doc.records[tk].annual || []).map((a) => a.year)))].sort();
    const S = {
      mode: 'study', // 'study' | 'single' | 'database'
      tier: 4, // default Refining & Marketing (rich peer set)
      ticker: doc.records.PSX ? 'PSX' : doc.tickers[0],
      peers: ['PSX', 'VLO', 'DINO', 'PARR', 'PBF'].filter((t) => doc.records[t]),
      metric: 'rev',
      deflator: 'ppi',
      freq: 'annual',
      startYear: '2019',
      endYear: allYears[allYears.length - 1] || '2026',
      base: 'latest',
      basis: 'indexed', // 'indexed' | 'real' | 'nominal'
    };
    let chartA = null;
    let chartB = null;
    let chartS = null;

    // Mode bar
    const modeStudy = el('button', { type: 'button', class: 'ppi-mbtn', 'aria-pressed': 'true', text: 'Value-Chain & Peer Comparative Study' });
    const modeSingle = el('button', { type: 'button', class: 'ppi-mbtn', 'aria-pressed': 'false', text: 'Single-Corporation Reconciliation' });
    const modeDb = el('button', { type: 'button', class: 'ppi-mbtn', 'aria-pressed': 'false', text: `All Database Stocks (${doc.tickers.length})` });
    const setMode = (m) => {
      S.mode = m;
      modeStudy.setAttribute('aria-pressed', String(m === 'study'));
      modeSingle.setAttribute('aria-pressed', String(m === 'single'));
      modeDb.setAttribute('aria-pressed', String(m === 'database'));
      render();
    };
    modeStudy.addEventListener('click', () => setMode('study'));
    modeSingle.addEventListener('click', () => setMode('single'));
    modeDb.addEventListener('click', () => setMode('database'));
    const modeBar = el('div', { class: 'ppi-modebar' }, modeStudy, modeSingle, modeDb);

    // Controls
    const tkSel = el('select', { 'aria-label': 'Focus corporation' });
    doc.tickers.forEach((tk) => {
      const r = doc.records[tk];
      tkSel.appendChild(el('option', { value: tk, selected: tk === S.ticker, text: `${tk} — ${r.company_name} (T${r.chain_tier})` }));
    });
    tkSel.addEventListener('change', () => {
      S.ticker = tkSel.value;
      S.tier = doc.records[S.ticker].chain_tier;
      render();
    });

    const metSel = el('select', { 'aria-label': 'Financial metric' });
    Object.entries(METRICS).forEach(([k, m]) => metSel.appendChild(el('option', { value: k, selected: k === S.metric, text: m.label })));
    metSel.addEventListener('change', () => { S.metric = metSel.value; render(); });

    const defSel = el('select', { 'aria-label': 'Deflator index' },
      el('option', { value: 'ppi', selected: true, text: 'Industry PPI (Matched)' }),
      el('option', { value: 'cpi', text: 'CPI-U (Purchasing Power)' }));
    defSel.addEventListener('change', () => { S.deflator = defSel.value; render(); });

    const freqSel = el('select', { 'aria-label': 'Period frequency' },
      el('option', { value: 'annual', selected: true, text: 'Annual (Multi-Year)' }),
      el('option', { value: 'quarterly', text: 'Quarterly (Q1 2018+)' }));
    freqSel.addEventListener('change', () => { S.freq = freqSel.value; render(); });

    const startSel = el('select', { 'aria-label': 'Start year' });
    allYears.forEach((y) => startSel.appendChild(el('option', { value: y, selected: y === S.startYear, text: y })));
    startSel.addEventListener('change', () => { S.startYear = startSel.value; render(); });

    const endSel = el('select', { 'aria-label': 'End year' });
    allYears.forEach((y) => endSel.appendChild(el('option', { value: y, selected: y === S.endYear, text: y })));
    endSel.addEventListener('change', () => { S.endYear = endSel.value; render(); });

    const basisSel = el('select', { 'aria-label': 'Comparison basis' },
      el('option', { value: 'indexed', selected: true, text: 'Real Indexed (Start = 100)' }),
      el('option', { value: 'real', text: 'Inflation-Adjusted Level' }),
      el('option', { value: 'nominal', text: 'Nominal Level' }));
    basisSel.addEventListener('change', () => { S.basis = basisSel.value; render(); });

    const baseSel = el('select', { 'aria-label': 'Deflator base period' },
      el('option', { value: 'latest', selected: true, text: 'Base: Latest Period' }),
      el('option', { value: '2018', text: 'Base: 2018' }));
    baseSel.addEventListener('change', () => { S.base = baseSel.value; render(); });

    const crossChainBtn = el('button', { type: 'button', class: 'btn-ghost', text: 'Cross-Chain Leaders', onclick: () => {
      S.peers = TIERS.map((t) => doc.tickers.find((tk) => doc.records[tk].chain_tier === t.id && doc.records[tk].group === 'Coverage') || doc.tickers.find((tk) => doc.records[tk].chain_tier === t.id)).filter(Boolean);
      render();
    } });

    const csvBtn = el('button', { type: 'button', class: 'btn-sm', text: 'Export CSV', onclick: () => exportActiveCSV() });

    const ctl = el('div', { class: 'ppi-ctl' },
      el('label', {}, 'Stock ', tkSel),
      el('label', {}, 'Metric ', metSel),
      el('label', {}, 'Deflator ', defSel),
      el('label', {}, 'Freq ', freqSel),
      el('label', {}, 'From ', startSel),
      el('label', {}, 'To ', endSel),
      el('label', {}, 'View ', basisSel),
      el('label', {}, 'Base ', baseSel),
      crossChainBtn,
      csvBtn);

    const vcWrap = el('div', { class: 'ppi-vc-wrap' });
    const kpiBox = el('div', { class: 'ppi-kpis' });
    const bodyBox = el('div');
    const footEl = el('p', { class: 'ppi-foot' });

    host.replaceChildren(modeBar, ctl, vcWrap, kpiBox, bodyBox, footEl);

    function windowRows(rec) {
      const { rows, baseRow, metric } = computeSeries(rec, S.metric, S.deflator, S.base, S.freq);
      const filtered = rows.filter((r) => {
        const yr = String(r.period).slice(0, 4);
        return yr >= S.startYear && yr <= S.endYear;
      });
      return { rows: filtered, baseRow, metric };
    }

    function tierStats(tierId) {
      const members = doc.tickers.filter((tk) => doc.records[tk].chain_tier === tierId);
      const realGrowths = [];
      const wedges = [];
      for (const tk of members) {
        const { rows } = windowRows(doc.records[tk]);
        const valid = rows.filter((r) => r.nom != null && r.real != null && (S.freq !== 'annual' || r.q_count === 4));
        if (valid.length >= 2) {
          const gNom = pctChange(valid[0].nom, valid[valid.length - 1].nom);
          const gReal = pctChange(valid[0].real, valid[valid.length - 1].real);
          if (gReal != null) realGrowths.push(gReal);
          if (gReal != null && gNom != null) wedges.push(gReal - gNom);
        }
      }
      return {
        members,
        medReal: median(realGrowths),
        medWedge: median(wedges),
      };
    }

    function renderValueChain() {
      const accent = cssVar('--accent', '#A11A1E');
      const lineCol = cssVar('--line', '#D9CBAE');
      const inkCol = cssVar('--ink', '#22190F');
      const mutedCol = cssVar('--muted', '#5A4E3E');
      const surfAlt = cssVar('--surface-alt', '#F1E3CF');
      const surf = cssVar('--surface', '#FDFAF2');

      // Isometric / architectural 5-tier flow SVG (seecode style)
      const svg = svgEl('svg', { viewBox: '0 0 980 112', width: '100%', style: 'display:block;max-height:112px', role: 'img', 'aria-label': 'Structural Energy Supply and Value Chain' });
      const defs = svgEl('defs', {},
        svgEl('marker', { id: 'vc-arrow', viewBox: '0 0 10 10', refX: '8', refY: '5', markerWidth: '6', markerHeight: '6', orient: 'auto-start-reverse' },
          svgEl('path', { d: 'M 0 1 L 10 5 L 0 9 z', fill: accent })));
      svg.appendChild(defs);

      const statsByTier = new Map(TIERS.map((t) => [t.id, tierStats(t.id)]));
      TIERS.forEach((t, i) => {
        const x = 10 + i * 194;
        const active = S.tier === t.id;
        const st = statsByTier.get(t.id);
        const medTxt = st.medReal != null ? `Med Real: ${st.medReal >= 0 ? '+' : '−'}${Math.abs(st.medReal).toFixed(0)}%` : 'Med Real: —';
        const g = svgEl('g', { style: 'cursor:pointer' });
        g.addEventListener('click', () => {
          S.tier = t.id;
          S.peers = st.members.slice(0, 6);
          if (st.members.length && !st.members.includes(S.ticker)) { S.ticker = st.members[0]; tkSel.value = S.ticker; }
          render();
        });
        g.appendChild(svgEl('rect', { x, y: 10, width: 174, height: 88, rx: 4, fill: active ? surf : surfAlt, stroke: active ? accent : lineCol, 'stroke-width': active ? 2.2 : 1.2 }));
        g.appendChild(svgEl('rect', { x, y: 10, width: 174, height: 4, fill: active ? accent : lineCol }));
        g.appendChild(svgEl('text', { x: x + 10, y: 31, fill: inkCol, 'font-size': 12, 'font-weight': 700, 'font-family': 'var(--sc)' }, t.short));
        g.appendChild(svgEl('text', { x: x + 10, y: 48, fill: mutedCol, 'font-size': 10, 'font-family': 'var(--mono)' }, `${st.members.length} corps · ${t.ppi}`));
        g.appendChild(svgEl('text', { x: x + 10, y: 67, fill: inkCol, 'font-size': 11, 'font-weight': 600, 'font-family': 'var(--mono)' }, medTxt));
        g.appendChild(svgEl('text', { x: x + 10, y: 84, fill: mutedCol, 'font-size': 9.5, 'font-family': 'var(--sans)' }, t.role));
        svg.appendChild(g);
        if (i < TIERS.length - 1) {
          svg.appendChild(svgEl('line', { x1: x + 176, y1: 54, x2: x + 190, y2: 54, stroke: accent, 'stroke-width': 1.6, 'marker-end': 'url(#vc-arrow)' }));
        }
      });

      // Tier cards for keyboard navigation & full metrics
      const cards = TIERS.map((t) => {
        const st = statsByTier.get(t.id);
        const mg = st.medReal != null ? `${st.medReal >= 0 ? '+' : '−'}${Math.abs(st.medReal).toFixed(1)}%` : '—';
        const wg = st.medWedge != null ? `${st.medWedge >= 0 ? '+' : '−'}${Math.abs(st.medWedge).toFixed(1)}pp` : '—';
        return el('button', {
          type: 'button',
          class: 'ppi-tier-card',
          'aria-pressed': String(S.tier === t.id),
          onclick: () => {
            S.tier = t.id;
            S.peers = st.members.slice(0, 6);
            if (st.members.length && !st.members.includes(S.ticker)) { S.ticker = st.members[0]; tkSel.value = S.ticker; }
            render();
          },
        },
        el('span', { class: 't-name', text: t.full }),
        el('span', { class: 't-meta', text: `${st.members.length} stocks · Real Δ ${mg} · Wedge ${wg}` }));
      });

      // Corporation chips inside active tier (click toggles peer inclusion or focus)
      const tierMembers = statsByTier.get(S.tier).members;
      const chips = tierMembers.map((tk) => {
        const inPeers = S.peers.includes(tk);
        return el('button', {
          type: 'button',
          class: 'ppi-chip',
          'aria-pressed': String(inPeers),
          title: `${doc.records[tk].company_name} (${doc.records[tk].ppi_series}) — click to toggle in comparison`,
          text: tk,
          onclick: () => {
            if (S.mode === 'single') {
              S.ticker = tk; tkSel.value = tk;
            } else {
              if (S.peers.includes(tk) && S.peers.length > 1) S.peers = S.peers.filter((x) => x !== tk);
              else if (!S.peers.includes(tk) && S.peers.length < 8) S.peers = [...S.peers, tk];
            }
            render();
          },
        });
      });

      vcWrap.replaceChildren(
        el('div', { class: 'ppi-vc-head' },
          el('h3', { class: 'ppi-vc-title', text: 'Structural Energy Supply & Value Chain (Click Tier to Select Peer Basket)' }),
          el('span', { class: 'muted', style: 'font-size:11.5px', text: `Window: ${S.startYear}–${S.endYear} · Metric: ${METRICS[S.metric].label} · Wedge = Real Δ − Nominal Δ` })),
        svg,
        el('div', { class: 'ppi-vc-grid' }, cards),
        el('div', { class: 'ppi-chips' }, el('span', { class: 'muted', style: 'font-size:11.5px;align-self:center;margin-right:4px', text: `Tier ${S.tier} Corporations:` }), chips)
      );
    }

    function exportActiveCSV() {
      const lines = [];
      if (S.mode === 'database') {
        lines.push('ticker,company,tier,subsector,ppi_series,window,latest_q,nom_eps,real_eps,nom_rev_mm,real_rev_mm');
        doc.tickers.forEach((tk) => {
          const r = doc.records[tk];
          const eR = computeSeries(r, 'eps', S.deflator, S.base, 'quarterly').rows.filter((x) => x.nom != null);
          const rR = computeSeries(r, 'rev', S.deflator, S.base, 'quarterly').rows.filter((x) => x.nom != null);
          const le = eR[eR.length - 1] || {}, lr = rR[rR.length - 1] || {};
          lines.push([tk, `"${r.company_name}"`, r.chain_tier, `"${r.subsector}"`, r.ppi_series, `${r.start_q}-${r.end_q}`, le.period || '', le.nom ?? '', le.real != null ? le.real.toFixed(4) : '', lr.nom ?? '', lr.real != null ? lr.real.toFixed(2) : ''].join(','));
        });
      } else if (S.mode === 'study') {
        lines.push(`# Comparative Study (${S.startYear}-${S.endYear}, ${METRICS[S.metric].label}, deflator=${S.deflator}, base=${S.base})`);
        lines.push('ticker,tier,ppi_series,period,q_count,nominal,real,cpi_real');
        S.peers.forEach((tk) => {
          const rec = doc.records[tk];
          if (!rec) return;
          windowRows(rec).rows.forEach((r) => {
            lines.push([tk, rec.chain_tier, rec.ppi_series, r.period, r.q_count ?? 1, r.nom ?? '', r.real != null ? r.real.toFixed(4) : '', r.cpiReal != null ? r.cpiReal.toFixed(4) : ''].join(','));
          });
        });
      } else {
        const rec = doc.records[S.ticker];
        const res = windowRows(rec);
        lines.push(`# ${rec.ticker} (${rec.company_name}) — ${res.metric.label}; PPI=${rec.ppi_series}`);
        lines.push('period,nominal,ppi_index,ppi_adjusted,cpi_index,cpi_adjusted');
        res.rows.forEach((r) => lines.push([r.period, r.nom ?? '', r.ppi_idx ?? '', r.ppiReal != null ? r.ppiReal.toFixed(4) : '', r.cpi_idx ?? '', r.cpiReal != null ? r.cpiReal.toFixed(4) : ''].join(',')));
      }
      const a = el('a', { href: URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' })), download: `energy-desk-${S.mode}-${S.metric}.csv` });
      document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
    }

    async function render() {
      renderValueChain();
      if (chartA) { chartA.destroy(); chartA = null; }
      if (chartB) { chartB.destroy(); chartB = null; }
      if (chartS) { chartS.destroy(); chartS = null; }

      const metric = METRICS[S.metric];
      const mutedCol = cssVar('--muted', '#5A4E3E');
      const accentCol = cssVar('--accent', '#A11A1E');

      if (S.mode === 'database') {
        kpiBox.replaceChildren(
          el('div', { class: 'ppi-kpi' }, el('small', { text: 'Database Corporations' }), el('b', { text: String(doc.tickers.length) }), el('small', { text: `${doc.missing_quarterly.length} awaiting quarterly backfill` })),
          el('div', { class: 'ppi-kpi' }, el('small', { text: 'Value-Chain Tiers' }), el('b', { text: '5 Tiers' }), el('small', { text: 'Services → Upstream → Midstream → Refining → Power' })),
          el('div', { class: 'ppi-kpi' }, el('small', { text: 'Active Deflator' }), el('b', { text: S.deflator === 'cpi' ? 'CPI-U' : 'Industry PPI' }), el('small', { text: `Base: ${S.base === '2018' ? '2018' : 'Latest Quarter'}` }))
        );
        const rows = doc.tickers.map((tk) => {
          const r = doc.records[tk];
          const eR = computeSeries(r, 'eps', S.deflator, S.base, 'quarterly').rows.filter((x) => x.nom != null);
          const rR = computeSeries(r, 'rev', S.deflator, S.base, 'quarterly').rows.filter((x) => x.nom != null);
          const le = eR[eR.length - 1] || {}, lr = rR[rR.length - 1] || {};
          return el('tr', {},
            el('td', {}, el('button', { type: 'button', class: 'tk-btn', text: tk, onclick: () => { S.ticker = tk; tkSel.value = tk; S.tier = r.chain_tier; setMode('single'); } })),
            el('td', { text: r.company_name }),
            el('td', { text: `T${r.chain_tier}` }),
            el('td', { text: r.ppi_series }),
            el('td', { text: `${r.start_q}–${r.end_q}` }),
            el('td', { class: 'num', text: le.nom != null ? '$' + fmt(le.nom, 2) : '—' }),
            el('td', { class: 'num', text: le.real != null ? '$' + fmt(le.real, 2) : '—' }),
            el('td', { class: 'num', text: lr.nom != null ? '$' + fmt(lr.nom, 1) : '—' }),
            el('td', { class: 'num', text: lr.real != null ? '$' + fmt(lr.real, 1) : '—' })
          );
        });
        bodyBox.replaceChildren(el('div', { class: 'ppi-table-wrap' }, el('table', {},
          el('thead', {}, el('tr', {},
            el('th', { text: 'Ticker' }), el('th', { text: 'Company' }), el('th', { text: 'Tier' }), el('th', { text: 'PPI Series' }), el('th', { text: 'Window' }),
            el('th', { class: 'num', text: 'Nom EPS' }), el('th', { class: 'num', text: 'Real EPS' }), el('th', { class: 'num', text: 'Nom Rev ($mm)' }), el('th', { class: 'num', text: 'Real Rev ($mm)' })
          )),
          el('tbody', {}, rows)
        )));
        footEl.textContent = `Sources: data/stocks.json, data/briefs/quarterly/*.json, data/fincept/macro_deflators.json · Collated ${doc.generated_at.slice(0, 10)}.`;
        return;
      }

      if (S.mode === 'study') {
        const peerData = S.peers.map((tk) => {
          const rec = doc.records[tk];
          if (!rec) return null;
          const res = windowRows(rec);
          const fullRows = res.rows.filter((r) => r.nom != null && (S.freq !== 'annual' || r.q_count === 4));
          const latestAny = res.rows.filter((r) => r.nom != null).slice(-1)[0] || null;
          const first = fullRows[0] || null;
          const last = fullRows[fullRows.length - 1] || latestAny;
          const nomChg = first && last && first !== last ? pctChange(first.nom, last.nom) : null;
          const realChg = first && last && first !== last ? pctChange(first.real, last.real) : null;
          const wedge = nomChg != null && realChg != null ? realChg - nomChg : null;
          const epsRes = computeSeries(rec, 'eps', S.deflator, S.base, S.freq).rows.filter((r) => r.nom != null && (S.freq !== 'annual' || r.q_count === 4));
          const epsRealChg = epsRes.length >= 2 ? pctChange(epsRes[0].real, epsRes[epsRes.length - 1].real) : null;
          return { tk, rec, res, fullRows, first, last, nomChg, realChg, wedge, epsRealChg };
        }).filter(Boolean);

        const periods = [...new Set(peerData.flatMap((p) => p.res.rows.filter((r) => r.nom != null).map((r) => r.period)))].sort();
        const medRealChg = median(peerData.map((p) => p.realChg));
        const medNomChg = median(peerData.map((p) => p.nomChg));
        const medWedge = median(peerData.map((p) => p.wedge));
        const leader = [...peerData].filter((p) => p.realChg != null).sort((a, b) => b.realChg - a.realChg)[0];

        kpiBox.replaceChildren(
          el('div', { class: 'ppi-kpi' }, el('small', { text: 'Peer Median Real Δ' }), el('b', {}, fmtSignedPct(medRealChg)), el('small', { text: `${peerData.length} corporations (${S.startYear}–${S.endYear})` })),
          el('div', { class: 'ppi-kpi' }, el('small', { text: 'Peer Median Nominal Δ' }), el('b', {}, fmtSignedPct(medNomChg)), el('small', { text: `Deflator: ${S.deflator === 'cpi' ? 'CPI-U' : 'Industry PPI'}` })),
          el('div', { class: 'ppi-kpi' }, el('small', { text: 'Inflation Wedge (Real − Nom)' }), el('b', { text: medWedge != null ? `${medWedge >= 0 ? '+' : '−'}${Math.abs(medWedge).toFixed(1)} pp` : '—' }), el('small', { text: medWedge != null && medWedge < 0 ? 'PPI inflation eroded nominal gains' : 'Deflation / real outperformance' })),
          el('div', { class: 'ppi-kpi' }, el('small', { text: 'Real Growth Leader' }), el('b', { text: leader ? `${leader.tk} (${leader.realChg >= 0 ? '+' : '−'}${Math.abs(leader.realChg).toFixed(1)}%)` : '—' }), el('small', { text: leader ? leader.rec.company_name : 'Insufficient full-year overlap' }))
        );

        const c1Box = el('div', { class: 'ppi-chart-panel' },
          el('h3', { class: 'ppi-chart-title', text: `${metric.label} Trajectory (${S.basis === 'indexed' ? 'Indexed Start=100' : S.basis}): Peer Median ${medRealChg != null ? (medRealChg >= 0 ? '+' : '−') + Math.abs(medRealChg).toFixed(1) + '%' : '—'}` }),
          el('div', { class: 'ppi-chart-box' }, el('canvas', { 'aria-label': 'Multi-corporation trajectory chart' })));
        const c2Box = el('div', { class: 'ppi-chart-panel' },
          el('h3', { class: 'ppi-chart-title', text: `Between the Lines: Nominal vs. Real Growth (%) — Money Illusion Check` }),
          el('div', { class: 'ppi-chart-box' }, el('canvas', { 'aria-label': 'Nominal vs Real growth comparison chart' })));

        const compRows = peerData.map((p) => {
          const partial = p.last && S.freq === 'annual' && p.last.q_count < 4 ? ` (${p.last.q_count}Q)` : '';
          return el('tr', {},
            el('td', {}, el('button', { type: 'button', class: 'tk-btn', text: p.tk, onclick: () => { S.ticker = p.tk; tkSel.value = p.tk; setMode('single'); } })),
            el('td', { text: p.rec.company_name }),
            el('td', { text: `T${p.rec.chain_tier}` }),
            el('td', { text: p.rec.ppi_series }),
            el('td', { class: 'num', text: p.first ? `${fmt(p.first.real, metric.dec)} (${p.first.period})` : '—' }),
            el('td', { class: 'num', text: p.last ? `${fmt(p.last.real, metric.dec)} (${p.last.period}${partial})` : '—' }),
            el('td', { class: 'num' }, fmtSignedPct(p.nomChg)),
            el('td', { class: 'num' }, fmtSignedPct(p.realChg)),
            el('td', { class: 'num' }, p.wedge != null ? el('span', { class: p.wedge >= 0 ? 'up' : 'dn', text: `${p.wedge >= 0 ? '+' : '−'}${Math.abs(p.wedge).toFixed(1)} pp` }) : '—'),
            el('td', { class: 'num' }, fmtSignedPct(p.epsRealChg))
          );
        });

        const tbl = el('div', { class: 'ppi-table-wrap' }, el('table', {},
          el('thead', {}, el('tr', {},
            el('th', { text: 'Ticker' }), el('th', { text: 'Company' }), el('th', { text: 'Tier' }), el('th', { text: 'PPI Series' }),
            el('th', { class: 'num', text: 'Start Real' }), el('th', { class: 'num', text: 'End Real' }),
            el('th', { class: 'num', text: 'Nom Δ' }), el('th', { class: 'num', text: 'Real Δ' }),
            el('th', { class: 'num', text: 'Wedge' }), el('th', { class: 'num', text: 'Real EPS Δ' })
          )),
          el('tbody', {}, compRows)
        ));

        bodyBox.replaceChildren(el('div', { class: 'ppi-charts-2col' }, c1Box, c2Box), tbl);

        await new Promise((r) => setTimeout(r, 0));
        const datasets = peerData.map((p, idx) => {
          const byP = new Map(p.res.rows.map((r) => [r.period, r]));
          const baseVal = p.first ? (S.basis === 'nominal' ? p.first.nom : p.first.real) : null;
          const data = periods.map((per) => {
            const r = byP.get(per);
            if (!r) return null;
            if (S.freq === 'annual' && r.q_count < 4 && S.basis === 'indexed') return null; // avoid partial-year distortion in indexed trajectory
            const v = S.basis === 'nominal' ? r.nom : r.real;
            if (v == null) return null;
            if (S.basis === 'indexed') return baseVal && baseVal !== 0 ? +((v / Math.abs(baseVal)) * 100).toFixed(1) : null;
            return v;
          });
          const col = PALETTE[idx % PALETTE.length];
          return { label: p.tk, data, borderColor: col, backgroundColor: col, borderWidth: p.tk === S.ticker ? 2.8 : 1.8, pointRadius: 2.5, tension: 0.15, spanGaps: true };
        });

        chartA = new window.Chart(c1Box.querySelector('canvas'), {
          type: 'line',
          data: { labels: periods, datasets },
          options: {
            animation: false, responsive: true, maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            scales: {
              x: { ticks: { maxTicksLimit: 12, autoSkip: true } },
              y: { title: { display: true, text: S.basis === 'indexed' ? 'Index (Start = 100)' : metric.unit } },
            },
            plugins: { legend: { labels: { boxWidth: 11 } } },
          },
        });

        await new Promise((r) => setTimeout(r, 0));
        chartB = new window.Chart(c2Box.querySelector('canvas'), {
          type: 'bar',
          data: {
            labels: peerData.map((p) => p.tk),
            datasets: [
              { label: 'Nominal Growth %', data: peerData.map((p) => p.nomChg != null ? +p.nomChg.toFixed(1) : null), backgroundColor: mutedCol + '77', borderColor: mutedCol, borderWidth: 1 },
              { label: `Real Growth % (${S.deflator.toUpperCase()})`, data: peerData.map((p) => p.realChg != null ? +p.realChg.toFixed(1) : null), backgroundColor: accentCol + 'CC', borderColor: accentCol, borderWidth: 1 },
            ],
          },
          options: {
            animation: false, responsive: true, maintainAspectRatio: false,
            scales: { y: { title: { display: true, text: '% Change (Full-Year Overlap)' } } },
            plugins: { legend: { labels: { boxWidth: 11 } } },
          },
        });

        footEl.textContent = `Sources: SEC EDGAR XBRL, StockAnalysis, BLS PPI / FRED CPIAUCSL · Partial years (<4Q) excluded from full-year growth & indexed lines · Generated ${doc.generated_at.slice(0, 10)}.`;
        return;
      }

      // Single-corporation reconciliation
      const rec = doc.records[S.ticker];
      const { rows, baseRow } = windowRows(rec);
      const valid = rows.filter((r) => r.nom != null);
      const latest = valid[valid.length - 1] || {};
      const first = valid[0] || {};
      const baseTag = baseRow ? baseRow.period : 'N/A';

      kpiBox.replaceChildren(
        el('div', { class: 'ppi-kpi' }, el('small', { text: `Latest Nominal (${latest.period || '—'})` }), el('b', { text: latest.nom != null ? `${fmt(latest.nom, metric.dec)} ${metric.unit}` : '—' }), el('small', { text: rec.chain_stage })),
        el('div', { class: 'ppi-kpi' }, el('small', { text: `Latest Real (Base ${baseTag})` }), el('b', { text: latest.real != null ? `${fmt(latest.real, metric.dec)} ${metric.unit}` : '—' }), el('small', {}, 'vs Nominal: ', fmtSignedPct(pctChange(latest.nom, latest.real)))),
        el('div', { class: 'ppi-kpi' }, el('small', { text: 'Matched Deflator' }), el('b', { text: S.deflator === 'cpi' ? 'CPIAUCSL' : rec.ppi_series }), el('small', { text: rec.ppi_name })),
        el('div', { class: 'ppi-kpi' }, el('small', { text: 'Window Coverage' }), el('b', { text: `${valid.length} periods` }), el('small', { text: `${first.period || '—'} → ${latest.period || '—'}` }))
      );

      const sPanel = el('div', { class: 'ppi-chart-panel', style: 'margin-bottom:12px' },
        el('h3', { class: 'ppi-chart-title', text: `${rec.ticker} ${metric.label}: Nominal ${fmt(latest.nom, metric.dec)} vs Real ${fmt(latest.real, metric.dec)} (Base ${baseTag})` }),
        el('div', { class: 'ppi-chart-box' }, el('canvas', { 'aria-label': 'Single corporation nominal vs real chart' })));

      const tRows = [...valid].reverse().map((r) => el('tr', {},
        el('td', { text: String(r.period) + (S.freq === 'annual' && r.q_count < 4 ? ` (${r.q_count}Q)` : '') }),
        el('td', { class: 'num', text: fmt(r.nom, metric.dec) }),
        el('td', { class: 'num', text: r.ppi_idx != null ? fmt(r.ppi_idx, 1) : '—' }),
        el('td', { class: 'num', text: r.ppiReal != null ? fmt(r.ppiReal, metric.dec) : '—' }),
        el('td', { class: 'num', text: r.cpiReal != null ? fmt(r.cpiReal, metric.dec) : '—' }),
        el('td', { class: 'num' }, fmtSignedPct(pctChange(r.nom, r.real))),
        el('td', { text: r.source || 'Quarterly Sum' })
      ));
      const tbl = el('div', { class: 'ppi-table-wrap' }, el('table', {},
        el('thead', {}, el('tr', {},
          el('th', { text: 'Period' }), el('th', { class: 'num', text: `Nominal (${metric.unit})` }),
          el('th', { class: 'num', text: 'PPI Idx' }), el('th', { class: 'num', text: 'PPI-Adj' }), el('th', { class: 'num', text: 'CPI-Adj' }),
          el('th', { class: 'num', text: 'Real Δ' }), el('th', { text: 'Source' })
        )),
        el('tbody', {}, tRows)
      ));

      bodyBox.replaceChildren(sPanel, tbl);

      await new Promise((r) => setTimeout(r, 0));
      chartS = new window.Chart(sPanel.querySelector('canvas'), {
        type: 'bar',
        data: {
          labels: valid.map((r) => r.period),
          datasets: [
            { label: `Nominal (${metric.unit})`, data: valid.map((r) => r.nom), backgroundColor: mutedCol + '66', borderColor: mutedCol, borderWidth: 1 },
            { label: `Real, ${S.deflator.toUpperCase()}-Adj (Base ${baseTag})`, data: valid.map((r) => r.real), type: 'line', borderColor: accentCol, backgroundColor: accentCol, borderWidth: 2, pointRadius: 2.5, tension: 0.15 },
          ],
        },
        options: {
          animation: false, responsive: true, maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          scales: { x: { ticks: { maxTicksLimit: 14, autoSkip: true } }, y: { title: { display: true, text: metric.unit } } },
          plugins: { legend: { labels: { boxWidth: 12 } } },
        },
      });
      footEl.textContent = `Deflator: ${rec.ppi_series} (${rec.ppi_name}) · Base: ${baseTag} · Source: SEC EDGAR XBRL / StockAnalysis · Generated ${doc.generated_at.slice(0, 10)}.`;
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
