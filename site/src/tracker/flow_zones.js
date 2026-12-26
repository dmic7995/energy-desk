/* Crypto order-flow zones: her delta-push method run on the desk, no Sierra Chart needed.
   History: data/flow/<COIN>_1m.csv (Kraken trades -> 1-minute buy/sell volume, refreshed hourly by W16).
   Live: Kraken WebSocket v2 trades for the same pair, added to the current minute, so history and live
   come from one exchange. The gap between the last saved minute and the live start is filled from
   Kraken's public trade history when the browser is allowed to (else it is shown as a gap).
   Zones: FlowEngine (same steps as sierra/MetricsOutlierZonesV3.cpp) on 30-minute bars (map) and
   5-minute bars (trigger). Macro: weekly / monthly / yearly levels from data/bars/S_<COIN>USD.csv and
   any setup for the coin in data/setups.json. All text is set with textContent. */
(() => {
  'use strict';
  const HOST_ID = 'flow-zones';
  const COINS = { BTC: { name: 'Bitcoin', ws: 'BTC/USD', rest: 'XBTUSD', key: 'S_BTCUSD', dp: 2 },
    ETH: { name: 'Ethereum', ws: 'ETH/USD', rest: 'ETHUSD', key: 'S_ETHUSD', dp: 2 },
    XMR: { name: 'Monero', ws: 'XMR/USD', rest: 'XMRUSD', key: 'S_XMRUSD', dp: 2 } };
  const S = { coin: 'BTC', minutes: [], live: false, ws: null, want: false, gap: null, alerts: false, lastSignal: '',
    opts: { window: 100, clamp: 2, thrA: 0.5, thrB: 0.75, erase: 'trade' }, near: 0.1, setups: null, drawPending: false };
  let host = null, chart30 = null, chart5 = null;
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
  // Formatters are built once: toLocaleString with options builds a new one on every call, which made redraws slow.
  const NUM_FMT = new Map();
  const numFmt = (d) => { if (!NUM_FMT.has(d)) NUM_FMT.set(d, new Intl.NumberFormat(undefined, { minimumFractionDigits: d, maximumFractionDigits: d })); return NUM_FMT.get(d); };
  const fmt = (v, d = 2) => (v == null || !isFinite(v) ? '—' : numFmt(d).format(v));
  const TIME_FMT = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false });
  const tstr = (s) => TIME_FMT.format(new Date(s * 1000));
  const yieldToBrowser = () => new Promise((r) => setTimeout(r, 0));
  async function text(urls) { for (const u of urls) { try { const r = await fetch(u, { cache: 'no-cache' }); if (r.ok) return await r.text(); } catch (_) { /* next */ } } return null; }
  async function json(urls) { const t = await text(urls); try { return t ? JSON.parse(t) : null; } catch (_) { return null; } }
  const csvRows = (t) => { const L = t.trim().split(/\r?\n/), h = L[0].split(','); return L.slice(1).map((l) => { const c = l.split(','), o = {}; h.forEach((k, i) => { o[k] = c[i]; }); return o; }); };

  // ---------- data ----------
  async function loadHistory(coin) {
    const t = await text([`./data/flow/${coin}_1m.csv`, `../data/flow/${coin}_1m.csv`]);
    if (!t) return [];
    // direct column parse: about 10,000 rows per coin, so skip the per-row header map
    const L = t.trim().split(/\r?\n/), h = L[0].split(','), ix = (k) => h.indexOf(k);
    const [it, io, ih, il, ic, iv, ib, is, itr] = ['t', 'open', 'high', 'low', 'close', 'volume', 'buy', 'sell', 'trades'].map(ix);
    const out = [];
    for (let i = 1; i < L.length; i++) {
      const c = L[i].split(',');
      const m = { t: +c[it], open: +c[io], high: +c[ih], low: +c[il], close: +c[ic], volume: +c[iv], buy: +c[ib], sell: +c[is], trades: +c[itr] };
      if (isFinite(m.t) && m.close > 0) out.push(m);
    }
    return out;
  }
  function addTrade(ts, price, size, side) {
    const t = Math.floor(ts / 60) * 60, M = S.minutes;
    let m = M.length ? M[M.length - 1] : null;
    if (m && t < m.t) { // late trade for an earlier minute: find it
      for (let i = M.length - 1; i >= 0 && M[i].t >= t; i--) if (M[i].t === t) { m = M[i]; break; }
      if (m.t !== t) return;
    } else if (!m || t > m.t) { m = { t, open: price, high: price, low: price, close: price, volume: 0, buy: 0, sell: 0, trades: 0 }; M.push(m); }
    m.high = Math.max(m.high, price); m.low = Math.min(m.low, price); if (t === M[M.length - 1].t) m.close = price;
    m.volume += size; m[side === 'buy' ? 'buy' : 'sell'] += size; m.trades += 1;
  }
  async function fillGap(coin) {
    // Kraken REST from the browser; if the browser blocks it, report the gap instead of guessing
    const last = S.minutes.length ? S.minutes[S.minutes.length - 1].t : null;
    if (last == null) return;
    const from = last + 60, now = Date.now() / 1000;
    if (now - from < 90) { S.gap = null; return; }
    let since = String(Math.floor(from * 1e9)), got = 0;
    try {
      for (let k = 0; k < 40; k++) {
        const r = await fetch(`https://api.kraken.com/0/public/Trades?pair=${COINS[coin].rest}&since=${since}&count=1000`);
        const j = await r.json();
        if (j.error && j.error.length) throw new Error(j.error.join(';'));
        const lastC = String(j.result.last); delete j.result.last;
        const rows = Object.values(j.result)[0] || [];
        for (const x of rows) if (+x[2] >= from) { addTrade(+x[2], +x[0], +x[1], x[3] === 'b' ? 'buy' : 'sell'); got++; }
        if (rows.length < 1000 || lastC === since) break;
        since = lastC; await new Promise((res) => setTimeout(res, 1100));
      }
      S.gap = null; setStatus(`history + ${got.toLocaleString()} trades filled from Kraken; live`);
    } catch (e) {
      S.gap = { from, to: now };
      setStatus(`live; gap ${tstr(from)} – ${tstr(now)} not filled (browser blocked Kraken history: ${String(e.message || e).slice(0, 60)})`);
    }
  }
  function connect() {
    disconnect(false); S.want = true;
    const coin = S.coin; let ws;
    try { ws = new WebSocket(window.__FLOW_TEST_WS || 'wss://ws.kraken.com/v2'); } catch (_) { setStatus('could not open the live connection'); return; }
    S.ws = ws;
    ws.onopen = () => ws.send(JSON.stringify({ method: 'subscribe', params: { channel: 'trade', symbol: [COINS[coin].ws], snapshot: false } }));
    ws.onmessage = (ev) => {
      let m; try { m = JSON.parse(ev.data); } catch (_) { return; }
      if (m.method === 'subscribe' && m.success === false) { setStatus(`Kraken refused ${COINS[coin].ws}: ${String(m.error || '').slice(0, 80)}`); return; }
      if (m.channel !== 'trade' || !Array.isArray(m.data) || coin !== S.coin) return;
      for (const t of m.data) if (t.symbol === COINS[coin].ws) addTrade(Date.parse(t.timestamp) / 1000, +t.price, +t.qty, t.side);
      schedule();
    };
    ws.onclose = () => { if (S.ws !== ws) return; S.ws = null; if (S.want) setTimeout(() => S.want && !S.ws && connect(), 5000); };
  }
  function disconnect(manual = true) { if (manual) S.want = false; const w = S.ws; S.ws = null; if (w) try { w.close(); } catch (_) { /* closed */ } }
  function setStatus(t) { const n = host && host.querySelector('.fz-status'); if (n) n.textContent = t; }

  // ---------- macro ----------
  async function macro(coin) {
    const t = await text([`./data/bars/${COINS[coin].key}.csv`, `../data/bars/${COINS[coin].key}.csv`]);
    if (!t) return { levels: [], atr: null };
    const d = csvRows(t).map((r) => ({ date: r.date, o: +r.open, h: +r.high, l: +r.low, c: +r.close })).filter((r) => r.c > 0);
    const last = d[d.length - 1], dt = new Date(last.date + 'T00:00:00Z');
    const wkStart = new Date(dt); wkStart.setUTCDate(dt.getUTCDate() - ((dt.getUTCDay() + 6) % 7)); // Monday
    const ws = wkStart.toISOString().slice(0, 10), pws = new Date(wkStart - 7 * 864e5).toISOString().slice(0, 10);
    const ym = last.date.slice(0, 7), y = last.date.slice(0, 4);
    const pm = (() => { const x = new Date(Date.UTC(+y, +ym.slice(5) - 2, 1)); return x.toISOString().slice(0, 7); })(), py = String(+y - 1);
    const agg = (rows) => rows.length ? { o: rows[0].o, h: Math.max(...rows.map((r) => r.h)), l: Math.min(...rows.map((r) => r.l)), c: rows[rows.length - 1].c } : null;
    const W = agg(d.filter((r) => r.date >= pws && r.date < ws)), M = agg(d.filter((r) => r.date.startsWith(pm))), Y = agg(d.filter((r) => r.date.startsWith(py)));
    const cw = d.find((r) => r.date >= ws), cm = d.find((r) => r.date.startsWith(ym)), cy = d.find((r) => r.date.startsWith(y));
    const L = [];
    if (cw) L.push(['Week open', cw.o]); if (cm) L.push(['Month open', cm.o]); if (cy) L.push(['Year open', cy.o]);
    if (W) L.push(['Prev week high', W.h], ['Prev week low', W.l], ['Prev week close', W.c]);
    if (M) L.push(['Prev month high', M.h], ['Prev month low', M.l], ['Prev month close', M.c]);
    if (Y) L.push(['Prev year high', Y.h], ['Prev year low', Y.l]);
    let atr = null; const tr = [];
    for (let i = Math.max(1, d.length - 15); i < d.length; i++) tr.push(Math.max(d[i].h - d[i].l, Math.abs(d[i].h - d[i - 1].c), Math.abs(d[i].l - d[i - 1].c)));
    if (tr.length) atr = tr.reduce((a, b) => a + b, 0) / tr.length;
    return { levels: L.map(([name, p]) => ({ name, p })), atr, asof: last.date };
  }

  // ---------- drawing ----------
  function schedule() { if (S.drawPending) return; S.drawPending = true; setTimeout(() => { S.drawPending = false; if (!document.hidden) draw(); }, 1000); }
  function candleSets(bars) {
    const up = bars.map((b) => b.close >= b.open);
    return [
      { type: 'bar', label: 'High–low', data: bars.map((b) => [b.low, b.high]), backgroundColor: up.map((u) => (u ? '#2f6f4f' : '#a8400c')), barPercentage: 0.15, categoryPercentage: 1, grouped: false },
      { type: 'bar', label: 'Open–close', data: bars.map((b) => [Math.min(b.open, b.close), Math.max(b.open, b.close) + (b.open === b.close ? 1e-9 : 0)]), backgroundColor: up.map((u) => (u ? '#2f6f4fcc' : '#a8400ccc')), barPercentage: 0.75, categoryPercentage: 1, grouped: false },
    ];
  }
  function chartFor(canvas, old, bars, res, show, macroLv, title) {
    const first = Math.max(0, bars.length - show), vis = bars.slice(first);
    const ann = {};
    res.zones.forEach((zn, i) => {
      if (zn.bar < first) { /* zone older than the view: still shown from the left edge */ }
      const col = zn.dir > 0 ? (zn.tier === 2 ? 'rgba(0,70,255,0.30)' : 'rgba(0,150,255,0.18)') : (zn.tier === 2 ? 'rgba(220,0,0,0.30)' : 'rgba(255,110,110,0.18)');
      ann['z' + i] = { type: 'box', xMin: Math.max(zn.bar, first) - first - 0.4, xMax: vis.length - 0.5, yMin: zn.bottom, yMax: zn.top, backgroundColor: col, borderColor: col.replace(/0\.\d+\)/, '0.8)'), borderWidth: zn.tier === 2 ? 1.5 : 0.5 };
    });
    const lo = Math.min(...vis.map((b) => b.low)), hi = Math.max(...vis.map((b) => b.high)), pad = (hi - lo) * 0.06 || hi * 0.001;
    (macroLv || []).forEach((l, i) => {
      if (l.p < lo - pad * 3 || l.p > hi + pad * 3) return;
      ann['m' + i] = { type: 'line', yMin: l.p, yMax: l.p, borderColor: '#b7791f', borderWidth: 1, borderDash: [5, 4],
        label: { display: true, content: l.name, position: 'start', backgroundColor: 'rgba(183,121,31,0.85)', font: { size: 9 }, padding: 2 } };
    });
    const cfg = { type: 'bar', data: { labels: vis.map((b) => tstr(b.t)), datasets: candleSets(vis) },
      options: { animation: false, maintainAspectRatio: false, plugins: { legend: { display: false }, title: { display: true, text: title, font: { size: 12 } }, annotation: { annotations: ann } },
        scales: { x: { ticks: { maxTicksLimit: 8, maxRotation: 0 } }, y: { position: 'right', beginAtZero: false, min: lo - pad, max: hi + pad } } } };
    if (old && old.canvas === canvas) { // update in place: rebuilding the chart every second was the slow part
      old.data.labels = cfg.data.labels; old.data.datasets = cfg.data.datasets;
      old.options.plugins.annotation.annotations = ann;
      old.options.scales.y.min = lo - pad; old.options.scales.y.max = hi + pad;
      old.update('none');
      return old;
    }
    if (old) old.destroy();
    return new window.Chart(canvas, cfg);
  }

  // draw() yields between steps, so runs must not overlap: a call during a run is queued once
  async function draw() {
    if (S.drawing) { S.drawAgain = true; return; }
    S.drawing = true;
    try { await drawOnce(); } finally { S.drawing = false; }
    if (S.drawAgain) { S.drawAgain = false; draw(); }
  }

  async function drawOnce() {
    if (!host || !window.Chart || !window.FlowEngine) return;
    const E = window.FlowEngine, mins = S.minutes;
    if (mins.length < 30) { setStatus('waiting for data…'); return; }
    // compute each timeframe in its own task: about 10,000 one-minute bars per coin
    const b30 = E.aggregate(mins, 1800), r30 = E.run(b30, S.opts);
    await yieldToBrowser();
    const b5 = E.aggregate(mins, 300), r5 = E.run(b5, S.opts);
    await yieldToBrowser();
    const M = S.macro || { levels: [], atr: null };
    chart30 = chartFor(host.querySelector('.fz-30'), chart30, b30, r30, 120, M.levels, '30-minute map: delta-push zones + weekly / monthly / yearly levels');
    await yieldToBrowser(); // draw the two charts in separate tasks so neither blocks input for long
    chart5 = chartFor(host.querySelector('.fz-5'), chart5, b5, r5, 144, M.levels, '5-minute trigger');

    // confluence: active 30m zones with a macro level inside or within 0.25 daily ATR
    const price = mins[mins.length - 1].close, tol = M.atr ? S.near * M.atr : price * 0.002;
    const conf = r30.zones.map((zn) => {
      const near = M.levels.map((l) => ({ ...l, d: l.p > zn.top ? l.p - zn.top : (l.p < zn.bottom ? zn.bottom - l.p : 0) })).filter((l) => l.d <= tol).sort((a, b) => a.d - b.d);
      return { zn, near, inside: price >= zn.bottom - tol && price <= zn.top + tol };
    }).filter((c) => c.near.length);
    const setup = (S.setups || []).find((x) => x.key === COINS[S.coin].key);
    // trigger: last closed 5m bar is a push, in the same direction as a 30m confluence zone price is in
    const i5 = b5.length - 2, lv5 = i5 >= 0 ? r5.level[i5] : 0;
    const active = conf.filter((c) => c.inside && lv5 && Math.sign(lv5) === c.zn.dir && (!setup || (setup.dir === 'long' ? 1 : -1) === c.zn.dir));
    const sig = active.length ? `${lv5 > 0 ? 'Buying' : 'Selling'} push (5m, level ${Math.abs(lv5)}) inside a 30m ${active[0].zn.dir > 0 ? 'buying' : 'selling'} zone at ${active[0].near.map((n) => n.name).join(', ')}` : '';

    host.querySelector('.fz-kpi').replaceChildren(
      el('span', {}, `${COINS[S.coin].name}: `, el('b', { text: `$${fmt(price, COINS[S.coin].dp)}` })),
      el('span', {}, 'Active zones 30m / 5m: ', el('b', { text: `${r30.zones.length} / ${r5.zones.length}` })),
      el('span', { title: 'Last closed 5-minute bar: signed level (±1 = A, ±2 = B) and z-score of its delta' }, 'Last 5m push: ', el('b', { text: lv5 ? `${lv5 > 0 ? '+' : ''}${lv5} (z ${fmt(r5.z[i5], 2)})` : `none (z ${fmt(r5.z[i5], 2)})` })),
      el('span', {}, 'Macro setup: ', el('b', { text: setup ? `${setup.dir} · ${setup.kind} at ${setup.level && setup.level.name} (${setup.date})` : 'none today' })),
      el('span', { title: 'Data range used' }, 'Data: ', el('b', { text: `${tstr(mins[0].t)} → ${tstr(mins[mins.length - 1].t)}` })));
    const sigEl = host.querySelector('.fz-signal');
    sigEl.textContent = sig ? `Confluence: ${sig}.` : 'No confluence right now (needs a 5m push inside a 30m zone that sits on a macro level, same direction as any macro setup).';
    sigEl.style.color = sig ? (lv5 > 0 ? '#2f6f4f' : '#a8400c') : '';
    if (sig && sig !== S.lastSignal && S.alerts && 'Notification' in window && Notification.permission === 'granted') {
      try { new Notification(`${COINS[S.coin].name} order flow`, { body: sig }); } catch (_) { /* not allowed here */ }
    }
    S.lastSignal = sig;
    const tb = host.querySelector('.fz-table tbody');
    tb.replaceChildren(...(conf.length ? conf : r30.zones.slice(-8).map((zn) => ({ zn, near: [] }))).slice(-10).reverse().map((c) => el('tr', {},
      el('td', { text: tstr(c.zn.t) }), el('td', { text: c.zn.dir > 0 ? `Buying (${c.zn.tier === 2 ? 'B' : 'A'})` : `Selling (${c.zn.tier === 2 ? 'B' : 'A'})` }),
      el('td', { text: `${fmt(c.zn.bottom, 2)} – ${fmt(c.zn.top, 2)}` }), el('td', { text: fmt(c.zn.z, 2) }),
      el('td', { text: c.near.length ? c.near.map((n) => `${n.name} ${fmt(n.p, 2)}`).join('; ') : '—' }))));
    host.querySelector('.fz-tbl-title').textContent = conf.length ? 'Active 30m zones on a macro level' : 'Active 30m zones (none on a macro level)';
  }

  async function loadCoin() {
    disconnect(false);
    S.minutes = await loadHistory(S.coin);
    await yieldToBrowser();
    S.macro = await macro(S.coin);
    await yieldToBrowser();
    if (!S.minutes.length) { setStatus('no saved history yet for this coin (W16 fills it hourly); collecting live trades…'); }
    else setStatus(`history to ${tstr(S.minutes[S.minutes.length - 1].t)} loaded; connecting…`);
    connect();
    fillGap(S.coin).then(schedule);
    draw();
  }

  async function init() {
    host = document.getElementById(HOST_ID);
    if (!host || host.dataset.ready || !window.Chart || !window.FlowEngine) return;
    host.dataset.ready = '1';
    if (window['chartjs-plugin-annotation']) try { window.Chart.register(window['chartjs-plugin-annotation']); } catch (_) { /* already */ }
    document.head.appendChild(el('style', { text:
`#${HOST_ID} .fz-ctl{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;font-size:13px;margin-bottom:6px}
#${HOST_ID} .fz-status{flex-basis:100%} /* own line from the start, and room kept for the two lines below, so the charts do not jump */
#${HOST_ID} .fz-kpi{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13px;margin:6px 0;min-height:1.5em}
#${HOST_ID} .fz-signal{font-weight:600;font-size:13px;margin:4px 0 8px;min-height:1.5em}
#${HOST_ID} .fz-box{position:relative;height:320px;margin-bottom:8px}
#${HOST_ID} table{width:100%;border-collapse:collapse;font-size:12px}
#${HOST_ID} td,#${HOST_ID} th{padding:3px 6px;border-bottom:1px solid rgba(0,0,0,.08);text-align:left}
#${HOST_ID} input[type=number]{width:64px}` }));
    const sel = (opts, val, on) => { const s = el('select', { onchange: (e) => on(e.target.value) }); opts.forEach(([v, l]) => s.appendChild(el('option', { value: v, selected: v === val, text: l }))); return s; };
    const num = (k, step) => el('input', { type: 'number', step, value: S.opts[k], onchange: (e) => { const v = parseFloat(e.target.value); if (isFinite(v) && v > 0) { S.opts[k] = k === 'window' ? Math.round(v) : v; draw(); } } });
    host.replaceChildren(
      el('div', { class: 'fz-ctl' },
        el('label', {}, 'Coin ', sel(Object.entries(COINS).map(([k, v]) => [k, `${v.name} (Kraken ${v.ws})`]), S.coin, (v) => { S.coin = v; loadCoin(); })),
        el('label', {}, 'Window ', num('window', 1)), el('label', {}, 'Clamp ', num('clamp', 0.1)),
        el('label', {}, 'A ', num('thrA', 0.05)), el('label', {}, 'B ', num('thrB', 0.05)),
        el('label', { title: 'A macro level counts as on the zone if it is inside it or within this many 14-day average daily ranges' }, 'Near (× ATR) ',
          el('input', { type: 'number', step: 0.05, value: S.near, style: 'width:56px', onchange: (e) => { const v = parseFloat(e.target.value); if (isFinite(v) && v >= 0) { S.near = v; draw(); } } })),
        el('label', {}, 'Erase when price ', sel([['trade', 'trades through'], ['close', 'closes through']], S.opts.erase, (v) => { S.opts.erase = v; draw(); })),
        el('label', { title: 'Browser notification when a new confluence appears (this tab must stay open)' }, el('input', { type: 'checkbox', onchange: async (e) => {
          S.alerts = e.target.checked;
          if (S.alerts && 'Notification' in window && Notification.permission === 'default') { try { await Notification.requestPermission(); } catch (_) { /* ignore */ } }
        } }), ' Alerts'),
        el('span', { class: 'muted fz-status', text: 'loading…' })),
      el('div', { class: 'fz-kpi' }), el('p', { class: 'fz-signal' }),
      el('div', { class: 'fz-box' }, el('canvas', { class: 'fz-30', 'aria-label': '30-minute zones' })),
      el('div', { class: 'fz-box' }, el('canvas', { class: 'fz-5', 'aria-label': '5-minute zones' })),
      el('h3', { class: 'fz-tbl-title' }),
      el('table', { class: 'fz-table' }, el('thead', {}, el('tr', {}, ['Zone bar', 'Push', 'Zone', 'z', 'Macro level nearby'].map((h) => el('th', { text: h })))), el('tbody')),
      el('p', { class: 'muted', style: 'font-size:11px', text:
        'Delta = volume bought at the offer minus volume sold at the bid, from every Kraken trade. A bar is a push when its delta z-score over the window, divided by the clamp, ' +
        'reaches A (0.5 = z 1.0) or B (0.75 = z 1.5); its high–low becomes a zone that extends right until price passes through it. Same math as the Sierra Chart study ' +
        '(sierra/MetricsOutlierZonesV3.cpp). Macro levels come from daily bars; "nearby" = inside the zone or within Near × the 14-day average daily range (default 0.1). Descriptive only, not advice.' }));
    S.setups = ((await json(['./data/setups.json', '../data/setups.json'])) || {}).items || [];
    loadCoin();
  }
  function watch() {
    // start only when the panel is on screen (or about to be): hidden tabs and below-the-fold cards cost nothing
    const h = document.getElementById(HOST_ID);
    if (!h) return;
    if (!('IntersectionObserver' in window)) { init(); return; }
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { io.disconnect(); init(); } }, { rootMargin: '300px 0px' });
    io.observe(h);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watch); else watch();
})();
