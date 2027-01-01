# 19f — Ecopetrol (EC): quarterly reconciliation, provenance and events-vs-price

Built 8 September 2026. Supersedes the annual deflator work in 19e where the two disagree.
Extended the same day with §7–§9: the drawn channel measured off the daily chart, and the EC/SILVER
ratio on both timeframes.

## What changed

Everything that was annual is now quarterly. The financial panel runs **1Q2021 – 2Q2026, 22 quarters**,
all from Ecopetrol's own quarterly reports. The price panel runs **4Q2020 – 3Q2026** from 302 weekly bars,
and now also **326 daily bars, 20 May 2025 – 4 Sep 2026**. The deflator panel runs **1Q2018 – 3Q2026**
from monthly FRED observations.

## Deliverables

| File | What it is |
|---|---|
| `EC_quarterly_databook.xlsx` | 13 tabs, 1,421 formulas, zero errors. INDEX, M-RAW, Q-FX, Q-PL, Q-SEGMENTS, Q-DEFLATORS, Q-REAL, Q-OPS, Q-PRICE, EVENTS, SOURCES, DATA-POINT-MAP, VALIDATION |
| `EC_source_register.xlsx` | 6 tabs: SUMMARY, ALL-SOURCES, PDF-LIBRARY, COMPANY-REPORTS, FIELD-MAP, EVENT-SOURCES |
| `EC_channel_and_silver_ratio.xlsx` | 7 tabs: README, DAILY-PRICE, CHANNEL-STATS, RATIO-MONTHLY, RATIO-WEEKLY, RATIO-LEVELS, DECOMPOSITION, METHOD |
| `Ecopetrol_Source_and_Provenance_Register.pdf` | 23pp. Every data point traced to its document, with the check run on it |
| `Ecopetrol_Developments_vs_Price_Action.pdf` | 14pp. 24 quarters of price action against 82 dated developments |
| `Ecopetrol_Channel_and_Silver_Ratio.pdf` | 8pp. Channel containment and the ratio on both timeframes |
| Artifact **Ecopetrol Dossier** | Extended to 12 sections; §10 "The channel, measured" and §11 "The ratio, both timeframes" added 8 September |

## Correction to earlier work — the annual indices in 19e are withdrawn

The annual deflator indices published in 19e do not reproduce from monthly source data that has now been
re-fetched and matched digit-for-digit against FRED (36 observations across two series, two full calendar
years, all matching). Recomputed values differ by up to **3.35 index points**:

| Series | Year | Published in 19e | Recomputed | Δ |
|---|---|---|---|---|
| Oil & gas extraction PPI | 2022 | 169.611 | 166.259 | −3.353 |
| Oil & gas extraction PPI | 2021 | 113.436 | 110.917 | −2.519 |
| Petroleum refineries PPI | 2022 | 154.414 | 152.610 | −1.804 |
| Petroleum refineries PPI | 2020 | 57.884 | 59.757 | +1.873 |
| US CPI | 2022 | 92.246 | 90.889 | −1.357 |
| Colombia core CPI | 2024 | 95.059 | 96.224 | +1.165 |

**The direction of every conclusion in 19e survives, and the evidence is now stronger** — the circularity
test moved from 8 annual observations to 22 quarterly ones.

## Second correction — the channel slope

The events study and the first version of this note said the channel rails advance "about seven cents a
week." **They advance $0.179 a week ($0.0359 per trading day).** The dossier's §08 had it right at the
time — $0.744 a month, the same number — so the error was in the later write-ups, not the measurement.
The convergence date is unaffected. Measured rail values now supersede the estimated ones:

| | Quoted 7 Sep | Measured 8 Sep |
|---|---|---|
| Upper rail | 19.65 | **19.628** |
| Upper-mid | — | 18.595 |
| Median | 17.59 | **17.562** |
| Lower-mid | — | 16.529 |
| Lower rail | 15.53 | **15.496** |
| Channel position | 0.42 | 0.425 |

## Circularity test, quarterly, 1Q21–2Q26 (n = 22), correlation with quarterly Brent

