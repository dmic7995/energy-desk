/* Static JSON adapter for Energy Coverage Tracker (§2.11).
   Replaces Claude's artifact runtime (dash.data / window.claude.use) with
   standard fetch('../data/...') calls and GitHub Issue Form links. */
(() => {
  const REPO = 'https://github.com/dmic7995/energy-desk';
  const SOURCES = {
    coverage: '../data/coverage/coverage.json',
    developments: '../data/news/developments.json',
    feed: '../data/news/feed.json',
    recon: '../data/recon/recon.json',
    cashflow: '../data/recon/cashflow.json',
    prices: '../data/summary.json',
  };
  const cache = {};
  const listeners = [];

  window.dash = {
    colors: ['#1f4e79', '#c05621', '#2f855a', '#6b46c1', '#2c7a7b', '#b83280'],
    data(name) {
      return cache[name] || { status: 'loading', data: [] };
    },
    onData(fn) {
      listeners.push(fn);
    },
    setLink(tab) {
      try { history.replaceState(null, '', '#' + tab); } catch (_) {}
    },
  };

  window.energyDeskIssueUrl = (template, params = {}) => {
    const q = new URLSearchParams({ template, ...params });
    return `${REPO}/issues/new?${q.toString()}`;
  };

  Promise.all(
    Object.entries(SOURCES).map(async ([k, url]) => {
      try {
        const res = await fetch(url, { cache: 'no-cache' });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        cache[k] = { status: 'ok', data: await res.json() };
      } catch (err) {
        cache[k] = { status: 'error', data: [], error: String(err) };
      }
    })
  ).then(() => {
    listeners.forEach((fn) => { try { fn(); } catch (e) { console.error(e); } });
  });
})();
