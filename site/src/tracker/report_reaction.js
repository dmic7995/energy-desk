/* Report-day reaction: how prices moved on the day each weekly EIA report came out.
   Inventory data: data/eia/inventories_5y.json ("history", weekly, week ending Friday).
   Prices: data/bars/<WTI|BRENT>.csv daily closes; FRED DHHNGSP (Henry Hub) for natural gas.
   Release day (approximation from the EIA schedule): petroleum report = Wednesday after the week ends,
   natural-gas storage = Thursday; if no price exists that day (holiday), the next trading day is used.
   Reaction = close on release day vs the previous trading day's close.
   Surprise proxy = the week's change minus the average change for the same week in the 5 prior years
   (no look-ahead; at least 3 prior years). Analyst consensus is not used (not freely available).
   All output is built from DOM text nodes and canvas. */
(() => {
  'use strict';
  const HOST_ID = 'report-reaction';
  const PRICE = {
    'bar:WTI': 'WTI crude ($/bbl)', 'bar:BRENT': 'Brent crude ($/bbl)', 'fred:DHHNGSP': 'Henry Hub natural gas ($/MMBtu)',
  };
  const DEFAULT_PRICE = { natural_gas_working: 'fred:DHHNGSP' };
  const RELEASE_OFFSET = { natural_gas_working: 6 }; // days after the Friday week-end; petroleum = 5 (Wednesday)
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'class') n.className = v; else if (k === 'text') n.textContent = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else if (v !== false && v != null) n.setAttribute(k, v === true ? '' : v);
    }
    kids.flat().forEach((k) => k != null && n.appendChild(typeof k === 'string' ? document.createTextNode(k) : k));
    return n;
  };
  const fmt = (v, d = 2) => (v == null || !isFinite(v) ? '—' : v.toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: d }));
  const iso = (d) => d.toISOString().slice(0, 10);
  const addDays = (s, n) => { const d = new Date(s + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return iso(d); };
  const weekOfYear = (s) => { const d = new Date(s + 'T00:00:00Z'); const j = new Date(Date.UTC(d.getUTCFullYear(), 0, 1)); return Math.min(52, Math.floor((d - j) / 864e5 / 7) + 1); };
  async function getJSON(urls) { for (const u of urls) { try { const r = await fetch(u, { cache: 'no-cache' }); if (r.ok) return await r.json(); } catch (_) { /* next */ } } return null; }
  async function getText(urls) { for (const u of urls) { try { const r = await fetch(u, { cache: 'no-cache' }); if (r.ok) return await r.text(); } catch (_) { /* next */ } } return null; }

  let EIA = null, FRED = null;
  const priceCache = new Map();
  async function prices(id) {
    if (priceCache.has(id)) return priceCache.get(id);
    let rows = [];
    if (id.startsWith('bar:')) {
      const f = id.slice(4);
      const txt = await getText([`./data/bars/${f}.csv`, `../data/bars/${f}.csv`]);
      if (txt) {
        const lines = txt.trim().split(/\r?\n/); const h = lines[0].split(',');
        const di = h.indexOf('date'), ci = h.indexOf('close');
        rows = lines.slice(1).map((l) => { const c = l.split(','); return [c[di], parseFloat(c[ci])]; });
      }
    } else if (id.startsWith('fred:') && FRED && FRED.series) {
      rows = Object.entries((FRED.series[id.slice(5)] || {}).observations || {});
    }
    rows = rows.filter((r) => r[0] && isFinite(r[1])).sort((a, b) => (a[0] < b[0] ? -1 : 1));
    priceCache.set(id, rows);
    return rows;
  }

  // ---------- statistics ----------
  const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  function ols(x, y) {
    const mx = mean(x), my = mean(y); let sxy = 0, sxx = 0, syy = 0;
    for (let i = 0; i < x.length; i++) { sxy += (x[i] - mx) * (y[i] - my); sxx += (x[i] - mx) ** 2; syy += (y[i] - my) ** 2; }
    const b = sxx ? sxy / sxx : null; const r = sxx && syy ? sxy / Math.sqrt(sxx * syy) : null;
    // standard error of the slope, for a t-statistic
    let se = null;
    if (b != null && x.length > 2) { const a = my - b * mx; let sse = 0; for (let i = 0; i < x.length; i++) sse += (y[i] - a - b * x[i]) ** 2; se = Math.sqrt(sse / (x.length - 2) / sxx); }
    return { a: b == null ? null : my - b * mx, b, r, r2: r == null ? null : r * r, t: se ? b / se : null, n: x.length };
  }

  // ---------- core calculation ----------
  async function events(seriesId, priceId, unitScale) {
    const s = EIA.series[seriesId];
    const hist = (s.history && s.history.length ? s.history : s.series).map((o) => [o.period, o.value]);
    const px = await prices(priceId);
    const pxDates = px.map((r) => r[0]);
    const pxIdx = new Map(px.map((r, i) => [r[0], i]));
    const offset = RELEASE_OFFSET[seriesId] ?? 5;
    // weekly changes and the prior-5-year same-week average change
    const ch = hist.map(([d, v], i) => [d, i ? v - hist[i - 1][1] : null]).filter((r) => r[1] != null);
    const byWk = new Map();
    ch.forEach(([d, c]) => { const k = weekOfYear(d); if (!byWk.has(k)) byWk.set(k, []); byWk.get(k).push([+d.slice(0, 4), c]); });
    const out = [];
    for (const [d, c] of ch) {
      const y = +d.slice(0, 4);
      const peers = (byWk.get(weekOfYear(d)) || []).filter(([py]) => py < y && py >= y - 5).map((p) => p[1]);
      const normal = peers.length >= 3 ? mean(peers) : null;
      // release day: scheduled weekday, or the next day with a price
      const sched = addDays(d, offset);
      let k = pxDates.findIndex((pd) => pd >= sched);
      if (k <= 0 || pxDates[k] > addDays(sched, 4)) continue; // no price yet, or a gap too long to trust
      const p1 = px[k][1], p0 = px[k - 1][1];
      out.push({ week: d, release: pxDates[k], shifted: pxDates[k] !== sched, change: c / unitScale,
        normal: normal == null ? null : normal / unitScale, surprise: normal == null ? null : (c - normal) / unitScale,
        pct: (p1 / p0 - 1) * 100, abs: p1 - p0, close: p1 });
    }
    return out;
  }

  // ---------- UI ----------
  const S = { series: 'crude_commercial', price: 'bar:WTI', x: 'surprise', y: 'pct', years: 5 };
  let scatter = null, bars = null, last = [];
  function injectStyle() {
    if (document.getElementById('rr-style')) return;
    document.head.appendChild(el('style', { id: 'rr-style', text:
`#${HOST_ID} .rr-ctl{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;font-size:13px;margin-bottom:8px}
#${HOST_ID} .rr-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px}
#${HOST_ID} .rr-box{position:relative;height:330px}
#${HOST_ID} .rr-kpi{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:13px;margin:6px 0 10px}
#${HOST_ID} .rr-kpi b{font-size:15px}
#${HOST_ID} table{width:100%;border-collapse:collapse;font-size:12px}
#${HOST_ID} th,#${HOST_ID} td{padding:3px 6px;border-bottom:1px solid rgba(0,0,0,.08);text-align:right}
#${HOST_ID} th:first-child,#${HOST_ID} td:first-child{text-align:left}
@media(max-width:900px){#${HOST_ID} .rr-grid{grid-template-columns:1fr}}` }));
  }
  const sel = (opts, val, on) => { const s = el('select', { onchange: (e) => on(e.target.value) }); opts.forEach(([v, l]) => s.appendChild(el('option', { value: v, selected: v === val, text: l }))); return s; };

  async function render(host) {
    const s = EIA.series[S.series];
    const gas = S.series === 'natural_gas_working';
    const unitScale = gas ? 1 : 1000; // thousand barrels -> million barrels; gas stays in Bcf
    const unit = gas ? 'Bcf' : 'million bbl';
    let ev = await events(S.series, S.price, unitScale);
    const cutoff = addDays(iso(new Date()), -365 * S.years);
    ev = ev.filter((e) => e.week >= cutoff);
    last = ev;
    const usable = ev.filter((e) => e[S.x] != null && isFinite(e[S.y]));
    const xs = usable.map((e) => e[S.x]), ys = usable.map((e) => e[S.y]);
    const r = usable.length > 5 ? ols(xs, ys) : null;
    // sign check: a larger-than-normal build should go with a falling price
    const signed = usable.filter((e) => e[S.x] !== 0 && e[S.y] !== 0);
    const hit = signed.length ? signed.filter((e) => Math.sign(e[S.x]) !== Math.sign(e[S.y])).length / signed.length : null;
    const yLab = S.y === 'pct' ? `${PRICE[S.price]} change on report day (%)` : `${PRICE[S.price]} change on report day ($)`;
    const xLab = S.x === 'surprise' ? `Build (+) / draw (−) vs 5-year normal for the week (${unit})` : `Weekly build (+) / draw (−) (${unit})`;

    const kpi = host.querySelector('.rr-kpi');
    kpi.replaceChildren(
      el('span', {}, 'Reports: ', el('b', { text: String(usable.length) })),
      el('span', {}, 'Slope: ', el('b', { text: r ? `${fmt(r.b, 3)} ${S.y === 'pct' ? '%' : '$'} per ${unit}` : '—' })),
      el('span', {}, 't-stat: ', el('b', { text: r && r.t != null ? fmt(r.t, 2) : '—' })),
      el('span', {}, 'R²: ', el('b', { text: r ? fmt(r.r2, 3) : '—' })),
      el('span', {}, 'Moved the "expected" way: ', el('b', { text: hit == null ? '—' : `${fmt(hit * 100, 0)}%` })),
    );
    host.querySelector('.rr-note').textContent =
      `Expected way = price fell on a bigger-than-normal build and rose on a bigger-than-normal draw. ` +
      `A slope near zero with a t-stat between −2 and 2 means no reliable reaction in this window. ` +
      `Release day: ${gas ? 'Thursday' : 'Wednesday'} after the week ends, or the next trading day (${ev.filter((e) => e.shifted).length} shifted weeks). ` +
      `Daily closes include other news from that day; intraday data would isolate the release.`;

    // scatter
    const recentCut = addDays(iso(new Date()), -365);
    const old = usable.filter((e) => e.week < recentCut), rec = usable.filter((e) => e.week >= recentCut);
    const pt = (e) => ({ x: e[S.x], y: e[S.y], week: e.week, release: e.release });
    const lo = Math.min(...xs), hi = Math.max(...xs);
    if (scatter) scatter.destroy();
    scatter = new window.Chart(host.querySelector('.rr-scatter'), {
      type: 'scatter',
      data: { datasets: [
        { label: 'Earlier reports', data: old.map(pt), backgroundColor: '#1f4e7966', pointRadius: 3 },
        { label: 'Past 52 weeks', data: rec.map(pt), backgroundColor: '#9b1c1c', pointRadius: 3.5 },
        ...(r ? [{ label: 'Fit', type: 'line', data: [{ x: lo, y: r.a + r.b * lo }, { x: hi, y: r.a + r.b * hi }], borderColor: '#b7791f', borderWidth: 2, pointRadius: 0 }] : []),
      ] },
      options: { animation: false, maintainAspectRatio: false,
        plugins: { tooltip: { callbacks: { label: (c) => (c.raw.week ? `week ${c.raw.week} (released ${c.raw.release}): ${fmt(c.raw.x, 2)} ${unit}, ${fmt(c.raw.y, 2)}${S.y === 'pct' ? '%' : ' $'}` : '') } } },
        scales: { x: { title: { display: true, text: xLab } }, y: { title: { display: true, text: yLab } } } },
    });
    // recent reactions as bars
    const tail = usable.slice(-26);
    if (bars) bars.destroy();
    bars = new window.Chart(host.querySelector('.rr-bars'), {
      type: 'bar',
      data: { labels: tail.map((e) => e.release), datasets: [
        { label: yLab, data: tail.map((e) => e[S.y]), yAxisID: 'y', backgroundColor: tail.map((e) => (e[S.y] >= 0 ? '#2f6f4fcc' : '#9b1c1ccc')) },
        { label: xLab, type: 'line', data: tail.map((e) => e[S.x]), yAxisID: 'y1', borderColor: '#1f4e79', pointRadius: 2, borderWidth: 1.5 },
      ] },
      options: { animation: false, maintainAspectRatio: false, plugins: { legend: { labels: { boxWidth: 10, font: { size: 10 } } } },
        scales: { x: { ticks: { maxRotation: 60, autoSkip: true, maxTicksLimit: 13 } }, y: { title: { display: true, text: S.y === 'pct' ? '%' : '$' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: unit } } } },
    });
    // table of the latest 12 reports
    const tb = host.querySelector('.rr-table tbody');
    tb.replaceChildren(...usable.slice(-12).reverse().map((e) => el('tr', {},
      el('td', { text: e.week }), el('td', { text: e.release + (e.shifted ? ' *' : '') }),
      el('td', { text: fmt(e.change, 2) }), el('td', { text: fmt(e.normal, 2) }), el('td', { text: fmt(e.surprise, 2) }),
      el('td', { text: fmt(e.close, 2) }), el('td', { text: fmt(e.pct, 2) + '%' }))));
    host.querySelector('.rr-unit').textContent = `(${unit}; * = release moved to the next trading day)`;
    const src = S.price.startsWith('fred:') ? 'FRED (Henry Hub spot). This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.' : 'Tabula daily bars';
    host.querySelector('.rr-src').textContent = `Sources: EIA Open Data API v2 (weekly inventories); ${src}.`;
  }

  function exportCSV() {
    if (!last.length) return;
    const lines = ['week_ending,release_day,shifted,weekly_change,normal_change_5y,surprise,close,change_pct,change_abs'];
    last.forEach((e) => lines.push([e.week, e.release, e.shifted ? 1 : 0, e.change, e.normal ?? '', e.surprise ?? '', e.close, e.pct.toFixed(4), e.abs.toFixed(4)].join(',')));
    lines.push(`# ${S.series} vs ${S.price}; surprise = change minus prior-5-year same-week average change`);
    const a = el('a', { href: URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' })), download: `report-day-${S.series}-${S.price.replace(':', '-')}.csv` });
    document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }

  async function init() {
    const host = document.getElementById(HOST_ID);
    if (!host || host.dataset.ready || !window.Chart) return;
    host.dataset.ready = '1';
    injectStyle();
    [EIA, FRED] = await Promise.all([getJSON(['./data/eia/inventories_5y.json', '../data/eia/inventories_5y.json']), getJSON(['./data/fincept/fred_series.json', '../data/fincept/fred_series.json'])]);
    if (!EIA || !EIA.series) { host.replaceChildren(el('p', { class: 'muted', text: 'EIA inventory data is not available.' })); return; }
    const seriesOpts = Object.entries(EIA.series).filter(([, s]) => (s.history || s.series || []).length).map(([k, s]) => [k, s.label]);
    const priceOpts = Object.entries(PRICE).filter(([k]) => !k.startsWith('fred:') || (FRED && FRED.series && FRED.series[k.slice(5)]));
    const redraw = () => render(host);
    const ctl = el('div', { class: 'rr-ctl' },
      el('label', {}, 'Inventory ', sel(seriesOpts, S.series, (v) => {
        S.series = v;
        const want = DEFAULT_PRICE[v];
        if (want && priceOpts.some((p) => p[0] === want)) S.price = want;      // gas storage -> Henry Hub
        else if (!want && S.price.startsWith('fred:')) S.price = 'bar:WTI';     // back to an oil price
        host.querySelector('.rr-price').value = S.price; redraw();
      })),
      el('label', {}, 'Price ', (() => { const s = sel(priceOpts, S.price, (v) => { S.price = v; redraw(); }); s.className = 'rr-price'; return s; })()),
      el('label', {}, 'X ', sel([['surprise', 'vs 5-year normal (surprise proxy)'], ['change', 'raw build / draw']], S.x, (v) => { S.x = v; redraw(); })),
      el('label', {}, 'Y ', sel([['pct', '% change'], ['abs', '$ change']], S.y, (v) => { S.y = v; redraw(); })),
      el('label', {}, 'Window ', sel([['2', '2 years'], ['5', '5 years'], ['10', '10 years']], String(S.years), (v) => { S.years = +v; redraw(); })),
      el('button', { type: 'button', class: 'btn-sm', text: 'CSV', onclick: exportCSV }));
    host.replaceChildren(ctl, el('div', { class: 'rr-kpi' }), el('p', { class: 'muted rr-note', style: 'font-size:12px' }),
      el('div', { class: 'rr-grid' },
        el('div', {}, el('h4', { text: 'Surprise vs price move (each dot = one report)' }), el('div', { class: 'rr-box' }, el('canvas', { class: 'rr-scatter', 'aria-label': 'Report-day scatter' }))),
        el('div', {}, el('h4', { text: 'Last 26 reports' }), el('div', { class: 'rr-box' }, el('canvas', { class: 'rr-bars', 'aria-label': 'Recent report-day moves' })))),
      el('h4', {}, 'Latest 12 reports ', el('span', { class: 'muted rr-unit', style: 'font-weight:normal;font-size:12px' })),
      el('div', { style: 'overflow-x:auto' }, el('table', { class: 'rr-table' },
        el('thead', {}, el('tr', {}, ['Week ending', 'Release day', 'Change', '5-yr normal', 'Surprise', 'Close', 'Move'].map((h) => el('th', { text: h })))), el('tbody'))),
      el('p', { class: 'muted rr-src', style: 'font-size:11px' }));
    redraw();
  }
  function watch() {
    const p = document.getElementById('panel-workbench');
    if (!p || !p.hidden) { init(); return; }
    const mo = new MutationObserver(() => { if (!p.hidden) { mo.disconnect(); init(); } });
    mo.observe(p, { attributes: true, attributeFilter: ['hidden'] });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watch); else watch();
})();
