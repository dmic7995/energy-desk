# Link Between `energy-desk` and `breve-matutinum`

This bridge connects **`dmic7995/energy-desk`** with **`dmic7995/breve-matutinum`** so stock news mentioned across either side stays linked for retrieval, feed inclusion, and brief construction:

1. **Daily Export (`pipeline/export_breve.py` / `W12`):**
   - Produces `exports/breve/markets.json`, `exports/breve/wire_since.json`, and `exports/breve/desk_stocks.json` (listing all active Coverage and Queue tickers, latest close, MTD change, `÷ Gold`, and brief/write-up paths without exposing private `inbox_facts/` or `tradify247.json`).
   - `breve-matutinum` reads these exports to surface inline **Desk Brief** / stock news links whenever a desk ticker appears in the morning news.
2. **Viewer Retrieval Option (`site/src/app.js` + `site/src/breve_bridge.js`):**
   - When a ticker on the desk is mentioned in news or wire items, the viewer can trigger stock news retrieval directly:
     - **Retrieve News** (filters the News Wire to that ticker and opens/copies a retrieval prompt referencing `dmic7995/energy-desk` and `dmic7995/breve-matutinum`),
     - **Open Brief / Issue** (opens the prepared brief/write-up or pre-filled `brief-request` issue to include the news in the ticker's brief),
     - **Chart** (opens the ticker in Tabula Mercatuum).
3. **Feed & Brief Inclusion (`pipeline/wire.py`, `runbooks/gemini/triage.md`, `runbooks/gemini/brief_draft.md`, `W5`, `W8`):**
   - Stock-tagged news items are retained in `data/news/feed.json` and `exports/breve/wire_since.json` so both the feed and subsequent brief drafts (`W8` / `T10`) incorporate news for desk tickers.
