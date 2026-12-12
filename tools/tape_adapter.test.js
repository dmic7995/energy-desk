// Run: node tools/tape_adapter.test.js            (unit tests, offline)
//      LIVE=1 node tools/tape_adapter.test.js     (also syncs BTC against Kraken, needs network)
const assert = require('assert');
global.window = global; global.document = { readyState: 'complete', addEventListener() {}, getElementById: () => null };
global.localStorage = { getItem: () => null, setItem() {} };
require('../site/src/tabula/tape_adapter.js');
const T = window.__tapeAdapter;

// classify
assert.equal(T.classify('S_BTCUSD').kind, 'crypto');
assert.equal(T.classify('S_COMPUSD').base, 'COMP');
assert.equal(T.classify('S_AAPL').kind, 'stock');
for (const k of ['WTI', 'SPX', 'S_ES1_', 'S_NQ1_', 'S_GEI_CA', 'S_PCCYF', 'S_AETUF']) assert.equal(T.classify(k).kind, 'none', k);
assert.equal(T.classify('GOLD').base, 'PAXG');
assert.equal(T.classify('S_USAR').kind, 'stock');

// iso parsing keeps microseconds
assert.ok(Math.abs(T.isoSec('2026-12-12T23:07:18.944032Z') - (Date.parse('2026-12-12T23:07:18Z') / 1000 + 0.944032)) < 1e-6);

// merge: dedupe by id, out-of-order history lands sorted
const s = { ticks: [], seen: new Set() };
T.mergeTicks(s, [{ t: 10, p: 1, v: 1, id: 3 }, { t: 11, p: 2, v: 1, id: 4 }]);
assert.equal(T.mergeTicks(s, [{ t: 9, p: 1, v: 1, id: 2 }, { t: 10, p: 1, v: 1, id: 3 }, { t: 8, p: 1, v: 1, id: 1 }]), 2);
assert.deepEqual(s.ticks.map((x) => x.id), [1, 2, 3, 4]);
assert.equal(T.idHoles(s.ticks), 0);
s.ticks.splice(1, 1); assert.equal(T.idHoles(s.ticks), 1);

// bars
const tk = [{ t: 61, p: 10, v: 1, id: 1 }, { t: 62, p: 12, v: 2, id: 2 }, { t: 62.5, p: 9, v: 1, id: 3 }, { t: 121, p: 11, v: 1, id: 4 }];
let b = T.buildBars(tk, 60);
assert.deepEqual(b.map((x) => [x.k, x.o, x.h, x.l, x.c, x.v]), [[60, 10, 12, 9, 9, 4], [120, 11, 11, 11, 11, 1]]);
assert.equal(T.buildBars(tk, 1).length, 3);
assert.equal(T.buildBars(tk, 0).length, 4);
// candle prefix joins at the first minute fully covered by ticks (boundary 120 here)
b = T.buildBars(tk, 60, [{ t: 0, o: 1, h: 1, l: 1, c: 1, v: 1 }, { t: 60, o: 5, h: 5, l: 5, c: 5, v: 5 }, { t: 120, o: 7, h: 7, l: 7, c: 7, v: 7 }]);
assert.deepEqual(b.map((x) => x.k), [0, 60, 120]);
assert.equal(b[2].o, 11);             // tick-derived minute replaces the in-progress candle
assert.equal(T.toCsv(b).split('\n').length, 5);
console.log('unit tests passed');

if (process.env.LIVE) (async () => {
  global.fetch = fetch;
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
  T._dbg.closeAll(); process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
