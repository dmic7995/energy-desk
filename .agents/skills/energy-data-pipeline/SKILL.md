---
name: energy-data-pipeline
description: "Operate feeds, anomaly scans, EIA 5Y inventories, FRED, Kraken flow, and stocks.json rebuilds in pipeline/. Do not use for prose drafting, UI styling, or Cursus."
---

# Energy data pipeline

The scripts in `pipeline/` that fetch, check and store the desk's market and macro data. In the brief chains this skill supplies `market_data` (daily bars) and `deflators` (BLS/FRED price indices).

## What lives where
| Data | Script | Output |
|---|---|---|
| Quotes and closes | `feeds.py`, `mercatus.py` | `data/summary.json`, `data/bars/<SYM>.csv` (daily OHLC) |
| Stock list | `stocklist.py` | `data/stocks.json` |
| Macro deflators (PPI, CPI) | `fincept_macro.py`, `fetch_fred.py` | `data/fincept/macro_deflators.json` |
| EIA weekly inventories (W18, direct from EIA; checks in `eia_sources.py`): stocks incl. Cushing, refining, crude supply, product demand, gas storage by region, each with a `group` | `eia_inventories_5y.py` | `data/eia/inventories_5y.json` |
| EIA derived (no fetch): seasonal surprise (same definition as universe reactions), days of supply, net crude imports, crude + gasoline + distillate; gate `--check` | `eia_analytics.py` | `data/eia/analytics.json` |
| Crypto order flow | `crypto_flow.py` | `data/flow/<COIN>_1m.csv` (7-day window) |
| Anomaly scan and fix | `anomaly_scan.py`, `anomaly_fix.py` | `data/briefs/anomalies/` |
| Energy universe: listed energy companies by SEC SIC code, rolling metrics in Polars (CONTRACTS.md §J) | `energy_universe.py`, `universe_metrics.py` | `data/universe/energy.json`, `data/universe/metrics.json`, `exports/breve/energy_universe.json` |
| Universe analytics: breadth, correlation regimes, EIA report reactions, 3-2-1 crack (CONTRACTS.md §J) | `universe_analytics.py` (inside `universe_metrics.py`) | `data/universe/analytics.json` |
| Universe fundamentals from SEC XBRL company facts | `universe_fundamentals.py` | `data/universe/fundamentals.json` |
| Treasury par curve since 1990, bootstrapped zeros, bond pricer, risk-free inputs (CONTRACTS.md §K) | `rates_curve.py` | `data/rates/ust_par.csv`, `data/rates/curve.json` |
| USD SOFR swap curve and energy swaps from DTCC trade reports (§K) | `swaps_dtcc.py` | `data/rates/swaps_history.csv`, `data/rates/energy_swaps_history.csv`, `data/rates/swaps.json` |
| ECB reference rates since 1999 and the 99% VaR backtest (EUR = euro) (§K) | `fx_var.py` | `data/fx/ecb_reference.csv`, `data/fx/var.json` |
| VIX/OVX regimes and the French factors (§K) | `vol_factors.py` | `data/risk/vix_ovx.csv`, `data/risk/factors_daily.csv`, `data/risk/volatility.json`, `data/bars/VIX.csv`, `data/bars/OVX.csv` |
| Universe factor betas, VaR backtests, FX exposure (inside `universe_metrics.py`) (§K) | `universe_risk.py` | `data/risk/universe_risk.json` |
| Breve export | `export_breve.py` | `exports/breve/` |

## Shared skills for source details
This skill leads; load one of these only for the source in hand: `eia-data` (EIA API v2), `bls-data` (PPI/CPI), `fred-prices` (FRED copies of prices), `database-lookup` (any other named database, and its retrieval contract), `bea-data`, `worldbank-energy`, `iea-open`, `tx-rrc` (Texas RRC), `boem-offshore` (federal offshore). The library prints corrections found in use under each one in the packet.

## Rules
- Every number comes from a tool result or a filing. Never fill a gap with an estimate: record it as missing, with the reason.
- Secrets live only in GitHub Actions secrets (`SEC_USER_AGENT`, `BLS_`/`FRED_`/`EIA_` keys, `X_USER_AGENT`). Never print them or write them to git.
- `data/lists/tradify247.json` belongs to the co-editor: read it, never write or rebuild it.
- `data/news/inbox_facts/` is private: short summaries with source and date, never article text, never on the public site.
- Scheduled jobs start late on GitHub: gate them with `pipeline/tz_gate.py` (`--between`, `--once-per-session`, `--soft`), never with a narrow minute window.
- Each stage writes a ready flag with `pipeline/ready_flag.py <stage> --date <session> --files ...` (CONTRACTS.md §A).
- Workflows commit with `git pull --rebase --autostash` and push with `git -c push.negotiate=true push`.

- Fetch from the source of record (EIA for inventories, BLS/FRED for price indices, the Treasury for yields, DTCC for swap trades, the ECB for reference rates, Cboe for VIX/OVX, French's library for factors), not a mirror. Send a user agent with a contact URL: EIA's CDN refuses a bare custom one. Record source, URL, series ID, units, frequency, seasonal adjustment and access time with the data (`provenance`).
- A fetch must never replace stored data with older or shorter data: keep the last good series, mark it `stale`, and log why.

## Checks
- `python3 -m pytest -q pipeline/tests`
- `python3 pipeline/check_history_2018.py --json /tmp/history.json` (the history floor, CONTRACTS.md §E.1)
- Bars: a symbol with no `data/bars/` file is listed as missing, never fabricated (`pipeline/quants/run_quants.py` does this).
- Weekly series: `pipeline/eia_sources.py` checks duplicates, gaps over 8 days, five identical weeks, outlier moves, units and the server's row count; `python3 pipeline/eia_sources.py --probe` shows which sources answer.
