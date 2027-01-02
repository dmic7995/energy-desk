/* Tabula-grade Interactive Pattern Chart Engine for Mensura Stock Briefs */
(function () {
  'use strict';

  var THESIS_META = {
    bull_breakout: {
      label: 'Bullish Upside / Breakout',
      short: 'Bullish Upside',
      cssVar: '--bm-bull',
      order: 0
    },
    bear_breakdown: {
      label: 'Bearish Downside / Distribution',
      short: 'Bearish Downside',
      cssVar: '--bm-bear',
      order: 1
    },
    compression_coil: {
      label: 'Compression / Bidirectional Coil',
      short: 'Compression Coil',
      cssVar: '--bm-coil',
      order: 2
    },
    range_envelope: {
      label: 'Range / Mean-Reversion Band',
      short: 'Range / Envelope',
      cssVar: '--bm-range',
      order: 3
    }
  };
  var GROUP_ORDER = ['bull_breakout', 'bear_breakdown', 'compression_coil', 'range_envelope'];

  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  function cssVar(name, fallback) {
    var v = getComputedStyle(document.documentElement).getPropertyValue(name);
    return (v && v.trim()) || fallback;
  }

  function themeColors() {
    var dark = document.documentElement.getAttribute('data-theme') === 'nocturne';
    return {
      dark: dark,
      bg: cssVar('--bm-canvas-bg', dark ? '#0E1B33' : '#FDFAF2'),
      surface: cssVar('--surface', dark ? '#12213D' : '#FDFAF2'),
      paper: cssVar('--paper', dark ? '#0B1528' : '#F7F0DE'),
      ink: cssVar('--ink', dark ? '#EEF4FC' : '#22190F'),
      soft: cssVar('--soft', dark ? '#A8C0DC' : '#5A4E3E'),
      hair: cssVar('--hair', dark ? '#274470' : '#D9CBAE'),
      grid: cssVar('--bm-canvas-grid', dark ? 'rgba(127,155,191,0.18)' : 'rgba(140,127,104,0.24)'),
      axis: cssVar('--bm-canvas-axis', dark ? '#A8C0DC' : '#5A4E3E'),
      cross: cssVar('--bm-canvas-cross', dark ? 'rgba(238,244,252,0.45)' : 'rgba(34,25,15,0.45)'),
      red: cssVar('--red', dark ? '#DFB668' : '#A11A1E'),
      gold: cssVar('--gold', dark ? '#DFB668' : '#A97C36'),
      azure: cssVar('--azure', dark ? '#56A8DC' : '#1E4E8C'),
      up: cssVar('--up', dark ? '#5FD394' : '#1B6E41'),
      dn: cssVar('--down', dark ? '#F08277' : '#A11A1E'),
      bull_breakout: cssVar('--bm-bull', dark ? '#4ADE80' : '#1B7A4A'),
      bear_breakdown: cssVar('--bm-bear', dark ? '#F87171' : '#A11A1E'),
      compression_coil: cssVar('--bm-coil', dark ? '#FBBF24' : '#B86E14'),
      range_envelope: cssVar('--bm-range', dark ? '#A78BFA' : '#5B21B6')
    };
  }

  function hexAlpha(color, alpha) {
    if (!color) return 'rgba(128,128,128,' + alpha + ')';
    color = color.trim();
    if (color.indexOf('#') === 0) {
      var h = color.slice(1);
      if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
      var r = parseInt(h.slice(0, 2), 16);
      var g = parseInt(h.slice(2, 4), 16);
      var b = parseInt(h.slice(4, 6), 16);
      return 'rgba(' + r + ',' + g + ',' + b + ',' + alpha + ')';
    }
    return color;
  }

  function fmtVal(v, unit, isRatio) {
    if (v == null || !isFinite(v)) return '—';
    if (unit === '$') {
      var av = Math.abs(v);
      return '$' + v.toLocaleString('en-US', {
        minimumFractionDigits: av >= 100 ? 2 : (av >= 1 ? 2 : 3),
        maximumFractionDigits: av >= 100 ? 2 : (av >= 1 ? 2 : 4)
      });
    }
    var a = Math.abs(v);
    var dec = a >= 100 ? 1 : (a >= 10 ? 2 : (a >= 1 ? 3 : (a >= 0.05 ? 4 : 5)));
    return v.toFixed(dec) + (unit || '');
  }

  function fmtShort(v, unit) {
    if (v == null || !isFinite(v)) return '—';
    if (unit === '$') {
      return '$' + (Math.abs(v) >= 100 ? v.toFixed(1) : v.toFixed(2));
    }
    var a = Math.abs(v);
    var dec = a >= 100 ? 1 : (a >= 10 ? 2 : (a >= 1 ? 3 : (a >= 0.05 ? 4 : 5)));
    return v.toFixed(dec);
  }

  function fmtPct(p) {
    if (p == null || !isFinite(p)) return '—';
    return (p >= 0 ? '+' : '−') + Math.abs(p).toFixed(1) + '%';
  }

  function dayNum(dateStr) {
    if (!dateStr) return 0;
    var p = dateStr.slice(0, 10).split('-');
    return Math.floor(Date.UTC(+p[0], (+p[1] || 1) - 1, +p[2] || 1) / 86400000);
  }

  function fmtDateShort(dateStr) {
    if (!dateStr || dateStr.length < 10) return dateStr || '';
    var p = dateStr.split('-');
    return MON[(+p[1] || 1) - 1] + ' ' + (+p[2]) + ', ' + p[0].slice(2);
  }

  function aggregateBars(rawBars, tf) {
    if (!rawBars || !rawBars.length) return [];
    if (tf === 'd') {
      return rawBars.map(function (r) {
        return { d: r[0], e: r[0], dn: dayNum(r[0]), o: +r[1], h: +r[2], l: +r[3], c: +r[4] };
      });
    }
    var out = [];
    var cur = null;
    var lastKey = null;
    for (var i = 0; i < rawBars.length; i++) {
      var r = rawBars[i];
      var ds = r[0];
      var dn = dayNum(ds);
      var k;
      if (tf === 'w') {
        var dow = (new Date(dn * 86400000).getUTCDay() + 6) % 7;
        k = dn - dow;
      } else {
        k = ds.slice(0, 7);
      }
      var o = +r[1], h = +r[2], l = +r[3], c = +r[4];
      if (!cur || k !== lastKey) {
        cur = { d: ds, e: ds, dn: dn, o: o, h: h, l: l, c: c };
        out.push(cur);
        lastKey = k;
      } else {
        cur.e = ds;
        if (h > cur.h) cur.h = h;
        if (l < cur.l) cur.l = l;
        cur.c = c;
      }
    }
    return out;
  }

  function sma(arr, n) {
    var out = new Array(arr.length).fill(null);
    var acc = 0;
    for (var i = 0; i < arr.length; i++) {
      acc += arr[i];
      if (i >= n) acc -= arr[i - n];
      if (i >= n - 1) out[i] = acc / n;
    }
    return out;
  }

  function ema(arr, n) {
    var out = new Array(arr.length).fill(null);
    if (arr.length < n) return out;
    var k = 2 / (n + 1);
    var sum = 0;
    for (var i = 0; i < n; i++) sum += arr[i];
    out[n - 1] = sum / n;
    for (var j = n; j < arr.length; j++) {
      out[j] = arr[j] * k + out[j - 1] * (1 - k);
    }
    return out;
  }

  function calcRsi(closes, n) {
    n = n || 14;
    var out = new Array(closes.length).fill(null);
    if (closes.length <= n) return out;
    var ag = 0, al = 0;
    for (var i = 1; i <= n; i++) {
      var diff = closes[i] - closes[i - 1];
      if (diff > 0) ag += diff; else al -= diff;
    }
    ag /= n; al /= n;
    out[n] = al === 0 ? 100 : 100 - 100 / (1 + ag / al);
    for (var j = n + 1; j < closes.length; j++) {
      var d = closes[j] - closes[j - 1];
      var g = d > 0 ? d : 0;
      var l = d < 0 ? -d : 0;
      ag = (ag * (n - 1) + g) / n;
      al = (al * (n - 1) + l) / n;
      out[j] = al === 0 ? 100 : 100 - 100 / (1 + ag / al);
    }
    return out;
  }

  function calcIchimoku(bars) {
    var n = bars.length;
    var tenkan = new Array(n).fill(null);
    var kijun = new Array(n).fill(null);
    var spanA = new Array(n + 26).fill(null);
    var spanB = new Array(n + 26).fill(null);
    function mid(idx, period) {
      if (idx + 1 < period) return null;
      var hi = -Infinity, lo = Infinity;
      for (var k = idx - period + 1; k <= idx; k++) {
        if (bars[k].h > hi) hi = bars[k].h;
        if (bars[k].l < lo) lo = bars[k].l;
      }
      return 0.5 * (hi + lo);
    }
    for (var i = 0; i < n; i++) {
      tenkan[i] = mid(i, 9);
      kijun[i] = mid(i, 26);
      if (tenkan[i] != null && kijun[i] != null) spanA[i + 26] = 0.5 * (tenkan[i] + kijun[i]);
      var sb = mid(i, 52);
      if (sb != null) spanB[i + 26] = sb;
    }
    return { tenkan: tenkan, kijun: kijun, spanA: spanA, spanB: spanB };
  }

  function calcMacd(closes) {
    var e12 = ema(closes, 12);
    var e26 = ema(closes, 26);
    var line = closes.map(function (_, i) {
      return e12[i] != null && e26[i] != null ? e12[i] - e26[i] : null;
    });
    var valid = [], idxs = [];
    for (var i = 0; i < line.length; i++) {
      if (line[i] != null) { valid.push(line[i]); idxs.push(i); }
    }
    var sigV = ema(valid, 9);
    var sig = new Array(closes.length).fill(null);
    for (var j = 0; j < idxs.length; j++) sig[idxs[j]] = sigV[j];
    var hist = closes.map(function (_, i) {
      return line[i] != null && sig[i] != null ? line[i] - sig[i] : null;
    });
    return { line: line, sig: sig, hist: hist };
  }

  function niceTicks(lo, hi, isLog, count) {
    count = count || 6;
    if (!(hi > lo)) return [lo];
    if (isLog && lo > 0 && hi / lo > 2.2) {
      var out = [];
      var eMin = Math.floor(Math.log10(lo)) - 1;
      var eMax = Math.ceil(Math.log10(hi));
      for (var e = eMin; e <= eMax; e++) {
        var mults = [1, 1.5, 2, 3, 5, 7];
        for (var m = 0; m < mults.length; m++) {
          var v = mults[m] * Math.pow(10, e);
          if (v >= lo && v <= hi) out.push(v);
        }
      }
      if (out.length >= 3 && out.length <= 10) return out;
      if (out.length > 10) {
        var stride = Math.ceil(out.length / 7);
        return out.filter(function (_, idx) { return idx % stride === 0; });
      }
    }
    var raw = (hi - lo) / count;
    var mag = Math.pow(10, Math.floor(Math.log10(raw)));
    var steps = [1, 2, 2.5, 5, 10];
    var step = steps[steps.length - 1] * mag;
    for (var s = 0; s < steps.length; s++) {
      if (steps[s] * mag >= raw) { step = steps[s] * mag; break; }
    }
    var ticks = [];
    for (var val = Math.ceil(lo / step) * step; val <= hi + step * 1e-6; val += step) {
      ticks.push(+val.toPrecision(12));
    }
    return ticks;
  }

  var ALL_INSTANCES = {};
  var BACKDROP = null;
  var EXPANDED_INST = null;

  function ensureBackdrop() {
    if (BACKDROP) return BACKDROP;
    BACKDROP = document.createElement('div');
    BACKDROP.className = 'bm-ic-backdrop';
    BACKDROP.addEventListener('click', function () {
      if (EXPANDED_INST) EXPANDED_INST.setExpanded(false);
    });
    document.body.appendChild(BACKDROP);
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && EXPANDED_INST) {
        EXPANDED_INST.setExpanded(false);
      }
    });
    return BACKDROP;
  }

  function BriefChart(hostEl, cfg) {
    this.host = hostEl;
    this.cfg = cfg;
    this.rawBars = cfg.bars || [];
    this.patterns = cfg.patterns || [];
    this.levels = cfg.levels || [];
    this.unit = cfg.unit || '$';
    this.isRatio = !!cfg.is_ratio;

    this.state = {
      tf: cfg.default_tf || (this.isRatio ? 'w' : 'd'),
      scale: cfg.default_scale || (this.isRatio ? 'log' : 'lin'),
      style: 'candles',
      range: cfg.default_range || (this.isRatio ? '2Y' : '1Y'),
      ind: {
        ichi: !!(cfg.default_indicators && cfg.default_indicators.ichi),
        ma: !!(cfg.default_indicators && cfg.default_indicators.ma),
        rsi: !!(cfg.default_indicators && cfg.default_indicators.rsi),
        macd: !!(cfg.default_indicators && cfg.default_indicators.macd)
      },
      groups: {
        bull_breakout: true,
        bear_breakdown: true,
        compression_coil: true,
        range_envelope: true
      },
      showTargets: true,
      showVectors: true,
      showLevels: true,
      focusedPatId: null,
      hoverPatId: null,
      tool: 'cursor', // cursor | trend | proj | measure | hline
      expanded: false
    };

    this._defaultSub = { rsi: !!this.state.ind.rsi, macd: !!this.state.ind.macd };
    this._hiddenByDbl = { rsi: false, macd: false };
    this._collapsedInd = null;

    this.bars = [];
    this.indData = {};
    this.view = { i0: 0, n: 120 };
    this.yState = { auto: true, lo: 0, hi: 1 };
    this.G = null;
    this.hover = { x: null, y: null };
    this.drawings = [];
    this.pending = null;
    this.ptrs = new Map();
    this.drag = null;
    this.pinch = null;
    this.lastTap = 0;

    this.buildDOM();
    this.setTimeframe(this.state.tf, true);
    this.bindEvents();
    this.host.classList.add('bm-ic-active');
    this.renderChips();
    this.draw();
  }

  BriefChart.prototype.buildDOM = function () {
    var self = this;
    var cfg = this.cfg;
    var live = document.createElement('div');
    live.className = 'bm-ic-live';

    // 1. Top Tabula-style toolbar
    var bar = document.createElement('div');
    bar.className = 'bm-ic-bar';

    var titleEl = document.createElement('span');
    titleEl.className = 'bm-ic-title';
    titleEl.textContent = cfg.title || 'Interactive Chart';
    bar.appendChild(titleEl);

    function mkGroup(items) {
      var g = document.createElement('span');
      g.className = 'bm-ic-grp';
      items.forEach(function (it) {
        var b = document.createElement(it.href ? 'a' : 'button');
        b.className = 'bm-ic-btn' + (it.href ? ' bm-ic-link' : '');
        if (it.href) {
          b.href = it.href;
          b.target = '_blank';
          b.rel = 'noopener';
        } else {
          b.type = 'button';
        }
        b.textContent = it.label;
        if (it.title) b.title = it.title;
        if (it.id) b.dataset.ctrl = it.id;
        if (it.onClick) b.addEventListener('click', it.onClick);
        g.appendChild(b);
      });
      bar.appendChild(g);
      return g;
    }

    mkGroup([
      { label: 'D', id: 'tf-d', title: 'Daily bars', onClick: function () { self.setTimeframe('d', false); } },
      { label: 'W', id: 'tf-w', title: 'Weekly bars', onClick: function () { self.setTimeframe('w', false); } },
      { label: 'M', id: 'tf-m', title: 'Monthly bars', onClick: function () { self.setTimeframe('m', false); } }
    ]);

    mkGroup(['3M', '6M', '1Y', '2Y', '5Y', 'All'].map(function (r) {
      return {
        label: r,
        id: 'rng-' + r,
        title: 'Show ' + r + ' range',
        onClick: function () { self.setRange(r); self.draw(); }
      };
    }));

    mkGroup([
      { label: 'Log', id: 'sc-log', title: 'Logarithmic price scale', onClick: function () { self.state.scale = 'log'; self.yState.auto = true; self.syncButtons(); self.draw(); } },
      { label: 'Lin', id: 'sc-lin', title: 'Linear price scale', onClick: function () { self.state.scale = 'lin'; self.yState.auto = true; self.syncButtons(); self.draw(); } },
      { label: 'Candles', id: 'st-toggle', title: 'Toggle Candlesticks / Line', onClick: function () { self.state.style = self.state.style === 'candles' ? 'line' : 'candles'; self.syncButtons(); self.draw(); } }
    ]);

    mkGroup([
      { label: 'Ichi', id: 'ind-ichi', title: 'Toggle Ichimoku Cloud', onClick: function () { self.state.ind.ichi = !self.state.ind.ichi; self.syncButtons(); self.draw(); } },
      { label: 'MA', id: 'ind-ma', title: 'Toggle 50 & 200 SMA', onClick: function () { self.state.ind.ma = !self.state.ind.ma; self.syncButtons(); self.draw(); } },
      { label: 'RSI', id: 'ind-rsi', title: 'Toggle RSI(14) panel (or double-click RSI pane)', onClick: function () { self.toggleSubpane('rsi'); } },
      { label: 'MACD', id: 'ind-macd', title: 'Toggle MACD(12,26,9) panel (or double-click MACD pane)', onClick: function () { self.toggleSubpane('macd'); } }
    ]);

    mkGroup([
      { label: '✛', id: 'tool-cursor', title: 'Crosshair / Pan mode', onClick: function () { self.setTool('cursor'); } },
      { label: '╱', id: 'tool-trend', title: 'Draw Trendline (2 clicks)', onClick: function () { self.setTool('trend'); } },
      { label: '⚡Proj', id: 'tool-proj', title: 'Measured Move A→B from C: Geometric & Arithmetic targets (3 clicks)', onClick: function () { self.setTool('proj'); } },
      { label: '📏', id: 'tool-measure', title: 'Measure bars & % move (2 clicks)', onClick: function () { self.setTool('measure'); } },
      { label: '─', id: 'tool-hline', title: 'Horizontal price level (1 click)', onClick: function () { self.setTool('hline'); } },
      { label: 'Clr', id: 'tool-clear', title: 'Clear custom drawings', onClick: function () { self.drawings = []; self.pending = null; self.draw(); } }
    ]);

    var actionBtns = [
      { label: '+', title: 'Zoom in', onClick: function () { if (self.G) self.zoomAt(self.G.pw * 0.65, 0.78, Object.assign({}, self.view)); } },
      { label: '−', title: 'Zoom out', onClick: function () { if (self.G) self.zoomAt(self.G.pw * 0.65, 1.28, Object.assign({}, self.view)); } },
      { label: 'Fit', title: 'Fit active patterns & range', onClick: function () { self.state.focusedPatId = null; self.setRange(self.state.range); self.renderChips(); self.draw(); } },
      { label: '⛶ Expand', id: 'act-expand', title: 'Expand chart fullscreen (Esc to close)', onClick: function () { self.setExpanded(!self.state.expanded); } }
    ];
    if (cfg.tabula_href) {
      actionBtns.push({ label: 'Tabula ↗', href: cfg.tabula_href, title: 'Open full Tabula Mercatuum workspace' });
    }
    mkGroup(actionBtns);
    live.appendChild(bar);
    this.barEl = bar;

    // 2. Color-coded Thesis Group filter bar
    var tbar = document.createElement('div');
    tbar.className = 'bm-ic-thesis-bar';
    var tlbl = document.createElement('span');
    tlbl.className = 'bm-ic-thesis-lbl';
    tlbl.textContent = 'Projection Thesis Groups:';
    tbar.appendChild(tlbl);

    var counts = {};
    this.patterns.forEach(function (p) {
      counts[p.group] = (counts[p.group] || 0) + 1;
    });

    GROUP_ORDER.forEach(function (gk) {
      if (!counts[gk]) return;
      var meta = THESIS_META[gk];
      var pill = document.createElement('button');
      pill.type = 'button';
      pill.className = 'bm-ic-pill on g-' + gk;
      pill.dataset.group = gk;
      pill.title = 'Toggle ' + meta.label + ' patterns on chart';
      pill.innerHTML = '<span class="dot"></span><span>' + meta.short + ' (' + counts[gk] + ')</span>';
      pill.addEventListener('click', function () {
        self.state.groups[gk] = !self.state.groups[gk];
        if (!self.state.groups[gk] && self.state.focusedPatId) {
          var fp = self.getPatternById(self.state.focusedPatId);
          if (fp && fp.group === gk) self.state.focusedPatId = null;
        }
        self.syncButtons();
        self.renderChips();
        self.draw();
      });
      tbar.appendChild(pill);
    });

    function mkUtilPill(id, label, title, getVal, toggleFn) {
      var pill = document.createElement('button');
      pill.type = 'button';
      pill.className = 'bm-ic-pill g-util' + (getVal() ? ' on' : '');
      pill.dataset.util = id;
      pill.title = title;
      pill.textContent = label;
      pill.addEventListener('click', function () {
        toggleFn();
        self.syncButtons();
        self.draw();
      });
      tbar.appendChild(pill);
    }

    mkUtilPill('targets', 'Targets & Pills', 'Toggle dashed price targets and right-axis target pills', function () { return self.state.showTargets; }, function () { self.state.showTargets = !self.state.showTargets; });
    mkUtilPill('vectors', 'Measured Vectors', 'Toggle measured-move projection arrows (Arithmetic & Geometric)', function () { return self.state.showVectors; }, function () { self.state.showVectors = !self.state.showVectors; });
    if (this.levels.length) {
      mkUtilPill('levels', 'Key Levels', 'Toggle structural horizontal levels', function () { return self.state.showLevels; }, function () { self.state.showLevels = !self.state.showLevels; });
    }
    live.appendChild(tbar);
    this.tbarEl = tbar;

    // 3. Live HUD strip
    var hud = document.createElement('div');
    hud.className = 'bm-ic-hud';
    live.appendChild(hud);
    this.hudEl = hud;

    // 4. Canvas stage + restore tray for hidden RSI/MACD panes
    var stage = document.createElement('div');
    stage.className = 'bm-ic-stage' + (this.isRatio ? ' is-ratio' : '');
    var canvas = document.createElement('canvas');
    stage.appendChild(canvas);
    var restoreTray = document.createElement('div');
    restoreTray.className = 'bm-ic-restore';
    restoreTray.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
    restoreTray.addEventListener('dblclick', function (e) { e.stopPropagation(); });
    stage.appendChild(restoreTray);
    live.appendChild(stage);
    this.stageEl = stage;
    this.restoreEl = restoreTray;
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');

    // 5. Focused pattern detail bar
    var detail = document.createElement('div');
    detail.className = 'bm-ic-detail';
    live.appendChild(detail);
    this.detailEl = detail;

    // 6. Color-coded grouped Pattern Chips
    var chips = document.createElement('div');
    chips.className = 'bm-ic-chips';
    live.appendChild(chips);
    this.chipsEl = chips;

    this.host.appendChild(live);
    this.liveEl = live;
    this.syncButtons();
  };

  BriefChart.prototype.getPatternById = function (pid) {
    for (var i = 0; i < this.patterns.length; i++) {
      if (this.patterns[i].id === pid) return this.patterns[i];
    }
    return null;
  };

  BriefChart.prototype.syncButtons = function () {
    var st = this.state;
    this.barEl.querySelectorAll('[data-ctrl]').forEach(function (b) {
      var id = b.dataset.ctrl;
      if (id.indexOf('tf-') === 0) b.classList.toggle('on', id === 'tf-' + st.tf);
      else if (id.indexOf('rng-') === 0) b.classList.toggle('on', id === 'rng-' + st.range);
      else if (id === 'sc-log') b.classList.toggle('on', st.scale === 'log');
      else if (id === 'sc-lin') b.classList.toggle('on', st.scale === 'lin');
      else if (id === 'st-toggle') b.textContent = st.style === 'candles' ? 'Candles' : 'Line';
      else if (id === 'ind-ichi') b.classList.toggle('on', st.ind.ichi);
      else if (id === 'ind-ma') b.classList.toggle('on', st.ind.ma);
      else if (id === 'ind-rsi') b.classList.toggle('on', st.ind.rsi);
      else if (id === 'ind-macd') b.classList.toggle('on', st.ind.macd);
      else if (id.indexOf('tool-') === 0 && id !== 'tool-clear') b.classList.toggle('on', id === 'tool-' + st.tool);
      else if (id === 'act-expand') b.textContent = st.expanded ? '✕ Close' : '⛶ Expand';
    });
    this.tbarEl.querySelectorAll('[data-group]').forEach(function (p) {
      p.classList.toggle('on', !!st.groups[p.dataset.group]);
    });
    this.tbarEl.querySelectorAll('[data-util]').forEach(function (p) {
      var u = p.dataset.util;
      var on = u === 'targets' ? st.showTargets : (u === 'vectors' ? st.showVectors : st.showLevels);
      p.classList.toggle('on', !!on);
    });
    this.stageEl.classList.toggle('is-draw', st.tool !== 'cursor');
    this.syncStageHeight();
  };

  BriefChart.prototype.toggleSubpane = function (which, forceVal, fromDbl) {
    var next = forceVal === undefined ? !this.state.ind[which] : !!forceVal;
    this.state.ind[which] = next;
    if (next) {
      this._hiddenByDbl[which] = false;
      if (this._collapsedInd) {
        this._collapsedInd[which] = false;
        if (!this._collapsedInd.rsi && !this._collapsedInd.macd) this._collapsedInd = null;
      }
    } else if (fromDbl) {
      this._hiddenByDbl[which] = true;
    }
    this.syncButtons();
    this.draw();
  };

  BriefChart.prototype.syncStageHeight = function () {
    if (!this.stageEl) return;
    var subCnt = (this.state.ind.rsi ? 1 : 0) + (this.state.ind.macd ? 1 : 0);
    this.stageEl.classList.toggle('has-1-sub', subCnt === 1);
    this.stageEl.classList.toggle('has-2-sub', subCnt === 2);

    if (!this.restoreEl) return;
    var self = this;
    var canRestoreRsi = !this.state.ind.rsi && (this._hiddenByDbl.rsi || (this._collapsedInd && this._collapsedInd.rsi) || this._defaultSub.rsi);
    var canRestoreMacd = !this.state.ind.macd && (this._hiddenByDbl.macd || (this._collapsedInd && this._collapsedInd.macd) || this._defaultSub.macd);
    this.restoreEl.innerHTML = '';
    if (!canRestoreRsi && !canRestoreMacd) {
      this.restoreEl.classList.remove('show');
      return;
    }
    if (canRestoreRsi && canRestoreMacd) {
      var bothBtn = document.createElement('button');
      bothBtn.type = 'button';
      bothBtn.className = 'bm-ic-restore-btn primary';
      bothBtn.textContent = '+ Restore RSI & MACD';
      bothBtn.title = 'Click here or double-click the chart to bring back RSI and MACD';
      bothBtn.addEventListener('click', function () {
        self.state.ind.rsi = true;
        self.state.ind.macd = true;
        self._hiddenByDbl.rsi = false;
        self._hiddenByDbl.macd = false;
        self._collapsedInd = null;
        self.syncButtons();
        self.draw();
      });
      this.restoreEl.appendChild(bothBtn);
    }
    if (canRestoreRsi) {
      var rBtn = document.createElement('button');
      rBtn.type = 'button';
      rBtn.className = 'bm-ic-restore-btn';
      rBtn.textContent = '+ Show RSI';
      rBtn.title = 'Restore RSI(14) pane';
      rBtn.addEventListener('click', function () { self.toggleSubpane('rsi', true, false); });
      this.restoreEl.appendChild(rBtn);
    }
    if (canRestoreMacd) {
      var mBtn = document.createElement('button');
      mBtn.type = 'button';
      mBtn.className = 'bm-ic-restore-btn';
      mBtn.textContent = '+ Show MACD';
      mBtn.title = 'Restore MACD(12,26,9) pane';
      mBtn.addEventListener('click', function () { self.toggleSubpane('macd', true, false); });
      this.restoreEl.appendChild(mBtn);
    }
    this.restoreEl.classList.add('show');
  };

  BriefChart.prototype.setTool = function (tool) {
    this.state.tool = tool;
    this.pending = null;
    this.syncButtons();
    this.draw();
  };

  BriefChart.prototype.setExpanded = function (on) {
    if (on && EXPANDED_INST && EXPANDED_INST !== this) {
      EXPANDED_INST.setExpanded(false);
    }
    this.state.expanded = !!on;
    this.host.classList.toggle('bm-ic-expanded', this.state.expanded);
    var bd = ensureBackdrop();
    bd.classList.toggle('show', this.state.expanded);
    EXPANDED_INST = this.state.expanded ? this : null;
    this.syncButtons();
    this.draw();
  };

  BriefChart.prototype.setTimeframe = function (tf, initial) {
    this.state.tf = tf;
    this.bars = aggregateBars(this.rawBars, tf);
    var closes = this.bars.map(function (b) { return b.c; });
    var rsi = calcRsi(closes, 14);
    var rsiValid = [], rsiIdxs = [];
    for (var i = 0; i < rsi.length; i++) {
      if (rsi[i] != null) { rsiValid.push(rsi[i]); rsiIdxs.push(i); }
    }
    var rsiMaV = sma(rsiValid, 14);
    var rsiMa = new Array(closes.length).fill(null);
    for (var j = 0; j < rsiIdxs.length; j++) rsiMa[rsiIdxs[j]] = rsiMaV[j];

    this.indData = {
      sma50: sma(closes, 50),
      sma200: sma(closes, 200),
      ichi: calcIchimoku(this.bars),
      rsi: rsi,
      rsiMa: rsiMa,
      macd: calcMacd(closes)
    };
    this.setRange(this.state.range);
    this.syncButtons();
    if (!initial) this.draw();
  };

  BriefChart.prototype.setRange = function (rng) {
    this.state.range = rng;
    var N = this.bars.length;
    if (!N) return;
    var yrsMap = { '3M': 0.25, '6M': 0.5, '1Y': 1, '2Y': 2, '5Y': 5, 'All': 0 };
    var yrs = yrsMap[rng] || 0;
    var n = N;
    if (yrs > 0) {
      var cutoff = this.bars[N - 1].dn - yrs * 365.25;
      var i = N - 1;
      while (i > 0 && this.bars[i - 1].dn >= cutoff) i--;
      n = N - i;
    }
    n = Math.max(Math.min(N, 22), n);
    var pad = Math.max(this.state.ind.ichi ? 22 : 8, Math.round(n * 0.14));
    this.view = { i0: N - n, n: n + pad };
    this.yState.auto = true;
    this.syncButtons();
  };

  BriefChart.prototype.dateToIdx = function (dateStr) {
    if (!dateStr || !this.bars.length) return null;
    var dn = dayNum(dateStr);
    var B = this.bars;
    if (dn <= B[0].dn) return 0;
    if (dn >= B[B.length - 1].dn) return B.length - 1;
    var lo = 0, hi = B.length - 1;
    while (lo < hi) {
      var mid = (lo + hi) >> 1;
      if (B[mid].dn < dn) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  };

  BriefChart.prototype.focusPattern = function (pid, scrollIntoView) {
    if (this.state.focusedPatId === pid && !scrollIntoView) {
      this.state.focusedPatId = null;
      this.yState.auto = true;
      this.renderChips();
      this.draw();
      return;
    }
    var pat = this.getPatternById(pid);
    if (!pat) return;
    this.state.groups[pat.group] = true;
    this.state.focusedPatId = pid;
    this.state.showTargets = true;
    this.state.showVectors = true;

    // Auto-frame X range to show entire pattern + forward projection margin
    var dates = [];
    var g = pat.geometry || {};
    if (g.pivots) g.pivots.forEach(function (pt) { dates.push(pt[0]); });
    if (g.inter_pivots) g.inter_pivots.forEach(function (pt) { dates.push(pt[0]); });
    if (g.upper) g.upper.forEach(function (pt) { dates.push(pt[0]); });
    if (g.lower) g.lower.forEach(function (pt) { dates.push(pt[0]); });
    if (g.neck_start) dates.push(g.neck_start);

    var idxs = dates.map(this.dateToIdx.bind(this)).filter(function (v) { return v != null; });
    if (idxs.length && this.bars.length) {
      var minI = Math.min.apply(null, idxs);
      var maxI = Math.max.apply(null, idxs.concat([this.bars.length - 1]));
      var span = Math.max(24, maxI - minI);
      var leftPad = Math.max(6, Math.round(span * 0.14));
      var rightPad = Math.max(12, Math.round(span * 0.24));
      this.view.i0 = Math.max(-5, minI - leftPad);
      this.view.n = Math.max(30, span + leftPad + rightPad);
    }
    this.yState.auto = true;
    this.syncButtons();
    this.renderChips();
    this.draw();

    if (scrollIntoView) {
      this.host.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  BriefChart.prototype.renderChips = function () {
    var self = this;
    var chips = this.chipsEl;
    chips.innerHTML = '';
    if (!this.patterns.length) {
      chips.style.display = 'none';
      this.detailEl.classList.remove('show');
      return;
    }
    chips.style.display = 'flex';
    var spot = this.bars.length ? this.bars[this.bars.length - 1].c : null;

    GROUP_ORDER.forEach(function (gk) {
      var list = self.patterns.filter(function (p) { return p.group === gk; });
      if (!list.length) return;
      var row = document.createElement('div');
      row.className = 'bm-ic-chip-group';

      var tag = document.createElement('span');
      tag.className = 'bm-ic-cg-tag g-' + gk;
      tag.textContent = THESIS_META[gk].short;
      row.appendChild(tag);

      list.forEach(function (p) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'bm-ic-chip g-' + gk + (self.state.focusedPatId === p.id ? ' active' : '');
        var tgtStr = '';
        if (p.target_arith != null && p.target_down_arith != null && gk === 'compression_coil') {
          tgtStr = '↑' + fmtShort(p.target_arith, self.unit) + ' / ↓' + fmtShort(p.target_down_arith, self.unit);
        } else if (p.target_arith != null) {
          var pctS = (spot && spot > 0) ? ' (' + fmtPct((p.target_arith / spot - 1) * 100) + ')' : '';
          tgtStr = 'Tgt ' + fmtVal(p.target_arith, self.unit, self.isRatio) + pctS;
        }
        btn.innerHTML = '<span class="nm">' + p.name + '</span>' + (tgtStr ? '<span class="tgt">' + tgtStr + '</span>' : '');
        btn.title = 'Click to focus & zoom onto ' + p.name + ' with Arithmetic & Geometric projections';
        btn.addEventListener('click', function () { self.focusPattern(p.id, false); });
        btn.addEventListener('mouseenter', function () { self.state.hoverPatId = p.id; self.draw(); });
        btn.addEventListener('mouseleave', function () { self.state.hoverPatId = null; self.draw(); });
        row.appendChild(btn);
      });
      chips.appendChild(row);
    });

    // Update selected pattern detail strip
    var fp = this.state.focusedPatId ? this.getPatternById(this.state.focusedPatId) : null;
    if (fp) {
      var spotVal = this.bars.length ? this.bars[this.bars.length - 1].c : null;
      var arithPct = (fp.target_arith != null && spotVal) ? ' (' + fmtPct((fp.target_arith / spotVal - 1) * 100) + ')' : '';
      var geomPct = (fp.target_geom != null && spotVal) ? ' (' + fmtPct((fp.target_geom / spotVal - 1) * 100) + ')' : '';
      var parts = [
        '<strong>' + fp.name + '</strong>',
        '<span><b>Thesis:</b> ' + (THESIS_META[fp.group] ? THESIS_META[fp.group].label : fp.bias) + '</span>'
      ];
      if (fp.trigger_label) parts.push('<span><b>Trigger:</b> ' + fp.trigger_label + '</span>');
      if (fp.target_arith != null) parts.push('<span><b>Arith. Target:</b> ' + fmtVal(fp.target_arith, this.unit, this.isRatio) + arithPct + '</span>');
      if (fp.target_geom != null && Math.abs((fp.target_geom || 0) - (fp.target_arith || 0)) > 1e-6) {
        parts.push('<span><b>Geom. Target:</b> ' + fmtVal(fp.target_geom, this.unit, this.isRatio) + geomPct + '</span>');
      }
      if (fp.target_down_arith != null && fp.group === 'compression_coil') {
        var dnPct = spotVal ? ' (' + fmtPct((fp.target_down_arith / spotVal - 1) * 100) + ')' : '';
        parts.push('<span><b>Breakdown Target:</b> ' + fmtVal(fp.target_down_arith, this.unit, this.isRatio) + dnPct + '</span>');
      }
      if (fp.invalidation_label) parts.push('<span><b>Invalidation:</b> ' + fp.invalidation_label + '</span>');
      var extra = (fp.implied_note ? '<div><b>Implied Nominal Scenarios:</b> ' + fp.implied_note + '</div>' : '') +
        (fp.relevance ? '<div class="muted">' + fp.relevance + '</div>' : '');
      this.detailEl.innerHTML = '<div class="bm-ic-detail-row">' + parts.join('') + '</div>' + extra;
      this.detailEl.classList.add('show');
    } else {
      this.detailEl.classList.remove('show');
      this.detailEl.innerHTML = '';
    }
  };

  BriefChart.prototype.clampView = function () {
    var N = this.bars.length;
    if (!N) return;
    this.view.n = Math.max(15, Math.min(N * 1.6 + 30, this.view.n));
    this.view.i0 = Math.max(-this.view.n * 0.4, Math.min(N + 28 - this.view.n * 0.12, this.view.i0));
  };

  BriefChart.prototype.zoomAt = function (px, factor, baseView) {
    if (!this.G) return;
    var N = this.bars.length;
    var n = Math.max(15, Math.min(N * 1.6 + 30, baseView.n * factor));
    var c = baseView.i0 + px / this.G.step;
    this.view.n = n;
    this.view.i0 = c - (c - baseView.i0) * (n / baseView.n);
    this.clampView();
    this.draw();
  };

  BriefChart.prototype.activePatterns = function () {
    var self = this;
    return this.patterns.filter(function (p) {
      if (self.state.focusedPatId) return p.id === self.state.focusedPatId;
      return !!self.state.groups[p.group];
    });
  };

  BriefChart.prototype.draw = function () {
    var B = this.bars;
    var W = this.stageEl.clientWidth;
    var H = this.stageEl.clientHeight;
    if (!W || !H || !B.length) return;

    var dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
    if (this.canvas.width !== Math.round(W * dpr) || this.canvas.height !== Math.round(H * dpr)) {
      this.canvas.width = Math.round(W * dpr);
      this.canvas.height = Math.round(H * dpr);
    }

    var ctx = this.ctx;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var C = themeColors();
    ctx.fillStyle = C.bg;
    ctx.fillRect(0, 0, W, H);

    var rightAxisW = 86;
    var botAxisH = 22;
    var topPad = 10;
    var pw = Math.max(120, W - rightAxisW);

    var showRsi = this.state.ind.rsi;
    var showMacd = this.state.ind.macd;
    var subCount = (showRsi ? 1 : 0) + (showMacd ? 1 : 0);
    var subH = subCount === 2 ? Math.max(76, Math.min(104, Math.floor((H - botAxisH - topPad) * 0.145))) :
      (subCount === 1 ? Math.max(88, Math.min(118, Math.floor((H - botAxisH - topPad) * 0.18))) : 0);
    var gap = subCount ? 7 : 0;
    var ph = Math.max(220, H - botAxisH - topPad - subCount * (subH + gap));

    var step = pw / this.view.n;
    var iStart = Math.max(0, Math.floor(this.view.i0) - 1);
    var iEnd = Math.min(B.length - 1, Math.ceil(this.view.i0 + this.view.n) + 1);
    var isLog = this.state.scale === 'log';

    // Determine Y bounds — keep candlesticks tall and un-squished on initial view!
    var lo = Infinity, hi = -Infinity;
    for (var i = iStart; i <= iEnd; i++) {
      if (B[i].l < lo) lo = B[i].l;
      if (B[i].h > hi) hi = B[i].h;
    }
    var pRefLo = lo, pRefHi = hi;
    var pRefSpan = Math.max(1e-6, pRefHi - pRefLo);

    if (this.state.ind.ma) {
      for (var m = iStart; m <= iEnd; m++) {
        var s50 = this.indData.sma50[m], s200 = this.indData.sma200[m];
        if (s50 != null && s50 >= pRefLo - pRefSpan * 0.25 && s50 <= pRefHi + pRefSpan * 0.25) {
          if (s50 < lo) lo = s50; if (s50 > hi) hi = s50;
        }
        if (s200 != null && s200 >= pRefLo - pRefSpan * 0.25 && s200 <= pRefHi + pRefSpan * 0.25) {
          if (s200 < lo) lo = s200; if (s200 > hi) hi = s200;
        }
      }
    }
    // Include active pattern targets & necklines:
    // - When a pattern is focused: expand Y to frame its full targets cleanly.
    // - In overview mode: only pull Y for targets within 22% of visible bars so candles never get squished;
    //   distant targets still show as pinned ↑/↓ badges along the top/bottom edge (like Tabula).
    var activePats = this.activePatterns();
    var focused = !!this.state.focusedPatId;
    activePats.forEach(function (p) {
      var cand = [p.trigger_price, p.invalidation_price];
      if (this.state.showTargets) {
        cand.push(p.target_arith, p.target_geom, p.target_down_arith);
      }
      cand.forEach(function (v) {
        if (v == null || !isFinite(v) || v <= 0) return;
        if (focused || (v >= pRefLo - pRefSpan * 0.22 && v <= pRefHi + pRefSpan * 0.22)) {
          if (v < lo) lo = v;
          if (v > hi) hi = v;
        }
      });
    }, this);

    if (!(hi > lo)) { lo *= 0.95; hi *= 1.05; }
    if (isLog) {
      lo = Math.max(lo, 1e-6);
      var lMin = Math.log(lo), lMax = Math.log(hi), lPad = (lMax - lMin) * 0.14;
      if (this.yState.auto) {
        this.yState.lo = Math.exp(lMin - lPad);
        this.yState.hi = Math.exp(lMax + lPad);
      }
    } else {
      var padY = (hi - lo) * 0.14;
      if (this.yState.auto) {
        this.yState.lo = lo - padY;
        this.yState.hi = hi + padY;
      }
    }
    var yLo = this.yState.lo, yHi = this.yState.hi;

    var rsiTop = null, rsiBot = null, macdTop = null, macdBot = null;
    var paneY = topPad + ph + gap;
    if (showRsi) { rsiTop = paneY; rsiBot = paneY + subH; paneY += subH + gap; }
    if (showMacd) { macdTop = paneY; macdBot = paneY + subH; }

    var G = {
      W: W, H: H, pw: pw, ph: ph, top: topPad, bot: topPad + ph,
      rsiTop: rsiTop, rsiBot: rsiBot, macdTop: macdTop, macdBot: macdBot,
      rightAxisW: rightAxisW, step: step, iStart: iStart, iEnd: iEnd,
      yLo: yLo, yHi: yHi, isLog: isLog, subH: subH, gap: gap
    };
    this.G = G;

    var iToX = function (idx) { return (idx - this.view.i0 + 0.5) * step; }.bind(this);
    var pToY = function (p) {
      if (isLog) {
        var pv = Math.max(p, 1e-7);
        return topPad + (1 - (Math.log(pv) - Math.log(Math.max(yLo, 1e-7))) / (Math.log(Math.max(yHi, 1e-6)) - Math.log(Math.max(yLo, 1e-7)))) * ph;
      }
      return topPad + (1 - (p - yLo) / (yHi - yLo)) * ph;
    };
    var xToI = function (x) { return this.view.i0 + x / step - 0.5; }.bind(this);
    var yToP = function (y) {
      var f = 1 - (y - topPad) / ph;
      if (isLog) {
        var a = Math.log(Math.max(yLo, 1e-7)), b = Math.log(Math.max(yHi, 1e-6));
        return Math.exp(a + f * (b - a));
      }
      return yLo + f * (yHi - yLo);
    };
    this._conv = { iToX: iToX, pToY: pToY, xToI: xToI, yToP: yToP };

    // Grid & Y-axis ticks
    ctx.font = '10.5px ui-monospace, SFMono-Regular, Menlo, monospace';
    var yTicks = niceTicks(yLo, yHi, isLog, 6);
    ctx.strokeStyle = C.grid;
    ctx.lineWidth = 1;
    ctx.fillStyle = C.axis;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    yTicks.forEach(function (v) {
      var yy = Math.round(pToY(v)) + 0.5;
      if (yy < topPad + 4 || yy > topPad + ph - 4) return;
      ctx.beginPath(); ctx.moveTo(0, yy); ctx.lineTo(pw, yy); ctx.stroke();
      ctx.fillText(fmtShort(v, this.unit), pw + 6, yy);
    }, this);

    // X-axis vertical grid & date labels
    var approxCols = Math.max(3, Math.floor(pw / 105));
    var xStep = Math.max(1, Math.round(this.view.n / approxCols));
    var firstTick = Math.max(0, Math.floor(iStart / xStep) * xStep);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    for (var xi = firstTick; xi <= iEnd; xi += xStep) {
      var xx = Math.round(iToX(xi)) + 0.5;
      if (xx < 18 || xx > pw - 18) continue;
      ctx.strokeStyle = C.grid;
      ctx.beginPath(); ctx.moveTo(xx, topPad); ctx.lineTo(xx, H - botAxisH); ctx.stroke();
      ctx.fillStyle = C.axis;
      var ds = B[xi].d;
      var lbl = this.state.tf === 'm' ? (MON[(+ds.slice(5, 7) || 1) - 1] + ' ' + ds.slice(2, 4)) : fmtDateShort(ds);
      ctx.fillText(lbl, xx, H - botAxisH + 5);
    }

    // Main plot clip
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, topPad, pw, ph);
    ctx.clip();

    // Ichimoku Cloud
    if (this.state.ind.ichi && this.indData.ichi) {
      var ic = this.indData.ichi;
      var maxIchi = Math.min(ic.spanA.length - 1, Math.ceil(this.view.i0 + this.view.n) + 1);
      for (var k = Math.max(1, iStart); k <= maxIchi; k++) {
        if (ic.spanA[k - 1] == null || ic.spanB[k - 1] == null || ic.spanA[k] == null || ic.spanB[k] == null) continue;
        var x1 = iToX(k - 1), x2 = iToX(k);
        var ya1 = pToY(ic.spanA[k - 1]), yb1 = pToY(ic.spanB[k - 1]);
        var ya2 = pToY(ic.spanA[k]), yb2 = pToY(ic.spanB[k]);
        ctx.fillStyle = ic.spanA[k] >= ic.spanB[k] ? hexAlpha(C.up, 0.12) : hexAlpha(C.dn, 0.12);
        ctx.beginPath();
        ctx.moveTo(x1, ya1); ctx.lineTo(x2, ya2); ctx.lineTo(x2, yb2); ctx.lineTo(x1, yb1);
        ctx.closePath(); ctx.fill();
      }
      this.drawLineSeries(ctx, ic.tenkan, iStart, iEnd, iToX, pToY, C.azure, 1.1, []);
      this.drawLineSeries(ctx, ic.kijun, iStart, iEnd, iToX, pToY, C.red, 1.25, []);
    }

    // 50 / 200 SMA
    if (this.state.ind.ma) {
      this.drawLineSeries(ctx, this.indData.sma50, iStart, iEnd, iToX, pToY, C.gold, 1.35, []);
      this.drawLineSeries(ctx, this.indData.sma200, iStart, iEnd, iToX, pToY, C.azure, 1.45, [4, 3]);
    }

    // Structural Key Levels
    var pills = [];
    if (this.state.showLevels && this.levels.length) {
      this.levels.forEach(function (lv) {
        var yl = pToY(lv.price);
        if (yl < topPad || yl > topPad + ph) return;
        ctx.save();
        ctx.strokeStyle = hexAlpha(C.soft, 0.55);
        ctx.lineWidth = 1;
        ctx.setLineDash([2, 4]);
        ctx.beginPath(); ctx.moveTo(0, yl); ctx.lineTo(pw, yl); ctx.stroke();
        ctx.fillStyle = C.soft;
        ctx.font = '9.5px -apple-system, BlinkMacSystemFont, sans-serif';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'bottom';
        ctx.fillText(lv.label + ' ' + fmtShort(lv.price, this.unit), 6, yl - 2);
        ctx.restore();
      }, this);
    }

    // Candlesticks or Line
    if (this.state.style === 'line') {
      ctx.strokeStyle = C.ink;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      for (var li = iStart; li <= iEnd; li++) {
        var lx = iToX(li), ly = pToY(B[li].c);
        if (li === iStart) ctx.moveTo(lx, ly); else ctx.lineTo(lx, ly);
      }
      ctx.stroke();
    } else {
      var cw = Math.max(1.6, Math.min(14, step * 0.68));
      for (var ci = iStart; ci <= iEnd; ci++) {
        var b = B[ci];
        var cx = iToX(ci);
        var yo = pToY(b.o), yh = pToY(b.h), yl = pToY(b.l), yc = pToY(b.c);
        var isUp = b.c >= b.o;
        var col = isUp ? C.up : C.dn;
        ctx.strokeStyle = col;
        ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(cx, yh); ctx.lineTo(cx, yl); ctx.stroke();
        var topY = Math.min(yo, yc);
        var bh = Math.max(1.2, Math.abs(yc - yo));
        if (cw >= 2.2) {
          ctx.fillStyle = isUp ? C.bg : col;
          ctx.fillRect(cx - cw * 0.5, topY, cw, bh);
          ctx.strokeRect(cx - cw * 0.5, topY, cw, bh);
        } else {
          ctx.strokeStyle = col;
          ctx.beginPath(); ctx.moveTo(cx, topY); ctx.lineTo(cx, topY + bh); ctx.stroke();
        }
      }
    }

    // Automatic Color-Coded Thesis Pattern Overlays + Measured Projections!
    var self = this;
    var offEdge = { top: 0, bot: 0 };
    activePats.forEach(function (pat) {
      var isHover = self.state.hoverPatId === pat.id;
      var isDim = !!self.state.hoverPatId && !isHover;
      self.drawPatternOverlay(ctx, pat, C, iToX, pToY, pw, topPad, ph, pills, isHover || focused, isDim, offEdge);
    });

    // User Custom Tabula Drawings
    this.drawUserDrawings(ctx, C, iToX, pToY, pw, topPad, ph);

    ctx.restore(); // end main clip

    // Live Spot Price line + pill
    var lastBar = B[B.length - 1];
    if (lastBar) {
      var spotY = pToY(lastBar.c);
      if (spotY >= topPad && spotY <= topPad + ph) {
        ctx.save();
        ctx.strokeStyle = hexAlpha(C.ink, 0.45);
        ctx.lineWidth = 1;
        ctx.setLineDash([2, 3]);
        ctx.beginPath(); ctx.moveTo(0, spotY); ctx.lineTo(pw, spotY); ctx.stroke();
        ctx.restore();
        pills.unshift({ y: spotY, text: fmtShort(lastBar.c, this.unit), color: C.ink, textColor: C.bg, priority: 0 });
      }
    }

    // Subpanes (RSI & MACD)
    var curTop = topPad + ph + gap;
    if (showRsi) {
      this.drawRsiPane(ctx, C, 0, curTop, pw, subH, iStart, iEnd, iToX);
      curTop += subH + gap;
    }
    if (showMacd) {
      this.drawMacdPane(ctx, C, 0, curTop, pw, subH, iStart, iEnd, iToX, step);
    }

    // Axis border lines
    ctx.strokeStyle = C.hair;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(pw + 0.5, topPad); ctx.lineTo(pw + 0.5, H - botAxisH);
    ctx.moveTo(0, H - botAxisH + 0.5); ctx.lineTo(W, H - botAxisH + 0.5);
    ctx.stroke();

    // Right-axis collision-free target & spot pills
    this.drawRightPills(ctx, pills, pw, topPad, topPad + ph, rightAxisW);

    // Crosshair & Hover HUD
    var hIdx = B.length - 1;
    if (this.hover.x != null && this.hover.x >= 0 && this.hover.x <= pw && this.hover.y >= topPad && this.hover.y <= H - botAxisH) {
      var hx = this.hover.x, hy = this.hover.y;
      var rawI = Math.round(xToI(hx));
      hIdx = Math.max(0, Math.min(B.length - 1, rawI));
      var snapX = iToX(hIdx);

      ctx.save();
      ctx.strokeStyle = C.cross;
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(snapX, topPad); ctx.lineTo(snapX, H - botAxisH);
      if (hy <= topPad + ph) { ctx.moveTo(0, hy); ctx.lineTo(pw, hy); }
      ctx.stroke();
      ctx.restore();

      // Cursor price pill on right axis
      if (hy <= topPad + ph) {
        var curP = yToP(hy);
        var cpLbl = fmtShort(curP, this.unit);
        ctx.fillStyle = C.red;
        ctx.fillRect(pw + 1, hy - 9, rightAxisW - 2, 18);
        ctx.fillStyle = C.dark ? '#0B1528' : '#FDFAF2';
        ctx.font = 'bold 10px ui-monospace, SFMono-Regular, Menlo, monospace';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(cpLbl, pw + rightAxisW * 0.5, hy);
      }

      // Cursor date pill on bottom axis
      var dLbl = fmtDateShort(B[hIdx].d);
      var dw = ctx.measureText(dLbl).width + 14;
      var dx = Math.max(2, Math.min(pw - dw - 2, snapX - dw * 0.5));
      ctx.fillStyle = C.ink;
      ctx.fillRect(dx, H - botAxisH + 2, dw, 17);
      ctx.fillStyle = C.bg;
      ctx.font = 'bold 10px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(dLbl, dx + dw * 0.5, H - botAxisH + 10.5);
    }

    this.updateHud(hIdx);
  };

  BriefChart.prototype.drawLineSeries = function (ctx, arr, a, z, iToX, pToY, color, width, dash) {
    if (!arr) return;
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    if (dash && dash.length) ctx.setLineDash(dash);
    ctx.beginPath();
    var started = false;
    for (var i = a; i <= z; i++) {
      var v = arr[i];
      if (v == null || !isFinite(v)) { started = false; continue; }
      var x = iToX(i), y = pToY(v);
      if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.restore();
  };

  BriefChart.prototype.drawPatternOverlay = function (ctx, pat, C, iToX, pToY, pw, topPad, ph, pills, highlight, dim, offEdge) {
    var col = C[pat.group] || C.gold;
    var alpha = dim ? 0.22 : (highlight ? 1.0 : 0.88);
    var lw = highlight ? 2.2 : 1.55;
    var g = pat.geometry || {};
    var self = this;
    var B = this.bars;
    var lastIdx = B.length - 1;
    var lastX = iToX(lastIdx);
    var spot = lastIdx >= 0 ? B[lastIdx].c : null;
    offEdge = offEdge || { top: 0, bot: 0 };

    ctx.save();
    ctx.globalAlpha = alpha;

    function drawTargetRail(price, labelPrefix, railCol, fromX, dash) {
      if (price == null || !isFinite(price) || price <= 0) return;
      var yt = pToY(price);
      var pctS = (spot && spot > 0) ? ' ' + fmtPct((price / spot - 1) * 100) : '';
      ctx.save();
      ctx.font = 'bold 9.5px -apple-system, BlinkMacSystemFont, sans-serif';
      if (yt >= topPad + 10 && yt <= topPad + ph - 8) {
        ctx.strokeStyle = railCol;
        ctx.lineWidth = highlight ? 1.5 : 1.15;
        ctx.setLineDash(dash || [4, 3]);
        ctx.beginPath(); ctx.moveTo(Math.max(0, fromX), yt); ctx.lineTo(pw, yt); ctx.stroke();
        ctx.setLineDash([]);
        var tagTxt = labelPrefix + ' ' + fmtShort(price, self.unit) + pctS;
        var tw = ctx.measureText(tagTxt).width + 10;
        var tx = Math.max(4, Math.min(pw - tw - 4, Math.max(fromX + 8, lastX + 6)));
        ctx.fillStyle = hexAlpha(railCol, 0.92);
        ctx.fillRect(tx, yt - 15, tw, 13.5);
        ctx.fillStyle = C.dark ? '#0B1528' : '#FFFFFF';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(tagTxt, tx + 5, yt - 8.2);
      } else if (yt < topPad + 10 && offEdge.top < 3) {
        var upTxt = '↑ ' + labelPrefix + ' ' + fmtShort(price, self.unit) + pctS;
        var uw = ctx.measureText(upTxt).width + 10;
        var uy = topPad + 4 + offEdge.top * 16;
        offEdge.top += 1;
        ctx.fillStyle = hexAlpha(railCol, 0.90);
        ctx.fillRect(pw - uw - 6, uy, uw, 13.5);
        ctx.fillStyle = C.dark ? '#0B1528' : '#FFFFFF';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(upTxt, pw - uw - 1, uy + 6.8);
      } else if (yt > topPad + ph - 8 && offEdge.bot < 3) {
        var dnTxt = '↓ ' + labelPrefix + ' ' + fmtShort(price, self.unit) + pctS;
        var dw = ctx.measureText(dnTxt).width + 10;
        var dy = topPad + ph - 18 - offEdge.bot * 16;
        offEdge.bot += 1;
        ctx.fillStyle = hexAlpha(railCol, 0.90);
        ctx.fillRect(pw - dw - 6, dy, dw, 13.5);
        ctx.fillStyle = C.dark ? '#0B1528' : '#FFFFFF';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(dnTxt, pw - dw - 1, dy + 6.8);
      }
      ctx.restore();
      if (yt >= topPad && yt <= topPad + ph) {
        pills.push({ y: yt, text: labelPrefix + ' ' + fmtShort(price, self.unit), color: railCol, textColor: C.dark ? '#0B1528' : '#FFFFFF', priority: highlight ? 1 : 2 });
      }
    }

    function drawMeasureArrow(xPos, yFrom, yTo, arrowCol, lbl) {
      if (!self.state.showVectors) return;
      ctx.save();
      ctx.strokeStyle = arrowCol;
      ctx.fillStyle = arrowCol;
      ctx.lineWidth = highlight ? 1.8 : 1.3;
      ctx.setLineDash([3, 2]);
      ctx.beginPath(); ctx.moveTo(xPos, yFrom); ctx.lineTo(xPos, yTo); ctx.stroke();
      ctx.setLineDash([]);
      var dir = yTo < yFrom ? -1 : 1;
      ctx.beginPath();
      ctx.moveTo(xPos, yTo);
      ctx.lineTo(xPos - 4.5, yTo - dir * 7);
      ctx.lineTo(xPos + 4.5, yTo - dir * 7);
      ctx.closePath();
      ctx.fill();
      if (lbl) {
        ctx.font = 'bold 9px ui-monospace, SFMono-Regular, Menlo, monospace';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(lbl, xPos + 6, 0.5 * (yFrom + yTo));
      }
      ctx.restore();
    }

    function drawPillBadge(x, y, text, bgCol) {
      ctx.save();
      ctx.font = 'bold 9.5px -apple-system, BlinkMacSystemFont, sans-serif';
      var w = ctx.measureText(text).width + 10;
      var bx = Math.max(4, Math.min(pw - w - 4, x - w * 0.5));
      var by = Math.max(topPad + 3, Math.min(topPad + ph - 16, y - 7));
      ctx.fillStyle = hexAlpha(bgCol, 0.92);
      ctx.fillRect(bx, by, w, 14);
      ctx.fillStyle = C.dark ? '#0B1528' : '#FFFFFF';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(text, bx + w * 0.5, by + 7);
      ctx.restore();
    }

    // 1. Regression Channel / Envelope
    if ((pat.kind === 'reg-channel' || pat.kind === 'reg-envelope') && g.upper && g.lower && g.upper.length >= 2) {
      var i1 = this.dateToIdx(g.upper[0][0]);
      var i2 = this.dateToIdx(g.upper[1][0]);
      if (i1 != null && i2 != null) {
        var x1 = iToX(i1), x2 = iToX(i2);
        var yu1 = pToY(g.upper[0][1]), yu2 = pToY(g.upper[1][1]);
        var yl1 = pToY(g.lower[0][1]), yl2 = pToY(g.lower[1][1]);
        ctx.fillStyle = hexAlpha(col, highlight ? 0.13 : 0.075);
        ctx.beginPath();
        ctx.moveTo(x1, yu1); ctx.lineTo(x2, yu2); ctx.lineTo(x2, yl2); ctx.lineTo(x1, yl1);
        ctx.closePath(); ctx.fill();

        ctx.strokeStyle = col;
        ctx.lineWidth = lw;
        ctx.setLineDash([6, 3]);
        ctx.beginPath(); ctx.moveTo(x1, yu1); ctx.lineTo(x2, yu2); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(x1, yl1); ctx.lineTo(x2, yl2); ctx.stroke();
        if (g.mid && g.mid.length >= 2) {
          ctx.lineWidth = 1;
          ctx.setLineDash([2, 3]);
          ctx.beginPath(); ctx.moveTo(x1, pToY(g.mid[0][1])); ctx.lineTo(x2, pToY(g.mid[1][1])); ctx.stroke();
        }
        ctx.setLineDash([]);
        drawPillBadge(0.5 * (x1 + x2), Math.min(yu1, yu2) - 9, pat.name, col);
        if (this.state.showTargets) {
          drawTargetRail(g.upper[1][1], 'Cap', col, x2, [3, 3]);
          drawTargetRail(g.lower[1][1], 'Floor', col, x2, [3, 3]);
        }
      }
    }

    // 2. Triangle / Wedge
    else if (pat.kind === 'triangle-wedge' && g.upper && g.lower && g.upper.length >= 2 && g.lower.length >= 2) {
      var ui1 = this.dateToIdx(g.upper[0][0]), ui2 = this.dateToIdx(g.upper[1][0]);
      var li1 = this.dateToIdx(g.lower[0][0]), li2 = this.dateToIdx(g.lower[1][0]);
      if (ui1 != null && ui2 != null && li1 != null && li2 != null) {
        var ux1 = iToX(ui1), uy1 = pToY(g.upper[0][1]), ux2 = iToX(ui2), uy2 = pToY(g.upper[1][1]);
        var lx1 = iToX(li1), ly1 = pToY(g.lower[0][1]), lx2 = iToX(li2), ly2 = pToY(g.lower[1][1]);

        ctx.fillStyle = hexAlpha(col, highlight ? 0.16 : 0.10);
        ctx.beginPath();
        ctx.moveTo(ux1, uy1); ctx.lineTo(ux2, uy2); ctx.lineTo(lx2, ly2); ctx.lineTo(lx1, ly1);
        ctx.closePath(); ctx.fill();

        ctx.strokeStyle = col;
        ctx.lineWidth = lw + 0.3;
        ctx.beginPath(); ctx.moveTo(ux1, uy1); ctx.lineTo(ux2, uy2); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(lx1, ly1); ctx.lineTo(lx2, ly2); ctx.stroke();

        // Pivot dots
        [[ux1, uy1], [lx1, ly1], [ux2, uy2], [lx2, ly2]].forEach(function (pt) {
          ctx.beginPath(); ctx.arc(pt[0], pt[1], 3.5, 0, Math.PI * 2);
          ctx.fillStyle = col; ctx.fill();
          ctx.strokeStyle = C.bg; ctx.lineWidth = 1.1; ctx.stroke();
        });

        drawPillBadge(0.5 * (ux1 + ux2), Math.min(uy1, uy2) - 10, pat.name, col);

        if (this.state.showTargets) {
          var vx = Math.min(pw - 30, Math.max(ux2, lx2) + 12);
          if (pat.group === 'bull_breakout' || pat.group === 'compression_coil') {
            drawTargetRail(pat.target_arith, 'Bull Tgt', C.bull_breakout, ux2, [4, 3]);
            if (pat.target_arith != null) drawMeasureArrow(vx, uy2, pToY(pat.target_arith), C.bull_breakout, '+H');
          }
          if (pat.group === 'bear_breakdown' || pat.group === 'compression_coil') {
            var dnT = pat.target_down_arith != null ? pat.target_down_arith : pat.target_arith;
            drawTargetRail(dnT, 'Bear Tgt', C.bear_breakdown, lx2, [4, 3]);
            if (dnT != null) drawMeasureArrow(vx + (pat.group === 'compression_coil' ? 14 : 0), ly2, pToY(dnT), C.bear_breakdown, '−H');
          }
        }
      }
    }

    // 3. Double Bottom / Double Top
    else if ((pat.kind === 'double-bottom' || pat.kind === 'double-top') && g.pivots && g.pivots.length >= 2) {
      var isBot = pat.kind === 'double-bottom';
      var iA = this.dateToIdx(g.pivots[0][0]), iB = this.dateToIdx(g.pivots[1][0]);
      if (iA != null && iB != null) {
        var xA = iToX(iA), yA = pToY(g.pivots[0][1]);
        var xB = iToX(iB), yB = pToY(g.pivots[1][1]);
        var xm = 0.5 * (xA + xB);
        var yn = g.neckline ? pToY(g.neckline) : (isBot ? Math.min(yA, yB) - 24 : Math.max(yA, yB) + 24);
        var ctrlY = isBot ? Math.max(yA, yB) + 22 : Math.min(yA, yB) - 22;

        // Shaded base/crown zone
        ctx.fillStyle = hexAlpha(col, highlight ? 0.14 : 0.08);
        ctx.beginPath();
        ctx.moveTo(xA, yn); ctx.lineTo(xA, yA); ctx.quadraticCurveTo(xm, ctrlY, xB, yB); ctx.lineTo(xB, yn);
        ctx.closePath(); ctx.fill();

        // Smooth parabolic arc
        ctx.strokeStyle = col;
        ctx.lineWidth = lw + 0.5;
        ctx.beginPath(); ctx.moveTo(xA, yA); ctx.quadraticCurveTo(xm, ctrlY, xB, yB); ctx.stroke();

        // Neckline
        ctx.strokeStyle = col;
        ctx.lineWidth = 1.4;
        ctx.setLineDash([5, 3]);
        ctx.beginPath(); ctx.moveTo(xA, yn); ctx.lineTo(pw, yn); ctx.stroke();
        ctx.setLineDash([]);
        if (g.neckline) {
          pills.push({ y: yn, text: 'Neck ' + fmtShort(g.neckline, self.unit), color: col, textColor: C.dark ? '#0B1528' : '#FFFFFF', priority: 3 });
        }

        // Pivot dots & labels
        [[xA, yA, g.pivots[0][2] || (isBot ? 'L1' : 'H1')], [xB, yB, g.pivots[1][2] || (isBot ? 'L2' : 'H2')]].forEach(function (pt) {
          ctx.beginPath(); ctx.arc(pt[0], pt[1], 4, 0, Math.PI * 2);
          ctx.fillStyle = col; ctx.fill();
          ctx.strokeStyle = C.bg; ctx.lineWidth = 1.2; ctx.stroke();
          ctx.fillStyle = col;
          ctx.font = 'bold 9.5px ui-monospace, SFMono-Regular, Menlo, monospace';
          ctx.textAlign = 'center';
          ctx.textBaseline = isBot ? 'top' : 'bottom';
          ctx.fillText(pt[2], pt[0], pt[1] + (isBot ? 6 : -6));
        });

        var spanLbl = pat.name + (g.bar_span ? ' (' + g.bar_span + 'd)' : '');
        drawPillBadge(xm, yn + (isBot ? -12 : 12), spanLbl, col);

        if (this.state.showTargets && pat.target_arith != null) {
          var vX = Math.min(pw - 26, Math.max(xB, lastX) + 10);
          drawMeasureArrow(xm, isBot ? Math.max(yA, yB) : Math.min(yA, yB), yn, hexAlpha(col, 0.7), 'H');
          drawMeasureArrow(vX, yn, pToY(pat.target_arith), col, '1×H');
          drawTargetRail(pat.target_arith, isBot ? 'Arith' : 'Arith', col, xB, [4, 3]);
          if (pat.target_geom != null && Math.abs(pat.target_geom - pat.target_arith) / Math.max(1e-6, pat.target_arith) > 0.015) {
            drawTargetRail(pat.target_geom, 'Geom', C.gold, xB, [2, 3]);
          }
        }
      }
    }

    // 4. Tri-Peak Base / Top
    else if ((pat.kind === 'tri-peak-bottom' || pat.kind === 'tri-peak-top') && g.pivots && g.pivots.length >= 3) {
      var isB = pat.kind === 'tri-peak-bottom';
      var coords = [];
      g.pivots.forEach(function (pt, idx) {
        var ix = self.dateToIdx(pt[0]);
        if (ix != null && pt[1] > 0) coords.push({ x: iToX(ix), y: pToY(pt[1]), p: pt[1], lbl: pt[2] || ((isB ? 'B' : 'P') + (idx + 1)) });
      });
      if (coords.length >= 3) {
        var yNeck = g.neckline ? pToY(g.neckline) : coords[0].y;

        // Shaded 3-pivot fractal body
        ctx.fillStyle = hexAlpha(col, highlight ? 0.13 : 0.07);
        ctx.beginPath();
        ctx.moveTo(coords[0].x, yNeck);
        coords.forEach(function (c) { ctx.lineTo(c.x, c.y); });
        ctx.lineTo(coords[coords.length - 1].x, yNeck);
        ctx.closePath(); ctx.fill();

        // 3-pivot connector
        ctx.strokeStyle = col;
        ctx.lineWidth = lw + 0.3;
        ctx.setLineDash([4, 2]);
        ctx.beginPath();
        coords.forEach(function (c, k) { if (k === 0) ctx.moveTo(c.x, c.y); else ctx.lineTo(c.x, c.y); });
        ctx.stroke();
        ctx.setLineDash([]);

        // Neckline
        if (g.neckline) {
          ctx.strokeStyle = col;
          ctx.lineWidth = 1.4;
          ctx.setLineDash([5, 3]);
          ctx.beginPath(); ctx.moveTo(coords[0].x, yNeck); ctx.lineTo(pw, yNeck); ctx.stroke();
          ctx.setLineDash([]);
          pills.push({ y: yNeck, text: 'Neck ' + fmtShort(g.neckline, self.unit), color: col, textColor: C.dark ? '#0B1528' : '#FFFFFF', priority: 3 });
        }

        // Pivot dots
        coords.forEach(function (c) {
          ctx.beginPath(); ctx.arc(c.x, c.y, 4, 0, Math.PI * 2);
          ctx.fillStyle = col; ctx.fill();
          ctx.strokeStyle = C.bg; ctx.lineWidth = 1.2; ctx.stroke();
          ctx.fillStyle = col;
          ctx.font = 'bold 9.5px ui-monospace, SFMono-Regular, Menlo, monospace';
          ctx.textAlign = 'center';
          ctx.textBaseline = isB ? 'top' : 'bottom';
          ctx.fillText(c.lbl, c.x, c.y + (isB ? 6 : -6));
        });

        drawPillBadge(coords[1].x, yNeck + (isB ? -12 : 12), isB ? 'Tri-Peak Base' : 'Tri-Peak Top', col);

        if (this.state.showTargets && pat.target_arith != null) {
          var endX = coords[coords.length - 1].x;
          var arrX = Math.min(pw - 26, Math.max(endX, lastX) + 12);
          var extY = isB ? Math.max.apply(null, coords.map(function (c) { return c.y; })) : Math.min.apply(null, coords.map(function (c) { return c.y; }));
          drawMeasureArrow(coords[1].x, extY, yNeck, hexAlpha(col, 0.65), 'D');
          drawMeasureArrow(arrX, yNeck, pToY(pat.target_arith), col, '1×D');
          drawTargetRail(pat.target_arith, isB ? 'TP Tgt' : 'TP Tgt', col, endX, [4, 3]);
          if (pat.target_geom != null && Math.abs(pat.target_geom - pat.target_arith) / Math.max(1e-6, pat.target_arith) > 0.015) {
            drawTargetRail(pat.target_geom, 'Geom', C.gold, endX, [2, 3]);
          }
        }
      }
    }

    ctx.restore();
  };

  BriefChart.prototype.drawUserDrawings = function (ctx, C, iToX, pToY, pw, topPad, ph) {
    var list = this.drawings.slice();
    if (this.pending && this.pending.pts.length) {
      list.push({
        type: this.pending.type,
        pts: this.pending.pts.concat(this.pending.hover ? [this.pending.hover] : []),
        ghost: true
      });
    }
    var self = this;
    list.forEach(function (d) {
      var pts = d.pts.map(function (p) { return [iToX(p.i), pToY(p.p)]; });
      var col = d.type === 'proj' ? C.gold : (d.type === 'measure' ? C.azure : C.ink);
      ctx.save();
      ctx.strokeStyle = col;
      ctx.fillStyle = col;
      ctx.lineWidth = d.ghost ? 1.2 : 1.7;
      if (d.ghost) ctx.setLineDash([4, 3]);

      if (d.type === 'hline' && pts.length >= 1) {
        var y = pts[0][1];
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(pw, y); ctx.stroke();
        ctx.font = 'bold 10px ui-monospace, SFMono-Regular, Menlo, monospace';
        ctx.fillText(fmtVal(d.pts[0].p, self.unit, self.isRatio), 8, y - 5);
      } else if (d.type === 'trend' && pts.length >= 2) {
        ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]); ctx.lineTo(pts[1][0], pts[1][1]); ctx.stroke();
      } else if (d.type === 'measure' && pts.length >= 2) {
        var a = pts[0], b = pts[1], A = d.pts[0], Bp = d.pts[1];
        ctx.fillStyle = hexAlpha(C.azure, 0.12);
        ctx.fillRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
        ctx.strokeRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
        var barsCnt = Math.round(Math.abs(Bp.i - A.i));
        var ratio = A.p > 0 ? Bp.p / A.p : 1;
        var lab = barsCnt + ' bars · ' + fmtPct((ratio - 1) * 100) + ' · ×' + ratio.toFixed(3);
        ctx.font = 'bold 10px ui-monospace, SFMono-Regular, Menlo, monospace';
        var tw = ctx.measureText(lab).width + 12;
        var tx = Math.max(4, Math.min(pw - tw - 4, b[0] - tw * 0.5));
        var ty = b[1] + (b[1] < a[1] ? -24 : 8);
        ctx.fillStyle = C.azure;
        ctx.fillRect(tx, ty, tw, 17);
        ctx.fillStyle = '#FFFFFF';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(lab, tx + 6, ty + 8.5);
      } else if (d.type === 'proj' && pts.length >= 2) {
        ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]); ctx.lineTo(pts[1][0], pts[1][1]); ctx.stroke();
        if (pts.length >= 3) {
          ctx.beginPath(); ctx.moveTo(pts[1][0], pts[1][1]); ctx.lineTo(pts[2][0], pts[2][1]); ctx.stroke();
          var A0 = d.pts[0], B0 = d.pts[1], C0 = d.pts[2];
          var geo = A0.p > 0 ? C0.p * (B0.p / A0.p) : C0.p;
          var ari = C0.p + (B0.p - A0.p);
          var xe = pts[2][0] + (pts[1][0] - pts[0][0]);
          ctx.setLineDash([5, 4]);
          ctx.beginPath(); ctx.moveTo(pts[2][0], pts[2][1]); ctx.lineTo(xe, pToY(geo)); ctx.stroke();
          ctx.setLineDash([]);
          [[geo, 'Geometric ' + fmtShort(geo, self.unit) + ' (' + fmtPct((geo / C0.p - 1) * 100) + ')', C.gold],
           [ari, 'Arithmetic ' + fmtShort(ari, self.unit) + ' (' + fmtPct((ari / C0.p - 1) * 100) + ')', C.soft]].forEach(function (pair) {
            if (!(pair[0] > 0) && self.state.scale === 'log') return;
            var yp = pToY(pair[0]);
            ctx.strokeStyle = pair[2];
            ctx.beginPath(); ctx.moveTo(pts[2][0], yp); ctx.lineTo(pw, yp); ctx.stroke();
            ctx.font = 'bold 10px ui-monospace, SFMono-Regular, Menlo, monospace';
            var w = ctx.measureText(pair[1]).width + 10;
            var x = Math.max(4, Math.min(pw - w - 4, xe + 6));
            ctx.fillStyle = C.dark ? '#182A4A' : '#22190F';
            ctx.fillRect(x, yp - 9, w, 17);
            ctx.fillStyle = pair[2];
            ctx.textAlign = 'left';
            ctx.textBaseline = 'middle';
            ctx.fillText(pair[1], x + 5, yp);
          });
        }
      }
      pts.forEach(function (pt) {
        ctx.beginPath(); ctx.arc(pt[0], pt[1], 3.2, 0, Math.PI * 2);
        ctx.fillStyle = C.bg; ctx.fill(); ctx.stroke();
      });
      ctx.restore();
    });
  };

  BriefChart.prototype.drawRsiPane = function (ctx, C, x0, y0, pw, h, a, z, iToX) {
    ctx.save();
    ctx.strokeStyle = C.hair;
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(x0, y0 + 0.5); ctx.lineTo(pw, y0 + 0.5); ctx.stroke();

    var fy = function (v) { return y0 + 8 + (1 - v / 100) * (h - 14); };
    [30, 50, 70].forEach(function (lv) {
      var yy = fy(lv);
      ctx.strokeStyle = C.grid;
      ctx.setLineDash([2, 3]);
      ctx.beginPath(); ctx.moveTo(0, yy); ctx.lineTo(pw, yy); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = C.axis;
      ctx.font = '9.5px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(String(lv), pw + 6, yy);
    });

    ctx.beginPath(); ctx.rect(0, y0, pw, h); ctx.clip();
    this.drawLineSeries(ctx, this.indData.rsiMa, a, z, iToX, fy, C.gold, 1.1, []);
    this.drawLineSeries(ctx, this.indData.rsi, a, z, iToX, fy, C.azure, 1.4, []);

    ctx.fillStyle = C.soft;
    ctx.font = 'bold 9.5px -apple-system, BlinkMacSystemFont, sans-serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText('RSI(14) & MA(14)  ·  double-click pane to hide', 6, y0 + 3);
    ctx.restore();
  };

  BriefChart.prototype.drawMacdPane = function (ctx, C, x0, y0, pw, h, a, z, iToX, step) {
    var M = this.indData.macd;
    if (!M) return;
    ctx.save();
    ctx.strokeStyle = C.hair;
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(x0, y0 + 0.5); ctx.lineTo(pw, y0 + 0.5); ctx.stroke();

    var maxAbs = 1e-6;
    for (var i = a; i <= z; i++) {
      [M.line[i], M.sig[i], M.hist[i]].forEach(function (v) {
        if (v != null && Math.abs(v) > maxAbs) maxAbs = Math.abs(v);
      });
    }
    var fy = function (v) { return y0 + h * 0.5 - (v / (maxAbs * 1.15)) * (h * 0.42); };
    var y0z = fy(0);

    ctx.strokeStyle = C.grid;
    ctx.beginPath(); ctx.moveTo(0, y0z); ctx.lineTo(pw, y0z); ctx.stroke();

    ctx.beginPath(); ctx.rect(0, y0, pw, h); ctx.clip();
    var bw = Math.max(1.2, Math.min(8, step * 0.55));
    for (var j = a; j <= z; j++) {
      var hv = M.hist[j];
      if (hv == null) continue;
      var x = iToX(j), yh = fy(hv);
      ctx.fillStyle = hv >= 0 ? hexAlpha(C.up, 0.55) : hexAlpha(C.dn, 0.55);
      ctx.fillRect(x - bw * 0.5, Math.min(y0z, yh), bw, Math.max(1, Math.abs(yh - y0z)));
    }
    this.drawLineSeries(ctx, M.line, a, z, iToX, fy, C.azure, 1.3, []);
    this.drawLineSeries(ctx, M.sig, a, z, iToX, fy, C.red, 1.15, []);

    ctx.fillStyle = C.soft;
    ctx.font = 'bold 9.5px -apple-system, BlinkMacSystemFont, sans-serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText('MACD(12,26,9)  ·  double-click pane to hide', 6, y0 + 3);
    ctx.restore();
  };

  BriefChart.prototype.drawRightPills = function (ctx, pills, pw, yTop, yBot, rightAxisW) {
    if (!pills.length) return;
    pills.sort(function (a, b) { return a.y - b.y; });
    // Keep top 8 highest-priority pills without overlap
    var placed = [];
    var minGap = 16;
    pills.forEach(function (p) {
      var yy = Math.max(yTop + 8, Math.min(yBot - 8, p.y));
      if (placed.length && yy - placed[placed.length - 1].y < minGap) {
        yy = Math.min(yBot - 8, placed[placed.length - 1].y + minGap);
      }
      if (!placed.length || yy - placed[placed.length - 1].y >= 13) {
        placed.push({ y: yy, text: p.text, color: p.color, textColor: p.textColor });
      }
    });

    ctx.save();
    ctx.font = 'bold 9.5px ui-monospace, SFMono-Regular, Menlo, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    placed.forEach(function (p) {
      var txt = p.text.length > 13 ? p.text.slice(0, 12) + '…' : p.text;
      ctx.fillStyle = p.color;
      ctx.fillRect(pw + 2, p.y - 7.5, rightAxisW - 4, 15);
      ctx.fillStyle = p.textColor || '#FFFFFF';
      ctx.fillText(txt, pw + rightAxisW * 0.5, p.y + 0.5);
    });
    ctx.restore();
  };

  BriefChart.prototype.updateHud = function (idx) {
    var B = this.bars;
    if (!B.length) return;
    var b = B[idx] || B[B.length - 1];
    var prev = idx > 0 ? B[idx - 1] : null;
    var chg = prev && prev.c > 0 ? (b.c / prev.c - 1) * 100 : null;
    var cls = chg != null ? (chg >= 0 ? 'up' : 'dn') : '';
    var parts = [
      '<b>' + b.d + (b.e && b.e !== b.d ? '–' + b.e.slice(5) : '') + '</b>',
      '<span>O <b>' + fmtShort(b.o, this.unit) + '</b></span>',
      '<span>H <b>' + fmtShort(b.h, this.unit) + '</b></span>',
      '<span>L <b>' + fmtShort(b.l, this.unit) + '</b></span>',
      '<span>C <b class="' + cls + '">' + fmtShort(b.c, this.unit) + '</b>' + (chg != null ? ' <span class="' + cls + '">(' + fmtPct(chg) + ')</span>' : '') + '</span>'
    ];
    if (this.state.ind.ma && this.indData.sma50 && this.indData.sma50[idx] != null) {
      parts.push('<span>MA50 <b>' + fmtShort(this.indData.sma50[idx], this.unit) + '</b></span>');
    }
    if (this.state.ind.rsi && this.indData.rsi && this.indData.rsi[idx] != null) {
      parts.push('<span>RSI <b>' + this.indData.rsi[idx].toFixed(1) + '</b></span>');
    }
    var hint = this.state.tool === 'cursor'
      ? 'Wheel: zoom · Drag: pan · Drag axis: Y-scale · Dbl-click pane: hide/restore RSI & MACD'
      : 'Drawing: ' + this.state.tool.toUpperCase() + ' (click chart; Esc for cursor)';
    parts.push('<span class="hint">' + hint + '</span>');
    this.hudEl.innerHTML = parts.join('');
  };

  BriefChart.prototype.bindEvents = function () {
    var self = this;
    var stage = this.stageEl;

    function pos(e) {
      var r = stage.getBoundingClientRect();
      return [e.clientX - r.left, e.clientY - r.top];
    }

    stage.addEventListener('pointerdown', function (e) {
      if (!self.G) return;
      try { stage.setPointerCapture(e.pointerId); } catch (_) {}
      var p = pos(e);
      self.ptrs.set(e.pointerId, p);

      if (self.ptrs.size === 2) {
        var pts = Array.from(self.ptrs.values());
        self.pinch = {
          d: Math.abs(pts[0][0] - pts[1][0]) || 1,
          c: 0.5 * (pts[0][0] + pts[1][0]),
          v: Object.assign({}, self.view)
        };
        self.drag = null;
        return;
      }

      if (self.state.tool !== 'cursor') return;

      if (p[0] > self.G.pw) {
        self.drag = { mode: 'yscale', y: p[1], lo: self.yState.lo, hi: self.yState.hi };
        self.yState.auto = false;
        return;
      }
      self.drag = { mode: 'pan', x: p[0], y: p[1], v: Object.assign({}, self.view), lo: self.yState.lo, hi: self.yState.hi };
      var now = Date.now();
      if (now - self.lastTap < 300 && e.pointerType !== 'mouse') {
        self.setRange(self.state.range);
        self.draw();
        self.drag = null;
      }
      self.lastTap = now;
    });

    stage.addEventListener('pointermove', function (e) {
      if (!self.G) return;
      var p = pos(e);
      if (self.ptrs.has(e.pointerId)) self.ptrs.set(e.pointerId, p);

      if (self.pinch && self.ptrs.size === 2) {
        var pts = Array.from(self.ptrs.values());
        self.zoomAt(self.pinch.c, self.pinch.d / (Math.abs(pts[0][0] - pts[1][0]) || 1), self.pinch.v);
        return;
      }

      self.hover.x = p[0];
      self.hover.y = p[1];

      if (self.pending && self._conv) {
        self.pending.hover = { i: self._conv.xToI(p[0]), p: self._conv.yToP(p[1]) };
      }

      if (self.drag && self.drag.mode === 'pan') {
        var dx = p[0] - self.drag.x;
        var dy = p[1] - self.drag.y;
        self.view.i0 = self.drag.v.i0 - dx / self.G.step;
        self.clampView();
        if (!self.yState.auto) {
          if (self.G.isLog) {
            var f = Math.exp((dy / self.G.ph) * Math.log(self.drag.hi / Math.max(1e-7, self.drag.lo)));
            self.yState.lo = self.drag.lo * f;
            self.yState.hi = self.drag.hi * f;
          } else {
            var dk = (self.drag.hi - self.drag.lo) * dy / self.G.ph;
            self.yState.lo = self.drag.lo + dk;
            self.yState.hi = self.drag.hi + dk;
          }
        }
      } else if (self.drag && self.drag.mode === 'yscale') {
        var fy = Math.exp((p[1] - self.drag.y) / 140);
        if (self.G.isLog) {
          var la = Math.log(Math.max(1e-7, self.drag.lo));
          var lb = Math.log(Math.max(1e-6, self.drag.hi));
          var lm = 0.5 * (la + lb);
          var lh = 0.5 * (lb - la) * fy;
          self.yState.lo = Math.exp(lm - lh);
          self.yState.hi = Math.exp(lm + lh);
        } else {
          var m = 0.5 * (self.drag.lo + self.drag.hi);
          var hh = 0.5 * (self.drag.hi - self.drag.lo) * fy;
          self.yState.lo = m - hh;
          self.yState.hi = m + hh;
        }
      }
      self.draw();
    });

    function endPtr(e) {
      var p = pos(e);
      self.ptrs.delete(e.pointerId);
      if (self.ptrs.size < 2) self.pinch = null;

      if (self.state.tool !== 'cursor' && self.ptrs.size === 0 && self.G && self._conv && p[0] < self.G.pw && p[1] <= self.G.bot) {
        var need = { hline: 1, trend: 2, measure: 2, proj: 3 }[self.state.tool] || 2;
        if (!self.pending) self.pending = { type: self.state.tool, pts: [] };
        self.pending.pts.push({ i: self._conv.xToI(p[0]), p: self._conv.yToP(p[1]) });
        if (self.pending.pts.length >= need) {
          self.drawings.push({ type: self.pending.type, pts: self.pending.pts });
          self.pending = null;
          if (!e.shiftKey) self.setTool('cursor');
        }
        self.draw();
      }
      self.drag = null;
    }

    stage.addEventListener('pointerup', endPtr);
    stage.addEventListener('pointercancel', function (e) {
      self.ptrs.delete(e.pointerId);
      self.drag = null;
      self.pinch = null;
    });
    stage.addEventListener('pointerleave', function (e) {
      if (e.pointerType === 'mouse' && !self.ptrs.size) {
        self.hover.x = null; self.hover.y = null;
        self.draw();
      }
    });
    stage.addEventListener('wheel', function (e) {
      if (!self.G) return;
      e.preventDefault();
      var p = pos(e);
      if (e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) {
        self.view.i0 += (e.deltaX || e.deltaY) / self.G.step;
        self.clampView();
        self.draw();
        return;
      }
      self.zoomAt(p[0], Math.exp(e.deltaY * 0.0015), Object.assign({}, self.view));
    }, { passive: false });

    stage.addEventListener('dblclick', function (e) {
      if (!self.G) return;
      var p = pos(e);
      var x = p[0], y = p[1];
      // 1. Double-click right price axis -> re-enable Y auto-fit
      if (x > self.G.pw) {
        self.yState.auto = true;
        self.draw();
        return;
      }
      // 2. Double-click inside RSI pane -> hide RSI pane
      if (self.G.rsiTop != null && y >= self.G.rsiTop && y <= self.G.rsiBot) {
        self.toggleSubpane('rsi', false, true);
        return;
      }
      // 3. Double-click inside MACD pane -> hide MACD pane
      if (self.G.macdTop != null && y >= self.G.macdTop && y <= self.G.macdBot) {
        self.toggleSubpane('macd', false, true);
        return;
      }
      // 4. Double-click inside main price pane -> toggle RSI/MACD focus mode or restore hidden subpanes
      if (y >= self.G.top && y <= self.G.bot) {
        if (self.state.ind.rsi || self.state.ind.macd) {
          self._collapsedInd = { rsi: !!self.state.ind.rsi, macd: !!self.state.ind.macd };
          self.state.ind.rsi = false;
          self.state.ind.macd = false;
          self.syncButtons();
          self.draw();
          return;
        }
        var restoreRsi = (self._collapsedInd && self._collapsedInd.rsi) || self._hiddenByDbl.rsi;
        var restoreMacd = (self._collapsedInd && self._collapsedInd.macd) || self._hiddenByDbl.macd;
        if (restoreRsi || restoreMacd) {
          if (restoreRsi) { self.state.ind.rsi = true; self._hiddenByDbl.rsi = false; }
          if (restoreMacd) { self.state.ind.macd = true; self._hiddenByDbl.macd = false; }
          self._collapsedInd = null;
          self.syncButtons();
          self.draw();
          return;
        }
      }
      // Fallback: reset range & fit
      self.state.focusedPatId = null;
      self.setRange(self.state.range);
      self.renderChips();
      self.draw();
    });

    if (typeof ResizeObserver !== 'undefined') {
      new ResizeObserver(function () { self.draw(); }).observe(stage);
    } else {
      window.addEventListener('resize', function () { self.draw(); });
    }
  };

  function init() {
    var dataEl = document.getElementById('bm-interactive-charts-data');
    if (!dataEl) return;
    var payload = null;
    try { payload = JSON.parse(dataEl.textContent || '{}'); } catch (e) { return; }
    var charts = (payload && payload.charts) || {};

    document.querySelectorAll('.bm-ic-host[data-chart-id]').forEach(function (hostEl) {
      var cid = hostEl.getAttribute('data-chart-id');
      var cfg = charts[cid];
      if (!cfg) return;
      if ((!cfg.bars || !cfg.bars.length) && cfg.bars_ref && charts[cfg.bars_ref]) {
        cfg.bars = charts[cfg.bars_ref].bars;
      }
      if (!cfg.bars || cfg.bars.length < 10) return;
      ALL_INSTANCES[cid] = new BriefChart(hostEl, cfg);
    });

    // Wire "Focus on Chart" buttons inside pattern summary tables
    document.querySelectorAll('.bm-focus-btn[data-chart-id][data-pat-id]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var cid = btn.getAttribute('data-chart-id');
        var pid = btn.getAttribute('data-pat-id');
        var inst = ALL_INSTANCES[cid];
        if (inst) inst.focusPattern(pid, true);
      });
    });

    // Redraw all interactive charts when Mensura / Nocturne theme toggles
    if (typeof MutationObserver !== 'undefined') {
      new MutationObserver(function () {
        Object.keys(ALL_INSTANCES).forEach(function (k) { ALL_INSTANCES[k].draw(); });
      }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'data-variant'] });
    }

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        Object.keys(ALL_INSTANCES).forEach(function (k) {
          if (ALL_INSTANCES[k].state.tool !== 'cursor') ALL_INSTANCES[k].setTool('cursor');
        });
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
