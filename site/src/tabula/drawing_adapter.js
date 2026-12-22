/* TradingView-style drawing adapter for Tabula Mercatuum (Energy Desk).
   Enhances the Tabula chart's drawing engine WITHOUT modifying site/src/tabula/index.html
   (its SHA-256 is pinned in MANIFEST.json). Injected by site/build.py after tape_adapter.js.

   Features (TradingView Basic / Free plan parity + Cmd+Click cloning):
   - Cmd+Click (Mac) / Ctrl+Click (Win/Linux) on any drawing: clones it with exact slope,
     bar length, extensions (extL/extR), color, width, dash style, fill, and label.
     Hold & drag immediately to place the clone; click without dragging to drop a parallel copy.
   - Cmd+D duplicate, Cmd+C / Cmd+V copy/paste, Cmd+Z / Cmd+Shift+Z Undo/Redo (+ toolbar buttons).
   - Floating properties toolbar when a drawing is selected (color, width, line style,
     Extend Left / Extend Right, Label, Clone, Coordinates/Settings, Lock, Delete).
   - Additional TradingView free tools: Extended Line, Horizontal Ray, Vertical Line, Arrow,
     Long Position (R:R), Short Position (R:R), Text Note, Brush (iPad/Pencil friendly).
   - Stay in Drawing Mode, Lock All Drawings, Hide All Drawings toggles on the left rail.
   - Shift-constrain (0° / 45° / 90°) while drawing or adjusting line endpoints.
   - Right-click context menu & double-click Settings/Coordinates modal.
   - TradingView shortcuts: Alt+H (H-Line), Alt+V (V-Line), Alt+J (H-Ray), Alt+T (Trend),
     Alt+F (Fib), Alt+R (Reset view). */
