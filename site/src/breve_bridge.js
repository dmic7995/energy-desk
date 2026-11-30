/* Cross-repo bridge between dmic7995/energy-desk and dmic7995/breve-matutinum.
   - Detects any Energy Desk ticker mentioned in news rows, developments, or wire items.
   - Provides a one-click "Retrieve Stock News & Brief" action for the viewer.
   - Filters/tags stock news into the Energy Desk feed and brief pipeline. */
(() => {
  const DESK_REPO = 'https://github.com/dmic7995/energy-desk';
  const BREVE_REPO = 'https://github.com/dmic7995/breve-matutinum';

  function buildStockNewsActions(ticker, stockMeta = {}) {
    const tk = String(ticker || '').trim().toUpperCase();
    const slug = tk.replace(/:/g, '_').toLowerCase();
    const name = stockMeta.name || tk;
    const grp = stockMeta.group || 'Desk';
    const briefHref = stockMeta.brief_pdf
      ? `${DESK_REPO}/blob/main/${stockMeta.brief_pdf}`
      : `${DESK_REPO}/tree/main/data/briefs/pdf`;
    const issueHref = stockMeta.request_brief_url
      || `${DESK_REPO}/issues/new?template=brief-request.yml&title=${encodeURIComponent('Brief: ' + tk)}`;
    const tabulaHref = stockMeta.local_tabula_url
      || `http://localhost:8770/tabula/#${slug}-weekly`;
    const promptText = `@GitHub MCP Server Retrieve the latest news, wire items, and brief data for ${tk} (${name}) from dmic7995/energy-desk and include it in the feed and brief for ${tk}.`;

    return {
      ticker: tk,
      name,
      group: grp,
      breveRepo: BREVE_REPO,
      deskRepo: DESK_REPO,
      briefHref,
      issueHref,
      tabulaHref,
      promptText,
    };
  }

  window.EnergyDeskBreveBridge = {
    buildStockNewsActions,
    deskRepo: DESK_REPO,
    breveRepo: BREVE_REPO,
  };
})();
