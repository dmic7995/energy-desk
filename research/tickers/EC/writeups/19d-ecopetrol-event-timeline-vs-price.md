# 19d — Ecopetrol (EC): Segmented Overview, Event Timeline, the Silver Decomposition & the Weekly Frame

*Compiled 2026-09-03; extended 2026-09-04 with §6 (EC/silver decomposition) and §7 (the weekly frame — channel, wedge, prior channel, RSI regime). Companion to doc 19 (technical), 19b (corporate/fundamentals) and 19c (production & product portfolio). This document extracts the actual price series from the user's charts, lines every event of 2020–2026 up against the move it produced, tests the whole advance against silver, and measures every drawn structure on the weekly. Published as the artifact "Ecopetrol Dossier".*

**Last price used throughout: $17.25, weekly close 4 September 2026.**

---

## 1. Method — pixel calibration, and its limits

Charts used: the **full-history daily PNG** (Jan 2021 → 3 Sep 2026), the **EC/SILVER weekly JPEG**, and the **full-history weekly nominal JPEG** (2017 → 4 Sep 2026).

**Daily PNG.** `price = 15.21 + (560.5 − y)/82.45`, anchored on the white $15.21 and red $6.15 dashed lines; validated by the $17.41 last-price dotted line at y = 379.1 vs 378.5 observed. Dates: x = 109 is 2021-01-01 at 1.3443 px/day, reproducing every calendar gridline to within 1 px. The last data column returns H 17.87 / L 17.40 — exactly the reported bar.

**Weekly nominal JPEG.** `price = 15.21 + (776 − y) × 0.0212694` (linear), solved on the white $15.21 and yellow $23.42 horizontals, checked against every $2.00 gridline from 6.00 to 28.00. Dates: x = 211 is 2018-01-01 at 230.5 px/year (0.6311 px/day); the 4 September bar lands at x = 2210.2 against a measured last column of 2211.

**EC/SILVER JPEG.** `ratio = (1256 − y) × 0.0017723` (linear), verified against **five** labelled levels — 1.91, 1.06, 0.5566, 0.3744 and the 0.2606 last price — all to within 0.001.

**Three gotchas, all of which cost real time.**
1. On the daily PNG, the dotted last-price line is drawn in the *exact* candle red; rows 377–380 must be masked or every column reports a spurious high at the current price.
2. Dates carry a ~2-day drift that one known event fixes (the 1 June election session, the 22 June −8.5% day, the 18 August 12-month high).
3. **The RSI sub-panel is the easiest thing on the chart to get wrong — see §1.3.**

### 1.1 The JPEG rule

JPEG chroma subsampling destroys exact candle colours: on the ratio chart the "candle" colours came back as `(97,47,50)`, `(172,84,98)`, `(206,69,87)` — cloud fill, drawn trendlines and candles blended. Exact matching returns nothing; tolerance matching pulls in the cyan Ichimoku lines (`34,175,193` is within 42 of teal on the blue channel).

**The rule: on a JPEG, calibrate the axes but be sceptical of the series.** Axis calibration survives compression perfectly. Candles may or may not, and it depends on candle width: at ~2 px (the ratio chart, ten years across 2,800 px) extraction failed; at ~5 px (the weekly nominal chart) it worked and agreed with the independent daily PNG to within ~0.5%.

**Drawn overlay lines survive compression far better than candles**, because they are long, straight and continuous. On the weekly nominal JPEG the wedge boundaries, the 2020–2022 channel and the current channel all fitted cleanly even though individual candles were marginal. When a JPEG defeats the candle extraction, the drawn structures are still recoverable.

**And treat a suspicious extraction as a hypothesis, not as noise.** The ratio series' 2026 minimum of ~0.112 looked like trendline contamination until silver's actual January path was checked — at which point it turned out to be real, and pinned the ratio's low to silver's blow-off top.

### 1.2 Corrections to doc 19's pivots — cross-validated

