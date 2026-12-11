# EIA 5-Year Inventories Tab — Review Handoff

Branch `feat/eia-inventories-5y-tab`, based on `main` at `59b9b96`. Updated 2026-12-11 after the salvage pass.

## What the branch adds
- `pipeline/eia_inventories_5y.py` fetches 5 years of weekly EIA data for five U.S. totals:
  - commercial crude ex-SPR (WCESTUS1);
  - SPR (WCSSTUS1);
  - total motor gasoline (WGTSTUS1);
  - distillate (WDISTUS1);
  - Lower-48 working gas (NW2_EPG0_SWO_R48_BCF).

  For each series it computes:
  - the 5-year seasonal range and average for each week of the year;
  - the surplus or deficit against that average;
  - the week's build or draw;
  - the year-over-year change and the 5-year percentile.

  The key comes from `EIA_API_KEY` or `EIA_USER_AGENT` (the repo secret) and is masked in error text. It writes a ready flag that matches `pipeline/schemas/ready_flag.json`.
- `site/src/tracker/eia_inventories_tab.js` renders the panel using DOM text nodes, not innerHTML. It is loaded by `site/src/index.html` as a card on the Markets tab (`#eia-inventories-panel`).
- `site/build.py` is `main`'s version plus one allowlist line for `data/eia/inventories_5y.json`.
- `data/eia/inventories_5y.json` holds the first fetch, made in GitHub Actions on 2026-12-11: 262 weeks per series, latest week 2026-12-04.

## Fixed in the salvage pass
- An earlier commit had replaced `site/build.py` with a 39-line version that dropped most of the site. It is restored.
- The series used product facets without a region filter, which would have blended regional rows into the U.S. totals. Each series is now pinned to one U.S.-total series ID on the `petroleum/stoc/wstk` route (checked with the desk key), and the script fails if a week has more than one value.
- The ready flag now matches the repo schema; the old one would have failed `test_ready_flags_match_schema`.
- The tab is wired into the page.

## Checks run
- `python -m pytest -q pipeline/tests`: 7 passed.
- The site build contains every file from `main`'s build, plus `data/eia/inventories_5y.json` and `tracker/eia_inventories_tab.js`.
- Latest values (week of 2026-12-04, against the 5-year average for that week):

| Series | Latest | Against 5-year average |
|---|---|---|
| Commercial crude | 424,555 thousand bbl | −0.7% |
| SPR | 267,072 thousand bbl | −33.4% |
| Gasoline | 223,235 thousand bbl | +0.7% |
| Distillate | 112,703 thousand bbl | −4.5% |
| Working gas | 3,811 Bcf | +5.0% |

## Not done
- No scheduled refresh. The data is a one-time fetch; add a weekly workflow if the tab should stay current.
