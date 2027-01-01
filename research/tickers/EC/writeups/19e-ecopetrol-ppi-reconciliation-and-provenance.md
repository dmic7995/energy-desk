# 19e — Ecopetrol (EC): Real-Terms Methodology, the Three-Lens Deflator Framework, and the Master Citation Register

*Built 2026-09-07, revised twice the same day. Documents `EC_real_terms_master.xlsx`, which **supersedes** both `EC_reconciliation_PPI.xlsx` and `EC_master_inflation_reconciliation.xlsx`. Closes the PPI-workbook gap the master index flagged in August, and closes most of the gaps this document itself opened. Companion to docs 19, 19b, 19c, 19d.*

---

## 1. The methodological finding

**A deflator answers a question. Three different questions were being conflated, and the answer changes sign depending on which one you pick.**

The circularity problem, stated precisely: real value = nominal ÷ price index. If the nominal is oil revenue (volume × oil price) and the deflator *is* the oil price, the result is volume. That is not purchasing power — it is a tautology wearing a real-terms label.

The fix is not a better single index. It is to build three, name what each measures, and score each for circularity.

| Lens | Deflates by | Answers | **Circularity vs Brent** |
|---|---|---|---|
| **P — output price** | the price of what EC sells | did it produce more? | **0.933** |
| **C — input cost** | drilling, oilfield services, pipeline tariffs, Colombian domestic costs | can this revenue command more productive resources? | **0.525** |
| **G — general** | US CPI | what can the ADR holder buy? | **0.718** |

**Circularity score** = |correlation of the deflator's annual % change with Brent's|, 2019–2025. A deflator that moves with the oil price cannot say anything about an oil company that the oil price has not already said.

### 1.1 Component scores — three of the four obvious choices are the oil price in disguise

| Component | r vs Brent | Verdict |
|---|---|---|
| US PPI, petroleum refineries | **+0.992** | unusable alone |
| US PPI, oil & gas extraction | **+0.973** | unusable alone — *this is what the APA workbook uses* |
| Colombia IPP, total national production | **+0.923** | unusable alone |
| US CPI, all urban | +0.718 | 2021–22 US inflation was substantially energy-driven |
| **US upstream cost blend** (60% drilling + 40% support activities) | **+0.446** | the new E&P deflator |
| Colombia CPI ex food & energy | −0.199 | the transmission deflator |
| **US PPI, pipeline transportation of crude oil** | **−0.035** | the cleanest series available |

**This corrects an overstatement in the previous version of this doc.** It claimed the composite "fixes 49% of the company." It did not: the downstream component (refineries PPI, r = 0.992) and the transmission component as then constructed (Colombia IPP, r = 0.923) were *also* circular. The old composite fixed only the 24% sitting in midstream.

---

## 2. What the cost lens says that the others do not

| Window | USD nominal | Lens P | **Lens C** | Lens G | Observably true |
|---|---|---|---|---|---|
| FY2021 → FY2022, revenue | +50.8% | +6.0% | **+36.7%** | +37.6% | The record year; dividend raised to COP 593 |
| FY2022 → FY2025, revenue | −21.2% | **+16.2%** | **−29.0%** | −27.3% | Revenue −25%, dividend cut 80%, rating to BB−/Ba2 |
| FY2022 → FY2025, EBITDA | −34.8% | −3.8% | **−41.2%** | −39.8% | EBITDA −38% |
| FY2019 → FY2025, revenue | +35.0% | +4.3% | +12.6% | +7.3% | Production roughly flat |
| FY2018 → FY2025, revenue | +26.8% | +15.5% | +4.3% | −1.0% | Whole window |

**Only the cost lens produces answers consistent with everything else observably true about 2022–2025.** The output-price lens reports that collapse as *real growth* of 16.2%.

Real EBITDA per boe on the cost basis: $48 (2018) · $43 (2019) · $22 (2020) · $55 (2021) · $75 (2022) · $54 (2023) · $49 (2024) · **$42 (2025)** · $64 annualised (1H26).

---

## 3. Validation — does a cost basis behave as theory predicts?

Ecopetrol publishes its own unit costs. If a cost deflator is genuinely non-circular, the company's own cost inflation should be roughly independent of the oil price.

