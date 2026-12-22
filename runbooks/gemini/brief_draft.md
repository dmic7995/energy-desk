# Gemini Runbook: Mensura × Seeking Alpha Stock Dossier (T10)

> Build briefs with `python3 pipeline/brief_pipeline.py --tickers <TK>` (see `runbooks/claude/brief_build.md`). It runs the commands below as stages of the repo's skill chains and stops at the first failed gate.

Before drafting or refreshing `<TK>`, pull all Fincept Terminal modules (company profile, analyst info, valuation ratios, annual/quarterly/TTM financials, earnings events, subsector peers, SEC EDGAR filings & XBRL quarterly primary facts, Form 4 insiders, Fincept Quality CLI, 3-year QuantStats risk vs. SPY & sector ETF, 5-year daily bars, FRED/BLS macro deflators, and news) into `data/briefs/data/<TK>.json`, then render the Mensura-styled HTML dossier:

```bash
.venv/bin/python pipeline/fincept_brief_prep.py --tickers <TK>
.venv/bin/python pipeline/render_mensura_brief.py --tickers <TK>
```

## Dossier Architecture (§0–§XII)
Every stock brief follows Daniel's Seeking Alpha analytical standard in the **Mensura, Numerus, Pondus** aesthetic:
- **§0. Verification & Data-Integrity Audit:** Primary SEC XBRL `[V]` vs. Fincept vendor `[F]` cross-check, low-beta CAPM distortion check (`β < 0.35`), currency check, earnings-date verification note, and deflator vintage date.
- **§I. The Short Version:** Tight executive scorecard with spot vs. structural anchors, capital allocation verdict, real vs. nominal verdict, valuation/forensic quality, and explicit invalidation line.
- **§II. Corporate Profile & Ownership Footprint:** Business description, subsector classification, shares/float, institutional/insider ownership, and short interest.
- **§III. Where Every Dollar of Revenue Went:** Inline SVG Sankey revenue-to-net-income flow diagram, dominant cost driver callout, and 5-year income statement.
- **§IV. What `<Company>` Did With the Money:** Strict separation of true equity returns (buybacks + dividends) from creditor debt repayment, share count trajectory, and annual FCF chart.
- **§V. Dual-Deflator Real Financial Audit:** Quarterly & annual Revenue deflated by subsector NAICS Industry PPI (real activity) vs. Diluted EPS deflated strictly by `CPIAUCSL` (purchasing power), nominal-vs-real ordinal ranks, CV volatility compression ratio, and (for refiners) the Refining/Extraction PPI crack-margin proxy.
- **§VI. Fincept Valuation, DCF Sensitivity, Forensic Scores & Risk:** Fincept FCFE DCF (Bear/Base/Bull + normalized-beta cross-check + 3×3 discount-rate/terminal-growth grid + market-implied growth), DDM, Graham Number, Altman Z / Z″, Piotroski 9-test grid, Beneish M 8-index model, and Fincept QuantStats 3Y risk/drawdown/capture table.
- **§VII. Multi-Timeframe Technical, Ichimoku & Fractal Frame:** 3-panel Daily Price + Ichimoku Cloud `(9,26,52,26)` + 50/200-DMA + RSI(14) + MACD `(12,26,9)`, "What Is Marked and What Each Mark Is Worth" table, Tri-Peak Fractals, and Mercatuum classical patterns.
- **§VIII. Hard-Asset, Sector & Peer-Pair Ratios:** Single-axis indexed divergence (base = 100 — never dual y-axes), log-scaled `<TK> ÷ Gold` + Gold Scenario Implied Nominal Price Matrix, `<TK> ÷ Silver` / `WTI` / `NG` / `Primary Peer` / `Sector ETF`, and 1Y correlation/dispersion stats.
- **§IX. What Everyone Else Expects & Peer Valuation Matrix:** Street consensus range, 6-peer valuation comparison + EV/EBITDA chart, and earnings surprise record.
- **§X. Everything That Actually Happened, Newest First:** Unified chronology separating primary SEC filings & Form 4s from Memoria letters and market news.
- **§XI. What Would Break This & Ratios Worth Running Next:** Checkable falsification triggers, ROI-ordered follow-up ratios, and charting mechanics note.
- **§XII. Method, Caveats & Source Provenance:** Exact Fincept scripts, SEC CIK, FRED/BLS series IDs, vintage dates, and editorial disclaimer.

## Non-Negotiable Rules
1. Cite only numbers present in the JSON/CSV/EDGAR files; never invent figures.
2. Never issue buy/sell recommendations or price targets (frame strictly as valuation arithmetic, ratio-implied nominal matrices, and checkable falsification criteria).
3. Never deflate EPS by an industry PPI (use `CPIAUCSL` for purchasing power; industry PPI for Revenue only).
4. Never lump creditor debt paydown into shareholder equity returns.
5. Write `data/_ready/briefs-draft/<YYYY-MM-DD>.json` if handing off for optional Claude Opus thesis review (T11).