| Doc 19 said | Measured (weekly) | Measured (daily PNG) |
|---|---|---|
| Cycle high **Oct 2018** $27.92 | **$27.1, week of 24 Sep 2018** | outside window |
| Lower high **Apr 2019** $23.21 | **$23.21, week of 18 Mar 2019** — value exact, month wrong | outside window |
| Pre-COVID high **Feb 2020** $20.92 | **$20.85, week of 13 Jan 2020** | outside window |
| COVID low **Apr 2020 $6.30** | **$7.00, week of 16 Mar 2020** | outside window |
| Post-COVID high **May 2022** $19.77 | **$19.72, week of 18 Apr 2022** | $19.81, week of 11 Apr |
| Lower high Feb 2023 $12.34 | ~$13.08, Sep 2023 | $13.14, 18 Dec 2023 |
| Lower high Jan 2024 $13.13 | **$12.87, 1 Apr 2024** | $12.90, 1 Apr 2024 |
| Base low **Dec 2024** $7.15 | **$7.34, week of 11 Nov 2024** | **$7.22, week of 11 Nov 2024** |
| Mar 2025 high $11.01 | **$10.93, 17 Feb 2025** | ~$11.0 intraweek, 17 Feb 2025 |
| — | 2026 high **$18.17, 17 Aug** | $18.19, 18 Aug |

**Two matter.** (1) EC topped in **April 2022, two months before Petro won** — it was already discounting him. (2) **$6.15 is not the COVID low**; the lowest weekly bar is $7.00 and the line sits ~12% beneath it. Doc 19 §4.6's label is wrong, though nothing depends on it.

Reading down the corrected highs — 27.1 · 23.21 · 20.85 · 19.72 · 13.1 · 12.87 · 10.93 · 18.17 — doc 19's **ten-year contracting coil is intact**: 2026 has not cleared 2022.

### 1.3 The RSI sub-panel trap — and a published error it caused

An RSI panel's gridlines are **not evenly spaced in value**. TradingView draws solid gridlines at 80/60/40/20 *and* dashed band edges at 70/30 plus a dashed 50 midline. A naive "find the brightest rows and assume equal steps" routine will pick a mixed set and assign the wrong interval.

**On the EC/SILVER chart this produced a real error that was published before it was caught.** The two brightest rows (y = 1380 and 1534) were assumed to be 20 RSI points apart; they are **30 apart** (80 and 50). Every reading was stretched by a factor of 1.50.

**The robust procedure, which should now be standard:** find the **shaded band** by detecting the step in *background* luminance, not the gridlines. The shaded region is always exactly 30–70, so its two edges give 40 RSI points and a px-per-point scale in one step. Then verify against every gridline before using it.

| Chart | Shaded band (y) | px / point | Formula |
|---|---|---|---|
| Weekly nominal | 1443 → 1631 | 4.70 | `RSI = 70 − (y−1443)/4.70` |
| EC/SILVER weekly | 1432 → 1637 | 5.125 | `RSI = 70 − (y−1432)/5.125` |

The nominal chart's readings were derived this way and are correct as published. The ratio chart's were not, and are corrected in §6.5.

---

## 2. Segmented corporate overview

### 2.1 The five lines

| Segment | FY25 EBITDA share | ≈ COP tn | What is in it |
|---|---|---|---|
| **Exploration & Production** | 51% | 23.8 | Llanos heavy oil (Rubiales/Quifa, Castilla, Chichimene, Akacías/CPO-09, Caño Sur); Middle Magdalena (La Cira–Infantas, Casabe, Yariguí); Piedemonte gas (Cusiana/Cupiagua); Hocol; Permian JV with Oxy; US GoM; **Brava Energia 51% from Aug 2026** |
| **Transport & Logistics** | 24% | 11.2 | Cenit (100%); Ocensa ~72.6%, Bicentenario, ODL, ODC; Coveñas terminal. 1,125 kbd in 2Q26 |
| **Transmission & Toll Roads** | 19% | 8.9 | ISA ~51.4%, bought from the Nation Aug 2021 for COP 14.2tn; 50,564 km; Colombia/Brazil/Peru/Chile; Internexa |
| **Refining & Petrochemicals** | 6% | 2.8 | Barrancabermeja ~250 kbd, Cartagena/Reficar ~200 kbd, Esenttia |
| **Low Emission Solutions** | — | — | 950.6 MW renewables, Jemeiwaa Ka'I wind, solar portfolios, H₂, CCUS. Capital sink, no segment EBITDA |

