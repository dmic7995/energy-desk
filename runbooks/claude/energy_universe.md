# Energy Universe (W21)

Rolling metrics for every listed energy company. Contract: CONTRACTS.md §J. Workflow: `.github/workflows/energy-universe.yml`.

## What runs
1. `python3 pipeline/energy_universe.py` (Sundays, or with `rebuild_universe`): SEC EDGAR tickers and SIC codes, plus `data/stocks.json`, to `data/universe/energy.json`. Needs `SEC_USER_AGENT` (name and contact; Actions secret only, never in git).
2. `python3 pipeline/universe_metrics.py` (each evening after 18:00 ET): daily prices since 2018 from Yahoo Finance, metrics in Polars, to `data/universe/metrics.json` and `exports/breve/energy_universe.json`. About a minute to fetch, under a second to compute.
3. Ready flag `data/_ready/universe/<date>.json`.

## Checks
- `python3 -m pytest -q pipeline/tests/test_universe_metrics.py` (values against plain-Python sums, null windows, holidays, stale and erratic flags, no buy/sell words in the Breve file).
- After a run: `counts` in `metrics.json` (universe, with_prices, missing, stale, erratic). A drop under 80% of the last run stops the run and keeps the old file.
- `missing` lists tickers Yahoo has no prices for, with the reason. Don't fill them by hand.

## Changing it
- Industries: `SECTORS` in `pipeline/energy_universe.py` (SIC code to sector label).
- Metrics: `DEFINITIONS` and `compute()` in `pipeline/universe_metrics.py`; add a test with a hand-checked value for any new metric.
- Benchmarks: `BENCH`. Use funds or indices that trade on stock-market days; continuous futures (CL=F, NG=F) jump at each roll.
