/* Order-flow zone engine: the same steps, in the same order, as sierra/MetricsOutlierZonesV3.cpp,
   so the desk and Sierra Chart draw the same zones from the same bars.

   bars: [{t, open, high, low, close, buy, sell}], oldest first; the LAST bar is treated as still forming
   (exactly like Sierra's sc.Index bar). metric = buy - sell (delta).
   For each step i (Sierra's sc.Index) the closed bar i-1 is scored and may create a zone, then zones are
   checked for pass-through against bar i (trades through) or bar i-1 (closes through).
   Works in the browser (window.FlowEngine) and in Node (module.exports) for the parity test. */
(function (root) {
  'use strict';
  const DEFAULTS = { window: 100, clamp: 2.0, thrA: 0.5, thrB: 0.75, showA: true, height: 'range', erase: 'trade', maxZones: 60 };

  function aggregate(minutes, sec) {
    // 1-minute bars -> sec-second bars (sec a multiple of 60), aligned to UTC
    const out = []; let cur = null;
    for (const m of minutes) {
      const k = Math.floor(m.t / sec) * sec;
      if (!cur || cur.t !== k) { cur = { t: k, open: m.open, high: m.high, low: m.low, close: m.close, volume: 0, buy: 0, sell: 0, trades: 0 }; out.push(cur); }
      cur.high = Math.max(cur.high, m.high); cur.low = Math.min(cur.low, m.low); cur.close = m.close;
      cur.volume += m.volume || 0; cur.buy += m.buy || 0; cur.sell += m.sell || 0; cur.trades += m.trades || 0;
    }
    return out;
  }

  function run(bars, options) {
    const o = Object.assign({}, DEFAULTS, options || {});
    const n = bars.length;
    const metric = bars.map((b) => (b.buy || 0) - (b.sell || 0));
    const level = new Array(n).fill(0), pos = new Array(n).fill(null), z = new Array(n).fill(null);
    let zones = []; const erased = []; let nextId = 0;
    const closeRule = o.erase === 'close';
    for (let i = 0; i < n; i++) {
      // 1. score closed bar i-1 and add its zone
      const bar = i - 1;
      if (bar >= 0) {
        const start = Math.max(0, bar - o.window + 1), N = bar - start + 1;
        if (N >= 5) {
          let sum = 0; for (let b = start; b <= bar; b++) sum += metric[b];
          const mean = sum / N;
          let vs = 0; for (let b = start; b <= bar; b++) { const d = metric[b] - mean; vs += d * d; }
          let sd = Math.sqrt(vs / N); if (sd < 0.00001) sd = 0.00001;
          const zz = (metric[bar] - mean) / sd;
          const clamp = o.clamp > 0 ? o.clamp : 2;
          let p = zz / clamp; if (p > 1) p = 1; if (p < -1) p = -1;
          z[bar] = zz; pos[bar] = p;
          const ap = Math.abs(p);
          const tier = ap >= o.thrB ? 2 : (ap >= o.thrA ? 1 : 0);
          if (tier) {
            const dir = p >= 0 ? 1 : -1;
            level[bar] = dir * tier;
            if (tier === 2 || o.showA) {
              const B = bars[bar];
              let top = B.high, bottom = B.low;
              if (o.height === 'body') { top = Math.max(B.open, B.close); bottom = Math.min(B.open, B.close); }
              while (zones.length >= o.maxZones) erased.push(Object.assign(zones.shift(), { end: bar, why: 'limit' }));
              zones.push({ id: nextId++, bar, t: B.t, top, bottom, dir, tier, z: zz });
            }
          }
        }
      }
      // 2. erase zones price has passed through (bars after the zone's own bar)
      const ci = closeRule ? i - 1 : i;
      if (ci >= 0) {
        const keep = [];
        for (const zn of zones) {
          let through = false;
          if (ci > zn.bar) {
            const lo = closeRule ? bars[ci].close : bars[ci].low, hi = closeRule ? bars[ci].close : bars[ci].high;
            through = (zn.dir > 0 && lo < zn.bottom) || (zn.dir < 0 && hi > zn.top);
          }
          if (through) erased.push(Object.assign(zn, { end: ci, why: 'through' })); else keep.push(zn);
        }
        zones = keep;
      }
    }
    return { zones, erased, level, pos, z, options: o };
  }

  const api = { DEFAULTS, aggregate, run };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.FlowEngine = api;
})(typeof window !== 'undefined' ? window : this);