**Lead with this:** midstream tariffs plus regulated transmission are **43% of FY2025 EBITDA** — ~COP 20tn of contracted, largely oil-insensitive cash flow. EC is not a pure E&P.

**Ownership:** the state holds ~88.5% and is regulator, royalty recipient, tax authority, dividend recipient and — via the FEPC (doc 19c §7) — **debtor**. FY2025 transfers to the Nation ~COP 34.6tn. Free float ~11.5%.

### 2.2 The annual series (COP tn unless noted)

| FY | Revenue | EBITDA | Net income | Production (kboed) | Dividend (COP/sh) | Note |
|---|---|---|---|---|---|---|
| 2020 | 50.0 | 16.8 | 1.7 | 697 | 17 | Brent $43.2 |
| 2021 | 91.7 | 42.0 | 16.7 | 679 | 448 | ISA from August; RRR 200% |
| 2022 | 159.5 | 75.2 | 33.4 | 709 | 593 | Peak everything |
| 2023 | 143.1 | 60.7 | 19.1 | 737 | 312 | Second-best year on record |
| 2024 | 133.3 | 54.1 | 14.9 | 746 | 214 | Nine-year production high |
| 2025 | 119.7 | 46.7 | 9.0 | 745 | 121 | Brent $68.19 vs $73 plan |
| 1H26 | 68.8 | 31.1 | 8.95 | 715.5 | — | 45.2% margin; below guidance |

FY2025's COP 121 was **approved above management's COP 110 proposal** at the 27 March 2026 AGM (55.1% payout, 90.92% support, plus a COP 20.7tn occasional reserve). Dividend down 80% from 2022 in four years.

**2Q26 in one line:** revenue COP 40.2tn (+35%), EBITDA COP 17,675bn (+59% from 11,130bn), net income COP 6.06tn (+235%) — best quarter since 4Q22 — with production *down* 6.6% to 705.8 kboed and the Permian down ~30%. Downstream took **17% of group EBITDA** (≈COP 3.0tn vs 665bn), ~36% of the entire group increase, on a refining margin of $29.8/Bl vs $12.5/Bl, Cartagena a record $31.6/Bl.

### 2.3 Reserves and the recovery-stage angle

1,944 mmboe proved at YE2025, RRR 121%, reserve life 7.8 years. Of ~300 mmboe of gross additions: **142.6 (48%) enhanced recovery, 140.8 (47%) revisions, 16.1 (5%) extensions and discoveries.** ~310 kboed / ~42% of production is injection-supported across 20 waterflood and 4 chemical-EOR fields; tertiary recovery being initiated at Chichimene, Castilla, Rubiales and Caño Sur. Lifting cost $12.20/bbl.

---

## 3. The arc, in four regimes

| Regime | Window | Move | What defined it |
|---|---|---|---|
| **Reflation** | Jan 2021 – Apr 2022 | ~$13.4 → $19.7–19.8 | Vaccine trade then the Ukraine spike. **ISA closes 20 Aug 2021** — the difference between 1.6× and 2.3× gross debt/EBITDA |
| **The Petro shock** | Apr – Sep 2022 | → $8.6–9.2 | Peak arrives *before* the vote; −52% from the week of 20 June. No new E&P contracts, fracking pilots cancelled, the FEPC receivable |
| **The grind** | 2023 – Nov 2025 | $13.1 → $7.2–7.3 → $8.9 base | Falling wedge; lower highs $13.1 (2023), $12.87 (Apr 24), $11.32 (Dec 25) on rising lows. Dividend 593→214→121. IG → BB−/Ba2 |
| **The re-rating** | Sep 2025 – now | $9.0 → $18.17 | Colcap +44% in 2025, +43% into Apr 2026 on the election. **Wedge breaks ≈$9.00 in Sep 2025** (see §7.5). Then Hormuz, then a record refining quarter |

