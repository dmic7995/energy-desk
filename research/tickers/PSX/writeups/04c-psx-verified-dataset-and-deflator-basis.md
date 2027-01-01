# PSX — Verified Dataset, Deflator Basis, and Dual-Base Deflation

**Supersedes the data in `claude/04b-phillips-66-psx-ppi-audit.md`.** That doc's findings were built on an unverified Macrotrends GAAP series and a single FY2018 deflation base. Both have now been corrected. Deliverable: `PSX_PPI_Reconciliation_Consolidated.xlsx` (7 tabs, 1,316 formulas, recalc clean), sent 2026-09-01.

---

## 1. THE DEFLATOR BASIS (investigated and verified)

**Series:** BLS Producer Price Index by Industry: **Petroleum Refineries**, FRED `PCU324110324110`, NAICS industry **324110**.
- **Index base period: JUNE 1985 = 100** (verified on the FRED series page). This is the index's internal base — distinct from the deflation base periods chosen for the analysis.
- Not seasonally adjusted; monthly; series begins June 1976.
- Measures **net output prices received by domestic producers** in petroleum refining — the industry's own selling prices for gasoline, distillates, jet fuel, residual fuel, asphalt. It is an **output-price index**, not a margin or cost index.

**Second series (crack proxy):** BLS PPI by Industry: **Oil and Gas Extraction**, FRED `PCU21112111`, NAICS **2111** (NOT 211111 or 211121 — earlier docs had this wrong).
- **Index base period: DECEMBER 1985 = 100** — *different from the refining series.*

### The base-mismatch problem (important, previously missed)
The crack proxy divides two indices built on **different base months**. Its absolute level is therefore an artifact of those base choices and carries **no economic meaning** — "2.10x" does *not* mean product prices are 2.1× feedstock prices. Only the proxy's **variation over time** is interpretable, and comparisons must be ratio-to-ratio (e.g. 2026 Q2 sits **30.9% above the 14-year median of 1.605**), never stated as a level. Any published version must carry this caveat.

### Why this deflator, not CPI/PCE/GDP
CPI-U prices a consumer basket dominated by housing/services/food, of which motor fuel is a few percent — it answers "what could this revenue buy a household," the wrong question. PCE and the GDP deflator are economy-wide with the same mismatch (and the GDP deflator is value-added, not gross-output). The refining PPI is the price level sitting *inside* the reported figures: revenue = product volume × product price, and this index is that price.

### Caveat on deflating EARNINGS
Revenue deflation is clean (revenue is literally price × volume). **Earnings are a spread, not a price**, so deflating EPS by an output-price index answers "what is this EPS worth at a constant product-price level," not "how wide was the margin." Margin claims must rest on the crack proxy, not deflated EPS.