| Deflator | r | Verdict |
|---|---|---|
| US CPI (Lens G) | −0.005 | clean |
| Support activities for oil & gas PPI | +0.061 | clean |
| **ERB-C composite** | **+0.065** | **clean — this is the one to use** |
| Ecopetrol's own reported lifting cost | −0.074 | clean |
| Upstream cost blend, 0.6 drilling + 0.4 support (Lens C) | +0.140 | clean |
| Drilling oil & gas wells PPI | +0.177 | clean |
| Pipeline transportation of crude PPI | −0.225 | clean |
| Oil & gas extraction PPI (Lens P) | **+0.855** | circular |
| ERB-P composite | **+0.888** | circular |
| Petroleum refineries PPI | **+0.944** | circular |

**ERB-C definition (quarterly, time-varying segment weights from disclosed segment EBITDA):**
upstream × (0.6·drilling PPI + 0.4·support-activities PPI) + midstream × pipeline PPI +
downstream × US CPI + ISA × US CPI. Indexed to the 2025 four-quarter average = 100.

## The sign test

2Q26 versus the 2Q22 peak quarter, EBITDA:

| Basis | Change |
|---|---|
| Nominal USD | **−13.7%** |
| Lens P (oil PPI) | **+29.7%** |
| Lens C (upstream cost) | −19.9% |
| Lens G (US CPI) | −20.0% |
| **ERB-C** | **−22.5%** |

The oil-price deflator reports 30% real *growth* where every non-circular basis reports a ~20% real
*decline*. That is the whole argument for the custom adjuster, now demonstrated at quarterly frequency.

## Cumulative 1Q21 → 2Q26

Revenue: nominal USD +129.9% · Lens P +69.1% · Lens C +82.2% · Lens G +82.1% · ERB-C +81.0% · ERB-P +63.3%
EBITDA: nominal USD +112.5% · Lens P +56.2% · Lens C +68.4% · Lens G +68.3% · ERB-C +67.2% · ERB-P +50.9%

## The events-vs-price finding

Quarterly, n = 21:

| Relationship | r |
|---|---|
| EC return vs same quarter's Brent change | +0.376 |
| EC return vs same quarter's USD EBITDA change | **+0.050** |
| EC return vs same quarter's USD revenue change | −0.270 |
| EC return vs same quarter's real EBITDA change (ERB-C) | +0.047 |
| EC return vs **next** quarter's Brent change | +0.495 |
| EC return vs **next** quarter's USD EBITDA change | **+0.514** |

**The stock leads the fundamentals by one quarter.** Twice in five years its worst quarter coincided with
the company's best: 2Q22 (−41.9% on the tape, USD 5,673mn EBITDA — the panel high) and 4Q25 (+15.7% on the
tape, USD 2,607mn EBITDA and USD 400mn net income — the panel low, in the other direction).

Politics-dominated quarters (2Q22, 3Q22, 1Q25, 4Q25, 2Q26) averaged **−5.1%**; all others **+4.7%**.
Across all 22 results releases the mean +2-week move was **+1.44%**, positive in 14 of 22 — mildly
positive and largely uninformative, consistent with a tape that has already priced the quarter.

---

## 7. The drawn channel, measured off the daily chart

The parallel channel is five lines, not one: two solid rails, a dashed median, two dotted quartile lines.
Fitted independently, the five slopes agree to **0.0002 px/px** and the four gaps measure 108.5 / 108.4 /
108.6 / 108.0 px — equal quartiles of one object, drawn from **18 December 2025** and projected to about
20 October 2026.

| Property | Value |
|---|---|
| Channel width | **$4.13** (constant) · each quartile band $1.03 |
| Rail advance | **$0.0359 per trading day** = $0.179/week = $0.744/month |
| Rails on 4 Sep 2026 | 15.50 / 16.53 / 17.56 / 18.59 / 19.63 |
| Close 17.25 | channel position **0.425** |

### Containment — 179 trading days inside the drawn window

| Test | Result |
|---|---|
| Bars **closing** inside the rails | **179 / 179 = 100.0%** |
| Bars with the whole high-to-low range inside | 178 / 179 = 99.4% |
| Highs piercing the upper rail | **1** — 22 June 2026, by $0.01 (0.3% of the width) |
| Lows piercing the lower rail | **0** — never touched |

The single piercing was the session after the runoff, when the local share fell 8.52%. The tape poked
above the upper rail on the news and was sold the same day.

### Occupancy and rail behaviour

Mean close position **0.443**, median 0.447 — the price lives just below the median and spends 73% of its
time in the two middle bands. Q1 19.0% · Q2 43.6% · Q3 29.6% · Q4 7.8%.

