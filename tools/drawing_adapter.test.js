// Run: node tools/drawing_adapter.test.js
const assert = require('assert');
global.window = global;
global.document = { readyState: 'complete', addEventListener() {}, getElementById: () => null };
global.localStorage = { getItem: () => null, setItem() {} };
require('../site/src/tabula/drawing_adapter.js');
const D = window.__drawingAdapter;

// 1. cloneDrawing preserves exact characteristics, clears locked/hidden/_poly, gets new id
const orig = {
  id: 1, type: 'trend',
  pts: [{ t: 100, p: 50 }, { t: 120, p: 75 }],
  col: '#4ea1ff', lw: 3, dash: 'dashed', extL: true, extR: true,
  label: 'Support', locked: true, _poly: [[0, 0]],
};
const c = D.cloneDrawing(orig, () => 999);
assert.equal(c.id, 999);
assert.equal(c.col, '#4ea1ff');
assert.equal(c.lw, 3);
assert.equal(c.dash, 'dashed');
assert.equal(c.extL, true);
assert.equal(c.extR, true);
assert.equal(c.label, 'Support');
assert.equal(c.locked, false);
assert.equal(c._poly, undefined);
c.pts[0].p = 999;
assert.equal(orig.pts[0].p, 50, 'deep copy must not mutate original');

// 2. effectiveExt defaults
assert.deepEqual(D.effectiveExt({ type: 'trend' }), { extL: false, extR: false });
assert.deepEqual(D.effectiveExt({ type: 'ray' }), { extL: false, extR: true });
assert.deepEqual(D.effectiveExt({ type: 'extline' }), { extL: true, extR: true });
assert.deepEqual(D.effectiveExt({ type: 'fib' }), { extL: false, extR: true });
assert.deepEqual(D.effectiveExt({ type: 'fib', extL: true, extR: false }), { extL: true, extR: false });

// 3. extendSegment preserves exact slope in both directions
const [e0, e1] = D.extendSegment([100, 200], [200, 150], true, true, 1000);
const slopeOrig = (150 - 200) / (200 - 100);
const slopeExt = (e1[1] - e0[1]) / (e1[0] - e0[0]);
assert.ok(Math.abs(slopeExt - slopeOrig) < 1e-9, 'extended slope matches original');
assert.ok(e0[0] < 100 && e1[0] > 200);

// 4. translatePoints preserves exact visual slope on log scale AND linear scale
const makeCoords = (isLog) => {
  const step = 10;
  // Simulate bars with a weekend gap (indices 0..4 = days 0..4, index 5..9 = days 7..11)
  const days = [0, 1, 2, 3, 4, 7, 8, 9, 10, 11, 14, 15, 16, 17, 18];
  const iToX = (i) => i * step;
  const xToI = (x) => x / step;
  const tToX = (t) => {
    let a = 0; while (a < days.length - 2 && days[a + 1] <= t) a++;
    const i = a + (t - days[a]) / (days[a + 1] - days[a]);
    return iToX(i);
  };
  const xToT = (x) => {
    const i = Math.max(0, Math.min(days.length - 1.0001, xToI(x)));
    const a = Math.floor(i);
    return days[a] + (i - a) * (days[a + 1] - days[a]);
  };
  const pToY = (p) => (isLog ? 400 - Math.log(p) * 50 : 400 - p);
  const yToP = (y) => (isLog ? Math.exp((400 - y) / 50) : 400 - y);
  return { step, xToT, tToX, xToI, iToX, yToP, pToY, isLog };
};

for (const isLog of [true, false]) {
  const ctx = makeCoords(isLog);
  const pts = [{ t: 1, p: 100 }, { t: 4, p: 130 }]; // 3 bars wide
  const dx = 30, dy = -40; // move right 3 bars (crossing weekend!) and up 40px
  const moved = D.translatePoints(pts, 100, 200, 100 + dx, 200 + dy, ctx.step, ctx);
  const oldDx = ctx.tToX(pts[1].t) - ctx.tToX(pts[0].t);
  const newDx = ctx.tToX(moved[1].t) - ctx.tToX(moved[0].t);
  const oldDy = ctx.pToY(pts[1].p) - ctx.pToY(pts[0].p);
  const newDy = ctx.pToY(moved[1].p) - ctx.pToY(moved[0].p);
  assert.ok(Math.abs(newDx - oldDx) < 1e-6, `bar span preserved (log=${isLog})`);
  assert.ok(Math.abs(newDy - oldDy) < 1e-6, `vertical delta preserved (log=${isLog})`);
  assert.ok(Math.abs(newDy / newDx - oldDy / oldDx) < 1e-9, `exact visual slope preserved (log=${isLog})`);
}

// 5. constrainAngle snaps to 0 / 45 / 90
const [hx, hy] = D.constrainAngle(100, 100, 200, 105);
assert.ok(Math.abs(hy - 100) < 1e-6 && hx > 199, 'snaps near-horizontal to 0 deg');
const [dx45, dy45] = D.constrainAngle(100, 100, 180, 175);
assert.ok(Math.abs((dx45 - 100) - (dy45 - 100)) < 1e-6, 'snaps near-diagonal to 45 deg');

// 6. Undo / Redo history
const h = D.createHistory(10);
let arr = [{ id: 1 }];
h.push('WTI', arr);
arr = [{ id: 1 }, { id: 2 }];
assert.equal(h.canUndo('WTI'), true);
arr = h.undo('WTI', arr);
assert.deepEqual(arr, [{ id: 1 }]);
assert.equal(h.canRedo('WTI'), true);
arr = h.redo('WTI', arr);
assert.deepEqual(arr, [{ id: 1 }, { id: 2 }]);

// 7. Long & Short Position R/R math
const lp = D.posMetrics({ type: 'longpos', pts: [{ t: 1, p: 100 }, { t: 10, p: 120 }, { t: 10, p: 90 }] });
assert.equal(lp.rr, 2);
assert.equal(lp.rewardPct, 20);
assert.equal(lp.riskPct, 10);
const sp = D.posMetrics({ type: 'shortpos', pts: [{ t: 1, p: 100 }, { t: 10, p: 80 }, { t: 10, p: 105 }] });
assert.equal(sp.rr, 4);

console.log('drawing adapter unit tests passed');
