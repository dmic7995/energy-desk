# Gemini Runbook: News Triage (T06)

Read the latest `work/rss_*.json` and/or `work/mac_*.json` batch.
1. Filter to items bearing on Daniel's covered tickers, queue tickers, crude/gas/LNG, refining, tankers, oilfield services, or macro rates/FX.
2. Deduplicate across sources, preferring: Reuters > S&P Global > Argus > EIA > Specialists.
3. For each kept item, emit a JSON object validating against `pipeline/schemas/feed_row.json` with `triaged_by: "gemini"`, `verified_by: null`, 2–3 bullet `points`, and a `why` clause tying to specific tickers.
4. For corporate events affecting a covered ticker, emit a draft row validating against `pipeline/schemas/development_row.json`.
5. Write `data/_ready/triage/<YYYY-MM-DD>.json`.