Twenty-three bars wicked into the top or bottom decile, but they cluster into **six episodes** — six is
the honest sample size, not twenty-three.

| Rail | Episode | +5d | +10d | +20d |
|---|---|---|---|---|
| Lower | 18–29 Dec 2025 | +10.7% | +15.2% | +29.5% |
| Lower | 7–18 May 2026 | +7.6% | +15.7% | +14.4% |
| Lower | 30 Jun – 7 Jul 2026 | +10.0% | +12.5% | +11.0% |
| Upper | 19 Mar 2026 | +1.1% | +3.5% | −7.4% |
| Upper | 30 Mar – 2 Apr 2026 | −6.9% | −10.5% | −8.1% |
| Upper | 22 Jun 2026 | −10.4% | −9.6% | +1.7% |

All three lower-rail approaches produced double-digit gains within twenty sessions. The upper-rail
approaches were messier — two of three lower at twenty days, none more than +3.5% in the first fortnight.

### RSI maps onto channel position

Across the 179 bars, **RSI(14) correlates +0.741 with channel position**:

> **RSI = 41.9 + 34.9 × position**

Mean RSI by band: Q1 47.0 · Q2 56.0 · Q3 63.2 · Q4 68.3. One quartile ≈ **8.7 RSI points**. On 4 September
position 0.425 with RSI 54.8 against a fitted 57.1 — a 2.3-point shortfall.

### Cloud and convergence

Closes clear of the Ichimoku cloud on **156 of 179 days (87.2%)**; the only sustained lapse was 4–22 May
2026, which is also the second lower-rail episode — cloud and rail arrived together and the price bounced
off both. The cloud now sits at **15.35–16.01**, its top *above* the lower rail, so it is the first
support on a decline.

**The lower rail reaches $17.25 on 13 November 2026** — 48.9 trading days — the same week the 3Q26 print
is due (3Q25 landed 13 November 2025). A flat price loses about two points of channel position a month.

## 8. EC/SILVER — both timeframes

Weekly chart calibrated on five drawn levels (max residual 0.002); daily on three (max residual 0.00005).

### The annual sequence

2013 high **2.4426** → 2026 low **0.1105**: a 95% decline in Ecopetrol measured in silver.

| Year | High | Low | Year | High | Low |
|---|---|---|---|---|---|
| 2013 | 2.3999 | 1.7888 | 2022 | 0.8362 | 0.3846 |
| 2018 | 1.9124 | 0.8699 | 2023 | 0.6924 | 0.3352 |
| 2020 | 1.1665 | 0.3779 | 2024 | 0.5509 | 0.2318 |
| 2021 | 0.8969 | 0.3936 | 2025 | 0.3329 | 0.1218 |
| | | | **2026** | **0.2925** | **0.1105** |

**The caveat that must lead any write-up:** the 2026 high (0.2925) is *below* the 2025 high (0.3329),
which is below 2024's (0.5509). On an annual basis the sequence of lower highs is intact. The trendlines
have broken; the structure has not.

### What is cleared, what is not (ratio 0.2603 on 4 Sep)

| Line or level | Value | Ratio vs it | Status |
|---|---|---|---|
| 2013-anchored descending line | 0.4428 | −41.2% | still overhead, never touched |
| 0.5566 shelf | 0.5566 | −53.2% | last at/above it Aug 2023 |
| 0.3744 shelf | 0.3744 | −30.5% | last at/above it Sep 2024 |
| Overhead line B (daily) | 0.2853 | −8.8% | second resistance |
| Overhead line A (daily) | 0.2771 | −6.1% | nearest resistance |
| Daily Ichimoku cloud | 0.2507–0.2721 | — | **ratio is inside it**; forward daily cloud turns red |
| 0.2295 horizontal | 0.2295 | +13.4% | reclaimed Jun 2026, **held 28 Aug at 0.2350** |
| 2015-anchored weekly downtrend | 0.2145 | +21.4% | **crossed week of 18 Jul 2026 — once, no whipsaw** |
| Weekly Ichimoku cloud top | 0.1914 | +36.0% | clear; forward weekly cloud **green** at 0.2026–0.2386 |
| 2023–25 descending channel, upper rail | 0.1634 | +59.3% | whole channel now below the ratio |

