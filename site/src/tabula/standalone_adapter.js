/* Standalone adapter for Tabula Mercatuum (Energy Desk).
   1. Resolves relative `data/...` fetches to `../data/...` when served under `/tabula/`.
   2. Shims `window.claude.use('db')` for `live/quotes` by polling `../data/live/quotes.json`
      every 60s, while letting chart drawings stay in `localStorage` (`mercatus2-draw`).
   3. Leaves `site/src/tabula/index.html` untouched so MANIFEST.json SHA-256 checks pass. */
(() => {
  const DATA_PREFIX = '../data/';

  // 1. Rewrite relative data/... fetches -> ../data/...
  const origFetch = window.fetch.bind(window);
  window.fetch = (input, init) => {
    if (typeof input === 'string' && input.startsWith('data/')) {
      return origFetch(DATA_PREFIX + input.slice(5), init);
    }
    if (input instanceof Request && typeof input.url === 'string') {
      const u = new URL(input.url, window.location.href);
      const marker = '/tabula/data/';
      if (u.pathname.includes(marker)) {
        u.pathname = u.pathname.replace(marker, '/data/');
        return origFetch(new Request(u.toString(), input), init);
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
})();
