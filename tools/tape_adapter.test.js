// Run: node tools/tape_adapter.test.js            (offline unit + mock WS/REST tests)
//      LIVE=1 node tools/tape_adapter.test.js     (also syncs BTC against Kraken, needs network)
const assert = require('assert');
const store = {};
global.window = global;
global.document = { readyState: 'complete', addEventListener() {}, getElementById: () => null };
global.localStorage = {
  getItem: (k) => (k in store ? store[k] : null),
  setItem: (k, v) => { store[k] = String(v); },
  removeItem: (k) => { delete store[k]; },
};
require('../site/src/tabula/tape_adapter.js');
const T = window.__tapeAdapter;

// 1. classify
assert.equal(T.classify('S_BTCUSD').kind, 'crypto');
assert.equal(T.classify('S_COMPUSD').base, 'COMP');
assert.equal(T.classify('S_AAPL').kind, 'stock');
for (const k of ['WTI', 'SPX', 'S_ES1_', 'S_NQ1_', 'S_GEI_CA', 'S_PCCYF', 'S_AETUF']) assert.equal(T.classify(k).kind, 'none', k);
assert.equal(T.classify('GOLD').base, 'PAXG');
assert.equal(T.classify('GOLD').proxy, 'GOLD');
assert.equal(T.classify('S_USAR').kind, 'stock');

// 2. iso parsing keeps microseconds
assert.ok(Math.abs(T.isoSec('2026-12-12T23:07:18.944032Z') - (Date.parse('2026-12-12T23:07:18Z') / 1000 + 0.944032)) < 1e-6);

// 3. merge + idHoles + findFirstHole
const s0 = { ticks: [], seen: new Set() };
T.mergeTicks(s0, [{ t: 10, p: 1, v: 1, id: 3 }, { t: 11, p: 2, v: 1, id: 4 }]);
assert.equal(T.mergeTicks(s0, [{ t: 9, p: 1, v: 1, id: 2 }, { t: 10, p: 1, v: 1, id: 3 }, { t: 8, p: 1, v: 1, id: 1 }]), 2);
assert.deepEqual(s0.ticks.map((x) => x.id), [1, 2, 3, 4]);
assert.equal(T.idHoles(s0.ticks), 0);
assert.equal(T.findFirstHole(s0.ticks), null);
s0.ticks.splice(1, 1); // drop id 2
assert.equal(T.idHoles(s0.ticks), 1);
const h0 = T.findFirstHole(s0.ticks);
assert.equal(h0.prevId, 1);
assert.equal(h0.nextId, 3);
assert.equal(h0.missing, 1);

// 4. bars + candle prefix join
const tk = [{ t: 61, p: 10, v: 1, id: 1 }, { t: 62, p: 12, v: 2, id: 2 }, { t: 62.5, p: 9, v: 1, id: 3 }, { t: 121, p: 11, v: 1, id: 4 }];
let b = T.buildBars(tk, 60);
assert.deepEqual(b.map((x) => [x.k, x.o, x.h, x.l, x.c, x.v]), [[60, 10, 12, 9, 9, 4], [120, 11, 11, 11, 11, 1]]);
assert.equal(T.buildBars(tk, 1).length, 3);
assert.equal(T.buildBars(tk, 0).length, 4);
b = T.buildBars(tk, 60, [{ t: 0, o: 1, h: 1, l: 1, c: 1, v: 1 }, { t: 60, o: 5, h: 5, l: 5, c: 5, v: 5 }, { t: 120, o: 7, h: 7, l: 7, c: 7, v: 7 }]);
assert.deepEqual(b.map((x) => x.k), [0, 60, 120]);
assert.equal(b[2].o, 11);
assert.equal(T.toCsv(b).split('\n').length, 5);