| FY | Lifting cost $/Bl | % chg | Brent % chg | Refining cash cost $/Bl |
|---|---|---|---|---|
| 2020 | 7.46 | — | — | 4.98 |
| 2021 | 8.30 | +11.3% | +69.5% | 4.48 |
| 2022 | 9.21 | +11.0% | +40.0% | 4.48 |
| 2023 | 10.91 | **+18.5%** | **−17.2%** | 4.55 |
| 2024 | 12.49 | +14.5% | −2.6% | 5.70 |
| 2025 | 12.20 | −2.3% | −14.7% | — |

- **r (lifting cost, Brent) = +0.090.** Essentially independent — the property a cost deflator must have.
- **r (lifting cost, US upstream blend) = +0.336.** Moderate, not strong.
- r (US upstream blend, Brent) = +0.176 over the same five-year window.

The 2023 row is the clearest evidence: lifting cost rose 18.5% while Brent fell 17.2%. Upstream cost inflation arrives *after* the boom, which is exactly what a cost index should do and exactly what an output-price index cannot do.

**Why the market blend is the deflator and the company series is not.** A deflator must be exogenous to the entity being measured. Deflating Ecopetrol's revenue by Ecopetrol's own unit cost yields "revenue per unit of own production cost" — a productivity or margin metric, legitimate but a different question. The 0.336 correlation is a disclosed limitation: Colombian upstream cost inflation runs on the peso, local labour, security and field maturity, not US oilfield-service pricing.

*Alternative offered on the Validation tab:* for FY2020–FY2025 only, substituting the lifting-cost index into Lens C is defensible **if** the output is labelled a productivity measure rather than real revenue.

---

## 4. Gaps closed in this version

### 4.1 Fixed weights are gone

Segment EBITDA shares are now the company's own year-by-year disclosures:

| Share of group EBITDA | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2Q26 |
|---|---|---|---|---|---|---|---|
| Exploration & Production | 39.7% | 61.3% | 61.6% | 53.5% | 57.4% | 51.0% | 54.0% |
| Midstream | **55.1%** | 23.9% | **14.2%** | 19.4% | 20.2% | 24.0% | 14.0% |
| Downstream | 5.2% | 8.4% | 12.7% | 12.0% | **4.1%** | 6.0% | **17.0%** |
| Transmission & toll roads | — | 6.4% | 11.4% | 15.0% | 18.1% | 19.0% | 15.0% |

Midstream ran from **55.1% (2020, when upstream collapsed) to 14.2% (2022)**; downstream from 4.1% to 17.0%. The old 3.0% fixed-weight error estimate was measured only against 2Q26 and understated the problem across the earlier window. **No fixed-weight index survives this range.**

Sources: 4Q21 report (FY2020, FY2021), 4Q23 report (FY2022), 4Q24 report (FY2023, FY2024), FY2025 release with 3Q25 cross-check, 2Q26 slides.

### 4.2 Exchange rates cross-checked against company disclosure

Ecopetrol publishes its own average TRM: **12M2023 = 4,325.05**, **12M2024 = 4,071.35**, 9M25 = 4,131.52. FRED's series runs **+1.55% above the company in 2023 and +0.20% in 2024**.

FRED is retained across the whole window for methodological consistency — switching series mid-window would create a discontinuity larger than the error it fixes — and the difference is shown on the FX tab rather than hidden.

### 4.3 New series sourced

- **US PPI, Drilling Oil and Gas Wells** (`PCU213111213111`) — 60% of the upstream cost blend
- **US PPI, Support Activities for Oil and Gas Operations** (`PCU213112213112`) — 40%
- **US CPI** (`CPIAUCSL`) — Lens G
- **Ecopetrol lifting cost and refining cash cost**, FY2020–FY2025

The 60/40 split weights the capital-intensive component more heavily, reflecting that development drilling rather than well servicing dominates Ecopetrol's upstream spend. It is an assumption; a 50/50 split moves the composite by under half a point.

### 4.4 Still open

1. **FY2018 and FY2019 segment weights.** Not disclosed in any report located. Both pre-date ISA, so transmission = 0; the other three are set at FY2021's ex-ISA proportions (65.5 / 25.5 / 9.0) and marked yellow. This is now the largest single assumption in the workbook.
2. **December-2019 and December-2020 Colombian IPP actuals.** January year-on-year prints are used as December proxies.
3. **Colombian core CPI for FY2025 and 1H26**, still extended from published inflation rather than DANE actuals.
4. **The half-year timing offset** between the December-anchored Colombian chain and the annual-average US series.
5. **Quarterly granularity** throughout.
6. **The 2Q26 report PDF.** `files.ecopetrol.com.co/web/esp/inversionista/reporte-3q25-eng.pdf` resolves; every 2q26 variant tried returns 404. The 6-K and call transcript cover headline figures but not the full segment and macro tables.

