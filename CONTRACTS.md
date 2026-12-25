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

