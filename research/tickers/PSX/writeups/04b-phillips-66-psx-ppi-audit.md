# PSX — Producer-Price Audit: Verified Quarterly Dataset & Findings

**Companion to `claude/04-phillips-66-psx.md`.** Supersedes the annual-level PPI analysis in that doc's Addendum, which was built on annual averages and aggregator-only data. This doc records the verified quarterly dataset, the method, and the findings.

Produced 2026-08-31. Deliverables sent to Daniel (not stored in Project — binary size exceeds the Project token budget; regenerate from this doc if needed):
- `PSX_Producer_Price_Audit.docx` — 7-page article
- `PSX_PPI_Reconciliation.xlsx` — 8-tab workbook, 854 formulas, recalculated clean

---

## 1. Why this was rebuilt

Daniel supplied (a) a Seeking Alpha PSX earnings-history card screenshot (FQ3 2021 – FQ2 2026) and (b) a competing published article — *"Phillips 66 Q2 Review: Refining Boom Unlikely To End Soon"* by **Seeking Profits**, Aug 6, 2026 (article 4932033). Brief: make the output more unique than that article, don't duplicate its material, add an Excel reconciliation marking raw vs. adjusted data, verify earnings/revenue thoroughly, and extend to earlier quarters.

### What the competing article covers (AVOID DUPLICATING)
Forward-looking supply narrative and segment walkthrough: Iran conflict / Strait of Hormuz disruption, Russian output down ~1.4 mb/d, crack spreads ~$60 (author assumes normal $25), refining segment earned $3.1bn vs $392mm LY, realized margin $24.08/bbl, utilization 96%, opex $5.57/bbl, midstream $785mm (+7%), chemicals $404mm vs $20mm LY, FCF $3.6bn ex-WC, gross debt down $6.6bn to $20.6bn / net debt $16.5bn, 2.5% dividend yield, $379mm buybacks, estimates of $25–27 EPS for 2026 and $20–22 for 2027, 10x 2027 earnings, price target $220+, rating buy.

**It does no inflation adjustment, no real-value analysis, no long-history quarterly work, and no GAAP-vs-adjusted reconciliation.** That is the whole differentiation gap, and it is wide.

---

## 2. Data verification sweep — what was actually confirmed

### Sources triangulated
| Layer | Source | Coverage |
|---|---|---|
| GAAP revenue + diluted EPS | Macrotrends (Zacks data) | 2012 Q1 – 2026 Q2 (58 qtrs) |
| GAAP revenue, EPS, net income, segment revenue | stockanalysis.com (S&P Global / Fiscal.ai) | 2021 Q3 – 2026 Q2 |
| Adjusted (normalized) EPS + revenue + consensus surprise | SA earnings-history card (user screenshot) | 2021 Q3 – 2026 Q2 |
| GAAP + adjusted, primary | PSX news releases, investor.phillips66.com | 2017 Q4, 2025 Q2, 2025 Q4, 2026 Q2 |

