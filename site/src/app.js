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
    devs: null,
    briefs: null,
    undercovered: null,
    exclusions: new Set(),
    ucLocal: [],
    runs: [],
    live: null,
    selectedNewsTicker: null,
  };

  // ---------------- Theme (Mensura & Marian-Blue Nocturne) ----------------
  const THEME_KEY = 'energy_desk_theme';
  const EPIGRAPHS = {
    mensura: {
      quote: 'Sed omnia in mensura, et numero, et pondere disposuisti.',
      ref: 'Sap. xi. 21',
    },
    nocturne: {
      quote: 'Signum magnum apparuit in caelo: mulier amicta sole, et luna sub pedibus eius.',
      ref: 'Apoc. xii. 1',
    },
  };

  function applyTheme(theme) {
    const mode = theme === 'nocturne' ? 'nocturne' : 'mensura';
    document.documentElement.dataset.theme = mode;
    $('#theme-toggle').textContent = 'Theme: ' + (mode === 'nocturne' ? 'Nocturne' : 'Mensura');
    const ep = EPIGRAPHS[mode];
    const eq = $('#epigraph-text'), er = $('#epigraph-ref');
    if (eq) eq.textContent = ep.quote;
    if (er) er.textContent = ep.ref;
    try { localStorage.setItem(THEME_KEY, mode); } catch (_) {}
  }

  applyTheme((() => { try { return localStorage.getItem(THEME_KEY) || 'mensura'; } catch (_) { return 'mensura'; } })());
  $('#theme-toggle').addEventListener('click', () => {
    applyTheme(document.documentElement.dataset.theme === 'nocturne' ? 'mensura' : 'nocturne');
  });

  // ---------------- Navigation ----------------
  function ensureIframe(id) {
    const f = document.getElementById(id);
    if (f && !f.src && f.dataset.src) f.src = f.dataset.src;
    return f;
  }

  function showTab(tabId, subId) {
    $$('.ptab').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === tabId)));
    $$('.panel').forEach((p) => { p.hidden = p.id !== 'panel-' + tabId; });
    if (tabId === 'markets') {
      showSub('markets', subId || 'tabula');
    } else if (tabId === 'coverage') {
      showSub('coverage', subId || 'portfolio');
    } else if (tabId === 'ops') {
      showSub('ops', subId || 'launcher');
    }
    try { history.replaceState(null, '', '#' + tabId + (subId ? '/' + subId : '')); } catch (_) {}
  }

  function showSub(parent, subId) {
    $$(`.stab[data-parent="${parent}"]`).forEach((b) => b.setAttribute('aria-selected', String(b.dataset.sub === subId)));
    $$(`#panel-${parent} .subpanel`).forEach((sp) => { sp.hidden = sp.id !== `sub-${parent}-${subId}`; });
    if (parent === 'markets' && subId === 'tabula') ensureIframe('tabula-frame');
    if (parent === 'ops' && subId === 'launcher') ensureIframe('launcher-frame');
  }

  $$('.ptab').forEach((b) => b.addEventListener('click', () => showTab(b.dataset.tab)));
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
    const liveQ = STATE.live && STATE.live.q;
    if (!liveQ) return base;
    const merged = { ...base };
    for (const [k, q] of Object.entries(liveQ)) {
      if (merged[k] && q && q[4] != null && q[5]) {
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
    const bridge = window.EnergyDeskBreveBridge
      ? window.EnergyDeskBreveBridge.buildStockNewsActions(tk, meta)
      : null;
    const matchingFeed = (Array.isArray(STATE.feed) ? STATE.feed : []).filter((r) =>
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
      <p class="muted"><b>${esc(meta.name || tk)}</b> · Found <b>${matchingFeed.length}</b> feed item(s) and <b>${matchingDevs.length}</b> development log entry/entries in <code>data/news/</code> (linked with <code>dmic7995/breve-matutinum</code>).</p>
      <div class="controls" style="margin:0">
        <a class="btn-primary" href="${esc(bridge ? bridge.issueHref : '#')}" target="_blank" rel="noopener">Include in Brief (Issue) ↗</a>
        <a class="btn-ghost" href="${esc(bridge ? bridge.briefHref : '#')}" target="_blank" rel="noopener">Briefs Folder ↗</a>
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

  // ---------------- Undercovered CSV Uploader & Screener ----------------
  const UC_KEY = 'energy_desk_uc_uploads_v1';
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

  function listDateFromName(name) {
    let m = String(name).match(/(20\d{2})[-_.](\d{2})[-_.](\d{2})/);
    if (m) return `${m[1]}-${m[2]}-${m[3]}`;
    m = String(name).match(/(\d{2})[-_.](\d{2})[-_.](\d{2})/);
    if (m) return `20${m[1]}-${m[2]}-${m[3]}`;
    return new Date().toISOString().slice(0, 10);
  }

  function parseUndercoveredCSV(fileName, text) {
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
    const rows = grid.slice(1).map((r) => {
      const tk = get(r, c.ticker).toUpperCase();
      const payTxt = get(r, c.pay);
      const pm = payTxt.replace(/,/g, '').match(/\d+(\.\d+)?/);
      const pvRaw = get(r, c.pv).replace(/,/g, '');
      const lastTxt = get(r, c.last);
      const t = Date.parse(lastTxt);
      return {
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
      };
    }).filter((r) => r.ticker);

    return { file: fileName, date: listDateFromName(fileName), rows, hasSector: c.sector >= 0 || c.industry >= 0 };
  }

  function loadUcLocal() {
    try {
      const raw = localStorage.getItem(UC_KEY);
      if (raw) STATE.ucLocal = JSON.parse(raw) || [];
    } catch (_) { STATE.ucLocal = []; }
  }

  function saveUcLocal() {
    try { localStorage.setItem(UC_KEY, JSON.stringify(STATE.ucLocal)); } catch (_) {}
  }

  async function handleUcFiles(fileList) {
    const files = [...(fileList || [])].filter(Boolean);
    if (!files.length) return;
    const errors = [];
    for (const f of files) {
      const txt = await f.text();
      const parsed = parseUndercoveredCSV(f.name, txt);
      if (!parsed || parsed.error) {
        errors.push((parsed && parsed.error) || `${f.name}: empty CSV`);
        continue;
      }
      STATE.ucLocal = STATE.ucLocal.filter((x) => x.date !== parsed.date || x.file !== parsed.file);
      STATE.ucLocal.push(parsed);
    }
    STATE.ucLocal.sort((a, b) => a.date.localeCompare(b.date));
    saveUcLocal();
    if (errors.length) $('#uc-summary').textContent = errors.join(' · ');
    renderUndercovered();
  }

  function renderUndercovered() {
    const covM = deskStockMap();
    const wrap = $('#uc-table-wrap');
    const summary = $('#uc-summary');
    const clearBtn = $('#uc-clear');
    const expBtn = $('#uc-export-json');

    const latest = STATE.ucLocal.length ? STATE.ucLocal[STATE.ucLocal.length - 1] : null;
    if (latest) {
      const scope = $('#uc-scope').value;
      const covF = $('#uc-cov').value;
      const hidePend = $('#uc-hide-pending').checked;
      const hideExcl = $('#uc-hide-excl').checked;
      const q = ($('#uc-search').value || '').trim().toLowerCase();

      const filtered = latest.rows.map((r) => {
        const canon = UC_ALIAS[r.ticker] || r.ticker;
        const cov = covM.get(r.ticker) || covM.get(canon) || null;
        const isEnergy = !latest.hasSector || UC_ENERGY.test((r.sector || '') + ' ' + (r.industry || ''));
        const isExcl = STATE.exclusions.has(r.ticker) || STATE.exclusions.has(canon);
        return { r, cov, isEnergy, isExcl };
      }).filter(({ r, cov, isEnergy, isExcl }) => {
        if (scope === 'energy' && !isEnergy && !cov) return false;
        if (covF === 'new' && cov) return false;
        if (covF === 'covered' && !cov) return false;
        if (hidePend && r.pending) return false;
        if (hideExcl && isExcl && !cov) return false;
        if (q && !(r.ticker + ' ' + r.name + ' ' + r.industry + ' ' + r.sector).toLowerCase().includes(q)) return false;
        return true;
      });

      filtered.sort((a, b) =>
        (a.cov ? 0 : 1) - (b.cov ? 0 : 1) ||
        (b.r.pay ?? -1) - (a.r.pay ?? -1) ||
        (a.r.lastTs ?? 0) - (b.r.lastTs ?? 0) ||
        (b.r.pv ?? -1) - (a.r.pv ?? -1)
      );

      summary.textContent = `Loaded ${STATE.ucLocal.length} CSV file(s) · Showing latest (${latest.file}, ${latest.date}): ${filtered.length} of ${latest.rows.length} stocks matched.`;
      wrap.hidden = false;
      clearBtn.hidden = false;
      expBtn.hidden = false;

      const tb = $('#uc-table tbody');
      tb.innerHTML = filtered.slice(0, 400).map(({ r, cov }) => {
        const days = r.lastTs ? Math.round((Date.now() - r.lastTs) / 864e5) : null;
        const saStatus = r.pending
          ? '<span class="pill bad">Pending review</span>'
          : days == null
            ? '<span class="pill ok">Never covered</span>'
            : days <= 30
              ? `<span class="pill warn">${days}d ago</span>`
              : `<span class="pill ok">${days > 365 ? Math.floor(days / 365) + 'y' : days + 'd'} ago</span>`;
        const dashBadge = cov
          ? `<span class="pill ok">${esc(cov.group || cov.action || 'Covered')}</span>`
          : '<span class="pill">New</span>';
        const key = 'S_' + String(cov ? cov.ticker : r.ticker).replace(/:/g, '_');
        const issueUrl = `https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + r.ticker)}`;
        return `<tr>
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
            <a class="btn-sm" href="${issueUrl}" target="_blank" rel="noopener">+ Brief</a>
          </td>
        </tr>`;
      }).join('') || '<tr><td colspan="9" class="muted">No stocks match the current filters.</td></tr>';

      tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
    } else {
      summary.textContent = 'No CSV uploaded in this browser yet. Drop a Seeking Alpha undercovered-stocks CSV above to screen it immediately.';
      wrap.hidden = true;
      clearBtn.hidden = true;
      expBtn.hidden = true;
    }

    const box = $('#undercovered-box');
    const u = STATE.undercovered;
    if (u && u.shortlist && u.shortlist.length) {
      box.innerHTML = `<p class="muted" style="margin-top:8px"><b>GitHub Archive (<code>data/undercovered/history.json</code>):</b> ${u.lists} archived list(s) · ${u.tickers} unique tickers · ${u.shortlist.length} energy shortlist candidates:</p>
        <div class="controls">${u.shortlist.map((tk) => `<a class="btn-sm" href="https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + tk)}" target="_blank" rel="noopener">${esc(tk)} +Brief</a>`).join('')}</div>`;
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
  ['#uc-scope', '#uc-cov', '#uc-hide-pending', '#uc-hide-excl'].forEach((s) => $(s).addEventListener('change', renderUndercovered));
  $('#uc-search').addEventListener('input', renderUndercovered);
  $('#uc-clear').addEventListener('click', () => { STATE.ucLocal = []; saveUcLocal(); renderUndercovered(); });
  $('#uc-export-json').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify(STATE.ucLocal, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'undercovered-screened.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 15000);
  });

  // ---------------- Renderers ----------------
  function renderTickerStrip() {
    const S = seriesMap();
    const picks = ['WTI', 'BRENT', 'GOLD', 'SILVER', 'SPX', 'US10Y', 'US2Y', 'DXY'];
    const strip = $('#ticker-strip');
    strip.innerHTML = picks.filter((k) => S[k]).map((k) => {
      const s = S[k];
      const chg = s.rate ? fmtBp(s.chg_bp) : fmtPct(s.chg_pct);
      const val = s.rate ? fmtNum(s.close, 3) + '%' : fmtNum(s.close, 2);
      return `<button type="button" class="tchip" data-open-tabula="${esc(k)}"><b>${esc(k)}</b><span>${val}</span>${chg}</button>`;
    }).join('');
    strip.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
  }

  function renderOverview() {
    const S = seriesMap();
    const gold = S.GOLD ? S.GOLD.close : null;
    const stockList = (STATE.stocks && STATE.stocks.stocks) || [];
    const covCount = stockList.filter((x) => x.group === 'Coverage').length;
    const qCount = stockList.filter((x) => x.group === 'Queue').length;
    const setupItems = (STATE.setups && STATE.setups.items) || [];
    const briefFiles = (STATE.briefs && STATE.briefs.files) || [];

    $('#asof-badge').textContent = STATE.summary && STATE.summary.updated_at
      ? 'As of ' + String(STATE.summary.updated_at).slice(0, 10)
      : 'Ready';

    $('#overview-kpis').innerHTML = [
      { label: 'Market Series', val: Object.keys(S).length, sub: 'Daily bars & yields in Tabula' },
      { label: 'Covered Energy Names', val: covCount, sub: `${qCount} additional in brief queue` },
      { label: 'Active Swing Setups', val: setupItems.length, sub: STATE.setups ? `Screened ${STATE.setups.asof || ''}` : 'Awaiting setups.json' },
      { label: 'Prepared Briefs & Workbooks', val: briefFiles.length, sub: 'Ready for direct download' },
    ].map((k) => `<div class="kpi"><span class="k-label">${esc(k.label)}</span><span class="k-val">${esc(k.val)}</span><span class="k-sub">${esc(k.sub)}</span></div>`).join('');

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
        <td class="num">${s && s.mtd ? fmtPct(s.mtd.chg_pct) : '—'}</td>
        <td class="num"><button type="button" class="tk-btn" data-open-gold="${esc(key)}">${divG}</button></td>
      </tr>`;
    }).join('') || '<tr><td colspan="7" class="muted">No tickers found in data/stocks.json.</td></tr>';

    tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
    tb.querySelectorAll('[data-open-gold]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openGold, true)));

    const bl = $('#ov-briefs-list');
    if (briefFiles.length) {
      bl.innerHTML = briefFiles.slice(0, 6).map((f) => `
        <div class="mini-row">
          <div><b>${esc(f.ticker)}</b> · <span class="muted">${esc(f.name)}</span></div>
          <a class="btn-sm" href="${esc(f.href)}" download>Download ${esc(f.kind)}</a>
        </div>`).join('');
    } else {
      bl.innerHTML = `<p class="muted">No compiled PDFs in <code>data/briefs/pdf/</code> yet. Once Claude exports briefs or W6/T11 builds them, direct download links appear here automatically.</p>`;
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

    const tb = $('#cov-table tbody');
    tb.innerHTML = shown.map((r) => {
      const key = 'S_' + String(r.ticker).replace(/:/g, '_');
      const s = S[key];
      const divG = s && gold ? (s.close / gold).toFixed(4) : '—';
      const issueUrl = `https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + r.ticker)}`;
      return `<tr>
        <td><button type="button" class="tk-btn" data-open-tabula="${esc(key)}">${esc(r.ticker)}</button></td>
        <td>${esc(r.name || '')}</td>
        <td><span class="pill">${esc(r.group || 'Coverage')}</span></td>
        <td>${esc(r.action || r.status || 'Active')}</td>
        <td class="num">${s ? '$' + fmtNum(s.close) : '—'}</td>
        <td class="num">${s ? fmtPct(s.chg_pct) : '—'}</td>
        <td class="num">${s && s.mtd ? fmtPct(s.mtd.chg_pct) : '—'}</td>
        <td class="num"><button type="button" class="tk-btn" data-open-gold="${esc(key)}">${divG}</button></td>
        <td>
          <button type="button" class="btn-sm" data-open-tabula="${esc(key)}">Chart</button>
          <a class="btn-sm" href="${issueUrl}" target="_blank" rel="noopener">Brief ↗</a>
        </td>
      </tr>`;
    }).join('') || '<tr><td colspan="9" class="muted">No coverage rows loaded yet.</td></tr>';

    tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));
    tb.querySelectorAll('[data-open-gold]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openGold, true)));
  }

  function renderWireAndDevs() {
    renderStockNewsRetrievalPanel();
    const tier = $('#wire-tier').value;
    const q = ($('#wire-search').value || '').trim().toLowerCase();
    const feed = Array.isArray(STATE.feed) ? STATE.feed : [];
    const dm = deskStockMap();
    const deskTickers = [...dm.keys()].sort((a, b) => b.length - a.length);
    const tickerRx = deskTickers.length
      ? new RegExp(`\\b(${deskTickers.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})\\b`, 'g')
      : null;

    const shown = feed.filter((r) =>
      (tier === 'all' || r.tier === tier) &&
      (!q || (String(r.text || '') + ' ' + (r.tickers || []).join(' ')).toLowerCase().includes(q))
    );
    $('#wire-list').innerHTML = shown.slice(0, 60).map((r) => {
      const explicitTks = (r.tickers || []).map((t) => String(t).toUpperCase());
      const textBlob = String(r.text || '') + ' ' + String(r.summary || '');
      const mentioned = new Set(explicitTks.filter((t) => dm.has(t)));
      if (tickerRx) {
        for (const m of textBlob.matchAll(tickerRx)) {
          if (dm.has(m[1])) mentioned.add(m[1]);
        }
      }
      const deskChips = [...mentioned].map((t) =>
        `<button type="button" class="btn-sm" data-retrieve-stock="${esc(t)}">Retrieve ${esc(t)} News &amp; Brief</button>`
      ).join('');
      return `
      <div class="feed-item">
        <div class="feed-meta"><span>${esc((r.tickers || []).join(', ') || 'Sector')}</span><span>${esc(r.tier || '')}</span><span>${esc((r.ts || '').slice(0, 10))}</span></div>
        <a href="${esc(r.url || '#')}" target="_blank" rel="noopener">${esc(r.text || '')}</a>
        ${r.why ? `<div class="muted">${esc(r.why)}</div>` : ''}
        ${deskChips ? `<div class="controls" style="margin:4px 0 0">${deskChips}</div>` : ''}
      </div>`;
    }).join('') || '<p class="muted">No news wire rows in <code>data/news/feed.json</code> yet. Run W4 (RSS) or Claude export to populate.</p>';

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
    const q = ($('#briefs-search').value || '').trim().toLowerCase();
    const files = ((STATE.briefs && STATE.briefs.files) || []).filter((f) =>
      !q || (f.ticker + ' ' + f.name + ' ' + f.kind).toLowerCase().includes(q)
    );
    $('#briefs-count').textContent = `${files.length} file${files.length === 1 ? '' : 's'}`;

    const tb = $('#briefs-table tbody');
    tb.innerHTML = files.map((f) => `<tr>
      <td><button type="button" class="tk-btn" data-open-tabula="${esc('S_' + f.ticker.replace(/:/g, '_'))}">${esc(f.ticker)}</button></td>
      <td><span class="pill">${esc(f.kind)}</span></td>
      <td>${esc(f.name)}</td>
      <td>${esc(f.date || f.status || 'Ready')}</td>
      <td class="num">${fmtBytes(f.bytes)}</td>
      <td><a class="btn-primary" href="${esc(f.href)}" download>Download</a></td>
    </tr>`).join('') || '<tr><td colspan="6" class="muted">No PDFs in <code>data/briefs/pdf/</code> or workbooks in <code>data/workbooks/xlsx/</code> yet. Drop files there and rebuild with <code>python3 site/build.py</code> to generate direct download links.</td></tr>';
    tb.querySelectorAll('[data-open-tabula]').forEach((b) => b.addEventListener('click', () => openInTabula(b.dataset.openTabula, false)));

    const stockList = (STATE.stocks && STATE.stocks.stocks) || [];
    const qRows = stockList.filter((s) => s.group === 'Queue');
    const statuses = (STATE.briefs && STATE.briefs.statuses) || {};
    const qtb = $('#queue-table tbody');
    qtb.innerHTML = qRows.map((st) => {
      const key = 'S_' + st.ticker.replace(/:/g, '_');
      const status = statuses[st.ticker] ? statuses[st.ticker].state : 'Queued';
      const issueUrl = `https://github.com/dmic7995/energy-desk/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + st.ticker)}`;
      return `<tr>
        <td><b>${esc(st.ticker)}</b></td>
        <td>${esc(st.name)}</td>
        <td><span class="pill">${esc(status)}</span></td>
        <td><button type="button" class="btn-sm" data-open-tabula="${esc(key)}">Chart</button></td>
        <td><a class="btn-sm" href="${issueUrl}" target="_blank" rel="noopener">Run Brief ↗</a></td>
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

  // ---------------- Boot ----------------
  async function boot() {
    loadUcLocal();
    const [summary, stocks, setups, coverage, queue, feed, devs, briefs, undercovered, exclusions, live, runsTxt] = await Promise.all([
      getJSON('./data/summary.json'),
      getJSON('./data/stocks.json'),
      getJSON('./data/setups.json'),
      getJSON('./data/coverage/coverage.json'),
      getJSON('./data/coverage/queue.json'),
      getJSON('./data/news/feed.json'),
      getJSON('./data/news/developments.json'),
      getJSON('./data/briefs/index.json'),
      getJSON('./data/undercovered/history.json'),
      getJSON('./data/exclusions.json'),
      getJSON('./data/live/quotes.json'),
      getText('./data/runs/task-runs.jsonl'),
    ]);

    STATE.summary = summary;
    STATE.stocks = stocks;
    STATE.setups = setups;
    STATE.coverage = coverage;
    STATE.queue = queue;
    STATE.feed = feed;
    STATE.devs = devs;
    STATE.briefs = briefs;
    STATE.undercovered = undercovered;
    STATE.exclusions = new Set((exclusions && exclusions.tickers) || []);
    STATE.live = live;
    STATE.runs = runsTxt.trim().split(/\r?\n/).filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (_) { return null; } }).filter(Boolean);

    renderTickerStrip();
    renderOverview();
    renderMarketsBoard();
    renderSetups();
    renderCoverage();
    renderWireAndDevs();
    renderUndercovered();
    renderBriefs();
    renderRuns();

    const hash = (location.hash || '').slice(1);
    if (hash) {
      const [t, s] = hash.split('/');
      if (['overview', 'markets', 'coverage', 'briefs', 'ops'].includes(t)) showTab(t, s);
    }
  }

  boot();
})();
