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


### E.1 Q1 2018 history rule (mandatory)
Revenue, diluted EPS, operating cash flow and free cash flow, **nominal and inflation-adjusted**, must be present for **every quarter from Q1 2018** through the latest reported quarter, for every ticker. Where a company has no public numbers that far back, the series starts at its **earliest publicly available quarter**, and the history file must say so with evidence:
`"earliest_public_q": "YYYYQn"` and `"earliest_public_basis": "<first filing or prospectus with numbers: form, date, link>"`. A prospectus (S-1, F-1, 424B) or a foreign filing (20-F/6-K, SEDAR+, HKEX) counts as public. A vendor's short window (e.g. a 5-year free feed) is never a reason to start later.
Enforced by `pipeline/check_history_2018.py`, which checks `data/briefs/quarterly/<TK>.json`, the workbook's `RAW_Financials` and `PPI_Quarterly` sheets (the adjusted series are live formulas on these), and the deflator series. A brief or article may not present a trend table that starts later than the floor without stating the gap.

## F. Breve Export (`exports/breve/`)
- `markets.json`: `data/summary.json` + `data/stocks.json` in the exact shape Breve Gather reads.
- `wire_since.json`: feed rows since the last brief, newest first.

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