**The two timeframes disagree, and that is the honest state.** Weekly: clear of its cloud by 36%, above an
eleven-year downtrend crossed once and held, forward cloud green. Daily: back *inside* a cloud whose
forward twist is red, two descending lines directly overhead at 0.2771 and 0.2853.

### The decomposition — re-measured

| Leg | EC/SILVER | Ecopetrol | Silver | EC share of the move |
|---|---|---|---|---|
| 22 Jan → 4 Sep 2026 | +124.1% | +41.7% | −36.8% | **43%** |
| 30 Jul → 4 Sep 2026 | −5.8% | +1.5% | +7.7% | — |

Implied silver: $105.04 at the ratio low, $61.65 at the 30 July ratio high, **$66.42 now**.

Two conclusions pointing opposite ways. **(1)** Fewer than half the log-points of the +124% are Ecopetrol;
silver falling did the rest. Better than §07's estimate of a third, but still not an Ecopetrol-driven
ratio. **(2)** Since 30 July the ratio is down 5.8% *while Ecopetrol is up 1.5%* — the entire pullback is
silver rebounding. Nothing in five weeks of ratio weakness is EC underperforming, which is exactly where
an undecomposed ratio chart misleads.

## 9. Verification log

- FY checksum, 2021–2025: quarters summed against the company's own FY figure. Max |Δ| — revenue 1 COP bn,
  EBITDA 2, net income 1, operating income 10. All ≤0.024%.
- FX: company-reported vs OECD monthly mean agree to within 0.18% in all 5 quarters where both exist.
- FRED transcription re-verified: PCU21112111 2022+2025 (24 months) and COLCPGRLE01IXOBM 2022 (12 months),
  all matched digit-for-digit.
- Q-REAL cross-checked against independent Python: 0 mismatches over 22 quarters × 3 columns.
- Production and lifting cost quarterly means reproduce company FY figures to 0.2 kboed / 0.1 USD/bbl.
- 123 source links fetched 8 September 2026: all resolve, 1 via a scheme redirect. None dead or blocked.
- **Daily chart extraction validated against the chart header**: H 17.474 vs printed 17.48, L 16.950 vs
  16.95, O 17.360 vs 17.37, RSI 54.82 vs printed 55.01.
- **Channel geometry self-validates**: five independently fitted lines with slopes agreeing to 0.0002 and
  equal quartile spacing to 0.6 px.

## Open items

- **2Q26 report located** (was open in 19d/19e): `https://files.ecopetrol.com.co/web/esp/inversionista/reporte-2q-2026.pdf`.
  The 2026 naming convention changed to `reporte-2q-2026.pdf`; the guessed `reporte-2q26-eng.pdf` shapes 404.
- Colombia DANE IPP is annual-only here. Monthly needs ~100 bulletin fetches at
  `https://www.dane.gov.co/files/operaciones/IPP/bol-IPP-<mes><año>.pdf`. It is not an independent check
  anyway: r = +0.93 with the US oil PPI.
- OECD COP/USD on FRED ends 2023-12; Colombia core CPI ends 2025-04; US CPI has no 2025-10 observation.
- ISA segment EBITDA is a residual in 6 quarters (3Q21, 4Q21, 2Q22, 3Q22, 4Q22 and pre-consolidation),
  flagged per row rather than smoothed.
- Operating income differs between company reports and third-party feeds in most quarters (10% in 4Q25).
  Definition difference, not error. Carried as a variance column, used nowhere.
- **The EC/SILVER series is monthly (weekly chart) and weekly (daily chart)** because both charts render
  ~2.6 px per bar — below the resolution for reliable per-bar extraction. A daily ratio series would need
  a zoomed screenshot.

## Where the chart stands

Last print **$17.25, Friday 4 September 2026, 16:00 EDT**. Channel at 15.50 / 16.53 / 17.56 / 18.59 /
19.63; close at position 0.425. First support is the Ichimoku cloud top at **16.01**, then the lower rail
at **15.50**. The lower rail reaches $17.25 in the week of **13 November 2026**, the same week the 3Q26
print is due. Nearest scheduled event is the **15 September EGM board vote** — and on the evidence of
3Q24 and 2Q22, governance events move this stock harder than earnings do.

For the ratio, the line to defend is **0.2295**. It held its first retest on 28 August at 0.2350. If it
goes, the July–September move becomes a failed breakout and the eleven-year downtrend is back in force.
If it holds, the next structural level is 0.3744 — 30% away, untouched since September 2024.
