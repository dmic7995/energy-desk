# Frontline plc (FRO) — Background File

**Article:** "Frontline - Repricing Real Tanker Capacity In An Inflationary Supercycle"
**Publication date:** August 21, 2026 (folder-coded "260821")
**Ticker:** FRO (NYSE / Oslo Børs) — Cyprus-domiciled crude oil tanker owner/operator

---

## 1. Company Overview

Frontline plc is characterized in the article as "one of the world's largest publicly traded crude oil tanker owners and operators." Key structural facts as presented:

- **Domicile:** Cyprus (redomiciled from Bermuda; entity previously filed as Frontline Ltd., now Frontline plc since the 2022–23 period).
- **Fleet composition (as of article's writing, per company website):** 32 VLCCs (Very Large Crude Carriers), 19 Suezmax tankers, 18 LR2/Aframax tankers.
- **Revenue model:** Mix of spot-market voyages and long-term time charters, with heavy spot exposure. This structurally low cash-breakeven model is the mechanism by which the article says earnings and dividends become highly sensitive to tanker rates.
- **2022 Euronav merger saga:** Frontline pursued a $4.2B stock merger with Belgian tanker company Euronav in 2022 to create a 146-vessel combined fleet — the article calls this an attempt to build "the world's largest publicly listed tanker company." The deal collapsed in Q1 2023.
- **Post-collapse restructuring:** Frontline and Famatown Finance sold their jointly held 26.12% Euronav stake to CMB in late 2023 for $18.43/share ($252.5M gross proceeds), while CMB's Euronav voting stake rose to ~53%. Simultaneously, Frontline acquired 24 VLCCs from Euronav for $2.35B, resolving the arbitration dispute from the failed merger.
- **Fleet renewal (Q4 2023–Q1 2024):** Integrated the 24 acquired VLCCs, then sold 5 of its oldest VLCCs (built 2009–2010) and one older Suezmax, generating ~$335M in Q1 2024 net income from the sale program. This left the fleet 99% ECO-compliant with an average age of 5.8 years and no newbuilding commitments remaining at that point.
- **2026 newbuild acquisition:** Agreed to acquire nine latest-generation scrubber-fitted VLCC newbuilds from a Hemen Holding affiliate (Famatown Finance) for $1.224B. Seven delivering Q3 2026, one in Q1 2027, one in Q2 2027 — bringing pro forma fleet to 81 vessels (42 VLCCs, 21 Suezmaxes, 18 LR2/Aframaxes).
- As of the Q1 2026 10-Q/earnings release, Frontline **owned** 72 vessels (33 VLCCs, 21 Suezmax, 18 LR2/Aframax), ~15.2 million DWT, 100% ECO, 46 scrubber-fitted, average fleet age 7.5 years — described as "one of the youngest and most energy-efficient fleets in the industry."

**Note:** Hemen Holding Ltd. (John Fredriksen-affiliated) is recurringly Frontline's largest shareholder and counterparty across financing facilities and vessel transactions throughout the filing history (2018 senior unsecured loan facility, 2026 newbuild sale, VLCC time-charter counterparty, etc.) — a related-party thread running through every year examined.

---

## 2. Investment Thesis: "Repricing Real Tanker Capacity In An Inflationary Supercycle"

The article's core methodological argument is that **nominal PPI cannot be used off-the-shelf to deflate a spot-tanker-rate business**, because tanker rate cycles and the general Producer Price Index move on different, sometimes inverted, phase relationships. This is presented as the reason a custom deflator is required — mirroring the PPI-reconciliation approach Daniel has applied to other commodity-exposed names in this knowledge base (e.g., the APA Corporation article, which builds a full nominal-vs-PPI-adjusted EPS/revenue reconciliation against a FRED PPI series).

Key argument points from the article:

1. **Q1 2026 snapshot as the anchor:** $714.24M core revenue + $210.92M gain on sale of vessels + $4.17M other operating income = $929.33M total revenue/income. Operating expenses of $344.21M (voyage expenses/commissions $180.58M, depreciation $76.00M, ship opex $61.71M, admin $25.92M) → operating profit of $585.12M. The core revenue strength is attributed to a "high-beta spot market environment" driven by Middle East geopolitical disruption (the article elsewhere references the Strait of Hormuz closure).

2. **Why TCE, not raw revenue, is the deflation basis:** The article explains TCE (Time Charter Equivalent) as the shipping-industry-standard metric that nets voyage expenses out of revenue to isolate net daily vessel economics — "TCE rates in the 20-F SEC filings and earnings releases provide a good measure to adjust the EPS and Revenue numbers against."

3. **Empirical case that PPI and TCE diverge / invert:**
   - **2020:** PPI barely moved (~69 → ~63, a mild dip), but VLCC spot TCE collapsed from $75,800/day (Q2 2020) to $17,200/day (Q4 2020) — a real operating collapse invisible to a PPI-only deflator.
   - **Late 2022:** PPI hit its cycle high (103.8) — but this was driven by the *container-shipping* bubble, not tankers. Frontline's own TCE (indexed to Q1 2026) was still climbing toward its peak, which landed months later. The article's conclusion: "An index that says 'cheap' when Frontline is earning near-record rates, and 'expensive' during a quarter that's actually still ramping up, is pointing the wrong direction for this specific company."

4. **The composite TCE index and its stated limitation (added in the final version, not present in Draft I):** A composite TCE index across vessel classes was built and indexed to Q4 2018 and Q1 2026, then overlaid against PPI indexed to the same base dates, to adjust EPS and Revenue. The article is explicit about a methodological caveat: *"the coefficient weights are a fixed approximation, not a per-quarter spot-days weighting; back-testing against actual 2020 spot-day data shows the fixed-weight version runs 18–27% above the true weighted rate in that year, because 2020's fleet mix looked meaningfully different from today's."* The stated resolution: treat the deflator as "directionally right" across the full 2018–2026 window, and "precisely calibrated only for the recent quarters where the fleet mix resembles the weighting basis." This is a materially more self-critical, methodologically transparent disclosure than the draft version, which asserted the composite index without the calibration caveat (see Section 9, Draft Evolution Notes).

5. **Connection to broader macro/PPI framework:** This TCE-vs-PPI reconciliation is the same genre of "real value" analysis Daniel applies elsewhere in this knowledge base (the APA Corporation piece builds an explicit spreadsheet reconciliation of TradingView's Earnings & Revenue card against SEC filings, both nominal and deflated by a FRED PPI series — see Section 4 below). For FRO, the equivalent artifact would be a `FRO_reconciliation_PPI.xlsx` workbook, but **that file was not found among the staged documents for this article** (see Source Document List).

---

## 3. Historical Financial & Operating Trend Table, FY2018 – FY2026 (through Q1 2026)

All figures from Frontline 10-K/20-F annual reports and quarterly earnings releases. Frontline reports under IFRS in Form 20-F (not GAAP 10-K, despite file naming); the income-statement line item is labeled "Profit (loss)" in filings from ~2022 onward and "Net income (loss)" in earlier years — both refer to the bottom-line, attributable-to-shareholders figure.

### Annual summary

| FY | Total Operating Revenue | Net Income / Profit (attributable) | Total Debt (year-end) | Fleet Size (year-end) | Fleet Composition (VLCC/Suezmax/LR2-Aframax) |
|---|---|---|---|---|---|
| 2018 | $742.3M | **–$8.9M** (loss) | $1,740.6M | 61 vessels (46 owned + leased/chartered/managed) | 12 / 16 / 18 (owned) |
| 2019 | $957.3M | **$140.0M** | $1,701.3M | 71 vessels | 14 / 16 / 18 (owned) |
| 2020 | $1,221.2M | **$412.9M** (strongest since 2008 at the time) | $2,156.2M | 68 vessels | 15 / 27 / 18 (owned) |
| 2021 | $749.4M | **–$11.1M** (loss; no dividends declared) | $2,325–2,341M | 70 vessels | 17 / 27 / 20 (owned) |
| 2022 | $1,430.2M | **$475.5M** (record since 2008) | $2,390.3M | 70 vessels | 21 / 27 / 18 (owned) |
| Q1 2026 (latest available quarter) | $714.2M (core rev.) / $929.3M (incl. gain on sale) | **$559.1M** (quarterly profit, $2.51/share) | n/a in this filing set | 72 owned (81 pro forma with newbuilds) | 33 / 21 / 18 (owned) |

### Quarterly TCE rates by vessel class ($/day, spot)

| Quarter | VLCC | Suezmax | LR2/Aframax |
|---|---|---|---|
| FY2018 (avg) | 18,300 | 17,300 | 14,900 |
| Q4 2018 | 28,400 | 26,100 | 18,700 |
| FY2019 (avg) | 35,900 | 25,800 | 22,000 |
| Q4 2019 | 58,000 | 38,200 | 29,800 |
| FY2020 (avg) | 54,500 | 35,600 | 23,400 |
| Q2 2020 (cycle peak) | 75,800 | 51,100 | 36,900 |
| Q4 2020 (cycle trough) | 17,200 | 9,800 | 12,500 |
| FY2021 (avg) | 15,300 | 12,000 | 11,800 |
| Q4 2021 | 16,500 | 14,200 | 13,900 |
| FY2022 (avg) | 31,300 | 37,100 | 38,500 |
| Q4 2022 | 63,200 | 57,900 (highest since Q3 2008) | 58,800 (all-time high) |
| Q1 2025 | 37,200 | 31,200 | 22,300 |
| Q4 2025 | 74,200 | 53,800 | 33,500 |
| Q1 2026 | 103,500 | 72,400 | 50,700 |
| Q2 2026 (contracted, 82% covered, per Q1'26 release) | 181,700 | 131,300 | 125,000 |

This table illustrates the article's central point directly: the 2020 collapse (Q2 $75,800 → Q4 $17,200 for VLCCs) and the 2022→2026 escalation (Q4 2022 $63,200 → Q1 2026 $103,500 → Q2 2026 contracted $181,700) are violent swings that a slow-moving general PPI index cannot track.

### Dividends declared (per share, by quarter as disclosed)

| Declared | For quarter | Amount |
|---|---|---|
| — | 2018 (all quarters) | **$0.00** — no dividends declared |
| Nov 2019 | Q3 2019 | $0.10 |
| Feb 2020 | Q4 2019 | $0.40 |
| May 2020 | Q1 2020 | $0.70 |
| Aug 2020 | Q2 2020 | $0.50 |
| — | Q3–Q4 2020 through all of 2021 | **$0.00** — dividend suspended during the downturn |
| Aug 2022 | Q2 2022 | $0.15 |
| Feb 2023 | Q3 2022 | $0.30 |
| Feb 2023 | Q4 2022 | $0.77 |
| — | Q1 2026 | **$1.55** |

The article notes the current setup supports "a potential dividend yield of up to 9.3%" based on the fixed 82%-covered Q2 2026 VLCC rate of $181,700/day.

### Full-year net income progression, extended context from the article

Q1 2024 net income of ~$335M was driven substantially by gains on the sale of five 2009–2010-vintage VLCCs and one older Suezmax as part of the fleet-renewal program described in Section 1.

---

## 4. PPI / Inflation Reconciliation Analysis

**Correction:** the `FRO_reconciliation_PPI.xlsx` workbook (and its `_filled` / `_filled-2` variants) was located after the initial pass on this article — it lives in the same folder as the other Frontline source files but was not staged in the first batch. It exists, is fully populated, and is in fact the most detailed single artifact in this research set. The most current version is `FRO_reconciliation_PPI_filled-2.xlsx` (four tabs: `Reconciliation`, `PPI Data`, `Notes`, `Operating Record`).

**Deflator used:** FRED series `PCU483111483111` — Producer Price Index by Industry: Deep Sea Freight Transportation (not the crude-extraction PPI used on the APA workbook; this one is genre-matched to shipping). Quarterly, rebased so **Q1 2026 = 100** (the latest quarter Frontline had actually reported at time of writing). Data runs Q1 2018 – Q2 2026 (48 observations).

**`Reconciliation` tab — quarter-by-quarter, Q2 2018 through the most recent quarter (84 rows):** cross-checks a "TradingView Earnings & Revenue card" against Frontline's actual primary-source filings, on both a nominal and PPI-adjusted basis. For each quarter it carries: the card's "Standardized" and "Reported" EPS vs. filed EPS (noting Frontline is a foreign private issuer filing 20-F/6-K under IFRS with **no 10-Qs or 8-Ks**, so "per filing" figures come from unaudited quarterly interim releases), estimate and surprise ($ and %) computed on both nominal and PPI-adjusted bases, revenue (card vs. filed IFRS revenue vs. TCE revenue, since the card mixes bases across periods), a verification/provenance note per row (e.g. "VERIFIED: Q4 2020 interim financial information PDF, Appendix I"), and — where disclosed — VLCC/Suezmax/LR2 spot TCE rates and spot days.

Key data-quality findings baked into the workbook (important for anyone drafting from it):
- **The "Reported" column problem:** unlike the APA card (where "Reported" = a genuinely different non-GAAP adjusted EPS), on the FRO card "Standardized" ties almost exactly (largest variance 0.0006) to IFRS profit ÷ weighted avg. shares in all 13 quarters with filing data — i.e. "Standardized" is the trustworthy column; "Reported" is flagged as more work to reconcile.
- **A correction to earlier (pre-workbook) analysis:** a prior claim that Mar '26 was a "36% miss" vs. consensus was wrong — it compared an IFRS-basis reported figure ($2.51) to an IFRS-basis estimate ($2.438), which is internally consistent, not a category error. The workbook explicitly retracts the 36%-miss framing.
- **Accounting-basis breaks:** FRO reported under **US GAAP through FY2021**, transitioning to **IFRS starting FY2022** (restated comparatives only for FY2021/FY2022 — FY2020 and earlier were never restated to IFRS). Quarterly IFRS figures don't exist at all for 2021. Column G in the workbook substitutes reported US GAAP diluted EPS for those gaps, explicitly labeled as a non-IFRS proxy.

**`Operating Record` tab — annual, FY2015–FY2022:** total operating revenue, TCE revenue (and TCE as % of operating revenue — the inverse of voyage-expense intensity), spot TCE $/day and spot days by vessel class (VLCC / Suezmax / LR2-Aframax) from FY2019 onward, estimated daily cash breakeven by class (including FY2023 guidance figures: VLCC $27,000/day, Suezmax $21,500/day, LR2/Aframax $17,600/day), total equity, weighted average diluted shares, and diluted EPS under both US GAAP and IFRS where both exist. Selected figures: FY2022 operating revenue $1.43B (vs. $749M in FY2021 and $1.22B in FY2020), FY2022 diluted EPS $2.21 (US GAAP) / $2.22 (IFRS) vs. a **loss** of $(0.06)/$(0.08) in FY2021 — illustrating the extreme cyclicality this article's "inflationary supercycle" thesis is built on top of.

**How this supports the article's thesis:** the workbook operationalizes exactly the argument in Section 2 — that nominal tanker rates and reported EPS/revenue understate the "real" repricing of tanker capacity once shipping-sector input-cost inflation (captured by the Deep Sea Freight Transportation PPI, not a generic CPI/PPI) is stripped out. The `Notes` tab (254 rows) is effectively Daniel's full audit trail and should be treated as authoritative if any figure in the article ever needs to be re-verified against a primary filing.

---

## 5. Earnings/Revenue Track Record

Source: `Earnings and Revenue (Rep and Est)-4.pdf` — a 55-page, image-based (non-extractable-text) compilation of individual "Earnings & Revenue" report-card screenshots (TradingView/Seeking-Alpha-style widget), one snapshot per fiscal quarter, each showing Date reported, Period Ending, Standardized/Reported/Estimate EPS with $ and % surprise, and Reported/Estimate Revenue with $ and % surprise. **The pages are not in strict chronological order** (e.g., page 22 = Sep '23 quarter, page 26 = Sep '24, page 30 = Sep '25, but page 34 jumps back to Sep '18) — it reads as a manually assembled research binder rather than a sorted export. The following is a representative sample spanning 2018–2025, sufficient to characterize the pattern rather than an exhaustive quarter-by-quarter transcription:

| Period Ending | Reported EPS | Est. EPS | EPS Surprise | Reported Revenue | Est. Revenue | Rev. Surprise |
|---|---|---|---|---|---|---|
| Jun '18 | –0.132 | –0.213 | +0.081 (37.8%) | $72.38M | $61.82M | +$10.56M (17.1%) |
| Sep '18 | 0.01 | –0.098 | +0.108 (110.2%) | $89.20M | $81.75M | +$7.45M (9.1%) |
| Jun '19 | 0.01 | 0.027 | –0.017 (–63.2%) | $102.87M | $102.16M | +$0.71M (0.7%) |
| Sep '19 | –0.06 | 0.033 | –0.093 (–283.0%) | $94.20M | $106.94M | –$12.74M (–11.9%) |
| Jun '20 | 1.01 | 1.066 | –0.056 (–5.3%) | $387.10M | $326.05M | +$61.05M (18.7%) |
| Sep '20 | 0.29 | 0.349 | –0.059 (–16.9%) | $247.40M | $181.19M | +$66.21M (36.5%) |
| Jun '21 | –0.13 | –0.104 | –0.026 (–25.1%) | $170.00M | $89.04M | +$80.96M (90.9%) |
| Sep '21 | –0.17 | –0.171 | +0.001 (+0.3%) | $171.80M | $74.49M | +$97.31M (130.6%) |
| Jun '22 | 0.23 | 0.251 | –0.021 (–8.5%) | $300.40M | $167.35M | +$133.05M (79.5%) |
| Sep '22 | 0.69 | 0.473 | +0.217 (+45.9%) | $382.20M | $223.30M | +$158.90M (71.2%) |
| Sep '23 | 0.48 | 0.465 | +0.015 (+3.2%) | $377.10M | $252.35M | +$124.75M (49.4%) |
| Mar '24 | 0.81 | 0.858 | –0.048 (–5.55%) | $369.72M | $380.73M | –$11.01M (–2.9%) |
| Sep '24 | 0.27 | 0.361 | –0.091 (–25.3%) | $490.32M | $309.11M | +$181.20M (58.6%) |
| Sep '25 | 0.18 | 0.267 | –0.087 (–32.6%) | $248.16M | $262.10M | –$13.94M (–5.3%) |

**Pattern observed:** Through the 2020–2022 boom years, Frontline repeatedly and dramatically beat revenue estimates (often 70–130% above consensus) even where EPS itself modestly missed or beat — consistent with analysts persistently under-forecasting the spot-rate super-cycle each quarter it was underway. By 2024–2025 the pattern shifts: several quarters (Mar '24, Sep '25) show both EPS and revenue *misses*, suggesting the market had by then largely priced in tanker-rate strength and the "surprise" dynamic diminished or reversed during the softer 2024–2025 rate environment, ahead of the sharp reacceleration into Q1 2026 ($103,500/day VLCC TCE) described in the article.

---

## 6. Technical / Ratio Analysis

### FRO/Gold ratio chart (weekly, since 2015) — Figure n5 in the final article

- **Turquoise price levels:** 0.0041 oz., 0.0064 oz., 0.0087 oz.
- **White price levels:** 0.0029 oz., 0.0071 oz.
- **Yellow price level:** 0.0125 oz.
- **Patterns identified:** two inverse head-and-shoulders (H&S) formations, one ascending wedge, one ascending trendline, and a macro multi-year rounded base still forming into the present.
- **Inverse H&S targets:** first pattern → 0.0071 oz.; second pattern → 0.0087 oz.
- **Tri-peak fractal:** identified beginning May 2024, with an ascending 23-bar channel; target 0.0125 oz. (coincides with the yellow level and with the macro cup rim level).
- **Cup-and-handle (macro rounded base, late-2023 to early-2024):** conservative target 0.0209 oz. (using cup low of 0.0041 oz.); liberal target ~0.0213 oz. (using trough low of 0.0037 oz.).
- **Near-term target if the cup holds:** 0.0125 oz., forming a handle before the move to the larger targets.
- **Note on pattern norm:** a 46-bar ascending channel is typical for this tri-peak fractal pattern, but the current instance appears to be, so far, an exception (shorter than typical).

**Nominal price implications at various gold prices**, per the article:
- Short-term target (0.0125 oz. level): at gold $4,000 / $4,500 / $5,000 → FRO $50.00 / $56.25 / $62.50
- Long-term targets (after 0.0125 oz. clears, using the 0.0209–0.0213 oz. cup targets): at gold $4,000 → $83.60–$85.20; at $4,500 → $94.05–$95.85; at $5,000 → $104.50–$106.50

### Nominal FRO daily price chart, 2023–present — Figure n6 in the final article

- **Orange levels** (inverse H&S pattern): $12.40, $25.64, $38.88 (target)
- **White level** (cup-and-handle pattern): $37.40 (target)
- **Turquoise levels** (ascending channel pattern): $33.80, $37.08, $40.36, $46.92 (next target)
- Two additional ascending channels near the start of the timeframe: one green, one dashed yellow.
- **Pattern confluence:** the cup-and-handle underpins a gradually forming inverse H&S between mid-2024 and 2026. Left shoulder forms mid-Q3 2024 (testing the cup's symmetry); inverse head forms early Q2 2025 (closest test point to the cup's trough); right shoulder forms as the handle bottoms out.
- Both measured targets ($38.88 H&S, $37.40 cup-and-handle) were hit within days of each other during a 94.87% rally from the January 2026 low to the March 2026 high.
- **March–August 2026:** horizontal consolidation channel, nested inside an ascending parallel channel. Since late July 2026, price climbed into the upper half of the channel span, testing resistance.
- **Key trigger level:** sustained trading above **$40.36** would signal the consolidation is over, with next target **$46.92** (~5% from levels prevailing when the article was written).
- **Elliott Wave target:** $47.04, assuming wave 5 (from the Q2 2025 low) equals wave 1 in magnitude.
- **Breakout/consolidation reference level cited in the conclusion:** stock "testing a breakout of the $42.50 upper resistance rail," targeting **$50.00–$51.00** in the short term; **$43.00** cited as the "final boarding call" consolidation/breakout level.

---

## 7. Price Targets / Risk Levels Stated

| Basis | Target | Timeframe |
|---|---|---|
| FRO/Gold ratio, short-term (0.0125 oz. clears) | $50.00–$62.50 (depending on gold $4,000–$5,000) | Short term |
| FRO/Gold ratio, long-term (cup targets) | $83.60–$106.50 (depending on gold $4,000–$5,000) | Long term |
| Nominal chart, resistance breakout | $42.50 upper resistance rail | Immediate |
| Nominal chart, near-term target | $46.92 (ascending channel) / $47.04 (Elliott Wave) | Short term |
| Nominal chart, conclusion-stated short-term range | $50.00–$51.00 | Short term |
| Nominal chart, macro/thesis-fulfillment range | $85.00–$106.50 | Long term ("macroeconomic destination") |
| Consolidation/support reference | $43.00 breakout level ("final boarding call") | Current |

Q2 2026 fundamentals cited to support the technical case: 82% of VLCC days fixed at $181,700/day; analyst consensus for Q2 2026 EPS of $2.64 (a 633.41% YoY increase vs. $0.36 in Q2 2025) and revenue of $757.09M (≈169% YoY vs. $285.48M in Q2 2025), per SeekingAlpha consensus cited in the article. Frontline was expected to report Q2 2026 results between August 28–31, 2026 — i.e., about a week after this article's August 21, 2026 publication date.

---

## 8. Risks Acknowledged

The article itself is heavily bullish/promotional in tone and does not carry a dedicated "Risks" section, but several risk factors are implicit or explicitly noted:

- **Composite TCE-index calibration risk (explicitly acknowledged):** the fixed-weight deflator is stated to run 18–27% above the true spot-days-weighted rate in 2020 specifically, because the historical fleet mix diverges from the current weighting basis — an explicit admission that the "real" adjusted figures are only approximately reliable outside recent quarters.
- **Extreme cyclicality / spot-market exposure:** by design, Frontline's low-cash-breakeven, spot-heavy model means "revenues and EPSs are heavily dependent on a potentially volatile variable" — evidenced historically by the Q2→Q4 2020 VLCC TCE collapse ($75,800 → $17,200/day) and the FY2021 net loss.
- **Historical dividend suspension:** dividends were $0 in all of 2018, and again suspended for Q3 2020 through all of 2021 during the down-cycle — underscoring that the "up to 9.3%" prospective yield cited for the current cycle is not guaranteed to persist through a downturn.
- **Tri-peak fractal pattern deviation flagged:** the article notes the current 23-bar ascending channel is an "exception to a trend" relative to the typical 46-bar pattern for this fractal setup, an implicit caution that the technical pattern may not resolve as cleanly as the historical analog suggests.
- **Prior large-scale strategic risk realized:** the 2022 Euronav merger collapse (a $4.2B deal that would have created the largest listed tanker company) is recounted as a precedent for large-scale corporate-action risk in this name, followed by arbitration and a renegotiated asset purchase.
- **Reliance on consensus estimates not yet realized:** the Q2 2026 EPS/revenue figures cited (633% and 169% YoY growth) are analyst estimates, not reported results, as of the article's publication — Frontline had not yet reported Q2 2026 at time of writing.

---

## 9. Draft Evolution Notes (Draft I vs. Final FRO.pages)

The two versions are very close in structure and content; the differences are concentrated in the Financials section:

1. **TCE definition added:** The final version adds an explanatory sentence absent from the draft: "The Time Charter Equivalent (TCE) is a metric used in the shipping industry to measure the net daily revenue performance of a vessel. What the TCE does is account for expenses sometimes hidden by inflated cash flow numbers." The draft moved directly from the PPI-unsuitability claim to citing TCE rates without defining the metric.

2. **Composite index calibration caveat added (most substantive change):** The draft states simply that "a composite TCE index was calculated and used to adjust the EPS and Revenue" with no discussion of index construction limitations. The final version adds the entire methodological caveat about fixed vs. per-quarter spot-days weighting and the 18–27% overstatement found in 2020 back-testing — a material addition of analytical rigor/transparency not present in the draft.

3. **Draft's chart description was individual-class rates, not indexed composite:** The draft describes "a historical chart of individual tanker class rates from Q4 2018 to Q1 2026 overlaid with the PPI indexed to Q1 2026." The final version instead describes "a historical chart of the TCE indexed tanker rates indexed to Q4 2018 and Q1 2026 overlaid with the PPI indexed to Q1 2026 and Q4 2018" — a shift from raw per-class rates to the composite index (again reflecting the calibration discussion added in point 2), and from a single-base-date index to a dual-base-date index.

4. **Figure numbering shifted:** Draft figures are n1 (implicit financial breakdown, referenced but not separately labeled with that number in the extracted text), n3 (FRO/gold ratio) and n4 (nominal price chart). The final version uses n1 (financial breakdown), n3 (composite TCE/PPI chart, implied), n5 (FRO/gold ratio) and n6 (nominal price chart) — consistent with additional figures (likely the TCE/PPI composite chart itself, n2 and/or n3) being inserted between the financials discussion and the technical-analysis section in the final version.

5. **Everything else — the company overview, the Euronav/fleet-renewal narrative, the full technical-analysis section (H&S patterns, cup-and-handle, Elliott Wave, price targets), and the Conclusions and Recommendations section — is essentially word-for-word identical between draft and final.** No numerical price targets, TCE figures, or fundamental data points changed between versions; the edit pass was concentrated entirely on tightening/strengthening the PPI-deflation methodology explanation.

---

## 10. Publication Date

**August 21, 2026** (per the "260821" folder-name date code, following the convention used across this research archive).

---

## 11. Source Document List

### Used

| File | Role |
|---|---|
| `FRO.pages` (converted via soffice → PDF → pdftotext) | Main published article — read in full |
| `FRO Draft I.pdf` | Draft version — read in full, compared to final (see Section 9) |
| `fro-20181231.pdf` | FY2018 20-F annual report — MD&A/financial highlights extracted |
| `fro-20191231.pdf` | FY2019 20-F annual report — MD&A/financial highlights extracted |
| `fro-20201231.pdf` | FY2020 20-F annual report — MD&A/financial highlights extracted |
| `fro-20211231.pdf` | FY2021 20-F annual report — MD&A/financial highlights extracted |
| `fro-20221231.pdf` | FY2022 20-F annual report (Form 20-F, not 10-K — despite filename convention) — MD&A/financial highlights extracted |
| `4th-quarter-2019-results.pdf` | Q4/FY2019 earnings release — TCE table, fleet size, dividend, highlights |
| `4th-quarter-2020-results.pdf` | Q4/FY2020 earnings release — TCE table, fleet size, dividend, highlights |
| `4th-quarter-2021-results.pdf` | Q4/FY2021 earnings release — TCE table, fleet size, dividend, highlights |
| `4th-quarter-2022-results.pdf` | Q4/FY2022 earnings release — TCE table, fleet size, dividend, highlights |
| `1st-quarter-2026-results.pdf` | Q1 2026 earnings release (most recent quarter available) — TCE table, fleet, financials, dividend |
| `881020.pdf` | **Identified as the Q4/FY2018 earnings release** (Frontline Ltd., dated Feb 2019) — despite its non-descriptive numeric filename, this is the FY2018 equivalent of the "4th-quarter-20XX-results.pdf" series and was used as such (TCE table, fleet size for 2018) |
| `Earnings and Revenue (Rep and Est)-4.pdf` | Image-based (non-OCR'd), 55-page compilation of quarterly Earnings & Revenue "reported vs. estimate" snapshot cards — sampled across ~14 representative quarters spanning 2018–2025 (see Section 5); confirmed image-only via `pdftotext` (returned only the title text) and viewed directly as rendered page images |

### Skipped as misplaced/irrelevant

| File | Reason |
|---|---|
| `0000866829-26-000022.pdf` | **Not a Frontline filing.** Verified via `pdftotext` header: this is Helix Energy Solutions Group, Inc.'s Form 10-Q for the quarterly period ended June 30, 2026 (CIK/EDGAR accession number belongs to Helix, not Frontline). Excluded entirely from this background file. |

### Found after initial pass (now incorporated — see Section 4)

| File | Status |
|---|---|
| `FRO_reconciliation_PPI.xlsx`, `FRO_reconciliation_PPI_filled.xlsx`, `FRO_reconciliation_PPI_filled-2.xlsx` | **Present** in the Frontline article folder — initially missed in staging, since corrected. `_filled-2` is the most current/complete version (4 tabs: Reconciliation, PPI Data, Notes, Operating Record) and is the one described in Section 4. |

---

*Compiled from the staged read-only files under `/mnt/user-data/uploads/Articles/Published Articles/260821 Frontline - Repricing Real Tanker Capacity In An Inflationary Supercycle/`.*
