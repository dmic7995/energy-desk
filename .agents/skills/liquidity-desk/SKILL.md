---
name: liquidity-desk
description: "Run the liquidity desk: Treasury/Fed cash calendar, money-market regime, buyback windows, the pre-registered swing-range study, contract and morning briefs (pipeline/liquidity/, W19). Not for equity valuation or EIA feeds."
---

# Liquidity desk

Dated cash events that move bank reserves, how big each is and how sure the figure is; the regime they land in; estimated buyback windows for the top 50 US companies and the coverage list; a pre-registered test of whether ES, NQ, CL, GC, ZN and 6J trade in wider multi-day ranges around those dates; and the briefs built from all of it. Method: `research/liquidity/METHOD.md`. This is research, never a trade call.

## Commands (repo root)
| Step | Command | Output | Gate |
|---|---|---|---|
| Fetch and build | `python -m pipeline.liquidity.build` (`--no-fetch` to rebuild) | `data/liquidity/{raw,bars}/`, `history.csv`, `calendar.json`, `regime.json`, `status.json` | `python -m pipeline.liquidity.check data` |
| Buyback windows | `python -m pipeline.liquidity.buybacks` (SEC_USER_AGENT) | `data/liquidity/buybacks.json` | `python -m pipeline.liquidity.check buybacks` |
| Swing study | `python -m pipeline.liquidity.swing_study` | `data/liquidity/swing_study.json` | `python -m pipeline.liquidity.check study` |
| Analytics (descriptive) | `python -m pipeline.liquidity.analytics` (end of `build`; again after the study in W19) | `data/liquidity/analytics.json`: stress map, rate gauge, regime history, event tiles, weekly flows (METHOD.md §5b) | `python -m pipeline.liquidity.check data` |
| Briefs | `python -m pipeline.liquidity.briefs morning\|contracts\|tickers\|priority\|all` | `data/liquidity/brief/`, `contracts/`, `data/briefs/liquidity/`, `data/lists/priority.json` | `python pipeline/brief_gates.py contract --tickers morning ES ...`; `... liquidity --tickers XOM ...` |
| Email | `python -m pipeline.liquidity.mail` (secrets only) | once per day; `brief/sent.json` holds counts, never addresses | — |
| Probe | `python -m pipeline.liquidity.sources --probe` | `data/liquidity/probe.json` | — |

W19 (`.github/workflows/liquidity.yml`) runs `morning` (due 7:20 AM CT; a Claude scheduled task dispatches it, two crons back it up), `build` (evening, everything) and `study`. The shell here cannot reach the sources; test on a runner.

## Rules that bite
- **Sources of record.** Auctions come from TreasuryDirect (TA_WS). Fiscal Data's `auctions_query` lagged by two months in Dec 2026 and is kept for history only. FRED `WRESBAL` and `WTREGEN` are week averages; use `WRBWFRBL` and `WDTGAL` for Wednesday levels. The NY Fed repo search endpoint answers HTTP 400, so use `lastTwoWeeks` plus FRED `RPONTSYD` for history.
- **Maturities.** Treasury states the publicly held amount maturing once for bills and once for notes and bonds together. It sits on every row of that date: sum the two groups, never the rows. Dedupe auctions by (CUSIP, issue date).
- **Cross-check every build.** The auction-based net must track the Daily Treasury Statement's net debt cash, with correlation ≥ 0.9; the data gate fails below that.
- **Labels.** known / announced / estimated on every amount. A day takes its weakest part. Estimated issues repeat each term's cycle at its last size.
- **Analytics are descriptive.** Percentiles rank today against each series' own history (levels that drift, like reserves, as changes). Event tiles reuse `swing_study.event_dates`; "since the lock" adds no p-value. Never present a stress percentile as a forecast.
- **Pre-registration.** `research/liquidity/prereg.yml` is locked by hash in `PREREG_LOCK.json`, and the study stops if they differ. Changing it needs Daniel's approval, a new version and a new lock. Never loosen a gate or a threshold to get a result.
- **Futures rolls.** The primary outcome is the daily log range: high and low come from one contract, so it is roll-immune. Swings across a suspected roll gap are dropped (`ml4t-continuous-futures`).
- **Point in time.** Deciles come from the previous 252 business days, and baselines end three sessions before the event. Reserves are used from the Friday after the Wednesday they describe.
- **Buybacks.** Blackouts are estimates from one rule. Multi-class companies get their cover shares from the XBRL instance, because company facts drops dimensional facts; Berkshire's A shares count ×1,500. 20-F/40-F filers get no window.
- **Email recipients live only in the `LIQUIDITY_BRIEF_TO` secret.** Never print or commit an address.

## Shared skills for details
`treasury-liquidity` (endpoints, publication times, field meanings), `buyback-windows` (estimating blackouts from filings), `event-study-ranges` (matched controls, BH, holdout), `sec-edgar-filings`, `fred-prices`, and the ml4t skills named above.
