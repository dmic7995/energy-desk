# Seeking Alpha Article Architecture Specification (Daniel Michael / M&T Research Group)

Distilled directly from Daniel Michael's published Seeking Alpha articles in `/Users/danielmichael/Desktop/Articles/Published Articles` (e.g., Frontline PLC, Phillips 66, Range Resources, Cheniere Energy, Amplify Energy). Every brief in `data/briefs/opus_reviews/<SAFE_TK>.md` MUST follow this exact section-by-section and paragraph-by-paragraph blueprint.

## Voice & Evidentiary Rules
- **Authoritative, crisp, unadorned analytical prose.** Short declarative framing sentences backed immediately by hard accounting, filing, ratio, and commodity numbers.
- **Zero fluff, zero fabrication:** Every single dollar amount, percentage, date, multiple, ratio, scenario figure, and SEC filing/event MUST come directly from `data/briefs/summaries/<SAFE_TK>.json` (or `data/briefs/data/<SAFE_TK>.json`). If a specific year's project disclosure is sparse in the dataset, report the verified financial/capital/filing milestones for that year plainly rather than inventing projects.
- **Strict accounting honesty:** Always separate actual returns to equity holders (dividends + buybacks) from creditor debt paydown; always flag subsector PPI-fit caveats (e.g., container-heavy freight PPI vs. crude tankers, oil-heavy extraction PPI vs. gas producers) and any 2020 COVID deflator artifacts; always flag low-beta CAPM distortion or FX/IFRS currency mismatches.

## Exact 4-Section, Paragraph-by-Paragraph Blueprint

