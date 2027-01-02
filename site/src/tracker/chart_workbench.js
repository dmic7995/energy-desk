/* Energy Desk Chart Workbench — interactive research charts and analytics.
   Data: data/eia/inventories_5y.json (EIA), data/bars/*.csv (Tabula daily closes, incl. S_<TK> equities),
         data/fincept/fred_series.json (FRED). Libraries (vendored, MIT): Chart.js 4, chartjs-plugin-zoom,
         chartjs-plugin-annotation, Hammer.js.
   Everything is drawn from text and canvas; no data value is ever inserted as HTML. */
(() => {
  'use strict';
  const HOST_ID = 'chart-workbench';
  const INITIAL_HASH = location.hash || ''; // read before tab switching rewrites the address
  const STORE_KEY = 'energyDesk.workbench.recipes.v1';
  const COLORS = ['#9b1c1c', '#1f4e79', '#b7791f', '#2f6f4f', '#6b3fa0', '#4a5568', '#c05621', '#2c7a7b'];
  const EIA_URL = ['./data/eia/inventories_5y.json', '../data/eia/inventories_5y.json'];
  const FRED_URL = ['./data/fincept/fred_series.json', '../data/fincept/fred_series.json'];
  const STOCKS_URL = ['./data/stocks.json', '../data/stocks.json'];
  const PPI_URL = ['./data/briefs/ppi_reconciliation.json', '../data/briefs/ppi_reconciliation.json'];
  const SUMMARY_URL = ['./data/summary.json', '../data/summary.json'];
  const BARS_INDEX_URL = ['./data/bars/index.json', '../data/bars/index.json'];
  const EIA_AN_URL = ['./data/eia/analytics.json', '../data/eia/analytics.json'];
  const LIQ_AN_URL = ['./data/liquidity/analytics.json', '../data/liquidity/analytics.json'];
  const LIQ_HIST_URL = ['./data/liquidity/history.csv', '../data/liquidity/history.csv'];
  // history.csv columns offered in the workbench: [column, label, unit, scale]
  const LIQ_COLS = [
    ['sofr', 'SOFR', '%', 1], ['effr', 'Effective fed funds rate (EFFR)', '%', 1], ['iorb', 'Interest on reserve balances (IORB)', '%', 1],
    ['sofr_iorb_bp', 'SOFR minus IORB', 'bp', 1], ['sofr_p99', 'SOFR 99th percentile', '%', 1], ['rrp_bn', 'ON RRP balance', '$ bn', 1],
    ['srf_bn', 'Standing repo take-up', '$ bn', 1], ['reserves_mn', 'Reserve balances (H.4.1, as first usable)', '$ bn', 1e-3],
    ['tga_mn', 'Treasury General Account', '$ bn', 1e-3], ['tga_change_mn', 'TGA daily change', '$ bn', 1e-3],
    ['settle_net_mn', 'Net Treasury settlement cash', '$ bn', 1e-3], ['dts_debt_net_mn', 'Net debt cash (Daily Treasury Statement)', '$ bn', 1e-3],
  ];
  const LIQ_FUT = [['ES', 'E-mini S&P 500 futures'], ['NQ', 'E-mini Nasdaq-100 futures'], ['CL', 'WTI crude futures'],
    ['GC', 'Gold futures'], ['ZN', '10-year Treasury note futures'], ['6J', 'Japanese yen futures']];
  const MARKET = [
    ['WTI', 'WTI crude ($/bbl)'], ['BRENT', 'Brent crude ($/bbl)'], ['GOLD', 'Gold ($/oz)'], ['SILVER', 'Silver ($/oz)'],
    ['DXY', 'US dollar index'], ['SPX', 'S&P 500'], ['RUT', 'Russell 2000'], ['US10Y', 'US 10Y yield (%)'],
    ['US2Y', 'US 2Y yield (%)'], ['US3M', 'US 3M yield (%)'], ['EURUSD', 'EUR/USD'], ['USDCAD', 'USD/CAD'],
  ];
  const TRANSFORMS = [
    ['level', 'Level'], ['diff', 'Change (Δ)'], ['pct', '% change'], ['yoy', 'Year-over-year %'],
    ['seas', 'vs prior 5-year average (same week)'], ['seaspct', '% vs prior 5-year average (same week)'],
    ['z', 'Z-score (whole range)'], ['idx', 'Index = 100 at start'],
  ];

  // ---------- small helpers ----------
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
  const fmt = (v, d = 2) => (v == null || !isFinite(v) ? '—' : Math.abs(v) >= 1e5 ? v.toLocaleString(undefined, { maximumFractionDigits: 0 }) : v.toLocaleString(undefined, { maximumFractionDigits: d }));
  async function getJSON(urls) {
    for (const u of urls) { try { const r = await fetch(u, { cache: 'no-cache' }); if (r.ok) return await r.json(); } catch (_) { /* next */ } }
    return null;
  }
  async function getText(urls) {
    for (const u of urls) { try { const r = await fetch(u, { cache: 'no-cache' }); if (r.ok) return await r.text(); } catch (_) { /* next */ } }
    return null;
  }
  const store = {
    load() { try { return JSON.parse(localStorage.getItem(STORE_KEY) || '{}'); } catch (_) { return {}; } },
    save(o) { try { localStorage.setItem(STORE_KEY, JSON.stringify(o)); return true; } catch (_) { return false; } },
  };
  const iso = (d) => d.toISOString().slice(0, 10);
  const addDays = (s, n) => { const d = new Date(s + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return iso(d); };
  const weekOfYear = (s) => { const d = new Date(s + 'T00:00:00Z'); const j = new Date(Date.UTC(d.getUTCFullYear(), 0, 1)); return Math.min(52, Math.floor((d - j) / 864e5 / 7) + 1); };

  // ---------- data catalog ----------
  const CAT = new Map(); // id -> {id,label,group,unit,source,load:()=>Promise<[[date,value]...]>, eia?}
  const cache = new Map();
  function addSeries(def) { CAT.set(def.id, def); }
  async function loadSeries(id) {
    if (cache.has(id)) return cache.get(id);
    const def = CAT.get(id);
    const p = def.load().then((rows) => (rows || []).filter((r) => r[0] && isFinite(r[1])).sort((a, b) => (a[0] < b[0] ? -1 : 1)));
    cache.set(id, p);
    return p;
  }
  let liqHist = null;   // history.csv parsed once, shared by every liquidity series
  function liqColumns() {
    if (!liqHist) {
      liqHist = getText(LIQ_HIST_URL).then((txt) => {
        if (!txt) return null;
        const lines = txt.trim().split(/\r?\n/);
        const head = lines[0].split(',');
        return { head, rows: lines.slice(1).map((ln) => ln.split(',')) };
      });
    }
    return liqHist;
  }
  function liqLoader(col, scale) {
    return async () => {
      const t = await liqColumns();
      if (!t) return [];
      const di = t.head.indexOf('date'), ci = t.head.indexOf(col);
      if (ci < 0) return [];
      return t.rows.filter((c) => c[ci] !== '' && c[ci] != null).map((c) => [c[di], parseFloat(c[ci]) * scale]);
    };
  }
  function barsLoader(file, dir = 'data/bars') {
    return async () => {
      const txt = await getText([`./${dir}/${file}.csv`, `../${dir}/${file}.csv`]);
      if (!txt) return [];
      const lines = txt.trim().split(/\r?\n/);
      const head = lines[0].split(',');
      const di = head.indexOf('date'); const ci = head.indexOf('close');
      return lines.slice(1).map((ln) => { const c = ln.split(','); return [c[di], parseFloat(c[ci])]; });
    };
  }
  async function buildCatalog() {
    const [eia, fred, stocks, ppi, summary, barsIdx, eiaAn, liqAn] = await Promise.all([getJSON(EIA_URL), getJSON(FRED_URL), getJSON(STOCKS_URL),
      getJSON(PPI_URL), getJSON(SUMMARY_URL), getJSON(BARS_INDEX_URL), getJSON(EIA_AN_URL), getJSON(LIQ_AN_URL)]);
    await new Promise((r) => setTimeout(r, 0));
    const addEia = (k, s, src) => {
      if (!s || !s.series || !s.series.length) return;
      addSeries({ id: 'eia:' + k, label: s.label, group: `EIA weekly — ${s.group || 'Stocks'}`, unit: s.unit, source: src, eia: s,
        load: async () => (s.history && s.history.length ? s.history : s.series).map((o) => [o.period, o.value]) });
    };
    if (eia && eia.series) for (const [k, s] of Object.entries(eia.series)) addEia(k, s, 'EIA Open Data API v2');
    if (eiaAn && eiaAn.derived) for (const [k, s] of Object.entries(eiaAn.derived)) addEia(k, s, `Derived from EIA weekly data: ${s.formula || ''}`);
    if (eiaAn && eiaAn.surprise) {
      for (const [k, r] of Object.entries(eiaAn.surprise)) {
        const s = eia && eia.series && eia.series[k];
        if (!s || !s.history) continue;
        addSeries({ id: 'eiachg:' + k, label: `${r.label} — weekly change`, group: 'EIA weekly — changes (build/draw)', unit: r.unit, source: 'EIA Open Data API v2 (week-over-week)',
          load: async () => s.history.slice(1).map((o, i) => [o.period, o.value - s.history[i].value]) });
      }
    }
    // Markets: every Tabula symbol with a bar file (names and units from data/summary.json); the fixed list if that is missing
    const files = barsIdx && barsIdx.files ? new Set(barsIdx.files) : null;
    const sum = (summary && summary.series) || {};
    const mk = Object.keys(sum).filter((k) => !k.startsWith('S_') && (!files || files.has(k)));
    if (mk.length) {
      for (const k of mk.sort()) addSeries({ id: 'bar:' + k, label: `${sum[k].name || k}${sum[k].unit ? ` (${sum[k].unit})` : ''}`, group: 'Markets (daily closes)', unit: sum[k].unit || '', source: 'Tabula daily bars', load: barsLoader(k) });
    } else {
      for (const [f, label] of MARKET) addSeries({ id: 'bar:' + f, label, group: 'Markets (daily closes)', unit: '', source: 'Tabula daily bars', load: barsLoader(f) });
    }
    // Liquidity: Treasury and Fed cash, rates and the six contracts (data/liquidity/, W19)
    for (const [col, label, unit, scale] of LIQ_COLS) {
      addSeries({ id: 'liq:' + col, label: `${label} (${unit})`, group: 'Liquidity — Treasury & Fed (daily)', unit, source: 'NY Fed, Federal Reserve Board (FRED), TreasuryDirect, Daily Treasury Statement via data/liquidity/history.csv', load: liqLoader(col, scale) });
    }
    addSeries({ id: 'liq:sofr_tail', label: 'SOFR 99th percentile minus SOFR (bp)', group: 'Liquidity — Treasury & Fed (daily)', unit: 'bp', source: 'NY Fed Markets Data API',
      load: async () => { const a = await liqLoader('sofr_p99', 1)(); const b = new Map(await liqLoader('sofr', 1)()); return a.filter(([d]) => b.has(d)).map(([d, v]) => [d, +((v - b.get(d)) * 100).toFixed(1)]); } });
    for (const [c, label] of LIQ_FUT) {
      addSeries({ id: 'liqfut:' + c, label: `${c} — ${label}`, group: 'Liquidity — futures (daily closes)', unit: '', source: 'Exchange futures daily bars (data/liquidity/bars)', load: barsLoader(c, 'data/liquidity/bars') });
    }
    if (liqAn && liqAn.flows_weekly) {
      addSeries({ id: 'liqw:net', label: 'Net Treasury settlement cash per week ($ bn)', group: 'Liquidity — analytics (weekly)', unit: '$ bn', source: 'data/liquidity/analytics.json (TreasuryDirect, H.4.1)',
        load: async () => liqAn.flows_weekly.map((w) => [w.week, w.net_bn]) });
      addSeries({ id: 'liqw:pct', label: 'Net settlement cash per week (% of reserves)', group: 'Liquidity — analytics (weekly)', unit: '%', source: 'data/liquidity/analytics.json (TreasuryDirect, H.4.1)',
        load: async () => liqAn.flows_weekly.filter((w) => w.pct_reserves != null).map((w) => [w.week, w.pct_reserves]) });
    }
    if (fred && fred.series) {
      for (const [k, s] of Object.entries(fred.series)) {
        addSeries({ id: 'fred:' + k, label: `${s.title} [${k}]`, group: 'FRED', unit: '', source: 'FRED, Federal Reserve Bank of St. Louis',
          load: async () => Object.entries(s.observations || {}) });
      }
    }
    const tks = ((stocks && stocks.stocks) || []).map((s) => s.ticker).filter(Boolean).sort();
    const known = new Set(tks.map((t) => 'S_' + t.replace(':', '_')));
    for (const k of Object.keys(sum).filter((x) => x.startsWith('S_') && !known.has(x) && (!files || files.has(x))).sort()) {
      addSeries({ id: 'wl:' + k, label: `${k.slice(2)} — ${sum[k].name || k.slice(2)}`, group: 'Tabula watchlist (daily closes)', unit: sum[k].unit || '', source: 'Tabula daily bars', load: barsLoader(k) });
    }
    for (const tk of tks) {
      addSeries({ id: 'eq:' + tk, label: `${tk} share price`, group: 'Desk equities (daily closes)', unit: '$', source: 'Tabula daily bars',
        load: barsLoader('S_' + tk.replace(':', '_')) });
    }
    if (ppi && ppi.records) {
      for (const tk of (ppi.tickers || [])) {
        const rec = ppi.records[tk];
        const qs = (rec && rec.quarters) || [];
        const baseQ = [...qs].reverse().find((q) => q.ppi_idx > 0);
        if (!qs.length) continue;
        addSeries({ id: `ppi_eps_nom:${tk}`, label: `${tk} Diluted EPS (Nominal)`, group: 'Quarterly EPS & Revenue (Nominal / PPI-Adj)', unit: '$/sh', source: 'SEC XBRL / StockAnalysis',
          load: async () => qs.filter((q) => q.end && q.eps_nom != null).map((q) => [q.end, q.eps_nom]) });
        if (baseQ) {
          addSeries({ id: `ppi_eps_real:${tk}`, label: `${tk} Diluted EPS (PPI-Adj, ${baseQ.qkey})`, group: 'Quarterly EPS & Revenue (Nominal / PPI-Adj)', unit: '$/sh', source: `SEC XBRL + ${rec.ppi_series}`,
            load: async () => qs.filter((q) => q.end && q.eps_nom != null && q.ppi_idx > 0).map((q) => [q.end, +(q.eps_nom * (baseQ.ppi_idx / q.ppi_idx)).toFixed(4)]) });
        }
        addSeries({ id: `ppi_rev_nom:${tk}`, label: `${tk} Revenue (Nominal $mm)`, group: 'Quarterly EPS & Revenue (Nominal / PPI-Adj)', unit: '$mm', source: 'SEC XBRL / StockAnalysis',
          load: async () => qs.filter((q) => q.end && q.rev_nom != null).map((q) => [q.end, q.rev_nom]) });
        if (baseQ) {
          addSeries({ id: `ppi_rev_real:${tk}`, label: `${tk} Revenue (PPI-Adj $mm, ${baseQ.qkey})`, group: 'Quarterly EPS & Revenue (Nominal / PPI-Adj)', unit: '$mm', source: `SEC XBRL + ${rec.ppi_series}`,
            load: async () => qs.filter((q) => q.end && q.rev_nom != null && q.ppi_idx > 0).map((q) => [q.end, +(q.rev_nom * (baseQ.ppi_idx / q.ppi_idx)).toFixed(2)]) });
        }
      }
    }
  }

  // ---------- transforms ----------
  function resample(rows, freq) {
    if (freq === 'daily' || !rows.length) return rows;
    const out = new Map();
    for (const [d, v] of rows) {
      let key;
      if (freq === 'weekly') { const dt = new Date(d + 'T00:00:00Z'); const fri = (5 - dt.getUTCDay() + 7) % 7; key = addDays(d, fri); }
      else key = d.slice(0, 7) + '-01';
      out.set(key, v); // last observation in the bucket
    }
    return [...out.entries()].sort((a, b) => (a[0] < b[0] ? -1 : 1));
  }
  const periodsPerYear = (freq) => (freq === 'daily' ? 252 : freq === 'weekly' ? 52 : 12);
  function seasonalMean(rows, freq) {
    // mean of the same week (or month) in the 5 years BEFORE each date (no look-ahead); needs at least 3 prior years
    const key = (d) => (freq === 'monthly' ? d.slice(5, 7) : String(weekOfYear(d)));
    const byKey = new Map();
    rows.forEach(([d, v]) => { const k = key(d); if (!byKey.has(k)) byKey.set(k, []); byKey.get(k).push([+d.slice(0, 4), v]); });
    return rows.map(([d]) => {
      const y = +d.slice(0, 4);
      const peers = (byKey.get(key(d)) || []).filter(([py]) => py < y && py >= y - 5).map((x) => x[1]);
      return peers.length >= 3 ? peers.reduce((a, b) => a + b, 0) / peers.length : null;
    });
  }
  function transform(rows, t, freq, def) {
    const v = rows.map((r) => r[1]);
    const n = periodsPerYear(freq);
    let out;
    switch (t) {
      case 'diff': out = v.map((x, i) => (i ? x - v[i - 1] : null)); break;
      case 'pct': out = v.map((x, i) => (i && v[i - 1] ? (x / v[i - 1] - 1) * 100 : null)); break;
      case 'yoy': out = v.map((x, i) => (i >= n && v[i - n] ? (x / v[i - n] - 1) * 100 : null)); break;
      case 'seas': case 'seaspct': {
        const m = seasonalMean(rows, freq);
        out = v.map((x, i) => (m[i] == null ? null : t === 'seas' ? x - m[i] : (x / m[i] - 1) * 100));
        break;
      }
      case 'z': { const g = v.filter(isFinite); const mu = g.reduce((a, b) => a + b, 0) / g.length; const sd = Math.sqrt(g.reduce((a, b) => a + (b - mu) ** 2, 0) / (g.length - 1 || 1)); out = v.map((x) => (sd ? (x - mu) / sd : null)); break; }
      case 'idx': { const b = v.find((x) => isFinite(x) && x !== 0); out = v.map((x) => (b ? (x / b) * 100 : null)); break; }
      default: out = v.slice();
    }
    return rows.map((r, i) => [r[0], out[i]]);
  }
  function smooth(rows, k) {
    if (!k || k < 2) return rows;
    return rows.map((r, i) => { const w = rows.slice(Math.max(0, i - k + 1), i + 1).map((x) => x[1]).filter((x) => x != null && isFinite(x));
      return [r[0], i >= k - 1 && w.length === k ? w.reduce((a, b) => a + b, 0) / k : null]; });
  }

  // ---------- statistics ----------
  const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  const sd = (a) => { const m = mean(a); return Math.sqrt(a.reduce((x, y) => x + (y - m) ** 2, 0) / (a.length - 1 || 1)); };
  function pearson(x, y) { const mx = mean(x), my = mean(y); let n = 0, dx = 0, dy = 0; for (let i = 0; i < x.length; i++) { n += (x[i] - mx) * (y[i] - my); dx += (x[i] - mx) ** 2; dy += (y[i] - my) ** 2; } return dx && dy ? n / Math.sqrt(dx * dy) : null; }
  function ols(x, y) { const mx = mean(x), my = mean(y); let sxy = 0, sxx = 0; for (let i = 0; i < x.length; i++) { sxy += (x[i] - mx) * (y[i] - my); sxx += (x[i] - mx) ** 2; } const b = sxx ? sxy / sxx : null; const a = b == null ? null : my - b * mx; const r = pearson(x, y); return { a, b, r2: r == null ? null : r * r, n: x.length }; }
  function aligned(seriesList) {
    const maps = seriesList.map((s) => new Map(s.rows.filter((r) => r[1] != null && isFinite(r[1]))));
    const dates = [...maps[0].keys()].filter((d) => maps.every((m) => m.has(d))).sort();
    return { dates, cols: maps.map((m) => dates.map((d) => m.get(d))) };
  }

  // ---------- state ----------
  const S = {
    picks: [{ id: 'eia:crude_commercial', axis: 'y' }, { id: 'bar:WTI', axis: 'y1' }],
    freq: 'weekly', transform: 'level', smooth: 0, type: 'line', log: false, start: '', end: '',
    band: true, hlines: [], events: [], title: '', clickNotes: false, wtiOverlay: false,
  };
  let chart = null, scatter = null, lagChart = null, plotted = [];

  // ---------- UI ----------
  function injectStyle() {
    if (document.getElementById('wb-style')) return;
    const css = `#${HOST_ID} .wb-grid{display:grid;grid-template-columns:minmax(0,320px) minmax(0,1fr);gap:16px}
#${HOST_ID} .wb-side{display:flex;flex-direction:column;gap:10px;font-size:13px;min-width:0}
#${HOST_ID} .wb-side fieldset select{min-width:0}
#${HOST_ID} .wb-pick select:first-child{width:100%}
#${HOST_ID} label.wb-row{flex-wrap:nowrap;align-items:flex-start}
#${HOST_ID} .wb-side fieldset{border:1px solid rgba(0,0,0,.15);border-radius:6px;padding:8px}
#${HOST_ID} .wb-side legend{font-weight:600;padding:0 4px}
#${HOST_ID} .wb-row{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:4px 0}
#${HOST_ID} select,#${HOST_ID} input[type=text],#${HOST_ID} input[type=date],#${HOST_ID} input[type=number]{max-width:100%;font-size:12px}
#${HOST_ID} .wb-pick{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:4px;align-items:center;margin:3px 0}
#${HOST_ID} .wb-canvas{position:relative;height:460px}
#${HOST_ID} .wb-ana{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;margin-top:12px}
#${HOST_ID} .wb-wide{grid-column:1/-1;overflow-x:auto}
#${HOST_ID} table.wb-t{width:100%;border-collapse:collapse;font-size:12px}
#${HOST_ID} table.wb-t th,#${HOST_ID} table.wb-t td{padding:3px 6px;border-bottom:1px solid rgba(0,0,0,.08);text-align:right}
#${HOST_ID} table.wb-t th:first-child,#${HOST_ID} table.wb-t td:first-child{text-align:left}
#${HOST_ID} .wb-small{position:relative;height:240px}
#${HOST_ID} .wb-msg{font-size:12px;min-height:16px}
@media(max-width:900px){#${HOST_ID} .wb-grid,#${HOST_ID} .wb-ana{grid-template-columns:1fr}}`;
    document.head.appendChild(el('style', { id: 'wb-style', text: css }));
  }
  const sel = (opts, val, on, label) => { const s = el('select', { 'aria-label': label || 'Option', onchange: (e) => on(e.target.value) }); opts.forEach(([v, l]) => s.appendChild(el('option', { value: v, selected: v === val, text: l }))); return s; };
  function seriesSelect(val, on) {
    const s = el('select', { 'aria-label': 'Select series', onchange: (e) => on(e.target.value) });
    const groups = new Map();
    for (const d of CAT.values()) { if (!groups.has(d.group)) groups.set(d.group, []); groups.get(d.group).push(d); }
    for (const [g, ds] of groups) { const og = el('optgroup', { label: g }); ds.forEach((d) => og.appendChild(el('option', { value: d.id, selected: d.id === val, text: d.label }))); s.appendChild(og); }
    return s;
  }

  // delete one item of a chart list, with Undo (edUndo in app.js)
  function removeAt(list, i, label, side) {
    const [item] = list.splice(i, 1);
    const show = () => { renderControls(side); draw(); };
    show();
    side.querySelector('button').focus({ preventScroll: true }); // the pressed button is gone; keep the keyboard here
    window.edUndo(label, () => { list.splice(Math.min(i, list.length), 0, item); show(); });
  }

  function renderControls(side) {
    side.replaceChildren();
    // series
    const fs = el('fieldset', {}, el('legend', { text: 'Series' }));
    S.picks.forEach((p, i) => {
      fs.appendChild(el('div', { class: 'wb-pick' },
        seriesSelect(p.id, (v) => { p.id = v; draw(); }),
        sel([['y', 'Left'], ['y1', 'Right']], p.axis, (v) => { p.axis = v; draw(); }, `Axis for series ${i + 1}`),
        el('button', { type: 'button', class: 'btn-sm', title: 'Remove', 'aria-label': `Remove series ${i + 1}`, text: '×', onclick: () => removeAt(S.picks, i, `Removed the series ${(CAT.get(p.id) || { label: p.id }).label}.`, side) })));
    });
    if (S.picks.length < 8) fs.appendChild(el('button', { type: 'button', class: 'btn-sm', text: '+ Add series', onclick: () => { window.edUndoDrop(); S.picks.push({ id: 'bar:BRENT', axis: 'y1' }); renderControls(side); draw(); } }));
    side.appendChild(fs);
    // transform
    side.appendChild(el('fieldset', {}, el('legend', { text: 'Transform' }),
      el('div', { class: 'wb-row' }, 'Frequency', sel([['weekly', 'Weekly (Fri)'], ['monthly', 'Monthly'], ['daily', 'Daily']], S.freq, (v) => { S.freq = v; draw(); }, 'Frequency')),
      el('div', { class: 'wb-row' }, sel(TRANSFORMS, S.transform, (v) => { S.transform = v; draw(); }, 'Transform')),
      el('div', { class: 'wb-row' }, 'Moving average', sel([['0', 'None'], ['4', '4 periods'], ['13', '13 periods'], ['26', '26 periods'], ['52', '52 periods']], String(S.smooth), (v) => { S.smooth = +v; draw(); }, 'Moving average'))));
    // range
    const start = el('input', { type: 'date', 'aria-label': 'Start date', value: S.start, onchange: (e) => { S.start = e.target.value; draw(); } });
    const end = el('input', { type: 'date', 'aria-label': 'End date', value: S.end, onchange: (e) => { S.end = e.target.value; draw(); } });
    const quick = (yrs) => el('button', { type: 'button', class: 'btn-sm', text: yrs ? yrs + 'Y' : 'All', onclick: () => { S.start = yrs ? addDays(iso(new Date()), -365 * yrs) : ''; S.end = ''; renderControls(side); draw(); } });
    side.appendChild(el('fieldset', {}, el('legend', { text: 'Range & zoom' }),
      el('div', { class: 'wb-row' }, 'From', start), el('div', { class: 'wb-row' }, 'To', end),
      el('div', { class: 'wb-row' }, quick(1), quick(2), quick(5), quick(10), quick(0)),
      el('div', { class: 'wb-row muted', text: 'Drag on the chart to zoom, Shift+drag to pan, wheel to zoom.' }),
      el('div', { class: 'wb-row' }, el('button', { type: 'button', class: 'btn-sm', text: 'Reset zoom', onclick: () => chart && chart.resetZoom() }))));
    // style
    side.appendChild(el('fieldset', {}, el('legend', { text: 'Display' }),
      el('div', { class: 'wb-row' }, 'Type', sel([['line', 'Line'], ['area', 'Area'], ['bar', 'Bars']], S.type, (v) => { S.type = v; draw(); }, 'Chart type')),
      el('label', { class: 'wb-row' }, el('input', { type: 'checkbox', checked: S.log, onchange: (e) => { S.log = e.target.checked; draw(); } }), 'Log scale (left axis)'),
      el('label', { class: 'wb-row' }, el('input', { type: 'checkbox', checked: S.band, onchange: (e) => { S.band = e.target.checked; draw(); } }), 'Show 5-year seasonal band'),
      el('label', { class: 'wb-row', title: 'WTI weekly closing price in $/bbl on its own right-hand axis; not transformed and not included in the analytics' }, el('input', { type: 'checkbox', checked: S.wtiOverlay, onchange: (e) => { S.wtiOverlay = e.target.checked; draw(); } }), 'Overlay WTI weekly price ($/bbl)'),
      el('div', { class: 'wb-row' }, 'Title', el('input', { type: 'text', 'aria-label': 'Chart title', value: S.title, placeholder: 'Chart title', onchange: (e) => { S.title = e.target.value; draw(); } }))));
    // annotations
    const hv = el('input', { type: 'number', step: 'any', placeholder: 'value', 'aria-label': 'Horizontal line value' });
    const hl = el('input', { type: 'text', placeholder: 'label', 'aria-label': 'Horizontal line label' });
    const ha = sel([['y', 'Left'], ['y1', 'Right']], 'y', () => {}, 'Horizontal line axis');
    const ed = el('input', { type: 'date', 'aria-label': 'Event date' }); const el2 = el('input', { type: 'text', placeholder: 'event label', 'aria-label': 'Event label' });
    const list = el('div');
    S.hlines.forEach((h, i) => list.appendChild(el('div', { class: 'wb-row' }, `— ${h.label || ''} ${h.value} (${h.axis === 'y' ? 'L' : 'R'})`, el('button', { type: 'button', class: 'btn-sm', 'aria-label': `Remove line ${h.label || h.value}`, text: '×', onclick: () => removeAt(S.hlines, i, `Removed the line ${h.label || h.value}.`, side) }))));
    S.events.forEach((h, i) => list.appendChild(el('div', { class: 'wb-row' }, `| ${h.date} ${h.label || ''}`, el('button', { type: 'button', class: 'btn-sm', 'aria-label': `Remove event ${h.label || h.date}`, text: '×', onclick: () => removeAt(S.events, i, `Removed the event ${h.label || h.date}.`, side) }))));
    side.appendChild(el('fieldset', {}, el('legend', { text: 'Annotations' }),
      el('div', { class: 'wb-row' }, hv, ha), el('div', { class: 'wb-row' }, hl, el('button', { type: 'button', class: 'btn-sm', text: '+ Line', onclick: () => { if (hv.value !== '') { S.hlines.push({ value: +hv.value, label: hl.value, axis: ha.value }); renderControls(side); draw(); } } })),
      el('div', { class: 'wb-row' }, ed, el2, el('button', { type: 'button', class: 'btn-sm', text: '+ Event', onclick: () => { if (ed.value) { S.events.push({ date: ed.value, label: el2.value }); renderControls(side); draw(); } } })),
      el('label', { class: 'wb-row' }, el('input', { type: 'checkbox', checked: S.clickNotes, onchange: (e) => { S.clickNotes = e.target.checked; } }), 'Click the chart to add an event'),
      list));
    // recipes
    const saved = store.load();
    const name = el('input', { type: 'text', placeholder: 'chart name' });
    const pick = sel([['', 'Saved charts…'], ...Object.keys(saved).sort().map((k) => [k, k])], '', (v) => { if (v && saved[v]) { window.edUndoDrop(); Object.assign(S, JSON.parse(JSON.stringify(saved[v]))); renderControls(side); draw(); } });
    side.appendChild(el('fieldset', {}, el('legend', { text: 'Save, share & export' }),
      el('div', { class: 'wb-row' }, name, el('button', { type: 'button', class: 'btn-sm', text: 'Save', onclick: () => { if (!name.value) return; const s = store.load(); s[name.value] = S; msg(store.save(s) ? `Saved “${name.value}” in this browser.` : 'This browser blocks storage; use Copy link instead.'); renderControls(side); } })),
      el('div', { class: 'wb-row' }, pick, el('button', { type: 'button', class: 'btn-sm', text: 'Delete', onclick: () => {
        const s = store.load(); const k = pick.value; const kept = s[k];
        if (!k || !kept) return;
        delete s[k]; store.save(s); renderControls(side);
        window.edUndo(`Deleted the saved chart “${k}”.`, () => { const now = store.load(); if (!now[k]) { now[k] = kept; store.save(now); } renderControls(side); });
      } })),
      el('div', { class: 'wb-row' },
        el('button', { type: 'button', class: 'btn-sm', text: 'Copy link', onclick: copyLink }),
        el('button', { type: 'button', class: 'btn-sm', text: 'PNG', onclick: exportPNG }),
        el('button', { type: 'button', class: 'btn-sm', text: 'CSV', onclick: exportCSV }),
        el('button', { type: 'button', class: 'btn-sm', text: 'Recipe JSON', onclick: exportRecipe }))));
  }

  // ---------- drawing ----------
  let msgEl, canvas, statsBox, corrBox, lagBox, regBox, lagX, lagY, regX, regY, sourcesEl;
  const msg = (t) => { if (msgEl) msgEl.textContent = t; };

  async function draw() {
    if (!window.Chart) { msg('Chart library did not load.'); return; }
    msg('Loading…');
    const loaded = await Promise.all(S.picks.map(async (p) => ({ p, def: CAT.get(p.id), raw: CAT.has(p.id) ? await loadSeries(p.id) : [] })));
    await new Promise((r) => setTimeout(r, 0));
    plotted = loaded.filter((x) => x.def && x.raw.length).map(({ p, def, raw }, i) => {
      const freq = def.id.startsWith('eia:') && S.freq === 'daily' ? 'weekly' : S.freq;
      let rows = resample(raw, freq);
      rows = transform(rows, S.transform, freq, def);
      rows = smooth(rows, S.smooth);
      rows = rows.filter(([d]) => (!S.start || d >= S.start) && (!S.end || d <= S.end));
      return { p, def, rows, color: COLORS[i % COLORS.length] };
    });
    const missing = loaded.filter((x) => !x.def || !x.raw.length).map((x) => x.p.id);
    if (!plotted.length) { msg('No data for the selected series.'); return; }
    const labels = [...new Set(plotted.flatMap((s) => s.rows.map((r) => r[0])))].sort();
    await new Promise((r) => setTimeout(r, 0));
    const tLabel = (TRANSFORMS.find((t) => t[0] === S.transform) || [])[1];
    const datasets = plotted.map((s) => {
      // points only on the series' own dates: other series' dates are skipped over, but a missing value
      // (e.g. before a transform has enough history) breaks the line instead of being bridged
      return { label: `${s.def.label}${S.transform !== 'level' ? ' — ' + tLabel : ''}${S.smooth ? ` (${S.smooth}-period MA)` : ''}`,
        data: s.rows.map(([d, v]) => ({ x: d, y: v == null || !isFinite(v) ? null : v })), yAxisID: s.p.axis, borderColor: s.color, backgroundColor: s.color + (S.type === 'area' ? '33' : 'cc'),
        fill: S.type === 'area', type: S.type === 'bar' ? 'bar' : 'line', pointRadius: 0, borderWidth: 1.6, spanGaps: false, tension: 0.1 };
    });
    // seasonal band for the first EIA series
    const firstEia = plotted.find((s) => s.def.eia);
    if (S.band && firstEia && S.transform === 'level' && S.freq === 'weekly' && !S.smooth) {
      const bm = new Map(firstEia.def.eia.series.map((o) => [o.period, o]));
      const get = (k) => labels.map((d) => (bm.has(d) ? bm.get(d)[k] : null));
      const ax = firstEia.p.axis;
      datasets.push({ label: '5-year max (same week)', data: get('seasonal_max_5y'), yAxisID: ax, borderColor: 'rgba(31,78,121,.0)', backgroundColor: 'rgba(31,78,121,.12)', pointRadius: 0, fill: '+1', spanGaps: true, order: 10 });
      datasets.push({ label: '5-year min (same week)', data: get('seasonal_min_5y'), yAxisID: ax, borderColor: 'rgba(31,78,121,.0)', pointRadius: 0, fill: false, spanGaps: true, order: 10 });
      datasets.push({ label: '5-year mean (same week)', data: get('seasonal_mean_5y'), yAxisID: ax, borderColor: 'rgba(183,121,31,.9)', borderDash: [5, 4], pointRadius: 0, borderWidth: 1.2, fill: false, spanGaps: true, order: 9 });
    }
    let wtiLast = null;
    if (S.wtiOverlay && CAT.has('bar:WTI')) {
      // raw weekly close (last daily close of each Friday-ending week), on its own axis
      const wk = resample(await loadSeries('bar:WTI'), 'weekly').filter(([d]) => (!S.start || d >= S.start) && (!S.end || d <= S.end));
      const wm = new Map(wk);
      // place each week's close on the nearest chart date in that week (charts may be daily or monthly)
      const byLabel = labels.map((d) => {
        if (wm.has(d)) return wm.get(d);
        if (S.freq === 'weekly') return null;
        const fri = addDays(d, (5 - new Date(d + 'T00:00:00Z').getUTCDay() + 7) % 7);
        return S.freq === 'daily' ? (wm.get(fri) ?? null) : null;
      });
      const monthly = S.freq === 'monthly' ? labels.map((d) => { const inMonth = wk.filter(([w]) => w.slice(0, 7) === d.slice(0, 7)); return inMonth.length ? inMonth[inMonth.length - 1][1] : null; }) : null;
      datasets.push({ label: 'WTI weekly close ($/bbl)', data: monthly || byLabel, yAxisID: 'yw', borderColor: '#111111', backgroundColor: '#111111', borderWidth: 1.4, borderDash: [2, 2], pointRadius: 0, spanGaps: true, fill: false, type: 'line', order: 0 });
      wtiLast = wk.length ? wk[wk.length - 1] : null;
    }
    const usesRight = plotted.some((s) => s.p.axis === 'y1');
    const ann = {};
    S.hlines.forEach((h, i) => { ann['h' + i] = { type: 'line', yMin: h.value, yMax: h.value, yScaleID: h.axis, borderColor: '#555', borderDash: [4, 4], borderWidth: 1, label: { display: !!h.label, content: h.label, position: 'start', font: { size: 10 } } }; });
    S.events.forEach((e, i) => { const x = labels.find((d) => d >= e.date) || labels[labels.length - 1]; ann['e' + i] = { type: 'line', xMin: x, xMax: x, borderColor: '#9b1c1c', borderWidth: 1, label: { display: !!e.label, content: e.label || e.date, position: 'start', rotation: -90, font: { size: 10 } } }; });
    const sources = [...new Set([...plotted.map((s) => s.def.source), ...(S.wtiOverlay ? ['Tabula daily bars (WTI weekly close)'] : [])])];
    const usesFred = sources.some((s) => s.startsWith('FRED'));
    const subtitle = `Sources: ${sources.join('; ')}${usesFred ? '. This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.' : ''}`;
    if (chart) chart.destroy();
    await new Promise((r) => setTimeout(r, 0));
    chart = new window.Chart(canvas, {
      type: 'line',
      data: { labels, datasets },
      options: {
        animation: false, responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
        scales: {
          x: { ticks: { maxTicksLimit: 12, autoSkip: true } },
          y: { type: S.log ? 'logarithmic' : 'linear', position: 'left', title: { display: true, text: plotted.filter((s) => s.p.axis === 'y').map((s) => s.def.label).join(', ').slice(0, 60) } },
          ...(S.wtiOverlay ? { yw: { type: 'linear', position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'WTI weekly close ($/bbl)' }, ticks: { color: '#111111' } } } : {}),
          ...(usesRight ? { y1: { type: 'linear', position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: plotted.filter((s) => s.p.axis === 'y1').map((s) => s.def.label).join(', ').slice(0, 60) } } } : {}),
        },
        plugins: {
          title: { display: !!S.title, text: S.title, font: { size: 15 } },
          subtitle: { display: true, text: subtitle, position: 'bottom', font: { size: 10 } },
          legend: { labels: { boxWidth: 12, filter: (it) => !String(it.text).startsWith('5-year m') || it.text.includes('mean') } },
          zoom: { zoom: { drag: { enabled: true }, wheel: { enabled: true }, mode: 'x' }, pan: { enabled: true, modifierKey: 'shift', mode: 'x' } },
          annotation: { annotations: ann },
        },
        onClick: (evt) => {
          if (!S.clickNotes || !chart) return;
          const x = chart.scales.x.getValueForPixel(evt.x); const d = labels[Math.round(x)];
          if (!d) return;
          const label = window.prompt(`Event label for ${d}`, '');
          if (label === null) return;
          S.events.push({ date: d, label }); renderControls(document.querySelector(`#${HOST_ID} .wb-side`)); draw();
        },
      },
    });
    sourcesEl.textContent = subtitle;
    msg(`${plotted.length} series · ${labels.length} periods${wtiLast ? ` · WTI overlay, latest week ${wtiLast[0]}: $${fmt(wtiLast[1])}` : ''}${missing.length ? ' · no data for: ' + missing.join(', ') : ''}`);
    setTimeout(renderAnalytics, 0);
  }

  // ---------- analytics ----------
  function table(head, rows) {
    return el('table', { class: 'wb-t' }, el('thead', {}, el('tr', {}, head.map((h) => el('th', { text: h })))),
      el('tbody', {}, rows.map((r) => el('tr', {}, r.map((c) => el('td', { text: c }))))));
  }
  function seriesOptions(selEl, keep) {
    const prev = keep || selEl.value;
    selEl.replaceChildren(...plotted.map((s, i) => el('option', { value: String(i), text: s.def.label, selected: String(i) === prev })));
  }
  function renderAnalytics() {
    // descriptive statistics
    const stats = plotted.map((s) => {
      const v = s.rows.map((r) => r[1]).filter((x) => x != null && isFinite(x));
      if (v.length < 3) return [s.def.label, String(v.length), '—', '—', '—', '—', '—', '—', '—'];
      const last = v[v.length - 1];
      const pr = (v.filter((x) => x <= last).length / v.length) * 100;
      const tr = ols(v.map((_, i) => i), v);
      return [s.def.label, String(v.length), fmt(last), fmt(mean(v)), fmt(sd(v)), `${fmt(Math.min(...v))} – ${fmt(Math.max(...v))}`, fmt(pr, 0) + '%', fmt(tr.b, 3), fmt(last - v[0])];
    });
    statsBox.replaceChildren(el('h3', { text: 'Descriptive statistics (plotted values)' }),
      table(['Series', 'n', 'Latest', 'Mean', 'Std dev', 'Range', 'Latest pct rank', 'Trend / period', 'Change over range'], stats));
    // correlation matrix
    if (plotted.length >= 2) {
      const names = plotted.map((s, i) => `${i + 1}. ${s.def.label.slice(0, 28)}`);
      const rows = plotted.map((a, i) => [names[i], ...plotted.map((b, j) => { if (i === j) return '1.00'; const al = aligned([a, b]); return al.dates.length > 5 ? fmt(pearson(al.cols[0], al.cols[1]), 2) : '—'; })]);
      corrBox.replaceChildren(el('h3', { text: 'Correlation (Pearson, overlapping periods, current transform)' }), table(['Series', ...plotted.map((_, i) => String(i + 1))], rows),
        el('p', { class: 'muted', text: 'Tip: correlate changes (Δ or %) rather than levels; trending levels correlate spuriously.' }));
    } else corrBox.replaceChildren(el('p', { class: 'muted', text: 'Add a second series to see correlations, lead/lag and regression.' }));
    const two = (a, b) => { seriesOptions(a, a.value || '0'); seriesOptions(b, b.value || '1');
      if (plotted.length > 1 && a.value === b.value) b.value = a.value === '0' ? '1' : '0'; };
    two(lagX, lagY); two(regX, regY);
    renderLag(); renderReg();
  }
  function renderLag() {
    const a = plotted[+lagX.value], b = plotted[+lagY.value];
    const box = lagBox.querySelector('.wb-out'); box.replaceChildren();
    if (lagChart) { lagChart.destroy(); lagChart = null; }
    if (!a || !b || a === b) { box.appendChild(el('p', { class: 'muted', text: 'Pick two different series.' })); return; }
    const al = aligned([a, b]);
    if (al.dates.length < 20) { box.appendChild(el('p', { class: 'muted', text: 'Too few overlapping periods.' })); return; }
    const L = 12, lags = [], cors = [];
    for (let k = -L; k <= L; k++) {
      const x = [], y = [];
      for (let i = 0; i < al.dates.length; i++) { const j = i + k; if (j >= 0 && j < al.dates.length) { x.push(al.cols[0][i]); y.push(al.cols[1][j]); } }
      lags.push(k); cors.push(x.length > 10 ? pearson(x, y) : null);
    }
    let best = 0; cors.forEach((c, i) => { if (c != null && Math.abs(c) > Math.abs(cors[best] ?? 0)) best = i; });
    box.appendChild(el('p', { text: `Strongest: lag ${lags[best]} (${fmt(cors[best], 2)}). Positive lag = “${a.def.label}” leads “${b.def.label}” by that many periods.` }));
    const c = el('canvas'); box.appendChild(el('div', { class: 'wb-small' }, c));
    lagChart = new window.Chart(c, { type: 'bar', data: { labels: lags, datasets: [{ label: 'correlation', data: cors, backgroundColor: cors.map((_, i) => (i === best ? '#9b1c1c' : '#1f4e79aa')) }] },
      options: { animation: false, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { min: -1, max: 1 }, x: { title: { display: true, text: 'lag (periods)' } } } } });
  }
  function renderReg() {
    const a = plotted[+regX.value], b = plotted[+regY.value];
    const box = regBox.querySelector('.wb-out'); box.replaceChildren();
    if (scatter) { scatter.destroy(); scatter = null; }
    if (!a || !b || a === b) { box.appendChild(el('p', { class: 'muted', text: 'Pick two different series.' })); return; }
    const al = aligned([a, b]);
    if (al.dates.length < 10) { box.appendChild(el('p', { class: 'muted', text: 'Too few overlapping periods.' })); return; }
    const r = ols(al.cols[0], al.cols[1]);
    const sig = (v) => (v == null || !isFinite(v) ? '—' : Number(v.toPrecision(4)).toString());
    box.appendChild(el('p', { text: `${b.def.label} = ${sig(r.a)} + ${sig(r.b)} × ${a.def.label} · R² ${fmt(r.r2, 3)} · n ${r.n}` }));
    const pts = al.cols[0].map((x, i) => ({ x, y: al.cols[1][i] }));
    const xs = al.cols[0]; const lo = Math.min(...xs), hi = Math.max(...xs);
    const c = el('canvas'); box.appendChild(el('div', { class: 'wb-small' }, c));
    scatter = new window.Chart(c, { type: 'scatter', data: { datasets: [
      { label: 'observations', data: pts, backgroundColor: '#1f4e7988', pointRadius: 2 },
      { label: 'fit', type: 'line', data: [{ x: lo, y: r.a + r.b * lo }, { x: hi, y: r.a + r.b * hi }], borderColor: '#9b1c1c', pointRadius: 0 },
      { label: 'latest', data: [pts[pts.length - 1]], backgroundColor: '#b7791f', pointRadius: 5 },
    ] }, options: { animation: false, maintainAspectRatio: false, scales: { x: { title: { display: true, text: a.def.label } }, y: { title: { display: true, text: b.def.label } } } } });
  }

  // ---------- export ----------
  function download(name, blob) { const a = el('a', { href: URL.createObjectURL(blob), download: name }); document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500); }
  const slug = () => (S.title || 'energy-desk-chart').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 60);
  function exportPNG() {
    if (!chart) return;
    const src = chart.canvas; const c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
    const g = c.getContext('2d'); g.fillStyle = '#ffffff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(src, 0, 0);
    c.toBlob((b) => b && download(slug() + '.png', b), 'image/png');
  }
  function exportCSV() {
    if (!plotted.length) return;
    const labels = chart ? chart.data.labels : [];
    const maps = plotted.map((s) => new Map(s.rows));
    const esc = (t) => `"${String(t).replace(/"/g, '""')}"`;
    const ov = S.wtiOverlay && chart ? chart.data.datasets.find((x) => x.yAxisID === 'yw') : null;
    const lines = [['date', ...plotted.map((s) => esc(s.def.label)), ...(ov ? [esc(ov.label)] : [])].join(',')];
    labels.forEach((d, i) => lines.push([d, ...maps.map((m) => (m.has(d) && m.get(d) != null ? m.get(d) : '')), ...(ov ? [ov.data[i] ?? ''] : [])].join(',')));
    lines.push(''); lines.push(`# transform: ${S.transform}; frequency: ${S.freq}; moving average: ${S.smooth || 'none'}`);
    lines.push(`# ${sourcesEl.textContent}`);
    download(slug() + '.csv', new Blob([lines.join('\n')], { type: 'text/csv' }));
  }
  function exportRecipe() { download(slug() + '.json', new Blob([JSON.stringify(S, null, 2)], { type: 'application/json' })); }
  function copyLink() {
    const code = btoa(unescape(encodeURIComponent(JSON.stringify(S))));
    const url = `${location.origin}${location.pathname}#workbench?wb=${code}`;
    (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(() => msg('Link copied: it reopens this exact chart.'), () => { window.prompt('Copy this link', url); });
  }
  function readLink() {
    const m = /[?&]wb=([^&]+)/.exec(INITIAL_HASH);
    if (!m) return;
    try { Object.assign(S, JSON.parse(decodeURIComponent(escape(atob(m[1]))))); } catch (_) { /* ignore a broken link */ }
  }

  // ---------- init ----------
  async function init() {
    const host = document.getElementById(HOST_ID);
    if (!host || host.dataset.ready) return;
    host.dataset.ready = '1';
    injectStyle();
    if (window.Chart && window.ChartZoom) window.Chart.register(window.ChartZoom);
    if (window.Chart && window['chartjs-plugin-annotation']) window.Chart.register(window['chartjs-plugin-annotation']);
    await buildCatalog();
    S.start = addDays(iso(new Date()), -365 * 10); // default: the 10-year EIA history
    readLink();
    S.picks = S.picks.filter((p) => CAT.has(p.id));
    if (!S.picks.length && CAT.size) S.picks = [{ id: [...CAT.keys()][0], axis: 'y' }];
    const side = el('div', { class: 'wb-side' });
    canvas = el('canvas', { 'aria-label': 'Research chart' });
    msgEl = el('div', { class: 'wb-msg muted' });
    sourcesEl = el('div', { class: 'muted', style: 'font-size:11px' });
    statsBox = el('div', { class: 'wb-wide', tabindex: '0', role: 'region', 'aria-label': 'Statistics table' }); corrBox = el('div', { class: 'wb-wide', tabindex: '0', role: 'region', 'aria-label': 'Correlation table' });
    lagX = el('select', { 'aria-label': 'Lead/lag series X', onchange: renderLag }); lagY = el('select', { 'aria-label': 'Lead/lag series Y', onchange: renderLag });
    regX = el('select', { 'aria-label': 'Regression series X', onchange: renderReg }); regY = el('select', { 'aria-label': 'Regression series Y', onchange: renderReg });
    lagBox = el('div', {}, el('h3', { text: 'Lead / lag correlation' }), el('div', { class: 'wb-row' }, lagX, 'vs', lagY), el('div', { class: 'wb-out' }));
    regBox = el('div', {}, el('h3', { text: 'Regression (Y on X)' }), el('div', { class: 'wb-row' }, 'X', regX, 'Y', regY), el('div', { class: 'wb-out' }));
    host.replaceChildren(el('div', { class: 'wb-grid' }, side,
      el('div', {}, el('div', { class: 'wb-canvas' }, canvas), msgEl, sourcesEl,
        el('div', { class: 'wb-ana' }, statsBox, corrBox, lagBox, regBox))));
    renderControls(side);
    await new Promise((r) => setTimeout(r, 0));
    draw();
  }
  // draw when the EIA tab is first shown (a hidden canvas has no size)
  function watch() {
    const p = document.getElementById('panel-workbench') || document.getElementById('panel-eia');
    if (!p) { init(); return; }
    if (!p.hidden) { init(); return; }
    const mo = new MutationObserver(() => { if (!p.hidden) { mo.disconnect(); init(); } });
    mo.observe(p, { attributes: true, attributeFilter: ['hidden'] });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watch); else watch();
})();