### 3.1 Long-chart event key

| # | Date | Cat | Event |
|---|---|---|---|
| 1 | 20 Aug 2021 | corp | ISA closes, COP 14.2tn for 51.4% |
| 2 | Apr 2022 | oil | Cycle high $19.7–19.8, Brent >$100 |
| 3 | 19 Jun 2022 | pol | Petro wins the runoff; −52% by late Sep |
| 4 | 2023 | pol | Exploration-contract freeze confirmed |
| 5 | Nov 2024 | oil | Base low $7.22–7.34 |
| 6 | 5 Feb 2025 | pol | Petro orders the Permian JV sold, one day after Oxy extends it (~$5.5bn ≈ 27% of market cap) |
| 7 | 24 Oct 2025 | pol | OFAC sanctions President Petro |
| 8 | 22–24 Dec 2025 | corp | Fitch cuts after the sovereign; then 100% of Shell's Caribbean gas blocks |
| 9 | 29 Feb – Mar 2026 | oil | Strike on Iran; Hormuz partly closed; Brent → ~$126 |
| 10 | 21–22 Jun 2026 | pol | De la Espriella wins by ~1 pt; local share −8.52% |
| 11 | 4 Aug 2026 | res | Q2: net income +235% |

---

## 4. Since December 2025 — eleven legs

Extracted midpoints; intraday equivalents are higher (June high 17.75, August high 18.17–18.19).

| # | Leg | From → to | Move | Driver |
|---|---|---|---|---|
| 1 | Base breaks out · 24 Oct → 20 Nov 25 | 8.94 → 10.50 | **+17%** | Q3 2025 on 13 Nov: earnings miss, costs beat — lifting cost $11.8/bbl, COP 4.1tn efficiencies, 751 kboed, +3.75% on the print. Under it, the Colcap's election re-rating |
| 2 | Wedge retest · 20 Nov → 22 Dec 25 | 10.50 → 9.30 | −11% | Fitch downgrades 22 Dec after the sovereign cut |
| 3 | New-year gap · 22 Dec → 26 Jan 26 | 9.30 → 13.01 | **+40%** | 24 Dec: Shell's COL-5 / Purple Angel / Fuerte Sur. From 2 Jan: Maduro extraction, Venezuela sanctions, Iran. Brent +15% |
| 4 | Digestion · 26 Jan → 3 Mar 26 | 13.01 → 11.71 | −10% | Reserves (19 Feb) read as fine, not exciting. Prosecutors move on Roa, 9 Feb |
| 5 | Hormuz · 3 Mar → 3 Apr 26 | 11.71 → 15.10 | **+29%** | 29 Feb strike, Strait partly closed, Brent ~$126. FY2025 results 5 Mar; AGM 27 Mar |
| 6 | Crude normalises · 3 Apr → 10 May 26 | 15.10 → 12.84 | −15% | War premium bleeds out. Moody's → Ba2 (23 Apr); 20-F (30 Apr); Q1 revenue −8.7% |
| 7 | Election bid · 10 May → 21 Jun 26 | 12.84 → 16.75 | **+30%** | First round 31 May: 43.7% / 40.9%. Colcap +5.5%, EC +7–9% in a session, peso to 3,576 |
| 8 | Sell the news · 21 Jun → 1 Jul 26 | 16.75 → 14.37 | −14% | Runoff won 49.7–48.7; local share −8.52% on 22 Jun; Brent to $77.90 |
| 9 | Earnings and Brazil · 1 Jul → 19 Aug 26 | 14.37 → 18.01 | **+25%** | Brent toward $90. Roa exits 30 Jul. Q2 on 4 Aug. Brava 51% closes 17 Aug. 12-month high 18 Aug |
| 10 | Governance pause · 19 Aug → 29 Aug 26 | 18.01 → 16.49 | −8% | Board resignations, two management shuffles in five days, 15 Sep EGM. July operated crude −2%, gas −5.6% |
| 11 | Recovery · 29 Aug → 4 Sep 26 | 16.49 → **17.25** | +5% | Back to just under the channel median |