```markdown
# <Company Name> (<TICKER>): <Editorial Headline Capturing the Core Thesis>

*<One-sentence italic standfirst summarizing the company's operational trajectory and market setup.>*

## <Company Name> (<TICKER>):

[Paragraph 1 — Corporate Introduction]
Introduce the company: headquarters, listing/exchange, core subsector, exact assets/fleet/basins/segments/services owned and operated (incorporating direct operational facts from `corporate_website_intel` that do not appear in headline news), how it generates revenue (spot vs. contracted/fee-based exposure), and its structural cost profile.

[Paragraph 2 — 2026 Projects & How They Are Going]
Detail concrete 2026 operational projects, acquisitions/divestitures, field/basin/well/fleet developments, royalty relief, capex programs, contracts, and credit-facility actions from `project_context_2024_2026['2026']`, `corporate_website_intel`, `nuntii_and_news_intel` (Nuntii wire + full-text news-source excerpts), and SEC 10-Q/8-K filings — explaining how execution is progressing.

[Paragraph 3 — 2025 Projects & How They Went]
Detail 2025 operational and strategic milestones from `project_context_2024_2026['2025']` paired with FY2025 execution: asset sales/acquisitions, drilling/fleet/refining programs, capex deployed, FCF generation, debt issuance/retirement, and shareholder returns (strictly distinguishing buybacks/dividends from debt reduction).

[Paragraph 4 — 2024 Projects & Foundation]
Detail 2024 operational, regulatory, and strategic milestones from `project_context_2024_2026['2024']` paired with the FY2024 baseline: revenue, capex, FCF, asset base, and balance-sheet setup heading into 2025–2026.

[Paragraph 5 — Thesis Summary]
One tight thesis paragraph summarizing expectations across BOTH fundamentals (real/deflated earnings power, margins, capital discipline, valuation) and technicals (nominal chart structure + benchmark ETF/peer & hard-asset ratio setups).

## Financials

{{CHART:SANKEY}}

[Paragraph 1 — Latest Quarterly Earnings Release & Where Every Dollar Went]
Analyze the latest quarterly earnings release (`quarterly_financials[0]` vs. prior quarters — quarterly basis, NOT yearly) and interpret the quarterly Sankey revenue waterfall shown above: trace where every dollar of quarterly revenue went (dominant cost line % of revenue, D&A, interest, tax, net income/margin) plus quarterly OCF, CapEx, FCF, and equity returns strictly separated from creditor debt paydown.

{{CHART:DEFLATOR}}

[Paragraph 2 — Quarterly Revenue & Cash Flows (Q1 2018+) in Nominal vs. Inflation-Adjusted Bases]
First state clearly WHICH exact deflator was chosen (`ppi_series`, native BLS NAICS/WPU or custom weighted composite `deflator_components`), WHY it matches what the company sells (`deflator_rationale`), and the pre-application check against its quarterly cash-flow basis (`cash_flow_basis_check`). Then interpret the Q1 2018+ Nominal vs. Real Revenue (`ppi_series`), Nominal vs. Real Operating Cash Flow (OCF under both `ppi_series` and `CPIAUCSL`), and Nominal vs. Real EPS (`CPIAUCSL`) trend charts shown above rather than reciting walls of raw numbers (pointing to `<SAFE_TK>_PPI_Reconciliation.xlsx` for the full raw Q1 2018+ live-formula schedules): highlight ordinal rank shifts, CV volatility compression on both Revenue and OCF, whether cash-flow strength is real or price-level illusion, any honest deflator-fit caveat, and any 2020 artifact zone.

## Technical Analysis

{{CHART:NOMINAL_TA}}

[Paragraph 1 — Nominal Price Chart, Tabula Patterns, Relevance & Price Projections]
Interpret the nominal Ichimoku/RSI/MACD + Tabula Mercatuum Pattern & Tri-Peak Fractal chart snippets and pattern projection table shown above (`tabula_pattern_projections['nominal']`): explicitly name each detected pattern (Channel, Double Bottom/Top, Wedge/Triangle, Tri-Peak Base/Top), explain its structural relevance right now, and state the exact measured price projections and invalidation levels derived from those patterns alongside 50/200-DMA, Ichimoku cloud, and RSI(14).

{{CHART:ETF_PEER_RATIO}}

[Paragraph 2 — Stock-to-ETF / Benchmark Corp Ratio Patterns & Nominal Scenario Comparison]
Interpret the Stock ÷ Sector ETF (`etf_tk`) and Stock ÷ Primary Peer (`peer_tk`) Tabula ratio chart snippets and pattern cards (`tabula_pattern_projections['etf_ratio']` and `etf_scenario_matrix`): explain the relevance of any detected ratio patterns and translate their measured ratio targets and 1Y ratio boundaries into exact implied nominal USD stock prices across clean benchmark price levels below, near, and above spot.

{{CHART:HARD_ASSET_RATIO}}

[Paragraph 3 — Stock-to-Hard-Asset Ratio Patterns & Dynamic 100 / 500 Nominal Price Comparison]
Interpret the Stock ÷ Gold (and Stock ÷ Silver for refiners, or Stock ÷ WTI/Henry Hub) Tabula ratio chart snippets and pattern cards (`tabula_pattern_projections['gold_ratio']` and `gold_scenario_matrix`): explain the relevance of detected hard-asset ratio patterns (Tri-Peak Base/Top, Channel, Triangle/Wedge, Double Bottom) and compare implied nominal USD stock prices at today's Gold spot, the **nearest hundred**, the **nearest multiple of $500 below spot**, and the **nearest multiple of $500 above spot** across both 1Y boundaries and pattern-projected ratio targets.

## Conclusions and Outlook

[Paragraph 1 — Integrated Outlook & Measured Price Target / Target Range]
Synthesize the 2024–2026 projects, official corporate website operational details, current Nuntii energy wire & news-source catalysts, real vs. nominal fundamentals (including Fincept FCFE DCF / normalized-beta cross-check, Piotroski F, Altman Z/Z'', and Beneish M), and technical/ratio architecture into a clear **outlook** (constructive, neutral/range-bound, or cautious) and a **measured price target or price target range** anchored explicitly to the nominal pattern projections, ETF/hard-asset ratio scenarios, and valuation bounds, alongside the exact technical/ratio invalidation line.

[Paragraph 2 — Street & Analyst Cross-Check + Undercovered Context]
Compare this outlook and price target range directly against Wall Street sell-side consensus (`recommendation_key`, analyst count, Street low/mean/high targets, recent earnings surprise streak, short interest) and peer multiples (`P/E`, `EV/EBITDA`, `P/B` vs. medians) — stating plainly whether Street analysts fall in line with or diverge from our expectations and why. Close with a concise note on Seeking Alpha Undercovered persistence (`undercovered_archive`, `$65` payout tier) and any data-integrity caveats from `audit_flags`.
```
