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
Stages: `prices-live`, `prices-evening`, `stocklist`, `rss`, `mac-news`, `triage`, `sec-fred`, `recon`, `briefs-draft`, `briefs-verified`, `charts-read`, `undercovered`, `site`, `breve-export`.

## B. News Row (`data/news/feed.json` & `data/news/wire/YYYY-MM-DD.jsonl`)
Fields: `id` (`f###`), `ts`, `tickers[]`, `handle`, `tier` (`Reuters|Newswire|Specialist|Other`), `kind` (`Earnings|Deal|Rating|Operations|Capital return|Management|Contract|Policy|Market`), `text`, `url`, `dev_id`, `summary`, `points[2-3]`, `why`, `triaged_by`, `verified_by`.

## C. Development Row (`data/news/developments.json`)
Fields: `id` (`n###`), `date`, `ticker`, `headline`, `context`, `read` (`Supports|Challenges|Mixed|Neutral`), `source`, `url`, `channel`.

## D. Chart Reading (`data/charts/readings/<id>.json`)
Fixed schema: `chart_id`, `ticker`, `kind`, `tf`, `denom`, `asset_id`, `chart_date`, `analyzed_at`, `by`, `timeframe`, `close_on_chart`, `summary` (120–220 words), `trend`, `patterns[]`, `levels[4-8]`, `momentum`, `ichimoku`, `targets[]`, `watch[2-4]`, `vs_scan`, `validation{matches, seen, note}`, `confidence`.

## E. Brief Data, Workbooks, Recon, Cashflow
Preserves the exact shapes written by `prep.py` and `recon_upd.py`.

## F. Breve Export (`exports/breve/`)
- `markets.json`: `data/summary.json` + `data/stocks.json` in the exact shape Breve Gather reads.
- `wire_since.json`: feed rows since the last brief, newest first.

## G. Run Record (`data/runs/task-runs.jsonl`)
One JSON object per line: `{task, run_id, owner, started_at, finished_at, status, minutes, tokens_in, tokens_out, notes}`.
