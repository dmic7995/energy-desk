---
name: energy-equity-research
description: "Run SEC/6-K/XBRL fills, PBT cash flows, valuation, or Seeking Alpha notes via pipeline/ scripts and sa_essay_style.md. Do not use for daily Breve briefs or Sierra C++."
---

# Energy equity research

Company-level research for Seeking Alpha articles and Mensura dossiers. In the brief chains this skill supplies `quarterly_history` (SEC-sourced quarters from Q1 2018) and `draft` (article sections).

## Brief stages (run them with `pipeline/brief_pipeline.py`, not by hand)
1. **Prep:** `pipeline/fincept_brief_prep.py --tickers <TK>` writes `data/briefs/data/<TK>.json`. SEC fills: `sec_6k_quarterly.py`, `xbrl_gap_fill.py`, `xbrl_instance_fill.py`, `pbt_text_fill.py` write `data/briefs/quarterly/<TK>.json`.
2. **Dossier:** `pipeline/render_mensura_brief.py --tickers <TK>` writes `data/briefs/summaries/<TK>.json` and the dossier.
3. **Article:** `pipeline/multi_model_brief_builder.py --tickers <TK>` drafts Parts A–D into `data/briefs/parts/` following `pipeline/sa_essay_style.md`.

## Rules
- Peer context: the `universe` block in `data/briefs/figures/<TK>.json` (sector medians, gaps, ranks among listed energy names, as of a stated date). Quote it as-is with its date and sector size; describe position ("above the sector median"), never as a signal to act.
- Primary sources first: SEC filings, press releases, company disclosures. Vendor figures (Fincept, Seeking Alpha cards, TradingView) are a starting point to cross-check, never the final source; they mix GAAP and adjusted bases and derive Q4 by subtraction.
- History floor: revenue, diluted EPS, OCF and FCF, nominal and adjusted, from Q1 2018 or the earliest public quarter (with the filing that proves it). Run `pipeline/check_history_2018.py` before building a brief or workbook.
- An anomalous quarter is explained in one sentence wherever it is shown; a wrong value is replaced with the correct one, never kept.
- Equity returns (buybacks, dividends) are kept separate from debt paydown.
- No buy/sell language. Valuation arithmetic, ratio-implied price matrices and falsification levels only.
- Deal articles: recompute every figure from current closes and confirm the deal has not closed.
- Daniel writes the final prose in his own voice; drafts are the verified structure and numbers.

## Hand-offs
- Deflation and reconciliation follow the `brief-reconciliation` skill.
- Quant findings may be cited only as `data/briefs/runs/<run>/quant_gate.json` allows (`brief-quant` chain).