### Key verification findings
1. **The SA card's "EPS" column is ADJUSTED, not GAAP.** Confirmed exactly against company releases in three quarters: 2025 Q2 $2.38, 2025 Q4 $2.47, 2026 Q2 $9.41. GAAP in those same quarters: $2.15, $7.17, $9.55. This is the single most important verification result — anyone comparing that card to a screener's GAAP series is comparing different metrics.
2. **Revenue definitions differ.** Card revenue exceeds as-reported "total revenues" in all 20 overlapping quarters, mean +$921mm (~+2%). Consistent with the card using "total revenues and other income." The two largest revenue gaps (2022 Q3 +$3,805mm; 2025 Q4 +$2,222mm) are the same two quarters with the largest GAAP-over-adjusted EPS gaps (+$4.70, +$4.67) — one-time gains hitting other income and the bottom line together.
3. **Aggregators disagree on GAAP EPS in 5 of 20 quarters.** Worst case 2025 Q4: Macrotrends $7.14, stockanalysis.com $7.18, **company $7.17**. Also 2022 Q4 ($4.29 vs $3.97) and 2017 Q4 (aggregators $6.17 vs **company $6.25**). No single aggregator treated as authoritative.
4. **Annual figures cross-check clean.** Quarterly sums reconcile to annual: FY2025 revenue 132,376 exact; FY2024 143,153 exact; FY2023 147,399 exact; FY2022 169,990 exact.
5. **Primary-source anchors captured:**
   - 2017 Q4: GAAP $6.25 / adj $1.07; **$2.7bn one-time tax-reform benefit** (deferred tax revaluation).
   - 2025 Q4: GAAP $7.17 / adj $2.47; **$1,978mm net gain on asset dispositions** (65% of Germany/Austria retail business) net of Midstream impairments, LA refinery cessation costs, legal accruals. FY2025 adj EPS $6.44 vs GAAP $10.79.
   - 2026 Q2: GAAP $9.55 / adj $9.41 (only $59mm pre-tax of items); net income $3,847mm, adj earnings $3,788mm. H1 2026: GAAP $10.05 / adj $9.88.

**Caution retained from doc 04:** the generically-named `FY 20XX.pdf` / `QX 20XX.pdf` files in this Project are **TotalEnergies** documents, not PSX. Do not use them for PSX.

---

## 3. Method

- **Deflator:** BLS PPI, Petroleum Refineries, FRED `PCU324110324110` (NAICS 324110, June 1985=100), monthly NSA. Chosen over CPI because it tracks the selling-price level of PSX's own refined-product slate.
- **Formula:** real value (FY2018 $) = nominal × (FY2018 avg refining PPI ÷ period avg refining PPI). **Base = 275.10.**
- **Chained quarterly deflation** — each quarter deflated at its own quarterly index level, then summed for annual figures. Consequence to remember: FY2018 real ≠ FY2018 nominal even in the base year (real EPS $11.67 vs nominal $11.80), because the base is the FY2018 *average*.
- **Real crack-margin proxy:** refining PPI ÷ oil & gas extraction PPI (`PCU21112111`). A ratio of indices — comparable across periods, **not** convertible to $/bbl. High readings during demand collapses (2020 Q1: 1.93x in a quarter PSX lost $5.66/sh) are artifacts of feedstock falling faster than product.

---

## 4. Headline findings (the differentiated content)

### 4a. The revenue paradox — the strongest single finding
**Q2 2026 revenue of $51.0bn is the largest quarter since the 2012 spin-off (rank 1 of 58 nominal), but ranks only 33rd of 58 in real terms ($29.8bn in FY2018 $).** All five largest *real* revenue quarters occurred 2014–2019 (2019 Q4 $34.2bn, 2017 Q4 $33.7bn, 2014 Q2 $33.5bn, 2016 Q2 $33.5bn, 2016 Q4 $33.3bn). The record top line is a price-level artifact — exactly what you'd expect for a margin-driven rather than volume-driven quarter.

### 4b. Real operating EPS IS a record — opposite direction to revenue
Adjusted EPS $9.41 deflates to **$5.50 (FY2018 $) — highest of the 20 quarters with an adjusted series**, 43% above prior best ($3.85, 2022 Q3). YoY: nominal adjusted +295%, **real adjusted +149%** — roughly half the headline surge was price level, half genuine margin capture (2025 Q2 real adj was $2.21).

### 4c. The GAAP leaderboard is topped by accounting events
Real GAAP EPS ranking (58 qtrs): 1) 2017 Q4 $7.00, 2) 2025 Q4 $6.89, 3) 2022 Q3 $6.64, 4) **2026 Q2 $5.58**. All three above it were one-time items — 2017 Q4 adj was only $1.07 vs $6.25 GAAP; 2025 Q4 adj $2.47 vs $7.17; 2022 Q3 adj $6.46 vs $11.16. **Strip special items AND deflate, and 2026 Q2 ranks first.** Doing only one of the two adjustments gives the wrong answer.