### Other limitations
Geographic mismatch (BLS covers US producer prices; PSX runs European refineries); mix mismatch (industry aggregate basket ≠ PSX's slate); revision risk (~4 months after first print).

**Vintage discrepancy observed:** the FRED series landing page showed June 2026 refining PPI as **448.663** while the full observations table returned **449.424** (0.17% apart; likely stale render or vintage difference). Workbook uses 449.424. Re-pull before publication.

---

## 2. DATA VERIFICATION — 8 CORRECTIONS APPLIED

Twelve quarters were verified against Phillips 66 press releases. **A systematic aggregator defect was found: Macrotrends is accurate in Q1–Q3 and wrong in Q4.** It was wrong in **7 of the 8 Q4s** checkable, by up to $0.32/share. Likely mechanism: vendors derive Q4 as full-year minus nine months, compounding rounding/restatement differences, whereas Q1–Q3 come straight from the 10-Q.

| Quarter | Macrotrends | stockanalysis | **Company (verified)** | Correction |
|---|---|---|---|---|
| 2012 Q4 | 1.11 | — | **1.11** | none ✓ |
| 2017 Q4 | 6.17 | — | **6.25** | +0.08 |
| 2018 Q4 | 4.71 | — | **4.82** | +0.11 |
| 2019 Q4 | 1.63 | — | **1.64** | +0.01 |
| 2020 Q2 | -0.33 | — | **-0.33** | none ✓ |
| 2021 Q4 | 2.89 | 2.88 | **2.88** | -0.01 |
| 2022 Q3 | 11.16 | 11.16 | **11.16** | none ✓ |
| 2022 Q4 | 4.29 | 3.97 | **3.97** | **-0.32** |
| 2024 Q4 | 0.06 | 0.00 | **0.01** | -0.05 |
| 2025 Q2 | 2.15 | 2.15 | **2.15** | none ✓ |
| 2025 Q4 | 7.14 | 7.18 | **7.17** | +0.03 |
| 2026 Q2 | 9.55 | 9.55 | **9.55** | none ✓ |

**Source hierarchy now applied as a formula:** company release > stockanalysis.com > Macrotrends.

**Residual risk:** six Q4s could not be verified (2013, 2014, 2015, 2016, 2020, 2023) — flagged `FLAG-Q4`. Revenue is **not** primary-verifiable: PSX press releases publish no total-revenues line (it appears only in the 10-Q/10-K). Both aggregators agree exactly on revenue in all 20 overlapping quarters; pre-2021 revenue is single-sourced.

**Verified special-item causes:**
- 2022 Q3: **$3,013mm gain on consolidation** (DCP Midstream / Gray Oak merger) — previously unverified.
- 2025 Q4: $1,978mm net gain on asset dispositions (65% of Germany/Austria retail).
- 2017 Q4: $2.7bn tax-reform deferred-tax benefit; adjusted EPS only **$1.07** vs $6.25 GAAP.
- 2024 Q4: $230mm pre-tax accelerated depreciation, LA Refinery.

**Adjusted series extended backward** via spot verification: 2017 Q4 $1.07, 2018 Q4 **$4.87**, 2019 Q4 $1.54, 2020 Q2 -$0.74. Verified FY adjusted EPS: 2018 $11.71, 2021 $5.70, 2022 $18.79, 2024 $6.15, 2025 $6.44.

---

## 3. DUAL-BASE DEFLATION

- **Base A = 2012 Q1** (first quarter in the table), quarterly avg refining PPI **392.667**
- **Base B = 2026 Q2** (most recent quarter), quarterly avg refining PPI **470.467**
- Formula: real = nominal × (base-period PPI ÷ period PPI); chained quarterly (each quarter deflated at its own level).

**Base invariance proven in the workbook** (`ANNUAL_DualBase` column L): real revenue re-indexed to 2012=100 under each base is identical to 7 decimals, difference exactly 0.00 in all 15 rows. **Base choice is presentational scaling only — no ranking, ratio or growth rate depends on it.** This is the answer to anyone who claims the conclusions are base-dependent.

---

## 4. REVISED FINDINGS (corrected data)

**Unchanged:**
- 2026 Q2 revenue ranks **1st of 58 nominal, 33rd of 58 real**. Top-5 real revenue quarters all 2014–2019.
- Crack proxy 2026 Q2 = **2.101, highest of 58**, 30.9% above the 14-year median.
- Real GAAP EPS order: 2017 Q4 > 2025 Q4 > 2022 Q3 > 2026 Q2 — all three above it driven by accounting events.
- 2012 Q1 revenue expressed in 2026 Q2 dollars = **$54.9bn**, *more* than 2026 Q2's actual $51.0bn.

**CHANGED — the headline "record" claim:**
Extending the adjusted series back via verification added **2018 Q4** (company-described record adjusted quarter, $4.87 nominal at a low PPI). Deflated it is **$6.96** (Base A), making it the nearest challenger to 2026 Q2's **$7.85**.

> **2026 Q2's lead over the prior best real adjusted quarter is 12.8%, NOT the 43% published in `PSX_Producer_Price_Audit.docx`.** Runner-up is 2018 Q4, not 2022 Q3.

Coverage caveat that must accompany any record claim: the adjusted series is complete only from 2021 Q3; four earlier quarters are spot-verified, not a complete series. Other unverified pre-2021 quarters could rank highly.

---

## 5. OUTSTANDING — ARTICLE IS NOW STALE

`PSX_Producer_Price_Audit.docx` (delivered 2026-08-31) contains figures superseded by this work and **should not be published as-is**:
1. "43% clear of the prior best ($3.85, Q3 2022)" → should be **12.8% over $6.96, Q4 2018**
2. Reconciliation table shows 2022 Q4 GAAP as 4.29 → should be **3.97**
3. 2017 Q4 / 2025 Q4 GAAP EPS shown from aggregators → should be **6.25 / 7.17**
4. Deflation presented in FY2018 dollars → should move to Base A/Base B
5. "NAICS 211111" → **NAICS 2111**
6. 2022 Q3 cause described as "$4.70/share of net favourable items" → now verifiable as the **$3,013mm DCP/Gray Oak gain on consolidation**
7. Crack proxy needs the **different-base-period caveat** added
8. Missing the aggregator-Q4-defect finding, which is publishable in its own right

Decision needed from Daniel: rebuild the article on the dual-base footing, and if so which base to present in the text (Base B / 2026 Q2 dollars is the more intuitive frame for a reader).