---

## 5. Workbook structure — `EC_real_terms_master.xlsx`

| Tab | Contents |
|---|---|
| **README** | The three lenses, what each measures, the fix, gaps closed, gaps open |
| **Lenses** | The three composites, circularity scores, and the annual %-change working |
| **Real-Series** | Reported COP → USD at period-matched rates → deflated three ways; growth comparison; real EBITDA per boe |
| **Weights** | Year-by-year company-disclosed segment shares with per-row sourcing |
| **Deflators** | All nine series, raw and rebased, with the blend construction note |
| **FX** | Period-matched rates, company cross-check, the documented 1.55%/0.20% difference |
| **Validation** | Ecopetrol's own unit costs vs the market blend vs Brent, with correlations |
| **Sources** | 27 rows: cells fed, item, publisher, URL, methodology note |

371 formulas, zero errors, every computed value cross-checked against an independent Python calculation before shipping.

**Standing process note, reinforced.** This build produced an off-by-one *twice* — once in the first workbook's key-test rows, once in this one's validation window, where an empty cell in the range silently produced a −100% observation and corrupted a correlation. Both passed `recalc.py` cleanly. **A green recalc proves formulas evaluate, not that they are right.** Always read the values back and compare against an independent calculation.

---

## 6. Master citation register

### 6.1 Company financials, segments and unit costs

