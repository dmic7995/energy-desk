# CONTRACTS.md — Data Contracts & Schemas

Every handoff is a file plus a ready flag. A consumer starts only when the flag for its input exists and is newer than its own last output. Formal JSON Schemas live in `pipeline/schemas/`.

## A. Ready Flags (`data/_ready/<stage>/<YYYY-MM-DD>.json`)
```json
{
  "stage": "prices-evening",
  "date": "2026-11-29",
  "tz": "America/New_York",
  "produced_at": "2026-11-29T22:45:00Z",
  "produced_by": "actions",
  "files": ["data/summary.json", "data/manifest.json"],
  "rows": {"series": 113},
  "unreachable": [],
  "notes": ""
}
```
Stages: `prices-live`, `prices-evening`, `stocklist`, `rss`, `mac-news`, `triage`, `sec-fred`, `recon`, `briefs-draft`, `briefs-verified`, `charts-read`, `undercovered`, `site`, `breve-export`, `universe`.

## B. News Row (`data/news/feed.json` & `data/news/wire/YYYY-MM-DD.jsonl`)
Fields: `id` (`f###`), `ts`, `tickers[]`, `handle`, `tier` (`Reuters|Newswire|Specialist|Other`), `kind` (`Earnings|Deal|Rating|Operations|Capital return|Management|Contract|Policy|Market`), `text`, `url`, `dev_id`, `summary`, `points[2-3]`, `why`, `triaged_by`, `verified_by`.

## C. Development Row (`data/news/developments.json`)
Fields: `id` (`n###`), `date`, `ticker`, `headline`, `context`, `read` (`Supports|Challenges|Mixed|Neutral`), `source`, `url`, `channel`.

## D. Chart Reading (`data/charts/readings/<id>.json`)
Fixed schema: `chart_id`, `ticker`, `kind`, `tf`, `denom`, `asset_id`, `chart_date`, `analyzed_at`, `by`, `timeframe`, `close_on_chart`, `summary` (120–220 words), `trend`, `patterns[]`, `levels[4-8]`, `momentum`, `ichimoku`, `targets[]`, `watch[2-4]`, `vs_scan`, `validation{matches, seen, note}`, `confidence`.

## E. Brief Data, Workbooks, Recon, Cashflow
Preserves the exact shapes written by `prep.py` and `recon_upd.py`.


### E.1 Q1 2018 history rule (mandatory)
Revenue, diluted EPS, operating cash flow and free cash flow, **nominal and inflation-adjusted**, must be present for **every quarter from Q1 2018** through the latest reported quarter, for every ticker. Where a company has no public numbers that far back, the series starts at its **earliest publicly available quarter**, and the history file must say so with evidence:
`"earliest_public_q": "YYYYQn"` and `"earliest_public_basis": "<first filing or prospectus with numbers: form, date, link>"`. A prospectus (S-1, F-1, 424B) or a foreign filing (20-F/6-K, SEDAR+, HKEX) counts as public. A vendor's short window (e.g. a 5-year free feed) is never a reason to start later.
Enforced by `pipeline/check_history_2018.py`, which checks `data/briefs/quarterly/<TK>.json`, the workbook's `RAW_Financials` and `PPI_Quarterly` sheets (the adjusted series are live formulas on these), and the deflator series. A brief or article may not present a trend table that starts later than the floor without stating the gap.

## F. Breve Export (`exports/breve/`)
- `markets.json`: `data/summary.json` + `data/stocks.json` in the exact shape Breve Gather reads.
- `wire_since.json`: feed rows since the last brief, newest first.
- `energy_universe.json`: the Energy Universe summary for Breve (§J): sector medians, 1-month leaders and laggards, unusual volatility, most oil-sensitive names, farthest below the 52-week high, and the coverage list's figures. Names with under $1 million traded a day, stale or erratic prices are left out. Neutral wording only.

## G. Run Record (`data/runs/task-runs.jsonl`)
One JSON object per line: `{task, run_id, owner, started_at, finished_at, status, minutes, tokens_in, tokens_out, notes}`.

## H. Brief Runs (`data/briefs/runs/<run_id>/`, not committed)
Written by `pipeline/brief_pipeline.py`. Per stage: `<stage>.packet.md` (the compiled skill packet), `<stage>.log`, and the gate report `<gate>_gate.json`:
`{gate, checked_at, status: pass|fail, failed[], tickers: {<TK>: {fail[], warn[], ...}}}`. Extra fields by gate:
- quant: `bars_last`, and `cite: {<module>: {citable, caveat|reason}}`.
- recon: `deflator`, `method`, `must_disclose[{why, any_of[]}]` (enforced by the draft gate), `holdout`.
- draft: `unmatched_numbers[]`, `wording[]`.
`run.json`: `{run_id, tickers, model, library: {path, commit, pin}, started_at, finished_at, status, stages[{stage, chain, packet, skills[], pruned[], commands[], gates[], status}]}`.