### 4.1 Event register, Dec 2025 → Sep 2026

**2025** — 13 Nov Q3 · 18/27 Nov board · 21 Nov USD 530mn loan · 13/28 Nov solar (≤88.2 MWp) · 27 Nov 2026 capex COP 22–27tn (from 24–28) · 11 Dec board · **22 Dec Fitch downgrade** · 22 Dec "potential transaction" comment · **24 Dec 100% of the southern-Caribbean blocks** · 24 Dec USO renegotiation.

**2026** — 7 Jan CBA · 15/19 Jan board slate · 26 Jan VAT proceedings on fuel imports · 5 Feb EGM · **9 Feb prosecutors move on Roa** · **19 Feb reserves 1,944 mmboe, RRR 121%** · **4 Mar dividend proposal COP 110** · **5 Mar FY2025 results** · **11 Mar Roa charged** · **27 Mar AGM approves COP 121** · 1 Apr FEPC 1Q25 settlement + USD 1.25bn authorisation · **7 Apr Roa steps down temporarily** · 8 Apr S&P revision · **23 Apr Moody's → Ba2 *and* Brava agreement** · **30 Apr 20-F** · 11 May Prosecutor's decision · **12 May Q1 2026** · 19 May Jemeiwaa Ka'I 49% · **25 May Brava tender offer** · **31 May first round** · 13 Jun USO agreement · 15 Jun CVM suspends the offer · **16 Jun S&P affirms** · **21–22 Jun runoff** · 30 Jun FEPC 2Q25 paid · 16 Jul CVM appeal · **23 Jul board + "update regarding the President"** · **27 Jul cybersecurity incident** · **30 Jul Roa exits; 31 Jul Hurtado acting president** · **4 Aug Q2 2026** · **5 Aug Brava auction ~25%** · **17 Aug Brava 51% completed, $1.2bn** · 27/31 Aug management changes · **28 Aug board slate for the 15 Sep EGM**.

---

## 5. What is still unpriced

1. **15 Sep 2026 EGM** — six of nine seats replaced plus a bylaw change on board continuity. With 88.49% of the register the outcome is decided; the question is who runs the company.
2. **Early Nov 2026 Q3** — first quarter consolidating Brava (~42 kboed net, ~7% revenue / ~8% EBITDA pro forma) against a refining margin that must mean-revert from $29.8/Bl and volumes that have missed twice. **See §7.2: this is also the week the channel's lower rail reaches today's price.**
3. **The FEPC turns** — COP 8–12tn receivable guided for year-end at Brent $84–90; only COP 1–3tn accumulates in 2027 at Brent $72.
4. **Exploration policy** — De la Espriella campaigned on restored drilling *and* on "starting with Ecopetrol" on corruption.
5. **Brava's bridge** — one-year financing, 2.5× ceiling, 2.0× at 2Q26, to be refinanced into a BB−/Ba2 credit under a new board.
6. **Permian attrition** — −30% YoY in 2Q26; the Oxy development plan was extended in Feb 2025 only through **June 2026**.

---

## 6. The silver decomposition — and a correction to doc 19

### 6.1 The levels, measured

