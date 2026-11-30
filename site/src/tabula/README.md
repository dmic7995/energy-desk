# Tabula Mercatuum (exported)

Byte-for-byte export of the Tabula Mercatuum artifact
(https://claude.ai/artifact/RhPEr74iQkkCqoFBw48UHT), version 1795819430-3822, taken 2026-11-29.
`MANIFEST.json` lists every file with its size and SHA-256; all 134 matched the artifact's own checksums.

Where each part went:
- `site/src/tabula/index.html` — the viewer page
- `site/src/tabula/tools/chart_template.html` — chart template
- `pipeline/mercatus.py` — the engine (was `tools/mercatus.py.txt`), used by W1/W2
- `data/bars/*.csv` (125 series), `data/cpi.csv`, `data/manifest.json`, `data/setups.json`,
  `data/stocks.json`, `data/summary.json` — the price database
- `data/lists/tradify247.json` — the co-editor's list, copied as-is. Edited by hand only;
  never rebuilt from the tracker (CLAUDE.md R4).

Not exported: `data/intraday/` (224 files, ~55 MB). It is gitignored and rebuilt each evening.
Also not exported: the live quotes document `live/quotes` (it lives in the artifact's database).

Known gap: the page fetches `data/...` relative to itself, while `site/build.py` places it at
`dist/tabula/` and copies data to `dist/data/`. The bars and intraday files are also not in
the build allowlist yet. Both need fixing before the site publishes the viewer.