## I. Derived Figures (`data/briefs/figures/<TK>.json`)
Written by `pipeline/brief_figures.py` from the summary: `quarters{<qkey>: {<line>_pct_of_revenue, <line>_change_vs_<qkey>_pct}}`, `annual{<year>: ...}`, `price_levels{close, close_vs_<level>_pct, <level>_vs_close_pct}`, `deflator_ratios{}`. Drafts quote these instead of computing ratios.

## J. Energy Universe (`data/universe/`)
- `energy.json` (`pipeline/energy_universe.py`, weekly): every SEC filer with a listed ticker (NYSE, Nasdaq, CBOE, OTC, TXSE; no preferreds, units or warrants) whose SIC code is an energy industry (1311, 1381, 1382, 1389, 3533, 2911, 2990, 4610, 4612, 4613, 4922, 4923, 5171, 5172, 1221, 1222), plus every ticker in `data/stocks.json`. Fields per member: `ticker`, `yahoo`, `name`, `cik`, `exchange`, `sic`, `sector`, `coverage`. Top level: `as_of`, `stale`, `provenance`, `sic_sectors`, `counts_by_sic`. A run that finds under 80% of the last run's members keeps the last list and sets `stale` with `stale_reason`.
- `metrics.json` (`pipeline/universe_metrics.py`, each evening): Polars over daily prices since 2018-01-01 from the Yahoo Finance chart API, fetched in full each run (adjusted closes shift at every dividend and split) and not committed. Per member, the last trading day's `ret_1w`, `ret_1m`, `ret_3m`, `ret_12m`, `mom_12_1`, `vol_20`, `vol_60`, `vol_ratio`, `dd_52w`, `max_dd`, `beta_wti`, `corr_wti`, `beta_hh`, `corr_hh`, `beta_xle`, `beta_spx`, `adv_20`, plus `close`, `first_date`, `last_date`, `days`; definitions are in the file's `definitions`. Oil and gas are USO and UNG (Yahoo's continuous futures jump at each roll), XLE and the S&P 500 (`^GSPC`) complete the benchmarks, each placed on the stock's own trading days. A metric whose window isn't full is null, never estimated. `stale` marks a ticker whose last price is over 7 days old; `erratic` one with 60-day volatility over 300%. Both are left out of the sector medians (`sectors`) and the Breve summary. Members with no prices are listed in `missing` with the reason. A run that prices under 80% of the last run's tickers exits non-zero and leaves the file as it was.
- `analytics.json` (`pipeline/universe_analytics.py`, called by `universe_metrics.py` on the same prices): weekly series since 2019 (last trading day of each week) plus the latest day. A sector index is the cumulative median daily return of its members and needs 5 members with a return that day; stale and erratic names are left out; "Coverage (other)" counts in `All` only.
  - `breadth`: per sector, `pct_above_200d`, `new_highs`, `new_lows` (252-day), `dispersion_1m` (interquartile range of 21-day returns, percentage points); `latest`.
  - `correlation`: rolling 60-day correlation of each sector index with USO, UNG and the S&P 500 (`sectors`), `regimes` (weeks when the oil correlation exceeded the S&P 500 one: share, current, segments), `matrix_60d` and `matrix_252d`.
  - `reactions`: per EIA inventory series, the surprise (week's change minus the mean change for that ISO week over the 5 prior years, at least 3; no consensus data), the release-day return of each sector and of USO or UNG (petroleum Wednesday, gas Thursday after the week ends; the next trading day if markets were shut, so holiday-delayed releases fall a day off), OLS `slope` per 1 SD of surprise (full-sample SD), `t`, `corr`, means by surprise third, and the `points`.
  - `crack`: Gulf Coast 3-2-1 crack in $/bbl from EIA spot prices republished by FRED (`DCOILWTICO`, `DGASUSGULF`, `DDFUELUSGULF` in `data/fincept/fred_series.json`, refreshed weekday evenings by `fred-refresh.yml`), gasoline and diesel cracks, the refining index, 5-year percentile, and the weekly OLS fit of refining returns on crack changes. Missing FRED series give `missing` with the reason.
- `fundamentals.json` (`pipeline/universe_fundamentals.py`, weekly): SEC XBRL company facts for every member with a CIK (one row per CIK), US dollars only (other currencies listed, not summed). Revenue, net income, operating cash flow, capex (largest of the standard capex tags for the period, never a sum), FCF, debt and cash by fiscal year since 2018, mapped to the calendar year holding the middle of the fiscal year; TTM from four consecutive quarters (quarters derived from year-to-date figures; a year whose quarters miss the annual figure by over 2% loses its quarters), else the latest fiscal year within 15 months; FCF yield on cover-page shares × last close. Latest filing wins for a restated period. `sectors`: sums with the number of filers, growth on companies present in both years (none for 2018), capex / OCF over companies reporting both, revenue in 2018 prices with the industry-matched PPI (`DEFLATOR` in the script; none for oilfield equipment or marketing) and the R² of revenue growth on price growth (≥ 0.95: real revenue is mostly volume and must be called that). Company-specific tags are not read: affected companies are flagged. Under 80% of the last run's companies with data: the old file is kept.
- Raw prices never reach the public site; `site/build.py` publishes `energy.json`, `metrics.json`, `analytics.json` and `fundamentals.json` only (VII. Universe tab and its sub-tabs).


## K. Rates & Risk (`data/rates/`, `data/fx/`, `data/risk/`)
- `rates/ust_par.csv`, `rates/curve.json` (`pipeline/rates_curve.py`, W22 each weekday evening): US Treasury Daily Par Yield Curve Rates from home.treasury.gov, every published day since 1990, one column per tenor (blank where the Treasury published none). Bootstrap: tenors up to 6 months are bills and their yields are zero rates (semi-annual); from 1 year, par yields are interpolated linearly at half-year nodes and stripped in order; discount factors are log-linear between nodes. A par bond priced on the curve returns 100 (tested). `curve.json`: `par`, `nodes` (`t`, `df`, `zero_sa`, `zero_cc`, `fwd_6m`), `compare` (1w, 1m, 1y), `history` (columnar: daily since 2018, Fridays before), `example_bond` (10-year 4% bond settling on the curve date; 91.87 on 24 Dec 2026), `brief_inputs` (3M, 10Y and 30Y par, 10-year continuous zero, 10y–2y and 10y–3m slopes). Rows merge by date; a run never writes fewer days than stored.
- `rates/swaps_history.csv`, `rates/energy_swaps_history.csv`, `rates/swaps.json` (`pipeline/swaps_dtcc.py`, W22): DTCC Public Price Dissemination cumulative CFTC reports (rates and commodities), one zip per day; DTCC keeps about a year, so history starts there. Curve trades: product `NA/Swap OIS USD` with a SOFR underlier, action NEWT and event TRAD, not cancelled by an EROR row in the same file, not in a package, effective no more than 7 days after execution, maturity within 0.08 years of a standard tenor, fixed rate 0–20%. Per tenor and day: `trades`, `median`, `p25`, `p75`, `notional_musd` (capped prints at the cap). The history chart uses a tenor's median only with 5 or more trades. Spreads are swap minus the interpolated Treasury par yield, in basis points. Energy swaps: families by contract subtype (crude oil, natural gas Europe, natural gas US & other, distillates, gasoline, NGLs; vegetable oils excluded), trades counted, prices summarised per reported price unit (main unit always, others with 3+ priced trades), quantities summed except single trades of 1e10 units or more (`qty_dropped`). 10-year median on 23 Dec 2026: 4.66%.
- `fx/ecb_reference.csv`, `fx/var.json` (`pipeline/fx_var.py`, W22): ECB euro foreign exchange reference rates (full history zip) for USD, GBP, JPY, CHF, CAD, AUD, NOK, SEK, DKK, CNY, INR, BRL, MXN, KRW, ZAR. EUR is the euro. Dollar crosses are USD-per-EUR over X-per-EUR. Backtest: daily log returns of USD per unit (long the currency), VaR(t) = 1st percentile (linear) of the previous 250 returns with t excluded, a break when the return is below VaR(t); Kupiec proportion of failures, Christoffersen independence and conditional coverage, Basel traffic light on the last 250 days. Euro-dollar on 24 Dec 2026: 101 breaks against 69.1 expected over 6,914 test days. A download with under 98% of the stored days is refused.
- `risk/vix_ovx.csv`, `risk/factors_daily.csv`, `risk/volatility.json` (`pipeline/vol_factors.py`, W22): Cboe VIX (since 1990) and OVX (since 2009) history; Kenneth R. French daily Fama-French 5 factors (2x3), momentum and the 49-industry `Oil` and `Coal` portfolios since 2015, as decimal returns (French publishes monthly with a lag). Regimes: percentile rank against the previous 1,260 trading days, today excluded; calm below 1/3, stressed above 2/3. The same Cboe series are written to `data/bars/VIX.csv` and `data/bars/OVX.csv` for Tabula Mercatuum.
- `risk/universe_risk.json` (`pipeline/universe_risk.py`, called by `universe_metrics.py` on its prices, W21): per member, `factors` (OLS on 3 years of daily excess returns over the French dates, at least 250 days: market, size, value, profitability, investment, momentum, and `oilx` = Oil industry excess return minus the market's; t-statistics, R², annualised alpha, window, n), `var` (same backtest as FX on log returns since 2018), and for foreign issuers `fx` (weekly Thursday–Wednesday regression on the S&P 500 and the dollar value of the home currency since 2018; currencies without an ECB rate are listed as unavailable). `thin` marks stale, erratic or under-$1M-a-day series, left out of sector medians, OVX regime averages and the site tables. `sectors`: median betas, median R², median break rate, mean daily return of the median member on calm, normal and stressed OVX days (same day, descriptive). `rf` repeats the Treasury `brief_inputs`.
- Briefs: `pipeline/brief_figures.py` adds a `risk` block (risk-free inputs, factors, VaR, FX, sector median betas) to `data/briefs/figures/<TK>.json`. A draft citing a beta gives its window and n; a VaR figure gives breaks against expected.
- Tabula Mercatuum (`pipeline/mercatus.py`): US1M, US6M, US1Y, US3Y, US7Y and US20Y from `ust_par.csv`; USSW2, USSW5, USSW10 and USSW30 from `swaps_history.csv`; VIX and OVX listed from `data/bars/` (no fetch in mercatus).
- `site/build.py` publishes `curve.json`, `swaps.json`, `var.json`, `volatility.json` and `universe_risk.json` (VIII. Rates & Risk); the CSV stores stay in the repository only.

## L. Liquidity Desk (`data/liquidity/`, `data/briefs/liquidity/`, `data/lists/priority.json`)
Built by `pipeline/liquidity/` in W19 (`.github/workflows/liquidity.yml`); method `research/liquidity/METHOD.md`.

| File | Contents |
|---|---|
| `raw/<source>.json` | `{provenance, rows}` per source. A refetch with fewer than 95% of the stored rows is not saved. |
| `bars/<ES\|NQ\|CL\|GC\|ZN\|6J>.csv` | Finished sessions only. Columns: `date,open,high,low,close,volume`. |
| `history.csv` | One row per Fedwire business day since 2017-10. Point in time: reserves count from the Friday after the H.4.1 Wednesday. |
| `calendar.json` | `days[]`: `date`, `events[]`, `net_bn`, `net_label`, `direction`, `pct_of_reserves`, `rrp_cover`, `flags`, `buyback`. Each event has `kind`, `title`, `net_bn`, `label` (known / announced / estimated), `detail` and `source`. |
| `regime.json` | `items[]`: `key`, `value`, `unit`, `as_of`, `source`, `confidence`. Also `state` (funding, buffer, at_ceiling) and `summary[]`. |
| `buybacks.json` | `companies[]`: rank, cap, shares source, `windows[]`, `next`, buybacks. `daily[]`: blackout share for `top50`, `top50_nasdaq` and `coverage`. Also `rule` and `caveats`. |
| `swing_study.json` | Pre-registration version and hash, `tests[]` (contract × event × window: discovery and holdout n, pct, CI, p, q_bh, verdict, and `live`: events since the lock, n and how many wider, no p-value), and `contracts{}`. |
| `analytics.json` | Descriptive only (METHOD.md §5b). `stress[]`: `key`, `label`, `unit`, `tighter`, `value`, `as_of`, `pct_rank`, `stress` (0–100, 100 = tightest), `since`, `n`, `spark`, `source`. `rate_gauge`, `regime_history` (`funding`/`buffer` runs and current spell), `events[]` (next date by the pre-registered definitions, replicated results, `live`), `flows_weekly[]`. |
| `brief/latest.{json,md,html}`, `brief/archive/<date>.*`, `brief/sent.json` | The morning brief. `figures[]` lists every printed number with its source and label. `sent.json` holds dates and counts, never addresses. |
| `contracts/<C>.{json,md,html}` | Contract briefs, in the same `figures` format. |
| `data/briefs/liquidity/<TK>.json` | Per-ticker context read by the equity draft (`brief-liquidity` stage). |
| `data/lists/priority.json` | `order` (contracts, then coverage by top-50 membership and buyback yield), `most_affected`, `reasons`. |

Gates:
- `python -m pipeline.liquidity.check data|buybacks|study`
- `python pipeline/brief_gates.py contract --tickers morning ES NQ CL GC ZN 6J`
- `python pipeline/brief_gates.py liquidity --tickers <TK>`

The pre-registration (`research/liquidity/prereg.yml`) is locked by sha256 in `PREREG_LOCK.json`. Changing it needs Daniel's approval and a new lock.

Email secrets, set only in GitHub Actions: `LIQUIDITY_BRIEF_TO`, `MAIL_USERNAME`, `MAIL_APP_PASSWORD`, and optionally `MAIL_SMTP_HOST`, `MAIL_SMTP_PORT`, `MAIL_FROM`.