| Level | Ratio | From 0.2606 | What it is |
|---|---|---|---|
| Support | **0.2295** | −11.9% | the 2024–25 basing shelf |
| **Now (4 Sep 2026)** | **0.2606** | — | +1.42% on the week |
| T1 | 0.3744 | +43.7% | doc 19's first objective |
| T2 | 0.5566 | +113.6% | 2024's high was 0.5476 — the level that would end the downtrend |
| T3 | 1.06 | +306.8% | parity-era shelf |
| LT | 1.91 | +633% | just under the 2018 high of ≈2.08 |

### 6.2 What silver actually did

| Date | Silver | Note |
|---|---|---|
| 4 Sep 2025 | $40.67 | one year ago |
| 26 Dec 2025 | ~$79 | first approach to $80 |
| 29 Dec 2025 | **$83.62** | record at the time |
| 1 Jan 2026 | — | China's export controls take effect; US added silver to the critical-minerals list Nov 2025 |
| 23 Jan 2026 | >$100 | first time |
| **29 Jan 2026** | **≈$121** | the peak |
| 29–30 Jan 2026 | **→ <$75** | **−30%+ in about thirty hours** |
| late Jun 2026 | high $50s | low of the correction |
| 4 Sep 2026 | **$65.54** | +61.2% YoY, ~46% below the January high |

*Source discrepancy, flagged:* one source dates the peak to $111.36 on 27 January; three others give ≈$121 on 29 January. The extracted ratio low (~0.112 with EC at $12.4–12.9) implies $111–115, between them. **$121 / 29 January is used** as the majority reading.

### 6.3 The decomposition

