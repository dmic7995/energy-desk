/* Tape adapter for Tabula Mercatuum (Energy Desk).
   Adds high-resolution "tape" timeframes (1m, 15s, 1s, Tick) to the main chart window WITHOUT touching
   site/src/tabula/index.html (its SHA-256 is pinned in MANIFEST.json).

   How it works
   - 30m / 1H / D / W ... are untouched. They still read the archived bars exactly as before.
   - The tape buttons put the chart into its hourly-intraday code path (S.tf='h1') and this script answers
     the chart's request for data/intraday/<KEY>_60m.csv with a synthesised CSV built from live trades.
   - The live session starts when the user opens the window (selects a tape timeframe or changes symbol)
     and is closed when they leave it. Nothing is polled in the background.
   - Exact sync: the WebSocket is opened and buffering BEFORE the REST history is requested. History and
     live ticks are merged by trade id. Trade ids are sequential per market on Kraken, Coinbase and
     Binance, so the join is verified (no missing id) and re-fetched if a hole is found.
   - Sources (all free, browser-callable):  crypto -> Kraken, else Coinbase, else Binance (no key).
     US stocks -> Alpaca (IEX) or Finnhub, using a free key the user pastes in (stored only in this
     browser's localStorage, never in git).  Everything else (futures, FX, rates, indices, OTC, TSX) has
     no free tick feed and stays archive-only.  See docs/TAPE.md. */
