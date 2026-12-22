/* Standalone adapter for Tabula Mercatuum (Energy Desk).
   1. Resolves relative `data/...` fetches to `../data/...` when served under `/tabula/`.
   2. Shims `window.claude.use('db')` for `live/quotes` by polling `../data/live/quotes.json`
      every 60s, while letting chart drawings stay in `localStorage` (`mercatus2-draw`).
   3. Leaves `site/src/tabula/index.html` untouched so MANIFEST.json SHA-256 checks pass. */
(() => {
  const DATA_PREFIX = '../data/';

  // 1. Rewrite relative data/... fetches -> ../data/...
  //    Also enrich data/manifest.json with unlisted archived tickers from data/lists/industry_map.json
  //    so they appear in Tabula's watchlist & symbol picker grouped under their industry.
  const origFetch = window.fetch.bind(window);
  async function enrichManifest(res) {
    if (!res.ok) return res;
    const fallback = res.clone();
    try {
      const man = await res.json();
      const ir = await origFetch(DATA_PREFIX + 'lists/industry_map.json', { cache: 'no-cache' });
      if (ir.ok) {
        const imap = await ir.json();
        const existing = new Set((man.series || []).map((s) => s.key));
        for (const t of (imap.tickers || [])) {
          if (!t.key || existing.has(t.key)) continue;
          existing.add(t.key);
          man.series.push({
            key: t.key,
            ticker: t.ticker,
            symbol: t.ticker,
            name: t.name,
            group: t.industry || t.sector || 'Industry',
            list: 'Industry (unlisted)',
            stock: true,
            unit: 'USD',
            decimals: 2,
            rows: t.rows || 1,
            first: t.first || '2021-12-06',
            last: t.last || '',
            segments: [{
              from: t.first || '2021-12-06',
              to: t.last || '',
              rows: t.rows || 1,
              quality: 'daily OHLC',
              source: `Archived daily bars (${t.sector} · ${t.industry})`,
            }],
          });
        }
      }
      return new Response(JSON.stringify(man), { status: 200, headers: { 'Content-Type': 'application/json' } });
    } catch (_) {
      return fallback;
    }
  }
  window.fetch = (input, init) => {
    if (typeof input === 'string' && input.startsWith('data/')) {
      const target = DATA_PREFIX + input.slice(5);
      if (input === 'data/manifest.json') return origFetch(target, init).then(enrichManifest);
      return origFetch(target, init);
    }
    if (input instanceof Request && typeof input.url === 'string') {
      const u = new URL(input.url, window.location.href);
      const marker = '/tabula/data/';
      if (u.pathname.includes(marker)) {
        u.pathname = u.pathname.replace(marker, '/data/');
        const req = new Request(u.toString(), input);
        if (u.pathname.endsWith('/data/manifest.json')) return origFetch(req, init).then(enrichManifest);
        return origFetch(req, init);
      }
    }
    return origFetch(input, init);
  };

  // 2. Lightweight live/quotes shim when running outside Claude's artifact host
  if (!window.claude) {
    let lastRaw = '';
    const pollQuotes = async (cb) => {
      try {
        const res = await origFetch(DATA_PREFIX + 'live/quotes.json', { cache: 'no-cache' });
        if (!res.ok) return;
        const txt = await res.text();
        if (!txt || txt === lastRaw) return;
        lastRaw = txt;
        const data = JSON.parse(txt);
        cb({ exists: true, data: () => data });
      } catch (_) {
        // live/quotes.json not yet generated; fall back silently to daily bars
      }
    };

    window.claude = {
      async use(kind) {
        if (kind === 'db') {
          return {
            doc(path) {
              return {
                async get() {
                  return { exists: false, data: () => null };
                },
                async set() {},
                onSnapshot(cb) {
                  if (path === 'live/quotes') {
                    pollQuotes(cb);
                    const id = setInterval(() => pollQuotes(cb), 60000);
                    return () => clearInterval(id);
                  }
                  return () => {};
                },
              };
            },
          };
        }
        return null;
      },
    };
  }

  // 3. Accessibility & contrast fixes applied at runtime (keeps index.html SHA-256 unchanged)
  function patchTabulaA11y() {
    if (!document.getElementById('tabula-a11y-fix')) {
      const st = document.createElement('style');
      st.id = 'tabula-a11y-fix';
      st.textContent = [
        '.ed-sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}',
        '#wl tr[data-k] { opacity: 1 !important; }',
        '#wl tr[data-k] td, #wl tr.stale td { opacity: 1 !important; }',
        ':focus-visible { outline: 2px solid #A11A1E; outline-offset: 2px; }'
      ].join('\n');
      document.head.appendChild(st);
    }
    const wlSel = document.getElementById('wlSel');
    if (wlSel && !wlSel.getAttribute('aria-label')) {
      wlSel.setAttribute('aria-label', wlSel.title || 'Watchlist group');
    }
    const tools = document.getElementById('tools');
    if (tools && !tools.getAttribute('aria-label')) {
      tools.setAttribute('aria-label', 'Chart drawing tools');
    }
    const cv = document.getElementById('cv');
    if (cv && cv.parentElement && !document.querySelector('main, [role="main"]')) {
      cv.parentElement.setAttribute('role', 'main');
    }
    const legend = document.getElementById('legend');
    if (legend && !legend.getAttribute('aria-label')) {
      legend.setAttribute('role', 'region');
      legend.setAttribute('aria-label', 'Chart legend');
    }
    if (!document.querySelector('h1')) {
      const h1 = document.createElement('h1');
      h1.className = 'ed-sr-only';
      h1.textContent = 'Tabula Mercatuum';
      document.body.prepend(h1);
    }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', patchTabulaA11y);
  } else {
    patchTabulaA11y();
  }
})();