| Window | EC | Silver | EC/silver |
|---|---|---|---|
| **4 Nov 2024 → 4 Sep 2026** (EC's whole advance) | +139% | +120% | **+8.9%** |
| **4 Sep 2025 → 4 Sep 2026** (twelve months) | +88% | +61% | **+15.6%** |
| **29 Jan 2026 → 4 Sep 2026** (the "breakout") | +33% | **−46%** | **+144%** |

Log-contribution split on the third row: EC ×1.33 against silver ×1.85 — **silver's collapse is about two thirds of the breakout, Ecopetrol about one third.**

### 6.4 The correction to doc 19 §6

Doc 19 concluded on 2 September that the break at 0.2682 was "EC-driven". **That holds for the twelve-month window and fails for the eight-month one that produced the breakout.**

- Over EC's full advance, **+139% in dollars is +8.9% in silver.**
- Over twelve months EC genuinely outran silver by ~16 points. Real, and worth saying.
- The breakout itself is mostly a denominator event.

**"EC has stopped losing to the debasement" is right. "EC is beating it" is not — and neither is "the ratio breakout is EC strength."**

### 6.5 Structure and momentum on the ratio — RSI figures corrected 4 Sep

- **Ichimoku:** the ratio trades above a **green forward kumo at ≈0.19–0.23** — the first bullish weekly cloud on EC/silver in roughly five years. The strongest element of the bull case.
- **Weekly RSI (recalibrated per §1.3):** trough **21.6** (Dec 2025, at silver's blow-off) → peak **69.8** (early Jul 2026) → **57.7 now against an MA of 62.5**. Corrected annual peaks: 2016 69.8 · 2017 86.9 · 2018 87.5 · 2019 58.0 · 2020 70.1 · 2021 71.6 · 2022 71.6 · 2023 63.1 · 2024 69.8 · 2026 69.8.
  **~70 is the top of this ratio's normal post-2019 range, not an extreme, and none of the prior prints began a sustained advance.** Conclusion unchanged from the first pass; the numbers were wrong and are now right.
- **The test:** 0.3744. Until then this is a base, not a trend; 0.2295 invalidates it.

---

## 7. The weekly frame — every drawn structure, measured

*From the weekly nominal chart, 4 September 2026.*

### 7.1 The current channel

Rising five-line channel anchored at the December 2025 low: **$4.12 wide**, climbing **$0.744 per month** ($0.0244/day). Both reproduce, to the cent, doc 19's independent measurement off the daily chart ($4.12 wide, +$0.77/month).

| Line | 4 Sep 26 | 1 Oct | 1 Nov | 1 Dec | 1 Jan 27 | 1 Mar 27 |
|---|---|---|---|---|---|---|
| Upper rail | **19.61** | 20.27 | 21.03 | 21.76 | 22.51 | 23.95 |
| Upper quartile | 18.58 | 19.24 | 20.00 | 20.73 | 21.48 | 22.92 |
| **Median** | **17.55** | 18.21 | 18.97 | 19.70 | 20.45 | 21.89 |
| Lower quartile | 16.52 | 17.18 | 17.94 | 18.67 | 19.42 | 20.86 |
| Lower rail | **15.49** | 16.15 | 16.91 | 17.64 | 18.39 | 19.83 |

The 1 October column is *measured* (the drawing extends that far); the rest follow from the fitted slope. Price at $17.25 sits at **channel position 0.43**.

### 7.2 The sharpest finding is a date, not a level

The lower rail reaches **$16.91 on 1 November and roughly $17.25 by mid-November**. If EC goes sideways at today's price for ten weeks, **it exits the channel at the bottom without falling a cent** — and mid-November is when the Q3 print lands. The channel converts "flat" into "broken" in the same week the earnings risk arrives. That, not the $15 band, is the near-term decision point.

### 7.3 Support — and why the band only holds together today

Doc 19's $15.2–15.5 invalidation band: channel lower rail, the $15.21 polarity line (2019 double bottom), the March/April 2026 shelf ($15.37 / $15.62). Add a fourth element and one caveat.

**Fourth — the weekly kumo**, green, thick and rising: **$11.6–12.7 now, $12.5–13.8 by late November, $13.4–15.5 by mid-February 2027.** Its upper edge converges on $15.21 early next year.

**Caveat:** the band is coincident *only at today's date*. The rail rises $0.74/month while the static levels stay put. By 1 November the rail is at $16.91 and they are 11% below; by January the gap is 20%. **"The channel breaks" and "support fails" are now two different events, and the first happens well before the second.** Doc 19 §5.1 is a snapshot, not a standing list.

### 7.4 Overhead

| Level | Price | From 17.25 | What it is |
|---|---|---|---|
| R1 | 18.17 | +5.3% | the 17 Aug 2026 high |
| **R2** | **19.61 / 19.72 / 19.76** | **+14%** | **channel upper rail, April 2022 cycle high, and the wedge's measured move — 15 cents apart** |
| R3 | 20.85 | +21% | the January 2020 pre-COVID high |
| R4 | 23.21 / 23.42 | +35% | the March 2019 lower high and the drawn shelf; the upper rail reaches it ≈ Feb 2027 |
| LT | 27.1 | +57% | the September 2018 cycle high |

**R2 decides the next six months** — and it is now a *three*-structure confluence (see §7.5). The channel arrives there on its own by late November even if price does nothing. This tightens doc 19's T1–T3 cluster ($19.0–20.9) to a hard pair: **19.6–19.8, then 20.85.**

### 7.5 The wedge, measured — and a corrected breakout

| Boundary | Slope | Anchors |
|---|---|---|
| Upper | **−$3.07/yr** | $18.85 (Jun 2022) → $9.51 (Jul 2025) |
| Lower | **−$0.677/yr** | $8.60 (Oct 2022) → $6.57 (Oct 2025) |
| **Apex** | **$5.99, late Aug 2026** | — |

**Doc 19 solved the same wedge off a different chart and got Aug 2026 at $6.04** — five cents and a few days apart, with lower-boundary slopes agreeing to three decimals (−0.677 vs −0.67). Independent confirmation.

**The breakout date moves.** Doc 19 put it at "Nov–Dec 2025 near $8.3–8.6." Measured here the upper boundary is $8.85 in September 2025 and $8.59 in October, and price was already above $9 in early September. **The break was late Aug / early Sep 2025 at ≈$9.00** — two to three months earlier and ~50 cents higher.

Consequences: the pattern was **78% of the way to its apex** at the break, not 70% (still inside the 60–80% reliability window, so the conclusion survives with a better number); and the measured move retargets to **$19.76** (origin height $10.76 — April 2022 upper $19.70 against lower $8.94 — added to a $9.00 break). That lands on the April 2022 high ($19.72) and the channel's upper rail ($19.61): **three independent structures within 15 cents.**

### 7.6 This channel is 2.6× steeper than the last one

| Channel | Width | Ascent | Duration | Ended |
|---|---|---|---|---|
| Post-COVID recovery (Mar 2020 – Apr 2022) | $4.97 | **$3.40/yr** | 25 months | broke down into the Petro election |
| **Current** (Dec 2025 – now) | $4.12 | **$8.93/yr** | 9 months | — |

The present advance climbs **2.6× faster in a band 17% narrower**, and is nine months old against the previous one's twenty-five. Steeper and tighter is not confirmation — it is *why* the lower rail catches a flat price in ten weeks rather than ten months.

### 7.7 Weekly RSI has range-shifted — doc 19's daily finding, one timeframe up

| Year | Peak | Trough | Regime |
|---|---|---|---|
| 2018 | 83.0 | 31.9 | the last cycle top |
| 2022 | 75.8 | 30.6 | peak, then the Petro break |
| 2023 | 67.0 | 41.6 | downtrend range: ceilings in the 50s–60s, floors in the 20s–30s |
| 2024 | 55.7 | 19.3 | " |
| 2025 | 64.7 | 39.0 | " |
| **2026** | **76.8** | **52.0** | **bull range — the floor has lifted to 52** |

**Weekly RSI has not printed below 52 all year**, against floors of 19–42 in the three prior years, and March's 76.8 is the highest weekly reading since 2018. Current: **62.8 against an MA of 64.9** — which reproduces doc 19's independently measured 65.38/64.90 on the average to two decimals. This is the Cardwell/Brown range-shift signature that doc 19 demonstrated on the daily, now confirmed on the weekly, where it is cleaner.

---

## 8. The line to write

> Production is falling, reserve life is fixed near eight years, and roughly 36% of last quarter's EBITDA growth came from a segment that is 6% of the base. What has re-rated is **Colombia**, not Ecopetrol's barrels — and measured against silver, the whole 139% advance is worth about nine per cent. Price now sits inside a channel that will be above it by mid-November, at the exact moment the Q3 print tests whether a record refining margin survives.

Compatible with doc 19's bullish channel: the target zone can be met by the political and crack-spread story alone. The bear case does not need production to collapse — only the refining margin to normalise inside the same window as the first Q3 print under a new board.

---

## 9. Sources

Ecopetrol press-release index (2023–2026) · Form 20-F FY2025 (30 Apr 2026) · reserves release 19 Feb 2026 · FY2025 results 5 Mar 2026 · Q1 2026 (12 May) · Q2 2026 release and call (4 Aug) · dividend summary by fiscal year · AGM 6-K 27 Mar 2026 · Bloomberg Línea on the 22 Jun −8.52% session · Rio Times on the first round, the Colcap and the 15 Sep board vote · The Bogotá Post / AS-COA on the runoff · Yahoo Finance on H1-2026 crude · Fortune oil and silver spot series · Finance Colombia on the Permian order and the Roa charges · Baker McKenzie on the Oct 2025 OFAC designations · World Oil / TipRanks on Brava · pv magazine on the 29 Dec 2025 silver record · SD Bullion on the $121 peak and the thirty-hour break · BBN Times on the export-control and critical-minerals catalysts · CashForCoins on the 2026 silver path.

*Full hyperlinked source list is in the published artifact "Ecopetrol Dossier", §07.*