(() => {
  'use strict';
  if (window.__drawingAdapter) return;

  const COLORS = [
    '#e0e3e8', '#f0b429', '#4ea1ff', '#26a69a', '#ef5350',
    '#c678dd', '#ff8a65', '#22d3ee', '#a3be8c', '#8a93a1',
  ];
  const DASHES = { solid: [], dashed: [6, 4], dotted: [2, 3] };
  const EXT_TYPES = new Set(['trend', 'ray', 'extline', 'channel', 'arrow', 'fib', 'rect']);
  const CONSTRAIN_TYPES = new Set(['trend', 'ray', 'extline', 'arrow', 'channel']);
  const DEFAULT_FIB = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.272, 1.618, 2.618];
  const MAX_UNDO = 60;

  /* ---------- pure geometry & state helpers (exported for unit tests) ---------- */
  function cloneDrawing(d, idGen) {
    const out = JSON.parse(JSON.stringify(d));
    delete out._poly;
    delete out.ghost;
    out.id = idGen ? idGen() : Date.now() + Math.floor(Math.random() * 100000);
    out.locked = false;
    out.hidden = false;
    return out;
  }

  function effectiveExt(d) {
    const extL = d.extL != null ? !!d.extL : d.type === 'extline';
    const extR = d.extR != null ? !!d.extR : (d.type === 'ray' || d.type === 'extline' || d.type === 'hray' || d.type === 'fib');
    return { extL, extR };
  }

  /** Extend segment [a, b] in screen space if extL / extR is set. */
  function extendSegment(a, b, extL, extR, span) {
    const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
    if (len < 1e-6) return [a.slice(), b.slice()];
    const M = span || 8000, ux = dx / len, uy = dy / len;
    const p0 = extL ? [a[0] - ux * M, a[1] - uy * M] : a.slice();
    const p1 = extR ? [b[0] + ux * M, b[1] + uy * M] : b.slice();
    return [p0, p1];
  }

  /** Shift anchor points preserving EXACT bar-index span and scale-consistent slope.
      coords = { xToT, tToX, xToI, iToX, yToP, pToY, isLog } */
  function translatePoints(origPts, x0, y0, x1, y1, step, coords) {
    const di = step ? (x1 - x0) / step : 0;
    const p0 = coords.yToP(y0), p1 = coords.yToP(y1);
    const ratio = coords.isLog && p0 > 0 && p1 > 0 ? p1 / p0 : 1;
    const dl = p1 - p0;
    return origPts.map((pt) => {
      const idx = coords.xToI(coords.tToX(pt.t)) + di;
      const nt = coords.xToT(coords.iToX(idx));
      const np = coords.isLog ? pt.p * ratio : pt.p + dl;
      return { t: nt, p: np };
    });
  }

  /** Constrain screen point [x, y] relative to anchor [ax, ay] to nearest 0° / 45° / 90°. */
  function constrainAngle(ax, ay, x, y) {
    const dx = x - ax, dy = y - ay;
    const dist = Math.hypot(dx, dy);
    if (dist < 1e-6) return [x, y];
    const ang = Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) * (Math.PI / 4);
    return [ax + Math.cos(ang) * dist, ay + Math.sin(ang) * dist];
  }

  /** Undo / Redo stack manager (pure, testable). */
  function createHistory(limit = MAX_UNDO) {
    const stacks = new Map();
    const get = (k) => {
      let st = stacks.get(k);
      if (!st) { st = { undo: [], redo: [] }; stacks.set(k, st); }
      return st;
    };
    const snap = (arr) => JSON.stringify((arr || []).map((d) => {
      const c = { ...d }; delete c._poly; delete c.ghost; return c;
    }));
    return {
      push(key, arr) {
        const st = get(key), s = snap(arr);
        if (st.undo.length && st.undo[st.undo.length - 1] === s) return;
        st.undo.push(s);
        if (st.undo.length > limit) st.undo.shift();
        st.redo.length = 0;
      },
      undo(key, currentArr) {
        const st = get(key);
        if (!st.undo.length) return null;
        st.redo.push(snap(currentArr));
        return JSON.parse(st.undo.pop());
      },
      redo(key, currentArr) {
        const st = get(key);
        if (!st.redo.length) return null;
        st.undo.push(snap(currentArr));
        return JSON.parse(st.redo.pop());
      },
      canUndo: (key) => get(key).undo.length > 0,
      canRedo: (key) => get(key).redo.length > 0,
    };
  }

  /** Compute Long/Short position metrics from [entry, target, stop] points. */
  function posMetrics(d) {
    const e = d.pts[0].p, tgt = d.pts[1].p, stp = d.pts[2].p;
    const isShort = d.type === 'shortpos';
    const reward = isShort ? (e - tgt) : (tgt - e);
    const risk = isShort ? (stp - e) : (e - stp);
    const rr = risk > 0 ? reward / risk : null;
    const rewardPct = e ? (reward / e) * 100 : 0;
    const riskPct = e ? (risk / e) * 100 : 0;
    return { e, tgt, stp, reward, risk, rr, rewardPct, riskPct };
  }

  /* ---------- browser integration ---------- */
  const HIST = createHistory(MAX_UNDO);
  let clipboard = null;
  let stayInDraw = false;
  let lockAll = false;
  let hideAll = false;
  let hoverD = null;
  let tvDrag = null; // active adapter-owned drag (move, handle, cloneMove, brush)
  let floatBar = null, ctxMenu = null, settingsDlg = null;
  let barPos = null; // user-dragged position for floating bar

  const isBrowser = typeof document !== 'undefined' && typeof window !== 'undefined';

  function injectCSS() {
    if ($('tv-draw-css')) return;
    const st = document.createElement('style');
    st.id = 'tv-draw-css';
    st.textContent = `
      aside.tools{overflow-y:auto;min-height:0;scrollbar-width:none}
      aside.tools::-webkit-scrollbar{display:none}
      .tool.tv-active{background:#233146;color:#4ea1ff}
      .tool.tv-warn{background:#3a2d1b;color:#f0b429}
      .tv-bar{position:absolute;top:10px;left:50%;transform:translateX(-50%);display:none;align-items:center;gap:3px;
        background:rgba(24,28,35,.96);border:1px solid var(--line);border-radius:6px;padding:4px 6px;z-index:25;
        box-shadow:0 6px 20px rgba(0,0,0,.45);font-size:12px;user-select:none;-webkit-user-select:none;flex-wrap:wrap;max-width:calc(100% - 20px)}
      .tv-bar.show{display:flex}
      .tv-grip{cursor:grab;color:var(--dim);padding:0 3px;font-size:13px;line-height:1}
      .tv-grip:active{cursor:grabbing}
      .tv-btn{background:transparent;color:var(--text);border:1px solid transparent;border-radius:4px;padding:3px 6px;
        cursor:pointer;font:500 11px/1.2 -apple-system,Segoe UI,sans-serif;display:inline-flex;align-items:center;gap:3px;white-space:nowrap}
      .tv-btn:hover{background:var(--panel2);border-color:var(--line)}
      .tv-btn.on{background:#233146;color:#4ea1ff;border-color:#2f4a70}
      .tv-btn.danger:hover{background:#3b1f22;color:#ef5350;border-color:#612a30}
      .tv-sep{width:1px;height:16px;background:var(--line);margin:0 2px}
      .tv-swatch{width:14px;height:14px;border-radius:3px;border:1px solid rgba(255,255,255,.35);display:inline-block;vertical-align:middle}
      .tv-pop{position:fixed;background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:6px;z-index:50;
        box-shadow:0 8px 26px rgba(0,0,0,.55);display:none;min-width:170px;font-size:12px;color:var(--text)}
      .tv-pop.show{display:block}
      .tv-colors{display:grid;grid-template-columns:repeat(5,22px);gap:5px;padding:4px}
      .tv-c{width:22px;height:22px;border-radius:4px;cursor:pointer;border:1px solid rgba(255,255,255,.25)}
      .tv-c:hover{transform:scale(1.12)}
      .tv-ctx-it{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:5px 8px;border-radius:4px;cursor:pointer}
      .tv-ctx-it:hover{background:var(--panel2)}
      .tv-ctx-it small{color:var(--dim);font-size:10px}
      .tv-ctx-it.danger{color:#ef5350}
      .tv-ctx-sep{height:1px;background:var(--line);margin:4px 0}
      .tv-dlg{position:fixed;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px 14px;z-index:60;
        box-shadow:0 12px 32px rgba(0,0,0,.6);display:none;width:300px;max-width:calc(100vw - 24px);font-size:12px;color:var(--text)}
      .tv-dlg.show{display:block}
      .tv-dlg h4{margin:0 0 8px;font-size:12px;letter-spacing:.04em;text-transform:uppercase;color:var(--dim);display:flex;justify-content:space-between;align-items:center}
      .tv-dlg .row{display:flex;justify-content:space-between;align-items:center;gap:8px;margin:6px 0}
      .tv-dlg input[type=text],.tv-dlg input[type=number],.tv-dlg select{background:var(--bg);color:var(--text);
        border:1px solid var(--line);border-radius:4px;padding:3px 6px;font-size:12px;width:130px}
      .tv-dlg .acts{display:flex;justify-content:flex-end;gap:6px;margin-top:10px;padding-top:8px;border-top:1px solid var(--line)}
      .tv-fibs{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;margin-top:4px}
      .tv-fibs label{display:flex;align-items:center;gap:4px;font-size:11px;cursor:pointer}
    `;
    document.head.appendChild(st);
  }

  function coordsCtx() {
    return { xToT, tToX, xToI, iToX, yToP, pToY, isLog: SC() === 'log' };
  }

  function pushUndo() {
    if (!MAN) return;
    HIST.push(chartKey(), cur());
    syncUndoBtns();
  }

  function doUndo() {
    if (!MAN) return;
    const prev = HIST.undo(chartKey(), cur());
    if (!prev) { toast('Nothing to undo'); return; }
    DR[chartKey()] = prev;
    sel = null;
    persist(); syncFloatBar(); syncUndoBtns(); draw();
    toast('Undo');
  }

  function doRedo() {
    if (!MAN) return;
    const next = HIST.redo(chartKey(), cur());
    if (!next) { toast('Nothing to redo'); return; }
    DR[chartKey()] = next;
    sel = null;
    persist(); syncFloatBar(); syncUndoBtns(); draw();
    toast('Redo');
  }

  function syncUndoBtns() {
    if (!MAN) return;
    const k = chartKey();
    const u = $('tUndo'), r = $('tRedo');
    if (u) u.style.opacity = HIST.canUndo(k) ? '1' : '.35';
    if (r) r.style.opacity = HIST.canRedo(k) ? '1' : '.35';
  }

  /** Offset a cloned drawing slightly vertically (preserving exact slope & bar span). */
  function offsetClone(d, dyPx) {
    if (!G || !d.pts || !d.pts.length) return d;
    const yMid = G.top + G.ph / 2;
    const dir = (d.pts[0] && pToY(d.pts[0].p) < G.top + 48) ? Math.abs(dyPx) : -Math.abs(dyPx);
    if (d.type === 'vline') {
      d.pts = translatePoints(d.pts, G.pw / 2, yMid, G.pw / 2 + Math.max(G.step * 2, 16), yMid, G.step, coordsCtx());
    } else {
      d.pts = translatePoints(d.pts, G.pw / 2, yMid, G.pw / 2, yMid + dir, G.step, coordsCtx());
    }
    return d;
  }

  function duplicateDrawing(d, withOffset) {
    if (!d) return null;
    pushUndo();
    const c = cloneDrawing(d);
    if (withOffset) offsetClone(c, 22);
    cur().push(c);
    sel = c;
    persist(); syncFloatBar(); draw();
    return c;
  }

  function copySelected() {
    if (!sel) return;
    clipboard = cloneDrawing(sel);
    toast('Drawing copied (⌘V to paste)');
  }

  function pasteClipboard() {
    if (!clipboard || !G) return;
    pushUndo();
    const c = cloneDrawing(clipboard);
    offsetClone(c, 22);
    cur().push(c);
    sel = c;
    persist(); syncFloatBar(); draw();
    toast('Drawing pasted');
  }

  function dashOf(d) {
    if (d.dash && DASHES[d.dash]) return DASHES[d.dash];
    return [];
  }

  function drawArrowHead(a, b, size) {
    const ang = Math.atan2(b[1] - a[1], b[0] - a[0]);
    const s = size || 10;
    ctx.beginPath();
    ctx.moveTo(b[0], b[1]);
    ctx.lineTo(b[0] - s * Math.cos(ang - 0.42), b[1] - s * Math.sin(ang - 0.42));
    ctx.moveTo(b[0], b[1]);
    ctx.lineTo(b[0] - s * Math.cos(ang + 0.42), b[1] - s * Math.sin(ang + 0.42));
    ctx.stroke();
  }

  function drawInlineLabel(text, x, y, col) {
    if (!text) return;
    ctx.save();
    ctx.font = '11px -apple-system,Segoe UI,sans-serif';
    ctx.textBaseline = 'middle';
    const pad = 5, w = ctx.measureText(text).width + pad * 2;
    const rx = Math.max(4, Math.min(x - w / 2, G.pw - w - 4));
    const ry = Math.max(G.top + 4, Math.min(y - 11, G.top + G.ph - 22));
    ctx.fillStyle = 'rgba(20,24,31,.88)';
    ctx.fillRect(rx, ry, w, 18);
    ctx.strokeStyle = col;
    ctx.lineWidth = 0.8;
    ctx.strokeRect(rx + 0.5, ry + 0.5, w - 1, 17);
    ctx.fillStyle = col;
    ctx.fillText(text, rx + pad, ry + 9);
    ctx.restore();
  }

  function fmtDateShort(t) {
    return isIntra() ? fmtT(Math.round(t * 86400)) : fmtD(Math.round(t));
  }

  /* ---------- enhanced drawDrawings ---------- */
  function enhancedDrawDrawings() {
    if (hideAll) return;
    const list = cur().filter((d) => !d.hidden);
    if (pend && pend.pts.length) {
      const ppts = pend.type === 'brush' ? pend.pts : pend.pts.concat(pend.hover ? [pend.hover] : []);
      list.push({ ...pend, pts: ppts, ghost: true });
    }
    const span = (G.W + G.H) * 4;
    list.forEach((d) => {
      const on = d === sel, hov = d === hoverD && !on;
      const baseW = d.lw || 1.4;
      ctx.save();
      ctx.lineWidth = on ? Math.max(baseW + 0.8, 2) : hov ? baseW + 0.4 : baseW;
      const defCol = d.type === 'measure' ? C.blue
        : d.type === 'proj' ? C.gold
          : d.type === 'avwap' ? '#22d3ee'
            : d.type === 'vline' ? '#4ea1ff'
              : d.type === 'text' ? '#f0b429'
                : '#e0e3e8';
      const col = d.col || defCol;
      ctx.strokeStyle = col;
      ctx.fillStyle = col;
      ctx.setLineDash(dashOf(d));
      ctx.font = '11px -apple-system,Segoe UI,sans-serif';
      ctx.textBaseline = 'middle';
      const pts = d.pts.map(PP);
      const { extL, extR } = effectiveExt(d);

      if (d.type === 'avwap') {
        const arr = avwapFrom(d.pts[0].t);
        if (!arr) { dot(pts); ctx.restore(); return; }
        ctx.strokeStyle = d.col || '#22d3ee';
        ctx.lineWidth = on ? baseW + 0.8 : Math.max(baseW, 1.5);
        const a0 = Math.max(0, Math.floor(view.i0)), z0 = Math.min(B.length - 1, Math.ceil(view.i0 + view.n));
        ctx.beginPath(); let st = false; d._poly = [];
        for (let i = a0; i <= z0; i++) {
          const v = arr[i]; if (v == null) continue;
          const X = iToX(i), Yv = pToY(v);
          d._poly.push([X, Yv]); st ? ctx.lineTo(X, Yv) : ctx.moveTo(X, Yv); st = true;
        }
        ctx.stroke();
        if (d._poly.length) {
          const L = d._poly[d._poly.length - 1];
          tag((d.label ? d.label + ' ' : 'AVWAP ') + fp(arr[B.length - 1]), Math.min(L[0] + 6, G.pw - 120), L[1] - 9, d.col || '#22d3ee');
        }
        const ax = tToX(d.pts[0].t);
        ctx.setLineDash([2, 3]); seg([ax, G.top], [ax, G.top + G.ph]); ctx.setLineDash([]);
        if (on) dot(pts);
        ctx.restore(); return;
      }

      if (d.type === 'trend' || d.type === 'ray' || d.type === 'extline' || d.type === 'arrow') {
        if (pts.length < 2) { dot(pts); ctx.restore(); return; }
        const [a, b] = pts;
        const [e0, e1] = extendSegment(a, b, extL, extR, span);
        seg(e0, e1);
        if (d.type === 'arrow') { ctx.setLineDash([]); drawArrowHead(a, b, 10 + baseW); }
        if (d.label) drawInlineLabel(d.label, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 12, col);
        if (on || d.ghost) {
          ctx.setLineDash([]);
          const [A, Bp] = d.pts;
          const bars = Math.round(Math.abs(xToI(b[0]) - xToI(a[0])));
          const chg = A.p ? (Bp.p / A.p - 1) * 100 : 0;
          const badge = (rateChart() ? bpf(Bp.p - A.p) : pct(chg)) + ' · ' + bars + 'b';
          const tw = ctx.measureText(badge).width + 10;
          tag(badge, Math.max(4, Math.min(b[0] + 8, G.pw - tw - 4)), Math.max(G.top + 4, Math.min(b[1] - 9, G.top + G.ph - 22)), col);
        }
      } else if (d.type === 'hline' || d.type === 'hray') {
        const y = pts[0][1];
        const x0 = d.type === 'hray' ? pts[0][0] : 0;
        seg([x0, y], [G.pw, y]);
        const priceTxt = (d.label ? d.label + ' · ' : '') + fp(d.pts[0].p);
        ctx.setLineDash([]);
        tag(priceTxt, G.pw - ctx.measureText(priceTxt).width - 14, y - 9, col);
      } else if (d.type === 'vline') {
        const x = pts[0][0];
        seg([x, G.top], [x, G.top + G.ph]);
        ctx.setLineDash([]);
        const lbl = (d.label ? d.label + ' · ' : '') + fmtDateShort(d.pts[0].t);
        const w = ctx.measureText(lbl).width + 10;
        tag(lbl, Math.max(2, Math.min(x - w / 2, G.pw - w - 2)), G.top + G.ph - 22, col);
      } else if (d.type === 'rect') {
        if (pts.length < 2) { dot(pts); ctx.restore(); return; }
        const [a, b] = pts;
        const x0 = extL ? 0 : Math.min(a[0], b[0]);
        const x1 = extR ? G.pw : Math.max(a[0], b[0]);
        const y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]);
        ctx.strokeRect(x0, y0, x1 - x0, y1 - y0);
        ctx.globalAlpha = d.fillAlpha != null ? d.fillAlpha : 0.10;
        ctx.fillStyle = d.fill || col;
        ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
        ctx.globalAlpha = 1;
        if (d.label) drawInlineLabel(d.label, (x0 + x1) / 2, y0 + 12, col);
      } else if (d.type === 'channel') {
        if (pts.length < 2) { dot(pts); ctx.restore(); return; }
        const [a, b] = pts;
        const [a0, b0] = extendSegment(a, b, extL, extR, span);
        seg(a0, b0);
        if (pts.length > 2) {
          const off = pts[2][1] - (a[1] + (b[1] - a[1]) * ((pts[2][0] - a[0]) / ((b[0] - a[0]) || 1)));
          const [a2, b2] = extendSegment([a[0], a[1] + off], [b[0], b[1] + off], extL, extR, span);
          const [am, bm] = extendSegment([a[0], a[1] + off / 2], [b[0], b[1] + off / 2], extL, extR, span);
          ctx.save();
          ctx.globalAlpha = d.fillAlpha != null ? d.fillAlpha : 0.08;
          ctx.fillStyle = d.fill || col;
          ctx.beginPath(); ctx.moveTo(a0[0], a0[1]); ctx.lineTo(b0[0], b0[1]); ctx.lineTo(b2[0], b2[1]); ctx.lineTo(a2[0], a2[1]); ctx.closePath(); ctx.fill();
          ctx.restore();
          seg(a2, b2);
          ctx.setLineDash([3, 4]); seg(am, bm); ctx.setLineDash(dashOf(d));
        }
        if (d.label) drawInlineLabel(d.label, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 12, col);
      } else if (d.type === 'fib') {
        if (pts.length < 2) { dot(pts); ctx.restore(); return; }
        const [A, Bp] = d.pts, lg = SC() === 'log';
        const x0 = extL ? 0 : Math.min(pts[0][0], pts[1][0]);
        const x1 = extR ? G.pw : Math.max(pts[0][0], pts[1][0]);
        const lvls = (d.fibLevels && d.fibLevels.length) ? d.fibLevels : DEFAULT_FIB;
        lvls.forEach((f) => {
          const p = lg ? A.p * Math.pow(Bp.p / A.p, 1 - f) : Bp.p - (Bp.p - A.p) * f;
          const y = pToY(p); if (!isFinite(y)) return;
          ctx.globalAlpha = f > 1 ? 0.55 : 1;
          seg([x0, y], [x1, y]);
          ctx.fillText(f + '  ' + fp(p), x0 + 4, y - 7);
          ctx.globalAlpha = 1;
        });
        if (lg) { ctx.fillStyle = C.dim; ctx.fillText('geometric (log) levels', x0 + 4, Math.min(pts[0][1], pts[1][1]) - 20); }
      } else if (d.type === 'measure') {
        if (pts.length < 2) { dot(pts); ctx.restore(); return; }
        const [a, b] = pts, [A, Bp] = d.pts;
        ctx.globalAlpha = 0.12;
        ctx.fillRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
        ctx.globalAlpha = 1; seg(a, b);
        const bars = Math.round(Math.abs(xToI(b[0]) - xToI(a[0]))), days = Math.round(Math.abs(Bp.t - A.t)), r = Bp.p / A.p;
        const lab = bars + ' bars' + (is23(bars) ? ' (' + Math.round(bars / P('cnt')) + '×' + P('cnt') + ')' : '') +
          ' · ' + (rateChart() ? bpf(Bp.p - A.p) : pct((r - 1) * 100) + ' · ×' + r.toFixed(3)) +
          ' · ' + (days > 730 ? (days / 365.25).toFixed(1) + ' yrs' : days + ' days');
        const w = ctx.measureText(lab).width + 12, x = Math.min(Math.max(b[0] - w / 2, 2), G.pw - w - 2), y = b[1] + (b[1] < a[1] ? -26 : 8);
        ctx.fillStyle = is23(bars) ? C.gold : '#2b4a70'; ctx.fillRect(x, y, w, 18);
        ctx.fillStyle = is23(bars) ? '#111' : '#fff'; ctx.fillText(lab, x + 6, y + 9);
      } else if (d.type === 'proj') {
        if (pts.length < 2) { dot(pts); ctx.restore(); return; }
        seg(pts[0], pts[1]);
        if (pts.length < 3) { dot(pts); ctx.restore(); return; }
        const [A, Bp, Cp] = d.pts; seg(pts[1], pts[2]);
        const geo = Cp.p * (Bp.p / A.p), ari = Cp.p + (Bp.p - A.p), dx = pts[1][0] - pts[0][0], xe = pts[2][0] + dx;
        ctx.setLineDash([5, 4]); seg(pts[2], [xe, pToY(geo)]); ctx.setLineDash([]);
        [[geo, 'Geometric ' + fp(geo) + ' (' + pct((geo / Cp.p - 1) * 100) + ')', C.gold],
          [ari, 'Arithmetic ' + fp(ari) + (ari > 0 ? ' (' + pct((ari / Cp.p - 1) * 100) + ')' : ''), '#8a93a1']].forEach(([p, l, c]) => {
          if (!(p > 0) && SC() === 'log') return;
          const y = pToY(p), tx = Math.min(xe + 6, G.pw - ctx.measureText(l).width - 24);
          ctx.strokeStyle = c; ctx.globalAlpha = 0.9; seg([pts[2][0], y], [G.pw, y]); ctx.globalAlpha = 1;
          if (y < G.top + 4) tag('↑ ' + l, tx, G.top + 4 + (c === C.gold ? 0 : 22), c);
          else if (y > G.top + G.ph - 4) tag('↓ ' + l, tx, G.top + G.ph - 22 - (c === C.gold ? 0 : 22), c);
          else tag(l, tx, y - 9, c);
        });
      } else if (d.type === 'longpos' || d.type === 'shortpos') {
        if (pts.length < 3) { dot(pts); ctx.restore(); return; }
        const [pE, pT, pS] = pts;
        const x0 = Math.min(pE[0], pT[0]), x1 = Math.max(pE[0], pT[0], pE[0] + 24);
        const yE = pE[1], yT = pT[1], yS = pS[1];
        const m = posMetrics(d);
        // Profit zone
        ctx.fillStyle = 'rgba(38,166,154,.20)';
        ctx.fillRect(x0, Math.min(yE, yT), x1 - x0, Math.abs(yT - yE));
        // Stop zone
        ctx.fillStyle = 'rgba(239,83,80,.20)';
        ctx.fillRect(x0, Math.min(yE, yS), x1 - x0, Math.abs(yS - yE));
        ctx.setLineDash([]);
        ctx.strokeStyle = '#26a69a'; ctx.lineWidth = on ? 1.8 : 1.1; seg([x0, yT], [x1, yT]);
        ctx.strokeStyle = '#ef5350'; ctx.lineWidth = on ? 1.8 : 1.1; seg([x0, yS], [x1, yS]);
        ctx.strokeStyle = '#e0e3e8'; ctx.lineWidth = on ? 2 : 1.3; seg([x0, yE], [x1, yE]);
        const tLab = `Target ${fp(m.tgt)} (${m.rewardPct >= 0 ? '+' : ''}${m.rewardPct.toFixed(2)}%)`;
        const sLab = `Stop ${fp(m.stp)} (${m.riskPct >= 0 ? '-' : '+'}${Math.abs(m.riskPct).toFixed(2)}%)`;
        const rLab = (d.type === 'shortpos' ? 'SHORT' : 'LONG') + (m.rr != null ? ' · R/R ' + m.rr.toFixed(2) : '') + (d.label ? ' · ' + d.label : '');
        tag(tLab, x0 + 4, yT + (yT < yE ? -20 : 4), '#26a69a');
        tag(sLab, x0 + 4, yS + (yS > yE ? 4 : -20), '#ef5350');
        tag(rLab, x0 + 4, yE - 9, '#e0e3e8');
      } else if (d.type === 'text') {
        const [x, y] = pts[0];
        const txt = d.label || 'Note (double-click to edit)';
        ctx.font = (d.lw >= 3 ? '600 14px' : d.lw >= 2 ? '500 13px' : '500 12px') + ' -apple-system,Segoe UI,sans-serif';
        const lines = String(txt).split('\n');
        const lh = 16;
        const w = Math.max(...lines.map((l) => ctx.measureText(l).width)) + 14;
        const h = lines.length * lh + 8;
        ctx.setLineDash([]);
        ctx.fillStyle = 'rgba(20,24,31,.90)';
        ctx.fillRect(x, y - h / 2, w, h);
        ctx.strokeStyle = on ? '#4ea1ff' : col;
        ctx.lineWidth = on ? 1.8 : 1;
        ctx.strokeRect(x + 0.5, y - h / 2 + 0.5, w - 1, h - 1);
        ctx.fillStyle = col;
        ctx.textBaseline = 'middle';
        lines.forEach((l, i) => ctx.fillText(l, x + 7, y - h / 2 + 4 + lh * (i + 0.5)));
        d._box = [x, y - h / 2, w, h];
      } else if (d.type === 'brush') {
        if (pts.length > 1) {
          ctx.beginPath();
          pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
          ctx.stroke();
        }
      }

      if (on || d.ghost) {
        ctx.setLineDash([]);
        ctx.strokeStyle = d.locked ? '#f0b429' : '#4ea1ff';
        ctx.lineWidth = 1.6;
        if (d.type === 'brush') {
          if (pts.length) dot([pts[0], pts[pts.length - 1]]);
        } else {
          dot(pts);
        }
      }
      ctx.restore();
    });
  }

  /* ---------- enhanced hit detection (covers extensions + all new tools) ---------- */
  function enhancedHit(x, y) {
    if (hideAll || !G) return null;
    let best = null, bd = 9;
    const span = (G.W + G.H) * 4;
    const list = cur();
    for (let idx = list.length - 1; idx >= 0; idx--) {
      const d = list[idx];
      if (d.hidden) continue;
      const pts = d.pts.map(PP);
      const { extL, extR } = effectiveExt(d);
      const segs = [];
      if (d.type === 'avwap' && d._poly) {
        for (let i = 0; i < d._poly.length - 1; i++) segs.push([d._poly[i], d._poly[i + 1]]);
      } else if (d.type === 'hline') {
        segs.push([[0, pts[0][1]], [G.pw, pts[0][1]]]);
      } else if (d.type === 'hray') {
        segs.push([[pts[0][0], pts[0][1]], [G.pw, pts[0][1]]]);
      } else if (d.type === 'vline') {
        segs.push([[pts[0][0], G.top], [pts[0][0], G.top + G.ph]]);
      } else if (d.type === 'trend' || d.type === 'ray' || d.type === 'extline' || d.type === 'arrow') {
        if (pts.length >= 2) segs.push(extendSegment(pts[0], pts[1], extL, extR, span));
      } else if (d.type === 'rect' && pts.length > 1) {
        const [a, b] = pts;
        const x0 = extL ? 0 : Math.min(a[0], b[0]), x1 = extR ? G.pw : Math.max(a[0], b[0]);
        const y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]);
        segs.push([[x0, y0], [x1, y0]], [[x1, y0], [x1, y1]], [[x1, y1], [x0, y1]], [[x0, y1], [x0, y0]]);
      } else if (d.type === 'channel' && pts.length > 1) {
        const [a, b] = pts;
        segs.push(extendSegment(a, b, extL, extR, span));
        if (pts.length > 2) {
          const off = pts[2][1] - (a[1] + (b[1] - a[1]) * ((pts[2][0] - a[0]) / ((b[0] - a[0]) || 1)));
          segs.push(extendSegment([a[0], a[1] + off], [b[0], b[1] + off], extL, extR, span));
          segs.push(extendSegment([a[0], a[1] + off / 2], [b[0], b[1] + off / 2], extL, extR, span));
        }
      } else if (d.type === 'fib' && pts.length > 1) {
        const [A, Bp] = d.pts, lg = SC() === 'log';
        const x0 = extL ? 0 : Math.min(pts[0][0], pts[1][0]);
        const x1 = extR ? G.pw : Math.max(pts[0][0], pts[1][0]);
        const lvls = (d.fibLevels && d.fibLevels.length) ? d.fibLevels : DEFAULT_FIB;
        lvls.forEach((f) => {
          const p = lg ? A.p * Math.pow(Bp.p / A.p, 1 - f) : Bp.p - (Bp.p - A.p) * f;
          const yy = pToY(p); if (isFinite(yy)) segs.push([[x0, yy], [x1, yy]]);
        });
      } else if ((d.type === 'longpos' || d.type === 'shortpos') && pts.length >= 3) {
        const [pE, pT, pS] = pts;
        const x0 = Math.min(pE[0], pT[0]), x1 = Math.max(pE[0], pT[0], pE[0] + 24);
        const yMin = Math.min(pE[1], pT[1], pS[1]), yMax = Math.max(pE[1], pT[1], pS[1]);
        // handles take priority, or inside the shaded box
        for (const p of pts) { if (Math.hypot(p[0] - x, p[1] - y) <= 10) return d; }
        if (x >= x0 - 4 && x <= x1 + 4 && y >= yMin - 4 && y <= yMax + 4) return d;
      } else if (d.type === 'text') {
        const bx = d._box;
        if (bx && x >= bx[0] - 4 && x <= bx[0] + bx[2] + 4 && y >= bx[1] - 4 && y <= bx[1] + bx[3] + 4) return d;
        if (pts[0] && Math.hypot(pts[0][0] - x, pts[0][1] - y) < 16) return d;
      } else if (d.type === 'brush') {
        for (let i = 0; i < pts.length - 1; i++) segs.push([pts[i], pts[i + 1]]);
      } else {
        for (let i = 0; i < pts.length - 1; i++) segs.push([pts[i], pts[i + 1]]);
      }
      // Always allow grabbing anchor handles directly
      for (const p of pts) {
        const dh = Math.hypot(p[0] - x, p[1] - y);
        if (dh < bd) { bd = dh; best = d; }
      }
      for (const [a, b] of segs) {
        const dd = distSeg(x, y, a, b);
        if (dd < bd) { bd = dd; best = d; }
      }
    }
    return best;
  }

  function createPositionPts(anchor, isShort) {
    const x0 = tToX(anchor.t), y0 = pToY(anchor.p);
    const x1 = x0 + Math.max(G.step * 14, 70);
    const t1 = xToT(x1);
    const riskDy = Math.max(24, Math.min(G.ph * 0.12, 80));
    const rewardDy = riskDy * 2;
    const pT = yToP(isShort ? y0 + rewardDy : y0 - rewardDy);
    const pS = yToP(isShort ? y0 - riskDy : y0 + riskDy);
    return [anchor, { t: t1, p: pT }, { t: t1, p: pS }];
  }

  /* ---------- floating toolbar & popovers ---------- */
  function buildFloatBar() {
    floatBar = document.createElement('div');
    floatBar.className = 'tv-bar';
    floatBar.id = 'tvFloatBar';
    box.appendChild(floatBar);

    // Drag the floating toolbar itself by its grip
    let barDrag = null;
    floatBar.addEventListener('pointerdown', (e) => {
      e.stopPropagation();
      if (e.target.classList.contains('tv-grip')) {
        const br = floatBar.getBoundingClientRect(), cr = box.getBoundingClientRect();
        barDrag = { dx: e.clientX - br.left, dy: e.clientY - br.top, cr };
        e.target.setPointerCapture(e.pointerId);
      }
    });
    floatBar.addEventListener('pointermove', (e) => {
      if (!barDrag) return;
      const left = Math.max(4, Math.min(e.clientX - barDrag.cr.left - barDrag.dx, box.clientWidth - floatBar.offsetWidth - 4));
      const top = Math.max(4, Math.min(e.clientY - barDrag.cr.top - barDrag.dy, box.clientHeight - floatBar.offsetHeight - 4));
      barPos = { left, top };
      floatBar.style.left = left + 'px';
      floatBar.style.top = top + 'px';
      floatBar.style.transform = 'none';
    });
    floatBar.addEventListener('pointerup', () => { barDrag = null; });

    ctxMenu = document.createElement('div');
    ctxMenu.className = 'tv-pop';
    ctxMenu.id = 'tvCtxMenu';
    document.body.appendChild(ctxMenu);

    settingsDlg = document.createElement('div');
    settingsDlg.className = 'tv-dlg';
    settingsDlg.id = 'tvSettingsDlg';
    document.body.appendChild(settingsDlg);

    document.addEventListener('pointerdown', (e) => {
      if (ctxMenu.classList.contains('show') && !ctxMenu.contains(e.target)) closeMenus();
      if (settingsDlg.classList.contains('show') && !settingsDlg.contains(e.target) && !floatBar.contains(e.target)) {
        settingsDlg.classList.remove('show');
      }
    });
  }

  function closeMenus() {
    if (ctxMenu) ctxMenu.classList.remove('show');
  }

  function openColorPicker(anchorBtn, d) {
    closeMenus();
    ctxMenu.innerHTML = '<div class="tv-colors"></div><div style="padding:4px 6px;display:flex;align-items:center;justify-content:space-between;gap:8px;border-top:1px solid var(--line);margin-top:4px"><span style="color:var(--dim);font-size:11px">Custom</span><input type="color" id="tvCustomCol" style="width:44px;height:22px;border:0;background:none;cursor:pointer"></div>';
    const grid = ctxMenu.querySelector('.tv-colors');
    COLORS.forEach((c) => {
      const s = document.createElement('div');
      s.className = 'tv-c'; s.style.background = c;
      s.onclick = () => { pushUndo(); d.col = c; persist(); syncFloatBar(); draw(); closeMenus(); };
      grid.appendChild(s);
    });
    const ci = ctxMenu.querySelector('#tvCustomCol');
    ci.value = (d.col && /^#[0-9a-f]{6}$/i.test(d.col)) ? d.col : '#e0e3e8';
    ci.oninput = () => { d.col = ci.value; persist(); syncFloatBar(); draw(); };
    const r = anchorBtn.getBoundingClientRect();
    ctxMenu.style.left = Math.max(6, Math.min(r.left, innerWidth - 180)) + 'px';
    ctxMenu.style.top = (r.bottom + 4) + 'px';
    ctxMenu.classList.add('show');
  }

  function openSettings(d, cx, cy) {
    if (!d) return;
    closeMenus();
    const { extL, extR } = effectiveExt(d);
    const hasExt = EXT_TYPES.has(d.type);
    const hasFill = d.type === 'rect' || d.type === 'channel';
    const isFib = d.type === 'fib';
    settingsDlg.innerHTML = '';
    const h = document.createElement('h4');
    h.innerHTML = `<span>${d.type.toUpperCase()} Settings</span><button class="tv-btn" id="tvDlgX">×</button>`;
    settingsDlg.appendChild(h);
    settingsDlg.querySelector('#tvDlgX').onclick = () => settingsDlg.classList.remove('show');

    const addRow = (lbl, el) => {
      const r = document.createElement('div'); r.className = 'row';
      const s = document.createElement('span'); s.textContent = lbl; r.appendChild(s); r.appendChild(el);
      settingsDlg.appendChild(r);
    };

    // Text / label
    const lblIn = document.createElement('input');
    lblIn.type = 'text'; lblIn.value = d.label || ''; lblIn.placeholder = 'Optional label';
    lblIn.oninput = () => { d.label = lblIn.value; persist(); draw(); };
    addRow(d.type === 'text' ? 'Note text' : 'Label', lblIn);

    // Anchor price coordinates (TradingView Coordinates tab)
    if (d.type !== 'brush' && d.type !== 'vline') {
      const names = (d.type === 'longpos' || d.type === 'shortpos') ? ['Entry', 'Target', 'Stop'] : d.pts.map((_, i) => 'Point ' + (i + 1) + ' price');
      d.pts.forEach((pt, i) => {
        const pin = document.createElement('input');
        pin.type = 'number'; pin.step = 'any'; pin.value = +pt.p.toPrecision(7);
        pin.onchange = () => {
          const v = parseFloat(pin.value);
          if (!isFinite(v) || (SC() === 'log' && v <= 0)) return;
          pushUndo(); pt.p = v; persist(); draw();
        };
        addRow(names[i] || ('Price ' + (i + 1)), pin);
      });
    }

    if (hasExt) {
      const wrap = document.createElement('span');
      wrap.style.display = 'flex'; wrap.style.gap = '10px';
      const mkChk = (txt, val, fn) => {
        const l = document.createElement('label'); l.style.display = 'flex'; l.style.alignItems = 'center'; l.style.gap = '4px'; l.style.cursor = 'pointer';
        const c = document.createElement('input'); c.type = 'checkbox'; c.checked = val; c.onchange = () => { pushUndo(); fn(c.checked); persist(); syncFloatBar(); draw(); };
        l.appendChild(c); l.appendChild(document.createTextNode(txt)); return l;
      };
      wrap.appendChild(mkChk('Left', extL, (v) => { d.extL = v; }));
      wrap.appendChild(mkChk('Right', extR, (v) => { d.extR = v; }));
      addRow('Extend', wrap);
    }

    if (hasFill) {
      const op = document.createElement('input');
      op.type = 'range'; op.min = 0; op.max = 50; op.value = Math.round((d.fillAlpha != null ? d.fillAlpha : 0.1) * 100);
      op.oninput = () => { d.fillAlpha = +op.value / 100; persist(); draw(); };
      addRow('Fill opacity', op);
    }

    if (isFib) {
      const curLvls = new Set((d.fibLevels && d.fibLevels.length) ? d.fibLevels : DEFAULT_FIB);
      const wrap = document.createElement('div'); wrap.className = 'tv-fibs';
      DEFAULT_FIB.forEach((lv) => {
        const l = document.createElement('label');
        const c = document.createElement('input'); c.type = 'checkbox'; c.checked = curLvls.has(lv);
        c.onchange = () => {
          pushUndo();
          if (c.checked) curLvls.add(lv); else curLvls.delete(lv);
          d.fibLevels = [...curLvls].sort((a, b) => a - b);
          persist(); draw();
        };
        l.appendChild(c); l.appendChild(document.createTextNode(String(lv))); wrap.appendChild(l);
      });
      const hdr = document.createElement('div'); hdr.style.cssText = 'color:var(--dim);font-size:11px;margin-top:6px'; hdr.textContent = 'Fibonacci levels';
      settingsDlg.appendChild(hdr); settingsDlg.appendChild(wrap);
    }

    const acts = document.createElement('div'); acts.className = 'acts';
    const bClone = document.createElement('button'); bClone.className = 'tv-btn'; bClone.textContent = 'Clone';
    bClone.onclick = () => { duplicateDrawing(d, true); settingsDlg.classList.remove('show'); };
    const bOk = document.createElement('button'); bOk.className = 'tv-btn on'; bOk.textContent = 'Done';
    bOk.onclick = () => settingsDlg.classList.remove('show');
    acts.appendChild(bClone); acts.appendChild(bOk); settingsDlg.appendChild(acts);

    settingsDlg.classList.add('show');
    const left = Math.max(8, Math.min((cx || innerWidth / 2) - 150, innerWidth - 312));
    const top = Math.max(48, Math.min((cy || innerHeight / 3), innerHeight - settingsDlg.offsetHeight - 16));
    settingsDlg.style.left = left + 'px';
    settingsDlg.style.top = top + 'px';
    if (d.type === 'text') setTimeout(() => { lblIn.focus(); lblIn.select(); }, 20);
  }

  function syncFloatBar() {
    if (!floatBar) return;
    if (!sel || hideAll || !cur().includes(sel)) {
      floatBar.classList.remove('show');
      return;
    }
    const d = sel;
    const { extL, extR } = effectiveExt(d);
    const col = d.col || (d.type === 'avwap' ? '#22d3ee' : d.type === 'vline' ? '#4ea1ff' : d.type === 'text' ? '#f0b429' : '#e0e3e8');
    const lw = d.lw || 1.4;
    const dash = d.dash || 'solid';
    floatBar.innerHTML = '';

    const grip = document.createElement('span'); grip.className = 'tv-grip'; grip.textContent = '⋮⋮'; grip.title = 'Drag toolbar';
    floatBar.appendChild(grip);

    const mkBtn = (html, title, cls, fn) => {
      const b = document.createElement('button'); b.className = 'tv-btn' + (cls ? ' ' + cls : '');
      b.innerHTML = html; b.title = title; b.onclick = (e) => { e.stopPropagation(); fn(b, e); };
      floatBar.appendChild(b); return b;
    };
    const sep = () => { const s = document.createElement('span'); s.className = 'tv-sep'; floatBar.appendChild(s); };

    // Color
    mkBtn(`<span class="tv-swatch" style="background:${col}"></span>`, 'Line color', '', (b) => openColorPicker(b, d));

    // Line width cycle (1 -> 2 -> 3 -> 4)
    const lwNext = lw < 1.8 ? 2 : lw < 2.8 ? 3 : lw < 3.8 ? 4 : 1;
    mkBtn(`${Math.round(lw)}px`, 'Line thickness (click to cycle 1–4px)', '', () => {
      pushUndo(); d.lw = lwNext; persist(); syncFloatBar(); draw();
    });

    // Line style cycle (solid -> dashed -> dotted)
    const dashSym = dash === 'dashed' ? '- -' : dash === 'dotted' ? '···' : '—';
    const dashNext = dash === 'solid' ? 'dashed' : dash === 'dashed' ? 'dotted' : 'solid';
    mkBtn(dashSym, `Line style: ${dash} (click to cycle)`, '', () => {
      pushUndo(); d.dash = dashNext; persist(); syncFloatBar(); draw();
    });

    if (EXT_TYPES.has(d.type)) {
      sep();
      mkBtn('⇤', 'Extend left', extL ? 'on' : '', () => {
        pushUndo(); d.extL = !extL; persist(); syncFloatBar(); draw();
      });
      mkBtn('⇥', 'Extend right', extR ? 'on' : '', () => {
        pushUndo(); d.extR = !extR; persist(); syncFloatBar(); draw();
      });
    }

    sep();
    mkBtn('T', 'Edit label / text', d.label ? 'on' : '', (b) => {
      const r = b.getBoundingClientRect();
      openSettings(d, r.left, r.bottom + 8);
    });
    mkBtn('⧉ Clone', 'Clone with exact slope & style (⌘+Click or ⌘D)', '', () => {
      duplicateDrawing(d, true);
      toast('Cloned (exact slope & style)');
    });
    mkBtn('⚙', 'Settings & exact coordinates (double-click drawing)', '', (b) => {
      const r = b.getBoundingClientRect();
      openSettings(d, r.left, r.bottom + 8);
    });
    mkBtn(d.locked ? '🔒' : '🔓', d.locked ? 'Unlock drawing' : 'Lock drawing', d.locked ? 'on' : '', () => {
      pushUndo(); d.locked = !d.locked; persist(); syncFloatBar(); draw();
      toast(d.locked ? 'Drawing locked' : 'Drawing unlocked');
    });
    mkBtn('🗑', 'Delete (Del)', 'danger', () => {
      if (d.locked) { toast('Drawing is locked — unlock to delete'); return; }
      delSel();
    });

    if (barPos) {
      floatBar.style.left = barPos.left + 'px';
      floatBar.style.top = barPos.top + 'px';
      floatBar.style.transform = 'none';
    }
    floatBar.classList.add('show');
  }

  function showContextMenu(e) {
    if (!G) return;
    e.preventDefault();
    const [x, y] = pos(e);
    const h = enhancedHit(x, y);
    ctxMenu.innerHTML = '';
    const add = (label, right, fn, cls) => {
      const it = document.createElement('div');
      it.className = 'tv-ctx-it' + (cls ? ' ' + cls : '');
      it.innerHTML = `<span>${label}</span>${right ? `<small>${right}</small>` : ''}`;
      it.onclick = () => { closeMenus(); fn(); };
      ctxMenu.appendChild(it);
    };
    const sep = () => { const s = document.createElement('div'); s.className = 'tv-ctx-sep'; ctxMenu.appendChild(s); };

    if (h) {
      sel = h; syncFloatBar(); draw();
      add('Clone (exact slope & style)', '⌘+Click / ⌘D', () => { duplicateDrawing(h, true); toast('Cloned'); });
      add('Copy', '⌘C', () => copySelected());
      if (clipboard) add('Paste', '⌘V', () => pasteClipboard());
      sep();
      add('Settings & Coordinates…', 'Dbl-click', () => openSettings(h, e.clientX, e.clientY));
      if (EXT_TYPES.has(h.type)) {
        const { extL, extR } = effectiveExt(h);
        add(extL ? '✓ Extend Left' : 'Extend Left', '', () => { pushUndo(); h.extL = !extL; persist(); syncFloatBar(); draw(); });
        add(extR ? '✓ Extend Right' : 'Extend Right', '', () => { pushUndo(); h.extR = !extR; persist(); syncFloatBar(); draw(); });
      }
      add(h.locked ? 'Unlock' : 'Lock', '', () => { pushUndo(); h.locked = !h.locked; persist(); syncFloatBar(); draw(); });
      sep();
      add('Bring to Front', '', () => {
        pushUndo(); const arr = cur(); const i = arr.indexOf(h);
        if (i >= 0) { arr.splice(i, 1); arr.push(h); persist(); draw(); }
      });
      add('Send to Back', '', () => {
        pushUndo(); const arr = cur(); const i = arr.indexOf(h);
        if (i >= 0) { arr.splice(i, 1); arr.unshift(h); persist(); draw(); }
      });
      sep();
      add('Delete', 'Del', () => {
        if (h.locked) { toast('Unlock drawing to delete'); return; }
        delSel();
      }, 'danger');
    } else {
      if (clipboard) { add('Paste drawing', '⌘V', () => pasteClipboard()); sep(); }
      add('Add Horizontal Line here', 'Alt+H', () => quickAdd('hline', x, y));
      add('Add Horizontal Ray here', 'Alt+J', () => quickAdd('hray', x, y));
      add('Add Vertical Line here', 'Alt+V', () => quickAdd('vline', x, y));
      sep();
      add(hideAll ? 'Show All Drawings' : 'Hide All Drawings', '', () => toggleHideAll());
      add(lockAll ? 'Unlock All Drawings' : 'Lock All Drawings', '', () => toggleLockAll());
      add('Reset Chart View', 'Alt+R', () => { Y.auto = true; setRange(isIntra() ? S.yrsI : S.yrs); draw(); });
    }
    ctxMenu.classList.add('show');
    ctxMenu.style.left = Math.max(6, Math.min(e.clientX, innerWidth - ctxMenu.offsetWidth - 8)) + 'px';
    ctxMenu.style.top = Math.max(6, Math.min(e.clientY, innerHeight - ctxMenu.offsetHeight - 8)) + 'px';
  }

  function quickAdd(type, x, y) {
    if (!G || x > G.pw) return;
    pushUndo();
    const p = snapP(x, y);
    const d = { type, pts: [p], id: Date.now() };
    cur().push(d); sel = d; persist(); syncFloatBar(); draw();
  }

  function toggleStay() {
    stayInDraw = !stayInDraw;
    const b = $('tStay'); if (b) b.classList.toggle('tv-active', stayInDraw);
    toast(stayInDraw ? 'Stay in drawing mode ON' : 'Stay in drawing mode OFF');
  }
  function toggleLockAll() {
    lockAll = !lockAll;
    const b = $('tLockAll'); if (b) b.classList.toggle('tv-warn', lockAll);
    toast(lockAll ? 'All drawings locked' : 'Drawings unlocked');
  }
  function toggleHideAll() {
    hideAll = !hideAll;
    const b = $('tHideAll'); if (b) b.classList.toggle('tv-warn', hideAll);
    syncFloatBar(); draw();
    toast(hideAll ? 'Drawings hidden' : 'Drawings visible');
  }

  /* ---------- inject extra TradingView tools into #tools ---------- */
  function injectTools() {
    const rail = $('tools'); if (!rail || $('tStay')) return;
    const sp = rail.querySelector('.sp');
    const mkTool = (id, dataT, title, svg) => {
      const b = document.createElement('button');
      b.className = 'tool'; if (id) b.id = id; if (dataT) b.dataset.t = dataT;
      b.title = title; b.innerHTML = `<svg viewBox="0 0 20 20">${svg}</svg>`;
      return b;
    };

    const newTools = [
      ['extline', 'Extended Line (both directions)', '<path d="M2 16L18 4"/><circle cx="7" cy="12.2" r="1.5"/><circle cx="13" cy="7.8" r="1.5"/>'],
      ['hray', 'Horizontal Ray (Alt+J)', '<circle cx="5" cy="10" r="1.7"/><path d="M5 10h13"/>'],
      ['vline', 'Vertical Line (Alt+V)', '<path d="M10 2v16"/><circle cx="10" cy="10" r="1.6"/>'],
      ['arrow', 'Arrow', '<path d="M3 16L16 4M11 4h5v5"/>'],
      ['longpos', 'Long Position (Risk / Reward)', '<rect x="3" y="4" width="14" height="7" fill="rgba(38,166,154,.35)"/><rect x="3" y="11" width="14" height="5" fill="rgba(239,83,80,.35)"/><path d="M3 11h14"/>'],
      ['shortpos', 'Short Position (Risk / Reward)', '<rect x="3" y="4" width="14" height="5" fill="rgba(239,83,80,.35)"/><rect x="3" y="9" width="14" height="7" fill="rgba(38,166,154,.35)"/><path d="M3 9h14"/>'],
      ['text', 'Text Note', '<path d="M4 5h12M10 5v11M7 16h6"/>'],
      ['brush', 'Brush (freehand)', '<path d="M3 15c3-6 5 2 8-4s4-4 6-6"/>'],
    ];

    // Insert right after the existing drawing tools (before .sp)
    newTools.forEach(([t, title, svg]) => {
      const b = mkTool(null, t, title, svg);
      b.onclick = () => setTool(t);
      rail.insertBefore(b, sp);
    });

    // Utility controls before Delete/Clear
    const tDel = $('tDel');
    const utilDefs = [
      ['tUndo', 'Undo drawing (⌘Z)', '<path d="M6 8H13a4 4 0 010 8H9M6 8l3-3M6 8l3 3"/>', doUndo],
      ['tRedo', 'Redo drawing (⌘⇧Z)', '<path d="M14 8H7a4 4 0 000 8h4M14 8l-3-3M14 8l-3 3"/>', doRedo],
      ['tStay', 'Stay in drawing mode', '<path d="M4 16l3-1 8-8-2-2-8 8-1 3z"/><circle cx="15" cy="15" r="2.2"/>', toggleStay],
      ['tLockAll', 'Lock all drawings', '<rect x="5" y="9" width="10" height="8" rx="1.5"/><path d="M7 9V6a3 3 0 016 0v3"/>', toggleLockAll],
      ['tHideAll', 'Hide / show all drawings', '<path d="M2 10s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5z"/><circle cx="10" cy="10" r="2"/>', toggleHideAll],
    ];
    utilDefs.forEach(([id, title, svg, fn]) => {
      const b = mkTool(id, null, title, svg);
      b.onclick = fn;
      rail.insertBefore(b, tDel);
    });
    syncUndoBtns();
  }

  /* ---------- interaction wiring (capture phase on box + global overrides) ---------- */
  function attachHandlers() {
    // Extend NEED map for new tools
    Object.assign(NEED, { extline: 2, hray: 1, vline: 1, arrow: 2, longpos: 1, shortpos: 1, text: 1, brush: 1 });

    // Override global drawing/hit/delete functions so index.html's draw() uses ours directly
    window.drawDrawings = enhancedDrawDrawings;
    window.hit = enhancedHit;
    const origDelSel = window.delSel;
    window.delSel = function patchedDelSel() {
      if (!sel) return;
      if (sel.locked || lockAll) { toast('Drawing is locked'); return; }
      pushUndo();
      origDelSel();
      syncFloatBar();
    };
    const origLoadDrawings = window.loadDrawings;
    window.loadDrawings = function patchedLoadDrawings() {
      origLoadDrawings();
      syncFloatBar(); syncUndoBtns();
    };

    // Wrap Clear All so it's undoable
    const tClr = $('tClr');
    if (tClr && tClr.onclick) {
      const origClr = tClr.onclick;
      tClr.onclick = (e) => {
        if (tClr.dataset.arm && cur().length) pushUndo();
        origClr(e);
        syncFloatBar();
      };
    }

    // Pointerdown (capture): handle Brush start, Cmd/Ctrl+Click clone, and enhanced drawing drag
    box.addEventListener('pointerdown', (e) => {
      if (!G) return;
      if (floatBar && floatBar.contains(e.target)) return;
      closeMenus();
      if (e.button === 2) return; // right-click handled by contextmenu
      if (ptrs.size >= 1) { tvDrag = null; return; } // 2nd finger = let index.html handle pinch

      const [x, y] = pos(e);
      if (x > G.pw) return;

      // Freehand Brush
      if (tool === 'brush') {
        e.stopImmediatePropagation();
        try { box.setPointerCapture(e.pointerId); } catch (_) { /* synthetic event */ }
        pushUndo();
        const pt = { t: xToT(x), p: yToP(y) };
        const d = { type: 'brush', pts: [pt], id: Date.now(), lw: 2 };
        cur().push(d); sel = d;
        tvDrag = { mode: 'brush', pid: e.pointerId, d, lastX: x, lastY: y };
        syncFloatBar(); draw();
        return;
      }

      if (tool !== 'cursor') return;

      const h = enhancedHit(x, y);
      if (!h) {
        // Clicked empty space: let index.html pan, and hide floating bar
        if (sel) { sel = null; syncFloatBar(); }
        return;
      }

      // Intercept drawing selection / clone / drag
      e.stopImmediatePropagation();
      try { box.setPointerCapture(e.pointerId); } catch (_) { /* synthetic event */ }

      // Cmd+Click (Mac) or Ctrl+Click (Win/Linux): CLONE with exact slope, extensions, & style!
      if (e.metaKey || e.ctrlKey) {
        e.preventDefault();
        pushUndo();
        const c = cloneDrawing(h);
        cur().push(c);
        sel = c;
        tvDrag = {
          mode: 'cloneMove', pid: e.pointerId, d: c, x0: x, y0: y,
          origPts: c.pts.map((p) => ({ ...p })), moved: false,
        };
        syncFloatBar(); draw();
        return;
      }

      sel = h;
      syncFloatBar();

      if (h.locked || lockAll) {
        draw();
        return;
      }

      // Check anchor handles
      const pts = h.pts.map(PP);
      let pi = -1, bd = 11;
      if (h.type !== 'brush') {
        pts.forEach((p, i) => {
          const dd = Math.hypot(p[0] - x, p[1] - y);
          if (dd < bd) { bd = dd; pi = i; }
        });
      }
      tvDrag = {
        mode: pi >= 0 ? 'handle' : 'move',
        pid: e.pointerId, d: h, pi, x0: x, y0: y,
        origPts: h.pts.map((p) => ({ ...p })),
        pushed: false, moved: false,
      };
      draw();
    }, true);

    // Pointermove (capture): handle tvDrag, Shift-constrain on pending drawings, hover feedback
    box.addEventListener('pointermove', (e) => {
      if (!G) return;
      const [x, y] = pos(e);

      if (tvDrag && tvDrag.pid === e.pointerId) {
        e.stopImmediatePropagation();
        HV.x = x; HV.y = y;
        const d = tvDrag.d;
        if (tvDrag.mode === 'brush') {
          if (Math.hypot(x - tvDrag.lastX, y - tvDrag.lastY) >= 3) {
            d.pts.push({ t: xToT(x), p: yToP(y) });
            tvDrag.lastX = x; tvDrag.lastY = y;
            draw();
          }
          return;
        }
        if (Math.hypot(x - tvDrag.x0, y - tvDrag.y0) > 2) tvDrag.moved = true;
        if (!tvDrag.moved) return;
        if (tvDrag.mode !== 'cloneMove' && !tvDrag.pushed) {
          pushUndo();
          tvDrag.pushed = true;
        }
        if (tvDrag.mode === 'handle') {
          let sx = x, sy = y;
          if (e.shiftKey && CONSTRAIN_TYPES.has(d.type) && d.pts.length >= 2) {
            const other = d.pts[tvDrag.pi === 0 ? 1 : 0];
            const [ox, oy] = PP(other);
            [sx, sy] = constrainAngle(ox, oy, x, y);
          }
          const np = snapP(sx, sy);
          d.pts[tvDrag.pi] = np;
          if (d.type === 'longpos' || d.type === 'shortpos') {
            if (tvDrag.pi === 1) d.pts[2].t = np.t;
            else if (tvDrag.pi === 2) d.pts[1].t = np.t;
          }
        } else {
          // Exact slope & bar-length preserving translation
          d.pts = translatePoints(tvDrag.origPts, tvDrag.x0, tvDrag.y0, x, y, G.step, coordsCtx());
        }
        draw();
        return;
      }

      // Shift-constrain preview while placing 2nd point of a line
      if (pend && pend.pts.length >= 1 && e.shiftKey && CONSTRAIN_TYPES.has(pend.type)) {
        const [ox, oy] = PP(pend.pts[0]);
        const [cx, cy] = constrainAngle(ox, oy, x, y);
        pend.hover = snapP(cx, cy);
        HV.x = cx; HV.y = cy;
        e.stopImmediatePropagation();
        draw();
        return;
      }

      // Subtle hover highlight & cursor in cursor mode
      if (tool === 'cursor' && !drag && x <= G.pw) {
        const h = enhancedHit(x, y);
        if (h !== hoverD) {
          hoverD = h;
          box.style.cursor = h ? (e.metaKey || e.ctrlKey ? 'copy' : 'pointer') : 'crosshair';
          draw();
        }
      } else if (hoverD) {
        hoverD = null;
      }
    }, true);

    // Pointerup (capture): finalize tvDrag or new/enhanced tool clicks
    box.addEventListener('pointerup', (e) => {
      if (!G) return;
      if (tvDrag && tvDrag.pid === e.pointerId) {
        e.stopImmediatePropagation();
        const st = tvDrag; tvDrag = null;
        if (st.mode === 'cloneMove') {
          if (!st.moved) offsetClone(st.d, 22);
          toast('Cloned (exact slope & style)');
          persist(); syncFloatBar(); draw();
        } else if (st.mode === 'brush') {
          if (st.d.pts.length < 2) {
            DR[chartKey()] = cur().filter((x) => x !== st.d); sel = null;
          } else {
            persist();
          }
          if (!stayInDraw && !e.shiftKey) setTool('cursor');
          syncFloatBar(); draw();
        } else if (st.moved) {
          persist(); syncFloatBar(); draw();
        }
        return;
      }

      // Intercept tool placement so we handle Undo, Shift-constrain, new tools, and Stay-in-Draw
      if (tool !== 'cursor' && tool !== 'brush' && e.button === 0 && !multi && ptrs.size <= 1) {
        const [x, y] = pos(e);
        if (x >= G.pw) return;
        e.stopImmediatePropagation();
        ptrs.delete(e.pointerId);
        let sx = x, sy = y;
        if (pend && pend.pts.length >= 1 && e.shiftKey && CONSTRAIN_TYPES.has(tool)) {
          const [ox, oy] = PP(pend.pts[0]);
          [sx, sy] = constrainAngle(ox, oy, x, y);
        }
        const p = snapP(sx, sy);
        if (!pend) pend = { type: tool, pts: [] };
        pend.pts.push(p);
        if (pend.pts.length >= (NEED[tool] || 2)) {
          pushUndo();
          let pts = pend.pts;
          if (tool === 'longpos' || tool === 'shortpos') pts = createPositionPts(p, tool === 'shortpos');
          const d = { type: tool, pts, id: Date.now() };
          if (tool === 'extline') { d.extL = true; d.extR = true; }
          if (tool === 'ray' || tool === 'hray') { d.extR = true; }
          if (tool === 'text') d.label = 'Note';
          cur().push(d);
          sel = d; pend = null;
          persist();
          if (tool === 'measure' || (!stayInDraw && !e.shiftKey)) setTool('cursor');
          syncFloatBar(); draw();
          if (d.type === 'text') openSettings(d, e.clientX, e.clientY);
        } else {
          draw();
        }
      }
    }, true);

    box.addEventListener('pointercancel', (e) => {
      if (tvDrag && tvDrag.pid === e.pointerId) { tvDrag = null; draw(); }
    }, true);

    // Double-click on a drawing opens Settings / Coordinates (instead of resetting zoom)
    box.addEventListener('dblclick', (e) => {
      if (!G || tool !== 'cursor') return;
      const [x, y] = pos(e);
      if (x > G.pw) return;
      const h = enhancedHit(x, y);
      if (h) {
        e.stopImmediatePropagation();
        sel = h; syncFloatBar(); draw();
        openSettings(h, e.clientX, e.clientY);
      }
    }, true);

    // Right-click context menu
    box.addEventListener('contextmenu', showContextMenu);

    // Keyboard shortcuts (TradingView parity)
    document.addEventListener('keydown', (e) => {
      const tagN = e.target && e.target.tagName;
      const editing = tagN === 'INPUT' || tagN === 'TEXTAREA' || tagN === 'SELECT' || (e.target && e.target.isContentEditable);
      if (editing) {
        if (e.key === 'Escape') { settingsDlg && settingsDlg.classList.remove('show'); closeMenus(); }
        return;
      }
      const mod = e.metaKey || e.ctrlKey;
      const k = e.key.toLowerCase();

      if (e.key === 'Escape') {
        closeMenus();
        if (settingsDlg && settingsDlg.classList.contains('show')) { settingsDlg.classList.remove('show'); e.stopImmediatePropagation(); return; }
        setTimeout(syncFloatBar, 0);
        return;
      }
      if (mod && k === 'z') {
        e.preventDefault(); e.stopImmediatePropagation();
        if (e.shiftKey) doRedo(); else doUndo();
        return;
      }
      if (mod && k === 'y') { e.preventDefault(); e.stopImmediatePropagation(); doRedo(); return; }
      if (mod && k === 'd' && sel) {
        e.preventDefault(); e.stopImmediatePropagation();
        duplicateDrawing(sel, true); toast('Cloned (exact slope & style)');
        return;
      }
      if (mod && k === 'c' && sel) { e.preventDefault(); e.stopImmediatePropagation(); copySelected(); return; }
      if (mod && k === 'v' && clipboard) { e.preventDefault(); e.stopImmediatePropagation(); pasteClipboard(); return; }

      if ((e.key === 'Delete' || e.key === 'Backspace') && sel) {
        e.preventDefault(); e.stopImmediatePropagation();
        delSel(); return;
      }

      // TradingView Alt shortcuts (use e.code so macOS Option dead-keys still work)
      if (e.altKey && !mod) {
        const c = e.code || '';
        const cx = HV.x != null ? HV.x : (G ? G.pw / 2 : 0);
        const cy = HV.y != null ? HV.y : (G ? G.top + G.ph / 2 : 0);
        if (c === 'KeyH' || k === 'h') { e.preventDefault(); quickAdd('hline', cx, cy); toast('Horizontal line added'); }
        else if (c === 'KeyV' || k === 'v') { e.preventDefault(); quickAdd('vline', cx, cy); toast('Vertical line added'); }
        else if (c === 'KeyJ' || k === 'j') { e.preventDefault(); quickAdd('hray', cx, cy); toast('Horizontal ray added'); }
        else if (c === 'KeyT' || k === 't') { e.preventDefault(); setTool('trend'); toast('Trend line'); }
        else if (c === 'KeyF' || k === 'f') { e.preventDefault(); setTool('fib'); toast('Fib retracement'); }
        else if (c === 'KeyR' || k === 'r') { e.preventDefault(); Y.auto = true; setRange(isIntra() ? S.yrsI : S.yrs); draw(); toast('Chart view reset'); }
      }
      if ((e.key === 'Meta' || e.key === 'Control') && hoverD && tool === 'cursor') box.style.cursor = 'copy';
    }, true);

    document.addEventListener('keyup', (e) => {
      if ((e.key === 'Meta' || e.key === 'Control') && hoverD && tool === 'cursor') box.style.cursor = 'pointer';
    });
  }

  function mount() {
    if (!isBrowser || typeof $ !== 'function' || !$('tools') || typeof draw !== 'function' || typeof hit !== 'function') return false;
    injectCSS();
    injectTools();
    buildFloatBar();
    attachHandlers();
    return true;
  }

  window.__drawingAdapter = {
    cloneDrawing, effectiveExt, extendSegment, translatePoints, constrainAngle,
    createHistory, posMetrics, COLORS, DASHES, EXT_TYPES, DEFAULT_FIB,
    _dbg: {
      duplicateDrawing, doUndo, doRedo, copySelected, pasteClipboard,
      toggleStay, toggleLockAll, toggleHideAll, syncFloatBar,
      getState: () => ({ stayInDraw, lockAll, hideAll, hasClip: !!clipboard }),
    },
  };

  if (isBrowser) {
    const boot = () => { let n = 0; const t = setInterval(() => { if (mount() || ++n > 50) clearInterval(t); }, 150); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
  }
})();