### 4d. Real crack-margin regime at a 58-quarter high
Proxy = 2.101x in 2026 Q2, highest of 58 quarters; 14-year median 1.60x; min 1.279x (2014 Q1). Sharpest single-quarter widening in the series (1.457x in Q1 → 2.101x in Q2). **2022 contrast:** the proxy averaged 1.53x through 2022 — *below* its 2018 level of 1.59x — because product and crude rose together. 2022's profit surge was largely price-level; 2026 Q2 is not. Independent of company-reported margins.

### 4e. Annual real series (chained quarterly, FY2018 $)
Real revenue was *higher* in 2012–2014 (~$127bn) than any year since. Real GAAP EPS: 2017 $11.72 and 2018 $11.67 are the peaks; 2022 $13.73 is inflated by the 2022 Q3 one-off; 2025 $10.25. Pre-2021 rows are GAAP-only, so they carry one-offs an adjusted series would remove — flagged in the workbook.

---

## 5. Workbook structure (`PSX_PPI_Reconciliation.xlsx`)

8 tabs, financial-model color convention (blue = hardcoded input, black = formula, green = cross-sheet link, yellow = key assumption), Arial, 854 formulas, recalc clean:

1. `README` — purpose, marking convention, tab guide, sources, method, limitations
2. `RAW_GAAP_Quarterly` — 58 quarters, both aggregators + company column, carve-out flags
3. `ADJ_NonGAAP_Quarterly` — 20 quarters adjusted EPS/revenue/surprise + company verification
4. `DERIVED_Reconciliation` — GAAP vs adj, card vs reported revenue, aggregator-vs-aggregator, per-quarter reading
5. `RAW_PPI_Monthly` — 174 monthly index rows, both series, 2012–2026
6. `DERIVED_PPI_Quarterly` — quarterly averages + crack proxy + YoY
7. `DERIVED_Real_Quarterly` — deflator factors and real revenue/GAAP EPS/adj EPS; base cell drives everything
8. `DERIVED_Annual_Summary` — FY rollup nominal vs real, 2012–2025 + 2026 H1

The base assumption cell (`DERIVED_Real_Quarterly!H2`) is the single lever — change it and the entire workbook re-deflates.

---

## 6. Article structure delivered (`PSX_Producer_Price_Audit.docx`)

Title: **"A Producer-Price Audit Of The Record Quarter."** Framing: a *measurement* question, not a forecasting one — deliberately orthogonal to the competing article's spread-duration forecast. Sections: Summary (4 bullets) → Why A Third Set Of Numbers (the reported/adjusted/real three-layer frame) → Corporate Overview → What The Earnings Card Is Actually Showing (reconciliation) → Deflating The Record (revenue paradox + real EPS record) → The Real Crack-Margin Regime → Cross-Reading Against The Ratio Framework (ties to the silver-ratio work in doc 04; keeps Figure 3 only) → What Would Falsify This → Methodology & Sources.

Three new charts (blue #2a78d6 nominal / orange #eb6834 real): quarterly crack proxy 58 qtrs; nominal vs real adjusted EPS 20 qtrs; GAAP-less-adjusted variance bars.

No new price target and no buy/sell call — the $308.12 technical target is referenced as prior published work only, with an explicit note that this analysis addresses earnings *quality*, not price path. A "What Would Falsify This" section names three testable conditions.

---

## 7. Reusable for other names in the Project

The three-layer method (RAW GAAP → ADJUSTED non-GAAP → PPI-DEFLATED real) plus an industry-matched PPI deflator generalizes directly to the other coverage names. Deflator picks: refiners → `PCU324110324110` (VLO doc 06, PARR doc 11); E&P → `PCU21112111` (APA doc 14, AR doc 07, RRC doc 08, EQT doc 17, AE doc 13); shipping → `PCU483111483111` (FRO doc 16). The workbook skeleton and the "verify the aggregator card against the company release" step are the parts worth repeating every time — the card-is-adjusted finding will recur.