// 5. Async mock tests: mid-stream gap refill, Alpaca (IEX) stock path, Finnhub stock path
(async () => {
  const nowSec = Math.floor(Date.now() / 1000);
  const jsonRes = (obj, status = 200) => ({ ok: status >= 200 && status < 300, status, json: async () => obj });

  // --- 5a. Mid-stream missed trade detection & automatic refill (Kraken mock) ---
  let krWs = null;
  let krRestCalls = 0;
  class MockKrakenWS {
    constructor(url) {
      this.url = url; this.readyState = 1; this.sent = []; krWs = this;
      setTimeout(() => this.onopen && this.onopen(), 5);
    }
    send(d) {
      this.sent.push(JSON.parse(d));
      setTimeout(() => this.onmessage && this.onmessage({ data: JSON.stringify({ method: 'subscribe', success: true }) }), 5);
    }
    emit(obj) { this.onmessage && this.onmessage({ data: JSON.stringify(obj) }); }
    close() { this.readyState = 3; }
  }
  const mockKrakenFetch = async (url) => {
    if (url.includes('/AssetPairs')) return jsonRes({ error: [], result: { XXBTZUSD: { altname: 'XBTUSD', wsname: 'XBT/USD' } } });
    if (url.includes('/Trades')) {
      krRestCalls++;
      if (krRestCalls === 1) {
        // Initial history: ids 100, 101, 102
        return jsonRes({
          error: [],
          result: {
            XXBTZUSD: [
              ['50000', '0.1', nowSec - 10, 'b', 'l', '', 100],
              ['50001', '0.2', nowSec - 8, 'b', 'l', '', 101],
              ['50002', '0.1', nowSec - 6, 's', 'l', '', 102],
            ],
            last: String((nowSec - 6) * 1e9),
          },
        });
      }
      // Mid-stream refill returns the skipped trades 104 & 105 (plus overlap 103, 106)
      return jsonRes({
        error: [],
        result: {
          XXBTZUSD: [
            ['50003', '0.1', nowSec - 4, 'b', 'l', '', 103],
            ['50004', '0.5', nowSec - 3, 'b', 'l', '', 104],
            ['50005', '0.4', nowSec - 2, 's', 'l', '', 105],
            ['50006', '0.1', nowSec - 1, 'b', 'l', '', 106],
          ],
          last: String((nowSec - 1) * 1e9),
        },
      });
    }
    throw new Error('Unexpected URL ' + url);
  };

  T._dbg.clearMemo();
  T._dbg.setIO({ fetch: mockKrakenFetch, WebSocket: MockKrakenWS });
  T._dbg.setMode('t1s');
  await T._dbg.start('S_BTCUSD');
  const sKr = T._dbg.sessions.get('S_BTCUSD');
  assert.equal(sKr.holes, 0);
  assert.deepEqual(sKr.ticks.map((x) => x.id), [100, 101, 102]);

  // Stream live trade 103, then SKIP 104 & 105 and send 106 mid-stream!
  krWs.emit({ channel: 'trade', type: 'update', data: [{ symbol: 'BTC/USD', price: 50003, qty: 0.1, trade_id: 103, timestamp: new Date((nowSec - 4) * 1000).toISOString() }] });
  krWs.emit({ channel: 'trade', type: 'update', data: [{ symbol: 'BTC/USD', price: 50006, qty: 0.1, trade_id: 106, timestamp: new Date((nowSec - 1) * 1000).toISOString() }] });
  assert.equal(sKr.holes, 2, 'must detect 2 skipped trade IDs mid-stream');
  // Wait for debounced automatic refill (1200ms + margin)
  await new Promise((r) => setTimeout(r, 1500));
  assert.equal(sKr.holes, 0, 'mid-stream gap must be refilled automatically');
  assert.equal(sKr.nRefilled, 2, 'nRefilled should count the 2 backfilled trades');
  assert.deepEqual(sKr.ticks.map((x) => x.id), [100, 101, 102, 103, 104, 105, 106]);
  T._dbg.closeAll();

  // --- 5b. Alpaca (IEX) stock path (auth + subscribe + REST trades & 1Min bars + live trade) ---
  let alpWs = null;
  const alpHeaders = [];
  class MockAlpacaWS {
    constructor(url) {
      assert.equal(url, 'wss://stream.data.alpaca.markets/v2/iex');
      this.url = url; this.readyState = 1; this.sent = []; alpWs = this;
      setTimeout(() => this.onopen && this.onopen(), 5);
    }
    send(d) {
      const m = JSON.parse(d);
      this.sent.push(m);
      if (m.action === 'auth') {
        assert.equal(m.key, 'PKTEST123'); assert.equal(m.secret, 'SECTEST456');
        setTimeout(() => this.onmessage({ data: JSON.stringify([{ T: 'success', msg: 'authenticated' }]) }), 5);
      } else if (m.action === 'subscribe') {
        assert.deepEqual(m.trades, ['AAPL']);
        setTimeout(() => this.onmessage({ data: JSON.stringify([{ T: 'subscription', trades: ['AAPL'] }]) }), 5);
      }
    }
    emit(arr) { this.onmessage && this.onmessage({ data: JSON.stringify(arr) }); }
    close() { this.readyState = 3; }
  }
  const mockAlpacaFetch = async (url, init) => {
    alpHeaders.push(init && init.headers);
    if (url.includes('/stocks/AAPL/trades')) {
      return jsonRes({
        trades: [
          { t: new Date((nowSec - 5) * 1000).toISOString(), p: 230.5, s: 100, i: 9002 },
          { t: new Date((nowSec - 15) * 1000).toISOString(), p: 230.2, s: 50, i: 9001 },
        ],
      });
    }
    if (url.includes('/stocks/AAPL/bars')) {
      const m0 = Math.floor((nowSec - 180) / 60) * 60;
      return jsonRes({
        bars: [
          { t: new Date((m0 + 60) * 1000).toISOString(), o: 230, h: 231, l: 229.8, c: 230.2, v: 500 },
          { t: new Date(m0 * 1000).toISOString(), o: 229.5, h: 230.1, l: 229.4, c: 230, v: 400 },
        ],
      });
    }
    throw new Error('Unexpected Alpaca URL ' + url);
  };

  store['tape-keys-v1'] = JSON.stringify({ alpaca: { id: 'PKTEST123', secret: 'SECTEST456' }, finnhub: 'FH_KEY' });
  T._dbg.setIO({ fetch: mockAlpacaFetch, WebSocket: MockAlpacaWS });
  T._dbg.setMode('t1m');
  await T._dbg.start('S_AAPL');
  const sAlp = T._dbg.sessions.get('S_AAPL');
  assert.equal(sAlp.p.name, 'Alpaca (IEX)');
  assert.equal(sAlp.ticks.length, 2);
  assert.equal(sAlp.ticks[0].id, 9001, 'desc trades reversed into chronological order');
  await T._dbg.ensureCandles(sAlp);
  assert.equal(sAlp.candles.length, 2);
  assert.equal(alpHeaders[0]['APCA-API-KEY-ID'], 'PKTEST123');
  // Live trade frame arrives on Alpaca WS
  alpWs.emit([{ T: 't', S: 'AAPL', p: 230.85, s: 25, i: 9003, t: new Date(nowSec * 1000).toISOString() }]);
  assert.equal(sAlp.ticks.length, 3);
  assert.equal(sAlp.ticks[2].p, 230.85);
  assert.ok(T._dbg.snapshot(sAlp).length >= 2);
  T._dbg.closeAll();

  // --- 5c. Finnhub stock path (fallback when Alpaca key not set) ---
  let fhWs = null;
  class MockFinnhubWS {
    constructor(url) {
      assert.equal(url, 'wss://ws.finnhub.io?token=FH_KEY');
      this.url = url; this.readyState = 1; this.sent = []; fhWs = this;
      setTimeout(() => this.onopen && this.onopen(), 5);
    }
    send(d) { this.sent.push(JSON.parse(d)); }
    emit(obj) { this.onmessage && this.onmessage({ data: JSON.stringify(obj) }); }
    close() { this.readyState = 3; }
  }
  store['tape-keys-v1'] = JSON.stringify({ finnhub: 'FH_KEY' });
  T._dbg.setIO({ fetch: async () => { throw new Error('Finnhub uses WS only'); }, WebSocket: MockFinnhubWS });
  T._dbg.setMode('t1s');
  await T._dbg.start('S_NVDA');
  const sFh = T._dbg.sessions.get('S_NVDA');
  assert.equal(sFh.p.name, 'Finnhub');
  assert.deepEqual(fhWs.sent[0], { type: 'subscribe', symbol: 'NVDA' });
  assert.equal(sFh.ticks.length, 0);
  fhWs.emit({ type: 'trade', data: [{ s: 'NVDA', p: 142.5, v: 200, t: nowSec * 1000 }] });
  assert.equal(sFh.ticks.length, 1);
  assert.equal(sFh.ticks[0].p, 142.5);
  assert.equal(T._dbg.snapshot(sFh).length, 1);
  T._dbg.closeAll();

  // Reset IO
  T._dbg.setIO(null);
  T._dbg.clearMemo();
  delete store['tape-keys-v1'];
  console.log('unit + mock tests passed (gap refill, Alpaca IEX, Finnhub)');

  if (process.env.LIVE) {
    T._dbg.setMode('t1s');
    const t0 = Date.now();
    await T._dbg.start('S_BTCUSD');
    const sess = T._dbg.sessions.get('S_BTCUSD');
    await T._dbg.ensureCandles(sess);
    console.log(`opened in ${Date.now() - t0}ms via ${sess.p.name}: ${sess.nHist} history + ${sess.nLive} live ticks, id holes=${sess.holes}`);
    assert.ok(sess.nHist > 0, 'history');
    assert.equal(sess.holes, 0, 'history/live join must have no missing trade ids');
    await new Promise((r) => setTimeout(r, 6000));
    const ticks = sess.ticks;
    assert.equal(T.idHoles(ticks), 0, 'no holes after 6s of live ticks');
    console.log(`after 6s: ${ticks.length} ticks, ${sess.nLive} live; 1s bars=${T.buildBars(ticks, 1).length}; 1m bars (candles+ticks)=${T.buildBars(ticks, 60, sess.candles).length}`);
    T._dbg.closeAll();
  }
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
