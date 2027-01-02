/* II. Markets → Board: every series with its analytics from data/markets/stats.json (pipeline/market_stats.py).
   dashboard-design: each number answers "compared to what" — the 1-day move in units of its own recent
   volatility, the close inside its 52-week range and its 5-year history, the gap to the 200-day average.
   Colour carries no meaning alone: signs, arrows and words go with it. Unusual moves (|z| ≥ 2.5) get a warm
   chip where they appear. Sortable headers (aria-sort), details on demand (EDPop), a cross-asset correlation
   grid with 60-day, 1-year and change views. Nothing here is a recommendation. */
(() => {
  if (window.MarketBoard) return;
  const A = () => window.EDApp;
  let stats = null, loading = null, sortKey = null, sortDir = -1, view = 'short';
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fin = (v) => v != null && isFinite(v);
  const MINUS = '\u2212';
  const sgn = (v, d = 2, u = '') => (fin(v) ? (v > 0 ? '+' : v < 0 ? MINUS : '') + Math.abs(v).toFixed(d) + u : '—');
  const pct = (v) => (fin(v) ? Math.round(v * 100) + '%' : '—');

  const COLS = [
    { k: 'key', h: 'Series', sort: (r) => r.label },
    { k: 'name', h: 'Name', sort: (r) => r.name },
    { k: 'close', h: 'Last', num: true, sort: (r) => r.s.close },
    { k: 'move', h: '1D', num: true, sort: (r) => r.st && r.st.move_1d },
    { k: 'z', h: 'Move in σ', num: true, sort: (r) => r.st && fin(r.st.z_1d) ? Math.abs(r.st.z_1d) : null, title: 'Last move ÷ standard deviation of the 60 moves before it' },
    { k: 'spark', h: '6 months' },
    { k: 'vol', h: 'Vol 20d', num: true, sort: (r) => r.st && r.st.vol20, title: 'Annualised: % a year, or bp a year for yields' },
    { k: 'pos', h: '52-wk range', sort: (r) => r.st && r.st.pos_52w },
    { k: 'pctl', h: '5-yr pctl', num: true, sort: (r) => r.st && r.st.pctl_5y },
    { k: 'gap', h: 'vs 200d', num: true, sort: (r) => r.st && r.st.gap_200d },
    { k: 'trend', h: 'Trend', sort: (r) => r.st && r.st.trend },
    { k: 'cw', h: 'ρ WTI', num: true, sort: (r) => r.st && r.st.corr_wti, title: '60-day correlation of daily moves with WTI' },
    { k: 'cs', h: 'ρ SPX', num: true, sort: (r) => r.st && r.st.corr_spx, title: '60-day correlation of daily moves with the S&P 500' },
    { k: 'chart', h: 'Chart' },
  ];

  function spark(arr, rate) {
    const xs = (arr || []).filter(fin);
    if (xs.length < 2) return '<span class="muted">—</span>';
    const W = 84, H = 22, lo = Math.min(...xs), hi = Math.max(...xs), span = hi - lo || 1;
    const pts = xs.map((v, i) => `${(i / (xs.length - 1) * W).toFixed(1)},${(H - 2 - (v - lo) / span * (H - 4)).toFixed(1)}`).join(' ');
    const first = xs[0], last = xs[xs.length - 1];
    const up = last >= first;
    const chg = rate ? (last - first) * 100 : (first !== 0 ? (last / first - 1) * 100 : null);
    const label = `Six-month closes, ${up ? 'higher' : 'lower'} than six months ago`;
    const svg = `<svg class="mb-spark ${up ? 'up' : 'down'}" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${label}${rate ? ' (yield)' : ''}"><polyline points="${pts}"/><circle cx="${W}" cy="${pts.split(' ').pop().split(',')[1]}" r="1.8"/></svg>`;
    return `<span class="mb-spark-cell">${svg}<span class="mb-spark-chg">${sgn(chg, rate ? 0 : 1, rate ? ' bp' : '%')}</span></span>`;
  }
  function rangeBar(p) {
    if (!fin(p)) return '<span class="muted">—</span>';
    const x = Math.max(0, Math.min(1, p));
    return `<span class="mb-range" role="img" aria-label="${Math.round(x * 100)}% of the way from the 52-week low to the high"><i style="left:${(x * 100).toFixed(1)}%"></i></span><span class="mb-range-n">${Math.round(x * 100)}</span>`;
  }
  function zChip(st) {
    if (!st || !fin(st.z_1d)) return '—';
    const z = st.z_1d, a = Math.abs(z), hot = a >= (stats.unusual_z || 2.5);
    return `<span class="mb-z${hot ? ' hot' : a >= 1.5 ? ' warm' : ''}">${z > 0 ? '▲' : z < 0 ? '▼' : ''}${a.toFixed(1)}σ</span>`;
  }
  const TREND = { up: ['▲ Up', 'Close above the 50-day average, 50-day above the 200-day'], down: ['▼ Down', 'Close below the 50-day average, 50-day below the 200-day'], mixed: ['◆ Mixed', 'The averages disagree'] };

  function rows() {
    const S = A().seriesMap();
    const cat = ($('#board-cat') || {}).value || 'all';
    const q = (($('#board-search') || {}).value || '').trim().toLowerCase();
    const only = $('#mb-unusual') && $('#mb-unusual').checked;
    const tr = ($('#mb-trend') || {}).value || 'all';
    const out = Object.entries(S).map(([k, s]) => ({ k, s, st: stats && stats.series[k], label: s.ticker || k.replace(/^S_/, ''), name: s.name || '' }))
      .filter((r) => {
        if (cat !== 'all' && A().categoryOf(r.k, r.s) !== cat) return false;
        if (q && !(r.k + ' ' + r.name + ' ' + (r.s.ticker || '')).toLowerCase().includes(q)) return false;
        if (only && !(r.st && fin(r.st.z_1d) && Math.abs(r.st.z_1d) >= (stats.unusual_z || 2.5))) return false;
        if (tr !== 'all' && !(r.st && r.st.trend === tr)) return false;
        return true;
      });
    if (sortKey) {
      const c = COLS.find((x) => x.k === sortKey);
      out.sort((a, b) => {
        const va = c.sort(a), vb = c.sort(b);
        if (va == null && vb == null) return 0;
        if (va == null) return 1;
        if (vb == null) return -1;
        return (typeof va === 'string' ? va.localeCompare(vb) : va - vb) * sortDir;
      });
    }
    return out;
  }

  function cells(r) {
    const { s, st } = r, rate = !!s.rate, d = rate ? 3 : 2;
    const fmt = A().fmtNum;
    const last = fmt(s.close, d) + (rate ? '%' : '');
    const mv = rate ? sgn(s.chg_bp, 1, ' bp') : sgn(s.chg_pct, 2, '%');
    const mvCls = (rate ? s.chg_bp : s.chg_pct) > 0 ? 'up' : (rate ? s.chg_bp : s.chg_pct) < 0 ? 'down' : '';
    const stale = st && st.current === false ? ` <span class="mb-stale" title="Last bar ${esc(st.last)}">stale</span>` : '';
    const t = st && st.trend ? TREND[st.trend] : null;
    return `
      <td><button type="button" class="tk-btn" data-open-tabula="${esc(r.k)}">${esc(r.label)}</button>${stale}</td>
      <td class="mb-name">${esc(r.name)}</td>
      <td class="num">${last}</td>
      <td class="num mb-dir ${mvCls}">${mv}</td>
      <td class="num" data-c="z">${zChip(st)}</td>
      <td>${st ? spark(st.spark, rate) : '—'}</td>
      <td class="num" data-c="vol">${st && fin(st.vol20) ? st.vol20.toFixed(rate ? 0 : 1) + (rate ? ' bp' : '%') : '—'}</td>
      <td class="mb-range-cell" data-c="pos">${st ? rangeBar(st.pos_52w) : '—'}</td>
      <td class="num" data-c="pctl">${st ? pct(st.pctl_5y) : '—'}</td>
      <td class="num" data-c="gap">${st ? sgn(st.gap_200d, rate ? 0 : 1, rate ? ' bp' : '%') : '—'}</td>
      <td data-c="trend">${t ? `<span class="mb-trend ${st.trend}" title="${esc(t[1])}">${t[0]}</span>` : '—'}</td>
      <td class="num">${st && fin(st.corr_wti) ? sgn(st.corr_wti, 2) : '—'}</td>
      <td class="num">${st && fin(st.corr_spx) ? sgn(st.corr_spx, 2) : '—'}</td>
      <td><button type="button" class="btn-sm" data-open-tabula="${esc(r.k)}" aria-label="Chart ${esc(r.label)} in Tabula">Chart</button></td>`;
  }

  function detail(r) {
    const st = r.st, D = stats.definitions || {}, rate = !!r.s.rate;
    if (!st) return { title: r.label, text: 'No analytics: ' + ((stats.missing.find((m) => m.key === r.k) || {}).reason || 'no bar file') + '.' };
    return {
      title: `${r.label} — ${r.name}`,
      rows: [
        ['Last bar', st.last + (st.current ? '' : ' (not current)')],
        ['1-day move', sgn(st.move_1d, rate ? 1 : 2, rate ? ' bp' : '%')],
        ['Move in σ', fin(st.z_1d) ? `${sgn(st.z_1d, 2)} (vs ${st.z_n} moves)` : '—'],
        ['Vol 20d / 60d', fin(st.vol20) ? `${st.vol20} / ${fin(st.vol60) ? st.vol60 : '—'} ${st.vol_unit}` : '—'],
        ['52-week position', pct(st.pos_52w)],
        ['5-year percentile', fin(st.pctl_5y) ? `${pct(st.pctl_5y)} of ${st.pctl_5y_n} closes` : `— (${st.pctl_5y_n} closes)`],
        ['vs 50d / 200d', `${sgn(st.gap_50d, 1)} / ${sgn(st.gap_200d, 1)} ${st.gap_unit}`],
        ['From 52-week high', rate ? sgn(st.dd_52w_bp, 0, ' bp') : sgn(st.dd_52w, 1, '%')],
        ['ρ WTI / ρ SPX (60d)', `${sgn(st.corr_wti, 2)} / ${sgn(st.corr_spx, 2)}`],
        ['Bars', `${st.n.toLocaleString()} since ${st.first}`],
      ],
      method: [D.z_1d, D.pctl_5y, D.trend, D.corr].filter(Boolean).join(' '),
      source: 'data/markets/stats.json, computed from data/bars/' + r.k + '.csv',
    };
  }

  function render() {
    const tb = $('#board-table tbody');
    if (!tb || !A()) return;
    if (!stats) { A().renderBoardPlain && A().renderBoardPlain(); return; }
    const list = rows();
    tb.innerHTML = list.map((r) => `<tr data-k="${esc(r.k)}">${cells(r)}</tr>`).join('') || `<tr><td colspan="${COLS.length}" class="muted">No series match these filters.</td></tr>`;
    tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => A().openInTabula(b.dataset.openTabula, false)));
    if (window.EDPop) list.forEach((r) => {
      const tr = tb.querySelector(`tr[data-k="${CSS.escape(r.k)}"]`);
      const cell = tr && tr.querySelector('[data-c="z"]');
      if (cell) { cell.tabIndex = 0; window.EDPop.attach(cell, () => detail(r)); }
    });
    const n = $('#mb-count');
    if (n) n.textContent = `${list.length} of ${Object.keys(A().seriesMap()).length} series · bars as of ${stats.as_of}`;
  }

  function head() {
    const thead = $('#board-table thead');
    thead.innerHTML = '<tr>' + COLS.map((c) => {
      const s = c.sort ? ` class="${c.num ? 'num ' : ''}sortable" tabindex="0" aria-sort="${sortKey === c.k ? (sortDir > 0 ? 'ascending' : 'descending') : 'none'}" data-k="${c.k}"` : (c.num ? ' class="num"' : '');
      return `<th scope="col"${s}${c.title ? ` title="${esc(c.title)}"` : ''}>${esc(c.h)}</th>`;
    }).join('') + '</tr>';
    thead.querySelectorAll('th.sortable').forEach((th) => {
      const go = () => {
        const k = th.dataset.k;
        if (sortKey === k) sortDir = -sortDir; else { sortKey = k; sortDir = ['key', 'name', 'trend'].includes(k) ? 1 : -1; }
        head(); render();
      };
      th.addEventListener('click', go);
      th.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
    });
  }

  function controls() {
    const box = $('#sub-markets-board .controls');
    if (!box || $('#mb-unusual')) return;
    box.insertAdjacentHTML('beforeend', `
      <select id="mb-trend" aria-label="Trend filter"><option value="all">Any trend</option><option value="up">Trend up</option><option value="down">Trend down</option><option value="mixed">Mixed</option></select>
      <label class="mb-check"><input type="checkbox" id="mb-unusual"> Unusual moves only (|z| ≥ ${stats.unusual_z})</label>
      <span class="muted mb-count" id="mb-count" aria-live="polite"></span>`);
    $('#mb-trend').addEventListener('change', render);
    $('#mb-unusual').addEventListener('change', render);
  }

  /* Cross-asset correlation grid: the benchmark series, 60 days against a year, and where that changed. */
  function matrixCard() {
    const M = stats.matrix;
    if (!M || !M.keys.length || $('#mb-matrix')) return;
    const card = document.createElement('article');
    card.className = 'card';
    card.id = 'mb-matrix';
    card.innerHTML = `<div class="card-head"><h2>Cross-Asset Correlation</h2>
        <div class="seg" role="radiogroup" aria-label="Correlation window">
          <button type="button" role="radio" aria-checked="true" data-v="short">${M.window_short} days</button>
          <button type="button" role="radio" aria-checked="false" data-v="long">${M.window_long} days</button>
          <button type="button" role="radio" aria-checked="false" data-v="delta">Change</button>
        </div></div>
      <p class="muted">Correlation of daily moves (log returns; basis-point changes for yields) between the benchmark series. <b>Change</b> is ${M.window_short} days minus ${M.window_long}; a shift of 0.30 or more is ringed. Select a number to see the pair behind it. Source: <code>data/markets/stats.json</code>, bars as of ${esc(stats.as_of)}.</p>
      <div class="table-wrap"><table class="mb-corr" aria-label="Cross-asset correlation matrix"><thead></thead><tbody></tbody></table></div>
      <div class="mb-corr-key" aria-hidden="true"><span>−1</span><i class="neg"></i><span>0</span><i class="pos"></i><span>+1</span></div>`;
    $('#sub-markets-board').append(card);
    card.querySelectorAll('.seg button').forEach((b) => b.addEventListener('click', () => {
      view = b.dataset.v;
      card.querySelectorAll('.seg button').forEach((x) => x.setAttribute('aria-checked', String(x === b)));
      drawMatrix();
    }));
    drawMatrix();
  }
  function drawMatrix() {
    const M = stats.matrix, t = $('#mb-matrix table');
    const val = (i, j) => {
      const a = M.short[i][j], b = M.long[i][j];
      if (view === 'short') return a;
      if (view === 'long') return b;
      return fin(a) && fin(b) ? a - b : null;
    };
    const lab = (k) => k.replace(/^S_/, '');
    t.tHead.innerHTML = '<tr><th scope="col"><span class="sr-only">Series</span></th>' + M.keys.map((k) => `<th scope="col" class="num">${esc(lab(k))}</th>`).join('') + '</tr>';
    t.tBodies[0].innerHTML = M.keys.map((ki, i) => `<tr><th scope="row">${esc(lab(ki))}</th>` + M.keys.map((kj, j) => {
      const v = val(i, j);
      if (i === j) return '<td class="num mb-diag">·</td>';
      if (!fin(v)) return '<td class="num muted">—</td>';
      const a = Math.min(1, Math.abs(v)), tone = v >= 0 ? 'pos' : 'neg';
      const ring = view === 'delta' && Math.abs(v) >= 0.3 ? ' ring' : '';
      return `<td class="num mb-c ${tone}${ring}" style="--a:${(a * 55).toFixed(0)}%" title="${esc(lab(ki))} vs ${esc(lab(kj))}: ${sgn(v, 2)}"><button type="button" class="mb-pair" data-a="${esc(ki)}" data-b="${esc(kj)}" aria-label="Open the pair view for ${esc(lab(ki))} and ${esc(lab(kj))}, correlation ${sgn(v, 2)}">${sgn(v, 2)}</button></td>`;
    }).join('') + '</tr>').join('');
    t.tBodies[0].onclick = (e) => { const b = e.target.closest('.mb-pair'); if (b && window.EDPair) window.EDPair.open(b.dataset.a, b.dataset.b); };
  }

  async function load() {
    if (stats) return stats;
    if (!loading) loading = (A() ? A().getJSON('./data/markets/stats.json') : Promise.resolve(null)).then((d) => { stats = d; return d; });
    return loading;
  }
  async function show() {
    await load();
    if (!stats) return;
    controls(); head(); render(); matrixCard();
  }
  window.MarketBoard = { show, render: () => (stats ? render() : show()), load, stats: () => stats };
})();
