/* Live crypto trade tape (Bitcoin, Ethereum, Monero): every trade as the exchange prints it, streamed
   straight into the browser. Sources (public market data, no key): Coinbase Exchange "matches" channel
   (BTC-USD, ETH-USD) and Kraken WebSocket v2 "trade" channel (BTC/USD, ETH/USD, XMR/USD). Coinbase does not
   list Monero, so XMR streams from Kraken only. Nothing is stored on a server; the tape lives in this tab.
   Aggressor side: Coinbase reports the maker's side, so the aggressor is the opposite side; Kraken reports
   the taker's side directly. Trades are grouped client-side into 1s / 5s / 15s / 1m bars with buy and sell
   volume, delta (buy minus sell) and cumulative delta. All text is set with textContent. */
(() => {
  'use strict';
  const HOST_ID = 'btc-tape';
  const MAX_TICKS = 200000;           // about a busy day of Coinbase BTC-USD trades
  const ASSETS = {
    BTC: { name: 'Bitcoin', dp: 2, sizeDp: 6, venues: { coinbase: 'BTC-USD', kraken: 'BTC/USD' } },
    ETH: { name: 'Ethereum', dp: 2, sizeDp: 5, venues: { coinbase: 'ETH-USD', kraken: 'ETH/USD' } },
    XMR: { name: 'Monero', dp: 2, sizeDp: 4, venues: { kraken: 'XMR/USD' } },
  };
  const SOURCES = {
    coinbase: { label: 'Coinbase', url: 'wss://ws-feed.exchange.coinbase.com',
      sub: (sym) => ({ type: 'subscribe', product_ids: [sym], channels: ['matches', 'heartbeat'] }) },
    kraken: { label: 'Kraken', url: 'wss://ws.kraken.com/v2',
      sub: (sym) => ({ method: 'subscribe', params: { channel: 'trade', symbol: [sym], snapshot: true } }) },
  };
  const sym = () => ASSETS[S.asset].venues[S.source];
  const feedLabel = () => `${SOURCES[S.source].label} ${sym()}`;
  const RES = [['tick', 'Every trade'], ['1', '1 second'], ['5', '5 seconds'], ['15', '15 seconds'], ['60', '1 minute']];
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
  // Formatters are built once; toLocaleString with options builds a new one per call.
  const NUM_FMT = new Map();
  const fmt = (v, d = 2) => {
    if (v == null || !isFinite(v)) return '—';
    if (!NUM_FMT.has(d)) NUM_FMT.set(d, new Intl.NumberFormat(undefined, { minimumFractionDigits: d, maximumFractionDigits: d }));
    return NUM_FMT.get(d).format(v);
  };
  const HMS_FMT = new Intl.DateTimeFormat(undefined, { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
  const hms = (ms, withMs) => { const d = new Date(ms); const s = HMS_FMT.format(d);
    return withMs ? `${s}.${String(d.getMilliseconds()).padStart(3, '0')}` : s; };

  const S = { asset: 'BTC', source: 'coinbase', res: '1', ws: null, ticks: [], lastId: null, gaps: 0, missed: 0, lat: [],
    status: 'idle', retry: 0, want: false, drawPending: false };
  let priceChart = null, flowChart = null, host = null;

  // ---------- parsing ----------
  function parse(src, msg, want) {
    const out = [];
    if (src === 'coinbase') {
      if ((msg.type === 'match' || msg.type === 'last_match') && msg.product_id === want) {
        out.push({ id: +msg.trade_id, ts: Date.parse(msg.time), us: msg.time, price: +msg.price, size: +msg.size,
          side: msg.side === 'buy' ? 'sell' : 'buy' }); // maker side -> aggressor
      }
    } else if (src === 'kraken') {
      if (msg.channel === 'trade' && Array.isArray(msg.data)) {
        for (const t of msg.data) if (!want || t.symbol === want) out.push({ id: +t.trade_id, ts: Date.parse(t.timestamp), us: t.timestamp,
          price: +t.price, size: +t.qty, side: t.side === 'buy' ? 'buy' : 'sell' });
      }
    }
    return out.filter((t) => isFinite(t.price) && t.price > 0 && isFinite(t.size) && t.size > 0 && isFinite(t.ts));
  }

  function add(trades) {
    const now = Date.now();
    for (const t of trades) {
      if (S.lastId != null && t.id <= S.lastId) continue;          // duplicate or replay
      if (S.lastId != null && t.id > S.lastId + 1) { S.gaps += 1; S.missed += t.id - S.lastId - 1; }
      S.lastId = t.id;
      S.ticks.push(t);
      document.dispatchEvent(new CustomEvent('ed:trade', { detail: { asset: S.asset, price: t.price, ts: t.ts } }));
      S.lat.push(now - t.ts);
    }
    if (S.ticks.length > MAX_TICKS) S.ticks.splice(0, S.ticks.length - MAX_TICKS);
    if (S.lat.length > 500) S.lat.splice(0, S.lat.length - 500);
    scheduleDraw();
  }

  // ---------- connection ----------
  function connect() {
    disconnect(false);
    S.want = true;
    const src = S.source, cfg = SOURCES[src], want = sym(), label = feedLabel();
    const url = window.__BTC_TAPE_TEST_WS || cfg.url; // test hook (local mock server)
    setStatus(`connecting to ${label}…`);
    let ws;
    try { ws = new WebSocket(url); } catch (e) { setStatus('could not open the connection'); return; }
    S.ws = ws;
    ws.onopen = () => { S.retry = 0; ws.send(JSON.stringify(cfg.sub(want))); setStatus(`live · ${label}`); };
    ws.onmessage = (ev) => {
      let msg; try { msg = JSON.parse(ev.data); } catch (_) { return; }
      if (src === 'coinbase' && msg.type === 'error') { setStatus(`exchange error: ${String(msg.message || '').slice(0, 80)}`); return; }
      if (src === 'kraken' && msg.method === 'subscribe' && msg.success === false) { setStatus(`Kraken refused ${want}: ${String(msg.error || '').slice(0, 80)}`); return; }
      const tr = parse(src, msg, want);
      if (tr.length) add(tr);
    };
    ws.onclose = () => {
      if (S.ws !== ws) return;
      S.ws = null;
      if (!S.want) { setStatus('stopped'); return; }
      const wait = Math.min(30000, 1000 * 2 ** S.retry++);
      setStatus(`connection dropped; retrying in ${Math.round(wait / 1000)}s (trades in the gap are counted as missed)`);
      setTimeout(() => { if (S.want && !S.ws) connect(); }, wait);
    };
    ws.onerror = () => {};
  }
  function disconnect(manual = true) {
    if (manual) S.want = false;
    const ws = S.ws; S.ws = null;
    if (ws) try { ws.close(); } catch (_) { /* already closed */ }
    if (manual) setStatus('stopped');
  }
  function setStatus(t) { S.status = t; const n = host && host.querySelector('.bt-status'); if (n) n.textContent = t; }

  // ---------- bars ----------
  function barsFast(sec, limit) {
    const ms = sec * 1000;
    let start = 0;
    if (S.ticks.length) {
      const lastKey = Math.floor(S.ticks[S.ticks.length - 1].ts / ms) * ms;
      const firstKey = lastKey - (limit - 1) * ms;
      let lo = 0, hi = S.ticks.length; while (lo < hi) { const m = (lo + hi) >> 1; if (S.ticks[m].ts < firstKey) lo = m + 1; else hi = m; }
      start = lo;
    }
    const out = []; let b = null;
    for (let i = start; i < S.ticks.length; i++) {
      const t = S.ticks[i], k = Math.floor(t.ts / ms) * ms;
      if (!b || b.t !== k) { b = { t: k, o: t.price, h: t.price, l: t.price, c: t.price, buy: 0, sell: 0, n: 0 }; out.push(b); }
      b.h = Math.max(b.h, t.price); b.l = Math.min(b.l, t.price); b.c = t.price; b[t.side] += t.size; b.n += 1;
    }
    return out;
  }

  // ---------- drawing ----------
  function scheduleDraw() {
    if (S.drawPending) return;
    S.drawPending = true;
    setTimeout(() => { S.drawPending = false; if (!document.hidden) draw(); }, 250);
  }
  function stats() {
    const n = S.ticks.length, last = n ? S.ticks[n - 1] : null, now = last ? last.ts : Date.now();
    let c10 = 0, buy60 = 0, sell60 = 0, cum = 0;
    for (let i = n - 1; i >= 0; i--) { const t = S.ticks[i]; if (now - t.ts > 60000) break; if (now - t.ts <= 10000) c10++; if (t.side === 'buy') buy60 += t.size; else sell60 += t.size; }
    for (const t of S.ticks) cum += t.side === 'buy' ? t.size : -t.size;
    const lat = [...S.lat].sort((a, b) => a - b);
    return { last, tps: c10 / 10, buyPct: buy60 + sell60 ? (buy60 / (buy60 + sell60)) * 100 : null, cum,
      lat: lat.length ? lat[lat.length >> 1] : null };
  }
  function draw() {
    if (!host || !window.Chart) return;
    const st = stats();
    host.querySelector('.bt-kpi').replaceChildren(
      el('span', {}, `${ASSETS[S.asset].name} last: `, el('b', { text: st.last ? `$${fmt(st.last.price, ASSETS[S.asset].dp)}` : '—', style: `color:${st.last ? (st.last.side === 'buy' ? '#2f6f4f' : '#a8400c') : 'inherit'}` })),
      el('span', {}, 'Trades: ', el('b', { text: S.ticks.length.toLocaleString() })),
      el('span', {}, 'Trades/sec (10s): ', el('b', { text: fmt(st.tps, 1) })),
      el('span', { title: 'Share of volume bought at the offer in the last 60 seconds' }, 'Buy volume (60s): ', el('b', { text: st.buyPct == null ? '—' : `${fmt(st.buyPct, 0)}%` })),
      el('span', { title: 'Buy minus sell volume since you connected' }, 'Cum. delta: ', el('b', { text: `${st.cum >= 0 ? '+' : ''}${fmt(st.cum, 3)} ${S.asset}` })),
      el('span', { title: 'Median time from the exchange timestamp to arrival here (includes clock differences)' }, 'Delay: ', el('b', { text: st.lat == null ? '—' : `${Math.round(st.lat)} ms` })),
      el('span', { title: 'Trade IDs skipped (dropped messages or reconnects)' }, 'Missed: ', el('b', { text: S.missed.toLocaleString() })));

    // tape
    const tape = host.querySelector('.bt-tape tbody');
    tape.replaceChildren(...S.ticks.slice(-40).reverse().map((t) => el('tr', { class: t.side === 'buy' ? 'bt-buy' : 'bt-sell' },
      el('td', { text: hms(t.ts, true) }), el('td', { text: fmt(t.price, ASSETS[S.asset].dp) }), el('td', { text: fmt(t.size, ASSETS[S.asset].sizeDp) }),
      el('td', { text: t.side === 'buy' ? 'Buy' : 'Sell' }))));

    // price chart: not built until the first trade arrives (an empty chart cost a long task on every visit)
    if (!priceChart && !S.ticks.length) return;
    const pc = host.querySelector('.bt-price'), fc = host.querySelector('.bt-flow');
    let labels, priceSets, flowSets;
    if (S.res === 'tick') {
      const tk = S.ticks.slice(-1500);
      labels = tk.map((t) => hms(t.ts, true));
      priceSets = [{ type: 'line', label: 'Trade price', data: tk.map((t) => t.price), borderColor: '#1f4e79', borderWidth: 1,
        pointRadius: 1.5, pointBackgroundColor: tk.map((t) => (t.side === 'buy' ? '#2f6f4f' : '#a8400c')), tension: 0 }];
      flowSets = [{ type: 'bar', label: `Trade size (${S.asset}), buys up / sells down`, data: tk.map((t) => (t.side === 'buy' ? t.size : -t.size)),
        backgroundColor: tk.map((t) => (t.side === 'buy' ? '#2f6f4fcc' : '#a8400ccc')) }];
    } else {
      const bs = barsFast(+S.res, 240);
      labels = bs.map((b) => hms(b.t, false));
      const up = bs.map((b) => b.c >= b.o);
      priceSets = [
        { type: 'bar', label: 'High–low', data: bs.map((b) => [b.l, b.h]), backgroundColor: up.map((u) => (u ? '#2f6f4f' : '#a8400c')), barPercentage: 0.12, categoryPercentage: 1, grouped: false },
        { type: 'bar', label: 'Open–close', data: bs.map((b) => (b.o === b.c ? [b.o - 0.005, b.c + 0.005] : [Math.min(b.o, b.c), Math.max(b.o, b.c)])),
          backgroundColor: up.map((u) => (u ? '#2f6f4fcc' : '#a8400ccc')), barPercentage: 0.7, categoryPercentage: 1, grouped: false }];
      let cum = 0;
      flowSets = [
        { type: 'bar', label: `Delta (buy − sell ${S.asset})`, data: bs.map((b) => b.buy - b.sell), backgroundColor: bs.map((b) => (b.buy >= b.sell ? '#2f6f4fcc' : '#a8400ccc')), yAxisID: 'y' },
        { type: 'line', label: 'Cumulative delta (shown bars)', data: bs.map((b) => (cum += b.buy - b.sell)), borderColor: '#b7791f', borderWidth: 1.5, pointRadius: 0, yAxisID: 'y1' }];
    }
    const common = { animation: false, maintainAspectRatio: false, plugins: { legend: { labels: { boxWidth: 10, font: { size: 10 } } } },
      scales: { x: { ticks: { maxTicksLimit: 10, maxRotation: 0, autoSkip: true } } } };
    if (!priceChart) { // first chart now, the second in the next task, so neither blocks input for long
      priceChart = new window.Chart(pc, { type: 'bar', data: { labels, datasets: priceSets }, options: { ...common, scales: { ...common.scales, y: { position: 'right', title: { display: true, text: 'USD' } } } } });
      setTimeout(draw, 0);
      return;
    }
    priceChart.data.labels = labels; priceChart.data.datasets = priceSets; priceChart.update('none');
    if (!flowChart) {
      flowChart = new window.Chart(fc, { type: 'bar', data: { labels, datasets: flowSets }, options: { ...common, scales: { ...common.scales, y: { title: { display: true, text: S.asset } }, y1: { position: 'right', grid: { drawOnChartArea: false }, display: true } } } });
    } else {
      flowChart.data.labels = labels; flowChart.data.datasets = flowSets; flowChart.update('none');
    }
    flowChart.options.scales.y1.display = S.res !== 'tick';
    flowChart.update('none');
    // fit the price axis to the visible range (bar charts otherwise start at zero)
    const vals = priceSets.flatMap((d) => d.data.flat()).filter((v) => isFinite(v));
    if (vals.length) {
      const lo = Math.min(...vals), hi = Math.max(...vals), pad = Math.max((hi - lo) * 0.08, hi * 0.00002);
      Object.assign(priceChart.options.scales.y, { beginAtZero: false, min: lo - pad, max: hi + pad });
      priceChart.update('none');
    }
  }

  function exportCSV() {
    if (!S.ticks.length) return;
    const lines = [`exchange_time,received_order,trade_id,price,size_${S.asset.toLowerCase()},aggressor`];
    S.ticks.forEach((t, i) => lines.push([t.us, i, t.id, t.price, t.size, t.side].join(',')));
    lines.push(`# ${feedLabel()}; aggressor = side that crossed the spread; missed trade ids: ${S.missed}`);
    const a = el('a', { href: URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' })), download: `${S.asset.toLowerCase()}-ticks-${S.source}-${new Date().toISOString().slice(0, 19).replace(/:/g, '')}.csv` });
    document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }

  function init() {
    host = document.getElementById(HOST_ID);
    if (!host || host.dataset.ready || !window.Chart || !('WebSocket' in window)) return;
    host.dataset.ready = '1';
    document.head.appendChild(el('style', { text:
`#${HOST_ID} .bt-ctl{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;font-size:13px;margin-bottom:6px}
#${HOST_ID} .bt-kpi{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13px;margin:6px 0 8px}
#${HOST_ID} .bt-kpi b{font-size:14px}
#${HOST_ID} .bt-grid{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,1fr);gap:14px}
#${HOST_ID} .bt-box{position:relative;height:300px}
#${HOST_ID} .bt-box.flow{height:150px}
#${HOST_ID} .bt-tape{width:100%;border-collapse:collapse;font:12px ui-monospace,Menlo,monospace}
#${HOST_ID} .bt-tape td,#${HOST_ID} .bt-tape th{padding:1px 4px;text-align:right}
#${HOST_ID} .bt-buy td{color:#2f6f4f}#${HOST_ID} .bt-sell td{color:#a8400c}
#${HOST_ID} .bt-scroll{max-height:470px;overflow:auto}
@media(max-width:900px){#${HOST_ID} .bt-grid{grid-template-columns:1fr}#${HOST_ID} .bt-scroll{max-height:260px}}` }));
    const sel = (opts, val, on) => { const s = el('select', { onchange: (e) => on(e.target.value) }); opts.forEach(([v, l]) => s.appendChild(el('option', { value: v, selected: v === val, text: l }))); return s; };
    host.replaceChildren(
      el('div', { class: 'bt-ctl' },
        el('label', {}, 'Coin ', sel(Object.entries(ASSETS).map(([k, v]) => [k, `${v.name} (${k})`]), S.asset, (v) => {
          S.asset = v; if (!ASSETS[v].venues[S.source]) S.source = Object.keys(ASSETS[v].venues)[0]; paintVenues(); reset(); })),
        el('label', {}, 'Exchange ', (() => { const s = el('select', { class: 'bt-venue', onchange: (e) => { S.source = e.target.value; reset(); } }); return s; })()),
        el('label', {}, 'Resolution ', sel(RES, S.res, (v) => { S.res = v; if (priceChart) { priceChart.destroy(); if (flowChart) flowChart.destroy(); priceChart = flowChart = null; } draw(); })),
        el('button', { type: 'button', class: 'btn-sm', text: 'Start', onclick: connect }),
        el('button', { type: 'button', class: 'btn-sm', text: 'Stop', onclick: () => disconnect(true) }),
        el('button', { type: 'button', class: 'btn-sm', text: 'Clear', onclick: () => { S.ticks = []; S.lastId = null; S.missed = 0; S.gaps = 0; S.lat = []; draw(); } }),
        el('button', { type: 'button', class: 'btn-sm', text: 'CSV (all trades)', onclick: exportCSV }),
        el('span', { class: 'muted bt-status', text: 'press Start' })),
      el('div', { class: 'bt-kpi' }),
      el('div', { class: 'bt-grid' },
        el('div', {}, el('div', { class: 'bt-box' }, el('canvas', { class: 'bt-price', 'aria-label': 'Bitcoin price' })),
          el('div', { class: 'bt-box flow' }, el('canvas', { class: 'bt-flow', 'aria-label': 'Order flow' }))),
        el('div', { class: 'bt-scroll' }, el('table', { class: 'bt-tape' },
          el('thead', {}, el('tr', {}, ['Time', 'Price', 'Size', 'Side'].map((h) => el('th', { text: h })))), el('tbody')))),
      el('p', { class: 'muted', style: 'font-size:11px', text:
        'Monero streams from Kraken only (Coinbase does not list it). Each row is one trade from the exchange\'s public feed, in this browser only (nothing is saved to the site). ' +
        'Buy = the buyer crossed the spread (hit the offer); Sell = the seller hit the bid. Bars are built here from those trades. ' +
        'Keeps the last 200,000 trades; the CSV holds all of them with microsecond exchange times. Missed counts trade IDs skipped by dropped messages or reconnects.' }));
    paintVenues();
    setTimeout(draw, 0); // build the controls and the charts in separate tasks
  }
  function paintVenues() {
    const s = host.querySelector('.bt-venue');
    s.replaceChildren(...Object.keys(ASSETS[S.asset].venues).map((k) => el('option', { value: k, selected: k === S.source, text: `${SOURCES[k].label} ${ASSETS[S.asset].venues[k]}` })));
  }
  function reset() {
    S.ticks = []; S.lastId = null; S.gaps = 0; S.missed = 0; S.lat = [];
    if (priceChart) { priceChart.destroy(); if (flowChart) flowChart.destroy(); priceChart = flowChart = null; }
    if (S.want) connect(); else draw();
  }
  function watch() {
    // start only when the panel is on screen (or about to be): hidden tabs and below-the-fold cards cost nothing
    const h = document.getElementById(HOST_ID);
    if (!h) return;
    if (!('IntersectionObserver' in window)) { init(); return; }
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { io.disconnect(); init(); } }, { rootMargin: '300px 0px' });
    io.observe(h);
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden) scheduleDraw(); });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watch); else watch();
  window.__btcTape = { parse, barsFast, S }; // for tests
})();
