# Gemini Runbook: Brief First Draft (T10)

Before drafting `<TK>`, refresh Fincept corporate fundamentals, valuation ratios, peers, earnings events, SEC filings, insider activity, and company news additively into `data/briefs/data/<TK>.json`, then render the Mensura-styled HTML stock dossier:
```bash
.venv/bin/python pipeline/fincept_brief_prep.py --tickers <TK>
.venv/bin/python pipeline/render_mensura_brief.py --tickers <TK>
```

Using `data/briefs/data/<TK>.json` (both existing repo fields and the `"fincept"` block: `profile`, `ratios`, `financials`, `events`, `peers`, `sec_filings`, `insider_trading`, `news`) plus `data/charts/readings/*.json` and `data/briefs/pattern_charts.json` for `<TK>`:
1. Draft the structured research brief sections in prose.
2. Cite only numbers present in the JSON files; never invent figures.
3. No buy/sell recommendations or price targets.
4. Write `data/_ready/briefs-draft/<YYYY-MM-DD>.json` for optional Claude Opus thesis review (T11).
