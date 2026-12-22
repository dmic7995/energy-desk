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
| EIA weekly inventories | `eia_inventories_5y.py` | `data/eia/` |
| Crypto order flow | `crypto_flow.py` | `data/flow/<COIN>_1m.csv` (7-day window) |
| Anomaly scan and fix | `anomaly_scan.py`, `anomaly_fix.py` | `data/briefs/anomalies/` |
| Breve export | `export_breve.py` | `exports/breve/` |

## Rules
- Every number comes from a tool result or a filing. Never fill a gap with an estimate: record it as missing, with the reason.
- Secrets live only in GitHub Actions secrets (`SEC_USER_AGENT`, `BLS_`/`FRED_`/`EIA_` keys, `X_USER_AGENT`). Never print them or write them to git.
- `data/lists/tradify247.json` belongs to the co-editor: read it, never write or rebuild it.
- `data/news/inbox_facts/` is private: short summaries with source and date, never article text, never on the public site.
- Scheduled jobs start late on GitHub: gate them with `pipeline/tz_gate.py` (`--between`, `--once-per-session`, `--soft`), never with a narrow minute window.
- Each stage writes a ready flag with `pipeline/ready_flag.py <stage> --date <session> --files ...` (CONTRACTS.md §A).
- Workflows commit with `git pull --rebase --autostash` and push with `git -c push.negotiate=true push`.

## Checks
- `python3 -m pytest -q pipeline/tests`
- `python3 pipeline/check_history_2018.py --json /tmp/history.json` (the history floor, CONTRACTS.md §E.1)
- Bars: a symbol with no `data/bars/` file is listed as missing, never fabricated (`pipeline/quants/run_quants.py` does this).
