# EIA 5-Year Inventories Tab — Independent Review Handoff

## Branch & Scope
- **Branch:** `feat/eia-inventories-5y-tab` (created from `main` at `59b9b96f731d88b6d273a6b98a09e40e9d87299c`; `main` untouched).
- **Files Staged on Branch:**
  - `pipeline/eia_inventories_5y.py` — Fetches rolling 5-year weekly EIA inventory history via `EIA_API_KEY` from the environment and computes Saxo/Kemp-style analytics: week-of-year 5-year seasonal min/max/median/mean bands, current surplus/deficit vs. seasonal 5-year average (value and %), position within the 5-year seasonal band (`seasonal_band_pct`), week-over-week net build/draw (`wow_delta`), 5-year percentile rank, and year-over-year delta/percentage.
  - `site/src/tracker/eia_inventories_tab.js` — Renders the dedicated **EIA 5-Year Inventories** tab panel (`#eia-inventories-panel`) from `data/eia/inventories_5y.json` with an inline SVG seasonal range/mean chart, surplus/deficit & weekly build/draw summary table, and recent weekly observations table using safe DOM creation (`textContent`).
  - `site/build.py` — Adds `"data/eia/inventories_5y.json"` to `PUBLIC_DATA_ALLOWLIST` while preserving all existing allowlisted public files and leaving `data/lists/tradify247.json` and `data/briefs/deflators/_review.md` untouched.
  - `REVIEW_EIA_INVENTORIES_5Y.md` — Review checklist for independent inspection prior to merging into `main`.

## What Was Not Executed Here & Why
- **No Shell or Outbound Network Access:** This session has GitHub MCP file access but no shell tool and no outbound network access to `api.eia.gov`, so live EIA data has not yet been fetched into `data/eia/inventories_5y.json`.
- **Tab Button / HTML Trigger Wiring Pending Review:** The `#eia-inventories-panel` container and `<script src="tracker/eia_inventories_tab.js"></script>` tag in the tracker HTML/JS view remain to be wired when you confirm the tab placement during review.

## Independent Reviewer Checklist (Do Not Merge Without Reviewing)
1. Confirm `EIA_API_KEY` is stored as a repository/Actions secret (never committed or printed in logs).
2. Run `EIA_API_KEY="$EIA_API_KEY" python3 pipeline/eia_inventories_5y.py` and verify `data/eia/inventories_5y.json` contains weekly observations across the 5-year window (`~260` weeks per series) with seasonal bands (`seasonal_bands`) and `series` arrays populated.
3. Add the `#eia-inventories-panel` tab trigger/container and `<script src="tracker/eia_inventories_tab.js"></script>` in the tracker page, run `python3 site/build.py` and `python3 -m pytest -q pipeline/tests`, and verify `site/dist/data/eia/inventories_5y.json` is included.
4. Confirm no secrets, unescaped dynamic HTML, or unintended changes to `data/lists/tradify247.json` or `data/briefs/deflators/_review.md` exist before merging into `main`.
