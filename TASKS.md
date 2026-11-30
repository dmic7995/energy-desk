# TASKS.md — Energy Desk Task Register

All times are `America/New_York` (ET). GitHub Actions crons run in UTC and are guarded by `pipeline/tz_gate.py`.

| ID | Task | Layer | Trigger / Schedule (ET) | Inputs | Outputs | Ready Flag |
|---|---|---|---|---|---|---|
| T01 | Live quotes | L1 Actions | Every 30m 07:00–17:30 daily (or hourly) | `data/stocks.json`, `data/lists/*.json` | `data/live/quotes.json` | `prices-live` |
| T02 | Evening bars | L1 Actions | 17:40 daily | `data/bars`, `cpi.csv`, `manifest`, `stocks`, `lists` | `bars`, `manifest`, `summary`, `setups`, `cpi`, yields | `prices-evening` |
| T03 | Stock list rebuild | L1 Actions | 17:35 daily & push to `data/coverage/` | `data/coverage/*.json` | `data/stocks.json` (never touches `data/lists/`) | `stocklist` |
| T04 | RSS pull | L1 Actions | 07:00, 12:00, 17:00 wkdays; 09:00, 15:00, 20:00 wkends | `data/news/state.json` | `work/rss_<ts>.json` | `rss` |
| T05 | Mac news pages | L4 Claude Mac | 07:05, 17:05 wkdays; 15:00 wkends | Browser (Reuters, S&P, Argus) | `work/mac_<ts>.json` on branch `inbox/mac-news` | `mac-news` |
| T06 | News triage | L2 Gemini | On `rss` or `mac-news` ready | `work/rss_*.json`, `work/mac_*.json` | `data/news/feed.json`, `wire/<date>.jsonl`, draft devs | `triage` |
| T07 | News verification | L3 Claude cloud | 12:30 & 18:30 daily | `feed.json`, `developments.json` | Verified rows (`verified_by`), Attention issues | — |
| T08 | SEC/FRED pipeline | L1 Actions | Sun 18:45, EDGAR 20:00, `brief-request` | `data/coverage/queue.json`, `budget.json` | `briefs/data`, `workbooks`, `status` | `sec-fred` |
| T09 | Recon datasets | L1 Actions | After `sec-fred` | `briefs/data` | `data/recon/recon.json`, `cashflow.json` | `recon` |
| T10 | Brief first draft | L2 Gemini | After `sec-fred` + `charts-read` | `briefs/data`, `charts/readings` | Draft briefs | `briefs-draft` |
| T11 | Brief verification | L3 Claude cloud | After `briefs-draft` (cap `brief_cap`/wk) | Draft briefs, `data/` | Verified PDFs | `briefs-verified` |
| T12 | Chart fetch | L4 Claude Mac | On `chart-request` issue | TradingView layout `4GCFMIdR` | `data/charts/snapshots/`, `index.json` | — |
| T13 | Chart reading | L3 Claude cloud | After T12 or upload (cap `chart_cap`) | `data/charts/images/` | `data/charts/readings/<id>.json` | `charts-read` |
| T14 | Undercovered screening | L1 + L2 | On push to `data/undercovered/raw/` | Raw CSVs, `data/exclusions.json` | `undercovered/history.json`, shortlist issue | `undercovered` |
| T15 | Write-ups | L4 Claude Mac | On `writeup-request` issue (max 5) | Filings, inbox facts, Petroleum library | `research/tickers/<TK>/writeups/*.md` | — |
| T16 | Site build + publish | L1 Actions | After `prices-evening`, `triage`, `briefs-verified` | Allowlisted `data/` + `site/src/` | Built `site/dist/` deployed | `site` |
| T17 | Breve export | L1 Actions | 06:55 daily | `summary.json`, `stocks.json`, `feed.json` | `exports/breve/markets.json`, `wire_since.json` | `breve-export` |
| T18 | Healthcheck | L1 Actions | 08:30 & 20:30 daily | `data/_ready/`, `task-runs.jsonl` | Failing issues opened/closed | — |
| T19 | Memoria energy copy | L1/C8 | 22:30 daily | Memoria export | `data/news/inbox_facts/YYYY-MM-DD.json` | — |
| T20 | Weekly review | L3 Claude cloud | Sun 19:30 | `task-runs.jsonl`, healthcheck issues | Runbook PRs | — |