(() => {
  'use strict';
  if (window.__tapeAdapter) return;

  const CRYPTO = new Set(('BTC ETH PAXG YFI ZEC BNB XMR BCH TAO AAVE OKB SOL HYPE LTC COMP LINK AVAX GMX INJ ETC UNI ' +
    'NEAR ORDI EGLD ICP CAKE PENDLE RENDER RAY ATOM RPL').split(' '));
  const MODES = { t1m: { res: 60, label: '1m' }, t15s: { res: 15, label: '15s' }, t1s: { res: 1, label: '1s' }, tick: { res: 0, label: 'Tick' } };
  const HIST_WINDOW = 900;       // seconds of tick history requested up front
  const MAX_TICKS = 250000;
  const MAX_TICK_BARS = 20000;
  const KEYS_LS = 'tape-keys-v1';

  /* ---------- pure helpers (unit-tested in tape_adapter.test.js) ---------- */
  function classify(key) {
    if (key === 'GOLD') return { kind: 'crypto', base: 'PAXG', proxy: 'GOLD' };   // gold tape = PAX Gold token (1 token = 1 troy oz)
    if (!/^S_/.test(key)) return { kind: 'none', why: 'Indices, commodities, FX and yields have no free tick feed (archive only).' };
    const t = key.slice(2);
    if (/USD$/.test(t) && CRYPTO.has(t.slice(0, -3))) return { kind: 'crypto', base: t.slice(0, -3) };
    if (/_CA$/.test(t)) return { kind: 'none', why: 'TSX tickers have no free tick feed (archive only).' };
    if (/^[A-Z]+\d_$/.test(t)) return { kind: 'none', why: 'Futures have no free tick feed (archive only).' };
    if (/^[A-Z]{4}F$/.test(t)) return { kind: 'none', why: 'OTC tickers have no free tick feed (archive only).' };
    return { kind: 'stock', sym: t };
  }
  function isoSec(s) {
    const m = /^(.*?)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)$/.exec(s);
    if (!m) return Date.parse(s) / 1000;
    return Date.parse(m[1] + m[3]) / 1000 + (m[2] ? Number('0.' + m[2]) : 0);
  }
  const num = (x) => (typeof x === 'number' ? x : parseFloat(x));
  function tickKey(x) { return x.id != null ? String(x.id) : x.t + '|' + x.p + '|' + x.v; }
  function cmpTick(a, b) { return a.t - b.t || (+a.id || 0) - (+b.id || 0); }
  /** Merge `add` into the session's tick list, de-duplicating by trade id. Returns number added. */
  function mergeTicks(sess, add) {
    let n = 0, dirty = false;
    for (const x of add) {
      const k = tickKey(x);
      if (sess.seen.has(k)) continue;
      sess.seen.add(k); n++;
      if (sess.ticks.length && cmpTick(x, sess.ticks[sess.ticks.length - 1]) < 0) dirty = true;
      sess.ticks.push(x);
    }
    if (dirty) sess.ticks.sort(cmpTick);
    if (sess.ticks.length > MAX_TICKS) {
      const drop = sess.ticks.length - MAX_TICKS;
      sess.ticks.splice(0, drop);
      sess.candlesBefore = null; // candle/tick join point moved; recomputed on snapshot
    }
    return n;
  }
  /** Build OHLCV bars from ticks at `res` seconds (0 = one bar per trade). Candles: [{t,o,h,l,c,v}] prefix. */
  function buildBars(ticks, res, candles) {
    const out = [];
    if (res === 60 && candles && candles.length && ticks.length) {
      const boundary = Math.ceil(ticks[0].t / 60) * 60;   // first minute fully covered by ticks
      for (const c of candles) if (c.t < boundary) out.push({ k: c.t, o: c.o, h: c.h, l: c.l, c: c.c, v: c.v });
      ticks = ticks.filter((x) => x.t >= boundary);
    } else if (res === 60 && candles && candles.length) {
      for (const c of candles) out.push({ k: c.t, o: c.o, h: c.h, l: c.l, c: c.c, v: c.v });
    }
    if (res === 0) {
      const from = Math.max(0, ticks.length - MAX_TICK_BARS);
      for (let i = from; i < ticks.length; i++) { const x = ticks[i]; out.push({ k: x.t, o: x.p, h: x.p, l: x.p, c: x.p, v: x.v }); }
      return out;
    }
    let cur = null;
    for (const x of ticks) {
      const k = Math.floor(x.t / res) * res;
      if (!cur || cur.k !== k) { cur = { k, o: x.p, h: x.p, l: x.p, c: x.p, v: x.v }; out.push(cur); }
      else { if (x.p > cur.h) cur.h = x.p; if (x.p < cur.l) cur.l = x.p; cur.c = x.p; cur.v += x.v; }
    }
    return out;
  }
  const toCsv = (bars) => 'time,open,high,low,close,volume\n' + bars.map((b) => [b.k, b.o, b.h, b.l, b.c, b.v].join(',')).join('\n') + '\n';
  /** Trade ids are sequential per market; returns how many ids are missing in the sorted series. */
  function idHoles(ticks) {
    let holes = 0, prev = null;
    for (const x of ticks) { const id = +x.id; if (!Number.isFinite(id)) return -1; if (prev != null && id > prev + 1) holes += id - prev - 1; prev = id; }
    return holes;
  }
  /** Find the earliest trade-ID gap (for mid-stream detection & refill). Returns null if contiguous. */
  function findFirstHole(ticks, minTime) {
    let prev = null, prevT = null;
    for (let i = 0; i < ticks.length; i++) {
      const x = ticks[i];
      if (minTime != null && x.t < minTime) continue;
      const id = +x.id;
      if (!Number.isFinite(id)) return null;
      if (prev != null && id > prev + 1) {
        return { prevId: prev, nextId: id, missing: id - prev - 1, since: Math.max(0, prevT - 2), atIndex: i };
      }
      prev = id; prevT = x.t;
    }
    return null;
  }

  /* ---------- providers ---------- */
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  let ioFetch = null, ioWS = null;
  const mkWS = (url) => new (ioWS || WebSocket)(url);
  async function jget(url, headers) {
    const fn = ioFetch || fetch;
    const r = await fn(url, headers ? { headers } : undefined);
    if (!r.ok) throw new Error(url.split('?')[0] + ' ' + r.status);
    return r;
  }
  const memo = {};
  const once = (k, f) => memo[k] || (memo[k] = f().catch((e) => { delete memo[k]; throw e; }));
  const loadKrakenPairs = () => once('krpairs', async () => (await (await jget('https://api.kraken.com/0/public/AssetPairs')).json()).result);
  const loadCbProducts = () => once('cbprods', async () => new Set((await (await jget('https://api.exchange.coinbase.com/products')).json()).filter((p) => p.status === 'online').map((p) => p.id)));
  const readKeys = () => { try { return JSON.parse(localStorage.getItem(KEYS_LS) || '{}'); } catch (_) { return {}; } };

  const P = {};
  P.kraken = {
    name: 'Kraken', sequential: true,
    async probe(c) {
      const pairs = await loadKrakenPairs(); const b = c.base === 'BTC' ? 'XBT' : c.base;
      const e = Object.values(pairs).find((p) => p.altname === b + 'USD');
      return e ? { alt: e.altname, ws: c.base + '/USD' } : null;
    },
    open(s, onTicks, onState) {
      const ws = mkWS('wss://ws.kraken.com/v2');
      ws.onopen = () => ws.send(JSON.stringify({ method: 'subscribe', params: { channel: 'trade', symbol: [s.sym.ws], snapshot: false } }));
      ws.onmessage = (e) => {
        const m = JSON.parse(e.data);
        if (m.method === 'subscribe' && m.success) onState('subscribed');
        else if (m.channel === 'trade' && m.type === 'update') onTicks(m.data.map((d) => ({ t: isoSec(d.timestamp), p: d.price, v: d.qty, id: d.trade_id })));
      };
      return ws;
    },
    async history(s, since) {
      let wnd = Math.max(20, Date.now() / 1000 - since + 2);
      for (let attempt = 0; attempt < 3; attempt++) {
        const out = []; let cursor = String(Math.floor((Date.now() / 1000 - wnd) * 1e9)), done = false;
        for (let page = 0; page < 12; page++) {
          let j = await (await jget(`https://api.kraken.com/0/public/Trades?pair=${s.sym.alt}&since=${cursor}&count=1000`)).json();
          if (j.error && j.error.length) { await sleep(1200); j = await (await jget(`https://api.kraken.com/0/public/Trades?pair=${s.sym.alt}&since=${cursor}&count=1000`)).json(); if (j.error.length) throw new Error(j.error.join(',')); }
          const rows = j.result[Object.keys(j.result).find((k) => k !== 'last')];
          for (const r of rows) out.push({ t: +r[2], p: +r[0], v: +r[1], id: r[6] });
          if (rows.length < 1000) { done = true; break; }
          cursor = j.result.last; await sleep(400);
        }
        if (done) return out;
        wnd /= 2;
      }
      const j = await (await jget(`https://api.kraken.com/0/public/Trades?pair=${s.sym.alt}&count=1000`)).json();
      return j.result[Object.keys(j.result).find((k) => k !== 'last')].map((r) => ({ t: +r[2], p: +r[0], v: +r[1], id: r[6] }));
    },
    async candles(s) {
      const j = await (await jget(`https://api.kraken.com/0/public/OHLC?pair=${s.sym.alt}&interval=1`)).json();
      return j.result[Object.keys(j.result).find((k) => k !== 'last')].map((r) => ({ t: +r[0], o: +r[1], h: +r[2], l: +r[3], c: +r[4], v: +r[6] }));
    },
  };
  P.coinbase = {
    name: 'Coinbase', sequential: true,
    async probe(c) { const set = await loadCbProducts(); return set.has(c.base + '-USD') ? { id: c.base + '-USD' } : null; },
    open(s, onTicks, onState) {
      const ws = mkWS('wss://ws-feed.exchange.coinbase.com');
      ws.onopen = () => ws.send(JSON.stringify({ type: 'subscribe', product_ids: [s.sym.id], channels: ['matches'] }));
      ws.onmessage = (e) => {
        const m = JSON.parse(e.data);
        if (m.type === 'subscriptions') onState('subscribed');
        else if (m.type === 'match' || m.type === 'last_match') onTicks([{ t: isoSec(m.time), p: +m.price, v: +m.size, id: m.trade_id }]);
      };
      return ws;
    },
    async history(s, since) {
      const out = []; let after = null;
      for (let page = 0; page < 12; page++) {
        const r = await jget(`https://api.exchange.coinbase.com/products/${s.sym.id}/trades?limit=1000` + (after ? '&after=' + after : ''));
        const rows = await r.json(); after = r.headers.get('cb-after');
        for (const x of rows) out.push({ t: isoSec(x.time), p: +x.price, v: +x.size, id: x.trade_id });
        if (!rows.length || !after || isoSec(rows[rows.length - 1].time) < since) break;
        await sleep(250);
      }
      return out.filter((x) => x.t >= since);
    },
    async candles(s) {
      const rows = await (await jget(`https://api.exchange.coinbase.com/products/${s.sym.id}/candles?granularity=60`)).json();
      return rows.map((r) => ({ t: r[0], l: r[1], h: r[2], o: r[3], c: r[4], v: r[5] })).sort((a, b) => a.t - b.t);
    },
  };
  P.binance = {  // market-data mirror hosts are reachable from the US
    name: 'Binance', sequential: true,
    async probe(c) { return { s: c.base + 'USDT' }; },
    open(s, onTicks, onState) {
      const ws = mkWS(`wss://data-stream.binance.vision/ws/${s.sym.s.toLowerCase()}@aggTrade`);
      ws.onopen = () => onState('subscribed');
      ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.e === 'aggTrade') onTicks([{ t: m.T / 1000, p: +m.p, v: +m.q, id: m.a }]); };
      return ws;
    },
    async history(s, since) {
      const out = []; let from = null;
      for (let page = 0; page < 12; page++) {
        const q = from != null ? 'fromId=' + from : 'startTime=' + Math.floor(since * 1000);
        const rows = await (await jget(`https://data-api.binance.vision/api/v3/aggTrades?symbol=${s.sym.s}&limit=1000&${q}`)).json();
        for (const x of rows) out.push({ t: x.T / 1000, p: +x.p, v: +x.q, id: x.a });
        if (rows.length < 1000) break;
        from = rows[rows.length - 1].a + 1; await sleep(200);
      }
      return out;
    },
    async candles(s) {
      const rows = await (await jget(`https://data-api.binance.vision/api/v3/klines?symbol=${s.sym.s}&interval=1m&limit=1000`)).json();
      return rows.map((r) => ({ t: r[0] / 1000, o: +r[1], h: +r[2], l: +r[3], c: +r[4], v: +r[5] }));
    },
  };
  P.alpaca = {   // free plan = IEX feed only: real prints, but only the IEX share of volume
    name: 'Alpaca (IEX)', sequential: false,
    async probe(c) { const k = readKeys().alpaca; return k && k.id && k.secret ? { s: c.sym } : null; },
    open(s, onTicks, onState) {
      const k = readKeys().alpaca; const ws = mkWS('wss://stream.data.alpaca.markets/v2/iex');
      ws.onopen = () => ws.send(JSON.stringify({ action: 'auth', key: k.id, secret: k.secret }));
      ws.onmessage = (e) => {
        for (const m of JSON.parse(e.data)) {
          if (m.T === 'success' && m.msg === 'authenticated') ws.send(JSON.stringify({ action: 'subscribe', trades: [s.sym.s] }));
          else if (m.T === 'subscription') onState('subscribed');
          else if (m.T === 'error') onState('error:' + m.msg);
          else if (m.T === 't') onTicks([{ t: isoSec(m.t), p: m.p, v: m.s, id: m.i }]);
        }
      };
      return ws;
    },
    async history(s, since) {
      const k = readKeys().alpaca, h = { 'APCA-API-KEY-ID': k.id, 'APCA-API-SECRET-KEY': k.secret };
      const start = new Date((Math.min(since, Date.now() / 1000 - 3600) - 4 * 86400) * 1000).toISOString();
      const j = await (await jget(`https://data.alpaca.markets/v2/stocks/${s.sym.s}/trades?feed=iex&limit=10000&sort=desc&start=${start}`, h)).json();
      return (j.trades || []).map((x) => ({ t: isoSec(x.t), p: x.p, v: x.s, id: x.i })).reverse();
    },
    async candles(s) {
      const k = readKeys().alpaca, h = { 'APCA-API-KEY-ID': k.id, 'APCA-API-SECRET-KEY': k.secret };
      const start = new Date((Date.now() / 1000 - 4 * 86400) * 1000).toISOString();
      const j = await (await jget(`https://data.alpaca.markets/v2/stocks/${s.sym.s}/bars?timeframe=1Min&feed=iex&limit=1000&sort=desc&start=${start}`, h)).json();
      return (j.bars || []).map((x) => ({ t: isoSec(x.t), o: x.o, h: x.h, l: x.l, c: x.c, v: x.v })).reverse();
    },
  };
  P.finnhub = {  // free WebSocket, trades from the moment of subscription (no free tick history)
    name: 'Finnhub', sequential: false,
    async probe(c) { const k = readKeys().finnhub; return k ? { s: c.sym } : null; },
    open(s, onTicks, onState) {
      const ws = mkWS('wss://ws.finnhub.io?token=' + encodeURIComponent(readKeys().finnhub));
      ws.onopen = () => { ws.send(JSON.stringify({ type: 'subscribe', symbol: s.sym.s })); onState('subscribed'); };
      ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.type === 'trade') onTicks(m.data.map((d, i) => ({ t: d.t / 1000, p: d.p, v: d.v, id: d.t + ':' + d.p + ':' + d.v + ':' + i }))); };
      return ws;
    },
    async history() { return []; },
    async candles() { return []; },
  };

  async function pickProvider(c) {
    const chain = c.kind === 'crypto' ? ['kraken', 'coinbase', 'binance'] : ['alpaca', 'finnhub'];
    for (const n of chain) { try { const sym = await P[n].probe(c); if (sym) return { p: P[n], sym }; } catch (_) { /* next provider */ } }
    return null;
  }

  /* ---------- sessions ---------- */
  const sessions = new Map();   // key -> session
  let mode = null, prevTf = null, statEl = null, btns = null;
  const touched = new Set();    // icache ids that carry tape data
  const $ = (id) => document.getElementById(id);
  const say = (t) => { if (statEl) statEl.textContent = t; };
  const toastMsg = (t) => { try { if (typeof toast === 'function') toast(t); } catch (_) { /* ignore */ } say(t); };

  function closeSession(s) {
    s.closed = true; clearTimeout(s.timer); clearTimeout(s.rc); clearTimeout(s.gapTimer); clearInterval(s.auditTimer);
    try { s.ws && (s.ws.onclose = null, s.ws.close()); } catch (_) { /* ignore */ }
    sessions.delete(s.key);
  }
  function closeAll() { [...sessions.values()].forEach(closeSession); }

  const GAP_DEBOUNCE_MS = 1200;
  const AUDIT_INTERVAL_MS = 15000;

  function recomputeHoles(s) {
    if (!s.p || !s.p.sequential) { s.holes = 0; return 0; }
    const from = s.syncFrom != null ? Math.max(s.syncFrom, s.ticks.length ? s.ticks[0].t : 0) : null;
    s.holes = idHoles(from != null ? s.ticks.filter((x) => x.t >= from) : s.ticks);
    return s.holes;
  }

  function scheduleGapRefill(s, delayMs) {
    if (s.closed || s.backfilling || !s.p || !s.p.sequential || s.gapTimer) return;
    s.gapTimer = setTimeout(() => { s.gapTimer = null; refillGaps(s); }, delayMs != null ? delayMs : GAP_DEBOUNCE_MS);
  }

  /** Detect and refill any mid-stream skipped trade IDs via REST history. */
  async function refillGaps(s) {
    if (s.closed || s.backfilling || !s.p || !s.p.sequential) return 0;
    const from = s.syncFrom != null ? Math.max(s.syncFrom, s.ticks.length ? s.ticks[0].t : 0) : null;
    const hole = findFirstHole(s.ticks, from);
    if (!hole) { s.holes = 0; s.gapBackoff = 2000; refreshStatus(s); return 0; }
    s.backfilling = true;
    let added = 0;
    try {
      say(`${s.p.name} · refilling ${hole.missing} skipped trade${hole.missing === 1 ? '' : 's'}…`);
      for (let attempt = 0; attempt < 2 && !s.closed; attempt++) {
        const curHole = findFirstHole(s.ticks, from);
        if (!curHole) break;
        const h = await s.p.history(s, curHole.since);
        added += mergeTicks(s, h.map((x) => Object.assign(x, { live: false })));
        if (recomputeHoles(s) <= 0) break;
        await sleep(600);
      }
      if (added > 0) s.nRefilled = (s.nRefilled || 0) + added;
      recomputeHoles(s);
      if (s.holes <= 0) s.gapBackoff = 2000;
      else { s.gapBackoff = Math.min((s.gapBackoff || 2000) * 2, 30000); scheduleGapRefill(s, s.gapBackoff); }
      refreshStatus(s);
      if (added > 0) liveUpdate(s, true);
    } catch (_) {
      s.gapBackoff = Math.min((s.gapBackoff || 2000) * 2, 30000);
      scheduleGapRefill(s, s.gapBackoff);
    } finally {
      s.backfilling = false;
    }
    return added;
  }

  async function startSession(key) {
    let s = sessions.get(key);
    if (s) { s.used = Date.now(); return s.ready; }
    const c = classify(key);
    if (c.kind === 'none') return Promise.reject(new Error(c.why));
    s = {
      key, c, ticks: [], seen: new Set(), candles: null, used: Date.now(),
      nLive: 0, nHist: 0, nRefilled: 0, holes: 0, backoff: 1000, gapBackoff: 2000,
      syncFrom: null, backfilling: false, gapTimer: null, auditTimer: null,
    };
    sessions.set(key, s);
    while (sessions.size > 2) { const old = [...sessions.values()].sort((a, b) => a.used - b.used)[0]; closeSession(old); }
    s.ready = (async () => {
      const pk = await pickProvider(c);
      if (!pk) { sessions.delete(key); throw new Error(c.kind === 'crypto' ? 'No exchange lists this pair.' : 'No free tape source set up: click "Keys" and paste a free Alpaca or Finnhub key.'); }
      s.p = pk.p; s.sym = pk.sym; say('Connecting to ' + s.p.name + '…');
      await connect(s);
      s.syncFrom = Date.now() / 1000 - HIST_WINDOW;
      await syncHistory(s, s.syncFrom);
      s.synced = true;
      if (s.p.sequential) {
        s.auditTimer = setInterval(() => {
          if (!s.closed && s.synced && !s.backfilling && recomputeHoles(s) > 0) refillGaps(s);
        }, AUDIT_INTERVAL_MS);
      }
      refreshStatus(s);
    })();
    s.ready.catch(() => sessions.delete(key));
    return s.ready;
  }
  function connect(s) {
    return new Promise((resolve, reject) => {
      let settled = false;
      const fail = (e) => { if (!settled) { settled = true; reject(e); } };
      const onState = (st) => { if (st === 'subscribed') { s.tSub = Date.now() / 1000; if (!settled) { settled = true; resolve(); } } else if (/^error/.test(st)) fail(new Error(st)); };
      const onTicks = (arr) => {
        const prevMaxId = s.p && s.p.sequential && s.ticks.length ? +s.ticks[s.ticks.length - 1].id : null;
        const n = mergeTicks(s, arr);
        if (n) {
          s.nLive += n;
          if (s.synced) {
            if (s.p && s.p.sequential) {
              const newestId = +s.ticks[s.ticks.length - 1].id;
              if ((prevMaxId != null && Number.isFinite(newestId) && newestId > prevMaxId + n) || recomputeHoles(s) > 0) {
                recomputeHoles(s);
                scheduleGapRefill(s);
              }
            }
            liveUpdate(s);
          }
        }
      };
      try { s.ws = s.p.open(s, onTicks, onState); } catch (e) { return fail(e); }
      s.ws.onerror = () => fail(new Error('WebSocket error'));
      s.ws.onclose = () => { fail(new Error('WebSocket closed')); if (!s.closed && s.synced) reconnect(s); };
      setTimeout(() => fail(new Error('Connection timed out')), 12000);
    });
  }
  function reconnect(s) {
    say('Reconnecting…'); clearTimeout(s.rc);
    s.rc = setTimeout(async () => {
      if (s.closed) return;
      try { const lastT = s.ticks.length ? s.ticks[s.ticks.length - 1].t : Date.now() / 1000 - 60; await connect(s); await syncHistory(s, lastT - 2); s.backoff = 1000; refreshStatus(s); liveUpdate(s, true); }
      catch (_) { s.backoff = Math.min(s.backoff * 2, 30000); reconnect(s); }
    }, s.backoff);
  }
  /** Fetch REST history AFTER the socket is already buffering, merge by id, verify the join, retry on a hole. */
  async function syncHistory(s, since) {
    for (let attempt = 0; attempt < 3; attempt++) {
      const h = await s.p.history(s, since);
      s.nHist += mergeTicks(s, h.map((x) => Object.assign(x, { live: false })));
      if (!s.p.sequential) break;
      recomputeHoles(s);                                         // ids are sequential: any hole = a missed trade
      if (s.holes <= 0) break;
      await sleep(600);                                          // hole at the join: refetch history and merge again
    }
  }
  async function ensureCandles(s) {
    if (s.candles || !s.p.candles) return;
    try { s.candles = await s.p.candles(s); } catch (_) { s.candles = []; }
  }
  function refreshStatus(s) {
    const t = s.ticks.length ? new Date(s.ticks[s.ticks.length - 1].t * 1000).toLocaleTimeString('en-US', { hour12: false }) : '–';
    const refTxt = s.nRefilled > 0 ? `, refilled ${s.nRefilled} mid-stream` : '';
    const sync = s.p.sequential
      ? (s.holes === 0 ? 'joined, no missing trades' + refTxt : s.holes > 0 ? s.holes + ' gaps (refilling…)' : 'joined')
      : 'joined by trade id';
    const prefix = s.c.proxy ? 'PROXY: PAXG token (not CME GC=F futures; volume is PAXG) · ' : '';
    say(`${prefix}${s.p.name} · ${s.ticks.length.toLocaleString()} ticks (${s.nHist.toLocaleString()} hist + ${s.nLive.toLocaleString()} live) · ${sync} · last ${t}${s.basisNote || ''}`);
  }

  /* ---------- feeding the chart ---------- */
  /* GOLD basis: shift the PAXG token to futures terms using the latest GC=F quote and the PAXG price at that same moment. */
  function computeBasis(s) {
    try {
      const q = typeof LIVE !== 'undefined' && LIVE && LIVE.q && LIVE.q.GOLD; if (!q) return null;
      const fut = q[4], at = q[7]; if (!(fut > 0) || !(at > 0)) return null;
      let best = null;
      for (const x of s.ticks) if (Math.abs(x.t - at) <= 120 && (!best || Math.abs(x.t - at) < Math.abs(best.t - at))) best = x;
      const px = best ? best.p : (() => { const c = (s.candles || []).find((k) => at >= k.t && at < k.t + 60); return c ? c.c : null; })();
      return px ? { off: fut - px, at } : null;
    } catch (_) { return null; }
  }
  const basisOn = () => localStorage.getItem('tape-basis') === '1';
  function snapshot(s) {
    const res = MODES[mode].res;
    let bars = buildBars(s.ticks, res, res === 60 ? s.candles : null);
    s.basisNote = '';
    if (s.c.proxy && basisOn()) {
      if (!s.basis) s.basis = computeBasis(s);
      if (s.basis) { const o = s.basis.off; bars = bars.map((b) => ({ k: b.k, o: b.o + o, h: b.h + o, l: b.l + o, c: b.c + o, v: b.v })); s.basisNote = ` · basis ${o >= 0 ? '+' : ''}${o.toFixed(2)} to GC=F`; }
      else s.basisNote = ' · basis unavailable (no recent GC=F quote), showing raw PAXG';
    }
    return bars;
  }
  const mk = (b) => ({ k: b.k, d: b.k / 86400, e: b.k / 86400, o: b.o, h: b.h, l: b.l, c: b.c, v: b.v, q: 0, p: false, n: 1 });
  function liveUpdate(s, force) {
    if (!mode || s.closed) return;
    clearTimeout(s.timer);
    const wait = force ? 0 : (MODES[mode].res >= 15 ? 500 : 250);
    s.timer = setTimeout(() => {
      try {
        refreshStatus(s);
        if (typeof S === 'undefined' || S.s !== s.key || typeof B === 'undefined') return;
        if (S.r || S.real || (S.cmp && S.cmp.length)) { delete icache[s.key + '60m']; if (!s.lastFull || Date.now() - s.lastFull > 3000) { s.lastFull = Date.now(); load(true); } return; }
        const bars = snapshot(s); if (!bars.length) return;
        const oldN = B.length, atEdge = oldN > 0 && typeof view === 'object' && view.i0 + view.n >= oldN;
        const next = bars.map(mk); B.length = 0; for (const b of next) B.push(b);
        if (oldN === 0) {
          const m = $('msg'); if (m) m.style.display = 'none';
          if (typeof setRange === 'function') setRange(S.yrsI);
        } else if (atEdge && B.length !== oldN) {
          view.i0 += B.length - oldN;
        }
        calcInd(); info(); draw();
      } catch (e) { console.warn('tape live update', e); }
    }, wait);
  }

  /* ---------- fetch intercept: answer the chart's hourly-intraday request ---------- */
  const origFetch = window.fetch.bind(window);
  window.fetch = (input, init) => {
    const url = typeof input === 'string' ? input : (input && input.url) || '';
    const m = mode && /data\/intraday\/(S_[A-Za-z0-9_]+|GOLD)_60m\.csv/.exec(url);
    if (!m) return origFetch(input, init);
    const key = m[1]; touched.add(key + '60m');
    return startSession(key).then(async () => {
      const s = sessions.get(key); if (!s) throw new Error('session closed');
      if (MODES[mode].res === 60 || s.c.proxy) await ensureCandles(s);
      s.used = Date.now(); const bars = snapshot(s); const csv = toCsv(bars); refreshStatus(s);
      if (!bars.length && s.p && s.p.name === 'Finnhub') say('Finnhub connected — waiting for next live trade (no free history backfill)…');
      return new Response(csv, { status: 200, headers: { 'Content-Type': 'text/csv' } });
    }).catch((e) => { toastMsg(e.message); return new Response('', { status: 404 }); });
  };

  /* ---------- UI & accurate tape labels ---------- */
  function fmtTapeTime(sec, res) {
    const d = new Date(sec * 1000);
    const base = d.toLocaleString('en-US', { timeZone: 'America/New_York', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit' });
    if (res === 0) {
      const ms = String(Math.floor((sec % 1) * 1000)).padStart(3, '0');
      return base.replace(/ (AM|PM)$/, '.' + ms + ' $1') + ' ET';
    }
    return base + ' ET';
  }
  function activeSession() { return typeof S !== 'undefined' && S && S.s ? sessions.get(S.s) : null; }
  function patchChartLabels() {
    if (typeof window.marks === 'function' && !window.marks.__tapePatched) {
      const origMarks = window.marks;
      const wrapped = function tapeMarks() {
        origMarks();
        if (mode) {
          document.querySelectorAll('#tfs .btn').forEach((b) => b.classList.remove('on'));
          if (btns) btns.querySelectorAll('[data-tape]').forEach((b) => b.classList.toggle('on', b.dataset.tape === mode));
        }
      };
      wrapped.__tapePatched = true;
      window.marks = wrapped;
    }
    if (typeof window.legend === 'function' && !window.legend.__tapePatched) {
      const origLegend = window.legend;
      const wrapped = function tapeLegend() {
        origLegend();
        if (!mode || typeof B === 'undefined' || !B.length) return;
        const el = $('legend'); if (!el) return;
        const s = activeSession();
        const mInfo = MODES[mode];
        const tDiv = el.querySelector('.t');
        if (tDiv && tDiv.firstChild && tDiv.firstChild.nodeType === 3) {
          const prov = s && s.p ? (s.c.proxy ? `PAXG token proxy via ${s.p.name} — not CME GC=F` : s.p.name) : 'Live tape';
          tDiv.firstChild.nodeValue = tDiv.firstChild.nodeValue.replace(/ · 1H$/, ` · ${mInfo.label} tape (${prov})`);
        }
        const sm = tDiv && tDiv.querySelector('small');
        if (sm && mInfo.res < 60) {
          const i = typeof HV !== 'undefined' && HV.x != null && typeof G !== 'undefined' && G ? Math.max(0, Math.min(B.length - 1, Math.round(xToI(HV.x)))) : B.length - 1;
          if (B[i]) sm.textContent = '  ' + fmtTapeTime(B[i].k, mInfo.res);
        }
        if (s && s.c.proxy) {
          const warn = document.createElement('div');
          warn.className = 'note';
          warn.textContent = basisOn() && s.basis
            ? `Proxy: PAXG token via ${s.p.name} shifted ${s.basis.off >= 0 ? '+' : ''}${s.basis.off.toFixed(2)} to last GC=F quote — not CME futures; volume & order flow are PAXG, not COMEX.`
            : `Proxy: PAXG token via ${s.p.name} (1 oz crypto token), NOT CME GC=F futures — price may diverge from GC=F and volume/order flow are PAXG, not COMEX.`;
          el.appendChild(warn);
        }
      };
      wrapped.__tapePatched = true;
      window.legend = wrapped;
    }
    if (typeof window.info === 'function' && !window.info.__tapePatched) {
      const origInfo = window.info;
      const wrapped = function tapeInfo() {
        origInfo();
        if (!mode) return;
        const s = activeSession();
        const mInfo = MODES[mode];
        const prov = s && s.p ? s.p.name : 'live exchange';
        const el = $('info');
        if (el) {
          const ps = [...el.querySelectorAll('p')];
          const yahooP = ps.find((p) => /Yahoo Finance/.test(p.textContent));
          const targetP = yahooP || document.createElement('p');
          if (!yahooP) el.appendChild(targetP);
          let desc = `Live ${mInfo.label} tape built directly from ${prov} WebSocket trades`;
          if (s && s.p && s.p.sequential) desc += ' + REST trade history (merged by sequential trade ID with continuous mid-stream gap refill).';
          else if (s && s.p && s.p.name === 'Alpaca (IEX)') desc += ' + latest 10k IEX prints. Note: free Alpaca data covers IEX exchange prints only, not full consolidated SIP volume.';
          else if (s && s.p && s.p.name === 'Finnhub') desc += ' (free Finnhub streams live trades from open; no historical backfill).';
          else desc += '.';
          desc += ' Times are New York time. Click 30m, 1H, D… to return to archived bars.';
          targetP.textContent = desc;
          if (el.firstChild) el.insertBefore(targetP, el.firstChild);
          if (s && s.c.proxy) {
            const pWarn = document.createElement('p');
            pWarn.style.color = 'var(--gold)';
            pWarn.textContent = `Proxy notice: CME GC=F futures have no free real-time tick feed, so GOLD tape streams the PAXG token on ${prov}. PAXG price can trade at a premium or discount to GC=F, and its volume & order flow are PAXG crypto trades — not CME COMEX gold.`;
            el.insertBefore(pWarn, targetP.nextSibling);
          }
        }
        const f = $('fSrc');
        if (f) {
          f.textContent = s && s.c.proxy
            ? `Live tape (${mInfo.label}) · PAXG token proxy via ${prov} (not CME GC=F)`
            : `Live tape (${mInfo.label}) · ${prov}`;
        }
        if (typeof window.upd === 'function') window.upd();
      };
      wrapped.__tapePatched = true;
      window.info = wrapped;
    }
    if (typeof window.upd === 'function' && !window.upd.__tapePatched) {
      const origUpd = window.upd;
      const wrapped = function tapeUpd() {
        origUpd();
        if (!mode) return;
        const s = activeSession();
        const u = $('fUpd');
        if (u) {
          const prov = s && s.p ? s.p.name : 'connecting';
          u.textContent = `● Live tape · ${MODES[mode].label} · ${prov}${s && s.c.proxy ? ' (PAXG proxy)' : ''} · Drawings saved in this browser`;
          u.style.color = 'var(--up)';
        }
      };
      wrapped.__tapePatched = true;
      window.upd = wrapped;
    }
  }
  function setMode(m) {
    if (m && !mode && typeof S !== 'undefined') prevTf = S.tf;
    mode = m;
    if (!m) {
      closeAll();
      touched.forEach((id) => { try { delete icache[id]; } catch (_) { /* ignore */ } });
      touched.clear(); say('');
      try { if (typeof marks === 'function') marks(); if (typeof info === 'function') info(); if (typeof upd === 'function') upd(); } catch (_) { /* ignore */ }
    } else {
      touched.forEach((id) => { try { delete icache[id]; } catch (_) { /* ignore */ } });
    }
    if (btns) btns.querySelectorAll('[data-tape]').forEach((b) => b.classList.toggle('on', b.dataset.tape === m));
  }
  function askKeys() {
    const k = readKeys();
    const a = prompt('Alpaca free key ID (alpaca.markets, free account → API keys). Leave blank to skip.', (k.alpaca && k.alpaca.id) || '');
    if (a) { const sec = prompt('Alpaca secret'); if (sec) k.alpaca = { id: a.trim(), secret: sec.trim() }; } else if (a === '') delete k.alpaca;
    const f = prompt('Finnhub free API key (finnhub.io → register). Leave blank to skip.', k.finnhub || '');
    if (f) k.finnhub = f.trim(); else if (f === '') delete k.finnhub;
    localStorage.setItem(KEYS_LS, JSON.stringify(k));
    toastMsg('Keys saved in this browser only.');
  }
  function mount() {
    const tfs = $('tfs'); if (!tfs || typeof load !== 'function') return false;
    patchChartLabels();
    btns = document.createElement('span'); btns.id = 'tapeTfs';
    btns.innerHTML = '<span class="sep"></span><span style="opacity:.6;font-size:11px;margin:0 4px">TAPE</span>' +
      Object.keys(MODES).map((k) => `<button class="btn" data-tape="${k}" title="Live tape, ${MODES[k].label} bars">${MODES[k].label}</button>`).join('') +
      '<button class="btn" id="tapeBasis" title="GOLD only: shift the PAXG token to GC=F futures terms (volume stays PAXG)">Basis</button><button class="btn" id="tapeKeys" title="Free API keys for stocks (stored in this browser only)">Keys</button><span id="tapeStat" style="font-size:11px;opacity:.7;margin-left:6px"></span>';
    tfs.insertAdjacentElement('afterend', btns); statEl = $('tapeStat'); $('tapeBasis').classList.toggle('on', basisOn());
    btns.addEventListener('click', (e) => {
      if (e.target.id === 'tapeKeys') return askKeys();
      if (e.target.id === 'tapeBasis') { localStorage.setItem('tape-basis', basisOn() ? '0' : '1'); e.target.classList.toggle('on', basisOn()); sessions.forEach((s) => { s.basis = null; }); if (mode) { delete icache.GOLD60m; load(true); } return; }
      const m = e.target.dataset && e.target.dataset.tape; if (!m) return;
      setMode(m); S.tf = 'h1';
      [S.s, S.r].concat(S.cmp || []).filter(Boolean).forEach((k) => { try { delete icache[k + '60m']; } catch (_) { /* ignore */ } });
      load();
    });
    // leaving the tape: any normal timeframe button turns it off (capture phase = before the chart's own handler)
    tfs.addEventListener('click', (e) => {
      const t = e.target.dataset && e.target.dataset.tf; if (!t || !mode) return;
      setMode(null); if (t === S.tf) load();
    }, true);
    // the chart's own "Yahoo has no hourly bars" message is misleading in tape mode
    const msg = $('msg');
    if (msg) new MutationObserver(() => { if (mode && /Yahoo has no/.test(msg.textContent) && statEl && statEl.textContent) msg.textContent = statEl.textContent; }).observe(msg, { childList: true, characterData: true, subtree: true });
    document.addEventListener('visibilitychange', () => { if (!document.hidden && mode) sessions.forEach((s) => { if (s.synced && (!s.ws || s.ws.readyState > 1)) reconnect(s); }); });
    window.addEventListener('pagehide', () => {
      if (mode && prevTf && typeof S !== 'undefined') { S.tf = prevTf; try { if (typeof save === 'function') save(); } catch (_) { /* ignore */ } }
      closeAll();
    });
    return true;
  }
  window.__tapeAdapter = {
    classify, isoSec, mergeTicks, buildBars, toCsv, idHoles, findFirstHole, MODES,
    _dbg: {
      start: startSession, sessions, snapshot, closeAll, refillGaps, recomputeHoles,
      setMode: (m) => { mode = m; }, ensureCandles,
      setIO: (io) => { ioFetch = (io && io.fetch) || null; ioWS = (io && io.WebSocket) || null; },
      clearMemo: () => { for (const k in memo) delete memo[k]; },
    },
  };
  const boot = () => { let n = 0; const t = setInterval(() => { if (mount() || ++n > 50) clearInterval(t); }, 200); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
