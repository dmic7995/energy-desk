# Claude Cloud Runbooks (L3)
- `C1` News verification (T07): verify all new developments, all `Challenges` rows for written tickers, and 20% random sample; set `verified_by: "claude"`; open `Attention:` issue for Challenges.
- `C2` Brief verification (T11): verify every number against `data/`, deflator choice, and chart targets; build final PDF. Build and gate briefs with `pipeline/brief_pipeline.py` (`brief_build.md`).
- `C3` Chart reading (T13): read uploaded/fetched charts into `data/charts/readings/<id>.json` matching Contract D.
- `C7` Weekly review (T20): audit `data/runs/task-runs.jsonl` and healthcheck issues; open PRs for runbook fixes.
- `C8` Memoria energy export: final step of existing Memoria task writing energy/market facts to `data/news/inbox_facts/YYYY-MM-DD.json`.
