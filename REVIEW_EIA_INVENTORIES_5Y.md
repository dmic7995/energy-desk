# EIA 5-Year Inventories Tab — Independent Review Handoff

## Branch & Scope
- **Branch:** `feat/eia-inventories-5y-tab` (created from `main` at `59b9b96f731d88b6d273a6b98a09e40e9d87299c`; `main` untouched).
- **Files Added on Branch:**
  - `pipeline/eia_inventories_5y.py` — Fetches a rolling 5-year weekly history for commercial crude, SPR, total motor gasoline, distillate fuel oil, and working natural gas storage using `EIA_API_KEY` from the environment (never hardcoding or printing secrets) and writes `data/eia/inventories_5y.json` plus a ready flag under `data/_ready/eia_inventories/`.
  - `site/src/tracker/eia_inventories_tab.js` — Renders the separate **EIA 5-Year Inventories** tab panel from `data/eia/inventories_5y.json` using safe DOM node creation (`textContent`).
  - `REVIEW_EIA_INVENTORIES_5Y.md` — This review handoff document.

## What Was Not Executed Here & Why
- **No Shell or Outbound Network Access:** This session has GitHub MCP file access but no shell tool and no outbound network reachability to `api.eia.gov`, so `data/eia/inventories_5y.json` was not fetched or populated yet.
- **UI Tab Wiring Pending Review:** A dedicated **EIA 5-Year Inventories** tab/button and script include in the tracker HTML/JS/CSS and `site/build.py` allowlist (`data/eia/inventories_5y.json`) are staged for independent review before wiring into the main build.

## Independent Reviewer Checklist (Do Not Merge Without Reviewing)
1. Confirm `EIA_API_KEY` is configured as a repository/Actions secret (and never committed or printed in logs).
2. Run `EIA_API_KEY="$EIA_API_KEY" python3 pipeline/eia_inventories_5y.py` and verify `data/eia/inventories_5y.json` contains 5 years of weekly observations (`~260` weeks per series) with valid units and non-empty `series`.
3. Wire the **EIA 5-Year Inventories** tab container (`#eia-inventories-panel`), `eia_inventories_tab.js` script tag, and `"data/eia/inventories_5y.json"` allowlist entry in `site/build.py`, then run `python3 site/build.py` and `python3 -m pytest -q pipeline/tests`.
4. Verify no secrets, unescaped dynamic HTML, or unintended edits to `data/lists/tradify247.json` or `data/briefs/deflators/_review.md` were introduced.
