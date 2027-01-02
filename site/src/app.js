(() => {
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => [...document.querySelectorAll(s)];

  const STATE = {
    summary: null,
    stocks: null,
    setups: null,
    coverage: null,
    queue: null,
    feed: null,
    finceptNews: null,
    devs: null,
    briefs: null,
    undercovered: null,
    exclusions: new Set(),
    ucLocal: [],
    runs: [],
    live: null,
    selectedNewsTicker: null,
  };

  // ---------------- Theme (10 named colour schemes from docs/color-schemes.md) ----------------
  const THEME_KEY = 'energy_desk_scheme';
  const LEGACY_THEME_KEY = 'energy_desk_theme';
  const EPIGRAPHS = {
    light: {
      quote: 'Sed omnia in mensura, et numero, et pondere disposuisti.',
      ref: 'Sap. xi. 21',
    },
    dark: {
      quote: 'Signum magnum apparuit in caelo: mulier amicta sole, et luna sub pedibus eius.',
      ref: 'Apoc. xii. 1',
    },
  };
  // T28: five schemes. Ivory (navy) and Sapphire are the defaults (ai-skills-library docs/color-schemes.md,
  // tested in T25); Porcelain is the corrected Petrol; Mensura and Nocturne are the house themes, kept by choice.
  // The library keeps Green, Black, Cognac, Emerald, Ruby, Amethyst and Ocean off this desk. tools/scheme_gate.py checks the list.
  const SCHEMES = [
    { id: 'navy',     mode: 'light', short: 'Ivory',     label: 'Ivory (Navy / Olive / Ivory)',       sw: ['#FAF6E9', '#1B2A49', '#6B6B2A'] },
    { id: 'petrol',   mode: 'light', short: 'Porcelain', label: 'Porcelain (Petrol, corrected)',      sw: ['#F4F5F2', '#0F4C5C', '#2B7F93'] },
    { id: 'mensura',  mode: 'light', short: 'Mensura',   label: 'Mensura (parchment and rubric)',     sw: ['#F7F0DE', '#A11A1E', '#A97C36'] },
    { id: 'sapphire', mode: 'dark',  short: 'Sapphire',  label: 'Sapphire (Midnight Ink / Cobalt)',   sw: ['#0A0F1F', '#0F1A33', '#2F6BFF'] },
    { id: 'nocturne', mode: 'dark',  short: 'Nocturne',  label: 'Nocturne (Marian blue and gilt)',    sw: ['#0B1528', '#12213D', '#DFB668'] },
  ];
  const SCHEME_BY_ID = Object.fromEntries(SCHEMES.map((s) => [s.id, s]));
  const DEFAULT_LIGHT = 'navy';
  const DEFAULT_DARK = 'sapphire';
  const ALIAS = { ivory: 'navy', porcelain: 'petrol' };
  const prefersDark = () => { try { return matchMedia('(prefers-color-scheme: dark)').matches; } catch (_) { return false; } };
  const defaultScheme = () => (prefersDark() ? DEFAULT_DARK : DEFAULT_LIGHT);

  // A saved choice wins. The old key held 'mensura' for every visitor (it was saved on load), so only an old
  // 'nocturne' or 'sapphire' counts as a choice; anything else gets the default for the system's light or dark mode.
  function savedScheme() {
    try {
      const now = localStorage.getItem(THEME_KEY);
      if (now) return now;
      const old = localStorage.getItem(LEGACY_THEME_KEY);
      return old === 'nocturne' || old === 'sapphire' ? old : '';
    } catch (_) { return ''; }
  }

  function resolveScheme(raw) {
    const id = ALIAS[raw] || raw;
    return id && SCHEME_BY_ID[id] ? id : defaultScheme();
  }

  function applyTheme(id, save) {
    const scheme = SCHEME_BY_ID[resolveScheme(id)];
    const root = document.documentElement;
    if (root.dataset.theme !== scheme.mode) root.dataset.theme = scheme.mode;
    if (root.dataset.scheme !== scheme.id) root.dataset.scheme = scheme.id;
    if ('variant' in root.dataset) delete root.dataset.variant;
    const tt = $('#theme-toggle .tt-text') || $('#theme-toggle');
    if (tt) tt.textContent = 'Theme: ' + scheme.short;
    const ct = $('#colophon-theme');
    if (ct) ct.textContent = scheme.label;
    const ep = EPIGRAPHS[scheme.mode];
    const eq = $('#epigraph-text'), er = $('#epigraph-ref');
    if (eq) eq.textContent = ep.quote;
    if (er) er.textContent = ep.ref;
    $$('#theme-menu .tm-item').forEach((b) => {
      const on = b.dataset.scheme === scheme.id;
      b.setAttribute('aria-checked', String(on));
      const m = b.querySelector('.tm-mark');
      if (m) m.textContent = on ? '✓' : '';
    });
    if (save) { try { localStorage.setItem(THEME_KEY, scheme.id); } catch (_) {} }
  }

  function initThemeMenu() {
    const menu = $('#theme-menu'), btn = $('#theme-toggle');
    if (!menu || !btn) return;
    let built = false;
    const syncActive = () => {
      const curId = document.documentElement.dataset.scheme || defaultScheme();
      $$('#theme-menu .tm-item').forEach((b) => {
        const on = b.dataset.scheme === curId;
        b.setAttribute('aria-checked', String(on));
        const m = b.querySelector('.tm-mark');
        if (m) m.textContent = on ? '✓' : '';
      });
    };
    const ensureMenu = () => {
      if (built) return;
      built = true;
      const group = (title, mode) => `<div class="tm-group" role="presentation">${title}</div><div class="tm-list" role="group" aria-label="${title}">${
        SCHEMES.filter((s) => s.mode === mode).map((s) => `<button type="button" class="tm-item" role="menuitemradio" aria-checked="false" data-scheme="${s.id}">
          <span class="tm-swatches" aria-hidden="true">${s.sw.map((c) => `<i class="tm-sw" style="background:${c}"></i>`).join('')}</span>
          <span>${s.label}</span><span class="tm-mark" aria-hidden="true"></span></button>`).join('')
      }</div>`;
      menu.innerHTML = group('Light schemes', 'light') + group('Dark schemes', 'dark');
    };

    const close = (refocus) => {
      if (menu.hidden) return;
      menu.hidden = true;
      btn.setAttribute('aria-expanded', 'false');
      if (refocus) btn.focus();
    };
    const place = () => {
      const r = btn.getBoundingClientRect();
      const w = Math.min(320, window.innerWidth - 24);
      const left = Math.max(12, Math.min(window.innerWidth - w - 12, r.right - w));
      menu.style.top = Math.min(window.innerHeight - 120, Math.round(r.bottom + 6)) + 'px';
      menu.style.left = Math.round(left) + 'px';
    };
    const open = () => {
      ensureMenu();
      syncActive();
      menu.hidden = false;
      btn.setAttribute('aria-expanded', 'true');
      place();
      const cur = menu.querySelector('.tm-item[aria-checked="true"]') || menu.querySelector('.tm-item');
      if (cur) cur.focus();
    };
    btn.addEventListener('click', (e) => { e.stopPropagation(); if (menu.hidden) open(); else close(false); });
    menu.addEventListener('click', (e) => {
      const b = e.target.closest('.tm-item');
      if (!b) return;
      applyTheme(b.dataset.scheme, true);
      close(true);
    });
    menu.addEventListener('keydown', (e) => {
      const items = $$('#theme-menu .tm-item');
      const idx = items.indexOf(document.activeElement);
      if (e.key === 'Escape') { e.preventDefault(); close(true); }
      else if (e.key === 'ArrowDown') { e.preventDefault(); items[(idx + 1) % items.length].focus(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); items[(idx - 1 + items.length) % items.length].focus(); }
      else if (e.key === 'Home') { e.preventDefault(); items[0].focus(); }
      else if (e.key === 'End') { e.preventDefault(); items[items.length - 1].focus(); }
    });
    document.addEventListener('click', (e) => { if (!menu.hidden && !menu.contains(e.target) && !btn.contains(e.target)) close(false); });
    window.addEventListener('resize', () => { if (!menu.hidden) place(); });
    window.addEventListener('scroll', () => { if (!menu.hidden) close(false); }, { passive: true });
  }

  initThemeMenu();
  applyTheme(savedScheme());
  // With no saved choice, follow the system when it switches between light and dark.
  try {
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (!savedScheme()) applyTheme(''); });
  } catch (_) {}

  // ---------------- Navigation ----------------
  function ensureIframe(id) {
    const f = document.getElementById(id);
    if (f && !f.src && f.dataset.src) f.src = f.dataset.src;
    return f;
  }

  // ---------------- Lazy Script & Data Loaders ----------------
  const LOADED_SCRIPTS = new Set();
  const LOADING_SCRIPTS = new Map();
  function loadScript(src) {
    if (LOADED_SCRIPTS.has(src)) return Promise.resolve();
    if (LOADING_SCRIPTS.has(src)) return LOADING_SCRIPTS.get(src);
    const p = new Promise((resolve) => {
      const s = document.createElement('script');
      s.src = src;
      s.async = false;
      s.onload = () => { LOADED_SCRIPTS.add(src); resolve(); };
      s.onerror = () => resolve();
      document.body.appendChild(s);
    });
    LOADING_SCRIPTS.set(src, p);
    return p;
  }
  async function loadScriptsSeq(list) {
    for (const src of list) {
      await loadScript(src);
      await new Promise((r) => setTimeout(r, 16));
    }
  }

  // Chart.js and its plugins, loaded once, before any tracker that draws charts.
  const CHART_LIBS = [
    './tracker/vendor/chart.umd.min.js',
    './tracker/vendor/hammer.min.js',
    './tracker/vendor/chartjs-plugin-zoom.min.js',
    './tracker/vendor/chartjs-plugin-annotation.min.js',
  ];

  const TAB_LOADED = new Set();
  async function ensureTabLoaded(tabId) {
    if (TAB_LOADED.has(tabId)) return;
    TAB_LOADED.add(tabId);
    if (tabId === 'markets') {
      renderMarketsBoard();
      await new Promise((r) => setTimeout(r, 16));
      renderSetups(); // the tape and zones load when their sub-tab opens (showSub), not behind Tabula
    } else if (tabId === 'coverage') {
      const [feed, finceptNews, devs, exclusions] = await Promise.all([
        STATE.feed ? Promise.resolve(STATE.feed) : getJSON('./data/news/feed.json'),
        STATE.finceptNews ? Promise.resolve(STATE.finceptNews) : getJSON('./data/news/fincept_news.json'),
        STATE.devs ? Promise.resolve(STATE.devs) : getJSON('./data/news/developments.json'),
        STATE.exclusions.size ? Promise.resolve(null) : getJSON('./data/exclusions.json'),
      ]);
      STATE.feed = feed;
      STATE.finceptNews = finceptNews;
      STATE.devs = devs;
      if (exclusions && exclusions.tickers) STATE.exclusions = new Set(exclusions.tickers);
      renderCoverage();
      await new Promise((r) => setTimeout(r, 0));
      renderWireAndDevs();
    } else if (tabId === 'briefs') {
      renderBriefs();
      loadScript('./tracker/quants_brief_bridge.js');
      loadScript('./tracker/brief_readiness.js').then(() => window.BriefReadiness && window.BriefReadiness.show());
    } else if (tabId === 'workbench') {
      loadScriptsSeq([
        ...CHART_LIBS,
        './tracker/chart_workbench.js',
        './tracker/report_reaction.js',
        './tracker/ppi_reconciliation.js',
      ]);
    } else if (tabId === 'inventories') {
      loadScript('./tracker/eia_inventories_tab.js');
    } else if (tabId === 'liquidity') {
      await loadScript('./tracker/liquidity_tab.js');
      if (window.LiquidityDesk) await window.LiquidityDesk.render();
    } else if (tabId === 'universe') {
      loadScript('./tracker/universe_tab.js');
    } else if (tabId === 'ops') {
      if (!STATE.runs.length) {
        const runsTxt = await getText('./data/runs/task-runs.jsonl');
        STATE.runs = runsTxt.trim().split(/\r?\n/).filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (_) { return null; } }).filter(Boolean);
      }
      renderRuns();
    }
  }

  /* Slim header (DESIGN.md §5): the title scrolls away and the tab row stays. The sticky offset is the
     height above the tabs, which changes with the width and the fonts, so it is measured. */
  const topbar = $('.topbar');
  const tabbar = $('.tabbar');
  function measureHeader() {
    const phone = getComputedStyle(tabbar).position === 'fixed';
    const hide = phone ? 0 : tabbar.offsetTop;
    document.documentElement.style.setProperty('--bar-hide', hide + 'px');
    document.documentElement.style.setProperty('--bar-slim', (topbar.offsetHeight - hide) + 'px');
    markEdges();
  }
  // fade the edge of the tab row where more tabs are waiting
  function markEdges() {
    const row = $('.primary-tabs');
    row.classList.toggle('more-left', row.scrollLeft > 4);
    row.classList.toggle('more-right', row.scrollLeft + row.clientWidth < row.scrollWidth - 4);
  }
  $('.primary-tabs').addEventListener('scroll', markEdges, { passive: true });
  if ('ResizeObserver' in window) new ResizeObserver(measureHeader).observe(topbar);
  measureHeader();

  // keep the open tab in view when the row is wider than the screen
  function revealTab() {
    const row = $('.primary-tabs');
    const t = row.querySelector('.ptab[aria-selected="true"]');
    if (!t || row.scrollWidth <= row.clientWidth) return;
    row.scrollLeft += t.getBoundingClientRect().left + t.offsetWidth / 2 - row.getBoundingClientRect().left - row.clientWidth / 2;
  }

  /* Undo for deletes that only touch this browser. The caller deletes at once and says how to put it
     back; the bar offers that for 7 s, longer while it is hovered or focused. Ctrl/Cmd+Z works too.
     Only the last delete can be undone. */
  let undo = null;
  function edUndo(label, putBack) {
    dropUndo();
    const slot = $('#undo-slot');
    slot.innerHTML = `<div class="undo-bar"><span>${esc(label)}</span><button type="button" class="undo-btn">Undo</button>
      <svg class="undo-ring" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="8" pathLength="1"/></svg></div>`;
    const bar = slot.firstElementChild;
    const life = bar.querySelector('circle').animate([{ strokeDashoffset: 0 }, { strokeDashoffset: 1 }], { duration: 7000, fill: 'forwards' });
    const me = { run() { dropUndo(); putBack(); } };
    undo = me;
    life.onfinish = () => { if (undo === me) dropUndo(); };
    const hold = () => life.pause();
    const go = () => { if (undo === me && !bar.matches(':hover') && !bar.contains(document.activeElement)) life.play(); };
    bar.addEventListener('pointerenter', hold); bar.addEventListener('focusin', hold);
    bar.addEventListener('pointerleave', go); bar.addEventListener('focusout', () => setTimeout(go));
    bar.querySelector('.undo-btn').addEventListener('click', me.run);
  }
  function dropUndo() { undo = null; $('#undo-slot').textContent = ''; }
  document.addEventListener('keydown', (e) => {
    if (!undo || e.key.toLowerCase() !== 'z' || !(e.ctrlKey || e.metaKey) || e.shiftKey || e.altKey) return;
    if (e.target.closest('input:not([type="checkbox"], [type="radio"], [type="range"]), textarea, [contenteditable]')) return;
    e.preventDefault();
    undo.run();
  });
  window.edUndo = edUndo;
  window.edUndoDrop = dropUndo;

  /* Tabs that hold sections (DESIGN.md §5): III. Energy (Coverage, Inventories, Universe), IV. Money & Rates
     (Liquidity; Rates, Vol & FX) and V. Research & Briefs (Chart Workbench; Briefs & Downloads). Each section
     has its own sub-tabs. Old links (#coverage/wire, #eia, #liquidity, #risk/swaps, #workbench?wb=, #briefs)
     still land, and #risk/factors opens Factor Betas, which moved to Energy › Universe. */
  const GROUPS = {
    energy: { secs: ['coverage', 'inventories', 'universe'], def: { coverage: 'portfolio', universe: 'metrics' } },
    macro: { secs: ['liquidity', 'risk'], def: { liquidity: 'today', risk: 'curve' } },
    research: { secs: ['workbench', 'briefs'], def: { workbench: 'chart' } },
  };
  const SEC_GROUP = {};
  Object.entries(GROUPS).forEach(([g, v]) => v.secs.forEach((sec) => { SEC_GROUP[sec] = g; }));
  const TOP_TABS = ['overview', 'markets', 'energy', 'macro', 'research', 'ops'];
  let groupInner = null;   // the third-level sub-tab to open with the section (from a link)
  function writeHash(parts) {
    const path = parts.filter(Boolean).join('/');
    const q = path.includes('workbench') && location.hash.includes('?') ? '?' + location.hash.split('?')[1] : ''; // a shared workbench chart
    try { history.replaceState(null, '', '#' + path + q); } catch (_) {}
  }
  function showTab(tabId, subId, sub2) {
    if (tabId === 'eia') tabId = 'inventories';   // old #eia links open the inventories section
    if (tabId === 'risk' && subId === 'factors') { tabId = 'universe'; subId = 'betas'; }
    if (SEC_GROUP[tabId]) { sub2 = subId; subId = tabId; tabId = SEC_GROUP[tabId]; }
    if (!TOP_TABS.includes(tabId)) tabId = 'overview';
    const G = GROUPS[tabId];
    if (G && !G.secs.includes(subId)) subId = G.secs[0];
    if (G) groupInner = sub2 || null;
    $$('.ptab').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === tabId)));
    const inMore = $(`#ptab-more .ptab[data-tab="${tabId}"]`);
    $('#more-btn').classList.toggle('is-here', !!inMore);
    $('#more-now').textContent = inMore ? `, now showing ${inMore.textContent}` : '';
    revealTab();
    $$('.panel').forEach((p) => { p.hidden = p.id !== 'panel-' + tabId; });
    ensureTabLoaded(tabId);
    if (G) showSub(tabId, subId);   // the section writes the address
    else if (tabId === 'markets') showSub('markets', subId || 'tabula');
    else if (tabId === 'ops') showSub('ops', subId || 'launcher');
    else writeHash([tabId]);
  }

  async function showSub(parent, subId) {
    const G = GROUPS[parent];
    if (G) {   // second level: one of the group's sections, then its own sub-tabs
      $$(`.stab[data-parent="${parent}"]`).forEach((b) => b.setAttribute('aria-selected', String(b.dataset.sub === subId)));
      $$(`#panel-${parent} > .group-sec`).forEach((sec) => { sec.hidden = sec.id !== 'panel-' + subId; });
      ensureTabLoaded(subId);
      const cur = $(`.stab[data-parent="${subId}"][aria-selected="true"]`);
      const inner = groupInner || (G.def[subId] ? (cur ? cur.dataset.sub : G.def[subId]) : null);
      groupInner = null;
      if (inner) await showSub(subId, inner);
      writeHash([parent, subId, inner && inner !== G.def[subId] ? inner : null]);
      document.dispatchEvent(new CustomEvent('ed:view', { detail: { tab: parent, sec: subId, sub: inner } }));
      return;
    }
    const g = SEC_GROUP[parent];
    if (g && !$('#panel-' + g).hidden) writeHash([g, parent, subId !== GROUPS[g].def[parent] ? subId : null]);
    else if (!g && !$('#panel-' + parent).hidden) writeHash([parent, subId]);
    $$(`.stab[data-parent="${parent}"]`).forEach((b) => b.setAttribute('aria-selected', String(b.dataset.sub === subId)));
    $$(`#panel-${parent} .subpanel`).forEach((sp) => { sp.hidden = sp.id !== `sub-${parent}-${subId}`; });
    document.dispatchEvent(new CustomEvent('ed:view', { detail: { tab: g || parent, sec: g ? parent : null, sub: subId } }));
    if (parent === 'markets' && subId === 'tabula') ensureIframe('tabula-frame');
    if (parent === 'markets' && subId === 'board') {
      await loadScript('./tracker/market_board.js');
      if (window.MarketBoard) window.MarketBoard.show();
    }
    if (parent === 'markets' && subId === 'setups') {
      await loadScript('./tracker/market_board.js');
      if (window.MarketBoard) { await window.MarketBoard.load(); renderSetups(); }
    }
    if (parent === 'markets' && subId === 'crypto') {
      loadScriptsSeq([...CHART_LIBS, './tracker/btc_tape.js', './tracker/flow_engine.js', './tracker/flow_zones.js']);
    }
    if (parent === 'ops' && subId === 'launcher') ensureIframe('launcher-frame');
    if (parent === 'universe' && subId === 'factors') {
      await loadScript('./tracker/universe_factors_tab.js');
      if (window.UniverseFactors) window.UniverseFactors.show();
    } else if (parent === 'universe' && subId === 'betas') {
      await loadScriptsSeq([...CHART_LIBS, './tracker/rates_risk_tab.js']);
      if (window.RatesRisk) window.RatesRisk.show('factors');
    } else if (parent === 'universe' && subId !== 'metrics') {
      await loadScriptsSeq([...CHART_LIBS, './tracker/universe_analytics_tab.js']);
      if (window.UniverseAnalytics) window.UniverseAnalytics.show(subId);
    }
    if (parent === 'coverage' && subId === 'scorecard') {
      await loadScript('./tracker/coverage_scorecard.js');
      if (window.CoverageScorecard) window.CoverageScorecard.show();
    }
    if (parent === 'risk') {
      await loadScriptsSeq([...CHART_LIBS, './tracker/rates_risk_tab.js']);
      if (window.RatesRisk) window.RatesRisk.show(subId);
    }
    if (parent === 'coverage' && subId === 'undercovered' && !STATE.undercovered) {
      STATE.undercovered = await getJSON('./data/undercovered/history.json');
      renderUndercovered();
    }
  }
  window.EDNav = { showTab, GROUPS, TOP_TABS };

  $$('.ptab').forEach((b) => b.addEventListener('click', () => {
    const sheet = $('#ptab-more');
    if (sheet.contains(b) && sheet.matches(':popover-open')) sheet.hidePopover();
    showTab(b.dataset.tab);
    // a new section starts at its top, with the slim header above it
    const top = $('.workspace').offsetTop - parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--bar-slim'));
    if (scrollY > top) scrollTo(0, top);
  }));
  $$('.stab').forEach((b) => b.addEventListener('click', () => showSub(b.dataset.parent, b.dataset.sub)));
  $$('[data-jump]').forEach((b) => b.addEventListener('click', () => showTab(b.dataset.jump, b.dataset.sub)));

  function openInTabula(key, ratioGold) {
    const slug = String(key).replace(/^S_/, '').replace(/:/g, '_').toLowerCase();
    const hash = '#' + slug + (ratioGold ? '-gold-monthly' : '-weekly');
    showTab('markets', 'tabula');
    const f = ensureIframe('tabula-frame');
    if (f) f.src = './tabula/' + hash;
    $('#tabula-popout').href = './tabula/' + hash;
  }

  $('#tabula-jump-btn').addEventListener('click', () => {
    const raw = ($('#tabula-jump-input').value || '').trim();
    if (raw) openInTabula(raw, false);
  });
  $('#tabula-jump-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') $('#tabula-jump-btn').click();
  });

  // ---------------- Formatters ----------------
  const fmtNum = (v, d = 2) => (v == null || !isFinite(v) ? '—' : Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d }));
  const fmtPct = (v) => {
    if (v == null || !isFinite(v)) return '<span class="muted">—</span>';
    const cls = v >= 0 ? 'ok' : 'bad';
    return `<span class="${cls}">${v >= 0 ? '+' : ''}${Number(v).toFixed(2)}%</span>`;
  };
  const fmtBp = (v) => {
    if (v == null || !isFinite(v)) return '<span class="muted">—</span>';
    const cls = v >= 0 ? 'ok' : 'bad';
    return `<span class="${cls}">${v >= 0 ? '+' : ''}${Number(v).toFixed(1)} bp</span>`;
  };
  const fmtBytes = (b) => {
    if (b == null) return '—';
    return b >= 1048576 ? (b / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(b / 1024)) + ' KB';
  };
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // ---------------- Data Fetching ----------------
  async function getJSON(url) {
    try {
      const r = await fetch(url, { cache: 'no-cache' });
      return r.ok ? await r.json() : null;
    } catch (_) { return null; }
  }
  async function getText(url) {
    try {
      const r = await fetch(url, { cache: 'no-cache' });
      return r.ok ? await r.text() : '';
    } catch (_) { return ''; }
  }

  function seriesMap() {
    const base = (STATE.summary && STATE.summary.series) || {};
    const merged = { ...base };
    // Include latest prices for brief-generated tickers not present in Tabula Mercatuum
    const briefQ = (STATE.briefs && STATE.briefs.brief_quotes) || {};
    for (const [k, bq] of Object.entries(briefQ)) {
      if (!bq || bq.close == null) continue;
      if (!merged[k] || merged[k].close == null) {
        merged[k] = { ...bq };
      }
    }
    const liveQ = STATE.live && STATE.live.q;
    if (!liveQ) return merged;
    // A live quote may only replace an older bar: if the live job stops, the newer evening close must win.
    const liveIsLater = String(STATE.live.at || '') > String((STATE.summary && STATE.summary.updated_at) || '');
    const isFresh = (q, s) => q[0] > (s.date || '') || (q[0] === s.date && liveIsLater);
    for (const [k, q] of Object.entries(liveQ)) {
      if (merged[k] && q && q[4] != null && q[5] && isFresh(q, merged[k])) {
        merged[k] = {
          ...merged[k],
          close: q[4],
          chg_pct: ((q[4] / q[5]) - 1) * 100,
          chg_bp: (q[4] - q[5]) * 100,
          live: true,
        };
      }
    }
    return merged;
  }

  function categoryOf(key, s) {
    if (s.rate) return 'rates';
    if (['WTI', 'BRENT', 'WCS', 'GOLD', 'SILVER', 'PALLADIUM'].includes(key)) return 'commodities';
    if (['SPX', 'DJI', 'RUT', 'DXY', 'EURUSD', 'USDJPY', 'GBPUSD', 'USDCAD'].includes(key)) return 'macro';
    if (s.group === 'Queue') return 'queue';
    return 'coverage';
  }

  // ---------------- Desk Stock Lookup & News Retrieval Link ----------------
  function deskStockMap() {
    const m = new Map();
    ((STATE.stocks && STATE.stocks.stocks) || []).forEach((s) => m.set(String(s.ticker).toUpperCase(), s));
    (Array.isArray(STATE.coverage) ? STATE.coverage : []).forEach((r) => {
      const tk = String(r.ticker || '').toUpperCase();
      if (tk) m.set(tk, { ...(m.get(tk) || {}), ...r, ticker: tk });
    });
    return m;
  }

  function retrieveStockNews(ticker) {
    const tk = String(ticker || '').trim().toUpperCase();
    if (!tk) return;
    STATE.selectedNewsTicker = tk;
    $('#wire-search').value = tk;
    showTab('coverage', 'wire');
    renderWireAndDevs();
    const panel = $('#stock-news-retrieval-panel');
    if (panel) panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function preparedBriefMap() {
    const m = new Map();
    const files = (STATE.briefs && STATE.briefs.files) || [];
    for (const f of files) {
      if (!f || !f.ticker) continue;
      const tk = String(f.ticker).toUpperCase();
      const prev = m.get(tk);
      if (!prev || String(f.href || '').endsWith('.html')) m.set(tk, f);
    }
    return m;
  }

  function getUnifiedWire() {
    const merged = [];
    const seen = new Set();
    const add = (r) => {
      if (!r || !r.text) return;
      const key = String(r.url || r.text.slice(0, 90)).trim().toLowerCase();
      if (seen.has(key)) return;
      seen.add(key);
      merged.push(r);
    };
    if (Array.isArray(STATE.feed)) {
      for (const r of STATE.feed) add(r);
    }
    const finItems = (STATE.finceptNews && Array.isArray(STATE.finceptNews.items)) ? STATE.finceptNews.items : [];
    for (const it of finItems) {
      if (!it || !it.title) continue;
      const tks = [...new Set([it.ticker, ...(it.tickers || [])].filter(Boolean).map((x) => String(x).toUpperCase()))];
      const src = String(it.source || 'Fincept');
      const tier = /reuters/i.test(src) ? 'Reuters' : (/pr newswire|business wire|globe|bloomberg|wsj|associated press/i.test(src) ? 'Newswire' : 'Fincept');
      add({
        ts: it.published || '',
        tier,
        source: src,
        tickers: tks,
        text: it.title,
        summary: it.summary || '',
        why: `${src} (Fincept)`,
        url: it.url || '',
      });
    }
    merged.sort((a, b) => String(b.ts || '').localeCompare(String(a.ts || '')));
    return merged;
  }

  function renderStockNewsRetrievalPanel() {
    const panel = $('#stock-news-retrieval-panel');
    if (!panel) return;
    const tk = STATE.selectedNewsTicker;
    if (!tk) {
      panel.hidden = true;
      panel.innerHTML = '';
      return;
    }
    const dm = deskStockMap();
    const meta = dm.get(tk) || { ticker: tk, name: tk, group: 'Desk' };
    const briefHit = preparedBriefMap().get(tk);
    const bridge = window.EnergyDeskBreveBridge
      ? window.EnergyDeskBreveBridge.buildStockNewsActions(tk, meta)
      : null;
    const matchingFeed = getUnifiedWire().filter((r) =>
      (r.tickers || []).some((x) => String(x).toUpperCase() === tk) ||
      new RegExp(`\\b${tk.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'i').test(String(r.text || '') + ' ' + String(r.summary || ''))
    );
    const matchingDevs = (Array.isArray(STATE.devs) ? STATE.devs : []).filter((d) =>
      String(d.ticker || '').toUpperCase() === tk
    );

    panel.hidden = false;
    panel.innerHTML = `
      <div class="card-head">
        <h2>✠ Desk Stock News &amp; Brief Retrieval: ${esc(tk)} <span class="pill ok">${esc(meta.group || 'Desk')}</span></h2>
        <button type="button" class="btn-sm" id="clear-stock-news-filter">Show All Wire</button>
      </div>
      <p class="muted"><b>${esc(meta.name || tk)}</b> · Found <b>${matchingFeed.length}</b> wire/Fincept item(s) and <b>${matchingDevs.length}</b> development log entry/entries.</p>
      <div class="controls" style="margin:0">
        ${briefHit ? `<a class="btn-primary" href="${esc(briefHit.href)}" target="_blank" rel="noopener">Open Mensura Brief ↗</a>` : `<button type="button" class="btn-primary" data-build-brief="${esc(tk)}">+ Build Brief</button>`}
        <button type="button" class="btn-ghost" id="copy-stock-news-prompt">Copy Retrieval Prompt</button>
        <button type="button" class="btn-sm" data-open-tabula="${esc('S_' + tk.replace(/:/g, '_'))}">Tabula Chart</button>
      </div>
      <p class="muted" id="stock-news-prompt-preview"><code>${esc(bridge ? bridge.promptText : '')}</code></p>
    `;

    $('#clear-stock-news-filter').addEventListener('click', () => {
      STATE.selectedNewsTicker = null;
      $('#wire-search').value = '';
      renderWireAndDevs();
    });

    const copyBtn = $('#copy-stock-news-prompt');
    if (copyBtn && bridge) {
      copyBtn.addEventListener('click', async () => {
        try {
          await navigator.clipboard.writeText(bridge.promptText);
          copyBtn.textContent = 'Copied Prompt ✓';
        } catch (_) {
          copyBtn.textContent = 'See Prompt Below';
        }
      });
    }
    panel.querySelectorAll('[data-open-tabula]').forEach((b) =>
      b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false))
    );
  }

  // ---------------- Undercovered CSV Uploader, Archive & Trend Analysis ----------------
  const UC_KEY = 'energy_desk_uc_uploads_v1';
  const UC_GH_TOKEN_KEY = 'energy_desk_gh_pat_v1';
  const UC_ALIAS = { HLX: 'HOS', ARX: 'AETUF', 'ARX:CA': 'AETUF', AE: 'AMPY' };
  const UC_ENERGY = /energy|oil|gas|petrol|refin|pipeline|midstream|drilling|coal|uranium|tanker|lng\b/i;

  function parseCSV(text) {
    const clean = text.replace(/^\uFEFF/, '');
    const first = clean.split(/\r?\n/, 1)[0] || '';
    const sep = (first.match(/\t/g) || []).length > (first.match(/,/g) || []).length ? '\t'
      : (first.match(/;/g) || []).length > (first.match(/,/g) || []).length ? ';' : ',';
    const out = [];
    let row = [], cur = '', q = false;
    for (let i = 0; i < clean.length; i++) {
      const c = clean[i];
      if (q) {
        if (c === '"') {
          if (clean[i + 1] === '"') { cur += '"'; i++; } else q = false;
        } else cur += c;
      } else if (c === '"') {
        q = true;
      } else if (c === sep) {
        row.push(cur); cur = '';
      } else if (c === '\n' || c === '\r') {
        if (c === '\r' && clean[i + 1] === '\n') i++;
        row.push(cur); cur = '';
        if (row.some((x) => x.trim() !== '')) out.push(row);
        row = [];
      } else cur += c;
    }
    row.push(cur);
    if (row.some((x) => x.trim() !== '')) out.push(row);
    return out;
  }

  function findCol(heads, tests) {
    for (const re of tests) {
      const i = heads.findIndex((h) => re.test(h));
      if (i >= 0) return i;
    }
    return -1;
  }

  function pad2(n) { return String(n).padStart(2, '0'); }

  function localTodayIso() {
    const d = new Date();
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
  }

  function listDateFromName(name) {
    const s = String(name || '');
    // YYYY-MM-DD
    let m = s.match(/(20\d{2})[-_.](\d{1,2})[-_.](\d{1,2})/);
    if (m) return `${m[1]}-${pad2(m[2])}-${pad2(m[3])}`;
    // MM-DD-YYYY
    m = s.match(/(?<!\d)(\d{1,2})[-_.](\d{1,2})[-_.](20\d{2})(?!\d)/);
    if (m && Number(m[1]) <= 12 && Number(m[2]) <= 31) return `${m[3]}-${pad2(m[1])}-${pad2(m[2])}`;
    // YY-MM-DD or MM-DD-YY
    m = s.match(/(?<!\d)(\d{1,2})[-_.](\d{1,2})[-_.](\d{2})(?!\d)/);
    if (m) {
      const a = Number(m[1]), b = Number(m[2]), c = Number(m[3]);
      if (a >= 20 && b <= 12 && c <= 31) return `20${pad2(a)}-${pad2(b)}-${pad2(c)}`;
      if (c >= 20 && a <= 12 && b <= 31) return `20${pad2(c)}-${pad2(a)}-${pad2(b)}`;
    }
    return localTodayIso();
  }

  function parseUndercoveredCSV(fileName, text, overrideDate) {
    const grid = parseCSV(text);
    if (grid.length < 2) return null;
    const heads = grid[0].map((h) => h.trim());
    const c = {
      ticker: findCol(heads, [/^(ticker|symbol)$/i, /ticker|symbol/i]),
      name: findCol(heads, [/^(company|name|company name)$/i, /company|name/i]),
      sector: findCol(heads, [/sector/i]),
      industry: findCol(heads, [/industry/i]),
      pay: findCol(heads, [/current payment/i, /payment|payout|pay\b|rate/i]),
      last: findCol(heads, [/last.*(cover|article|publish)/i, /cover.*date|date.*cover/i, /date/i]),
      pv: findCol(heads, [/page ?views?|\bpvs?\b/i, /views/i]),
      pending: findCol(heads, [/pending/i]),
    };
    if (c.ticker < 0) return { error: `No Ticker/Symbol column found in ${fileName}.` };

    const get = (r, i) => (i >= 0 && r[i] != null ? r[i].trim() : '');
    const seen = new Set();
    const rows = [];
    for (const r of grid.slice(1)) {
      const tk = get(r, c.ticker).toUpperCase();
      if (!tk || seen.has(tk)) continue;
      seen.add(tk);
      const payTxt = get(r, c.pay);
      const pm = payTxt.replace(/,/g, '').match(/\d+(\.\d+)?/);
      const pvRaw = get(r, c.pv).replace(/,/g, '');
      const lastTxt = get(r, c.last);
      const t = Date.parse(lastTxt);
      rows.push({
        ticker: tk,
        name: get(r, c.name),
        sector: get(r, c.sector),
        industry: get(r, c.industry),
        pay: pm ? Number(pm[0]) : null,
        payTxt,
        lastTxt,
        lastTs: isNaN(t) ? null : t,
        pv: pvRaw !== '' && !isNaN(Number(pvRaw)) ? Number(pvRaw) : null,
        pending: /^(true|yes|1)$/i.test(get(r, c.pending)),
      });
    }

    const dt = (overrideDate && /^\d{4}-\d{2}-\d{2}$/.test(overrideDate)) ? overrideDate : listDateFromName(fileName);
    return {
      file: fileName,
      date: dt,
      source: 'local',
      uploadedAt: new Date().toISOString(),
      rows,
      hasSector: c.sector >= 0 || c.industry >= 0,
    };
  }

  function loadUcLocal() {
    try {
      const raw = localStorage.getItem(UC_KEY);
      if (raw) {
        const arr = JSON.parse(raw) || [];
        STATE.ucLocal = arr.filter((x) => x && x.date && Array.isArray(x.rows)).map((x) => ({
          ...x,
          source: x.source || 'local',
        }));
      }
    } catch (_) { STATE.ucLocal = []; }
  }

  function removeUcLocal(gone, label) {
    const removed = STATE.ucLocal.filter(gone);
    if (!removed.length) return;
    STATE.ucLocal = STATE.ucLocal.filter((x) => !gone(x));
    saveUcLocal();
    renderUndercovered();
    edUndo(label, () => {
      // a list uploaded for the same date meanwhile is newer, so it stays
      const have = new Set(STATE.ucLocal.map((x) => x.date));
      STATE.ucLocal.push(...removed.filter((x) => !have.has(x.date)));
      saveUcLocal();
      renderUndercovered();
    });
  }

  function saveUcLocal() {
    try {
      STATE.ucLocal.sort((a, b) => a.date.localeCompare(b.date));
      localStorage.setItem(UC_KEY, JSON.stringify(STATE.ucLocal));
    } catch (err) {
      const sum = $('#uc-summary');
      if (sum) sum.textContent = 'Browser storage is full — export Archive JSON or push older CSVs to GitHub Archive to free space.';
    }
  }

  function isRowEnergyOrCovered(r, hasSector, covM) {
    const canon = UC_ALIAS[r.ticker] || r.ticker;
    const cov = covM.get(r.ticker) || covM.get(canon) || null;
    const isEnergy = !hasSector || UC_ENERGY.test((r.sector || '') + ' ' + (r.industry || ''));
    return { cov, isEnergy };
  }

  function getMergedArchive() {
    const byDate = new Map();
    const ghSnaps = (STATE.undercovered && Array.isArray(STATE.undercovered.snapshots)) ? STATE.undercovered.snapshots : [];
    for (const s of ghSnaps) {
      if (!s || !s.date) continue;
      const rows = (s.rows || []).map((r) => ({
        ...r,
        lastTs: r.lastTs != null ? r.lastTs : (r.lastTxt ? (isNaN(Date.parse(r.lastTxt)) ? null : Date.parse(r.lastTxt)) : null),
      }));
      byDate.set(s.date, {
        date: s.date,
        file: s.file || `undercovered-stocks-${s.date}.csv`,
        source: 'github',
        hasSector: s.hasSector !== false,
        totalRows: s.total_rows != null ? s.total_rows : rows.length,
        rows,
      });
    }
    for (const s of (STATE.ucLocal || [])) {
      if (!s || !s.date) continue;
      const existing = byDate.get(s.date);
      byDate.set(s.date, {
        date: s.date,
        file: s.file || `undercovered-stocks-${s.date}.csv`,
        source: existing ? 'both' : 'local',
        hasSector: s.hasSector !== false,
        totalRows: s.rows.length,
        rows: s.rows,
      });
    }
    return [...byDate.values()].sort((a, b) => a.date.localeCompare(b.date));
  }

  function computeArchiveAnalytics(archive, covM) {
    const enriched = [];
    const tickerMap = new Map();
    let prevSet = null;
    let prevPay = new Map();

    for (const snap of archive) {
      const energyRows = snap.rows.filter((r) => {
        const { cov, isEnergy } = isRowEnergyOrCovered(r, snap.hasSector, covM);
        return isEnergy || Boolean(cov);
      });
      const pays = energyRows.map((r) => r.pay).filter((v) => v != null && isFinite(v));
      const avgPay = pays.length ? pays.reduce((a, b) => a + b, 0) / pays.length : null;
      const maxPay = pays.length ? Math.max(...pays) : null;

      const curSet = new Set(energyRows.map((r) => r.ticker));
      const curPay = new Map(energyRows.map((r) => [r.ticker, r.pay]));
      const newEntrants = prevSet ? [...curSet].filter((t) => !prevSet.has(t)).sort() : [];
      const dropped = prevSet ? [...prevSet].filter((t) => !curSet.has(t)).sort() : [];
      const payMoves = [];
      if (prevSet) {
        for (const t of curSet) {
          if (!prevSet.has(t)) continue;
          const p0 = prevPay.get(t), p1 = curPay.get(t);
          if (p0 != null && p1 != null && Math.abs(p1 - p0) >= 0.01) {
            payMoves.push({ ticker: t, from: p0, to: p1, delta: Number((p1 - p0).toFixed(2)) });
          }
        }
        payMoves.sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta));
      }

      enriched.push({
        ...snap,
        energyCount: energyRows.length,
        avgPay,
        maxPay,
        newEntrants,
        dropped,
        payMoves,
      });

      for (const r of energyRows) {
        let th = tickerMap.get(r.ticker);
        if (!th) {
          th = {
            ticker: r.ticker,
            name: r.name,
            sector: r.sector,
            industry: r.industry,
            appearances: 0,
            firstSeen: snap.date,
            lastSeen: snap.date,
            dates: new Set(),
            firstPay: null,
            latestPay: null,
            latestPv: null,
            pending: r.pending,
          };
          tickerMap.set(r.ticker, th);
        }
        th.appearances += 1;
        th.lastSeen = snap.date;
        th.dates.add(snap.date);
        if (r.name) th.name = r.name;
        if (r.industry) th.industry = r.industry;
        if (r.pay != null) {
          if (th.firstPay == null) th.firstPay = r.pay;
          th.latestPay = r.pay;
        }
        if (r.pv != null) th.latestPv = r.pv;
        th.pending = r.pending;
      }

      prevSet = curSet;
      prevPay = curPay;
    }

    const dates = enriched.map((s) => s.date);
    const latestDate = dates.length ? dates[dates.length - 1] : null;
    const trends = [...tickerMap.values()].map((th) => {
      let streak = 0;
      for (let i = dates.length - 1; i >= 0; i--) {
        if (th.dates.has(dates[i])) streak++;
        else break;
      }
      const canon = UC_ALIAS[th.ticker] || th.ticker;
      const cov = covM.get(th.ticker) || covM.get(canon) || null;
      return {
        ...th,
        cov,
        active: th.lastSeen === latestDate,
        streak,
        payDelta: (th.latestPay != null && th.firstPay != null) ? Number((th.latestPay - th.firstPay).toFixed(2)) : null,
      };
    }).sort((a, b) =>
      (b.active ? 1 : 0) - (a.active ? 1 : 0) ||
      b.appearances - a.appearances ||
      (b.latestPay ?? -1) - (a.latestPay ?? -1) ||
      (b.latestPv ?? -1) - (a.latestPv ?? -1)
    );

    return { enriched, trends };
  }

  function renderUcTrendSvg(enriched) {
    if (!enriched.length) return '';
    if (enriched.length === 1) {
      const s = enriched[0];
      return `<div class="uc-trend-svg"><p class="muted" style="margin:2px 0">Baseline archived for <b>${esc(s.date)}</b> (${s.energyCount} energy stocks${s.avgPay != null ? ', avg payment $' + s.avgPay.toFixed(0) : ''}). Post 1 or more older CSVs in <b>+ Post Historical List</b> above to plot multi-date count, payout, entrant, and dropout trends.</p></div>`;
    }
    const W = 720, H = 188, PL = 46, PR = 52, PT = 24, PB = 28;
    const pw = W - PL - PR, ph = H - PT - PB;
    const n = enriched.length;
    const fx = (i) => PL + (i / Math.max(1, n - 1)) * pw;

    const counts = enriched.map((s) => s.energyCount);
    const cMin = Math.max(0, Math.min(...counts) - 2);
    const cMax = Math.max(...counts) + 2;
    const fyC = (v) => PT + (1 - (v - cMin) / Math.max(1, cMax - cMin)) * ph;

    const pays = enriched.map((s) => s.avgPay).filter((v) => v != null);
    const hasPay = pays.length >= 2;
    const pMin = hasPay ? Math.max(0, Math.min(...pays) - 5) : 0;
    const pMax = hasPay ? Math.max(...pays) + 5 : 100;
    const fyP = (v) => PT + (1 - (v - pMin) / Math.max(1, pMax - pMin)) * ph;

    const cPoly = enriched.map((s, i) => `${fx(i).toFixed(1)},${fyC(s.energyCount).toFixed(1)}`).join(' ');
    const pPoly = hasPay ? enriched.map((s, i) => s.avgPay != null ? `${fx(i).toFixed(1)},${fyP(s.avgPay).toFixed(1)}` : null).filter(Boolean).join(' ') : '';

    const grid = [0, 0.5, 1].map((t) => {
      const y = PT + (1 - t) * ph;
      const cv = Math.round(cMin + t * (cMax - cMin));
      const pv = hasPay ? Math.round(pMin + t * (pMax - pMin)) : null;
      return `<line x1="${PL}" y1="${y.toFixed(1)}" x2="${W - PR}" y2="${y.toFixed(1)}" stroke="var(--line)" stroke-dasharray="2 3"/>
        <text x="${PL - 6}" y="${(y + 3).toFixed(1)}" text-anchor="end" font-size="9" fill="var(--accent)">${cv}</text>
        ${pv != null ? `<text x="${W - PR + 6}" y="${(y + 3).toFixed(1)}" text-anchor="start" font-size="9" fill="var(--gilt)">$${pv}</text>` : ''}`;
    }).join('');

    const dots = enriched.map((s, i) => {
      const x = fx(i).toFixed(1);
      const yc = fyC(s.energyCount).toFixed(1);
      const yp = (hasPay && s.avgPay != null) ? fyP(s.avgPay).toFixed(1) : null;
      const tip = `${s.date}: ${s.energyCount} energy${s.avgPay != null ? ', avg $' + s.avgPay.toFixed(1) : ''}`;
      return `<circle cx="${x}" cy="${yc}" r="3.4" fill="var(--accent)"><title>${esc(tip)}</title></circle>
        ${yp ? `<circle cx="${x}" cy="${yp}" r="3" fill="var(--gilt)"><title>${esc(tip)}</title></circle>` : ''}`;
    }).join('');

    const tickIdx = n <= 6 ? [...Array(n).keys()] : [0, Math.floor((n - 1) / 3), Math.floor((2 * (n - 1)) / 3), n - 1];
    const ticks = [...new Set(tickIdx)].map((i) =>
      `<text x="${fx(i).toFixed(1)}" y="${H - 7}" text-anchor="middle" font-size="9" fill="var(--muted)">${esc(enriched[i].date)}</text>`
    ).join('');

    return `<div class="uc-trend-svg">
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Undercovered energy count and average payment trend">
        <text x="${PL}" y="14" font-size="10.5" font-weight="600" fill="var(--accent)">Energy Candidates Trend (${enriched[0].date} → ${enriched[n - 1].date})</text>
        <text x="${W - PR}" y="14" text-anchor="end" font-size="9.2" fill="var(--muted)">Solid Crimson: Energy Count · Dashed Gold: Avg Payment ($)</text>
        ${grid}
        <polyline fill="none" stroke="var(--accent)" stroke-width="2" points="${cPoly}"/>
        ${hasPay ? `<polyline fill="none" stroke="var(--gilt)" stroke-width="1.6" stroke-dasharray="4 3" points="${pPoly}"/>` : ''}
        ${dots}
        <line x1="${PL}" y1="${PT + ph}" x2="${W - PR}" y2="${PT + ph}" stroke="var(--rule)" stroke-width="0.9"/>
        ${ticks}
      </svg>
    </div>`;
  }

  function toStandardCsv(snap) {
    const q = (v) => {
      const s = v == null ? '' : String(v);
      return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    };
    const header = ['Ticker', 'Company', 'Sector', 'Industry', 'Current Payment', 'Last Covered', 'Page Views', 'Pending Review'];
    const lines = [header.join(',')];
    for (const r of snap.rows) {
      lines.push([
        r.ticker, r.name || '', r.sector || '', r.industry || '',
        r.pay != null ? r.pay : (r.payTxt || ''), r.lastTxt || '',
        r.pv != null ? r.pv : '', r.pending ? 'Yes' : 'No',
      ].map(q).join(','));
    }
    return lines.join('\n') + '\n';
  }

  function downloadBlob(blob, filename) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 15000);
  }

  async function pushSnapshotToGitHub(snap) {
    const token = localStorage.getItem(UC_GH_TOKEN_KEY) || '';
    const statusEl = $('#uc-gh-status');
    const stdName = `undercovered-stocks-${snap.date}.csv`;
    const csvText = toStandardCsv(snap);
    if (!token) {
      downloadBlob(new Blob([csvText], { type: 'text/csv;charset=utf-8' }), stdName);
      window.open('https://github.com/dmic7995/energy-desk/upload/main/data/undercovered/raw', '_blank', 'noopener');
      if (statusEl) statusEl.textContent = `Downloaded ${stdName} & opened GitHub upload page (or save a PAT above for 1-click push).`;
      return false;
    }
    const apiUrl = `https://api.github.com/repos/dmic7995/energy-desk/contents/data/undercovered/raw/${encodeURIComponent(stdName)}`;
    const hdrs = { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json', 'Content-Type': 'application/json' };
    try {
      if (statusEl) statusEl.textContent = `Pushing ${stdName} to GitHub…`;
      let sha = null;
      const chk = await fetch(apiUrl, { headers: hdrs });
      if (chk.ok) {
        const j = await chk.json();
        sha = j.sha || null;
      }
      const bytes = new TextEncoder().encode(csvText);
      let bin = '';
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      const content = btoa(bin);
      const body = { message: `data(undercovered): archive ${stdName}`, content, branch: 'main' };
      if (sha) body.sha = sha;
      const put = await fetch(apiUrl, { method: 'PUT', headers: hdrs, body: JSON.stringify(body) });
      if (!put.ok) {
        const err = await put.text();
        throw new Error(`HTTP ${put.status}: ${err.slice(0, 140)}`);
      }
      if (statusEl) statusEl.textContent = `Committed ${stdName} to GitHub! W9 Screener & Pages will auto-update in ~1 min.`;
      return true;
    } catch (err) {
      if (statusEl) statusEl.textContent = `GitHub push failed: ${err.message}`;
      return false;
    }
  }

  async function handleUcFiles(fileList, overrideDate) {
    const files = [...(fileList || [])].filter(Boolean);
    if (!files.length) return;
    const errors = [];
    const added = [];
    for (const f of files) {
      const txt = await f.text();
      const parsed = parseUndercoveredCSV(f.name, txt, files.length === 1 ? overrideDate : null);
      if (!parsed || parsed.error) {
        errors.push((parsed && parsed.error) || `${f.name}: empty CSV`);
        continue;
      }
      STATE.ucLocal = STATE.ucLocal.filter((x) => x.date !== parsed.date);
      STATE.ucLocal.push(parsed);
      added.push(`${parsed.date} (${parsed.rows.length} rows)`);
    }
    saveUcLocal();
    if (added.length && $('#uc-snap-select')) {
      $('#uc-snap-select').value = files.length === 1 && overrideDate ? overrideDate : 'latest';
    }
    renderUndercovered();
    if (errors.length) $('#uc-summary').textContent = errors.join(' · ');
    else if (added.length && $('#uc-hist-msg')) $('#uc-hist-msg').textContent = `Archived: ${added.join(', ')}`;
  }

  /* ---------- full lists: every sector, parsed from the archived raw CSV on demand ---------- */
  const UC_FULL = new Map();      // date -> rows (all sectors)
  const UC_FULL_PENDING = new Map();
  const UC_NO_SECTOR = '(No sector listed)';
  function fullRowsFor(snap) {
    if (!snap) return null;
    if (snap.source !== 'github') return snap.rows;            // local uploads already hold every row
    if (UC_FULL.has(snap.date)) return UC_FULL.get(snap.date);
    if (!UC_FULL_PENDING.has(snap.date)) {
      UC_FULL_PENDING.set(snap.date, fetch('./data/undercovered/raw/' + encodeURIComponent(snap.file), { cache: 'no-cache' })
        .then((r) => (r.ok ? r.text() : Promise.reject(new Error('HTTP ' + r.status))))
        .then((txt) => { const p = parseUndercoveredCSV(snap.file, txt, snap.date); UC_FULL.set(snap.date, p && p.rows ? p.rows : snap.rows); })
        .catch(() => { UC_FULL.set(snap.date, snap.rows); })
        .finally(() => { UC_FULL_PENDING.delete(snap.date); renderUndercovered(); }));
    }
    return null;
  }
  const sectorOf = (r) => (r.sector && r.sector.trim()) || UC_NO_SECTOR;
  function fillSectorControls(rows, loading) {
    const sel = $('#uc-scope'); const ind = $('#uc-industry'); if (!sel) return;
    const prev = sel.value; const prevInd = ind ? ind.value : '';
    const counts = new Map(); (rows || []).forEach((r) => counts.set(sectorOf(r), (counts.get(sectorOf(r)) || 0) + 1));
    const secs = [...counts.keys()].sort((a, b) => (a === UC_NO_SECTOR) - (b === UC_NO_SECTOR) || a.localeCompare(b));
    const opt = (v, t) => `<option value="${esc(v)}">${esc(t)}</option>`;
    let html = opt('energy', 'Energy & Covered Only') + opt('all', 'All Sectors' + (rows ? ` (${rows.length})` : ''));
    if (secs.length) html += '<optgroup label="GICS sector">' + secs.map((x) => opt('sec:' + x, `${x} (${counts.get(x)})`)).join('') + '</optgroup>';
    else if (loading) html += '<optgroup label="GICS sector"><option disabled>Loading every sector…</option></optgroup>';
    sel.innerHTML = html;
    sel.value = [...sel.options].some((o) => o.value === prev) ? prev : (prev.startsWith('sec:') ? prev : 'energy');
    if (prev.startsWith('sec:') && sel.value !== prev) { sel.insertAdjacentHTML('beforeend', opt(prev, prev.slice(4) + ' (0)')); sel.value = prev; }
    if (!ind) return;
    const sec = sel.value.startsWith('sec:') ? sel.value.slice(4) : null;
    ind.hidden = !sec;
    if (!sec) { ind.value = ''; return; }
    const ic = new Map(); (rows || []).filter((r) => sectorOf(r) === sec).forEach((r) => { const k = r.industry || '(No industry listed)'; ic.set(k, (ic.get(k) || 0) + 1); });
    ind.innerHTML = opt('', `All industries in ${sec}`) + [...ic.keys()].sort().map((k) => opt(k, `${k} (${ic.get(k)})`)).join('');
    ind.value = [...ind.options].some((o) => o.value === prevInd) ? prevInd : '';
  }

  const UC_MIN_PAYOUT = 65; // optional screen: current Seeking Alpha payment of at least $65
  function renderUndercovered() {
    const covM = deskStockMap();
    const wrap = $('#uc-table-wrap');
    const summary = $('#uc-summary');
    const clearBtn = $('#uc-clear');
    const expBtn = $('#uc-export-json');
    const expCsvBtn = $('#uc-export-csv');
    const snapSel = $('#uc-snap-select');

    const archive = getMergedArchive();
    const { enriched, trends } = computeArchiveAnalytics(archive, covM);

    // Populate snapshot selector while preserving current choice
    const prevChoice = snapSel ? snapSel.value : 'latest';
    if (snapSel) {
      const opts = ['<option value="latest">Latest Snapshot</option>'];
      if (enriched.length > 1) opts.push(`<option value="all">All Archived Lists (${enriched.length} dates compiled)</option>`);
      for (const s of [...enriched].reverse()) {
        const tag = s.source === 'both' ? 'GH+Local' : (s.source === 'github' ? 'GitHub' : 'Local');
        opts.push(`<option value="${esc(s.date)}">${esc(s.date)} · ${s.energyCount} energy (${tag})</option>`);
      }
      snapSel.innerHTML = opts.join('');
      if ([...snapSel.options].some((o) => o.value === prevChoice)) snapSel.value = prevChoice;
    }

    const choice = snapSel ? snapSel.value : 'latest';
    let activeSnap = null;
    let displayRows = [];
    let hasSector = true;
    let activeLabel = '';

    if (enriched.length) {
      if (choice === 'all') {
        const byTk = new Map();
        for (const s of enriched) {
          for (const r of s.rows) byTk.set(r.ticker, { ...r, _listDate: s.date });
        }
        displayRows = [...byTk.values()];
        hasSector = enriched.some((s) => s.hasSector);
        activeLabel = `All ${enriched.length} archived lists (${enriched[0].date} → ${enriched[enriched.length - 1].date})`;
      } else {
        activeSnap = choice === 'latest'
          ? enriched[enriched.length - 1]
          : (enriched.find((s) => s.date === choice) || enriched[enriched.length - 1]);
        displayRows = activeSnap.rows;
        hasSector = activeSnap.hasSector;
        activeLabel = `${activeSnap.file} (${activeSnap.date})`;
      }

      let scope = $('#uc-scope').value;
      let ucLoading = false;
      if (scope !== 'energy') {
        const snaps = choice === 'all' ? enriched : [activeSnap];
        const full = snaps.map(fullRowsFor);
        if (full.every(Boolean)) {
          if (choice === 'all') {
            const byTk = new Map();
            snaps.forEach((s, i) => full[i].forEach((r) => byTk.set(r.ticker, { ...r, _listDate: s.date })));
            displayRows = [...byTk.values()];
          } else displayRows = full[0];
        } else ucLoading = true;
      }
      const optSnap = activeSnap || enriched[enriched.length - 1];
      const optRows = scope === 'energy' ? fullRowsFor(optSnap) : (ucLoading ? null : displayRows); // energy view: list sectors from the chosen (or latest) list
      fillSectorControls(optRows, ucLoading || !optRows);
      scope = $('#uc-scope').value;
      const indF = scope.startsWith('sec:') && $('#uc-industry') ? $('#uc-industry').value : '';
      const covF = $('#uc-cov').value;
      const hidePend = $('#uc-hide-pending').checked;
      const hideExcl = $('#uc-hide-excl').checked;
      const minPay = $('#uc-min-pay') && $('#uc-min-pay').checked ? UC_MIN_PAYOUT : null;
      const q = ($('#uc-search').value || '').trim().toLowerCase();

      const filtered = displayRows.map((r) => {
        const canon = UC_ALIAS[r.ticker] || r.ticker;
        const { cov, isEnergy } = isRowEnergyOrCovered(r, hasSector, covM);
        const isExcl = STATE.exclusions.has(r.ticker) || STATE.exclusions.has(canon);
        return { r, cov, isEnergy, isExcl };
      }).filter(({ r, cov, isEnergy, isExcl }) => {
        if (scope === 'energy' && !isEnergy && !cov) return false;
        if (scope.startsWith('sec:') && sectorOf(r) !== scope.slice(4)) return false;
        if (indF && (r.industry || '(No industry listed)') !== indF) return false;
        if (covF === 'new' && cov) return false;
        if (covF === 'covered' && !cov) return false;
        if (hidePend && r.pending) return false;
        if (hideExcl && isExcl && !cov) return false;
        if (minPay != null && !(r.pay != null && r.pay >= minPay)) return false;
        if (q && !(r.ticker + ' ' + r.name + ' ' + r.industry + ' ' + r.sector).toLowerCase().includes(q)) return false;
        return true;
      });

      const trendApp = new Map(trends.map((t) => [t.ticker, t.appearances]));
      const tierOf = (cov) => {
        if (!cov) return 2;
        return String(cov.group || '').toLowerCase() === 'queue' ? 1 : 0;
      };
      filtered.sort((a, b) =>
        tierOf(a.cov) - tierOf(b.cov) ||
        (tierOf(a.cov) === 0 ? ((a.cov.priority_rank ?? 999) - (b.cov.priority_rank ?? 999) || String(a.cov.published || '9').localeCompare(String(b.cov.published || '9'))) : 0) ||
        (b.r.pay ?? -1) - (a.r.pay ?? -1) ||
        (a.r.lastTs ?? 0) - (b.r.lastTs ?? 0) ||
        (b.r.pv ?? -1) - (a.r.pv ?? -1) ||
        (trendApp.get(b.r.ticker) || 0) - (trendApp.get(a.r.ticker) || 0)
      );

      summary.textContent = ucLoading
        ? `Loading every sector from ${choice === 'all' ? 'all archived lists' : activeLabel}…`
        : `Archive holds ${enriched.length} dated list(s) · Screening ${activeLabel}${scope.startsWith('sec:') ? ' · ' + scope.slice(4) + (indF ? ' › ' + indF : '') : ''}${minPay != null ? ' · payout ≥ $' + minPay : ''}: ${filtered.length} of ${displayRows.length} stocks matched (ranked by Energy Desk priority cascade)${filtered.length > 400 ? ' · showing the first 400' : ''}.`;
      wrap.hidden = false;
      clearBtn.hidden = !STATE.ucLocal.length;
      expBtn.hidden = false;
      if (expCsvBtn) expCsvBtn.hidden = false;

      const briefM = preparedBriefMap();
      const tb = $('#uc-table tbody');
      tb.innerHTML = filtered.slice(0, 400).map(({ r, cov }, idx) => {
        const days = r.lastTs ? Math.round((Date.now() - r.lastTs) / 864e5) : null;
        const saStatus = r.pending
          ? '<span class="pill bad">Pending review</span>'
          : days == null
            ? '<span class="pill ok">Never covered</span>'
            : days <= 30
              ? `<span class="pill warn">${days}d ago</span>`
              : `<span class="pill ok">${days > 365 ? Math.floor(days / 365) + 'y' : days + 'd'} ago</span>`;
        const dashBadge = cov
          ? `<span class="pill ${String(cov.group || '').toLowerCase() === 'queue' ? 'warn' : 'ok'}">${esc(cov.group || cov.action || 'Covered')}</span>`
          : '<span class="pill">New</span>';
        const canonTk = cov ? cov.ticker : (UC_ALIAS[r.ticker] || r.ticker);
        const key = 'S_' + String(canonTk).replace(/:/g, '_');
        const briefHit = briefM.get(r.ticker) || briefM.get(canonTk);
        const issueUrl = `https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + r.ticker)}`;
        return `<tr>
          <td class="num muted">${idx + 1}</td>
          <td><button type="button" class="tk-btn" data-open-tabula="${esc(key)}">${esc(r.ticker)}</button></td>
          <td>${esc(r.name || (cov && cov.name) || '')}</td>
          <td>${dashBadge}</td>
          <td>${saStatus}</td>
          <td class="num">${r.pay != null ? '$' + r.pay : (r.payTxt || '—')}</td>
          <td>${esc(r.lastTxt || '—')}</td>
          <td class="num">${r.pv != null ? Number(r.pv).toLocaleString() : '—'}</td>
          <td>${esc(r.industry || r.sector || '—')}</td>
          <td>
            <button type="button" class="btn-sm" data-open-tabula="${esc(key)}">Chart</button>
            ${briefHit ? `<a class="btn-sm" href="${esc(briefHit.href)}" target="_blank" rel="noopener">Open Brief ↗</a>` : `<button type="button" class="btn-sm" data-build-brief="${esc(r.ticker)}">+ Build Brief</button>`}
          </td>
        </tr>`;
      }).join('') || '<tr><td colspan="10" class="muted">No stocks match the current filters.</td></tr>';

      tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
    } else {
      summary.textContent = 'No undercovered lists archived yet. Drop a Seeking Alpha CSV above or post a historical CSV to begin tracking trends.';
      wrap.hidden = true;
      clearBtn.hidden = true;
      expBtn.hidden = true;
      if (expCsvBtn) expCsvBtn.hidden = true;
    }

    // ---- Render Archive & Trend Analysis Card ----
    const badge = $('#uc-archive-badge');
    if (badge) badge.textContent = `${enriched.length} list${enriched.length === 1 ? '' : 's'} archived`;

    const latestS = enriched.length ? enriched[enriched.length - 1] : null;
    const prevS = enriched.length >= 2 ? enriched[enriched.length - 2] : null;
    const kpiBox = $('#uc-trend-kpis');
    if (kpiBox) {
      if (latestS) {
        const dCnt = prevS ? latestS.energyCount - prevS.energyCount : null;
        const dPay = (prevS && latestS.avgPay != null && prevS.avgPay != null) ? (latestS.avgPay - prevS.avgPay) : null;
        kpiBox.innerHTML = [
          { label: 'Archived Lists', val: enriched.length, sub: enriched.length > 1 ? `${enriched[0].date} → ${latestS.date}` : latestS.date },
          { label: 'Unique Energy Names', val: trends.length, sub: `${trends.filter((t) => t.active).length} active on latest list` },
          { label: 'Latest Energy Count', val: latestS.energyCount, sub: dCnt != null ? `${dCnt >= 0 ? '+' : ''}${dCnt} vs. ${prevS.date}` : 'Baseline snapshot' },
          { label: 'Latest Avg Payment', val: latestS.avgPay != null ? '$' + latestS.avgPay.toFixed(1) : '—', sub: dPay != null ? `${dPay >= 0 ? '+$' : '-$'}${Math.abs(dPay).toFixed(1)} vs. prior` : (latestS.maxPay != null ? `Max $${latestS.maxPay}` : '—') },
        ].map((k) => `<div class="kpi"><span class="k-label">${esc(k.label)}</span><span class="k-val">${esc(k.val)}</span><span class="k-sub">${esc(k.sub)}</span></div>`).join('');
      } else {
        kpiBox.innerHTML = '';
      }
    }

    const chartBox = $('#uc-trend-chart');
    if (chartBox) chartBox.innerHTML = renderUcTrendSvg(enriched);

    // Snapshot-over-snapshot diff panel
    const diffBox = $('#uc-diff-box');
    if (diffBox) {
      const targetS = (activeSnap && enriched.indexOf(activeSnap) > 0) ? activeSnap : (enriched.length >= 2 ? latestS : null);
      if (targetS && enriched.indexOf(targetS) > 0) {
        const priorD = enriched[enriched.indexOf(targetS) - 1].date;
        const mkPills = (arr, cls) => arr.length
          ? arr.slice(0, 30).map((t) => `<span class="pill ${cls}">${esc(t)}</span>`).join('')
          : '<span class="muted">None</span>';
        const movePills = targetS.payMoves.length
          ? targetS.payMoves.slice(0, 20).map((m) => `<span class="pill ${m.delta > 0 ? 'ok' : 'bad'}">${esc(m.ticker)} $${m.from}→$${m.to} (${m.delta > 0 ? '+' : ''}$${m.delta})</span>`).join('')
          : '<span class="muted">No payout changes</span>';
        diffBox.innerHTML = `<p class="muted" style="margin:6px 0 4px"><b>Snapshot Diff:</b> ${esc(priorD)} → <b>${esc(targetS.date)}</b></p>
          <div class="uc-diff-grid">
            <div class="uc-diff-panel"><h4>New Energy Entrants (${targetS.newEntrants.length})</h4><div class="uc-pills">${mkPills(targetS.newEntrants, 'ok')}</div></div>
            <div class="uc-diff-panel"><h4>Dropped / Covered (${targetS.dropped.length})</h4><div class="uc-pills">${mkPills(targetS.dropped, 'warn')}</div></div>
            <div class="uc-diff-panel"><h4>Payout Movers (${targetS.payMoves.length})</h4><div class="uc-pills">${movePills}</div></div>
          </div>`;
      } else {
        diffBox.innerHTML = '';
      }
    }

    // Chronological Archive Table
    const archTb = $('#uc-archive-table tbody');
    if (archTb) {
      archTb.innerHTML = [...enriched].reverse().map((s, revIdx) => {
        const origIdx = enriched.length - 1 - revIdx;
        const srcPill = s.source === 'both'
          ? '<span class="pill ok">GitHub + Local</span>'
          : s.source === 'github'
            ? '<span class="pill ok">GitHub</span>'
            : '<span class="pill warn">Local Browser</span>';
        const diffTxt = origIdx === 0 ? '<span class="muted">baseline</span>' : `<span class="ok">+${s.newEntrants.length}</span> / <span class="warn">−${s.dropped.length}</span>`;
        const canEdit = s.source !== 'github';
        return `<tr>
          <td><b>${esc(s.date)}</b></td>
          <td>${srcPill}</td>
          <td class="muted">${esc(s.file)}</td>
          <td class="num">${s.totalRows}</td>
          <td class="num"><b>${s.energyCount}</b></td>
          <td class="num">${s.avgPay != null ? '$' + s.avgPay.toFixed(1) : '—'}</td>
          <td class="num">${s.maxPay != null ? '$' + s.maxPay : '—'}</td>
          <td class="num">${diffTxt}</td>
          <td>
            <button type="button" class="btn-sm" data-uc-view="${esc(s.date)}">View</button>
            ${canEdit ? `<button type="button" class="btn-sm" data-uc-redate="${esc(s.date)}">Re-date</button>` : ''}
            <button type="button" class="btn-sm" data-uc-dl="${esc(s.date)}">CSV</button>
            ${canEdit ? `<button type="button" class="btn-sm" data-uc-push="${esc(s.date)}">Push GH</button>` : ''}
            ${canEdit ? `<button type="button" class="btn-sm" data-uc-del="${esc(s.date)}" aria-label="Remove the local list for ${esc(s.date)}">×</button>` : ''}
          </td>
        </tr>`;
      }).join('') || '<tr><td colspan="9" class="muted">No lists archived yet. Upload today’s or historical CSVs above.</td></tr>';

      archTb.querySelectorAll('[data-uc-view]').forEach((b) => b.addEventListener('click', () => {
        if (snapSel) snapSel.value = b.dataset.ucView;
        renderUndercovered();
        $('#uc-summary').scrollIntoView({ behavior: 'smooth', block: 'center' });
      }));
      archTb.querySelectorAll('[data-uc-redate]').forEach((b) => b.addEventListener('click', () => {
        const oldD = b.dataset.ucRedate;
        const nextD = window.prompt(`Enter new YYYY-MM-DD date for archived list (${oldD}):`, oldD);
        if (!nextD || nextD === oldD) return;
        if (!/^\d{4}-\d{2}-\d{2}$/.test(nextD.trim())) { alert('Use YYYY-MM-DD format (e.g., 2026-11-15).'); return; }
        const item = STATE.ucLocal.find((x) => x.date === oldD);
        if (!item) return;
        STATE.ucLocal = STATE.ucLocal.filter((x) => x.date !== oldD && x.date !== nextD.trim());
        item.date = nextD.trim();
        STATE.ucLocal.push(item);
        saveUcLocal();
        renderUndercovered();
      }));
      archTb.querySelectorAll('[data-uc-dl]').forEach((b) => b.addEventListener('click', () => {
        const s = enriched.find((x) => x.date === b.dataset.ucDl);
        if (s) downloadBlob(new Blob([toStandardCsv(s)], { type: 'text/csv;charset=utf-8' }), `undercovered-stocks-${s.date}.csv`);
      }));
      archTb.querySelectorAll('[data-uc-push]').forEach((b) => b.addEventListener('click', () => {
        const s = enriched.find((x) => x.date === b.dataset.ucPush);
        if (s) pushSnapshotToGitHub(s);
      }));
      archTb.querySelectorAll('[data-uc-del]').forEach((b) => b.addEventListener('click', () => {
        const d = b.dataset.ucDel;
        removeUcLocal((x) => x.date === d, `Removed the local list for ${d}.`);
      }));
    }

    // Energy Ticker Persistence & Payout Trend Leaderboard
    const trTb = $('#uc-trends-table tbody');
    if (trTb) {
      trTb.innerHTML = trends.slice(0, 200).map((t) => {
        const stPill = t.cov
          ? `<span class="pill ok">${esc(t.cov.group || 'Covered')}</span>`
          : t.active
            ? '<span class="pill ok">Active</span>'
            : '<span class="pill warn">Dropped</span>';
        const dPayTxt = t.payDelta == null || t.payDelta === 0
          ? '<span class="muted">—</span>'
          : `<span class="${t.payDelta > 0 ? 'ok' : 'bad'}">${t.payDelta > 0 ? '+$' : '-$'}${Math.abs(t.payDelta)}</span>`;
        const key = 'S_' + String(t.cov ? t.cov.ticker : t.ticker).replace(/:/g, '_');
        const issueUrl = `https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + t.ticker)}`;
        return `<tr>
          <td><button type="button" class="tk-btn" data-open-tabula="${esc(key)}">${esc(t.ticker)}</button></td>
          <td>${esc(t.name || '')}</td>
          <td>${stPill}</td>
          <td class="num"><b>${t.appearances}</b> / ${enriched.length}</td>
          <td class="num">${t.streak}</td>
          <td class="muted">${esc(t.firstSeen === t.lastSeen ? t.lastSeen : `${t.firstSeen} → ${t.lastSeen}`)}</td>
          <td class="num">${t.latestPay != null ? '$' + t.latestPay : '—'}</td>
          <td class="num">${dPayTxt}</td>
          <td class="num">${t.latestPv != null ? Number(t.latestPv).toLocaleString() : '—'}</td>
          <td>
            <button type="button" class="btn-sm" data-open-tabula="${esc(key)}">Chart</button>
            <button type="button" class="btn-sm" data-build-brief="${esc(t.ticker)}">+ Build Brief</button>
          </td>
        </tr>`;
      }).join('') || '<tr><td colspan="10" class="muted">Upload one or more lists to populate persistence &amp; payout trends.</td></tr>';

      trTb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
    }

    const box = $('#undercovered-box');
    const u = STATE.undercovered;
    if (u && u.shortlist && u.shortlist.length) {
      box.innerHTML = `<p class="muted" style="margin-top:10px"><b>GitHub Shortlist (<code>data/undercovered/history.json</code>):</b> ${u.lists} repo list(s) · ${u.tickers} unique tickers · ${u.shortlist.length} shortlist candidates:</p>
        <div class="controls">${u.shortlist.map((tk) => `<button type="button" class="btn-sm" data-build-brief="${esc(tk)}">${esc(tk)} + Build Brief</button>`).join('')}</div>`;
    } else {
      box.innerHTML = '';
    }
  }

  const ucDrop = $('#uc-drop');
  const ucFile = $('#uc-file');
  if (ucDrop && ucFile) {
    ucDrop.addEventListener('click', () => ucFile.click());
    ucDrop.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); ucFile.click(); } });
    ucFile.addEventListener('change', () => { handleUcFiles(ucFile.files); ucFile.value = ''; });
    ['dragenter', 'dragover'].forEach((t) => ucDrop.addEventListener(t, (e) => { e.preventDefault(); ucDrop.classList.add('over'); }));
    ['dragleave', 'drop'].forEach((t) => ucDrop.addEventListener(t, (e) => { e.preventDefault(); ucDrop.classList.remove('over'); }));
    ucDrop.addEventListener('drop', (e) => handleUcFiles(e.dataTransfer && e.dataTransfer.files));
  }

  // Historical list backfill handler
  const histSubmit = $('#uc-hist-submit');
  const histFile = $('#uc-hist-file');
  const histDate = $('#uc-hist-date');
  if (histDate) histDate.max = localTodayIso();
  if (histSubmit && histFile) {
    histSubmit.addEventListener('click', async () => {
      const f = histFile.files && histFile.files[0];
      const d = histDate ? histDate.value.trim() : '';
      if (!f) { if ($('#uc-hist-msg')) $('#uc-hist-msg').textContent = 'Select a historical CSV file first.'; return; }
      const targetDate = d || listDateFromName(f.name);
      if (STATE.ucLocal.some((x) => x.date === targetDate)) {
        if (!window.confirm(`An archived list for ${targetDate} already exists. Replace it?`)) return;
      }
      await handleUcFiles([f], targetDate);
      histFile.value = '';
    });
  }

  // Optional Direct GitHub PAT Push handlers
  const ghTokIn = $('#uc-gh-token');
  if (ghTokIn && localStorage.getItem(UC_GH_TOKEN_KEY)) {
    ghTokIn.value = '';
    ghTokIn.placeholder = 'Token saved locally — paste new github_pat_... to replace';
    if ($('#uc-gh-status')) $('#uc-gh-status').textContent = 'Token saved in this browser.';
  }
  if ($('#uc-gh-save')) {
    $('#uc-gh-save').addEventListener('click', () => {
      saveAndVerifyPat(ghTokIn.value, $('#uc-gh-status'));
    });
  }
  if ($('#uc-gh-forget')) {
    $('#uc-gh-forget').addEventListener('click', () => {
      localStorage.removeItem(UC_GH_TOKEN_KEY);
      if (ghTokIn) ghTokIn.value = '';
      if ($('#uc-gh-status')) $('#uc-gh-status').textContent = 'Token cleared.';
    });
  }
  if ($('#uc-gh-push-all')) {
    $('#uc-gh-push-all').addEventListener('click', async () => {
      if (!STATE.ucLocal.length) { if ($('#uc-gh-status')) $('#uc-gh-status').textContent = 'No local lists to push.'; return; }
      let okCount = 0;
      for (const s of STATE.ucLocal) {
        const ok = await pushSnapshotToGitHub(s);
        if (ok) okCount++;
      }
      if (okCount && $('#uc-gh-status')) $('#uc-gh-status').textContent = `Pushed ${okCount}/${STATE.ucLocal.length} list(s) to GitHub!`;
    });
  }

  ['#uc-snap-select', '#uc-scope', '#uc-industry', '#uc-cov', '#uc-hide-pending', '#uc-hide-excl', '#uc-min-pay'].forEach((s) => {
    if ($(s)) $(s).addEventListener('change', renderUndercovered);
  });
  $('#uc-search').addEventListener('input', renderUndercovered);
  $('#uc-clear').addEventListener('click', () => {
    const n = STATE.ucLocal.length;
    removeUcLocal(() => true, `Cleared ${n} local list${n === 1 ? '' : 's'}. GitHub-archived lists are untouched.`);
  });
  if ($('#uc-export-csv')) {
    $('#uc-export-csv').addEventListener('click', () => {
      const arch = getMergedArchive();
      if (!arch.length) return;
      const q = (v) => { const s = v == null ? '' : String(v); return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
      const lines = [['list_date', 'source', 'ticker', 'company', 'sector', 'industry', 'payment_usd', 'last_covered', 'page_views', 'pending_review'].join(',')];
      for (const s of arch) {
        for (const r of s.rows) {
          lines.push([s.date, s.source, r.ticker, r.name, r.sector, r.industry, r.pay ?? '', r.lastTxt, r.pv ?? '', r.pending ? 'yes' : 'no'].map(q).join(','));
        }
      }
      downloadBlob(new Blob([lines.join('\n') + '\n'], { type: 'text/csv;charset=utf-8' }), `undercovered-archive-${arch[0].date}-to-${arch[arch.length - 1].date}.csv`);
    });
  }
  $('#uc-export-json').addEventListener('click', () => {
    const arch = getMergedArchive();
    downloadBlob(new Blob([JSON.stringify(arch, null, 2)], { type: 'application/json' }), `undercovered-archive-${arch.length ? arch[0].date + '-to-' + arch[arch.length - 1].date : localTodayIso()}.json`);
  });
  if ($('#uc-import-json-btn') && $('#uc-import-json')) {
    $('#uc-import-json-btn').addEventListener('click', () => $('#uc-import-json').click());
    $('#uc-import-json').addEventListener('change', async () => {
      const f = $('#uc-import-json').files && $('#uc-import-json').files[0];
      if (!f) return;
      try {
        const arr = JSON.parse(await f.text());
        if (!Array.isArray(arr)) throw new Error('Expected JSON array of archived lists');
        let n = 0;
        for (const item of arr) {
          if (!item || !item.date || !Array.isArray(item.rows)) continue;
          STATE.ucLocal = STATE.ucLocal.filter((x) => x.date !== item.date);
          STATE.ucLocal.push({ ...item, source: 'local' });
          n++;
        }
        saveUcLocal();
        renderUndercovered();
        $('#uc-summary').textContent = `Imported ${n} archived list(s) from ${f.name}.`;
      } catch (err) {
        $('#uc-summary').textContent = `Import failed: ${err.message}`;
      }
      $('#uc-import-json').value = '';
    });
  }

  // ---------------- Renderers ----------------
  function latestDataDate(S) {
    let last = '';
    for (const s of Object.values(S || {})) {
      const d = s && typeof s.date === 'string' ? s.date.slice(0, 10) : '';
      if (d && d > last) last = d;
    }
    return last;
  }
  const fmtDataDate = (d) => new Date(d + 'T12:00:00Z').toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
  const shortDataDate = (d) => new Date(d + 'T12:00:00Z').toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });

  function renderTickerStrip() {
    const S = seriesMap();
    const last = latestDataDate(S);
    const picks = ['WTI', 'BRENT', 'GOLD', 'SILVER', 'SPX', 'US10Y', 'US2Y', 'DXY'];
    const strip = $('#ticker-strip');
    strip.innerHTML = picks.filter((k) => S[k]).map((k) => {
      const s = S[k];
      const chg = s.rate ? fmtBp(s.chg_bp) : fmtPct(s.chg_pct);
      const val = s.rate ? fmtNum(s.close, 3) + '%' : fmtNum(s.close, 2);
      const sd = s.date ? String(s.date).slice(0, 10) : '';
      const older = last && sd && sd < last ? `<small class="tchip-date">${esc(shortDataDate(sd))}</small>` : '';
      return `<button type="button" class="tchip" data-open-tabula="${esc(k)}"><b>${esc(k)}</b><span>${val}</span>${chg}${older}</button>`;
    }).join('');
    strip.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
  }

  async function renderOverview() {
    const S = seriesMap();
    const gold = S.GOLD ? S.GOLD.close : null;
    const stockList = (STATE.stocks && STATE.stocks.stocks) || [];
    const covCount = stockList.filter((x) => x.group === 'Coverage').length;
    const qCount = stockList.filter((x) => x.group === 'Queue').length;
    const setupItems = (STATE.setups && STATE.setups.items) || [];
    const briefFiles = (STATE.briefs && STATE.briefs.files) || [];

    const badge = $('#asof-badge');
    const last = latestDataDate(S);
    const updatedAt = STATE.summary && STATE.summary.updated_at ? String(STATE.summary.updated_at) : '';
    badge.textContent = last ? `Data through ${fmtDataDate(last)}` : (updatedAt ? 'As of ' + updatedAt.slice(0, 10) : 'Ready');
    if (updatedAt) badge.title = `Prices fetched ${updatedAt.replace(/Z$/i, '')} UTC`;

    // what the desk holds, said once as a line (the pulse above is the answer to "what is unusual")
    $('#overview-kpis').textContent = `Desk holds ${Object.keys(S).length} market series · ${covCount} covered names (${qCount} more queued) · ${setupItems.length} swing setups${STATE.setups && STATE.setups.asof ? ' screened ' + STATE.setups.asof : ''} · ${briefFiles.length} briefs and workbooks.`;

    await new Promise((r) => setTimeout(r, 16));
    const tb = $('#ov-stocks-table tbody');
    tb.innerHTML = stockList.map((st) => {
      const key = 'S_' + st.ticker.replace(/:/g, '_');
      const s = S[key];
      const divG = s && gold ? (s.close / gold).toFixed(4) : '—';
      return `<tr>
        <td><button type="button" class="tk-btn" data-open-tabula="${esc(key)}">${esc(st.ticker)}</button></td>
        <td>${esc(st.name)}</td>
        <td><span class="pill">${esc(st.group)}</span></td>
        <td class="num">${s ? '$' + fmtNum(s.close) : '—'}</td>
        <td class="num">${s ? fmtPct(s.chg_pct) : '—'}</td>
        <td class="num ov-z">—</td>
        <td class="num">${s && s.mtd ? fmtPct(s.mtd.chg_pct) : '—'}</td>
        <td class="num ov-p">—</td>
        <td class="num"><button type="button" class="tk-btn" data-open-gold="${esc(key)}">${divG}</button></td>
      </tr>`;
    }).join('') || '<tr><td colspan="9" class="muted">No tickers found in data/stocks.json.</td></tr>';

    tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
    tb.querySelectorAll('[data-open-gold]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openGold, true)));
    loadScript('./tracker/desk_pulse.js').then(() => { if (window.DeskPulse) window.DeskPulse.fillCoverage(); });

    await new Promise((r) => setTimeout(r, 0));

    const bl = $('#ov-briefs-list');
    if (briefFiles.length) {
      bl.innerHTML = briefFiles.slice(0, 8).map((f) => {
        const isHtml = String(f.href || '').endsWith('.html');
        const key = 'S_' + String(f.ticker || '').replace(/:/g, '_').toUpperCase();
        const s = S[key];
        const px = s && s.close != null ? s.close : f.price;
        const chg = s && s.chg_pct != null ? s.chg_pct : f.chg_pct;
        const pxHtml = px != null ? ` · <b>$${fmtNum(px)}</b> ${fmtPct(chg)}` : '';
        return `
        <div class="mini-row">
          <div><b>${esc(f.ticker)}</b>${pxHtml} · <span class="muted">${esc(f.date || 'Ready')}</span></div>
          ${isHtml ? `<a class="btn-sm" href="${esc(f.href)}" target="_blank" rel="noopener">Open Brief ↗</a>` : `<a class="btn-sm" href="${esc(f.href)}" download>Download</a>`}
        </div>`;
      }).join('');
    } else {
      bl.innerHTML = `<p class="muted">No briefs compiled yet. Run <code>render_mensura_brief.py --tickers &lt;TK&gt;</code> and rebuild to publish links here automatically.</p>`;
    }

    const sl = $('#ov-setups-list');
    sl.innerHTML = setupItems.slice(0, 6).map((x) => `
      <div class="mini-row">
        <div>
          <button type="button" class="tk-btn" data-open-tabula="${esc(x.key)}">${esc(x.ticker || x.key)}</button>
          <span class="pill ${esc(x.dir)}">${esc(x.dir)}</span>
          <span class="muted">${esc(x.kind)} · R:R ${fmtNum(x.rr, 2)}</span>
        </div>
        <span class="num">${fmtNum(x.close)}</span>
      </div>`).join('') || '<p class="muted">No setups loaded.</p>';
    sl.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
  }

  function renderMarketsBoard() {
    if (window.MarketBoard && window.MarketBoard.stats()) { window.MarketBoard.render(); return; }
    renderBoardPlain();
  }
  function renderBoardPlain() {
    const S = seriesMap();
    const cat = $('#board-cat').value;
    const q = ($('#board-search').value || '').trim().toLowerCase();

    const dl = $('#all-series-list');
    if (!dl.children.length) {
      dl.innerHTML = Object.keys(S).map((k) => `<option value="${esc(k.replace(/^S_/, ''))}">${esc(S[k].name || k)}</option>`).join('');
    }

    const rows = Object.entries(S).filter(([k, s]) => {
      const c = categoryOf(k, s);
      if (cat !== 'all' && c !== cat) return false;
      if (q && !(k + ' ' + (s.name || '') + ' ' + (s.ticker || '')).toLowerCase().includes(q)) return false;
      return true;
    });

    const tb = $('#board-table tbody');
    tb.innerHTML = rows.map(([k, s]) => {
      const label = s.ticker || k;
      const d = s.rate ? 3 : 2;
      const chg1 = s.rate ? fmtBp(s.chg_bp) : fmtPct(s.chg_pct);
      const chgW = s.wtd ? (s.rate ? fmtBp(s.wtd.chg_bp) : fmtPct(s.wtd.chg_pct)) : '—';
      const chgM = s.mtd ? (s.rate ? fmtBp(s.mtd.chg_bp) : fmtPct(s.mtd.chg_pct)) : '—';
      const rng = s.lo_52w != null && s.hi_52w != null ? `${fmtNum(s.lo_52w, d)} – ${fmtNum(s.hi_52w, d)}` : '—';
      return `<tr>
        <td><button type="button" class="tk-btn" data-open-tabula="${esc(k)}">${esc(label)}</button></td>
        <td>${esc(s.name || '')}</td>
        <td><span class="pill">${esc(s.group || categoryOf(k, s))}</span></td>
        <td class="num">${fmtNum(s.close, d)}${s.rate ? '%' : ''}</td>
        <td class="num">${chg1}</td>
        <td class="num">${chgW}</td>
        <td class="num">${chgM}</td>
        <td class="num">${rng}</td>
        <td><button type="button" class="btn-sm" data-open-tabula="${esc(k)}">Chart</button></td>
      </tr>`;
    }).join('');
    tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
  }

  // how far the stop sits from entry in daily standard deviations (20-day realised vol from data/markets/stats.json):
  // a stop inside one daily σ is within an ordinary day's noise
  function stopSigma(x) {
    const st = window.MarketBoard && window.MarketBoard.stats();
    const s = st && st.series[x.key];
    if (!s || s.rate || !isFinite(s.vol20) || !isFinite(x.entry) || !isFinite(x.stop) || !s.close) return '<span class="muted">—</span>';
    const daily = s.close * s.vol20 / 100 / Math.sqrt(252);
    const n = Math.abs(x.entry - x.stop) / daily;
    return `<span class="mb-z${n < 1 ? ' warm' : ''}" title="${n < 1 ? 'Inside one ordinary day\'s move' : ''}">${n.toFixed(1)}σ</span>`;
  }
  function renderSetups() {
    const items = (STATE.setups && STATE.setups.items) || [];
    if (STATE.setups && STATE.setups.rules) $('#setups-rules').textContent = STATE.setups.rules;

    const gSel = $('#setups-group');
    if (gSel.options.length === 1 && items.length) {
      [...new Set(items.map((x) => x.group).filter(Boolean))].sort().forEach((g) => gSel.appendChild(new Option(g, g)));
    }

    const dir = $('#setups-dir').value;
    const grp = gSel.value;
    const q = ($('#setups-search').value || '').trim().toLowerCase();

    const shown = items.filter((x) =>
      (dir === 'all' || x.dir === dir) &&
      (grp === 'all' || x.group === grp) &&
      (!q || (x.key + ' ' + (x.name || '') + ' ' + (x.kind || '')).toLowerCase().includes(q))
    );

    const tb = $('#setups-table tbody');
    tb.innerHTML = shown.map((x) => `<tr>
      <td><button type="button" class="tk-btn" data-open-tabula="${esc(x.key)}">${esc(x.ticker || x.key)}</button></td>
      <td>${esc(x.group || '')}</td>
      <td><span class="pill ${esc(x.dir)}">${esc(x.dir)}</span></td>
      <td>${esc((x.setups && x.setups[0]) || x.kind || '')}</td>
      <td class="num">${fmtNum(x.close)}</td>
      <td class="num">${fmtNum(x.entry)}</td>
      <td class="num">${fmtNum(x.stop)}</td>
      <td class="num">${fmtNum(x.target)}</td>
      <td class="num">${fmtNum(x.rr, 2)}</td>
      <td class="num">${stopSigma(x)}</td>
      <td class="num">${fmtNum(x.fi, 2)}</td>
      <td><button type="button" class="btn-sm" data-open-tabula="${esc(x.key)}">Chart</button></td>
    </tr>`).join('') || '<tr><td colspan="11" class="muted">No matching setups.</td></tr>';
    tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
  }

  function renderCoverage() {
    const S = seriesMap();
    const gold = S.GOLD ? S.GOLD.close : null;
    const rows = Array.isArray(STATE.coverage) && STATE.coverage.length
      ? STATE.coverage
      : ((STATE.stocks && STATE.stocks.stocks) || []).map((st) => ({ ticker: st.ticker, name: st.name, group: st.group, action: st.group === 'Queue' ? 'Queued' : 'Covered' }));

    const gSel = $('#cov-group');
    if (gSel.options.length === 1 && rows.length) {
      [...new Set(rows.map((r) => r.group).filter(Boolean))].sort().forEach((g) => gSel.appendChild(new Option(g, g)));
    }

    const grp = gSel.value;
    const q = ($('#cov-search').value || '').trim().toLowerCase();
    const shown = rows.filter((r) =>
      (grp === 'all' || r.group === grp) &&
      (!q || (r.ticker + ' ' + (r.name || '')).toLowerCase().includes(q))
    );

    const briefM = preparedBriefMap();
    const tb = $('#cov-table tbody');
    tb.innerHTML = shown.map((r) => {
      const tkU = String(r.ticker).toUpperCase();
      const key = 'S_' + tkU.replace(/:/g, '_');
      const s = S[key];
      const divG = s && gold ? (s.close / gold).toFixed(4) : '—';
      const briefHit = briefM.get(tkU);
      const issueUrl = `https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + r.ticker)}`;
      return `<tr>
        <td><button type="button" class="tk-btn" data-open-tabula="${esc(key)}">${esc(r.ticker)}</button></td>
        <td>${esc(r.name || '')}</td>
        <td><span class="pill ${String(r.group || '').toLowerCase() === 'queue' ? 'warn' : 'ok'}">${esc(r.group || 'Coverage')}</span></td>
        <td>${esc(r.action || r.status || (briefHit ? 'Brief Ready' : 'Active'))}</td>
        <td class="num">${s ? '$' + fmtNum(s.close) : '—'}</td>
        <td class="num">${s ? fmtPct(s.chg_pct) : '—'}</td>
        <td class="num ov-z">—</td>
        <td class="num">${s && s.mtd ? fmtPct(s.mtd.chg_pct) : '—'}</td>
        <td class="num ov-p">—</td>
        <td class="num"><button type="button" class="tk-btn" data-open-gold="${esc(key)}">${divG}</button></td>
        <td>
          <button type="button" class="btn-sm" data-open-tabula="${esc(key)}">Chart</button>
          ${briefHit ? `<a class="btn-primary" href="${esc(briefHit.href)}" target="_blank" rel="noopener">Open Brief ↗</a>` : `<button type="button" class="btn-sm" data-build-brief="${esc(r.ticker)}">+ Build Brief</button>`}
        </td>
      </tr>`;
    }).join('') || '<tr><td colspan="11" class="muted">No coverage rows loaded yet.</td></tr>';

    tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
    tb.querySelectorAll('[data-open-gold]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openGold, true)));
    loadScript('./tracker/desk_pulse.js').then(() => { if (window.DeskPulse) window.DeskPulse.fillCoverage(); });
  }

  function renderWireAndDevs() {
    renderStockNewsRetrievalPanel();
    const tier = $('#wire-tier').value;
    const q = ($('#wire-search').value || '').trim().toLowerCase();
    const feed = getUnifiedWire();
    const dm = deskStockMap();
    const deskTickers = [...dm.keys()].sort((a, b) => b.length - a.length);
    const tickerRx = deskTickers.length
      ? new RegExp(`\\b(${deskTickers.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})\\b`, 'g')
      : null;

    const shown = feed.filter((r) =>
      (tier === 'all' || r.tier === tier) &&
      (!q || (String(r.text || '') + ' ' + String(r.source || '') + ' ' + (r.tickers || []).join(' ')).toLowerCase().includes(q))
    );
    $('#wire-list').innerHTML = shown.slice(0, 80).map((r) => {
      const explicitTks = (r.tickers || []).map((t) => String(t).toUpperCase());
      const textBlob = String(r.text || '') + ' ' + String(r.summary || '');
      const mentioned = new Set(explicitTks.filter((t) => dm.has(t)));
      if (tickerRx) {
        for (const m of textBlob.matchAll(tickerRx)) {
          if (dm.has(m[1])) mentioned.add(m[1]);
        }
      }
      const deskChips = [...mentioned].map((t) =>
        `<button type="button" class="btn-sm" data-retrieve-stock="${esc(t)}">Filter ${esc(t)}</button>`
      ).join('');
      return `
      <div class="feed-item">
        <div class="feed-meta"><span><b>${esc((r.tickers || []).join(', ') || 'Energy Sector')}</b></span><span class="pill">${esc(r.tier || 'Wire')}</span><span>${esc(r.source || '')}</span><span>${esc((r.ts || '').slice(0, 10))}</span></div>
        <a href="${esc(r.url || '#')}" target="_blank" rel="noopener">${esc(r.text || '')}</a>
        ${r.why ? `<div class="muted">${esc(r.why)}</div>` : ''}
        ${deskChips ? `<div class="controls" style="margin:4px 0 0">${deskChips}</div>` : ''}
      </div>`;
    }).join('') || '<p class="muted">No matching wire items. Try clearing filters or run W4 RSS / Fincept sync.</p>';

    $('#wire-list').querySelectorAll('[data-retrieve-stock]').forEach((btn) =>
      btn.addEventListener('click', () => retrieveStockNews(btn.dataset.retrieveStock))
    );

    const devs = Array.isArray(STATE.devs) ? STATE.devs : [];
    $('#dev-list').innerHTML = devs.slice(0, 60).map((d) => {
      const tk = String(d.ticker || '').toUpperCase();
      const hasDeskBtn = tk && dm.has(tk);
      return `
      <div class="feed-item">
        <div class="feed-meta"><b>${esc(d.ticker)}</b><span class="pill ${d.read === 'Supports' ? 'ok' : d.read === 'Challenges' ? 'bad' : ''}">${esc(d.read)}</span><span>${esc(d.date)}</span></div>
        <div>${esc(d.headline)}</div>
        <div class="muted">${esc(d.context || '')}</div>
        ${hasDeskBtn ? `<div class="controls" style="margin:4px 0 0"><button type="button" class="btn-sm" data-retrieve-stock="${esc(tk)}">Retrieve ${esc(tk)} News &amp; Brief</button></div>` : ''}
      </div>`;
    }).join('') || '<p class="muted">No developments in <code>data/news/developments.json</code> yet.</p>';

    $('#dev-list').querySelectorAll('[data-retrieve-stock]').forEach((btn) =>
      btn.addEventListener('click', () => retrieveStockNews(btn.dataset.retrieveStock))
    );
  }

  function renderBriefs() {
    const S = seriesMap();
    const q = ($('#briefs-search').value || '').trim().toLowerCase();
    const files = ((STATE.briefs && STATE.briefs.files) || []).filter((f) =>
      !q || (f.ticker + ' ' + (f.company || '') + ' ' + f.name + ' ' + f.kind).toLowerCase().includes(q)
    );
    $('#briefs-count').textContent = `${files.length} file${files.length === 1 ? '' : 's'}`;

    const tb = $('#briefs-table tbody');
    tb.innerHTML = files.map((f) => {
      const isHtml = String(f.href || '').endsWith('.html');
      const key = 'S_' + String(f.ticker || '').replace(/:/g, '_').toUpperCase();
      const s = S[key];
      const px = s && s.close != null ? s.close : f.price;
      const chg = s && s.chg_pct != null ? s.chg_pct : f.chg_pct;
      return `<tr>
      <td><button type="button" class="tk-btn" data-open-tabula="${esc(key)}">${esc(f.ticker)}</button></td>
      <td><span class="pill ${isHtml ? 'ok' : ''}">${esc(f.kind)}</span></td>
      <td>${esc(f.company && f.company !== f.ticker ? f.company : f.name)}</td>
      <td class="num">${px != null ? '$' + fmtNum(px) : '—'}</td>
      <td class="num">${chg != null ? fmtPct(chg) : '<span class="muted">—</span>'}</td>
      <td>${esc(f.date || f.status || 'Ready')}</td>
      <td class="num">${fmtBytes(f.bytes)}</td>
      <td>${isHtml
        ? `<a class="btn-primary" href="${esc(f.href)}" target="_blank" rel="noopener">Open Brief ↗</a> <a class="btn-sm" href="${esc(f.href)}" download>Save</a>`
        : `<a class="btn-primary" href="${esc(f.href)}" download>Download</a>`}</td>
    </tr>`;
    }).join('') || '<tr><td colspan="8" class="muted">No prepared briefs yet. Run <code>render_mensura_brief.py --tickers &lt;TK&gt;</code> and rebuild with <code>python3 site/build.py</code>.</td></tr>';
    tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));

    const stockList = (STATE.stocks && STATE.stocks.stocks) || [];
    const qRows = stockList.filter((s) => s.group === 'Queue');
    const statuses = (STATE.briefs && STATE.briefs.statuses) || {};
    const briefM = preparedBriefMap();
    const qtb = $('#queue-table tbody');
    qtb.innerHTML = qRows.map((st) => {
      const tkU = String(st.ticker).toUpperCase();
      const key = 'S_' + tkU.replace(/:/g, '_');
      const briefHit = briefM.get(tkU);
      const status = briefHit ? 'Brief Ready' : (statuses[st.ticker] ? statuses[st.ticker].state : 'Queued');
      const issueUrl = `https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + st.ticker)}`;
      return `<tr>
        <td><b>${esc(st.ticker)}</b></td>
        <td>${esc(st.name)}</td>
        <td><span class="pill ${briefHit ? 'ok' : 'warn'}">${esc(status)}</span></td>
        <td><button type="button" class="btn-sm" data-open-tabula="${esc(key)}">Chart</button></td>
        <td>${briefHit ? `<a class="btn-primary" href="${esc(briefHit.href)}" target="_blank" rel="noopener">Open Brief ↗</a>` : `<button type="button" class="btn-sm" data-build-brief="${esc(st.ticker)}">+ Build Brief</button>`}</td>
      </tr>`;
    }).join('') || '<tr><td colspan="5" class="muted">Queue is empty.</td></tr>';
    qtb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
  }

  function renderRuns() {
    const tb = $('#runs-table tbody');
    if (!STATE.runs.length) {
      tb.innerHTML = '<tr><td colspan="6" class="muted">No task runs recorded in <code>data/runs/task-runs.jsonl</code> yet.</td></tr>';
      return;
    }
    const latest = new Map();
    STATE.runs.forEach((r) => latest.set(r.task, r));
    tb.innerHTML = [...latest.values()].sort((a, b) => String(a.task).localeCompare(String(b.task))).map((r) => `<tr>
      <td><b>${esc(r.task)}</b></td>
      <td>${esc(r.owner)}</td>
      <td><span class="pill ${r.status === 'ok' ? 'ok' : r.status === 'failed' ? 'bad' : ''}">${esc(r.status)}</span></td>
      <td class="num">${esc(r.finished_at)}</td>
      <td class="num">${r.minutes != null ? r.minutes : '—'}</td>
      <td>${esc(r.notes || '')}</td>
    </tr>`).join('');
  }

  // ---------------- In-Page Mensura Brief Builder & Live Build Progress Modal ----------------
  const BRIEF_BUILD = {
    active: false,
    ticker: '',
    startedAt: 0,
    estTotalSec: 120,
    pct: 0,
    stage: '',
    pollTimer: null,
    tickTimer: null,
    w8RunId: null,
    w11RunId: null,
    w8Done: false,
    w11Done: false,
    steps: [],
  };

  function fmtDur(sec) {
    const s = Math.max(0, Math.round(sec));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${m}:${String(r).padStart(2, '0')}`;
  }

  function updateBriefIssueFallback() {
    const tk = (($('#bm-tk-input') && $('#bm-tk-input').value) || '').trim().toUpperCase();
    const fb = $('#bm-issue-fallback');
    if (fb) {
      fb.href = tk
        ? `https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + tk)}`
        : 'https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml';
    }
    const ex = $('#bm-tk-existing');
    if (ex) {
      const hit = tk ? preparedBriefMap().get(tk) : null;
      ex.innerHTML = hit ? `Already built (${esc(hit.date)}) · <a href="${esc(hit.href)}" target="_blank" rel="noopener">Open existing ↗</a>` : '';
    }
  }

  function syncBriefPatUi() {
    const inp = $('#bm-pat-input');
    const note = $('#bm-pat-note');
    const tok = localStorage.getItem(UC_GH_TOKEN_KEY) || '';
    if (inp) {
      inp.value = '';
      inp.placeholder = tok
        ? 'Token saved locally — paste new github_pat_... to replace'
        : 'Paste github_pat_... (Actions R/W + Contents R/W on energy-desk)';
    }
    if (note) {
      note.innerHTML = tok
        ? `<span class="ok">GitHub token saved locally (<code>${esc(tok.slice(0, 12))}…</code>, ${tok.length} chars).</span> Click <b>Launch Live Brief Build</b> to build &amp; track in-page.`
        : 'Needs a GitHub Fine-Grained PAT scoped to <code>dmic7995/energy-desk</code> with <b>Actions: Read &amp; Write</b> and <b>Contents: Read &amp; Write</b>.';
    }
  }

  function openBriefBuilder(ticker) {
    const bd = $('#brief-modal-backdrop');
    if (!bd) return;
    bd.hidden = false;
    $('#brief-toast').hidden = true;
    if (BRIEF_BUILD.active && (!ticker || ticker.toUpperCase() === BRIEF_BUILD.ticker)) {
      $('#bm-setup-view').hidden = true;
      $('#bm-progress-view').hidden = false;
      $('#bm-modal-min').hidden = false;
      return;
    }
    $('#bm-setup-view').hidden = false;
    $('#bm-progress-view').hidden = true;
    $('#bm-modal-min').hidden = true;
    $('#bm-setup-err').textContent = '';
    const tkIn = $('#bm-tk-input');
    if (tkIn) {
      tkIn.value = String(ticker || '').trim().toUpperCase();
      setTimeout(() => tkIn.focus(), 40);
    }
    $('#bm-modal-title').textContent = tkIn && tkIn.value
      ? `✠ Build Mensura Brief — ${tkIn.value}`
      : '✠ Build Mensura Stock Brief';
    syncBriefPatUi();
    updateBriefIssueFallback();
  }

  function closeBriefModal(minimizeOnly) {
    const bd = $('#brief-modal-backdrop');
    if (bd) bd.hidden = true;
    if (BRIEF_BUILD.active) {
      $('#brief-toast').hidden = false;
    } else if (!minimizeOnly) {
      $('#brief-toast').hidden = true;
    }
  }

  function stopBriefTimers() {
    if (BRIEF_BUILD.pollTimer) { clearInterval(BRIEF_BUILD.pollTimer); BRIEF_BUILD.pollTimer = null; }
    if (BRIEF_BUILD.tickTimer) { clearInterval(BRIEF_BUILD.tickTimer); BRIEF_BUILD.tickTimer = null; }
  }

  function renderBriefProgressUi() {
    const elapsed = (Date.now() - BRIEF_BUILD.startedAt) / 1000;
    const pct = Math.min(100, Math.max(0, Math.round(BRIEF_BUILD.pct)));
    const rem = pct >= 100 ? 0 : Math.max(5, Math.round(BRIEF_BUILD.estTotalSec * (1 - pct / 100)));
    $('#bm-prog-stage').innerHTML = `<b>${esc(BRIEF_BUILD.stage)}</b>`;
    $('#bm-prog-pct').innerHTML = `<b>${pct}%</b>`;
    $('#bm-prog-fill').style.width = `${Math.max(3, pct)}%`;
    $('#bm-prog-bar-wrap').setAttribute('aria-valuenow', String(pct));
    $('#bm-prog-elapsed').textContent = `Elapsed: ${fmtDur(elapsed)}`;
    $('#bm-prog-eta').textContent = pct >= 100
      ? 'Complete — Ready to open'
      : `Est. remaining: ~${fmtDur(rem)}`;

    // Floating minimized pill
    $('#bm-toast-label').textContent = pct >= 100
      ? `✓ ${BRIEF_BUILD.ticker} Brief Ready`
      : `Building ${BRIEF_BUILD.ticker} (${pct}%)`;
    $('#bm-toast-eta').textContent = pct >= 100 ? 'Open' : `~${fmtDur(rem)}`;
    $('#bm-toast-fill').style.width = `${Math.max(4, pct)}%`;

    const ul = $('#bm-step-list');
    if (ul) {
      ul.innerHTML = BRIEF_BUILD.steps.map((st) => {
        const cls = st.state === 'done' ? 'st-done' : st.state === 'run' ? 'st-run' : st.state === 'fail' ? 'st-fail' : 'st-wait';
        const ico = st.state === 'done' ? '✓' : st.state === 'run' ? '●' : st.state === 'fail' ? '✕' : '○';
        return `<li class="${cls}"><span><span class="st-ico">${ico}</span> ${esc(st.label)}</span><span class="muted">${esc(st.note || '')}</span></li>`;
      }).join('');
    }
  }

  async function saveAndVerifyPat(rawVal, noteEl) {
    const clean = String(rawVal || '').trim().replace(/^["']|["']$/g, '').replace(/\s+/g, '');
    if (!clean) return localStorage.getItem(UC_GH_TOKEN_KEY) || '';
    if (!/^(github_pat_|ghp_|gho_|ghu_)/.test(clean)) {
      if (noteEl) noteEl.innerHTML = `<span class="bad">Invalid token format (got "${esc(clean.slice(0, 14))}…", ${clean.length} chars). Must start with <code>github_pat_</code> or <code>ghp_</code>.</span>`;
      return '';
    }
    if (noteEl) noteEl.textContent = 'Verifying token with GitHub…';
    try {
      const r = await fetch('https://api.github.com/user', {
        headers: { Authorization: `Bearer ${clean}`, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
      });
      if (!r.ok) {
        if (noteEl) noteEl.innerHTML = `<span class="bad">GitHub rejected <code>${esc(clean.slice(0, 12))}…</code> (${clean.length} chars) with HTTP ${r.status}. Double-check you copied the full token from GitHub and it has not expired or been revoked.</span>`;
        return '';
      }
      const u = await r.json();
      localStorage.setItem(UC_GH_TOKEN_KEY, clean);
      syncBriefPatUi();
      if ($('#uc-gh-token')) {
        $('#uc-gh-token').value = '';
        $('#uc-gh-token').placeholder = 'Token saved locally — paste new github_pat_... to replace';
      }
      if (noteEl) noteEl.innerHTML = `<span class="ok">✓ Authenticated as <b>${esc(u.login || 'GitHub user')}</b> (<code>${esc(clean.slice(0, 12))}…</code>) — saved locally.</span>`;
      return clean;
    } catch (err) {
      if (noteEl) noteEl.innerHTML = `<span class="bad">Could not verify token: ${esc(err.message)}</span>`;
      return '';
    }
  }

  async function launchBriefBuild() {
    const tk = (($('#bm-tk-input') && $('#bm-tk-input').value) || '').trim().toUpperCase().replace(/[^A-Z0-9.:-]/g, '');
    const errEl = $('#bm-setup-err');
    if (!tk) { errEl.textContent = 'Enter a valid ticker symbol (e.g., CVX, MPC, LNG, FRO).'; return; }
    // Always prefer freshly pasted text in input box; otherwise use saved token
    const patInVal = (($('#bm-pat-input') && $('#bm-pat-input').value) || '').trim();
    let token = localStorage.getItem(UC_GH_TOKEN_KEY) || '';
    if (patInVal) {
      token = await saveAndVerifyPat(patInVal, $('#bm-pat-note'));
      if (!token) return;
    } else if (token) {
      // Quick sanity verify saved token so stale/expired tokens fail with a clear message
      token = await saveAndVerifyPat(token, $('#bm-pat-note'));
      if (!token) {
        localStorage.removeItem(UC_GH_TOKEN_KEY);
        syncBriefPatUi();
        return;
      }
    }
    if (!token) {
      errEl.textContent = 'Paste a valid GitHub Fine-Grained PAT (github_pat_...) above first, or click "Or Submit via GitHub Issue ↗".';
      return;
    }

    stopBriefTimers();
    errEl.textContent = '';
    const hdrs = { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json', 'Content-Type': 'application/json' };
    const dispatchTimeIso = new Date(Date.now() - 8000).toISOString();

    $('#bm-modal-title').textContent = `✠ Building Mensura Brief — ${tk}`;
    $('#bm-setup-view').hidden = true;
    $('#bm-progress-view').hidden = false;
    $('#bm-modal-min').hidden = false;
    $('#bm-new-build-btn').hidden = true;
    $('#bm-done-actions').innerHTML = '<a class="btn-ghost" id="bm-run-log-link" href="https://github.com/dmic7995/energy-desk/actions/workflows/brief-assemble-gemini.yml" target="_blank" rel="noopener">Actions Log ↗</a>';

    BRIEF_BUILD.active = true;
    BRIEF_BUILD.ticker = tk;
    BRIEF_BUILD.startedAt = Date.now();
    BRIEF_BUILD.estTotalSec = 125;
    BRIEF_BUILD.pct = 5;
    BRIEF_BUILD.stage = `Dispatching W8 Brief Assemble for ${tk}…`;
    BRIEF_BUILD.w8RunId = null;
    BRIEF_BUILD.w11RunId = null;
    BRIEF_BUILD.w8Done = false;
    BRIEF_BUILD.w11Done = false;
    BRIEF_BUILD.steps = [
      { label: 'Dispatch W8 Brief Assemble workflow', state: 'run', note: 'sending…' },
      { label: 'Pull Fincept fundamentals, SEC XBRL, QuantStats & BLS deflators', state: 'wait' },
      { label: 'Synthesize Mercatuum charts & render Mensura HTML dossier', state: 'wait' },
      { label: 'Commit brief & trigger W11 GitHub Pages deploy', state: 'wait' },
      { label: 'Verify live Mensura HTML URL', state: 'wait' },
    ];
    renderBriefProgressUi();

    try {
      const disp = await fetch('https://api.github.com/repos/dmic7995/energy-desk/actions/workflows/brief-assemble-gemini.yml/dispatches', {
        method: 'POST',
        headers: hdrs,
        body: JSON.stringify({ ref: 'main', inputs: { ticker: tk, use_pattern_charts: 'true' } }),
      });
      if (!disp.ok) {
        const txt = await disp.text();
        throw new Error(`GitHub dispatch failed (HTTP ${disp.status}): ${txt.slice(0, 140)}`);
      }
      BRIEF_BUILD.pct = 10;
      BRIEF_BUILD.stage = `Queued W8 Brief Assemble for ${tk} — waiting for runner…`;
      BRIEF_BUILD.steps[0] = { label: 'Dispatch W8 Brief Assemble workflow', state: 'done', note: 'queued' };
      renderBriefProgressUi();
    } catch (err) {
      BRIEF_BUILD.active = false;
      $('#bm-setup-view').hidden = false;
      $('#bm-progress-view').hidden = true;
      $('#bm-modal-min').hidden = true;
      errEl.textContent = err.message;
      return;
    }

    // 1-second smooth elapsed/ETA ticker
    BRIEF_BUILD.tickTimer = setInterval(() => {
      if (!BRIEF_BUILD.active) return;
      if (BRIEF_BUILD.pct < 95) BRIEF_BUILD.pct = Math.min(95, BRIEF_BUILD.pct + 0.35);
      renderBriefProgressUi();
    }, 1000);

    const safeTk = tk.replace(/:/g, '_');
    const briefHref = `./data/briefs/html/${safeTk}.html`;

    const pollOnce = async () => {
      if (!BRIEF_BUILD.active) return;
      try {
        // Phase 1: Track W8 Brief Assemble
        if (!BRIEF_BUILD.w8Done) {
          if (!BRIEF_BUILD.w8RunId) {
            const rl = await fetch(`https://api.github.com/repos/dmic7995/energy-desk/actions/workflows/brief-assemble-gemini.yml/runs?event=workflow_dispatch&per_page=5`, { headers: hdrs });
            if (rl.ok) {
              const j = await rl.json();
              const hit = (j.workflow_runs || []).find((r) => r.created_at >= dispatchTimeIso);
              if (hit) {
                BRIEF_BUILD.w8RunId = hit.id;
                const lg = $('#bm-run-log-link');
                if (lg) lg.href = hit.html_url;
              }
            }
          }
          if (BRIEF_BUILD.w8RunId) {
            const rr = await fetch(`https://api.github.com/repos/dmic7995/energy-desk/actions/runs/${BRIEF_BUILD.w8RunId}`, { headers: hdrs });
            const jb = await fetch(`https://api.github.com/repos/dmic7995/energy-desk/actions/runs/${BRIEF_BUILD.w8RunId}/jobs`, { headers: hdrs });
            if (rr.ok && jb.ok) {
              const run = await rr.json();
              const jobs = (await jb.json()).jobs || [];
              const jobSteps = (jobs[0] && jobs[0].steps) || [];
              const visibleSteps = jobSteps.filter((s) => !/^Set up job|^Complete job|^Post /i.test(s.name));
              if (visibleSteps.length) {
                const doneN = visibleSteps.filter((s) => s.status === 'completed').length;
                BRIEF_BUILD.pct = Math.max(BRIEF_BUILD.pct, Math.round(12 + (doneN / visibleSteps.length) * 62));
                const cur = visibleSteps.find((s) => s.status === 'in_progress') || visibleSteps[visibleSteps.length - 1];
                BRIEF_BUILD.stage = `W8: ${cur.name}…`;
                BRIEF_BUILD.steps = [
                  ...visibleSteps.map((s) => ({
                    label: s.name,
                    state: s.status === 'completed' ? (s.conclusion === 'failure' ? 'fail' : 'done') : (s.status === 'in_progress' ? 'run' : 'wait'),
                    note: s.status === 'completed' ? (s.conclusion || 'done') : (s.status === 'in_progress' ? 'running' : ''),
                  })),
                  { label: 'W11 GitHub Pages build & live deploy', state: 'wait' },
                ];
              }
              if (run.status === 'completed') {
                if (run.conclusion !== 'success') {
                  BRIEF_BUILD.active = false;
                  stopBriefTimers();
                  BRIEF_BUILD.stage = `W8 build failed (${run.conclusion}) — check Actions Log.`;
                  $('#bm-new-build-btn').hidden = false;
                  renderBriefProgressUi();
                  return;
                }
                BRIEF_BUILD.w8Done = true;
                BRIEF_BUILD.pct = Math.max(BRIEF_BUILD.pct, 76);
                BRIEF_BUILD.stage = 'W8 finished! Deploying to GitHub Pages (W11)…';
              }
            }
          }
          renderBriefProgressUi();
          return;
        }

        // Phase 2: Track W11 Site Publish
        if (!BRIEF_BUILD.w11Done) {
          if (!BRIEF_BUILD.w11RunId) {
            const pl = await fetch(`https://api.github.com/repos/dmic7995/energy-desk/actions/workflows/site-publish.yml/runs?per_page=5`, { headers: hdrs });
            if (pl.ok) {
              const j = await pl.json();
              const hit = (j.workflow_runs || []).find((r) => r.created_at >= dispatchTimeIso);
              if (hit) BRIEF_BUILD.w11RunId = hit.id;
            }
          }
          if (BRIEF_BUILD.w11RunId) {
            const pr = await fetch(`https://api.github.com/repos/dmic7995/energy-desk/actions/runs/${BRIEF_BUILD.w11RunId}`, { headers: hdrs });
            if (pr.ok) {
              const run = await pr.json();
              const lastIdx = BRIEF_BUILD.steps.length - 1;
              if (lastIdx >= 0) {
                BRIEF_BUILD.steps[lastIdx] = {
                  label: 'W11 GitHub Pages build & live deploy',
                  state: run.status === 'completed' ? (run.conclusion === 'success' ? 'done' : 'fail') : 'run',
                  note: run.status,
                };
              }
              if (run.status === 'in_progress') BRIEF_BUILD.pct = Math.max(BRIEF_BUILD.pct, 88);
              if (run.status === 'completed') {
                BRIEF_BUILD.w11Done = true;
                BRIEF_BUILD.pct = 96;
                BRIEF_BUILD.stage = `Verifying live URL for ${tk}…`;
              }
            }
          }
          renderBriefProgressUi();
          return;
        }

        // Phase 3: Verify live HTML URL & refresh in-page tables
        const chk = await fetch(`${briefHref}?t=${Date.now()}`, { method: 'HEAD', cache: 'no-store' });
        if (chk.ok) {
          BRIEF_BUILD.active = false;
          stopBriefTimers();
          BRIEF_BUILD.pct = 100;
          BRIEF_BUILD.stage = `✓ ${tk} Mensura Stock Brief is live!`;
          // Refresh live index & stocks silently so Briefs/Coverage/Overview update immediately
          const [newBriefs, newStocks] = await Promise.all([
            getJSON(`./data/briefs/index.json?t=${Date.now()}`),
            getJSON(`./data/stocks.json?t=${Date.now()}`),
          ]);
          if (newBriefs) STATE.briefs = newBriefs;
          if (newStocks) STATE.stocks = newStocks;
          renderOverview();
          renderCoverage();
          renderBriefs();
          renderUndercovered();

          const act = $('#bm-done-actions');
          if (act) {
            act.innerHTML = `<a class="btn-primary" href="${esc(briefHref)}" target="_blank" rel="noopener">Open ${esc(tk)} Mensura Brief ↗</a>
              <a class="btn-sm" href="${esc(briefHref)}" download>Save HTML</a>
              <a class="btn-ghost" href="https://github.com/dmic7995/energy-desk/actions/runs/${BRIEF_BUILD.w8RunId}" target="_blank" rel="noopener">Actions Log ↗</a>`;
          }
          $('#bm-new-build-btn').hidden = false;
          $('#bm-modal-min').hidden = true;
          renderBriefProgressUi();
        }
      } catch (_) {}
    };

    BRIEF_BUILD.pollTimer = setInterval(pollOnce, 4500);
    setTimeout(pollOnce, 3000);
  }

  // Global delegated trigger so every "+ Build Brief" button opens the in-page modal
  document.addEventListener('click', (e) => {
    const btn = e.target && e.target.closest ? e.target.closest('[data-build-brief]') : null;
    if (!btn) return;
    e.preventDefault();
    openBriefBuilder(btn.dataset.buildBrief || '');
  });
  if ($('#brief-quick-go')) {
    $('#brief-quick-go').addEventListener('click', () => {
      const tk = ($('#brief-quick-tk').value || '').trim().toUpperCase();
      openBriefBuilder(tk);
    });
  }
  if ($('#brief-quick-tk')) {
    $('#brief-quick-tk').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') $('#brief-quick-go').click();
    });
  }
  if ($('#bm-tk-input')) {
    $('#bm-tk-input').addEventListener('input', updateBriefIssueFallback);
    $('#bm-tk-input').addEventListener('keydown', (e) => { if (e.key === 'Enter') launchBriefBuild(); });
  }
  if ($('#bm-pat-save')) {
    $('#bm-pat-save').addEventListener('click', () => {
      saveAndVerifyPat($('#bm-pat-input').value, $('#bm-pat-note'));
    });
  }
  if ($('#bm-pat-clear')) {
    $('#bm-pat-clear').addEventListener('click', () => {
      localStorage.removeItem(UC_GH_TOKEN_KEY);
      syncBriefPatUi();
      if ($('#uc-gh-token')) $('#uc-gh-token').value = '';
    });
  }
  if ($('#bm-launch-btn')) $('#bm-launch-btn').addEventListener('click', launchBriefBuild);
  if ($('#bm-modal-close')) $('#bm-modal-close').addEventListener('click', () => closeBriefModal(false));
  if ($('#bm-modal-min')) $('#bm-modal-min').addEventListener('click', () => closeBriefModal(true));
  if ($('#brief-modal-backdrop')) {
    $('#brief-modal-backdrop').addEventListener('click', (e) => {
      if (e.target === $('#brief-modal-backdrop')) closeBriefModal(true);
    });
  }
  if ($('#brief-toast')) {
    $('#brief-toast').addEventListener('click', () => openBriefBuilder(BRIEF_BUILD.ticker));
  }
  if ($('#bm-new-build-btn')) {
    $('#bm-new-build-btn').addEventListener('click', () => {
      BRIEF_BUILD.active = false;
      stopBriefTimers();
      openBriefBuilder('');
    });
  }

  // Filter bindings
  $('#board-cat').addEventListener('change', renderMarketsBoard);
  $('#board-search').addEventListener('input', renderMarketsBoard);
  $('#setups-dir').addEventListener('change', renderSetups);
  $('#setups-group').addEventListener('change', renderSetups);
  $('#setups-search').addEventListener('input', renderSetups);
  $('#cov-group').addEventListener('change', renderCoverage);
  $('#cov-search').addEventListener('input', renderCoverage);
  $('#wire-tier').addEventListener('change', renderWireAndDevs);
  $('#wire-search').addEventListener('input', renderWireAndDevs);
  $('#briefs-search').addEventListener('input', renderBriefs);

  function foldNotes() {
    let n = document.querySelectorAll('.card-note').length;
    document.querySelectorAll('.card > .card-head + p.muted').forEach((p) => {
      if (p.id || p.classList.length !== 1 || p.closest('.ua-host, #pulse')) return;
      if ((p.textContent || '').trim().length < 120) return;
      const id = `note-${++n}`;
      p.id = id;
      p.classList.add('card-note');
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'note-more';
      btn.setAttribute('aria-expanded', 'false');
      btn.setAttribute('aria-controls', id);
      btn.textContent = 'More';
      btn.addEventListener('click', () => {
        const open = p.classList.toggle('open');
        btn.setAttribute('aria-expanded', String(open));
        btn.textContent = open ? 'Less' : 'More';
      });
      p.insertAdjacentElement('afterend', btn);
    });
  }

  // ---------------- Boot ----------------
  async function boot() {
    foldNotes();
    loadUcLocal();
    const [summary, stocks, live] = await Promise.all([
      getJSON('./data/summary.json'),
      getJSON('./data/stocks.json'),
      getJSON('./data/live/quotes.json'),
    ]);
    STATE.summary = summary;
    STATE.stocks = stocks;
    STATE.live = live;

    await new Promise((r) => setTimeout(r, 16));
    renderTickerStrip();

    const [setups, coverage, queue, briefs] = await Promise.all([
      getJSON('./data/setups.json'),
      getJSON('./data/coverage/coverage.json'),
      getJSON('./data/coverage/queue.json'),
      getJSON('./data/briefs/index.json'),
    ]);
    STATE.setups = setups;
    STATE.coverage = coverage;
    STATE.queue = queue;
    STATE.briefs = briefs;

    await new Promise((r) => setTimeout(r, 16));
    await renderOverview();
    loadScript('./tracker/liquidity_tab.js').then(() => window.LiquidityDesk && window.LiquidityDesk.overview());

    routeFromHash();
    window.addEventListener('hashchange', routeFromHash);
    foldNotes();
  }

  function routeFromHash() {
    const hash = (location.hash || '').slice(1);
    if (!hash) return;
    const [t, s, s2] = hash.split('?')[0].split('/'); // '?…' carries a shared workbench chart
    if (TOP_TABS.includes(t) || SEC_GROUP[t] || t === 'eia') showTab(t, s, s2);
  }

  // shared helpers for the section modules in tracker/ (market_board.js, desk_pulse.js, palette.js)
  window.EDApp = { seriesMap, categoryOf, openInTabula, fmtNum, getJSON, esc, renderBoardPlain, showTab, state: () => STATE };
  boot();
})();