| Data | Source |
|---|---|
| FY2018 & FY2019 | [FY2019 results release](https://www.prnewswire.com/news-releases/ecopetrol-business-group-presents-fourth-quarter-and-full-year-2019-results-301011312.html) |
| FY2020 | [FY2020 results release](https://www.prnewswire.com/news-releases/ecopetrol-group-announces-fourth-quarter-2020-and-full-year-results-as-well-as-an-update-of-its-business-plan-2021-2023-301234012.html) |
| FY2021 | [FY2021 results coverage](https://www.financecolombia.com/ecopetrol-2021-revenues-up-83-4-over-2020/) |
| FY2022 | [FY2022 results release](https://www.prnewswire.com/news-releases/the-ecopetrol-group-announces-fourth-quarter-and-full-year-2022-results-301758837.html) |
| FY2023 | [FY2023 results release](https://www.prnewswire.com/news-releases/results-fourth-quarter-2023-302076543.html) |
| FY2024 | [FY2024 results](https://www.tipranks.com/news/company-announcements/ecopetrols-2024-earnings-record-production-sustainability) |
| FY2025 | [FY2025 results, 5 Mar 2026](https://www.tipranks.com/news/company-announcements/ecopetrol-posts-solid-2025-earnings-boosts-reserves-and-surpasses-energy-transition-targets) |
| 1H26 / 2Q26 | [Form 6-K, Q2 2026](https://www.stocktitan.net/sec-filings/EC/6-k-ecopetrol-s-a-current-report-foreign-issuer-8392b94a57f0.html) · [earnings call](https://www.investing.com/news/transcripts/earnings-call-transcript-ecopetrol-posts-strong-q2-2026-beat-as-shares-slip-93CH-4835558) |
| **FY2020/FY2021 segment weights; lifting cost 7.46 & 8.30** | [4Q21 report — corporate site](https://www.ecopetrol.com.co/wps/wcm/connect/409c1954-ab6d-442d-b5a1-ad5c55c45515/Reporte+4T21+Ecopetrol+-+MASTER+-+ENG.pdf?MOD=AJPERES&attachment=false&id=1646181312192) |
| **FY2022 segment weights; lifting 9.21; refining cash 4.48** | [4Q23 report — corporate site](https://www.ecopetrol.com.co/wps/wcm/connect/cb9f028b-ae56-4d5b-93fd-6900dfa6a30d/MASTER+-+Reporte+4T23+ENG+v2.pdf?MOD=AJPERES&CVID=oXPKyoX) |
| **FY2023/FY2024 segment weights; lifting 10.91 & 12.49; refining cash 4.55 & 5.70; TRM 4,325.05 & 4,071.35** | [4Q24 report — corporate site](https://www.ecopetrol.com.co/wps/wcm/connect/c7cd05fa-4479-46ff-bb89-5941bf8e711c/MASTER+-+Reporte+4T24+Ecopetrol+-+ENG+-+Final+-+V2.pdf?MOD=AJPERES&attachment=false&id=1741270505084) |
| FY2025 segments; 9M25 TRM 4,131.52 | [3Q25 report — corporate site](https://files.ecopetrol.com.co/web/esp/inversionista/reporte-3q25-eng.pdf) |
| 2Q26 segment mix | [Q2 2026 slides](https://ng.investing.com/news/company-news/ecopetrol-q2-2026-slides-net-income-surges-235-on-refining-strength-93CH-2637767) |
| Reserves, production, ratings | [Form 20-F FY2025](https://www.stocktitan.net/sec-filings/EC/20-f-ecopetrol-s-a-files-annual-report-foreign-issuer-c8ec0cc504ca.html) · [reserves release](https://www.prnewswire.com/news-releases/ecopetrol-records-1-944-billion-barrels-of-oil-equivalent-in-proven-reserves-at-the-close-of-2025--replacing-121-of-production-with-the-highest-contribution-in-the-last-four-years-302693276.html) |
| Dividends; event dates | [Dividends summary](https://www.ecopetrol.com.co/wps/portal/Home/en/investors/information-for-shareholders/dividends/dividends-summary) · [press-release index](https://www.ecopetrol.com.co/wps/portal/Home/en/investors/financial-results/press-releases) |

### 6.2 Price indices

| Series | Source |
|---|---|
| US PPI, oil & gas extraction | [FRED PCU21112111](https://fred.stlouisfed.org/series/PCU21112111) |
| US PPI, petroleum refineries | [FRED PCU324110324110](https://fred.stlouisfed.org/series/PCU324110324110) |
| US PPI, pipeline transportation of crude oil | [FRED PCU486110486110](https://fred.stlouisfed.org/series/PCU486110486110) |
| **US PPI, drilling oil & gas wells** | [FRED PCU213111213111](https://fred.stlouisfed.org/series/PCU213111213111) |
| **US PPI, support activities for oil & gas** | [FRED PCU213112213112](https://fred.stlouisfed.org/series/PCU213112213112) |
| **US CPI, all urban consumers** | [FRED CPIAUCSL](https://fred.stlouisfed.org/series/CPIAUCSL) |
| Colombia CPI ex food & energy | [FRED COLCPGRLE01IXOBM](https://fred.stlouisfed.org/series/COLCPGRLE01IXOBM) |
| COP/USD period averages | [FRED COLCCUSMA02STM](https://fred.stlouisfed.org/series/COLCCUSMA02STM) |

### 6.3 Colombian producer prices

| Data | Source |
|---|---|
| Dec-2025: −2.63%; mining −19.91%; manufacturing +1.03%; exported −9.72% | [DANE bulletin Dec-2025](https://www.dane.gov.co/files/operaciones/IPP/bol-IPP-dic2025.pdf) |
| Dec-2023: −5.79%; exported −24.63% | [DANE bulletin Dec-2023](https://www.dane.gov.co/files/operaciones/IPP/bol-IPP-dic2023.pdf) |
| Dec-2022: +21.81%; Dec-2021 +26.54%; exported +46.19% | [DANE bulletin Dec-2022](https://www.dane.gov.co/files/investigaciones/boletines/ipp/bol_ipp_dic22.pdf) |
| 2019–2020 variations (proxies) | [DANE bulletin Jan-2021](https://www.dane.gov.co/files/investigaciones/boletines/ipp/bol_ipp_ene21.pdf) |
| Dec-2024 +7.33% preliminary | [DANE official account](https://x.com/DANE_Colombia/status/1876709722306621534) |
| Index level and ATH | [Trading Economics](https://tradingeconomics.com/colombia/producer-prices) · [La República](https://www.larepublica.co/indicadores-economicos/macro/ipp) |
| Methodology | [DANE IPP históricos](https://www.dane.gov.co/index.php/estadisticas-por-tema/precios-y-costos/indice-de-precios-del-productor-ipp/ipp-historicos) · [Banco de la República](https://www.banrep.gov.co/es/glosario/ipp) |

### 6.4 Politics, corporate actions, commodities, silver

Unchanged — see the published artifact "Ecopetrol Dossier" §10 for the full hyperlinked table.

### 6.5 Not citable to a URL

Every price level, channel rail, wedge slope, kumo band and RSI reading in docs 19 and 19d comes from **pixel extraction of user-supplied TradingView charts**. Calibration constants, validations and residual error are in doc 19d §1. Cite as measurements with a stated method, never as vendor data.
