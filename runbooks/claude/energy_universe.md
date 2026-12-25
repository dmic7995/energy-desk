# Energy Universe (W21)

Rolling metrics for every listed energy company. Contract: CONTRACTS.md §J. Workflow: `.github/workflows/energy-universe.yml`.

## What runs
1. `python3 pipeline/energy_universe.py` (Sundays, or with `rebuild_universe`): SEC EDGAR tickers and SIC codes, plus `data/stocks.json`, to `data/universe/energy.json`. Needs `SEC_USER_AGENT` (name and contact; Actions secret only, never in git).
2. `python3 pipeline/universe_metrics.py` (each evening after 18:00 ET): daily prices since 2018 from Yahoo Finance, metrics in Polars, to `data/universe/metrics.json` and `exports/breve/energy_universe.json`. About a minute to fetch, under a second to compute.
   The same run calls `pipeline/universe_analytics.py` for `data/universe/analytics.json`: breadth, correlation regimes, EIA report-day reactions and the 3-2-1 crack spread (needs `data/eia/inventories_5y.json` and the FRED spot prices in `data/fincept/fred_series.json`, refreshed weekday evenings by `fred-refresh.yml`).
3. `python3 pipeline/universe_fundamentals.py` (Sundays, or with `rebuild_universe`): SEC XBRL company facts for every filer, about 90 seconds; `data/universe/fundamentals.json`. Needs `SEC_USER_AGENT`.
4. Ready flag `data/_ready/universe/<date>.json`.

Local testing without refetching: `python3 pipeline/universe_metrics.py --cache /tmp/uprices.parquet` and `python3 pipeline/universe_fundamentals.py --cache-dir /tmp/secfacts` (never commit either cache).

## Checks
- `python3 -m pytest -q pipeline/tests/test_universe_metrics.py pipeline/tests/test_universe_analytics.py pipeline/tests/test_universe_fundamentals.py` (values against hand arithmetic: medians, breadth counts, surprises, the crack formula, quarters from year-to-date figures, restatements, tag choice, same-company growth).
- Fundamentals: `counts` and each company's `flags` in `fundamentals.json`. Most gaps are company-specific XBRL tags (ConocoPhillips' and Phillips 66's capex, for example) or holding companies that haven't filed a 10-K yet; don't patch them by hand.
- After a run: `counts` in `metrics.json` (universe, with_prices, missing, stale, erratic). A drop under 80% of the last run stops the run and keeps the old file.
- `missing` lists tickers Yahoo has no prices for, with the reason. Don't fill them by hand.

## Changing it
- Industries: `SECTORS` in `pipeline/energy_universe.py` (SIC code to sector label).
- Metrics: `DEFINITIONS` and `compute()` in `pipeline/universe_metrics.py`; add a test with a hand-checked value for any new metric.
- Deflators for real revenue: `DEFLATOR` in `pipeline/universe_fundamentals.py`; add an index only if it matches the sector's industry (brief-reconciliation) and report its R².
- Benchmarks: `BENCH`. Use funds or indices that trade on stock-market days; continuous futures (CL=F, NG=F) jump at each roll.
