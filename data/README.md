# Data (`data/`)

Stores market bars, live quotes, setups, EIA 5-year inventories, Kraken order flow, SEC/XBRL quarterly histories, news feeds, and stage ready flags (`_ready/`).

- `data/lists/tradify247.json` belongs to the co-editor: read-only, never overwrite.
- `data/news/inbox_facts/` is private: never copied to `site/dist/`.
- `data/api/` (API WSB) is licensed: kept out of `site/dist/` unless publish switches are explicitly enabled.
